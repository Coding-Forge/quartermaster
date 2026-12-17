"""Isolated synthetic publication (§19.9). Imports are inert; default is off.

The original draft, records and historical custody are never writable through
this module. Owner-controlled handoff files are a bounded trust assumption,
not signatures, application authentication, or historical import certification.
"""

import json
import re
import time
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import timedelta
from pathlib import Path

from demo_population import canonical, digest, now, sha, utc, uuid, validate_draft

ROOT = Path(__file__).absolute().parent.parent
MODES = ("validate-artifacts", "install", "inspect-install", "validate-current",
         "publish", "inspect-release")
PHASES = MODES[1:]
EXTENSION = "i2-demo-publication-1"
CATALOG_ID = "quartermaster-supply-chain"
VERSION = "0.1.0"
ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
CAVEATS = (
    "synthetic-current-contents-publication-only", "one-synthetic-group-only",
    "instances-historical-proof-missing", "historical-terminal-absent",
    "historical-session-closure-unproven", "historical-import-not-certified",
    "population-write-hold-remains", "no-hosted-activation", "no-source-history",
    "not-gold-readiness", "no-schedule-impact",
)
CODES = frozenset((
    "disabled", "request-invalid", "config-invalid", "artifact-mismatch",
    "approval-denied", "baseline-invalid", "custody-invalid", "attempt-consumed",
    "identity-denied", "target-mismatch", "permission-denied", "schema-mismatch",
    "payload-invalid", "bounds-exceeded", "drift-detected", "transaction-unsupported",
    "timeout", "cancelled", "sql-failed", "rollback-unconfirmed", "cleanup-failed",
    "evidence-failed", "existing-target", "event-conflict", "release-conflict",
    "review-stale", "review-invalid", "owner-approval-missing", "publication-latched",
    "partial-ddl", "commit-outcome-unknown", "artifact-format-unsupported",
))
POPULATION_SHA256 = "6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b"
TARGET_SHA256 = "1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09"
ACCEPTED_READ_SHA256 = "4129f52b39af4ba88e59391b3bbe1dc959c489c325b31c61e24ab0253abf107e"
SQL_PATH = "ontology/migrations/0004_i2_demo_publication.sql"
ORIGINAL_MANIFEST_PATH = "ontology/migrations/0004_i2_demo_publication.manifest.json"
MANIFEST_PATH = "ontology/migrations/0004_i2_demo_publication_reader_v2.manifest.json"
RECOVERY_ANCHORS = {
    "workflow_id": "e82adb6d-f6bd-4cfe-bc1b-ebe11d5c946f",
    "run_id": "ef5e4398-20e6-4e7f-8ae4-b1ef16f54d4d",
    "permit_id": "32359c17-e58f-4cac-8392-247390b50f09",
    "attempt": "0ffaa98d1bd50f1045ea23a7b552796bd32bbb576dd0d447efa6e7d3f27060ce",
    "permit": "d5c8aa4e43ea930335ab6e9b0297953cd146ab6a0829ac516f39b411b70702f1",
    "evidence": "d544ed5c2f5b095de2ac8c5e2abd50ad4c06a03a1ea74b10e23603a0118fe909",
    "config": "6d0ea8a88080e37c7bdc74aba10e915e34c8e791b8aebc6fb889b0aa607a7335",
    "policy": "cd90d5f25830cd22561cd9fa9b0aa693651080f7ce4db6ab7d54f44cae4fc6d4",
    "manifest": "c52a42241a8a026e8e7f98e6f864edc5bbe76be4b799c89f6753b158669f7eec",
    "source": "f3e824f032916e95d9b9bd586ee42dcfdef822f1fbf010ae2849cce677b01565",
    "query": "84f54c3236c7cecacf7a929df83b61130e8051f1a6d6bf9bc3e17e19fcdeb02a",
    "sql": "5f122d754da297760aea75586714cfea4f4a0046bde101ba986abc2cc303863c",
    "extension": "a48983201c5ebc661dad0264aae5e4d288a195afacd615ab8871b733cd1b5aaa",
}
RECOVERY_SOURCE_PATHS = (
    "ontology/adapters/demo_publication_odbc.py", "ontology/demo_publication.py",
    "ontology/demo_publication_custody.py", "ontology/operator_demo_publication.py",
)
SCHEMA_PATH = "ontology/contracts/catalog.schema.json"
CATALOG_PATH = "ontology/contracts/fixtures/supply-chain.catalog.json"
VALIDATOR_PATH = "ontology/contracts/validate.py"
# Explicit transitive closure. The manifest is excluded from its own hash domain.
SOURCE_PATHS = (
    "ontology/demo_publication.py", "ontology/demo_publication_custody.py",
    "ontology/operator_demo_publication.py", "ontology/adapters/demo_publication_odbc.py",
    "ontology/demo_population.py", "ontology/operational_records.py",
    "ontology/operational_example.py", "ontology/adapters/demo_population_odbc.py",
    "ontology/adapters/sql_profile.py", "ontology/adapters/operator_sql_preflight.py",
    "ontology/adapters/operator_initialization.py",
    "ontology/adapters/operator_initialization_odbc.py",
    "ontology/adapters/operator_initialization_queries.py",
    SCHEMA_PATH, VALIDATOR_PATH, CATALOG_PATH, SQL_PATH,
    "ontology/migrations/0003_i2_demo_population_corrected.manifest.json",
    "ontology/migrations/0003_i2_demo_population_corrected.sql",
    "ontology/migrations/0003_i2_demo_migration_recovery.manifest.json",
    "ontology/migrations/0002_i2_demo_population.manifest.json",
    "ontology/migrations/0002_i2_demo_population.sql",
    "ontology/migrations/0002_i2_demo_definitions.manifest.json",
    "ontology/migrations/0002_i2_demo_instances.manifest.json",
    "ontology/migrations/i2_schema_initialization.sql",
    "ontology/migrations/i2_schema_initialization.manifest.json",
)
OLD_COLUMNS = {
    "DemoExtension": ("extension_id", "migration_sha256", "manifest_sha256",
                      "base_schema_sha256", "run_id", "installed_at_utc", "operator_reference"),
    "DemoImportReceipt": ("import_id", "extension_id", "checkpoint", "run_id",
                          "manifest_bytes", "manifest_sha256", "payload_sha256",
                          "catalog_sha256", "row_count", "recorded_at_utc", "operator_reference"),
    "DemoCatalog": ("catalog_id", "catalog_version", "import_id", "status", "raw_bytes",
                    "raw_sha256", "canonical_bytes", "canonical_sha256",
                    "schema_sha256", "validator_sha256"),
    "DemoRecord": ("catalog_id", "catalog_version", "record_id", "import_id", "record_kind",
                   "definition_id", "evidence_kind", "source_id", "as_of_date",
                   "key_bytes", "key_sha256", "record_bytes", "record_sha256"),
}
NEW_COLUMNS = {
    "DemoPublicationExtension": (
        "singleton", "extension_id", "workflow_id", "install_run_id", "installed_at_utc",
        "migration_sha256", "manifest_sha256", "policy_sha256", "target_evidence_sha256",
        "historical_ledger_sha256", "baseline_sha256"),
    "DemoPublicationEvent": (
        "event_sequence", "event_id", "singleton", "run_id", "event_kind",
        "candidate_sha256", "previous_event_sha256", "event_bytes", "event_sha256"),
    "DemoPublishedCatalog": (
        "catalog_id", "catalog_version", "release_id", "singleton", "candidate_sha256",
        "original_raw_sha256", "original_canonical_sha256", "record_snapshot_bytes",
        "record_snapshot_sha256", "catalog_bytes", "catalog_bytes_sha256",
        "manifest_bytes", "manifest_sha256", "validation_event_id", "review_event_id",
        "publication_event_id"),
}
PRIMARY = {
    "DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
    "DemoCatalog": ("catalog_id", "catalog_version"),
    "DemoRecord": ("catalog_id", "catalog_version", "record_id"),
    "DemoPublicationExtension": ("singleton",),
    "DemoPublicationEvent": ("event_sequence",),
    "DemoPublishedCatalog": ("catalog_id", "catalog_version"),
}
OLD_COUNTS = dict(zip(OLD_COLUMNS, (1, 2, 1, 6), strict=True))


