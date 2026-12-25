"""Offline evidence gate for a possible future I2 seed; never a writer.

All observations and verifiers are injected. A verifier is a trust boundary,
not an implementation of source identity, target inventory or authority. Even
an entirely satisfied synthetic assessment cannot authorize persistence,
bootstrap, source reads, publication, cleanup or preparation of draft bytes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Literal, Protocol
import re

try:
    from source_catalog import GOLD_OBJECT_NAMES, SALES_OBJECT_NAMES, SILVER_OBJECT_NAMES
except ModuleNotFoundError as exc:
    if exc.name != "source_catalog":
        raise
    from .source_catalog import GOLD_OBJECT_NAMES, SALES_OBJECT_NAMES, SILVER_OBJECT_NAMES

try:
    from source_catalog_import_intent import prepare_import_intent
except ModuleNotFoundError as exc:
    if exc.name != "source_catalog_import_intent":
        raise
    from .source_catalog_import_intent import prepare_import_intent


I2_TABLES = frozenset({
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity",
    "CatalogVersion", "CatalogRevision", "Release", "ReleaseSource",
    "RecordContract", "UseCase", "AssignmentRevision", "SourceSnapshot",
    "Dataset", "DatasetState", "IngestRun", "CalculationRun",
    "ExecutionBinding", "BindingRevision", "ManagedRecord", "RecordRevision",
    "RecordSegment", "RelationshipEndpoint", "EvidenceLink", "DatasetRecord",
    "DatasetMember", "GroupHistory", "HistoryStatus", "AuditTarget",
    "MutationReceipt",
})
PROTECTED = frozenset({"SourceCatalogArtifact", "SourceCatalogImportReceipt"})
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_EXCLUDED = frozenset({"passwordhash", "passwordsalt"})
_GAP_MEMBER_PATHS = frozenset({
    "object", "completeness", "object_kind", "columns", "primary_keys",
    "unique_keys", "foreign_keys", "constraints", "lineage",
})
MAX_DEFINITION_REPORT_ITEMS = 64
MAX_DEFINITION_REPORT_MEMBERS = 512
MAX_SOURCE_REPORT_ITEMS = 64
MAX_SOURCE_REPORT_MEMBERS = 512
MAX_CATALOG_REPORT_ENTITIES = 64
MAX_CATALOG_REPORT_RELATIONSHIPS = 64
MAX_CATALOG_REPORT_MEMBERS = 512


class SeedContractError(ValueError):
    """Fixed-code failure; no supplied evidence or exception text is exposed."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise SeedContractError(code)


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip()) and len(value) <= 512


def _hash(value: object) -> bool:
    return type(value) is str and _HASH.fullmatch(value) is not None


@dataclass(frozen=True)
class Evidence:
    """Reference to evidence inspected by the injected independent verifier.

    The reference alone proves nothing. Candidate-gap ledgers, user-supplied
    keys, notebook code and unverified captures are deliberately inadmissible
    origins for all claims.
    """

    origin: Literal["independent-observation", "approved-review"]
    reference: str
    sha256: str


class EvidenceVerifier(Protocol):
    def verify(self, claim: str, subject: object, evidence: Evidence) -> bool:
        """Verify the exact claim and subject, including scope and freshness."""
        ...


def _verify(verifier: EvidenceVerifier, claim: str, subject: object,
            evidence: Evidence, origin: str) -> None:
    _require(type(evidence) is Evidence and evidence.origin == origin
             and _text(evidence.reference) and _hash(evidence.sha256),
             "EVIDENCE_REQUIRED")
    try:
        accepted = verifier.verify(claim, subject, evidence)
    except Exception:
        raise SeedContractError("EVIDENCE_UNVERIFIED") from None
    _require(accepted is True, "EVIDENCE_UNVERIFIED")


@dataclass(frozen=True)
class SourceObject:
    """Exact deployed object and complete ordered metadata, not notebook code."""

    ref: str
    kind: Literal["saleslt", "lakehouse", "warehouse"]
    workspace: str
    deployment: str
    database: str
    schema: str
    name: str
    snapshot: str
    visibility: str
    columns: tuple[str, ...]
    primary_keys: tuple[tuple[str, ...], ...]
    unique_keys: tuple[tuple[str, ...], ...]
    # Each FK includes ordered local and target members and target key identity.
    foreign_keys: tuple[tuple[tuple[str, ...], str, str, tuple[str, ...]], ...]
    # Explicit upstream object references; empty is subject to independent review.
    upstream_refs: tuple[str, ...]
    metadata_evidence: Evidence
    identity_evidence: Evidence
    lineage_evidence: Evidence


@dataclass(frozen=True)
class Definition:
    """A complete, explicit mapping, including property and endpoint mappings."""

    kind: Literal["entity", "relationship"]
    identifier: str
    source_ref: str
    grain: str
    key: tuple[str, ...]
    property_columns: tuple[tuple[str, str], ...]
    endpoint_columns: tuple[tuple[str, str], ...]
    duplicate_rule: str
    orphan_rule: str
    semantic_evidence: Evidence


@dataclass(frozen=True)
class InventoryItem:
    name: str
    row_count: int
    schema_hash: str
    rows_hash: str


@dataclass(frozen=True)
class Baseline:
    """Complete exact target inventory, including external protected artifacts."""

    target: str
    generation: str
    physical_version: str
    format_id: str
    format_hash: str
    revisions: tuple[tuple[str, int], ...]
    tables: tuple[InventoryItem, ...]
    protected: tuple[InventoryItem, ...]
    dependencies_hash: str
    demo_draft_hash: str
    store_state_initialized: bool
    last_change: int
    last_audit_hash: str
    restore_mode: str


