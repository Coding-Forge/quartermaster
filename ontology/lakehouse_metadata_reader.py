"""Default-off, injected Lakehouse SQL catalog reader.

The provider and its independent qualification verifier are trusted boundaries;
this module supplies neither a driver nor credentials. No I/O occurs on import.
The existing v2 consumer only represents its pinned logical source and schema.
Timeouts are requested from the provider, not enforced against blocking
drivers. Equal rereads detect some drift; they do not prove snapshot consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
import re
from typing import Any, Protocol
from uuid import UUID

from source_catalog import LAKEHOUSE_SOURCE, canonical_json_bytes, object_ref
from source_catalog_import_intent import _parse_capture
from source_catalog_importer import _native_type, _SENSITIVE


VERSION = "lakehouse-catalog-reader-1.0.0"
OBJECTS = (
    "qm_gold_exposure_evidence", "qm_gold_program_exposure",
    "qm_gold_obsolescence_evidence", "qm_gold_supplier_risk_evidence",
    "qm_gold_material_readiness_evidence", "qm_silver_program",
    "qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order",
    "qm_silver_inventory_balance", "qm_silver_schedule_buffer",
    "qm_silver_program_demand", "qm_silver_inventory_allocation",
    "qm_silver_po_allocation",
)
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z", re.ASCII)
_SOURCE_ID = re.compile(r"[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*\Z", re.ASCII)
_HOST = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"\.high-datawarehouse\.fabric\.microsoft\.us\Z", re.ASCII,
)
_HASH = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_CAPTURE_ID = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z",
    re.ASCII,
)
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z\Z")

# Only these names occur in SQL; the operator-supplied schema is a parameter.
_EXPECTED = " UNION ALL ".join(
    "SELECT N'" + name + "' AS name" for name in OBJECTS
)
_PREFIX = (
    "WITH expected(name) AS (" + _EXPECTED + "), scoped AS ("
    " SELECT o.object_id,o.name,o.type FROM expected e"
    " JOIN sys.schemas s ON s.name=?"
    " JOIN sys.objects o ON o.schema_id=s.schema_id AND o.name=e.name"
    " WHERE o.is_ms_shipped=0)"
)
_SQL = {
    "database": "SELECT CONVERT(varbinary(256), DB_NAME())",
    "visibility": "SELECT HAS_PERMS_BY_NAME(DB_NAME(), N'DATABASE', N'VIEW DEFINITION')",
    "inventory": _PREFIX + " SELECT name,type FROM scoped ORDER BY name",
    "columns": _PREFIX + """
 SELECT o.name,c.column_id,c.name,TYPE_NAME(c.system_type_id),c.is_nullable,
 c.max_length,c.precision,c.scale,c.collation_name,c.user_type_id,c.system_type_id,
 c.is_computed,c.is_identity,c.is_sparse,c.is_column_set,c.generated_always_type,c.is_hidden
 FROM scoped o JOIN sys.columns c ON c.object_id=o.object_id
 ORDER BY o.name,c.column_id
""",
    "indexes": _PREFIX + """
 SELECT o.name,i.index_id,i.name,i.is_primary_key,i.is_disabled,i.has_filter,
 i.is_hypothetical,i.type
 FROM scoped o JOIN sys.indexes i ON i.object_id=o.object_id AND i.is_unique=1
 ORDER BY o.name,i.index_id
""",
    "index_columns": _PREFIX + """
 SELECT o.name,i.index_id,ic.key_ordinal,c.name,ic.is_descending_key
 FROM scoped o JOIN sys.indexes i ON i.object_id=o.object_id AND i.is_unique=1
 JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
 JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
 WHERE ic.key_ordinal>0 ORDER BY o.name,i.index_id,ic.key_ordinal