class PublicationError(Exception):
    def __init__(self, code):
        self.code = code if code in CODES else "sql-failed"
        super().__init__(self.code)


def check(condition, code="payload-invalid"):
    if not condition:
        raise PublicationError(code)


def exact(value, fields, code="payload-invalid"):
    check(type(value) is dict and set(value) == set(fields.split()), code)
    return value


def hash_value(value, code="payload-invalid"):
    check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, code)
    return value


def identifier(value, *, person=False):
    check(type(value) is str and 1 <= len(value) <= 128
          and all(32 <= ord(c) <= 126 for c in value), "config-invalid")
    if person:
        check(re.fullmatch(r"[a-z][a-z0-9]*([._-][a-z0-9]+)*", value) is not None,
              "config-invalid")
    return value


def decode(raw, limit=131072):
    """Strict bounded JSON; policy device/inode explicitly allow signed 64 bits."""
    check(type(raw) is bytes and 0 < len(raw) <= limit, "bounds-exceeded")

    def pairs(items):
        result = {}
        for key, value in items:
            check(key not in result)
            result[key] = value
        return result

    def reject(_):
        raise PublicationError("payload-invalid")

    def integer(text):
        check(len(text) <= 20, "bounds-exceeded")
        result = int(text)
        check(-(2**63) <= result <= 2**63 - 1, "bounds-exceeded")
        return result

    def bounds(value, depth=0):
        check(depth <= 16, "bounds-exceeded")
        if type(value) is dict:
            check(len(value) <= 512, "bounds-exceeded")
            for key, child in value.items():
                check(type(key) is str and len(key) <= 1024, "bounds-exceeded")
                bounds(child, depth + 1)
        elif type(value) is list:
            check(len(value) <= 2048, "bounds-exceeded")
            for child in value:
                bounds(child, depth + 1)
        elif type(value) is str:
            check(len(value) <= 262144, "bounds-exceeded")
            if len(value) > 32768:
                check(re.fullmatch("[0-9a-f]+", value) is not None, "bounds-exceeded")
            value.encode("utf-8", "strict")
        else:
            check(value is None or type(value) in (bool, int))
    try:
        result = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                            parse_float=reject, parse_constant=reject, parse_int=integer)
        bounds(result)
        return result
    except PublicationError:
        raise
    except (ValueError, UnicodeError, RecursionError):
        raise PublicationError("payload-invalid") from None


def failure_code(exc):
    code = getattr(exc, "code", None)
    if code in CODES:
        return code
    if isinstance(exc, (KeyboardInterrupt, SystemExit)) or type(exc).__name__ == "CancelledError":
        return "cancelled"
    if isinstance(exc, TimeoutError):
        return "timeout"
    if code in ("identity-context-denied", "token-unavailable", "token-expired"):
        return "identity-denied"
    if code in ("result-invalid", "readback-mismatch"):
        return "payload-invalid"
    if type(exc).__name__ in ("ValidationError", "SchemaError"):
        return "payload-invalid"
    return "sql-failed"


def check_window(permit, owner=None, remaining=0):
    current = utc(now())
    windows = (permit, owner) if owner is not None and permit["mode"] == "publish" else (permit,)
    for window in windows:
        start, end = utc(window["not_before_utc"]), utc(window["expires_utc"])
        check(timedelta(0) < end - start <= timedelta(minutes=30)
              and start <= current and current + timedelta(seconds=remaining) < end,
              "approval-denied")


@dataclass(frozen=True, repr=False)
class PublicationOutcome:
    outcome: str
    phase: str | None = None
    run_id: str | None = None
    code: str | None = None
    evidence_sha256: str | None = None
    candidate_sha256: str | None = None
    release_id: str | None = None
    catalog_bytes_sha256: str | None = None
    _catalog_bytes: bytes | None = field(default=None, repr=False)

    @property
    def catalog_bytes(self):
        return self._catalog_bytes

    def to_dict(self):
        result = asdict(self)
        del result["_catalog_bytes"]
        return {"mode": "i2-demo-publication", **result,
                "historical_write_hold": True, "caveats": list(CAVEATS)}


