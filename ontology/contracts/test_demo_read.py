"""Independent §19.8 synthetic SQL captures; never retained private/live data.

Artifact bytes are test inputs, not production result generators. The real
validator, supervisor, identity checks and protected custody run unchanged.
Worker observations are checked through durable files, not fork-local mocks.
"""

import base64
import hashlib
import importlib
import io
import json
import os
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_population as dp
import demo_population_custody as pc
import demo_read as read
import operator_demo_read as cli
from adapters import demo_read_odbc as adapter
from adapters.operator_initialization_queries import QUERIES as INITIAL
from test_demo_population_operator import projection_oracle

STAMP = "2026-12-16T17:00:00.000000Z"
START = "2026-12-16T16:59:00.000000Z"
END = "2026-12-16T17:20:00.000000Z"
TENANT = "11111111-1111-4111-8111-111111111111"
SUB = "22222222-2222-4222-8222-222222222222"
OID = "33333333-3333-4333-8333-333333333333"
IDLE = {"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
        "implicit_transactions": 0, "isolation_level": 4}
LIMITATIONS = [
    "synthetic-current-state-only", "one-synthetic-group-only",
    "draft-not-publication-or-authority", "not-gold-readiness",
    "no-schedule-impact", "no-source-history", "instances-historical-proof-missing",
    "historical-session-closure-unproven", "write-hold-remains",
]
SCHEMA_QUERIES = (
    "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
    "Q11a", "Q11b", "Q12a", "Q12b",
)


def internal_inventory():
    """Synthetic database-wide inventory, unrelated to Q5's ontology objects."""
    return [
        {"object_id": 50000 + i, "parent_id": 0, "internal_type": 1}
        for i in range(48)
    ] + [
        {"object_id": 60000 + i, "parent_id": 90000 + i, "internal_type": 255}
        for i in range(3)
    ]


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()


def hash_bytes(value):
    return hashlib.sha256(value).hexdigest()


def hashed(value):
    return hash_bytes(raw(value))


def token(claim_changes=None):
    epoch = int(datetime.fromisoformat(STAMP).timestamp())
    claims = {"tid": TENANT, "oid": OID, "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
              "aud": "https://database.usgovcloudapi.net/", "nbf": epoch - 60,
              "exp": epoch + 3600, "idtyp": "user"}
    claims.update(claim_changes or {})
    return "e30." + base64.urlsafe_b64encode(raw(claims)).decode().rstrip("=") + ".c2ln"


def metadata_for(inventory, collation):
    """Construct engine-shaped rows independently from normalized inventory."""
    data = {key: [] for key in adapter.METADATA}
    data["Q2"] = [{"schema_id": 7, "principal_id": 1, "exact_name": 1}]
    data["Q12a"] = [{"explicit_permission_count": 0}]
    ids = {table[0]: 100 + i for i, table in enumerate(inventory)}
    column_ids = {}
    indexes = {}
    serial = [1000]

    def expression(value):
        if value is None:
            return None
        op, *args = value
        if op == "column":
            return "[" + args[0] + "]"
        if op == "literal":
            return "'" + args[0].replace("'", "''") + "'"
        if op == "integer":
            return str(args[0])
        if op == "datalength":
            return "DATALENGTH(" + expression(args[0]) + ")"
        if op in ("is-null", "is-not-null"):
            return "(" + expression(args[0]) + (
                " IS NULL)" if op == "is-null" else " IS NOT NULL)")
        return "(" + (" " + op + " ").join(expression(arg) for arg in args) + ")"

    def row(query, **values):
        result = {name: False if kind == -7 else 0
                  for name, kind in INITIAL[query].columns}
        result.update(values)
        data[query].append(result)
        return result

    def obj(oid, parent, name, kind):
        row("Q3", object_id=oid, schema_id=7, parent_object_id=parent, type=kind)
        row("Q5", object_id=oid, parent_object_id=parent, name=name, type=kind,
            principal_id=None)

    def constraint(parent, name, kind):
        serial[0] += 1
        obj(serial[0], parent, name or "synthetic_" + str(serial[0]), kind)
        return serial[0]

    def index(table, index_id, name, unique, kind, columns, filtered=None):
        oid = ids[table]
        indexes[table, tuple(columns)] = index_id
        row("Q11a", object_id=oid, index_id=index_id, name=name or "synthetic_index",
            type=1 if kind == "PK" else 2, is_unique=unique,
            is_primary_key=kind == "PK", is_unique_constraint=kind == "UQ",
            has_filter=filtered is not None, filter_definition=filtered)
        for ordinal, column in enumerate(columns, 1):
            row("Q11b", object_id=oid, index_id=index_id, index_column_id=ordinal,
                column_id=column_ids[table, column], key_ordinal=ordinal)

    lengths = {"uniqueidentifier": 16, "date": 3, "bit": 1, "tinyint": 1,
               "int": 4, "bigint": 8}
    precisions = {"uniqueidentifier": 0, "date": 10, "bit": 1, "tinyint": 3,
                  "int": 10, "bigint": 19}
    for table, columns, keys, checks, foreign, extra in inventory:
        oid = ids[table]
        obj(oid, 0, table.split(".")[1], "U")
        for ordinal, (name, declared, coll, nullable) in enumerate(columns, 1):
            kind = declared.split("(")[0]
            length = lengths.get(kind)
            if length is None:
                width = declared.split("(")[1][:-1]
                length = -1 if width == "max" else int(width) * (2 if kind == "nvarchar" else 1)
            column_ids[table, name] = ordinal
            row("Q6", object_id=oid, column_id=ordinal, name=name, type_schema="sys",
                type_name=kind, system_type_id=1, user_type_id=1, max_length=length,
                precision=precisions.get(kind, 0),
                collation_name=collation if coll == "$database" else coll,
                is_nullable=nullable)
        for index_id, (name, kind, names) in enumerate(keys, 1):
            coid = constraint(oid, name, kind)
            row("Q7", parent_object_id=oid, object_id=coid, name=name or "synthetic_key",
                type=kind, unique_index_id=index_id, is_system_named=name is None)
            index(table, index_id, name, True, kind, names)
        for name, definition in checks:
            coid = constraint(oid, name, "C")
            row("Q8", parent_object_id=oid, object_id=coid,
                name=name or "synthetic_check", definition=expression(definition),
                is_system_named=name is None)
        for index_id, (name, unique, names, filtered) in enumerate(extra, len(keys) + 1):
            index(table, index_id, name, unique, None, names, expression(filtered))
    for table, _, _, _, foreign, _ in inventory:
        for name, source, target, refs in foreign:
            coid = constraint(ids[table], name, "F")
            row("Q9", object_id=coid, name=name or "synthetic_fk",
                parent_object_id=ids[table], referenced_object_id=ids[target],
                key_index_id=indexes[target, tuple(refs)], is_system_named=name is None)
            for ordinal, (left, right) in enumerate(zip(source, refs, strict=True), 1):
                row("Q10", constraint_object_id=coid, constraint_column_id=ordinal,
                    parent_object_id=ids[table], parent_column_id=column_ids[table, left],
                    referenced_object_id=ids[target],
                    referenced_column_id=column_ids[target, right])
    return data