""",
    "foreign": _PREFIX + """
 SELECT o.name,f.object_id,f.name,f.is_disabled,f.is_not_trusted,
 CASE WHEN target.object_id IS NULL THEN 0 ELSE 1 END,
 target.name,f.key_index_id
 FROM scoped o JOIN sys.foreign_keys f ON f.parent_object_id=o.object_id
 LEFT JOIN scoped target ON target.object_id=f.referenced_object_id
 ORDER BY o.name,f.object_id
""",
    "foreign_columns": _PREFIX + """
 SELECT o.name,f.object_id,fkc.constraint_column_id,sc.name,tc.name
 FROM scoped o JOIN sys.foreign_keys f ON f.parent_object_id=o.object_id
 JOIN scoped target ON target.object_id=f.referenced_object_id
 JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id=f.object_id
 JOIN sys.columns sc ON sc.object_id=fkc.parent_object_id AND sc.column_id=fkc.parent_column_id
 JOIN sys.columns tc ON tc.object_id=fkc.referenced_object_id AND tc.column_id=fkc.referenced_column_id
 ORDER BY o.name,f.object_id,fkc.constraint_column_id
""",
}
_LIMITS = {
    "database": 1, "visibility": 1, "inventory": 14, "columns": 14 * 512,
    "indexes": 14 * 128, "index_columns": 14 * 128 * 64,
    "foreign": 14 * 256, "foreign_columns": 14 * 256 * 64,
}
QUERY_SHA256 = hashlib.sha256(canonical_json_bytes(_SQL)).hexdigest()


class LakehouseReaderError(Exception):
    """Fixed redacted error only."""

    def __init__(self, code: str, *, primary_code: str | None = None):
        self.code = code
        self.primary_code = primary_code
        super().__init__(code)


_SAFE_PRIMARY_CODES = frozenset({
    "LAKEHOUSE_CAPTURE_FAILED", "LAKEHOUSE_QUALIFICATION_REQUIRED",
    "LAKEHOUSE_QUALIFICATION_CHANGED", "LAKEHOUSE_CATALOG_CHANGED",
    "LAKEHOUSE_CATALOG_INVALID_OR_OVERFLOW", "LAKEHOUSE_CATALOG_UNREPRESENTABLE",
    "LAKEHOUSE_CATALOG_INVALID", "LAKEHOUSE_DATABASE_MISMATCH",
    "LAKEHOUSE_VISIBILITY_UNQUALIFIED", "LAKEHOUSE_INVENTORY_INVALID",
    "LAKEHOUSE_OBJECT_KIND_UNSUPPORTED", "LAKEHOUSE_COLUMN_FACET_UNSUPPORTED",
    "LAKEHOUSE_COLUMN_INVENTORY_INVALID", "LAKEHOUSE_KEY_UNSUPPORTED",
    "LAKEHOUSE_KEY_INVALID", "LAKEHOUSE_FOREIGN_KEY_UNSUPPORTED",
    "LAKEHOUSE_FOREIGN_KEY_INVALID",
})


@dataclass(frozen=True, repr=False)
class Binding:
    cloud: str
    tenant_id: str
    subscription_id: str
    workspace_id: str
    lakehouse_id: str
    host: str
    database: str
    source_id: str
    schema: str
    allowlist: tuple[str, ...]


@dataclass(frozen=True)
class Qualification:
    """Independent verifier's result, not an operator-supplied evidence label."""

    binding_sha256: str
    query_sha256: str
    evidence_sha256: str
    snapshot_sha256: str
    government_identity_verified: bool
    exact_source_verified: bool
    read_only_verified: bool
    visibility_complete: bool
    constraints_complete: bool
    snapshot_consistent: bool
    bounded_timeout_verified: bool


class Session(Protocol):
    def fetch(self, sql: str, parameters: tuple, *, max_rows: int,
              timeout_seconds: int) -> tuple: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class Provider(Protocol):
    def open_readonly(self, binding: Binding, *, timeout_seconds: int) -> Session: ...


class Verifier(Protocol):
    def before_open(self, binding: Binding, query_sha256: str) -> Qualification: ...
    def verify_session(self, binding: Binding, session: Session, query_sha256: str,
                       *, phase: str) -> Qualification: ...