@dataclass(frozen=True)
class RowCheck:
    """Optional separately observed data-level results, never metadata facts."""

    source_ref: str
    row_count: int
    duplicate_count: int
    orphan_count: int
    reconciliation: str
    evidence: Evidence


@dataclass(frozen=True)
class Assessment:
    metadata_checked: bool
    row_checks: Literal["not-performed", "verified"]
    persistence: Literal["blocked"] = "blocked"


@dataclass(frozen=True)
class MetadataGap:
    code: str
    object_ref: str | None
    member_path: str


@dataclass(frozen=True)
class CandidateMetadataGapReport:
    """Unverified capture diagnostics, not an I2 seed assessment."""

    unresolved_candidates: tuple[str, ...]
    excluded_candidates: tuple[str, ...]
    gaps: tuple[MetadataGap, ...]
    capture_hashes: tuple[str, ...]
    mapping_evidence_hash: str
    source_verification: Literal["not-assessed"] = "not-assessed"
    catalog_reconciliation: Literal["not-assessed"] = "not-assessed"
    key_grain_checks: Literal["not-assessed"] = "not-assessed"
    row_checks: Literal["not-performed"] = "not-performed"
    persistence: Literal["blocked"] = "blocked"


def report_candidate_metadata_gaps(
    *,
    capture_documents: tuple[bytes, ...],
    mapping_evidence_document: bytes,
) -> CandidateMetadataGapReport:
    """Project bounded offline diagnostics without admitting a seed or source."""
    document = prepare_import_intent(
        capture_documents, mapping_evidence_document
    ).document
    candidates = document["candidate_objects"]
    provenance = document["provenance"]
    return CandidateMetadataGapReport(
        unresolved_candidates=tuple(
            item["object_ref"] for item in candidates
            if item["admission"] == "unresolved"
        ),
        excluded_candidates=tuple(
            item["object_ref"] for item in candidates
            if item["admission"] == "excluded"
        ),
        gaps=tuple(
            MetadataGap(
                gap["code"],
                gap["object_ref"],
                gap["member_path"] if (
                    gap["member_path"] in _GAP_MEMBER_PATHS
                    or gap["code"] == "notebook-lineage-not-captured"
                ) else "capture-detail-redacted",
            )
            for gap in document["gaps"]
        ),
        capture_hashes=tuple(
            capture["input_sha256"] for capture in provenance["captures"]
        ),
        mapping_evidence_hash=provenance["mapping_evidence"]["input_sha256"],
    )


@dataclass(frozen=True)
class DefinitionGap:
    index: int
    code: str


@dataclass(frozen=True)
class DefinitionGapReport:
    """Declaration-shape diagnostics, not candidate admission."""

    unresolved_candidates: tuple[int, ...]
    gaps: tuple[DefinitionGap, ...]
    source_verification: Literal["not-assessed"] = "not-assessed"
    catalog_reconciliation: Literal["not-assessed"] = "not-assessed"
    semantic_approval: Literal["not-assessed"] = "not-assessed"
    row_checks: Literal["not-performed"] = "not-performed"
    persistence: Literal["blocked"] = "blocked"


def _definition_pairs(value: object, *, required: bool, unique: bool = True) -> bool:
    return (
        type(value) is tuple
        and (bool(value) or not required)
        and all(
            type(pair) is tuple and len(pair) == 2
            and _text(pair[0]) and _text(pair[1])
            for pair in value
        )
        and (not unique or len({pair[0] for pair in value}) == len(value))
    )


def report_definition_gaps(
    *, definitions: tuple[Definition, ...],
) -> DefinitionGapReport:
    """Report basic declaration gaps without verifying or admitting candidates."""
    _require(type(definitions) is tuple and bool(definitions),
             "DEFINITION_REPORT_INPUT")
    _require(len(definitions) <= MAX_DEFINITION_REPORT_ITEMS,
             "DEFINITION_REPORT_LIMIT")
    _require(all(type(item) is Definition for item in definitions),
             "DEFINITION_REPORT_INPUT")
    gaps: list[DefinitionGap] = []
    for index, definition in enumerate(definitions):
        for members in (
            definition.key, definition.property_columns, definition.endpoint_columns,
        ):
            _require(
                type(members) is not tuple
                or len(members) <= MAX_DEFINITION_REPORT_MEMBERS,
                "DEFINITION_REPORT_LIMIT",
            )
        for mappings in (definition.property_columns, definition.endpoint_columns):
            if type(mappings) is tuple:
                _require(all(
                    type(pair) is not tuple
                    or len(pair) <= MAX_DEFINITION_REPORT_MEMBERS
                    for pair in mappings
                ), "DEFINITION_REPORT_LIMIT")
        kind_valid = type(definition.kind) is str and definition.kind in (
            "entity", "relationship"
        )
        key_valid = _names(definition.key)
        property_shape = _definition_pairs(
            definition.property_columns, required=True, unique=False
        )
        property_valid = _definition_pairs(definition.property_columns, required=True)
        if definition.kind == "entity":
            endpoint_valid = (
                type(definition.endpoint_columns) is tuple
                and not definition.endpoint_columns
            )
        else:
            endpoint_valid = _definition_pairs(
                definition.endpoint_columns, required=definition.kind == "relationship"
            )
        checks = (
            (not kind_valid or not _text(definition.identifier),
             "definition-identity-incomplete"),
            (not _text(definition.source_ref), "source-reference-incomplete"),
            (not _text(definition.grain), "grain-incomplete"),
            (not key_valid, "key-incomplete"),
            (not property_valid, "property-mapping-incomplete"),
            (not endpoint_valid, "endpoint-mapping-incomplete"),
        )
        gaps.extend(DefinitionGap(index, code) for missing, code in checks if missing)
        if key_valid and property_shape and (
            definition.kind != "relationship" or endpoint_valid
        ):
            pairs = definition.property_columns
            if definition.kind == "relationship":
                pairs += definition.endpoint_columns
            names = tuple(pair[0] for pair in pairs)
            columns = dict(pairs)
            if (
                len(set(names)) != len(names)
                or not set(definition.key) <= set(names)
                or len({columns[name] for name in definition.key}) != len(definition.key)
            ):
                gaps.append(DefinitionGap(index, "key-mapping-incomplete"))
        if not _text(definition.duplicate_rule):
            gaps.append(DefinitionGap(index, "duplicate-rule-incomplete"))
        if not _text(definition.orphan_rule):
            gaps.append(DefinitionGap(index, "orphan-rule-incomplete"))
    return DefinitionGapReport(tuple(range(len(definitions))), tuple(gaps))