def blob(row, column, cap, hash_column=None):
    value = row[column]
    check(type(value) is str and 0 < len(value) <= 2 * cap and len(value) % 2 == 0
          and re.fullmatch("[0-9a-f]+", value) is not None)
    raw = bytes.fromhex(value)
    hash_column = hash_column or (
        "catalog_bytes_sha256" if column == "catalog_bytes"
        else column.removesuffix("_bytes") + "_sha256")
    check(sha(raw) == row[hash_column])
    return raw


def _projection(schema, tables, original):
    """Independent §19.8 projection, not the held population admission machine."""
    tables = deepcopy(tables)
    roles = {r["import_id"]: r["checkpoint"] for r in tables["DemoImportReceipt"]}
    result = []
    for table in sorted(original + tuple(OLD_COLUMNS)):
        rows = tables.get(table, [])
        for row in rows:
            if table in ("DemoExtension", "DemoImportReceipt"):
                for key in ("run_id", "installed_at_utc", "recorded_at_utc"):
                    row.pop(key, None)
            if "import_id" in row:
                row["import_id"] = roles[row["import_id"]]
        if table in PRIMARY:
            rows.sort(key=lambda r: canonical([r[k] for k in PRIMARY[table]]))
        result.append({"name": "ontology_i2." + table, "count": len(rows), "rows": rows})
    return {"format": "i2-draft-demo-state-v1", "schema": schema, "tables": result}


def validate_old_rows(tables, inputs):
    """Decode SQL bytes, validate every selector/hash/receipt/key/document/link."""
    artifacts, baseline = inputs["artifacts"], inputs["baseline"]
    for table, count in OLD_COUNTS.items():
        check(type(tables[table]) is list and len(tables[table]) == count)
        keys = []
        for row in tables[table]:
            exact(row, " ".join(OLD_COLUMNS[table]))
            for key, value in row.items():
                check(value is not None or key in ("definition_id", "evidence_kind"))
                if key.endswith("_sha256"):
                    hash_value(value)
                elif key in ("run_id", "import_id"):
                    uuid(value)
            keys.append(canonical([row[k] for k in PRIMARY[table]]))
        check(len(set(keys)) == count)
        if table != "DemoImportReceipt":  # Native uniqueidentifier order is NOT lexical.
            check(keys == sorted(keys))
    check(digest(tables) == baseline["demo_rows_sha256"], "drift-detected")
    extension = tables["DemoExtension"][0]
    migration_raw = artifacts[
        "ontology/migrations/0003_i2_demo_population_corrected.manifest.json"]
    migration = decode(migration_raw)
    check(extension["extension_id"] == "i2-draft-demo-1"
          and extension["migration_sha256"] == migration["sql_sha256"]
          and extension["manifest_sha256"] == sha(migration_raw)
          and extension["base_schema_sha256"] == migration["base_schema_sha256"])
    identifier(extension["operator_reference"])
    receipts = {r["checkpoint"]: r for r in tables["DemoImportReceipt"]}
    check(set(receipts) == {"definitions", "instances"})
    check(len({extension["run_id"]} | {r["run_id"] for r in receipts.values()}) == 3)
    for stage, receipt in receipts.items():
        expected = artifacts[f"ontology/migrations/0002_i2_demo_{stage}.manifest.json"]
        check(blob(receipt, "manifest_bytes", 131072) == expected
              and receipt["extension_id"] == extension["extension_id"])
        manifest = decode(expected)
        check(receipt["payload_sha256"] == manifest["payload_sha256"]
              and receipt["catalog_sha256"] == manifest["catalog_sha256"]
              and type(receipt["row_count"]) is int
              and receipt["row_count"] == (1 if stage == "definitions" else 6))
        identifier(receipt["operator_reference"])
    check(utc(extension["installed_at_utc"]) <= utc(receipts["definitions"]["recorded_at_utc"])
          <= utc(receipts["instances"]["recorded_at_utc"]))
    row = tables["DemoCatalog"][0]
    check((row["catalog_id"], row["catalog_version"], row["status"], row["import_id"]) ==
          (CATALOG_ID, VERSION, "draft", receipts["definitions"]["import_id"]))
    raw = blob(row, "raw_bytes", 65536)
    document = decode(raw, 65536)
    check(canonical(document) == blob(row, "canonical_bytes", 65536)
          and raw == artifacts[CATALOG_PATH]
          and row["schema_sha256"] == sha(artifacts[SCHEMA_PATH])
          and row["validator_sha256"] == sha(artifacts[VALIDATOR_PATH])
          and row["canonical_sha256"] == receipts["definitions"]["catalog_sha256"])
    validate_draft(document, artifacts[SCHEMA_PATH])
    check(document["catalog_id"] == CATALOG_ID and document["catalog_version"] == VERSION
          and document["governance"]["status"] == "draft"
          and all(document["governance"][k] is None for k in
                  ("reviewed_by", "reviewed_at", "published_at")))
    docs = {}
    records = {r["record_id"]: r for r in tables["DemoRecord"]}
    check(set(records) == set(ROLES))
    for role, record in records.items():
        check(record["catalog_id"] == CATALOG_ID and record["catalog_version"] == VERSION
              and record["import_id"] == receipts["instances"]["import_id"]
              and record["source_id"] == "quartermaster-gold"
              and record["as_of_date"] == "2026-12-01")
        key_raw = blob(record, "key_bytes", 2048)
        record_raw = blob(record, "record_bytes", 8192)
        key, doc = decode(key_raw, 2048), decode(record_raw, 8192)
        check(canonical(key) == key_raw and canonical(doc) == record_raw and doc["key"] == key)
        for name, column in (
                ("record_id", "record_id"), ("kind", "record_kind"),
                ("definition_id", "definition_id"), ("evidence_kind", "evidence_kind"),
                ("source_id", "source_id"), ("as_of_date", "as_of_date")):
            check(doc[name] == record[column])
        check(doc["mode"] == "i2-draft-demo" and doc["is_synthetic"] is True)
        docs[role] = doc
    ordered = [docs[r] for r in ROLES]
    manifest = decode(artifacts["ontology/migrations/0002_i2_demo_instances.manifest.json"])
    check(canonical(ordered) == canonical(manifest["records"])
          and digest(ordered) == receipts["instances"]["payload_sha256"])
    _validate_links(document, docs)
    return document, records, receipts


