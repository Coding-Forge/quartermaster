"""Reconcile supplied synthetic fixture evidence; never read or write a target.

``reconcile(catalog, evidence)`` accepts in-memory JSON objects in the shape of
the tracked supply-chain catalog and evidence fixture. It returns detached JSON
objects, not operational records or an import plan. The caller is responsible
for supplying only the approved synthetic fixture; no source is discovered.
Row numbers are zero-based fixture positions, not source-system identifiers.
"""

from copy import deepcopy
import re
from typing import Any, TypedDict

from contracts.validate import validate_catalog


class CandidateReport(TypedDict):
    """Candidate values and row-level diagnostics, never target-state results."""

    mode: str
    source: dict[str, Any]
    entities: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    duplicates: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]
    orphans: list[dict[str, Any]]
    issues: list[dict[str, Any]]
    history: str
    completeness: str


_OBJECT = ("quartermaster-gold", "dbo", "qm_gold_exposure_evidence")
_ENTITY = {
    "supplier": ("supplier-id", {"supplier-id": "SupplierId"}),
    "part": ("part-number", {"part-number": "PartNumber", "sole-source": "SoleSource"}),
    "program": ("program-id", {"program-id": "ProgramId"}),
}
_RELATIONSHIP = {
    "supplies": ("supplier", "part", {}),
    "requires": ("program", "part", {"bom-id": "BOMId", "bom-quantity": "BOMQuantity"}),
}
_PATTERNS = {
    "SupplierId": r"DEMO-SUP-[0-9]{3,8}",
    "PartNumber": r"DEMO-PART-[0-9]{3,8}",
    "ProgramId": r"DEMO-PROG-[0-9]{3,8}",
    "BOMId": r"DEMO-BOM-[0-9]{3,8}",
}
_ROW_COLUMNS = frozenset({
    *_PATTERNS, "BOMQuantity", "SoleSource", "AsOfDate", "DatasetVersion",
    "CalculationVersion", "IsSynthetic", "ScheduleImpactCalculated",
})
_PROVENANCE_COLUMNS = frozenset({
    "AsOfDate", "DatasetVersion", "CalculationVersion", "IsSynthetic",
    "ScheduleImpactCalculated",
})
_MAX_ROW_KEYS = 64
_MAX_FIELD_NAME_LENGTH = 64
_MAX_DIAGNOSTICS = 64


def _binding(definition: dict) -> tuple:
    binding = definition["binding"]
    return tuple(binding[key] for key in ("source_id", "object_schema", "object_name"))


def _plan(catalog: dict) -> tuple[dict, dict, dict]:
    # The common validator checks schema, references, key completeness and
    # governance. Do not include validation exception messages: they may
    # contain caller-supplied values.
    try:
        validate_catalog(catalog)
        sources = {item["id"]: item for item in catalog["sources"]}
        entities = {item["id"]: item for item in catalog["entity_types"]}
        relationships = {item["id"]: item for item in catalog["relationship_types"]}
        if set(sources) != {_OBJECT[0]} or set(entities) != set(_ENTITY):
            raise ValueError
        if set(relationships) != set(_RELATIONSHIP):
            raise ValueError
        source = sources[_OBJECT[0]]
        if (source["snapshot"]["column"] != "AsOfDate"
                or source["calculation_version"] != "direct-dependency-v1"):
            raise ValueError
        for name, (key, mapping) in _ENTITY.items():
            item = entities[name]
            expected_types = {prop: ("boolean" if prop == "sole-source" else "string")
                              for prop in mapping}
            actual_types = {p["id"]: p["data_type"] for p in item["properties"]
                            if not p["nullable"]}
            if (item["key"] != [key] or _binding(item) != _OBJECT
                    or item["binding"]["property_columns"] != mapping
                    or actual_types != expected_types):
                raise ValueError
        for name, (src, dst, mapping) in _RELATIONSHIP.items():
            item = relationships[name]
            expected_types = {prop: ("integer" if prop == "bom-quantity" else "string")
                              for prop in mapping}
            actual_types = {p["id"]: p["data_type"] for p in item["properties"]
                            if not p["nullable"]}
            if (_binding(item) != _OBJECT or item["binding"]["property_columns"] != mapping
                    or actual_types != expected_types):
                raise ValueError
            for direction, entity_id in (("source", src), ("target", dst)):
                key, columns = _ENTITY[entity_id]
                endpoint = item[direction]
                if (endpoint["entity_type_id"] != entity_id
                        or endpoint["key_columns"] != {key: columns[key]}):
                    raise ValueError
        return source, entities, relationships
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError("Invalid or unsupported synthetic catalog contract.") from None