def sql_rows(bundle):
    """Independent row assembly: no expected_rows/documents/synthetic_scenario."""
    migration = bundle["manifests"]["migration"]
    receipts = []
    import_ids = {}
    for stage, count in (("definitions", 1), ("instances", 6)):
        manifest = bundle["manifests"][stage]
        import_ids[stage] = str(uuid4())
        receipts.append({
            "import_id": import_ids[stage], "extension_id": "i2-draft-demo-1", "checkpoint": stage,
            "run_id": str(uuid4()), "manifest_bytes": bundle["raw"][stage].hex(),
            "manifest_sha256": hash_bytes(bundle["raw"][stage]),
            "payload_sha256": manifest["payload_sha256"], "catalog_sha256": manifest["catalog_sha256"],
            "row_count": count, "recorded_at_utc": STAMP, "operator_reference": "synthetic-review"})
    catalog_raw = bundle["artifacts"][dp.CATALOG]
    catalog_canonical = raw(json.loads(catalog_raw))
    records = []
    for doc in bundle["manifests"]["instances"]["records"]:
        records.append({
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "record_id": doc["record_id"], "import_id": import_ids["instances"],
            "record_kind": doc["kind"], "definition_id": doc["definition_id"],
            "evidence_kind": doc["evidence_kind"], "source_id": doc["source_id"],
            "as_of_date": doc["as_of_date"], "key_bytes": raw(doc["key"]).hex(),
            "key_sha256": hashed(doc["key"]), "record_bytes": raw(doc).hex(),
            "record_sha256": hashed(doc)})
    return {
        "DemoExtension": [{
            "extension_id": "i2-draft-demo-1", "migration_sha256": migration["sql_sha256"],
            "manifest_sha256": hash_bytes(bundle["raw"]["migration"]),
            "base_schema_sha256": migration["base_schema_sha256"], "run_id": str(uuid4()),
            "installed_at_utc": STAMP, "operator_reference": "synthetic-review"}],
        "DemoImportReceipt": sorted(receipts, key=lambda r: r["import_id"]),
        "DemoCatalog": [{
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0", "status": "draft",
            "import_id": import_ids["definitions"], "raw_bytes": catalog_raw.hex(),
            "raw_sha256": hash_bytes(catalog_raw), "canonical_bytes": catalog_canonical.hex(),
            "canonical_sha256": hash_bytes(catalog_canonical),
            "schema_sha256": hash_bytes(bundle["artifacts"][dp.SCHEMA]),
            "validator_sha256": hash_bytes(bundle["artifacts"][dp.VALIDATOR])}],
        "DemoRecord": sorted(records, key=lambda r: r["record_id"]),
    }


class ReadCase(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("network/native blocked")))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.root.chmod(0o700)
        self.enterContext(patch.object(pc, "PRIVATE_ROOTS", (self.root,)))
        self.enterContext(patch.object(read, "now", return_value=STAMP))
        self.enterContext(patch.object(adapter, "now", return_value=STAMP))
        self.bundle = dp.load_bundle(str(dp.ROOT / dp.MANIFESTS["instances"]))
        from demo_population_recovery import load_recovery_bundle
        self.bundle = load_recovery_bundle(self.bundle)
        self.schema = deepcopy(self.bundle["manifests"]["migration"]["after_inventory"])
        self.collation = "SQL_Latin1_General_CP1_CI_AS"
        self.tables = sql_rows(self.bundle)
        self.capture = metadata_for(self.schema, self.collation)
        self.capture["Q12b"] = internal_inventory()
        self.profile = {
            "host": "synthetic.high-database.fabric.microsoft.us", "database": "SyntheticDatabase",
            "authority": "https://login.microsoftonline.us",
            "scope": "https://database.usgovcloudapi.net/.default",
            "encrypt": True, "trust_server_certificate": False, "hostname_validation": True}
        self.capture["identity"] = [{"database_name": self.profile["database"],
                                    "principal_name": "synthetic-human", "view_definition": 1,
                                    "database_collation": self.collation, "schema_owner": "dbo"}]
        for table in adapter.TABLES + tuple(self.tables):
            self.capture["permission:" + table] = [{"can_select": 1}]
        for table in adapter.TABLES:
            self.capture["Q13:" + table] = [{"has_rows": 0}]
        for table, rows in self.tables.items():
            self.capture["count:" + table] = [{"row_count": len(rows)}]
            self.capture["rows:" + table] = rows
        self.evidence_dir = self.root / "reads"
        self.evidence_dir.mkdir(mode=0o700)
        self.events = self.root / "worker-events"
        genesis = {"format": "i2-draft-demo-ledger-v1", "ledger_id": str(uuid4()),
                   "profile_sha256": hashed(self.profile)}
        self.ledger = self.root / "historical.jsonl"
        genesis_raw = raw(genesis)
        # Deliberately incomplete history, not a manufactured completed write.
        entry = {"sequence": 1, "previous_sha256": hash_bytes(genesis_raw), "kind": "intent",
                 "data": {"operation": "instances-held", "write_hold": True}}
        self.ledger_bytes = genesis_raw + b"\n" + raw(entry) + b"\n"
        self.write(self.ledger, self.ledger_bytes)
        self.population = {
            "profile": self.profile, "expected_tenant_id": TENANT, "expected_subscription_id": SUB,
            "expected_operator_oid": OID, "expected_sql_principal": "synthetic-human",
            "target_evidence_path": str(self.root / "target.json"), "target_evidence_sha256": "",
            "ledger_path": str(self.ledger), "ledger_id": genesis["ledger_id"],
            "ledger_genesis_sha256": hash_bytes(genesis_raw)}
        self.target = {
            **{k: self.population[k] for k in (
                "profile", "expected_tenant_id", "expected_subscription_id",
                "expected_operator_oid", "ledger_path", "ledger_id", "ledger_genesis_sha256")},
            "format": "i2-draft-demo-target-v1", "display_database": "ontology_catalog",
            "workspace_name": "ontology", "physical_mapping_verified": True,
            "base_schema_sha256": self.bundle["manifests"]["migration"]["base_schema_sha256"],
            "database_collation": self.collation,
            "schema_change_window": {"not_before_utc": "2026-12-15T10:00:00.000000Z",
                                     "expires_utc": "2026-12-15T10:20:00.000000Z",
                                     "reference": "historical-not-renewed"},
            "approval_reference": "synthetic-original-target",
        }
        self.reconciliation_path = self.root / "reconciliation.json"
        self.baseline = {
            "format": "i2-demo-current-state-baseline-v1", "population_config_sha256": "",
            "target_evidence_sha256": "", "reconciliation": {},
            "reconciliation_review_reference": "",
            "historical_ledger": {"path": str(self.ledger), "ledger_id": genesis["ledger_id"],
                                 "genesis_sha256": hash_bytes(genesis_raw),
                                 "size_bytes": len(self.ledger_bytes),
                                 "file_sha256": hash_bytes(self.ledger_bytes)},
            "schema_sha256": hashed(self.schema), "projection_sha256": "", "demo_rows_sha256": "",
            "historical_write_evidence": "instances-proof-missing-terminal-absent",
            "historical_session_closure": "unproven", "write_hold": True}
        self.config_path, self.admission_path = self.root / "read.json", self.root / "admit.json"
        self.config = {"format": "i2-demo-read-config-v1", "population_config": {},
                       "baseline": {}, "evidence_directory": str(self.evidence_dir)}
        self.admission = {
            "format": "i2-demo-read-admission-v1", "purpose": "current-state-demo-read-only",
            "admission_id": str(uuid4()), "run_id": str(uuid4()),
            "config_sha256": "", "baseline_sha256": "",
            "query_set_sha256": adapter.query_set_sha256(),
            "reader_source_sha256": read.reader_source_sha256(), "expected_operator_oid": OID,
            "not_before_utc": START, "expires_utc": END, "max_attempts": 1,
            "approval_reference": "synthetic-read-approval"}
        self.account = {"environmentName": "AzureUSGovernment", "tenantId": TENANT, "id": SUB,
                        "user": {"type": "user"}}
        self.token_value = token()
        self.fault = None
        self.second_capture = None
        self.state_observations = {}
        self.refresh()

    def write(self, path, value):
        Path(path).write_bytes(value)
        Path(path).chmod(0o600)

    def ref(self, path):
        return {"path": str(path), "sha256": hash_bytes(Path(path).read_bytes())}

    def refresh_rows(self):
        self.baseline["demo_rows_sha256"] = hashed(self.tables)
        all_tables = {t: [] for t in adapter.TABLES} | self.tables
        self.baseline["projection_sha256"] = projection_oracle(self.schema, all_tables)

    def refresh(self):
        self.refresh_rows()
        self.write(self.population["target_evidence_path"], raw(self.target))
        self.population["target_evidence_sha256"] = hash_bytes(raw(self.target))
        population_path = self.root / "population.json"
        self.write(population_path, raw(self.population))
        self.baseline["population_config_sha256"] = hash_bytes(raw(self.population))
        self.baseline["target_evidence_sha256"] = hash_bytes(raw(self.target))
        # A complete synthetic historical report, never a production-generated
        # expectation or a copy of private retained observations.
        self.report = {
            "format": "i2-draft-demo-evidence-v1",
            "started_at_utc": START, "completed_at_utc": END,
            "identity_checked_at_utc": STAMP,
            "config": deepcopy(self.population), "target": deepcopy(self.target),
            "permit": {
                "mode": "verify", "stage": "instances",
                "config_sha256": self.baseline["population_config_sha256"],
                "target_evidence_sha256": self.baseline["target_evidence_sha256"],
                "expected_schema_sha256": self.baseline["schema_sha256"],
                "expected_observed_projection_sha256": self.baseline["projection_sha256"],
                **{key: self.population[key] for key in
                   ("expected_operator_oid", "ledger_id", "ledger_genesis_sha256")},
            },
            "manifests": deepcopy(self.bundle["manifests"]),
            "observations": [{
                "identity": {
                    "database_name": "SyntheticDatabase", "principal_name": "synthetic-human",
                    "view_definition": 1, "database_collation": self.collation,
                    "schema_owner": "dbo", "create_table": 0, "alter_schema": 0,
                },
                "metadata": {key: deepcopy(self.capture[key]) for key in SCHEMA_QUERIES
                             if key != "Q12b"} | {"Q12b": internal_inventory()},
                "observed_at_utc": STAMP, "schema": deepcopy(self.schema),
                "tables": deepcopy(self.tables),
            }],
            "sessions": [[{
                "kind": "query", "sql_sha256": hash_bytes(INITIAL["Q12b"].sql.encode("utf-8")),
                "columns": ["object_id", "parent_id", "internal_type"],
                "rows": internal_inventory(), "started_at_utc": STAMP,
                "completed_at_utc": STAMP,
            }]],
            "outcome": "not-applied", "code": "readback-mismatch", "acknowledged_ddl": 0,
        }
        self.bind_report()

    def bind_report(self, report_bytes=None):
        """Bind exact supplied bytes; do not normalize or repair report contents."""
        self.write(self.reconciliation_path,
                   raw(self.report) if report_bytes is None else report_bytes)
        self.baseline["reconciliation"] = self.ref(self.reconciliation_path)
        self.baseline["reconciliation_review_reference"] = (
            "accepted-reconciliation-sha256:" + self.baseline["reconciliation"]["sha256"])
        self.bind_baseline()

    def bind_baseline(self):
        baseline_path = self.root / "baseline.json"
        self.write(baseline_path, raw(self.baseline))
        self.config.update(population_config=self.ref(self.root / "population.json"),
                           baseline=self.ref(baseline_path))
        self.write(self.config_path, raw(self.config))
        self.admission.update(config_sha256=hash_bytes(raw(self.config)),
                              baseline_sha256=hash_bytes(raw(self.baseline)))
        self.write(self.admission_path, raw(self.admission))

    def event(self, operation):
        with self.events.open("ab") as stream:
            stream.write(raw({"pid": os.getpid(), "operation": operation}) + b"\n")

    def runner(self, argv):
        self.assertTrue((self.evidence_dir / (self.admission["admission_id"] + ".attempt")).exists())
        self.event("cli:" + argv[2])
        if argv[2] == "show":
            return raw(self.account)
        self.assertEqual(argv[2], "get-access-token")
        self.assertIn("https://database.usgovcloudapi.net/", argv)
        return raw({"tenant": TENANT, "subscription": SUB, "tokenType": "Bearer",
                    "accessToken": self.token_value})

    def factory(self, profile, bearer, *, deadline, admission):
        self.event("connect")
        self.assertEqual(profile.host, self.profile["host"])
        self.assertEqual(bearer, self.token_value)
        case = self

        class Session:
            active = False
            began = False
            index = 0
            pass_number = -1

            def __init__(self):
                self.trace = []

            def dispatch(self, operation, **kwargs):
                case.event(operation)
                if not kwargs.get("_cleanup"):
                    case.assertEqual(operation, adapter.SEQUENCE[self.index])
                    self.index += 1
                if operation == "begin":
                    self.active = True
                    self.began = True
                elif operation == "rollback":
                    if case.fault == "rollback":
                        raise read.ReadError("rollback-unconfirmed")
                    self.active = False
                elif operation == "state":
                    phase = "active" if self.active else "postrollback" if self.began else "idle"
                    if phase in case.state_observations:
                        return deepcopy(case.state_observations[phase])
                    result = {**IDLE}
                    if self.active:
                        result.update(transaction_count=1, transaction_state=1)
                    if case.fault == "isolation":
                        result["isolation_level"] = 2
                    return [result]
                elif operation in adapter.PASS:
                    if operation == "identity":
                        self.pass_number += 1
                    if operation == "rows:DemoRecord":
                        if case.fault == "hang":
                            time.sleep(30)
                        if case.fault == "timeout":
                            raise TimeoutError("PRIVATE-SYNTHETIC-DIAGNOSTIC")
                        if case.fault == "cancelled":
                            raise KeyboardInterrupt()
                        if case.fault == "sql-failed":
                            raise RuntimeError("PRIVATE-SYNTHETIC-DIAGNOSTIC")
                    capture = case.second_capture if self.pass_number == 1 and (
                        case.second_capture is not None) else case.capture
                    return deepcopy(capture[operation])
                return []

            def close(self):
                case.event("close")
                if case.fault == "close":
                    raise read.ReadError("cleanup-failed")

            def cancel(self):
                case.event("cancel")
        return Session()

    def consume(self):
        return read.consume(enabled=True, config_path=str(self.config_path),
                            admission_path=str(self.admission_path),
                            cli_runner=self.runner, session_factory=self.factory)

    def inputs(self):
        return read._load_inputs(str(self.config_path), str(self.admission_path))

    def evidence(self):
        path = self.evidence_dir / (self.admission["admission_id"] + ".evidence.json")
        return json.loads(path.read_bytes())

    def operations(self):
        return [json.loads(line)["operation"] for line in self.events.read_bytes().splitlines()]

    def assert_failure(self, result, code=None):
        self.assertNotEqual(result.outcome, "consumed-current-state-only")
        if code:
            self.assertEqual(result.code, code)
        self.assertIsNone(result.dependency)
        self.assertIsNone(result.provenance)
        self.assertEqual(self.ledger.read_bytes(), self.ledger_bytes)


