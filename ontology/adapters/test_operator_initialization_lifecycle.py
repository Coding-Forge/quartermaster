"""Offline supervisor, durable custody, deadline and transport-selection tests."""

from copy import deepcopy
from datetime import timedelta
import builtins
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from test_operator_initialization import (
    CONFIG, NOW, SECRET, OfflineCase, encode, oi, permit, queries,
)


def envelope(operation, *, created=False):
    rows = []
    if operation == "Q1":
        rows = [[1, 1, 1, 1, 7]]
    elif operation == "Q14":
        rows = [[0, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0]]
    elif operation == "Q2" and created:
        rows = [[20, 7, 1]]
    elif operation == "Q3" and created:
        rows = [[n, 20, 0, "U ", False] for n in range(155)]
    elif operation == "Q5" and created:
        rows = [[i, 0, table, "U ", None] for i, table in enumerate(queries.TABLES)]
        for kind, count in (("PK", 29), ("UQ", 7), ("C ", 37), ("F ", 53)):
            rows.extend([[1000 + len(rows) + i, 0, "synthetic", kind, None]
                         for i in range(count)])
    elif queries.QUERIES[operation].scalar:
        rows = [[0]]
    return encode({"columns": [name for name, _ in queries.QUERIES[operation].columns],
                   "diagnostics": [], "rows": rows})


class ScriptChannel:
    def __init__(self, runtime, role):
        self.runtime, self.role = runtime, role
        self.last = None
        self.messages = []
        self.created = False

    def send_control(self, value, deadline):
        self.runtime.events.append((self.role, "send", deepcopy(value), deadline))
        self.last = value
        self.runtime.action(self.role, value["type"], value)
        if self.role == "worker" and value["type"] == "snapshot":
            self.messages = [
                {"type": kind, "value": data} for kind, data in (
                    ("config", deepcopy(CONFIG)), ("read", self.runtime.read),
                    ("ddl", self.runtime.ddl), ("pins", self.runtime.pins))
            ]

    def control(self, deadline):
        value = self.last
        self.runtime.action(self.role, "ack-" + value["type"], value)
        if self.messages:
            response = self.messages.pop(0)
        elif self.role == "custody":
            label = value.get("label", value["type"])
            response = {"ack": label}
            if "index" in value:
                response["index"] = value["index"]
        else:
            kind = value["type"]
            if kind == "execute":
                operation = value["operation"]
                response = {"type": "completed", "index": value["index"],
                            "operation": operation, "capture": operation in queries.QUERIES}
                if operation == "D38":
                    self.created = True
            else:
                response = {"type": {"abi": "abi-verified", "token-part": "token-admitted",
                                     "connect": "connected", "close": "closed"}[kind]}
        self.runtime.events.append((self.role, "ack", deepcopy(response), deadline))
        return response

    def receive(self, deadline, limit):
        return envelope(self.last["operation"], created=self.created)

    def send(self, raw, deadline, limit):
        self.runtime.events.append((self.role, "capture", raw, deadline))

    def close(self):
        self.runtime.events.append((self.role, "closed", {}, None))


class FakeRuntime(oi.Runtime):
    def __init__(self, mode="read"):
        self.time = 0.0
        self.wall = NOW
        self.events = []
        self.fault = lambda role, kind, value: None
        self.read = permit()
        self.ddl = permit("initialize") if mode == "initialize" else None
        self.pins = {
            "artifacts": dict(zip(oi.ARTIFACT_NAMES, (
                oi.SOURCE_SHA256, oi.SOURCE_MANIFEST_SHA256,
                oi.CANDIDATE_SHA256, oi.CANDIDATE_MANIFEST_SHA256))),
            "config_sha256": self.read["config_sha256"], "read_permit_sha256": "0" * 64,
            "ddl_permit_sha256": "1" * 64 if self.ddl else None,
            "statement_map_sha256": "0" * 64, "query_set_sha256": queries.QUERY_SET_SHA256,
        }

    def clock(self):
        return self.time

    def utc(self):
        return self.wall

    def protect(self):
        self.events.append(("parent", "protect", {}, None))

    def spawn(self, role):
        self.events.append((role, "spawn", {}, None))
        return oi.Child(SimpleNamespace(pid=999999, poll=Mock(return_value=0)),
                        ScriptChannel(self, role))

    def action(self, role, kind, value):
        self.fault(role, kind, value)


