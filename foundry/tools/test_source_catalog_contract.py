"""Driver-free trust/wire checks using only the curated observed source row."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import unittest

from source_catalog_contract import (
    SourceCatalogError, SourceCatalogPin, canonical_json_bytes, decode_source_json,
    validate_source_answer, validate_source_artifact, validate_source_pin, validate_source_rows,
)
from test_source_dependencies import captured_fact, captured_row, observation


def mock_pin():
    """Mock protected configuration, not an observed pin, grant or approval."""
    return SourceCatalogPin(
        "mock-source-artifact", "1.0.0", "a" * 64, "mock-source-registry", 1, 1,
    )


def source_artifact_document():
    """Test definitions projected from observed columns and approved same-row mappings.

    All labels, owner/policy references and version/registry IDs here are MOCK
    configuration, not source observations, publication or admission assertions.
    No operational rows are stored in the definition artifact.
    """
    obs = observation()
    row = captured_row()
    obj = obs["metadata"]["objects"][0]
    columns = {column["column_name"]: column for column in obs["metadata"]["columns"]}
    source_id = "mock-source"

    def binding(mapping):
        return {
            "source_id": source_id, "object_schema": obj["schema_name"],
            "object_name": obj["object_name"], "property_columns": mapping,
            "duplicate_policy": "collapse-identical-reject-conflicting",
        }

    def prop(identity, column):
        return {
            "id": identity, "name": column, "description": "Mock label for observed column.",
            "data_type": {"varchar": "string", "bit": "boolean", "int": "integer"}[
                columns[column]["type_name"]
            ],
            "nullable": False, "unit": None, "null_semantics": "Reject missing evidence.",
        }

    entities = []
    for identity, key, column in (
        ("supplier", "supplier-id", "SupplierId"), ("part", "part-id", "PartNumber"),
        ("program", "program-id", "ProgramId"),
    ):
        mapping = {key: column}
        if identity == "part":
            mapping["sole-source"] = "SoleSource"
        entities.append({
            "id": identity, "name": identity, "description": "Mock label for observed projection.",
            "synonyms": [], "grain": "Distinct qualified source projection.", "key": [key],
            "properties": [prop(name, field) for name, field in mapping.items()],
            "binding": binding(mapping),
        })
    relationships = []
    for identity, entity, key, column in (
        ("supplies", "supplier", "supplier-id", "SupplierId"),
        ("requires", "program", "program-id", "ProgramId"),
    ):
        mapping = {"bom-id": "BOMId", "bom-quantity": "BOMQuantity"} if identity == "requires" else {}
        relationships.append({
            "id": identity, "name": identity, "description": "Recorded same-row dependency.",
            "grain": "Distinct qualified same-row dependency.",
            "source": {"entity_type_id": entity, "key_columns": {key: column}},
            "target": {"entity_type_id": "part", "key_columns": {"part-id": "PartNumber"}},
            "cardinality": {"targets_per_source": "zero-or-many", "sources_per_target": "zero-or-many"},
            "properties": [prop(name, field) for name, field in mapping.items()],
            "binding": binding(mapping),
        })
    return {
        "format": "quartermaster-source-catalog-v1", "origin": "source-derived",
        "artifact_id": "mock-source-artifact", "artifact_version": "1.0.0",
        "catalog": {
            "schema_version": "1.0.0", "catalog_id": "mock-source-catalog",
            "catalog_version": "1.0.0", "name": "Mock label: captured dependency definitions",
            "description": "Source-derived projection with mock test configuration.",
            "is_synthetic": row["IsSynthetic"],
            "governance": {
                "status": "draft", "owner_ref": "mock-owner", "metadata_policy_ref": "mock-policy",
                "change_summary": "Mock test configuration.", "reviewed_by": None,
                "reviewed_at": None, "published_at": None,
            },
            "sources": [{
                "id": source_id, "description": "Mock label for captured source.",
                "connection_ref": "mock-source-registry", "adapter": "fabric-sql",
                "authentication": "delegated-user", "read_only": True,
                "snapshot": {"column": "AsOfDate", "value": row["AsOfDate"].isoformat()},
                "dataset_version": row["DatasetVersion"],
                "calculation_version": row["CalculationVersion"],
            }],
            "entity_types": entities, "relationship_types": relationships,
        },
        "provenance": {
            "metadata_capture_sha256": obs["captures"]["metadata"]["sha256"],
            "source_inspection_capture_sha256": obs["captures"]["inspection"]["sha256"],
            "source_registry_id": "mock-source-registry", "source_registry_revision": 1,
        },
    }


def source_answer():
    """Source-derived facts, with explicitly mocked trust/configuration metadata."""
    row = captured_row()
    captures = observation()["captures"]
    obj = observation()["metadata"]["objects"][0]
    return {
        "format": "source-dependency-answer-v1", "status": "answered",
        "supplier_id": row["SupplierId"], "authorized_program_scope": [row["ProgramId"]],
        "programs": [{"program_id": row["ProgramId"], "part_ids": [row["PartNumber"]]}],
        "facts": [captured_fact()], "schedule_impact_calculated": False,
        "provenance": {
            "pin": mock_pin().to_dict(), "catalog_id": "mock-source-catalog",
            "catalog_version": "1.0.0", "catalog_status": "draft", "origin": "source-derived",
            "source_id": "mock-source", "object_schema": obj["schema_name"],
            "object_name": obj["object_name"], "snapshot": row["AsOfDate"].isoformat(),
            "dataset_version": row["DatasetVersion"],
            "calculation_version": row["CalculationVersion"],
            "metadata_capture_sha256": captures["metadata"]["sha256"],
            "source_inspection_capture_sha256": captures["inspection"]["sha256"],
        },
        "limitations": ["Captured dependency evidence only; no schedule impact calculated."],
    }


class SourceCatalogWireTests(unittest.TestCase):
    def test_canonical_json_has_independent_byte_oracle_and_rejects_ambiguous_numbers_and_keys(self):
        value = {"z": [True, 2], "a": "é"}
        expected = b'{"a":"\xc3\xa9","z":[true,2]}'
        self.assertEqual(canonical_json_bytes(value), expected)
        self.assertEqual(
            hashlib.sha256(canonical_json_bytes(value)).digest(),
            hashlib.sha256(expected).digest(),
        )
        self.assertEqual(decode_source_json(expected), value)
        for raw in (
            b'{"admission_revision":1,"admission_revision":2}',
            b'{"n":1.0}', b'{"n":NaN}', b'{"n":9007199254740992}',
            b'\xef\xbb\xbf{}', b'{"s":"\\ud800"}',
        ):
            with self.subTest(raw=raw), self.assertRaises(SourceCatalogError):
                decode_source_json(raw)

    def test_pin_exact_fields_types_and_required_revisions(self):
        pin = mock_pin()
        self.assertEqual(validate_source_pin(pin.canonical_bytes), pin)
        for field in pin.to_dict():
            invalid = pin.to_dict()
            del invalid[field]
            with self.subTest(missing=field), self.assertRaises(SourceCatalogError):
                validate_source_pin(json.dumps(invalid).encode())
        # Trust metadata type/bound negatives; no business facts are fabricated.
        for revision in (True, 0, -1, 9007199254740992, "1"):
            for field in ("admission_revision", "source_registry_revision"):
                with self.subTest(field=field, revision=revision), self.assertRaises(SourceCatalogError):
                    replace(pin, **{field: revision})
        with self.assertRaises(SourceCatalogError):
            replace(pin, artifact_version=1)

    def test_actual_eleven_typed_values_project_exactly_and_replays_do_not_create_facts(self):
        row = captured_row()
        scope = {"supplier_id": row["SupplierId"], "authorized_program_scope": [row["ProgramId"]]}
        self.assertEqual(validate_source_rows([row], **scope), [captured_fact()])
        # Identical actual-row replay exercises dedup and pre-dedup overflow only.
        self.assertEqual(validate_source_rows([row] * 200, **scope), [captured_fact()])
        with self.assertRaises(SourceCatalogError):
            validate_source_rows([row] * 201, **scope)
        for field in row:
            missing = dict(row)
            del missing[field]
            with self.subTest(missing=field), self.assertRaises(SourceCatalogError):
                validate_source_rows([missing], **scope)

    def test_checked_answer_requires_exact_coverage_pin_and_no_match_semantics(self):
        answer = source_answer()
        checked = validate_source_answer(json.dumps(answer).encode())
        self.assertEqual(checked.to_dict(), answer)
        detached = checked.to_dict()
        detached["facts"].clear()
        self.assertEqual(checked.to_dict()["facts"], [captured_fact()])
        for path in (
            ("provenance", "pin"), ("provenance", "metadata_capture_sha256"),
            ("facts",), ("programs",), ("authorized_program_scope",),
        ):
            invalid = deepcopy(answer)
            parent = invalid
            for field in path[:-1]:
                parent = parent[field]
            del parent[path[-1]]
            with self.subTest(missing=path), self.assertRaises(SourceCatalogError):
                validate_source_answer(json.dumps(invalid).encode())
        for collection in ("facts", "programs"):
            invalid = deepcopy(answer)
            invalid[collection] = []
            with self.subTest(removed=collection), self.assertRaises(SourceCatalogError):
                validate_source_answer(json.dumps(invalid).encode())
        empty = deepcopy(answer)
        empty.update(status="no_matching_authorized_evidence", facts=[], programs=[])
        self.assertEqual(validate_source_answer(json.dumps(empty).encode()).to_dict(), empty)
        artifact = validate_source_artifact(json.dumps(source_artifact_document()).encode())
        trusted_pin = replace(mock_pin(), artifact_sha256=artifact.artifact_sha256)
        answer["provenance"]["pin"] = trusted_pin.to_dict()
        self.assertEqual(validate_source_answer(
            json.dumps(answer).encode(), artifact=artifact, pin=trusted_pin,
        ).to_dict(), answer)
        with self.assertRaises(SourceCatalogError):
            validate_source_answer(json.dumps(answer).encode(), artifact=artifact, pin=mock_pin())


if __name__ == "__main__":
    unittest.main()
