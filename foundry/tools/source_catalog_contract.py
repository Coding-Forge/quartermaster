"""Driver/SDK-free source-derived contracts; no admission or publication authority.

The existing ontology/contracts/validate.py and catalog.schema.json are the only
catalog schema/reference authority. Ship both files with this module. The extra
checks here constrain that schema to the approved, same-row Gold projection.
No fixture, connection, environment, SQL driver or cloud client is loaded.
"""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from typing import Any
from uuid import UUID


MAX_ARTIFACT_BYTES = 65536
MAX_ANSWER_BYTES = 262144
MAX_CAPTURE_BYTES = 1048576
MAX_INTEGER = 9007199254740991
MAX_EVIDENCE_ROWS = 200
MAX_PROGRAMS = 50
SNAPSHOT = "2026-12-01"
DATASET_VERSION = "quartermaster-starter-v1"
CALCULATION_VERSION = "direct-dependency-v1"
OBJECT_SCHEMA = "dbo"
OBJECT_NAME = "qm_gold_exposure_evidence"
SOURCE_COLUMNS = (
    "SupplierId", "ProgramId", "PartNumber", "BOMId", "BOMQuantity",
    "SoleSource", "AsOfDate", "DatasetVersion", "CalculationVersion",
    "IsSynthetic", "ScheduleImpactCalculated",
)
SOURCE_COLUMN_TYPES = (
    "varchar", "varchar", "varchar", "varchar", "int", "bit", "date",
    "varchar", "varchar", "bit", "bit",
)
ERROR_CODES = frozenset({
    "invalid_json", "duplicate_json_key", "size_limit", "invalid_artifact",
    "invalid_pin", "invalid_receipt", "invalid_answer", "invalid_evidence",
    "evidence_conflict", "capture_mismatch", "import_conflict",
    "storage_unavailable", "integrity_mismatch", "commit_outcome_unknown",
})


class SourceCatalogError(ValueError):
    """Only fixed codes cross a caller boundary; never propagate source errors."""

    def __init__(self, code: str):
        self.code = code if type(code) is str and code in ERROR_CODES else "storage_unavailable"
        super().__init__(self.code)


def require(condition: bool, code: str) -> None:
    if not condition:
        raise SourceCatalogError(code)


# Resolve a fixed repository/runtime resource, not a configurable plugin. This
# preserves script-oriented sibling imports without modifying global sys.path.
_validator_path = Path(__file__).resolve().parents[2] / "ontology/contracts/validate.py"
_spec = importlib.util.spec_from_file_location("_source_catalog_schema_authority", _validator_path)
if _spec is None or _spec.loader is None:
    raise SourceCatalogError("invalid_artifact")
_catalog_authority = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_catalog_authority)


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _integer(value: str) -> int:
    require(len(value) <= 17, "invalid_json")
    parsed = int(value)
    require(abs(parsed) <= MAX_INTEGER, "invalid_json")
    return parsed


def _reject_number(value: str) -> None:
    # This slice has no floating-point fields, including inside the catalog.
    raise SourceCatalogError("invalid_json")


def _bounded_tree(value: Any, *, string_limit: int, depth: int = 0,
                  budget: list[int] | None = None) -> None:
    if budget is None:
        budget = [20000]
    budget[0] -= 1
    require(depth <= 32 and budget[0] >= 0, "size_limit")
    if type(value) is str:
        try:
            require(len(value.encode("utf-8", errors="strict")) <= string_limit, "size_limit")
        except UnicodeError:
            raise SourceCatalogError("invalid_json") from None
    elif type(value) is int:
        require(abs(value) <= MAX_INTEGER, "invalid_json")
    elif value is None or type(value) is bool:
        return
    elif type(value) is dict:
        for key, child in value.items():
            require(type(key) is str, "invalid_json")
            _bounded_tree(key, string_limit=string_limit, depth=depth + 1, budget=budget)
            _bounded_tree(child, string_limit=string_limit, depth=depth + 1, budget=budget)
    elif type(value) is list:
        for child in value:
            _bounded_tree(child, string_limit=string_limit, depth=depth + 1, budget=budget)
    else:
        raise SourceCatalogError("invalid_json")


