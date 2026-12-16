"""Synthetic-only fixed-disposition fixtures; never read live private evidence.

All private identity/hash anchors are patched to temporary fixture digests.
Native trace below is explicitly constructed, NOT native qualification and
cannot satisfy the unmodified live fixed anchors. Artifact reading is real.
"""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_population_disposition as disposition
import demo_population_custody as custody
import demo_population as dp
from adapters import demo_population_dml_odbc as dml
from adapters.demo_population_odbc import SESSION, TRANSACTION_SQL
from adapters.operator_initialization_queries import QUERIES
from test_demo_population_operator import STAMP, encode, sha
from test_demo_population_recovery import RecoveryCase, Q14


def captured(kind, sql, rows=None):
    item = {"kind": kind, "sql_sha256": sha(sql.encode()),
            "started_at_utc": STAMP, "completed_at_utc": STAMP}
    if kind == "query":
        item.update(columns=list(rows[0]) if rows else [], rows=rows or [])
    return item


class DemoDispositionTests(RecoveryCase):
    seed_initial_inspection = True

    def setUp(self):
        super().setUp()
        self.assertEqual(self.recover("inspect")["outcome"], "inspected")
        self.success()
        self.verify_success()
        with self.ledger() as ledger:
            self.assertEqual(ledger.records[-1]["sequence"], 23)
            self.assertEqual(ledger.records[-1]["kind"], "recovery-completion")
        self.delivery = self.root / "synthetic-disposition"
        self.delivery.mkdir(mode=0o700)
        self.enterContext(patch.object(disposition, "DELIVERY", self.delivery))
        self.enterContext(patch.object(disposition, "CONFIG_HASH", sha(self.config_path.read_bytes())))
        self.enterContext(patch.object(disposition, "TARGET_HASH",
                                      self.config["target_evidence_sha256"]))
        self.enterContext(patch.object(disposition, "now", return_value=STAMP))
        failed_permit = super().permit("definitions", "definitions")
        failed_permit["run_id"] = disposition.FAILED_RUN
        trace = [captured("execute", sql) for sql in SESSION]
        trace.append({"driver_name": "libmsodbcsql-18.so", "driver_version": "18.5",
                      "autocommit": False})
        trace.extend(captured("execute", sql) for sql in (
            "SET XACT_ABORT ON", "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))
        trace.extend(captured("query", TRANSACTION_SQL, [{
            "transaction_count": count, "transaction_state": 1, "lock_timeout_ms": 15000,
            "xact_abort": 1, "isolation_level": 4,
        }]) for count in (1, 0))
        failed = {"config": self.config, "permit": failed_permit, "observations": [],
                  "acknowledged_ddl": 0, "sessions": [trace], "outcome": "unknown",
                  "code": "rollback-unconfirmed", "completed_at_utc": STAMP}
        with self.ledger() as ledger:
            path = ledger.reserve(failed_permit)
            failed_hash = ledger.capture(path, failed)
            ledger.append("outcome", {
                "run_id": disposition.FAILED_RUN, "outcome": "unknown",
                "code": "rollback-unconfirmed", "evidence_path": path,
                "evidence_sha256": failed_hash})
        self.failed_dml_path = Path(path)
        self.failed_dml_bytes = self.failed_dml_path.read_bytes()
        self.enterContext(patch.object(disposition, "FAILED_HASH", failed_hash))
        recon_permit = super().permit("verify", "definitions")
        recon_permit["run_id"] = disposition.RECON_RUN
        recon = {
            "config": self.config, "permit": recon_permit,
            "observations": [{"schema": deepcopy(self.store.schema),
                              "tables": deepcopy(self.store.tables),
                              "metadata": {"Q5": deepcopy(self.store.objects)}}],
            "sessions": [[captured("query", QUERIES["Q14"].sql, [Q14])]],
            "outcome": "not-applied", "code": "readback-mismatch",
            "started_at_utc": STAMP, "completed_at_utc": STAMP,
        }
        with self.ledger() as ledger:
            path = ledger.reserve(recon_permit)
            recon_hash = ledger.capture(path, recon)
            ledger.append("outcome", {
                "run_id": disposition.RECON_RUN, "outcome": "not-applied",
                "code": "readback-mismatch", "evidence_path": path,
                "evidence_sha256": recon_hash})
        self.enterContext(patch.object(disposition, "RECON_HASH", recon_hash))
        diagnosis = {"failed_run_id": disposition.FAILED_RUN,
                     "failed_evidence_sha256": failed_hash, "synthetic": True}
        self.write(self.delivery / "definitions-diagnosis.private.json", encode(diagnosis))
        closure = self.root / "synthetic-closure.json"
        self.write(closure, encode({"synthetic": True, "session_closed": True}))
        sources = []
        for index, name in enumerate(("ontology/adapters/demo_population_odbc.py",
                                      "ontology/demo_population_operator.py")):
            path = self.root / ("retained-source-" + str(index) + ".py")
            raw = (dp.ROOT / name).read_bytes()
            self.write(path, raw)
            sources.append({"executed_path": name, "path": str(path), "sha256": sha(raw)})
        review = {
            "format": "i2-demo-disposition-review-v1", "reviewer_reference": "synthetic-reviewer",
            "approval_reference": "synthetic-unit-fixture-not-live-proof",
            "original_sources": sources,
            "closure_evidence": {"path": str(closure), "sha256": sha(closure.read_bytes())},
            "failed_run_id": disposition.FAILED_RUN, "failed_evidence_sha256": failed_hash,
            "diagnosis_sha256": sha(encode(diagnosis)), "reconciliation_run_id": disposition.RECON_RUN,
            "reconciliation_evidence_sha256": recon_hash, "complete_trace_reviewed": True,
            "original_source_confirmed": True, "no_business_dispatch_confirmed": True,
            "client_session_closed": True,
        }
        self.review_path = self.delivery / "definitions-disposition-review.private.json"
        self.write(self.review_path, encode(review))
        with self.ledger() as ledger:
            previous = ledger.previous
        self.data = {
            "failed_run_id": disposition.FAILED_RUN, "failed_evidence_sha256": failed_hash,
            "diagnosis_sha256": sha(encode(diagnosis)),
            "reconciliation_run_id": disposition.RECON_RUN,
            "reconciliation_evidence_sha256": recon_hash,
            "expected_previous_record_sha256": previous,
            "approval_reference": "sha256:" + sha(encode(review)), "at_utc": STAMP,
            "classification": "no-business-dispatch",
        }
        self.proof_path = self.delivery / "definitions-native-transaction-probe.private.json"
        self.proof = self.native_fixture()

    def native_fixture(self):
        trace = [captured("execute", sql) for sql in SESSION]
        trace.append(captured("query", QUERIES["Q14"].sql, [Q14]))
        trace.append({"driver_name": "libmsodbcsql-18.so", "driver_version": "18.5",
                      "autocommit": True})
        trace.extend(captured("execute", sql) for sql in (
            "SET XACT_ABORT ON", "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))
        entry = {"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
                 "xact_abort": 1, "implicit_transactions": 0}
        trace.append(captured("query", dml.ENTRY_SQL, [entry]))
        trace.append(captured("query",
            "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)",
            [{"extension_id": "i2-draft-demo-1"}]))
        receipt = captured("query",
            "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)", [])
        receipt["columns"] = ["checkpoint"]
        trace.append(receipt)
        trace.append(captured("query", dml.TRANSACTION_SQL, [{
            "transaction_count": 1, "transaction_state": 1, "lock_timeout_ms": 15000,
            "xact_abort": 1, "implicit_transactions": 0, "isolation_level": 4}]))
        trace.append(captured("query", dml.ENTRY_SQL, [entry]))
        self.assertEqual(len(trace), 18)
        return {
            "format": "i2-demo-native-transaction-probe-v1", "disposition": "passed",
            "config_sha256": disposition.CONFIG_HASH,
            "target_evidence_sha256": disposition.TARGET_HASH,
            "adapter_sha256": sha((dp.ROOT / "ontology/adapters/demo_population_dml_odbc.py").read_bytes()),
            "reviewer_reference": "synthetic-unit-fixture-not-live-qualification",
            "started_at_utc": STAMP, "completed_at_utc": STAMP,
            "rollback_returned": True, "client_session_closed": True, "session_trace": trace}

    def append(self, data=None):
        disposition.append_disposition(
            config_path=str(self.config_path), custody_directory=str(self.custody),
            data=data or self.data)

    def test_real_artifact_reader_and_valid_synthetic_proof_admit_new_reservation(self):
        self.append()
        with self.ledger() as ledger:
            states, _ = ledger._states()
            failed = states[disposition.FAILED_RUN]
            self.assertTrue(failed["resolved"])
            self.assertTrue(failed["pre_dispatch_disposition"])
            self.assertEqual(failed["outcome"]["outcome"], "unknown")
            self.assertEqual(failed["outcome"]["code"], "rollback-unconfirmed")
            with self.assertRaises(dp.DemoError) as caught:
                ledger.reserve(failed["reservation"]["permit"])
            self.assertEqual(caught.exception.code, "attempt-consumed")
        self.write(self.proof_path, encode(self.proof))
        # No mock of dp.read_artifact or disposition.read_artifact: this catches
        # the previously missing exact new-adapter allowlist member.
        permit = super().permit("definitions", "definitions")
        with self.ledger() as ledger:
            disposition.require_native_probe(ledger)
            path = ledger.reserve(permit)
            self.assertTrue(Path(path).is_file())
            self.assertFalse(ledger._states()[0][permit["run_id"]]["dispatched"])
        self.assertEqual(self.failed_dml_path.read_bytes(), self.failed_dml_bytes)

    def test_missing_native_proof_blocks_before_reservation_and_evidence_creation(self):
        self.append()
        permit = super().permit("definitions", "definitions")
        before = self.ledger_path.read_bytes()
        with self.ledger() as ledger:
            with self.assertRaises((dp.DemoError, OSError)):
                ledger.reserve(permit)
        self.assertEqual(self.ledger_path.read_bytes(), before)
        self.assertFalse((self.custody / (permit["run_id"] + ".json")).exists())

    def test_wrong_event_binding_missing_closure_and_duplicate_disposition_fail_closed(self):
        for key in ("failed_run_id", "failed_evidence_sha256", "diagnosis_sha256",
                    "expected_previous_record_sha256"):
            altered = {**self.data, key: str(uuid4()) if key.endswith("run_id") else "0" * 64}
            with self.subTest(field=key), self.assertRaises(dp.DemoError):
                self.append(altered)
        self.append()
        with self.assertRaises(dp.DemoError):
            self.append()
        self.assertEqual(self.failed_dml_path.read_bytes(), self.failed_dml_bytes)

    def test_native_trace_omissions_padding_extra_sql_old_mode_and_bad_fingerprint_rejected(self):
        self.append()
        for fault in ("omit", "pad", "extra-sql", "old-mode", "owned-implicit",
                      "fingerprint", "not-closed"):
            proof = deepcopy(self.proof)
            if fault == "omit":
                proof["session_trace"].pop()
            elif fault == "pad":
                proof["session_trace"].extend(deepcopy(proof["session_trace"][-2:]))
            elif fault == "extra-sql":
                proof["session_trace"][14] = captured("execute", "SELECT 1")
            elif fault == "old-mode":
                proof["session_trace"][10]["autocommit"] = False
            elif fault == "owned-implicit":
                proof["session_trace"][16]["rows"][0]["implicit_transactions"] = 1
            elif fault == "fingerprint":
                proof["adapter_sha256"] = "0" * 64
            else:
                proof["client_session_closed"] = False
            self.write(self.proof_path, encode(proof))
            permit = super().permit("definitions", "definitions")
            before = self.ledger_path.read_bytes()
            with self.subTest(fault=fault), self.ledger() as ledger:
                with self.assertRaises(dp.DemoError):
                    ledger.reserve(permit)
            self.assertEqual(self.ledger_path.read_bytes(), before)

    def test_unrelated_pending_write_prevents_disposition_even_with_other_valid_proofs(self):
        with self.ledger() as ledger:
            permit = super().permit("instances", "instances")
            ledger.append("reserve", {
                "permit": permit, "evidence_path": str(self.custody / (permit["run_id"] + ".json")),
                "reserved_at_utc": STAMP})
            ledger.append("intent", {"run_id": permit["run_id"], "operation": "DemoRecord-0",
                                     "at_utc": STAMP})
            self.data["expected_previous_record_sha256"] = ledger.previous
        with self.assertRaises(dp.DemoError) as caught:
            self.append()
        self.assertEqual(caught.exception.code, "target-latched")