class SupervisorTests(OfflineCase):
    def run_attempt(self, runtime, *, death=True):
        with patch.object(oi, "acquire_token", return_value="offline-token") as token, \
             patch.object(oi, "terminate_group", return_value=death) as terminate, \
             patch.object(oi, "read_snapshot", side_effect=AssertionError("parent filesystem")):
            result = oi.run_initialization(
                enabled=True, mode="initialize" if runtime.ddl else "read",
                config_path="/synthetic/config", read_permit_path="/synthetic/read",
                ddl_permit_path="/synthetic/ddl" if runtime.ddl else None,
                custody_directory="/synthetic/custody", runtime=runtime)
        return result, token, terminate

    def operations(self, runtime):
        return [v["operation"] for role, kind, v, _ in runtime.events
                if role == "worker" and kind == "send" and v["type"] == "execute"]

    def test_exact_read_sequence_with_durable_intent_and_capture_before_advance(self):
        runtime = FakeRuntime()
        result, token, _ = self.run_attempt(runtime)
        self.assertEqual((result.disposition, result.code, result.capture_complete),
                         ("READ_CHECKS_PASSED", None, True))
        self.assertEqual(self.operations(runtime), ["Q1", "Q2", "Q3", "Q4", "Q5", "Q12b"])
        self.assertEqual(token.call_count, 1)
        events = runtime.events
        for index, operation in enumerate(self.operations(runtime)):
            intent = next(i for i, (r, k, v, _) in enumerate(events)
                          if r == "custody" and k == "ack" and
                          v == {"ack": "intent", "index": index})
            dispatch = next(i for i, (r, k, v, _) in enumerate(events)
                            if r == "worker" and k == "send" and
                            v.get("type") == "execute" and v["index"] == index)
            complete = next(i for i, (r, k, v, _) in enumerate(events)
                            if r == "custody" and k == "ack" and
                            v == {"ack": "complete", "index": index})
            self.assertLess(intent, dispatch)
            self.assertLess(dispatch, complete)
            if index:
                self.assertLess(previous_complete, intent)
            previous_complete = complete
        acknowledgements = [v for r, k, v, _ in events if r == "custody" and k == "ack"]
        self.assertEqual(len(acknowledgements), 2 + 2 * 6 + 1)

    def test_initialization_all_fixed_submissions_never_claims_verified(self):
        runtime = FakeRuntime("initialize")
        result, _, _ = self.run_attempt(runtime)
        self.assertEqual(result.code, None)
        self.assertEqual(self.operations(runtime), list(queries.SEQUENCES["initialize"]))
        self.assertEqual((result.disposition, result.confirmed_prefix,
                          result.capture_complete), ("CREATED_UNVERIFIED", 38, True))
        controls = [v for r, k, v, _ in runtime.events if r == "custody" and k == "ack"]
        self.assertEqual(len(controls), 3 + 2 * len(queries.SEQUENCES["initialize"]) + 1)
        for r, k, v, _ in runtime.events:
            if r == "worker" and k == "send" and v["type"] == "execute":
                self.assertEqual(set(v), {"type", "index", "operation"})
        self.assertNotIn("SyntheticDatabase", result.to_json())
        self.assertNotIn("offline-token", result.to_json())

    def test_rejected_session_capture_is_acknowledged_before_admission_and_no_ddl(self):
        runtime = FakeRuntime("initialize")
        original_receive = ScriptChannel.receive
        original_check = oi.AdmissionState.check
        rejected = json.loads(envelope("Q14"))
        rejected["rows"][0][0] = 1
        raw = encode(rejected)

        def receive(channel, deadline, limit):
            return (raw if channel.last["operation"] == "Q14"
                    else original_receive(channel, deadline, limit))

        def admission(state, operation, value, *, after_ddl):
            runtime.events.append(("parent", "admit", {"operation": operation}, None))
            return original_check(state, operation, value, after_ddl=after_ddl)

        with patch.object(ScriptChannel, "receive", receive), \
             patch.object(oi.AdmissionState, "check", admission):
            result, _, _ = self.run_attempt(runtime)
        self.assertEqual(self.operations(runtime)[-1], "Q14")
        self.assertFalse(any(op.startswith("D") for op in self.operations(runtime)))
        self.assertEqual((result.code, result.disposition, result.capture_complete,
                          result.confirmed_prefix, result.closure_confirmed),
                         ("eligibility-denied", "BLOCKED_BEFORE_DDL", False, 0, True))
        captured = next(i for i, (role, kind, value, _) in enumerate(runtime.events)
                        if role == "custody" and kind == "capture" and value == raw)
        admitted = next(i for i, (role, kind, value, _) in enumerate(runtime.events)
                        if role == "parent" and kind == "admit"
                        and value["operation"] == "Q14")
        self.assertTrue(any(role == "custody" and kind == "ack"
                            and value == {"ack": "complete", "index": 15}
                            for role, kind, value, _ in runtime.events[captured:admitted]))
        self.assertNotIn("rows", result.to_json())

    def test_rejected_postddl_capture_preserves_all_ddl_and_never_continues(self):
        runtime = FakeRuntime("initialize")
        operation = "Q13:FormatRegistry"
        rejected = json.loads(envelope(operation))
        rejected["rows"] = [[1]]
        raw = encode(rejected)
        original_receive = ScriptChannel.receive

        def receive(channel, deadline, limit):
            return (raw if channel.last["operation"] == operation
                    else original_receive(channel, deadline, limit))

        with patch.object(ScriptChannel, "receive", receive):
            result, _, _ = self.run_attempt(runtime)
        self.assertEqual(self.operations(runtime)[-1], operation)
        self.assertEqual((result.code, result.disposition, result.capture_complete,
                          result.confirmed_prefix, result.inflight_ordinal),
                         ("verification-failed", "CREATED_UNVERIFIED", False, 38, None))
        self.assertTrue(any(role == "custody" and kind == "capture" and value == raw
                            for role, kind, value, _ in runtime.events))
        index = list(queries.SEQUENCES["initialize"]).index(operation)
        self.assertIn(("custody", "ack", {"ack": "complete", "index": index}),
                      [event[:3] for event in runtime.events])

    def test_lost_capture_ack_prevents_semantic_admission_and_next_dispatch(self):
        runtime = FakeRuntime()

        def fault(role, kind, value):
            if role == "custody" and kind == "ack-complete":
                raise oi.InitializationError("custody-failed")

        runtime.fault = fault
        with patch.object(oi.AdmissionState, "check") as admission:
            result, _, _ = self.run_attempt(runtime)
        admission.assert_not_called()
        self.assertEqual(self.operations(runtime), ["Q1"])
        self.assertEqual(result.code, "custody-failed")
        self.assertFalse(result.capture_complete)

    def test_malformed_envelope_is_not_committed_as_a_capture(self):
        runtime = FakeRuntime()
        raw = encode({"columns": [], "rows": [], "diagnostics": [SECRET]})
        with patch.object(ScriptChannel, "receive", return_value=raw), \
             patch.object(oi.AdmissionState, "check") as admission:
            result, _, _ = self.run_attempt(runtime)
        admission.assert_not_called()
        self.assertEqual(self.operations(runtime), ["Q1"])
        self.assertEqual(result.code, "result-invalid")
        self.assertFalse(any(role == "custody" and (kind == "capture" or (
            kind == "send" and value["type"] == "complete"))
            for role, kind, value, _ in runtime.events))
        self.assertNotIn(SECRET, result.to_json())

    def test_split_validation_shares_one_second_excluding_existing_ack_allowance(self):
        for parse_seconds, expected in ((0.25, None), (0.75, "timeout")):
            with self.subTest(parse_seconds=parse_seconds):
                runtime = FakeRuntime()
                original_parse = oi.validate_envelope
                original_check = oi.AdmissionState.check

                def parse(raw, operation):
                    runtime.time += parse_seconds
                    return original_parse(raw, operation)

                def admission(state, operation, value, *, after_ddl):
                    runtime.time += 0.5
                    return original_check(state, operation, value, after_ddl=after_ddl)

                def fault(role, kind, value):
                    if role == "custody" and kind == "ack-complete":
                        runtime.time += 1.5

                runtime.fault = fault
                with patch.object(oi, "validate_envelope", side_effect=parse), \
                     patch.object(oi.AdmissionState, "check", admission):
                    result, _, _ = self.run_attempt(runtime)
                self.assertEqual(result.code, expected)
                self.assertEqual(result.capture_complete, expected is None)
                self.assertEqual(len(self.operations(runtime)), 6 if expected is None else 1)

    def test_worker_rejection_cannot_be_overridden_by_parent_admission(self):
        for error in ("eligibility-denied", "verification-failed", "result-invalid"):
            with self.subTest(error=error):
                runtime = FakeRuntime()
                original_control = ScriptChannel.control

                def control(channel, deadline):
                    response = original_control(channel, deadline)
                    if channel.role == "worker" and channel.last["type"] == "execute":
                        response["admission_error"] = error
                    return response

                with patch.object(ScriptChannel, "control", control):
                    result, _, _ = self.run_attempt(runtime)
                self.assertEqual(result.code, error)
                self.assertFalse(result.capture_complete)
                self.assertEqual(self.operations(runtime), ["Q1"])
                self.assertTrue(any(role == "custody" and kind == "capture"
                                    and raw == envelope("Q1")
                                    for role, kind, raw, _ in runtime.events))
                self.assertNotIn("admission_error", result.to_json())

    def test_malformed_worker_rejection_frames_are_not_retained(self):
        mutations = [
            {"admission_error": value} for value in (None, True, [], "timeout", SECRET)
        ] + [
            {"admission_error": "eligibility-denied", "extra": 1},
            {"admission_error": "eligibility-denied", "capture": False},
        ]
        for changes in mutations:
            with self.subTest(changes=changes):
                runtime = FakeRuntime()
                original_control = ScriptChannel.control

                def control(channel, deadline):
                    response = original_control(channel, deadline)
                    if channel.role == "worker" and channel.last["type"] == "execute":
                        response.update(changes)
                    return response

                with patch.object(ScriptChannel, "control", control):
                    result, _, _ = self.run_attempt(runtime)
                self.assertEqual(result.code, "ipc-invalid")
                self.assertFalse(result.capture_complete)
                self.assertEqual(self.operations(runtime), ["Q1"])
                self.assertFalse(any(role == "custody" and kind == "capture"
                                     for role, kind, _, _ in runtime.events))
                self.assertNotIn(SECRET, result.to_json())
        runtime = FakeRuntime("initialize")
        original_control = ScriptChannel.control

        def control(channel, deadline):
            response = original_control(channel, deadline)
            if channel.role == "worker" and channel.last.get("operation") == "C1":
                response["admission_error"] = "eligibility-denied"
            return response

        with patch.object(ScriptChannel, "control", control):
            result, _, _ = self.run_attempt(runtime)
        self.assertEqual(result.code, "ipc-invalid")
        self.assertEqual(self.operations(runtime)[-1], "C1")
        self.assertEqual(sum(role == "custody" and kind == "capture"
                             for role, kind, _, _ in runtime.events), 6)

    def test_bootstrap_failures_never_release_credentials_or_dispatch(self):
        phases = [("worker", "ack-snapshot"), ("custody", "ack-open"),
                  ("custody", "ack-consume"), ("worker", "ack-abi")]
        for phase in phases:
            with self.subTest(phase=phase):
                runtime = FakeRuntime("initialize")

                def fault(role, kind, value):
                    if (role, kind) == phase:
                        raise oi.InitializationError("timeout")

                runtime.fault = fault
                result, token, _ = self.run_attempt(runtime)
                self.assertEqual(self.operations(runtime), [])
                token.assert_not_called()
                self.assertIsNotNone(result.code)

    def test_intent_failure_and_elapsed_ack_budget_prevent_dispatch(self):
        for elapsed in (0, 1800):
            with self.subTest(elapsed=elapsed):
                runtime = FakeRuntime()

                def fault(role, kind, value):
                    if role == "custody" and kind == "ack-intent":
                        if elapsed:
                            runtime.time += elapsed
                        else:
                            raise oi.InitializationError("custody-failed")

                runtime.fault = fault
                result, _, _ = self.run_attempt(runtime)
                self.assertEqual(self.operations(runtime), [])
                self.assertFalse(result.capture_complete)

    def test_submission_failure_preserves_prefix_and_unknown_without_nextdispatch(self):
        for failure, expected, prefix, ordinal in (
            ("ack-execute", "UNKNOWN", 1, 2),
            ("ack-complete", "CONFIRMED_DDL_PREFIX", 2, None),
        ):
            with self.subTest(failure=failure):
                runtime = FakeRuntime("initialize")

                def fault(role, kind, value):
                    if kind == failure and value.get("operation") == "D02":
                        raise oi.InitializationError("timeout")

                runtime.fault = fault
                result, _, _ = self.run_attempt(runtime)
                self.assertEqual(self.operations(runtime)[-1], "D02")
                self.assertEqual(self.operations(runtime).count("D02"), 1)
                self.assertEqual((result.disposition, result.confirmed_prefix,
                                  result.inflight_ordinal), (expected, prefix, ordinal))
                self.assertFalse(result.capture_complete)
                if ordinal:
                    self.assertTrue(any(v == {"type": "cancel"} for r, k, v, _ in runtime.events
                                        if r == "worker" and k == "send"))

    def test_cancellation_close_and_death_uncertainty_never_retry(self):
        for phase in ("ack-connect", "ack-execute", "ack-close"):
            with self.subTest(phase=phase):
                runtime = FakeRuntime()

                def fault(role, kind, value):
                    if role == "worker" and kind == phase:
                        raise KeyboardInterrupt

                runtime.fault = fault
                result, token, _ = self.run_attempt(runtime)
                self.assertEqual(token.call_count, 1)
                self.assertEqual(result.disposition, "UNKNOWN" if phase == "ack-close"
                                 else "BLOCKED_BEFORE_DDL")
                self.assertLessEqual(len(self.operations(runtime)), 1 if phase != "ack-close" else 6)
                self.assertNotIn(SECRET, result.to_json())
        result, _, _ = self.run_attempt(FakeRuntime(), death=False)
        self.assertEqual(result.disposition, "UNKNOWN")
        self.assertFalse(result.closure_confirmed)

    def test_lost_final_receipt_cannot_report_successful_capture(self):
        runtime = FakeRuntime()

        def fault(role, kind, value):
            if role == "custody" and kind == "ack-final":
                raise oi.InitializationError("timeout")

        runtime.fault = fault
        result, _, _ = self.run_attempt(runtime)
        self.assertEqual(result.code, "custody-failed")
        self.assertFalse(result.capture_complete)
        self.assertNotEqual(result.disposition, "READ_CHECKS_PASSED")

    def test_default_runtime_selects_real_worker_not_injected_only_transport(self):
        runtime = FakeRuntime()
        runtime.fault = lambda *args: (_ for _ in ()).throw(oi.InitializationError("snapshot-invalid"))
        with patch.object(oi.Runtime, "clock", return_value=0), \
             patch.object(oi.Runtime, "utc", return_value=NOW), \
             patch.object(oi.Runtime, "protect") as protect, \
             patch.object(oi, "spawn_role", side_effect=lambda role, rt: runtime.spawn(role)) as spawn, \
             patch.object(oi, "terminate_group", return_value=True):
            result = oi.run_initialization(
                enabled=True, config_path="/fake/config", read_permit_path="/fake/read",
                custody_directory="/fake/custody")
        self.assertEqual(result.code, "snapshot-invalid")
        protect.assert_called_once()
        self.assertEqual(spawn.call_args.args[0], "worker")
        self.assertIsInstance(spawn.call_args.args[1], oi.Runtime)

    def test_timed_supervisor_needs_no_cold_profile_imports(self):
        runtime = FakeRuntime()
        started = [False]
        imports = []
        original_import = builtins.__import__
        original_clock = runtime.clock

        def clock():
            started[0] = True
            return original_clock()

        def guard(name, *args, **kwargs):
            if started[0] and name in {
                "adapters.operator_sql_preflight", "adapters.sql_profile",
            } and name not in sys.modules:
                imports.append(name)
                raise AssertionError("cold filesystem import inside watchdog deadline")
            return original_import(name, *args, **kwargs)

        runtime.clock = clock
        # An eager imported class/module reference remains usable even with these
        # cache entries absent. A lazy timed import would require filesystem work.
        with patch.dict(sys.modules):
            sys.modules.pop("adapters.operator_sql_preflight", None)
            sys.modules.pop("adapters.sql_profile", None)
            with patch("builtins.__import__", side_effect=guard):
                result, _, _ = self.run_attempt(runtime)
        self.assertEqual(imports, [])
        self.assertEqual(result.disposition, "READ_CHECKS_PASSED")

    def test_local_protection_resolution_precedes_clock_and_failure_blocks_identity(self):
        runtime = FakeRuntime()
        original_clock = runtime.clock

        def clock():
            runtime.events.append(("parent", "clock", {}, None))
            return original_clock()

        runtime.clock = clock
        result, _, _ = self.run_attempt(runtime)
        self.assertEqual(result.disposition, "READ_CHECKS_PASSED")
        self.assertEqual(runtime.events[0][:2], ("parent", "protect"))
        runtime = FakeRuntime()
        runtime.protect = Mock(side_effect=oi.InitializationError("protection-failed"))
        result, token, _ = self.run_attempt(runtime)
        self.assertEqual(result.code, "protection-failed")
        token.assert_not_called()
        self.assertFalse(any(kind == "spawn" for _, kind, _, _ in runtime.events))

    def test_stalled_phase_deadlines_are_bounded_and_stop_dispatch(self):
        for role, phase, allowance in (
            ("worker", "snapshot", 20), ("worker", "abi", 10),
            ("worker", "connect", 15), ("worker", "execute", 10),
            ("custody", "open", 2), ("custody", "consume", 2),
            ("custody", "intent", 2), ("custody", "complete", 2),
            ("worker", "close", 2), ("custody", "final", 2),
        ):
            with self.subTest(role=role, phase=phase):
                runtime = FakeRuntime()
                original_control = ScriptChannel.control
                observed = []

                def stalled(channel, deadline):
                    if channel.role == role and channel.last["type"] == phase:
                        observed.append((runtime.time, deadline))
                        runtime.time = deadline
                        raise oi.InitializationError("timeout")
                    return original_control(channel, deadline)

                with patch.object(ScriptChannel, "control", stalled):
                    result, _, _ = self.run_attempt(runtime)
                self.assertTrue(observed)
                self.assertLessEqual(observed[0][1] - observed[0][0], allowance)
                self.assertLessEqual(runtime.time, 1860)
                self.assertIsNotNone(result.code)
                if phase in ("snapshot", "abi", "connect", "open", "consume", "intent"):
                    self.assertEqual(self.operations(runtime), [])
                elif phase in ("execute", "complete"):
                    self.assertEqual(self.operations(runtime), ["Q1"])