def report_definition_source_gaps(
    *, definitions: tuple[Definition, ...], sources: tuple[SourceObject, ...],
) -> DefinitionGapReport:
    """Compare supplied declarations only; never verify or admit a source."""
    declarations = report_definition_gaps(definitions=definitions)
    _require(type(sources) is tuple, "SOURCE_RECONCILIATION_INPUT")
    _require(len(sources) <= MAX_SOURCE_REPORT_ITEMS, "SOURCE_RECONCILIATION_LIMIT")
    _require(
        all(type(source) is SourceObject and _text(source.ref) for source in sources),
        "SOURCE_RECONCILIATION_INPUT",
    )
    by_ref: dict[str, SourceObject] = {}
    ambiguous: set[str] = set()
    for source in sources:
        for members in (source.columns, source.primary_keys):
            _require(
                type(members) is not tuple or len(members) <= MAX_SOURCE_REPORT_MEMBERS,
                "SOURCE_RECONCILIATION_LIMIT",
            )
        if type(source.primary_keys) is tuple:
            _require(all(
                type(key) is not tuple or len(key) <= MAX_SOURCE_REPORT_MEMBERS
                for key in source.primary_keys
            ), "SOURCE_RECONCILIATION_LIMIT")
        if source.ref in by_ref:
            ambiguous.add(source.ref)
        else:
            by_ref[source.ref] = source

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if not _text(definition.source_ref):
            continue
        if definition.source_ref in ambiguous:
            gaps.append(DefinitionGap(index, "source-reference-ambiguous"))
            continue
        source = by_ref.get(definition.source_ref)
        if source is None:
            gaps.append(DefinitionGap(index, "source-reference-unresolved"))
            continue
        columns_valid = (
            _names(source.columns)
            and not any(column.casefold() in _EXCLUDED for column in source.columns)
        )
        if not columns_valid:
            gaps.append(DefinitionGap(index, "source-metadata-incomplete"))
        key_valid = (
            columns_valid
            and type(source.primary_keys) is tuple
            and len(source.primary_keys) == 1
            and _names(source.primary_keys[0])
            and set(source.primary_keys[0]) <= set(source.columns)
        )
        if not key_valid:
            gaps.append(DefinitionGap(index, "source-key-unavailable"))
        properties_valid = _definition_pairs(definition.property_columns, required=True)
        endpoints_valid = (
            definition.kind == "relationship"
            and _definition_pairs(definition.endpoint_columns, required=True)
        )
        if columns_valid and properties_valid and any(
            column not in source.columns for _, column in definition.property_columns
        ):
            gaps.append(DefinitionGap(index, "property-column-unmapped"))
        if columns_valid and endpoints_valid and any(
            column not in source.columns for _, column in definition.endpoint_columns
        ):
            gaps.append(DefinitionGap(index, "endpoint-column-unmapped"))
        if (
            key_valid and _names(definition.key) and properties_valid
            and (definition.kind != "relationship" or endpoints_valid)
        ):
            pairs = definition.property_columns
            if definition.kind == "relationship":
                pairs += definition.endpoint_columns
            names = tuple(name for name, _ in pairs)
            mapping = dict(pairs)
            if (
                len(set(names)) == len(names)
                and set(definition.key) <= set(names)
                and len({mapping[name] for name in definition.key}) == len(definition.key)
                and all(mapping[name] in source.columns for name in definition.key)
                and tuple(mapping[name] for name in definition.key) != source.primary_keys[0]
            ):
                gaps.append(DefinitionGap(index, "source-key-mismatch"))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def _catalog_record_index(
    catalog: object, field: str, limit: int,
) -> tuple[dict[str, dict], set[str]]:
    _require(type(catalog) is dict and type(catalog.get(field)) is list,
             "CATALOG_COMPARISON_INPUT")
    records = catalog[field]
    _require(len(records) <= limit, "CATALOG_COMPARISON_LIMIT")
    _require(all(type(record) is dict and _text(record.get("id")) for record in records),
             "CATALOG_COMPARISON_INPUT")
    by_id: dict[str, dict] = {}
    ambiguous: set[str] = set()
    for record in records:
        identity = record["id"]
        if identity in by_id:
            ambiguous.add(identity)
        else:
            by_id[identity] = record
    return by_id, ambiguous


def _catalog_grain_gap(definition: Definition, record: dict) -> str | None:
    grain = record.get("grain")
    if not (type(grain) is str and len(grain) <= 2000 and bool(grain.strip())):
        return "catalog-grain-unavailable"
    if _text(definition.grain) and definition.grain != grain:
        return "catalog-grain-mismatch"
    return None


def _catalog_columns_gap(
    definition: Definition, record: dict, *, required: bool,
) -> str | None:
    binding = record.get("binding")
    columns = binding.get("property_columns") if type(binding) is dict else None
    _require(type(columns) is not dict or len(columns) <= MAX_CATALOG_REPORT_MEMBERS,
             "CATALOG_COMPARISON_LIMIT")
    columns_valid = (
        type(columns) is dict and (bool(columns) or not required)
        and all(
            _text(name) and _text(column) and column.casefold() not in _EXCLUDED
            for name, column in columns.items()
        )
    )
    if not columns_valid:
        return "catalog-property-columns-unavailable"
    if (
        _definition_pairs(definition.property_columns, required=required)
        and dict(definition.property_columns) != columns
    ):
        return "catalog-property-columns-mismatch"
    return None