def _validate_links(catalog, docs):
    entities = {e["id"]: e for e in catalog["entity_types"]}
    relations = {r["id"]: r for r in catalog["relationship_types"]}
    check(set(entities) == set(ROLES[:3]) and set(relations) == set(ROLES[3:5]))
    for role, definition in entities.items():
        doc = docs[role]
        check(doc["kind"] == "entity" and doc["endpoints"] == [] and doc["input_links"] == []
              and doc["key"] == [[k, "string", doc["payload"][k]] for k in definition["key"]])
    for role, definition in relations.items():
        doc, key = docs[role], []
        check(doc["kind"] == "relationship" and len(doc["endpoints"]) == 2
              and doc["input_links"] == [])
        endpoints = {e["direction"]: e["record_id"] for e in doc["endpoints"]}
        check(set(endpoints) == {"source", "target"} and endpoints["target"] == "part")
        for direction in ("source", "target"):
            endpoint_id = definition[direction]["entity_type_id"]
            check(endpoints[direction] == endpoint_id and endpoint_id in entities)
            for name, kind, value in docs[endpoint_id]["key"]:
                check(definition[direction]["key_columns"][name] ==
                      entities[endpoint_id]["binding"]["property_columns"][name])
                key.append([direction + "." + name, kind, value])
        check(key == doc["key"])
    evidence = docs["direct-dependency"]
    check(evidence["kind"] == "evidence" and evidence["endpoints"] == []
          and evidence["input_links"] == [{"role": r, "record_id": r} for r in ROLES[:5]])
    payload = evidence["payload"]
    expected = {
        "supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001",
        "program-id": "DEMO-PROG-001", "bom-id": "DEMO-BOM-001", "bom-quantity": 2,
        "sole-source": True, "as-of-date": "2026-12-01",
        "dataset-version": "quartermaster-starter-v1",
        "calculation-version": "direct-dependency-v1", "is-synthetic": True,
        "schedule-impact-calculated": False,
    }
    for k, v in expected.items():
        check(type(payload[k]) is type(v) and payload[k] == v)
    for role in ROLES[:5]:
        for key, value in docs[role]["payload"].items():
            check(type(payload[key]) is type(value) and payload[key] == value)
    check(sum(len(d["endpoints"]) for d in docs.values()) == 4
          and sum(len(d["input_links"]) for d in docs.values()) == 5)
    check(len(catalog["sources"]) == 1)
    source = catalog["sources"][0]
    check(source["id"] == "quartermaster-gold"
          and source["snapshot"]["value"] == payload["as-of-date"]
          and source["dataset_version"] == payload["dataset-version"]
          and source["calculation_version"] == payload["calculation-version"])
    for definition in list(entities.values()) + list(relations.values()):
        check(definition["binding"]["source_id"] == source["id"]
              and definition["binding"]["object_schema"] == payload["object-schema"]
              and definition["binding"]["object_name"] == payload["object-name"])


def candidate_from_capture(capture, inputs, *, installed=True):
    from adapters.demo_publication_odbc import (
        ORIGINAL,
        validate_capture_shape,
        validate_metadata,
    )

    validate_capture_shape(capture, installed=installed)
    identity = capture["identity"]
    population, target = inputs["population"], inputs["target"]
    check(len(identity) == 1, "identity-denied")
    actual = identity[0]
    check(actual["database_name"] == population["profile"]["database"]
          and actual["principal_name"] == population["expected_sql_principal"]
          and actual["database_collation"] == target["database_collation"]
          and actual["schema_owner"] == "dbo", "target-mismatch")
    check(actual["view_definition"] == 1, "permission-denied")
    if inputs["mode"] == "install":
        check(actual["create_table"] == actual["alter_schema"] == 1, "permission-denied")
    for table in ORIGINAL + tuple(OLD_COLUMNS) + (tuple(NEW_COLUMNS) if installed else ()):
        permission = capture["permission:" + table]
        check(len(permission) == 1 and permission[0]["can_select"] == 1, "permission-denied")
        needed = (inputs["mode"] == "validate-current" and table == "DemoPublicationEvent"
                  or inputs["mode"] == "publish"
                  and table in ("DemoPublicationEvent", "DemoPublishedCatalog")
                  or inputs["mode"] == "install" and table == "DemoPublicationExtension")
        if needed:
            check(permission[0]["can_insert"] == 1, "permission-denied")
    validate_metadata(capture, inputs, installed=installed)
    for table in ORIGINAL:
        check(capture["Q13:" + table] == [{"has_rows": 0}])
    tables = {}
    for table, count in OLD_COUNTS.items():
        check(capture["count:" + table] == [{"row_count": count}])
        tables[table] = capture["rows:" + table]
    document, records, receipts = validate_old_rows(tables, inputs)
    schema = inputs["reconciliation"]["observations"][0]["schema"]
    check(digest(_projection(schema, tables, ORIGINAL)) == inputs["baseline"]["projection_sha256"],
          "drift-detected")
    snapshot = {
        "format": "i2-demo-publication-record-snapshot-v1",
        "catalog_id": CATALOG_ID, "catalog_version": VERSION,
        "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
        "instances_import_id": receipts["instances"]["import_id"],
        "records": [{"record_id": role, "key_sha256": records[role]["key_sha256"],
                     "record_sha256": records[role]["record_sha256"],
                     "row_sha256": digest(records[role])} for role in ROLES],
    }
    row = tables["DemoCatalog"][0]
    candidate = {
        "format": "i2-demo-publication-candidate-v1",
        "workflow_id": inputs["policy"]["workflow_id"],
        "catalog_id": CATALOG_ID, "catalog_version": VERSION, "original_status": "draft",
        "original_raw_sha256": row["raw_sha256"],
        "original_canonical_sha256": row["canonical_sha256"],
        "schema_sha256": row["schema_sha256"], "validator_sha256": row["validator_sha256"],
        "record_snapshot": snapshot, "record_snapshot_sha256": digest(snapshot),
        "demo_rows_sha256": digest(tables),
        **{k: inputs["permit"][k] for k in ("policy_sha256", "source_set_sha256",
                                           "query_set_sha256")},
        "baseline_sha256": inputs["config"]["baseline"]["sha256"],
        "accepted_read_sha256": inputs["config"]["accepted_read"]["sha256"],
        "historical_ledger_sha256": inputs["policy"]["historical_ledger_sha256"],
        "target_evidence_sha256": inputs["policy"]["target_evidence_sha256"],
        "caveats": list(CAVEATS),
    }
    check(len(canonical(snapshot)) <= 8192 and len(canonical(candidate)) <= 16384,
          "bounds-exceeded")
    return candidate, document


