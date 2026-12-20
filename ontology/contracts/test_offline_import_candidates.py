"""Offline candidate reconciliation against the checked-in synthetic contract."""

from copy import deepcopy
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

ONTOLOGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ONTOLOGY))

from contracts.validate import validate_catalog
from offline_import_candidates import reconcile


class OfflineCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_catalog = json.loads(
            (ONTOLOGY / "contracts/fixtures/supply-chain.catalog.json").read_text()
        )
        cls.fixture_evidence = json.loads(
            (ONTOLOGY / "examples/supply-chain.evidence.json").read_text()
        )

    def setUp(self):
        self.catalog = deepcopy(self.fixture_catalog)
        self.evidence = deepcopy(self.fixture_evidence)

    def test_two_row_fixture_projects_only_declared_values_and_row_links(self):
        validate_catalog(self.catalog)
        report = reconcile(self.catalog, self.evidence)
        rows = self.evidence["rows"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(report["mode"], "offline-synthetic-candidates")
        for field in ("conflicts", "orphans", "issues"):
            self.assertEqual(report[field], [])

        expected_entities = {
            ("supplier", row["SupplierId"]) for row in rows
        } | {
            ("part", row["PartNumber"]) for row in rows
        } | {
            ("program", row["ProgramId"]) for row in rows
        }
        actual_entities = set()
        for entity in report["entities"]:
            key = next(iter(entity["key"].values()))
            actual_entities.add((entity["type"], key))
            for index in entity["rows"]:
                row = rows[index]
                expected = {
                    "supplier": {"supplier-id": row["SupplierId"]},
                    "part": {"part-number": row["PartNumber"], "sole-source": row["SoleSource"]},
                    "program": {"program-id": row["ProgramId"]},
                }[entity["type"]]
                self.assertEqual(entity["properties"], expected)
        self.assertEqual(actual_entities, expected_entities)

        self.assertEqual(len(report["relationships"]), 4)
        for edge in report["relationships"]:
            self.assertEqual(len(edge["rows"]), 1)
            row = rows[edge["rows"][0]]
            if edge["type"] == "supplies":
                self.assertEqual(edge["source"], {"type": "supplier", "key": {"supplier-id": row["SupplierId"]}})
                self.assertEqual(edge["properties"], {})
            else:
                self.assertEqual(edge["type"], "requires")
                self.assertEqual(edge["source"], {"type": "program", "key": {"program-id": row["ProgramId"]}})
                self.assertEqual(edge["properties"], {"bom-id": row["BOMId"], "bom-quantity": row["BOMQuantity"]})
            self.assertEqual(edge["target"], {"type": "part", "key": {"part-number": row["PartNumber"]}})
        self.assertIn({"kind": "entity", "type": "supplier", "rows": [0, 1]}, report["duplicates"])

    def test_provenance_unknown_history_and_non_population_are_explicit_and_detached(self):
        original_catalog = deepcopy(self.catalog)
        original_evidence = deepcopy(self.evidence)
        report = reconcile(self.catalog, self.evidence)
        source = self.catalog["sources"][0]
        self.assertEqual(report["source"], {
            "source_id": self.evidence["source_id"],
            "object_schema": self.evidence["object_schema"],
            "object_name": self.evidence["object_name"],
            "snapshot": source["snapshot"],
            "dataset_version": source["dataset_version"],
            "calculation_version": source["calculation_version"],
            "is_synthetic": True,
            "schedule_impact_calculated": False,
        })
        self.assertIn("unknown", report["history"].lower())
        self.assertIn("unknown", report["completeness"].lower())
        self.assertEqual(self.catalog, original_catalog)
        self.assertEqual(self.evidence, original_evidence)
        report["source"]["snapshot"]["value"] = "changed"
        report["entities"][0]["properties"].clear()
        report["relationships"][0]["source"]["key"].clear()
        self.assertEqual(self.catalog, original_catalog)
        self.assertEqual(self.evidence, original_evidence)

    def test_identical_rows_collapse_with_duplicate_row_provenance(self):
        self.evidence["rows"][1] = deepcopy(self.evidence["rows"][0])
        report = reconcile(self.catalog, self.evidence)
        self.assertEqual(len(report["entities"]), 3)
        self.assertEqual(len(report["relationships"]), 2)
        self.assertEqual(len(report["duplicates"]), 5)
        self.assertEqual({(d["kind"], d["type"]) for d in report["duplicates"]}, {
            ("entity", "supplier"), ("entity", "part"), ("entity", "program"),
            ("relationship", "supplies"), ("relationship", "requires"),
        })
        for item in report["entities"] + report["relationships"] + report["duplicates"]:
            self.assertEqual(item["rows"], [0, 1])
        self.assertEqual(report["conflicts"], [])
        self.assertEqual(report["orphans"], [])

    def test_conflicting_entity_is_withheld_and_dependent_edges_are_orphans(self):
        self.evidence["rows"][1] = deepcopy(self.evidence["rows"][0])
        self.evidence["rows"][1]["SoleSource"] = not self.evidence["rows"][0]["SoleSource"]
        report = reconcile(self.catalog, self.evidence)
        self.assertIn({"kind": "entity", "type": "part", "rows": [0, 1]}, report["conflicts"])
        self.assertNotIn("part", [item["type"] for item in report["entities"]])
        self.assertEqual(report["relationships"], [])
        self.assertEqual({(o["type"], o["row"], o["reason"]) for o in report["orphans"]}, {
            (kind, row, "endpoint-not-admitted")
            for kind in ("supplies", "requires") for row in (0, 1)
        })

    def test_conflicting_relationship_and_reused_lineage_are_withheld(self):
        self.evidence["rows"][1] = deepcopy(self.evidence["rows"][0])
        self.evidence["rows"][1]["BOMQuantity"] += 1
        report = reconcile(self.catalog, self.evidence)
        self.assertIn({"kind": "relationship", "type": "requires", "rows": [0, 1]}, report["conflicts"])
        self.assertEqual([e["type"] for e in report["relationships"]], ["supplies"])

        self.evidence = deepcopy(self.fixture_evidence)
        self.evidence["rows"][1]["BOMId"] = self.evidence["rows"][0]["BOMId"]
        report = reconcile(self.catalog, self.evidence)
        self.assertIn({"kind": "lineage", "type": "bom-id", "rows": [0, 1]}, report["conflicts"])
        self.assertFalse(any(e["type"] == "requires" for e in report["relationships"]))

    def test_missing_and_invalid_complete_keys_do_not_produce_orphan_edges(self):
        for field, impacted in (("SupplierId", {"supplies"}), ("PartNumber", {"supplies", "requires"}),
                                ("ProgramId", {"requires"})):
            for invalid in (False, True):
                with self.subTest(field=field, invalid=invalid):
                    evidence = deepcopy(self.fixture_evidence)
                    if invalid:
                        evidence["rows"][0][field] = None
                    else:
                        del evidence["rows"][0][field]
                    report = reconcile(self.catalog, evidence)
                    self.assertIn({"row": 0, "field": field, "issue": "invalid" if invalid else "missing"}, report["issues"])
                    for kind in impacted:
                        self.assertIn({"type": kind, "row": 0, "reason": "missing-or-invalid-endpoint"}, report["orphans"])
                        self.assertFalse(any(e["type"] == kind and 0 in e["rows"] for e in report["relationships"]))

    def test_no_relationship_is_inferred_from_keys_split_across_rows(self):
        # The supplier and program occur only on row 0; the part only on row 1.
        del self.evidence["rows"][0]["PartNumber"]
        del self.evidence["rows"][1]["SupplierId"]
        del self.evidence["rows"][1]["ProgramId"]
        report = reconcile(self.catalog, self.evidence)
        self.assertEqual(report["relationships"], [])
        self.assertEqual({e["type"] for e in report["entities"]}, {"supplier", "part", "program"})
        self.assertEqual(len(report["orphans"]), 4)

    def test_unmapped_fields_reported_not_inferred_and_missing_properties_withhold_projection(self):
        self.evidence["rows"][0]["UnsupportedUnit"] = "unmapped-marker"
        del self.evidence["rows"][0]["BOMQuantity"]
        report = reconcile(self.catalog, self.evidence)
        self.assertIn({"row": 0, "field": "UnsupportedUnit", "issue": "unsupported"}, report["issues"])
        self.assertIn({"row": 0, "field": "BOMQuantity", "issue": "missing"}, report["issues"])
        self.assertNotIn("unmapped-marker", json.dumps(report))
        self.assertFalse(any(e["type"] == "requires" and 0 in e["rows"] for e in report["relationships"]))
        self.assertTrue(any(e["type"] == "supplies" and 0 in e["rows"] for e in report["relationships"]))

    def test_missing_or_invalid_provenance_withholds_entire_row(self):
        fields = ("AsOfDate", "DatasetVersion", "CalculationVersion", "IsSynthetic", "ScheduleImpactCalculated")
        for field in fields:
            for missing in (True, False):
                with self.subTest(field=field, missing=missing):
                    evidence = deepcopy(self.fixture_evidence)
                    if missing:
                        del evidence["rows"][0][field]
                    else:
                        evidence["rows"][0][field] = None
                    report = reconcile(self.catalog, evidence)
                    self.assertIn({"row": 0, "field": field, "issue": "missing" if missing else "invalid"}, report["issues"])
                    self.assertTrue(all(0 not in item["rows"] for item in report["entities"] + report["relationships"]))

    def test_source_qualification_and_unsupported_catalog_metadata_fail_closed(self):
        for field in ("source_id", "object_schema", "object_name"):
            with self.subTest(field=field):
                evidence = deepcopy(self.evidence)
                evidence[field] = "different-source"
                with self.assertRaises(ValueError):
                    reconcile(self.catalog, evidence)
        changes = (
            lambda c: c["sources"][0].update(id="different-source"),
            lambda c: c["sources"][0].update(calculation_version="unsupported"),
            lambda c: c["entity_types"][0]["binding"]["property_columns"].update({"supplier-id": "OtherId"}),
            lambda c: c["relationship_types"][0]["source"].update(key_columns={}),
            lambda c: c["sources"][0].update(connection_string="not-permitted"),
        )
        for change in changes:
            catalog = deepcopy(self.catalog)
            change(catalog)
            with self.subTest(catalog=catalog):
                with self.assertRaises(ValueError):
                    reconcile(catalog, self.evidence)

    def test_envelope_is_bounded_and_invalid_values_not_echoed(self):
        for evidence in (
            {**self.evidence, "metadata": "unsupported"},
            {**self.evidence, "rows": self.evidence["rows"] + [self.evidence["rows"][0]]},
            {**self.evidence, "rows": [None]},
        ):
            with self.subTest(evidence=evidence):
                with self.assertRaises(ValueError):
                    reconcile(self.catalog, evidence)
        self.evidence["rows"][0]["SupplierId"] = "sensitive-invalid-marker"
        report = reconcile(self.catalog, self.evidence)
        self.assertNotIn("sensitive-invalid-marker", json.dumps(report))

    def test_oversized_unsupported_field_name_is_redacted_and_withheld(self):
        oversized_key = "SyntheticUnsupported_" + ("X" * 65)
        secret_value = "oversized-value-secret-marker"
        self.evidence["rows"][0][oversized_key] = secret_value

        report = reconcile(self.catalog, self.evidence)

        self.assertIn(
            {"row": 0, "issue": "field-name-limit-exceeded"},
            report["issues"],
        )
        self.assertEqual(report["entities"], [])
        self.assertEqual(report["relationships"], [])
        serialized = json.dumps(report)
        self.assertNotIn(oversized_key, serialized)
        self.assertNotIn(secret_value, serialized)

    def test_row_key_cardinality_overflow_is_redacted_and_withheld(self):
        row = self.evidence["rows"][0]
        extra_key_count = 65 - len(row)
        synthetic_keys = {
            f"SyntheticCardinalityKey_{index:02d}": f"cardinality-secret-{index:02d}"
            for index in range(extra_key_count)
        }
        row.update(synthetic_keys)
        self.assertEqual(len(row), 65)

        report = reconcile(self.catalog, self.evidence)

        self.assertIn({"row": 0, "issue": "key-limit-exceeded"}, report["issues"])
        self.assertEqual(report["entities"], [])
        self.assertEqual(report["relationships"], [])
        serialized = json.dumps(report)
        for key, value in synthetic_keys.items():
            self.assertNotIn(key, serialized)
            self.assertNotIn(value, serialized)

    def test_diagnostic_overflow_is_capped_and_withholds_all_candidates(self):
        secret_values = []
        added_keys = []
        for row_index, row in enumerate(self.evidence["rows"]):
            extra_key_count = 64 - len(row)
            for index in range(extra_key_count):
                key = f"SyntheticUnsupported_{row_index}_{index:02d}"
                value = f"diagnostic-secret-{row_index}-{index:02d}"
                row[key] = value
                added_keys.append(key)
                secret_values.append(value)
            self.assertEqual(len(row), 64)
        self.assertGreater(len(added_keys), 64)

        report = reconcile(self.catalog, self.evidence)

        diagnostic_fields = ("issues", "duplicates", "conflicts", "orphans")
        diagnostic_count = sum(len(report[field]) for field in diagnostic_fields)
        self.assertLessEqual(diagnostic_count, 64)
        self.assertIn(
            "diagnostic-limit-exceeded",
            {
                item.get("issue")
                for field in diagnostic_fields
                for item in report[field]
            },
        )
        self.assertEqual(report["entities"], [])
        self.assertEqual(report["relationships"], [])
        serialized = json.dumps(report)
        for value in secret_values:
            self.assertNotIn(value, serialized)

    def test_non_dict_top_level_evidence_is_rejected_without_echoing_values(self):
        marker = "top-level-secret-marker"
        for evidence in (None, [], [marker], marker):
            with self.subTest(evidence_type=type(evidence).__name__):
                with self.assertRaises(ValueError) as raised:
                    reconcile(self.catalog, evidence)
                self.assertNotIn(marker, str(raised.exception))

    def test_reconcile_performs_no_filesystem_network_process_or_environment_access(self):
        class NoEnvironment:
            def __getitem__(self, key):
                raise AssertionError("environment access")

            def get(self, *args, **kwargs):
                raise AssertionError("environment access")

        with patch("builtins.open", side_effect=AssertionError("filesystem access")), \
             patch.object(io, "open", side_effect=AssertionError("filesystem access")), \
             patch.object(os, "open", side_effect=AssertionError("filesystem access")), \
             patch.object(socket, "socket", side_effect=AssertionError("network access")), \
             patch.object(socket, "getaddrinfo", side_effect=AssertionError("network access")), \
             patch.object(subprocess, "Popen", side_effect=AssertionError("process access")), \
             patch.object(os, "getenv", side_effect=AssertionError("environment access")), \
             patch.object(os, "environ", NoEnvironment()):
            report = reconcile(self.catalog, self.evidence)
        self.assertEqual(report["mode"], "offline-synthetic-candidates")


if __name__ == "__main__":
    unittest.main()