def decode_source_json(raw_bytes: bytes, *, max_bytes: int = MAX_ARTIFACT_BYTES) -> Any:
    """Strict bounded JSON. Numeric fields are integers only; no BOM or surrogates."""
    require(type(raw_bytes) is bytes and 0 < len(raw_bytes) <= max_bytes, "size_limit")
    try:
        value = json.loads(
            raw_bytes.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
            parse_int=_integer, parse_float=_reject_number, parse_constant=_reject_number,
        )
        _bounded_tree(value, string_limit=8192)
        return value
    except SourceCatalogError:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise SourceCatalogError("invalid_json") from None


def canonical_json_bytes(value: Any, *, max_bytes: int = MAX_ARTIFACT_BYTES) -> bytes:
    """Sorted compact UTF-8, literal Unicode, array order retained, no newline."""
    try:
        _bounded_tree(value, string_limit=8192)
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
        require(0 < len(encoded) <= max_bytes, "size_limit")
        return encoded
    except SourceCatalogError:
        raise
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise SourceCatalogError("invalid_json") from None


def _fields(value: Any, names: str, code: str) -> None:
    require(type(value) is dict and set(value) == set(names.split()), code)


def _hash(value: Any, code: str) -> None:
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, code)


def _positive(value: Any, code: str, maximum: int = MAX_INTEGER) -> None:
    require(type(value) is int and 1 <= value <= maximum, code)


def _catalog_field(value: Any, field: str, code: str) -> None:
    # Reuse the authority's definitions, not a copied ID/version schema.
    schema = (_catalog_authority.SCHEMA["$defs"]["id"] if field == "id"
              else _catalog_authority.SCHEMA["properties"]["catalog_version"])
    require(type(value) is str and len(value) <= 128, code)
    require(_catalog_authority.VALIDATOR.evolve(schema=schema).is_valid(value), code)


def _uuid(value: Any, code: str) -> None:
    try:
        require(type(value) is str and str(UUID(value)) == value, code)
    except (ValueError, TypeError, AttributeError):
        raise SourceCatalogError(code) from None


def _approval_ref(value: Any, code: str) -> None:
    # A recorded reference, never an assertion that this library authenticates it.
    require(type(value) is str and re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:/#@+\-]{0,255}", value,
    ) is not None, code)


def validate_artifact_identity(artifact_id: str, artifact_version: str,
                               artifact_sha256: str) -> None:
    """Validate an exact read selector without manufacturing a receipt or pin."""
    _catalog_field(artifact_id, "id", "invalid_artifact")
    _catalog_field(artifact_version, "version", "invalid_artifact")
    _hash(artifact_sha256, "invalid_artifact")


def validate_import_request_id(request_id: str) -> None:
    _uuid(request_id, "invalid_receipt")


def validate_artifact_sha256(artifact_sha256: str) -> None:
    _hash(artifact_sha256, "invalid_artifact")


def _utc(value: Any, code: str) -> None:
    require(type(value) is str and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value,
    ) is not None, code)
    try:
        require(datetime.fromisoformat(value).utcoffset() == timezone.utc.utcoffset(None), code)
    except ValueError:
        raise SourceCatalogError(code) from None


