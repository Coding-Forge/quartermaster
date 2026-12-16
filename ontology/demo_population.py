"""Finite draft/demo artifacts and projected state. No identity or SQL clients.

This extension is intentionally unrelated to the governed I2 repositories.
Runtime identifiers and original engine-generated constraint names are retained
in observations, not used as portable structural identities.
"""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from uuid import UUID

from operational_records import canonical_bytes

ROOT = Path(__file__).absolute().parent.parent
EXTENSION = "i2-draft-demo-1"
FORMAT = "i2-draft-demo-manifest-v1"
STAGES = ("migration", "definitions", "instances")
ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
TABLES = ("DemoExtension", "DemoImportReceipt", "DemoCatalog", "DemoRecord")
CATALOG = "ontology/contracts/fixtures/supply-chain.catalog.json"
SCHEMA = "ontology/contracts/catalog.schema.json"
VALIDATOR = "ontology/contracts/validate.py"
CANONICALIZER = "ontology/operational_records.py"
BASE_SQL = "ontology/migrations/i2_schema_initialization.sql"
ORIGINAL_SQL = "ontology/migrations/0002_i2_demo_population.sql"
ORIGINAL_MANIFEST = "ontology/migrations/0002_i2_demo_population.manifest.json"
SQL = "ontology/migrations/0003_i2_demo_population_corrected.sql"
RECOVERY_STAGE = "migration-recovery"
RECOVERY_MANIFEST = "ontology/migrations/0003_i2_demo_migration_recovery.manifest.json"
MANIFESTS = {
    stage: "ontology/migrations/0002_i2_demo_" + suffix + ".manifest.json"
    for stage, suffix in (("migration", "population"), ("definitions", "definitions"),
                          ("instances", "instances"))
}
MANIFESTS["migration"] = "ontology/migrations/0003_i2_demo_population_corrected.manifest.json"
SOURCES = (CATALOG, SCHEMA, VALIDATOR, CANONICALIZER,
           "ontology/operational_example.py", BASE_SQL,
           "ontology/migrations/i2_schema_initialization.manifest.json", SQL,
           ORIGINAL_SQL, ORIGINAL_MANIFEST, RECOVERY_MANIFEST,
           "ontology/adapters/demo_population_odbc.py",
           "ontology/adapters/demo_population_dml_odbc.py")
CODES = frozenset((
    "disabled", "request-invalid", "config-invalid", "artifact-mismatch",
    "payload-invalid", "bounds-exceeded", "approval-denied", "identity-denied",
    "target-mismatch", "schema-mismatch", "existing-target", "permission-denied",
    "transaction-unsupported", "timeout", "cancelled", "sql-failed",
    "rollback-unconfirmed", "commit-unknown", "readback-mismatch", "evidence-failed",
    "cleanup-failed", "custody-invalid", "attempt-consumed", "target-latched",
    "partial-ddl",
))


class DemoError(Exception):
    def __init__(self, code):
        self.code = code if code in CODES else "request-invalid"
        super().__init__(self.code)


def require(condition, code="payload-invalid"):
    if not condition:
        raise DemoError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    """Same retained scalar/ordering semantics, with demo evidence byte bounds.

    Chunk only JSON string *content*, not Unicode characters or arrays. This
    allows a 128KiB manifest's lossless hex observation without broadening the
    immutable I1 helper's own 16KiB scalar limit.
    """
    output = bytearray()

    def append(raw):
        require(len(output) + len(raw) <= 2 * 1024 * 1024, "bounds-exceeded")
        output.extend(raw)

    def emit(item, depth=0):
        require(depth <= 16, "bounds-exceeded")
        if type(item) is str:
            require(len(item) <= 262144, "bounds-exceeded")
            append(b'"')
            for offset in range(0, len(item), 4096):
                append(canonical_bytes(item[offset:offset + 4096])[1:-1])
            append(b'"')
        elif type(item) is list or type(item) is tuple:
            require(len(item) <= 2048, "bounds-exceeded")
            append(b"[")
            for index, child in enumerate(item):
                if index:
                    append(b",")
                emit(child, depth + 1)
            append(b"]")
        elif type(item) is dict:
            require(len(item) <= 512 and all(type(k) is str for k in item),
                    "bounds-exceeded")
            append(b"{")
            for index, key in enumerate(sorted(item)):
                if index:
                    append(b",")
                emit(key, depth + 1)
                append(b":")
                emit(item[key], depth + 1)
            append(b"}")
        else:
            require(item is None or type(item) in (bool, int), "payload-invalid")
            append(canonical_bytes(item))

    emit(value)
    return bytes(output)