def report_entity_catalog_gaps(
    *, definitions: tuple[Definition, ...], catalog: dict,
) -> DefinitionGapReport:
    """Compare unvalidated entity declarations without admitting a catalog."""
    declarations = report_definition_gaps(definitions=definitions)
    by_id, ambiguous = _catalog_record_index(
        catalog, "entity_types", MAX_CATALOG_REPORT_ENTITIES
    )
    counts: dict[str, int] = {}
    for definition in definitions:
        if definition.kind == "entity" and _text(definition.identifier):
            counts[definition.identifier] = counts.get(definition.identifier, 0) + 1

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if definition.kind == "relationship":
            gaps.append(DefinitionGap(index, "catalog-relationship-unassessed"))
            continue
        if definition.kind != "entity" or not _text(definition.identifier):
            continue
        duplicate_definition = counts[definition.identifier] > 1
        if duplicate_definition:
            gaps.append(DefinitionGap(index, "definition-identity-ambiguous"))
        if definition.identifier in ambiguous:
            gaps.append(DefinitionGap(index, "catalog-entity-ambiguous"))
            continue
        entity = by_id.get(definition.identifier)
        if entity is None:
            gaps.append(DefinitionGap(index, "catalog-entity-missing"))
            continue
        if duplicate_definition:
            continue
        key = entity.get("key")
        _require(type(key) is not list or len(key) <= MAX_CATALOG_REPORT_MEMBERS,
                 "CATALOG_COMPARISON_LIMIT")
        key_valid = type(key) is list and _names(tuple(key))
        grain_gap = _catalog_grain_gap(definition, entity)
        if grain_gap:
            gaps.append(DefinitionGap(index, grain_gap))
        if not key_valid:
            gaps.append(DefinitionGap(index, "catalog-key-unavailable"))
        elif _names(definition.key) and definition.key != tuple(key):
            gaps.append(DefinitionGap(index, "catalog-key-mismatch"))
        columns_gap = _catalog_columns_gap(definition, entity, required=True)
        if columns_gap:
            gaps.append(DefinitionGap(index, columns_gap))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def report_relationship_catalog_gaps(
    *, definitions: tuple[Definition, ...], catalog: dict,
) -> DefinitionGapReport:
    """Compare unvalidated relationship declarations without resolving endpoints."""
    declarations = report_definition_gaps(definitions=definitions)
    by_id, ambiguous = _catalog_record_index(
        catalog, "relationship_types", MAX_CATALOG_REPORT_RELATIONSHIPS
    )
    counts: dict[str, int] = {}
    for definition in definitions:
        if definition.kind == "relationship" and _text(definition.identifier):
            counts[definition.identifier] = counts.get(definition.identifier, 0) + 1

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if definition.kind == "entity":
            gaps.append(DefinitionGap(index, "catalog-entity-unassessed"))
            continue
        if definition.kind != "relationship":
            continue
        gaps.extend((
            DefinitionGap(index, "catalog-relationship-endpoints-unassessed"),
            DefinitionGap(index, "catalog-relationship-key-unassessed"),
        ))
        if not _text(definition.identifier):
            continue
        duplicate_definition = counts[definition.identifier] > 1
        if duplicate_definition:
            gaps.append(DefinitionGap(index, "definition-identity-ambiguous"))
        if definition.identifier in ambiguous:
            gaps.append(DefinitionGap(index, "catalog-relationship-ambiguous"))
            continue
        relationship = by_id.get(definition.identifier)
        if relationship is None:
            gaps.append(DefinitionGap(index, "catalog-relationship-missing"))
            continue
        if duplicate_definition:
            continue
        grain_gap = _catalog_grain_gap(definition, relationship)
        if grain_gap:
            gaps.append(DefinitionGap(index, grain_gap))
        columns_gap = _catalog_columns_gap(definition, relationship, required=False)
        if columns_gap:
            gaps.append(DefinitionGap(index, columns_gap))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def report_property_catalog_gaps(
    *, definitions: tuple[Definition, ...], catalog: dict,
) -> DefinitionGapReport:
    """Compare property declarations without inferring property semantics."""
    declarations = report_definition_gaps(definitions=definitions)
    entity_by_id, entity_ambiguous = _catalog_record_index(
        catalog, "entity_types", MAX_CATALOG_REPORT_ENTITIES
    )
    relationship_by_id, relationship_ambiguous = _catalog_record_index(
        catalog, "relationship_types", MAX_CATALOG_REPORT_RELATIONSHIPS
    )
    entity_counts: dict[str, int] = {}
    relationship_counts: dict[str, int] = {}
    for definition in definitions:
        if not _text(definition.identifier):
            continue
        if definition.kind == "entity":
            entity_counts[definition.identifier] = (
                entity_counts.get(definition.identifier, 0) + 1
            )
        elif definition.kind == "relationship":
            relationship_counts[definition.identifier] = (
                relationship_counts.get(definition.identifier, 0) + 1
            )

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if not _text(definition.identifier):
            continue
        if definition.kind == "entity":
            record, ambiguous = entity_by_id, entity_ambiguous
            duplicate_definition = entity_counts[definition.identifier] > 1
        elif definition.kind == "relationship":
            record, ambiguous = relationship_by_id, relationship_ambiguous
            duplicate_definition = relationship_counts[definition.identifier] > 1
        else:
            continue
        if duplicate_definition:
            gaps.append(DefinitionGap(index, "definition-identity-ambiguous"))
        if definition.identifier in ambiguous:
            gaps.append(DefinitionGap(index, "catalog-property-record-ambiguous"))
            continue
        record = record.get(definition.identifier)
        if record is None:
            gaps.append(DefinitionGap(index, "catalog-property-record-missing"))
            continue
        if duplicate_definition:
            continue
        properties = record.get("properties")
        _require(
            type(properties) is not list
            or len(properties) <= MAX_CATALOG_REPORT_MEMBERS,
            "CATALOG_COMPARISON_LIMIT",
        )
        properties_valid = (
            type(properties) is list
            and all(type(property) is dict and _text(property.get("id"))
                    for property in properties)
        )
        if not properties_valid:
            gaps.append(DefinitionGap(index, "catalog-property-definitions-unavailable"))
            continue
        property_ids: dict[str, int] = {}
        for property in properties:
            identity = property["id"]
            property_ids[identity] = property_ids.get(identity, 0) + 1
        if any(count > 1 for count in property_ids.values()):
            gaps.append(DefinitionGap(index, "catalog-property-definitions-ambiguous"))
        definition_ids = tuple(name for name, _ in definition.property_columns)
        if (
            len(set(definition_ids)) != len(definition_ids)
            or any(name not in property_ids for name in definition_ids)
        ):
            gaps.append(DefinitionGap(index, "catalog-property-declaration-mismatch"))
        elif set(definition_ids) != set(property_ids):
            gaps.append(DefinitionGap(index, "catalog-property-declaration-mismatch"))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def report_reconciliation_rule_catalog_gaps(
    *, definitions: tuple[Definition, ...], catalog: dict,
) -> DefinitionGapReport:
    """Compare duplicate-policy declarations; orphan policy remains unassessed."""
    declarations = report_definition_gaps(definitions=definitions)
    entity_by_id, entity_ambiguous = _catalog_record_index(
        catalog, "entity_types", MAX_CATALOG_REPORT_ENTITIES
    )
    relationship_by_id, relationship_ambiguous = _catalog_record_index(
        catalog, "relationship_types", MAX_CATALOG_REPORT_RELATIONSHIPS
    )
    entity_counts: dict[str, int] = {}
    relationship_counts: dict[str, int] = {}
    for definition in definitions:
        if not _text(definition.identifier):
            continue
        if definition.kind == "entity":
            entity_counts[definition.identifier] = (
                entity_counts.get(definition.identifier, 0) + 1
            )
        elif definition.kind == "relationship":
            relationship_counts[definition.identifier] = (
                relationship_counts.get(definition.identifier, 0) + 1
            )

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if not _text(definition.identifier):
            continue
        if definition.kind == "entity":
            record, ambiguous = entity_by_id, entity_ambiguous
            duplicate_definition = entity_counts[definition.identifier] > 1
        elif definition.kind == "relationship":
            record, ambiguous = relationship_by_id, relationship_ambiguous
            duplicate_definition = relationship_counts[definition.identifier] > 1
        else:
            continue
        gaps.append(DefinitionGap(index, "catalog-orphan-rule-unassessed"))
        if duplicate_definition:
            gaps.append(DefinitionGap(index, "definition-identity-ambiguous"))
        if definition.identifier in ambiguous:
            gaps.append(DefinitionGap(index, "catalog-reconciliation-record-ambiguous"))
            continue
        record = record.get(definition.identifier)
        if record is None:
            gaps.append(DefinitionGap(index, "catalog-reconciliation-record-missing"))
            continue
        if duplicate_definition:
            continue
        binding = record.get("binding")
        policy = binding.get("duplicate_policy") if type(binding) is dict else None
        policy_valid = (
            type(policy) is str
            and len(policy) <= 2000
            and bool(policy.strip())
        )
        if not policy_valid:
            gaps.append(DefinitionGap(index, "catalog-duplicate-policy-unavailable"))
            continue
        if _text(definition.duplicate_rule) and definition.duplicate_rule != policy:
            gaps.append(DefinitionGap(index, "catalog-duplicate-policy-mismatch"))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def report_orphan_reconciliation_gaps(
    *, definitions: tuple[Definition, ...], row_checks: tuple = (),
) -> DefinitionGapReport:
    """Report supplied orphan row checks without qualifying or verifying them."""
    declarations = report_definition_gaps(definitions=definitions)
    _require(type(row_checks) is tuple, "ORPHAN_RECONCILIATION_INPUT")
    _require(len(row_checks) <= MAX_SOURCE_REPORT_ITEMS,
             "ORPHAN_RECONCILIATION_LIMIT")
    _require(all(type(check) is RowCheck for check in row_checks),
             "ORPHAN_RECONCILIATION_INPUT")

    by_source: dict[str, list[RowCheck]] = {}
    for check in row_checks:
        _require(
            _text(check.source_ref)
            and type(check.row_count) is int
            and check.row_count >= 0
            and type(check.duplicate_count) is int
            and check.duplicate_count >= 0
            and type(check.orphan_count) is int
            and check.orphan_count >= 0,
            "ORPHAN_RECONCILIATION_INPUT",
        )
        by_source.setdefault(check.source_ref, []).append(check)

    gaps_by_index: list[list[DefinitionGap]] = [[] for _ in definitions]
    for gap in declarations.gaps:
        gaps_by_index[gap.index].append(gap)
    for index, definition in enumerate(definitions):
        gaps = gaps_by_index[index]
        if definition.kind not in {"entity", "relationship"}:
            continue
        if not _text(definition.orphan_rule):
            gaps.append(DefinitionGap(index, "orphan-rule-incomplete"))
            continue
        if not _text(definition.source_ref):
            gaps.append(DefinitionGap(index, "orphan-source-reference-incomplete"))
            continue
        checks = by_source.get(definition.source_ref, ())
        if not checks:
            gaps.append(DefinitionGap(index, "orphan-row-check-not-performed"))
            continue
        if len(checks) > 1:
            gaps.append(DefinitionGap(index, "orphan-row-check-ambiguous"))
            continue
        check = checks[0]
        if not _text(check.reconciliation):
            gaps.append(DefinitionGap(index, "orphan-reconciliation-unavailable"))
        if check.orphan_count != 0:
            gaps.append(DefinitionGap(index, "orphan-count-mismatch"))
        gaps.append(DefinitionGap(index, "orphan-row-evidence-unverified"))
    return DefinitionGapReport(
        declarations.unresolved_candidates,
        tuple(gap for group in gaps_by_index for gap in group),
    )