class BudgetTests(OfflineCase):
    def test_exact_reserve_connect_and_both_windows_clock_rollback(self):
        runtime = FakeRuntime()
        ddl = permit("initialize")
        ddl["expires_utc"] = "2026-12-14T17:05:00Z"
        budget = oi.Budget(runtime, 0, (permit(), ddl), started_utc=NOW)
        runtime.time = 300 - (15 * 10 + 7 + 16)
        budget.check(10, connecting=True)
        runtime.time += 0.001
        self.rejects(budget.check, 10, connecting=True, code="timeout")
        runtime.wall -= timedelta(seconds=30)
        self.rejects(budget.check, 10, connecting=True, code="timeout")
        runtime.time = 0
        runtime.wall = NOW + timedelta(minutes=5)
        self.rejects(budget.check, 0, code="permit-expired")

    def test_unused_bootstrap_never_extends_connected_ceiling(self):
        runtime = FakeRuntime()
        budget = oi.Budget(runtime, 0, (permit(),))
        budget.connected = 1800
        runtime.time = 1793
        budget.check(0)
        runtime.time += 0.001
        self.rejects(budget.check, 0, code="timeout")


class CLIProcessTests(OfflineCase):
    def test_early_leader_exit_descendant_cleanup_has_own_two_second_ceiling(self):
        runtime = FakeRuntime()
        child = runtime.spawn("cli")
        runtime.spawn = Mock(return_value=child)

        def capture(process, rt, deadline):
            # Leader exited at .1s, but its process group still has a descendant.
            runtime.time = 0.1
            return b"{}"

        with patch.object(oi, "collect_cli", side_effect=capture), \
             patch.object(oi, "terminate_group", return_value=True) as terminate:
            self.assertEqual(oi.run_cli("account", None, runtime, 60), b"{}")
        cleanup_deadline = terminate.call_args.args[2]
        self.assertLessEqual(cleanup_deadline, 2.1)
        self.assertEqual(terminate.call_args.kwargs["term_grace"], 0.5)

    def test_cli_output_limit_exact_65536_then_fail_before_overflow_append(self):
        runtime = FakeRuntime()
        child = SimpleNamespace(channel=SimpleNamespace(read_fd=71),
                                process=SimpleNamespace(poll=lambda: 0, returncode=0))
        for total, accepted in ((65536, True), (65537, False)):
            with self.subTest(total=total):
                chunks = [b"x" * 8192] * 8 + ([b"x"] if total > 65536 else []) + [b""]
                with patch.object(oi.select, "select", return_value=([71], [], [])), \
                     patch.object(oi.os, "read", side_effect=chunks) as read:
                    if accepted:
                        self.assertEqual(len(oi.collect_cli(child, runtime, 8)), 65536)
                    else:
                        self.rejects(oi.collect_cli, child, runtime, 8, code="token-unavailable")
                    self.assertEqual(read.call_args.args[1], 1)

    def test_cli_execution_and_unconfirmed_group_death_stop_without_retry(self):
        runtime = FakeRuntime()
        child = runtime.spawn("cli")
        runtime.spawn = Mock(return_value=child)

        def timeout(process, rt, deadline):
            self.assertEqual(deadline, 8)
            runtime.time = 8
            raise oi.InitializationError("timeout")

        with patch.object(oi, "collect_cli", side_effect=timeout), \
             patch.object(oi, "terminate_group", return_value=False) as terminate:
            self.rejects(oi.run_cli, "account", None, runtime, 60, code="closure-unconfirmed")
        runtime.spawn.assert_called_once_with("cli")
        self.assertLessEqual(terminate.call_args.args[2], 10)
        self.assertEqual(runtime.events[-1][:2], ("cli", "closed"))

    def test_term_then_kill_observation_does_not_wait_on_a_live_descendant(self):
        runtime = FakeRuntime()
        child = SimpleNamespace(process=SimpleNamespace(pid=987654, poll=Mock(return_value=0)))

        def advance(read, write, error, delay):
            runtime.time += delay
            return [], [], []

        with patch.object(oi.os, "killpg") as kill, \
             patch.object(oi.select, "select", side_effect=advance):
            self.assertFalse(oi.terminate_group(child, runtime, 2, term_grace=0.5))
        signals = [call.args[1] for call in kill.call_args_list if call.args[1] != 0]
        self.assertEqual(signals, [oi.signal.SIGTERM, oi.signal.SIGKILL])
        self.assertLessEqual(runtime.time, 2)


