"""Store orchestration and fixed-routine boundaries, not a SQL-engine proof.

Policy/authority/SQL are injected. Program filtering tests establish call order
and no pre-admission payload load, not qualification of a deployed policy.
"""

import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adapters.managed_sql import (
    CATALOG_PARAMETERS, CATALOG_SQL, IMPORT_SQL, ManagedSqlTransaction, QualifiedSession,
)
from managed_authority import OntologyAuthority, Prepared
from managed_canonical import ManagedError, digest
from managed_contracts import CatalogRecord, MutationIntent, RecordView, RequestStatus, Stamp, Subject
from managed_cursor import CursorProtector
from managed_store import ManagedDependencies, ManagedStore, ReadSelection


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GENERATION, TENANT, OID, REQUEST = [
    f"00000000-0000-4000-8000-{i:012x}" for i in range(1, 5)
]
STAMP = Stamp(store_generation=GENERATION, checkpoint=17)
SUBJECT = Subject(tenant_id=TENANT, oid=OID, actor_ref="test-only-caller",
                  admission_fingerprint="a" * 64)
OPERATION = "ontology.save-catalog"
TARGET = {"catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0"}


def catalog_record():
    document = json.loads((FIXTURES / "supply-chain.catalog.json").read_text())
    return CatalogRecord(
        catalog_id=document["catalog_id"], catalog_version=document["catalog_version"],
        revision=2, state="draft", document_hash="b" * 64, source_manifest_hash="c" * 64,
        mapping_hash="d" * 64, catalog=document, datasets=[], coverage=[], stamp=STAMP,
    )


def proposed():
    return {"expected_revision": 1, "expected_source_manifest_hash": "c" * 64,
            "catalog": catalog_record().catalog}


def mutation():
    return MutationIntent(
        operation=OPERATION, operation_version="1", request_uuid=REQUEST,
        subject=SUBJECT, target=TARGET, expected=STAMP, policy_reference="test-only-policy",
        proposed=proposed(), operator_approval_reference=None,
    )


def status(outcome, result=None):
    return RequestStatus(request_uuid=REQUEST, operation=OPERATION, status=outcome,
                         result=result, authority_reference="test-only-authority")


def captured_programs():
    fixture = json.loads((FIXTURES / "managed-business/actual-source-business-rows.json").read_text())
    obj = next(obj for obj in fixture["objects"] if obj["object"] == "qm_silver_program")
    result = []
    for index, row in enumerate(obj["rows"]):
        cells = {column[0]: deepcopy(fixture["typed_values"][value])
                 for column, value in zip(obj["columns"], row, strict=True)}
        result.append(RecordView.model_validate({
            "record_uid": f"00000000-0000-4000-8000-{100 + index:012x}",
            "revision": 1, "dataset_uid": GENERATION, "contract_uid": TENANT,
            "catalog_revision": 1,
            "identity": {
                "source_uid": GENERATION, "kind": "entity", "definition_uid": OID,
                "evidence_kind": None,
                "key": [{"name": "ProgramId", "value": {"t": "string", "v": cells["ProgramId"]["value"]}}],
            },
            "content_hash": "a" * 64, "payload": {"captured_cells": cells},
            "endpoints": {}, "inputs": [],
            "history": {"status": "baseline-only", "gaps": ["Earlier source changes unavailable."]},
        }))
    return result


class ManagedStoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.events = []
        self.tx = SimpleNamespace(
            save_catalog=AsyncMock(side_effect=self.saved),
            commit=AsyncMock(side_effect=lambda: self.events.append("commit")),
            close=AsyncMock(side_effect=lambda: self.events.append("close")),
            effects_dispatched=True,
        )
        self.authority = SimpleNamespace(
            current=AsyncMock(return_value="test-only-policy"),
            inspect=AsyncMock(return_value=None), inspect_scoped=AsyncMock(return_value=None),
            prepare=AsyncMock(side_effect=self.prepared),
            prepared_current=AsyncMock(),
            acknowledge=AsyncMock(side_effect=lambda *args: self.events.append("acknowledge")),
            confirm_abort=AsyncMock(),
        )
        self.target = SimpleNamespace(open=AsyncMock(return_value=self.tx))
        self.policy = SimpleNamespace(
            admit=AsyncMock(return_value=SUBJECT.admission_fingerprint),
            filter_records=AsyncMock(), admit_closure=AsyncMock(),
        )
        self.validation = Mock()
        self.store = ManagedStore(ManagedDependencies(
            target=self.target, authority=self.authority, policy=self.policy,
            catalog_validation=self.validation,
            cursors=CursorProtector(keys={"test": b"k" * 32}, active_key="test",
                                    now=lambda: 1000, retention_seconds=300),
        ))

    async def prepared(self, intent):
        self.events.append("prepare")
        return Prepared(reference="test-only-prepared", request_hash=intent.request_hash(),
                        intent_hash=digest("request", {"intent": intent.model_dump(mode="json")}),
                        binding_reference="e" * 64)

    async def saved(self, intent, prepared):
        self.events.append("save")
        return catalog_record()

    async def mutate(self, **updates):
        arguments = dict(operation=OPERATION, request_uuid=REQUEST, target=TARGET,
                         expected=STAMP, proposed=proposed())
        arguments.update(updates)
        return await self.store.mutate(SUBJECT, **arguments)

    async def assert_unknown(self):
        with self.assertRaises(ManagedError) as caught:
            await self.mutate()
        self.assertEqual((caught.exception.status, caught.exception.code), (503, "outcome-unknown"))
        self.tx.save_catalog.assert_awaited_once()
        self.authority.prepared_current.assert_awaited_once()
        self.assertEqual(self.authority.prepared_current.call_args.args[1],
                         self.authority.prepare.call_args.args[0])
        self.authority.confirm_abort.assert_not_awaited()

    async def test_full_intent_is_prepared_before_single_dispatch_commit_cleanup_and_independent_ack(self):
        self.assertEqual(await self.mutate(), catalog_record())
        self.assertEqual(self.events, ["prepare", "save", "commit", "close", "acknowledge"])
        intent = self.authority.prepare.call_args.args[0]
        self.assertEqual(intent.proposed, proposed())
        self.assertEqual(intent.subject, SUBJECT)
        self.tx.save_catalog.assert_awaited_once()
        self.tx.commit.assert_awaited_once()
        self.tx.close.assert_awaited_once()
        self.validation.validate.assert_called_once_with(proposed()["catalog"])
        self.authority.prepared_current.assert_awaited_once()
        self.assertEqual(self.authority.prepared_current.call_args.args[1], intent)

    async def test_current_policy_or_authority_failure_prevents_prepare_and_target_open(self):
        for dependency in ("policy", "authority"):
            with self.subTest(dependency=dependency):
                mock = getattr(self, dependency)
                method = mock.admit if dependency == "policy" else mock.current
                method.side_effect = ManagedError("access-denied", 403)
                with self.assertRaises(ManagedError):
                    await self.mutate()
                self.authority.prepare.assert_not_awaited()
                self.target.open.assert_not_awaited()
                method.side_effect = None

    async def test_lost_commit_or_independent_ack_failure_never_replays_or_confirms_abort(self):
        self.tx.commit.side_effect = RuntimeError("test-only-lost-commit-reply")
        await self.assert_unknown()
        self.authority.acknowledge.assert_not_awaited()
        self.tx.close.assert_awaited_once()

    async def test_failed_independent_ack_after_commit_still_remains_unknown(self):
        self.authority.acknowledge.side_effect = ManagedError("proof-unavailable", 503)
        await self.assert_unknown()
        self.tx.commit.assert_awaited_once()
        self.tx.close.assert_awaited_once()

    async def test_cancelled_dispatched_save_is_unknown_and_cleanup_runs_without_retry(self):
        self.tx.save_catalog.side_effect = asyncio.CancelledError()
        await self.assert_unknown()
        self.tx.commit.assert_not_awaited()
        self.tx.close.assert_awaited_once()

    async def test_only_predispatch_conflict_with_independent_abort_confirmation_returns_conflict(self):
        self.tx.effects_dispatched = False
        self.tx.closure_proof = {"commit_dispatched": False, "reference": "test-only-closure"}
        self.tx.save_catalog.side_effect = ManagedError("revision-conflict", 409)
        with self.assertRaises(ManagedError) as caught:
            await self.mutate()
        self.assertEqual((caught.exception.status, caught.exception.code), (409, "revision-conflict"))
        self.authority.confirm_abort.assert_awaited_once()
        self.assertEqual(self.authority.confirm_abort.call_args.args[-1], self.tx.closure_proof)
        self.tx.commit.assert_not_awaited()
        self.tx.close.assert_awaited_once()

    async def test_committed_same_intent_replays_retained_result_without_new_prepare_or_dispatch(self):
        submission = digest("request", {
            "operation": OPERATION, "operation_version": "1", "request_uuid": REQUEST,
            "subject": {"tenant_id": TENANT, "oid": OID}, "target": TARGET, "proposed": proposed(),
        })
        retained = catalog_record().model_dump(mode="json")
        self.authority.inspect.return_value = status(
            "committed", {"submission_hash": submission, "saved_result": retained})
        self.assertEqual(await self.mutate(), retained)
        changed = proposed()
        changed["catalog"] = deepcopy(changed["catalog"])
        changed["catalog"]["description"] += " Test-only edited metadata."
        with self.assertRaises(ManagedError) as caught:
            await self.mutate(proposed=changed)
        self.assertEqual((caught.exception.status, caught.exception.code), (409, "request-id-conflict"))
        self.authority.prepare.assert_not_awaited()
        self.target.open.assert_not_awaited()

    async def test_pending_unknown_or_aborted_status_never_dispatches_again(self):
        for outcome, code, http_status in (
            ("pending", "outcome-unknown", 503), ("unknown", "outcome-unknown", 503),
            ("aborted", "request-already-aborted", 409),
        ):
            with self.subTest(outcome=outcome):
                submission = digest("request", {
                    "operation": OPERATION, "operation_version": "1", "request_uuid": REQUEST,
                    "subject": {"tenant_id": TENANT, "oid": OID}, "target": TARGET, "proposed": proposed(),
                })
                self.authority.inspect.return_value = status(outcome, {"submission_hash": submission})
                with self.assertRaises(ManagedError) as caught:
                    await self.mutate()
                self.assertEqual((caught.exception.status, caught.exception.code), (http_status, code))
        self.authority.prepare.assert_not_awaited()
        self.target.open.assert_not_awaited()

    async def test_status_uses_current_scoped_lookup_and_never_exposes_retained_intent_or_saved_payload(self):
        for outcome in ("committed", "pending", "unknown", "aborted"):
            self.authority.inspect_scoped.return_value = status(outcome, {
                "catalog_id": TARGET["catalog_id"], "catalog_version": "0.1.0", "revision": 2,
                "submission_hash": "f" * 64, "saved_result": proposed(),
            })
            result = await self.store.request_status(SUBJECT, REQUEST)
            self.assertEqual(result.result, {
                "catalog_id": TARGET["catalog_id"], "catalog_version": "0.1.0", "revision": 2,
            } if outcome == "committed" else None)
            self.assertEqual(result.status, outcome)
        self.authority.inspect_scoped.return_value = None
        with self.assertRaises(ManagedError) as caught:
            await self.store.request_status(SUBJECT, REQUEST)
        self.assertEqual((caught.exception.status, caught.exception.code), (404, "resource-unavailable"))
        self.target.open.assert_not_awaited()

    async def test_actual_multi_program_page_filters_and_admits_complete_closure_before_loading_payload(self):
        records = captured_programs()
        selected = records[1]
        events = []
        self.tx.read_selection = AsyncMock(return_value=ReadSelection(
            stamp=STAMP, retained_until=1300,
            history={"status": "baseline-only", "gaps": []}, coverage=[]))
        self.tx.descriptors = AsyncMock(return_value=[{"record_uid": r.record_uid} for r in records])

        async def filtered(*args):
            events.append("filter")
            return [selected.record_uid]

        async def closure(*args, **kwargs):
            events.append("closure")
            self.assertEqual(args[2], [selected.record_uid])
            self.assertFalse(kwargs["history"])

        async def load(target, ids):
            events.append("load")
            self.assertEqual(ids, [selected.record_uid])
            return [selected]

        self.policy.filter_records.side_effect = filtered
        self.policy.admit_closure.side_effect = closure
        self.tx.load_records = AsyncMock(side_effect=load)
        result = await self.store.page(SUBJECT, {"dataset_uid": GENERATION},
                                       operation="ontology.read-records", limit=1)
        self.assertEqual(events, ["filter", "closure", "load"])
        self.assertEqual([r.record_uid for r in result.items], [selected.record_uid])
        self.assertIsNone(result.next_cursor)
        self.tx.descriptors.assert_awaited_once_with({"dataset_uid": GENERATION}, None, 201)
        self.policy.admit_closure.side_effect = ManagedError("access-denied", 403)
        self.tx.load_records.reset_mock()
        with self.assertRaises(ManagedError):
            await self.store.page(SUBJECT, {"dataset_uid": GENERATION},
                                  operation="ontology.read-records", limit=1)
        self.tx.load_records.assert_not_awaited()


class ManagedSqlAtomicBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.intent = mutation()
        self.prepared = Prepared(
            reference="test-only-prepared", request_hash=self.intent.request_hash(),
            intent_hash=digest("request", {"intent": self.intent.model_dump(mode="json")}),
            binding_reference="e" * 64,
        )
        self.session = SimpleNamespace(
            bind_mutation=Mock(), execute=AsyncMock(), commit=AsyncMock(),
            rollback_and_close=AsyncMock(return_value={"commit_dispatched": False}),
        )
        self.params = {key: None for key in CATALOG_PARAMETERS}
        self.params.update(
            operation=OPERATION, generation=GENERATION, expected_checkpoint=17, request_id=REQUEST,
            request_hash=self.intent.request_hash(), actor_ref=SUBJECT.actor_ref,
        )
        self.compiler = SimpleNamespace(
            catalog=AsyncMock(return_value=(self.params, catalog_record())),
        )
        self.tx = ManagedSqlTransaction(QualifiedSession(
            self.session, Mock(), self.compiler, OPERATION, "e" * 64))

    async def test_catalog_head_definitions_audit_receipt_are_one_bound_routine_not_client_side_writes(self):
        self.session.execute.side_effect = [[], [{"revision": 2, "change_seq": 18}]]
        result = await self.tx.save_catalog(self.intent, self.prepared)
        self.assertEqual(result, catalog_record())
        self.assertTrue(self.tx.effects_dispatched)
        self.assertEqual(self.session.execute.await_count, 2)
        lock_call, routine_call = self.session.execute.call_args_list
        self.assertIn("@LockOwner='Transaction'", lock_call.args[0])
        self.assertEqual(lock_call.args[1], ("ontology-managed:" + REQUEST,))
        self.assertEqual(routine_call.args,
                         (CATALOG_SQL, tuple(self.params[key] for key in CATALOG_PARAMETERS)))
        self.assertEqual(routine_call.kwargs, {"max_rows": 1, "max_bytes": 4096})
        self.session.commit.assert_not_awaited()
        await self.tx.commit()
        await self.tx.close()
        await self.tx.close()
        self.session.commit.assert_awaited_once()
        self.session.rollback_and_close.assert_awaited_once()

    async def test_projection_or_binding_mismatch_prevents_effects_and_never_commits(self):
        self.params["actor_ref"] = "request-asserted-not-trusted"
        with self.assertRaises(ManagedError) as caught:
            await self.tx.save_catalog(self.intent, self.prepared)
        self.assertEqual(caught.exception.code, "routine-projection-invalid")
        self.assertFalse(self.tx.effects_dispatched)
        self.assertEqual(self.session.execute.await_count, 1)
        self.session.commit.assert_not_awaited()

    async def test_wrong_returned_checkpoint_cannot_be_mistaken_for_a_confirmed_save(self):
        self.session.execute.side_effect = [[], [{"revision": 2, "change_seq": 19}]]
        with self.assertRaises(ManagedError) as caught:
            await self.tx.save_catalog(self.intent, self.prepared)
        self.assertEqual(caught.exception.code, "target-outcome-unverified")
        self.assertTrue(self.tx.effects_dispatched)
        self.session.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