def report_i2_p2_reconciliation_gaps(
    *,
    definitions: tuple[Definition, ...],
    catalog: dict,
    row_checks: tuple = (),
    draft_format: str = "",
) -> DefinitionGapReport:
    """Aggregate offline I2-P2 gaps without admitting or preparing I2."""
    _require(type(definitions) is tuple and len(definitions) <= MAX_DEFINITION_REPORT_ITEMS,
             "DEFINITION_REPORT_LIMIT")
    reports = (
        report_entity_catalog_gaps(definitions=definitions, catalog=catalog),
        report_relationship_catalog_gaps(definitions=definitions, catalog=catalog),
        report_property_catalog_gaps(definitions=definitions, catalog=catalog),
        report_reconciliation_rule_catalog_gaps(
            definitions=definitions, catalog=catalog
        ),
        report_orphan_reconciliation_gaps(
            definitions=definitions, row_checks=row_checks
        ),
    )
    gaps: list[DefinitionGap] = []
    seen: set[DefinitionGap] = set()
    for report in reports:
        for gap in report.gaps:
            if gap not in seen:
                seen.add(gap)
                gaps.append(gap)
    if (
        type(draft_format) is str
        and draft_format in {
            "i1-canonical-json-0.1.0",
            "0003_source_catalog_import",
            "ontology_catalog_import",
        }
    ):
        gaps.insert(0, DefinitionGap(-1, "i2-draft-format-not-i2"))
    elif not _text(draft_format):
        gaps.insert(0, DefinitionGap(-1, "i2-draft-format-unavailable"))
    return DefinitionGapReport(
        tuple(range(len(definitions))),
        tuple(gaps),
    )