class CustodyTests(OfflineCase):
    def test_exact_eight_mib_aggregate_and_one_byte_overflow_before_final_create(self):
        from tempfile import TemporaryDirectory

        self.assertEqual(oi.PRIVATE_LIMIT, 8 * 1024**2)
        real_canonical = oi.canonical
        observed = "2026-12-14T17:00:00Z"
        authorization = oi.authorization_record(permit(), "0" * 64)

        def fstatfs(fd, buffer):
            buffer[0] = 0xEF53
            return 0

        self.enterContext(patch("ctypes.CDLL", return_value=SimpleNamespace(
            fstatfs=Mock(side_effect=fstatfs))))
        for overflow in (0, 1):
            with self.subTest(overflow=overflow):
                directory = Path(self.enterContext(TemporaryDirectory()))
                directory.chmod(0o700)
                attempt = str(uuid4())
                consumption = {
                    "attempt": attempt, "label": "read", **authorization,
                    "observed_utc": observed,
                }
                result = {"disposition": "BLOCKED_BEFORE_DDL"}
                final = {
                    **result, "authorizations": {"read": consumption},
                    "started_utc": observed, "observed_startup_utc": observed,
                    "observed_final_utc": observed,
                }
                consumption_size = len(real_canonical(consumption))
                final_size = len(real_canonical(final, 65536))
                startup_size = 8 * 1024**2 - consumption_size - final_size + overflow
                # The fixed legal sequence cannot itself reach 8 MiB: even all
                # maximum-sized envelopes fit below it. Inject one large encoded
                # startup fixture to isolate the writer's *aggregate* accounting,
                # without changing its limit, sequence, write/fsync or O_EXCL.
                padding_overhead = len(encode({"test_padding": ""}))
                startup = encode({"test_padding": "x" * (startup_size - padding_overhead)})
                self.assertEqual(len(startup), startup_size)

                def encoded_fixture(value, limit=4096):
                    if value.get("type") == "open":
                        return startup
                    return real_canonical(value, limit)

                channel = Mock()
                channel.runtime.utc.return_value = NOW
                channel.control.side_effect = [
                    {"type": "open", "directory": str(directory), "attempt": attempt,
                     "pins": {"read_permit_sha256": "0" * 64}, "mode": "read",
                     "started_utc": observed},
                    {"type": "consume", "permit_id": permit()["permit_id"], "label": "read",
                     "authorization": authorization},
                    {"type": "final", "result": result},
                ]
                with patch.object(oi, "canonical", side_effect=encoded_fixture):
                    if overflow:
                        self.rejects(oi.custody_role, channel, code="custody-failed")
                    else:
                        oi.custody_role(channel)
                files = [directory / attempt / "pins.json",
                         directory / ("consumed-" + permit()["permit_id"] + ".json")]
                final_path = directory / attempt / "final.json"
                if overflow:
                    self.assertFalse(final_path.exists())
                    self.assertNotIn({"ack": "final"},
                                     [call.args[0] for call in channel.send_control.call_args_list])
                    self.assertEqual(sum(path.stat().st_size for path in files) + final_size,
                                     8 * 1024**2 + 1)
                else:
                    self.assertTrue(final_path.is_file())
                    self.assertEqual(sum(path.stat().st_size for path in files + [final_path]),
                                     8 * 1024**2)
                    self.assertEqual(channel.send_control.call_args.args[0], {"ack": "final"})
                # A failed final receipt never refunds the consumed permit.
                self.assertEqual(json.loads(files[1].read_bytes()), consumption)

    def test_real_private_exclusive_consumption_is_durable_and_never_refunded(self):
        from tempfile import TemporaryDirectory
        directory = Path(self.enterContext(TemporaryDirectory()))
        directory.chmod(0o700)

        def fstatfs(fd, buffer):
            buffer[0] = 0xEF53
            return 0

        library = SimpleNamespace(fstatfs=Mock(side_effect=fstatfs))
        self.enterContext(patch("ctypes.CDLL", return_value=library))
        fsync = self.enterContext(patch.object(oi.os, "fsync", wraps=os.fsync))

        def attempt(fail_after_consume=False):
            channel = Mock()
            channel.runtime.utc.return_value = NOW
            channel.control.side_effect = [
                {"type": "open", "directory": str(directory), "attempt": str(uuid4()),
                 "pins": {"read_permit_sha256": "0" * 64}, "mode": "read",
                 "started_utc": "2026-12-14T17:00:00Z"},
                {"type": "consume", "permit_id": permit()["permit_id"], "label": "read",
                 "authorization": oi.authorization_record(permit(), "0" * 64)},
                oi.InitializationError("timeout") if fail_after_consume else
                {"type": "final", "result": {"disposition": "BLOCKED_BEFORE_DDL"}},
            ]
            return channel

        self.rejects(oi.custody_role, attempt(True), code="timeout")
        consumed = directory / ("consumed-" + permit()["permit_id"] + ".json")
        self.assertTrue(consumed.is_file())
        self.assertEqual(consumed.stat().st_mode & 0o777, 0o600)
        self.assertGreaterEqual(fsync.call_count, 5)
        before = consumed.read_bytes()
        self.rejects(oi.custody_role, attempt(), code="permit-consumed")
        self.assertEqual(consumed.read_bytes(), before)

    def test_startup_consumption_and_final_preserve_both_authorizations_and_utc(self):
        from tempfile import TemporaryDirectory
        directory = Path(self.enterContext(TemporaryDirectory()))
        directory.chmod(0o700)

        def fstatfs(fd, buffer):
            buffer[0] = 0xEF53
            return 0

        self.enterContext(patch("ctypes.CDLL", return_value=SimpleNamespace(
            fstatfs=Mock(side_effect=fstatfs))))
        runtime = FakeRuntime("initialize")
        runtime.read["approval_reference"] = "read-private-approval"
        runtime.ddl["approval_reference"] = "ddl-private-approval"
        attempt = str(uuid4())
        records = {
            label: oi.authorization_record(data, runtime.pins[label + "_permit_sha256"])
            for label, data in (("read", runtime.read), ("ddl", runtime.ddl))
        }
        channel = Mock()
        channel.runtime.utc.return_value = NOW
        channel.control.side_effect = [
            {"type": "open", "directory": str(directory), "attempt": attempt,
             "pins": runtime.pins, "mode": "initialize", "started_utc": "2026-12-14T17:00:00Z"},
            *[{"type": "consume", "permit_id": data["permit_id"], "label": label,
               "authorization": records[label]}
              for label, data in (("read", runtime.read), ("ddl", runtime.ddl))],
            {"type": "final", "result": {"disposition": "BLOCKED_BEFORE_DDL"}},
        ]
        oi.custody_role(channel)
        startup = json.loads((directory / attempt / "pins.json").read_bytes())
        final = json.loads((directory / attempt / "final.json").read_bytes())
        self.assertEqual(startup["pins"]["read_permit_sha256"], "0" * 64)
        self.assertEqual(startup["pins"]["ddl_permit_sha256"], "1" * 64)
        for label, record in records.items():
            consumed = json.loads((directory / (
                "consumed-" + record["permit_id"] + ".json")).read_bytes())
            for key, value in record.items():
                with self.subTest(label=label, binding=key):
                    self.assertEqual(consumed[key], value)
                    self.assertEqual(final["authorizations"][label][key], value)
            self.assertEqual(consumed["observed_utc"], "2026-12-14T17:00:00Z")
        self.assertEqual(startup["observed_utc"], "2026-12-14T17:00:00Z")
        for key in ("started_utc", "observed_startup_utc", "observed_final_utc"):
            self.assertEqual(final[key], "2026-12-14T17:00:00Z")


if __name__ == "__main__":
    unittest.main()