def validate_source_catalog_projection(catalog: Any) -> None:
    """Validate original schema/references, then restrict to the admitted slice.

    Names/descriptions/owner refs are not inferred here. Positive BOM quantities
    are a runtime evidence invariant, not a widened/replacement catalog schema.
    """
    code = "invalid_artifact"
    try:
        _catalog_authority.validate_catalog(catalog)
    except (ValueError, TypeError, KeyError, RecursionError):
        raise SourceCatalogError(code) from None
    governance = catalog["governance"]
    _catalog_field(catalog["catalog_version"], "version", code)
    require(governance["status"] == "draft" and all(
        governance[field] is None for field in ("reviewed_by", "reviewed_at", "published_at")
    ), code)
    require(len(catalog["sources"]) == 1, code)
    source = catalog["sources"][0]
    require(source["snapshot"] == {"column": "AsOfDate", "value": SNAPSHOT}
            and source["dataset_version"] == DATASET_VERSION
            and source["calculation_version"] == CALCULATION_VERSION, code)
    entities = {item["id"]: item for item in catalog["entity_types"]}
    relationships = {item["id"]: item for item in catalog["relationship_types"]}
    require(set(entities) == {"supplier", "part", "program"}
            and set(relationships) == {"supplies", "requires"}, code)
    expected = {
        "supplier": ({"supplier-id": ("SupplierId", "string")}, ["supplier-id"]),
        "part": ({"part-id": ("PartNumber", "string"),
                  "sole-source": ("SoleSource", "boolean")}, ["part-id"]),
        "program": ({"program-id": ("ProgramId", "string")}, ["program-id"]),
        "supplies": ({}, None),
        "requires": ({"bom-id": ("BOMId", "string"),
                      "bom-quantity": ("BOMQuantity", "integer")}, None),
    }
    for identity, item in {**entities, **relationships}.items():
        properties, key = expected[identity]
        require(item["binding"] == {
            "source_id": source["id"], "object_schema": OBJECT_SCHEMA,
            "object_name": OBJECT_NAME,
            "property_columns": {k: v[0] for k, v in properties.items()},
            "duplicate_policy": "collapse-identical-reject-conflicting",
        }, code)
        require({p["id"]: (p["data_type"], p["nullable"], p["unit"])
                 for p in item["properties"]} == {
                     k: (v[1], False, None) for k, v in properties.items()
                 }, code)
        if key is not None:
            require(item["key"] == key, code)
    for name, entity, key, column in (
        ("supplies", "supplier", "supplier-id", "SupplierId"),
        ("requires", "program", "program-id", "ProgramId"),
    ):
        item = relationships[name]
        require(item["source"] == {"entity_type_id": entity, "key_columns": {key: column}}
                and item["target"] == {"entity_type_id": "part",
                                       "key_columns": {"part-id": "PartNumber"}}
                and item["cardinality"] == {"targets_per_source": "zero-or-many",
                                           "sources_per_target": "zero-or-many"}, code)


@dataclass(frozen=True, repr=False)
class ValidatedSourceCatalogArtifact:
    """Immutable bytes; document access returns detached, mutable copies."""

    canonical_bytes: bytes
    artifact_sha256: str

    def __post_init__(self) -> None:
        encoded, digest = _validate_source_artifact_bytes(self.canonical_bytes)
        require(encoded == self.canonical_bytes and digest == self.artifact_sha256,
                "integrity_mismatch")

    def to_dict(self) -> dict[str, Any]:
        return decode_source_json(self.canonical_bytes)

    @property
    def artifact_id(self) -> str:
        return self.to_dict()["artifact_id"]

    @property
    def artifact_version(self) -> str:
        return self.to_dict()["artifact_version"]

    @property
    def catalog(self) -> dict[str, Any]:
        return self.to_dict()["catalog"]

    @property
    def provenance(self) -> dict[str, Any]:
        return self.to_dict()["provenance"]


def _validate_source_artifact_bytes(raw_bytes: bytes) -> tuple[bytes, str]:
    document = decode_source_json(raw_bytes)
    code = "invalid_artifact"
    _fields(document, "format origin artifact_id artifact_version catalog provenance", code)
    require(document["format"] == "quartermaster-source-catalog-v1"
            and document["origin"] == "source-derived", code)
    _catalog_field(document["artifact_id"], "id", code)
    _catalog_field(document["artifact_version"], "version", code)
    provenance = document["provenance"]
    _fields(provenance, "metadata_capture_sha256 source_inspection_capture_sha256 "
            "source_registry_id source_registry_revision", code)
    _hash(provenance["metadata_capture_sha256"], code)
    _hash(provenance["source_inspection_capture_sha256"], code)
    _catalog_field(provenance["source_registry_id"], "id", code)
    _positive(provenance["source_registry_revision"], code)
    validate_source_catalog_projection(document["catalog"])
    require(document["catalog"]["sources"][0]["connection_ref"]
            == provenance["source_registry_id"], code)
    # Artifact and nested catalog occupy separate namespaces; equal version
    # strings are legal and do not couple their version histories.
    encoded = canonical_json_bytes(document)
    return encoded, hashlib.sha256(encoded).hexdigest()