def _names(values: object) -> bool:
    return (type(values) is tuple and bool(values)
            and all(_text(v) for v in values) and len(set(values)) == len(values))


def _source(source: SourceObject, verifier: EvidenceVerifier) -> None:
    _require(type(source) is SourceObject and source.kind in
             {"saleslt", "lakehouse", "warehouse"}
             and all(_text(v) for v in (source.ref, source.workspace,
                 source.deployment, source.database, source.schema, source.name,
                 source.snapshot, source.visibility))
             and _names(source.columns)
             and not any(c.casefold() in _EXCLUDED for c in source.columns),
             "SOURCE_INCOMPLETE")
    _require(
        (source.kind == "saleslt"
         and source.schema == "SalesLT" and source.name in SALES_OBJECT_NAMES)
        or (source.kind == "lakehouse"
            and source.name in (*GOLD_OBJECT_NAMES, *SILVER_OBJECT_NAMES)),
        "SOURCE_OUTSIDE_SCOPE",
    )
    cols = set(source.columns)
    _require(type(source.primary_keys) is tuple and type(source.unique_keys) is tuple
             and type(source.foreign_keys) is tuple
             and type(source.upstream_refs) is tuple
             and all(_text(ref) for ref in source.upstream_refs)
             and len(set(source.upstream_refs)) == len(source.upstream_refs),
             "SOURCE_KEYS_INCOMPLETE")
    for key in (*source.primary_keys, *source.unique_keys):
        _require(_names(key) and set(key) <= cols, "SOURCE_KEYS_INCOMPLETE")
    for fk in source.foreign_keys:
        _require(type(fk) is tuple and len(fk) == 4, "SOURCE_KEYS_INCOMPLETE")
        local, target, target_key, remote = fk
        _require(_names(local) and set(local) <= cols and _text(target)
                 and _text(target_key) and _names(remote) and len(local) == len(remote),
                 "SOURCE_KEYS_INCOMPLETE")
    # An empty constraint set is valid only if independently confirmed for this
    # exact deployed source, not merely complete in a mirror capture.
    _verify(verifier, "source-metadata", source, source.metadata_evidence,
            "independent-observation")
    _verify(verifier, "source-constraint-identity", source, source.identity_evidence,
            "independent-observation")
    _verify(verifier, "source-lineage", source, source.lineage_evidence,
            "independent-observation")


def _inventory(items: object, expected: frozenset[str]) -> bool:
    if type(items) is not tuple or len(items) != len(expected):
        return False
    if any(type(x) is not InventoryItem or not _text(x.name)
           or type(x.row_count) is not int or x.row_count < 0
           or not _hash(x.schema_hash) or not _hash(x.rows_hash) for x in items):
        return False
    return {x.name for x in items} == expected


