"""§19.7 offline recovery behavior; never read retained live private artifacts.

Real temporary ledger/evidence and dispatched-state sessions are used. Only
the three private-history digest/path bindings and admitted bundle snapshot
are replaced with synthetic equivalents. Separate artifact tests exercise the
unmodified public registry and manifest pins. No DDL or PARSEONLY is sent live.
"""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_population as dp
import demo_population_custody as custody
import demo_population_operator as operator
import demo_population_recovery as recovery
from adapters.demo_population_odbc import COLUMNS
from adapters.operator_initialization_queries import QUERIES
from test_demo_population_operator import (
    OperatorCase, Session, STAMP, TOKEN, encode, projection_oracle, sha,
)


Q14 = dict(zip([k for k, _ in QUERIES["Q14"].columns],
               [0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0], strict=True))


class RecoverySession(Session):
    def observe(self, *args, **kwargs):
        observed = super().observe(*args, **kwargs)
        objects = deepcopy(self.store.objects)
        observed["metadata"] = {"Q5": objects}
        self.trace.append({"kind": "query", "sql_sha256": sha(QUERIES["Q5"].sql.encode()),
                           "rows": objects})
        return observed

    def query(self, sql, parameters=(), maximum=1):
        assert sql == QUERIES["Q14"].sql and parameters == ()
        return [deepcopy(self.store.entry_state)]

    def execute(self, sql, parameters=()):
        assert self.autocommit is True
        self.ddls += 1
        ordinal = self.ddls + 1
        self.store.events.append(("recovery-ddl", ordinal))
        if self.store.before_dispatch:
            self.store.before_dispatch(ordinal)
        if self.store.fail_ddl == ordinal:
            self.acknowledged_failure = self.store.ack_failure
            raise dp.DemoError("sql-failed")
        if ordinal < 5:
            match = re.search(r"CREATE TABLE ontology_i2\.\[?(\w+)\]?", sql)
            assert match, sql
            name = match[1]
            assert name != "DemoExtension" and name not in self.store.tables
            self.store.tables[name] = []
            self.store.schema.append(deepcopy(next(
                t for t in self.store.after_schema if t[0] == "ontology_i2." + name)))
            self.store.schema.sort(key=lambda t: t[0].encode())
            self.store.objects.append({"object_id": max(
                obj["object_id"] for obj in self.store.objects) + 1, "name": name, "type": "U "})
        else:
            assert ordinal == 5 and len(parameters) == 7
            self.store.tables["DemoExtension"].append(
                dict(zip(COLUMNS["DemoExtension"], parameters, strict=True)))
        self.trace.append({"kind": "execute", "sql_sha256": sha(sql.encode()),
                           "started_at_utc": STAMP, "completed_at_utc": STAMP})


