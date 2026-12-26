"""Verified continuations need BOTH selected-catalog and witness history.

Real store, cursor MAC, CurrentPolicy and AF2 Binding admission are exercised.
Only target transactions and the authority transport are doubled. Catalog
versions/checkpoints are lifecycle metadata; source identities are captured.
No retained payload, live witness, SQL, auth or startup proof is claimed.
"""

from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY / "contracts" / "managed"))

from managed_canonical import ManagedError
from managed_contracts import Stamp
from managed_cursor import CursorProtector
from managed_policy import CurrentPolicy
from managed_store import ManagedDependencies, ManagedStore, ReadSelection
from test_af2 import c
from test_managed_acquisition import NOW, encode
from test_managed_current_policy import OID, actual_prepared_dataset, policy_document
from test_managed_operations import binding_document
from ontology.authority_foundation.ontology_operations import Binding


GENERATION = "00000000-0000-4000-8000-000000000099"
OTHER_CATALOG = "test-only-unselected-history-catalog"


class ManagedContinuationScopeTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = actual_prepared_dataset()
        cls.catalog = json.loads(
            (ONTOLOGY / "contracts/fixtures/supply-chain.catalog.json").read_text())

    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))

    async def fixture(self, *, catalog_history, witness_history):
        document = policy_document(
            self.dataset, {self.dataset.records[0].identity_hash}, history=catalog_history)
        principal = document["principals"][0]
        # An unrelated history grant must NOT authorize the selected catalog.
        principal["catalogs"].append(
            principal["catalogs"][0] | {"catalog_id": OTHER_CATALOG, "history": True})
        policy = CurrentPolicy(raw=encode(document), clock=lambda: (NOW, 0.1), release_check=Mock())
        subject = await policy.admission(SimpleNamespace(object_id=OID))
        root = SimpleNamespace(
            epoch=UUID(GENERATION), manifest_hash="1" * 64,
            retained_genesis_checkpoint_hash="2" * 64,
            start=NOW - timedelta(hours=1), end=NOW + timedelta(hours=1))
        binding_doc = binding_document(root)
        binding_doc["scopes"][0].update(
            tenant_id=subject.tenant_id, oid=subject.oid,
            admission_fingerprint=subject.admission_fingerprint, history=witness_history,
            catalog_ids=[self.catalog["catalog_id"], OTHER_CATALOG])
        binding = c.parse(Binding, binding_doc)
        state = SimpleNamespace(checkpoint=17, events=[], sessions=[])
        versions = [self.catalog["catalog_version"]]
        major, minor, patch_number = versions[0].split(".")
        versions.append(f"{major}.{int(minor) + 1}.{patch_number}")

        async def current(actual_subject, operation, target):
            state.events.append(("witness", deepcopy(target)))
            binding.admit(actual_subject, operation, target)
            return "test-only-verified-witness-policy"

        async def open_transaction(actual_subject, operation):
            self.assertEqual(actual_subject, subject)
            self.assertEqual(operation, "ontology.read-versions")

            async def selection(target, checkpoint):
                if checkpoint is not None:
                    state.events.append(("retained-read", checkpoint))
                return ReadSelection(
                    stamp=checkpoint or Stamp(store_generation=GENERATION, checkpoint=state.checkpoint),
                    retained_until=1300,
                    history={"status": "unavailable",
                             "gaps": ["Test-only history coverage not established."]},
                    coverage=[])

            async def selected_versions(target, after, limit):
                state.events.append(("version-read", deepcopy(target)))
                return [{"catalog_version": version} for version in versions
                        if after is None or version > after][:limit]

            tx = SimpleNamespace(read_selection=AsyncMock(side_effect=selection),
                                 versions=AsyncMock(side_effect=selected_versions), close=AsyncMock())
            state.sessions.append(tx)
            return tx

        # Wrap rather than replace concrete admission. Record whether the
        # verified checkpoint reached BOTH admission boundaries before SQL.
        original_admit = policy.admit

        async def admit(actual_subject, operation, target):
            state.events.append(("policy", deepcopy(target)))
            return await original_admit(actual_subject, operation, target)

        policy.admit = admit
        store = ManagedStore(ManagedDependencies(
            target=SimpleNamespace(open=open_transaction),
            authority=SimpleNamespace(current=current), policy=policy,
            catalog_validation=Mock(),
            cursors=CursorProtector(keys={"test": b"k" * 32}, active_key="test",
                                    now=lambda: 1000, retention_seconds=300)))
        return store, subject, state, versions

    async def first_page(self, store, subject, state):
        target = {"catalog_id": self.catalog["catalog_id"]}
        first = await store.page(subject, target, operation="ontology.read-versions", limit=1)
        self.assertIsNotNone(first.next_cursor)
        self.assertEqual(first.stamp.checkpoint, 17)
        state.checkpoint = 18
        state.events.clear()
        return target, first

    async def test_history_false_on_selected_catalog_or_witness_denies_before_any_retained_read(self):
        for catalog_history, witness_history, error_type, error_code in (
            (False, True, ManagedError, "access-denied"),
            (True, False, c.Failure, "ontology-admission-denied"),
        ):
            with self.subTest(catalog_history=catalog_history, witness_history=witness_history):
                store, subject, state, _ = await self.fixture(
                    catalog_history=catalog_history, witness_history=witness_history)
                target, first = await self.first_page(store, subject, state)
                with self.assertRaises(error_type) as caught:
                    await store.page(subject, target, operation="ontology.read-versions",
                                     cursor=first.next_cursor)
                self.assertEqual((caught.exception.status, caught.exception.code), (403, error_code))
                self.assertFalse(any(name in ("retained-read", "version-read")
                                     for name, _ in state.events), state.events)
                for tx in state.sessions:
                    tx.close.assert_awaited_once()

    async def test_history_true_rechecks_both_admissions_before_read_and_preserves_original_checkpoint(self):
        store, subject, state, versions = await self.fixture(catalog_history=True, witness_history=True)
        target, first = await self.first_page(store, subject, state)
        continuation = await store.page(
            subject, target, operation="ontology.read-versions", cursor=first.next_cursor)
        self.assertEqual(continuation.items, [{"catalog_version": versions[1]}])
        self.assertEqual(continuation.stamp, first.stamp)
        self.assertIsNone(continuation.next_cursor)
        retained = next(index for index, event in enumerate(state.events)
                        if event[0] == "retained-read")
        for boundary in ("policy", "witness"):
            self.assertTrue(any(name == boundary and "checkpoint" in admitted
                                and admitted["catalog_id"] == target["catalog_id"]
                                for name, admitted in state.events[:retained]),
                            f"verified checkpoint did not reach {boundary} before retained data read")
        self.assertEqual(state.events[retained][1], first.stamp)
        for tx in state.sessions:
            tx.close.assert_awaited_once()

    async def test_tampered_or_retargeted_cursor_never_becomes_a_history_selector_or_reads_retained_data(self):
        for fault in ("mac", "target"):
            with self.subTest(fault=fault):
                store, subject, state, _ = await self.fixture(catalog_history=True, witness_history=True)
                target, first = await self.first_page(store, subject, state)
                cursor = first.next_cursor
                if fault == "mac":
                    raw, mac = cursor.split(".")
                    cursor = raw + "." + ("A" if mac[0] != "A" else "B") + mac[1:]
                else:
                    target = {"catalog_id": OTHER_CATALOG}
                with self.assertRaises(ManagedError) as caught:
                    await store.page(subject, target, operation="ontology.read-versions", cursor=cursor)
                self.assertEqual((caught.exception.status, caught.exception.code),
                                 (400, "invalid-cursor") if fault == "mac"
                                 else (409, "selection-stale"))
                self.assertFalse(any(name in ("retained-read", "version-read")
                                     for name, _ in state.events), state.events)
                self.assertFalse(any("checkpoint" in value for name, value in state.events
                                     if name in ("policy", "witness")), state.events)
                for tx in state.sessions:
                    tx.close.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
