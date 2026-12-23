"""Project pinned, retained Gold/Silver observations into incomplete fragments.

This offline transformation does not authenticate either input or produce a
catalog. In particular, observed slice keys are not physical constraints.
"""

from __future__ import annotations

from hashlib import sha256
import re
from typing import Any

import lakehouse_metadata_reader as lakehouse
from source_catalog import SourceCatalogError, canonical_json_bytes, parse_strict_json
from source_catalog_draft import SourceCatalogDraftError, _properties


class DraftProjectionError(ValueError):
    """Fixed diagnostic for an inconsistent retained draft."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise DraftProjectionError(code)


def _document(encoded: bytes, expected: str) -> dict[str, Any]:
    _require(type(encoded) is bytes and bool(encoded)
             and type(expected) is str
             and re.fullmatch(r"[0-9a-f]{64}", expected) is not None
             and sha256(encoded).hexdigest() == expected, "input-digest-mismatch")
    try:
        document = parse_strict_json(encoded)
    except SourceCatalogError:
        raise DraftProjectionError("invalid-input-document") from None
    _require(type(document) is dict, "invalid-input-document")
    return document


def _objects(items: Any, name_field: str) -> dict[str, dict[str, Any]]:
    _require(type(items) is list and len(items) == len(lakehouse.OBJECTS),
             "object-inventory-mismatch")
    result: dict[str, dict[str, Any]] = {}
    for item in items:
        _require(type(item) is dict, "object-inventory-mismatch")
        name = item.get(name_field)
        _require(type(name) is str and name in lakehouse.OBJECTS and name not in result,
                 "object-inventory-mismatch")
        result[name] = item
    _require(set(result) == set(lakehouse.OBJECTS), "object-inventory-mismatch")
    return result


def _same_json(left: Any, right: Any) -> bool:
    try:
        return canonical_json_bytes(left) == canonical_json_bytes(right)
    except SourceCatalogError:
        raise DraftProjectionError("invalid-input-document") from None


def _aggregate(item: Any, name: str, keys: list[str]) -> None:
    _require(type(item) is dict and item.get("table") == "dbo." + name
             and item.get("key_columns_in_order") == keys
             and item.get("empty_scope") is False,
             "aggregate-mismatch")
    total, versions = item.get("scoped_row_count"), item.get("versions")
    _require(type(total) is int and total > 0 and type(versions) is list
             and 1 <= len(versions) <= 16, "aggregate-mismatch")
    counts = 0
    names: set[str] = set()
    for version in versions:
        _require(type(version) is dict, "aggregate-mismatch")
        label, rows = version.get("dataset_version"), version.get("rows")
        _require(type(label) is str and bool(label) and label not in names
                 and type(rows) is int and rows > 0, "aggregate-mismatch")
        names.add(label)
        counts += rows
        for field in ("null_or_whitespace_blank_key_rows", "duplicate_nonblank_key_groups",
                      "duplicate_excess_rows"):
            _require(type(version.get(field)) is int and version[field] == 0,
                     "aggregate-mismatch")
    _require(counts == total, "aggregate-mismatch")


def project_draft(
    draft_bytes: bytes, observation_bytes: bytes, *,
    draft_sha256: str, observation_sha256: str,
) -> dict[str, Any]:
    """Return non-importable entity fragments and their retained evidence.

    Pins detect changed bytes, not source identity or approval. No files or
    services are accessed. Both inputs must be the same complete 14-object
    draft/observation pair, with successful nonempty snapshot key aggregates.
    """
    draft = _document(draft_bytes, draft_sha256)
    observations = _document(observation_bytes, observation_sha256)
    _require(draft.get("artifact_kind") == "offline-source-derived-ontology-candidate"
             and draft.get("importable") is False and draft.get("incomplete") is True
             and draft.get("relationship_types") == [], "invalid-draft")
    source = draft.get("source_observation")
    _require(type(source) is dict and source.get("sha256") == observation_sha256,
             "observation-reference-mismatch")
    metadata, aggregates = observations.get("metadata_operation"), observations.get("aggregate_operation")
    _require(type(metadata) is dict and metadata.get("success") is True
             and metadata.get("database_exact_match") is True
             and type(aggregates) is dict and aggregates.get("success") is True,
             "observation-incomplete")
    scope = aggregates.get("scope")
    _require(type(scope) is dict and scope == {"IsSynthetic": 1, "AsOfDate": "2026-12-01"}
             and type(scope["IsSynthetic"]) is int, "observation-scope-mismatch")
    entities = _objects(draft.get("entity_types"), "name")
    observed = _objects(metadata.get("objects"), "object")
    results = aggregates.get("results")
    _require(type(results) is list and len(results) == len(lakehouse.OBJECTS),
             "aggregate-inventory-mismatch")
    by_table: dict[str, dict[str, Any]] = {}
    for item in results:
        _require(type(item) is dict and type(item.get("table")) is str
                 and item["table"].startswith("dbo."), "aggregate-inventory-mismatch")
        name = item["table"][4:]
        _require(name in lakehouse.OBJECTS and name not in by_table,
                 "aggregate-inventory-mismatch")
        by_table[name] = item

    fragments = []
    entity_ids: set[str] = set()
    for name in lakehouse.OBJECTS:
        entity, obj, aggregate = entities[name], observed[name], by_table[name]
        binding = entity.get("binding_observation")
        _require(type(binding) is dict and binding.get("kind") == "table"
                 and binding.get("object_schema") == "dbo" and binding.get("object_name") == name
                 and obj.get("schema") == "dbo" and obj.get("kind") == "table",
                 "object-binding-mismatch")
        _require(type(obj.get("visible_constraint_counts")) is dict
                 and _same_json(entity.get("visible_constraint_counts"), obj["visible_constraint_counts"]),
                 "constraint-observation-mismatch")
        columns, props = obj.get("columns"), entity.get("properties")
        _require(type(columns) is list and 1 <= len(columns) <= 512
                 and type(props) is list and len(props) == len(columns), "column-mismatch")
        inputs = []
        for column, prop in zip(columns, props):
            _require(type(column) is list and len(column) == 6 and type(prop) is dict,
                     "column-mismatch")
            col_name, native_type, length, precision, scale, nullable = column
            _require(type(col_name) is str and type(native_type) is str
                     and type(length) is int and type(precision) is int and type(scale) is int
                     and type(nullable) is bool
                     and prop.get("name") == col_name and prop.get("source_column") == col_name
                     and prop.get("physical_sql_type") == native_type
                     and type(prop.get("max_length_bytes")) is int
                     and prop["max_length_bytes"] == length
                     and type(prop.get("precision")) is int and prop["precision"] == precision
                     and type(prop.get("scale")) is int and prop["scale"] == scale
                     and type(prop.get("nullable")) is bool and prop["nullable"] == nullable,
                     "column-mismatch")
            inputs.append((col_name, native_type, nullable))
        try:
            projected = _properties(inputs)
        except SourceCatalogDraftError as exc:
            raise DraftProjectionError(exc.code) from None
        _require(all(prop.get("data_type") == output["data_type"]
                     for prop, output in zip(props, projected["properties"])), "column-mismatch")
        column_to_id = {column: prop_id for prop_id, column in projected["property_columns"].items()}
        keys = entity.get("candidate_key_columns_in_order")
        _require(type(keys) is list and bool(keys)
                 and all(type(key) is str and key in column_to_id for key in keys)
                 and len(set(keys)) == len(keys), "candidate-key-invalid")
        _require(_same_json(entity.get("slice_aggregate_observation"), aggregate),
                 "aggregate-mismatch")
        _aggregate(aggregate, name, keys)
        grain, basis, notebook = entity.get("grain"), entity.get("candidate_key_basis"), entity.get("notebook_evidence")
        _require(type(grain) is str and bool(grain.strip()) and type(basis) is str
                 and bool(basis.strip()) and type(notebook) is dict, "draft-evidence-missing")
        entity_id = "source-object-" + sha256(name.encode("ascii")).hexdigest()[:24]
        _require(entity_id not in entity_ids, "entity-id-collision")
        entity_ids.add(entity_id)
        fragments.append({
            "entity": {
                "id": entity_id,
                "name": name,
                "grain": grain,
                "properties": projected["properties"],
                "binding": {
                    "object_schema": "dbo",
                    "object_name": name,
                    "property_columns": projected["property_columns"],
                },
            },
            "key_evidence": {
                "scope": dict(scope),
                "candidate_property_ids_in_order": [column_to_id[key] for key in keys],
                "basis": basis,
                "aggregate": aggregate,
                "visible_constraint_counts": obj["visible_constraint_counts"],
                "notebook_evidence": notebook,
                "limitation": (
                    "Observed synthetic snapshot and each dataset-version slice only; "
                    "not a physical constraint or a guarantee for other slices. "
                    "Uniqueness across dataset versions is not established. "
                    "Source continuity and deployed notebook identity are unverified."
                ),
            },
        })
    return {
        "format": "offline-source-entity-fragments-v1",
        "importable": False,
        "incomplete": True,
        "source_identity_verified": False,
        "draft_sha256": draft_sha256,
        "observation_sha256": observation_sha256,
        "entity_fragments": fragments,
    }