class DemoReadInternalInventoryTests(ReadCase):
    def assert_preidentity_rejection(self, code="baseline-invalid"):
        with patch.object(read, "_ReadCustody") as custody, patch.object(
                read, "_supervise") as acquisition:
            result = self.consume()
        self.assert_failure(result, code)
        self.assertEqual(result.outcome, "rejected")
        self.assertIsNone(result.run_id)
        custody.assert_not_called()
        acquisition.assert_not_called()
        self.assertFalse(self.events.exists())
        self.assertEqual(list(self.evidence_dir.iterdir()), [])
        self.assertNotIn("SyntheticDatabase", raw(result.to_dict()).decode())

    def set_report_inventory(self, rows):
        self.report["observations"][0]["metadata"]["Q12b"] = deepcopy(rows)
        self.report["sessions"][0][0]["rows"] = deepcopy(rows)
        self.bind_report()

    def test_complete_mixed_parent_inventory_and_numeric_boundaries_are_accepted(self):
        rows = internal_inventory()
        self.assertEqual(len(rows), 51)
        self.assertEqual(sum(row["parent_id"] == 0 for row in rows), 48)
        q5_ids = {row["object_id"] for row in self.capture["Q5"]}
        self.assertTrue(all(row["parent_id"] not in q5_ids for row in rows))
        variants = [
            rows, [],
            [{"object_id": 1, "parent_id": 0, "internal_type": 0},
             {"object_id": 2147483647, "parent_id": 2147483647, "internal_type": 255}],
            [{"object_id": i + 1, "parent_id": 0, "internal_type": 0} for i in range(512)],
            # JSON field order is not SQL projection order.
            [{"internal_type": 0, "parent_id": 0, "object_id": 1}],
        ]
        for rows in variants:
            with self.subTest(count=len(rows)):
                self.set_report_inventory(rows)
                inputs = self.inputs()
                self.assertEqual(inputs["expected_internal_inventory"], rows)
                capture = deepcopy(self.capture)
                capture["Q12b"] = deepcopy(rows)
                self.assertEqual(read.project_dependency(
                    read.validate_capture(capture, inputs)).bom_quantity, 2)

    def test_malformed_inventory_is_rejected_before_custody_identity_or_acquisition(self):
        rows = internal_inventory()
        malformed = [
            None, {}, [None], [rows[0], rows[0]], list(reversed(rows)),
            [{**rows[0], "extra": 0}],
            [{key: value for key, value in rows[0].items() if key != "parent_id"}],
            [{"object_id": i + 1, "parent_id": 0, "internal_type": 0} for i in range(513)],
            # Distinct ordering tuples do not make a duplicate object_id legal.
            [rows[0], {**rows[0], "parent_id": 1}],
            # Test all three lexicographic sort components independently.
            [rows[1], rows[0]],
            [{**rows[0], "internal_type": 2}, {**rows[1], "internal_type": 1}],
        ]
        for field in ("object_id", "parent_id", "internal_type"):
            for value in (True, False, None, "1", 1.0, [], {}, -1):
                malformed.append([{**rows[0], field: value}])
        malformed.extend([
            [{**rows[0], "object_id": 0}],
            [{**rows[0], "object_id": 2147483648}],
            [{**rows[0], "parent_id": 2147483648}],
            [{**rows[0], "internal_type": 256}],
        ])
        for index, inventory in enumerate(malformed):
            with self.subTest(case=index):
                self.set_report_inventory(inventory)
                self.assert_preidentity_rejection()

    def test_report_envelope_bindings_and_exact_extraction_fail_closed(self):
        missing = object()
        cases = [
            (("format",), "other"), (("extra",), 0),
            (("outcome",), "applied"), (("code",), None),
            (("acknowledged_ddl",), True), (("acknowledged_ddl",), 1),
            (("identity_checked_at_utc",), "invalid"),
            (("identity_checked_at_utc",), "2026-12-16T18:00:00.000000Z"),
            (("completed_at_utc",), START),
            (("config", "expected_operator_oid"), SUB),
            (("target", "profile", "database"), "OtherSyntheticDatabase"),
            (("target", "physical_mapping_verified"), 1),
            (("manifests",), []),
            (("permit",), []), (("permit", "mode"), "import"),
            (("permit", "stage"), "definitions"),
            (("observations",), []), (("observations",), [None, None]),
            (("observations", 0, "extra"), 0),
            (("observations", 0, "metadata", "Q12b"), missing),
            (("observations", 0, "metadata", "Q2"), {}),
            (("observations", 0, "metadata", "Q1"), []),
            (("observations", 0, "schema"), []),
            (("observations", 0, "tables"), []),
            (("observations", 0, "observed_at_utc"), "2026-12-16T18:00:00.000000Z"),
            (("sessions",), []), (("sessions",), [[], []]),
            (("sessions", 0), []), (("sessions", 0, 0, "sql_sha256"), "0" * 64),
            (("sessions", 0, 0, "columns"), ["parent_id", "object_id", "internal_type"]),
            (("sessions", 0, 0, "rows"), []),
            (("sessions", 0, 0, "extra"), 0),
            (("sessions", 0, 0, "completed_at_utc"), START),
            (("sessions", 0, 0, "started_at_utc"), "2026-12-16T16:00:00.000000Z"),
        ]
        for field in (
            "config_sha256", "target_evidence_sha256", "expected_schema_sha256",
            "expected_observed_projection_sha256", "expected_operator_oid",
            "ledger_id", "ledger_genesis_sha256",
        ):
            cases.append((("permit", field), "unbound-synthetic-value"))
        for field, value in (
            ("database_name", "wrong"), ("principal_name", "wrong"),
            ("database_collation", "wrong"), ("schema_owner", "other"),
            ("view_definition", True), ("view_definition", 0),
            ("create_table", True), ("alter_schema", -1), ("extra", 0),
        ):
            cases.append((("observations", 0, "identity", field), value))
        original = deepcopy(self.report)
        # A query trace alone must not supply a missing observation inventory.
        for path, value in cases:
            with self.subTest(path=path, value=value if value is not missing else "missing"):
                self.report = deepcopy(original)
                node = self.report
                for key in path[:-1]:
                    node = node[key]
                if value is missing:
                    del node[path[-1]]
                else:
                    node[path[-1]] = value
                self.bind_report()
                self.assert_preidentity_rejection()
        for fault in ("duplicate-observation", "duplicate-trace", "wrong-path"):
            with self.subTest(fault=fault):
                self.report = deepcopy(original)
                if fault == "duplicate-observation":
                    self.report["observations"].append(deepcopy(original["observations"][0]))
                elif fault == "duplicate-trace":
                    self.report["sessions"][0].append(deepcopy(original["sessions"][0][0]))
                else:
                    metadata = self.report["observations"][0]["metadata"]
                    metadata["elsewhere"] = metadata.pop("Q12b")
                self.bind_report()
                self.assert_preidentity_rejection()

    def test_report_reference_hash_protection_and_decoder_bounds_are_preidentity(self):
        original = raw(self.report)
        # Larger than decode's default 128 KiB, through the exact 2 MiB bound.
        for size in (128 * 1024 + len(original), 2 * 1024 * 1024):
            with self.subTest(valid_bytes=size):
                self.bind_report(original + b" " * (size - len(original)))
                self.assertEqual(self.inputs()["expected_internal_inventory"], internal_inventory())
        for payload, code in (
            (original + b" " * (2 * 1024 * 1024 + 1 - len(original)), "bounds-exceeded"),
            (original.replace(b'"acknowledged_ddl":0',
                              b'"acknowledged_ddl":0,"acknowledged_ddl":0'),
             "baseline-invalid"),
            (original.replace(b'"manifests":{', b'"manifests":{"nonfinite":NaN,'),
             "baseline-invalid"),
            (original.replace(b'"manifests":{',
                              b'"manifests":{"nested":' + b"[" * 100 + b"0"
                              + b"]" * 100 + b","),
             "bounds-exceeded"),
        ):
            with self.subTest(code=code, bytes=len(payload)):
                self.bind_report(payload)
                self.assert_preidentity_rejection(code)
        self.bind_report(original)
        self.baseline["reconciliation_review_reference"] = "untrusted-synthetic-reference"
        self.bind_baseline()
        self.assert_preidentity_rejection()
        self.bind_report(original)
        # Hash drift despite an unchanged content-addressed review reference.
        self.write(self.reconciliation_path, original + b" ")
        self.assert_preidentity_rejection("artifact-mismatch")
        self.bind_report(original)
        self.reconciliation_path.chmod(0o644)
        self.assert_preidentity_rejection("custody-invalid")
        self.reconciliation_path.chmod(0o600)
        self.reconciliation_path.unlink()
        self.assert_preidentity_rejection()

    def test_current_inventory_requires_exact_approved_rows_without_repair(self):
        inputs = self.inputs()
        rows = internal_inventory()
        for inventory in (
            rows[:-1], list(reversed(rows)), rows + [deepcopy(rows[-1])],
            [{**rows[0], "extra": 0}] + rows[1:],
            [{**rows[0], "object_id": True}] + rows[1:],
            [{**rows[0], "parent_id": -1}] + rows[1:],
            [{**rows[0], "internal_type": 256}] + rows[1:],
            [{"object_id": i + 1, "parent_id": 0, "internal_type": 1} for i in range(513)],
        ):
            with self.subTest(count=len(inventory), first=inventory[0]):
                capture = deepcopy(self.capture)
                capture["Q12b"] = inventory
                with self.assertRaises(read.ReadError):
                    read.validate_capture(capture, inputs)

    def test_matching_unapproved_passes_and_one_pass_drift_never_produce_dependency(self):
        approved = internal_inventory()
        variants = {
            "added": approved + [{"object_id": 70000, "parent_id": 99999, "internal_type": 1}],
            "removed": approved[:-1],
            "changed": [dict(row, internal_type=2) if i == 0 else row
                        for i, row in enumerate(approved)],
        }
        for name, inventory in variants.items():
            for pass_mode in ("both", "second"):
                with self.subTest(change=name, passes=pass_mode):
                    self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                    self.capture["Q12b"] = deepcopy(approved)
                    self.refresh()
                    self.second_capture = deepcopy(self.capture)
                    self.second_capture["Q12b"] = deepcopy(inventory)
                    if pass_mode == "both":
                        self.capture["Q12b"] = deepcopy(inventory)
                    result = self.consume()
                    self.assert_failure(result, "schema-mismatch" if pass_mode == "both"
                                        else "drift-detected")
                    evidence = self.evidence()
                    self.assertIsNone(evidence["dependency"])
                    self.assertTrue(evidence["rollback_confirmed"] and evidence["closed"]
                                    and evidence["worker_dead"])
                    self.assertEqual(self.operations()[-3:], ["rollback", "state", "close"])

    def test_approved_inventory_does_not_bypass_later_schema_or_payload_gates(self):
        inputs = self.inputs()
        for operation, column, value, code in (
            ("Q6", "is_identity", True, "schema-mismatch"),
            ("Q13:FormatRegistry", "has_rows", 1, "payload-invalid"),
            ("count:DemoRecord", "row_count", 7, "payload-invalid"),
        ):
            with self.subTest(operation=operation):
                capture = deepcopy(self.capture)
                capture[operation][0][column] = value
                with self.assertRaises(read.ReadError) as caught:
                    read.validate_capture(capture, inputs)
                self.assertEqual(caught.exception.code, code)


