"""Independent offline operator behavior with real temporary custody/ledger.

The session fake stores only dispatched rows; it does not return the loader's
expected state. This is not SQL syntax, isolation, permissions or live proof.
"""

from copy import deepcopy
import base64
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_population as dp
import demo_population_custody as custody
import demo_population_operator as operator
import operator_demo_population as cli
from adapters.demo_population_odbc import COLUMNS
from adapters.demo_population_odbc import Odbc, READS
from adapters.operator_initialization import validate_token as actual_validate_token
from adapters.operator_sql_preflight import _identity as actual_identity


STAMP = "2026-12-16T13:00:00.000000Z"
START = "2026-12-16T12:59:00.000000Z"
END = "2026-12-16T14:00:00.000000Z"
TOKEN = "SYNTHETIC-TOKEN-MUST-NOT-BE-RETAINED"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def projection_oracle(schema, tables):
    tables = deepcopy(tables)
    roles = {r["import_id"]: r["checkpoint"]
             for r in tables.get("DemoImportReceipt", [])}
    keys = {"DemoExtension": ["extension_id"], "DemoImportReceipt": ["import_id"],
            "DemoCatalog": ["catalog_id", "catalog_version"],
            "DemoRecord": ["catalog_id", "catalog_version", "record_id"]}
    result = []
    for name in sorted(tables):
        for row in tables[name]:
            if name in ("DemoExtension", "DemoImportReceipt"):
                for field in ("run_id", "installed_at_utc", "recorded_at_utc"):
                    row.pop(field, None)
            if "import_id" in row:
                row["import_id"] = roles[row["import_id"]]
        rows = sorted(tables[name], key=lambda r: encode([r[k] for k in keys[name]]))
        result.append({"name": "ontology_i2." + name, "count": len(rows), "rows": rows})
    return sha(encode({"format": "i2-draft-demo-state-v1",
                       "schema": schema, "tables": result}))


class Store:
    def __init__(self, schema):
        self.schema = deepcopy(schema)
        self.tables = {t[0].split(".")[1]: [] for t in schema}
        self.sessions = []
        self.events = []
        self.fail_ddl = None
        self.ack_failure = True
        self.fail_insert = None
        self.fail_commit = False
        self.fail_rollback = False
        self.fail_close = False
        self.insert_exception = None
        self.readback_hook = None

    def factory(self, profile, token, *, autocommit, **kwargs):
        assert token == TOKEN
        assert not any(not s.closed for s in self.sessions), "overlapping SQL sessions"
        session = Session(self, autocommit)
        self.sessions.append(session)
        self.events.append(("open", autocommit))
        return session


class Session:
    def __init__(self, store, autocommit):
        self.store = store
        self.autocommit = autocommit
        self.closed = False
        self.trace = []
        self.staged = None
        self.acknowledged_failure = False
        self.ddls = 0

    def begin(self):
        assert self.autocommit is False
        self.staged = deepcopy(self.store.tables)
        self.store.events.append(("begin",))

    def observe(self, *args, **kwargs):
        tables = deepcopy(self.staged if self.staged is not None else self.store.tables)
        result = {"schema": deepcopy(self.store.schema), "tables": tables}
        for table in result["schema"]:
            for column in table[1]:
                if column[2] == "$database":
                    column[2] = args[1]["database_collation"]
        if self.store.readback_hook:
            self.store.readback_hook(result, self)
        self.store.events.append(("observe", self.autocommit))
        return result

    def execute(self, sql, parameters=()):
        assert self.autocommit is True
        self.ddls += 1
        self.store.events.append(("ddl", self.ddls))
        if self.store.fail_ddl == self.ddls:
            self.acknowledged_failure = self.store.ack_failure
            raise dp.DemoError("sql-failed")
        if self.ddls <= 4:
            name = re.search(r"CREATE TABLE ontology_i2\.(\w+)", sql)
            if name is None:
                name = re.search(r"CREATE TABLE ontology_i2\.\[(\w+)\]", sql)
            assert name, sql
            name = name[1]
            assert name not in self.store.tables
            self.store.tables[name] = []
            self.store.schema.append(deepcopy(next(
                t for t in self.store.after_schema if t[0] == "ontology_i2." + name)))
            self.store.schema.sort(key=lambda t: t[0].encode())
        else:
            assert self.ddls == 5 and len(parameters) == 7
            self.store.tables["DemoExtension"].append(
                dict(zip(COLUMNS["DemoExtension"], parameters, strict=True)))

    def insert(self, table, row):
        assert self.autocommit is False and self.staged is not None
        self.store.events.append(("insert", table, row.get("record_id")))
        if self.store.insert_exception is not None:
            raise self.store.insert_exception
        if self.store.fail_insert == (table, row.get("record_id")):
            raise dp.DemoError("sql-failed")
        self.staged[table].append(deepcopy(row))

    def commit(self):
        self.store.events.append(("commit",))
        # Model a server commit followed by a lost acknowledgement.
        self.store.tables = self.staged
        self.staged = None
        if self.store.fail_commit:
            raise TimeoutError("synthetic private diagnostic")

    def rollback(self):
        self.store.events.append(("rollback",))
        if self.store.fail_rollback:
            raise RuntimeError("synthetic private diagnostic")
        self.staged = None

    def close(self):
        self.closed = True
        self.store.events.append(("close",))
        if self.store.fail_close:
            raise dp.DemoError("cleanup-failed")