class RecoveryCase(OperatorCase):
    def setUp(self):
        super().setUp()
        self.bundle = deepcopy(dp.load_bundle(str(dp.ROOT / dp.RECOVERY_MANIFEST)))
        self.store.schema = deepcopy(self.bundle["manifest"]["before_inventory"])
        self.store.tables = {t[0].split(".")[1]: [] for t in self.store.schema}
        self.store.objects = [
            {"object_id": index + 100, "name": t[0].split(".")[1], "type": "U "}
            for index, t in enumerate(self.store.schema)]
        self.store.entry_state = deepcopy(Q14)
        self.store.before_dispatch = None
        self.in_recovery = False
        self.old_factory = self.store.factory
        self.store.factory = self.factory
        self.enterContext(patch.object(recovery, "now", return_value=STAMP))
        self.recovery_identity = self.enterContext(patch(
            "adapters.operator_sql_preflight._identity", return_value=TOKEN))
        self.enterContext(patch("adapters.operator_initialization.validate_token"))
        failed_permit = super().permit("migrate", "migration")
        failed_permit.update(
            run_id=recovery.FAILED_RUN, manifest_sha256=recovery.OLD_MANIFEST_HASH,
            migration_sha256=recovery.OLD_SQL_HASH)
        old_manifest = self.bundle["artifacts"][dp.ORIGINAL_MANIFEST]
        old_description = json.loads(old_manifest)
        historical_target = deepcopy(self.target)
        if hasattr(self, "historical_window"):
            historical_target["schema_change_window"] = self.historical_window
        failed = {
            "config": self.config, "permit": failed_permit, "target": historical_target,
            "acknowledged_ddl": 1, "outcome": "partial-applied", "code": "partial-ddl",
            "manifests": {"migration": old_manifest.hex()},
            "sessions": [[{"kind": "execute",
                           "sql_sha256": old_description["statements"][0]["sha256"],
                           "started_at_utc": STAMP, "completed_at_utc": STAMP}]],
        }
        with custody.Ledger(self.config, str(self.custody)) as ledger:
            if getattr(self, "seed_initial_inspection", False):
                inspection = super().permit("inspect", "migration")
                inspection_path = ledger.reserve(inspection)
                inspection_hash = ledger.capture(inspection_path, {"synthetic": True})
                ledger.append("outcome", {
                    "run_id": inspection["run_id"], "code": None, "outcome": "inspected",
                    "evidence_path": inspection_path, "evidence_sha256": inspection_hash})
            failed_path = ledger.reserve(failed_permit)
            for operation in ("ddl-1", "ddl-2"):
                for kind in ("intent", "complete"):
                    ledger.append(kind, {"run_id": recovery.FAILED_RUN,
                                         "operation": operation, "at_utc": STAMP})
            failed_hash = ledger.capture(failed_path, failed)
            ledger.append("outcome", {
                "run_id": recovery.FAILED_RUN, "code": "partial-ddl",
                "outcome": "partial-applied", "evidence_path": failed_path,
                "evidence_sha256": failed_hash})
        self.failed_path = Path(failed_path)
        self.failed_bytes = self.failed_path.read_bytes()
        self.original_chain = self.ledger_path.read_bytes()
        retained = {"failed_evidence_sha256": (failed_path, failed_hash)}
        for key in ("diagnosis_sha256", "reconciliation_sha256"):
            path = self.root / (key + ".private.json")
            raw = encode({"synthetic": True, "purpose": key})
            self.write(path, raw)
            retained[key] = (str(path), sha(raw))
        self.enterContext(patch.object(recovery, "RETAINED", retained))
        for key, (_, digest) in retained.items():
            self.bundle["manifest"][key] = digest
        self.bundle["manifests"][dp.RECOVERY_STAGE] = self.bundle["manifest"]
        actual_load = dp.load_bundle
        self.enterContext(patch.object(operator, "load_bundle", side_effect=lambda path:
            self.bundle if path == str(dp.ROOT / dp.RECOVERY_MANIFEST) else actual_load(path)))
        self.enterContext(patch.object(recovery, "load_recovery_bundle", return_value=self.bundle))

    def factory(self, profile, token, *, autocommit, **kwargs):
        if not self.in_recovery:
            return self.old_factory(profile, token, autocommit=autocommit, **kwargs)
        assert token == TOKEN and autocommit is True
        assert not any(not s.closed for s in self.store.sessions)
        session = RecoverySession(self.store, autocommit)
        self.store.sessions.append(session)
        self.store.events.append(("open-recovery", autocommit))
        return session

    def recovery_permit(self, mode="recover-migration"):
        permit = super().permit("migrate" if mode == "recover-migration" else mode, "migration")
        permit.update(mode=mode, stage=dp.RECOVERY_STAGE,
                      manifest_sha256=sha(self.bundle["raw"][dp.RECOVERY_STAGE]),
                      expected_schema_sha256=sha(encode(self.bundle["manifest"][
                          "after_inventory" if mode == "verify" else "before_inventory"])))
        if mode == "recover-migration":
            permit.update(failed_run_id=recovery.FAILED_RUN,
                          expected_ledger_tip_sha256=sha(
                              self.ledger_path.read_bytes().rstrip(b"\n").split(b"\n")[-1]))
            permit.update({key: value[1] for key, value in recovery.RETAINED.items()})
        return permit

    def recover(self, mode="recover-migration", permit=None):
        permit = permit or self.recovery_permit(mode)
        path = self.root / (str(uuid4()) + ".permit.json")
        self.write(path, encode(permit))
        self.in_recovery = True
        try:
            return operator.run(
                enabled=True, mode=mode, manifest_path=str(dp.ROOT / dp.RECOVERY_MANIFEST),
                config_path=str(self.config_path), permit_path=str(path),
                custody_directory=str(self.custody), session_factory=self.store.factory)
        finally:
            self.in_recovery = False

    def success(self):
        response = self.recover()
        self.assertEqual((response["code"], response["outcome"]),
                         (None, "committed-unverified"))
        return response

    def verify_success(self):
        response = self.recover("verify")
        self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
        self.last_verify = response["evidence_sha256"]
        return response

    def ledger(self):
        return custody.Ledger(self.config, str(self.custody), bundle=self.bundle)