@dataclass(frozen=True, repr=False)
class Capture:
    document: bytes = field(repr=False)
    binding_sha256: str
    query_sha256: str
    evidence_sha256: str
    snapshot_sha256: str
    capture_sha256: str


def _fail(code: str) -> None:
    raise LakehouseReaderError(code)


def _binding_digest(binding: Binding) -> str:
    if type(binding) is not Binding:
        _fail("LAKEHOUSE_BINDING_REQUIRED")
    try:
        for value in (binding.tenant_id, binding.subscription_id, binding.workspace_id,
                      binding.lakehouse_id):
            if type(value) is not str or str(UUID(value)) != value:
                raise ValueError
        if (binding.cloud != "AzureUSGovernment"
                or type(binding.host) is not str or not _HOST.fullmatch(binding.host)
                or type(binding.database) is not str or not _IDENTIFIER.fullmatch(binding.database)
                or type(binding.source_id) is not str or len(binding.source_id) > 128
                or not _SOURCE_ID.fullmatch(binding.source_id)
                or type(binding.schema) is not str or not _IDENTIFIER.fullmatch(binding.schema)
                or type(binding.allowlist) is not tuple
                or len(binding.allowlist) != len(OBJECTS)
                or set(binding.allowlist) != set(OBJECTS)):
            raise ValueError
        # The existing v2 parser admits only this logical source/schema. This
        # is a representability check, not selection or source discovery.
        if binding.schema != "dbo":
            _fail("LAKEHOUSE_V2_REPRESENTATION_UNSUPPORTED")
        payload = {
            "cloud": binding.cloud, "tenant_id": binding.tenant_id,
            "subscription_id": binding.subscription_id, "workspace_id": binding.workspace_id,
            "lakehouse_id": binding.lakehouse_id, "host": binding.host,
            "database": binding.database, "source_id": binding.source_id,
            "schema": binding.schema, "allowlist": sorted(binding.allowlist),
        }
        return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
    except LakehouseReaderError:
        raise
    except Exception:
        _fail("LAKEHOUSE_BINDING_INVALID")


def _qualification(value: Any, binding_sha256: str) -> Qualification:
    if (type(value) is not Qualification or value.binding_sha256 != binding_sha256
            or value.query_sha256 != QUERY_SHA256
            or type(value.evidence_sha256) is not str
            or not _HASH.fullmatch(value.evidence_sha256)
            or type(value.snapshot_sha256) is not str
            or not _HASH.fullmatch(value.snapshot_sha256)
            or any(getattr(value, name) is not True for name in (
                "government_identity_verified", "exact_source_verified", "read_only_verified",
                "visibility_complete", "constraints_complete", "snapshot_consistent",
                "bounded_timeout_verified",
            ))):
        _fail("LAKEHOUSE_QUALIFICATION_REQUIRED")
    return value


def _fetch(session: Session, name: str, schema: str) -> tuple:
    limit = _LIMITS[name]
    parameters = () if name in {"database", "visibility"} else (schema,)
    rows = session.fetch(_SQL[name], parameters, max_rows=limit + 1, timeout_seconds=5)
    if (type(rows) is not tuple or len(rows) > limit
            or any(type(row) is not tuple or len(row) > 17 for row in rows)
            or any(type(v) in (str, bytes) and len(v) > 512 for row in rows for v in row)):
        _fail("LAKEHOUSE_CATALOG_INVALID_OR_OVERFLOW")
    return rows


def _identifier(value: Any) -> str:
    if type(value) is not str or not _IDENTIFIER.fullmatch(value) or _SENSITIVE.search(value):
        _fail("LAKEHOUSE_CATALOG_UNREPRESENTABLE")
    return value


def _flag(value: Any) -> bool:
    if type(value) not in (int, bool) or value not in (0, 1):
        _fail("LAKEHOUSE_CATALOG_INVALID")
    return bool(value)