def _valid_cell(column: str, value: Any, source: dict) -> bool:
    if column in _PATTERNS:
        return type(value) is str and re.fullmatch(_PATTERNS[column], value, re.ASCII) is not None
    if column == "BOMQuantity":
        return type(value) is int and value > 0
    if column == "SoleSource":
        return type(value) is bool
    if column == "AsOfDate":
        return type(value) is str and value == source["snapshot"]["value"]
    if column == "DatasetVersion":
        return type(value) is str and value == source["dataset_version"]
    if column == "CalculationVersion":
        return type(value) is str and value == source["calculation_version"]
    if column == "IsSynthetic":
        return value is True
    if column == "ScheduleImpactCalculated":
        return value is False
    return False


def _collapse(records: list[dict], kind: str, duplicates: list, conflicts: list) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for record in records:
        groups.setdefault(record["_identity"], []).append(record)
    result = []
    for identity, group in groups.items():
        variants: list[list[dict]] = []
        for record in group:
            for variant in variants:
                if record["properties"] == variant[0]["properties"]:
                    variant.append(record)
                    break
            else:
                variants.append([record])
        for variant in variants:
            if len(variant) > 1:
                duplicates.append({"kind": kind, "type": group[0]["type"],
                                   "rows": [r["_row"] for r in variant]})
        if len(variants) > 1:
            conflicts.append({"kind": kind, "type": group[0]["type"],
                              "rows": [r["_row"] for r in group]})
            continue
        first = group[0]
        result.append({**{k: deepcopy(v) for k, v in first.items()
                          if not k.startswith("_")},
                       "rows": [r["_row"] for r in group], "_identity": identity})
    return result


