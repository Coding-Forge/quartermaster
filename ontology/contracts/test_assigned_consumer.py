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
from local_tools import call_tool, tool_definitions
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

    def tool(self, name, arguments, **changes):
        parameters = {
            "store": self.store, "actor": self.actors["reviewer"],
            "evidence": self.evidence, "access": self.access,
            "use_case_id": self.use_case, "name": name, "arguments": arguments,
        }
        return call_tool(**(parameters | changes))

    def tool_plan(self):
        discovered = self.tool("discover_sources", {})
        return {
            "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
            "supplier_id": "DEMO-SUP-001", "expected_assignment": discovered["assignment"],
        }

    def test_tools_discover_context_and_execute_only_the_reviewed_pin(self):
        self.publish()
        self.assign()
        discovery = self.tool("discover_sources", {})
        self.assertEqual(discovery["sources"][0]["supported_operations"], ["supplier_dependencies"])
        context = self.tool("get_semantic_context", {"source_id": "quartermaster-gold"})
        self.assertEqual(context["assignment"], discovery["assignment"])
        self.assertEqual(context["context"]["entity_types"][0]["id"], "supplier")
        self.evidence.read.assert_not_called()
        result = self.tool("execute_query_plan", self.tool_plan())
        self.assertEqual(result["evidence"][0]["bom_id"], "DEMO-BOM-001")
        self.assertEqual(result["assignment"], discovery["assignment"])
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))

    def test_tools_hide_nonadmitted_sources_and_do_not_infer_row_permissions(self):
        hidden_source = {**deepcopy(self.catalog["sources"][0]), "id": "hidden-source", "description": "Hidden metadata"}
        self.catalog["sources"].append(hidden_source)
        hidden_entity = deepcopy(self.catalog["entity_types"][0])
        hidden_entity["id"] = "hidden-supplier"
        hidden_entity["binding"]["source_id"] = "hidden-source"
        self.catalog["entity_types"].append(hidden_entity)
        self.publish()
        self.assign()
        self.assertNotIn("hidden-source", json.dumps(self.tool("discover_sources", {})))
        self.assertNotIn("hidden-supplier", json.dumps(self.tool(
            "get_semantic_context", {"source_id": "quartermaster-gold"},
        )))
        hidden = CatalogAccess(self.access.metadata_policy_refs, frozenset(), self.access.program_ids)
        self.assertEqual(self.tool("discover_sources", {}, access=hidden)["sources"], [])
        with self.assertRaises(PermissionError):
            self.tool("get_semantic_context", {"source_id": "quartermaster-gold"}, access=hidden)
        denied = CatalogAccess(frozenset(), self.access.source_ids, self.access.program_ids)
        with self.assertRaises(PermissionError):
            self.tool("discover_sources", {}, access=denied)
        metadata_only = CatalogAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset())
        self.assertEqual(len(self.tool("discover_sources", {}, access=metadata_only)["sources"]), 1)
        with self.assertRaises(PermissionError):
            self.tool("execute_query_plan", self.tool_plan(), access=metadata_only)
        self.evidence.read.assert_not_called()

    def test_tools_reject_stale_plans_even_after_unassign_and_reassign_to_same_release(self):
        self.publish()
        self.assign()
        plan = self.tool_plan()
        self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        self.assign(revision=2)
        with self.assertRaises(WorkflowConflict):
            self.tool("execute_query_plan", plan)
        self.store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
        for name, arguments in (
            ("discover_sources", {}), ("get_semantic_context", {"source_id": "quartermaster-gold"}),
            ("execute_query_plan", plan),
        ):
            with self.assertRaises(WorkflowConflict):
                self.tool(name, arguments)
        self.evidence.read.assert_not_called()

    def test_tools_reject_injected_arguments_and_do_not_mutate_advertised_schemas(self):
        self.publish()
        self.assign()
        plan = self.tool_plan()
        definitions = tool_definitions()
        definitions["tools"][0]["input_schema"]["additionalProperties"] = True
        for name, arguments in (
            ("discover_sources", {"principal_id": "someone-else"}),
            ("get_semantic_context", {"source_id": "quartermaster-gold", "sql": "SELECT 1"}),
            ("execute_query_plan", {**plan, "program_ids": ["DEMO-PROG-002"]}),
            ("execute_query_plan", {**plan, "operation": "arbitrary_sql"}),
            ("execute_query_plan", {**plan, "supplier_id": "real-supplier"}),
            ("execute_query_plan", {key: value for key, value in plan.items() if key != "expected_assignment"}),
            ("unknown", {}),
        ):
            with self.subTest(name=name, arguments=arguments), self.assertRaises(ValueError):
                self.tool(name, arguments)
        self.evidence.read.assert_not_called()

    def test_tools_do_not_advertise_or_execute_unregistered_physical_objects(self):
        for definition in [*self.catalog["entity_types"], *self.catalog["relationship_types"]]:
            definition["binding"]["object_name"] = "unregistered_evidence"
        self.publish()
        self.assign()
        self.assertEqual(self.tool("discover_sources", {})["sources"][0]["supported_operations"], [])
        with self.assertRaisesRegex(ValueError, "registered fixture"):
            self.tool("execute_query_plan", self.tool_plan())
        self.evidence.read.assert_not_called()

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