def digest(value):
    return sha(canonical(value))


def exact(value, fields, code="payload-invalid"):
    require(type(value) is dict and set(value) == set(fields.split()), code)
    return value


def uuid(value):
    try:
        require(type(value) is str and str(UUID(value)) == value, "approval-denied")
    except (ValueError, AttributeError, TypeError):
        raise DemoError("approval-denied") from None
    return value


def hash_value(value, code="approval-denied"):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, code)
    return value


def utc(value):
    require(type(value) is str and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z", value) is not None,
        "approval-denied")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise DemoError("approval-denied") from None


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def decode(raw, limit=131072):
    require(type(raw) is bytes and 0 < len(raw) <= limit, "bounds-exceeded")

    def pairs(items):
        value = {}
        for key, child in items:
            require(key not in value)
            value[key] = child
        return value

    def reject(_):
        raise DemoError("payload-invalid")

    def bounded(value, depth=0):
        require(depth <= 16, "bounds-exceeded")
        if type(value) is dict:
            for key, child in value.items():
                require(type(key) is str)
                bounded(child, depth + 1)
        elif type(value) is list:
            for child in value:
                bounded(child, depth + 1)
        elif type(value) is int:
            require(abs(value) <= 9007199254740991)
        else:
            require(value is None or type(value) in (str, bool))
            if type(value) is str:
                value.encode("utf-8", "strict")

    try:
        result = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                            parse_float=reject, parse_constant=reject)
        bounded(result)
        return result
    except DemoError:
        raise
    except Exception:
        raise DemoError("payload-invalid") from None


def read_artifact(path, cache):
    require(path in SOURCES + tuple(MANIFESTS.values()), "artifact-mismatch")
    if path in cache:
        return cache[path]
    descriptors = []
    try:
        descriptors.append(os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
        parts = path.split("/")
        for part in parts[:-1]:
            descriptors.append(os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                       dir_fd=descriptors[-1]))
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=descriptors[-1])
        descriptors.append(fd)
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 < before.st_size <= 131072, "artifact-mismatch")
        raw = bytearray()
        while len(raw) <= 131072:
            chunk = os.read(fd, 131073 - len(raw))
            if not chunk:
                break
            raw.extend(chunk)
        after = os.fstat(fd)
        require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                and len(raw) == before.st_size, "artifact-mismatch")
        cache[path] = bytes(raw)
        return cache[path]
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def documents():
    payloads = [
        {"supplier-id": "DEMO-SUP-001"},
        {"part-number": "DEMO-PART-001", "sole-source": True},
        {"program-id": "DEMO-PROG-001"}, {},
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
        [("supplier-id", "DEMO-SUP-001")], [("part-number", "DEMO-PART-001")],
        [("program-id", "DEMO-PROG-001")],
        [("source.supplier-id", "DEMO-SUP-001"), ("target.part-number", "DEMO-PART-001")],
        [("source.program-id", "DEMO-PROG-001"), ("target.part-number", "DEMO-PART-001")],
        [("object-schema", "dbo"), ("object-name", "qm_gold_exposure_evidence"),
         ("bom-id", "DEMO-BOM-001")],
    ]
    result = []
    for i, role in enumerate(ROLES):
        result.append({
            "mode": "i2-draft-demo", "is_synthetic": True, "record_id": role,
            "kind": "entity" if i < 3 else "relationship" if i < 5 else "evidence",
            "definition_id": role if i < 5 else None,
            "evidence_kind": role if i == 5 else None,
            "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
            "key": [[field, "string", value] for field, value in keys[i]],
            "payload": payloads[i],
            "endpoints": ([{"direction": "source",
                            "record_id": "supplier" if i == 3 else "program"},
                           {"direction": "target", "record_id": "part"}]
                          if i in (3, 4) else []),
            "input_links": ([{"role": r, "record_id": r} for r in ROLES[:5]]
                            if i == 5 else []),
        })
    return result


