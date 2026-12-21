"""Offline, metadata-only source-catalog contracts and deterministic mapping.

This module deliberately has no source reader, SQL writer, endpoint or default
artifact store. Capture evidence can be validated and canonically encoded, then
passed to an explicitly injected append-only store by a separately approved
integration. Catalog Schema 1.0.0 and the disabled SQL repository are untouched.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Generic, Protocol, TypeVar


CAPTURE_CONTRACT = "source-capture-1.0.0"
MAPPING_CONTRACT = "source-catalog-mapping-1.0.0"
TOOL_VERSION = "ontology-source-catalog/1.0.0"
MAX_CAPTURE_BYTES = 1_048_576
MAX_OBJECTS_PER_CAPTURE = 64
MAX_COLUMNS_PER_OBJECT = 512
MAX_KEYS_PER_OBJECT = 64
MAX_FOREIGN_KEYS_PER_OBJECT = 256

SALES_SOURCE = "saleslt-mirror"
LAKEHOUSE_SOURCE = "quartermaster-lakehouse"

_ID = re.compile(r"^[a-z][a-z0-9]*([._-][a-z0-9]+)*$")
_SQL_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_UTC_INSTANT = re.compile(
    r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z$"
)
_CREDENTIAL_COLUMNS = frozenset({"passwordhash", "passwordsalt"})
_SQL_TYPE_NAMES = frozenset({
    "bigint", "int", "smallint", "tinyint", "bit", "decimal", "numeric",
    "money", "smallmoney", "float", "real", "date", "datetime", "datetime2",
    "smalldatetime", "datetimeoffset", "time", "char", "varchar", "nchar",
    "nvarchar", "text", "ntext", "binary", "varbinary", "image",
    "uniqueidentifier", "xml", "sql_variant", "timestamp", "rowversion", "sysname",
})
_NATIVE_TYPE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)(?:\(([0-9]{1,5}|[mM][aA][xX])"
    r"(?:, ?[0-9]{1,5})?\))?$"
)
_COLLATION = re.compile(
    r"^[A-Za-z][A-Za-z0-9_]*_(?:CI|CS|BIN|BIN2|AI|AS|KS|WS|SC|UTF8)"
    r"(?:_[A-Za-z0-9]+)*$"
)
_CHARACTER_SEMANTICS = frozenset({
    "bytes", "characters", "code-points", "code-units", "utf-8-bytes",
    "utf-16-code-units", "UTF-16 code units", "unicode", "single-byte",
    "utf-16", "unicode characters", "not-applicable",
})
_SENSITIVE_MARKERS = re.compile(
    r"password|passwd|pwd|credential|secret|token|connection|"
    r"endpoint|server|hostname|apikey|accesskey|privatekey|bearer",
    re.IGNORECASE,
)


class SourceCatalogError(ValueError):
    """Safe, fixed-code validation failure; never includes source exception text."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise SourceCatalogError(code)


def _is_int(value: object) -> bool:
    return type(value) is int


def _check_identifier(value: str, *, sql: bool = False) -> None:
    pattern = _SQL_IDENTIFIER if sql else _ID
    _require(type(value) is str and len(value) <= 128
             and pattern.fullmatch(value) is not None
             and _SENSITIVE_MARKERS.search(value) is None,
             "invalid-identifier")


def object_ref(source_ref: str, schema_name: str, object_name: str) -> str:
    """Encode an exact qualified identity as a schema-compatible stable ID."""
    _check_identifier(source_ref)
    _check_identifier(schema_name, sql=True)
    _check_identifier(object_name, sql=True)
    schema_token = schema_name.encode("ascii").hex()
    object_token = object_name.encode("ascii").hex()
    result = f"{source_ref}.s{schema_token}.o{object_token}"
    _check_identifier(result)
    return result


@dataclass(frozen=True)
class Candidate:
    source_ref: str
    schema_name: str
    object_name: str
    layer: str

    @property
    def object_ref(self) -> str:
        return object_ref(self.source_ref, self.schema_name, self.object_name)


SALES_OBJECT_NAMES = (
    "Address",
    "Customer",
    "CustomerAddress",
    "Product",
    "ProductCategory",
    "ProductDescription",
    "ProductModelProductDescription",
    "SalesOrderDetail",
    "SalesOrderHeader",
)

GOLD_OBJECT_NAMES = (
    "qm_gold_exposure_evidence",
    "qm_gold_program_exposure",
    "qm_gold_obsolescence_evidence",
    "qm_gold_supplier_risk_evidence",
    "qm_gold_material_readiness_evidence",
)

SILVER_OBJECT_NAMES = (
    "qm_silver_supplier",
    "qm_silver_part",
    "qm_silver_program",
    "qm_silver_bom",
    "qm_silver_purchase_order",
    "qm_silver_part_lifecycle",
    "qm_silver_inventory_balance",
    "qm_silver_schedule_buffer",
    "qm_silver_program_demand",
    "qm_silver_inventory_allocation",
    "qm_silver_po_allocation",
)

_CANDIDATES = tuple(
    Candidate(SALES_SOURCE, "SalesLT", name, "saleslt-mirror")
    for name in SALES_OBJECT_NAMES
) + tuple(
    Candidate(LAKEHOUSE_SOURCE, "dbo", name, "gold")
    for name in GOLD_OBJECT_NAMES
) + tuple(
    Candidate(LAKEHOUSE_SOURCE, "dbo", name, "silver")
    for name in SILVER_OBJECT_NAMES
)
CANDIDATES_BY_REF = {candidate.object_ref: candidate for candidate in _CANDIDATES}
_CANDIDATES_BY_SOURCE = {
    SALES_SOURCE: tuple(c for c in _CANDIDATES if c.source_ref == SALES_SOURCE),
    LAKEHOUSE_SOURCE: tuple(c for c in _CANDIDATES if c.source_ref == LAKEHOUSE_SOURCE),
}