def _positive(value: Any) -> int:
    if type(value) is not int or value < 1:
        _fail("LAKEHOUSE_CATALOG_INVALID")
    return value


def _known(value: Any) -> dict:
    return {"state": "known", "value": value}


def _ref(kind: str, binding_sha256: str, *parts: Any) -> str:
    digest = hashlib.sha256(canonical_json_bytes([binding_sha256, *parts])).hexdigest()
    return f"lakehouse-{kind}.{digest}"


def _project(data: dict[str, tuple], binding: Binding, digest: str,
             capture_id: str, captured_at: str) -> bytes:
    if data["database"] != ((binding.database.encode("utf-16-le"),),):
        _fail("LAKEHOUSE_DATABASE_MISMATCH")
    if data["visibility"] != ((1,),):
        _fail("LAKEHOUSE_VISIBILITY_UNQUALIFIED")
    inventory = {}
    for row in data["inventory"]:
        if len(row) != 2 or row[0] not in OBJECTS or row[0] in inventory:
            _fail("LAKEHOUSE_INVENTORY_INVALID")
        if type(row[1]) is not str or row[1].rstrip(" ") != "U":
            _fail("LAKEHOUSE_OBJECT_KIND_UNSUPPORTED")
        inventory[row[0]] = True
    if set(inventory) != set(OBJECTS):
        _fail("LAKEHOUSE_INVENTORY_INVALID")

    columns: dict[str, list[dict]] = {name: [] for name in OBJECTS}
    for row in data["columns"]:
        if len(row) != 17 or row[0] not in columns:
            _fail("LAKEHOUSE_CATALOG_INVALID")
        (table, ordinal, name, native, nullable, length, precision, scale, collation,
         user_type, system_type, computed, identity, sparse, column_set, generated, hidden) = row
        _identifier(name)
        if (_positive(ordinal) != len(columns[table]) + 1
                or type(user_type) is not int or type(system_type) is not int
                or user_type != system_type or any(_flag(v) for v in (
                    computed, identity, sparse, column_set, hidden))
                or type(generated) is not int or generated != 0
                or any(type(v) is not int for v in (length, precision, scale))
                or precision < 0 or scale < 0 or scale > precision
                or (collation is not None and type(collation) is not str)):
            _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        native_value = _native_type(native, length, precision, scale)
        base = native_value.split("(", 1)[0]
        if base in {"xml", "sql_variant", "timestamp", "rowversion", "sysname", "text", "ntext", "image"}:
            _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        if base in {"char", "varchar", "nchar", "nvarchar", "binary", "varbinary"}:
            if length == 0 or length < -1 or (base in {"nchar", "nvarchar"} and length != -1 and length % 2):
                _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        if base in {"decimal", "numeric"} and not (1 <= precision <= 38 and scale <= precision):
            _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        if base in {"datetime2", "datetimeoffset", "time"} and scale > 7:
            _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        char = base in {"char", "varchar", "nchar", "nvarchar"}
        if char != (collation is not None):
            _fail("LAKEHOUSE_COLUMN_FACET_UNSUPPORTED")
        columns[table].append({
            "ordinal": ordinal, "name": name, "native_type": _known(native_value),
            "nullable": _known(_flag(nullable)), "length": _known(None if length == -1 else length),
            "precision": _known(precision), "scale": _known(scale), "collation": _known(collation),
            "character_semantics": _known("utf-16-code-units" if base in {"nchar", "nvarchar"}
                                          else "bytes" if char else "not-applicable"),
        })
    if any(not value or len(value) > 512 for value in columns.values()):
        _fail("LAKEHOUSE_COLUMN_INVENTORY_INVALID")

    indexes: dict[tuple[str, int], dict] = {}
    for row in data["indexes"]:
        if len(row) != 8 or row[0] not in columns:
            _fail("LAKEHOUSE_CATALOG_INVALID")
        table, number, name, primary, disabled, filtered, hypothetical, kind = row
        key = (table, _positive(number))
        _identifier(name)
        if (key in indexes or _flag(disabled) or _flag(filtered) or _flag(hypothetical)
                or type(kind) is not int or kind not in (1, 2)):
            _fail("LAKEHOUSE_KEY_UNSUPPORTED")
        indexes[key] = {"primary": _flag(primary), "name": name, "columns": []}
    for row in data["index_columns"]:
        if len(row) != 5:
            _fail("LAKEHOUSE_CATALOG_INVALID")
        table, number, ordinal, name, descending = row
        entry = indexes.get((table, number))
        if (entry is None or _positive(ordinal) != len(entry["columns"]) + 1
                or _flag(descending)):
            _fail("LAKEHOUSE_KEY_UNSUPPORTED")
        entry["columns"].append(_identifier(name))
    for (table, _), entry in indexes.items():
        names = entry["columns"]
        if (not names or len(names) > 64 or len(set(names)) != len(names)
                or not set(names) <= {c["name"] for c in columns[table]}):
            _fail("LAKEHOUSE_KEY_INVALID")

    foreign: dict[tuple[str, int], dict] = {}
    for row in data["foreign"]:
        if len(row) != 8 or row[0] not in columns:
            _fail("LAKEHOUSE_CATALOG_INVALID")
        table, number, name, disabled, untrusted, in_scope, target, target_index = row
        key = (table, _positive(number))
        _identifier(name)
        if (key in foreign or _flag(disabled) or _flag(untrusted) or not _flag(in_scope)
                or target not in columns or (target, target_index) not in indexes):
            _fail("LAKEHOUSE_FOREIGN_KEY_UNSUPPORTED")
        foreign[key] = {"name": name, "target": target, "index": target_index, "pairs": []}
    for row in data["foreign_columns"]:
        if len(row) != 5:
            _fail("LAKEHOUSE_CATALOG_INVALID")
        table, number, ordinal, source, target = row
        entry = foreign.get((table, number))
        if entry is None or _positive(ordinal) != len(entry["pairs"]) + 1:
            _fail("LAKEHOUSE_FOREIGN_KEY_INVALID")
        entry["pairs"].append((_identifier(source), _identifier(target)))

    objects = []
    for table in OBJECTS:
        primary, unique, fks = [], [], []
        for (owner, number), entry in indexes.items():
            if owner != table:
                continue
            fact = {"constraint_ref": _known(_ref("key", digest, table, number, entry["name"])),
                    "columns": entry["columns"], "declaration_state": "declared",
                    "constraint_state": _known("enabled-and-unfiltered")}
            (primary if entry["primary"] else unique).append(fact)
        if len(primary) > 1 or len(unique) > 64:
            _fail("LAKEHOUSE_KEY_INVALID")
        for (owner, number), entry in foreign.items():
            if owner != table:
                continue
            pairs = entry["pairs"]
            target = entry["target"]
            index = indexes[(target, entry["index"])]
            src = [p[0] for p in pairs]
            dst = [p[1] for p in pairs]
            if (not pairs or len(pairs) > 64 or len(set(src)) != len(src)
                    or len(set(dst)) != len(dst)
                    or not set(src) <= {c["name"] for c in columns[table]}
                    or dst != index["columns"]):
                _fail("LAKEHOUSE_FOREIGN_KEY_INVALID")
            fks.append({
                "constraint_ref": _known(_ref("fk", digest, table, number, entry["name"])),
                "source_object_ref": object_ref(LAKEHOUSE_SOURCE, binding.schema, table),
                "source_columns": src,
                "target_object_ref": object_ref(LAKEHOUSE_SOURCE, binding.schema, target),
                "target_columns": dst,
                "target_constraint_ref": _known(_ref("key", digest, target, entry["index"], index["name"])),
                "declaration_state": "declared", "constraint_state": _known("enabled-and-trusted"),
            })
        if len(fks) > 256:
            _fail("LAKEHOUSE_FOREIGN_KEY_INVALID")
        objects.append({
            "source_ref": LAKEHOUSE_SOURCE, "object_ref": object_ref(LAKEHOUSE_SOURCE, binding.schema, table),
            "schema_name": binding.schema, "object_name": table, "object_kind": _known("TABLE"),
            "layer": "gold" if table.startswith("qm_gold_") else "silver", "admission": "admitted",
            "completeness": "complete", "columns": columns[table],
            "primary_keys": primary, "primary_key_capture_state": "complete",
            "unique_keys": unique, "unique_key_capture_state": "complete",
            "foreign_keys": fks, "foreign_key_capture_state": "complete",
            "exclusion_policy": ["credential-columns-filtered"], "gaps": [],
        })
    document = canonical_json_bytes({
        "capture_id": capture_id, "source_ref": LAKEHOUSE_SOURCE, "source_scope": LAKEHOUSE_SOURCE,
        "captured_at": captured_at, "capture_contract": "source-capture-2.0.0",
        "capture_method": "protected-system-catalog-read", "capture_tool_version": VERSION,
        "completeness": "complete", "objects": objects,
    })
    _parse_capture(document)
    return document


