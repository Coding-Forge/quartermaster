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
from local_planning import MAX_PLANNER_INPUT_BYTES, MAX_PLANNER_OUTPUT_BYTES, plan_question
from local_tools import call_tool
from publication import LocalPublicationStore, WorkflowActor, WorkflowConflict


ROOT = Path(__file__).resolve().parents[1]


class PublishedPlanningFixture:
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("CLI is forbidden")))
        self.enterContext(patch("local_tools.supplier_dependencies", side_effect=AssertionError("Execution is forbidden")))
        self.enterContext(patch("offline_demo.FixtureEvidence.read", side_effect=AssertionError("Evidence is forbidden")))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = LocalPublicationStore(Path(directory.name) / "publication.sqlite")
        self.catalog = load_catalog(ROOT / "contracts/fixtures/supply-chain.catalog.json")
        self.catalog_id = self.catalog["catalog_id"]
        self.use_case = "supply-chain-impact"
        self.actors = {
            role: WorkflowActor(
                f"demo-{role}", frozenset({role}), frozenset({self.catalog_id}), frozenset({self.use_case}),
            ) for role in ("editor", "reviewer", "publisher")
        }
        self.access = CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}), frozenset({"DEMO-PROG-001"}),
        )
        self.publish(self.catalog)
        self.assign()
        self.selection = {"outcome": "select_source", "source_id": "quartermaster-gold"}
        self.proposal = {
            "outcome": "plan", "operation": "supplier_dependencies",
            "source_id": "quartermaster-gold", "supplier_id": "DEMO-SUP-001",
        }

    def publish(self, document):
        self.store.save_draft(self.actors["editor"], document)
        for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
            getattr(self.store, action)(
                self.actors[role], self.catalog_id, document["catalog_version"], expected_revision=1,
            )

    def assign(self, version="0.1.0", revision=0):
        self.store.assign(
            self.actors["publisher"], self.use_case, self.catalog_id, version, expected_revision=revision,
        )