# Digests are of the checked-in notebook artifacts, not runtime outputs or rows.
_NOTEBOOKS = {
    "build_silver_gold": (
        "fabric/notebooks/build_silver_gold.ipynb",
        "5a85f808e410091f06f804248b932ab4e936ab4e87885f0cbd5b6bd48e5ccb90",
    ),
    "build_obsolescence": (
        "fabric/notebooks/build_obsolescence.ipynb",
        "3f99da997533c90aa459d3c5db84f884a88c2750cba93c46b6fb94c03cba36f9",
    ),
    "build_supplier_risk": (
        "fabric/notebooks/build_supplier_risk.ipynb",
        "5c8199c78fe5e249b21e3724206ef829802a65075ef8d74819afa3f33e0cd07d",
    ),
    "build_material_readiness": (
        "fabric/notebooks/build_material_readiness.ipynb",
        "f0428ea9c27ed9e8e135b3d24db837f7e381498279f3044d8cf004eb9082fd81",
    ),
}


def _candidate_ref(name: str, layer: str) -> str:
    schema = "SalesLT" if layer == "saleslt-mirror" else "dbo"
    return object_ref(SALES_SOURCE if layer == "saleslt-mirror" else LAKEHOUSE_SOURCE,
                      schema, name)


def _lineage_pairs() -> tuple[tuple[str, str, str, str], ...]:
    """Return verified direct Silver inputs and unresolved notebook candidates.

    The build_silver_gold and obsolescence notebooks create Silver and Gold
    outputs from Bronze inputs in the same notebook. They do not read their
    Silver output tables as Gold inputs, so those proposed Silver links remain
    unresolved instead of being promoted from co-production alone.
    """
    pairs: list[tuple[str, str, str, str]] = []
    risk_gold = "qm_gold_supplier_risk_evidence"
    for name in ("qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order"):
        pairs.append((name, risk_gold, "build_supplier_risk", "verified"))

    material_gold = "qm_gold_material_readiness_evidence"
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
    ):
        pairs.append((name, material_gold, "build_material_readiness", "verified"))

    # Explicitly retain the proposed-but-unproven links as unresolved evidence.
    for gold in ("qm_gold_exposure_evidence", "qm_gold_program_exposure"):
        for name in (
            "qm_silver_supplier",
            "qm_silver_part",
            "qm_silver_program",
            "qm_silver_bom",
            "qm_silver_purchase_order",
        ):
            pairs.append((name, gold, "build_silver_gold", "unresolved"))
    pairs.append((
        "qm_silver_part_lifecycle",
        "qm_gold_obsolescence_evidence",
        "build_obsolescence",
        "unresolved",
    ))
    for name in ("qm_silver_part", "qm_silver_bom"):
        pairs.append((name, "qm_gold_obsolescence_evidence",
                      "build_obsolescence", "verified"))
    return tuple(pairs)


@dataclass(frozen=True)
class NotebookEvidenceRef:
    notebook_ref: str
    notebook_digest: str
    input_object_refs: tuple[str, ...]
    output_object_ref: str
    evidence_state: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "notebook_ref": self.notebook_ref,
            "notebook_digest": self.notebook_digest,
            "input_object_refs": list(self.input_object_refs),
            "output_object_ref": self.output_object_ref,
            "evidence_state": self.evidence_state,
        }


def verified_notebook_lineage() -> tuple[NotebookEvidenceRef, ...]:
    """Static, same-Lakehouse notebook evidence; never a SQL relationship edge."""
    refs: list[NotebookEvidenceRef] = []
    for silver_name, gold_name, notebook_key, state in _lineage_pairs():
        notebook_ref, digest = _NOTEBOOKS[notebook_key]
        refs.append(NotebookEvidenceRef(
            notebook_ref=notebook_ref,
            notebook_digest=digest,
            input_object_refs=(_candidate_ref(silver_name, "silver"),),
            output_object_ref=_candidate_ref(gold_name, "gold"),
            evidence_state=state,
        ))
    return tuple(sorted(
        refs,
        key=lambda item: (
            item.output_object_ref, item.input_object_refs, item.notebook_ref
        ),
    ))


T = TypeVar("T")
_METADATA_STATES = frozenset({
    "known", "unknown", "not-captured", "excluded", "unavailable"
})


@dataclass(frozen=True)
class MetadataValue(Generic[T]):
    state: str
    value: T | None

    def __post_init__(self) -> None:
        _require(self.state in _METADATA_STATES, "invalid-metadata-state")
        if self.state != "known":
            _require(self.value is None, "metadata-value-state-conflict")

    def to_dict(self) -> dict[str, Any]:
        return {"state": self.state, "value": self.value}


def unknown_value() -> MetadataValue[Any]:
    return MetadataValue("unknown", None)


def not_captured_value() -> MetadataValue[Any]:
    return MetadataValue("not-captured", None)


