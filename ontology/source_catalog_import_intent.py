"""Offline-only source metadata candidate and import-intent preparation.

The module accepts bounded caller-supplied captures and notebook evidence. It
has no source reader, target writer, persistence, HTTP route, adapter fallback,
or generated identity/time. The historical ``source-capture-1.0.0`` parser and
its bytes remain unchanged; this module additionally accepts the additive
``source-capture-2.0.0`` representation with unique-key and referenced-key
identity facts.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

try:
    from source_catalog import (
        CANDIDATES_BY_REF,
        CAPTURE_CONTRACT,
        SourceCatalogError,
        canonical_json_bytes,
        candidate_inventory,
        object_ref,
        parse_source_capture,
        parse_strict_json,
    )
except ModuleNotFoundError as exc:
    if exc.name != "source_catalog":
        raise
    from .source_catalog import (
        CANDIDATES_BY_REF,
        CAPTURE_CONTRACT,
        SourceCatalogError,
        canonical_json_bytes,
        candidate_inventory,
        object_ref,
        parse_source_capture,
        parse_strict_json,
    )


INTENT_CONTRACT = "source-catalog-import-intent-1.0.0"
CAPTURE_V2_CONTRACT = "source-capture-2.0.0"
MAPPING_EVIDENCE_CONTRACT = "source-catalog-lineage-evidence-1.0.0"

MAX_CAPTURE_BYTES = 1_048_576
MAX_MAPPING_BYTES = 262_144
MAX_TOTAL_INPUT_BYTES = 2_359_296
MAX_OUTPUT_BYTES = 1_048_576
MAX_CAPTURE_OBJECTS = 25
MAX_COLUMNS_PER_OBJECT = 512
MAX_KEYS_PER_OBJECT = 64
MAX_FOREIGN_KEYS_PER_OBJECT = 256
MAX_GAPS = 512

_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-"
    r"[0-9a-f]{12}$"
)
_UTC_INSTANT = re.compile(
    r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z$"
)
_ID = re.compile(r"^[a-z][a-z0-9]*([._-][a-z0-9]+)*$")
_SQL_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_NATIVE_TYPE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)(?:\(([0-9]{1,5}|[mM][aA][xX])"
    r"(?:, ?[0-9]{1,5})?\))?$"
)
_COLLATION = re.compile(
    r"^[A-Za-z][A-Za-z0-9_]*_(?:CI|CS|BIN|BIN2|AI|AS|KS|WS|SC|UTF8)"
    r"(?:_[A-Za-z0-9]+)*$"
)
_SENSITIVE = re.compile(
    r"password|passwd|pwd|credential|secret|token|connection|endpoint|"
    r"server|hostname|apikey|accesskey|privatekey|bearer",
    re.IGNORECASE,
)
_CREDENTIAL_COLUMNS = frozenset({"passwordhash", "passwordsalt"})
_METADATA_STATES = frozenset(
    {"known", "unknown", "not-captured", "excluded", "unavailable"}
)
_CONSTRAINT_STATES = frozenset(
    {"complete", "partial", "unknown", "not-captured", "unavailable"}
)
_DECLARATION_STATES = frozenset(
    {"declared", "unknown", "not-captured", "unavailable"}
)
_COMPLETENESS = frozenset({"complete", "partial", "unavailable"})
_ADMISSION = frozenset({"admitted", "unresolved", "excluded"})
_SQL_TYPE_NAMES = frozenset({
    "bigint", "int", "smallint", "tinyint", "bit", "decimal", "numeric",
    "money", "smallmoney", "float", "real", "date", "datetime", "datetime2",
    "smalldatetime", "datetimeoffset", "time", "char", "varchar", "nchar",
    "nvarchar", "text", "ntext", "binary", "varbinary", "image",
    "uniqueidentifier", "xml", "sql_variant", "timestamp", "rowversion", "sysname",
})
_CHARACTER_SEMANTICS = frozenset({
    "bytes", "characters", "code-points", "code-units", "utf-8-bytes",
    "utf-16-code-units", "UTF-16 code units", "unicode", "single-byte",
    "utf-16", "unicode characters", "not-applicable",
})
_INPUT_GAP_CODES = frozenset({
    "object-kind-unavailable",
    "column-facet-unavailable",
    "primary-key-capture-incomplete",
    "foreign-key-capture-incomplete",
    "notebook-lineage-unresolved",
    "capture-incomplete",
    "source-metadata-not-captured",
})

_EXPECTED_COUNTS: tuple[tuple[str, int], ...] = (
    ("DemoCatalog", 1),
    ("DemoExtension", 1),
    ("DemoImportReceipt", 2),
    ("DemoPublicationExtension", 1),
    ("DemoRecord", 6),
    ("DemoPublishedCatalog", 0),
    ("DemoPublicationEvent", 0),
    ("SourceCatalogArtifact", 1),
    ("SourceCatalogImportReceipt", 1),
)

SALES_CANDIDATES = tuple(
    candidate.object_ref
    for candidate in candidate_inventory()
    if candidate.layer == "saleslt-mirror"
)
GOLD_CANDIDATES = tuple(
    candidate.object_ref
    for candidate in candidate_inventory()
    if candidate.layer == "gold"
)
SILVER_CANDIDATES = tuple(
    candidate.object_ref
    for candidate in candidate_inventory()
    if candidate.layer == "silver"
)
ALL_CANDIDATE_REFS = tuple(sorted(CANDIDATES_BY_REF))
REQUIRED_CANDIDATE_REFS = frozenset(SALES_CANDIDATES + GOLD_CANDIDATES)


class ImportIntentError(ValueError):
    """Fixed-code input or capability error with no source text in its message."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise ImportIntentError(code)


def _strict_object(value: Any, keys: tuple[str, ...], code: str) -> dict[str, Any]:
    _require(type(value) is dict and set(value) == set(keys), code)
    return value


def _safe_id(value: Any) -> str:
    _require(
        type(value) is str
        and len(value) <= 128
        and _ID.fullmatch(value) is not None
        and _SENSITIVE.search(value) is None,
        "invalid-identifier",
    )
    return value


def _safe_sql_identifier(value: Any, *, allow_credential: bool = False) -> str:
    _require(
        type(value) is str
        and _SQL_IDENTIFIER.fullmatch(value) is not None
        and _SENSITIVE.search(value) is None,
        "invalid-sql-identifier",
    )
    if not allow_credential:
        _require(value.casefold() not in _CREDENTIAL_COLUMNS,
                 "credential-name-not-filtered")
    return value