class LocalPlanningTests(PublishedPlanningFixture, unittest.TestCase):
    def run_plan(self, planner, **changes):
        parameters = {
            "store": self.store, "actor": self.actors["reviewer"], "access": self.access,
            "planner": planner, "use_case_id": self.use_case,
            "question": "Which programs depend on DEMO-SUP-001?",
        }
        return plan_question(**(parameters | changes))

    def test_two_call_planning_produces_a_governed_pin_without_rows_identity_or_execution(self):
        planner = Mock(side_effect=[self.selection, self.proposal])
        before = self.store.assignment_history(self.actors["reviewer"], self.use_case)
        with patch("local_planning.call_tool", wraps=call_tool) as tools:
            result = self.run_plan(planner)
        self.assertEqual(result["status"], "planned")
        self.assertEqual((result["planner_calls"], result["metadata_tool_calls"]), (2, 2))
        self.assertFalse(result["evidence_executed"])
        self.assertNotIn("answer", result)
        self.assertEqual(result["plan"], {
            "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
            "supplier_id": "DEMO-SUP-001",
            "expected_assignment": {
                "use_case_id": self.use_case, "revision": 1,
                "catalog_id": self.catalog_id, "catalog_version": "0.1.0",
            },
        })
        self.assertEqual([call.kwargs["name"] for call in tools.call_args_list], [
            "discover_sources", "get_semantic_context",
        ])
        payloads = [call.args[0] for call in planner.call_args_list]
        self.assertEqual([payload["stage"] for payload in payloads], ["select_source", "plan"])
        self.assertEqual(payloads[1]["data"]["semantic_context"]["entity_types"][0]["id"], "supplier")
        for forbidden in ("DEMO-PROG-001", "program_ids", "demo-reviewer", '"rows"', '"evidence"'):
            self.assertNotIn(forbidden, json.dumps(payloads))
        self.assertEqual(self.store.assignment_history(self.actors["reviewer"], self.use_case), before)

    def test_clarification_and_unsupported_stop_at_either_stage_without_followup_or_answers(self):
        for outcome in ("clarification", "unsupported"):
            for stage in (1, 2):
                with self.subTest(outcome=outcome, stage=stage):
                    terminal = {"outcome": outcome, "message": "Specify the supplier and recorded snapshot."}
                    planner = Mock(side_effect=[terminal] if stage == 1 else [self.selection, terminal])
                    result = self.run_plan(planner)
                    self.assertEqual(result["status"], outcome)
                    self.assertEqual(result["planner_message"], terminal["message"])
                    self.assertNotIn("plan", result)
                    self.assertNotIn("answer", result)
                    self.assertEqual(planner.call_count, stage)
                    self.assertEqual(result["metadata_tool_calls"], stage)

    def test_invalid_and_injected_outputs_are_rejected_without_retries(self):
        for response in (
            {"outcome": "select_source", "source_id": "quartermaster-gold", "principal_id": "other"},
            {"outcome": "clarification", "message": " ", "roles": ["publisher"]},
            {"outcome": "answer", "message": "Invented facts"},
            {"outcome": "select_source", "source_id": "quartermaster-gold", "value": float("nan")},
            "not a structured outcome",
        ):
            with self.subTest(response=response), self.assertRaises(ValueError):
                planner = Mock(return_value=response)
                self.run_plan(planner)
            self.assertEqual(planner.call_count, 1)
        for response in (
            {**self.proposal, "program_ids": ["DEMO-PROG-002"]},
            {**self.proposal, "expected_assignment": {"revision": 999}},
            {**self.proposal, "sql": "SELECT * FROM unrestricted"},
            {**self.proposal, "operation": "schedule_forecast"},
            {**self.proposal, "supplier_id": "real-supplier"},
        ):
            with self.subTest(response=response), self.assertRaises(ValueError):
                planner = Mock(side_effect=[self.selection, response])
                self.run_plan(planner)
            self.assertEqual(planner.call_count, 2)

    def test_hidden_or_changed_source_selection_cannot_trigger_metadata_reads_or_alternatives(self):
        planner = Mock(return_value={"outcome": "select_source", "source_id": "hidden-source"})
        with patch("local_planning.call_tool", wraps=call_tool) as tools, self.assertRaises(PermissionError):
            self.run_plan(planner)
        self.assertEqual(tools.call_count, 1)
        self.assertEqual(planner.call_count, 1)
        planner = Mock(side_effect=[self.selection, {**self.proposal, "source_id": "other-source"}])
        with self.assertRaises(PermissionError):
            self.run_plan(planner)
        self.assertEqual(planner.call_count, 2)

    def test_missing_scopes_and_inactive_pins_stop_before_the_planner(self):
        planner = Mock()
        denied_actor = WorkflowActor("denied", frozenset({"reviewer"}), frozenset(), frozenset({self.use_case}))
        denied_access = CatalogAccess(frozenset(), self.access.source_ids, self.access.program_ids)
        for parameters in ({"actor": denied_actor}, {"access": denied_access}, {"use_case_id": "not-admitted"}):
            with self.subTest(parameters=parameters), self.assertRaises(PermissionError):
                self.run_plan(planner, **parameters)
        self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.run_plan(planner)
        self.assign(revision=2)
        self.store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.run_plan(planner)
        planner.assert_not_called()

    def test_no_supported_candidate_stops_before_planner_but_metadata_only_can_propose_a_plan(self):
        hidden = CatalogAccess(self.access.metadata_policy_refs, frozenset(), self.access.program_ids)
        planner = Mock()
        result = self.run_plan(planner, access=hidden)
        self.assertEqual(result["status"], "unsupported")
        self.assertEqual(result["planner_calls"], 0)
        planner.assert_not_called()
        metadata_only = CatalogAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset())
        planner = Mock(side_effect=[self.selection, self.proposal])
        self.assertEqual(self.run_plan(planner, access=metadata_only)["status"], "planned")

    def test_reassignment_between_stages_and_retirement_during_planning_fail_closed(self):
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)

        def reassign(payload):
            self.assign("0.2.0", revision=1)
            return self.selection

        planner = Mock(side_effect=reassign)
        with self.assertRaises(WorkflowConflict):
            self.run_plan(planner)
        self.assertEqual(planner.call_count, 1)

        def retire(payload):
            if payload["stage"] == "select_source":
                return self.selection
            self.store.retire(self.actors["publisher"], self.catalog_id, "0.2.0", expected_revision=1)
            return self.proposal

        planner = Mock(side_effect=retire)
        with self.assertRaises(WorkflowConflict):
            self.run_plan(planner)
        self.assertEqual(planner.call_count, 2)

    def test_question_and_payload_bounds_reject_before_additional_planner_calls(self):
        planner = Mock()
        for question in ("", " ", "x" * 2001, None):
            with self.subTest(question=question), self.assertRaises(ValueError):
                self.run_plan(planner, question=question)
        planner.assert_not_called()
        with patch("local_planning.call_tool", return_value={
            "assignment": {}, "sources": [{
                "source_id": "quartermaster-gold", "supported_operations": ["supplier_dependencies"],
                "description": "x" * MAX_PLANNER_INPUT_BYTES,
            }],
        }), self.assertRaisesRegex(ValueError, "planner input"):
            self.run_plan(planner)
        planner.assert_not_called()
        planner = Mock(return_value={"outcome": "clarification", "message": "x" * MAX_PLANNER_OUTPUT_BYTES})
        with self.assertRaisesRegex(ValueError, "planner output"):
            self.run_plan(planner)
        self.assertEqual(planner.call_count, 1)

    def test_mutated_payload_and_dependency_failure_do_not_change_trusted_scope_or_retry(self):
        def inject(payload):
            payload["data"]["sources"].append({"source_id": "hidden-source"})
            payload["data"]["assignment"]["revision"] = 999
            return {"outcome": "select_source", "source_id": "hidden-source"}

        planner = Mock(side_effect=inject)
        with self.assertRaises(PermissionError):
            self.run_plan(planner)
        self.assertEqual(self.store.get_assignment(self.actors["reviewer"], self.use_case)["revision"], 1)
        planner = Mock(side_effect=RuntimeError("Offline planner unavailable"))
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            self.run_plan(planner)
        self.assertEqual(planner.call_count, 1)


if __name__ == "__main__":
    unittest.main()