class OperatorCase(unittest.TestCase):
    def setUp(self):
        for name in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                     "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(name, side_effect=AssertionError("offline only: " + name)))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.root.chmod(0o700)
        self.enterContext(patch.object(custody, "PRIVATE_ROOTS", (self.root,)))
        self.enterContext(patch.object(custody, "now", return_value=STAMP))
        self.enterContext(patch.object(operator, "now", return_value=STAMP))
        self.identity = self.enterContext(patch.object(operator, "_identity", return_value=TOKEN))
        self.token_check = self.enterContext(patch.object(operator, "validate_token"))
        self.bundles = {s: dp.load_bundle(str(dp.ROOT / path))
                        for s, path in dp.MANIFESTS.items()}
        migration = self.bundles["migration"]["manifest"]
        self.store = Store(migration["before_inventory"])
        self.store.after_schema = deepcopy(migration["after_inventory"])
        self.profile = {
            "host": "synthetic.high-database.fabric.microsoft.us",
            "database": "SyntheticDatabase", "authority": "https://login.microsoftonline.us",
            "scope": "https://database.usgovcloudapi.net/.default",
            "encrypt": True, "trust_server_certificate": False, "hostname_validation": True,
        }
        genesis = {"format": "i2-draft-demo-ledger-v1", "ledger_id": str(uuid4()),
                   "profile_sha256": sha(encode(self.profile))}
        self.ledger_path = self.root / "ledger.jsonl"
        self.write(self.ledger_path, encode(genesis) + b"\n")
        common = {
            "expected_tenant_id": "aaaaaaaa-1111-4111-8111-111111111111",
            "expected_subscription_id": "bbbbbbbb-2222-4222-8222-222222222222",
            "expected_operator_oid": "cccccccc-3333-4333-8333-333333333333",
            "ledger_path": str(self.ledger_path), "ledger_id": genesis["ledger_id"],
            "ledger_genesis_sha256": sha(encode(genesis)),
        }
        self.target = {
            **common, "format": "i2-draft-demo-target-v1", "profile": self.profile,
            "display_database": "ontology_catalog", "workspace_name": "ontology",
            "physical_mapping_verified": True,
            "base_schema_sha256": migration["base_schema_sha256"],
            "database_collation": "SQL_Latin1_General_CP1_CI_AS",
            "schema_change_window": {"not_before_utc": START, "expires_utc": END,
                                     "reference": "synthetic-window"},
            "approval_reference": "synthetic-target-approval",
        }
        self.target_path = self.root / "target.json"
        self.write(self.target_path, encode(self.target))
        self.config = {
            **common, "profile": self.profile, "expected_sql_principal": "synthetic-operator",
            "target_evidence_path": str(self.target_path),
            "target_evidence_sha256": sha(encode(self.target)),
        }
        self.config_path = self.root / "config.json"
        self.write(self.config_path, encode(self.config))
        self.custody = self.root / "evidence"
        self.custody.mkdir(mode=0o700)
        self.last_verify = None

    def write(self, path, raw):
        path.write_bytes(raw)
        path.chmod(0o600)

    def additions(self, stage, permit):
        bundle = self.bundles[stage]
        migration = bundle["manifests"]["migration"]
        if stage == "migration":
            return {"DemoExtension": [{
                "extension_id": "i2-draft-demo-1",
                "migration_sha256": migration["sql_sha256"],
                "manifest_sha256": sha(bundle["raw"]["migration"]),
                "base_schema_sha256": migration["base_schema_sha256"],
                "run_id": permit["run_id"], "installed_at_utc": STAMP,
                "operator_reference": permit["operator_reference"],
            }]}
        manifest = bundle["manifest"]
        receipt = {
            "import_id": permit["import_id"], "extension_id": "i2-draft-demo-1",
            "checkpoint": stage, "run_id": permit["run_id"],
            "manifest_bytes": bundle["raw"][stage].hex(),
            "manifest_sha256": sha(bundle["raw"][stage]),
            "payload_sha256": manifest["payload_sha256"],
            "catalog_sha256": manifest["catalog_sha256"],
            "row_count": 1 if stage == "definitions" else 6,
            "recorded_at_utc": STAMP, "operator_reference": permit["operator_reference"],
        }
        prefix = {"catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
                  "import_id": permit["import_id"]}
        if stage == "definitions":
            raw = bundle["artifacts"][dp.CATALOG]
            encoded = encode(json.loads(raw))
            return {"DemoImportReceipt": [receipt], "DemoCatalog": [{
                **prefix, "status": "draft", "raw_bytes": raw.hex(),
                "raw_sha256": sha(raw), "canonical_bytes": encoded.hex(),
                "canonical_sha256": sha(encoded),
                "schema_sha256": sha(bundle["artifacts"][dp.SCHEMA]),
                "validator_sha256": sha(bundle["artifacts"][dp.VALIDATOR]),
            }]}
        return {"DemoImportReceipt": [receipt], "DemoRecord": [{
            **prefix, "record_id": d["record_id"], "record_kind": d["kind"],
            "definition_id": d["definition_id"], "evidence_kind": d["evidence_kind"],
            "source_id": d["source_id"], "as_of_date": d["as_of_date"],
            "key_bytes": encode(d["key"]).hex(), "key_sha256": sha(encode(d["key"])),
            "record_bytes": encode(d).hex(), "record_sha256": sha(encode(d)),
        } for d in manifest["records"]]}

    def permit(self, mode, stage):
        bundle = self.bundles[stage]
        migration = bundle["manifests"]["migration"]
        permit = {
            "permit_id": str(uuid4()), "run_id": str(uuid4()), "mode": mode, "stage": stage,
            "config_sha256": sha(self.config_path.read_bytes()),
            "expected_operator_oid": self.config["expected_operator_oid"],
            "operator_reference": "synthetic-operator",
            "target_evidence_sha256": self.config["target_evidence_sha256"],
            "expected_schema_sha256": migration[
                "base_schema_sha256" if stage == "migration" and mode != "verify"
                else "after_schema_sha256"],
            "ledger_id": self.config["ledger_id"],
            "ledger_genesis_sha256": self.config["ledger_genesis_sha256"],
            "manifest_sha256": sha(bundle["raw"][stage]),
            "not_before_utc": START, "expires_utc": END, "max_attempts": 1,
            "approval_reference": "synthetic-approval",
        }
        before = projection_oracle(self.store.schema, self.store.tables)
        if mode in ("inspect", "verify"):
            permit["expected_observed_projection_sha256"] = before
        else:
            permit.update({
                "migration_sha256": migration["sql_sha256"], "import_id":
                    None if stage == "migration" else str(uuid4()),
                "prior_verification_evidence_sha256": self.last_verify,
                "expected_before_projection_sha256": before,
            })
            added = self.additions(stage, permit)
            if stage == "migration":
                singleton = added["DemoExtension"][0]
                permit["payload_sha256"] = sha(encode({
                    k: v for k, v in singleton.items()
                    if k not in ("run_id", "installed_at_utc")}))
            else:
                permit["payload_sha256"] = bundle["manifest"]["payload_sha256"]
            after = deepcopy(self.store.tables)
            for name in dp.TABLES:
                after.setdefault(name, [])
            for name, rows in added.items():
                after[name].extend(rows)
            permit["expected_after_projection_sha256"] = projection_oracle(
                self.store.after_schema, after)
        return permit

    def invoke(self, mode, stage, permit=None, **options):
        permit = permit or self.permit(mode, stage)
        path = self.root / (str(uuid4()) + ".permit.json")
        self.write(path, encode(permit))
        return operator.run(
            enabled=True, mode=mode, manifest_path=str(dp.ROOT / dp.MANIFESTS[stage]),
            config_path=str(self.config_path), permit_path=str(path),
            custody_directory=str(self.custody), session_factory=self.store.factory, **options)

    def advance(self, through):
        for stage in dp.STAGES[:dp.STAGES.index(through) + 1]:
            inspection = self.invoke("inspect", stage)
            self.assertEqual((inspection["code"], inspection["outcome"]), (None, "inspected"))
            mode = "migrate" if stage == "migration" else stage
            response = self.invoke(mode, stage)
            self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
            response = self.invoke("verify", stage)
            self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
            self.last_verify = response["evidence_sha256"]


