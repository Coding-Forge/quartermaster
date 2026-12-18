"""Independent readback/abort proof boundaries with mocked target sessions."""

import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adapters.managed_outcome import SqlAbortVerifier, SqlOutcomeVerifier
from managed_authority import Prepared
from managed_canonical import ManagedError, canonical, digest
from managed_contracts import Stamp
from managed_store import ReadSelection
from test_managed_store import GENERATION, REQUEST, SUBJECT, catalog_record, mutation


class ManagedOutcomeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.intent = mutation()
        self.prepared = Prepared(
            reference="test-only-prepared", request_hash=self.intent.request_hash(),
            intent_hash=digest("request", {"intent": self.intent.model_dump(mode="json")}),
            binding_reference="b" * 64)
        document_hash = hashlib.sha256(canonical(self.intent.proposed["catalog"])).hexdigest()
        self.saved = catalog_record().model_copy(update={"document_hash": document_hash})
        changes = [{"kind": "catalog-revision", "catalog_id": self.saved.catalog_id, "revision": 2}]
        self.receipt = {
            "request_uuid": REQUEST, "request_hash": self.intent.request_hash(),
            "intent_hash": self.prepared.intent_hash, "intent_reference": self.prepared.reference,
            "binding_reference": self.prepared.binding_reference,
            "subject": {"tenant_id": SUBJECT.tenant_id, "oid": SUBJECT.oid},
            "operation": self.intent.operation, "target": self.intent.target,
            "store_generation": GENERATION, "change_seq": 18, "changes": changes,
            "saved_result": self.saved.model_dump(mode="json"), "submission_hash": "e" * 64,
        }
        self.envelope = {
            "request_id": REQUEST, "request_hash": self.intent.request_hash(),
            "authority_intent_hash": self.prepared.intent_hash,
            "authority_intent_reference": self.prepared.reference,
            "actor_ref": SUBJECT.actor_ref, "operation": self.intent.operation, "changes": changes,
        }
        self.row = {
            "store_generation": GENERATION, "request_hash": self.intent.request_hash(),
            "receipt_hash": digest("record-content", self.receipt),
            "receipt_bytes": canonical(self.receipt), "change_seq": 18,
            "change_hash": digest("record-content", self.envelope),
            "previous_audit_hash": "0" * 64, "envelope": canonical(self.envelope),
        }
        self.row["audit_hash"] = digest("record-content", {
            "format": "ontology-managed-audit-v1", "previous": self.row["previous_audit_hash"],
            "change_hash": self.row["change_hash"], "sequence": 18,
        })
        self.session = SimpleNamespace(
            execute=AsyncMock(return_value=[self.row]), rollback_and_close=AsyncMock())
        self.reader = SimpleNamespace(
            selection=AsyncMock(return_value=ReadSelection(
                stamp=Stamp(store_generation=GENERATION, checkpoint=20),
                retained_until=0, history={}, coverage=[])),
            catalog=AsyncMock(return_value=self.saved),
        )
        self.binding = SimpleNamespace(open=AsyncMock(return_value=SimpleNamespace(
            session=self.session, reader=self.reader, operation=self.intent.operation,
            binding_reference=self.prepared.binding_reference)))
        self.verifier = SqlOutcomeVerifier(binding=self.binding)
        self.human, self.budget = object(), object()

    async def verify(self):
        return await self.verifier.verify(
            prepared=self.prepared, intent=self.intent,
            witness_human=self.human, budget=self.budget)

    def retained(self):
        return canonical({
            "format": "af2-ontology-target-proof-1",
            "receipt_base64": base64.b64encode(canonical(self.receipt)).decode(),
            "content_base64": [base64.b64encode(value).decode() for value in (
                canonical(self.envelope), canonical(self.saved.catalog))],
            "serialization_reference": self.prepared.reference,
        })

    async def test_independent_session_reads_exact_acknowledged_revision_after_head_advanced(self):
        proof = await self.verify()
        self.binding.open.assert_awaited_once_with(
            self.intent.subject, self.intent.operation,
            witness_human=self.human, budget=self.budget)
        self.reader.catalog.assert_awaited_once_with(self.session, {
            "catalog_id": self.saved.catalog_id, "catalog_version": self.saved.catalog_version,
            "revision": 2,
        })
        self.session.rollback_and_close.assert_awaited_once()
        self.assertEqual(proof.receipt_bytes, canonical(self.receipt))
        self.assertEqual(proof.content_bytes,
                         (canonical(self.envelope), canonical(self.saved.catalog)))
        self.verifier.verify_retained(raw=self.retained(), prepared=self.prepared,
                                      intent=self.intent, retained_objects={})

    async def test_absent_receipt_or_mismatched_hash_audit_subject_or_generation_never_proves_commit(self):
        for fault in ("absent", "request_hash", "audit_hash", "store_generation", "receipt-subject"):
            with self.subTest(fault=fault):
                row = deepcopy(self.row)
                if fault == "receipt-subject":
                    receipt = deepcopy(self.receipt)
                    receipt["subject"]["oid"] = GENERATION
                    row["receipt_bytes"] = canonical(receipt)
                    row["receipt_hash"] = digest("record-content", receipt)
                elif fault != "absent":
                    row[fault] = "0" * 64 if fault != "store_generation" else SUBJECT.tenant_id
                self.session.execute.return_value = [] if fault == "absent" else [row]
                self.session.rollback_and_close.reset_mock()
                self.reader.catalog.reset_mock()
                with self.assertRaises(ManagedError) as caught:
                    await self.verify()
                self.assertEqual(caught.exception.code, "outcome-unknown")
                self.reader.catalog.assert_not_awaited()
                self.session.rollback_and_close.assert_awaited_once()

    async def test_failed_cleanup_cannot_return_previously_constructed_commit_proof(self):
        self.session.rollback_and_close.side_effect = ManagedError("target-closure-uncertain", 503)
        with self.assertRaises(ManagedError) as caught:
            await self.verify()
        self.assertEqual(caught.exception.code, "target-closure-uncertain")

    def test_retained_proof_rejects_changed_receipt_binding_content_and_serialization_reference(self):
        baseline = json.loads(self.retained())
        for fault in ("serialization_reference", "intent_hash", "subject", "catalog-bytes"):
            with self.subTest(fault=fault):
                value = deepcopy(baseline)
                if fault == "serialization_reference":
                    value[fault] = "test-only-other-owner"
                elif fault == "catalog-bytes":
                    value["content_base64"][1] = base64.b64encode(b"{}").decode()
                else:
                    receipt = deepcopy(self.receipt)
                    if fault == "subject":
                        receipt["subject"]["oid"] = GENERATION
                    else:
                        receipt[fault] = "0" * 64
                    value["receipt_base64"] = base64.b64encode(canonical(receipt)).decode()
                with self.assertRaises(ManagedError) as caught:
                    self.verifier.verify_retained(
                        raw=canonical(value), prepared=self.prepared, intent=self.intent,
                        retained_objects={})
                self.assertEqual(caught.exception.code, "outcome-proof-invalid")

    def worker(self):
        return {
            "format": "managed-native-worker-termination-v1", "native_fingerprint": "f" * 64,
            "tenant_id": SUBJECT.tenant_id, "oid": SUBJECT.oid, "request_uuid": REQUEST,
            "intent_hash": self.prepared.intent_hash, "binding_reference": self.prepared.binding_reference,
            "prepared_reference": self.prepared.reference,
            "native_jobs_complete": True, "connection_closed": True,
            "closure": {"commit_dispatched": False, "worker_closed": True,
                        "transaction_count": 0, "transaction_state": 0},
        }

    async def test_abort_requires_supervisor_agreement_before_and_after_target_request_lock(self):
        worker = self.worker()
        supervisor = SimpleNamespace(termination=AsyncMock(return_value=worker))
        verifier = SqlAbortVerifier(binding=self.binding, worker_client=supervisor,
                                    native_fingerprint="f" * 64)
        self.session.execute.side_effect = [
            [], [], [{"store_generation": GENERATION, "last_change": 17}],
        ]
        raw = await verifier.verify(
            prepared=self.prepared, intent=self.intent, worker_reference="test-only-closure",
            witness_human=self.human, budget=self.budget)
        self.assertEqual(supervisor.termination.await_count, 2)
        lock_call = self.session.execute.call_args_list[0]
        self.assertIn("@LockOwner='Transaction'", lock_call.args[0])
        self.assertEqual(lock_call.args[1], ("ontology-managed:" + REQUEST,))
        self.session.rollback_and_close.assert_awaited_once()
        verifier.verify_retained(raw=raw, prepared=self.prepared, intent=self.intent)
        changed = deepcopy(worker)
        changed["closure"]["commit_dispatched"] = True
        supervisor.termination.side_effect = [worker, changed]
        self.session.execute.side_effect = [
            [], [], [{"store_generation": GENERATION, "last_change": 17}],
        ]
        with self.assertRaises(ManagedError) as caught:
            await verifier.verify(
                prepared=self.prepared, intent=self.intent, worker_reference="test-only-closure",
                witness_human=self.human, budget=self.budget)
        self.assertEqual(caught.exception.code, "outcome-unknown")

    async def test_receipt_absence_alone_cannot_confirm_abort_with_changed_target_or_worker_failure(self):
        supervisor = SimpleNamespace(termination=AsyncMock(return_value=self.worker()))
        verifier = SqlAbortVerifier(binding=self.binding, worker_client=supervisor,
                                    native_fingerprint="f" * 64)
        self.session.execute.side_effect = [
            [], [], [{"store_generation": GENERATION, "last_change": 18}],
        ]
        with self.assertRaises(ManagedError) as caught:
            await verifier.verify(
                prepared=self.prepared, intent=self.intent, worker_reference="test-only-closure",
                witness_human=self.human, budget=self.budget)
        self.assertEqual(caught.exception.code, "outcome-unknown")
        self.assertEqual(supervisor.termination.await_count, 1)
        supervisor.termination.side_effect = ManagedError("worker-termination-unavailable", 503)
        self.binding.open.reset_mock()
        with self.assertRaises(ManagedError):
            await verifier.verify(
                prepared=self.prepared, intent=self.intent, worker_reference="test-only-closure",
                witness_human=self.human, budget=self.budget)
        self.binding.open.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