class DemoReadFlowTests(ReadCase):
    def consume_observing_cancel_schedule(self, callback_order=None):
        """Observe successful start in the worker, not daemon callback timing."""
        original_worker = adapter.worker
        case = self

        def observed_worker(connection, *args):
            release, completed = threading.Event(), threading.Event()
            scheduled = []
            original_start = threading.Thread.start

            def observed_start(thread):
                target = thread._target
                is_cancel = getattr(target, "__name__", None) == "cancel"
                if is_cancel and callback_order is not None:
                    def controlled_cancel():
                        try:
                            if callback_order == "after-worker":
                                case.assertTrue(release.wait(5), "cancel release timed out")
                            target()
                        finally:
                            completed.set()
                    thread._target = controlled_cancel
                result = original_start(thread)
                if is_cancel:
                    case.assertTrue(thread.daemon)
                    # start() has succeeded; this write runs synchronously before
                    # the worker can request close, irrespective of callback IO.
                    case.event("cancel-request")
                    scheduled.append(thread)
                    if callback_order == "before-close":
                        case.assertTrue(completed.wait(2), "cancel callback timed out")
                return result

            class ObservedConnection:
                def send_bytes(self, value):
                    if callback_order is not None and json.loads(value)["event"] == "finished":
                        case.event("worker-finished")
                    connection.send_bytes(value)

                def close(self):
                    # In the delayed case the real daemon cannot execute its
                    # callback until after close AND the finished result. Only
                    # this test wrapper waits; production cleanup is unchanged.
                    try:
                        release.set()
                        if callback_order is not None and scheduled:
                            case.assertTrue(completed.wait(2), "cancel callback timed out")
                    finally:
                        connection.close()

            with patch.object(threading.Thread, "start", observed_start):
                original_worker(ObservedConnection(), *args)

        with patch.object(adapter, "worker", observed_worker):
            return self.consume()

    def test_idle_zero_one_retains_failure_evidence_without_begin_or_capture(self):
        observed = [{**IDLE, "transaction_state": 1}]
        self.state_observations["idle"] = observed
        result = self.consume()
        self.assert_failure(result, "transaction-unsupported")
        self.assertEqual(self.operations(), ["cli:show", "cli:get-access-token", "connect"]
                         + list(adapter.SEQUENCE[:adapter.SEQUENCE.index("begin")])
                         + ["close"])
        evidence = self.evidence()
        self.assertEqual(evidence["passes"], [{}, {}])
        self.assertFalse(evidence["rollback_confirmed"])
        self.assertTrue(evidence["closed"] and evidence["worker_dead"])
        self.assertIsNone(evidence["dependency"])

    def test_strict_state_shapes_and_values_never_relax_idle_gate(self):
        for observed in (
            [], [IDLE, IDLE], [{**IDLE, "unexpected": 0}],
            [{key: value for key, value in IDLE.items() if key != "transaction_state"}],
            [{**IDLE, "transaction_count": 2, "transaction_state": 1}],
            [{**IDLE, "transaction_count": 1, "transaction_state": -1}],
            [{**IDLE, "lock_timeout_ms": 14999}],
            [{**IDLE, "implicit_transactions": 1}],
            [{**IDLE, "isolation_level": 2}],
        ) + tuple([{**IDLE, column: value}] for column in IDLE
                  for value in (None, False, "0", [0], {"value": 0})):
            with self.subTest(observed=observed):
                self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                self.refresh()
                before = len(self.operations()) if self.events.exists() else 0
                self.state_observations["idle"] = observed
                self.assert_failure(self.consume(), "transaction-unsupported")
                operations = self.operations()[before:]
                self.assertNotIn("begin", operations)
                self.assertNotIn("rollback", operations)
                self.assertFalse(any(operation in adapter.PASS for operation in operations))
                self.assertEqual(self.evidence()["passes"], [{}, {}])

    def test_active_and_postrollback_mismatch_withhold_result_and_preserve_cleanup_gate(self):
        active = {**IDLE, "transaction_count": 1, "transaction_state": 1}
        for phase, observed, code in (
            ("active", [IDLE], "transaction-unsupported"),
            ("active", [{**active, "transaction_count": 2}], "transaction-unsupported"),
            ("active", [{**active, "transaction_state": -1}], "transaction-unsupported"),
            ("active", [{**active, "transaction_state": True}], "transaction-unsupported"),
            ("postrollback", [active], "rollback-unconfirmed"),
            ("postrollback", [{**IDLE, "transaction_state": 1}], "rollback-unconfirmed"),
            ("postrollback", [{**IDLE, "transaction_state": None}], "rollback-unconfirmed"),
        ):
            with self.subTest(phase=phase, observed=observed):
                self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                self.refresh()
                before = len(self.operations()) if self.events.exists() else 0
                self.state_observations = {phase: observed}
                self.assert_failure(self.consume_observing_cancel_schedule(), code)
                operations = self.operations()[before:]
                self.assertEqual(operations.count("begin"), 1)
                # "cancel" is callback execution, not the cancel request. The
                # daemon may execute it on either side of the close request.
                requests = [operation for operation in operations if operation != "cancel"]
                expected_cleanup = (["rollback", "state", "close"] if phase == "active"
                                    else ["rollback", "state", "cancel-request", "close"])
                self.assertEqual(requests[-len(expected_cleanup):], expected_cleanup)
                evidence = self.evidence()
                self.assertIsNone(evidence["dependency"])
                self.assertTrue(evidence["closed"] and evidence["worker_dead"])
                self.assertEqual(evidence["rollback_confirmed"], phase == "active")
                if phase == "active":
                    self.assertFalse(any(operation in adapter.PASS for operation in operations))
                    self.assertEqual(evidence["passes"], [{}, {}])
                else:
                    self.assertEqual(len(evidence["passes"]), 2)
                    self.assertEqual(evidence["cleanup_code"], "rollback-unconfirmed")

    def test_cancel_callback_before_close_or_after_finished_preserves_cleanup_requests(self):
        self.state_observations["postrollback"] = [{**IDLE, "transaction_state": 1}]
        for callback_order in ("before-close", "after-worker"):
            with self.subTest(callback_order=callback_order):
                self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                self.refresh()
                before = len(self.operations()) if self.events.exists() else 0
                started = time.monotonic()
                result = self.consume_observing_cancel_schedule(callback_order)
                self.assertLess(time.monotonic() - started, 10)
                self.assert_failure(result, "rollback-unconfirmed")
                operations = self.operations()[before:]
                requests = [operation for operation in operations
                            if operation not in ("cancel", "worker-finished")]
                self.assertEqual(requests[-4:], ["rollback", "state", "cancel-request", "close"])
                self.assertEqual(operations.count("begin"), 1)
                self.assertEqual(operations.count("cancel-request"), 1)
                self.assertEqual(operations.count("cancel"), 1)
                if callback_order == "before-close":
                    self.assertLess(operations.index("cancel"), operations.index("close"))
                else:
                    self.assertLess(operations.index("close"), operations.index("worker-finished"))
                    self.assertLess(operations.index("worker-finished"), operations.index("cancel"))
                evidence = self.evidence()
                self.assertEqual(evidence["cleanup_code"], "rollback-unconfirmed")
                self.assertFalse(evidence["rollback_confirmed"])
                self.assertTrue(evidence["closed"] and evidence["worker_dead"])
                self.assertIsNone(evidence["dependency"])
                self.assertEqual(len(evidence["passes"]), 2)

    def test_sql_to_result_two_passes_rollback_durable_evidence_and_hold(self):
        # Expectations may validate, but cannot fill a missing result.
        # load_bundle legitimately builds expectations before the acquisition.
        original_supervise = read._supervise

        def guarded_acquisition(*args, **kwargs):
            with patch.object(dp, "documents", side_effect=AssertionError("no generator")), patch.object(
                    dp, "expected_rows", side_effect=AssertionError("no generator")):
                return original_supervise(*args, **kwargs)

        with patch.object(read, "_supervise", side_effect=guarded_acquisition):
            result = self.consume()
        self.assertEqual((result.outcome, result.code), ("consumed-current-state-only", None))
        self.assertEqual(result.dependency.bom_quantity, 2)
        self.assertEqual(result.dependency.supplier_id, "DEMO-SUP-001")
        self.assertEqual(result.dependency.as_of_date, "2026-12-01")
        self.assertEqual(list(result.limitations), LIMITATIONS)
        self.assertEqual((result.provenance["endpoint_links"],
                          result.provenance["evidence_input_links"]), (4, 5))
        self.assertEqual(result.provenance["catalog_status"], "draft")
        self.assertEqual([r["checkpoint"] for r in result.provenance["receipts"]],
                         ["definitions", "instances"])
        self.assertEqual(len(result.provenance["records"]), 6)
        detached = result.provenance
        detached["catalog_status"] = "published"
        self.assertEqual(result.provenance["catalog_status"], "draft")
        events = [json.loads(line) for line in self.events.read_bytes().splitlines()]
        self.assertTrue(all(e["pid"] != os.getpid() for e in events))
        self.assertEqual(self.operations(), ["cli:show", "cli:get-access-token", "connect"]
                         + list(adapter.SEQUENCE) + ["close"])
        evidence = self.evidence()
        self.assertTrue(evidence["closed"] and evidence["worker_dead"]
                        and evidence["rollback_confirmed"])
        self.assertEqual(evidence["passes"][0], evidence["passes"][1])
        self.assertEqual(evidence["passes"][0]["rows:DemoRecord"], self.tables["DemoRecord"])
        self.assertEqual(evidence["historical_ledger_after_sha256"], hash_bytes(self.ledger_bytes))
        evidence_raw = raw(evidence)
        self.assertEqual(result.evidence_sha256, hash_bytes(evidence_raw))
        self.assertNotIn(self.token_value.encode(), evidence_raw)
        self.assertEqual(self.ledger.read_bytes(), self.ledger_bytes)
        self.assertEqual(sorted(p.suffix for p in self.evidence_dir.iterdir()), [".attempt", ".json"])
        for path in self.evidence_dir.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        summary = read.public_summary(result)
        self.assertEqual(summary["quantity"], 2)
        self.assertLessEqual(len(raw(summary)), 4096)
        self.assertNotIn("SyntheticDatabase", raw(summary).decode())

    def test_attempt_cannot_be_reused_after_success(self):
        self.assertEqual(self.consume().code, None)
        operations = self.operations()
        self.assert_failure(self.consume(), "attempt-consumed")
        self.assertEqual(self.operations(), operations)

    def test_missing_sql_record_never_filled_from_artifacts(self):
        self.capture["rows:DemoRecord"].pop()
        result = self.consume()
        self.assert_failure(result, "payload-invalid")
        self.assertEqual(self.operations().count("rows:DemoRecord"), 1)
        self.assertEqual(self.operations()[-3:], ["rollback", "state", "close"])
        self.assertEqual(len(self.evidence()["passes"][0]["rows:DemoRecord"]), 5)

    def test_accepted_changed_dynamic_sql_provenance_is_returned_not_reconstructed(self):
        receipt = self.tables["DemoImportReceipt"][0]
        receipt["run_id"] = str(uuid4())
        receipt["operator_reference"] = "changed-accepted-observation"
        self.refresh()
        result = self.consume()
        self.assertEqual(result.code, None)
        returned = next(r for r in result.provenance["receipts"]
                        if r["checkpoint"] == receipt["checkpoint"])
        self.assertEqual(returned["run_id"], receipt["run_id"])
        self.assertEqual(self.evidence()["passes"][0]["rows:DemoImportReceipt"],
                         self.tables["DemoImportReceipt"])

    def test_second_pass_engine_inventory_drift_fails_even_when_schema_equal(self):
        self.second_capture = deepcopy(self.capture)
        # Accepted internal-table observations can change without altering normalized schema.
        self.second_capture["Q12b"] = [{"object_id": 99999, "parent_id": 100, "internal_type": 2}]
        result = self.consume()
        self.assert_failure(result, "drift-detected")
        self.assertEqual(self.operations()[-3:], ["rollback", "state", "close"])

    def test_timeout_cancellation_sql_failure_and_cleanup_have_no_result_or_retry(self):
        for fault in ("timeout", "cancelled", "sql-failed", "rollback", "close", "isolation"):
            with self.subTest(fault=fault):
                self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                self.refresh()
                self.fault = fault
                self.assert_failure(self.consume(), {
                    "rollback": "rollback-unconfirmed", "close": "cleanup-failed",
                    "isolation": "transaction-unsupported",
                }.get(fault, fault))
                evidence = self.evidence()
                self.assertIsNone(evidence["dependency"])
                self.assertNotIn("PRIVATE-SYNTHETIC-DIAGNOSTIC", raw(evidence).decode())
                self.assertTrue(evidence["worker_dead"])
        self.assertEqual(self.operations().count("connect"), 6)

    def test_evidence_failure_withholds_result_and_attempt_remains_consumed(self):
        with patch.object(read._ReadCustody, "evidence", side_effect=OSError("private")):
            self.assert_failure(self.consume(), "evidence-failed")
        self.assert_failure(self.consume(), "attempt-consumed")
        self.assertEqual(self.operations().count("connect"), 1)

    def test_parent_watchdog_terminates_stuck_worker_without_claiming_server_closure(self):
        self.fault = "hang"
        started = time.monotonic()
        inputs = self.inputs()
        held = read._ReadCustody(inputs)
        try:
            held.open()
            held.reserve()
            observation = read._supervise(inputs, started + 5.5,
                                          self.runner, self.factory)
        finally:
            held.close()
        self.assertEqual(observation["code"], "timeout")
        self.assertTrue(observation["worker_dead"])
        self.assertFalse(observation["closed"])
        self.assertFalse(observation["rollback_confirmed"])
        self.assertLess(time.monotonic() - started, 3)

    def test_identity_account_and_token_gates_precede_connection(self):
        cases = [
            ("account", "environmentName", "AzureCloud"),
            ("account", "tenantId", SUB), ("account", "id", TENANT),
            ("account", "user", {"type": "servicePrincipal"}),
            ("claims", "oid", SUB), ("claims", "tid", SUB),
            ("claims", "aud", "https://database.windows.net/"),
            ("claims", "iss", f"https://login.microsoftonline.com/{TENANT}/v2.0"),
            ("claims", "idtyp", "app"), ("claims", "exp", 1),
        ]
        original_account = deepcopy(self.account)
        for kind, key, value in cases:
            with self.subTest(kind=kind, key=key):
                self.account = deepcopy(original_account)
                self.token_value = token()
                if kind == "account":
                    self.account[key] = value
                else:
                    self.token_value = token({key: value})
                self.admission.update(admission_id=str(uuid4()), run_id=str(uuid4()))
                self.refresh()
                self.assert_failure(self.consume(), "identity-denied")
        self.assertNotIn("connect", self.operations())


