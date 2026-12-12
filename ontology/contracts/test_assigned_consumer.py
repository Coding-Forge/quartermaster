from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts.validate import load_catalog
from local_catalog import CatalogAccess
from offline_demo import assigned_supplier_dependencies
from publication import LocalPublicationStore, WorkflowActor, WorkflowConflict


ROOT = Path(__file__).resolve().parents[1]


class AssignedConsumerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = LocalPublicationStore(Path(directory.name) / "publication.sqlite")
        self.catalog = load_catalog(ROOT / "contracts/fixtures/supply-chain.catalog.json")
        self.catalog_id = self.catalog["catalog_id"]
        self.use_case = "supply-chain-impact"
        self.actors = {
            role: WorkflowActor(
                f"demo-{role}", frozenset({role}), frozenset({self.catalog_id}),
                frozenset({self.use_case}),
            ) for role in ("editor", "reviewer", "publisher")
        }
        self.access = CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        self.data = json.loads((ROOT / "examples/supply-chain.evidence.json").read_text())
        self.evidence = Mock()
        self.evidence.read.return_value = {**self.data, "rows": [self.data["rows"][0]]}

    def publish(self, document=None):
        document = deepcopy(document or self.catalog)
        self.store.save_draft(self.actors["editor"], document)
        for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
            getattr(self.store, action)(
                self.actors[role], document["catalog_id"], document["catalog_version"], expected_revision=1,
            )

    def assign(self, version="0.1.0", revision=0):
        return self.store.assign(
            self.actors["publisher"], self.use_case, self.catalog_id, version,
            expected_revision=revision,
        )

    def answer(self, **changes):
        arguments = {
            "store": self.store, "actor": self.actors["reviewer"],
            "evidence_source": self.evidence, "access": self.access,
            "use_case_id": self.use_case, "supplier_id": "DEMO-SUP-001",
        }
        return assigned_supplier_dependencies(**(arguments | changes))

    def test_pin_drives_catalog_mappings_and_each_answer_reports_exact_assignment_provenance(self):
        self.publish()
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        for item in [*second["entity_types"], *second["relationship_types"]]:
            binding = item["binding"]["property_columns"]
            for key, column in list(binding.items()):
                if column == "SupplierId":
                    binding[key] = "VendorKey"
            for direction in ("source", "target"):
                if direction in item:
                    for key, column in list(item[direction]["key_columns"].items()):
                        if column == "SupplierId":
                            item[direction]["key_columns"][key] = "VendorKey"
        self.publish(second)
        self.assign()
        first = self.answer()
        self.assertEqual(first["assignment"], {
            "use_case_id": self.use_case, "revision": 1,
            "catalog_id": self.catalog_id, "catalog_version": "0.1.0",
        })
        self.assertFalse(first["catalog"]["development_draft"])
        self.assertEqual(first["source"]["snapshot"]["value"], "2026-12-01")
        self.assertEqual(first["evidence"][0]["bom_id"], "DEMO-BOM-001")
        self.assertNotIn("DEMO-PROG-002", json.dumps(first))
        self.assertEqual(self.evidence.read.call_args.args[0]["columns"]["supplier"], "SupplierId")
        self.assign("0.2.0", revision=1)
        row = {**self.data["rows"][0], "VendorKey": "DEMO-SUP-001"}
        del row["SupplierId"]
        self.evidence.read.return_value = {**self.data, "rows": [row]}
        latest = self.answer()
        self.assertEqual(latest["assignment"]["revision"], 2)
        self.assertEqual(latest["catalog"]["catalog_version"], "0.2.0")
        self.assertEqual(self.evidence.read.call_args.args[0]["columns"]["supplier"], "VendorKey")
        self.assertEqual(latest["programs"], first["programs"])

    def test_unassigned_and_retired_pins_stop_before_evidence_with_no_newer_version_fallback(self):
        self.publish()
        with self.assertRaises(WorkflowConflict):
            self.answer()
        self.assign()
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)
        self.store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.answer()
        self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.answer()
        self.evidence.read.assert_not_called()

    def test_workflow_metadata_source_and_program_scopes_all_precede_evidence(self):
        self.publish()
        self.assign()
        for catalogs, use_cases in ((set(), {self.use_case}), ({self.catalog_id}, set())):
            actor = WorkflowActor("denied", frozenset({"reviewer"}), frozenset(catalogs), frozenset(use_cases))
            with self.assertRaises(PermissionError):
                self.answer(actor=actor)
        for access in (
            CatalogAccess(frozenset(), self.access.source_ids, self.access.program_ids),
            CatalogAccess(self.access.metadata_policy_refs, frozenset(), self.access.program_ids),
            CatalogAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset()),
        ):
            with self.assertRaises(PermissionError):
                self.answer(access=access)
        self.evidence.read.assert_not_called()

    def test_unsupported_assigned_model_does_not_fall_back_to_the_fixture_catalog(self):
        self.catalog["relationship_types"] = [
            item for item in self.catalog["relationship_types"] if item["id"] != "requires"
        ]
        self.publish()
        self.assign()
        with self.assertRaisesRegex(ValueError, "missing definitions"):
            self.answer()
        self.evidence.read.assert_not_called()

    def test_leaky_evidence_is_rejected_and_empty_evidence_keeps_assignment_and_scope_caveats(self):
        self.publish()
        self.assign()
        self.evidence.read.return_value = {**self.data, "rows": [self.data["rows"][1]]}
        with self.assertRaises(ValueError):
            self.answer()
        self.evidence.read.return_value = {**self.data, "rows": []}
        result = self.answer(supplier_id="DEMO-SUP-999")
        self.assertEqual(result["status"], "no_matching_authorized_evidence")
        self.assertIn("not proof of no global impact", result["answer"])
        self.assertEqual(result["assignment"]["revision"], 1)


if __name__ == "__main__":
    unittest.main()
