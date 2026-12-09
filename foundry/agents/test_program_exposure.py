from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from program_exposure import (
    AccessPolicy, COMBINED_ANSWER_SCHEMA, RISK_ENABLED_ANSWER_SCHEMA, ExposureError,
    create_obsolescence_version, create_supplier_risk_version,
    dispatch_call, render_answer,
    run_question, validate_answer,
)


def tool_result():
    return {
        "status": "ok",
        "supplier_id": "DEMO-SUP-001",
        "as_of_date": "2026-12-01",
        "hypothetical_delay_days": 60,
        "dataset_version": "quartermaster-starter-v1",
        "authorized_program_scope": ["DEMO-PROG-001"],
        "programs": [{
            "program_id": "DEMO-PROG-001",
            "exposed_part_count": 1,
            "sole_source_part_count": 1,
            "eol_part_count": 0,
            "evidence": [{
                "part_number": "DEMO-PART-001", "bom_id": "DEMO-BOM-001",
                "sources": {"bom": {"table": "qm_bronze_bom"}},
            }],
        }],
        "schedule_impact_calculated": False,
    }


def answer():
    return {
        "status": "ok", "supplier_id": "DEMO-SUP-001",
        "as_of_date": "2026-12-01", "hypothetical_delay_days": 60,
        "dataset_version": "quartermaster-starter-v1",
        "program_ids": ["DEMO-PROG-001"], "bom_ids": ["DEMO-BOM-001"],
        "schedule_impact_calculated": False,
    }


def function_call(**changes):
    fields = {
        "type": "function_call", "name": "get_program_exposure", "call_id": "call-test",
        "arguments": json.dumps({
            "supplier_id": "DEMO-SUP-001", "delay_days": 60, "as_of_date": "2026-12-01",
        }),
    }
    return SimpleNamespace(**(fields | changes))


def lifecycle_result():
    return {
        "status": "ok", "program_id": "DEMO-PROG-001", "as_of_date": "2026-12-01",
        "horizon_months": 18, "horizon_end_date": "2028-06-01",
        "dataset_version": "quartermaster-lifecycle-v1",
        "dependency_dataset_version": "quartermaster-starter-v1",
        "authorized_program_scope": ["DEMO-PROG-001"],
        "parts": [{
            "part_number": "DEMO-PART-001", "supplier_id": "DEMO-SUP-001",
            "bom_id": "DEMO-BOM-001", "end_of_life_date": "2027-06-01",
            "sources": {
                "bom": {"table": "qm_silver_bom", "record_id": "DEMO-BOM-001"},
                "lifecycle": {"table": "qm_bronze_part_lifecycle", "record_id": "DEMO-LIFE-001"},
            },
        }],
        "unknown_eol_part_ids": [], "already_eol_part_ids": [],
        "schedule_impact_calculated": False,
    }


def lifecycle_answer():
    result = lifecycle_result()
    result.pop("authorized_program_scope")
    result["parts"] = [{
        key: part[key] for key in ("part_number", "bom_id", "end_of_life_date")
    } for part in result["parts"]]
    return {"tool_name": "get_obsolescence_exposure", "exposure": None, "obsolescence": result}


def risk_result():
    return {
        "status": "ok", "supplier_id": "DEMO-SUP-001", "as_of_date": "2026-12-01",
        "dataset_version": "quartermaster-risk-indicators-v1",
        "dependency_dataset_version": "quartermaster-starter-v1",
        "authorized_program_scope": ["DEMO-PROG-001"], "program_ids": ["DEMO-PROG-001"],
        "part_count": 1, "sole_source_part_count": 1, "eol_part_count": 0,
        "open_po_count": 1, "overdue_open_po_count": 0,
        "sole_source_part_share": 1.0, "eol_part_share": 0.0, "overdue_open_po_share": 0.0,
        "open_po_ids": ["DEMO-PO-009"], "overdue_po_ids": [],
        "risk_score_calculated": False, "schedule_impact_calculated": False,
        "parts": [{
            "part_number": "DEMO-PART-001", "bom_ids": ["DEMO-BOM-001"],
            "sources": {"part": {"table": "qm_silver_part", "record_id": "DEMO-PART-001"}},
            "open_purchase_orders": [{
                "po_number": "DEMO-PO-009", "promise_date": "2026-12-29", "overdue": False,
                "source": {"table": "qm_silver_purchase_order", "record_id": "DEMO-PO-009"},
            }],
        }],
    }