def capture(*, enabled: bool = False, binding: Binding | None = None,
            verifier: Verifier | None = None, provider: Provider | None = None,
            capture_id: str | None = None, captured_at: str | None = None) -> Capture:
    """Capture metadata only; qualification and provider are explicit trusted injections."""
    if enabled is not True:
        _fail("LAKEHOUSE_READER_DISABLED")
    digest = _binding_digest(binding)
    try:
        if (type(capture_id) is not str or not _CAPTURE_ID.fullmatch(capture_id)
                or str(UUID(capture_id)) != capture_id
                or type(captured_at) is not str or not _TIME.fullmatch(captured_at)):
            raise ValueError
        datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
    except Exception:
        _fail("LAKEHOUSE_PROVENANCE_INVALID")
    if verifier is None or provider is None:
        _fail("LAKEHOUSE_QUALIFICATION_REQUIRED")
    session = None
    result = None
    primary_code = None
    cleanup_failed = False
    try:
        before = _qualification(verifier.before_open(binding, QUERY_SHA256), digest)
        session = provider.open_readonly(binding, timeout_seconds=10)
        opened = _qualification(verifier.verify_session(
            binding, session, QUERY_SHA256, phase="before"), digest)
        if opened != before:
            _fail("LAKEHOUSE_QUALIFICATION_CHANGED")
        first = {name: _fetch(session, name, binding.schema) for name in _SQL}
        second = {name: _fetch(session, name, binding.schema) for name in _SQL}
        if first != second:
            _fail("LAKEHOUSE_CATALOG_CHANGED")
        after = _qualification(verifier.verify_session(
            binding, session, QUERY_SHA256, phase="after"), digest)
        if after != before:
            _fail("LAKEHOUSE_QUALIFICATION_CHANGED")
        document = _project(first, binding, digest, capture_id, captured_at)
        result = Capture(document, digest, QUERY_SHA256, before.evidence_sha256,
                         before.snapshot_sha256, hashlib.sha256(document).hexdigest())
    except LakehouseReaderError as exc:
        primary_code = (exc.code if type(exc.code) is str and exc.code in _SAFE_PRIMARY_CODES
                        else "LAKEHOUSE_CAPTURE_FAILED")
    except BaseException:
        primary_code = "LAKEHOUSE_CAPTURE_FAILED"
    finally:
        if session is not None:
            for operation in ("rollback", "close"):
                try:
                    getattr(session, operation)()
                except BaseException:
                    cleanup_failed = True
    if cleanup_failed:
        if primary_code is None:
            raise LakehouseReaderError("LAKEHOUSE_CLEANUP_FAILED") from None
        raise LakehouseReaderError(
            "LAKEHOUSE_CLEANUP_UNCERTAIN", primary_code=primary_code,
        ) from None
    if primary_code is not None:
        raise LakehouseReaderError(primary_code) from None
    return result