class DemoOperatorTests(OperatorCase):
    def test_uppercase_sql_uuid_transport_survives_migration_and_independent_verify(self):
        traces = []

        class Cursor:
            messages = []

            def __init__(self, rows):
                self.rows = rows
                self.description = [(key,) for key in rows[0]]

            def execute(self, *_):
                pass

            def fetchmany(self, maximum):
                return [tuple(row.values()) for row in self.rows][:maximum]

            def nextset(self):
                return None

        def uppercase_transport(observed, session):
            for name in dp.TABLES:
                rows = observed["tables"].get(name, [])
                if not rows:
                    continue
                wire = [{k: v.upper() if k in ("run_id", "import_id") else v
                         for k, v in row.items()} for row in rows]
                adapter = Odbc.__new__(Odbc)
                adapter.deadline = time.monotonic() + 30
                adapter.trace = []
                adapter.cursor = Cursor(wire)
                observed["tables"][name] = adapter.query(READS[name], (), 6)
                traces.extend(adapter.trace)

        self.store.readback_hook = uppercase_transport
        # Deliberately contains a-f; digit-only UUID fixtures miss this SQL bug.
        permit = self.permit("migrate", "migration")
        permit["run_id"] = "abcdefab-cdef-4abc-8def-abcdefabcdef"
        response = self.invoke("migrate", "migration", permit)
        self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
        response = self.invoke("verify", "migration")
        self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
        self.last_verify = response["evidence_sha256"]
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]), (None, "verified"))
        self.assertEqual(self.invoke("verify", "definitions")["outcome"], "verified")
        self.assertTrue(any(row.get("run_id") == permit["run_id"].upper()
                            for trace in traces for row in trace["rows"]))

    def test_full_sequence_commits_exact_rows_then_independent_verify(self):
        self.advance("instances")
        tables = self.store.tables
        self.assertEqual({name: len(tables[name]) for name in dp.TABLES},
                         {"DemoExtension": 1, "DemoImportReceipt": 2,
                          "DemoCatalog": 1, "DemoRecord": 6})
        self.assertEqual(len([name for name in tables if name not in dp.TABLES]), 29)
        self.assertTrue(all(not rows for name, rows in tables.items() if name not in dp.TABLES))
        records = {r["record_id"]: json.loads(bytes.fromhex(r["record_bytes"]))
                   for r in tables["DemoRecord"]}
        self.assertEqual(records["requires"]["payload"]["bom-quantity"], 2)
        self.assertEqual(sum(len(d["endpoints"]) for d in records.values()), 4)
        self.assertEqual(sum(len(d["input_links"]) for d in records.values()), 5)
        self.assertEqual({d["as_of_date"] for d in records.values()}, {"2026-12-01"})
        self.assertEqual({d["kind"] for d in records.values()},
                         {"entity", "relationship", "evidence"})
        # Each DML receipt and its complete payload precede the same commit.
        events = self.store.events
        self.assertEqual(events.count(("commit",)), 2)
        self.assertEqual(events.count(("rollback",)), 0)
        for path in self.custody.iterdir():
            self.assertNotIn(TOKEN.encode(), path.read_bytes())
        self.assertTrue(all(s.closed for s in self.store.sessions))

    def test_disabled_and_invalid_mode_matrix_stop_before_identity(self):
        with patch.object(operator, "load_bundle", side_effect=AssertionError("no file reads")):
            for enabled in (False, None, 1, "true"):
                self.assertEqual(operator.run(enabled=enabled)["code"], "disabled")
        for stage in dp.STAGES:
            for mode in ("migrate", "definitions", "instances"):
                if mode == ("migrate" if stage == "migration" else stage):
                    continue
                response = self.invoke(mode, stage)
                self.assertEqual(response["code"], "request-invalid")
        for mode in ("inspect", "verify", "migrate", "definitions", "instances"):
            response = operator.run(enabled=True, mode=mode,
                                    manifest_path=str(dp.ROOT / dp.MANIFESTS["migration"]))
            self.assertEqual(response["code"], "request-invalid")
        self.identity.assert_not_called()
        self.assertFalse(self.store.events)

    def test_cli_duplicate_unknown_and_private_validate_arguments_are_redacted(self):
        secret = "SYNTHETIC-PRIVATE-ARGUMENT"
        cases = [
            ["--config", secret],
            ["--allow-demo-population", "--mode=validate", "--mode=verify"],
            ["--allow-demo-population", "--sql", secret],
            ["--allow-demo-population", "--mode=validate", "--manifest", secret,
             "--config", secret],
        ]
        for args in cases:
            with self.subTest(args=args), patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(cli.main(args), 1)
                self.assertNotIn(secret, out.getvalue())
                self.assertIn(json.loads(out.getvalue())["code"], ("disabled", "request-invalid"))
        self.identity.assert_not_called()

    def test_original_nonempty_or_existing_partial_extension_blocks_without_ddl(self):
        permit = self.permit("migrate", "migration")
        self.store.tables["Release"].append({"unexpected": "must-not-be-seeded"})
        response = self.invoke("migrate", "migration", permit)
        self.assertNotEqual(response["code"], None)
        self.assertFalse(any(e[0] == "ddl" for e in self.store.events))
        self.store.tables["Release"].clear()
        self.store.tables["DemoExtension"] = []
        response = self.invoke("migrate", "migration")
        self.assertEqual(response["code"], "existing-target")
        self.assertFalse(any(e[0] == "ddl" for e in self.store.events))

    def test_ddl_failure_at_each_slice_stops_and_latches_all_new_writes(self):
        # Subfixtures use their own ledger; no permit or durable state is reset.
        for ordinal in range(1, 6):
            with self.subTest(slice=ordinal):
                case = OperatorCase()
                case.setUp()
                try:
                    case.store.fail_ddl = ordinal
                    response = case.invoke("migrate", "migration")
                    expected = ("not-applied", "sql-failed") if ordinal == 1 else (
                        "partial-applied", "partial-ddl")
                    self.assertEqual((response["outcome"], response["code"]), expected)
                    self.assertEqual([e for e in case.store.events if e[0] == "ddl"],
                                     [("ddl", i) for i in range(1, ordinal + 1)])
                    self.assertNotIn(("rollback",), case.store.events)
                    if ordinal > 1:
                        later = case.invoke("migrate", "migration")
                        self.assertEqual(later["code"], "target-latched")
                finally:
                    case.doCleanups()

    def test_unacknowledged_ddl_unknown_latches_across_evidence_directories(self):
        self.store.fail_ddl = 1
        self.store.ack_failure = False
        response = self.invoke("migrate", "migration")
        self.assertEqual(response["outcome"], "unknown")
        self.custody = self.root / "other-evidence"
        self.custody.mkdir(mode=0o700)
        self.assertEqual(self.invoke("migrate", "migration")["code"], "target-latched")
        self.assertEqual(len([e for e in self.store.events if e[0] == "ddl"]), 1)
        # Read-only reconciliation can run but cannot clear the write latch.
        self.assertEqual(self.invoke("inspect", "migration")["outcome"], "inspected")
        self.assertEqual(self.invoke("migrate", "migration")["code"], "target-latched")

    def test_each_instance_insert_failure_rolls_back_receipt_and_all_records(self):
        self.advance("definitions")
        original = deepcopy(self.store.tables)
        for role in ("supplier", "part", "program", "supplies", "requires", "direct-dependency"):
            with self.subTest(role=role):
                self.store.fail_insert = ("DemoRecord", role)
                response = self.invoke("instances", "instances")
                self.assertEqual((response["code"], response["outcome"]),
                                 ("sql-failed", "rolled-back"))
                self.assertEqual(self.store.tables, original)
        self.assertEqual(self.store.events.count(("rollback",)), 6)

    def test_definition_insert_failure_rolls_back_its_receipt(self):
        self.advance("migration")
        before = deepcopy(self.store.tables)
        self.store.fail_insert = ("DemoCatalog", None)
        response = self.invoke("definitions", "definitions")
        self.assertEqual(response["outcome"], "rolled-back")
        self.assertEqual(self.store.tables, before)

    def test_lost_commit_ack_is_unknown_never_rollback_or_retry(self):
        self.advance("migration")
        self.store.fail_commit = True
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]), ("commit-unknown", "unknown"))
        self.assertEqual(len(self.store.tables["DemoCatalog"]), 1)
        self.assertNotIn(("rollback",), self.store.events)
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")
        self.assertEqual(self.store.events.count(("commit",)), 1)

    def test_failed_rollback_is_unknown_and_latches_target(self):
        self.advance("migration")
        self.store.fail_insert = ("DemoCatalog", None)
        self.store.fail_rollback = True
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]),
                         ("rollback-unconfirmed", "unknown"))
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")

    def test_independent_verify_rejects_payload_dynamic_and_predecessor_evidence_tampering(self):
        self.advance("instances")
        original = deepcopy(self.store.tables)
        for field, value in (("record_sha256", "0" * 64), ("key_bytes", "00")):
            with self.subTest(field=field):
                self.store.tables = deepcopy(original)
                self.store.tables["DemoRecord"][0][field] = value
                self.assertEqual(self.invoke("verify", "instances")["code"], "readback-mismatch")
        self.store.tables = deepcopy(original)
        self.store.tables["DemoExtension"][0]["run_id"] = str(uuid4())
        self.assertEqual(self.invoke("verify", "instances")["code"], "readback-mismatch")
        self.store.tables = deepcopy(original)
        self.store.tables["DemoImportReceipt"][0]["recorded_at_utc"] = START
        self.assertEqual(self.invoke("verify", "instances")["code"], "readback-mismatch")
        self.store.tables = deepcopy(original)
        with custody.Ledger(self.config, str(self.custody)) as ledger:
            state, _ = ledger.completed_write("migration")
            path = Path(state["outcome"]["evidence_path"])
        self.write(path, path.read_bytes() + b" ")
        self.assertEqual(self.invoke("verify", "instances")["code"], "readback-mismatch")

    def test_exact_stage_verify_rejects_later_stage_and_never_writes(self):
        self.advance("definitions")
        before = deepcopy(self.store.tables)
        count = len(self.store.events)
        response = self.invoke("verify", "migration")
        self.assertEqual(response["code"], "readback-mismatch")
        self.assertEqual(self.store.tables, before)
        self.assertFalse(any(e[0] in ("insert", "ddl", "commit")
                             for e in self.store.events[count:]))

    def test_consumed_ids_and_exclusive_lock_hold_across_evidence_directories(self):
        permit = self.permit("inspect", "migration")
        self.assertEqual(self.invoke("inspect", "migration", permit)["outcome"], "inspected")
        self.custody = self.root / "another-evidence"
        self.custody.mkdir(mode=0o700)
        self.assertEqual(self.invoke("inspect", "migration", permit)["code"], "attempt-consumed")
        for key in ("run_id", "permit_id"):
            other = self.permit("inspect", "migration")
            other[key] = permit[key]
            self.assertEqual(self.invoke("inspect", "migration", other)["code"], "attempt-consumed")
        with custody.Ledger(self.config, str(self.custody)):
            self.assertEqual(self.invoke("inspect", "migration")["code"], "attempt-consumed")

    def test_identity_failure_still_consumes_attempt_before_any_sql(self):
        permit = self.permit("migrate", "migration")
        self.identity.side_effect = RuntimeError("private identity diagnostic")
        response = self.invoke("migrate", "migration", permit)
        self.assertEqual(response["code"], "identity-denied")
        self.assertEqual(self.invoke("migrate", "migration", permit)["code"], "attempt-consumed")
        self.assertFalse(self.store.events)
        self.assertNotIn("private identity diagnostic", json.dumps(response))

    def test_real_identity_validation_rejects_wrong_cloud_tenant_operator_and_token(self):
        self.identity.side_effect = actual_identity
        self.token_check.side_effect = actual_validate_token
        tenant = self.config["expected_tenant_id"]
        account = {"environmentName": "AzureUSGovernment", "tenantId": tenant,
                   "id": self.config["expected_subscription_id"], "user": {"type": "user"}}
        instant = int(datetime.fromisoformat(STAMP.replace("Z", "+00:00")).timestamp())
        claims = {"tid": tenant, "oid": self.config["expected_operator_oid"],
                  "aud": "https://database.usgovcloudapi.net/",
                  "iss": f"https://login.microsoftonline.us/{tenant}/v2.0",
                  "nbf": instant - 60, "exp": instant + 3600}
        cases = [
            ("cloud", {"environmentName": "AzureCloud"}, {}),
            ("account-tenant", {"tenantId": str(uuid4())}, {}),
            ("subscription", {"id": str(uuid4())}, {}),
            ("service-account", {"user": {"type": "servicePrincipal"}}, {}),
            ("operator", {}, {"oid": str(uuid4())}),
            ("token-tenant", {}, {"tid": str(uuid4())}),
            ("audience", {}, {"aud": "https://database.windows.net/"}),
            ("issuer", {}, {"iss": f"https://login.microsoftonline.com/{tenant}/v2.0"}),
            ("expired", {}, {"exp": instant - 1}),
            ("application-token", {}, {"idtyp": "app"}),
        ]
        for fault, account_delta, token_delta in cases:
            with self.subTest(fault=fault):
                payload = base64.urlsafe_b64encode(encode({**claims, **token_delta})).rstrip(b"=")
                token = "e30." + payload.decode() + ".c3ludGhldGlj"
                response = {
                    "tenant": tenant, "subscription": self.config["expected_subscription_id"],
                    "tokenType": "Bearer", "accessToken": token,
                }
                runner = Mock(side_effect=[encode({**account, **account_delta}), encode(response)])
                result = self.invoke("inspect", "migration", cli_runner=runner)
                self.assertEqual(result["code"], "identity-denied")
                self.assertTrue(all(call.args[0][:2] == ("az", "account")
                                    for call in runner.call_args_list))
        self.assertFalse(self.store.events)

    def test_projection_excludes_runtime_ids_but_verify_still_binds_them(self):
        self.advance("definitions")
        observed = deepcopy(self.store.tables)
        changed = deepcopy(observed)
        changed["DemoExtension"][0]["run_id"] = str(uuid4())
        receipt = changed["DemoImportReceipt"][0]
        receipt["run_id"] = str(uuid4())
        receipt["recorded_at_utc"] = START
        receipt["import_id"] = str(uuid4())
        changed["DemoCatalog"][0]["import_id"] = receipt["import_id"]
        self.assertEqual(dp.digest(dp.projection(self.store.schema, observed)),
                         dp.digest(dp.projection(self.store.schema, changed)))
        self.assertEqual(dp.digest(dp.projection(self.store.schema, observed)),
                         projection_oracle(self.store.schema, observed))
        self.store.tables = changed
        self.assertEqual(self.invoke("verify", "definitions")["code"], "readback-mismatch")

    def test_ledger_protection_replacement_and_exhaustion_fail_closed(self):
        original = self.ledger_path.read_bytes()
        self.ledger_path.chmod(0o644)
        self.assertEqual(self.invoke("inspect", "migration")["code"], "custody-invalid")
        self.ledger_path.chmod(0o600)
        twin = self.root / "hardlink"
        twin.hardlink_to(self.ledger_path)
        self.assertEqual(self.invoke("inspect", "migration")["code"], "custody-invalid")
        twin.unlink()
        replacement = self.root / "replacement"
        self.write(replacement, original)
        with custody.Ledger(self.config, str(self.custody)) as ledger:
            replacement.replace(self.ledger_path)
            with self.assertRaises(dp.DemoError) as caught:
                ledger.reserve(self.permit("inspect", "migration"))
            self.assertEqual(caught.exception.code, "custody-invalid")
        with patch.object(custody, "LEDGER_LIMIT", len(original) + 1):
            self.assertEqual(self.invoke("inspect", "migration")["code"], "custody-invalid")
        self.identity.assert_not_called()

    def test_missing_corrupt_replaced_ledger_refused_before_identity(self):
        original = self.ledger_path.read_bytes()
        for raw in (b"", b"{}\n", original + b"{}\n"):
            with self.subTest(raw=raw):
                self.write(self.ledger_path, raw)
                response = self.invoke("inspect", "migration")
                self.assertEqual(response["code"], "custody-invalid")
        self.ledger_path.unlink()
        self.assertEqual(self.invoke("inspect", "migration")["code"], "custody-invalid")
        self.identity.assert_not_called()

    def test_wrong_target_stale_or_extra_permit_fields_stop_before_identity(self):
        for mutation in ({"max_attempts": True}, {"expires_utc": START},
                         {"payload_sha256": "0" * 64},
                         {"ledger_id": str(uuid4())}):
            with self.subTest(mutation=mutation):
                permit = {**self.permit("inspect", "migration"), **mutation}
                self.assertEqual(self.invoke("inspect", "migration", permit)["code"],
                                 "approval-denied")
        self.target["physical_mapping_verified"] = False
        self.write(self.target_path, encode(self.target))
        self.config["target_evidence_sha256"] = sha(encode(self.target))
        self.write(self.config_path, encode(self.config))
        self.assertEqual(self.invoke("inspect", "migration")["code"], "target-mismatch")
        self.identity.assert_not_called()

    def test_cancellation_precommit_rolls_back_without_retry(self):
        self.advance("migration")
        before = deepcopy(self.store.tables)
        self.store.insert_exception = KeyboardInterrupt()
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]), ("cancelled", "rolled-back"))
        self.assertEqual(self.store.tables, before)
        self.assertEqual(self.store.events.count(("rollback",)), 1)
        self.assertNotIn(("commit",), self.store.events)

    def test_expired_window_before_commit_never_commits(self):
        self.advance("migration")

        def expire_after_insert(observed, session):
            if not session.autocommit and observed["tables"]["DemoCatalog"]:
                self.clock.return_value = "2026-12-16T14:00:01.000000Z"

        self.clock = self.enterContext(patch.object(custody, "now", return_value=STAMP))
        self.store.readback_hook = expire_after_insert
        response = self.invoke("definitions", "definitions")
        self.assertIsNotNone(response["code"])
        self.assertNotIn(("commit",), self.store.events)
        self.assertEqual(self.store.tables["DemoCatalog"], [])
        self.assertEqual(self.store.events.count(("rollback",)), 1)

    def test_evidence_failure_after_commit_is_not_success_and_latches(self):
        self.advance("migration")
        with patch.object(custody.Ledger, "capture", side_effect=OSError("private path")):
            response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]),
                         ("evidence-failed", "committed-unverified"))
        self.assertEqual(len(self.store.tables["DemoCatalog"]), 1)
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")

    def test_cleanup_failure_with_committed_rows_is_not_success(self):
        self.advance("migration")
        self.store.fail_close = True
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]),
                         ("cleanup-failed", "committed-unverified"))
        self.assertEqual(len(self.store.tables["DemoCatalog"]), 1)

    def test_missing_visibility_and_changed_schema_stop_before_dispatch(self):
        for fault in ("missing-table", "changed-column"):
            with self.subTest(fault=fault):
                permit = self.permit("migrate", "migration")
                def tamper(observed, session):
                    if fault == "missing-table":
                        observed["schema"].pop()
                    else:
                        observed["schema"][0][1][0][3] = True
                self.store.readback_hook = tamper
                response = self.invoke("migrate", "migration", permit)
                self.assertEqual(response["code"], "schema-mismatch")
        self.assertFalse(any(e[0] == "ddl" for e in self.store.events))

    def test_committed_readback_failure_retains_rows_and_requires_reconciliation(self):
        self.advance("migration")
        def tamper(observed, session):
            if session.autocommit and observed["tables"]["DemoCatalog"]:
                observed["tables"]["DemoCatalog"][0]["canonical_sha256"] = "0" * 64
        self.store.readback_hook = tamper
        response = self.invoke("definitions", "definitions")
        self.assertEqual((response["code"], response["outcome"]),
                         ("readback-mismatch", "committed-unverified"))
        self.assertEqual(len(self.store.tables["DemoCatalog"]), 1)
        self.assertNotIn(("rollback",), self.store.events)
        self.store.readback_hook = None
        self.assertEqual(self.invoke("verify", "definitions")["outcome"], "verified")
        self.assertEqual(self.invoke("definitions", "definitions")["code"], "target-latched")