def validate_retained_install(inputs):
    """Pure recovery validator over explicit protected snapshots; no I/O/SQL.

    This reports compatibility of observations, never successful installation
    or receipt of a subsequent invocation's completion.
    """
    from adapters.demo_publication_odbc import registry_document
    from demo_publication_custody import (
        ATTEMPT_FIELDS,
        EVIDENCE_FIELDS,
        HISTORICAL_PERMIT_FIELDS,
    )

    recovery = inputs["recovery"]
    declaration, original = recovery["declaration"], recovery["manifest"]
    permit, policy, anchor = inputs["permit"], inputs["policy"], RECOVERY_ANCHORS
    attempt = exact(recovery["attempt"], ATTEMPT_FIELDS, "custody-invalid")
    historical = exact(recovery["permit"], HISTORICAL_PERMIT_FIELDS, "approval-denied")
    evidence = exact(recovery["evidence"], EVIDENCE_FIELDS, "custody-invalid")
    raw = inputs["snapshots"].raw
    for member, name in (("install_attempt", "attempt"), ("install_permit", "permit"),
                         ("failed_install_evidence", "evidence"), ("original_manifest", "manifest")):
        ref = declaration[member]
        check(sha(raw[ref["path"]]) == ref["sha256"] == anchor[name], "artifact-mismatch")
    check(attempt["format"] == "i2-demo-publication-attempt-v1"
          and canonical(attempt) == raw[declaration["install_attempt"]["path"]]
          and attempt["mode"] == historical["mode"] == evidence["mode"] == "install"
          and attempt["workflow_id"] == historical["workflow_id"] ==
          evidence["workflow_id"] == declaration["workflow_id"] == policy["workflow_id"] ==
          anchor["workflow_id"]
          and attempt["permit_id"] == historical["permit_id"] == anchor["permit_id"]
          and attempt["run_id"] == historical["run_id"] == evidence["run_id"] == anchor["run_id"]
          and attempt["permit_sha256"] == evidence["permit_sha256"] == anchor["permit"],
          "custody-invalid")
    for key, name in (("config_sha256", "config"), ("policy_sha256", "policy")):
        check(attempt[key] == historical[key] == declaration[key] == permit[key] == anchor[name],
              "approval-denied")
    check(historical["format"] == "i2-demo-publication-permit-v1"
          and historical["manifest_sha256"] == anchor["manifest"]
          and historical["source_set_sha256"] == declaration["original_source_set_sha256"] ==
          anchor["source"]
          and historical["query_set_sha256"] == declaration["query_set_sha256"] ==
          permit["query_set_sha256"] == digest(original["registry"]) == anchor["query"]
          and historical["expected_operator_oid"] == policy["operator_oid"]
          and type(historical["max_attempts"]) is int and historical["max_attempts"] == 1
          and type(historical["expected_event_count"]) is int
          and historical["expected_event_count"] == 0
          and all(historical[k] is None for k in (
              "expected_event_tip_sha256", "predecessor_evidence", "original_publish_permit",
              "owner_approval", "technical_review")), "approval-denied")
    identifier(historical["approval_reference"])
    reserved = utc(attempt["started_at_utc"])
    start, end = utc(historical["not_before_utc"]), utc(historical["expires_utc"])
    check(timedelta(0) < end - start <= timedelta(minutes=30)
          and start <= reserved and reserved + timedelta(seconds=180) < end, "approval-denied")
    check(evidence["format"] == "i2-demo-publication-evidence-v1"
          and evidence["outcome"] == "failed" and evidence["code"] == "partial-ddl"
          and evidence["cleanup_code"] is None
          and all(evidence[k] is True for k in (
              "rollback_confirmed", "idle_confirmed", "closed", "worker_dead"))
          and evidence["commit_attempted"] is False and evidence["commit_acknowledged"] is False
          and type(evidence["worker_exitcode"]) is int and evidence["worker_exitcode"] == 0
          and evidence["caveats"] == list(CAVEATS)
          and evidence["historical_ledger_before_sha256"] ==
          evidence["historical_ledger_after_sha256"] == policy["historical_ledger_sha256"],
          "publication-latched")
    check(utc(evidence["started_at_utc"]) <= reserved
          <= utc(evidence["completed_at_utc"]), "custody-invalid")
    for path in (inputs["config_path"], inputs["config"]["policy"]["path"],
                 declaration["install_attempt"]["path"], declaration["install_permit"]["path"]):
        check(evidence["input_hashes"].get(path) == sha(raw[path]), "custody-invalid")
    identity = evidence["identity_comparisons"]
    population = inputs["population"]
    check(type(identity) is dict and identity["matched"] is True
          and identity["cloud"] == "AzureUSGovernment" and identity["human_account"] is True
          and identity["claim_inspection_not_signature_verification"] is True
          and identity["operator_oid"] == policy["operator_oid"]
          and identity["tenant_id"] == population["expected_tenant_id"]
          and identity["subscription_id"] == population["expected_subscription_id"]
          and identity["audience"] in ("https://database.usgovcloudapi.net/",
                                       "https://database.usgovcloudapi.net")
          and identity["issuer"] in (
              f"https://sts.windows.net/{population['expected_tenant_id']}/",
              f"https://login.microsoftonline.us/{population['expected_tenant_id']}/v2.0"),
          "custody-invalid")
    actual_sources = {}
    for item in declaration["original_sources"]:
        actual_hash = sha(raw[item["artifact"]["path"]])
        check(actual_hash == item["artifact"]["sha256"], "artifact-mismatch")
        actual_sources[item["repository_path"]] = actual_hash
    check(actual_sources == original["source_hashes"] == recovery["source_hashes"]
          and digest(recovery["source_hashes"]) == anchor["source"]
          and original["registry"] == inputs["manifest"]["registry"] == registry_document()
          and original["sql_sha256"] == inputs["manifest"]["sql_sha256"] ==
          sha(inputs["artifacts"][SQL_PATH]) == anchor["sql"]
          and canonical({k: v for k, v in original.items() if k != "source_hashes"}) ==
          canonical({k: v for k, v in inputs["manifest"].items() if k != "source_hashes"}),
          "artifact-mismatch")
    corrected = {p: sha(b) for p, b in inputs["artifacts"].items()}
    delta = sorted(p for p in corrected if corrected[p] != recovery["source_hashes"][p])
    check(set(corrected) == set(recovery["source_hashes"]) == set(SOURCE_PATHS)
          and corrected == inputs["manifest"]["source_hashes"]
          and delta == declaration["changed_source_paths"]
          and set(delta) <= set(RECOVERY_SOURCE_PATHS)
          and RECOVERY_SOURCE_PATHS[0] in delta
          and declaration["corrected_manifest_sha256"] == permit["manifest_sha256"] !=
          anchor["manifest"]
          and declaration["corrected_source_set_sha256"] == permit["source_set_sha256"] ==
          digest(corrected) != anchor["source"], "artifact-mismatch")
    new_rows = exact(evidence["new_rows"],
                     "acknowledged_ddl pre_install_passes installed_capture", "publication-latched")
    check(type(new_rows["acknowledged_ddl"]) is int and new_rows["acknowledged_ddl"] == 7
          and new_rows["installed_capture"] is None, "publication-latched")
    dispatches = evidence["dispatches"]
    check(type(dispatches) is list and len(dispatches) <= 640, "bounds-exceeded")
    writes = []
    for dispatch in dispatches:
        exact(dispatch, "operation sql_sha256 started_at_utc completed_at_utc code",
              "custody-invalid")
        operation = dispatch["operation"]
        if operation.startswith(("ddl:", "insert:")) or operation == "commit":
            writes.append(dispatch)
    check([d["operation"] for d in writes] ==
          [f"ddl:{n}" for n in range(1, 7)] + ["insert:DemoPublicationExtension"],
          "custody-invalid")
    for dispatch, submission in zip(writes, original["submissions"], strict=True):
        check(dispatch["code"] is None and dispatch["sql_sha256"] == submission["sha256"]
              and reserved <= utc(dispatch["started_at_utc"])
              <= utc(dispatch["completed_at_utc"]) < end, "custody-invalid")
    installed = evidence["passes"]
    prepasses = new_rows["pre_install_passes"]
    check(type(installed) is list and len(installed) == 2 and installed[0] == installed[1]
          and type(prepasses) is list and len(prepasses) == 2 and prepasses[0] == prepasses[1],
          "publication-latched")
    extension_rows = installed[0]["rows:DemoPublicationExtension"]
    check(type(extension_rows) is list and len(extension_rows) == 1
          and digest(extension_rows) == declaration["original_extension_rows_sha256"] ==
          anchor["extension"], "artifact-mismatch")
    validation_inputs = {**inputs, "mode": "inspect-install",
                         "install_extension": dict(extension_rows[0]),
                         "install_run_id": anchor["run_id"]}
    # Do not let caller state replace the retained metadata baseline.
    validation_inputs.pop("installed_capture", None)
    for capture in prepasses:
        candidate_from_capture(capture, validation_inputs, installed=False)
    captures = []
    for capture in installed:
        candidate, document = candidate_from_capture(capture, validation_inputs)
        validate_new_rows(capture, validation_inputs, candidate, document)
        table_ids = {row["object_id"] for row in capture["Q5"]
                     if row["name"] in NEW_COLUMNS and row["type"].rstrip() == "U"}
        count = sum(row["parent_object_id"] in table_ids for row in capture["Q8"])
        check(1 <= count <= 512 and count == sum(
            len(spec["checks"]) for spec in inputs["manifest"]["new_inventory"].values()),
            "schema-mismatch")
        captures.append({"capture_sha256": digest(capture), "predicate_count": count,
                         "validated_predicate_count": count})
    return {
        "format": "i2-demo-publication-recovery-validation-v1",
        "binding_sha256": digest({
            "format": "i2-demo-publication-recovery-binding-v1",
            "declaration": {k: v for k, v in declaration.items() if k != "offline_validation"}}),
        "failed_install_evidence_sha256": anchor["evidence"],
        "original_manifest_sha256": anchor["manifest"],
        "corrected_manifest_sha256": permit["manifest_sha256"],
        "original_source_set_sha256": anchor["source"],
        "corrected_source_set_sha256": permit["source_set_sha256"],
        "query_set_sha256": anchor["query"], "captures": captures,
        "original_extension_rows_sha256": digest(extension_rows),
        "checks": ["historical-bindings", "sql-registry-unchanged", "source-delta-exact",
                   "pre-install-originals", "complete-installed-metadata", "all-predicates",
                   "original-payloads", "immutable-extension", "new-counts"],
        "outcome": "retained-captures-valid", "code": None,
    }