def _baseline(value: Baseline) -> None:
    _require(type(value) is Baseline and all(_text(v) for v in (
        value.target, value.generation, value.physical_version, value.format_id))
        and _hash(value.format_hash) and _hash(value.dependencies_hash)
        and _hash(value.demo_draft_hash)
        and value.store_state_initialized is True
        and type(value.last_change) is int and value.last_change >= 0
        and _hash(value.last_audit_hash) and value.restore_mode == "normal",
        "BLOCKED_DRIFT")
    _require(_inventory(value.tables, I2_TABLES)
             and _inventory(value.protected, PROTECTED), "BLOCKED_DRIFT")
    _require(type(value.revisions) is tuple and bool(value.revisions)
             and all(type(pair) is tuple and len(pair) == 2 and _text(pair[0])
                     and type(pair[1]) is int and pair[1] >= 0
                     for pair in value.revisions)
             and len({pair[0] for pair in value.revisions}) == len(value.revisions),
             "BLOCKED_DRIFT")
    _require({"CatalogVersion", "CatalogRevision", "Release", "StoreState",
              "ChangeSet"} <= {pair[0] for pair in value.revisions}, "BLOCKED_DRIFT")


def assess_seed(
    *,
    sources: tuple[SourceObject, ...],
    definitions: tuple[Definition, ...],
    catalog: object,
    validate_catalog: Callable[[object], object],
    expected: Baseline,
    observed: Baseline,
    expected_evidence: Evidence,
    observed_evidence: Evidence,
    draft_format_evidence: Evidence,
    mapping_evidence: Evidence,
    verifier: EvidenceVerifier,
    row_checks: tuple[RowCheck, ...] = (),
) -> Assessment:
    """Assess explicit evidence only; never returns seed bytes or write permission.

    ``validate_catalog`` must be the existing catalog-schema validator, injected
    by the caller. The independent verifier must bind every claim to its entire
    supplied subject, including actual target, deployment and snapshot. Its
    acceptance is a synthetic assertion unless separately qualified.
    """
    _baseline(expected)
    _baseline(observed)
    _require(expected == observed, "BLOCKED_DRIFT")
    _verify(verifier, "approved-baseline", expected, expected_evidence, "approved-review")
    _verify(verifier, "observed-baseline", observed, observed_evidence,
            "independent-observation")
    # The existing format is not a source-derived I2 draft format; 0003 is a
    # different schema. An approval assertion cannot change that fact.
    _require(expected.format_id not in {"i1-canonical-json-0.1.0",
                                       "0003_source_catalog_import",
                                       "ontology_catalog_import"}, "DRAFT_FORMAT_UNAVAILABLE")
    _verify(verifier, "i2-source-draft-format", expected, draft_format_evidence,
            "approved-review")

    _require(type(sources) is tuple and bool(sources)
             and all(type(s) is SourceObject for s in sources)
             and len({s.ref for s in sources}) == len(sources), "SOURCE_INCOMPLETE")
    for source in sources:
        _source(source, verifier)
    by_ref = {source.ref: source for source in sources}
    for source in sources:
        _require(all(ref in by_ref and ref != source.ref for ref in source.upstream_refs),
                 "SOURCE_LINEAGE_INCOMPLETE")
        for _, target, _, remote in source.foreign_keys:
            _require(target in by_ref and set(remote) <= set(by_ref[target].columns)
                     and (source.kind, source.workspace, source.deployment, source.database)
                     == (by_ref[target].kind, by_ref[target].workspace,
                         by_ref[target].deployment, by_ref[target].database)
                     and remote in (*by_ref[target].primary_keys, *by_ref[target].unique_keys),
                     "SOURCE_KEYS_INCOMPLETE")

    _require(type(definitions) is tuple and bool(definitions)
             and all(type(d) is Definition for d in definitions), "MAPPING_INCOMPLETE")
    seen = set()
    for definition in definitions:
        _require(definition.kind in {"entity", "relationship"}
                 and _text(definition.identifier) and definition.source_ref in by_ref
                 and _text(definition.grain) and _names(definition.key)
                 and _text(definition.duplicate_rule) and _text(definition.orphan_rule),
                 "MAPPING_INCOMPLETE")
        primary_keys = by_ref[definition.source_ref].primary_keys
        _require(len(primary_keys) == 1, "SOURCE_KEYS_INCOMPLETE")
        identity = (definition.kind, definition.identifier)
        _require(identity not in seen, "MAPPING_INCOMPLETE")
        seen.add(identity)
        for pairs in (definition.property_columns, definition.endpoint_columns):
            _require(type(pairs) is tuple and all(
                type(pair) is tuple and len(pair) == 2 and _text(pair[0])
                and pair[1] in by_ref[definition.source_ref].columns for pair in pairs)
                and len({p[0] for p in pairs}) == len(pairs), "MAPPING_INCOMPLETE")
        _require(bool(definition.property_columns), "MAPPING_INCOMPLETE")
        key_pairs = definition.property_columns
        if definition.kind == "relationship":
            key_pairs += definition.endpoint_columns
        _require(len({name for name, _ in key_pairs}) == len(key_pairs),
                 "MAPPING_INCOMPLETE")
        key_columns = dict(key_pairs)
        _require(all(name in key_columns for name in definition.key)
                 and tuple(key_columns[name] for name in definition.key) == primary_keys[0],
                 "MAPPING_INCOMPLETE")
        _verify(verifier, "catalog-semantics", definition, definition.semantic_evidence,
                "approved-review")
    try:
        valid = validate_catalog(catalog)
    except Exception:
        raise SeedContractError("CATALOG_INVALID") from None
    _require(valid == catalog and isinstance(catalog, dict), "CATALOG_INVALID")
    # This check binds the supplied definitions to the validated catalog in
    # full, not merely by matching names. The verifier must examine both.
    _verify(verifier, "catalog-definition-mapping", (catalog, definitions, sources),
            mapping_evidence, "approved-review")

    _require(type(row_checks) is tuple, "ROW_CHECK_INCOMPLETE")
    if row_checks:
        _require(len(row_checks) == len(sources)
                 and all(type(r) is RowCheck for r in row_checks)
                 and {r.source_ref for r in row_checks} == set(by_ref),
                 "ROW_CHECK_INCOMPLETE")
        for row in row_checks:
            _require(all(type(n) is int and n >= 0 for n in
                         (row.row_count, row.duplicate_count, row.orphan_count))
                     and row.duplicate_count == 0 and row.orphan_count == 0
                     and _text(row.reconciliation), "ROW_CHECK_INCOMPLETE")
            _verify(verifier, "source-row-reconciliation", row, row.evidence,
                    "independent-observation")
    return Assessment(True, "verified" if row_checks else "not-performed")