@dataclass(frozen=True)
class CapturedColumn:
    ordinal: int
    name: str
    native_type: MetadataValue[str]
    nullable: MetadataValue[bool]
    length: MetadataValue[int]
    precision: MetadataValue[int]
    scale: MetadataValue[int]
    collation: MetadataValue[str]
    character_semantics: MetadataValue[str]

    def __post_init__(self) -> None:
        _require(_is_int(self.ordinal) and self.ordinal >= 1, "invalid-column-ordinal")
        _check_identifier(self.name, sql=True)
        _check_metadata_value(self.native_type, str)
        _check_metadata_value(self.nullable, bool)
        for facet in (self.length, self.precision, self.scale):
            _check_metadata_value(facet, int, allow_null=True)
            if facet.value is not None:
                _require(_is_int(facet.value) and facet.value >= 0,
                         "invalid-column-facet")
        _check_metadata_value(self.collation, str, allow_null=True)
        _check_metadata_value(self.character_semantics, str, allow_null=True)
        if self.native_type.value is not None:
            match = _NATIVE_TYPE.fullmatch(self.native_type.value)
            _require(match is not None and match.group(1).lower() in _SQL_TYPE_NAMES,
                     "invalid-native-type")
        if self.collation.value is not None:
            _require(_COLLATION.fullmatch(self.collation.value) is not None
                     and _SENSITIVE_MARKERS.search(self.collation.value) is None,
                     "invalid-collation")
        if self.character_semantics.value is not None:
            _require(self.character_semantics.value in _CHARACTER_SEMANTICS,
                     "invalid-character-semantics")

    def to_dict(self) -> dict[str, Any]:
        return {
            "ordinal": self.ordinal,
            "name": self.name,
            "native_type": self.native_type.to_dict(),
            "nullable": self.nullable.to_dict(),
            "length": self.length.to_dict(),
            "precision": self.precision.to_dict(),
            "scale": self.scale.to_dict(),
            "collation": self.collation.to_dict(),
            "character_semantics": self.character_semantics.to_dict(),
        }


def _check_metadata_value(
    item: MetadataValue[Any], expected_type: type, *, allow_null: bool = False
) -> None:
    _require(isinstance(item, MetadataValue), "invalid-metadata-value")
    if item.state == "known" and item.value is not None:
        if expected_type is int:
            _require(_is_int(item.value), "invalid-metadata-value")
        elif expected_type is bool:
            _require(type(item.value) is bool, "invalid-metadata-value")
        else:
            _require(type(item.value) is expected_type, "invalid-metadata-value")
            if expected_type is str:
                _require(1 <= len(item.value) <= 128 and bool(item.value.strip())
                         and _SENSITIVE_MARKERS.search(item.value) is None,
                         "invalid-metadata-value")
    elif item.state == "known":
        _require(allow_null, "known-metadata-value-required")


@dataclass(frozen=True)
class SourceKeyFact:
    constraint_ref: MetadataValue[str]
    columns: tuple[str, ...]
    declaration_state: str

    def __post_init__(self) -> None:
        _check_metadata_value(self.constraint_ref, str, allow_null=True)
        if self.constraint_ref.value is not None:
            _check_identifier(self.constraint_ref.value)
        _check_column_list(self.columns, max_count=64)
        _require(self.declaration_state in {
            "declared", "unknown", "not-captured", "unavailable"
        }, "invalid-constraint-state")
        if self.declaration_state == "declared":
            _require(bool(self.columns), "invalid-constraint-columns")
        else:
            _require(not self.columns, "undeclared-constraint-has-columns")

    def to_dict(self) -> dict[str, Any]:
        return {
            "constraint_ref": self.constraint_ref.to_dict(),
            "columns": list(self.columns),
            "declaration_state": self.declaration_state,
        }


@dataclass(frozen=True)
class SourceForeignKeyFact:
    constraint_ref: MetadataValue[str]
    source_object_ref: str
    source_columns: tuple[str, ...]
    target_object_ref: str
    target_columns: tuple[str, ...]
    declaration_state: str

    def __post_init__(self) -> None:
        _check_metadata_value(self.constraint_ref, str, allow_null=True)
        if self.constraint_ref.value is not None:
            _check_identifier(self.constraint_ref.value)
        _check_identifier(self.source_object_ref)
        _check_identifier(self.target_object_ref)
        _check_column_list(self.source_columns, max_count=64)
        _check_column_list(self.target_columns, max_count=64)
        _require(self.declaration_state in {
            "declared", "unknown", "not-captured", "unavailable"
        }, "invalid-constraint-state")
        if self.declaration_state == "declared":
            _require(bool(self.source_columns)
                     and len(self.source_columns) == len(self.target_columns),
                     "invalid-foreign-key-columns")
        else:
            _require(not self.source_columns and not self.target_columns,
                     "undeclared-constraint-has-columns")

    def to_dict(self) -> dict[str, Any]:
        return {
            "constraint_ref": self.constraint_ref.to_dict(),
            "source_object_ref": self.source_object_ref,
            "source_columns": list(self.source_columns),
            "target_object_ref": self.target_object_ref,
            "target_columns": list(self.target_columns),
            "declaration_state": self.declaration_state,
        }


def _check_column_list(columns: tuple[str, ...], *, max_count: int) -> None:
    _require(type(columns) is tuple and len(columns) <= max_count,
             "invalid-constraint-columns")
    for name in columns:
        _check_identifier(name, sql=True)
        _require(name.casefold() not in _CREDENTIAL_COLUMNS,
                 "credential-member-must-be-filtered")
    _require(len(columns) == len(set(columns)), "duplicate-constraint-column")


@dataclass(frozen=True)
class FixedGap:
    code: str
    member_path: str

    _CODES: ClassVar[frozenset[str]] = frozenset({
        "object-kind-unavailable",
        "column-facet-unavailable",
        "primary-key-capture-incomplete",
        "foreign-key-capture-incomplete",
        "notebook-lineage-unresolved",
        "capture-incomplete",
        "source-metadata-not-captured",
    })

    def __post_init__(self) -> None:
        _require(self.code in self._CODES, "invalid-gap-code")
        _require(type(self.member_path) is str
                 and len(self.member_path) <= 256
                 and re.fullmatch(r"[A-Za-z0-9_.:/-]*", self.member_path) is not None
                 and _SENSITIVE_MARKERS.search(self.member_path) is None,
                 "invalid-gap-path")

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "member_path": self.member_path}