def make_event(inputs, candidate, *, sequence, event_id, occurred_at, previous, details):
    permit, policy = inputs["permit"], inputs["policy"]
    uuid(event_id)
    utc(occurred_at)
    event = {
        "format": "i2-demo-publication-event-v1", "workflow_id": policy["workflow_id"],
        "event_id": event_id, "sequence": sequence,
        "kind": ("validated", "review-accepted", "published")[sequence - 1],
        "run_id": permit["run_id"], "occurred_at_utc": occurred_at,
        "previous_event_sha256": previous, "candidate_sha256": digest(candidate),
        "actor_oid": policy["operator_oid"], "owner_person_ref": policy["owner_person_ref"],
        "policy_sha256": permit["policy_sha256"],
        "target_evidence_sha256": policy["target_evidence_sha256"],
        "details": details, "caveats": list(CAVEATS),
    }
    raw = canonical(event)
    check(len(raw) <= 32768, "bounds-exceeded")
    return {
        "event_sequence": sequence, "event_id": event_id, "singleton": 1,
        "run_id": permit["run_id"], "event_kind": event["kind"],
        "candidate_sha256": event["candidate_sha256"], "previous_event_sha256": previous,
        "event_bytes": raw.hex(), "event_sha256": sha(raw),
    }


def validation_row(inputs, candidate, passes, timestamp):
    return make_event(
        inputs, candidate, sequence=1, event_id=inputs["permit"]["run_id"],
        occurred_at=timestamp, previous=None, details={
            "candidate": candidate,
            "acquisition_sha256": digest({
                "format": "i2-demo-publication-acquisition-v1", "passes": passes}),
            "original_raw_length": len(bytes.fromhex(passes[0]["rows:DemoCatalog"][0]["raw_bytes"])),
            "record_snapshot_sha256": candidate["record_snapshot_sha256"],
        })