def validate_source_artifact(raw_bytes: bytes) -> ValidatedSourceCatalogArtifact:
    return ValidatedSourceCatalogArtifact(*_validate_source_artifact_bytes(raw_bytes))


# One representation, not a second schema/envelope implementation.
SourceCatalogArtifact = ValidatedSourceCatalogArtifact


@dataclass(frozen=True)
class SourceCatalogPin:
    artifact_id: str
    artifact_version: str
    artifact_sha256: str
    source_registry_id: str
    source_registry_revision: int
    admission_revision: int

    def __post_init__(self) -> None:
        _catalog_field(self.artifact_id, "id", "invalid_pin")
        _catalog_field(self.artifact_version, "version", "invalid_pin")
        _hash(self.artifact_sha256, "invalid_pin")
        _catalog_field(self.source_registry_id, "id", "invalid_pin")
        _positive(self.source_registry_revision, "invalid_pin")
        _positive(self.admission_revision, "invalid_pin")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def canonical_bytes(self) -> bytes:
        return canonical_json_bytes(self.to_dict())


def validate_source_pin(raw_bytes: bytes) -> SourceCatalogPin:
    value = decode_source_json(raw_bytes)
    _fields(value, "artifact_id artifact_version artifact_sha256 source_registry_id "
            "source_registry_revision admission_revision", "invalid_pin")
    return SourceCatalogPin(**value)


def match_source_pin(artifact: ValidatedSourceCatalogArtifact, pin: SourceCatalogPin) -> None:
    """Integrity only; the hosted caller must separately recheck current admission."""
    require(type(artifact) is ValidatedSourceCatalogArtifact and type(pin) is SourceCatalogPin,
            "invalid_pin")
    checked = validate_source_artifact(artifact.canonical_bytes)
    require(checked.artifact_sha256 == artifact.artifact_sha256 == pin.artifact_sha256
            and checked.artifact_id == pin.artifact_id
            and checked.artifact_version == pin.artifact_version
            and checked.provenance["source_registry_id"] == pin.source_registry_id
            and checked.provenance["source_registry_revision"] == pin.source_registry_revision,
            "invalid_pin")


def source_answer_provenance(
    artifact: ValidatedSourceCatalogArtifact, pin: SourceCatalogPin,
) -> dict[str, Any]:
    """Derive exact answer provenance; never infer publication or permission."""
    match_source_pin(artifact, pin)
    catalog, provenance = artifact.catalog, artifact.provenance
    source = catalog["sources"][0]
    return {
        "pin": pin.to_dict(), "catalog_id": catalog["catalog_id"],
        "catalog_version": catalog["catalog_version"], "catalog_status": "draft",
        "origin": "source-derived", "source_id": source["id"],
        "object_schema": OBJECT_SCHEMA, "object_name": OBJECT_NAME,
        "snapshot": source["snapshot"]["value"],
        "dataset_version": source["dataset_version"],
        "calculation_version": source["calculation_version"],
        "metadata_capture_sha256": provenance["metadata_capture_sha256"],
        "source_inspection_capture_sha256": provenance["source_inspection_capture_sha256"],
    }


@dataclass(frozen=True)
class SourceCatalogImportReceipt:
    request_id: str
    artifact_id: str
    artifact_version: str
    artifact_sha256: str
    imported_at: str
    operator_approval_ref: str
    format: str = "quartermaster-source-catalog-import-receipt-v1"

    def __post_init__(self) -> None:
        require(self.format == "quartermaster-source-catalog-import-receipt-v1", "invalid_receipt")
        _uuid(self.request_id, "invalid_receipt")
        _catalog_field(self.artifact_id, "id", "invalid_receipt")
        _catalog_field(self.artifact_version, "version", "invalid_receipt")
        _hash(self.artifact_sha256, "invalid_receipt")
        _utc(self.imported_at, "invalid_receipt")
        _approval_ref(self.operator_approval_ref, "invalid_receipt")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def canonical_bytes(self) -> bytes:
        return canonical_json_bytes(self.to_dict(), max_bytes=4096)


