import asyncio
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_planning import project_planner_input
from contracts.test_local_planning import PublishedPlanningFixture
from local_tools import call_tool
from planning_acceptance import evaluate_acceptance, load_corpus
from planning_sdk.qualification import QualificationError
from planning_sdk.qualification_run import RunPermitError, draft_mock_run_permit, run_mock_qualification
from planning_sdk.run_ledger import QualificationRunLedger, RunLedgerError, SMOKE_CASE_IDS
from test_adapter import MockSdkFixture, response
from test_qualification import TARGET, mock_qualification


def _wire(outcome):
    result = Mock()
    result.model_dump.return_value = {**response(outcome), "synthetic_debug": "never-persist-this-output"}
    return result


class QualificationRunTests(PublishedPlanningFixture, MockSdkFixture, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        PublishedPlanningFixture.setUp(self)
        MockSdkFixture.setUp(self)
        self.qualification = mock_qualification(self.settings)
        discovery = call_tool(
            self.store, self.actors["reviewer"], None, self.access,
            use_case_id=self.use_case, name="discover_sources", arguments={},
        )
        context = call_tool(
            self.store, self.actors["reviewer"], None, self.access,
            use_case_id=self.use_case, name="get_semantic_context", arguments={"source_id": "quartermaster-gold"},
        )
        corpus = load_corpus()
        self.inputs = {}
        for case in corpus["cases"]:
            if case["id"] in SMOKE_CASE_IDS:
                self.inputs[case["id"]] = {
                    "select_source": project_planner_input("select_source", {
                        "question": case["question"], "sources": discovery["sources"],
                    }),
                    "plan": project_planner_input("plan", {
                        "question": case["question"], "selected_source_id": "quartermaster-gold",
                        "semantic_context": context["context"],
                    }),
                }
        self.draft = draft_mock_run_permit(
            self.qualification, run_id="synthetic-qualification-run",
            expected_assignment=discovery["assignment"], projected_inputs=self.inputs,
        )
        self.permit = deepcopy(self.draft)
        now = datetime.now(timezone.utc)
        self.permit.update(status="mock-authorized", approval={
            "not_before": (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
            "expires_at": (now + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
            "run_approval_ref": "synthetic-mock-run-review", "synthetic_release_ref": "synthetic-projection-review",
        })
        self.ledger = QualificationRunLedger(self.store.path.with_name("qualification-run.sqlite"))
        self.client.responses.create = AsyncMock(side_effect=self.scripted_sdk)

    async def scripted_sdk(self, **arguments):
        data = json.loads(arguments["input"])
        if "sources" in data:
            return _wire({"outcome": "select_source", "source_id": "quartermaster-gold", "message": None})
        supplier = re.fullmatch(r"Which programs depend on (DEMO-SUP-[0-9]{3,8})\?", data["question"]).group(1)
        return _wire({
            "outcome": "plan", "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
            "supplier_id": supplier, "message": None,
        })

    async def run_qualification(self, **changes):
        return await run_mock_qualification(**({
            "store": self.store, "actor": self.actors["reviewer"], "access": self.access,
            "permit": self.permit, "qualification": self.qualification, "qualification_target": TARGET,
            "ledger": self.ledger, "settings": self.settings, "credential_factory": self.credentials,
            "count_tokens": self.counter, "enabled": True,
        } | changes))

    def assert_guards_unused(self):
        for guard in self.guards.values():
            guard.assert_not_called()

    async def test_three_case_run_reserves_six_attempts_and_persists_only_redacted_mock_evidence(self):
        before = self.store.assignment_history(self.actors["reviewer"], self.use_case)
        report = await self.run_qualification()
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["reserved_attempts"], 6)
        self.assertTrue(all(case["passed"] for case in report["cases"]))
        self.assertEqual(report["not_run_case_ids"], [])
        self.assertEqual(self.client.responses.create.await_count, 6)
        self.assertFalse(report["live_model_quality_verified"])
        snapshot = QualificationRunLedger(self.ledger.path).snapshot(self.permit["run_id"])
        self.assertEqual(snapshot["report"], report)
        for excluded in (
            '"question"', '"plan"', "DEMO-SUP", "never-persist-this-output",
            "synthetic-placeholder", "synthetic-projection-review",
        ):
            self.assertNotIn(excluded.encode(), self.ledger.path.read_bytes())
        payloads = json.dumps([call.kwargs for call in self.client.responses.create.call_args_list])
        for excluded in ('"run_id"', '"input_sha256"', '"approval"', '"permit_sha256"'):
            self.assertNotIn(excluded, payloads)
        self.assertEqual(self.store.assignment_history(self.actors["reviewer"], self.use_case), before)
        self.assert_guards_unused()
        self.assert_closed()

    async def test_disabled_missing_draft_expired_and_drifted_permits_do_no_store_or_sdk_work(self):
        invalid = [None, {}, self.draft, {**self.permit, "scope": "live-qualification"}]
        expired = deepcopy(self.permit)
        expired["approval"]["expires_at"] = expired["approval"]["not_before"]
        invalid.append(expired)
        drifted = deepcopy(self.permit)
        drifted["qualification_sha256"] = "0" * 64
        invalid.append(drifted)
        with patch.object(self.store, "resolve_assignment", wraps=self.store.resolve_assignment) as reads:
            with patch.object(self.ledger, "claim", wraps=self.ledger.claim) as claims:
                for permit in invalid:
                    with self.subTest(permit=permit), self.assertRaises((RunPermitError, QualificationError)):
                        await self.run_qualification(permit=permit)
                for enabled in (False, None, "true", 1):
                    with self.subTest(enabled=enabled), self.assertRaises(RunPermitError):
                        await self.run_qualification(enabled=enabled)
                with self.assertRaises(QualificationError):
                    await self.run_qualification(qualification_target={**TARGET, "model_version": "changed-version"})
                with patch.object(self.ledger, "path", self.store.path), self.assertRaises(RunPermitError):
                    await self.run_qualification()
                reads.assert_not_called()
                claims.assert_not_called()
        self.counter.assert_not_called()
        self.credentials.assert_not_called()
        self.projects.assert_not_called()

    async def test_input_hash_mismatch_stops_before_first_or_second_credential_and_never_tries_next_case(self):
        for stage, count in (("select_source", 0), ("plan", 1)):
            permit = deepcopy(self.permit)
            permit["run_id"] += f"-{stage}"
            permit["input_sha256"]["known-supplier"][stage] = "0" * 64
            self.client.responses.create.reset_mock()
            self.credentials.reset_mock()
            report = await self.run_qualification(permit=permit)
            with self.subTest(stage=stage):
                self.assertEqual(report["status"], "failed")
                self.assertIn("input-mismatch", report["cases"][0]["failure_codes"])
                self.assertEqual(report["reserved_attempts"], count)
                self.assertEqual(self.client.responses.create.await_count, count)
                self.assertEqual(self.credentials.call_count, count)
                self.assertEqual(len(report["cases"]), 1)

    async def test_exhausted_budget_stops_before_second_credential_and_is_not_refunded_or_replayed(self):
        self.permit["max_attempts"] = 1
        report = await self.run_qualification()
        self.assertIn("budget-exhausted", report["cases"][0]["failure_codes"])
        self.assertEqual(report["reserved_attempts"], 1)
        self.assertEqual(self.client.responses.create.await_count, 1)
        self.assertEqual(self.credentials.call_count, 1)
        reopened = QualificationRunLedger(self.ledger.path)
        with self.assertRaises(RunLedgerError):
            await self.run_qualification(ledger=reopened)
        self.assertEqual(reopened.snapshot(self.permit["run_id"])["reserved_attempts"], 1)
        self.assertEqual(self.client.responses.create.await_count, 1)

    async def test_credential_failure_spends_reserved_attempt_without_submitting_or_leaking_dependency_text(self):
        self.credential.__aenter__.side_effect = RuntimeError("never-persist-this-credential-error")
        report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["reserved_attempts"], 1)
        self.client.responses.create.assert_not_awaited()
        self.projects.assert_not_called()
        self.assertNotIn("never-persist", json.dumps(report))
        self.assertNotIn(b"never-persist", self.ledger.path.read_bytes())

    async def test_wrong_semantic_plan_stops_run_even_when_the_wire_schema_is_valid(self):
        async def wrong(**arguments):
            result = await self.scripted_sdk(**arguments)
            envelope = result.model_dump.return_value
            if "entity_types" in json.loads(arguments["input"]):
                wire = json.loads(envelope["output"][0]["content"][0]["text"])
                wire["supplier_id"] = "DEMO-SUP-999"
                envelope["output"][0]["content"][0]["text"] = json.dumps(wire)
            return result

        self.client.responses.create.side_effect = wrong
        report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["reserved_attempts"], 2)
        self.assertIn("invalid-response", report["cases"][0]["failure_codes"])
        self.assertEqual(len(report["not_run_case_ids"]), 2)
        self.assertEqual(self.client.responses.create.await_count, 2)
        self.assert_guards_unused()

    async def test_pin_change_blocks_followup_and_keeps_first_reservation(self):
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)

        async def reassign(**arguments):
            self.assign("0.2.0", revision=1)
            return await self.scripted_sdk(**arguments)

        self.client.responses.create.side_effect = reassign
        report = await self.run_qualification()
        self.assertIn("pin-conflict", report["cases"][0]["failure_codes"])
        self.assertEqual(report["reserved_attempts"], 1)
        self.assertEqual(self.client.responses.create.await_count, 1)

    async def test_expired_permit_snapshot_cannot_be_extended_by_mutating_the_callers_copy(self):
        now = datetime.now(timezone.utc)
        current = now

        async def expire(**arguments):
            nonlocal current
            current = now + timedelta(hours=2)
            self.permit["approval"]["expires_at"] = (now + timedelta(hours=12)).isoformat().replace("+00:00", "Z")
            return await self.scripted_sdk(**arguments)

        self.client.responses.create.side_effect = expire
        with patch("planning_sdk.qualification_run._utc_now", side_effect=lambda: current):
            report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertIn("permit-invalid", report["cases"][0]["failure_codes"])
        self.assertEqual(report["reserved_attempts"], 1)
        self.assertEqual(self.client.responses.create.await_count, 1)

    async def test_expiry_after_reservation_or_final_scoring_never_accepts_a_late_mock_pass(self):
        for phase, attempts in (("reservation", 1), ("scoring", 6)):
            permit = deepcopy(self.permit)
            permit["run_id"] += f"-{phase}"
            now = datetime.now(timezone.utc)
            current, scored = now, 0
            reserve = self.ledger.reserve

            def reserve_then_expire(*arguments):
                nonlocal current
                result = reserve(*arguments)
                if phase == "reservation":
                    current = now + timedelta(hours=2)
                return result

            def score_then_expire(*arguments):
                nonlocal current, scored
                result = evaluate_acceptance(*arguments)
                scored += 1
                if phase == "scoring" and scored == 3:
                    current = now + timedelta(hours=2)
                return result

            with (
                patch("planning_sdk.qualification_run._utc_now", side_effect=lambda: current),
                patch.object(self.ledger, "reserve", side_effect=reserve_then_expire),
                patch("planning_sdk.qualification_run.evaluate_acceptance", side_effect=score_then_expire),
            ):
                report = await self.run_qualification(permit=permit)
            with self.subTest(phase=phase):
                self.assertEqual(report["status"], "failed")
                self.assertEqual(report["reserved_attempts"], attempts)
                self.assertIn("permit-invalid", report["cases"][-1]["failure_codes"])
                self.assertEqual(self.ledger.snapshot(permit["run_id"])["status"], "failed")
        self.assertEqual(self.client.responses.create.await_count, 6)

    async def test_pin_change_during_final_scoring_prevents_passing_evidence(self):
        second = deepcopy(self.catalog)
        second["catalog_version"] = "0.2.0"
        self.publish(second)
        scored = 0

        def reassign_after_score(*arguments):
            nonlocal scored
            result = evaluate_acceptance(*arguments)
            scored += 1
            if scored == 3:
                self.assign("0.2.0", revision=1)
            return result

        with patch("planning_sdk.qualification_run.evaluate_acceptance", side_effect=reassign_after_score):
            report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["reserved_attempts"], 6)
        self.assertIn("pin-conflict", report["cases"][-1]["failure_codes"])
        self.assertFalse(report["cases"][-1]["passed"])

    async def test_external_cancellation_closes_sdk_work_and_keeps_durable_spent_budget(self):
        started, closed = asyncio.Event(), asyncio.Event()

        async def pending(**arguments):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        self.client.responses.create.side_effect = pending
        task = asyncio.create_task(self.run_qualification())
        await asyncio.wait_for(started.wait(), timeout=3)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        snapshot = QualificationRunLedger(self.ledger.path).snapshot(self.permit["run_id"])
        self.assertEqual((snapshot["status"], snapshot["reserved_attempts"]), ("cancelled", 1))
        self.assertTrue(closed.is_set())
        self.assert_closed()
        with self.assertRaises(RunLedgerError):
            await self.run_qualification()

    async def test_window_deadline_cancels_pending_sdk_without_refunding_or_continuing(self):
        self.permit["approval"]["expires_at"] = (
            datetime.now(timezone.utc) + timedelta(seconds=1)
        ).isoformat().replace("+00:00", "Z")
        closed = asyncio.Event()

        async def pending(**arguments):
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        self.client.responses.create.side_effect = pending
        report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertIn("timeout", report["cases"][0]["failure_codes"])
        self.assertEqual(report["reserved_attempts"], 1)
        self.assertTrue(closed.is_set())
        self.assert_closed()

    async def test_ledger_failure_prevents_submission_or_a_falsely_persisted_success(self):
        with patch.object(self.ledger, "reserve", side_effect=RunLedgerError("Synthetic unavailable ledger")):
            report = await self.run_qualification()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["reserved_attempts"], 0)
        self.assertIn("ledger-failure", report["cases"][0]["failure_codes"])
        self.credentials.assert_not_called()
        permit = deepcopy(self.permit)
        permit["run_id"] += "-finish"
        with patch.object(self.ledger, "finish", side_effect=RunLedgerError("Synthetic unavailable ledger")):
            with self.assertRaises(RunLedgerError):
                await self.run_qualification(permit=permit)
        snapshot = QualificationRunLedger(self.ledger.path).snapshot(permit["run_id"])
        self.assertEqual((snapshot["status"], snapshot["reserved_attempts"], snapshot["report"]), ("running", 6, None))
        with self.assertRaises(RunLedgerError):
            await self.run_qualification(permit=permit)

    async def test_crash_left_running_and_extra_evidence_cannot_reset_or_store_raw_payloads(self):
        self.ledger.claim("synthetic-crash", "a" * 64, 2)
        self.ledger.reserve("synthetic-crash", "a" * 64)
        reopened = QualificationRunLedger(self.ledger.path)
        with self.assertRaises(RunLedgerError):
            reopened.claim("synthetic-crash", "b" * 64, 6)
        self.assertEqual(reopened.snapshot("synthetic-crash")["reserved_attempts"], 1)
        report = await self.run_qualification()
        extra = {**report, "run_id": "synthetic-unsafe-evidence", "question": "never-persist-this"}
        self.ledger.claim(extra["run_id"], extra["permit_sha256"], 6)
        for _ in range(6):
            self.ledger.reserve(extra["run_id"], extra["permit_sha256"])
        with self.assertRaises(RunLedgerError):
            self.ledger.finish(extra)
        self.assertEqual(self.ledger.snapshot(extra["run_id"])["status"], "running")

    def test_snapshot_rejects_malformed_or_nonredacted_saved_evidence_without_returning_it(self):
        self.ledger.claim("synthetic-corrupted-report", "a" * 64, 1)
        for invalid in ("{", '{"question":"never-return-this"}'):
            with closing(sqlite3.connect(self.ledger.path)) as connection:
                connection.execute(
                    "UPDATE qualification_runs SET report = ? WHERE run_id = ?",
                    (invalid, "synthetic-corrupted-report"),
                )
                connection.commit()
            with self.assertRaisesRegex(RunLedgerError, "^The saved redacted qualification evidence is invalid\\.$"):
                self.ledger.snapshot("synthetic-corrupted-report")


if __name__ == "__main__":
    unittest.main()
