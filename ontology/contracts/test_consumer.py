from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_catalog import FixtureAccess, LocalCatalog
from offline_demo import FixtureEvidence, MAX_EVIDENCE_ROWS, supplier_dependencies


ROOT = Path(__file__).resolve().parents[1]


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "catalog.json"
        self.catalog = json.loads((ROOT / "contracts/fixtures/supply-chain.catalog.json").read_text())
        self.data = json.loads((ROOT / "examples/supply-chain.evidence.json").read_text())
        self.access = FixtureAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        self.source = Mock()
        self.source.read.return_value = {**self.data, "rows": [self.data["rows"][0]]}

    def store(self, *, allow_draft=True):
        self.path.write_text(json.dumps(self.catalog))
        return LocalCatalog(self.path, allow_draft=allow_draft)

    def answer(self, **changes):
        arguments = {
            "catalog": self.store(), "evidence_source": self.source, "access": self.access,
            "source_id": "quartermaster-gold", "supplier_id": "DEMO-SUP-001",
        }
        return supplier_dependencies(**(arguments | changes))

    def test_fixture_reader_returns_only_authorized_program_with_provenance(self):
        source = FixtureEvidence(ROOT / "examples/supply-chain.evidence.json")
        result = self.answer(evidence_source=source)
        self.assertEqual(result["programs"], [
            {"program_id": "DEMO-PROG-001", "part_ids": ["DEMO-PART-001"]},
        ])
        self.assertEqual(result["evidence"][0]["bom_id"], "DEMO-BOM-001")
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.assertTrue(result["catalog"]["development_draft"])
        self.assertEqual(result["source"]["snapshot"]["value"], "2026-12-01")
        broader = FixtureAccess(
            self.access.metadata_policy_refs, self.access.source_ids,
            frozenset({"DEMO-PROG-001", "DEMO-PROG-002"}),
        )
        self.assertEqual(len(self.answer(evidence_source=source, access=broader)["programs"]), 2)

    def test_draft_requires_opt_in_and_retired_is_never_consumed(self):
        with self.assertRaisesRegex(ValueError, "published"):
            self.answer(catalog=self.store(allow_draft=False))
        self.source.read.assert_not_called()
        self.catalog["governance"].update(
            status="published", reviewed_by="demo-reviewers",
            reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z",
        )
        self.assertFalse(self.answer(catalog=self.store(allow_draft=False))["catalog"]["development_draft"])
        self.catalog["governance"]["status"] = "retired"
        with self.assertRaises(ValueError):
            self.answer()

    def test_published_document_reader_validates_and_detaches_without_draft_opt_in(self):
        with self.assertRaises(ValueError):
            LocalCatalog.from_published_document(self.catalog)
        self.catalog["governance"].update(
            status="published", reviewed_by="demo-reviewers",
            reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z",
        )
        reader = LocalCatalog.from_published_document(self.catalog)
        original_name = self.catalog["entity_types"][0]["name"]
        self.catalog["entity_types"][0]["name"] = "Changed after loading"
        context = reader.describe_source(self.access, "quartermaster-gold")
        self.assertEqual(context["entity_types"][0]["name"], original_name)
        self.assertFalse(context["development_draft"])
        self.catalog["governance"]["status"] = "retired"
        with self.assertRaises(ValueError):
            LocalCatalog.from_published_document(self.catalog)
        self.catalog["governance"]["status"] = "published"
        self.catalog["entity_types"][0]["binding"]["property_columns"] = {}
        with self.assertRaises(ValueError):
            LocalCatalog.from_published_document(self.catalog)

    def test_metadata_source_and_program_admission_precede_evidence_reads(self):
        for access in (
            FixtureAccess(frozenset(), self.access.source_ids, self.access.program_ids),
            FixtureAccess(self.access.metadata_policy_refs, frozenset(), self.access.program_ids),
            FixtureAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset()),
        ):
            with self.subTest(access=access), self.assertRaises(PermissionError):
                self.answer(access=access)
        self.source.read.assert_not_called()

    def test_context_omits_other_sources_and_is_not_mutable_shared_state(self):
        hidden = deepcopy(self.catalog["sources"][0])
        hidden["id"] = "hidden-source"
        self.catalog["sources"].append(hidden)
        hidden_entity = deepcopy(self.catalog["entity_types"][0])
        hidden_entity["id"] = "hidden-entity"
        hidden_entity["binding"]["source_id"] = "hidden-source"
        self.catalog["entity_types"].append(hidden_entity)
        store = self.store()
        context = store.describe_source(self.access, "quartermaster-gold")
        self.assertNotIn("hidden-source", json.dumps(context))
        self.assertNotIn("hidden-entity", json.dumps(context))
        context["entity_types"].clear()
        self.assertEqual(len(store.describe_source(self.access, "quartermaster-gold")["entity_types"]), 3)

    def test_catalog_column_mappings_drive_the_proof_not_hardcoded_sql_names(self):
        for definition in [*self.catalog["entity_types"], *self.catalog["relationship_types"]]:
            mapping = definition["binding"]["property_columns"]
            for prop, column in list(mapping.items()):
                if column == "SupplierId":
                    mapping[prop] = "VendorKey"
            for side in ("source", "target"):
                if side in definition:
                    mapping = definition[side]["key_columns"]
                    for prop, column in list(mapping.items()):
                        if column == "SupplierId":
                            mapping[prop] = "VendorKey"
        row = self.source.read.return_value["rows"][0] = deepcopy(self.data["rows"][0])
        row["VendorKey"] = row.pop("SupplierId")
        self.assertEqual(self.answer()["status"], "answered")
        self.assertEqual(self.source.read.call_args.args[0]["columns"]["supplier"], "VendorKey")

    def test_unsupported_catalog_paths_fail_before_reading_evidence(self):
        cases = [
            lambda c: c["relationship_types"].pop(),
            lambda c: c["entity_types"][0]["binding"].update(object_name="another_table"),
            lambda c: c["relationship_types"][0]["source"]["key_columns"].update({"supplier-id": "OtherId"}),
        ]
        for change in cases:
            original = deepcopy(self.catalog)
            change(self.catalog)
            with self.assertRaises(ValueError):
                self.answer()
            self.catalog = original
        self.source.read.assert_not_called()

    def test_leaky_or_invalid_adapter_evidence_fails_closed(self):
        for field, value in (
            ("ProgramId", "DEMO-PROG-002"), ("SupplierId", "DEMO-SUP-002"),
            ("AsOfDate", "2026-12-02"), ("DatasetVersion", "different-version"),
            ("CalculationVersion", "different-contract"), ("IsSynthetic", False),
            ("ScheduleImpactCalculated", True), ("BOMId", None), ("SoleSource", "true"),
            ("ProgramId", []), ("BOMQuantity", 0), ("BOMQuantity", -1),
        ):
            with self.subTest(field=field):
                row = {**self.data["rows"][0], field: value}
                self.source.read.return_value = {**self.data, "rows": [row]}
                with self.assertRaises(ValueError):
                    self.answer()

    def test_wrong_object_and_row_overflow_are_not_partial_successes(self):
        self.source.read.return_value = {**self.data, "object_name": "unregistered"}
        with self.assertRaises(ValueError):
            self.answer()
        self.source.read.return_value = {"rows": []}
        with self.assertRaises(ValueError):
            self.answer()
        self.source.read.return_value = {
            **self.data, "rows": [self.data["rows"][0]] * (MAX_EVIDENCE_ROWS + 1),
        }
        with self.assertRaises(ValueError):
            self.answer()

    def test_identical_repeated_projections_collapse_but_conflicts_fail(self):
        row = self.data["rows"][0]
        self.source.read.return_value = {**self.data, "rows": [row, deepcopy(row)]}
        self.assertEqual(len(self.answer()["evidence"]), 1)
        self.source.read.return_value["rows"][1]["BOMQuantity"] = 99
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.answer()

    def test_no_matches_does_not_claim_no_global_dependency(self):
        self.source.read.return_value = {**self.data, "rows": []}
        result = self.answer(supplier_id="DEMO-SUP-999")
        self.assertEqual(result["status"], "no_matching_authorized_evidence")
        self.assertEqual(result["programs"], [])
        self.assertIn("not proof of no global impact", result["answer"])
        self.assertFalse(result["schedule_impact_calculated"])

    def test_cli_requires_explicit_draft_mode_and_labels_the_offline_result(self):
        command = [sys.executable, str(ROOT / "offline_demo.py")]
        denied = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(denied.returncode, 1)
        self.assertIn("published catalog is required", denied.stderr)
        allowed = subprocess.run(command + ["--allow-draft"], capture_output=True, text=True, timeout=15)
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        result = json.loads(allowed.stdout)
        self.assertEqual(result["mode"], "offline-fixture")
        self.assertTrue(result["catalog"]["development_draft"])


if __name__ == "__main__":
    unittest.main()