def validate_import_receipt(raw_bytes: bytes) -> SourceCatalogImportReceipt:
    value = decode_source_json(raw_bytes, max_bytes=4096)
    _fields(value, "format request_id artifact_id artifact_version artifact_sha256 "
            "imported_at operator_approval_ref", "invalid_receipt")
    return SourceCatalogImportReceipt(**value)


def _business_id(value: Any, kind: str, code: str) -> None:
    require(type(value) is str
            and re.fullmatch(r"DEMO-" + kind + r"-[0-9]{3,8}", value) is not None, code)


def _program_scope(scope: Any, code: str) -> None:
    require(type(scope) is list and 1 <= len(scope) <= MAX_PROGRAMS, code)
    for value in scope:
        _business_id(value, "PROG", code)
    require(scope == sorted(set(scope)), code)


def normalize_dependency_facts(facts: list[dict[str, Any]], *, supplier_id: str,
                               authorized_program_scope: list[str]) -> list[dict[str, Any]]:
    """Collapse identical projections; reject the whole batch on any grain conflict.

    Qualification is the caller's exact pin/object/snapshot/versions AND scope;
    no identity map or cache survives this call.
    """
    code = "invalid_evidence"
    _business_id(supplier_id, "SUP", code)
    _program_scope(authorized_program_scope, code)
    require(type(facts) is list and len(facts) <= MAX_EVIDENCE_ROWS, code)
    parts: dict[str, bool] = {}
    edges: dict[tuple[str, str], tuple[str, int]] = {}
    boms: dict[str, tuple[str, str, str]] = {}
    unique: dict[tuple[Any, ...], dict[str, Any]] = {}
    for fact in facts:
        _fields(fact, "supplier_id program_id part_number bom_id bom_quantity sole_source", code)
        for field, kind in (("supplier_id", "SUP"), ("program_id", "PROG"),
                            ("part_number", "PART"), ("bom_id", "BOM")):
            _business_id(fact[field], kind, code)
        require(fact["supplier_id"] == supplier_id
                and fact["program_id"] in authorized_program_scope
                and type(fact["sole_source"]) is bool, code)
        _positive(fact["bom_quantity"], code, 2147483647)
        part = fact["part_number"]
        edge = (fact["program_id"], part)
        edge_value = (fact["bom_id"], fact["bom_quantity"])
        bom_value = (supplier_id, *edge)
        require(part not in parts or parts[part] == fact["sole_source"], "evidence_conflict")
        require(edge not in edges or edges[edge] == edge_value, "evidence_conflict")
        require(fact["bom_id"] not in boms or boms[fact["bom_id"]] == bom_value,
                "evidence_conflict")
        parts[part], edges[edge], boms[fact["bom_id"]] = fact["sole_source"], edge_value, bom_value
        key = (*edge, fact["bom_id"], supplier_id, fact["bom_quantity"], fact["sole_source"])
        unique[key] = dict(fact)
    return [unique[key] for key in sorted(unique)]


def validate_source_rows(rows: list[dict[str, Any]], *, supplier_id: str,
                         authorized_program_scope: list[str]) -> list[dict[str, Any]]:
    """Validate actual DB-API rows after the hosted transport checks descriptors.

    AsOfDate must be an actual datetime.date, not a reconstructed string/datetime.
    Raw overflow is checked BEFORE collapse. No connection or read occurs here.
    """
    require(type(rows) is list and len(rows) <= MAX_EVIDENCE_ROWS, "invalid_evidence")
    facts = []
    for row in rows:
        _fields(row, " ".join(SOURCE_COLUMNS), "invalid_evidence")
        require(type(row["AsOfDate"]) is date and row["AsOfDate"].isoformat() == SNAPSHOT
                and row["DatasetVersion"] == DATASET_VERSION
                and row["CalculationVersion"] == CALCULATION_VERSION
                and row["IsSynthetic"] is True
                and row["ScheduleImpactCalculated"] is False, "invalid_evidence")
        facts.append({
            "supplier_id": row["SupplierId"], "program_id": row["ProgramId"],
            "part_number": row["PartNumber"], "bom_id": row["BOMId"],
            "bom_quantity": row["BOMQuantity"], "sole_source": row["SoleSource"],
        })
    return normalize_dependency_facts(
        facts, supplier_id=supplier_id, authorized_program_scope=authorized_program_scope,
    )