def statement_slices(raw):
    require(len(raw) <= 131072, "bounds-exceeded")
    text = raw.decode("utf-8", "strict")
    # The reviewed artifact deliberately contains no comments/string semicolons.
    require("--" not in text and "/*" not in text and text.endswith(";\n"),
            "artifact-mismatch")
    chunks = [part + b";\n" for part in raw[:-2].split(b";\n")]
    require(len(chunks) == 5 and b"".join(chunks) == raw, "artifact-mismatch")
    offset = 0
    result = []
    for i, chunk in enumerate(chunks):
        result.append({"ordinal": i + 1, "byte_offset": offset,
                       "byte_length": len(chunk), "sha256": sha(chunk),
                       "operation": "create-table" if i < 4 else "insert-extension",
                       "table": TABLES[i] if i < 4 else TABLES[0]})
        offset += len(chunk)
    return result


def expected_rows(bundle, permit, timestamp):
    """Only finite INSERT values; predecessor rows are never constructed here."""
    stage = bundle["manifest"]["stage"]
    migration = bundle["manifests"]["migration"]
    if stage in ("migration", RECOVERY_STAGE):
        return {"DemoExtension": [{
            "extension_id": EXTENSION, "migration_sha256": migration["sql_sha256"],
            "manifest_sha256": sha(bundle["raw"]["migration"]),
            "base_schema_sha256": migration["base_schema_sha256"],
            "run_id": permit["run_id"], "installed_at_utc": timestamp,
            "operator_reference": permit["operator_reference"],
        }]}
    manifest = bundle["manifest"]
    receipt = {
        "import_id": permit["import_id"], "extension_id": EXTENSION,
        "checkpoint": stage, "run_id": permit["run_id"],
        "manifest_bytes": bundle["raw"][stage].hex(),
        "manifest_sha256": sha(bundle["raw"][stage]),
        "payload_sha256": manifest["payload_sha256"],
        "catalog_sha256": manifest["catalog_sha256"],
        "row_count": 1 if stage == "definitions" else 6,
        "recorded_at_utc": timestamp, "operator_reference": permit["operator_reference"],
    }
    catalog = {"catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0"}
    if stage == "definitions":
        raw = bundle["artifacts"][CATALOG]
        encoded = canonical(decode(raw, 65536))
        return {"DemoImportReceipt": [receipt], "DemoCatalog": [{
            **catalog, "import_id": permit["import_id"], "status": "draft",
            "raw_bytes": raw.hex(), "raw_sha256": sha(raw),
            "canonical_bytes": encoded.hex(), "canonical_sha256": sha(encoded),
            "schema_sha256": sha(bundle["artifacts"][SCHEMA]),
            "validator_sha256": sha(bundle["artifacts"][VALIDATOR]),
        }]}
    return {"DemoImportReceipt": [receipt], "DemoRecord": [{
        **catalog, "record_id": doc["record_id"], "import_id": permit["import_id"],
        "record_kind": doc["kind"], "definition_id": doc["definition_id"],
        "evidence_kind": doc["evidence_kind"], "source_id": doc["source_id"],
        "as_of_date": doc["as_of_date"], "key_bytes": canonical(doc["key"]).hex(),
        "key_sha256": digest(doc["key"]), "record_bytes": canonical(doc).hex(),
        "record_sha256": digest(doc),
    } for doc in documents()]}


def projection(schema, tables):
    rows = deepcopy(tables)
    roles = {}
    for row in rows.get("DemoImportReceipt", []):
        require(row["import_id"] not in roles and row["checkpoint"] not in roles.values(),
                "readback-mismatch")
        roles[row["import_id"]] = row["checkpoint"]
    primary = {"DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
               "DemoCatalog": ("catalog_id", "catalog_version"),
               "DemoRecord": ("catalog_id", "catalog_version", "record_id")}
    projected = []
    for table in sorted(rows, key=lambda n: ("ontology_i2." + n).encode("utf-8")):
        for row in rows[table]:
            for key in ("run_id", "installed_at_utc", "recorded_at_utc"):
                if table in ("DemoExtension", "DemoImportReceipt"):
                    row.pop(key, None)
            if "import_id" in row:
                require(row["import_id"] in roles, "readback-mismatch")
                row["import_id"] = roles[row["import_id"]]
        if table in primary:
            rows[table].sort(key=lambda row: canonical([row[k] for k in primary[table]]))
        else:
            require(rows[table] == [], "existing-target")
        projected.append({"name": "ontology_i2." + table,
                          "count": len(rows[table]), "rows": rows[table]})
    return {"format": "i2-draft-demo-state-v1", "schema": schema, "tables": projected}