@dataclass(frozen=True)
class CapturedObject:
    source_ref: str
    object_ref: str
    schema_name: str
    object_name: str
    object_kind: MetadataValue[str]
    layer: str
    admission: str
    completeness: str
    columns: tuple[CapturedColumn, ...]
    primary_keys: tuple[SourceKeyFact, ...]
    primary_key_capture_state: str
    foreign_keys: tuple[SourceForeignKeyFact, ...]
    foreign_key_capture_state: str
    exclusion_policy: tuple[str, ...]
    gaps: tuple[FixedGap, ...]

    def __post_init__(self) -> None:
        _check_identifier(self.source_ref)
        _check_identifier(self.schema_name, sql=True)
        _check_identifier(self.object_name, sql=True)
        _check_identifier(self.object_ref)
        _check_metadata_value(self.object_kind, str)
        if self.object_kind.value is not None:
            _require(self.object_kind.value in {
                "TABLE", "table", "BASE TABLE", "base table", "VIEW", "view"
            }, "invalid-object-kind")
        _require(self.layer in {"saleslt-mirror", "silver", "gold"},
                 "invalid-candidate-layer")
        _require(self.admission in {"admitted", "unresolved", "excluded"},
                 "invalid-admission-state")
        _require(self.completeness in {"complete", "partial", "unavailable"},
                 "invalid-capture-completeness")
        _require(type(self.columns) is tuple
                 and len(self.columns) <= MAX_COLUMNS_PER_OBJECT,
                 "invalid-capture-columns")
        ordinals = [column.ordinal for column in self.columns]
        _require(len(ordinals) == len(set(ordinals)), "duplicate-column-ordinal")
        _require(tuple(sorted(ordinals)) == tuple(ordinals),
                 "columns-not-in-source-order")
        _require(type(self.primary_keys) is tuple
                 and len(self.primary_keys) <= MAX_KEYS_PER_OBJECT,
                 "invalid-primary-keys")
        _require(self.primary_key_capture_state in {
            "complete", "partial", "unknown", "not-captured", "unavailable"
        }, "invalid-constraint-capture-state")
        _require(type(self.foreign_keys) is tuple
                 and len(self.foreign_keys) <= MAX_FOREIGN_KEYS_PER_OBJECT,
                 "invalid-foreign-keys")
        _require(self.foreign_key_capture_state in {
            "complete", "partial", "unknown", "not-captured", "unavailable"
        }, "invalid-constraint-capture-state")
        _require(self.exclusion_policy == ("credential-columns-filtered",),
                 "invalid-exclusion-policy")
        _require(type(self.gaps) is tuple and len(self.gaps) <= 100,
                 "invalid-capture-gaps")
        _require(not any(column.name.casefold() in _CREDENTIAL_COLUMNS
                         for column in self.columns),
                 "credential-column-must-be-filtered")

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_ref": self.source_ref,
            "object_ref": self.object_ref,
            "schema_name": self.schema_name,
            "object_name": self.object_name,
            "object_kind": self.object_kind.to_dict(),
            "layer": self.layer,
            "admission": self.admission,
            "completeness": self.completeness,
            "columns": [column.to_dict() for column in self.columns],
            "primary_keys": [fact.to_dict() for fact in self.primary_keys],
            "primary_key_capture_state": self.primary_key_capture_state,
            "foreign_keys": [fact.to_dict() for fact in self.foreign_keys],
            "foreign_key_capture_state": self.foreign_key_capture_state,
            "exclusion_policy": list(self.exclusion_policy),
            "gaps": [gap.to_dict() for gap in self.gaps],
        }


@dataclass(frozen=True)
class SourceCapture:
    capture_id: str
    source_ref: str
    source_scope: str
    captured_at: str
    capture_contract: str
    capture_method: str
    capture_tool_version: str
    completeness: str
    objects: tuple[CapturedObject, ...]

    def __post_init__(self) -> None:
        _require(type(self.capture_id) is str and _UUID.fullmatch(self.capture_id),
                 "invalid-capture-id")
        _require(self.source_ref in _CANDIDATES_BY_SOURCE, "unknown-source")
        _require(self.source_scope in _CANDIDATES_BY_SOURCE, "invalid-source-scope")
        _require(self.source_ref == self.source_scope, "source-scope-mismatch")
        _require(type(self.captured_at) is str
                 and _UTC_INSTANT.fullmatch(self.captured_at) is not None,
                 "invalid-capture-time")
        try:
            datetime.fromisoformat(self.captured_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise SourceCatalogError("invalid-capture-time") from exc
        _require(self.capture_contract == CAPTURE_CONTRACT,
                 "unsupported-capture-contract")
        _require(self.capture_method in {
            "supplied-metadata-import", "offline-metadata-capture"
        }, "unsupported-capture-method")
        _require(self.capture_tool_version == TOOL_VERSION,
                 "unsupported-capture-tool")
        _require(self.completeness in {"complete", "partial", "unavailable"},
                 "invalid-capture-completeness")
        _require(type(self.objects) is tuple
                 and len(self.objects) <= MAX_OBJECTS_PER_CAPTURE,
                 "invalid-capture-objects")
        refs: set[str] = set()
        allowed = {candidate.object_ref: candidate
                   for candidate in _CANDIDATES_BY_SOURCE[self.source_ref]}
        for item in self.objects:
            candidate = allowed.get(item.object_ref)
            _require(candidate is not None, "candidate-outside-allowlist")
            _require(
                item.source_ref == self.source_ref
                and item.schema_name == candidate.schema_name
                and item.object_name == candidate.object_name
                and item.layer == candidate.layer
                and item.object_ref == candidate.object_ref,
                "source-qualified-identity-mismatch",
            )
            _require(item.object_ref not in refs, "duplicate-captured-object")
            refs.add(item.object_ref)
            for fact in item.foreign_keys:
                _require(fact.source_object_ref == item.object_ref,
                         "foreign-key-source-mismatch")
                source_candidate = allowed.get(fact.source_object_ref)
                target_candidate = CANDIDATES_BY_REF.get(fact.target_object_ref)
                _require(source_candidate is not None and target_candidate is not None,
                         "foreign-key-endpoint-outside-allowlist")
                _require(source_candidate.source_ref == target_candidate.source_ref,
                         "cross-source-foreign-key")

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
            "objects": [item.to_dict() for item in self.objects],
        }