def _metadata(value: Any, expected: type, *, allow_null: bool = False) -> dict[str, Any]:
    item = _strict_object(value, ("state", "value"), "invalid-metadata-value")
    state = item["state"]
    _require(type(state) is str and state in _METADATA_STATES,
             "invalid-metadata-state")
    raw = item["value"]
    if state != "known":
        _require(raw is None, "metadata-state-conflict")
    elif raw is None:
        _require(allow_null, "known-metadata-value-required")
    elif expected is int:
        _require(type(raw) is int and raw >= 0, "invalid-metadata-value")
    elif expected is bool:
        _require(type(raw) is bool, "invalid-metadata-value")
    elif expected is str:
        _require(
            type(raw) is str
            and 1 <= len(raw) <= 128
            and bool(raw.strip())
            and _SENSITIVE.search(raw) is None,
            "invalid-metadata-value",
        )
    else:
        raise ImportIntentError("unsupported-metadata-type")
    return {"state": state, "value": raw}


def _capture_time(value: Any) -> str:
    _require(type(value) is str and _UTC_INSTANT.fullmatch(value) is not None,
             "invalid-capture-time")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ImportIntentError("invalid-capture-time") from exc
    return value


def _state(value: Any, allowed: frozenset[str], code: str) -> str:
    _require(type(value) is str and value in allowed, code)
    return value


def _fixed_gap(code: str, object_ref_value: str | None, member_path: str) -> dict[str, Any]:
    return {
        "code": code,
        "object_ref": object_ref_value,
        "member_path": member_path,
    }


@dataclass(frozen=True)
class CaptureProvenance:
    capture_id: str
    source_ref: str
    source_scope: str
    captured_at: str
    capture_contract: str
    capture_method: str
    capture_tool_version: str
    completeness: str
    input_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "capture_id": self.capture_id,
            "source_ref": self.source_ref,
            "source_scope": self.source_scope,
            "captured_at": self.captured_at,
            "capture_contract": self.capture_contract,
            "capture_method": self.capture_method,
            "capture_tool_version": self.capture_tool_version,
            "completeness": self.completeness,
            "input_sha256": self.input_sha256,
        }


@dataclass(frozen=True)
class ParsedCapture:
    provenance: CaptureProvenance
    objects: tuple[dict[str, Any], ...]


def _pinned_notebooks() -> dict[str, dict[str, Any]]:
    """Code-pinned notebook fingerprints and only their verified direct links."""
    def ref(name: str) -> str:
        return object_ref("quartermaster-lakehouse", "dbo", name)

    return {
        "fabric/notebooks/build_supplier_risk.ipynb": {
            "sha256": "5c8199c78fe5e249b21e3724206ef829802a65075ef8d74819afa3f33e0cd07d",
            "links": tuple(
                (ref(name), ref("qm_gold_supplier_risk_evidence"))
                for name in (
                    "qm_silver_part",
                    "qm_silver_bom",
                    "qm_silver_purchase_order",
                )
            ),
        },
        "fabric/notebooks/build_material_readiness.ipynb": {
            "sha256": "f0428ea9c27ed9e8e135b3d24db837f7e381498279f3044d8cf004eb9082fd81",
            "links": tuple(
                (ref(name), ref("qm_gold_material_readiness_evidence"))
                for name in (
                    "qm_silver_program",
                    "qm_silver_part",
                    "qm_silver_bom",
                    "qm_silver_purchase_order",
                    "qm_silver_inventory_balance",
                    "qm_silver_schedule_buffer",
                    "qm_silver_program_demand",
                    "qm_silver_inventory_allocation",
                    "qm_silver_po_allocation",
                )
            ),
        },
        "fabric/notebooks/build_obsolescence.ipynb": {
            "sha256": "3f99da997533c90aa459d3c5db84f884a88c2750cba93c46b6fb94c03cba36f9",
            "links": tuple(
                (ref(name), ref("qm_gold_obsolescence_evidence"))
                for name in ("qm_silver_part", "qm_silver_bom")
            ),
        },
        "fabric/notebooks/build_silver_gold.ipynb": {
            "sha256": "5a85f808e410091f06f804248b932ab4e936ab4e87885f0cbd5b6bd48e5ccb90",
            "links": (),
        },
    }


_PINNED_NOTEBOOKS = _pinned_notebooks()
_EXPECTED_DIRECT_LINKS = frozenset(
    pair
    for notebook in _PINNED_NOTEBOOKS.values()
    for pair in notebook["links"]
)
_require(len(_EXPECTED_DIRECT_LINKS) == 14, "invalid-pinned-lineage-registry")


