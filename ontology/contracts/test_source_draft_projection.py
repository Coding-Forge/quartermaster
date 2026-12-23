"""Synthetic, offline tests for retained-draft projection."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog_proposal
import source_draft_projection as projection
from test_lakehouse_metadata_reader import column, metadata


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def fixture():
    objects, entities, results = [], [], []
    for row in metadata()["columns"]:
        name, _, col_name, native, nullable, length, precision, scale, *_ = row
        extra = column(name, 2, "SyntheticB")
        columns = [[col_name, native, length, precision, scale, bool(nullable)],
                   [extra[2], extra[3], extra[5], extra[6], extra[7], True]]
        constraints = {"primary_key": 0, "unique_constraint": 0}
        aggregate = {
            "table": "dbo." + name,
            "key_columns_in_order": [col_name],
            "empty_scope": False,
            "scoped_row_count": 1,
            "versions": [{
                "dataset_version": "synthetic-v1",
                "rows": 1,
                "null_or_whitespace_blank_key_rows": 0,
                "duplicate_nonblank_key_groups": 0,
                "duplicate_excess_rows": 0,
            }],
        }
        objects.append({"object": name, "schema": "dbo", "kind": "table",
                        "columns": columns, "visible_constraint_counts": constraints})
        entities.append({
            "name": name,
            "binding_observation": {"kind": "table", "object_schema": "dbo", "object_name": name},
            "visible_constraint_counts": constraints,
            "properties": [{
                "name": col[0], "source_column": col[0], "physical_sql_type": col[1],
                "max_length_bytes": col[2], "precision": col[3], "scale": col[4],
                "nullable": col[5], "data_type": "integer",
            } for col in columns],
            "candidate_key_columns_in_order": [col_name],
            "slice_aggregate_observation": aggregate,
            "grain": "Synthetic test grain",
            "candidate_key_basis": "Synthetic test basis",
            "notebook_evidence": {"deployed_notebook_identity": "unverified"},
        })
        results.append(aggregate)
    observations = {
        "metadata_operation": {"success": True, "database_exact_match": True, "objects": objects},
        "aggregate_operation": {"success": True, "scope": {
            "IsSynthetic": 1, "AsOfDate": "2026-12-01",
        }, "results": results},
    }
    draft = {
        "artifact_kind": "offline-source-derived-ontology-candidate",
        "importable": False, "incomplete": True, "relationship_types": [],
        "source_observation": {"sha256": hashlib.sha256(encoded(observations)).hexdigest()},
        "entity_types": entities,
    }
    return draft, observations


def run(draft, observations):
    observation_bytes = encoded(observations)
    draft["source_observation"]["sha256"] = hashlib.sha256(observation_bytes).hexdigest()
    draft_bytes = encoded(draft)
    return projection.project_draft(
        draft_bytes, observation_bytes, draft_sha256=hashlib.sha256(draft_bytes).hexdigest(),
        observation_sha256=hashlib.sha256(observation_bytes).hexdigest(),
    )


class DraftProjectionTests(unittest.TestCase):
    def setUp(self):
        self.draft, self.observations = fixture()

    def test_fragment_preserves_columns_scoped_keys_and_unresolved_binding(self):
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            result = run(self.draft, self.observations)
        self.assertFalse(result["importable"])
        self.assertTrue(result["incomplete"])
        self.assertFalse(result["source_identity_verified"])
        self.assertNotIn("relationships", result)
        self.assertNotIn("governance", result)
        self.assertEqual(len(result["entity_fragments"]), 14)
        fragment = result["entity_fragments"][0]
        entity, evidence = fragment["entity"], fragment["key_evidence"]
        self.assertEqual([p["nullable"] for p in entity["properties"]], [False, True])
        self.assertEqual([p["name"] for p in entity["properties"]], ["SyntheticA", "SyntheticB"])
        self.assertNotIn("key", entity)
        self.assertEqual(evidence["candidate_property_ids_in_order"],
                         [entity["properties"][0]["id"]])
        self.assertEqual(list(entity["binding"]["property_columns"].values()),
                         ["SyntheticA", "SyntheticB"])
        self.assertNotIn("source_id", entity["binding"])
        self.assertNotIn("duplicate_policy", entity["binding"])
        self.assertNotIn("description", entity)
        self.assertEqual(evidence["scope"], {"IsSynthetic": 1, "AsOfDate": "2026-12-01"})
        self.assertIn("not a physical constraint", evidence["limitation"])
        self.assertEqual(result, run(self.draft, self.observations))
        schema = json.loads((Path(__file__).parent / "catalog.schema.json").read_text())
        self.assertFalse(Draft202012Validator(schema).is_valid(result))
        with self.assertRaises(catalog_proposal.CatalogProposalError):
            catalog_proposal.check_proposal_shape(encoded(result))

    def test_rejects_digest_and_draft_observation_reference_mismatches(self):
        draft_bytes, obs_bytes = encoded(self.draft), encoded(self.observations)
        digest = hashlib.sha256(obs_bytes).hexdigest()
        with self.assertRaises(projection.DraftProjectionError):
            projection.project_draft(draft_bytes, obs_bytes, draft_sha256="0" * 64,
                                     observation_sha256=digest)
        self.draft["source_observation"]["sha256"] = "0" * 64
        draft_bytes = encoded(self.draft)
        with self.assertRaises(projection.DraftProjectionError):
            projection.project_draft(draft_bytes, obs_bytes,
                                     draft_sha256=hashlib.sha256(draft_bytes).hexdigest(),
                                     observation_sha256=digest)

    def test_composite_candidate_key_preserves_observed_order(self):
        entity = self.draft["entity_types"][0]
        entity["candidate_key_columns_in_order"] = ["SyntheticB", "SyntheticA"]
        entity["slice_aggregate_observation"]["key_columns_in_order"] = ["SyntheticB", "SyntheticA"]
        fragment = run(self.draft, self.observations)["entity_fragments"][0]
        columns = fragment["entity"]["binding"]["property_columns"]
        keys = fragment["key_evidence"]["candidate_property_ids_in_order"]
        self.assertEqual([columns[key] for key in keys], ["SyntheticB", "SyntheticA"])

    def test_multiple_versions_do_not_produce_an_unscoped_entity_key(self):
        aggregate = self.draft["entity_types"][0]["slice_aggregate_observation"]
        aggregate["versions"].append(dict(aggregate["versions"][0], dataset_version="synthetic-v2"))
        aggregate["scoped_row_count"] = 2
        fragment = run(self.draft, self.observations)["entity_fragments"][0]
        self.assertNotIn("key", fragment["entity"])
        self.assertEqual(len(fragment["key_evidence"]["aggregate"]["versions"]), 2)
        self.assertIn("across dataset versions is not established",
                      fragment["key_evidence"]["limitation"])

    def test_reconciliation_distinguishes_boolean_from_integer(self):
        for field in ("constraint", "aggregate"):
            with self.subTest(field=field):
                draft, observations = copy.deepcopy((self.draft, self.observations))
                entity = draft["entity_types"][0]
                if field == "constraint":
                    entity["visible_constraint_counts"] = copy.deepcopy(
                        entity["visible_constraint_counts"])
                    entity["visible_constraint_counts"]["primary_key"] = False
                else:
                    entity["slice_aggregate_observation"] = copy.deepcopy(
                        entity["slice_aggregate_observation"])
                    entity["slice_aggregate_observation"]["versions"][0]["rows"] = True
                with self.assertRaises(projection.DraftProjectionError):
                    run(draft, observations)

    def test_rejects_mismatched_metadata_keys_and_aggregate_evidence(self):
        for mutation in ("column", "nullability", "facet", "key", "scope",
                         "count", "blank", "duplicate", "object", "binding",
                         "constraint", "aggregate"):
            with self.subTest(mutation=mutation):
                draft, observations = copy.deepcopy((self.draft, self.observations))
                entity = draft["entity_types"][0]
                obj = observations["metadata_operation"]["objects"][0]
                aggregate = observations["aggregate_operation"]["results"][0]
                if mutation == "column":
                    entity["properties"][0]["source_column"] = "Other"
                elif mutation == "nullability":
                    entity["properties"][0]["nullable"] = not obj["columns"][0][5]
                elif mutation == "facet":
                    entity["properties"][0]["precision"] += 1
                elif mutation == "key":
                    entity["candidate_key_columns_in_order"] = ["Missing"]
                elif mutation == "scope":
                    observations["aggregate_operation"]["scope"]["AsOfDate"] = "2026-12-02"
                elif mutation == "count":
                    aggregate["scoped_row_count"] = 2
                elif mutation == "blank":
                    aggregate["versions"][0]["null_or_whitespace_blank_key_rows"] = 1
                elif mutation == "duplicate":
                    aggregate["versions"][0]["duplicate_nonblank_key_groups"] = 1
                elif mutation == "object":
                    observations["metadata_operation"]["objects"][1]["object"] = obj["object"]
                elif mutation == "binding":
                    entity["binding_observation"]["object_name"] = "wrong"
                elif mutation == "constraint":
                    entity["visible_constraint_counts"] = {"primary_key": 1}
                else:
                    entity["slice_aggregate_observation"] = {}
                with self.assertRaises(projection.DraftProjectionError):
                    run(draft, observations)

    def test_rejects_missing_or_incomplete_observations(self):
        for mutation in ("no-versions", "zero-rows", "metadata-failed", "empty",
                         "duplicate-version", "missing-object", "boolean-synthetic"):
            with self.subTest(mutation=mutation):
                draft, observations = copy.deepcopy((self.draft, self.observations))
                aggregate = observations["aggregate_operation"]["results"][0]
                if mutation == "no-versions":
                    aggregate["versions"] = []
                elif mutation == "zero-rows":
                    aggregate["scoped_row_count"] = 0
                elif mutation == "metadata-failed":
                    observations["metadata_operation"]["success"] = False
                elif mutation == "empty":
                    aggregate["empty_scope"] = True
                elif mutation == "duplicate-version":
                    aggregate["versions"].append(copy.deepcopy(aggregate["versions"][0]))
                elif mutation == "missing-object":
                    observations["metadata_operation"]["objects"].pop()
                else:
                    observations["aggregate_operation"]["scope"]["IsSynthetic"] = True
                with self.assertRaises(projection.DraftProjectionError):
                    run(draft, observations)


if __name__ == "__main__":
    unittest.main()