def reconcile(catalog: dict, evidence: dict) -> CandidateReport:
    """Project at most two supplied fixture rows using only explicit mappings.

    Invalid cells are reported without their values. Rows lacking valid
    provenance cannot contribute candidates. Partial valid projections can be
    reported, but conflicting identities and orphan relationships are withheld.
    Each row accepts at most 64 keys, each at most 64 characters. Diagnostics
    across issues, duplicates, conflicts and orphans total at most 64 entries.
    Limit failures use generic issue codes without field names or cell values
    and withhold every candidate, including candidates from other valid rows.
    No inferred joins, prior revisions, population claims or target checks occur.
    """
    source, entities, relationships = _plan(catalog)
    if (type(evidence) is not dict
            or set(evidence) != {"source_id", "object_schema", "object_name", "rows"}
            or tuple(evidence[k] for k in ("source_id", "object_schema", "object_name")) != _OBJECT
            or type(evidence["rows"]) is not list or len(evidence["rows"]) > 2
            or any(type(row) is not dict for row in evidence["rows"])):
        raise ValueError("Invalid or unsupported synthetic evidence envelope.")

    provenance = {
        "source_id": _OBJECT[0], "object_schema": _OBJECT[1], "object_name": _OBJECT[2],
        "snapshot": deepcopy(source["snapshot"]), "dataset_version": source["dataset_version"],
        "calculation_version": source["calculation_version"],
        "is_synthetic": True, "schedule_impact_calculated": False,
    }
    issues: list[dict] = []
    duplicates: list[dict] = []
    conflicts: list[dict] = []
    orphans: list[dict] = []
    report: CandidateReport = {
        "mode": "offline-synthetic-candidates", "source": provenance,
        "entities": [], "relationships": [],
        "duplicates": duplicates, "conflicts": conflicts, "orphans": orphans,
        "issues": issues, "history": "unknown; no history was supplied or examined",
        "completeness": "unknown; supplied fixture rows are not a population",
    }
    # Check size before inspecting or sorting caller keys. Never copy an
    # oversized field name into diagnostics, even a truncated version.
    for index, row in enumerate(evidence["rows"]):
        if len(row) > _MAX_ROW_KEYS:
            issues.append({"row": index, "issue": "key-limit-exceeded"})
            continue
        if any(type(column) is not str for column in row):
            raise ValueError("Invalid or unsupported synthetic evidence envelope.")
        if any(len(column) > _MAX_FIELD_NAME_LENGTH for column in row):
            issues.append({"row": index, "issue": "field-name-limit-exceeded"})
    if issues:
        report["completeness"] = "unknown; reconciliation incomplete due to key or field-name limits"
        return report

    raw_entities: list[dict] = []
    raw_relationships: list[dict] = []
    for index, row in enumerate(evidence["rows"]):
        invalid = set()
        for column in sorted(_ROW_COLUMNS):
            if column not in row:
                invalid.add(column)
                issues.append({"row": index, "field": column, "issue": "missing"})
            elif not _valid_cell(column, row[column], source):
                invalid.add(column)
                issues.append({"row": index, "field": column, "issue": "invalid"})
        for column in sorted(set(row) - _ROW_COLUMNS):
            issues.append({"row": index, "field": column, "issue": "unsupported"})
        if invalid & _PROVENANCE_COLUMNS:
            continue
        for name, (key, mapping) in _ENTITY.items():
            if invalid.intersection(mapping.values()):
                continue
            properties = {prop: row[column] for prop, column in mapping.items()}
            identity = ("entity", name, properties[key])
            raw_entities.append({"type": name, "key": {key: properties[key]},
                                 "properties": properties, "_identity": identity, "_row": index})
        for name, (src, dst, mapping) in _RELATIONSHIP.items():
            src_key, src_map = _ENTITY[src]
            dst_key, dst_map = _ENTITY[dst]
            src_col, dst_col = src_map[src_key], dst_map[dst_key]
            if invalid.intersection({src_col, dst_col}):
                orphans.append({"type": name, "row": index, "reason": "missing-or-invalid-endpoint"})
                continue
            if invalid.intersection(mapping.values()):
                continue
            src_id = ("entity", src, row[src_col])
            dst_id = ("entity", dst, row[dst_col])
            identity = ("relationship", name, src_id, dst_id)
            raw_relationships.append({
                "type": name,
                "source": {"type": src, "key": {src_key: row[src_col]}},
                "target": {"type": dst, "key": {dst_key: row[dst_col]}},
                "properties": {prop: row[column] for prop, column in mapping.items()},
                "_identity": identity, "_row": index, "_src": src_id, "_dst": dst_id,
            })

    # The existing proof treats a BOM identifier reused for different
    # dependencies as a conflict, not a basis for a join.
    bom_groups: dict[str, list[dict]] = {}
    for record in raw_relationships:
        if record["type"] == "requires":
            bom_groups.setdefault(record["properties"]["bom-id"], []).append(record)
    rejected = set()
    for group in bom_groups.values():
        if len({r["_identity"] for r in group}) > 1:
            conflicts.append({"kind": "lineage", "type": "bom-id",
                              "rows": [r["_row"] for r in group]})
            rejected.update(r["_identity"] for r in group)

    collapsed_entities = _collapse(raw_entities, "entity", duplicates, conflicts)
    entity_ids = {item["_identity"] for item in collapsed_entities}
    admitted = []
    for record in raw_relationships:
        if record["_identity"] in rejected:
            continue
        if record["_src"] not in entity_ids or record["_dst"] not in entity_ids:
            orphans.append({"type": record["type"], "row": record["_row"],
                            "reason": "endpoint-not-admitted"})
        else:
            admitted.append(record)
    collapsed_relationships = _collapse(admitted, "relationship", duplicates, conflicts)
    for item in [*collapsed_entities, *collapsed_relationships]:
        item.pop("_identity")
    # Retain a deterministic prefix in category order, reserving one slot for
    # the generic overflow marker. The row/key bounds also bound temporary
    # diagnostic storage before this aggregate cap is applied.
    diagnostics = (issues, duplicates, conflicts, orphans)
    if sum(len(items) for items in diagnostics) > _MAX_DIAGNOSTICS:
        remaining = _MAX_DIAGNOSTICS - 1
        for items in diagnostics:
            retained = min(len(items), remaining)
            del items[retained:]
            remaining -= retained
        issues.append({"issue": "diagnostic-limit-exceeded"})
        report["completeness"] = "unknown; reconciliation incomplete due to diagnostic limits"
        return report
    report["entities"] = collapsed_entities
    report["relationships"] = collapsed_relationships
    return report