@dataclass(frozen=True)
class SourceCaptureArtifact:
    capture: SourceCapture
    canonical_bytes: bytes
    artifact_hash: str
    protected_source_bytes: bytes | None = field(default=None, repr=False, compare=False)
    protected_source_hash: str | None = None

    def __post_init__(self) -> None:
        self.verify()

    @classmethod
    def build(
        cls,
        capture: SourceCapture,
        *,
        protected_source_bytes: bytes | None = None,
    ) -> "SourceCaptureArtifact":
        payload = canonical_json_bytes(capture.to_dict())
        _require(len(payload) <= MAX_CAPTURE_BYTES, "capture-size-exceeded")
        _require(parse_source_capture(payload) == capture, "invalid-capture-shape")
        if protected_source_bytes is not None:
            _require(type(protected_source_bytes) is bytes,
                     "invalid-protected-capture-bytes")
            _require(len(protected_source_bytes) <= MAX_CAPTURE_BYTES,
                     "protected-capture-size-exceeded")
            _require(protected_source_bytes == payload,
                     "protected-capture-content-mismatch")
        protected_hash = (
            hashlib.sha256(protected_source_bytes).hexdigest()
            if protected_source_bytes is not None else None
        )
        artifact_hash = _artifact_digest(payload, protected_hash)
        return cls(
            capture,
            payload,
            artifact_hash,
            protected_source_bytes,
            protected_hash,
        )

    def verify(self) -> None:
        rebuilt = canonical_json_bytes(self.capture.to_dict())
        _require(rebuilt == self.canonical_bytes, "capture-artifact-bytes-mismatch")
        _require(len(rebuilt) <= MAX_CAPTURE_BYTES
                 and parse_source_capture(rebuilt) == self.capture,
                 "invalid-capture-shape")
        if self.protected_source_bytes is not None:
            _require(type(self.protected_source_bytes) is bytes
                     and len(self.protected_source_bytes) <= MAX_CAPTURE_BYTES,
                     "invalid-protected-capture-bytes")
            _require(self.protected_source_bytes == rebuilt,
                     "protected-capture-content-mismatch")
        actual_protected_hash = (
            hashlib.sha256(self.protected_source_bytes).hexdigest()
            if self.protected_source_bytes is not None else None
        )
        _require(actual_protected_hash == self.protected_source_hash,
                 "protected-capture-hash-mismatch")
        _require(_artifact_digest(rebuilt, actual_protected_hash) == self.artifact_hash,
                 "capture-artifact-hash-mismatch")


def _artifact_digest(canonical_bytes: bytes, protected_hash: str | None) -> str:
    envelope = canonical_json_bytes({
        "capture_sha256": hashlib.sha256(canonical_bytes).hexdigest(),
        "protected_source_sha256": protected_hash,
    })
    return hashlib.sha256(envelope).hexdigest()


def canonical_json_bytes(value: Any) -> bytes:
    try:
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise SourceCatalogError("invalid-canonical-payload") from exc
    return encoded


def parse_strict_json(data: bytes) -> Any:
    """Decode bounded UTF-8 JSON while rejecting duplicate keys and NaN/Infinity."""
    _require(type(data) is bytes and len(data) <= MAX_CAPTURE_BYTES,
             "capture-size-exceeded")

    def pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            _require(key not in result, "duplicate-json-key")
            result[key] = value
        return result

    def reject_constant(_: str) -> None:
        raise SourceCatalogError("nonfinite-json-number")

    try:
        text = data.decode("utf-8", errors="strict")
        return json.loads(
            text,
            object_pairs_hook=pairs_no_duplicates,
            parse_constant=reject_constant,
        )
    except SourceCatalogError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SourceCatalogError("invalid-json") from exc


def _strict_object(value: Any, keys: tuple[str, ...]) -> dict[str, Any]:
    _require(type(value) is dict and set(value) == set(keys),
             "invalid-capture-shape")
    return value


def _string_tuple(value: Any, *, maximum: int) -> tuple[str, ...]:
    _require(type(value) is list and len(value) <= maximum,
             "invalid-capture-list")
    _require(all(type(item) is str for item in value), "invalid-capture-list")
    return tuple(value)


def _parse_metadata(value: Any, expected_type: type, *, allow_null: bool = False
                    ) -> MetadataValue[Any]:
    item = _strict_object(value, ("state", "value"))
    result = MetadataValue(state=item["state"], value=item["value"])
    _check_metadata_value(result, expected_type, allow_null=allow_null)
    return result