def validate_draft(catalog, schema_bytes):
    """Snapshot-injected catalog schema and existing reference/key invariants.

    The script validator initializes a schema by reading a file at import time.
    Do not import it here and silently reread a raced path; the finite manifest
    pins that unchanged script as provenance, and all validation uses admitted
    snapshot bytes. No external schema/reference fetching is performed.
    """
    from jsonschema import Draft202012Validator, FormatChecker

    Draft202012Validator(decode(schema_bytes), format_checker=FormatChecker()).validate(catalog)

    def indexed(records):
        require(len({record["id"] for record in records}) == len(records))
        return {record["id"]: record for record in records}

    sources = indexed(catalog["sources"])
    entities = indexed(catalog["entity_types"])
    indexed(catalog["relationship_types"])
    for record in catalog["entity_types"] + catalog["relationship_types"]:
        properties = indexed(record["properties"])
        require(record["binding"]["source_id"] in sources
                and set(record["binding"]["property_columns"]) == set(properties))
        if record["id"] in entities:
            require(all(key in properties and properties[key]["nullable"] is False
                        for key in record["key"]))
        else:
            for direction in ("source", "target"):
                endpoint = record[direction]
                entity = entities.get(endpoint["entity_type_id"])
                require(entity is not None
                        and set(endpoint["key_columns"]) == set(entity["key"])
                        and entity["binding"]["source_id"] == record["binding"]["source_id"])


def load_bundle(path):
    """Read each allowlisted artifact once; validate transitive finite manifests."""
    from demo_population_registry import MANIFEST_SHA256

    require(type(path) is str and os.path.isabs(path), "request-invalid")
    if path == str(ROOT / RECOVERY_MANIFEST):
        from demo_population_recovery import load_recovery_bundle
        return load_recovery_bundle()
    selected = next((stage for stage, name in MANIFESTS.items()
                     if str(ROOT / name) == path), None)
    require(selected is not None, "artifact-mismatch")
    cache, raw, manifests = {}, {}, {}
    for stage in STAGES[:STAGES.index(selected) + 1]:
        raw[stage] = read_artifact(MANIFESTS[stage], cache)
        require(sha(raw[stage]) == MANIFEST_SHA256[stage], "artifact-mismatch")
        manifest = decode(raw[stage])
        require(manifest["format"] == FORMAT and manifest["stage"] == stage
                and manifest["extension_id"] == EXTENSION, "artifact-mismatch")
        manifests[stage] = manifest
        for item in manifest["artifacts"]:
            exact(item, "path raw_sha256", "artifact-mismatch")
            require(sha(read_artifact(item["path"], cache)) == item["raw_sha256"],
                    "artifact-mismatch")
    # Envelope equality to the pinned independently reviewable bytes is strict;
    # source-derived checks additionally prevent mismatched internal promises.
    migration = manifests["migration"]
    require(migration["statements"] == statement_slices(cache[SQL])
            and migration["sql_sha256"] == sha(cache[SQL])
            and digest(migration["before_inventory"]) == migration["base_schema_sha256"]
            and digest(migration["after_inventory"]) == migration["after_schema_sha256"],
            "artifact-mismatch")
    if selected != "migration":
        catalog = decode(cache[CATALOG], 65536)
        validate_draft(catalog, cache[SCHEMA])
        require(catalog["catalog_id"] == "quartermaster-supply-chain"
                and catalog["catalog_version"] == "0.1.0"
                and catalog["governance"]["status"] == "draft"
                and all(catalog["governance"][key] is None for key in
                        ("reviewed_by", "reviewed_at", "published_at")))
        require(len(catalog["sources"]) == 1 and len(catalog["entity_types"]) == 3
                and len(catalog["relationship_types"]) == 2
                and sum(len(r["properties"]) for r in
                        catalog["entity_types"] + catalog["relationship_types"]) == 6)
        for stage in STAGES[1:STAGES.index(selected) + 1]:
            manifest = manifests[stage]
            require(manifest["catalog_sha256"] == digest(catalog)
                    and manifest["payload_sha256"] ==
                    (digest(catalog) if stage == "definitions" else digest(documents())))
        if selected == "instances":
            require(canonical(manifests[selected]["records"]) == canonical(documents()))
            require(all(len(canonical(doc)) <= 8192 and len(canonical(doc["key"])) <= 2048
                        for doc in documents()), "bounds-exceeded")
        require(len(cache[CATALOG]) + len(canonical(catalog)) +
                sum(len(canonical(doc)) for doc in documents()) <= 262144,
                "bounds-exceeded")
    return {"manifest": manifests[selected], "manifests": manifests,
            "raw": raw, "artifacts": cache}