def check_reviews(inputs, candidate, validation):
    owner, review, permit, policy = (inputs[k] for k in ("owner", "review", "permit", "policy"))
    check(owner is not None and review is not None, "owner-approval-missing")
    validation_hash = validation["event_sha256"]
    evidence_ref = inputs["review"]["validation_evidence"]
    evidence = inputs["validation_evidence"]
    check(evidence["outcome"] == "validated-current" and evidence["code"] is None
          and evidence["candidate"] == candidate
          and evidence["new_rows"]["events"] == [validation], "review-stale")
    for item in (owner, review):
        check(item["candidate_sha256"] == digest(candidate)
              and item["validation_event_sha256"] == validation_hash
              and item["validation_evidence"] == evidence_ref
              and item["policy_sha256"] == permit["policy_sha256"], "review-stale")
    check(review["reviewer_ref"] not in review["author_refs"]
          and review["independent_of_authors"] is True and review["findings"] == []
          and review["decision"] == "approve-current-contents"
          and review["source_set_sha256"] == permit["source_set_sha256"]
          and review["query_set_sha256"] == permit["query_set_sha256"], "review-invalid")
    check(owner["technical_review"] == permit["technical_review"]
          and owner["workflow_id"] == policy["workflow_id"]
          and owner["operator_oid"] == policy["operator_oid"]
          and owner["owner_person_ref"] == policy["owner_person_ref"]
          and owner["target_evidence_sha256"] == policy["target_evidence_sha256"]
          and owner["approval_basis"] == policy["approval_basis"], "review-invalid")
    check(utc(decode(blob(validation, "event_bytes", 32768))["occurred_at_utc"])
          <= utc(review["reviewed_at_utc"]) <= utc(owner["reviewed_at_utc"])
          <= utc(now()), "review-invalid")
    check(len({owner["release_id"], owner["review_event_id"], owner["publication_event_id"],
               validation["event_id"]}) == 4, "review-invalid")
    check_window(permit, owner)


def construct_release(inputs, candidate, original, validation, published_at):
    check_reviews(inputs, candidate, validation)
    owner, permit = inputs["owner"], inputs["permit"]
    utc(published_at)
    check(utc(owner["reviewed_at_utc"]) <= utc(published_at) <= utc(now()), "review-invalid")
    check(utc(owner["not_before_utc"]) <= utc(published_at) < utc(owner["expires_utc"]),
          "review-invalid")
    if "publish_permit" in inputs:
        original_permit = inputs["publish_permit"]
        check(utc(original_permit["not_before_utc"]) <= utc(published_at)
              < utc(original_permit["expires_utc"]), "review-invalid")
    released = deepcopy(original)
    released["governance"].update(
        status="published", reviewed_by=owner["owner_person_ref"],
        reviewed_at=owner["reviewed_at_utc"], published_at=published_at)
    validate_draft(released, inputs["artifacts"][SCHEMA_PATH])
    reversed_document = deepcopy(released)
    for key in ("status", "reviewed_by", "reviewed_at", "published_at"):
        reversed_document["governance"][key] = original["governance"][key]
    check(canonical(reversed_document) == canonical(original))
    catalog_bytes = canonical(released)
    manifest = {
        "format": "i2-demo-publication-release-v1", "workflow_id": candidate["workflow_id"],
        "release_id": owner["release_id"], "state": "published-synthetic-current-contents",
        "candidate": candidate, "candidate_sha256": digest(candidate),
        "catalog_bytes_sha256": sha(catalog_bytes), "catalog_encoding": "canonical-ascii-json-v1",
        "owner_person_ref": owner["owner_person_ref"],
        "owner_approval_sha256": permit["owner_approval"]["sha256"],
        "technical_review_sha256": permit["technical_review"]["sha256"],
        "reviewed_at_utc": owner["reviewed_at_utc"], "published_at_utc": published_at,
        "validation_event_id": validation["event_id"],
        "review_event_id": owner["review_event_id"],
        "publication_event_id": owner["publication_event_id"], "caveats": list(CAVEATS),
    }
    manifest_bytes = canonical(manifest)
    details = {
        "validation_event_sha256": validation["event_sha256"],
        "validation_evidence_sha256": owner["validation_evidence"]["sha256"],
        "owner_approval_sha256": permit["owner_approval"]["sha256"],
        "technical_review_sha256": permit["technical_review"]["sha256"],
        "release_id": owner["release_id"], "release_manifest_sha256": sha(manifest_bytes),
        "catalog_bytes_sha256": sha(catalog_bytes),
    }
    event2 = make_event(inputs, candidate, sequence=2, event_id=owner["review_event_id"],
                        occurred_at=published_at, previous=validation["event_sha256"],
                        details=details)
    event3 = make_event(inputs, candidate, sequence=3, event_id=owner["publication_event_id"],
                        occurred_at=published_at, previous=event2["event_sha256"], details=details)
    release = {
        "catalog_id": CATALOG_ID, "catalog_version": VERSION, "release_id": owner["release_id"],
        "singleton": 1, "candidate_sha256": digest(candidate),
        "original_raw_sha256": candidate["original_raw_sha256"],
        "original_canonical_sha256": candidate["original_canonical_sha256"],
        "record_snapshot_bytes": canonical(candidate["record_snapshot"]).hex(),
        "record_snapshot_sha256": candidate["record_snapshot_sha256"],
        "catalog_bytes": catalog_bytes.hex(), "catalog_bytes_sha256": sha(catalog_bytes),
        "manifest_bytes": manifest_bytes.hex(), "manifest_sha256": sha(manifest_bytes),
        "validation_event_id": validation["event_id"], "review_event_id": owner["review_event_id"],
        "publication_event_id": owner["publication_event_id"],
    }
    check(len(catalog_bytes) <= 65536 and len(manifest_bytes) <= 32768, "bounds-exceeded")
    return [event2, event3], release


