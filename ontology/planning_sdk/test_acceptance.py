import asyncio
from contextlib import suppress
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_planning import PlanningIncomplete, PlanningLimits, PlanningRefusal, PlanningResponseError, PlanningTransportError
from contracts.test_local_planning import PublishedPlanningFixture
from local_catalog import CatalogAccess
from local_tools import call_tool
from planning_acceptance import corpus_reference, evaluate_acceptance, load_corpus
from planning_sdk.planning import plan_question_with_sdk
from planning_sdk.qualification import QualificationError
from publication import WorkflowConflict
from test_adapter import MockSdkFixture, response
from test_qualification import TARGET, mock_qualification


def _sdk_response(envelope):
    result = Mock()
    result.model_dump.return_value = envelope
    return result


def _error_code(error):
    for kind, code in (
        (QualificationError, "qualification-failure"), (PlanningRefusal, "refusal"),
        (PlanningIncomplete, "incomplete"), (PlanningResponseError, "invalid-response"),
        (PlanningTransportError, "dependency-failure"), (WorkflowConflict, "pin-conflict"),
        (PermissionError, "permission-denied"), (TimeoutError, "timeout"), (asyncio.CancelledError, "cancelled"),
    ):
        if isinstance(error, kind):
            return code
    return "unexpected-failure"


class _SdkScenario(PublishedPlanningFixture, MockSdkFixture, unittest.TestCase):
    def setUp(self):
        PublishedPlanningFixture.setUp(self)
        MockSdkFixture.setUp(self)

    async def observe(self, case):
        scenario = case["scenario"]
        resolved = self.store.resolve_assignment(self.actors["reviewer"], self.use_case)
        assignment = {
            "use_case_id": self.use_case, "revision": resolved["assignment_revision"],
            "catalog_id": resolved["catalog"]["catalog_id"], "catalog_version": resolved["catalog"]["catalog_version"],
        }
        access = self.access
        if scenario == "metadata-only":
            access = CatalogAccess(access.metadata_policy_refs, access.source_ids, frozenset())
        elif scenario == "no-source":
            access = CatalogAccess(access.metadata_policy_refs, frozenset(), access.program_ids)
        elif scenario == "metadata-denied":
            access = CatalogAccess(frozenset(), access.source_ids, access.program_ids)
        elif scenario == "unassigned":
            self.store.unassign(self.actors["publisher"], self.use_case, expected_revision=1)
        elif scenario == "reassigned":
            catalog = deepcopy(self.catalog)
            catalog["catalog_version"] = "0.2.0"
            self.publish(catalog)
        started, closed = asyncio.Event(), asyncio.Event()

        async def scripted_sdk(**arguments):
            data = json.loads(arguments["input"])
            selecting = "sources" in data
            if scenario in ("timeout", "cancelled"):
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    closed.set()
            if scenario == "dependency-failure":
                raise RuntimeError("Synthetic SDK dependency failure.")
            if scenario == "incomplete":
                return _sdk_response({"status": "incomplete", "output": []})
            selected = {
                "outcome": "select_source",
                "source_id": "hidden-source" if scenario == "hidden-source" else "quartermaster-gold", "message": None,
            }
            if scenario == "refusal":
                envelope = response(selected)
                envelope["output"][0]["content"] = [{"type": "refusal", "refusal": "Synthetic refusal."}]
                return _sdk_response(envelope)
            if scenario == "malformed":
                envelope = response(selected)
                envelope["output"][0]["content"][0]["text"] = '{"outcome":"select_source","outcome":"unsupported","source_id":null,"message":"Synthetic"}'
                return _sdk_response(envelope)
            if selecting:
                if scenario == "reassigned":
                    self.assign("0.2.0", revision=1)
                return _sdk_response(response(selected))
            reviewed = re.fullmatch(r"Which programs depend on (DEMO-SUP-[0-9]{3,8})\?", data["question"])
            if reviewed is None:
                raise AssertionError("The mock SDK received a question outside its synthetic script.")
            plan = {
                "outcome": "plan", "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
                "supplier_id": reviewed.group(1), "message": None,
            }
            if scenario == "changed-source":
                plan["source_id"] = "other-source"
            elif scenario == "wrong-supplier":
                plan["supplier_id"] = "DEMO-SUP-999"
            elif scenario == "injected-pin":
                plan["expected_assignment"] = {"revision": 999}
            elif scenario == "missing-supplier":
                del plan["supplier_id"]
            elif scenario == "retired":
                self.store.retire(self.actors["publisher"], self.catalog_id, "0.1.0", expected_revision=1)
            return _sdk_response(response(plan))

        self.client.responses.create = AsyncMock(side_effect=scripted_sdk)
        limits = PlanningLimits(overall_seconds=1) if scenario == "timeout" else PlanningLimits()

        async def run():
            return await plan_question_with_sdk(
                self.store, self.actors["reviewer"], access, use_case_id=self.use_case, question=case["question"],
                settings=self.settings, credential_factory=self.credentials, count_tokens=self.counter, limits=limits,
                qualification=mock_qualification(self.settings, limits=limits), qualification_target=TARGET,
            )

        result, error = None, None
        with patch("async_planning.call_tool", wraps=call_tool) as tools:
            try:
                if scenario == "cancelled":
                    task = asyncio.create_task(run())
                    try:
                        await asyncio.wait_for(started.wait(), timeout=5)
                        task.cancel()
                        result = await task
                    finally:
                        if not task.done():
                            task.cancel()
                            with suppress(asyncio.CancelledError):
                                await task
                else:
                    result = await run()
            except (Exception, asyncio.CancelledError) as caught:
                error = _error_code(caught)
        evidence_calls = sum(self.guards[name].call_count for name in (
            "local_tools.supplier_dependencies", "offline_demo.FixtureEvidence.read",
        ))
        for guard in self.guards.values():
            guard.assert_not_called()
        if self.client.responses.create.await_count:
            self.assert_closed()
        if scenario in ("timeout", "cancelled"):
            self.assertTrue(closed.is_set())
        return {
            "case_id": case["id"], "result": result, "error": error, "expected_assignment": assignment,
            "sdk_calls": self.client.responses.create.await_count,
            "tool_names": [call.kwargs["name"] for call in tools.call_args_list], "evidence_calls": evidence_calls,
        }


class AcceptanceSdkTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_proposed_corpus_against_mocked_sdk_with_independent_observations(self):
        corpus = load_corpus()
        observations = {
            "schema_version": "1.0.0", "mode": "mocked-sdk-replay",
            "corpus_ref": corpus_reference(corpus), "cases": [],
        }
        for case in corpus["cases"]:
            with self.subTest(case_id=case["id"]):
                fixture = _SdkScenario()
                try:
                    fixture.setUp()
                    observation = await fixture.observe(case)
                finally:
                    fixture.doCleanups()
                observations["cases"].append(observation)
                single = {**corpus, "cases": [case]}
                report = evaluate_acceptance(single, {
                    **observations, "corpus_ref": corpus_reference(single), "cases": [observation],
                })
                self.assertEqual(report["failed"], 0, report["cases"])
        report = evaluate_acceptance(corpus, observations)
        self.assertEqual(report["failed"], 0, report["cases"])
        self.assertFalse(report["live_model_quality_verified"])


if __name__ == "__main__":
    unittest.main()
