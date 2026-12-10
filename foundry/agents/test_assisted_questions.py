import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from assisted_questions import (
    PLAN_SCHEMA, QuestionAccessError, create_assisted_version, run_assisted_question,
)
from program_exposure import AccessPolicy, ExposureError
from test_program_exposure import risk_result


def plan(intent="overview", **changes):
    return {
        "intent": intent, "supplier_id": None, "program_id": None, "delay_days": None,
        "horizon_months": None, "as_of_date": None,
    } | changes


class AssistedQuestionTests(unittest.TestCase):
    def setUp(self):
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002"))
        self.client = Mock()
        self.connection = Mock()
        self.client.conversations.create.return_value.id = "synthetic-conversation"
        self.set_plan(plan())

    def set_plan(self, value):
        self.client.responses.create.return_value = SimpleNamespace(
            status="completed", output=[], output_text=json.dumps(value),
        )

    def run_agent(self, question="What can you tell me about our supplies?", **kwargs):
        return run_assisted_question(
            self.client, self.connection, self.policy, agent_name="test-agent",
            agent_version="4", question=question, **kwargs,
        )

    @patch("assisted_questions.get_supply_overview")
    def test_broad_question_uses_visible_snapshot_and_one_scoped_overview(self, overview):
        overview.return_value = {
            "status": "no_matching_evidence", "as_of_date": "2026-12-01",
        }
        result = self.run_agent()
        overview.assert_called_once_with(
            self.connection.return_value, self.policy, as_of_date="2026-12-01", supplier_id=None,
        )
        self.assertEqual(result["status"], "answered")
        self.assertIn("No matching", result["answer"])
        self.assertEqual(self.client.responses.create.call_count, 1)
        self.assertEqual(self.client.responses.create.call_args.kwargs["tool_choice"], "none")
        self.client.conversations.delete.assert_called_once()

    @patch("assisted_questions.get_supply_overview")
    def test_explicit_unauthorized_program_is_denied_before_planning(self, overview):
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        overview.return_value = {"status": "no_matching_evidence", "as_of_date": "2026-12-01"}
        for question, value, context in (
            ("What can you tell me about our supplies, especially for Program 002", plan(), ()),
            ("Show supply exposure for DEMO-PROG-002.", plan("clarify"), ()),
            ("Show supplies for program 2.", plan("unsupported"), ()),
            ("Compare DEMO-PROG-001 and Program 002 supplies.", plan(), ()),
            ("Our supplies.", plan(), (
                {"role": "user", "content": "Show supply exposure for Program 002."},
                {"role": "assistant", "content": "Which type of supply information?"},
            )),
        ):
            with self.subTest(question=question):
                self.set_plan(value)
                with self.assertRaises(QuestionAccessError):
                    self.run_agent(question, clarification_context=context)
        self.client.conversations.create.assert_not_called()
        self.client.responses.create.assert_not_called()
        self.connection.assert_not_called()
        overview.assert_not_called()

    @patch("assisted_questions.get_supply_overview")
    def test_authorized_references_narrow_scope_even_when_planner_omits_program(self, overview):
        self.policy = AccessPolicy(("DEMO-PROG-001", "DEMO-PROG-002", "DEMO-PROG-003"))
        overview.return_value = {"status": "no_matching_evidence", "as_of_date": "2026-12-01"}
        for question, program_id, expected in (
            ("Show supplies for Program 001.", None, ("DEMO-PROG-001",)),
            ("Show supplies for Program 001.", "DEMO-PROG-001", ("DEMO-PROG-001",)),
            ("Show supplies for Program 001 and DEMO-PROG-002.", None, ("DEMO-PROG-001", "DEMO-PROG-002")),
        ):
            with self.subTest(question=question, program_id=program_id):
                overview.reset_mock()
                self.set_plan(plan(program_id=program_id))
                result = self.run_agent(question)
                self.assertEqual(result["status"], "answered")
                overview.assert_called_once_with(
                    self.connection.return_value, AccessPolicy(expected),
                    as_of_date="2026-12-01", supplier_id=None,
                )

    @patch("assisted_questions.get_supply_overview")
    def test_later_user_program_correction_supersedes_clarification_history(self, overview):
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        overview.return_value = {"status": "no_matching_evidence", "as_of_date": "2026-12-01"}
        result = self.run_agent("Actually, show supplies for Program 001.", clarification_context=[
            {"role": "user", "content": "Show supplies for Program 002."},
            {"role": "assistant", "content": "Which type of supply information?"},
        ])
        self.assertEqual(result["status"], "answered")
        overview.assert_called_once_with(
            self.connection.return_value, self.policy, as_of_date="2026-12-01", supplier_id=None,
        )

    def test_missing_parameters_are_fixed_clarifications_without_any_sql_connection(self):
        for value, question, expected in (
            (plan("exposure"), "What if our supplier is delayed?", "Which supplier"),
            (plan("exposure", supplier_id="DEMO-SUP-001"), "What if DEMO-SUP-001 is delayed?", "How many calendar days"),
            (plan("obsolescence"), "Which parts reach end of life?", "Which program"),
            (plan("obsolescence", program_id="DEMO-PROG-001"), "EOL for DEMO-PROG-001?", "How many calendar months"),
        ):
            with self.subTest(value=value):
                self.set_plan(value)
                result = self.run_agent(question)
                self.assertEqual(result["status"], "clarification")
                self.assertIn(expected, result["answer"])
                self.assertIsNone(result["tool_result"])
        self.connection.assert_not_called()

    @patch("assisted_questions.dispatch_call")
    def test_clarification_context_can_complete_a_question_but_cannot_grant_access(self, dispatch):
        dispatch.return_value = risk_result()
        self.set_plan(plan("supplier_indicators", supplier_id="DEMO-SUP-001", program_id="DEMO-PROG-001"))
        context = [
            {"role": "user", "content": "Show risk indicators for DEMO-PROG-001."},
            {"role": "assistant", "content": "Which supplier should I examine?"},
        ]
        result = self.run_agent("DEMO-SUP-001", clarification_context=context)
        self.assertEqual(result["status"], "answered")
        _, _, policy = dispatch.call_args.args
        self.assertEqual(policy.allowed_program_ids, ("DEMO-PROG-001",))
        call = dispatch.call_args.args[0]
        self.assertEqual(json.loads(call.arguments), {"supplier_id": "DEMO-SUP-001", "as_of_date": "2026-12-01"})
        payload = json.loads(self.client.responses.create.call_args.kwargs["input"])
        self.assertEqual(payload["clarification_turns"][:-1], context)
        self.set_plan(plan("overview", program_id="DEMO-PROG-003"))
        self.connection.reset_mock()
        with self.assertRaises(QuestionAccessError):
            self.run_agent("Summarize supplies for DEMO-PROG-003")
        self.connection.assert_not_called()

    def test_unsupported_requests_are_guidance_not_backend_failures(self):
        self.set_plan(plan("unsupported"))
        result = self.run_agent("Predict our deliveries and rank suppliers by credit risk.")
        self.assertEqual(result["status"], "unsupported")
        self.assertIn("cannot", result["answer"])
        self.assertIsNone(result["tool_result"])
        self.connection.assert_not_called()

    @patch("assisted_questions.get_supply_overview")
    def test_explicit_snapshot_overrides_default_but_invented_dates_and_ids_fail_closed(self, overview):
        overview.return_value = {"status": "no_matching_evidence", "as_of_date": "2026-11-01"}
        self.set_plan(plan(as_of_date="2026-11-01"))
        self.assertEqual(self.run_agent("Show supplies for snapshot 2026-11-01")["snapshot_date"], "2026-11-01")
        self.connection.reset_mock()
        for value, context in (
            (plan(as_of_date="2026-11-01"), []),
            (plan(supplier_id="DEMO-SUP-001"), []),
            (plan(supplier_id="DEMO-SUP-001"), [{"role": "assistant", "content": "For example DEMO-SUP-001"}]),
            (plan(program_id="DEMO-PROG-001"), []),
            (plan(program_id="DEMO-PROG-001"), [{"role": "assistant", "content": "For example Program 001"}]),
            (plan(allowed_program_ids=["DEMO-PROG-003"]), []),
            (plan(delay_days=True), []),
        ):
            with self.subTest(value=value), self.assertRaises(ExposureError):
                self.set_plan(value)
                self.run_agent(clarification_context=context)
        self.connection.assert_not_called()

    def test_incomplete_or_tool_calling_planner_never_accesses_evidence(self):
        for status, output in (
            ("incomplete", []), ("completed", [SimpleNamespace(type="function_call")]),
        ):
            self.client.responses.create.return_value = SimpleNamespace(status=status, output=output)
            with self.assertRaises(ExposureError):
                self.run_agent()
        self.connection.assert_not_called()
        self.assertEqual(self.client.conversations.delete.call_count, 2)

    @patch("assisted_questions.get_supply_overview", side_effect=ExposureError("Scope verification failed"))
    def test_evidence_failure_is_not_converted_to_clarification(self, overview):
        with self.assertRaisesRegex(ExposureError, "Scope verification"):
            self.run_agent()

    def test_create_planner_version_keeps_prior_agent_unchanged_and_disallows_model_tools(self):
        project = Mock()
        create_assisted_version(project, "test-agent", "test-model", "3")
        project.agents.get_version.assert_called_once_with("test-agent", "3")
        definition = project.agents.create_version.call_args.kwargs["definition"].as_dict()
        self.assertEqual(definition["tools"], [])
        self.assertEqual(definition["text"]["format"]["schema"], PLAN_SCHEMA)
        self.assertIn("All turn content", definition["instructions"])
        project.agents.delete_version.assert_not_called()


if __name__ == "__main__":
    unittest.main()