def _parse_column(value: Any) -> CapturedColumn:
    item = _strict_object(value, (
        "ordinal", "name", "native_type", "nullable", "length", "precision",
        "scale", "collation", "character_semantics",
    ))
    return CapturedColumn(
        ordinal=item["ordinal"],
        name=item["name"],
        native_type=_parse_metadata(item["native_type"], str),
        nullable=_parse_metadata(item["nullable"], bool),
        length=_parse_metadata(item["length"], int, allow_null=True),
        precision=_parse_metadata(item["precision"], int, allow_null=True),
        scale=_parse_metadata(item["scale"], int, allow_null=True),
        collation=_parse_metadata(item["collation"], str, allow_null=True),
        character_semantics=_parse_metadata(
            item["character_semantics"], str, allow_null=True
        ),
    )


def _parse_key(value: Any) -> SourceKeyFact:
    item = _strict_object(value, (
        "constraint_ref", "columns", "declaration_state",
    ))
    return SourceKeyFact(
        constraint_ref=_parse_metadata(
            item["constraint_ref"], str, allow_null=True
        ),
        columns=_string_tuple(item["columns"], maximum=64),
        declaration_state=item["declaration_state"],
    )


def _parse_foreign_key(value: Any) -> SourceForeignKeyFact:
    item = _strict_object(value, (
        "constraint_ref", "source_object_ref", "source_columns",
        "target_object_ref", "target_columns", "declaration_state",
    ))
    return SourceForeignKeyFact(
        constraint_ref=_parse_metadata(
            item["constraint_ref"], str, allow_null=True
        ),
        source_object_ref=item["source_object_ref"],
        source_columns=_string_tuple(item["source_columns"], maximum=64),
        target_object_ref=item["target_object_ref"],
        target_columns=_string_tuple(item["target_columns"], maximum=64),
        declaration_state=item["declaration_state"],
    )


def _parse_gap(value: Any) -> FixedGap:
    item = _strict_object(value, ("code", "member_path"))
    return FixedGap(code=item["code"], member_path=item["member_path"])


def _parse_captured_object(value: Any) -> CapturedObject:
    item = _strict_object(value, (
        "source_ref", "object_ref", "schema_name", "object_name",
        "object_kind", "layer", "admission", "completeness", "columns",
        "primary_keys", "primary_key_capture_state", "foreign_keys",
        "foreign_key_capture_state", "exclusion_policy", "gaps",
    ))
    for field_name, maximum in (
        ("columns", MAX_COLUMNS_PER_OBJECT),
        ("primary_keys", MAX_KEYS_PER_OBJECT),
        ("foreign_keys", MAX_FOREIGN_KEYS_PER_OBJECT),
        ("exclusion_policy", 8),
        ("gaps", 100),
    ):
        _require(type(item[field_name]) is list and len(item[field_name]) <= maximum,
                 "invalid-capture-list")
    return CapturedObject(
        source_ref=item["source_ref"],
        object_ref=item["object_ref"],
        schema_name=item["schema_name"],
        object_name=item["object_name"],
        object_kind=_parse_metadata(item["object_kind"], str),
        layer=item["layer"],
        admission=item["admission"],
        completeness=item["completeness"],
        columns=tuple(_parse_column(column) for column in item["columns"]),
        primary_keys=tuple(_parse_key(key) for key in item["primary_keys"]),
        primary_key_capture_state=item["primary_key_capture_state"],
        foreign_keys=tuple(
            _parse_foreign_key(key) for key in item["foreign_keys"]
        ),
        foreign_key_capture_state=item["foreign_key_capture_state"],
        exclusion_policy=_string_tuple(item["exclusion_policy"], maximum=8),
        gaps=tuple(_parse_gap(gap) for gap in item["gaps"]),
    )


def _parse_source_capture(data: bytes) -> SourceCapture:
    item = _strict_object(parse_strict_json(data), (
        "capture_id", "source_ref", "source_scope", "captured_at",
        "capture_contract", "capture_method", "capture_tool_version",
        "completeness", "objects",
    ))
    _require(type(item["objects"]) is list
             and len(item["objects"]) <= MAX_OBJECTS_PER_CAPTURE,
             "invalid-capture-objects")
    capture = SourceCapture(
        capture_id=item["capture_id"],
        source_ref=item["source_ref"],
        source_scope=item["source_scope"],
        captured_at=item["captured_at"],
        capture_contract=item["capture_contract"],
        capture_method=item["capture_method"],
        capture_tool_version=item["capture_tool_version"],
        completeness=item["completeness"],
        objects=tuple(_parse_captured_object(value) for value in item["objects"]),
    )
    return capture


def parse_source_capture(data: bytes) -> SourceCapture:
    """Load a bounded, metadata-only descriptor without accepting extra fields."""
    try:
        return _parse_source_capture(data)
    except SourceCatalogError:
        raise
    except (TypeError, ValueError, RecursionError) as exc:
        raise SourceCatalogError("invalid-capture-shape") from exc


def restore_capture_artifact(
    canonical_bytes: bytes,
    *,
    protected_source_bytes: bytes | None = None,
) -> SourceCaptureArtifact:
    """Reconstruct and integrity-bind a persisted safe descriptor and protected blob."""
    capture = parse_source_capture(canonical_bytes)
    artifact = SourceCaptureArtifact.build(
        capture, protected_source_bytes=protected_source_bytes
    )
    _require(artifact.canonical_bytes == canonical_bytes,
             "noncanonical-capture-bytes")
    return artifact


