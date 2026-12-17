"""Independent real-file custody and supervised, persistent mock SQL tests.

The store persists only dispatched rows, stages DML until COMMIT, and survives
worker death. It is not a SQL engine or proof of Fabric/Driver compatibility.
Retained-format fixtures are synthetic, including the honest failed historical
reconciliation and the 183-operation read trace; no protected data is loaded.
"""

import base64
import fcntl
import io
import json
import os
import re
import sys
import time
import unittest
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from test_demo_publication import (
    CAVEATS,
    NEW_COLUMNS,
    OID,
    OLD_COLUMNS,
    ROLES,
    ROOT,
    STAMP,
    WORKFLOW,
    OfflineCase,
    canonical,
    digest,
    documents,
    record_rows,
    sha,
)

sys.path.insert(0, str(ROOT / "ontology"))
import demo_publication as pub
import demo_publication_custody as custody
import operator_demo_publication as operator
from adapters import demo_publication_odbc as adapter
from adapters.operator_initialization import InitializationError
from adapters.operator_initialization_queries import QUERIES as INITIAL
from adapters.operator_sql_preflight import PreflightError
from demo_population import DemoError
from operational_records import OperationalError

TENANT = "11111111-1111-4111-8111-111111111111"
SUB = "22222222-2222-4222-8222-222222222222"
START, END = "2026-12-17T16:59:00.000000Z", "2026-12-17T17:20:00.000000Z"
ORIGINAL = (
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity",
    "CatalogVersion", "CatalogRevision", "Release", "ReleaseSource",
    "RecordContract", "UseCase", "AssignmentRevision", "SourceSnapshot",
    "Dataset", "DatasetState", "IngestRun", "CalculationRun", "ExecutionBinding",
    "BindingRevision", "ManagedRecord", "RecordRevision", "RecordSegment",
    "RelationshipEndpoint", "EvidenceLink", "DatasetRecord", "DatasetMember",
    "GroupHistory", "HistoryStatus", "AuditTarget", "MutationReceipt",
)
METADATA = ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
            "Q11a", "Q11b", "Q12a", "Q12b")
SETUP = (
    "SET IMPLICIT_TRANSACTIONS OFF;", "SET LOCK_TIMEOUT 15000;",
    "SET ANSI_NULLS ON;", "SET ANSI_PADDING ON;", "SET ANSI_WARNINGS ON;",
    "SET ARITHABORT ON;", "SET CONCAT_NULL_YIELDS_NULL ON;", "SET QUOTED_IDENTIFIER ON;",
    "SET NUMERIC_ROUNDABORT OFF;", "SET XACT_ABORT ON;",
    "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;",
)
PHASES = ("install", "inspect-install", "validate-current", "publish", "inspect-release")
PASS_OLD = (
    ("identity",) + tuple("permission:" + t for t in ORIGINAL + tuple(OLD_COLUMNS))
    + METADATA + ("modules",) + tuple("Q13:" + t for t in ORIGINAL)
    + tuple("count:" + t for t in OLD_COLUMNS) + tuple("rows:" + t for t in OLD_COLUMNS)
)
PASS_ALL = (
    ("identity",) + tuple("permission:" + t for t in ORIGINAL + tuple(OLD_COLUMNS) + tuple(NEW_COLUMNS))
    + METADATA + ("modules",) + tuple("Q13:" + t for t in ORIGINAL)
    + tuple("count:" + t for t in OLD_COLUMNS) + tuple("rows:" + t for t in OLD_COLUMNS)
    + tuple("count:" + t for t in NEW_COLUMNS) + tuple("rows:" + t for t in NEW_COLUMNS)
)
IDLE = {"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
        "implicit_transactions": 0, "isolation_level": 4, "xact_abort": 1}


def project(schema, tables):
    """§19.5 oracle, independent of production projection and order constants."""
    tables = deepcopy(tables)
    roles = {r["import_id"]: r["checkpoint"] for r in tables["DemoImportReceipt"]}
    keys = {"DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
            "DemoCatalog": ("catalog_id", "catalog_version"),
            "DemoRecord": ("catalog_id", "catalog_version", "record_id")}
    result = []
    for table in sorted(ORIGINAL + tuple(OLD_COLUMNS)):
        rows = tables.get(table, [])
        for row in rows:
            if table in ("DemoExtension", "DemoImportReceipt"):
                for key in ("run_id", "installed_at_utc", "recorded_at_utc"):
                    row.pop(key, None)
            if "import_id" in row:
                row["import_id"] = roles[row["import_id"]]
        if table in keys:
            rows.sort(key=lambda r: canonical([r[k] for k in keys[table]]))
        result.append({"name": "ontology_i2." + table, "count": len(rows), "rows": rows})
    return digest({"format": "i2-draft-demo-state-v1", "schema": schema, "tables": result})


def new_schema():
    """Normative new DDL expressed independently of the migration manifest."""
    result = []
    for table, columns in NEW_COLUMNS.items():
        declared, checks, keys, foreign = [], [], [], []
        for column in columns:
            if column.endswith("_bytes"):
                kind, coll = "varbinary(max)", None
            elif column.endswith("_sha256"):
                kind, coll = "char(64)", "Latin1_General_100_BIN2"
                expression = f"DATALENGTH([{column}])=64 AND [{column}] NOT LIKE '%[^0-9a-f]%'"
                if column == "previous_event_sha256":
                    expression = f"[{column}] IS NULL OR ({expression})"
                checks.append((f"CK_{table}_{column}_Hash", expression))
            elif column in ("singleton", "event_sequence"):
                kind, coll = "tinyint", None
            elif column in ("catalog_id", "catalog_version"):
                kind, coll = "nvarchar(128)", "Latin1_General_100_BIN2"
            elif column in ("extension_id", "installed_at_utc", "event_kind"):
                kind = "varchar(64)" if column == "extension_id" else "varchar(32)"
                coll = "Latin1_General_100_BIN2"
            else:
                kind, coll = "uniqueidentifier", None
            declared.append((column, kind, coll, column == "previous_event_sha256"))
        if table == "DemoPublicationExtension":
            keys = [("PK_" + table, "PK", ("singleton",)),
                    ("UQ_" + table + "_Workflow", "UQ", ("workflow_id",)),
                    ("UQ_" + table + "_Run", "UQ", ("install_run_id",))]
            checks.append(("CK_" + table + "_Id",
                           "[singleton]=1 AND [extension_id]='i2-demo-publication-1'"))
        elif table == "DemoPublicationEvent":
            keys = [("PK_" + table, "PK", ("event_sequence",)),
                    ("UQ_" + table + "_Id", "UQ", ("event_id",)),
                    ("UQ_" + table + "_RunKind", "UQ", ("run_id", "event_kind"))]
            checks.extend([
                ("CK_" + table + "_Kind",
                 ("([event_sequence]=1 AND [event_kind]='validated' AND [previous_event_sha256] IS NULL)"
                 " OR ([event_sequence]=2 AND [event_kind]='review-accepted' AND [previous_event_sha256] IS NOT NULL)"
                 " OR ([event_sequence]=3 AND [event_kind]='published' AND [previous_event_sha256] IS NOT NULL)")),
                ("CK_" + table + "_Bytes", "DATALENGTH([event_bytes]) BETWEEN 1 AND 32768")])
            foreign = [("FK_" + table + "_Extension", ("singleton",),
                        "ontology_i2.DemoPublicationExtension", ("singleton",))]
        else:
            keys = [("PK_" + table, "PK", ("catalog_id", "catalog_version")),
                    ("UQ_" + table + "_Id", "UQ", ("release_id",))]
            checks.extend([
                ("CK_" + table + "_Id",
                 "[catalog_id]='quartermaster-supply-chain' AND [catalog_version]='0.1.0'"),
                ("CK_" + table + "_Bytes",
                 ("DATALENGTH([record_snapshot_bytes]) BETWEEN 1 AND 8192 AND "
                 "DATALENGTH([catalog_bytes]) BETWEEN 1 AND 65536 AND "
                 "DATALENGTH([manifest_bytes]) BETWEEN 1 AND 32768"))])
            foreign = [("FK_" + table + "_Extension", ("singleton",),
                        "ontology_i2.DemoPublicationExtension", ("singleton",))]
            foreign += [("FK_" + table + "_" + suffix, (column,),
                         "ontology_i2.DemoPublicationEvent", ("event_id",))
                        for suffix, column in (
                            ("Validation", "validation_event_id"), ("Review", "review_event_id"),
                            ("Publication", "publication_event_id"))]
        result.append(("ontology_i2." + table, declared, keys, checks, foreign, []))
    return result


def engine_metadata(schema, collation, *, installed=False):
    """Engine-shaped fixture compiler from retained schema reference, not SUT output."""
    data = {key: [] for key in METADATA}
    data["Q2"] = [{"schema_id": 7, "principal_id": 1, "exact_name": 1}]
    data["Q12a"] = [{"explicit_permission_count": 0}]
    # Database-wide inventory legitimately includes parent zero/non-target parents.
    data["Q12b"] = [{"object_id": 90001, "parent_id": 0, "internal_type": 3},
                    {"object_id": 90002, "parent_id": 88000, "internal_type": 6}]
    old = [t for t in schema if not t[0].split(".")[1] in NEW_COLUMNS]
    new = [t for t in schema if t[0].split(".")[1] in NEW_COLUMNS]
    ids = {t[0]: 100 + i for i, t in enumerate(old)}
    ids.update({t[0]: 500 + i for i, t in enumerate(new)})
    column_ids, indexes, serial = {}, {}, {False: 1000, True: 11000}

    def expression(value):
        if value is None or type(value) is str:
            return value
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
        result = {name: False if kind == -7 else 0 for name, kind in INITIAL[query].columns}
        result.update(values)
        data[query].append(result)
        return result

    def obj(oid, parent, name, kind):
        row("Q3", object_id=oid, schema_id=7, parent_object_id=parent, type=kind)
        row("Q5", object_id=oid, parent_object_id=parent, name=name, type=kind, principal_id=None)

    def constraint(parent, name, kind, is_new):
        serial[is_new] += 1
        oid = serial[is_new]
        obj(oid, parent, name or "synthetic_" + str(oid), kind)
        return oid

    def index(table, index_id, name, unique, kind, columns, filtered=None):
        indexes[table, tuple(columns)] = index_id
        row("Q11a", object_id=ids[table], index_id=index_id, name=name or "synthetic_index",
            type=1 if kind == "PK" else 2, is_unique=unique,
            is_primary_key=kind == "PK", is_unique_constraint=kind == "UQ",
            has_filter=filtered is not None, filter_definition=filtered)
        for ordinal, column in enumerate(columns, 1):
            row("Q11b", object_id=ids[table], index_id=index_id, index_column_id=ordinal,
                column_id=column_ids[table, column], key_ordinal=ordinal)

    for table, columns, keys, checks, foreign, extra in old + new:
        oid, is_new = ids[table], table.split(".")[1] in NEW_COLUMNS
        obj(oid, 0, table.split(".")[1], "U")
        for ordinal, (name, declared, coll, nullable) in enumerate(columns, 1):
            kind = declared.split("(")[0]
            length = {"uniqueidentifier": 16, "date": 3, "bit": 1, "tinyint": 1,
                      "int": 4, "bigint": 8}.get(kind)
            if length is None:
                width = declared.split("(")[1][:-1]
                length = -1 if width == "max" else int(width) * (2 if kind == "nvarchar" else 1)
            column_ids[table, name] = ordinal
            type_id = {"uniqueidentifier": 36, "date": 40, "bit": 104, "tinyint": 48,
                       "int": 56, "bigint": 127, "varbinary": 165, "varchar": 167,
                       "nvarchar": 231, "char": 175}[kind]
            row("Q6", object_id=oid, column_id=ordinal, name=name, type_schema="sys",
                type_name=kind, system_type_id=type_id, user_type_id=type_id, max_length=length,
                precision={"date": 10, "bit": 1, "tinyint": 3, "int": 10,
                           "bigint": 19}.get(kind, 0),
                collation_name=collation if coll == "$database" else coll, is_nullable=nullable)
        for index_id, (name, kind, names) in enumerate(keys, 1):
            coid = constraint(oid, name, kind, is_new)
            actual_name = name or "synthetic_" + str(coid)
            row("Q7", parent_object_id=oid, object_id=coid, name=actual_name,
                type=kind, unique_index_id=index_id, is_system_named=name is None)
            index(table, index_id, actual_name, True, kind, names)
        for name, definition in checks:
            coid = constraint(oid, name, "C", is_new)
            row("Q8", parent_object_id=oid, object_id=coid, name=name or "synthetic_" + str(coid),
                definition=expression(definition), is_system_named=name is None)
        for index_id, (name, unique, names, filtered) in enumerate(extra, len(keys) + 1):
            index(table, index_id, name, unique, None, names, expression(filtered))
    for table, _, _, _, foreign, _ in old + new:
        for name, source, target, refs in foreign:
            coid = constraint(ids[table], name, "F", table.split(".")[1] in NEW_COLUMNS)
            row("Q9", object_id=coid, name=name or "synthetic_" + str(coid), parent_object_id=ids[table],
                referenced_object_id=ids[target], key_index_id=indexes[target, tuple(refs)],
                is_system_named=name is None)
            for ordinal, (left, right) in enumerate(zip(source, refs, strict=True), 1):
                row("Q10", constraint_object_id=coid, constraint_column_id=ordinal,
                    parent_object_id=ids[table], parent_column_id=column_ids[table, left],
                    referenced_object_id=ids[target], referenced_column_id=column_ids[target, right])
    modules = []
    if installed:
        for number, table in enumerate(NEW_COLUMNS, 20000):
            name, parent = "TR_" + table + "_AppendOnly", ids["ontology_i2." + table]
            obj(number, parent, name, "TR")
            modules.append({
                "object_id": number, "parent_id": parent, "name": name, "is_disabled": False,
                "is_instead_of_trigger": False, "definition": (
                    f"CREATE TRIGGER ontology_i2.{name} ON ontology_i2.{table} "
                    "AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; "
                    "THROW 51019, 'demo-publication-append-only', 1; END;"),
                "uses_ansi_nulls": True, "uses_quoted_identifier": True,
                "is_schema_bound": False, "execute_as_principal_id": None})
    # Preserve the old row order as the engine would; new rows have disjoint IDs.
    for key in METADATA:
        if key == "Q5":
            data[key].sort(key=lambda r: (r["type"], r["name"], r["object_id"]))
        elif key == "Q3":
            data[key].sort(key=lambda r: (r["schema_id"], r["object_id"]))
        elif key == "Q6":
            data[key].sort(key=lambda r: (r["object_id"], r["column_id"]))
    data["modules"] = sorted(modules, key=lambda r: r["name"])
    return data


def server_not_checks(metadata):
    """Synthetic sys.check_constraints spelling; never alter retained inputs."""
    result = deepcopy(metadata)
    parents = {
        row["object_id"] for row in result["Q5"]
        if row["name"] in NEW_COLUMNS and row["type"].rstrip() == "U"
    }
    for row in result["Q8"]:
        if row["parent_object_id"] in parents:
            row["definition"] = re.sub(
                r"(\[[a-z_0-9]+\]) NOT LIKE ('[^']*')",
                r"NOT \1 like \2", row["definition"],
            )
    specific = next(
        row for row in result["Q8"]
        if row["name"] == "CK_DemoPublicationEvent_candidate_sha256_Hash"
    )
    specific["definition"] = (
        "(datalength([candidate_sha256])=(64) AND "
        "NOT [candidate_sha256] like '%[^0-9a-f]%')"
    )
    return result