class DemoRecoveryTests(RecoveryCase):
    def test_exact_suffix_preserves_failed_history_and_requires_independent_completion(self):
        retained = deepcopy(self.store.objects)
        response = self.success()
        self.assertEqual([e for e in self.store.events if e[0] == "recovery-ddl"],
                         [("recovery-ddl", i) for i in range(2, 6)])
        self.assertTrue(all(obj in self.store.objects for obj in retained))
        self.assertTrue(self.ledger_path.read_bytes().startswith(self.original_chain))
        self.assertEqual(self.failed_path.read_bytes(), self.failed_bytes)
        self.assertEqual(len(self.store.tables), 33)
        self.assertEqual(len(self.store.tables["DemoExtension"]), 1)
        with self.ledger() as ledger:
            states, _ = ledger._states()
            self.assertFalse(states[recovery.FAILED_RUN]["resolved"])
            self.assertEqual(states[recovery.FAILED_RUN]["outcome"]["outcome"], "partial-applied")
            evidence = ledger.evidence(states[response["run_id"]], confirmed_write=True)
            self.assertFalse(evidence["composite_provenance"]["corrected_first_create_executed"])
            self.assertEqual([s["source_ordinal"] for s in
                              evidence["composite_provenance"]["executed_corrected_suffix"]],
                             [2, 3, 4, 5])
            self.assertEqual(evidence["native_parse_coverage"]["status"], "unsupported")
            self.assertIs(evidence["native_parse_coverage"]["execution_fallback"], False)
        self.last_verify = response["evidence_sha256"]
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")
        verified = self.verify_success()
        with self.ledger() as ledger:
            states, _ = ledger._states()
            self.assertTrue(states[recovery.FAILED_RUN]["resolved"])
            self.assertTrue(states[response["run_id"]]["resolved"])
            self.assertTrue(states[verified["run_id"]]["composite_verification"])
            self.assertEqual(len([r for r in ledger.records
                                  if r["kind"] == "recovery-completion"]), 1)
        self.assertEqual(self.invoke("verify", "migration")["outcome"], "verified")
        self.assertEqual(self.invoke("definitions", "definitions")["outcome"], "verified")
        self.assertEqual(self.invoke("verify", "definitions")["outcome"], "verified")
        self.assertEqual(self.failed_path.read_bytes(), self.failed_bytes)

    def test_complete_before_capture_is_durable_before_first_dispatch(self):
        def check(ordinal):
            captures = list(self.custody.glob("*.before.json"))
            self.assertEqual(len(captures), 1)
            before = json.loads(captures[0].read_bytes())
            self.assertEqual(before["observation"]["projection_sha256"],
                             projection_oracle(self.bundle["manifest"]["before_inventory"],
                                               {t[0].split(".")[1]: [] for t in
                                                self.bundle["manifest"]["before_inventory"]}))
            self.assertEqual(before["native_parse_coverage"]["status"], "unsupported")
            coverage = before["native_parse_coverage"]
            self.assertIs(coverage["execution_fallback"], False)
            self.assertEqual(len(coverage["statement_sha256"]), 7)
            raw_sql = self.bundle["artifacts"][dp.SQL]
            self.assertEqual(coverage["statement_sha256"][:4], [
                sha(raw_sql[item["byte_offset"]:item["byte_offset"] + item["byte_length"]])
                for item in self.bundle["manifest"]["statements"]])
        self.store.before_dispatch = check
        self.success()

    def test_wrong_failed_run_private_hash_or_tip_fails_before_credentials(self):
        for key in ("failed_run_id", "failed_evidence_sha256", "diagnosis_sha256",
                    "reconciliation_sha256", "expected_ledger_tip_sha256"):
            with self.subTest(field=key):
                permit = self.recovery_permit()
                permit[key] = str(uuid4()) if key == "failed_run_id" else "0" * 64
                self.assertEqual(self.recover(permit=permit)["code"], "approval-denied")
        self.assertFalse(self.store.events)
        self.recovery_identity.assert_not_called()

    def test_wrong_singleton_payload_hash_never_dispatches_or_consumes_recovery_exception(self):
        permit = self.recovery_permit()
        permit["payload_sha256"] = "0" * 64
        response = self.recover(permit=permit)
        self.assertEqual((response["code"], response["outcome"]),
                         ("approval-denied", "not-applied"))
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))
        self.assertTrue(self.ledger_path.read_bytes().startswith(self.original_chain))
        self.assertEqual(self.failed_path.read_bytes(), self.failed_bytes)
        with self.ledger() as ledger:
            states, _ = ledger._states()
            self.assertFalse(states[recovery.FAILED_RUN]["resolved"])
            if response["run_id"] in states:
                self.assertFalse(states[response["run_id"]]["dispatched"])
                self.assertEqual(states[response["run_id"]]["events"], [])
        self.success()

    def test_intervening_read_append_invalidates_preapproved_recovery_tip(self):
        permit = self.recovery_permit()
        self.assertEqual(self.recover("inspect")["outcome"], "inspected")
        self.assertEqual(self.recover(permit=permit)["code"], "approval-denied")
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))

    def test_each_suffix_failure_stops_and_prohibits_any_second_recovery(self):
        for ordinal in range(2, 6):
            with self.subTest(source_ordinal=ordinal):
                case = RecoveryCase()
                case.setUp()
                try:
                    case.store.fail_ddl = ordinal
                    result = case.recover()
                    self.assertEqual((result["code"], result["outcome"]),
                                     ("partial-ddl", "partial-applied"))
                    self.assertEqual([e for e in case.store.events if e[0] == "recovery-ddl"],
                                     [("recovery-ddl", i) for i in range(2, ordinal + 1)])
                    self.assertEqual(case.recover()["code"], "target-latched")
                    self.assertNotIn(("rollback",), case.store.events)
                    self.assertEqual(case.failed_path.read_bytes(), case.failed_bytes)
                finally:
                    case.doCleanups()

    def test_unknown_suffix_dispatch_never_retries_or_resolves_failure(self):
        self.store.fail_ddl = 3
        self.store.ack_failure = False
        response = self.recover()
        self.assertEqual(response["outcome"], "unknown")
        self.assertEqual(self.recover()["code"], "target-latched")
        self.assertIsNotNone(self.recover("verify")["code"])
        self.assertNotIn(("rollback",), self.store.events)

    def test_wrong_partial_state_or_nonempty_originals_prevents_first_dispatch(self):
        original_schema = deepcopy(self.store.schema)
        original_tables = deepcopy(self.store.tables)
        for fault in ("nonempty-original", "singleton", "extra-demo", "missing-table"):
            with self.subTest(fault=fault):
                self.store.schema = deepcopy(original_schema)
                self.store.tables = deepcopy(original_tables)
                permit = self.recovery_permit()
                if fault == "nonempty-original":
                    self.store.tables["Release"] = [{"unexpected": "row"}]
                elif fault == "singleton":
                    self.store.tables["DemoExtension"] = [{"unexpected": "row"}]
                elif fault == "extra-demo":
                    self.store.tables["DemoRecord"] = []
                else:
                    self.store.schema.pop()
                response = self.recover(permit=permit)
                self.assertIn(response["code"], ("schema-mismatch", "existing-target"))
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))

    def test_intermediate_schema_drift_stops_before_next_dispatch(self):
        def drift(ordinal):
            if ordinal == 2:
                # First statement still executes; next fresh state check fails.
                self.store.schema[0][1][0][3] = True
        self.store.before_dispatch = drift
        response = self.recover()
        self.assertIsNotNone(response["code"])
        self.assertEqual([e for e in self.store.events if e[0] == "recovery-ddl"],
                         [("recovery-ddl", 2)])
        self.assertEqual(self.recover()["code"], "target-latched")

    def test_preserved_physical_object_replacement_is_rejected(self):
        def replace(ordinal):
            if ordinal == 2:
                self.store.objects[0]["object_id"] += 5000
        self.store.before_dispatch = replace
        response = self.recover()
        self.assertEqual((response["code"], response["outcome"]),
                         ("partial-ddl", "partial-applied"))
        self.assertEqual([e for e in self.store.events if e[0] == "recovery-ddl"],
                         [("recovery-ddl", 2)])

    def test_entry_transaction_mismatch_blocks_before_ddl(self):
        self.store.entry_state[next(iter(Q14))] = 1
        response = self.recover()
        self.assertEqual(response["code"], "transaction-unsupported")
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))

    def test_failed_or_missing_durable_before_capture_blocks_dispatch(self):
        with patch.object(custody.Ledger, "checkpoint", side_effect=OSError("synthetic")):
            response = self.recover()
        self.assertIsNotNone(response["code"])
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))
        self.success()
        for path in self.custody.glob("*.before.json"):
            path.unlink()
        self.assertIsNotNone(self.recover("verify")["code"])
        self.last_verify = "0" * 64
        self.assertIsNotNone(self.invoke("definitions", "definitions")["code"])

    def test_missing_failed_evidence_blocks_recovery_before_identity(self):
        self.failed_path.unlink()
        response = self.recover()
        self.assertEqual(response["code"], "custody-invalid")
        self.assertFalse(self.store.events)
        self.recovery_identity.assert_not_called()

    def test_completion_append_failure_keeps_both_attempts_latched(self):
        self.success()
        original_append = custody.Ledger.append
        def fail_completion(ledger, kind, data):
            if kind == "recovery-completion":
                raise OSError("synthetic completion fsync failure")
            return original_append(ledger, kind, data)
        with patch.object(custody.Ledger, "append", fail_completion):
            response = self.recover("verify")
        self.assertEqual(response["code"], "evidence-failed")
        with self.ledger() as ledger:
            states, _ = ledger._states()
            self.assertFalse(states[recovery.FAILED_RUN]["resolved"])
        self.last_verify = response["evidence_sha256"]
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")

    def test_duplicate_recovery_and_completion_fail_closed(self):
        self.success()
        self.assertEqual(self.recover()["code"], "target-latched")
        self.verify_success()
        with self.ledger() as ledger:
            completion = next(r["data"] for r in ledger.records
                              if r["kind"] == "recovery-completion")
            with self.assertRaises(dp.DemoError):
                recovery.validate_completion(ledger, ledger._states()[0], completion)
        self.assertIsNotNone(self.recover("verify")["code"])

    def test_process_death_intent_and_unrelated_latch_are_not_cleared(self):
        # A durable intent without acknowledgement is the process-death oracle.
        # Seed adversarial pre-existing history directly; reserve() must itself
        # refuse creating a new unrelated writer behind the known failed latch.
        with self.ledger() as ledger:
            other = super().permit("migrate", "migration")
            ledger.append("reserve", {
                "permit": other, "evidence_path": str(self.custody / (other["run_id"] + ".json")),
                "reserved_at_utc": STAMP})
            ledger.append("intent", {"run_id": other["run_id"],
                                     "operation": "ddl-1", "at_utc": STAMP})
        self.assertEqual(self.recover()["code"], "target-latched")
        self.assertFalse(self.store.events)

    def test_verify_tampering_is_not_completion(self):
        self.success()
        self.store.tables["DemoExtension"][0]["run_id"] = str(uuid4())
        response = self.recover("verify")
        self.assertEqual(response["code"], "readback-mismatch")
        with self.ledger() as ledger:
            self.assertFalse(any(r["kind"] == "recovery-completion" for r in ledger.records))

    def test_process_death_after_recovery_intent_never_replenishes_exception(self):
        permit = self.recovery_permit()
        with self.ledger() as ledger:
            ledger.reserve(permit)
            ledger.append("intent", {"run_id": permit["run_id"],
                                     "operation": "ddl-2", "at_utc": STAMP})
        self.assertEqual(self.recover()["code"], "target-latched")
        self.assertEqual(self.recover("inspect")["outcome"], "inspected")
        self.assertEqual(self.recover()["code"], "target-latched")
        with self.ledger() as ledger:
            states, _ = ledger._states()
            self.assertEqual(states[permit["run_id"]]["pending"], "ddl-2")
            self.assertIsNone(states[permit["run_id"]]["outcome"])
        self.assertFalse(any(e[0] == "recovery-ddl" for e in self.store.events))

    def test_lost_recovery_evidence_blocks_independent_completion(self):
        response = self.success()
        path = self.custody / (response["run_id"] + ".json")
        path.unlink()
        self.assertIsNotNone(self.recover("verify")["code"])
        with self.ledger() as ledger:
            self.assertFalse(any(r["kind"] == "recovery-completion" for r in ledger.records))
        self.last_verify = response["evidence_sha256"]
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")

    def test_evidence_loss_after_completion_fails_closed_instead_of_trusting_event(self):
        self.success()
        response = self.verify_success()
        (self.custody / (response["run_id"] + ".json")).unlink()
        result = self.invoke("definitions", "definitions")
        self.assertIsNotNone(result["code"])
        self.assertEqual(self.store.tables["DemoCatalog"], [])
        self.assertEqual(self.failed_path.read_bytes(), self.failed_bytes)

    def test_failed_attempt_must_still_fit_its_original_historical_anchor_window(self):
        case = RecoveryCase()
        case.historical_window = {
            "not_before_utc": "2026-12-16T11:00:00.000000Z",
            "expires_utc": "2026-12-16T11:30:00.000000Z", "reference": "synthetic-old-window"}
        case.setUp()
        try:
            response = case.recover()
            self.assertEqual(response["code"], "custody-invalid")
            self.assertFalse(case.store.events)
            case.recovery_identity.assert_not_called()
        finally:
            case.doCleanups()

    def test_permit_expiry_between_suffix_slices_stops_remaining_dispatch(self):
        clock = self.enterContext(patch.object(custody, "now", return_value=STAMP))
        def expire(ordinal):
            if ordinal == 2:
                clock.return_value = "2026-12-16T15:00:00.000000Z"
        self.store.before_dispatch = expire
        response = self.recover()
        self.assertEqual((response["code"], response["outcome"]),
                         ("partial-ddl", "partial-applied"))
        self.assertEqual([e for e in self.store.events if e[0] == "recovery-ddl"],
                         [("recovery-ddl", 2)])


class DemoRecoveryArtifactTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("offline recovery artifact")))

    def test_pinned_public_recovery_maps_only_corrected_suffix_and_preserves_old_bytes(self):
        bundle = dp.load_bundle(str(dp.ROOT / dp.RECOVERY_MANIFEST))
        manifest = bundle["manifest"]
        corrected = bundle["manifests"]["migration"]
        self.assertEqual([s["ordinal"] for s in manifest["statements"]], [1, 2, 3, 4])
        self.assertEqual([s["source_ordinal"] for s in manifest["statements"]], [2, 3, 4, 5])
        self.assertEqual([s["table"] for s in manifest["statements"]],
                         ["DemoImportReceipt", "DemoCatalog", "DemoRecord", "DemoExtension"])
        self.assertEqual(manifest["after_inventory"], corrected["after_inventory"])
        self.assertEqual(len(manifest["before_inventory"]), 30)
        self.assertEqual(sha(bundle["artifacts"][dp.ORIGINAL_SQL]), recovery.OLD_SQL_HASH)
        self.assertEqual(sha(bundle["artifacts"][dp.ORIGINAL_MANIFEST]), recovery.OLD_MANIFEST_HASH)
        self.assertNotEqual(sha(bundle["artifacts"][dp.SQL]), recovery.OLD_SQL_HASH)
        raw = bundle["artifacts"][dp.SQL]
        for item in manifest["statements"]:
            chunk = raw[item["byte_offset"]:item["byte_offset"] + item["byte_length"]]
            self.assertEqual(sha(chunk), item["sha256"])
            self.assertEqual(item["sha256"], corrected["statements"][item["source_ordinal"] - 1]["sha256"])

    def test_recovery_manifest_validate_is_offline_and_wrong_modes_fail(self):
        with patch.object(operator, "load_inputs", side_effect=AssertionError("private access")):
            self.assertEqual(operator.run(
                enabled=True, mode="validate",
                manifest_path=str(dp.ROOT / dp.RECOVERY_MANIFEST))["outcome"], "validated")
            for mode in ("migrate", "definitions", "instances"):
                response = operator.run(enabled=True, mode=mode,
                    manifest_path=str(dp.ROOT / dp.RECOVERY_MANIFEST),
                    config_path="synthetic", permit_path="synthetic", custody_directory="synthetic")
                self.assertEqual(response["code"], "request-invalid")