def validate_new_rows(capture, inputs, candidate, original, *, stage=None):
    """Validate actual complete stored rows, including exact envelope/chain bytes."""
    mode = stage or inputs["mode"]
    extension_rows = capture["rows:DemoPublicationExtension"]
    events, releases = capture["rows:DemoPublicationEvent"], capture["rows:DemoPublishedCatalog"]
    for table, rows in zip(NEW_COLUMNS, (extension_rows, events, releases), strict=True):
        check(capture["count:" + table] == [{"row_count": len(rows)}])
        for row in rows:
            exact(row, " ".join(NEW_COLUMNS[table]))
    check(len(extension_rows) == 1, "schema-mismatch")
    extension = extension_rows[0]
    installing = inputs["mode"] == "install"
    if not installing:
        check(extension == inputs["install_extension"]
              and extension["install_run_id"] == inputs["install_run_id"], "schema-mismatch")
    expected_extension = {
        "singleton": 1, "extension_id": EXTENSION, "workflow_id": inputs["policy"]["workflow_id"],
        "install_run_id": inputs["permit"]["run_id"] if installing else inputs["install_run_id"],
        "installed_at_utc": extension["installed_at_utc"] if installing else
        inputs["install_extension"]["installed_at_utc"],
        "migration_sha256": inputs["manifest"]["sql_sha256"],
        "manifest_sha256": inputs["recovery"]["declaration"]["original_manifest"]["sha256"]
        if inputs.get("recovery") else inputs["permit"]["manifest_sha256"],
        **{k: inputs["policy"][k] for k in ("target_evidence_sha256", "historical_ledger_sha256",
                                           "baseline_sha256")},
        "policy_sha256": inputs["permit"]["policy_sha256"],
    }
    uuid(extension["install_run_id"])
    utc(extension["installed_at_utc"])
    check(extension == expected_extension, "schema-mismatch")
    if mode in ("install", "inspect-install"):
        check(not events and not releases, "event-conflict")
        if inputs.get("recovery"):
            check(capture == inputs["recovery"]["evidence"]["passes"][0], "drift-detected")
        return None
    check(len(events) == (3 if mode in ("inspect-release", "post-publish") else 1)
          and len(releases) == (1 if mode in ("inspect-release", "post-publish") else 0),
          "release-conflict" if releases else "event-conflict")
    validation = events[0]
    raw = blob(validation, "event_bytes", 32768)
    event = decode(raw, 32768)
    exact(event, "format workflow_id event_id sequence kind run_id occurred_at_utc "
          "previous_event_sha256 candidate_sha256 actor_oid owner_person_ref policy_sha256 "
          "target_evidence_sha256 details caveats")
    exact(event["details"], "candidate acquisition_sha256 original_raw_length record_snapshot_sha256")
    check(event["details"]["candidate"] == candidate
          and event["details"]["record_snapshot_sha256"] == candidate["record_snapshot_sha256"]
          and type(event["details"]["original_raw_length"]) is int
          and event["details"]["original_raw_length"] ==
          len(bytes.fromhex(capture["rows:DemoCatalog"][0]["raw_bytes"])), "review-stale")
    hash_value(event["details"]["acquisition_sha256"])
    # Event 1's run ID is fixed by validation, not by the later publishing permit.
    validation_inputs = {**inputs, "permit": {**inputs["permit"], "run_id": event["run_id"]}}
    check(event["event_id"] == event["run_id"]
          and validation == make_event(
              validation_inputs, candidate, sequence=1, event_id=event["run_id"],
              occurred_at=event["occurred_at_utc"], previous=None, details=event["details"]))
    if mode == "publish":
        check(validation["event_sha256"] == inputs["permit"]["expected_event_tip_sha256"],
              "event-conflict")
        check_reviews(inputs, candidate, validation)
    if len(events) == 3:
        if "publish_run_id" in inputs:
            check(events[1]["run_id"] == events[2]["run_id"] == inputs["publish_run_id"],
                  "event-conflict")
        stored_release = releases[0]
        manifest = decode(blob(stored_release, "manifest_bytes", 32768), 32768)
        blob(stored_release, "catalog_bytes", 65536)
        blob(stored_release, "record_snapshot_bytes", 8192)
        # Compare with reconstruction only to validate. Return bytes from SQL.
        publication_inputs = {
            **inputs, "permit": {**inputs["permit"], "run_id": events[1]["run_id"]}}
        expected_events, expected_release = construct_release(
            publication_inputs, candidate, original, validation, manifest["published_at_utc"])
        check(events[1:] == expected_events and stored_release == expected_release,
              "payload-invalid")
        if mode == "inspect-release" and inputs["permit"]["expected_event_tip_sha256"] is not None:
            check(events[-1]["event_sha256"] == inputs["permit"]["expected_event_tip_sha256"],
                  "event-conflict")
        return bytes.fromhex(stored_release["catalog_bytes"])
    return None


def run(*, enabled=False, mode=None, config_path=None, permit_path=None,
        cli_runner=None, session_factory=None) -> PublicationOutcome:
    """Only public execution entry. Native/identity work always uses a worker."""
    if enabled is False:
        return PublicationOutcome("disabled", code="disabled")
    if enabled is not True:
        return PublicationOutcome("rejected", code="request-invalid")
    phase = mode if type(mode) is str and mode in MODES else None
    if phase is None:
        return PublicationOutcome("rejected", code="request-invalid")
    from demo_publication_custody import (
        PublicationCustody,
        _check_install_recovery,
        execute,
        load_inputs,
        normalized_path,
    )

    try:
        normalized_path(config_path)
        normalized_path(permit_path)
        check((cli_runner is None or callable(cli_runner))
              and (session_factory is None or callable(session_factory)), "request-invalid")
        deadline = time.monotonic() + 180
        inputs = load_inputs(config_path, permit_path, phase)
        if phase == "validate-artifacts":
            custody = PublicationCustody(inputs)
            try:
                custody.open()
                if inputs.get("recovery"):
                    _check_install_recovery(inputs)
                custody.recheck()
            finally:
                custody.close()
            check_window(inputs["permit"], inputs["owner"])
            check(time.monotonic() < deadline, "timeout")
            return PublicationOutcome("artifacts-valid", phase=phase)
        return execute(inputs, deadline, cli_runner, session_factory)
    except BaseException as exc:  # noqa: BLE001 -- Redact inputs and cancellation.
        return PublicationOutcome("rejected", phase=phase, code=failure_code(exc))
