"""Planning tests: mock model outcomes, actual captured supplier literal, no data execution."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from source_questions import InspectedSourcePlan, SourcePlanError, plan_source_question
from test_source_dependencies import captured_row


class SourceQuestionPlanTests(unittest.TestCase):
    def setUp(self):
        self.supplier = captured_row()["SupplierId"]
        self.pin = object()  # Explicit mock trusted pin, never model-provided.
        self.current = Mock()
        self.plan = {
            "outcome": "plan", "registration_id": "mock-registration",
            "operation": "supplier_dependencies", "supplier_id": self.supplier, "message": None,
        }
        self.model = Mock(return_value=json.dumps(self.plan))
        # Minimal MOCK inspected context; this test asserts orchestration, not source semantics.
        self.context = {"operations": ["supplier_dependencies"], "description": "Mock inspected metadata"}

    def plan_question(self, **changes):
        return plan_source_question(self.model, **{
            "question": f"Show dependencies for {self.supplier}.",
            "clarification_context": [], "offered_registration_ids": ("mock-registration",),
            "registration_id": "mock-registration", "inspected_context": self.context,
            "expected_pin": self.pin, "check_current": self.current,
        } | changes)

    def test_one_metadata_only_model_call_attaches_trusted_pin_not_model_authority(self):
        result = self.plan_question()
        self.assertIsInstance(result, InspectedSourcePlan)
        self.assertIs(result.expected_pin, self.pin)
        self.assertEqual(result.supplier_id, self.supplier)
        self.model.assert_called_once()
        _, payload, schema = self.model.call_args.args
        value = json.loads(payload)
        self.assertEqual(set(value), {
            "question", "clarification_context", "registration_id", "source_context",
        })
        self.assertEqual(value["source_context"], self.context)
        self.assertNotIn("expected_pin", value)
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(self.current.call_count, 2)

    def test_nonoffered_source_oversized_context_and_failed_pin_check_never_call_model(self):
        for changes in (
            {"offered_registration_ids": ()},
            {"clarification_context": [{"role": "user", "content": "mock"}] * 7},
            {"inspected_context": {"description": "mock metadata " * 3000}},
        ):
            with self.subTest(changes=list(changes)), self.assertRaises(SourcePlanError):
                self.plan_question(**changes)
        self.model.assert_not_called()
        self.current.side_effect = RuntimeError("mock pin revoked")
        with self.assertRaises(RuntimeError):
            self.plan_question()
        self.model.assert_not_called()

    def test_missing_supplier_cannot_be_supplied_by_assistant_and_invalid_model_outcomes_are_not_retried(self):
        with self.assertRaises(SourcePlanError):
            self.plan_question(
                question="Show recorded supplier dependencies.",
                clarification_context=[{"role": "assistant", "content": self.supplier}],
            )
        self.model.assert_called_once()
        # Remove fields or alter collaborator outcomes, never invent alternate business IDs.
        for mutation in (
            lambda value: value.pop("operation"),
            lambda value: value.update(outcome="answered"),
            lambda value: value.update(expected_pin="mock-model-authority"),
            lambda value: value.update(message="mock answer posing as plan"),
        ):
            self.model.reset_mock()
            invalid = dict(self.plan)
            mutation(invalid)
            self.model.return_value = json.dumps(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(SourcePlanError):
                self.plan_question()
            self.model.assert_called_once()

    def test_clarify_or_decline_returns_no_evidence_and_does_not_repeat_model_prose(self):
        for outcome, expected in (("clarify", "clarification"), ("unsupported", "unsupported")):
            self.model.reset_mock()
            self.model.return_value = json.dumps({
                "outcome": outcome, "registration_id": None, "operation": None,
                "supplier_id": None, "message": "mock model prose is not checked source evidence",
            })
            result = self.plan_question(question="Show dependencies.")
            self.assertEqual(result["status"], expected)
            self.assertIsNone(result["tool_result"])
            self.assertNotIn("mock model prose", result["answer"])
            self.model.assert_called_once()


if __name__ == "__main__":
    unittest.main()