def filter_credential_columns(
    columns: tuple[CapturedColumn, ...],
) -> tuple[tuple[CapturedColumn, ...], bool]:
    """Remove password hash/salt facets before artifact/view construction."""
    safe = tuple(column for column in columns
                 if column.name.casefold() not in _CREDENTIAL_COLUMNS)
    return safe, len(safe) != len(columns)


class ImmutableCaptureStore(Protocol):
    """Protected append-only persistence injection; no implementation is wired."""

    def append_source_capture(
        self,
        *,
        artifact_hash: str,
        canonical_bytes: bytes,
        protected_source_bytes: bytes,
        protected_source_hash: str,
    ) -> None:
        """Append new immutable evidence; never replace protected prior artifacts."""
        ...


def persist_capture(
    artifact: SourceCaptureArtifact, store: ImmutableCaptureStore
) -> None:
    """Persist only through an explicitly supplied immutable evidence store."""
    artifact.verify()
    _require(_SHA256.fullmatch(artifact.artifact_hash) is not None,
             "invalid-artifact-hash")
    _require(artifact.protected_source_bytes is not None
             and artifact.protected_source_hash is not None,
             "protected-capture-bytes-required")
    store.append_source_capture(
        artifact_hash=artifact.artifact_hash,
        canonical_bytes=artifact.canonical_bytes,
        protected_source_bytes=artifact.protected_source_bytes,
        protected_source_hash=artifact.protected_source_hash,
    )


@dataclass(frozen=True)
class CandidateLineage:
    source_object_ref: str
    output_object_ref: str
    relation_kind: str
    evidence: NotebookEvidenceRef
    completeness: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_object_ref": self.source_object_ref,
            "output_object_ref": self.output_object_ref,
            "relation_kind": self.relation_kind,
            "evidence": self.evidence.to_dict(),
            "completeness": self.completeness,
        }


@dataclass(frozen=True)
class CatalogObjectMapping:
    source_ref: str
    object_ref: str
    layer: str
    admission: str
    catalog_definition_id: str | None
    capture_id: str | None
    artifact_hash: str | None
    columns: tuple[CapturedColumn, ...]
    source_keys: tuple[SourceKeyFact, ...]
    source_foreign_keys: tuple[SourceForeignKeyFact, ...]
    lineage: tuple[CandidateLineage, ...]
    completeness: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_ref": self.source_ref,
            "object_ref": self.object_ref,
            "layer": self.layer,
            "admission": self.admission,
            "catalog_definition_id": self.catalog_definition_id,
            "capture_id": self.capture_id,
            "artifact_hash": self.artifact_hash,
            "columns": [column.to_dict() for column in self.columns],
            "ontology_properties": [],
            "source_keys": [key.to_dict() for key in self.source_keys],
            "source_foreign_keys": [key.to_dict() for key in self.source_foreign_keys],
            "lineage": [item.to_dict() for item in self.lineage],
            "completeness": self.completeness,
        }


def _object_is_mappable(item: CapturedObject) -> bool:
    if (
        item.admission != "admitted"
        or item.completeness != "complete"
        or item.object_kind.state != "known"
        or not item.columns
        or item.primary_key_capture_state != "complete"
        or item.foreign_key_capture_state != "complete"
    ):
        return False
    for column in item.columns:
        if column.native_type.state != "known" or column.nullable.state != "known":
            return False
        if any(facet.state != "known" for facet in (
            column.length, column.precision, column.scale,
            column.collation, column.character_semantics,
        )):
            return False
    column_names = {column.name for column in item.columns}
    for key in item.primary_keys:
        if key.declaration_state != "declared" or not set(key.columns) <= column_names:
            return False
    for foreign_key in item.foreign_keys:
        if foreign_key.declaration_state != "declared":
            return False
        if not set(foreign_key.source_columns) <= column_names:
            return False
    return True


def _foreign_key_targets_are_mappable(
    item: CapturedObject,
    objects: dict[str, tuple[SourceCaptureArtifact, CapturedObject]],
    admitted_refs: set[str],
) -> bool:
    """Resolve each target against effectively admitted captured PK evidence."""
    for foreign_key in item.foreign_keys:
        if foreign_key.target_object_ref not in admitted_refs:
            return False
        target_entry = objects.get(foreign_key.target_object_ref)
        if target_entry is None:
            return False
        artifact, target = target_entry
        if (
            artifact.protected_source_bytes is None
            or artifact.capture.completeness != "complete"
            or target.source_ref != item.source_ref
            or target.admission != "admitted"
            or target.completeness != "complete"
            or target.primary_key_capture_state != "complete"
        ):
            return False
        target_columns = {column.name for column in target.columns}
        if not set(foreign_key.target_columns) <= target_columns:
            return False
        if not any(
            key.declaration_state == "declared"
            and key.columns == foreign_key.target_columns
            for key in target.primary_keys
        ):
            return False
    return True