class DemoRecoveryWindowTests(unittest.TestCase):
    """Closed exception gate uses public contract hashes, no private files."""

    def setUp(self):
        self.enterContext(patch.object(custody, "now", return_value=STAMP))
        self.target = {"schema_change_window": {
            "not_before_utc": "2026-12-16T11:00:00.000000Z",
            "expires_utc": "2026-12-16T11:30:00.000000Z", "reference": "historical-only"}}

    def permit(self, mode="recover-migration", stage="migration-recovery"):
        from demo_population_registry import MANIFEST_SHA256
        return {
            "config_sha256": "6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b",
            "target_evidence_sha256":
                "1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09",
            "mode": mode, "stage": stage, "manifest_sha256": MANIFEST_SHA256[stage],
            "not_before_utc": "2026-12-16T12:59:00.000000Z",
            "expires_utc": "2026-12-16T13:20:00.000000Z",
        }

    def test_only_exact_closed_modes_and_manifests_allow_expired_historical_anchor(self):
        for stage, modes in (
            ("migration-recovery", ("inspect", "recover-migration", "verify")),
            ("definitions", ("inspect", "definitions", "verify")),
            ("instances", ("inspect", "instances", "verify")),
        ):
            for mode in modes:
                with self.subTest(stage=stage, mode=mode):
                    custody.check_window(self.permit(mode, stage), self.target, remaining=180)

    def test_wrong_binding_manifest_target_or_mode_cannot_use_window_exception(self):
        for delta in (
            {"config_sha256": "0" * 64}, {"target_evidence_sha256": "0" * 64},
            {"manifest_sha256": "0" * 64}, {"mode": "migrate"},
            {"stage": "migration", "mode": "inspect"}, {"stage": "unregistered"},
            {"mode": "instances"},
        ):
            with self.subTest(delta=delta), self.assertRaises(dp.DemoError) as caught:
                custody.check_window({**self.permit(), **delta}, self.target, remaining=180)
            self.assertEqual(caught.exception.code, "approval-denied")

    def test_fresh_permit_requires_ordered_finite_30_minute_bounds_and_entry_budget(self):
        exact = {**self.permit(), "expires_utc": "2026-12-16T13:29:00.000000Z"}
        custody.check_window(exact, self.target, remaining=180)
        custody.check_window({**self.permit(), "expires_utc": "2026-12-16T13:03:00.000000Z"},
                             self.target, remaining=180)
        for delta in (
            {"expires_utc": "2026-12-16T13:29:00.000001Z"},
            {"expires_utc": "2026-12-16T13:02:59.999999Z"},
            {"not_before_utc": STAMP, "expires_utc": STAMP},
            {"not_before_utc": "2026-12-16T13:00:00.000001Z"},
            {"expires_utc": "2026-12-16T12:59:00.000000Z"},
            {"expires_utc": "2026-12-16T13:20:00Z"},
        ):
            with self.subTest(delta=delta), self.assertRaises(dp.DemoError):
                custody.check_window({**self.permit(), **delta}, self.target, remaining=180)

    def test_anchor_timestamps_remain_canonical_and_ordered(self):
        for bounds in (
            (STAMP, STAMP), ("2026-12-16T14:00:00.000000Z", STAMP),
            ("2026-12-16T11:00:00Z", "2026-12-16T11:30:00.000000Z"),
        ):
            target = {"schema_change_window": {
                "not_before_utc": bounds[0], "expires_utc": bounds[1], "reference": "invalid"}}
            with self.subTest(bounds=bounds), self.assertRaises(dp.DemoError):
                custody.check_window(self.permit(), target, remaining=180)

    def test_current_permit_is_rechecked_after_entry_not_replaced_by_general_authorization(self):
        permit = self.permit()
        custody.check_window(permit, self.target, remaining=180)
        with patch.object(custody, "now", return_value="2026-12-16T13:20:00.000001Z"):
            with self.assertRaises(dp.DemoError) as caught:
                custody.check_window(permit, self.target)
        self.assertEqual(caught.exception.code, "approval-denied")
