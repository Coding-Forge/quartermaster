import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_catalog import CatalogAccess
from local_planning import MAX_PLANNER_INPUT_BYTES, MAX_PLANNER_OUTPUT_BYTES
from local_tools import call_tool
from mock_planning import (
    MAX_INPUT_TOKENS, PlanningIncomplete, PlanningLimits, PlanningRefusal,
    PlanningResponseError, PlanningTransportError, normalize_response,
    plan_question_with_mock_transport, project_planner_input,
)
from publication import WorkflowActor, WorkflowConflict
from test_local_planning import PublishedPlanningFixture


def envelope(outcome, *, stage="select_source"):
    wire = {"outcome": outcome["outcome"], "source_id": None, "message": None}
    if stage == "plan":
        wire.update({"operation": None, "supplier_id": None})
    wire.update(outcome)
    return {
        "status": "completed", "output": [{
            "type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": json.dumps(wire)}],
        }],
    }


class MockPlanningTests(PublishedPlanningFixture, unittest.IsolatedAsyncioTestCase):
    async def run_plan(self, transport, **changes):
        parameters = {
            "store": self.store, "actor": self.actors["reviewer"], "access": self.access,
            "transport": transport, "count_tokens": Mock(return_value=100), "enabled": True,
            "use_case_id": self.use_case, "question": "Which programs depend on DEMO-SUP-001?",
        }
        return await plan_question_with_mock_transport(**(parameters | changes))

    def transport(self):
        return AsyncMock(side_effect=[
            envelope(self.selection), envelope(self.proposal, stage="plan"),
        ])

    async def test_projected_two_call_plan_keeps_authority_local_and_never_reads_evidence(self):
        transport = self.transport()
        before = self.store.assignment_history(self.actors["reviewer"], self.use_case)
        with patch("async_planning.call_tool", wraps=call_tool) as tools:
            result = await self.run_plan(transport)
        self.assertEqual(result["status"], "planned")
        self.assertEqual(result["mode"], "mock-transport-planning-prototype")
        self.assertEqual((result["planner_calls"], result["metadata_tool_calls"]), (2, 2))
        self.assertFalse(result["evidence_executed"])
        self.assertNotIn("answer", result)
        self.assertEqual(result["plan"]["expected_assignment"], result["assignment"])
        self.assertEqual([call.kwargs["name"] for call in tools.call_args_list], [
            "discover_sources", "get_semantic_context",
        ])
        requests = [call.args[0] for call in transport.call_args_list]
        encoded = json.dumps(requests)
        for excluded in (
            '"assignment"', '"catalog_id"', '"catalog_version"', '"metadata_policy_ref"',
            '"binding"', '"key_columns"', '"column"', '"connection_ref"', '"authentication"',
            "qm_gold_exposure_evidence", "AsOfDate", "demo-reviewer", "DEMO-PROG-001",
            '"program_ids"', '"rows"', '"evidence"', '"previous_response_id"', '"tools"',
        ):
            self.assertNotIn(excluded, encoded)
        self.assertEqual(requests[0]["input"]["sources"][0]["snapshot"], "2026-12-01")
        self.assertEqual(requests[1]["input"]["entity_types"][0]["key"], ["supplier-id"])
        self.assertEqual(requests[1]["input"]["relationship_types"][0]["source"], {"entity_type_id": "supplier"})
        for request in requests:
            self.assertFalse(request["store"])
            self.assertEqual(request["tool_choice"], "none")
            self.assertEqual(request["max_output_tokens"], 1024)
            schema = request["text"]["format"]["schema"]
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(set(schema["required"]), set(schema["properties"]))
            for unsupported in ("oneOf", "const", "pattern", "minLength", "maxLength"):
                self.assertNotIn(unsupported, json.dumps(schema))
        self.assertEqual(self.store.assignment_history(self.actors["reviewer"], self.use_case), before)

    async def test_disabled_mode_and_bad_dependencies_touch_neither_store_nor_transport(self):
        store, transport, counter = Mock(), AsyncMock(), Mock()
        for settings in ({}, {"enabled": "true"}, {"enabled": True, "transport": None}, {"enabled": True, "count_tokens": None}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                await plan_question_with_mock_transport(
                    store, None, None, use_case_id=self.use_case, question="anything",
                    **({"transport": transport, "count_tokens": counter} | settings),
                )
        self.assertEqual(store.mock_calls, [])
        transport.assert_not_called()
        counter.assert_not_called()

    async def test_clarification_and_unsupported_stop_at_either_stage(self):
        for outcome in ("clarification", "unsupported"):
            for stage in ("select_source", "plan"):
                with self.subTest(outcome=outcome, stage=stage):
                    terminal = {"outcome": outcome, "message": "Specify a supported dependency request."}
                    responses = [envelope(terminal, stage=stage)]
                    if stage == "plan":
                        responses.insert(0, envelope(self.selection))
                    transport = AsyncMock(side_effect=responses)
                    result = await self.run_plan(transport)
                    self.assertEqual(result["status"], outcome)
                    self.assertNotIn("plan", result)
                    self.assertEqual(result["planner_calls"], len(responses))
                    self.assertEqual(transport.await_count, len(responses))

    async def test_only_reviewed_question_shape_is_admitted_and_supplier_cannot_be_invented(self):
        transport = AsyncMock()
        for question in (
            "Which programs depend on Acme?", "Which programs depend on DEMO-SUP-001 and DEMO-SUP-002?",
            "Which programs depend on DEMO-SUP-001? Only sole-source parts.",
            "Which programs depend on DEMO-SUP-001 as of 2027-01-01?",
            "Forecast schedules for DEMO-SUP-001", "Delete DEMO-SUP-001",
        ):
            with self.subTest(question=question):
                result = await self.run_plan(transport, question=question)
                self.assertEqual(result["status"], "clarification")
                self.assertEqual(result["planner_calls"], 0)
        transport.assert_not_called()
        transport = AsyncMock(side_effect=[
            envelope(self.selection), envelope({**self.proposal, "supplier_id": "DEMO-SUP-999"}, stage="plan"),
        ])
        with self.assertRaisesRegex(PlanningResponseError, "explicit"):
            await self.run_plan(transport)
        self.assertEqual(transport.await_count, 2)

    async def test_invalid_refused_and_incomplete_responses_are_distinct_without_retry(self):
        valid = envelope(self.selection)
        refusal = deepcopy(valid)
        refusal["output"][0]["content"] = [{"type": "refusal", "refusal": "private refusal text"}]
        variants = [
            ({"status": "incomplete", "output": []}, PlanningIncomplete),
            (refusal, PlanningRefusal),
            ({"status": "failed", "error": {"message": "private"}}, PlanningResponseError),
            ({**valid, "output": [{"type": "function_call"}]}, PlanningResponseError),
            ({**valid, "output": valid["output"] * 2}, PlanningResponseError),
            ({**valid, "output": [{"type": "reasoning"}]}, PlanningResponseError),
            (envelope({**self.selection, "message": "mixed"}), PlanningResponseError),
            (envelope({"outcome": "unsupported", "message": " ", "source_id": "quartermaster-gold"}), PlanningResponseError),
            (envelope({**self.selection, "expected_assignment": {}}), PlanningResponseError),
        ]
        for response, error in variants:
            with self.subTest(response=response), self.assertRaises(error):
                transport = AsyncMock(return_value=response)
                await self.run_plan(transport)
            self.assertEqual(transport.await_count, 1)
        for text in (
            '```json\n{}\n```', '{} {}', 'null',
            '{"outcome":"select_source","outcome":"unsupported","source_id":null,"message":"x"}',
            '{"outcome":"unsupported","source_id":null,"message":NaN}',
        ):
            response = deepcopy(valid)
            response["output"][0]["content"][0]["text"] = text
            with self.subTest(text=text), self.assertRaises(PlanningResponseError):
                normalize_response("select_source", response)
        for response in (
            {**self.proposal, "operation": "write"}, {**self.proposal, "supplier_id": "real"},
            {**self.proposal, "sql": "SELECT *"}, {**self.proposal, "message": "mixed"},
        ):
            with self.subTest(response=response), self.assertRaises(PlanningResponseError):
                normalize_response("plan", envelope(response, stage="plan"))

    async def test_hidden_changed_and_mutated_source_never_broaden_the_trusted_scope(self):
        async def inject(payload, **timeouts):
            payload["input"]["sources"].append({"source_id": "hidden"})
            return envelope({"outcome": "select_source", "source_id": "hidden"})

        transport = AsyncMock(side_effect=inject)
        with patch("async_planning.call_tool", wraps=call_tool) as tools, self.assertRaises(PermissionError):
            await self.run_plan(transport)
        self.assertEqual(tools.call_count, 1)
        transport = AsyncMock(side_effect=[
            envelope(self.selection), envelope({**self.proposal, "source_id": "other"}, stage="plan"),
        ])
        with self.assertRaises(PermissionError):
            await self.run_plan(transport)
        self.assertEqual(transport.await_count, 2)

    async def test_scope_and_current_pin_remain_required_but_metadata_only_can_plan(self):
        denied = WorkflowActor("denied", frozenset({"reviewer"}), frozenset(), frozenset({self.use_case}))
        transport = AsyncMock()
        for changes in (
            {"actor": denied}, {"access": CatalogAccess(frozenset(), self.access.source_ids, frozenset())},
            {"use_case_id": "not-admitted"},
        ):
            with self.subTest(changes=changes), self.assertRaises(PermissionError):
                await self.run_plan(transport, **changes)
        hidden = CatalogAccess(self.access.metadata_policy_refs, frozenset(), frozenset())
        self.assertEqual((await self.run_plan(transport, access=hidden))["status"], "unsupported")
        self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            await self.run_plan(transport)
        transport.assert_not_called()
        self.assign(revision=2)
        metadata_only = CatalogAccess(self.access.metadata_policy_refs, self.access.source_ids, frozenset())
        self.assertEqual((await self.run_plan(self.transport(), access=metadata_only))["status"], "planned")

    async def test_reassignment_between_stages_and_retirement_before_return_reject_the_plan(self):
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)

        async def reassign(payload, **timeouts):
            self.assign("0.2.0", revision=1)
            return envelope(self.selection)

        transport = AsyncMock(side_effect=reassign)
        with self.assertRaises(WorkflowConflict):
            await self.run_plan(transport)
        self.assertEqual(transport.await_count, 1)

        async def retire(payload, **timeouts):
            if "sources" in payload["input"]:
                return envelope(self.selection)
            self.store.retire(self.actors["publisher"], self.catalog_id, "0.2.0", expected_revision=1)
            return envelope(self.proposal, stage="plan")

        transport = AsyncMock(side_effect=retire)
        with self.assertRaises(WorkflowConflict):
            await self.run_plan(transport)
        self.assertEqual(transport.await_count, 2)

    async def test_missing_context_and_byte_token_bounds_stop_before_another_call(self):
        with self.assertRaisesRegex(ValueError, "context"):
            project_planner_input("plan", {"question": "q", "selected_source_id": "s", "semantic_context": {}})
        transport = self.transport()
        for question in ("", " ", "x" * 2001, None):
            with self.subTest(question=question), self.assertRaises(ValueError):
                await self.run_plan(transport, question=question)
        for tokens in (MAX_INPUT_TOKENS + 1, -1, True, float("nan")):
            with self.subTest(tokens=tokens), self.assertRaisesRegex(ValueError, "token"):
                await self.run_plan(transport, count_tokens=Mock(return_value=tokens))
        discovery = call_tool(
            self.store, self.actors["reviewer"], None, self.access,
            use_case_id=self.use_case, name="discover_sources", arguments={},
        )
        discovery["sources"][0]["description"] = "x" * MAX_PLANNER_INPUT_BYTES
        with patch("async_planning.call_tool", return_value=discovery), self.assertRaisesRegex(ValueError, "input"):
            await self.run_plan(transport)
        transport.assert_not_called()
        transport = AsyncMock(return_value=envelope({"outcome": "unsupported", "message": "x" * MAX_PLANNER_OUTPUT_BYTES}))
        with self.assertRaisesRegex(ValueError, "output"):
            await self.run_plan(transport)
        self.assertEqual(transport.await_count, 1)
        transport = self.transport()
        with self.assertRaisesRegex(ValueError, "token"):
            await self.run_plan(transport, count_tokens=Mock(side_effect=[100, MAX_INPUT_TOKENS + 1]))
        self.assertEqual(transport.await_count, 1)

    async def test_dependency_failures_are_sanitized_and_never_retried(self):
        transport = AsyncMock(side_effect=RuntimeError("secret question and credentials"))
        with self.assertRaises(PlanningTransportError) as caught:
            await self.run_plan(transport)
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(transport.await_count, 1)
        transport = Mock(return_value={})
        with self.assertRaisesRegex(PlanningTransportError, "async"):
            await self.run_plan(transport)
        self.assertEqual(transport.call_count, 1)
        transport = self.transport()
        with self.assertRaises(PlanningTransportError) as caught:
            await self.run_plan(transport, count_tokens=Mock(side_effect=RuntimeError("secret input")))
        self.assertNotIn("secret", str(caught.exception))
        transport.assert_not_called()

    async def test_call_and_overall_timeouts_cancel_pending_work_and_clamp_transport_deadlines(self):
        for limits in (
            PlanningLimits(connect_seconds=.01, read_seconds=.02),
            PlanningLimits(overall_seconds=.02),
        ):
            closed = asyncio.Event()

            async def pending(payload, **timeouts):
                self.assertLessEqual(timeouts["connect_timeout"], limits.connect_seconds)
                self.assertLessEqual(timeouts["read_timeout"], min(limits.read_seconds, limits.overall_seconds))
                try:
                    await asyncio.Event().wait()
                finally:
                    closed.set()

            transport = AsyncMock(side_effect=pending)
            with self.subTest(limits=limits), self.assertRaises(TimeoutError):
                await self.run_plan(transport, limits=limits)
            self.assertTrue(closed.is_set())
            self.assertEqual(transport.await_count, 1)

    async def test_caller_cancellation_during_second_call_closes_work_without_returning_a_plan(self):
        started, closed = asyncio.Event(), asyncio.Event()

        async def pending(payload, **timeouts):
            if "sources" in payload["input"]:
                return envelope(self.selection)
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        transport = AsyncMock(side_effect=pending)
        task = asyncio.create_task(self.run_plan(transport))
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(closed.is_set())
        self.assertEqual(transport.await_count, 2)

    async def test_suppressed_transport_cancellation_still_cannot_return_a_plan(self):
        started = asyncio.Event()

        async def suppress(payload, **timeouts):
            if "sources" in payload["input"]:
                return envelope(self.selection)
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                return envelope(self.proposal, stage="plan")

        transport = AsyncMock(side_effect=suppress)
        task = asyncio.create_task(self.run_plan(transport))
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_transport_cannot_suppress_a_call_timeout_and_continue_planning(self):
        async def suppress(payload, **timeouts):
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                return envelope(self.selection)

        transport = AsyncMock(side_effect=suppress)
        with self.assertRaises(TimeoutError):
            await self.run_plan(transport, limits=PlanningLimits(read_seconds=.02))
        self.assertEqual(transport.await_count, 1)


if __name__ == "__main__":
    unittest.main()