def build_catalog_mapping(
    artifacts: tuple[SourceCaptureArtifact, ...],
) -> tuple[CatalogObjectMapping, ...]:
    """Build stable candidate projections; never infer ontology properties/edges."""
    _require(type(artifacts) is tuple, "invalid-capture-artifacts")
    objects: dict[str, tuple[SourceCaptureArtifact, CapturedObject]] = {}
    for artifact in artifacts:
        artifact.verify()
        for captured in artifact.capture.objects:
            _require(captured.object_ref not in objects, "duplicate-capture-identity")
            objects[captured.object_ref] = (artifact, captured)

    evidence_by_pair: dict[tuple[str, str], list[NotebookEvidenceRef]] = {}
    for evidence in verified_notebook_lineage():
        source_ref = evidence.input_object_refs[0]
        evidence_by_pair.setdefault(
            (source_ref, evidence.output_object_ref), []
        ).append(evidence)

    verified_lineage_sources = {
        source_ref
        for (source_ref, _), refs in evidence_by_pair.items()
        if any(evidence.evidence_state == "verified" for evidence in refs)
    }
    admitted_refs = {
        ref
        for ref, (artifact, captured) in objects.items()
        if (
            artifact.protected_source_bytes is not None
            and artifact.capture.completeness == "complete"
            and _object_is_mappable(captured)
            and (captured.layer != "silver" or ref in verified_lineage_sources)
        )
    }
    # A monotone fixed point makes the outcome independent of object order:
    # invalid target chains propagate and mutually valid FK cycles remain valid.
    while True:
        retained = {
            ref for ref in admitted_refs
            if _foreign_key_targets_are_mappable(objects[ref][1], objects, admitted_refs)
        }
        if retained == admitted_refs:
            break
        admitted_refs = retained

    results: list[CatalogObjectMapping] = []
    for candidate in sorted(_CANDIDATES, key=lambda item: item.object_ref):
        stored = objects.get(candidate.object_ref)
        artifact, captured = stored if stored is not None else (None, None)
        lineages: list[CandidateLineage] = []
        for (source_ref, output_ref), refs in evidence_by_pair.items():
            if source_ref == candidate.object_ref or output_ref == candidate.object_ref:
                for evidence in refs:
                    lineages.append(CandidateLineage(
                        source_object_ref=source_ref,
                        output_object_ref=output_ref,
                        relation_kind="notebook-derived-from",
                        evidence=evidence,
                        completeness=(
                            "complete" if evidence.evidence_state == "verified"
                            else "partial"
                        ),
                    ))

        admitted = candidate.object_ref in admitted_refs
        completeness = captured.completeness if captured is not None else "unavailable"
        results.append(CatalogObjectMapping(
            source_ref=candidate.source_ref,
            object_ref=candidate.object_ref,
            layer=candidate.layer,
            admission=(
                "admitted" if admitted else
                "excluded" if captured is not None and captured.admission == "excluded"
                else "unresolved"
            ),
            catalog_definition_id=None,
            capture_id=artifact.capture.capture_id if artifact is not None else None,
            artifact_hash=artifact.artifact_hash if artifact is not None else None,
            columns=captured.columns if captured is not None else (),
            source_keys=captured.primary_keys if captured is not None else (),
            source_foreign_keys=captured.foreign_keys if captured is not None else (),
            lineage=tuple(sorted(
                lineages,
                key=lambda item: (
                    item.output_object_ref, item.source_object_ref,
                    item.evidence.notebook_ref,
                ),
            )),
            completeness=completeness,
        ))
    return tuple(results)


@dataclass(frozen=True)
class MetadataImportReceipt:
    """Non-committing import intent/result metadata; no SQL writer is supplied."""

    request_id: str
    expected_store_generation: str
    expected_revision: int
    capture_hashes: tuple[str, ...]
    outcome: str
    resulting_revision: int | None
    change_seq: int | None
    mutation_receipt_ref: str | None

    def __post_init__(self) -> None:
        _require(type(self.request_id) is str and _UUID.fullmatch(self.request_id),
                 "invalid-request-id")
        _require(type(self.expected_store_generation) is str
                 and _UUID.fullmatch(self.expected_store_generation),
                 "invalid-store-generation")
        _require(_is_int(self.expected_revision) and self.expected_revision >= 1,
                 "invalid-expected-revision")
        _require(type(self.capture_hashes) is tuple
                 and 1 <= len(self.capture_hashes) <= 16,
                 "invalid-capture-hashes")
        _require(all(type(value) is str and _SHA256.fullmatch(value)
                     for value in self.capture_hashes),
                 "invalid-capture-hashes")
        _require(self.outcome in {"committed", "rejected", "unknown"},
                 "invalid-import-outcome")
        if self.outcome == "committed":
            _require(
                _is_int(self.resulting_revision)
                and self.resulting_revision > self.expected_revision
                and _is_int(self.change_seq)
                and self.change_seq > 0
                and self.mutation_receipt_ref is not None,
                "incomplete-committed-receipt",
            )
        else:
            _require(self.resulting_revision is None and self.change_seq is None
                     and self.mutation_receipt_ref is None,
                     "uncommitted-receipt-has-commit-fields")


def reject_unwired_import_writer() -> None:
    """Fail closed: the legacy SQL repository remains disabled and unchanged."""
    raise SourceCatalogError("metadata-import-writer-disabled")


def candidate_inventory() -> tuple[Candidate, ...]:
    """Return the closed source-qualified candidate registry in stable order."""
    return tuple(sorted(_CANDIDATES, key=lambda item: item.object_ref))


def candidate_refs_for_scope(source_scope: str) -> tuple[str, ...]:
    _require(source_scope in _CANDIDATES_BY_SOURCE, "invalid-source-scope")
    return tuple(sorted(
        candidate.object_ref for candidate in _CANDIDATES_BY_SOURCE[source_scope]
    ))


def validate_candidate_refs(source_scope: str, refs: tuple[str, ...]) -> None:
    """Validate a request-side narrowing only; never expand a protected allowlist."""
    allowed = set(candidate_refs_for_scope(source_scope))
    _require(type(refs) is tuple and 1 <= len(refs) <= len(allowed),
             "invalid-candidate-refs")
    _require(len(refs) == len(set(refs)), "duplicate-candidate-ref")
    _require(all(ref in allowed for ref in refs), "candidate-outside-allowlist")