class PublicationCase(OfflineCase):
    def setUp(self):
        super().setUp()
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.tmp / "ontology" / ".local"
        self.root.mkdir(parents=True, mode=0o700)
        self.work = self.root / "workflow"
        self.work.mkdir(mode=0o700)
        for module in (pub, custody, operator):
            self.enterContext(patch.object(module, "now", return_value=STAMP))
        self.artifacts, self.manifest, self.manifest_raw, self.slices = custody.load_artifacts()
        reference = json.loads(self.artifacts[
            "ontology/migrations/0003_i2_demo_population_corrected.manifest.json"])
        self.schema = reference["after_inventory"]
        self.collation = "SQL_Latin1_General_CP1_CI_AS"
        self.before_metadata = engine_metadata(self.schema, self.collation)
        self.after_metadata = engine_metadata(self.schema + new_schema(), self.collation, installed=True)
        self.tables = self.old_tables(reference)
        self.profile = {
            "host": "synthetic.high-database.fabric.microsoft.us", "database": "SyntheticDatabase",
            "authority": "https://login.microsoftonline.us",
            "scope": "https://database.usgovcloudapi.net/.default",
            "encrypt": True, "trust_server_certificate": False, "hostname_validation": True}
        self.ledger_path = self.root / "held.jsonl"
        genesis = {"format": "i2-draft-demo-ledger-v1", "ledger_id": str(uuid4()),
                   "profile_sha256": digest(self.profile)}
        line = canonical(genesis)
        self.ledger_raw = line + b"\n" + canonical({
            "sequence": 1, "previous_sha256": sha(line), "kind": "intent",
            "data": {"mode": "instances", "write_hold": True, "missing_terminal": True}}) + b"\n"
        self.write(self.ledger_path, self.ledger_raw)
        self.population = {
            "profile": self.profile, "expected_tenant_id": TENANT, "expected_subscription_id": SUB,
            "expected_operator_oid": OID, "expected_sql_principal": "synthetic-human",
            "target_evidence_path": str(self.root / "target.json"), "target_evidence_sha256": "",
            "ledger_path": str(self.ledger_path), "ledger_id": genesis["ledger_id"],
            "ledger_genesis_sha256": sha(line)}
        self.target = {
            **{k: self.population[k] for k in (
                "profile", "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_path", "ledger_id", "ledger_genesis_sha256")},
            "format": "i2-draft-demo-target-v1", "display_database": "ontology_catalog",
            "workspace_name": "ontology", "physical_mapping_verified": True,
            "base_schema_sha256": reference["base_schema_sha256"], "database_collation": self.collation,
            "schema_change_window": {"not_before_utc": "2026-12-15T10:00:00.000000Z",
                                     "expires_utc": "2026-12-15T10:20:00.000000Z",
                                     "reference": "historical-expired-not-renewed"},
            "approval_reference": "synthetic-original"}
        self.write(self.root / "target.json", canonical(self.target))
        self.population["target_evidence_sha256"] = sha(canonical(self.target))
        self.write(self.root / "population.json", canonical(self.population))
        self.baseline = {
            "format": "i2-demo-current-state-baseline-v1",
            "population_config_sha256": digest(self.population),
            "target_evidence_sha256": digest(self.target), "reconciliation": None,
            "reconciliation_review_reference": "independent-synthetic-review",
            "historical_ledger": {
                "path": str(self.ledger_path), "ledger_id": genesis["ledger_id"],
                "genesis_sha256": sha(line), "size_bytes": len(self.ledger_raw),
                "file_sha256": sha(self.ledger_raw)},
            "schema_sha256": digest(self.schema), "projection_sha256": project(self.schema, self.tables),
            "demo_rows_sha256": digest(self.tables),
            "historical_write_evidence": "instances-proof-missing-terminal-absent",
            "historical_session_closure": "unproven", "write_hold": True}
        reconciliation = {
            "format": "i2-draft-demo-evidence-v1", "outcome": "not-applied",
            "code": "readback-mismatch", "acknowledged_ddl": 0,
            "observations": [{"identity": {}, "metadata": {
                k: self.before_metadata[k] for k in METADATA},
                "observed_at_utc": STAMP, "schema": self.schema,
                "tables": {**{t: [] for t in ORIGINAL}, **self.tables}}]}
        self.write(self.root / "reconciliation.json", canonical(reconciliation))
        self.baseline["reconciliation"] = self.ref(self.root / "reconciliation.json")
        self.write(self.root / "baseline.json", canonical(self.baseline))
        old_capture = self.capture({"tables": self.tables, "objects": 0}, installed=False)
        # §19.8 reader passes are not §19.9 acquisition passes. Keep the actual
        # retained five-column identity and SELECT-only permission shapes.
        del old_capture["modules"]
        del old_capture["identity"][0]["create_table"]
        del old_capture["identity"][0]["alter_schema"]
        for table in ORIGINAL + tuple(OLD_COLUMNS):
            del old_capture["permission:" + table][0]["can_insert"]
        read_pass = tuple(operation for operation in PASS_OLD if operation != "modules")
        read_sequence = (tuple(f"setup:{i}" for i in range(1, 10))
                         + ("isolation", "state", "begin", "state")
                         + read_pass + read_pass + ("rollback", "state"))
        trace = []
        for operation in read_sequence:
            rows = old_capture.get(operation, [])
            trace.append({
                "operation": operation, "sql_sha256": sha(("synthetic:" + operation).encode()),
                "started_at_utc": STAMP, "completed_at_utc": STAMP,
                "count": len(rows), "rows_sha256": digest(rows)})
        self.accepted = {
            "format": "i2-demo-read-evidence-v1", "code": None,
            "run_id": "50000000-0000-4000-8000-000000000001",
            "started_at_utc": STAMP, "completed_at_utc": STAMP,
            "input_hashes": {},
            "expected_identity": {k: self.population[k] for k in (
                "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "expected_sql_principal")},
            "validation": "matched-current-state-only", "baseline": self.baseline,
            "target": self.target, "rollback_confirmed": True, "closed": True,
            "worker_dead": True, "worker_exitcode": 0, "cleanup_code": None,
            "dependency": {
                "supplier_id": "DEMO-SUP-001", "part_number": "DEMO-PART-001",
                "program_id": "DEMO-PROG-001", "bom_id": "DEMO-BOM-001",
                "bom_quantity": 2, "sole_source": True, "as_of_date": "2026-12-01"},
            "limitations": [
                "synthetic-current-state-only", "one-synthetic-group-only",
                "draft-not-publication-or-authority", "not-gold-readiness",
                "no-schedule-impact", "no-source-history", "instances-historical-proof-missing",
                "historical-session-closure-unproven", "write-hold-remains"],
            "passes": [old_capture, deepcopy(old_capture)],
            "identity_comparisons": {
                "matched": True, "cloud": "AzureUSGovernment", "human_account": True,
                "claim_inspection_not_signature_verification": True,
                "operator_oid": OID, "tenant_id": TENANT, "subscription_id": SUB,
                "audience": "https://database.usgovcloudapi.net/",
                "issuer": f"https://login.microsoftonline.us/{TENANT}/v2.0",
                "expires_epoch": int(datetime.fromisoformat(STAMP).timestamp()) + 3600,
                "not_before_epoch": int(datetime.fromisoformat(STAMP).timestamp()) - 60},
            "historical_ledger_before_sha256": sha(self.ledger_raw),
            "historical_ledger_after_sha256": sha(self.ledger_raw),
            "provenance": {
                "demo_rows_sha256": digest(self.tables),
                "baseline_sha256": digest(self.baseline),
                "projection_sha256": self.baseline["projection_sha256"],
                "endpoint_links": 4, "evidence_input_links": 5,
                "extension_id": "i2-draft-demo-1", "catalog_id": "quartermaster-supply-chain",
                "catalog_version": "0.1.0", "catalog_status": "draft", "source_id": "quartermaster-gold",
                "catalog_raw_sha256": self.tables["DemoCatalog"][0]["raw_sha256"],
                "catalog_canonical_sha256": self.tables["DemoCatalog"][0]["canonical_sha256"],
                "schema_sha256": self.tables["DemoCatalog"][0]["schema_sha256"],
                "validator_sha256": self.tables["DemoCatalog"][0]["validator_sha256"],
                "dataset_version": "quartermaster-starter-v1",
                "calculation_version": "direct-dependency-v1",
                "receipts": [{key: receipt[key] for key in (
                    "checkpoint", "import_id", "run_id", "recorded_at_utc", "manifest_sha256",
                    "payload_sha256", "catalog_sha256", "row_count")}
                    for receipt in reversed(self.tables["DemoImportReceipt"])],
                "records": [{k: r[k] for k in ("record_id", "key_sha256", "record_sha256")}
                            for role in ROLES for r in self.tables["DemoRecord"] if r["record_id"] == role]},
            "admission": {
                "format": "i2-demo-read-admission-v1", "purpose": "current-state-demo-read-only",
                "admission_id": "50000000-0000-4000-8000-000000000002",
                "run_id": "50000000-0000-4000-8000-000000000001",
                "config_sha256": "d" * 64, "baseline_sha256": digest(self.baseline),
                "query_set_sha256": "a" * 64, "reader_source_sha256": "b" * 64,
                "expected_operator_oid": OID, "not_before_utc": START, "expires_utc": END,
                "max_attempts": 1, "approval_reference": "synthetic-retained-read"},
            "trace": trace}
        self.write(self.root / "accepted.json", canonical(self.accepted))
        reader = {
            "format": "offline-corrected-reader-provenance-v1",
            "source_commit": "305e70102633c8b045f2bb93a9cedc1d597a9557", "write_hold": True,
            "historical_input_sha256": {"baseline": digest(self.baseline)},
            "runtime_query_set_sha256": "a" * 64, "runtime_reader_source_sha256": "b" * 64}
        self.write(self.root / "reader.json", canonical(reader))
        self.write(self.root / "approval-basis.json", b'{"synthetic_owner_handoff":true}')
        self.policy = {
            "format": "i2-demo-publication-policy-v1", "workflow_id": WORKFLOW,
            "population_config_sha256": digest(self.population),
            "target_evidence_sha256": digest(self.target), "baseline_sha256": digest(self.baseline),
            "accepted_read_sha256": digest(self.accepted), "historical_ledger_sha256": sha(self.ledger_raw),
            "custody_directory": str(self.work), "custody_device": self.work.stat().st_dev,
            "custody_inode": self.work.stat().st_ino, "operator_oid": OID,
            "owner_person_ref": "synthetic-owner", "approval_basis": self.ref(self.root / "approval-basis.json"),
            "scope": "new-synthetic-current-contents-publication-only",
            "historical_write_hold": True, "historical_session_closure": "unproven",
            "ordinary_population_admission": "blocked", "technical_review_required": True,
            "human_owner_acceptance_required": True}
        self.write(self.root / "policy.json", canonical(self.policy))
        self.config = {
            "format": "i2-demo-publication-config-v1",
            "population_config": self.ref(self.root / "population.json"),
            "baseline": self.ref(self.root / "baseline.json"),
            "accepted_read": self.ref(self.root / "accepted.json"),
            "reader_provenance": self.ref(self.root / "reader.json"),
            "policy": self.ref(self.root / "policy.json"), "custody_directory": str(self.work)}
        self.config_path = self.root / "config.json"
        self.write(self.config_path, canonical(self.config))
        # Replace ONLY the three protected private byte pins with this fixture's
        # independently serialized equivalents. All loaders/validators run real.
        for key, value in (("POPULATION_SHA256", digest(self.population)),
                           ("TARGET_SHA256", digest(self.target)),
                           ("ACCEPTED_READ_SHA256", digest(self.accepted))):
            self.enterContext(patch.object(custody, key, value))
        self.database = self.root / "store.json"
        self.write(self.database, canonical({"tables": self.tables, "objects": 0}))
        self.trace_path = self.root / "calls.jsonl"
        self.fault = None
        self.permits = {}
        self.results = {}
        self.current = None

    def write(self, path, raw):
        path.write_bytes(raw)
        path.chmod(0o600)

    def ref(self, path):
        return {"path": str(path), "sha256": sha(path.read_bytes())}

    def old_tables(self, migration):
        result = {}
        raw_catalog = self.artifacts["ontology/contracts/fixtures/supply-chain.catalog.json"]
        catalog = json.loads(raw_catalog)
        ids = {"definitions": "00000000-0000-4000-8000-000000000002",
               "instances": "ffffffff-ffff-4fff-8fff-000000000001"}
        receipts = []
        for index, stage in enumerate(("instances", "definitions"), 1):
            raw_manifest = self.artifacts[f"ontology/migrations/0002_i2_demo_{stage}.manifest.json"]
            manifest = json.loads(raw_manifest)
            receipts.append({
                "import_id": ids[stage], "extension_id": "i2-draft-demo-1", "checkpoint": stage,
                "run_id": f"40000000-0000-4000-8000-00000000000{index}",
                "manifest_bytes": raw_manifest.hex(), "manifest_sha256": sha(raw_manifest),
                "payload_sha256": manifest["payload_sha256"], "catalog_sha256": manifest["catalog_sha256"],
                "row_count": 1 if stage == "definitions" else 6,
                "recorded_at_utc": STAMP, "operator_reference": "synthetic-original"})
        result["DemoExtension"] = [{
            "extension_id": "i2-draft-demo-1", "migration_sha256": migration["sql_sha256"],
            "manifest_sha256": sha(self.artifacts[
                "ontology/migrations/0003_i2_demo_population_corrected.manifest.json"]),
            "base_schema_sha256": migration["base_schema_sha256"],
            "run_id": "40000000-0000-4000-8000-000000000003",
            "installed_at_utc": STAMP, "operator_reference": "synthetic-original"}]
        result["DemoImportReceipt"] = receipts
        result["DemoCatalog"] = [{
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "import_id": ids["definitions"], "status": "draft", "raw_bytes": raw_catalog.hex(),
            "raw_sha256": sha(raw_catalog), "canonical_bytes": canonical(catalog).hex(),
            "canonical_sha256": digest(catalog),
            "schema_sha256": sha(self.artifacts["ontology/contracts/catalog.schema.json"]),
            "validator_sha256": sha(self.artifacts["ontology/contracts/validate.py"])}]
        result["DemoRecord"] = record_rows()
        for row in result["DemoRecord"]:
            row["import_id"] = ids["instances"]
        return result

    def capture(self, state, *, installed=True):
        result = deepcopy(self.after_metadata if installed else self.before_metadata)
        result["identity"] = [{
            "database_name": self.profile["database"], "principal_name": "synthetic-human",
            "view_definition": 1, "database_collation": self.collation,
            "schema_owner": "dbo", "create_table": 1, "alter_schema": 1}]
        for table in ORIGINAL + tuple(OLD_COLUMNS) + (tuple(NEW_COLUMNS) if installed else ()):
            result["permission:" + table] = [{"can_select": 1, "can_insert": 1}]
        for table in ORIGINAL:
            result["Q13:" + table] = [{"has_rows": 0}]
        for table in tuple(OLD_COLUMNS) + (tuple(NEW_COLUMNS) if installed else ()):
            rows = state["tables"].get(table, [])
            result["count:" + table] = [{"row_count": len(rows)}]
            result["rows:" + table] = deepcopy(rows)
        return result

    def state(self):
        return json.loads(self.database.read_bytes())

    def event(self, operation):
        with self.trace_path.open("ab") as stream:
            stream.write(canonical({"pid": os.getpid(), "operation": operation}) + b"\n")

    def calls(self):
        return [json.loads(line)["operation"] for line in self.trace_path.read_bytes().splitlines()
                ] if self.trace_path.exists() else []

    def evidence_path(self, mode):
        return self.work / f"{WORKFLOW}.{mode}.evidence.json"

    def evidence(self, mode):
        return json.loads(self.evidence_path(mode).read_bytes())

    def permit(self, mode):
        previous = PHASES[PHASES.index(mode) - 1] if mode in PHASES[1:] else None
        event_rows = self.state()["tables"].get("DemoPublicationEvent", [])
        value = {
            "format": "i2-demo-publication-permit-v1", "mode": mode, "workflow_id": WORKFLOW,
            "permit_id": str(uuid4()), "run_id": str(uuid4()), "config_sha256": digest(self.config),
            "policy_sha256": digest(self.policy), "manifest_sha256": sha(self.manifest_raw),
            "source_set_sha256": digest(self.manifest["source_hashes"]),
            "query_set_sha256": adapter.query_set_sha256(), "expected_operator_oid": OID,
            "expected_event_count": 1 if mode == "publish" else 3 if mode == "inspect-release" else 0,
            "expected_event_tip_sha256": event_rows[-1]["event_sha256"] if event_rows and mode in (
                "publish", "inspect-release") else None,
            "predecessor_evidence": self.ref(self.evidence_path(previous)) if previous else None,
            "original_publish_permit": None,
            "install_recovery": None,
            "inspection_completion": None,
            "owner_approval": self.ref(self.root / "owner.json") if mode in (
                "publish", "inspect-release") else None,
            "technical_review": self.ref(self.root / "review.json") if mode in (
                "publish", "inspect-release") else None,
            "not_before_utc": START, "expires_utc": END, "max_attempts": 1,
            "approval_reference": "synthetic-explicit-owner-handoff"}
        if mode == "inspect-release" and self.evidence("publish")["outcome"] != "committed-unverified":
            value["original_publish_permit"] = self.ref(self.root / "publish.permit.json")
        path = self.root / f"{mode}.permit.json"
        if (self.work / f"{WORKFLOW}.{mode}.attempt").exists():
            # A proposed retry has NEW permit bytes/path. Never overwrite the
            # consumed original required for read-only outcome reconciliation.
            path = self.root / f"{mode}.{value['run_id']}.permit.json"
        self.write(path, canonical(value))
        self.permits[mode], self.current = value, mode
        return path

    def runner(self, argv):
        self.assertTrue((self.work / f"{WORKFLOW}.{self.current}.attempt").exists())
        self.event("cli:" + argv[2])
        if argv[2] == "show":
            return canonical({"environmentName": "AzureUSGovernment", "tenantId": TENANT,
                              "id": SUB, "user": {"type": "user"}})
        epoch = int(datetime.fromisoformat(STAMP).timestamp())
        claims = {"tid": TENANT, "oid": OID,
                  "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
                  "aud": "https://database.usgovcloudapi.net/", "nbf": epoch - 60,
                  "exp": epoch + 3600, "idtyp": "user"}
        token = "e30." + base64.urlsafe_b64encode(canonical(claims)).decode().rstrip("=") + ".c2ln"
        return canonical({"tenant": TENANT, "subscription": SUB, "tokenType": "Bearer",
                          "accessToken": token})

    def factory(self, profile, token, *, deadline, permit, owner, slices):
        self.assertEqual(profile.host, self.profile["host"])
        self.assertIn(".", token)
        self.assertEqual(slices, self.slices)
        self.event("connect")
        case = self

        class Session:
            def __init__(self):
                self.staged = None
                self.locked = False
                self.post = False
                self.pass_number = -1
                self.committed = False

            def dispatch(self, operation, *, row=None, cleanup=False):
                case.event(operation)
                state = self.staged if self.staged is not None else case.state()
                fault = case.fault
                if fault == ("raise", operation):
                    raise RuntimeError("SECRET synthetic diagnostic")
                if fault == ("die", operation):
                    os._exit(19)
                if fault == ("cancel", operation):
                    raise KeyboardInterrupt("SECRET synthetic cancellation")
                if operation == "begin":
                    self.staged = deepcopy(case.state())
                elif operation == "rollback":
                    self.staged = None
                elif operation == "commit":
                    if fault != ("commit", "not-persisted"):
                        case.write(case.database, canonical(self.staged))
                    self.staged = None
                    if fault and fault[0] == "commit":
                        raise RuntimeError("SECRET lost acknowledgement")
                    self.committed = True
                elif operation == "state":
                    result = {**IDLE}
                    if self.staged is not None:
                        result.update(transaction_count=1, transaction_state=1)
                    if fault and fault[0] == "state":
                        result[fault[1]] = fault[2]
                    if fault == ("postcommit", "active") and self.committed:
                        result.update(transaction_count=1, transaction_state=1)
                    return [result]
                elif operation == "lock:extension":
                    if fault == ("race", "events"):
                        self.staged["tables"]["DemoPublicationEvent"] = [{"event_sequence": 1}]
                    return [{"singleton": 1}]
                elif operation == "lock:events":
                    return [{"event_sequence": r["event_sequence"]}
                            for r in state["tables"].get("DemoPublicationEvent", [])]
                elif operation == "lock:release":
                    return [{"catalog_id": r["catalog_id"], "catalog_version": r["catalog_version"]}
                            for r in state["tables"].get("DemoPublishedCatalog", [])]
                elif operation.startswith("ddl:"):
                    ordinal = int(operation.split(":")[1])
                    self.assert_ddl_order(state, ordinal)
                    state["objects"] = ordinal
                    if ordinal <= 3:
                        state["tables"][tuple(NEW_COLUMNS)[ordinal - 1]] = []
                    case.write(case.database, canonical(state))
                elif operation.startswith("insert:"):
                    table = operation.split(":")[1]
                    case.assertIn(table, NEW_COLUMNS)
                    case.assertEqual(set(row), set(NEW_COLUMNS[table]))
                    rows = state["tables"][table]
                    # Model PKs and append-only behavior. No desired rows are
                    # filled in by the fake or borrowed from candidate builders.
                    if table == "DemoPublicationEvent":
                        case.assertNotIn(row["event_sequence"], [r["event_sequence"] for r in rows])
                    else:
                        case.assertFalse(rows, "unique target already exists")
                    rows.append(deepcopy(row))
                    self.post = True
                    if self.staged is None:
                        state["objects"] = 7
                        case.write(case.database, canonical(state))
                elif operation in PASS_ALL:
                    if operation == "identity":
                        self.pass_number += 1
                    installed = state["objects"] >= 7
                    capture = case.capture(state, installed=installed)
                    if fault and fault[0] == "capture":
                        _, _key, mutate, when = fault
                        if when == "all" or when == "post" and self.post or (
                                when == "second" and self.pass_number == 1):
                            mutate(capture)
                    # Accessing a nonexistent table is a test error, not empty.
                    case.assertIn(operation, capture)
                    return deepcopy(capture[operation])
                else:
                    case.assertTrue(operation.startswith("setup:"), operation)
                return []

            def assert_ddl_order(self, state, ordinal):
                case.assertIsNone(self.staged)
                case.assertEqual(state["objects"], ordinal - 1)

            def cancel(self):
                case.event("cancel")

            def close(self):
                case.event("close")
                if case.fault == ("close", "fail"):
                    raise RuntimeError("SECRET close failure")
        return Session()

    def invoke(self, mode, *, path=None):
        self.current = mode
        path = path or self.permit(mode)
        result = pub.run(enabled=True, mode=mode, config_path=str(self.config_path),
                         permit_path=str(path), cli_runner=self.runner, session_factory=self.factory)
        self.assertEqual(self.ledger_path.read_bytes(), self.ledger_raw)
        self.assertEqual({k: self.state()["tables"][k] for k in OLD_COLUMNS}, self.tables)
        self.results[mode] = result
        return result

    def prepare(self, through="validate-current"):
        expected = {"install": "installed-unverified", "inspect-install": "installed-verified",
                    "validate-current": "validated-current", "publish": "committed-unverified"}
        for mode in PHASES[:PHASES.index(through) + 1]:
            if mode == "publish":
                self.approvals()
            result = self.invoke(mode)
            self.assertEqual((result.code, result.outcome), (None, expected[mode]), mode)
        return result

    def approvals(self):
        evidence = self.evidence("validate-current")
        candidate, validation = evidence["candidate"], evidence["new_rows"]["events"][0]
        review = {
            "format": "i2-demo-publication-technical-review-v1", "reviewer_kind": "agent",
            "reviewer_ref": "independent-reviewer", "author_refs": ["backend-author", "candidate-author"],
            "independent_of_authors": True, "candidate_sha256": digest(candidate),
            "validation_event_sha256": validation["event_sha256"],
            "validation_evidence": self.ref(self.evidence_path("validate-current")),
            "policy_sha256": digest(self.policy),
            "source_set_sha256": digest(self.manifest["source_hashes"]),
            "query_set_sha256": adapter.query_set_sha256(), "decision": "approve-current-contents",
            "findings": [], "reviewed_at_utc": STAMP}
        self.write(self.root / "review.json", canonical(review))
        owner = {
            "format": "i2-demo-publication-owner-approval-v1", "workflow_id": WORKFLOW,
            "operator_oid": OID, "owner_person_ref": "synthetic-owner",
            "policy_sha256": digest(self.policy), "target_evidence_sha256": digest(self.target),
            "candidate_sha256": digest(candidate), "validation_event_sha256": validation["event_sha256"],
            "validation_evidence": self.ref(self.evidence_path("validate-current")),
            "technical_review": self.ref(self.root / "review.json"),
            "release_id": str(uuid4()), "review_event_id": str(uuid4()), "publication_event_id": str(uuid4()),
            "decision": "publish-current-synthetic-contents", "accepts_unresolved_import_history": True,
            "accepts_unproven_historical_session_closure": True, "preserves_population_hold": True,
            "permits_hosted_activation": False, "reviewed_at_utc": STAMP,
            "not_before_utc": START, "expires_utc": END, "approval_basis": self.policy["approval_basis"]}
        # This is explicit synthetic OUTSIDE-supervisor input, never a module-
        # issued receipt or a completion reconstructed from successful evidence.
        received = self.results.get("validate-current")
        if received is not None and received.code is None and received.outcome == "validated-current":
            actual_result = received.to_dict()
            owner["validation_completion"] = {
                "format": "i2-demo-publication-validation-completion-v1",
                "workflow_id": WORKFLOW,
                "validation_permit_id": self.permits["validate-current"]["permit_id"],
                "validation_run_id": received.run_id,
                "validation_attempt_sha256": sha(
                    (self.work / f"{WORKFLOW}.validate-current.attempt").read_bytes()),
                "validation_permit_sha256": sha((self.root / "validate-current.permit.json").read_bytes()),
                "validation_evidence_sha256": self.ref(
                    self.evidence_path("validate-current"))["sha256"],
                "attested_by": "synthetic-owner", "operator_oid": OID,
                "transport": "library", "cli_exit_code": None, "received_at_utc": STAMP,
                "successful_result": actual_result,
                "successful_result_sha256": digest(actual_result)}
        self.write(self.root / "owner.json", canonical(owner))
        return owner, review

    def approved_inputs(self):
        self.prepare()
        self.approvals()
        path = self.permit("publish")
        inputs = custody.load_inputs(str(self.config_path), str(path), "publish")
        held = custody.PublicationCustody(inputs)
        try:
            held.open()
            held.scan()  # Supplies retained install bindings; does not reserve.
        finally:
            held.close()
        return inputs


class PublicationRecoveryMetadataTests(PublicationCase):
    def metadata_inputs(self):
        return {
            "manifest": self.manifest,
            "reconciliation": json.loads((self.root / "reconciliation.json").read_bytes()),
        }

    def test_complete_metadata_accepts_prefix_not_without_repairing_observed_definitions(self):
        capture = server_not_checks(self.after_metadata)
        original = deepcopy(capture)
        self.assertIsNone(adapter.validate_metadata(
            capture, self.metadata_inputs(), installed=True))
        self.assertEqual(capture, original)
        self.assertGreater(
            sum("NOT [" in row["definition"] for row in capture["Q8"]), 1)

    def test_equivalent_spelling_does_not_hide_changed_meaning_or_constraint_flags(self):
        capture = server_not_checks(self.after_metadata)
        constraint_name = "CK_DemoPublicationEvent_candidate_sha256_Hash"
        variants = [("positive-like", "definition", (
            "(datalength([candidate_sha256])=(64) AND "
            "[candidate_sha256] like '%[^0-9a-f]%')"))]
        variants += [(field, field, True) for field in (
            "is_disabled", "is_not_trusted", "is_not_for_replication", "is_system_named")]
        for label, field, value in variants:
            with self.subTest(case=label):
                changed = deepcopy(capture)
                constraint = next(r for r in changed["Q8"] if r["name"] == constraint_name)
                constraint[field] = value
                with self.assertRaises(pub.PublicationError) as caught:
                    adapter.validate_metadata(changed, self.metadata_inputs(), installed=True)
                self.assertEqual(caught.exception.code, "schema-mismatch")

    def test_prefix_normalization_retains_column_trigger_and_database_wide_inventory_checks(self):
        capture = server_not_checks(self.after_metadata)
        for fault in ("column-ordinal", "column-nullability", "trigger", "Q12b"):
            with self.subTest(fault=fault):
                changed = deepcopy(capture)
                if fault.startswith("column-"):
                    table = next(r for r in changed["Q5"] if r["name"] == "DemoPublicationEvent")
                    column = next(r for r in changed["Q6"] if r["object_id"] == table["object_id"])
                    if fault == "column-ordinal":
                        column["column_id"] = 99
                    else:
                        column["is_nullable"] = not column["is_nullable"]
                elif fault == "trigger":
                    changed["modules"][0]["uses_ansi_nulls"] = False
                else:
                    changed["Q12b"][0]["internal_type"] = 99
                with self.assertRaises(pub.PublicationError) as caught:
                    adapter.validate_metadata(changed, self.metadata_inputs(), installed=True)
                self.assertEqual(caught.exception.code, "schema-mismatch")

    def test_new_permit_recovery_member_is_required_and_always_null_for_install(self):
        path = self.permit("install")
        original = json.loads(path.read_bytes())
        variants = []
        missing = deepcopy(original)
        del missing["install_recovery"]
        variants.append(missing)
        variants.append({**original, "install_recovery": self.ref(self.root / "baseline.json")})
        variants.append({**original, "inspection_completion": self.ref(self.root / "baseline.json")})
        for permit in variants:
            with self.subTest(has_recovery="install_recovery" in permit):
                self.write(path, canonical(permit))
                result = self.invoke("install", path=path)
                self.assertEqual(result.code, "approval-denied")
                self.assertIsNone(result.run_id)
                self.assertEqual(self.calls(), [])
                self.assertEqual(list(self.work.iterdir()), [])


class PublicationInstallRecoveryCase(PublicationCase):
    """Entirely synthetic failed history and inert old-source byte snapshots.

    Only private retained-anchor values are substituted. Grammar, metadata,
    custody, report validation and the supervised worker remain production code.
    No old source snapshot is ever imported or executed.
    """

    def recovery_packet(self):
        self.after_metadata = server_not_checks(self.after_metadata)
        changed = (
            "ontology/adapters/demo_publication_odbc.py", "ontology/demo_publication.py",
            "ontology/demo_publication_custody.py", "ontology/operator_demo_publication.py",
        )
        self.old_artifacts = dict(self.artifacts)
        for path in changed:
            self.old_artifacts[path] = (
                "# Inert synthetic historical source; not executable recovery authority.\n"
                "# " + path + "\n"
            ).encode("ascii")
        self.old_manifest = {
            **deepcopy(self.manifest),
            "source_hashes": {path: sha(raw) for path, raw in self.old_artifacts.items()},
        }
        archive = self.root / "original-source-snapshots"
        archive.mkdir(mode=0o700)
        original_sources = []
        for index, path in enumerate(sorted(self.old_artifacts)):
            stored = archive / f"{index:02}.bytes"
            self.write(stored, self.old_artifacts[path])
            original_sources.append({"repository_path": path, "artifact": self.ref(stored)})
        self.old_manifest_path = archive / "original.manifest.json"
        self.write(self.old_manifest_path, canonical(self.old_manifest))
        self.historical_permit_path = self.root / "install.permit.json"
        self.historical_permit = {
            "format": "i2-demo-publication-permit-v1", "mode": "install",
            "workflow_id": WORKFLOW, "permit_id": "60000000-0000-4000-8000-000000000001",
            "run_id": "60000000-0000-4000-8000-000000000002",
            "config_sha256": digest(self.config), "policy_sha256": digest(self.policy),
            "manifest_sha256": digest(self.old_manifest),
            "source_set_sha256": digest(self.old_manifest["source_hashes"]),
            "query_set_sha256": digest(self.old_manifest["registry"]),
            "expected_operator_oid": OID, "expected_event_count": 0,
            "expected_event_tip_sha256": None, "predecessor_evidence": None,
            "original_publish_permit": None, "owner_approval": None, "technical_review": None,
            "not_before_utc": START, "expires_utc": END, "max_attempts": 1,
            "approval_reference": "synthetic-historical-install-handoff",
        }
        self.write(self.historical_permit_path, canonical(self.historical_permit))
        self.permits["install"] = self.historical_permit
        self.historical_attempt_path = self.work / f"{WORKFLOW}.install.attempt"
        self.historical_attempt = {
            "format": "i2-demo-publication-attempt-v1", "mode": "install",
            "workflow_id": WORKFLOW, "permit_id": self.historical_permit["permit_id"],
            "run_id": self.historical_permit["run_id"],
            "config_sha256": digest(self.config), "policy_sha256": digest(self.policy),
            "permit_sha256": digest(self.historical_permit), "started_at_utc": STAMP,
        }
        self.write(self.historical_attempt_path, canonical(self.historical_attempt))
        self.original_extension = {
            "singleton": 1, "extension_id": "i2-demo-publication-1", "workflow_id": WORKFLOW,
            "install_run_id": self.historical_permit["run_id"], "installed_at_utc": STAMP,
            "migration_sha256": self.old_manifest["sql_sha256"],
            "manifest_sha256": digest(self.old_manifest), "policy_sha256": digest(self.policy),
            **{key: self.policy[key] for key in (
                "target_evidence_sha256", "historical_ledger_sha256", "baseline_sha256")},
        }
        state = {
            "objects": 7,
            "tables": {**deepcopy(self.tables),
                       "DemoPublicationExtension": [deepcopy(self.original_extension)],
                       "DemoPublicationEvent": [], "DemoPublishedCatalog": []},
        }
        self.write(self.database, canonical(state))
        capture = self.capture(state)
        pre = self.capture({"objects": 0, "tables": self.tables}, installed=False)
        writes = tuple(f"ddl:{n}" for n in range(1, 7)) + ("insert:DemoPublicationExtension",)
        sequence = (
            ("identity-cli", "connect") + tuple(f"setup:{n}" for n in range(1, 12))
            + ("state", "begin", "state") + PASS_OLD + PASS_OLD + ("rollback", "state")
            + writes + ("state", "begin", "state") + PASS_ALL + PASS_ALL
            + ("rollback", "state")
        )
        fingerprints = {
            **{op: row["sql_sha256"] for op, row in self.old_manifest["registry"]["queries"].items()},
            **self.old_manifest["registry"]["controls"],
            **{op: row["sha256"] for op, row in zip(
                writes, self.old_manifest["submissions"], strict=True)},
        }
        dispatches = [{
            "operation": operation, "sql_sha256": fingerprints.get(operation),
            "started_at_utc": STAMP, "completed_at_utc": STAMP, "code": None,
        } for operation in sequence]
        retained_paths = [
            self.config_path, self.root / "policy.json", self.root / "population.json",
            self.root / "target.json", self.root / "baseline.json",
            self.root / "reconciliation.json", self.root / "accepted.json",
            self.root / "reader.json", self.root / "approval-basis.json",
            self.ledger_path, self.historical_attempt_path, self.historical_permit_path,
        ]
        self.failed_install = {
            "format": "i2-demo-publication-evidence-v1", "mode": "install",
            "workflow_id": WORKFLOW, "run_id": self.historical_permit["run_id"],
            "permit_sha256": digest(self.historical_permit),
            "input_hashes": {str(path): sha(path.read_bytes()) for path in retained_paths},
            "started_at_utc": STAMP, "completed_at_utc": STAMP,
            "identity_comparisons": deepcopy(self.accepted["identity_comparisons"]),
            "dispatches": dispatches, "passes": [capture, deepcopy(capture)], "candidate": None,
            "new_rows": {"acknowledged_ddl": 7, "pre_install_passes": [pre, deepcopy(pre)],
                         "installed_capture": None},
            "commit_attempted": False, "commit_acknowledged": False,
            "rollback_confirmed": True, "idle_confirmed": True, "closed": True,
            "worker_dead": True, "worker_exitcode": 0, "code": "partial-ddl",
            "cleanup_code": None, "outcome": "failed",
            "historical_ledger_before_sha256": sha(self.ledger_raw),
            "historical_ledger_after_sha256": sha(self.ledger_raw), "caveats": CAVEATS,
        }
        self.write(self.evidence_path("install"), canonical(self.failed_install))
        self.declaration_path = self.root / "recovery.json"
        self.report_path = self.root / "recovery-validation.json"
        self.declaration = {
            "format": "i2-demo-publication-install-recovery-v1",
            "purpose": "one-failed-install-parser-compatibility", "workflow_id": WORKFLOW,
            "config_sha256": digest(self.config), "policy_sha256": digest(self.policy),
            "custody_device": self.work.stat().st_dev, "custody_inode": self.work.stat().st_ino,
            "install_attempt": self.ref(self.historical_attempt_path),
            "install_permit": self.ref(self.historical_permit_path),
            "failed_install_evidence": self.ref(self.evidence_path("install")),
            "original_manifest": self.ref(self.old_manifest_path),
            "original_sources": original_sources,
            "original_source_set_sha256": digest(self.old_manifest["source_hashes"]),
            "query_set_sha256": digest(self.old_manifest["registry"]),
            "original_extension_rows_sha256": digest([self.original_extension]),
            "corrected_manifest_sha256": sha(self.manifest_raw),
            "corrected_source_set_sha256": digest(self.manifest["source_hashes"]),
            "changed_source_paths": list(changed), "owner_person_ref": "synthetic-owner",
            "approval_basis": "existing-target-approval-exact-parser-recovery",
            "review_reference": "independent-synthetic-parser-and-lineage-review",
            "offline_validation": None,
        }
        self.recovery_anchors = {
            "workflow_id": WORKFLOW, "run_id": self.historical_permit["run_id"],
            "permit_id": self.historical_permit["permit_id"],
            "attempt": digest(self.historical_attempt), "permit": digest(self.historical_permit),
            "evidence": digest(self.failed_install), "config": digest(self.config),
            "policy": digest(self.policy), "manifest": digest(self.old_manifest),
            "source": digest(self.old_manifest["source_hashes"]),
            "query": digest(self.old_manifest["registry"]), "sql": self.old_manifest["sql_sha256"],
            "extension": digest([self.original_extension]),
        }
        for module in (pub, custody):
            self.enterContext(patch.object(module, "RECOVERY_ANCHORS", self.recovery_anchors))
        repository_bytes = custody.repository_bytes

        def historical_fixture_bytes(path, *args, **kwargs):
            # Match the independent synthetic old-manifest Ref to the
            # repository's retained-artifact identity check too. Every other
            # repository artifact still goes through the real byte reader.
            if path == "ontology/migrations/0004_i2_demo_publication.manifest.json":
                return self.old_manifest_path.read_bytes()
            return repository_bytes(path, *args, **kwargs)

        self.enterContext(patch.object(custody, "repository_bytes", historical_fixture_bytes))
        self.expected_recovery_report = self.report_oracle()
        self.write(self.report_path, canonical(self.expected_recovery_report))
        self.declaration["offline_validation"] = self.ref(self.report_path)
        self.write(self.declaration_path, canonical(self.declaration))
        self.original_packet = {
            path: path.read_bytes() for path in retained_paths + [
                self.evidence_path("install"), self.old_manifest_path,
                *(Path(item["artifact"]["path"]) for item in original_sources),
            ]
        }

    def report_oracle(self):
        # Twenty CHECKs come from the independent new_schema() DDL fixture:
        # extension 7, event 5, published catalog 8, not from SUT counters.
        declaration = {key: value for key, value in self.declaration.items()
                       if key != "offline_validation"}
        return {
            "format": "i2-demo-publication-recovery-validation-v1",
            "binding_sha256": digest({
                "format": "i2-demo-publication-recovery-binding-v1",
                "declaration": declaration,
            }),
            "failed_install_evidence_sha256": digest(self.failed_install),
            "original_manifest_sha256": digest(self.old_manifest),
            "corrected_manifest_sha256": sha(self.manifest_raw),
            "original_source_set_sha256": digest(self.old_manifest["source_hashes"]),
            "corrected_source_set_sha256": digest(self.manifest["source_hashes"]),
            "query_set_sha256": digest(self.old_manifest["registry"]),
            "captures": [{
                "capture_sha256": digest(capture),
                "predicate_count": 20, "validated_predicate_count": 20,
            } for capture in self.failed_install["passes"]],
            "original_extension_rows_sha256": digest([self.original_extension]),
            "checks": ["historical-bindings", "sql-registry-unchanged", "source-delta-exact",
                       "pre-install-originals", "complete-installed-metadata", "all-predicates",
                       "original-payloads", "immutable-extension", "new-counts"],
            "outcome": "retained-captures-valid", "code": None,
        }

    def permit(self, mode):
        path = super().permit(mode)
        value = json.loads(path.read_bytes())
        value["install_recovery"] = self.ref(self.declaration_path)
        completion = self.root / "inspection-completion.json"
        value["inspection_completion"] = (
            self.ref(completion) if completion.exists()
            and mode in ("validate-current", "publish", "inspect-release") else None)
        if mode == "inspect-install":
            value["predecessor_evidence"] = self.ref(self.evidence_path("install"))
            if not hasattr(self, "inspection_permit_path"):
                self.inspection_permit_path = path
        self.write(path, canonical(value))
        self.permits[mode] = value
        return path

    def attest_received_inspection(self, result, *, transport="library", cli_exit_code=None):
        """Synthetic external human input, only from an actually received return."""
        # The CLI alternative receives the actual decoded main() output, not a
        # result reconstructed from durable inspection evidence.
        public_result = (
            deepcopy(result) if type(result) is dict and transport == "cli"
            else result.to_dict() if result is not None and hasattr(result, "to_dict") else None)
        if (public_result is None or public_result["code"] is not None
                or public_result["phase"] != "inspect-install"
                or public_result["outcome"] != "installed-verified"
                or transport not in ("library", "cli")
                or transport == "library" and cli_exit_code is not None
                or transport == "cli" and (type(cli_exit_code) is not int or cli_exit_code != 0)):
            raise ValueError("successful post-return inspection was not observed")
        receipt = {
            "format": "i2-demo-publication-inspection-completion-v1",
            "workflow_id": WORKFLOW, "install_recovery": self.ref(self.declaration_path),
            "inspection_permit": self.ref(self.inspection_permit_path),
            "inspection_permit_id": self.permits["inspect-install"]["permit_id"],
            "inspection_run_id": public_result["run_id"],
            "inspection_attempt_sha256": sha(
                (self.work / f"{WORKFLOW}.inspect-install.attempt").read_bytes()),
            "inspection_evidence_sha256": self.ref(self.evidence_path("inspect-install"))["sha256"],
            "attested_by": "synthetic-owner", "operator_oid": OID,
            "transport": transport, "cli_exit_code": cli_exit_code, "received_at_utc": STAMP,
            "successful_result": public_result,
            "successful_result_sha256": digest(public_result),
        }
        self.write(self.root / "inspection-completion.json", canonical(receipt))
        return receipt

    def detached_inputs(self):
        path = self.permit("validate-artifacts")
        return {
            "config": deepcopy(self.config), "policy": deepcopy(self.policy),
            "permit": json.loads(path.read_bytes()), "mode": "validate-artifacts",
            "baseline": deepcopy(self.baseline), "population": deepcopy(self.population),
            "target": deepcopy(self.target),
            "reconciliation": json.loads((self.root / "reconciliation.json").read_bytes()),
            "artifacts": dict(self.artifacts), "manifest": deepcopy(self.manifest),
            "config_path": str(self.config_path), "permit_path": str(path),
            "snapshots": SimpleNamespace(raw={
                str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()
            }),
            "recovery": {
                "declaration": deepcopy(self.declaration), "manifest": deepcopy(self.old_manifest),
                "attempt": deepcopy(self.historical_attempt), "permit": deepcopy(self.historical_permit),
                "evidence": deepcopy(self.failed_install),
                "source_hashes": dict(self.old_manifest["source_hashes"]),
            },
        }

    def rebind_failed_history(self):
        """Coherent synthetic hash chain so deep negative cases reach their predicate."""
        self.write(self.evidence_path("install"), canonical(self.failed_install))
        self.declaration["failed_install_evidence"] = self.ref(self.evidence_path("install"))
        self.recovery_anchors["evidence"] = digest(self.failed_install)
        self.write(self.declaration_path, canonical(self.declaration))

    def bind_detached_history(self, inputs):
        recovery = inputs["recovery"]
        declaration, raw = recovery["declaration"], inputs["snapshots"].raw
        historical_hash = digest(recovery["permit"])
        historical_ref = declaration["install_permit"]
        raw[historical_ref["path"]] = canonical(recovery["permit"])
        historical_ref["sha256"] = historical_hash
        recovery["attempt"]["permit_sha256"] = historical_hash
        attempt_ref = declaration["install_attempt"]
        raw[attempt_ref["path"]] = canonical(recovery["attempt"])
        attempt_ref["sha256"] = digest(recovery["attempt"])
        evidence = recovery["evidence"]
        evidence["permit_sha256"] = historical_hash
        evidence["input_hashes"][historical_ref["path"]] = historical_hash
        evidence["input_hashes"][attempt_ref["path"]] = attempt_ref["sha256"]
        evidence_ref = declaration["failed_install_evidence"]
        raw[evidence_ref["path"]] = canonical(evidence)
        evidence_ref["sha256"] = digest(evidence)
        return {
            **self.recovery_anchors, "permit": historical_hash,
            "attempt": attempt_ref["sha256"], "evidence": evidence_ref["sha256"],
        }

    def assert_preidentity_refusal(self, mode, code, *, path=None):
        before, calls = self.state(), self.calls()
        result = self.invoke(mode, path=path)
        self.assertEqual(result.code, code)
        self.assertIsNone(result.run_id)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.calls(), calls)
        self.assertFalse((self.work / f"{WORKFLOW}.{mode}.attempt").exists())


class PublicationInstallRecoveryTests(PublicationInstallRecoveryCase):
    def test_pure_report_validates_both_full_captures_preserves_null_failed_history_and_no_io(self):
        self.recovery_packet()
        inputs = self.detached_inputs()
        original = deepcopy(inputs["recovery"])
        forbidden = Mock(side_effect=AssertionError("pure recovery validation performed I/O"))
        with patch("builtins.open", forbidden), patch.object(Path, "read_bytes", forbidden), patch(
                "os.open", forbidden), patch.object(custody.PublicationCustody, "reserve", forbidden):
            actual = pub.validate_retained_install(inputs)
        self.assertEqual(actual, self.expected_recovery_report)
        self.assertEqual(inputs["recovery"], original)
        self.assertEqual(self.calls(), [])
        self.assertIsNone(self.failed_install["new_rows"]["installed_capture"])
        for path, raw in self.original_packet.items():
            self.assertEqual(path.read_bytes(), raw)
        self.declaration["offline_validation"] = None
        self.write(self.declaration_path, canonical(self.declaration))
        self.assertEqual(pub.validate_retained_install(self.detached_inputs()), actual)

    def test_pure_gate_checks_later_predicates_payloads_permissions_modules_and_both_prepasses(self):
        self.recovery_packet()
        original = deepcopy(self.failed_install)
        for fault, code in (
            ("later-check", "schema-mismatch"), ("old-data", "drift-detected"),
            ("visibility", "permission-denied"), ("module", "schema-mismatch"),
            ("prepass", "schema-mismatch"), ("second-capture", "publication-latched"),
        ):
            with self.subTest(fault=fault):
                self.failed_install = deepcopy(original)
                captures = self.failed_install["passes"]
                if fault == "later-check":
                    for capture in captures:
                        row = next(r for r in capture["Q8"]
                                   if r["name"] == "CK_DemoPublishedCatalog_Bytes")
                        row["definition"] = row["definition"].replace("65536", "65535")
                elif fault == "old-data":
                    for capture in captures:
                        capture["rows:DemoRecord"][0]["as_of_date"] = "2026-11-30"
                elif fault == "visibility":
                    for capture in captures:
                        capture["permission:DemoRecord"][0]["can_select"] = 0
                elif fault == "module":
                    for capture in captures:
                        capture["modules"][-1]["uses_quoted_identifier"] = False
                elif fault == "prepass":
                    for capture in self.failed_install["new_rows"]["pre_install_passes"]:
                        capture["Q12b"][0]["internal_type"] = 99
                else:
                    captures[1]["Q12b"][0]["internal_type"] = 99
                self.rebind_failed_history()
                with self.assertRaises(pub.PublicationError) as caught:
                    pub.validate_retained_install(self.detached_inputs())
                self.assertEqual(caught.exception.code, code)

    def test_failed_install_acknowledgements_cleanup_and_historical_windows_are_not_renewed(self):
        self.recovery_packet()
        original = deepcopy(self.failed_install)
        variants = [("acknowledged_ddl", count) for count in (6, 8, True)]
        variants += [(field, value) for field, value in (
            ("installed_capture", original["passes"][0]),
            ("closed", False), ("worker_dead", False), ("worker_exitcode", True),
            ("rollback_confirmed", False), ("idle_confirmed", False),
            ("cleanup_code", "cleanup-failed"), ("commit_attempted", True),
            ("commit_acknowledged", True), ("code", "sql-failed"),
        )]
        for field, value in variants:
            with self.subTest(field=field, value_type=type(value).__name__):
                self.failed_install = deepcopy(original)
                if field in ("acknowledged_ddl", "installed_capture"):
                    self.failed_install["new_rows"][field] = value
                else:
                    self.failed_install[field] = value
                self.rebind_failed_history()
                with self.assertRaises(pub.PublicationError) as caught:
                    pub.validate_retained_install(self.detached_inputs())
                self.assertEqual(caught.exception.code, "publication-latched")
        self.failed_install = deepcopy(original)
        self.rebind_failed_history()
        for expires in ("2026-12-17T17:02:59.000000Z", "2026-12-17T17:30:01.000000Z"):
            with self.subTest(historical_expiry=expires):
                changed = self.detached_inputs()
                # Preserve raw/Ref/consumed hashes as well as parsed fields:
                # only the historical reservation-window predicate should fail.
                historical = changed["recovery"]["permit"]
                historical["expires_utc"] = expires
                old_ref = changed["recovery"]["declaration"]["install_permit"]
                historical_hash = digest(historical)
                changed["snapshots"].raw[old_ref["path"]] = canonical(historical)
                old_ref["sha256"] = historical_hash
                changed["recovery"]["attempt"]["permit_sha256"] = historical_hash
                attempt_ref = changed["recovery"]["declaration"]["install_attempt"]
                changed["snapshots"].raw[attempt_ref["path"]] = canonical(changed["recovery"]["attempt"])
                attempt_ref["sha256"] = digest(changed["recovery"]["attempt"])
                evidence = changed["recovery"]["evidence"]
                evidence["permit_sha256"] = historical_hash
                evidence["input_hashes"][old_ref["path"]] = historical_hash
                evidence["input_hashes"][attempt_ref["path"]] = attempt_ref["sha256"]
                evidence_ref = changed["recovery"]["declaration"]["failed_install_evidence"]
                changed["snapshots"].raw[evidence_ref["path"]] = canonical(evidence)
                evidence_ref["sha256"] = digest(evidence)
                anchors = {
                    **self.recovery_anchors, "permit": historical_hash,
                    "attempt": attempt_ref["sha256"], "evidence": evidence_ref["sha256"],
                }
                with patch.object(pub, "RECOVERY_ANCHORS", anchors):
                    with self.assertRaises(pub.PublicationError) as caught:
                        pub.validate_retained_install(changed)
                self.assertEqual(caught.exception.code, "approval-denied")

    def test_pure_old_new_artifact_and_registry_equivalence_cannot_be_asserted_by_totals(self):
        self.recovery_packet()
        for fault in ("SQL", "registry", "source", "delta", "extension"):
            with self.subTest(fault=fault):
                changed = self.detached_inputs()
                if fault == "SQL":
                    changed["artifacts"]["ontology/migrations/0004_i2_demo_publication.sql"] += b"\n"
                elif fault == "registry":
                    changed["manifest"]["registry"]["lock_order"].reverse()
                elif fault == "source":
                    changed["recovery"]["source_hashes"]["ontology/operational_records.py"] = "0" * 64
                elif fault == "delta":
                    changed["recovery"]["declaration"]["changed_source_paths"].pop()
                else:
                    for capture in changed["recovery"]["evidence"]["passes"]:
                        capture["rows:DemoPublicationExtension"][0]["manifest_sha256"] = sha(self.manifest_raw)
                with self.assertRaises(pub.PublicationError) as caught:
                    pub.validate_retained_install(changed)
                self.assertEqual(caught.exception.code, "artifact-mismatch")

    def test_hash_consistent_wrong_consumed_ids_operator_and_historical_dto_are_rejected(self):
        self.recovery_packet()
        cases = (
            ("attempt", "run_id", str(uuid4()), "custody-invalid"),
            ("permit", "permit_id", str(uuid4()), "custody-invalid"),
            ("evidence", "workflow_id", str(uuid4()), "custody-invalid"),
            ("permit", "expected_operator_oid", str(uuid4()), "approval-denied"),
            ("permit", "install_recovery", None, "approval-denied"),
            ("attempt", "mode", "inspect-install", "custody-invalid"),
        )
        for part, field, value, code in cases:
            with self.subTest(part=part, field=field):
                inputs = self.detached_inputs()
                inputs["recovery"][part][field] = value
                anchors = self.bind_detached_history(inputs)
                with patch.object(pub, "RECOVERY_ANCHORS", anchors):
                    with self.assertRaises(pub.PublicationError) as caught:
                        pub.validate_retained_install(inputs)
                self.assertEqual(caught.exception.code, code)

    def test_whole_original_extension_array_binds_each_of_its_eleven_columns(self):
        self.recovery_packet()
        original = deepcopy(self.failed_install)
        replacements = {
            "singleton": 2, "extension_id": "other-extension", "workflow_id": str(uuid4()),
            "install_run_id": str(uuid4()), "installed_at_utc": "2026-12-17T17:00:01.000000Z",
            "migration_sha256": "0" * 64, "manifest_sha256": "0" * 64,
            "policy_sha256": "0" * 64, "target_evidence_sha256": "0" * 64,
            "historical_ledger_sha256": "0" * 64, "baseline_sha256": "0" * 64,
        }
        self.assertEqual(set(replacements), set(NEW_COLUMNS["DemoPublicationExtension"]))
        for field, value in replacements.items():
            with self.subTest(field=field):
                self.failed_install = deepcopy(original)
                for capture in self.failed_install["passes"]:
                    capture["rows:DemoPublicationExtension"][0][field] = value
                self.rebind_failed_history()
                with self.assertRaises(pub.PublicationError) as caught:
                    pub.validate_retained_install(self.detached_inputs())
                self.assertEqual(caught.exception.code, "artifact-mismatch")

    def test_original_source_raw_tampering_and_unprotected_snapshots_stop_before_reservation(self):
        self.recovery_packet()
        ref = self.declaration["original_sources"][0]["artifact"]
        path = Path(ref["path"])
        original = path.read_bytes()
        self.write(path, original + b"\n")
        self.assert_preidentity_refusal("inspect-install", "artifact-mismatch")
        self.write(path, original)
        path.chmod(0o644)
        try:
            self.assert_preidentity_refusal("inspect-install", "custody-invalid")
        finally:
            path.chmod(0o600)

    def test_fresh_inspection_is_two_pass_readonly_single_use_and_preserves_original_extension(self):
        self.recovery_packet()
        result = self.invoke("inspect-install")
        self.assertEqual((result.code, result.outcome), (None, "installed-verified"))
        evidence = self.evidence("inspect-install")
        self.assertEqual(evidence["passes"], self.failed_install["passes"])
        self.assertEqual(evidence["new_rows"], {"events": [], "release": None})
        operations = [d["operation"] for d in evidence["dispatches"]]
        self.assertEqual(operations.count("begin"), 1)
        self.assertEqual(operations.count("rollback"), 1)
        self.assertFalse(any(op.startswith(("ddl:", "insert:", "lock:")) or op == "commit"
                             for op in operations))
        for key in ("rollback_confirmed", "idle_confirmed", "closed", "worker_dead"):
            self.assertIs(evidence[key], True)
        for ref in (
            self.ref(self.declaration_path), self.ref(self.report_path),
            self.declaration["install_attempt"], self.declaration["install_permit"],
            self.declaration["failed_install_evidence"], self.declaration["original_manifest"],
            *(item["artifact"] for item in self.declaration["original_sources"]),
        ):
            self.assertEqual(evidence["input_hashes"][ref["path"]], ref["sha256"])
        calls = self.calls()
        self.assertEqual(self.invoke("inspect-install").code, "attempt-consumed")
        self.assertEqual(self.calls(), calls)
        self.assertEqual(self.state()["tables"]["DemoPublicationExtension"], [self.original_extension])
        for path, raw in self.original_packet.items():
            self.assertEqual(path.read_bytes(), raw)

    def test_recovery_report_and_closed_lineage_fail_before_inspection_reservation(self):
        self.recovery_packet()
        original = deepcopy(self.declaration)
        cases = (
            ("extra", True, "approval-denied"),
            ("purpose", "adopt-any-partial-install", "approval-denied"),
            ("owner_person_ref", "another-owner", "approval-denied"),
            ("workflow_id", str(uuid4()), "approval-denied"),
            ("custody_inode", self.work.stat().st_ino + 1, "custody-invalid"),
            ("corrected_source_set_sha256", "0" * 64, "approval-denied"),
            ("offline_validation", None, "publication-latched"),
        )
        for key, value, code in cases:
            with self.subTest(field=key):
                self.write(self.declaration_path, canonical({**original, key: value}))
                self.assert_preidentity_refusal("inspect-install", code)
        self.write(self.declaration_path, canonical(original))
        report = deepcopy(self.expected_recovery_report)
        report["captures"][1]["validated_predicate_count"] = 19
        self.write(self.report_path, canonical(report))
        self.write(self.declaration_path, canonical({
            **original, "offline_validation": self.ref(self.report_path)}))
        self.assert_preidentity_refusal("inspect-install", "publication-latched")

    def test_recovery_requires_inspection_then_same_lineage_and_actual_human_completion_before_publish(self):
        self.recovery_packet()
        # A fresh validation permit cannot substitute failed install evidence
        # for the absent corrected inspection. Do not fabricate its phase file.
        premature_path = self.permit("inspect-install")
        premature = json.loads(premature_path.read_bytes())
        premature["mode"] = "validate-current"
        self.write(premature_path, canonical(premature))
        self.assert_preidentity_refusal(
            "validate-current", "publication-latched", path=premature_path)
        inspection = self.invoke("inspect-install")
        self.assertEqual(inspection.outcome, "installed-verified")
        self.attest_received_inspection(inspection)
        validation = self.invoke("validate-current")
        self.assertEqual((validation.code, validation.outcome), (None, "validated-current"))
        candidate = self.evidence("validate-current")["candidate"]
        self.assertEqual(candidate["source_set_sha256"], digest(self.manifest["source_hashes"]))
        self.assertNotEqual(candidate["source_set_sha256"], digest(self.old_manifest["source_hashes"]))
        owner, _ = self.approvals()
        without_receipt = deepcopy(owner)
        del without_receipt["validation_completion"]
        self.write(self.root / "owner.json", canonical(without_receipt))
        self.assert_preidentity_refusal("publish", "publication-latched")
        self.write(self.root / "owner.json", canonical(owner))
        path = self.permit("publish")
        permit = json.loads(path.read_bytes())
        for field, value in (
            ("install_recovery", None),
            ("manifest_sha256", digest(self.old_manifest)),
            ("source_set_sha256", digest(self.old_manifest["source_hashes"])),
        ):
            with self.subTest(field=field):
                self.write(path, canonical({**permit, field: value}))
                result = self.invoke("publish", path=path)
                self.assertIsNotNone(result.code)
                self.assertIsNone(result.run_id)
                self.assertFalse((self.work / f"{WORKFLOW}.publish.attempt").exists())
        self.write(path, canonical(permit))
        self.assertEqual(self.invoke("publish", path=path).outcome, "committed-unverified")
        self.assertEqual(self.invoke("inspect-release").outcome, "published-current-contents-verified")
        self.assertEqual(self.evidence("install")["outcome"], "failed")
        self.assertIsNone(self.evidence("install")["new_rows"]["installed_capture"])
        self.assertEqual(self.state()["tables"]["DemoPublicationExtension"], [self.original_extension])

    def test_equal_fresh_passes_with_equivalent_but_different_raw_check_spelling_are_drift(self):
        self.recovery_packet()

        def mutate(capture):
            row = next(r for r in capture["Q8"]
                       if r["name"] == "CK_DemoPublicationEvent_candidate_sha256_Hash")
            row["definition"] = "(" + row["definition"] + ")"

        self.fault = ("capture", "Q8", mutate, "all")
        result = self.invoke("inspect-install")
        self.assertEqual(result.code, "drift-detected")
        self.assertNotEqual(result.outcome, "installed-verified")
        self.assertFalse(any(op.startswith(("ddl:", "insert:")) or op == "commit"
                             for op in self.calls()))

    def test_fresh_inspection_second_pass_drift_consumes_slot_without_refund(self):
        self.recovery_packet()

        def mutate(capture):
            capture["Q12b"][0]["internal_type"] = 99

        self.fault = ("capture", "Q12b", mutate, "second")
        result = self.invoke("inspect-install")
        self.assertEqual(result.code, "drift-detected")
        calls = self.calls()
        self.fault = None
        self.assertEqual(self.invoke("inspect-install").code, "attempt-consumed")
        self.assertEqual(self.calls(), calls)
        self.assert_preidentity_refusal("validate-current", "publication-latched")

    def test_inspection_close_failure_never_authorizes_validation_or_reexecution(self):
        self.recovery_packet()
        self.fault = ("close", "fail")
        result = self.invoke("inspect-install")
        self.assertEqual(result.code, "cleanup-failed")
        self.assertNotEqual(result.outcome, "installed-verified")
        self.assertEqual(self.evidence("inspect-install")["cleanup_code"], "sql-failed")
        self.assertIs(self.evidence("inspect-install")["closed"], False)
        self.fault = None
        self.assert_preidentity_refusal("validate-current", "publication-latched")
        calls = self.calls()
        self.assertEqual(self.invoke("inspect-install").code, "attempt-consumed")
        self.assertEqual(self.calls(), calls)

    def test_validate_current_cannot_replace_the_final_recovery_ref_with_identical_bytes_at_new_path(self):
        self.recovery_packet()
        inspection = self.invoke("inspect-install")
        self.assertEqual(inspection.outcome, "installed-verified")
        self.attest_received_inspection(inspection)
        alias = self.root / "replacement-recovery.json"
        self.write(alias, self.declaration_path.read_bytes())
        path = self.permit("validate-current")
        permit = json.loads(path.read_bytes())
        self.assertEqual(self.ref(alias)["sha256"], permit["install_recovery"]["sha256"])
        permit["install_recovery"] = self.ref(alias)
        self.write(path, canonical(permit))
        self.assert_preidentity_refusal("validate-current", "publication-latched", path=path)


class PublicationInspectionCompletionTests(PublicationInstallRecoveryCase):
    def assert_validation_stays_latched(self):
        retained = {
            path: path.read_bytes() for path in self.work.iterdir()
            if path.name.endswith((".attempt", ".evidence.json"))
        }
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])
        self.assert_preidentity_refusal("validate-current", "publication-latched")
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])
        self.assertEqual(
            {path: path.read_bytes() for path in self.work.iterdir()}, retained)
        self.assertFalse((self.root / "inspection-completion.json").exists())

    def test_expiry_during_inspection_evidence_persistence_blocks_event_one_despite_durable_success(self):
        self.recovery_packet()
        original = custody.PublicationCustody.evidence
        clock = [STAMP]

        def late_evidence(held, value):
            result = original(held, value)
            if value["mode"] == "inspect-install":
                clock[0] = END
            return result

        with patch.object(pub, "now", side_effect=lambda: clock[0]), patch.object(
                custody, "now", side_effect=lambda: clock[0]), patch.object(
                operator, "now", side_effect=lambda: clock[0]), patch.object(
                custody.PublicationCustody, "evidence", late_evidence):
            result = self.invoke("inspect-install")
        self.assertEqual(result.code, "approval-denied")
        self.assertNotEqual(result.outcome, "installed-verified")
        evidence = self.evidence("inspect-install")
        self.assertEqual((evidence["code"], evidence["outcome"]), (None, "installed-verified"))
        self.assert_validation_stays_latched()

    def test_monotonic_deadline_crossing_in_final_inspection_cleanup_blocks_event_one(self):
        self.recovery_packet()
        original = custody.PublicationCustody.close
        monotonic = time.monotonic
        offset = [0]

        def late_close(held):
            original(held)
            if held.inputs["mode"] == "inspect-install" and held.reserved:
                offset[0] = 181

        with patch("time.monotonic", side_effect=lambda: monotonic() + offset[0]), patch.object(
                custody.PublicationCustody, "close", late_close):
            result = self.invoke("inspect-install")
        self.assertEqual(result.code, "timeout")
        self.assertNotEqual(result.outcome, "installed-verified")
        self.assertEqual(self.evidence("inspect-install")["outcome"], "installed-verified")
        self.assert_validation_stays_latched()

    def test_custody_close_failure_after_success_evidence_cannot_authorize_validation(self):
        self.recovery_packet()
        original = custody.PublicationCustody.close

        def failed_close(held):
            original(held)
            if held.inputs["mode"] == "inspect-install" and held.reserved:
                raise pub.PublicationError("cleanup-failed")

        with patch.object(custody.PublicationCustody, "close", failed_close):
            result = self.invoke("inspect-install")
        self.assertEqual(result.code, "cleanup-failed")
        self.assertEqual(self.evidence("inspect-install")["outcome"], "installed-verified")
        self.assert_validation_stays_latched()

    def test_cancellation_after_persistence_retains_success_bytes_but_no_completion_authority(self):
        self.recovery_packet()
        original = custody.PublicationCustody.evidence

        def interrupted_evidence(held, value):
            original(held, value)
            if value["mode"] == "inspect-install":
                raise KeyboardInterrupt("synthetic post-persistence cancellation")
            raise AssertionError("unexpected evidence phase")

        with patch.object(custody.PublicationCustody, "evidence", interrupted_evidence):
            result = self.invoke("inspect-install")
        self.assertEqual(result.code, "evidence-failed")
        self.assertNotEqual(result.outcome, "installed-verified")
        self.assertEqual(self.evidence("inspect-install")["outcome"], "installed-verified")
        with self.assertRaises(ValueError):
            self.attest_received_inspection(result)
        self.assert_validation_stays_latched()

    def test_worker_death_keeps_inspection_consumed_and_cannot_issue_human_receipt(self):
        self.recovery_packet()
        self.fault = ("die", "rows:DemoRecord")
        result = self.invoke("inspect-install")
        self.assertIsNotNone(result.code)
        self.assertNotEqual(result.outcome, "installed-verified")
        with self.assertRaises(ValueError):
            self.attest_received_inspection(result)
        self.fault = None
        self.assert_validation_stays_latched()
        calls = self.calls()
        self.assertEqual(self.invoke("inspect-install").code, "attempt-consumed")
        self.assertEqual(self.calls(), calls)

    def test_lost_library_return_or_missing_nonzero_cli_exit_does_not_create_receipt(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        # A real successful runtime result is insufficient if the outside
        # supervising human did not receive it, or did not receive CLI exit 0.
        with self.assertRaises(ValueError):
            self.attest_received_inspection(None)
        for exit_code in (None, 1, False, True):
            with self.subTest(cli_exit=exit_code):
                with self.assertRaises(ValueError):
                    self.attest_received_inspection(
                        returned, transport="cli", cli_exit_code=exit_code)
                self.assert_validation_stays_latched()
        evidence = self.evidence("inspect-install")
        self.assertNotIn("inspection_completion", evidence)
        self.assertNotIn("inspection_completion", returned.to_dict())

    def test_failed_external_receipt_write_leaves_validation_unreserved_and_event_one_absent(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        with patch.object(self, "write", side_effect=OSError("synthetic receipt persistence failure")):
            with self.assertRaises(OSError):
                self.attest_received_inspection(returned)
        self.assert_validation_stays_latched()

    def test_receipt_closed_fields_hashes_result_owner_timing_and_transport_are_conjunctive(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        original = self.attest_received_inspection(returned)
        variants = []
        for field in original:
            partial = deepcopy(original)
            del partial[field]
            variants.append(("missing:" + field, partial))
        for field, value in (
            ("format", "i2-demo-publication-inspection-completion-v0"),
            ("workflow_id", str(uuid4())), ("inspection_permit_id", str(uuid4())),
            ("inspection_run_id", str(uuid4())), ("inspection_attempt_sha256", "0" * 64),
            ("inspection_evidence_sha256", "0" * 64),
            ("attested_by", "technical-review-agent"), ("operator_oid", str(uuid4())),
            ("received_at_utc", "2026-12-17T16:59:59.000000Z"),
            ("received_at_utc", "2026-12-17T17:00:01.000000Z"),
            ("successful_result_sha256", "0" * 64),
            ("transport", "worker"), ("cli_exit_code", 0), ("extra", True),
            ("install_recovery", self.ref(self.root / "baseline.json")),
            ("inspection_permit", self.ref(self.historical_permit_path)),
        ):
            variants.append((field, {**original, field: value}))
        for field, value in (
            ("mode", "other"), ("phase", "validate-current"), ("outcome", "unknown"),
            ("run_id", str(uuid4())), ("code", "cleanup-failed"), ("evidence_sha256", "0" * 64),
            ("candidate_sha256", "0" * 64), ("release_id", str(uuid4())),
            ("catalog_bytes_sha256", "a" * 64), ("historical_write_hold", False),
            ("caveats", CAVEATS[:-1]), ("_catalog_bytes", "private-field-not-admitted"),
        ):
            altered = deepcopy(original)
            altered["successful_result"][field] = value
            altered["successful_result_sha256"] = digest(altered["successful_result"])
            variants.append(("result:" + field, altered))
        for transport, exit_code in (("cli", None), ("cli", 1), ("cli", False),
                                     ("library", 0), ("library", True)):
            altered = {**original, "transport": transport, "cli_exit_code": exit_code}
            variants.append((f"transport:{transport}:{exit_code}", altered))
        path = self.root / "inspection-completion.json"
        retained_evidence = self.evidence_path("inspect-install").read_bytes()
        for name, receipt in variants:
            with self.subTest(case=name):
                self.write(path, canonical(receipt))
                self.assert_preidentity_refusal("validate-current", "publication-latched")
                self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])
                self.assertEqual(self.evidence_path("inspect-install").read_bytes(), retained_evidence)

    def test_unsafe_tampered_receipt_ref_and_inspection_permit_are_latched_without_credentials(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        self.attest_received_inspection(returned)
        path = self.root / "inspection-completion.json"
        raw = path.read_bytes()
        permit_path = self.permit("validate-current")
        permit = json.loads(permit_path.read_bytes())
        self.write(path, raw + b"\n")
        self.assert_preidentity_refusal("validate-current", "publication-latched", path=permit_path)
        self.write(path, raw)
        path.chmod(0o644)
        try:
            self.assert_preidentity_refusal("validate-current", "publication-latched")
        finally:
            path.chmod(0o600)
        # The receipt is well formed, but its explicit permit Ref is now stale.
        historical_raw = self.inspection_permit_path.read_bytes()
        self.write(self.inspection_permit_path, historical_raw + b"\n")
        try:
            self.assert_preidentity_refusal("validate-current", "publication-latched")
        finally:
            self.write(self.inspection_permit_path, historical_raw)
        self.write(permit_path, canonical({**permit, "inspection_completion": None}))
        self.assert_preidentity_refusal("validate-current", "publication-latched", path=permit_path)

    def test_actual_library_receipt_gates_event_one_and_is_retained_without_autoattestation(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        self.assert_validation_stays_latched()
        receipt = self.attest_received_inspection(returned)
        result = self.invoke("validate-current")
        self.assertEqual((result.code, result.outcome), (None, "validated-current"))
        self.assertEqual(len(self.state()["tables"]["DemoPublicationEvent"]), 1)
        evidence = self.evidence("validate-current")
        completion_ref = self.ref(self.root / "inspection-completion.json")
        self.assertEqual(evidence["input_hashes"][completion_ref["path"]], completion_ref["sha256"])
        self.assertEqual(
            evidence["input_hashes"][receipt["inspection_permit"]["path"]],
            receipt["inspection_permit"]["sha256"])
        self.assertEqual(receipt["successful_result"], returned.to_dict())
        self.assertNotIn("inspection_completion", self.evidence("inspect-install"))
        owner, _ = self.approvals()
        del owner["validation_completion"]
        self.write(self.root / "owner.json", canonical(owner))
        self.assert_preidentity_refusal("publish", "publication-latched")

    def test_actual_cli_zero_receipt_is_an_explicit_alternative_not_stdout_only_success(self):
        self.recovery_packet()
        permit_path = self.permit("inspect-install")
        library_run = pub.run

        def injected_run(**kwargs):
            return library_run(**kwargs, cli_runner=self.runner, session_factory=self.factory)

        output, errors = io.StringIO(), io.StringIO()
        with patch.object(operator, "run", side_effect=injected_run), redirect_stdout(
                output), redirect_stderr(errors):
            exit_code = operator.main([
                "--allow-demo-publication", "--mode", "inspect-install",
                "--config", str(self.config_path), "--permit", str(permit_path),
            ])
        self.assertEqual(exit_code, 0)
        self.assertEqual(errors.getvalue(), "")
        returned = json.loads(output.getvalue())
        self.assertEqual(returned["outcome"], "installed-verified")
        self.assert_validation_stays_latched()
        receipt = self.attest_received_inspection(
            returned, transport="cli", cli_exit_code=exit_code)
        self.assertEqual(receipt["successful_result_sha256"], digest(returned))
        self.assertEqual(self.invoke("validate-current").outcome, "validated-current")

    def test_publish_cannot_switch_the_inspection_receipt_ref_even_to_identical_bytes(self):
        self.recovery_packet()
        returned = self.invoke("inspect-install")
        self.assertEqual(returned.outcome, "installed-verified")
        self.attest_received_inspection(returned)
        self.assertEqual(self.invoke("validate-current").outcome, "validated-current")
        self.approvals()
        completion = self.root / "inspection-completion.json"
        alias = self.root / "replacement-inspection-completion.json"
        self.write(alias, completion.read_bytes())
        path = self.permit("publish")
        permit = json.loads(path.read_bytes())
        self.assertEqual(permit["inspection_completion"]["sha256"], self.ref(alias)["sha256"])
        permit["inspection_completion"] = self.ref(alias)
        self.write(path, canonical(permit))
        self.assert_preidentity_refusal("publish", "publication-latched", path=path)

    def test_new_execution_permits_cannot_use_the_pre_completion_historical_shape(self):
        self.recovery_packet()
        path = self.permit("inspect-install")
        permit = json.loads(path.read_bytes())
        del permit["inspection_completion"]
        self.write(path, canonical(permit))
        self.assert_preidentity_refusal("inspect-install", "approval-denied", path=path)

    def test_historical_inspection_decoder_accepts_only_the_two_exact_closed_shapes(self):
        self.recovery_packet()
        path = self.permit("inspect-install")
        current = json.loads(path.read_bytes())
        preceding = {key: value for key, value in current.items()
                     if key != "inspection_completion"}
        self.assertEqual(custody._decode_inspection_permit(canonical(current)), current)
        self.assertEqual(custody._decode_inspection_permit(canonical(preceding)), preceding)
        for value in (
            {**preceding, "extra": True},
            {key: child for key, child in preceding.items() if key != "install_recovery"},
            {**current, "inspection_completion": self.ref(self.root / "baseline.json")},
        ):
            with self.subTest(fields=sorted(value)):
                with self.assertRaises(pub.PublicationError) as caught:
                    custody._decode_inspection_permit(canonical(value))
                self.assertEqual(caught.exception.code, "publication-latched")
        # This narrow historical decoder does not authorize either wire shape
        # for execution: the missing new field is separately rejected above.


class PublicationFlowTests(PublicationCase):
    def test_complete_five_phase_flow_persists_exact_bytes_and_three_linked_events(self):
        self.prepare("publish")
        persisted = self.state()
        result = self.invoke("inspect-release")
        self.assertEqual((result.code, result.outcome), (None, "published-current-contents-verified"))
        release = persisted["tables"]["DemoPublishedCatalog"][0]
        self.assertEqual(result.catalog_bytes, bytes.fromhex(release["catalog_bytes"]))
        original = json.loads(bytes.fromhex(self.tables["DemoCatalog"][0]["raw_bytes"]))
        expected = deepcopy(original)
        expected["governance"].update(status="published", reviewed_by="synthetic-owner",
                                      reviewed_at=STAMP, published_at=STAMP)
        self.assertEqual(result.catalog_bytes, canonical(expected))
        self.assertEqual(release["catalog_bytes_sha256"], digest(expected))
        self.assertEqual(persisted, self.state(), "inspection must not write SQL")
        events = persisted["tables"]["DemoPublicationEvent"]
        self.assertEqual([r["event_sequence"] for r in events], [1, 2, 3])
        self.assertEqual([r["event_kind"] for r in events], ["validated", "review-accepted", "published"])
        previous = None
        for row in events:
            raw = bytes.fromhex(row["event_bytes"])
            event = json.loads(raw)
            self.assertEqual(sha(raw), row["event_sha256"])
            self.assertEqual(row["previous_event_sha256"], previous)
            self.assertEqual(event["actor_oid"], OID)
            self.assertEqual(event["caveats"], CAVEATS)
            previous = row["event_sha256"]
        self.assertEqual([release[k] for k in (
            "validation_event_id", "review_event_id", "publication_event_id")],
            [r["event_id"] for r in events])
        self.assertEqual(json.loads(bytes.fromhex(release["manifest_bytes"]))["caveats"], CAVEATS)
        for phase in PHASES:
            evidence = self.evidence(phase)
            self.assertIsNone(evidence["code"])
            self.assertTrue(evidence["worker_dead"])
            self.assertEqual(evidence["worker_exitcode"], 0)
            self.assertTrue(evidence["closed"])
            self.assertEqual(len(evidence["passes"]), 2)
            self.assertEqual(evidence["passes"][0], evidence["passes"][1])
            self.assertEqual(self.evidence_path(phase).stat().st_mode & 0o777, 0o600)
        publish_ops = [d["operation"] for d in self.evidence("publish")["dispatches"]]
        self.assertEqual([op for op in publish_ops if op.startswith("insert:")],
                         ["insert:DemoPublicationEvent", "insert:DemoPublicationEvent",
                          "insert:DemoPublishedCatalog"])
        self.assertEqual([op for op in publish_ops if op.startswith("lock:")],
                         ["lock:extension", "lock:events", "lock:release"])
        self.assertEqual(publish_ops.count("commit"), 1)
        self.assertEqual(self.tables["DemoCatalog"][0]["status"], "draft")

    def test_candidate_exact_semantic_snapshot_order_and_complete_row_hashes(self):
        self.prepare()
        candidate = self.evidence("validate-current")["candidate"]
        records = {r["record_id"]: r for r in self.tables["DemoRecord"]}
        snapshot = {
            "format": "i2-demo-publication-record-snapshot-v1",
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
            "instances_import_id": self.tables["DemoImportReceipt"][0]["import_id"],
            "records": [{"record_id": role, "key_sha256": records[role]["key_sha256"],
                         "record_sha256": records[role]["record_sha256"],
                         "row_sha256": digest(records[role])} for role in ROLES]}
        old_catalog = self.tables["DemoCatalog"][0]
        expected = {
            "format": "i2-demo-publication-candidate-v1", "workflow_id": WORKFLOW,
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
            "original_status": "draft", "original_raw_sha256": old_catalog["raw_sha256"],
            "original_canonical_sha256": old_catalog["canonical_sha256"],
            "schema_sha256": old_catalog["schema_sha256"], "validator_sha256": old_catalog["validator_sha256"],
            "record_snapshot": snapshot, "record_snapshot_sha256": digest(snapshot),
            "demo_rows_sha256": digest(self.tables), "baseline_sha256": digest(self.baseline),
            "accepted_read_sha256": digest(self.accepted), "historical_ledger_sha256": sha(self.ledger_raw),
            "target_evidence_sha256": digest(self.target), "policy_sha256": digest(self.policy),
            "source_set_sha256": digest(self.manifest["source_hashes"]),
            "query_set_sha256": adapter.query_set_sha256(), "caveats": CAVEATS}
        self.assertEqual(candidate, expected)
        validation = self.state()["tables"]["DemoPublicationEvent"][0]
        self.assertEqual(validation["candidate_sha256"], digest(expected))
        self.assertEqual(json.loads(bytes.fromhex(validation["event_bytes"]))["details"]["candidate"], expected)

    def test_install_has_readonly_preflight_seven_autocommit_writes_and_no_old_dml(self):
        self.prepare("install")
        evidence = self.evidence("install")
        operations = [d["operation"] for d in evidence["dispatches"]]
        self.assertEqual(evidence["new_rows"]["acknowledged_ddl"], 7)
        self.assertEqual(len(evidence["new_rows"]["pre_install_passes"]), 2)
        before = evidence["new_rows"]["pre_install_passes"][0]
        self.assertEqual(tuple(before), tuple(sorted(before)))  # Evidence JSON uses canonical keys.
        self.assertFalse(any("Publication" in k or "PublishedCatalog" in k for k in before))
        self.assertEqual([op for op in operations if op.startswith("ddl:")],
                         [f"ddl:{n}" for n in range(1, 7)])
        self.assertEqual(operations.count("begin"), 2)
        self.assertEqual(operations.count("rollback"), 2)
        self.assertNotIn("commit", operations)
        self.assertLess(operations.index("rollback"), operations.index("ddl:1"))
        self.assertEqual([op for op in operations if op.startswith("insert:")],
                         ["insert:DemoPublicationExtension"])

    def test_partial_ddl_stops_without_suffix_retry_or_cleanup(self):
        self.fault = ("raise", "ddl:3")
        result = self.invoke("install")
        self.assertEqual(result.code, "partial-ddl")
        self.assertEqual(self.state()["objects"], 2)
        self.assertEqual(self.evidence("install")["new_rows"]["acknowledged_ddl"], 2)
        self.assertNotIn("ddl:4", self.calls())
        self.assertNotIn("insert:DemoPublicationExtension", self.calls())
        before = self.calls()
        self.fault = None
        result = self.invoke("install")
        self.assertEqual(result.code, "attempt-consumed")
        self.assertEqual(self.calls(), before)

    def test_idle_state_mismatch_refuses_before_begin_capture_or_ddl(self):
        self.fault = ("state", "transaction_state", 1)
        result = self.invoke("install")
        self.assertIsNotNone(result.code)
        calls = self.calls()
        self.assertNotIn("begin", calls)
        self.assertNotIn("identity", calls)
        self.assertNotIn("ddl:1", calls)
        self.assertEqual(self.state()["objects"], 0)

    def test_worker_cancellation_rolls_back_owned_transaction_and_redacts_diagnostics(self):
        self.prepare("inspect-install")
        self.fault = ("cancel", "rows:DemoRecord")
        result = self.invoke("validate-current")
        self.assertIsNotNone(result.code)
        evidence = self.evidence("validate-current")
        self.assertTrue(evidence["rollback_confirmed"])
        self.assertTrue(evidence["closed"])
        self.assertTrue(evidence["worker_dead"])
        self.assertFalse(evidence["commit_attempted"])
        self.assertNotIn("SECRET", canonical(evidence).decode())
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])

    def test_unconfirmed_rollback_never_supplies_success_or_next_phase_admission(self):
        self.prepare("inspect-install")
        self.fault = ("raise", "rollback")
        # A read-only installation inspection also owns a real transaction;
        # exercise cleanup uncertainty on an explicit inspection workflow.
        path = self.permit("validate-current")
        # Force failure before event dispatch so only cleanup rollback fails.
        original_factory = self.factory

        def factory(*args, **kwargs):
            session = original_factory(*args, **kwargs)
            dispatch = session.dispatch

            def failing_dispatch(operation, **options):
                if operation == "lock:events":
                    raise RuntimeError("SECRET precommit failure")
                return dispatch(operation, **options)

            session.dispatch = failing_dispatch
            return session

        result = pub.run(enabled=True, mode="validate-current", config_path=str(self.config_path),
                         permit_path=str(path), cli_runner=self.runner, session_factory=factory)
        self.assertIsNotNone(result.code)
        evidence = self.evidence("validate-current")
        self.assertFalse(evidence["rollback_confirmed"])
        self.assertFalse(evidence["commit_attempted"])
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])

    def test_postcommit_idle_mismatch_is_unknown_even_with_acknowledged_commit(self):
        self.prepare()
        self.approvals()
        self.fault = ("postcommit", "active")
        result = self.invoke("publish")
        self.assertEqual(result.code, "commit-outcome-unknown")
        self.assertTrue(self.evidence("publish")["commit_acknowledged"])
        self.assertEqual(len(self.state()["tables"]["DemoPublishedCatalog"]), 1)

    def test_precommit_insert_failure_rolls_back_both_events_and_release(self):
        self.prepare()
        self.approvals()
        before = self.state()
        self.fault = ("raise", "insert:DemoPublishedCatalog")
        result = self.invoke("publish")
        self.assertNotEqual(result.outcome, "committed-unverified")
        self.assertEqual(self.state(), before)
        evidence = self.evidence("publish")
        self.assertTrue(evidence["rollback_confirmed"])
        self.assertFalse(evidence["commit_attempted"])
        self.assertTrue(evidence["closed"])
        self.assertNotIn("SECRET", canonical(evidence).decode())

    def test_lost_commit_ack_persisted_stops_writes_but_readonly_inspection_proves_rows(self):
        self.prepare()
        self.approvals()
        self.fault = ("commit", "persisted")
        result = self.invoke("publish")
        self.assertEqual((result.code, result.outcome), ("commit-outcome-unknown", "unknown"))
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(len(self.state()["tables"]["DemoPublicationEvent"]), 3)
        calls = self.calls()
        self.fault = None
        self.assertEqual(self.invoke("publish").code, "attempt-consumed")
        self.assertEqual(self.calls(), calls)
        inspected = self.invoke("inspect-release")
        self.assertEqual(inspected.outcome, "published-current-contents-verified")
        self.assertEqual(self.evidence("publish")["outcome"], "unknown")

    def test_lost_commit_ack_not_persisted_is_unknown_and_inspection_cannot_authorize_retry(self):
        self.prepare()
        self.approvals()
        self.fault = ("commit", "not-persisted")
        result = self.invoke("publish")
        self.assertEqual(result.code, "commit-outcome-unknown")
        self.assertEqual(len(self.state()["tables"]["DemoPublicationEvent"]), 1)
        self.fault = None
        inspected = self.invoke("inspect-release")
        self.assertIsNotNone(inspected.code)
        self.assertIsNone(inspected.catalog_bytes)
        self.assertEqual(self.invoke("publish").code, "attempt-consumed")

    def test_extension_lock_race_conflicts_without_inserts_or_commit(self):
        self.prepare("inspect-install")
        self.fault = ("race", "events")
        result = self.invoke("validate-current")
        self.assertEqual(result.code, "event-conflict")
        operations = [d["operation"] for d in self.evidence("validate-current")["dispatches"]]
        self.assertNotIn("insert:DemoPublicationEvent", operations)
        self.assertNotIn("commit", operations)
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])

    def test_two_pass_drift_and_postinsert_drift_both_prevent_commit(self):
        self.prepare("inspect-install")
        self.fault = ("capture", "identity", lambda c: c["identity"][0].update(
            principal_name="different-human"), "second")
        result = self.invoke("validate-current")
        self.assertEqual(result.code, "drift-detected")
        self.assertEqual(self.state()["tables"]["DemoPublicationEvent"], [])

    def test_worker_death_after_possible_commit_keeps_unknown_and_consumed_phase(self):
        self.prepare()
        self.approvals()
        self.fault = ("die", "commit")
        result = self.invoke("publish")
        self.assertEqual(result.code, "commit-outcome-unknown")
        evidence = self.evidence("publish")
        self.assertTrue(evidence["worker_dead"])
        self.assertEqual(evidence["worker_exitcode"], 19)
        self.assertTrue(evidence["commit_attempted"])
        self.fault = None
        self.assertEqual(self.invoke("publish").code, "attempt-consumed")

    def test_cleanup_failure_after_commit_is_unknown_not_retriable_success(self):
        self.prepare()
        self.approvals()
        self.fault = ("close", "fail")
        result = self.invoke("publish")
        self.assertEqual(result.code, "commit-outcome-unknown")
        self.assertEqual(len(self.state()["tables"]["DemoPublishedCatalog"]), 1)
        self.assertFalse(self.evidence("publish")["closed"])

    def test_postinsert_old_content_drift_rolls_back_without_auto_refresh(self):
        self.prepare()
        self.approvals()
        before = self.state()
        self.fault = ("capture", "rows:DemoRecord", lambda c: c["rows:DemoRecord"][0].update(
            source_id="another-source"), "post")
        result = self.invoke("publish")
        self.assertIsNotNone(result.code)
        self.assertEqual(self.state(), before)
        evidence = self.evidence("publish")
        self.assertFalse(evidence["commit_attempted"])
        self.assertTrue(evidence["rollback_confirmed"])

    def test_inspection_rejects_same_counts_but_corrupted_persistent_catalog_bytes(self):
        self.prepare("publish")
        state = self.state()
        row = state["tables"]["DemoPublishedCatalog"][0]
        document = json.loads(bytes.fromhex(row["catalog_bytes"]))
        document["governance"]["change_summary"] = "unapproved changed content"
        row["catalog_bytes"] = canonical(document).hex()
        row["catalog_bytes_sha256"] = digest(document)
        self.write(self.database, canonical(state))
        result = self.invoke("inspect-release")
        self.assertIsNotNone(result.code)
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(self.state(), state)

    def test_same_version_existing_release_conflicts_before_any_new_insert(self):
        self.prepare()
        self.approvals()
        state = self.state()
        state["tables"]["DemoPublishedCatalog"] = [{
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0"}]
        self.write(self.database, canonical(state))
        result = self.invoke("publish")
        self.assertEqual(result.code, "release-conflict")
        operations = [d["operation"] for d in self.evidence("publish")["dispatches"]]
        self.assertFalse(any(op.startswith("insert:") for op in operations))
        self.assertNotIn("commit", operations)

    def test_unknown_publish_without_evidence_uses_explicit_original_permit_for_readonly_inspection(self):
        self.prepare()
        self.approvals()
        self.fault = ("commit", "persisted")
        self.assertEqual(self.invoke("publish").code, "commit-outcome-unknown")
        self.evidence_path("publish").unlink()
        self.fault = None
        # A null predecessor does not manufacture evidence. The separately
        # reviewed inspection handoff binds the actual consumed permit bytes.
        path = self.root / "inspect-release.permit.json"
        original = self.root / "publish.permit.json"
        permit = {
            **self.permits["publish"], "mode": "inspect-release",
            "permit_id": str(uuid4()), "run_id": str(uuid4()),
            "expected_event_count": 3, "expected_event_tip_sha256": None,
            "predecessor_evidence": None, "original_publish_permit": self.ref(original),
            "not_before_utc": "2026-12-17T17:20:00.000000Z",
            "expires_utc": "2026-12-17T17:40:00.000000Z"}
        self.write(path, canonical(permit))
        before = self.state()
        future = "2026-12-17T17:21:00.000000Z"
        with patch.object(pub, "now", return_value=future), patch.object(
                custody, "now", return_value=future), patch.object(operator, "now", return_value=future):
            result = self.invoke("inspect-release", path=path)
        self.assertEqual(result.outcome, "published-current-contents-verified")
        self.assertEqual(result.catalog_bytes,
                         bytes.fromhex(before["tables"]["DemoPublishedCatalog"][0]["catalog_bytes"]))
        self.assertEqual(self.state(), before)
        self.assertFalse(self.evidence_path("publish").exists())
        self.assertEqual(self.invoke("publish").code, "attempt-consumed")

    def test_missing_publish_evidence_with_wrong_original_consumed_permit_binding_is_rejected(self):
        self.prepare()
        self.approvals()
        self.fault = ("commit", "persisted")
        self.assertEqual(self.invoke("publish").code, "commit-outcome-unknown")
        self.evidence_path("publish").unlink()
        self.fault = None
        wrong = self.root / "wrong-original-permit.json"
        self.write(wrong, canonical({**self.permits["publish"], "run_id": str(uuid4())}))
        path = self.root / "inspect-release.permit.json"
        permit = {
            **self.permits["publish"], "mode": "inspect-release",
            "permit_id": str(uuid4()), "run_id": str(uuid4()),
            "expected_event_count": 3, "expected_event_tip_sha256": None,
            "predecessor_evidence": None, "original_publish_permit": self.ref(wrong)}
        self.write(path, canonical(permit))
        calls = self.calls()
        result = self.invoke("inspect-release", path=path)
        self.assertIsNotNone(result.code)
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(self.calls(), calls)

    def test_expired_consumed_publish_permit_is_not_fresh_execution_authority(self):
        self.prepare("publish")
        # Historical publish permit remains evidence, not renewable execution.
        future = "2026-12-17T17:21:00.000000Z"
        with patch.object(pub, "now", return_value=future), patch.object(custody, "now", return_value=future):
            calls = self.calls()
            result = self.invoke("publish", path=self.root / "publish.permit.json")
        self.assertIsNotNone(result.code)
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(self.calls(), calls)

    def test_utc_expiry_during_final_evidence_write_suppresses_commit_success(self):
        self.prepare()
        self.approvals()
        clock = [STAMP]
        original = custody.PublicationCustody.evidence

        def late_evidence(held, value):
            result = original(held, value)
            clock[0] = END
            return result

        with patch.object(pub, "now", side_effect=lambda: clock[0]), patch.object(
                custody, "now", side_effect=lambda: clock[0]), patch.object(
                operator, "now", side_effect=lambda: clock[0]), patch.object(
                custody.PublicationCustody, "evidence", late_evidence):
            result = self.invoke("publish")
        self.assertEqual((result.code, result.outcome), ("commit-outcome-unknown", "unknown"))
        self.assertIsNone(result.catalog_bytes)
        self.assertIsNone(result.release_id)
        self.assertEqual(len(self.state()["tables"]["DemoPublishedCatalog"]), 1)

    def test_deadline_crossing_during_final_cleanup_suppresses_inspected_catalog_bytes(self):
        self.prepare("publish")
        original = custody.PublicationCustody.close
        monotonic = time.monotonic
        offset = [0]

        def late_close(held):
            result = original(held)
            offset[0] = 181
            return result

        with patch("time.monotonic", side_effect=lambda: monotonic() + offset[0]), patch.object(
                custody.PublicationCustody, "close", late_close):
            result = self.invoke("inspect-release")
        self.assertIsNotNone(result.code)
        self.assertNotEqual(result.outcome, "published-current-contents-verified")
        self.assertIsNone(result.catalog_bytes)

    def test_validate_current_late_evidence_finalization_durably_blocks_following_publish(self):
        self.prepare("inspect-install")
        clock = [STAMP]
        original = custody.PublicationCustody.evidence

        def late_evidence(held, value):
            result = original(held, value)
            if value["mode"] == "validate-current":
                clock[0] = END
            return result

        with patch.object(pub, "now", side_effect=lambda: clock[0]), patch.object(
                custody, "now", side_effect=lambda: clock[0]), patch.object(
                operator, "now", side_effect=lambda: clock[0]), patch.object(
                custody.PublicationCustody, "evidence", late_evidence):
            result = self.invoke("validate-current")
        self.assertEqual((result.code, result.outcome), ("commit-outcome-unknown", "unknown"))
        retained = self.evidence_path("validate-current").read_bytes()
        self.assertEqual(len(self.state()["tables"]["DemoPublicationEvent"]), 1)
        # A new finite permit and valid owner/reviewer files cannot turn the
        # immutable earlier evidence into completion of the unknown invocation.
        self.approvals()
        calls = self.calls()
        result = self.invoke("publish")
        self.assertEqual(result.code, "publication-latched")
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(self.calls(), calls)
        self.assertEqual(self.evidence_path("validate-current").read_bytes(), retained)
        self.assertEqual(self.state()["tables"]["DemoPublishedCatalog"], [])


class PublicationContentTests(PublicationCase):
    def test_strict_json_rejects_duplicates_floats_overflow_and_excess_depth(self):
        for raw in (
            b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"quantity":2.0}',
            b'{"quantity":NaN}', b'{"quantity":Infinity}', b'"\xff"',
            b'{"i":9223372036854775808}', b"[" * 18 + b"0" + b"]" * 18,
            b"x" * 131073,
        ):
            with self.subTest(raw=raw[:60]), self.assertRaises(pub.PublicationError):
                pub.decode(raw)

    def test_actual_six_documents_and_sql_uuid_order_are_not_replaced_by_summaries(self):
        path = self.permit("install")
        inputs = custody.load_inputs(str(self.config_path), str(path), "install")
        document, records, receipts = pub.validate_old_rows(self.tables, inputs)
        self.assertEqual([records[r]["record_id"] for r in ROLES], list(ROLES))
        self.assertEqual([json.loads(bytes.fromhex(records[r]["record_bytes"])) for r in ROLES],
                         documents())
        self.assertEqual(document["governance"]["status"], "draft")
        self.assertEqual(set(receipts), {"definitions", "instances"})
        self.assertNotEqual(
            [r["import_id"] for r in self.tables["DemoImportReceipt"]],
            sorted(r["import_id"] for r in self.tables["DemoImportReceipt"]))
        self.assertEqual(len(inputs["accepted_read"]["trace"]), 183)
        self.assertEqual(inputs["accepted_read"]["passes"][0]["identity"][0]["database_name"],
                         "SyntheticDatabase")

    def test_each_record_selector_key_payload_endpoint_and_input_link_is_revalidated(self):
        path = self.permit("install")
        inputs = custody.load_inputs(str(self.config_path), str(path), "install")
        mutations = []
        for role in ROLES:
            mutations += [(role + ":row-hash", role, "digest"),
                          (role + ":selector", role, "selector"),
                          (role + ":key", role, "key")]
        mutations += [("quantity", "requires", "quantity"),
                      ("endpoint", "supplies", "endpoint"),
                      ("input-link", "direct-dependency", "link"),
                      ("snapshot", "direct-dependency", "snapshot")]
        for name, role, fault in mutations:
            with self.subTest(name=name):
                tables = deepcopy(self.tables)
                row = next(r for r in tables["DemoRecord"] if r["record_id"] == role)
                doc = json.loads(bytes.fromhex(row["record_bytes"]))
                if fault == "digest":
                    row["record_sha256"] = "0" * 64
                elif fault == "selector":
                    row["source_id"] = "unapproved-source"
                elif fault == "key":
                    doc["key"][0][2] = "UNAPPROVED"
                    row["key_bytes"], row["key_sha256"] = canonical(doc["key"]).hex(), digest(doc["key"])
                elif fault == "quantity":
                    doc["payload"]["bom-quantity"] = 3
                elif fault == "endpoint":
                    doc["endpoints"][0]["record_id"] = "program"
                elif fault == "link":
                    doc["input_links"].pop()
                else:
                    doc["as_of_date"] = row["as_of_date"] = "2026-12-02"
                if fault not in ("digest", "selector"):
                    row["record_bytes"], row["record_sha256"] = canonical(doc).hex(), digest(doc)
                # Exercise full semantic validation beyond the aggregate pin.
                altered = {**inputs, "baseline": {**inputs["baseline"],
                                                  "demo_rows_sha256": digest(tables)}}
                with self.assertRaises(pub.PublicationError):
                    pub.validate_old_rows(tables, altered)

    def test_catalog_raw_canonical_receipt_and_import_identity_drift_are_rejected(self):
        path = self.permit("install")
        inputs = custody.load_inputs(str(self.config_path), str(path), "install")
        for fault in ("raw", "canonical", "draft", "receipt", "import-id", "extra-column"):
            with self.subTest(fault=fault):
                tables = deepcopy(self.tables)
                catalog = tables["DemoCatalog"][0]
                if fault in ("raw", "canonical"):
                    column = fault + "_bytes"
                    raw = bytes.fromhex(catalog[column]) + b"\n"
                    catalog[column], catalog[fault + "_sha256"] = raw.hex(), sha(raw)
                elif fault == "draft":
                    catalog["status"] = "published"
                elif fault == "receipt":
                    tables["DemoImportReceipt"][0]["row_count"] = 5
                elif fault == "import-id":
                    tables["DemoRecord"][0]["import_id"] = str(uuid4())
                else:
                    catalog["extra"] = "unapproved"
                with self.assertRaises(pub.PublicationError):
                    pub.validate_old_rows(tables, {
                        **inputs, "baseline": {**inputs["baseline"], "demo_rows_sha256": digest(tables)}})

    def test_exact_retained_q12b_parent_zero_is_accepted_but_drift_and_unknown_children_refused(self):
        self.prepare("inspect-install")
        path = self.permit("validate-current")
        inputs = custody.load_inputs(str(self.config_path), str(path), "validate-current")
        inputs["installed_capture"] = self.evidence("inspect-install")["passes"][0]
        capture = self.capture(self.state())
        adapter.validate_metadata(capture, inputs, installed=True)
        for fault in ("parent", "missing", "unknown", "duplicate", "trigger", "constraint", "permission"):
            with self.subTest(fault=fault):
                observed = deepcopy(capture)
                if fault == "parent":
                    observed["Q12b"][0]["parent_id"] = 500
                elif fault == "missing":
                    observed["Q12b"].pop()
                elif fault == "unknown":
                    observed["Q12b"].append({"object_id": 99000, "parent_id": 500, "internal_type": 1})
                elif fault == "duplicate":
                    observed["Q12b"].append(deepcopy(observed["Q12b"][0]))
                elif fault == "trigger":
                    observed["modules"][0]["is_disabled"] = True
                elif fault == "constraint":
                    next(r for r in observed["Q8"] if r["parent_object_id"] == 500)["is_not_trusted"] = True
                else:
                    observed["Q12a"][0]["explicit_permission_count"] = 1
                with self.assertRaises(pub.PublicationError):
                    adapter.validate_metadata(observed, inputs, installed=True)

    def test_technical_review_and_owner_bind_all_decisions_and_distinct_preapproved_ids(self):
        inputs = self.approved_inputs()
        candidate = self.evidence("validate-current")["candidate"]
        validation = self.state()["tables"]["DemoPublicationEvent"][0]
        pub.check_reviews(inputs, candidate, validation)
        changes = (
            ("review", "reviewer_ref", "backend-author"),
            ("review", "independent_of_authors", False),
            ("review", "findings", ["unresolved"]),
            ("review", "candidate_sha256", "0" * 64),
            ("review", "validation_event_sha256", "0" * 64),
            ("review", "source_set_sha256", "0" * 64),
            ("review", "query_set_sha256", "0" * 64),
            ("review", "decision", "PASS"),
            ("owner", "operator_oid", str(uuid4())),
            ("owner", "owner_person_ref", "different-owner"),
            ("owner", "target_evidence_sha256", "0" * 64),
            ("owner", "review_event_id", validation["event_id"]),
            ("owner", "publication_event_id", inputs["owner"]["review_event_id"]),
            ("owner", "reviewed_at_utc", "2026-12-17T17:01:00.000000Z"),
        )
        for part, key, value in changes:
            with self.subTest(part=part, key=key):
                altered = {**inputs, part: {**inputs[part], key: value}}
                with self.assertRaises(pub.PublicationError):
                    pub.check_reviews(altered, candidate, validation)
        for missing in ("owner", "review"):
            with self.subTest(missing=missing), self.assertRaises(pub.PublicationError):
                pub.check_reviews({**inputs, missing: None}, candidate, validation)

    def test_owner_risk_acceptance_and_review_schema_are_checked_before_credentials(self):
        self.prepare()
        owner, review = self.approvals()
        for field in ("accepts_unresolved_import_history",
                      "accepts_unproven_historical_session_closure", "preserves_population_hold",
                      "permits_hosted_activation", "extra"):
            with self.subTest(field=field):
                altered = {**owner, field: field == "permits_hosted_activation"}
                self.write(self.root / "owner.json", canonical(altered))
                path = self.permit("publish")
                calls = self.calls()
                result = self.invoke("publish", path=path)
                self.assertIsNotNone(result.code)
                self.assertIsNone(result.run_id)
                self.assertEqual(self.calls(), calls)
        self.write(self.root / "owner.json", canonical(owner))
        for field, value in (("reviewer_kind", "SQL-admin"), ("author_refs", []),
                             ("independent_of_authors", 1), ("findings", ["not-closed"])):
            with self.subTest(field=field):
                self.write(self.root / "review.json", canonical({**review, field: value}))
                # Owner must endorse this exact changed review, not its old hash.
                self.write(self.root / "owner.json", canonical({
                    **owner, "technical_review": self.ref(self.root / "review.json")}))
                result = self.invoke("publish")
                self.assertIsNotNone(result.code)
                self.assertIsNone(result.run_id)

    def test_persistent_release_event_chain_snapshot_and_manifest_tampering_not_counts_only(self):
        inputs = self.approved_inputs()
        candidate = self.evidence("validate-current")["candidate"]
        original = json.loads(bytes.fromhex(self.tables["DemoCatalog"][0]["raw_bytes"]))
        validation = self.state()["tables"]["DemoPublicationEvent"][0]
        events, release = pub.construct_release(inputs, candidate, original, validation, STAMP)
        capture = self.capture(self.state())
        capture["rows:DemoPublicationEvent"] = [validation] + events
        capture["count:DemoPublicationEvent"] = [{"row_count": 3}]
        capture["rows:DemoPublishedCatalog"] = [release]
        capture["count:DemoPublishedCatalog"] = [{"row_count": 1}]
        self.assertEqual(pub.validate_new_rows(capture, inputs, candidate, original, stage="post-publish"),
                         bytes.fromhex(release["catalog_bytes"]))
        for fault in ("catalog", "snapshot", "manifest", "event", "previous", "fk", "actor", "caveats"):
            with self.subTest(fault=fault):
                changed = deepcopy(capture)
                row = changed["rows:DemoPublishedCatalog"][0]
                if fault in ("catalog", "snapshot", "manifest"):
                    column = {"catalog": "catalog_bytes", "snapshot": "record_snapshot_bytes",
                              "manifest": "manifest_bytes"}[fault]
                    doc = json.loads(bytes.fromhex(row[column]))
                    doc["unexpected"] = True
                    row[column] = canonical(doc).hex()
                    hash_column = {"catalog": "catalog_bytes_sha256",
                                   "snapshot": "record_snapshot_sha256", "manifest": "manifest_sha256"}[fault]
                    row[hash_column] = digest(doc)
                elif fault == "fk":
                    row["review_event_id"] = str(uuid4())
                else:
                    event = changed["rows:DemoPublicationEvent"][2]
                    doc = json.loads(bytes.fromhex(event["event_bytes"]))
                    if fault == "previous":
                        event["previous_event_sha256"] = doc["previous_event_sha256"] = "0" * 64
                    elif fault == "actor":
                        doc["actor_oid"] = str(uuid4())
                    elif fault == "caveats":
                        doc["caveats"].pop()
                    else:
                        doc["details"]["owner_approval_sha256"] = "0" * 64
                    event["event_bytes"], event["event_sha256"] = canonical(doc).hex(), digest(doc)
                with self.assertRaises(pub.PublicationError):
                    pub.validate_new_rows(changed, inputs, candidate, original, stage="post-publish")

    def test_extension_install_runtime_identity_must_match_retained_successful_install(self):
        self.prepare("inspect-install")
        path = self.permit("validate-current")
        inputs = custody.load_inputs(str(self.config_path), str(path), "validate-current")
        held = custody.PublicationCustody(inputs)
        try:
            held.open()
            held.scan()
            capture = self.capture(self.state())
            candidate, original = pub.candidate_from_capture(capture, inputs)
            for key, value in (
                ("install_run_id", str(uuid4())),
                ("installed_at_utc", "2026-12-17T16:59:30.000000Z"),
            ):
                with self.subTest(key=key):
                    changed = deepcopy(capture)
                    changed["rows:DemoPublicationExtension"][0][key] = value
                    with self.assertRaises(pub.PublicationError):
                        pub.validate_new_rows(changed, inputs, candidate, original, stage="inspect-install")
        finally:
            held.close()

    def test_sql_target_principal_schema_owner_permissions_and_transaction_state_fail_closed(self):
        self.prepare("inspect-install")
        path = self.permit("validate-current")
        inputs = custody.load_inputs(str(self.config_path), str(path), "validate-current")
        capture = self.capture(self.state())
        for field, value in (
            ("database_name", "DifferentDatabase"), ("principal_name", "another-human"),
            ("schema_owner", "another-owner"), ("view_definition", 0),
            ("database_collation", "Latin1_General_100_BIN2"),
        ):
            with self.subTest(field=field):
                changed = deepcopy(capture)
                changed["identity"][0][field] = value
                with self.assertRaises(pub.PublicationError):
                    pub.candidate_from_capture(changed, inputs)
        for table, field in (("DemoRecord", "can_select"), ("DemoPublicationEvent", "can_insert")):
            with self.subTest(table=table, permission=field):
                changed = deepcopy(capture)
                changed["permission:" + table][0][field] = 0
                with self.assertRaises(pub.PublicationError):
                    pub.candidate_from_capture(changed, inputs)

    def test_government_profile_cloud_tls_scope_and_physical_binding_are_not_substitutable(self):
        for field, value in (
            ("host", "synthetic.database.windows.net"),
            ("host", "synthetic.high-datawarehouse.fabric.microsoft.us"),
            ("authority", "https://login.microsoftonline.com"),
            ("scope", "https://database.windows.net/.default"),
            ("encrypt", False), ("trust_server_certificate", True),
            ("hostname_validation", False),
        ):
            with self.subTest(field=field):
                population, target = deepcopy(self.population), deepcopy(self.target)
                population["profile"][field] = value
                target["profile"] = deepcopy(population["profile"])
                with self.assertRaises((pub.PublicationError, OperationalError)):
                    custody._profile(population, target)

    def test_actual_cli_identity_gate_rejects_wrong_cloud_human_oid_tenant_and_audience(self):
        path = self.permit("install")
        inputs = custody.load_inputs(str(self.config_path), str(path), "install")
        epoch = int(datetime.fromisoformat(STAMP).timestamp())
        account = {"environmentName": "AzureUSGovernment", "tenantId": TENANT,
                   "id": SUB, "user": {"type": "user"}}
        claims = {
            "tid": TENANT, "oid": OID, "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": "https://database.usgovcloudapi.net/", "nbf": epoch - 60,
            "exp": epoch + 3600, "idtyp": "user"}
        cases = (
            ("account", "environmentName", "AzureCloud"),
            ("account", "tenantId", str(uuid4())), ("account", "id", str(uuid4())),
            ("account", "user", {"type": "servicePrincipal"}),
            ("claims", "oid", str(uuid4())), ("claims", "tid", str(uuid4())),
            ("claims", "aud", "https://database.windows.net/"),
            ("claims", "idtyp", "app"), ("claims", "exp", epoch + 100),
        )
        for part, key, value in cases:
            with self.subTest(part=part, key=key):
                altered_account, altered_claims = deepcopy(account), deepcopy(claims)
                (altered_account if part == "account" else altered_claims)[key] = value
                token = "e30." + base64.urlsafe_b64encode(canonical(altered_claims)).decode().rstrip("=") + ".c2ln"
                calls = []

                def runner(argv, calls=calls, altered_account=altered_account, token=token):
                    calls.append(argv)
                    if argv[2] == "show":
                        return canonical(altered_account)
                    return canonical({"tenant": TENANT, "subscription": SUB, "tokenType": "Bearer",
                                      "accessToken": token})

                with self.assertRaises((pub.PublicationError, DemoError, PreflightError, InitializationError)):
                    operator._identity(inputs, runner, time.monotonic() + 180)
                self.assertLessEqual(len(calls), 2)
                self.assertFalse(any("login" in command or "set" in command for command in calls))
class PublicationCustodyTests(PublicationCase):
    def test_completion_required_bound_to_actual_return_attempt_evidence_and_human_before_reservation(self):
        self.prepare()
        owner, _ = self.approvals()
        valid = owner["validation_completion"]
        variations = [("missing", None)]
        for field in valid:
            partial = deepcopy(valid)
            del partial[field]
            variations.append(("missing:" + field, partial))
        for field, value in (
            ("format", "i2-demo-publication-validation-completion-v0"),
            ("workflow_id", str(uuid4())), ("validation_permit_id", str(uuid4())),
            ("validation_run_id", str(uuid4())),
            ("validation_attempt_sha256", "0" * 64),
            ("validation_permit_sha256", "0" * 64),
            ("validation_evidence_sha256", "0" * 64),
            ("operator_oid", str(uuid4())), ("attested_by", "technical-review-agent"),
            ("received_at_utc", "2026-12-17T16:59:59.000000Z"),
            ("received_at_utc", "2026-12-17T17:00:01.000000Z"),
            ("successful_result_sha256", "0" * 64),
            ("transport", "worker"), ("cli_exit_code", 0), ("extra", True),
        ):
            variations.append((field, {**valid, field: value}))
        for field, value in (
            ("mode", "other"), ("phase", "publish"), ("outcome", "unknown"),
            ("run_id", str(uuid4())), ("code", "commit-outcome-unknown"),
            ("evidence_sha256", "0" * 64), ("candidate_sha256", "0" * 64),
            ("release_id", str(uuid4())), ("catalog_bytes_sha256", "a" * 64),
            ("historical_write_hold", False), ("caveats", CAVEATS[:-1]),
            ("_catalog_bytes", "private-bytes-must-not-be-in-receipt"),
        ):
            changed = deepcopy(valid)
            changed["successful_result"][field] = value
            changed["successful_result_sha256"] = digest(changed["successful_result"])
            variations.append(("result:" + field, changed))
        calls, before = self.calls(), self.state()
        for name, completion in variations:
            with self.subTest(case=name):
                altered = deepcopy(owner)
                if name == "missing":
                    del altered["validation_completion"]
                else:
                    altered["validation_completion"] = completion
                self.write(self.root / "owner.json", canonical(altered))
                result = self.invoke("publish")
                self.assertEqual(result.code, "publication-latched")
                self.assertIsNone(result.run_id)
                self.assertEqual(self.calls(), calls)
                self.assertEqual(self.state(), before)
                self.assertFalse((self.work / f"{WORKFLOW}.publish.attempt").exists())
        self.write(self.root / "owner.json", canonical(owner))
        self.assertEqual(self.invoke("publish").outcome, "committed-unverified")

    def test_completion_cli_transport_requires_strict_zero_exit_library_requires_null(self):
        self.prepare()
        owner, _ = self.approvals()
        valid = owner["validation_completion"]
        for transport, exit_code in (("cli", None), ("cli", 1), ("cli", False),
                                     ("library", 0), ("library", True)):
            with self.subTest(transport=transport, exit_code=exit_code):
                altered = deepcopy(owner)
                altered["validation_completion"] = {
                    **valid, "transport": transport, "cli_exit_code": exit_code}
                self.write(self.root / "owner.json", canonical(altered))
                calls = self.calls()
                result = self.invoke("publish")
                self.assertEqual(result.code, "publication-latched")
                self.assertEqual(self.calls(), calls)
                self.assertIsNone(result.run_id)
        # A synthetic external CLI supervisor's received exit-0 attestation is
        # an admitted alternative to the library handoff, not issued by runtime.
        altered = deepcopy(owner)
        altered["validation_completion"] = {**valid, "transport": "cli", "cli_exit_code": 0}
        self.write(self.root / "owner.json", canonical(altered))
        self.assertEqual(self.invoke("publish").outcome, "committed-unverified")

    def test_validation_module_never_writes_or_self_attests_owner_completion(self):
        self.prepare()
        self.assertFalse((self.root / "owner.json").exists())
        self.assertFalse((self.root / "review.json").exists())
        evidence = self.evidence("validate-current")
        self.assertNotIn("validation_completion", evidence)
        self.assertNotIn("validation_completion", self.results["validate-current"].to_dict())
        self.assertEqual({p.name for p in self.work.iterdir()}, {
            f"{WORKFLOW}.{phase}{suffix}" for phase in PHASES[:3]
            for suffix in (".attempt", ".evidence.json")})

    def test_offline_artifact_validation_never_reserves_or_calls_identity(self):
        path = self.permit("validate-artifacts")
        result = self.invoke("validate-artifacts", path=path)
        self.assertEqual((result.code, result.outcome), (None, "artifacts-valid"))
        self.assertEqual(list(self.work.iterdir()), [])
        self.assertEqual(self.calls(), [])

    def test_private_paths_permissions_links_and_ref_byte_tampering_fail_before_identity(self):
        path = self.permit("install")
        original = self.config_path.read_bytes()
        cases = ("world-readable", "symlink", "hardlink", "hash-mismatch", "duplicate-key")
        for fault in cases:
            with self.subTest(fault=fault):
                alternate = self.root / "alternate"
                selected = self.config_path
                if fault == "world-readable":
                    self.config_path.chmod(0o644)
                elif fault == "symlink":
                    alternate.symlink_to(self.config_path)
                    selected = alternate
                elif fault == "hardlink":
                    os.link(self.config_path, alternate)
                elif fault == "hash-mismatch":
                    self.write(self.config_path, original + b"\n")
                else:
                    self.write(self.config_path, b'{"format":"x","format":"y"}')
                result = pub.run(enabled=True, mode="install", config_path=str(selected),
                                 permit_path=str(path), cli_runner=self.runner, session_factory=self.factory)
                self.assertIsNotNone(result.code)
                self.assertIsNone(result.run_id)
                self.assertEqual(list(self.work.iterdir()), [])
                if alternate.exists() or alternate.is_symlink():
                    alternate.unlink()
                self.write(self.config_path, original)
        self.assertEqual(self.calls(), [])

    def test_nonreplenishing_phase_consumed_even_with_new_ids_after_preidentity_failure(self):
        path = self.permit("install")
        runner = Mock(side_effect=RuntimeError("SECRET CLI failure"))
        result = pub.run(enabled=True, mode="install", config_path=str(self.config_path),
                         permit_path=str(path), cli_runner=runner, session_factory=self.factory)
        self.assertIsNotNone(result.run_id)
        self.assertTrue((self.work / f"{WORKFLOW}.install.attempt").exists())
        result = self.invoke("install")
        self.assertEqual(result.code, "attempt-consumed")
        self.assertEqual(self.calls(), [])

    def test_historical_readonly_inode_lock_excludes_other_attempts(self):
        path = self.permit("install")
        fd = os.open(self.ledger_path, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = self.invoke("install", path=path)
        self.assertEqual(result.code, "attempt-consumed")
        self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.work.iterdir()), [])

    def test_missing_predecessor_and_unknown_custody_entries_refuse_before_identity(self):
        self.write(self.work / "unapproved-entry", b"unapproved")
        result = self.invoke("install")
        self.assertEqual(result.code, "custody-invalid")
        self.assertEqual(self.calls(), [])

    def test_permit_strict_types_bounds_mode_operator_and_window_matrix(self):
        path = self.permit("install")
        original = json.loads(path.read_bytes())
        changes = (
            ("max_attempts", True), ("max_attempts", 2),
            ("expected_event_count", True), ("expected_event_count", 1),
            ("expected_event_tip_sha256", "a" * 64), ("mode", "publish"),
            ("expected_operator_oid", str(uuid4())), ("config_sha256", "0" * 64),
            ("expires_utc", "2026-12-17T17:30:01.000000Z"),
            ("expires_utc", "2026-12-17T17:00:00.000000Z"),
            ("not_before_utc", "2026-12-17T17:01:00.000000Z"),
            ("not_before_utc", "2026-12-17T16:59:00Z"),
            ("original_publish_permit", self.ref(self.config_path)),
            ("extra", "SECRET"),
        )
        for key, value in changes:
            with self.subTest(key=key, value=value):
                self.write(path, canonical({**original, key: value}))
                result = self.invoke("install", path=path)
                self.assertIsNotNone(result.code)
                self.assertIsNone(result.run_id)
                self.assertEqual(list(self.work.iterdir()), [])
        self.assertEqual(self.calls(), [])

    def test_consumed_run_and_permit_ids_cannot_be_reused_in_later_phase(self):
        self.prepare("install")
        for field in ("run_id", "permit_id"):
            with self.subTest(field=field):
                path = self.permit("inspect-install")
                value = json.loads(path.read_bytes())
                value[field] = self.permits["install"][field]
                self.write(path, canonical(value))
                calls = self.calls()
                result = self.invoke("inspect-install", path=path)
                self.assertEqual(result.code, "attempt-consumed")
                self.assertEqual(self.calls(), calls)

    def test_missing_custody_is_not_created_or_replaced(self):
        path = self.permit("install")
        self.work.rmdir()
        result = pub.run(enabled=True, mode="install", config_path=str(self.config_path),
                         permit_path=str(path), cli_runner=self.runner, session_factory=self.factory)
        self.assertIsNotNone(result.code)
        self.assertIsNone(result.run_id)
        self.assertFalse(self.work.exists())
        self.assertEqual(self.calls(), [])

    def test_protected_snapshot_detects_replacement_even_when_bytes_match(self):
        snapshots = custody.Snapshots()
        path = self.root / "protected.json"
        self.write(path, b'{"value":1}')
        self.assertEqual(snapshots.read(str(path), 100), b'{"value":1}')
        replacement = self.root / "replacement.json"
        self.write(replacement, path.read_bytes())
        replacement.replace(path)
        with self.assertRaises(pub.PublicationError):
            snapshots.recheck()

    def test_missing_evidence_after_reservation_permanently_latches_later_mutation(self):
        self.prepare("install")
        self.evidence_path("install").unlink()  # Simulated external process death/evidence loss.
        # Supplying plausible predecessor bytes elsewhere does not reset a slot.
        path = self.root / "inspect-install.permit.json"
        permit = deepcopy(self.permits["install"])
        permit.update(mode="inspect-install", permit_id=str(uuid4()), run_id=str(uuid4()),
                      predecessor_evidence=None)
        self.write(path, canonical(permit))
        result = self.invoke("inspect-install", path=path)
        self.assertIsNotNone(result.code)
        self.assertEqual(self.invoke("install").code, "attempt-consumed")

    def test_evidence_fsync_failure_after_commit_returns_unknown_and_preserves_rows(self):
        self.prepare()
        self.approvals()
        original = custody.PublicationCustody.evidence

        def failing_evidence(held, value):
            if value["mode"] == "publish":
                raise OSError("SECRET fsync failure")
            return original(held, value)

        with patch.object(custody.PublicationCustody, "evidence", failing_evidence):
            result = self.invoke("publish")
        self.assertEqual(result.code, "commit-outcome-unknown")
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(len(self.state()["tables"]["DemoPublishedCatalog"]), 1)
        self.assertEqual(self.invoke("publish").code, "attempt-consumed")