def risk_answer():
    result = risk_result()
    result.pop("authorized_program_scope")
    result.pop("parts")
    for key in ("sole_source_part_share", "eol_part_share", "overdue_open_po_share"):
        result.pop(key)
    result.update(part_numbers=["DEMO-PART-001"], bom_ids=["DEMO-BOM-001"])
    return {
        "tool_name": "get_supplier_risk_drivers", "exposure": None,
        "obsolescence": None, "supplier_risk": result,
    }


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.policy = AccessPolicy(("DEMO-PROG-001",))
        self.connection = Mock()
        self.client = Mock()
        self.client.conversations.create.return_value.id = "conversation-test"
        self.client.responses.create.side_effect = [
            SimpleNamespace(status="completed", output=[function_call()]),
            SimpleNamespace(status="completed", output=[], output_text=json.dumps(answer())),
        ]

    def run_agent(
        self, question="Supplier DEMO-SUP-001 delayed 60 days, snapshot 2026-12-01.",
        agent_version="1",
    ):
        return run_question(
            self.client, self.connection, self.policy,
            agent_name="test-agent", agent_version=agent_version, question=question,
        )

    @patch("program_exposure.get_program_exposure")
    def test_round_trip_uses_trusted_policy_pinned_version_and_cleanup(self, lookup):
        lookup.return_value = tool_result()
        result = self.run_agent()
        lookup.assert_called_once_with(
            self.connection, self.policy, supplier_id="DEMO-SUP-001",
            delay_days=60, as_of_date="2026-12-01",
        )
        self.assertIn("qm_bronze_bom / DEMO-BOM-001", result["answer"])
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.assertIn("not calculated", result["answer"])
        requests = self.client.responses.create.call_args_list
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0].kwargs["extra_body"]["agent_reference"]["version"], "1")
        self.assertEqual(requests[1].kwargs["tool_choice"], "none")
        self.assertEqual(requests[1].kwargs["input"][0]["call_id"], "call-test")
        self.client.conversations.delete.assert_called_once_with(conversation_id="conversation-test")

    @patch("program_exposure.get_program_exposure")
    def test_dispatch_rejects_unknown_tools_and_model_supplied_scope(self, lookup):
        for call in (
            function_call(name="execute_sql"),
            function_call(arguments="not-json"),
            function_call(arguments="[]"),
            function_call(arguments=json.dumps({
                "supplier_id": "DEMO-SUP-001", "delay_days": 60,
                "as_of_date": "2026-12-01", "allowed_program_ids": ["DEMO-PROG-002"],
            })),
        ):
            with self.subTest(call=call), self.assertRaises(ExposureError):
                dispatch_call(call, self.connection, self.policy)
        lookup.assert_not_called()

    def test_answer_must_match_exact_authorized_evidence(self):
        self.assertEqual(validate_answer(json.dumps(answer()), tool_result()), answer())
        for changes in (
            {"program_ids": ["DEMO-PROG-001", "DEMO-PROG-002"]},
            {"bom_ids": ["DEMO-BOM-005"]},
            {"schedule_impact_calculated": True},
            {"hypothetical_delay_days": True},
            {"as_of_date": "2026-12-08"},
            {"commentary": "Program schedule slips 60 days"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ExposureError):
                validate_answer(json.dumps(answer() | changes), tool_result())
        with self.assertRaises(ExposureError):
            validate_answer("unstructured prose", tool_result())

    @patch("program_exposure.get_program_exposure")
    def test_incomplete_or_unbounded_tool_requests_fail_with_cleanup(self, lookup):
        for status, output in (
            ("completed", [function_call(), function_call(call_id="call-two")]),
            ("incomplete", [function_call()]),
        ):
            with self.subTest(status=status, count=len(output)):
                self.client.reset_mock()
                self.client.responses.create.side_effect = [
                    SimpleNamespace(status=status, output=output)
                ]
                with self.assertRaises(ExposureError):
                    self.run_agent()
                self.client.conversations.delete.assert_called_once()
        lookup.assert_not_called()

    def test_completed_response_without_a_tool_returns_guidance_not_an_outage(self):
        self.client.responses.create.side_effect = [
            SimpleNamespace(status="completed", output=[], output_text="Untrusted model prose"),
        ]
        result = self.run_agent(question="What can you tell me about our supplies?")
        self.assertEqual(result["status"], "clarification")
        self.assertIsNone(result["tool_result"])
        self.assertIn("supplier ID", result["answer"])
        self.assertNotIn("Untrusted", result["answer"])
        self.connection.cursor.assert_not_called()
        self.client.conversations.delete.assert_called_once()

    @patch("program_exposure.get_program_exposure", side_effect=ExposureError("SQL scope check failed"))
    def test_sql_failure_never_gets_a_fabricated_answer(self, lookup):
        with self.assertRaisesRegex(ExposureError, "SQL scope"):
            self.run_agent()
        self.assertEqual(self.client.responses.create.call_count, 1)
        self.client.conversations.delete.assert_called_once()

    @patch("program_exposure.get_program_exposure")
    def test_unverified_final_response_is_not_rendered(self, lookup):
        lookup.return_value = tool_result()
        self.client.responses.create.side_effect = [
            SimpleNamespace(status="completed", output=[function_call()]),
            SimpleNamespace(status="completed", output=[], output_text=json.dumps(
                answer() | {"program_ids": ["DEMO-PROG-002"]}
            )),
        ]
        with self.assertRaisesRegex(ExposureError, "differs"):
            self.run_agent()
        self.client.conversations.delete.assert_called_once()

    def test_no_matching_results_render_with_limitations(self):
        result = deepcopy(tool_result())
        result.update(status="no_matching_exposure", programs=[], dataset_version=None)
        text = render_answer(result)
        self.assertIn("not proof of no impact", text)
        self.assertIn("not calculated", text)

    @patch("program_exposure.get_obsolescence_exposure")
    def test_obsolescence_round_trip_uses_same_policy_and_verified_dates(self, lookup):
        lookup.return_value = lifecycle_result()
        call = function_call(
            name="get_obsolescence_exposure",
            arguments=json.dumps({
                "program_id": "DEMO-PROG-001", "horizon_months": 18, "as_of_date": "2026-12-01",
            }),
        )
        self.client.responses.create.side_effect = [
            SimpleNamespace(status="completed", output=[call]),
            SimpleNamespace(status="completed", output=[], output_text=json.dumps(lifecycle_answer())),
        ]
        result = self.run_agent(
            "Which sole-source parts on DEMO-PROG-001 reach EOL within 18 months of 2026-12-01?",
            agent_version="2",
        )
        lookup.assert_called_once_with(
            self.connection, self.policy, program_id="DEMO-PROG-001",
            horizon_months=18, as_of_date="2026-12-01",
        )
        self.assertIn("EOL 2027-06-01", result["answer"])
        self.assertIn("through 2028-06-01", result["answer"])
        self.assertIn("qm_bronze_part_lifecycle / DEMO-LIFE-001", result["answer"])
        self.assertIn("not manufacturer notices", result["answer"])
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.assertEqual(self.client.responses.create.call_count, 2)
        self.assertEqual(result["agent_version"], "2")
        self.client.conversations.delete.assert_called_once()

    @patch("program_exposure.get_obsolescence_exposure")
    def test_obsolescence_dispatch_rejects_scope_or_extra_arguments(self, lookup):
        arguments = {
            "program_id": "DEMO-PROG-001", "horizon_months": 18, "as_of_date": "2026-12-01",
        }
        for invalid in (
            arguments | {"allowed_program_ids": ["DEMO-PROG-002"]},
            arguments | {"sql": "SELECT * FROM anything"},
            {"program_id": "DEMO-PROG-001", "horizon_months": 18},
        ):
            with self.subTest(arguments=invalid), self.assertRaises(ExposureError):
                dispatch_call(
                    function_call(name="get_obsolescence_exposure", arguments=json.dumps(invalid)),
                    self.connection, self.policy,
                )
        lookup.assert_not_called()

    def test_obsolescence_answer_cannot_change_dates_program_or_missing_data(self):
        self.assertEqual(
            validate_answer(json.dumps(lifecycle_answer()), lifecycle_result()), lifecycle_answer(),
        )
        for changes in (
            {"program_id": "DEMO-PROG-002"},
            {"horizon_end_date": "2029-01-01"},
            {"horizon_months": 12},
            {"unknown_eol_part_ids": ["DEMO-PART-999"]},
            {"parts": [{"part_number": "DEMO-PART-001", "bom_id": "DEMO-BOM-001", "end_of_life_date": "2027-01-01"}]},
            {"schedule_impact_calculated": True},
        ):
            answer_value = lifecycle_answer()
            answer_value["obsolescence"].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ExposureError, "differs"):
                validate_answer(json.dumps(answer_value), lifecycle_result())
        one_month = lifecycle_result() | {"horizon_months": 1}
        answer_value = lifecycle_answer()
        answer_value["obsolescence"]["horizon_months"] = True
        with self.assertRaises(ExposureError):
            validate_answer(json.dumps(answer_value), one_month)

    def test_combined_schema_preserves_supplier_exposure_validation(self):
        wrapped = {"tool_name": "get_program_exposure", "exposure": answer(), "obsolescence": None}
        self.assertEqual(validate_answer(json.dumps(wrapped), tool_result()), answer())
        wrapped["obsolescence"] = lifecycle_answer()["obsolescence"]
        with self.assertRaises(ExposureError):
            validate_answer(json.dumps(wrapped), tool_result())

    def test_obsolescence_renderer_does_not_hide_unknown_past_or_missing_evidence(self):
        result = lifecycle_result() | {
            "parts": [], "status": "no_matching_obsolescence",
            "unknown_eol_part_ids": ["DEMO-PART-005"], "already_eol_part_ids": ["DEMO-PART-006"],
        }
        text = render_answer(result)
        self.assertIn("Unknown EOL dates for sole-source parts: DEMO-PART-005", text)
        self.assertIn("before the window: DEMO-PART-006", text)
        self.assertIn("not proof", text)
        result["status"] = "no_snapshot_data"
        self.assertIn("not a no-risk result", render_answer(result))

    def test_new_agent_version_is_explicit_and_uses_both_tools_and_strict_schema(self):
        project = Mock()
        create_obsolescence_version(project, "test-agent", "test-model", "1")
        project.agents.get_version.assert_called_once_with("test-agent", "1")
        project.agents.create_version.assert_called_once()
        definition = project.agents.create_version.call_args.kwargs["definition"].as_dict()
        self.assertEqual({tool["name"] for tool in definition["tools"]}, {
            "get_program_exposure", "get_obsolescence_exposure",
        })
        self.assertEqual(definition["text"]["format"]["schema"], COMBINED_ANSWER_SCHEMA)
        self.assertTrue(definition["text"]["format"]["strict"])
        self.assertIn("Never invent missing parameters", definition["instructions"])
        project.agents.delete_version.assert_not_called()

    @patch("program_exposure.get_supplier_risk_drivers")
    def test_risk_round_trip_keeps_trusted_policy_and_evidence_only_wording(self, lookup):
        lookup.return_value = risk_result()
        call = function_call(
            name="get_supplier_risk_drivers",
            arguments=json.dumps({"supplier_id": "DEMO-SUP-001", "as_of_date": "2026-12-01"}),
        )
        self.client.responses.create.side_effect = [
            SimpleNamespace(status="completed", output=[call]),
            SimpleNamespace(status="completed", output=[], output_text=json.dumps(risk_answer())),
        ]
        result = self.run_agent("What drives DEMO-SUP-001's risk as of 2026-12-01?", agent_version="3")
        lookup.assert_called_once_with(
            self.connection, self.policy, supplier_id="DEMO-SUP-001", as_of_date="2026-12-01",
        )
        self.assertIn("Sole-source parts: 1/1 (100.0%)", result["answer"])
        self.assertIn("Overdue open POs: 0/1 (0.0%)", result["answer"])
        self.assertIn("RiskScore is not used or explained", result["answer"])
        self.assertIn("qm_silver_purchase_order / DEMO-PO-009", result["answer"])
        self.assertNotIn("DEMO-PROG-002", json.dumps(result))
        self.assertEqual(self.client.responses.create.call_count, 2)
        self.client.conversations.delete.assert_called_once()

    @patch("program_exposure.get_supplier_risk_drivers")
    def test_risk_dispatch_rejects_scope_weights_and_missing_snapshot(self, lookup):
        args = {"supplier_id": "DEMO-SUP-001", "as_of_date": "2026-12-01"}
        for invalid in (
            args | {"allowed_program_ids": ["DEMO-PROG-002"]},
            args | {"weights": {"sole_source": 100}},
            {"supplier_id": "DEMO-SUP-001"},
        ):
            with self.subTest(arguments=invalid), self.assertRaises(ExposureError):
                dispatch_call(
                    function_call(name="get_supplier_risk_drivers", arguments=json.dumps(invalid)),
                    self.connection, self.policy,
                )
        lookup.assert_not_called()

    def test_risk_answer_rejects_invented_scores_counts_evidence_and_boolean_counts(self):
        self.assertEqual(validate_answer(json.dumps(risk_answer()), risk_result()), risk_answer())
        for changes in (
            {"program_ids": ["DEMO-PROG-002"]}, {"part_numbers": ["DEMO-PART-999"]},
            {"overdue_po_ids": ["DEMO-PO-009"]}, {"overdue_open_po_count": 1},
            {"sole_source_part_count": True}, {"risk_score_calculated": 0},
            {"risk_score": 75}, {"schedule_impact_calculated": True},
        ):
            value = risk_answer()
            value["supplier_risk"].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ExposureError, "indicators"):
                validate_answer(json.dumps(value), risk_result())
        value = risk_answer()
        value["exposure"] = answer()
        with self.assertRaisesRegex(ExposureError, "unexpected evidence"):
            validate_answer(json.dumps(value), risk_result())

    def test_three_tool_envelope_preserves_existing_exposure_and_eol_parity_checks(self):
        exposure = {
            "tool_name": "get_program_exposure", "exposure": answer(),
            "obsolescence": None, "supplier_risk": None,
        }
        self.assertEqual(validate_answer(json.dumps(exposure), tool_result()), answer())
        lifecycle = lifecycle_answer() | {"supplier_risk": None}
        self.assertEqual(validate_answer(json.dumps(lifecycle), lifecycle_result()), lifecycle)
        lifecycle["obsolescence"]["parts"][0]["end_of_life_date"] = "2029-01-01"
        with self.assertRaisesRegex(ExposureError, "differs"):
            validate_answer(json.dumps(lifecycle), lifecycle_result())

    def test_risk_renderer_does_not_treat_missing_pos_or_evidence_as_no_risk(self):
        result = risk_result() | {"open_po_count": 0, "overdue_open_po_share": None}
        result["parts"][0]["open_purchase_orders"] = []
        self.assertIn("undefined, not demonstrated on-time performance", render_answer(result))
        result.update(status="no_matching_evidence", parts=[])
        text = render_answer(result)
        self.assertIn("not proof of no risk", text)
        self.assertNotIn("0.0%", text)
        self.assertIn("No composite score", text)

    def test_risk_agent_version_creation_is_explicit_and_does_not_mutate_two_tool_schema(self):
        project = Mock()
        before = deepcopy(COMBINED_ANSWER_SCHEMA)
        create_supplier_risk_version(project, "test-agent", "test-model", "2")
        project.agents.get_version.assert_called_once_with("test-agent", "2")
        definition = project.agents.create_version.call_args.kwargs["definition"].as_dict()
        self.assertEqual({tool["name"] for tool in definition["tools"]}, {
            "get_program_exposure", "get_obsolescence_exposure", "get_supplier_risk_drivers",
        })
        self.assertEqual(definition["text"]["format"]["schema"], RISK_ENABLED_ANSWER_SCHEMA)
        self.assertTrue(definition["text"]["format"]["strict"])
        self.assertEqual(COMBINED_ANSWER_SCHEMA, before)
        self.assertIn("Composite scores", definition["instructions"])
        project.agents.delete_version.assert_not_called()


if __name__ == "__main__":
    unittest.main()