@dataclass(frozen=True)
class CommitDisposition:
    outcome: Literal["UNKNOWN_COMMIT_OUTCOME"]
    retain_fence: Literal[True]
    reconciliation_required: Literal[True]
    retry_or_rebase_allowed: Literal[False]


@dataclass(frozen=True)
class MutationContractDisposition:
    """Synthetic I2-P3 mutation disposition; never grants live persistence."""

    outcome: Literal["blocked"]
    reason: str
    audit_stage: Literal["staged", "not-staged"]
    receipt_stage: Literal["staged", "not-staged"]
    authority_fence: Literal["verified", "unverified"]
    persistence: Literal["blocked"] = "blocked"
    retry_allowed: Literal[False] = False


def prepare_i2_mutation_contract(
    *,
    baseline: Baseline,
    audit_staged: bool,
    receipt_staged: bool,
    authority_fence_verified: bool,
) -> MutationContractDisposition:
    """Represent pure I2 mutation preconditions; never execute or persist."""
    _require(type(baseline) is Baseline, "I2_MUTATION_INPUT")
    _require(type(audit_staged) is bool
             and type(receipt_staged) is bool
             and type(authority_fence_verified) is bool,
             "I2_MUTATION_INPUT")
    if baseline.store_state_initialized is not True:
        reason = "i2-bootstrap-refused"
    else:
        reason = "i2-live-mutation-not-authorized"
        _baseline(baseline)
        if baseline.format_id in {
            "i1-canonical-json-0.1.0",
            "0003_source_catalog_import",
            "ontology_catalog_import",
        }:
            reason = "i2-format-unavailable"
        else:
            revisions = dict(baseline.revisions)
            required = {
                "FormatRegistry", "StoreState", "ChangeSet", "CatalogVersion",
                "CatalogRevision", "Release", "AuditTarget", "MutationReceipt",
            }
            if not required <= set(revisions):
                reason = "i2-revisions-incomplete"
            elif audit_staged is False:
                reason = "i2-audit-not-staged"
            elif receipt_staged is False:
                reason = "i2-receipt-not-staged"
            elif authority_fence_verified is False:
                reason = "i2-authority-fence-unverified"
    return MutationContractDisposition(
        outcome="blocked",
        reason=reason,
        audit_stage="staged" if audit_staged else "not-staged",
        receipt_stage="staged" if receipt_staged else "not-staged",
        authority_fence=(
            "verified" if authority_fence_verified else "unverified"
        ),
    )


@dataclass(frozen=True)
class ProtectedInventoryDisposition:
    """Synthetic I2-P4 protected-inventory disposition; no cleanup operation."""

    outcome: Literal["blocked"]
    reason: str
    inventory: Literal["exact", "blocked"]
    protected_artifacts: Literal["preserved", "unknown"]
    dependency_visibility: Literal["complete", "unknown"]
    recovery: Literal["qualified", "unqualified"]
    cleanup_allowed: Literal[False] = False
    persistence: Literal["blocked"] = "blocked"
    retry_allowed: Literal[False] = False


def prepare_i2_protected_inventory(
    *,
    baseline: Baseline,
    cleanup_requested: bool = False,
    dependency_visibility: str = "unknown",
    recovery_qualified: bool = False,
) -> ProtectedInventoryDisposition:
    """Projection for exact synthetic inventory and destructive-cleanup refusal."""
    _require(type(baseline) is Baseline, "I2_PROTECTED_INVENTORY_INPUT")
    _require(type(cleanup_requested) is bool
             and type(recovery_qualified) is bool
             and dependency_visibility in {"complete", "unknown"},
             "I2_PROTECTED_INVENTORY_INPUT")
    inventory: Literal["exact", "blocked"] = "blocked"
    protected: Literal["preserved", "unknown"] = "unknown"
    recovery: Literal["qualified", "unqualified"] = (
        "qualified" if recovery_qualified else "unqualified"
    )
    try:
        _baseline(baseline)
        if any(item.row_count != 0 for item in baseline.tables):
            raise SeedContractError("I2_PROTECTED_INVENTORY_MISMATCH")
        if any(item.row_count != 0 for item in baseline.protected):
            raise SeedContractError("I2_PROTECTED_INVENTORY_MISMATCH")
        inventory = "exact"
        protected = "preserved"
    except SeedContractError:
        return ProtectedInventoryDisposition(
            outcome="blocked",
            reason="i2-inventory-mismatch",
            inventory="blocked",
            protected_artifacts="unknown",
            dependency_visibility=(
                "complete" if dependency_visibility == "complete" else "unknown"
            ),
            recovery=recovery,
        )
    if dependency_visibility != "complete":
        reason = "i2-dependency-visibility-unknown"
    elif recovery_qualified is not True:
        reason = "i2-recovery-unqualified"
    elif cleanup_requested is False:
        reason = "i2-cleanup-not-requested"
    else:
        reason = "i2-destructive-cleanup-blocked"
    return ProtectedInventoryDisposition(
        outcome="blocked",
        reason=reason,
        inventory=inventory,
        protected_artifacts=protected,
        dependency_visibility=dependency_visibility,
        recovery=recovery,
    )


def unknown_commit_outcome() -> CommitDisposition:
    """Represent ambiguity only; never release a fence, retry or reconcile."""
    return CommitDisposition("UNKNOWN_COMMIT_OUTCOME", True, True, False)