@dataclass(frozen=True, repr=False)
class SourceDependencyAnswer:
    """Validated immutable answer bytes, with detached JSON document access."""

    canonical_bytes: bytes

    def __post_init__(self) -> None:
        require(_validate_source_answer_bytes(self.canonical_bytes) == self.canonical_bytes,
                "invalid_answer")

    def to_dict(self) -> dict[str, Any]:
        return decode_source_json(self.canonical_bytes, max_bytes=MAX_ANSWER_BYTES)

    @property
    def status(self) -> str:
        return self.to_dict()["status"]


def _validate_source_answer_bytes(raw_bytes: bytes) -> bytes:
    value = decode_source_json(raw_bytes, max_bytes=MAX_ANSWER_BYTES)
    code = "invalid_answer"
    _fields(value, "format status supplier_id authorized_program_scope programs facts "
            "schedule_impact_calculated provenance limitations", code)
    require(value["format"] == "source-dependency-answer-v1"
            and value["status"] in ("answered", "no_matching_authorized_evidence")
            and value["schedule_impact_calculated"] is False, code)
    facts = normalize_dependency_facts(
        value["facts"], supplier_id=value["supplier_id"],
        authorized_program_scope=value["authorized_program_scope"],
    )
    require(value["facts"] == facts, code)
    programs = [
        {"program_id": program, "part_ids": sorted({
            fact["part_number"] for fact in facts if fact["program_id"] == program
        })}
        for program in sorted({fact["program_id"] for fact in facts})
    ]
    require(value["programs"] == programs
            and value["status"] == ("answered" if facts else "no_matching_authorized_evidence"), code)
    provenance = value["provenance"]
    _fields(provenance, "pin catalog_id catalog_version catalog_status origin source_id "
            "object_schema object_name snapshot dataset_version calculation_version "
            "metadata_capture_sha256 source_inspection_capture_sha256", code)
    validate_source_pin(canonical_json_bytes(provenance["pin"]))
    for field in ("catalog_id", "source_id"):
        _catalog_field(provenance[field], "id", code)
    _catalog_field(provenance["catalog_version"], "version", code)
    require(provenance["catalog_status"] == "draft" and provenance["origin"] == "source-derived"
            and provenance["object_schema"] == OBJECT_SCHEMA
            and provenance["object_name"] == OBJECT_NAME and provenance["snapshot"] == SNAPSHOT
            and provenance["dataset_version"] == DATASET_VERSION
            and provenance["calculation_version"] == CALCULATION_VERSION, code)
    _hash(provenance["metadata_capture_sha256"], code)
    _hash(provenance["source_inspection_capture_sha256"], code)
    limitations = value["limitations"]
    require(type(limitations) is list and 1 <= len(limitations) <= 20, code)
    require(all(type(text) is str and 1 <= len(text) <= 2000 and text.strip()
                for text in limitations), code)
    return canonical_json_bytes(value, max_bytes=MAX_ANSWER_BYTES)


def validate_source_answer(
    raw_bytes: bytes, *, artifact: ValidatedSourceCatalogArtifact | None = None,
    pin: SourceCatalogPin | None = None,
) -> SourceDependencyAnswer:
    """Validate shape/facts, optionally also bind provenance to trusted inputs.

    Standalone validation is not authentication/admission. Hosted delivery must
    supply both trusted inputs and separately recheck current admission.
    """
    answer = SourceDependencyAnswer(_validate_source_answer_bytes(raw_bytes))
    require((artifact is None) == (pin is None), "invalid_answer")
    if artifact is not None:
        require(answer.to_dict()["provenance"] == source_answer_provenance(artifact, pin),
                "invalid_answer")
    return answer
