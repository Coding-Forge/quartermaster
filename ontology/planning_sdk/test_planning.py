import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_planning import PlanningIncomplete, PlanningLimits, PlanningRefusal, PlanningResponseError, PlanningTransportError
from contracts.test_local_planning import PublishedPlanningFixture
from local_catalog import CatalogAccess
from local_tools import call_tool
from planning_sdk.adapter import PlannerSettings
from planning_sdk.planning import plan_question_with_sdk
from planning_sdk.qualification import QualificationError, validate_qualification
from publication import WorkflowActor, WorkflowConflict
from test_adapter import MockSdkFixture, response
from test_qualification import TARGET, mock_qualification


def sdk_response(outcome):
    result = Mock()
    result.model_dump.return_value = response(outcome)
    return result


class GovernedSdkPlanningTests(PublishedPlanningFixture, MockSdkFixture, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        PublishedPlanningFixture.setUp(self)
        MockSdkFixture.setUp(self)
        self.select = {**self.selection, "message": None}
        self.plan = {**self.proposal, "message": None}
        self.client.responses.create = AsyncMock(side_effect=[
            sdk_response(self.select), sdk_response(self.plan),
        ])
        self.qualification = mock_qualification(self.settings)

    async def run_plan(self, **changes):
        parameters = {
            "store": self.store, "actor": self.actors["reviewer"], "access": self.access,
            "use_case_id": self.use_case, "question": "Which programs depend on DEMO-SUP-001?",
            "settings": self.settings, "credential_factory": self.credentials, "count_tokens": self.counter,
            "qualification": self.qualification, "qualification_target": TARGET,
        }
        if "limits" in changes:
            parameters["qualification"] = mock_qualification(self.settings, limits=changes["limits"])
        return await plan_question_with_sdk(**(parameters | changes))

    async def test_two_stage_sdk_planning_preserves_current_pin_and_never_reads_evidence(self):
        before = self.store.assignment_history(self.actors["reviewer"], self.use_case)
        with patch("async_planning.call_tool", wraps=call_tool) as tools:
            result = await self.run_plan()
        self.assertEqual(result["mode"], "government-sdk-planning-prototype")
        self.assertEqual(result["status"], "planned")
        self.assertEqual((result["planner_calls"], result["metadata_tool_calls"]), (2, 2))
        self.assertFalse(result["evidence_executed"])
        self.assertNotIn("answer", result)
        self.assertEqual(result["plan"], {
            "operation": "supplier_dependencies", "source_id": "quartermaster-gold", "supplier_id": "DEMO-SUP-001",
            "expected_assignment": {
                "use_case_id": self.use_case, "revision": 1, "catalog_id": self.catalog_id, "catalog_version": "0.1.0",
            },
        })
        self.assertEqual([call.kwargs["name"] for call in tools.call_args_list], [
            "discover_sources", "get_semantic_context",
        ])
        arguments = [call.kwargs for call in self.client.responses.create.call_args_list]
        self.assertEqual([value["text"]["format"]["name"] for value in arguments], [
            "mock-planning-v1-select_source", "mock-planning-v1-plan",
        ])
        for forbidden in (
            '"assignment"', '"expected_assignment"', '"binding"', '"key_columns"', '"catalog_version"',
            '"connection_ref"', '"authentication"', '"program_ids"', '"rows"', '"evidence"',
            "demo-reviewer", "DEMO-PROG-001", "qm_gold_exposure_evidence",
            '"qualification"', '"test_report_ref"', '"credential_profile_ref"', '"token_counter_ref"', '"model_version"',
        ):
            self.assertNotIn(forbidden, json.dumps(arguments))
        for call in self.counter.call_args_list:
            self.assertEqual(call.args[0]["model"], "synthetic-planner")
            self.assertIsInstance(call.args[0]["input"], str)
        self.assertEqual(self.counter.call_count, 4)
        self.assertEqual(self.projects.call_count, 2)
        self.assertEqual(self.credentials.call_count, 2)
        self.assert_closed()
        self.assertEqual(self.store.assignment_history(self.actors["reviewer"], self.use_case), before)

    async def test_disabled_and_missing_dependencies_stop_before_authority_or_sdk_reads(self):
        store = Mock()
        for changes in (
            {"settings": None}, {"settings": PlannerSettings()}, {"settings": {}},
            {"credential_factory": None}, {"count_tokens": None},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                await self.run_plan(store=store, **changes)
        self.assertEqual(store.mock_calls, [])
        self.credentials.assert_not_called()
        self.projects.assert_not_called()
        self.counter.assert_not_called()

    async def test_denied_unassigned_and_retired_pins_stop_before_sdk_or_tokens(self):
        denied = WorkflowActor("denied", frozenset({"reviewer"}), frozenset(), frozenset({self.use_case}))
        for changes in (
            {"actor": denied}, {"use_case_id": "not-admitted"},
            {"access": CatalogAccess(frozenset(), self.access.source_ids, self.access.program_ids)},
        ):
            with self.subTest(changes=changes), self.assertRaises(PermissionError):
                await self.run_plan(**changes)
        self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            await self.run_plan()
        self.assign(revision=2)
        self.store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            await self.run_plan()
        self.credentials.assert_not_called()
        self.projects.assert_not_called()
        self.counter.assert_not_called()

    async def test_empty_admission_and_unreviewed_questions_stop_without_sdk_calls_but_metadata_only_can_plan(self):
        hidden = CatalogAccess(self.access.metadata_policy_refs, frozenset(), frozenset())
        self.assertEqual((await self.run_plan(access=hidden))["status"], "unsupported")
        for question in (
            "Which programs depend on a supplier?", "Which programs depend on DEMO-SUP-001 and DEMO-SUP-002?",
            "Which programs depend on DEMO-SUP-001? Only sole-source parts.", "Forecast schedules for DEMO-SUP-001",
        ):
            with self.subTest(question=question):
                result = await self.run_plan(question=question)
                self.assertEqual(result["status"], "clarification")
                self.assertEqual(result["planner_calls"], 0)
        self.credentials.assert_not_called()
        self.counter.assert_not_called()
        metadata_only = CatalogAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset())
        self.assertEqual((await self.run_plan(access=metadata_only))["status"], "planned")
        self.assert_closed()

    async def test_missing_stale_and_incompatible_qualifications_stop_before_store_tokens_or_sdk(self):
        store = Mock()
        invalid = [
            None, {}, {**self.qualification, "status": "draft"},
            {**self.qualification, "status": "live-qualified"},
            mock_qualification(self.settings, now=datetime.now(timezone.utc) - timedelta(days=3)),
        ]
        changed = deepcopy(self.qualification)
        changed["profile"]["target"]["model_version"] = "changed-version"
        invalid.append(changed)
        for record in invalid:
            with self.subTest(record=record), self.assertRaises(QualificationError):
                await self.run_plan(store=store, qualification=record)
        with self.assertRaises(QualificationError):
            await self.run_plan(store=store, qualification_target=None)
        self.assertEqual(store.mock_calls, [])
        self.counter.assert_not_called()
        self.credentials.assert_not_called()
        self.projects.assert_not_called()

    async def test_qualification_expiry_between_stages_or_during_final_cleanup_returns_no_plan(self):
        now = datetime.now(timezone.utc)
        expired = now + timedelta(days=2)
        for expire_at in ("selection", "cleanup"):
            current = now

            async def responses(**arguments):
                nonlocal current
                if "sources" in json.loads(arguments["input"]):
                    if expire_at == "selection":
                        current = expired
                    return sdk_response(self.select)
                return sdk_response(self.plan)

            async def close(*arguments):
                nonlocal current
                if expire_at == "cleanup" and self.client.responses.create.await_count == 2:
                    current = expired

            self.client.responses.create.reset_mock(side_effect=True)
            self.client.responses.create.side_effect = responses
            self.client.__aexit__.side_effect = close
            with patch("planning_sdk.qualification._utc_now", side_effect=lambda: current):
                with self.subTest(expire_at=expire_at), self.assertRaises((QualificationError, PlanningTransportError)):
                    await self.run_plan()
            self.assertEqual(self.client.responses.create.await_count, 1 if expire_at == "selection" else 2)
            self.assert_closed()

    async def test_qualification_expiring_during_either_token_check_stops_before_credentials(self):
        now = datetime.now(timezone.utc)
        for expire_at_count in (1, 2):
            current = now

            def count(arguments):
                nonlocal current
                if self.counter.call_count == expire_at_count:
                    current = now + timedelta(days=2)
                return 100

            self.counter.reset_mock(side_effect=True)
            self.counter.side_effect = count
            with patch("planning_sdk.qualification._utc_now", side_effect=lambda: current):
                with self.subTest(expire_at_count=expire_at_count), self.assertRaises(PlanningTransportError):
                    await self.run_plan()
            self.assertEqual(self.counter.call_count, expire_at_count)
            self.credentials.assert_not_called()
            self.projects.assert_not_called()
            self.client.responses.create.assert_not_awaited()

    async def test_blocking_final_qualification_check_cannot_return_a_plan_after_the_overall_deadline(self):
        checks_after_second_call = 0

        def delayed_review(*arguments, **keywords):
            nonlocal checks_after_second_call
            validate_qualification(*arguments, **keywords)
            if self.client.responses.create.await_count == 2:
                checks_after_second_call += 1
                if checks_after_second_call == 2:
                    time.sleep(1.05)

        with patch("planning_sdk.planning.validate_qualification", side_effect=delayed_review):
            with self.assertRaises(TimeoutError):
                await self.run_plan(limits=PlanningLimits(overall_seconds=1))
        self.assertEqual(self.client.responses.create.await_count, 2)
        self.assert_closed()

    async def test_terminal_sdk_outcomes_remain_metadata_only_and_do_not_trigger_followup(self):
        for outcome in ("clarification", "unsupported"):
            for stage in ("select_source", "plan"):
                terminal = {"outcome": outcome, "source_id": None, "message": "Specify one supported dependency request."}
                if stage == "plan":
                    terminal.update(operation=None, supplier_id=None)
                responses = [sdk_response(terminal)]
                if stage == "plan":
                    responses.insert(0, sdk_response(self.select))
                self.client.responses.create.reset_mock(side_effect=True)
                self.client.responses.create.side_effect = responses
                with self.subTest(outcome=outcome, stage=stage):
                    result = await self.run_plan()
                    self.assertEqual(result["status"], outcome)
                    self.assertNotIn("plan", result)
                    self.assertNotIn("answer", result)
                    self.assertFalse(result["evidence_executed"])
                    self.assertEqual(result["planner_calls"], len(responses))
                    self.assertEqual(self.client.responses.create.await_count, len(responses))

    async def test_hidden_changed_and_wrong_supplier_proposals_fail_without_fallback(self):
        for responses, error, count in (
            ([sdk_response({**self.select, "source_id": "hidden-source"})], PermissionError, 1),
            ([sdk_response(self.select), sdk_response({**self.plan, "source_id": "other-source"})], PermissionError, 2),
            ([sdk_response(self.select), sdk_response({**self.plan, "supplier_id": "DEMO-SUP-999"})], PlanningResponseError, 2),
        ):
            self.client.responses.create.reset_mock(side_effect=True)
            self.client.responses.create.side_effect = responses
            with self.subTest(responses=responses), self.assertRaises(error):
                await self.run_plan()
            self.assertEqual(self.client.responses.create.await_count, count)

    async def test_reassignment_between_stages_and_retirement_before_return_fail_closed(self):
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)

        async def reassign(**arguments):
            self.assign("0.2.0", revision=1)
            return sdk_response(self.select)

        self.client.responses.create.side_effect = reassign
        with self.assertRaises(WorkflowConflict):
            await self.run_plan()
        self.assertEqual(self.client.responses.create.await_count, 1)

        async def retire(**arguments):
            if "sources" in json.loads(arguments["input"]):
                return sdk_response(self.select)
            self.store.retire(self.actors["publisher"], self.catalog_id, "0.2.0", expected_revision=1)
            return sdk_response(self.plan)

        self.client.responses.create.reset_mock(side_effect=True)
        self.client.responses.create.side_effect = retire
        with self.assertRaises(WorkflowConflict):
            await self.run_plan()
        self.assertEqual(self.client.responses.create.await_count, 2)
        self.assert_closed()

    async def test_sdk_refusals_incomplete_and_malformed_responses_keep_distinct_errors_without_retry(self):
        refusal = response(self.select)
        refusal["output"][0]["content"] = [{"type": "refusal", "refusal": "synthetic refusal"}]
        for envelope, error in (
            (refusal, PlanningRefusal),
            ({"status": "incomplete", "output": []}, PlanningIncomplete),
            (response({**self.select, "expected_assignment": {"revision": 999}}), PlanningResponseError),
            ({"status": "completed", "output": [{"type": "function_call"}]}, PlanningResponseError),
        ):
            value = Mock()
            value.model_dump.return_value = envelope
            self.client.responses.create.reset_mock(side_effect=True)
            self.client.responses.create.return_value = value
            with self.subTest(envelope=envelope), self.assertRaises(error):
                await self.run_plan()
            self.assertEqual(self.client.responses.create.await_count, 1)
            self.assert_closed()

    async def test_final_sdk_token_bound_stops_before_second_client_and_never_retries_dependencies(self):
        self.counter.side_effect = [100, 100, 8193]
        with self.assertRaises(PlanningTransportError):
            await self.run_plan()
        self.assertEqual(self.client.responses.create.await_count, 1)
        self.assertEqual(self.credentials.call_count, 1)
        self.counter.side_effect = None
        self.client.responses.create.reset_mock(side_effect=True)
        self.client.responses.create.side_effect = RuntimeError("secret question and token")
        with self.assertRaises(PlanningTransportError) as caught:
            await self.run_plan()
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(self.client.responses.create.await_count, 1)
        self.assert_closed()

    async def test_overall_deadline_and_second_stage_cancellation_close_sdk_work_without_a_plan(self):
        started, closed = asyncio.Event(), asyncio.Event()

        async def pending(**arguments):
            if "sources" in json.loads(arguments["input"]):
                return sdk_response(self.select)
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        self.client.responses.create.side_effect = pending
        with self.assertRaises(TimeoutError):
            await self.run_plan(limits=PlanningLimits(overall_seconds=1))
        self.assertTrue(closed.is_set())
        self.assertEqual(self.client.responses.create.await_count, 2)
        self.assert_closed()
        started.clear()
        closed.clear()
        self.client.responses.create.reset_mock(side_effect=True)
        self.client.responses.create.side_effect = pending
        task = asyncio.create_task(self.run_plan())
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(closed.is_set())
        self.assertEqual(self.client.responses.create.await_count, 2)
        self.assert_closed()


if __name__ == "__main__":
    unittest.main()
