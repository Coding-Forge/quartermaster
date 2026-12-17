"""Independent §19.9 synthetic snapshots, not operational/live evidence.

No sibling workflow imports or tracked fixture/catalog bytes are used. Digests
bind locally authored bytes, never values returned by the assessment module.
"""

import ast
import builtins
import hashlib
import importlib
import inspect
import io
import json
import os
import sys
import unittest
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, fields, replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

ONTOLOGY = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ONTOLOGY))

STAMP = "2026-12-16T17:00:00.000000Z"
START = "2026-12-16T16:59:00.000000Z"
END = "2026-12-16T17:20:00.000000Z"
H = "a" * 64
OLD_CONFIG = "b" * 64
REVISION = "305e70102633c8b045f2bb93a9cedc1d597a9557"
ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
ORIGINALS = (
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity", "CatalogVersion",
    "CatalogRevision", "Release", "ReleaseSource", "RecordContract", "UseCase",
    "AssignmentRevision", "SourceSnapshot", "Dataset", "DatasetState", "IngestRun",
    "CalculationRun", "ExecutionBinding", "BindingRevision", "ManagedRecord",
    "RecordRevision", "RecordSegment", "RelationshipEndpoint", "EvidenceLink",
    "DatasetRecord", "DatasetMember", "GroupHistory", "HistoryStatus", "AuditTarget",
    "MutationReceipt",
)
DEMOS = ("DemoExtension", "DemoImportReceipt", "DemoCatalog", "DemoRecord")
METADATA = ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
            "Q11a", "Q11b", "Q12a", "Q12b")