class ExceptionalInspectionTests(PublicationCase):
    """§19.9's deep historical-permit matrix, not just raw-hash rejection."""

    def exceptional_packet(self, *, retained_evidence=True):
        self.prepare()
        self.approvals()
        self.fault = ("commit", "persisted")
        self.assertEqual(self.invoke("publish").code, "commit-outcome-unknown")
        self.fault = None
        original_path = self.root / "publish.permit.json"
        attempt_path = self.work / f"{WORKFLOW}.publish.attempt"
        failed = self.evidence("publish")
        inspection = {
            **self.permits["publish"], "mode": "inspect-release",
            "permit_id": str(uuid4()), "run_id": str(uuid4()),
            "expected_event_count": 3, "expected_event_tip_sha256": None,
            "predecessor_evidence": None, "original_publish_permit": self.ref(original_path)}
        if not retained_evidence:
            self.evidence_path("publish").unlink()
        return {
            "original_path": original_path, "original": json.loads(original_path.read_bytes()),
            "attempt_path": attempt_path, "attempt": json.loads(attempt_path.read_bytes()),
            "failed": failed if retained_evidence else None, "inspection": inspection}

    def bind_packet(self, packet, *, original=None, owner=None, mapping_fault=None):
        """Construct negative historical inputs with coherent raw-byte hashes.

        These are synthetic test histories created outside runtime. Altering a
        real consumed permit/history is neither exposed nor authorized.
        """
        original = deepcopy(original if original is not None else packet["original"])
        inspection = deepcopy(packet["inspection"])
        if owner is not None:
            self.write(self.root / "owner.json", canonical(owner))
            original["owner_approval"] = self.ref(self.root / "owner.json")
            inspection["owner_approval"] = self.ref(self.root / "owner.json")
        self.write(packet["original_path"], canonical(original))
        original_hash = digest(original)
        attempt = {**packet["attempt"], "permit_sha256": original_hash}
        self.write(packet["attempt_path"], canonical(attempt))
        inspection["original_publish_permit"] = self.ref(packet["original_path"])
        if packet["failed"] is not None:
            failed = deepcopy(packet["failed"])
            failed["permit_sha256"] = original_hash
            failed["input_hashes"][str(packet["original_path"])] = original_hash
            if owner is not None:
                failed["input_hashes"][str(self.root / "owner.json")] = digest(owner)
            if mapping_fault is not None:
                other = self.root / "explicit-other-original.json"
                self.write(other, canonical(original))
                if mapping_fault in ("conflicting", "missing"):
                    del failed["input_hashes"][str(packet["original_path"])]
                if mapping_fault in ("duplicate", "conflicting"):
                    failed["input_hashes"][str(other)] = original_hash
            self.write(self.evidence_path("publish"), canonical(failed))
            inspection["predecessor_evidence"] = self.ref(self.evidence_path("publish"))
        path = self.root / "inspect-release.permit.json"
        self.write(path, canonical(inspection))
        # Verify the negative case cannot be dismissed at the old shallow hash
        # mismatch: explicit Ref, original, consumed header and failed evidence
        # all agree before running the actual admission machinery.
        self.assertEqual(sha(packet["original_path"].read_bytes()),
                         inspection["original_publish_permit"]["sha256"])
        self.assertEqual(attempt["permit_sha256"], original_hash)
        if packet["failed"] is not None:
            self.assertEqual(self.evidence("publish")["permit_sha256"], original_hash)
        return path

    def assert_inspection_refusal(self, path, code, *, reaches_consumed_check=None):
        calls, state = self.calls(), self.state()
        publish_attempt = (self.work / f"{WORKFLOW}.publish.attempt").read_bytes()
        original_check = custody.PublicationCustody._publish_permit
        with patch.object(custody.PublicationCustody, "_publish_permit", autospec=True,
                          side_effect=original_check) as consumed_check:
            result = self.invoke("inspect-release", path=path)
        self.assertEqual(result.code, code)
        self.assertIsNone(result.run_id)
        self.assertIsNone(result.catalog_bytes)
        self.assertEqual(self.calls(), calls, "refusal must precede identity/SQL")
        self.assertEqual(self.state(), state)
        self.assertEqual((self.work / f"{WORKFLOW}.publish.attempt").read_bytes(), publish_attempt)
        self.assertFalse((self.work / f"{WORKFLOW}.inspect-release.attempt").exists())
        self.assertFalse(self.evidence_path("inspect-release").exists())
        if reaches_consumed_check is not None:
            self.assertEqual(consumed_check.call_count, int(reaches_consumed_check))

    def test_hash_consistent_original_permit_historical_windows_reach_reservation_checks(self):
        packet = self.exceptional_packet()
        for start, end in (
            (STAMP, STAMP),  # nonpositive interval
            ("2026-12-17T17:01:00.000000Z", END),  # reserved before original start
            (START, "2026-12-17T16:59:59.000000Z"),  # reserved after original expiry
            (START, "2026-12-17T17:30:01.000000Z"),  # >30 minute duration
            (START, "2026-12-17T17:03:00.000000Z"),  # exactly 180s is insufficient
            ("2026-12-17T16:59:00Z", END),  # malformed historical UTC
        ):
            with self.subTest(start=start, end=end):
                original = {**packet["original"], "not_before_utc": start, "expires_utc": end}
                path = self.bind_packet(packet, original=original)
                self.assert_inspection_refusal(path, "approval-denied", reaches_consumed_check=True)

    def test_hash_consistent_original_owner_historical_window_intersection_is_required(self):
        packet = self.exceptional_packet()
        owner = json.loads((self.root / "owner.json").read_bytes())
        for start, end in (
            (STAMP, STAMP),
            ("2026-12-17T17:00:01.000000Z", END),
            (START, "2026-12-17T17:03:00.000000Z"),
            (START, "2026-12-17T17:30:01.000000Z"),
        ):
            with self.subTest(start=start, end=end):
                path = self.bind_packet(packet, owner={
                    **owner, "not_before_utc": start, "expires_utc": end})
                self.assert_inspection_refusal(path, "approval-denied", reaches_consumed_check=True)

    def test_hash_consistent_original_closed_shape_ids_and_artifact_bindings_are_checked(self):
        packet = self.exceptional_packet()
        cases = (
            ("mode", "inspect-release", "approval-denied"),
            ("max_attempts", True, "approval-denied"),
            ("expected_event_count", 3, "approval-denied"),
            ("original_publish_permit", self.ref(self.root / "owner.json"), "approval-denied"),
            ("run_id", str(uuid4()), "custody-invalid"),
            ("permit_id", str(uuid4()), "custody-invalid"),
            ("workflow_id", str(uuid4()), "custody-invalid"),
            ("config_sha256", "0" * 64, "custody-invalid"),
            ("policy_sha256", "0" * 64, "custody-invalid"),
            ("manifest_sha256", "0" * 64, "approval-denied"),
            ("source_set_sha256", "0" * 64, "approval-denied"),
            ("query_set_sha256", "0" * 64, "approval-denied"),
            ("expected_operator_oid", str(uuid4()), "approval-denied"),
            ("expected_event_tip_sha256", "0" * 64, "review-invalid"),
        )
        for field, value, code in cases:
            with self.subTest(field=field):
                path = self.bind_packet(packet, original={**packet["original"], field: value})
                self.assert_inspection_refusal(path, code, reaches_consumed_check=True)

    def test_hash_consistent_original_approval_and_predecessor_refs_must_be_exact(self):
        packet = self.exceptional_packet(retained_evidence=False)
        for field in ("owner_approval", "technical_review", "predecessor_evidence"):
            with self.subTest(field=field):
                expected_ref = packet["original"][field]
                alternate = self.root / f"alternate-{field}.json"
                self.write(alternate, Path(expected_ref["path"]).read_bytes())
                original = {**packet["original"], field: self.ref(alternate)}
                # Same bytes/hash but a different explicit path is not the
                # original owner's endorsed Ref or predecessor identity.
                self.assertEqual(original[field]["sha256"], expected_ref["sha256"])
                path = self.bind_packet(packet, original=original)
                self.assert_inspection_refusal(path, "review-invalid", reaches_consumed_check=True)

    def test_failed_evidence_original_bindings_missing_duplicate_or_conflicting_refuse(self):
        packet = self.exceptional_packet()
        for fault in ("missing", "duplicate", "conflicting"):
            with self.subTest(fault=fault):
                path = self.bind_packet(packet, mapping_fault=fault)
                self.assert_inspection_refusal(path, "custody-invalid", reaches_consumed_check=True)

    def test_protected_original_snapshot_replacement_or_inplace_change_prevents_reservation(self):
        packet = self.exceptional_packet()
        original_open = custody.PublicationCustody.open
        for fault in ("replacement-same-bytes", "inplace-change"):
            with self.subTest(fault=fault):
                path = self.bind_packet(packet)

                def changed_after_snapshot(held, fault=fault):
                    result = original_open(held)
                    original = packet["original_path"]
                    if fault == "replacement-same-bytes":
                        replacement = self.root / "replacement-original.json"
                        self.write(replacement, original.read_bytes())
                        replacement.replace(original)
                    else:
                        self.write(original, original.read_bytes() + b"\n")
                    return result

                with patch.object(custody.PublicationCustody, "open", changed_after_snapshot):
                    self.assert_inspection_refusal(path, "custody-invalid", reaches_consumed_check=True)

    def test_ordinary_confirmed_inspection_forbids_supplied_original_ref(self):
        self.prepare("publish")
        path = self.permit("inspect-release")
        inspection = json.loads(path.read_bytes())
        inspection["original_publish_permit"] = self.ref(self.root / "publish.permit.json")
        self.write(path, canonical(inspection))
        self.assert_inspection_refusal(path, "approval-denied", reaches_consumed_check=False)

    def test_exceptional_original_ref_protection_shape_hash_and_size_safe_codes(self):
        packet = self.exceptional_packet(retained_evidence=False)
        valid = packet["inspection"]
        missing_path = self.root / "absent-original.json"
        oversized = self.root / "oversized-original.json"
        self.write(oversized, b" " * 16385)
        cases = (
            (None, "approval-denied"),
            ({}, "approval-denied"),
            ({"path": str(packet["original_path"]), "sha256": "BAD"}, "approval-denied"),
            ({"path": "relative.json", "sha256": "a" * 64}, "approval-denied"),
            ({"path": str(packet["original_path"]), "sha256": "0" * 64}, "artifact-mismatch"),
            ({"path": str(missing_path), "sha256": "a" * 64}, "custody-invalid"),
            (self.ref(oversized), "bounds-exceeded"),
        )
        for original_ref, code in cases:
            with self.subTest(ref=original_ref, code=code):
                path = self.root / "inspect-release.permit.json"
                self.write(path, canonical({**valid, "original_publish_permit": original_ref}))
                self.assert_inspection_refusal(path, code, reaches_consumed_check=False)
        # Permissions/links are not made acceptable by a matching content hash.
        for fault in ("world-readable", "symlink", "hardlink"):
            with self.subTest(protection=fault):
                path = self.bind_packet(packet)
                original = packet["original_path"]
                raw = original.read_bytes()
                alternate = self.root / "linked-original.json"
                if fault == "world-readable":
                    original.chmod(0o644)
                elif fault == "symlink":
                    self.write(alternate, raw)
                    original.unlink()
                    original.symlink_to(alternate)
                else:
                    os.link(original, alternate)
                try:
                    self.assert_inspection_refusal(path, "custody-invalid", reaches_consumed_check=False)
                finally:
                    if fault == "symlink":
                        original.unlink()
                        self.write(original, raw)
                    else:
                        original.chmod(0o600)
                    if alternate.exists():
                        alternate.unlink()


if __name__ == "__main__":
    unittest.main()
