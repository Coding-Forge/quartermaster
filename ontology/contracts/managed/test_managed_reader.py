"""Pinned version continuation through the real store/cursor/SQL reader.

All SQL is mocked. The metadata double checks the emitted checkpoint-relative
query before modeling its result; it is not evidence of SQL Server execution,
retention qualification or a deployed policy. Version/revision entries below
are catalog lifecycle metadata only, not invented operational business rows.
"""

import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adapters.managed_reader import SqlManagedReader
from adapters.managed_sql import ManagedSqlTarget, QualifiedSession
from managed_contracts import Subject
from managed_cursor import CursorProtector
from managed_store import ManagedDependencies, ManagedStore


GENERATION = "00000000-0000-4000-8000-000000000001"
TENANT = "00000000-0000-4000-8000-000000000002"
OID = "00000000-0000-4000-8000-000000000003"
FORMAT_HASH = "b" * 64


class VersionMetadataSession:
    """Bounded, parameter-sensitive model of approved version-query semantics."""

    def __init__(self, owner, ledger):
        self.owner, self.ledger = owner, ledger
        self.calls = []
        self.rollback_and_close = AsyncMock()

    async def execute(self, sql, parameters, *, max_rows, max_bytes):
        self.calls.append((sql, parameters, max_rows, max_bytes))
        if "FROM ontology_i2.StoreState s WITH(UPDLOCK,HOLDLOCK)" in sql:
            self.owner.assertEqual(parameters, ())
            self.owner.assertEqual((max_rows, max_bytes), (1, 1048576))
            return [{
                "store_generation": GENERATION,
                "last_change": self.ledger.checkpoint,
                "last_audit_hash": "0" * 64, "restore_mode": False,
                "physical_schema_version": "ontology-managed-records-3",
                "format_id": "ontology-source-record-v1", "format_hash": FORMAT_HASH,
            }]

        normalized = re.sub(r"\s+", " ", sql).strip()
        # Do not let a mock that simply returns old versions conceal the
        # original defect: using v.head_revision removes a previously visible
        # but not-yet-returned version after that head advances.
        self.owner.assertNotIn("head_revision", normalized)
        self.owner.assertRegex(
            normalized,
            r"CROSS APPLY \(SELECT TOP\s*\(1\) r\.revision "
            r"FROM ontology_i2\.CatalogRevision r "
            r"WHERE r\.version_uid=v\.version_uid AND r\.change_seq<=\? "
            r"ORDER BY r\.revision DESC\) at_checkpoint",
        )
        self.owner.assertIn(
            "WHERE c.catalog_id=? AND (? IS NULL OR v.catalog_version>?)", normalized)
        self.owner.assertIn(
            "ORDER BY v.catalog_version COLLATE Latin1_General_100_BIN2", normalized)
        self.owner.assertEqual(len(parameters), 5)
        limit, checkpoint, catalog_id, after, repeated_after = parameters
        self.owner.assertEqual(catalog_id, self.ledger.catalog_id)
        self.owner.assertEqual(after, repeated_after)
        self.owner.assertEqual((max_rows, max_bytes), (limit, 32768))
        self.owner.assertIs(type(checkpoint), int)
        self.owner.assertLessEqual(checkpoint, self.ledger.checkpoint)

        # Independent relational model of the checked SQL: choose the latest
        # existing revision AT the requested checkpoint for each version, not
        # its current head, then apply ordering/bounds.
        visible = []
        for version, revisions in sorted(self.ledger.revisions.items()):
            at_checkpoint = [
                (revision, change) for revision, change in revisions if change <= checkpoint
            ]
            if at_checkpoint and (after is None or version > after):
                selected_revision, _ = max(at_checkpoint)
                self.ledger.selected.append((checkpoint, version, selected_revision))
                visible.append({"catalog_version": version})
        return visible[:limit]


class ManagedReaderVersionPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def test_unseen_version_advancing_head_remains_in_original_checkpoint_continuation(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        document = json.loads((
            Path(__file__).resolve().parents[1] / "fixtures/supply-chain.catalog.json").read_text())
        first_version = document["catalog_version"]
        major, minor, patch_number = first_version.split(".")
        # Test-mode version-copy metadata, not replacement source facts.
        unseen_version = f"{major}.{int(minor) + 1}.{patch_number}"
        new_version = f"{major}.{int(minor) + 2}.{patch_number}"
        ledger = SimpleNamespace(
            catalog_id=document["catalog_id"], checkpoint=17,
            revisions={first_version: [(1, 10)], unseen_version: [(1, 11)]},
            selected=[],
        )
        sessions, readers = [], []
        subject = Subject(tenant_id=TENANT, oid=OID, actor_ref="test-only-caller",
                          admission_fingerprint="a" * 64)

        async def open_session(actual_subject, operation):
            self.assertEqual(actual_subject, subject)
            self.assertEqual(operation, "ontology.read-versions")
            session = VersionMetadataSession(self, ledger)
            reader = SqlManagedReader(
                retained_format_hash=FORMAT_HASH, now=lambda: 1000, retention_seconds=300)
            sessions.append(session)
            readers.append(reader)
            return QualifiedSession(
                session=session, reader=reader, compiler=None,
                operation=operation, binding_reference="c" * 64)

        store = ManagedStore(ManagedDependencies(
            target=ManagedSqlTarget(SimpleNamespace(open=open_session)),
            authority=SimpleNamespace(current=AsyncMock(return_value="test-only-current-policy")),
            policy=SimpleNamespace(admit=AsyncMock(return_value=subject.admission_fingerprint)),
            catalog_validation=Mock(),
            cursors=CursorProtector(
                keys={"test": b"k" * 32}, active_key="test",
                now=lambda: 1000, retention_seconds=300),
        ))
        target = {"catalog_id": document["catalog_id"]}
        first = await store.page(
            subject, target, operation="ontology.read-versions", limit=1)
        self.assertEqual(first.items, [{"catalog_version": first_version}])
        self.assertEqual(first.stamp.checkpoint, 17)
        self.assertIsNotNone(first.next_cursor)
        self.assertNotIn({"catalog_version": unseen_version}, first.items)

        # Another editor advances the version not yet returned to this caller,
        # then creates a later version, while this continuation remains at 17.
        ledger.revisions[unseen_version].append((2, 18))
        ledger.revisions[new_version] = [(1, 19)]
        ledger.checkpoint = 19
        continuation = await store.page(
            subject, target, operation="ontology.read-versions", cursor=first.next_cursor)
        self.assertEqual(continuation.items, [{"catalog_version": unseen_version}])
        self.assertEqual(continuation.stamp, first.stamp)
        self.assertIsNone(continuation.next_cursor)
        self.assertIn((17, unseen_version, 1), ledger.selected)
        self.assertNotIn((17, unseen_version, 2), ledger.selected)
        self.assertNotIn((17, new_version, 1), ledger.selected)
        self.assertEqual(sessions[1].calls[1][1],
                         (2, 17, document["catalog_id"], first_version, first_version))

        # Positive control: a NEW selection sees checkpoint 19 and the new
        # version, so the double is not blindly freezing every read at 17.
        fresh = await store.page(
            subject, target, operation="ontology.read-versions", limit=100)
        self.assertEqual(fresh.stamp.checkpoint, 19)
        self.assertEqual(fresh.items, [
            {"catalog_version": first_version}, {"catalog_version": unseen_version},
            {"catalog_version": new_version},
        ])
        self.assertIn((19, unseen_version, 2), ledger.selected)
        self.assertIn((19, new_version, 1), ledger.selected)
        self.assertEqual(len({id(reader) for reader in readers}), 3)
        for session in sessions:
            session.rollback_and_close.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