READ_LIMITATIONS = [
    "synthetic-current-state-only", "one-synthetic-group-only",
    "draft-not-publication-or-authority", "not-gold-readiness",
    "no-schedule-impact", "no-source-history", "instances-historical-proof-missing",
    "historical-session-closure-unproven", "write-hold-remains",
]
LIMITATIONS = (
    "offline-assessment-only", "human-reviewed-hash-bindings-not-signatures",
    "synthetic-current-state-only", "draft-not-publication-or-authority",
    "instances-historical-proof-missing", "historical-session-closure-unproven",
    "write-hold-remains",
)
ARTIFACTS = (
    "historical_ledger", "instances_proof", "accepted_read", "reconciliation",
    "read_config", "baseline", "admission", "reader_provenance",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def hashed(value):
    return digest(canonical(value))


def query_hash(operation):
    """Distinct synthetic query fingerprints, never actual SQL/source hashes."""
    return digest(("synthetic-query-not-executed:" + operation).encode("ascii"))


def correlate_trace(evidence):
    """Author §19.9's trace independently from retained synthetic rowsets."""
    idle = {"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
            "implicit_transactions": 0, "isolation_level": 4}
    trace = []
    for i, dispatch in enumerate(evidence["dispatches"][2:]):
        if 13 <= i <= 96:
            rows = evidence["passes"][0][dispatch["operation"]]
        elif 97 <= i <= 180:
            rows = evidence["passes"][1][dispatch["operation"]]
        elif i in (10, 12, 182):
            rows = [{**idle, "transaction_count": 1 if i == 12 else 0,
                     "transaction_state": 1 if i == 12 else 0}]
        else:
            rows = []
        # Both streams are monotonic, but neither uniformly precedes the other.
        stamp = ("2026-12-16T16:59:59.000000Z" if i < 90
                 else "2026-12-16T17:00:01.000000Z")
        trace.append({"operation": dispatch["operation"], "sql_sha256": dispatch["sql_sha256"],
                      "started_at_utc": stamp, "completed_at_utc": stamp,
                      "count": len(rows), "rows_sha256": hashed(rows)})
    evidence["trace"] = trace


def uid(number):
    return f"00000000-0000-4000-8000-{number:012d}"


def documents():
    """Literal finite payload/key/link table from §19.3."""
    payloads = [
        {"supplier-id": "DEMO-SUP-001"},
        {"part-number": "DEMO-PART-001", "sole-source": True},
        {"program-id": "DEMO-PROG-001"},
        {},
        {"bom-id": "DEMO-BOM-001", "bom-quantity": 2},
        {"supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001",
         "program-id": "DEMO-PROG-001", "sole-source": True, "bom-id": "DEMO-BOM-001",
         "bom-quantity": 2, "as-of-date": "2026-12-01",
         "dataset-version": "quartermaster-starter-v1",
         "calculation-version": "direct-dependency-v1", "is-synthetic": True,
         "schedule-impact-calculated": False, "object-schema": "dbo",
         "object-name": "qm_gold_exposure_evidence"},
    ]
    keys = [
        [["supplier-id", "string", "DEMO-SUP-001"]],
        [["part-number", "string", "DEMO-PART-001"]],
        [["program-id", "string", "DEMO-PROG-001"]],
        [["source.supplier-id", "string", "DEMO-SUP-001"],
         ["target.part-number", "string", "DEMO-PART-001"]],
        [["source.program-id", "string", "DEMO-PROG-001"],
         ["target.part-number", "string", "DEMO-PART-001"]],
        [["object-schema", "string", "dbo"],
         ["object-name", "string", "qm_gold_exposure_evidence"],
         ["bom-id", "string", "DEMO-BOM-001"]],
    ]
    result = []
    for i, role in enumerate(ROLES):
        result.append({
            "mode": "i2-draft-demo", "is_synthetic": True, "record_id": role,
            "kind": "entity" if i < 3 else "relationship" if i < 5 else "evidence",
            "definition_id": role if i < 5 else None,
            "evidence_kind": None if i < 5 else "direct-dependency",
            "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
            "key": keys[i], "payload": payloads[i],
            "endpoints": ([{"direction": "source", "record_id": "supplier" if i == 3 else "program"},
                           {"direction": "target", "record_id": "part"}] if i in (3, 4) else []),
            "input_links": ([{"role": r, "record_id": r} for r in ROLES[:5]] if i == 5 else []),
        })
    return result


def projection(schema, tables):
    """Independent §19.5 projection; no reader/loader helper is imported."""
    rows = deepcopy(tables)
    receipts = {r["import_id"]: r["checkpoint"] for r in rows["DemoImportReceipt"]}
    pks = {"DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
           "DemoCatalog": ("catalog_id", "catalog_version"),
           "DemoRecord": ("catalog_id", "catalog_version", "record_id")}
    projected = []
    for name in sorted(rows):
        for row in rows[name]:
            if name == "DemoExtension":
                del row["run_id"], row["installed_at_utc"]
            if name == "DemoImportReceipt":
                del row["run_id"], row["recorded_at_utc"]
            if "import_id" in row:
                row["import_id"] = receipts[row["import_id"]]
        ordered = sorted(rows[name], key=lambda r: canonical([r[k] for k in pks[name]]))
        projected.append({"name": "ontology_i2." + name, "count": len(ordered), "rows": ordered})
    return hashed({"format": "i2-draft-demo-state-v1", "schema": schema, "tables": projected})


def alter_read_document(evidence, role, action):
    """Keep row byte hashes valid so finite semantic validation is exercised."""
    for passed in evidence["passes"]:
        row = next(r for r in passed["rows:DemoRecord"] if r["record_id"] == role)
        document = json.loads(bytes.fromhex(row["record_bytes"]))
        action(document)
        raw = canonical(document)
        row.update(record_bytes=raw.hex(), record_sha256=digest(raw))


class SyntheticSnapshots:
    """Build the acyclic eight-file graph entirely from synthetic literals."""

    def __init__(self, root):
        self.root = root
        self.paths = {name: str(root / (name + ".synthetic")) for name in ARTIFACTS}
        self.raw = {}
        self.values = {}
        self.build()

    def store(self, name, value=None, *, raw=None):
        if raw is None:
            self.values[name] = deepcopy(value)
            raw = canonical(value)
        self.raw[name] = raw
        path = Path(self.paths[name])
        path.write_bytes(raw)
        path.chmod(0o600)

    def ref(self, name):
        return {"path": self.paths[name], "sha256": digest(self.raw[name])}

    def permit(self, mode, stage, run):
        value = {
            "permit_id": uid(100 + run), "run_id": uid(run), "mode": mode, "stage": stage,
            "config_sha256": hashed(self.config), "expected_operator_oid": uid(3),
            "operator_reference": "SYNTHETIC-PRIVATE-OPERATOR", "target_evidence_sha256": H,
            "expected_schema_sha256": H, "ledger_id": uid(4),
            "ledger_genesis_sha256": hashed(self.genesis), "manifest_sha256": H,
            "not_before_utc": START, "expires_utc": END, "max_attempts": 1,
            "approval_reference": "synthetic-write-label-not-authority",
        }
        if mode in ("inspect", "verify"):
            value["expected_observed_projection_sha256"] = H
        else:
            value.update(migration_sha256=H, payload_sha256=H,
                         expected_before_projection_sha256=H,
                         expected_after_projection_sha256=H,
                         prior_verification_evidence_sha256=None if stage == "migration" else H,
                         import_id=None if stage == "migration" else uid(200 + run))
        return value

    def build(self):
        profile = {
            "host": "synthetic.high-datawarehouse.fabric.microsoft.us",
            "database": "SyntheticDatabase", "authority": "https://login.microsoftonline.us",
            "scope": "https://database.usgovcloudapi.net/.default",
            "encrypt": True, "trust_server_certificate": False, "hostname_validation": True,
        }
        self.genesis = {"format": "i2-draft-demo-ledger-v1", "ledger_id": uid(4),
                        "profile_sha256": hashed(profile)}
        self.config = {
            "profile": profile, "expected_tenant_id": uid(1),
            "expected_subscription_id": uid(2), "expected_operator_oid": uid(3),
            "expected_sql_principal": "SYNTHETIC-PRIVATE-PRINCIPAL",
            "target_evidence_path": str(self.root / "NEVER-OPEN-target"),
            "target_evidence_sha256": H, "ledger_path": self.paths["historical_ledger"],
            "ledger_id": uid(4), "ledger_genesis_sha256": hashed(self.genesis),
        }
        self.target = {
            "format": "i2-draft-demo-target-v1", "profile": profile,
            "display_database": "ontology_catalog", "workspace_name": "ontology",
            "physical_mapping_verified": True,
            **{k: self.config[k] for k in (
                "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_path", "ledger_id", "ledger_genesis_sha256")},
            "base_schema_sha256": H, "database_collation": "SQL_Latin1_General_CP1_CI_AS",
            "schema_change_window": {"not_before_utc": START, "expires_utc": END,
                                     "reference": "synthetic-expired-window"},
            "approval_reference": "synthetic-target-not-authority",
        }
        self.schema = [["ontology_i2." + name, [], [], [], [], []]
                       for name in sorted(ORIGINALS + DEMOS)]
        docs = documents()
        # Noncanonical catalog bytes deliberately distinguish raw/canonical hashes.
        catalog = {"catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
                   "governance": {"status": "draft", "reviewed_by": None,
                                  "reviewed_at": None, "published_at": None}}
        catalog_raw = json.dumps(catalog, indent=2).encode() + b"\n"
        manifests = {
            "migration": {"synthetic": True, "sql_sha256": H, "base_schema_sha256": H},
            "definitions": {"payload_sha256": hashed(catalog), "catalog_sha256": hashed(catalog)},
            "instances": {"payload_sha256": hashed(docs), "catalog_sha256": hashed(catalog)},
        }
        tables = {name: [] for name in ORIGINALS}
        tables["DemoExtension"] = [{
            "extension_id": "i2-draft-demo-1", "migration_sha256": H,
            "manifest_sha256": hashed(manifests["migration"]), "base_schema_sha256": H,
            "run_id": uid(10), "installed_at_utc": STAMP,
            "operator_reference": "SYNTHETIC-PRIVATE-OPERATOR",
        }]
        tables["DemoImportReceipt"] = []
        # Reverse lexical UUID order: retained SQL receipt order is not Python sorting.
        for checkpoint, run, imp, count in (("definitions", 11, 900, 1),
                                             ("instances", 39, 239, 6)):
            tables["DemoImportReceipt"].append({
                "import_id": uid(imp), "extension_id": "i2-draft-demo-1",
                "checkpoint": checkpoint, "run_id": uid(run),
                "manifest_bytes": canonical(manifests[checkpoint]).hex(),
                "manifest_sha256": hashed(manifests[checkpoint]),
                "payload_sha256": manifests[checkpoint]["payload_sha256"],
                "catalog_sha256": hashed(catalog), "row_count": count,
                "recorded_at_utc": STAMP, "operator_reference": "SYNTHETIC-PRIVATE-OPERATOR",
            })
        tables["DemoCatalog"] = [{
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "import_id": uid(900), "status": "draft", "raw_bytes": catalog_raw.hex(),
            "raw_sha256": digest(catalog_raw), "canonical_bytes": canonical(catalog).hex(),
            "canonical_sha256": hashed(catalog), "schema_sha256": H, "validator_sha256": H,
        }]
        tables["DemoRecord"] = sorted([{
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "record_id": doc["record_id"], "import_id": uid(239),
            "record_kind": doc["kind"], "definition_id": doc["definition_id"],
            "evidence_kind": doc["evidence_kind"], "source_id": "quartermaster-gold",
            "as_of_date": "2026-12-01", "key_bytes": canonical(doc["key"]).hex(),
            "key_sha256": hashed(doc["key"]), "record_bytes": canonical(doc).hex(),
            "record_sha256": hashed(doc),
        } for doc in docs], key=lambda r: r["record_id"])
        self.tables = tables
        metadata = {name: [] for name in METADATA}
        metadata["Q2"] = [{"schema_id": 7, "principal_id": 1, "exact_name": 1}]
        metadata["Q12a"] = [{"explicit_permission_count": 0}]
        # Synthetic database-wide shape: no real object IDs or private rows.
        # Q5's padded SQL CHAR value must survive without trimming.
        metadata["Q5"] = [{"object_id": 10, "parent_object_id": 0, "name": "DemoRecord",
                           "type": "U ", "principal_id": None}]
        metadata["Q12b"] = [
            {"object_id": 10000 + i, "parent_id": 0, "internal_type": 0}
            for i in range(48)
        ] + [
            {"object_id": 10048 + i, "parent_id": 60000 + i, "internal_type": 1}
            for i in range(3)
        ]
        identity = {"database_name": profile["database"],
                    "principal_name": self.config["expected_sql_principal"],
                    "database_collation": self.target["database_collation"],
                    "schema_owner": "dbo", "view_definition": 1}
        qpermit = self.permit("verify", "instances", 56)
        reconciliation = {
            "acknowledged_ddl": 0, "code": "readback-mismatch", "completed_at_utc": STAMP,
            "config": self.config, "format": "i2-draft-demo-evidence-v1",
            "identity_checked_at_utc": STAMP,
            "manifests": {k: canonical(v).hex() for k, v in manifests.items()},
            "observations": [{"identity": {**identity, "create_table": 0, "alter_schema": 0},
                              "metadata": metadata, "observed_at_utc": STAMP,
                              "schema": self.schema, "tables": tables}],
            "outcome": "not-applied", "permit": qpermit,
            "sessions": [[{"driver_name": "synthetic-not-native", "driver_version": "18",
                           "autocommit": True},
                          {"kind": "query", "sql_sha256": query_hash("Q12b"),
                           "started_at_utc": STAMP, "completed_at_utc": STAMP,
                           "columns": ["object_id", "parent_id", "internal_type"],
                           "rows": deepcopy(metadata["Q12b"])}]],
            "started_at_utc": STAMP, "target": self.target,
        }
        self.store("reconciliation", reconciliation)
        self.store("instances_proof", raw=b"")
        records = []

        def append(kind, data):
            previous = self.genesis if not records else records[-1]
            records.append({"sequence": len(records) + 1, "previous_sha256": hashed(previous),
                            "kind": kind, "data": deepcopy(data)})

        def reserve(permit, path):
            append("reserve", {"permit": permit, "evidence_path": path, "reserved_at_utc": STAMP})

        reserve(self.permit("inspect", "migration", 1), str(self.root / "NEVER-OPEN-old-proof"))
        for _ in range(2, 39):
            append("complete", {"run_id": uid(1), "operation": "synthetic-old-step", "at_utc": STAMP})
        reserve(self.permit("instances", "instances", 39), self.paths["instances_proof"])
        for operation in ("DemoImportReceipt-0", *(f"DemoRecord-{i}" for i in range(6)), "commit"):
            for kind in ("intent", "complete"):
                append(kind, {"run_id": uid(39), "operation": operation, "at_utc": STAMP})
        reserve(qpermit, self.paths["reconciliation"])
        append("outcome", {"run_id": uid(56), "code": "readback-mismatch",
                           "outcome": "not-applied", "evidence_path": self.paths["reconciliation"],
                           "evidence_sha256": digest(self.raw["reconciliation"])})
        self.ledger = [self.genesis, *records]
        self.store("historical_ledger", raw=b"".join(canonical(r) + b"\n" for r in self.ledger))
        demos = {name: tables[name] for name in DEMOS}
        baseline = {
            "format": "i2-demo-current-state-baseline-v1",
            "population_config_sha256": hashed(self.config), "target_evidence_sha256": H,
            "reconciliation": self.ref("reconciliation"),
            "reconciliation_review_reference": "synthetic-reconciliation-review",
            "historical_ledger": {
                "path": self.paths["historical_ledger"], "ledger_id": uid(4),
                "genesis_sha256": hashed(self.genesis), "size_bytes": len(self.raw["historical_ledger"]),
                "file_sha256": digest(self.raw["historical_ledger"])},
            "schema_sha256": hashed(self.schema), "projection_sha256": projection(self.schema, tables),
            "demo_rows_sha256": hashed(demos),
            "historical_write_evidence": "instances-proof-missing-terminal-absent",
            "historical_session_closure": "unproven", "write_hold": True,
        }
        self.store("baseline", baseline)
        self.store("read_config", {
            "format": "i2-demo-read-config-v1",
            "population_config": {"path": str(self.root / "NEVER-OPEN-population-config"),
                                  "sha256": hashed(self.config)},
            "baseline": self.ref("baseline"), "evidence_directory": str(self.root / "NEVER-OPEN-output"),
        })
        admission = {
            "format": "i2-demo-read-admission-v1", "purpose": "current-state-demo-read-only",
            "admission_id": uid(60), "run_id": uid(61),
            "config_sha256": digest(self.raw["read_config"]),
            "baseline_sha256": digest(self.raw["baseline"]),
            "query_set_sha256": H, "reader_source_sha256": H,
            "expected_operator_oid": uid(3), "not_before_utc": START, "expires_utc": END,
            "max_attempts": 1, "approval_reference": "synthetic-read-approval",
        }
        self.store("admission", admission)
        passed = {"identity": [identity], **deepcopy(metadata)}
        for name in ORIGINALS + DEMOS:
            passed["permission:" + name] = [{"can_select": 1}]
        for name in ORIGINALS:
            passed["Q13:" + name] = [{"has_rows": 0}]
        for name in DEMOS:
            passed["count:" + name] = [{"row_count": len(tables[name])}]
            passed["rows:" + name] = deepcopy(tables[name])
        sequence = (["identity"] + ["permission:" + n for n in ORIGINALS + DEMOS]
                    + list(METADATA) + ["Q13:" + n for n in ORIGINALS]
                    + ["count:" + n for n in DEMOS] + ["rows:" + n for n in DEMOS])
        operations = (["identity", "connect"] + [f"setup:{i}" for i in range(1, 10)]
                      + ["isolation", "state", "begin", "state"] + sequence * 2 + ["rollback", "state"])
        dispatches = [{"operation": op, "sql_sha256": None if op == "connect" else query_hash(op),
                       "started_at_utc": STAMP,
                       "maximum_seconds": 45 if i == 0 else 25 if i == 1 else 15}
                      for i, op in enumerate(operations)]
        receipts = [{key: r[key] for key in (
            "checkpoint", "import_id", "run_id", "recorded_at_utc", "manifest_sha256",
            "payload_sha256", "catalog_sha256", "row_count")}
            for r in tables["DemoImportReceipt"]]
        provenance = {
            "extension_id": "i2-draft-demo-1", "catalog_id": "quartermaster-supply-chain",
            "catalog_version": "0.1.0", "catalog_status": "draft", "source_id": "quartermaster-gold",
            "catalog_raw_sha256": digest(catalog_raw), "catalog_canonical_sha256": hashed(catalog),
            "schema_sha256": H, "validator_sha256": H, "receipts": receipts,
            "records": [{key: next(r for r in tables["DemoRecord"] if r["record_id"] == role)[key]
                         for key in ("record_id", "key_sha256", "record_sha256")} for role in ROLES],
            "endpoint_links": 4, "evidence_input_links": 5,
            "dataset_version": "quartermaster-starter-v1",
            "calculation_version": "direct-dependency-v1",
            "projection_sha256": baseline["projection_sha256"],
            "demo_rows_sha256": baseline["demo_rows_sha256"],
            "baseline_sha256": digest(self.raw["baseline"]),
        }
        accepted_read = {
            "admission": admission, "baseline": baseline, "begin_possible": True,
            "cleanup_code": None, "closed": True, "code": None, "completed_at_utc": END,
            "dependency": {"supplier_id": "DEMO-SUP-001", "part_number": "DEMO-PART-001",
                           "program_id": "DEMO-PROG-001", "bom_id": "DEMO-BOM-001",
                           "bom_quantity": 2, "sole_source": True, "as_of_date": "2026-12-01"},
            "dispatches": dispatches,
            "expected_identity": {k: self.config[k] for k in (
                "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "expected_sql_principal")},
            "format": "i2-demo-read-evidence-v1",
            "historical_ledger_after_sha256": digest(self.raw["historical_ledger"]),
            "historical_ledger_before_sha256": digest(self.raw["historical_ledger"]),
            "identity_comparisons": {
                "audience": "https://database.usgovcloudapi.net/", "cloud": "AzureUSGovernment",
                "issuer": "https://sts.windows.net/" + uid(1) + "/",
                "operator_oid": uid(3), "subscription_id": uid(2), "tenant_id": uid(1),
                "claim_inspection_not_signature_verification": True,
                "human_account": True, "matched": True,
                "not_before_epoch": int(datetime.fromisoformat(START).timestamp()) - 60,
                "expires_epoch": int(datetime.fromisoformat(END).timestamp()) + 60,
            },
            "input_hashes": {
                **{self.paths[n]: digest(self.raw[n]) for n in (
                    "read_config", "baseline", "reconciliation", "admission")},
                self.values["read_config"]["population_config"]["path"]: hashed(self.config),
                self.config["target_evidence_path"]: H,
            },
            "limitations": READ_LIMITATIONS, "passes": [deepcopy(passed), deepcopy(passed)],
            "provenance": provenance, "rollback_confirmed": True, "run_id": uid(61),
            "started_at_utc": START, "target": self.target,
            "validation": "matched-current-state-only", "worker_dead": True, "worker_exitcode": 0,
        }
        correlate_trace(accepted_read)
        self.store("accepted_read", accepted_read)
        self.store("reader_provenance", {
            "candidate_baseline_change": "unchanged synthetic baseline",
            "candidate_config_changes": ["baseline path", "evidence directory"],
            "commit_object_raw_sha256": H, "created_at_utc": STAMP,
            "extraction_method": "DO NOT EXECUTE synthetic extraction",
            "format": "offline-corrected-reader-provenance-v1",
            "historical_input_sha256": {
                "accepted_reconciliation": digest(self.raw["reconciliation"]),
                "baseline": digest(self.raw["baseline"]),
                "historical_ledger": digest(self.raw["historical_ledger"]),
                "population_config": hashed(self.config), "read_config": OLD_CONFIG, "target_anchor": H},
            "live_read_not_run": True, "no_admission_created": True,
            "no_independent_verification_claimed": True, "prior_failure": "synthetic",
            "query_fingerprint_method": "synthetic",
            "reviewed_source_sha256": H, "reviewed_test_path": str(self.root / "NEVER-OPEN-test.py"),
            "reviewed_test_sha256": H, "runtime_query_set_sha256": H,
            "runtime_reader_source_sha256": H, "selected_git_tree_sha256": H,
            "source_archive_sha256": H, "source_archive_size_bytes": 100,
            "source_commit": REVISION, "source_inventory_entries_sha256": H,
            "source_inventory_map_sha256": H,
            "source_origin": str(self.root / "NEVER-OPEN-origin"),
            "source_root": str(self.root / "NEVER-OPEN-source"), "status": "prepared-only",
            "supplied_reviews": {"contract": "synthetic", "docs": "synthetic",
                                 "source_tests": "synthetic"}, "write_hold": True,
        })

    def inputs(self, module):
        return module.AssessmentInputs(
            **{n: module.ProtectedRef(**self.ref(n)) for n in ARTIFACTS},
            expectations=module.AssessmentExpectations(
                review_reference="synthetic-offline-review",
                read_approval_reference="synthetic-read-approval",
                reconciliation_review_reference="synthetic-reconciliation-review",
                historical_read_config_sha256=OLD_CONFIG))

    def mutate(self, name, action):
        value = deepcopy(self.values[name])
        action(value)
        self.store(name, value)

    def ledger_mutation(self, action):
        value = deepcopy(self.ledger)
        action(value)
        # Rechain to distinguish structural/event validation from raw hash checks.
        for i in range(1, len(value)):
            value[i]["previous_sha256"] = hashed(value[i - 1])
        self.store("historical_ledger", raw=b"".join(canonical(r) + b"\n" for r in value))


@contextmanager
def isolated_io(case, fixture):
    """Only explicit eight files/ancestors can be opened; all effects fail."""
    # Resolve stdlib mock targets before enforcing assessment-only I/O custody.
    for name in ("socket", "subprocess", "ctypes", "threading"):
        importlib.import_module(name)
    real_open = os.open
    real_close = os.close
    real_stat = os.stat
    real_lstat = os.lstat
    real_import = builtins.__import__
    fd_paths = {}
    live_fds = set()
    allowed = set(fixture.paths.values())
    for path in fixture.paths.values():
        allowed.update(str(p) for p in Path(path).parents)
    forbidden_calls = []

    def blocked(*args, **kwargs):
        forbidden_calls.append("forbidden-effect")
        raise AssertionError("synthetic effect guard")

    def guarded_open(path, flags, mode=0o777, *, dir_fd=None):
        text = os.fsdecode(path)
        full = text if text.startswith("/") else os.path.join(fd_paths[dir_fd], text)
        if full not in allowed or flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            forbidden_calls.append("implicit-path-or-write-open")
        case.assertIn(full, allowed, "implicit or embedded path opened")
        case.assertEqual(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND), 0)
        required = os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
        case.assertEqual(flags & required, required, "missing no-follow/bounded descriptor flags")
        if text != "/":
            case.assertIsNotNone(dir_fd, "input traversal must be descriptor-relative")
            case.assertNotIn("/", text, "one lexical path component per relative open")
        fd = real_open(path, flags, mode, dir_fd=dir_fd)
        fd_paths[fd] = full
        live_fds.add(fd)
        return fd

    def guarded_close(fd):
        try:
            return real_close(fd)
        finally:
            live_fds.discard(fd)

    def guard_stat(function, path, *, dir_fd=None, **kwargs):
        if not isinstance(path, int):
            text = os.fsdecode(path)
            full = text if text.startswith("/") else os.path.join(fd_paths[dir_fd], text)
            if full not in allowed:
                forbidden_calls.append("implicit-stat")
                raise AssertionError("implicit stat blocked")
        return function(path, dir_fd=dir_fd, **kwargs)

    def guarded_import(name, *args, **kwargs):
        top = name.split(".")[0]
        if name.startswith(("demo_", "operator_", "adapters", "foundry", "custody", "planning_sdk")):
            blocked()
        if top in {"socket", "subprocess", "ctypes", "multiprocessing", "threading",
                   "azure", "openai", "requests", "httpx", "sqlite3"}:
            blocked()
        return real_import(name, *args, **kwargs)

    with ExitStack() as stack:
        stack.enter_context(patch("os.open", side_effect=guarded_open))
        stack.enter_context(patch("os.close", side_effect=guarded_close))
        stack.enter_context(patch("os.stat", side_effect=lambda *a, **k: guard_stat(real_stat, *a, **k)))
        stack.enter_context(patch("os.lstat", side_effect=lambda *a, **k: guard_stat(real_lstat, *a, **k)))
        for name in (
            "builtins.open", "io.open", "os.write", "os.pwrite", "os.mkdir", "os.unlink",
            "os.rename", "os.replace", "os.chmod", "os.chown", "os.utime", "os.ftruncate",
            "os.link", "os.symlink", "os.system", "os.fork", "os.posix_spawn", "os.readlink",
            "os.fchmod", "os.fchown", "os.fsync", "os.fdatasync",
            "os.listdir", "os.scandir", "os.getenv", "pathlib.Path.resolve",
            "socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen", "subprocess.run",
            "ctypes.CDLL", "ctypes.PyDLL", "threading.Thread.start",
        ):
            stack.enter_context(patch(name, side_effect=blocked))
        # Install last: unittest.mock resolves its own guard targets by import.
        stack.enter_context(patch("builtins.__import__", side_effect=guarded_import))
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            yield
        case.assertEqual((out.getvalue(), err.getvalue(), forbidden_calls), ("", "", []))
        case.assertEqual(live_fds, set(), "input/parent descriptors leaked")


class InstancesAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Discovery's sibling sys.path may already contain operational modules.
        # Do not import them or rely on their fixtures, even in that situation.
        cls.module = importlib.import_module("demo_instances_assessment")

    def setUp(self):
        # /tmp is intentionally inadmissible (world-writable ancestor).
        self.root = Path(self.enterContext(TemporaryDirectory(
            prefix=".synthetic-instances-assessment-", dir=Path.home())))
        self.root.chmod(0o700)
        self.fixture = SyntheticSnapshots(self.root)

    def assess(self, inputs=None):
        before = {name: self.snapshot(path) for name, path in self.fixture.paths.items()
                  if Path(path).is_file() and not Path(path).is_symlink()}
        with isolated_io(self, self.fixture):
            result = self.module.assess_instances(
                inputs=self.fixture.inputs(self.module) if inputs is None else inputs)
        for name, snapshot in before.items():
            self.assertEqual(self.snapshot(self.fixture.paths[name]), snapshot, name)
        return result

    @staticmethod
    def snapshot(path):
        stat = os.stat(path, follow_symlinks=False)
        return (Path(path).read_bytes(), stat.st_dev, stat.st_ino, stat.st_uid, stat.st_gid,
                stat.st_mode, stat.st_nlink, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

    def reject(self, code, inputs=None):
        result = self.assess(inputs)
        self.assertIs(type(result), self.module.InstancesAssessment)
        self.assertIs(result.write_hold, True)
        self.assertIs(result.authoritative, False)
        self.assertEqual(asdict(result), {
            "format": "i2-demo-instances-assessment-v1", "outcome": "rejected", "code": code,
            "write_hold": True, "authoritative": False, "history": None, "current": None,
            "limitations": LIMITATIONS,
        })
        for secret in (str(self.root), H, REVISION, "SYNTHETIC-PRIVATE", "synthetic-read-approval"):
            self.assertNotIn(secret, repr(result))
        return result

    def reject_mutations(self, name, cases):
        original = deepcopy(self.fixture.values[name])
        for label, action, code in cases:
            with self.subTest(case=label):
                self.fixture.mutate(name, action)
                self.reject(code)
            self.fixture.store(name, original)

    def test_favorable_current_read_is_deterministic_redacted_hold_not_old_closure(self):
        first, second = self.assess(), self.assess()
        self.assertEqual(first, second)
        self.assertIs(type(first), self.module.InstancesAssessment)
        self.assertIs(type(first.history), self.module.HistoricalGap)
        self.assertIs(type(first.current), self.module.CurrentSummary)
        for value in (first.write_hold, first.current.read_cleanup_confirmed):
            self.assertIs(value, True)
        for value in (first.authoritative, first.history.terminal_present):
            self.assertIs(value, False)
        for value in (*first.current.counts, first.current.quantity, first.current.read_worker_exitcode,
                      first.history.commit_ack_sequence, first.history.proof_size_bytes):
            self.assertIs(type(value), int)
        self.assertEqual(asdict(first), {
            "format": "i2-demo-instances-assessment-v1",
            "outcome": "current-state-corroborated-hold-unresolved", "code": "hold-unresolved",
            "write_hold": True, "authoritative": False,
            "history": {"commit_ack_sequence": 55, "proof_size_bytes": 0,
                        "terminal_present": False, "session_closure": "unproven"},
            "current": {"counts": (1, 2, 1, 6), "catalog_status": "draft", "quantity": 2,
                        "snapshot": "2026-12-01", "read_cleanup_confirmed": True,
                        "read_worker_exitcode": 0},
            "limitations": LIMITATIONS,
        })
        self.assertEqual(self.fixture.ledger[55]["data"]["operation"], "commit")
        self.assertNotEqual(self.fixture.ledger[55]["data"]["run_id"],
                            self.fixture.ledger[57]["data"]["run_id"])
        for value in (first, first.history, first.current):
            self.assertFalse(hasattr(value, "__dict__"))
            with self.assertRaises((FrozenInstanceError, AttributeError)):
                setattr(value, fields(value)[0].name, None)
        for secret in (str(self.root), H, REVISION, "SYNTHETIC-PRIVATE"):
            self.assertNotIn(secret, repr(first))

    def test_all_eight_raw_hashes_are_mandatory_not_revision_or_self_learned(self):
        inputs = self.fixture.inputs(self.module)
        for name in ARTIFACTS:
            with self.subTest(artifact=name):
                bad = replace(inputs, **{name: replace(getattr(inputs, name), sha256="0" * 64)})
                # §19.9 fixes P's expected hash to the empty-byte digest at
                # callable validation, before opening any of the eight files.
                self.reject("request-invalid" if name == "instances_proof" else "artifact-mismatch",
                            bad)
        for value in (None, REVISION[:7], H.upper(), True):
            with self.subTest(hash=value):
                self.reject("request-invalid", replace(inputs, accepted_read=replace(
                    inputs.accepted_read, sha256=value)))

    def test_request_classes_paths_and_aliases_are_strict_before_any_read(self):
        inputs = self.fixture.inputs(self.module)
        for invalid in (None, asdict(inputs), True):
            with self.subTest(request=type(invalid).__name__):
                # assess(None) means default fixture, so call invalid None directly.
                with isolated_io(self, self.fixture), patch("os.open") as opened:
                    result = self.module.assess_instances(inputs=invalid)
                self.assertEqual(result.code, "request-invalid")
                opened.assert_not_called()
        for path in ("relative", "/a//b", "/a/../b", "/a/./b", "/a/b/", "/a/\x00b",
                     "/a/\nb", "/" + "x" * 256, "/" + "/".join(["a"] * 65)):
            with self.subTest(path=repr(path)):
                self.reject("request-invalid", replace(inputs, accepted_read=replace(
                    inputs.accepted_read, path=path)))
        self.reject("request-invalid", replace(inputs, instances_proof=inputs.historical_ledger))
        for field, value in (("review_reference", ""), ("read_approval_reference", "bad\nlabel"),
                             ("reconciliation_review_reference", "x" * 129)):
            with self.subTest(reference=field):
                self.reject("request-invalid", replace(inputs, expectations=replace(
                    inputs.expectations, **{field: value})))

        class RefSubclass(self.module.ProtectedRef):
            pass

        self.reject("request-invalid", replace(inputs, accepted_read=RefSubclass(
            inputs.accepted_read.path, inputs.accepted_read.sha256)))
        for value in (inputs, inputs.expectations, inputs.historical_ledger):
            text = repr(value)
            for secret in (str(self.root), H, "synthetic-read-approval"):
                self.assertNotIn(secret, text)

    def test_ledger_chain_and_fixed_39_to_57_history_cannot_be_repaired(self):
        cases = {
            "sequence-gap": lambda rows: rows[12].update(sequence=13),
            "bool-sequence": lambda rows: rows[12].update(sequence=True),
            "wrong-operation": lambda rows: rows[55]["data"].update(operation="rollback"),
            "wrong-run": lambda rows: rows[55]["data"].update(run_id=uid(1)),
            "terminal-for-instances": lambda rows: rows[57]["data"].update(run_id=uid(39)),
            "extra-record": lambda rows: rows.append(deepcopy(rows[-1])),
            "permit-config": lambda rows: rows[39]["data"]["permit"].update(config_sha256="c" * 64),
            "permit-schema": lambda rows: rows[39]["data"]["permit"].update(expected_schema_sha256=True),
        }
        original = self.fixture.raw["historical_ledger"]
        for name, action in cases.items():
            with self.subTest(case=name):
                self.fixture.ledger_mutation(action)
                # A well-formed hash disagreeing with Q is a cross-input
                # binding failure, not malformed ledger structure.
                self.reject("binding-mismatch" if name == "permit-config" else "ledger-invalid")
        lines = original.splitlines()
        record = json.loads(lines[20])
        record["previous_sha256"] = "0" * 64
        lines[20] = canonical(record)
        self.fixture.store("historical_ledger", raw=b"\n".join(lines) + b"\n")
        self.reject("ledger-invalid")

    def test_context_and_provenance_closed_shapes_types_and_old_config_binding(self):
        cases = (
            ("read_config", lambda x: x.update(extra="not-allowed"), "context-invalid"),
            ("baseline", lambda x: x.update(write_hold=1), "context-invalid"),
            ("admission", lambda x: x.update(max_attempts=True), "context-invalid"),
            ("admission", lambda x: x.update(expires_utc=START), "context-invalid"),
            ("reader_provenance", lambda x: x.update(source_commit=REVISION[:7]), "provenance-invalid"),
            ("reader_provenance", lambda x: x.update(live_read_not_run=False), "provenance-invalid"),
            ("reader_provenance", lambda x: x.update(source_archive_size_bytes=True),
             "provenance-invalid"),
            ("reader_provenance", lambda x: x["historical_input_sha256"].update(
                read_config=digest(self.fixture.raw["read_config"])), "binding-mismatch"),
        )
        for name, action, code in cases:
            original = self.fixture.raw[name]
            value = deepcopy(self.fixture.values[name])
            with self.subTest(artifact=name, code=code):
                self.fixture.mutate(name, action)
                self.reject(code)
            self.fixture.store(name, value)
            self.assertEqual(self.fixture.raw[name], original)

    def test_reconciliation_and_read_are_independently_validated_not_counts_only(self):
        cases = (
            ("reconciliation", lambda x: x.update(outcome="verified"), "reconciliation-invalid"),
            ("reconciliation", lambda x: x["target"].update(physical_mapping_verified=1),
             "reconciliation-invalid"),
            ("reconciliation", lambda x: x["observations"][0]["schema"].pop(),
             "reconciliation-invalid"),
            ("reconciliation", lambda x: x["observations"][0]["tables"]["StoreState"].append(
                {"invented": 1}), "reconciliation-invalid"),
            ("accepted_read", lambda x: x.update(closed=False), "read-invalid"),
            ("accepted_read", lambda x: x.update(worker_exitcode=True), "read-invalid"),
            ("accepted_read", lambda x: x.update(cleanup_code="cleanup-failed"), "read-invalid"),
            ("accepted_read", lambda x: x["passes"][1]["count:DemoRecord"][0].update(row_count=5),
             "read-invalid"),
            ("accepted_read", lambda x: x["passes"][0]["permission:StoreState"][0].update(
                can_select=True), "read-invalid"),
            ("accepted_read", lambda x: x["dispatches"][0].update(maximum_seconds=15),
             "read-invalid"),
            ("accepted_read", lambda x: x["dependency"].update(bom_quantity=True), "read-invalid"),
            ("accepted_read", lambda x: x["provenance"].update(endpoint_links=3), "read-invalid"),
        )
        for name, action, code in cases:
            value = deepcopy(self.fixture.values[name])
            with self.subTest(artifact=name, mutation_line=action.__code__.co_firstlineno):
                self.fixture.mutate(name, action)
                self.reject(code)
            self.fixture.store(name, value)

    def test_otherwise_valid_cross_input_bindings_cannot_be_substituted(self):
        def otherwise_valid_operator(value):
            # Keep R internally consistent under the amended identity schema;
            # it must still disagree with separately supplied Q and A.
            value["expected_identity"]["expected_operator_oid"] = uid(99)
            value["identity_comparisons"]["operator_oid"] = uid(99)
            value["admission"]["expected_operator_oid"] = uid(99)

        inputs = self.fixture.inputs(self.module)
        for field in ("read_approval_reference", "reconciliation_review_reference",
                      "historical_read_config_sha256"):
            with self.subTest(expectation=field):
                changed = replace(inputs.expectations, **{field: "c" * 64})
                self.reject("binding-mismatch", replace(inputs, expectations=changed))
        for action in (
            lambda x: x.update(historical_ledger_after_sha256="c" * 64),
            lambda x: x["input_hashes"].update({self.fixture.paths["read_config"]: "c" * 64}),
            otherwise_valid_operator,
        ):
            original = deepcopy(self.fixture.values["accepted_read"])
            with self.subTest(binding=action):
                self.fixture.mutate("accepted_read", action)
                self.reject("binding-mismatch")
            self.fixture.store("accepted_read", original)

    def test_retained_shape_mixed_parents_padding_and_independent_trace_times_keep_hold(self):
        read = self.fixture.values["accepted_read"]
        q = self.fixture.values["reconciliation"]
        inventory = q["observations"][0]["metadata"]["Q12b"]
        self.assertEqual(len(inventory), 51)
        self.assertEqual(sum(r["parent_id"] == 0 for r in inventory), 48)
        self.assertEqual(q["observations"][0]["metadata"]["Q5"][0]["type"], "U ")
        self.assertTrue(all(r["parent_id"] != 10 for r in inventory))
        for passed in read["passes"]:
            self.assertEqual(passed["Q12b"], inventory)
        self.assertEqual(q["sessions"][0][1]["rows"], inventory)
        self.assertEqual((len(read["dispatches"]), len(read["trace"])), (185, 183))
        for start in (15, 99):
            self.assertEqual([d["operation"] for d in read["dispatches"][start + 76:start + 84]],
                             ["count:" + n for n in DEMOS] + ["rows:" + n for n in DEMOS])
        self.assertLess(read["trace"][0]["started_at_utc"], read["dispatches"][2]["started_at_utc"])
        self.assertGreater(read["trace"][-1]["started_at_utc"],
                           read["dispatches"][-1]["started_at_utc"])
        self.assertEqual(self.assess().code, "hold-unresolved")
        # Both specified issuer forms and the slashless audience are inert text.
        self.fixture.mutate("accepted_read", lambda x: x["identity_comparisons"].update(
            audience="https://database.usgovcloudapi.net",
            issuer="https://login.microsoftonline.us/" + uid(1) + "/v2.0"))
        self.assertEqual(self.assess().code, "hold-unresolved")

    def test_database_wide_inventory_is_not_filtered_and_drift_is_independently_bound(self):
        def inventory_change(value, action):
            for passed in value["passes"]:
                action(passed["Q12b"])
            # Keep all intra-R trace digests valid to isolate metadata/bindings.
            correlate_trace(value)

        actions = (
            ("bool-parent", lambda rows: rows[0].update(parent_id=False), "read-invalid"),
            ("zero-object", lambda rows: rows[0].update(object_id=0), "read-invalid"),
            ("type-overflow", lambda rows: rows[0].update(internal_type=256), "read-invalid"),
            ("duplicate-object", lambda rows: rows[1].update(object_id=rows[0]["object_id"]),
             "read-invalid"),
            ("reordered", lambda rows: rows.reverse(), "read-invalid"),
            ("omitted-outside-parent", lambda rows: rows.pop(), "binding-mismatch"),
            ("same-count-parent-drift", lambda rows: rows[-1].update(parent_id=70000),
             "binding-mismatch"),
        )
        self.reject_mutations("accepted_read", [
            (label, lambda value, action=action: inventory_change(value, action), code)
            for label, action, code in actions
        ])
        self.reject_mutations("reconciliation", (
            ("query-rows-drift", lambda x: x["sessions"][0][1]["rows"].pop(),
             "reconciliation-invalid"),
            ("query-columns-order", lambda x: x["sessions"][0][1]["columns"].reverse(),
             "reconciliation-invalid"),
            ("duplicate-query", lambda x: x["sessions"][0].append(
                deepcopy(x["sessions"][0][1])), "reconciliation-invalid"),
        ))

    def test_malformed_q_trace_precedes_simultaneously_invalid_read_code(self):
        self.fixture.mutate("accepted_read", lambda x: x.update(code="synthetic-read-failure"))
        self.reject("read-invalid")
        # Both raw snapshots remain explicitly hash-bound. Q trace validation
        # must win before full R validation and before stale cross-bindings.
        self.fixture.mutate("reconciliation", lambda x: x["sessions"][0][1]["rows"].pop())
        self.reject("reconciliation-invalid")

    def test_required_identity_comparisons_and_read_envelope_are_closed_and_non_authoritative(self):
        changes = (
            ("claim-flag", {"claim_inspection_not_signature_verification": False}),
            ("human-bool", {"human_account": 1}),
            ("matched", {"matched": False}),
            ("foreign-cloud", {"cloud": "AzureCloud"}),
            ("foreign-audience", {"audience": "https://database.windows.net/"}),
            ("wrong-issuer-tenant", {"issuer": "https://sts.windows.net/" + uid(99) + "/"}),
            ("epoch-bool", {"expires_epoch": True}),
            ("epoch-bound", {"expires_epoch": 253402300800}),
            ("epoch-after-connect", {"not_before_epoch":
                                    int(datetime.fromisoformat(STAMP).timestamp()) + 1}),
        )
        cases = [
            (label, lambda x, values=values: x["identity_comparisons"].update(values), "read-invalid")
            for label, values in changes
        ] + [
            ("missing-identity", lambda x: x.pop("identity_comparisons"), "read-invalid"),
            ("missing-trace", lambda x: x.pop("trace"), "read-invalid"),
            ("unknown-root", lambda x: x.update(legacy_shape=True), "read-invalid"),
            ("unknown-identity", lambda x: x["identity_comparisons"].update(authenticated=True),
             "read-invalid"),
            ("unknown-pass", lambda x: x["passes"][0].update(extra=[]), "read-invalid"),
        ]
        self.reject_mutations("accepted_read", cases)

    def test_trace_binds_both_full_passes_controls_states_and_noninterleaved_order(self):
        def interleaved(value):
            # Correlate both streams while deliberately violating only the
            # all-counts-before-all-rowsets order (no timestamp confound).
            for trace in value["trace"]:
                trace.update(started_at_utc=STAMP, completed_at_utc=STAMP)
            for start in (15, 99):
                dispatches = value["dispatches"][start + 76:start + 84]
                traces = value["trace"][start + 74:start + 82]
                order = (0, 4, 1, 5, 2, 6, 3, 7)
                value["dispatches"][start + 76:start + 84] = [dispatches[i] for i in order]
                value["trace"][start + 74:start + 82] = [traces[i] for i in order]

        cases = (
            ("missing-entry", lambda x: x["trace"].pop(), "read-invalid"),
            ("unknown-field", lambda x: x["trace"][0].update(extra=0), "read-invalid"),
            ("operation-correlation", lambda x: x["trace"][13].update(operation="Q2"), "read-invalid"),
            ("hash-correlation", lambda x: x["trace"][13].update(sql_sha256="c" * 64), "read-invalid"),
            ("pass-a-count-bool", lambda x: x["trace"][13].update(count=True), "read-invalid"),
            ("pass-b-digest", lambda x: x["trace"][180].update(rows_sha256=hashed([])), "read-invalid"),
            ("control-digest", lambda x: x["trace"][0].update(rows_sha256=hashed([{}])),
             "read-invalid"),
            ("active-state", lambda x: x["trace"][12].update(rows_sha256=x["trace"][10]["rows_sha256"]),
             "read-invalid"),
            ("count-row-interleaving", interleaved, "read-invalid"),
        )
        self.reject_mutations("accepted_read", cases)

    def test_hash_valid_record_documents_still_require_exact_quantity_keys_and_links(self):
        cases = (
            ("requires", lambda d: d["payload"].update({"bom-quantity": True})),
            ("requires", lambda d: d["payload"].update({"bom-quantity": 3})),
            ("part", lambda d: d["payload"].update({"sole-source": 1})),
            ("direct-dependency", lambda d: d["input_links"][0].update(record_id="program")),
            ("supplier", lambda d: d["key"][0].__setitem__(2, "DEMO-SUP-OTHER")),
        )
        original = deepcopy(self.fixture.values["accepted_read"])
        for role, action in cases:
            with self.subTest(role=role):
                self.fixture.mutate("accepted_read", lambda x, r=role, a=action:
                                    alter_read_document(x, r, a))
                self.reject("read-invalid")
            self.fixture.store("accepted_read", original)

    def test_strict_json_duplicate_unknown_bool_finite_depth_and_size_limits(self):
        cases = (
            (b'{"x":1,"x":2}', "json-invalid"),
            (b'{"outer":{"x":1,"x":2}}', "json-invalid"),
            (b'{"x":NaN}', "json-invalid"), (b'{"x":Infinity}', "json-invalid"),
            (b'{"x":1.0}', "json-invalid"), (b'{"x":9223372036854775808}', "bounds-exceeded"),
            (b'{"x":"\\ud800"}', "json-invalid"), (b'\xef\xbb\xbf{}', "json-invalid"),
            (b'\xff', "json-invalid"), (b'{}{}', "json-invalid"),
            (b"[" * 33 + b"0" + b"]" * 33, "bounds-exceeded"),
            (canonical({str(i): 0 for i in range(129)}), "bounds-exceeded"),
            (canonical({"x" * 4097: 0}), "bounds-exceeded"),
            (canonical([0] * 2049), "bounds-exceeded"),
            (b" " * (16384 + 1), "bounds-exceeded"),
        )
        for raw, code in cases:
            with self.subTest(size=len(raw), prefix=raw[:30]):
                self.fixture.store("read_config", raw=raw)
                self.reject(code)

    def test_no_follow_links_permissions_special_files_or_missing_required_file(self):
        path = Path(self.fixture.paths["instances_proof"])
        original = self.fixture.raw["instances_proof"]
        for mode in (0o644, 0o400, 0o660, 0o4600):
            with self.subTest(mode=oct(mode)):
                path.chmod(mode)
                self.reject("custody-invalid")
                path.chmod(0o600)
        with patch("os.geteuid", return_value=os.geteuid() + 1):
            self.reject("custody-invalid")
        extra = self.root / "hardlink"
        os.link(path, extra)
        self.reject("custody-invalid")
        extra.unlink()
        path.unlink()
        self.reject("custody-invalid")
        path.symlink_to(self.root / "NEVER-OPEN-target")
        self.reject("custody-invalid")
        path.unlink()
        os.mkfifo(path, 0o600)
        self.reject("custody-invalid")
        path.unlink()
        path.mkdir(mode=0o700)
        self.reject("custody-invalid")
        path.rmdir()
        self.fixture.store("instances_proof", raw=original)
        self.root.chmod(0o750)
        self.reject("custody-invalid")
        self.root.chmod(0o700)

    def test_symlink_ancestor_and_unprotected_ancestor_are_rejected_without_following(self):
        inputs = self.fixture.inputs(self.module)
        directory = self.root / "ancestor"
        directory.mkdir(mode=0o700)
        link = directory / "linked"
        link.symlink_to(self.root, target_is_directory=True)
        alias = str(link / "instances_proof.synthetic")
        self.fixture.paths["instances_proof"] = alias
        aliased = replace(inputs, instances_proof=replace(inputs.instances_proof, path=alias))
        self.reject("custody-invalid", aliased)
        self.fixture.paths["instances_proof"] = inputs.instances_proof.path
        child = directory / "private"
        child.mkdir(mode=0o700)
        proof = child / "proof"
        proof.write_bytes(b"")
        proof.chmod(0o600)
        self.fixture.paths["instances_proof"] = str(proof)
        directory.chmod(0o777)
        self.reject("custody-invalid", replace(inputs, instances_proof=replace(
            inputs.instances_proof, path=str(proof))))

    def test_second_sweep_byte_or_metadata_changes_are_not_new_baselines(self):
        target = os.stat(self.fixture.paths["read_config"]).st_ino
        real_read, real_fstat = os.read, os.fstat
        starts = 0

        def changed_bytes(fd, size):
            nonlocal starts
            self.assertLessEqual(size, 65536)
            selected = real_fstat(fd).st_ino == target
            if selected and os.lseek(fd, 0, os.SEEK_CUR) == 0:
                starts += 1
            raw = real_read(fd, size)
            if selected and starts == 2 and raw:
                return bytes([raw[0] ^ 1]) + raw[1:]
            return raw

        with patch("os.read", side_effect=changed_bytes):
            self.reject("input-changed")
        self.assertEqual(starts, 2, "favorable path did not perform a second bounded sweep")
        calls = 0

        def changed_metadata(fd):
            nonlocal calls
            stat = real_fstat(fd)
            if stat.st_ino != target:
                return stat
            calls += 1
            values = {name: getattr(stat, name) for name in dir(stat) if name.startswith("st_")}
            if calls > 1:
                values["st_mtime_ns"] += 1
            return SimpleNamespace(**values)

        with patch("os.fstat", side_effect=changed_metadata):
            self.reject("input-changed")

    def test_cancel_unexpected_error_and_close_failure_are_fixed_redacted_and_close_fds(self):
        for error, code in ((KeyboardInterrupt("SYNTHETIC-PRIVATE"), "cancelled"),
                            (SystemExit("SYNTHETIC-PRIVATE"), "cancelled"),
                            (RuntimeError("SYNTHETIC-PRIVATE"), "assessment-failed")):
            with self.subTest(error=type(error).__name__), patch("os.read", side_effect=error):
                self.reject(code)
        real_close = os.close
        ledger_inode = os.stat(self.fixture.paths["historical_ledger"]).st_ino
        raised = False

        def close_then_fail(fd):
            nonlocal raised
            selected = os.fstat(fd).st_ino == ledger_inode
            real_close(fd)
            if selected and not raised:
                raised = True
                raise OSError("SYNTHETIC-PRIVATE close failure")

        with patch("os.close", side_effect=close_then_fail):
            self.reject("custody-invalid")
        self.assertTrue(raised)
        # A later close error must not replace the first request/artifact failure.
        inputs = self.fixture.inputs(self.module)
        raised = False
        with patch("os.close", side_effect=close_then_fail):
            self.reject("artifact-mismatch", replace(inputs, historical_ledger=replace(
                inputs.historical_ledger, sha256="0" * 64)))

    def test_import_has_no_operational_dependencies_cli_or_persistence_surface(self):
        parameters = inspect.signature(self.module.assess_instances).parameters
        self.assertEqual(list(parameters), ["inputs"])
        self.assertEqual(parameters["inputs"].kind, inspect.Parameter.KEYWORD_ONLY)
        self.assertEqual(parameters["inputs"].default, inspect.Parameter.empty)
        tree = ast.parse((ONTOLOGY / "demo_instances_assessment.py").read_text())
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(n.name.split(".")[0] for n in node.names)
            if isinstance(node, ast.ImportFrom):
                imported.append((node.module or "").split(".")[0])
        forbidden = {"socket", "subprocess", "ctypes", "threading", "multiprocessing",
                     "azure", "openai", "requests", "httpx", "sqlite3", "argparse"}
        self.assertFalse(forbidden.intersection(imported))
        for name in imported:
            self.assertIn(name, sys.stdlib_module_names | {"__future__"})
            self.assertFalse(name.startswith(("demo_", "operator_", "adapters", "foundry")))
        for name in ("main", "cli", "save", "persist", "serialize", "write_assessment"):
            self.assertFalse(hasattr(self.module, name), name)
        # Execute a fresh import under the same runtime guards (source bytes are
        # compiled beforehand, not opened under assessment input custody).
        code = compile(tree, "synthetic-assessment-import", "exec")
        fresh = ModuleType("_synthetic_assessment_isolation")
        with patch.dict(sys.modules, {fresh.__name__: fresh}), isolated_io(self, self.fixture):
            exec(code, fresh.__dict__)  # noqa: S102 -- trusted source, import-side-effect test


if __name__ == "__main__":
    unittest.main()