class DemoReadAdmissionTests(ReadCase):
    def test_default_off_and_nonboolean_flags_have_no_io(self):
        for flag, code in ((False, "disabled"), (0, "request-invalid"),
                           (1, "request-invalid"), (None, "request-invalid")):
            with self.subTest(flag=flag), patch.object(read, "now", side_effect=AssertionError), patch(
                    "builtins.open", side_effect=AssertionError), patch(
                    "os.open", side_effect=AssertionError):
                result = read.consume(enabled=flag, config_path=object(), admission_path=object())
                self.assertEqual(result.code, code)
                self.assertIsNone(result.run_id)
        with patch.object(read, "_load_inputs", side_effect=AssertionError):
            self.assertEqual(read.consume().code, "disabled")

    def test_imports_are_inert(self):
        with patch("os.open", side_effect=AssertionError("import I/O")), patch(
                "builtins.open", side_effect=AssertionError("import I/O")), patch(
                "os.getenv", side_effect=AssertionError("import env")):
            importlib.reload(read)
            importlib.reload(cli)
            importlib.reload(adapter)

    def test_invalid_syntax_and_collaborators_precede_input_io(self):
        for config, admission, runner in (
            (None, None, None), ("relative", "/absolute", None),
            ("/a/../b", "/absolute", None), ("/a", "/b", 7),
        ):
            with self.subTest(config=config), patch.object(
                    read, "_load_inputs", side_effect=AssertionError("no files")):
                result = read.consume(enabled=True, config_path=config,
                                      admission_path=admission, cli_runner=runner)
                self.assertEqual(result.code, "request-invalid")

    def test_strict_admission_window_hashes_and_no_coercion_preidentity(self):
        original = deepcopy(self.admission)
        cases = [
            ("max_attempts", True), ("max_attempts", "1"), ("max_attempts", 2),
            ("purpose", "write"), ("extra", True), ("expected_operator_oid", SUB),
            ("expires_utc", "2026-12-16T17:02:59.000000Z"),
            ("expires_utc", "2026-12-16T18:00:00.000000Z"),
            ("not_before_utc", "2026-12-16T17:01:00.000000Z"),
            ("query_set_sha256", "0" * 64), ("reader_source_sha256", "0" * 64),
            ("approval_reference", "bad\nreference"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.admission = {**original, key: value}
                self.refresh()
                self.assert_failure(self.consume())
                self.assertEqual(list(self.evidence_dir.iterdir()), [])
        self.assertFalse(self.events.exists())

    def test_modeled_pre_binary_correction_pins_rejected_before_attempt_or_identity(self):
        # Model only the superseded descriptor/source bytes. Never edit or
        # manufacture a historical admission, evidence file or approved hash.
        queries = {
            name: {"sql": query.sql, "columns": query.columns, "max_rows": query.max_rows}
            for name, query in adapter.QUERIES.items()
        }
        binary_columns = {
            "rows:DemoCatalog": ("raw_bytes", "canonical_bytes"),
            "rows:DemoImportReceipt": ("manifest_bytes",),
            "rows:DemoRecord": ("record_bytes", "key_bytes"),
        }
        for operation, names in binary_columns.items():
            queries[operation]["columns"] = tuple(
                (name, -4 if name in names else kind)
                for name, kind in queries[operation]["columns"])
        previous_query_pin = hashed({
            "queries": queries, "controls": dict(adapter.CONTROLS),
            "sequence": adapter.SEQUENCE,
        })
        source_name = "ontology/adapters/demo_read_odbc.py"
        source = (read.ROOT / source_name).read_bytes()
        previous_source = source.replace(
            b"expression, kind = quoted, -3", b"expression, kind = quoted, -4"
        ).replace(b"if kind == -3:", b"if kind == -4:")
        self.assertNotEqual(source, previous_source)
        previous_source_pin = hashed({
            name: hash_bytes(previous_source if name == source_name else
                             (read.ROOT / name).read_bytes())
            for name in read.SOURCE_PATHS
        })
        original = deepcopy(self.admission)
        for field, stale, current in (
            ("query_set_sha256", previous_query_pin, adapter.query_set_sha256()),
            ("reader_source_sha256", previous_source_pin, read.reader_source_sha256()),
        ):
            with self.subTest(field=field):
                self.assertNotEqual(stale, current)
                self.admission = {**original, field: stale}
                self.refresh()
                self.assert_failure(self.consume(), "artifact-mismatch")
                self.assertEqual(list(self.evidence_dir.iterdir()), [])
                self.assertFalse(self.events.exists())

    def test_config_target_baseline_and_protection_fail_before_identity(self):
        for key, value in (("workspace_name", "wrong"), ("display_database", "wrong"),
                           ("physical_mapping_verified", 1)):
            with self.subTest(key=key):
                old = self.target[key]
                self.target[key] = value
                self.refresh()
                self.assert_failure(self.consume(), "target-mismatch")
                self.target[key] = old
        self.baseline["write_hold"] = False
        self.refresh()
        self.assert_failure(self.consume(), "baseline-invalid")
        self.baseline["write_hold"] = True
        self.refresh()
        self.config_path.chmod(0o644)
        self.assert_failure(self.consume())
        self.config_path.chmod(0o600)
        alias = self.root / "alias.json"
        alias.symlink_to(self.config_path)
        result = read.consume(enabled=True, config_path=str(alias),
                              admission_path=str(self.admission_path),
                              cli_runner=self.runner, session_factory=self.factory)
        self.assert_failure(result)
        self.assertFalse(self.events.exists())

    def test_attempt_fsync_failure_prevents_identity_and_cannot_refund_admission(self):
        with patch("os.fsync", side_effect=OSError("synthetic fsync failure")):
            self.assert_failure(self.consume(), "evidence-failed")
        self.assertFalse(self.events.exists())
        self.assertTrue((self.evidence_dir / (self.admission["admission_id"] + ".attempt")).exists())
        self.assert_failure(self.consume(), "attempt-consumed")

    def test_read_input_byte_cap_duplicate_keys_and_missing_reconciliation_are_preidentity(self):
        original = self.config_path.read_bytes()
        for value in (b"x" * 16385, b'{"format":"a","format":"b"}'):
            with self.subTest(length=len(value)):
                self.write(self.config_path, value)
                self.assert_failure(self.consume())
        self.write(self.config_path, original)
        Path(self.baseline["reconciliation"]["path"]).unlink()
        self.assert_failure(self.consume())
        self.assertFalse(self.events.exists())

    def test_ledger_hash_chain_lock_and_unknown_evidence_entries_fail_preidentity(self):
        self.write(self.ledger, self.ledger_bytes + b"\n")
        self.assertEqual(self.consume().code, "custody-invalid")
        self.write(self.ledger, self.ledger_bytes)
        import fcntl
        with self.ledger.open("rb") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assert_failure(self.consume(), "custody-invalid")
        self.write(self.evidence_dir / "unknown", b"unrecognized")
        self.assert_failure(self.consume(), "custody-invalid")
        self.assertFalse(self.events.exists())

    def test_cli_rejects_strict_args_without_echo_or_consume(self):
        invalid = [
            ["--config", "/private"], ["--allow-demo-read"],
            ["--allow-demo-read", "--config", "relative", "--admission", "/private"],
            ["--allow-demo-read", "--config", "/x", "--config", "/x", "--admission", "/y"],
            ["--allow-demo-read", "--config", "/x", "--admission", "/y", "--sql", "secret"],
            ["--allow-demo-read", "--conf", "/x", "--admission", "/y"],
        ]
        with patch.object(read, "consume", side_effect=AssertionError("no consume")):
            for arguments in invalid:
                with self.subTest(arguments=arguments), redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(cli.main(arguments), 1)
                    payload = json.loads(output.getvalue())
                    self.assertEqual(payload["code"], "request-invalid"
                                     if "--allow-demo-read" in arguments else "disabled")
                    self.assertIsNone(payload["quantity"])
                    self.assertEqual(payload["counts"], {})
                    self.assertNotIn("private", output.getvalue())

    def test_cli_valid_shape_delegates_once_and_redacts_complete_result(self):
        result = self.consume()
        self.assertEqual(result.code, None)
        with patch.object(read, "consume", return_value=result) as consumer:
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(cli.main(["--allow-demo-read", "--config", "/private/x",
                                           "--admission", "/private/y"]), 0)
            consumer.assert_called_once_with(enabled=True, config_path="/private/x",
                                             admission_path="/private/y")
        payload = json.loads(output.getvalue())
        self.assertEqual(set(payload), {
            "mode", "outcome", "run_id", "code", "evidence_sha256", "limitations",
            "counts", "snapshot", "quantity"})
        self.assertEqual(payload["quantity"], 2)
        self.assertNotIn("private", output.getvalue())
        self.assertLessEqual(len(output.getvalue().encode()), 4096)


class DemoReadCaptureTests(ReadCase):
    def test_valid_capture_projection_and_full_hash_provenance(self):
        validated = read.validate_capture(self.capture, self.inputs())
        self.assertEqual(read.project_dependency(validated).bom_quantity, 2)
        provenance = json.loads(validated.provenance_bytes)
        self.assertEqual(provenance["demo_rows_sha256"], hashed(self.tables))
        self.assertEqual(provenance["catalog_raw_sha256"],
                         hash_bytes(self.bundle["artifacts"][dp.CATALOG]))
        self.assertEqual(provenance["projection_sha256"], self.baseline["projection_sha256"])

    def test_schema_normalization_resolves_only_database_collation_markers(self):
        observed = adapter.normalize_schema(
            {key: self.capture[key] for key in adapter.METADATA}, self.collation)
        differences = [(actual[0], left[0], left[2], right[2])
                       for actual, expected in zip(observed, self.schema, strict=True)
                       for left, right in zip(actual[1], expected[1], strict=True)
                       if left != right]
        self.assertEqual(differences, [])

    def test_payload_acceptance_and_provenance_with_isolated_schema_collaborator(self):
        # A component unit test only. The unmocked full acquisition tests above
        # are the independent end-to-end gate and must also pass.
        with patch.object(adapter, "normalize_schema", return_value=self.schema):
            validated = read.validate_capture(self.capture, self.inputs())
        dependency = read.project_dependency(validated)
        self.assertEqual((dependency.bom_quantity, dependency.as_of_date), (2, "2026-12-01"))
        provenance = json.loads(validated.provenance_bytes)
        self.assertEqual((provenance["endpoint_links"], provenance["evidence_input_links"]), (4, 5))
        self.assertEqual(provenance["demo_rows_sha256"], hashed(self.tables))

    def test_target_visibility_schema_emptiness_and_strict_scalar_types(self):
        cases = [
            ("identity", "database_name", "wrong"), ("identity", "principal_name", "wrong"),
            ("identity", "schema_owner", "other"), ("identity", "view_definition", 0),
            ("identity", "view_definition", True),
            ("permission:DemoRecord", "can_select", 0),
            ("permission:DemoRecord", "can_select", True),
            ("Q12a", "explicit_permission_count", 1),
            ("Q13:FormatRegistry", "has_rows", 1),
            ("Q6", "is_identity", True),
            ("count:DemoRecord", "row_count", True),
            ("count:DemoRecord", "row_count", 7),
        ]
        inputs = self.inputs()
        for operation, column, value in cases:
            with self.subTest(operation=operation, column=column):
                capture = deepcopy(self.capture)
                capture[operation][0][column] = value
                with self.assertRaises(read.ReadError):
                    read.validate_capture(capture, inputs)

    def test_hashes_receipt_joins_catalog_and_snapshot_never_trusted_from_baseline(self):
        cases = [
            ("DemoExtension", "migration_sha256", "0" * 64),
            ("DemoImportReceipt", "payload_sha256", "0" * 64),
            ("DemoImportReceipt", "manifest_bytes", "00"),
            ("DemoImportReceipt", "extension_id", "wrong"),
            ("DemoCatalog", "raw_bytes", "00"),
            ("DemoCatalog", "canonical_bytes", "00"),
            ("DemoCatalog", "schema_sha256", "0" * 64),
            ("DemoCatalog", "validator_sha256", "0" * 64),
            ("DemoCatalog", "status", "published"),
            ("DemoCatalog", "catalog_version", "9.0.0"),
            ("DemoRecord", "as_of_date", "2026-12-02"),
            ("DemoRecord", "source_id", "other-source"),
            ("DemoRecord", "key_bytes", "5b5d"),
        ]
        for table, column, value in cases:
            with self.subTest(table=table, column=column):
                old = self.tables[table][0][column]
                self.tables[table][0][column] = value
                # Even a human-accepted row hash is not permission to violate payload rules.
                self.refresh_rows()
                inputs = {"population": self.population, "target": self.target, "bundle": self.bundle,
                          "baseline": self.baseline, "admission": self.admission}
                # Isolate strict payload validation from the separately tested
                # schema normalizer; this cannot establish end-to-end success.
                with patch.object(adapter, "normalize_schema", return_value=self.schema), self.assertRaises(
                        read.ReadError) as caught:
                    read.validate_capture(self.capture, inputs)
                self.assertEqual(caught.exception.code, "payload-invalid")
                self.tables[table][0][column] = old

    def test_empty_binary_decoder_outputs_rejected_even_with_matching_empty_hashes(self):
        for table, column, hash_column in (
            ("DemoCatalog", "raw_bytes", "raw_sha256"),
            ("DemoCatalog", "canonical_bytes", "canonical_sha256"),
            ("DemoImportReceipt", "manifest_bytes", "manifest_sha256"),
            ("DemoRecord", "record_bytes", "record_sha256"),
            ("DemoRecord", "key_bytes", "key_sha256"),
        ):
            with self.subTest(table=table, column=column):
                capture = deepcopy(self.capture)
                row = capture["rows:" + table][0]
                row[column] = ""
                row[hash_column] = hash_bytes(b"")
                inputs = deepcopy(self.inputs())
                changed = {t: capture["rows:" + t] for t in self.tables}
                # Match only this synthetic capture so drift detection does
                # not mask the downstream required-document/key rejection.
                inputs["baseline"]["demo_rows_sha256"] = hashed(changed)
                inputs["baseline"]["projection_sha256"] = projection_oracle(
                    self.schema, {t: [] for t in adapter.TABLES} | changed)
                # The native zero indicator is legal, but an empty required
                # document/key must never become an accepted SQL capture.
                with (
                    patch.object(adapter, "normalize_schema", return_value=self.schema),
                    self.assertRaises(read.ReadError) as caught,
                ):
                    read.validate_capture(capture, inputs)
                self.assertEqual(caught.exception.code, "payload-invalid")

    def test_self_consistent_changed_document_hashes_still_require_pinned_links_and_quantity(self):
        inputs = self.inputs()
        for role, mutate in (
            ("requires", lambda d: d["payload"].update({"bom-quantity": 3})),
            ("supplies", lambda d: d["endpoints"][0].update(record_id="program")),
            ("direct-dependency", lambda d: d["input_links"].pop()),
            ("part", lambda d: d["key"].pop()),
            ("supplier", lambda d: d.update(is_synthetic=False)),
        ):
            with self.subTest(role=role):
                capture = deepcopy(self.capture)
                row = next(r for r in capture["rows:DemoRecord"] if r["record_id"] == role)
                doc = json.loads(bytes.fromhex(row["record_bytes"]))
                mutate(doc)
                row.update(record_bytes=raw(doc).hex(), record_sha256=hashed(doc),
                           key_bytes=raw(doc["key"]).hex(), key_sha256=hashed(doc["key"]))
                changed = {t: capture["rows:" + t] for t in self.tables}
                inputs["baseline"]["demo_rows_sha256"] = hashed(changed)
                inputs["baseline"]["projection_sha256"] = projection_oracle(
                    self.schema, {t: [] for t in adapter.TABLES} | changed)
                with patch.object(adapter, "normalize_schema", return_value=self.schema), self.assertRaises(
                        read.ReadError) as caught:
                    read.validate_capture(capture, inputs)
                self.assertEqual(caught.exception.code, "payload-invalid")

    def test_missing_extra_duplicate_order_null_and_capture_byte_limits(self):
        inputs = self.inputs()
        for fault in ("missing", "extra", "duplicate", "order", "null", "column", "bytes"):
            with self.subTest(fault=fault):
                capture = deepcopy(self.capture)
                rows = capture["rows:DemoRecord"]
                if fault == "missing":
                    rows.pop()
                elif fault == "extra":
                    rows.append(deepcopy(rows[0]))
                elif fault == "duplicate":
                    rows[1] = deepcopy(rows[0])
                elif fault == "order":
                    rows.reverse()
                elif fault == "null":
                    rows[0]["record_id"] = None
                elif fault == "column":
                    rows[0]["unexpected"] = "secret"
                else:
                    rows[0]["record_bytes"] = "aa" * (512 * 1024)
                with patch.object(adapter, "normalize_schema", return_value=self.schema), self.assertRaises(
                        read.ReadError):
                    read.validate_capture(capture, inputs)

    def test_projector_rechecks_links_and_refuses_unvalidated_raw_capture(self):
        with self.assertRaises(read.ReadError):
            read.project_dependency(self.capture)
        # Pure projection intentionally confers no read success/admission.
        validated = read.ValidatedSqlCapture(
            bytes.fromhex(self.tables["DemoCatalog"][0]["canonical_bytes"]),
            raw([json.loads(bytes.fromhex(next(
                row for row in self.tables["DemoRecord"] if row["record_id"] == role
            )["record_bytes"])) for role in dp.ROLES]), b"{}")
        self.assertEqual(read.project_dependency(validated).bom_quantity, 2)
        docs = json.loads(validated.documents_bytes)
        for mutation in (
            lambda d: d[0].update(as_of_date="2026-12-02"),
            lambda d: next(x for x in d if x["record_id"] == "requires")[
                "payload"].update({"bom-quantity": True}),
            lambda d: next(x for x in d if x["record_id"] == "direct-dependency")[
                "input_links"].pop(),
        ):
            changed = deepcopy(docs)
            mutation(changed)
            forged = read.ValidatedSqlCapture(validated.catalog_bytes, raw(changed),
                                             validated.provenance_bytes)
            with self.assertRaises(read.ReadError):
                read.project_dependency(forged)


if __name__ == "__main__":
    unittest.main()