def _filter_v1_credentials(raw: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    """Filter password columns/whole constraints before the legacy reader builds facts."""
    clean = dict(raw)
    object_values: list[dict[str, Any]] = []
    credential_objects: set[str] = set()
    for raw_object in raw.get("objects", ()):
        if type(raw_object) is not dict:
            object_values.append(raw_object)
            continue
        obj = dict(raw_object)
        obj_ref = obj.get("object_ref")
        filtered_credential_column = False
        filtered_primary_key_fact = False
        filtered_foreign_key_fact = False
        columns = obj.get("columns")
        if type(columns) is list:
            kept_columns = []
            for column in columns:
                if (
                    type(column) is dict
                    and type(column.get("name")) is str
                    and column["name"].casefold() in _CREDENTIAL_COLUMNS
                ):
                    filtered_credential_column = True
                    continue
                kept_columns.append(column)
            obj["columns"] = kept_columns

        def filter_constraints(
            key: str, member_names: tuple[str, ...]
        ) -> bool:
            facts = obj.get(key)
            if type(facts) is not list:
                return False
            filtered_fact = False
            kept_facts = []
            for fact in facts:
                if type(fact) is not dict:
                    kept_facts.append(fact)
                    continue
                members = tuple(
                    member
                    for member_name in member_names
                    for member in (
                        fact.get(member_name, [])
                        if type(fact.get(member_name, [])) is list else []
                    )
                )
                if any(
                    type(member) is str
                    and member.casefold() in _CREDENTIAL_COLUMNS
                    for member in members
                ):
                    filtered_fact = True
                    continue
                kept_facts.append(fact)
            obj[key] = kept_facts
            return filtered_fact

        filtered_primary_key_fact = filter_constraints(
            "primary_keys", ("columns",)
        )
        filtered_foreign_key_fact = filter_constraints(
            "foreign_keys", ("source_columns", "target_columns")
        )
        if (
            filtered_primary_key_fact
            and obj.get("primary_key_capture_state") == "complete"
        ):
            obj["primary_key_capture_state"] = "partial"
        if (
            filtered_foreign_key_fact
            and obj.get("foreign_key_capture_state") == "complete"
        ):
            obj["foreign_key_capture_state"] = "partial"
        if (
            (
                filtered_credential_column
                or filtered_primary_key_fact
                or filtered_foreign_key_fact
            )
            and isinstance(obj_ref, str)
        ):
            credential_objects.add(obj_ref)
        object_values.append(obj)
    clean["objects"] = object_values
    return clean, credential_objects


def _v1_capture(data: bytes, raw: Any) -> ParsedCapture:
    _require(type(raw) is dict, "invalid-capture-shape")
    _require(type(raw.get("objects")) is list, "invalid-capture-objects")
    sanitized, credential_object_refs = _filter_v1_credentials(raw)
    try:
        capture = parse_source_capture(canonical_json_bytes(sanitized))
    except SourceCatalogError as exc:
        raise ImportIntentError(exc.code) from exc

    objects: list[dict[str, Any]] = []
    for item in capture.objects:
        source_ref = item.object_ref
        columns = [column.to_dict() for column in item.columns]
        primary_keys = []
        for key in item.primary_keys:
            fact = key.to_dict()
            fact["constraint_state"] = {"state": "not-captured", "value": None}
            primary_keys.append(fact)
        foreign_keys = []
        for fact in item.foreign_keys:
            mapped = fact.to_dict()
            mapped["target_constraint_ref"] = {
                "state": "not-captured",
                "value": None,
            }
            mapped["constraint_state"] = {
                "state": "not-captured",
                "value": None,
            }
            foreign_keys.append(mapped)
        objects.append({
            "source_ref": item.source_ref,
            "object_ref": item.object_ref,
            "schema_name": item.schema_name,
            "object_name": item.object_name,
            "object_kind": item.object_kind.to_dict(),
            "layer": item.layer,
            "source_admission": item.admission,
            "completeness": item.completeness,
            "columns": columns,
            "primary_keys": primary_keys,
            "primary_key_capture_state": item.primary_key_capture_state,
            "unique_keys": [],
            "unique_key_capture_state": "not-captured",
            "foreign_keys": foreign_keys,
            "foreign_key_capture_state": item.foreign_key_capture_state,
            "credential_constraint_filtered": (
                item.object_ref in credential_object_refs
            ),
            "input_gaps": tuple(
                {"code": gap.code, "member_path": gap.member_path}
                for gap in item.gaps
            ),
        })
    provenance = CaptureProvenance(
        capture_id=capture.capture_id,
        source_ref=capture.source_ref,
        source_scope=capture.source_scope,
        captured_at=capture.captured_at,
        capture_contract=capture.capture_contract,
        capture_method=capture.capture_method,
        capture_tool_version=capture.capture_tool_version,
        completeness=capture.completeness,
        input_sha256=hashlib.sha256(data).hexdigest(),
    )
    return ParsedCapture(provenance, tuple(objects))


def _parse_metadata_v2(raw: Any, expected: type, *, allow_null: bool = False) -> dict[str, Any]:
    return _metadata(raw, expected, allow_null=allow_null)


def _metadata_identity(raw: Any) -> dict[str, Any]:
    value = _metadata(raw, str)
    if value["state"] == "known":
        _safe_id(value["value"])
    return value


def _validate_column_facets(column: dict[str, Any]) -> None:
    native_type = column["native_type"]
    if native_type["value"] is not None:
        match = _NATIVE_TYPE.fullmatch(native_type["value"])
        _require(
            match is not None and match.group(1).lower() in _SQL_TYPE_NAMES,
            "invalid-native-type",
        )
    collation = column["collation"]
    if collation["value"] is not None:
        _require(
            _COLLATION.fullmatch(collation["value"]) is not None,
            "invalid-collation",
        )
    semantics = column["character_semantics"]
    if semantics["value"] is not None:
        _require(
            semantics["value"] in _CHARACTER_SEMANTICS,
            "invalid-character-semantics",
        )


def _parse_key_fact(raw: Any, *, key_code: str) -> dict[str, Any]:
    item = _strict_object(
        raw,
        ("constraint_ref", "columns", "declaration_state", "constraint_state"),
        "invalid-key-fact",
    )
    constraint_ref = _metadata_identity(item["constraint_ref"])
    declaration = _state(
        item["declaration_state"], _DECLARATION_STATES, "invalid-declaration-state"
    )
    columns = item["columns"]
    _require(type(columns) is list and len(columns) <= 64, "invalid-key-columns")
    _require(all(type(column) is str for column in columns), "invalid-key-columns")
    # Password columns are excluded before SQL identifier/key objects are built.
    if any(column.casefold() in _CREDENTIAL_COLUMNS for column in columns):
        return {"_credential_filtered": True}
    safe_columns = tuple(_safe_sql_identifier(column) for column in columns)
    _require(len(safe_columns) == len({column.casefold() for column in safe_columns}),
             "duplicate-key-column")
    if declaration == "declared":
        _require(bool(safe_columns), "declared-key-empty")
        _require(constraint_ref["state"] == "known",
                 "declared-key-identity-unavailable")
    else:
        _require(not safe_columns, "undeclared-key-has-columns")
    constraint_state = _parse_metadata_v2(item["constraint_state"], str)
    if declaration == "declared":
        _require(constraint_state["state"] == "known",
                 "declared-key-state-unavailable")
    return {
        "constraint_ref": constraint_ref,
        "columns": safe_columns,
        "declaration_state": declaration,
        "constraint_state": constraint_state,
    }


def _parse_fk_fact(raw: Any) -> dict[str, Any]:
    item = _strict_object(
        raw,
        (
            "constraint_ref",
            "source_object_ref",
            "source_columns",
            "target_object_ref",
            "target_columns",
            "target_constraint_ref",
            "declaration_state",
            "constraint_state",
        ),
        "invalid-foreign-key-fact",
    )
    declaration = _state(
        item["declaration_state"], _DECLARATION_STATES, "invalid-declaration-state"
    )
    source_raw = item["source_columns"]
    target_raw = item["target_columns"]
    _require(
        type(source_raw) is list
        and type(target_raw) is list
        and len(source_raw) <= 64
        and len(target_raw) <= 64
        and all(type(value) is str for value in source_raw + target_raw),
        "invalid-foreign-key-columns",
    )
    if any(
        value.casefold() in _CREDENTIAL_COLUMNS
        for value in source_raw + target_raw
    ):
        return {"_credential_filtered": True}
    source_columns = tuple(_safe_sql_identifier(value) for value in source_raw)
    target_columns = tuple(_safe_sql_identifier(value) for value in target_raw)
    _require(
        len(source_columns) == len({column.casefold() for column in source_columns})
        and len(target_columns) == len({column.casefold() for column in target_columns}),
        "duplicate-foreign-key-column",
    )
    constraint_ref = _metadata_identity(item["constraint_ref"])
    target_constraint_ref = _metadata_identity(item["target_constraint_ref"])
    source_object_ref = _safe_id(item["source_object_ref"])
    target_object_ref = _safe_id(item["target_object_ref"])
    constraint_state = _parse_metadata_v2(item["constraint_state"], str)
    if declaration == "declared":
        _require(
            bool(source_columns)
            and len(source_columns) == len(target_columns),
            "invalid-declared-foreign-key",
        )
        _require(constraint_ref["state"] == "known",
                 "declared-foreign-key-identity-unavailable")
        _require(constraint_state["state"] == "known",
                 "declared-foreign-key-state-unavailable")
    else:
        _require(
            not source_columns and not target_columns,
            "undeclared-foreign-key-has-columns",
        )
    return {
        "constraint_ref": constraint_ref,
        "source_object_ref": source_object_ref,
        "source_columns": source_columns,
        "target_object_ref": target_object_ref,
        "target_columns": target_columns,
        "target_constraint_ref": target_constraint_ref,
        "declaration_state": declaration,
        "constraint_state": constraint_state,
    }


def _parse_column(raw: Any) -> dict[str, Any] | None:
    keys = (
        "ordinal",
        "name",
        "native_type",
        "nullable",
        "length",
        "precision",
        "scale",
        "collation",
        "character_semantics",
    )
    item = _strict_object(raw, keys, "invalid-column")
    ordinal = item["ordinal"]
    _require(type(ordinal) is int and ordinal >= 1, "invalid-column-ordinal")
    name = item["name"]
    _require(type(name) is str, "invalid-sql-identifier")
    if name.casefold() in _CREDENTIAL_COLUMNS:
        return None
    safe_name = _safe_sql_identifier(name)
    native_type = _parse_metadata_v2(item["native_type"], str)
    nullable = _parse_metadata_v2(item["nullable"], bool)
    length = _parse_metadata_v2(item["length"], int, allow_null=True)
    precision = _parse_metadata_v2(item["precision"], int, allow_null=True)
    scale = _parse_metadata_v2(item["scale"], int, allow_null=True)
    collation = _parse_metadata_v2(item["collation"], str, allow_null=True)
    semantics = _parse_metadata_v2(
        item["character_semantics"], str, allow_null=True
    )
    result = {
        "ordinal": ordinal,
        "name": safe_name,
        "native_type": native_type,
        "nullable": nullable,
        "length": length,
        "precision": precision,
        "scale": scale,
        "collation": collation,
        "character_semantics": semantics,
    }
    _validate_column_facets(result)
    return result


def _parse_v2_object(raw: Any, source_ref: str) -> dict[str, Any]:
    keys = (
        "source_ref",
        "object_ref",
        "schema_name",
        "object_name",
        "object_kind",
        "layer",
        "admission",
        "completeness",
        "columns",
        "primary_keys",
        "primary_key_capture_state",
        "unique_keys",
        "unique_key_capture_state",
        "foreign_keys",
        "foreign_key_capture_state",
        "exclusion_policy",
        "gaps",
    )
    item = _strict_object(raw, keys, "invalid-captured-object")
    _require(item["source_ref"] == source_ref, "source-qualified-identity-mismatch")
    _safe_id(item["source_ref"])
    schema_name = _safe_sql_identifier(item["schema_name"])
    object_name = _safe_sql_identifier(item["object_name"])
    expected_ref = object_ref(source_ref, schema_name, object_name)
    _require(item["object_ref"] == expected_ref, "source-qualified-identity-mismatch")
    _require(expected_ref in CANDIDATES_BY_REF, "candidate-outside-allowlist")
    expected_candidate = CANDIDATES_BY_REF[expected_ref]
    _require(
        item["layer"] == expected_candidate.layer,
        "source-qualified-identity-mismatch",
    )
    object_kind = _parse_metadata_v2(item["object_kind"], str)
    if object_kind["state"] == "known":
        _require(
            object_kind["value"] in {
                "TABLE", "table", "BASE TABLE", "base table", "VIEW", "view"
            },
            "invalid-object-kind",
        )
    admission = _state(item["admission"], _ADMISSION, "invalid-admission")
    completeness = _state(
        item["completeness"], _COMPLETENESS, "invalid-capture-completeness"
    )
    columns_raw = item["columns"]
    _require(
        type(columns_raw) is list and len(columns_raw) <= MAX_COLUMNS_PER_OBJECT,
        "invalid-columns",
    )
    columns: list[dict[str, Any]] = []
    filtered_credential = False
    raw_ordinals: list[int] = []
    for column_raw in columns_raw:
        parsed = _parse_column(column_raw)
        raw_ordinals.append(column_raw["ordinal"])
        if parsed is None:
            filtered_credential = True
        else:
            columns.append(parsed)
    _require(
        len(raw_ordinals) == len(set(raw_ordinals)),
        "duplicate-column-ordinal",
    )
    _require(
        tuple(raw_ordinals) == tuple(range(1, len(raw_ordinals) + 1)),
        "columns-not-contiguous",
    )
    ordinals = tuple(column["ordinal"] for column in columns)
    _require(ordinals == tuple(sorted(ordinals)), "columns-not-in-source-order")
    column_names = tuple(column["name"] for column in columns)
    _require(
        len(column_names) == len({name.casefold() for name in column_names}),
        "duplicate-column-name",
    )

    def parse_key_list(value: Any, maximum: int, code: str) -> tuple[list[dict[str, Any]], bool]:
        _require(type(value) is list and len(value) <= maximum, code)
        result: list[dict[str, Any]] = []
        filtered = False
        for raw_fact in value:
            fact = _parse_key_fact(raw_fact, key_code=code)
            if fact.get("_credential_filtered"):
                filtered = True
            else:
                result.append(fact)
        refs = [
            fact["constraint_ref"]["value"]
            for fact in result
            if fact["constraint_ref"]["state"] == "known"
        ]
        _require(
            len(refs) == len({value.casefold() for value in refs}),
            "duplicate-constraint-identity",
        )
        result.sort(key=lambda fact: (
            fact["constraint_ref"]["value"] or "",
            tuple(fact["columns"]),
            fact["declaration_state"],
        ))
        return result, filtered

    primary_keys, filtered_pk = parse_key_list(
        item["primary_keys"], MAX_KEYS_PER_OBJECT, "invalid-primary-keys"
    )
    unique_keys, filtered_uk = parse_key_list(
        item["unique_keys"], MAX_KEYS_PER_OBJECT, "invalid-unique-keys"
    )
    all_key_refs = [
        fact["constraint_ref"]["value"]
        for fact in primary_keys + unique_keys
        if fact["constraint_ref"]["state"] == "known"
    ]
    _require(len(all_key_refs) == len({value.casefold() for value in all_key_refs}),
             "duplicate-constraint-identity")
    primary_state = _state(
        item["primary_key_capture_state"], _CONSTRAINT_STATES,
        "invalid-constraint-capture-state",
    )
    unique_state = _state(
        item["unique_key_capture_state"], _CONSTRAINT_STATES,
        "invalid-constraint-capture-state",
    )
    if filtered_pk and primary_state == "complete":
        primary_state = "partial"
    if filtered_uk and unique_state == "complete":
        unique_state = "partial"
    foreign_raw = item["foreign_keys"]
    _require(
        type(foreign_raw) is list and len(foreign_raw) <= MAX_FOREIGN_KEYS_PER_OBJECT,
        "invalid-foreign-keys",
    )
    foreign_keys: list[dict[str, Any]] = []
    filtered_fk = False
    for raw_fact in foreign_raw:
        fact = _parse_fk_fact(raw_fact)
        if fact.get("_credential_filtered"):
            filtered_fk = True
        else:
            foreign_keys.append(fact)
    foreign_refs = [
        fact["constraint_ref"]["value"]
        for fact in foreign_keys
        if fact["constraint_ref"]["state"] == "known"
    ]
    _require(len(foreign_refs) == len({value.casefold() for value in foreign_refs}),
             "duplicate-constraint-identity")
    foreign_keys.sort(key=lambda fact: (
        fact["constraint_ref"]["value"] or "",
        fact["target_object_ref"],
        tuple(fact["source_columns"]),
        tuple(fact["target_columns"]),
    ))
    foreign_state = _state(
        item["foreign_key_capture_state"], _CONSTRAINT_STATES,
        "invalid-constraint-capture-state",
    )
    if filtered_fk and foreign_state == "complete":
        foreign_state = "partial"

    for fact in primary_keys + unique_keys:
        if fact["declaration_state"] == "declared":
            _require(
                set(fact["columns"]) <= set(column_names),
                "key-column-outside-capture",
            )
    for fact in foreign_keys:
        if fact["source_object_ref"] != expected_ref:
            raise ImportIntentError("foreign-key-source-mismatch")
        target = CANDIDATES_BY_REF.get(fact["target_object_ref"])
        _require(target is not None, "foreign-key-endpoint-outside-allowlist")
        _require(
            expected_candidate.source_ref == target.source_ref,
            "cross-source-foreign-key",
        )
        if fact["declaration_state"] == "declared":
            _require(
                set(fact["source_columns"]) <= set(column_names),
                "foreign-key-column-outside-capture",
            )

    exclusion_policy = item["exclusion_policy"]
    _require(
        type(exclusion_policy) is list
        and exclusion_policy == ["credential-columns-filtered"],
        "invalid-exclusion-policy",
    )
    # Input gap details are not trusted as output diagnostics; use fixed local codes.
    raw_gaps = item["gaps"]
    _require(type(raw_gaps) is list and len(raw_gaps) <= 100,
             "invalid-capture-gaps")
    parsed_gaps: list[dict[str, str]] = []
    for raw_gap in raw_gaps:
        gap = _strict_object(
            raw_gap, ("code", "member_path"), "invalid-capture-gap"
        )
        _require(
            type(gap["code"]) is str and gap["code"] in _INPUT_GAP_CODES,
            "invalid-capture-gap",
        )
        member_path = gap["member_path"]
        _require(
            type(member_path) is str
            and len(member_path) <= 256
            and re.fullmatch(r"[A-Za-z0-9_.:/-]*", member_path) is not None
            and _SENSITIVE.search(member_path) is None,
            "invalid-capture-gap",
        )
        parsed_gaps.append({
            "code": gap["code"],
            "member_path": member_path,
        })
    return {
        "source_ref": source_ref,
        "object_ref": expected_ref,
        "schema_name": schema_name,
        "object_name": object_name,
        "object_kind": object_kind,
        "layer": expected_candidate.layer,
        "source_admission": admission,
        "completeness": completeness,
        "columns": columns,
        "primary_keys": primary_keys,
        "primary_key_capture_state": primary_state,
        "unique_keys": unique_keys,
        "unique_key_capture_state": unique_state,
        "foreign_keys": foreign_keys,
        "foreign_key_capture_state": foreign_state,
        "credential_constraint_filtered": (
            filtered_credential or filtered_pk or filtered_uk or filtered_fk
        ),
        "input_gaps": tuple(parsed_gaps),
    }


def _v2_capture(data: bytes, raw: Any) -> ParsedCapture:
    fields = (
        "capture_id",
        "source_ref",
        "source_scope",
        "captured_at",
        "capture_contract",
        "capture_method",
        "capture_tool_version",
        "completeness",
        "objects",
    )
    item = _strict_object(raw, fields, "invalid-capture-shape")
    capture_id = item["capture_id"]
    _require(type(capture_id) is str and _UUID.fullmatch(capture_id),
             "invalid-capture-id")
    source_ref = _safe_id(item["source_ref"])
    source_scope = item["source_scope"]
    _require(
        type(source_scope) is str
        and source_scope in {"saleslt-mirror", "quartermaster-lakehouse"}
        and source_ref == source_scope,
        "source-scope-mismatch",
    )
    captured_at = _capture_time(item["captured_at"])
    _require(item["capture_contract"] == CAPTURE_V2_CONTRACT,
             "unsupported-capture-contract")
    capture_method = item["capture_method"]
    tool_version = item["capture_tool_version"]
    for value, code in (
        (capture_method, "invalid-capture-method"),
        (tool_version, "invalid-capture-tool"),
    ):
        _require(
            type(value) is str
            and 1 <= len(value) <= 128
            and bool(value.strip())
            and _SENSITIVE.search(value) is None,
            code,
        )
    completeness = _state(
        item["completeness"], _COMPLETENESS, "invalid-capture-completeness"
    )
    objects_raw = item["objects"]
    _require(
        type(objects_raw) is list and len(objects_raw) <= MAX_CAPTURE_OBJECTS,
        "invalid-capture-objects",
    )
    objects = tuple(_parse_v2_object(value, source_ref) for value in objects_raw)
    refs = [value["object_ref"] for value in objects]
    _require(len(refs) == len(set(refs)), "duplicate-captured-object")
    objects = tuple(sorted(objects, key=lambda value: value["object_ref"]))
    provenance = CaptureProvenance(
        capture_id=capture_id,
        source_ref=source_ref,
        source_scope=source_scope,
        captured_at=captured_at,
        capture_contract=CAPTURE_V2_CONTRACT,
        capture_method=capture_method,
        capture_tool_version=tool_version,
        completeness=completeness,
        input_sha256=hashlib.sha256(data).hexdigest(),
    )
    return ParsedCapture(provenance, objects)


def _parse_capture(data: bytes) -> ParsedCapture:
    _require(type(data) is bytes and 0 < len(data) <= MAX_CAPTURE_BYTES,
             "capture-size-exceeded")
    try:
        raw = parse_strict_json(data)
    except SourceCatalogError as exc:
        raise ImportIntentError(exc.code) from exc
    _require(type(raw) is dict, "invalid-capture-shape")
    contract = raw.get("capture_contract")
    if contract == CAPTURE_CONTRACT:
        return _v1_capture(data, raw)
    if contract == CAPTURE_V2_CONTRACT:
        return _v2_capture(data, raw)
    raise ImportIntentError("unsupported-capture-contract")


def _parse_mapping_evidence(data: bytes) -> tuple[dict[str, Any], ...]:
    _require(type(data) is bytes and 0 < len(data) <= MAX_MAPPING_BYTES,
             "mapping-evidence-size-exceeded")
    try:
        raw = parse_strict_json(data)
    except SourceCatalogError as exc:
        raise ImportIntentError(exc.code) from exc
    item = _strict_object(
        raw,
        ("mapping_contract", "notebooks"),
        "invalid-mapping-evidence",
    )
    _require(item["mapping_contract"] == MAPPING_EVIDENCE_CONTRACT,
             "unsupported-mapping-contract")
    notebooks = item["notebooks"]
    _require(type(notebooks) is list and len(notebooks) <= 4,
             "invalid-notebook-evidence")
    parsed: list[dict[str, Any]] = []
    seen_refs: set[str] = set()
    seen_links: set[tuple[str, str]] = set()
    for raw_notebook in notebooks:
        notebook = _strict_object(
            raw_notebook,
            ("notebook_ref", "notebook_sha256", "direct_table_links"),
            "invalid-notebook-evidence",
        )
        notebook_ref = notebook["notebook_ref"]
        _require(type(notebook_ref) is str, "notebook-outside-pinned-set")
        pinned = _PINNED_NOTEBOOKS.get(notebook_ref)
        _require(pinned is not None, "notebook-outside-pinned-set")
        _require(notebook_ref not in seen_refs, "duplicate-notebook-evidence")
        seen_refs.add(notebook_ref)
        digest = notebook["notebook_sha256"]
        _require(
            type(digest) is str and _SHA256.fullmatch(digest) is not None,
            "invalid-notebook-fingerprint",
        )
        _require(digest == pinned["sha256"], "notebook-fingerprint-mismatch")
        links_raw = notebook["direct_table_links"]
        _require(type(links_raw) is list and len(links_raw) <= 32,
                 "invalid-lineage-links")
        links: list[dict[str, str]] = []
        allowed_links = set(pinned["links"])
        for raw_link in links_raw:
            link = _strict_object(
                raw_link,
                ("input_object_ref", "output_object_ref"),
                "invalid-lineage-link",
            )
            source_ref = _safe_id(link["input_object_ref"])
            output_ref = _safe_id(link["output_object_ref"])
            pair = (source_ref, output_ref)
            _require(pair in allowed_links, "lineage-link-not-pinned")
            _require(pair not in seen_links, "duplicate-lineage-link")
            seen_links.add(pair)
            links.append({
                "input_object_ref": source_ref,
                "output_object_ref": output_ref,
            })
        links.sort(key=lambda value: (
            value["output_object_ref"], value["input_object_ref"]
        ))
        parsed.append({
            "notebook_ref": notebook_ref,
            "notebook_sha256": digest,
            "direct_table_links": links,
        })
    parsed.sort(key=lambda value: value["notebook_ref"])
    return tuple(parsed)


def _columns_complete(obj: dict[str, Any]) -> bool:
    if not obj["columns"]:
        return False
    required_facets = (
        "native_type",
        "nullable",
        "length",
        "precision",
        "scale",
        "collation",
        "character_semantics",
    )
    return all(
        column[facet]["state"] == "known"
        for column in obj["columns"]
        for facet in required_facets
    )


def _base_object_complete(obj: dict[str, Any], capture: ParsedCapture) -> bool:
    return (
        capture.provenance.completeness == "complete"
        and obj["completeness"] == "complete"
        and obj["source_admission"] == "admitted"
        and obj["object_kind"]["state"] == "known"
        and obj["object_kind"]["value"] in {
            "TABLE", "table", "BASE TABLE", "base table"
        }
        and _columns_complete(obj)
        # Key-inventory completeness is not inferred from the candidate layer.
        # Supplied declared FKs still require their referenced key/endpoints.
        and not obj["credential_constraint_filtered"]
        and not obj["input_gaps"]
    )


def _required_key_inventory_complete(obj: dict[str, Any]) -> bool:
    """Require supplied complete key inventories for each SalesLT candidate.

    The legacy v1 contract has no unique-key facet, so its adapter marks that
    inventory ``not-captured``. Such captures remain parseable but cannot
    satisfy SalesLT admission without changing or inferring v1 metadata.
    """
    if obj["layer"] != "saleslt-mirror":
        return True

    return all(
        obj[state_key] == "complete"
        for state_key in (
            "primary_key_capture_state",
            "unique_key_capture_state",
            "foreign_key_capture_state",
        )
    )


def _resolve_foreign_keys(
    objects: dict[str, tuple[dict[str, Any], ParsedCapture]],
    object_complete: dict[str, bool],
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    resolutions: dict[str, list[dict[str, Any]]] = {}
    gaps: list[dict[str, Any]] = []
    for ref, (obj, _capture) in objects.items():
        resolutions[ref] = []
        for foreign_key in obj["foreign_keys"]:
            if foreign_key["declaration_state"] != "declared":
                continue
            target_ref = foreign_key["target_object_ref"]
            target_entry = objects.get(target_ref)
            target_key: dict[str, Any] | None = None
            if target_entry is not None:
                target = target_entry[0]
                target_keys = target["primary_keys"] + target["unique_keys"]
                for key in target_keys:
                    if (
                        key["constraint_ref"]["state"] == "known"
                        and key["constraint_ref"]["value"]
                        == foreign_key["target_constraint_ref"]["value"]
                        and key["columns"] == foreign_key["target_columns"]
                    ):
                        target_key = key
                        break
            eligible = (
                object_complete.get(ref, False)
                and target_entry is not None
                and object_complete.get(target_ref, False)
                and target_key is not None
                and foreign_key["target_constraint_ref"]["state"] == "known"
                and foreign_key["constraint_ref"]["state"] == "known"
                and foreign_key["constraint_state"]["state"] == "known"
                and target_key["constraint_state"]["state"] == "known"
                and len(foreign_key["source_columns"])
                == len(foreign_key["target_columns"])
            )
            resolutions[ref].append({
                "constraint_ref": foreign_key["constraint_ref"],
                "target_object_ref": target_ref,
                "target_constraint_ref": foreign_key["target_constraint_ref"],
                "source_columns": list(foreign_key["source_columns"]),
                "target_columns": list(foreign_key["target_columns"]),
                "eligibility": "eligible" if eligible else "unresolved",
            })
            if not eligible:
                gaps.append(_fixed_gap(
                    "foreign-key-target-unresolved",
                    ref,
                    "foreign_keys",
                ))
    return resolutions, gaps


def _expected_links(mapping: tuple[dict[str, Any], ...]) -> tuple[dict[str, Any], ...]:
    supplied = {
        (
            link["input_object_ref"],
            link["output_object_ref"],
        ): notebook["notebook_ref"]
        for notebook in mapping
        for link in notebook["direct_table_links"]
    }
    refs_by_pair: dict[tuple[str, str], tuple[str, str]] = {}
    for notebook_ref, pinned in _PINNED_NOTEBOOKS.items():
        for pair in pinned["links"]:
            refs_by_pair[pair] = (notebook_ref, pinned["sha256"])
    lineage: list[dict[str, Any]] = []
    for pair in sorted(_EXPECTED_DIRECT_LINKS):
        notebook_ref, digest = refs_by_pair[pair]
        if supplied.get(pair) == notebook_ref:
            lineage.append({
                "source_object_ref": pair[0],
                "output_object_ref": pair[1],
                "relation_kind": "notebook-derived-from",
                "evidence": {
                    "notebook_ref": notebook_ref,
                    "notebook_sha256": digest,
                },
                "completeness": "complete",
            })
    return tuple(lineage)


def _candidate_objects(
    captures: tuple[ParsedCapture, ...],
    lineage: tuple[dict[str, Any], ...],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, bool]]:
    captured_objects: dict[str, tuple[dict[str, Any], ParsedCapture]] = {}
    for capture in captures:
        for obj in capture.objects:
            _require(obj["object_ref"] not in captured_objects,
                     "duplicate-capture-identity")
            captured_objects[obj["object_ref"]] = (obj, capture)
    object_complete = {
        ref: _base_object_complete(obj, capture)
        for ref, (obj, capture) in captured_objects.items()
    }
    fk_resolutions, fk_gaps = _resolve_foreign_keys(
        captured_objects, object_complete
    )
    lineage_by_object: dict[str, list[dict[str, Any]]] = {}
    for link in lineage:
        lineage_by_object.setdefault(link["source_object_ref"], []).append(link)
        lineage_by_object.setdefault(link["output_object_ref"], []).append(link)
    expected_lineage_by_silver: dict[str, set[str]] = {}
    for source_ref, _output_ref in _EXPECTED_DIRECT_LINKS:
        expected_lineage_by_silver.setdefault(source_ref, set()).add(_output_ref)
    results: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    for ref in ALL_CANDIDATE_REFS:
        candidate = CANDIDATES_BY_REF[ref]
        stored = captured_objects.get(ref)
        if stored is None:
            results.append({
                "source_ref": candidate.source_ref,
                "object_ref": ref,
                "schema_name": candidate.schema_name,
                "object_name": candidate.object_name,
                "layer": candidate.layer,
                "completeness": "unavailable",
                "admission": "unresolved",
                "columns": [],
                "primary_keys": [],
                "primary_key_capture_state": "not-captured",
                "unique_keys": [],
                "unique_key_capture_state": "not-captured",
                "foreign_keys": [],
                "foreign_key_capture_state": "not-captured",
                "foreign_key_eligibility": [],
                "lineage": [],
            })
            gaps.append(_fixed_gap("object-not-captured", ref, "object"))
            continue
        obj, capture = stored
        complete = object_complete[ref]
        required_key_inventory_complete = _required_key_inventory_complete(obj)
        admitted = (
            complete
            and obj["source_admission"] == "admitted"
            and required_key_inventory_complete
        )
        if ref in REQUIRED_CANDIDATE_REFS:
            admitted = admitted and all(
                item["eligibility"] == "eligible"
                for item in fk_resolutions.get(ref, [])
            )
        if candidate.layer == "silver":
            expected_outputs = expected_lineage_by_silver.get(ref, set())
            supplied_outputs = {
                link["output_object_ref"]
                for link in lineage_by_object.get(ref, [])
                if link["source_object_ref"] == ref
            }
            admitted = (
                admitted
                and bool(expected_outputs)
                and expected_outputs <= supplied_outputs
            )
        key_inventory_complete = all(
            obj[key] == "complete"
            for key in (
                "primary_key_capture_state",
                "unique_key_capture_state",
                "foreign_key_capture_state",
            )
        )
        state = "complete" if complete and key_inventory_complete else (
            "unavailable" if obj["completeness"] == "unavailable"
            else "partial"
        )
        output = {
            "source_ref": obj["source_ref"],
            "object_ref": obj["object_ref"],
            "schema_name": obj["schema_name"],
            "object_name": obj["object_name"],
            "layer": obj["layer"],
            "completeness": state,
            "admission": (
                "excluded" if obj["source_admission"] == "excluded"
                else "admitted" if admitted else "unresolved"
            ),
            "object_kind": obj["object_kind"],
            "columns": obj["columns"],
            "primary_keys": obj["primary_keys"],
            "primary_key_capture_state": obj["primary_key_capture_state"],
            "unique_keys": obj["unique_keys"],
            "unique_key_capture_state": obj["unique_key_capture_state"],
            "foreign_keys": obj["foreign_keys"],
            "foreign_key_capture_state": obj["foreign_key_capture_state"],
            "foreign_key_eligibility": fk_resolutions.get(ref, []),
            "lineage": sorted(
                lineage_by_object.get(ref, []),
                key=lambda link: (
                    link["output_object_ref"], link["source_object_ref"]
                ),
            ),
        }
        results.append(output)
        for input_gap in obj["input_gaps"]:
            gaps.append(_fixed_gap(
                input_gap["code"],
                ref,
                input_gap["member_path"],
            ))
        if not complete:
            if obj["completeness"] == "unavailable":
                gaps.append(_fixed_gap("capture-incomplete", ref, "completeness"))
            if obj["object_kind"]["state"] != "known":
                gaps.append(_fixed_gap("object-kind-unavailable", ref, "object_kind"))
            if not _columns_complete(obj):
                gaps.append(_fixed_gap("column-facet-unavailable", ref, "columns"))
        for state_key, gap_code, member in (
            ("primary_key_capture_state", "primary-key-capture-incomplete", "primary_keys"),
            ("unique_key_capture_state", "unique-key-capture-incomplete", "unique_keys"),
            ("foreign_key_capture_state", "foreign-key-capture-incomplete", "foreign_keys"),
        ):
            if obj[state_key] != "complete":
                gaps.append(_fixed_gap(gap_code, ref, member))
        if obj["credential_constraint_filtered"]:
            gaps.append(_fixed_gap(
                "credential-metadata-filtered", ref, "constraints"
            ))
        if (
            candidate.layer == "silver"
            and (
                not expected_lineage_by_silver.get(ref)
                or not expected_lineage_by_silver[ref]
                <= {
                    link["output_object_ref"]
                    for link in lineage_by_object.get(ref, [])
                    if link["source_object_ref"] == ref
                }
            )
        ):
            gaps.append(_fixed_gap("notebook-lineage-unresolved", ref, "lineage"))
    gaps.extend(fk_gaps)
    # Exposure/program exposure, supplier, and lifecycle-to-obsolescence remain
    # explicit gaps; no non-pinned Silver link is emitted as provenance.
    for gold_name in ("qm_gold_exposure_evidence", "qm_gold_program_exposure"):
        gold_ref = object_ref("quartermaster-lakehouse", "dbo", gold_name)
        gaps.append(_fixed_gap("notebook-lineage-unresolved", gold_ref, "lineage"))
    for name in ("qm_silver_supplier", "qm_silver_part_lifecycle"):
        gaps.append(_fixed_gap(
            "notebook-lineage-unresolved",
            object_ref("quartermaster-lakehouse", "dbo", name),
            "lineage",
        ))
    # Stable de-duplication, never truncation.
    unique_gaps: dict[tuple[str, str | None, str], dict[str, Any]] = {}
    for gap in gaps:
        key = (gap["code"], gap["object_ref"], gap["member_path"])
        unique_gaps[key] = gap
    ordered_gaps = [
        unique_gaps[key]
        for key in sorted(unique_gaps, key=lambda value: (
            value[0], value[1] or "", value[2]
        ))
    ]
    _require(len(ordered_gaps) <= MAX_GAPS, "gap-limit-exceeded")
    return results, ordered_gaps, object_complete


def _completeness(
    objects: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
    lineage_count: int,
) -> str:
    if (
        all(item["completeness"] == "complete" for item in objects)
        and not gaps
        and lineage_count == len(_EXPECTED_DIRECT_LINKS)
    ):
        return "complete"
    if all(item["completeness"] == "unavailable" for item in objects):
        return "unavailable"
    return "partial"


@dataclass(frozen=True)
class ImportIntent:
    """Deterministic transient candidate envelope; it is not a commit receipt."""

    canonical_bytes: bytes

    @property
    def document(self) -> dict[str, Any]:
        value = parse_strict_json(self.canonical_bytes)
        _require(type(value) is dict, "invalid-canonical-result")
        return value

    def to_dict(self) -> dict[str, Any]:
        return self.document


def prepare_import_intent(
    capture_documents: tuple[bytes, ...],
    mapping_evidence_document: bytes,
) -> ImportIntent:
    """Validate supplied offline evidence and construct a deterministic intent.

    This function performs no source or target I/O and creates no identifiers
    or timestamps. Captures retain their supplied provenance fields verbatim.
    """
    _require(type(capture_documents) is tuple, "invalid-capture-documents")
    _require(1 <= len(capture_documents) <= 2, "invalid-capture-count")
    _require(
        type(mapping_evidence_document) is bytes,
        "invalid-mapping-evidence",
    )
    _require(
        all(type(document) is bytes for document in capture_documents),
        "invalid-capture-documents",
    )
    total_bytes = sum(len(document) for document in capture_documents)
    _require(
        total_bytes + len(mapping_evidence_document) <= MAX_TOTAL_INPUT_BYTES,
        "input-size-exceeded",
    )
    captures = tuple(_parse_capture(document) for document in capture_documents)
    sources = [capture.provenance.source_ref for capture in captures]
    capture_ids = [capture.provenance.capture_id for capture in captures]
    _require(len(sources) == len(set(sources)), "duplicate-source-capture")
    _require(len(capture_ids) == len(set(capture_ids)), "duplicate-capture-id")
    captures = tuple(sorted(captures, key=lambda item: item.provenance.source_ref))
    mapping = _parse_mapping_evidence(mapping_evidence_document)
    lineage = _expected_links(mapping)
    objects, gaps, object_complete = _candidate_objects(captures, lineage)
    all_lineage_supplied = len(lineage) == len(_EXPECTED_DIRECT_LINKS)
    if not all_lineage_supplied:
        supplied = {
            (link["source_object_ref"], link["output_object_ref"])
            for link in lineage
        }
        for source_ref, output_ref in sorted(_EXPECTED_DIRECT_LINKS - supplied):
            gaps.append(_fixed_gap(
                "notebook-lineage-not-captured", source_ref, output_ref
            ))
    gaps.sort(key=lambda gap: (
        gap["code"], gap["object_ref"] or "", gap["member_path"]
    ))
    _require(len(gaps) <= MAX_GAPS, "gap-limit-exceeded")
    completeness = _completeness(objects, gaps, len(lineage))
    required_candidates = {
        item["object_ref"]: item
        for item in objects
        if item["object_ref"] in REQUIRED_CANDIDATE_REFS
    }
    required_objects_ready = (
        set(required_candidates) == REQUIRED_CANDIDATE_REFS
        and all(
            object_complete.get(ref, False)
            and item["admission"] == "admitted"
            for ref, item in required_candidates.items()
        )
    )
    unresolved_required_fk = any(
        gap["code"] == "foreign-key-target-unresolved"
        and gap["object_ref"] in REQUIRED_CANDIDATE_REFS
        for gap in gaps
    )
    blocked = not required_objects_ready or unresolved_required_fk
    provenance = {
        "captures": [capture.provenance.to_dict() for capture in captures],
        "mapping_evidence": {
            "mapping_contract": MAPPING_EVIDENCE_CONTRACT,
            "input_sha256": hashlib.sha256(mapping_evidence_document).hexdigest(),
            "notebooks": list(mapping),
        },
        "pinned_direct_lineage_count": len(lineage),
    }
    document = {
        "contract": INTENT_CONTRACT,
        "outcome": "blocked" if blocked else "candidate-prepared",
        "completeness": completeness,
        "candidate_objects": objects,
        "lineage": list(lineage),
        "provenance": provenance,
        "gaps": gaps,
        "approval_status": "present",
        "source_operations": {
            "reader_wired": False,
            "attempted": False,
        },
        "target_operations": {
            "writer_wired": False,
            "attempted": False,
            "persisted": False,
            "import_receipt_created": False,
            "catalog_revision_advanced": False,
            "reload_supported": False,
        },
        "ui_status": "unchanged",
        "expected_target_counts": {
            "status": "UNVERIFIED",
            "table_counts": [
                {"table": table, "count": count}
                for table, count in _EXPECTED_COUNTS
            ],
            "all_other_listed_tables": 0,
        },
    }
    del object_complete
    canonical = canonical_json_bytes(document)
    _require(len(canonical) <= MAX_OUTPUT_BYTES, "output-size-exceeded")
    return ImportIntent(canonical_bytes=canonical)


def reject_live_import_attempt() -> None:
    """Fail closed without selecting or invoking any reader/writer adapter."""
    raise ImportIntentError("live-import-unavailable")
