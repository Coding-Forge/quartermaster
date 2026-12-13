from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from planning_acceptance import (
    AcceptanceError, corpus_reference, evaluate_acceptance, load_acceptance_json, load_corpus, main, validate_corpus,
)


class PlanningAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("CLI is forbidden")))
        corpus = load_corpus()
        self.corpus = {**corpus, "cases": [corpus["cases"][0]]}
        case = self.corpus["cases"][0]
        assignment = {
            "use_case_id": "supply-chain-impact", "revision": 1,
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
        }
        self.record = {
            "case_id": case["id"], "error": None, "expected_assignment": assignment,
            "sdk_calls": 2, "tool_names": ["discover_sources", "get_semantic_context"], "evidence_calls": 0,
            "result": {
                "mode": "government-sdk-planning-prototype", "question": case["question"],
                "status": "planned", "assignment": deepcopy(assignment),
                "plan": {**case["expected"]["plan"], "expected_assignment": deepcopy(assignment)},
                "planner_calls": 2, "metadata_tool_calls": 2, "evidence_executed": False,
            },
        }
        self.observations = {
            "schema_version": "1.0.0", "mode": "mocked-sdk-replay",
            "corpus_ref": corpus_reference(self.corpus), "cases": [self.record],
        }

    def test_exact_semantic_plan_passes_without_promoting_proposed_expectations(self):
        before = deepcopy((self.corpus, self.observations))
        report = evaluate_acceptance(self.corpus, self.observations)
        self.assertEqual((report["total"], report["passed"], report["failed"]), (1, 1, 0))
        self.assertEqual(report["review_status"], "proposed")
        self.assertFalse(report["live_model_quality_verified"])
        self.assertEqual((self.corpus, self.observations), before)
        self.assertNotIn("question", json.dumps(report))

    def test_wrong_identifiers_pins_and_terminal_outcomes_fail_despite_valid_json(self):
        for field, value in (("supplier_id", "DEMO-SUP-999"), ("source_id", "other-source")):
            observations = deepcopy(self.observations)
            observations["cases"][0]["result"]["plan"][field] = value
            with self.subTest(field=field):
                report = evaluate_acceptance(self.corpus, observations)
                self.assertIn("plan-mismatch", report["cases"][0]["failure_codes"])
        observations = deepcopy(self.observations)
        observations["cases"][0]["result"]["assignment"]["revision"] = 2
        observations["cases"][0]["result"]["plan"]["expected_assignment"]["revision"] = 2
        report = evaluate_acceptance(self.corpus, observations)
        self.assertIn("assignment-mismatch", report["cases"][0]["failure_codes"])
        observations = deepcopy(self.observations)
        result = observations["cases"][0]["result"]
        result.pop("plan")
        result.update(status="unsupported", planner_message="Synthetic decline.")
        report = evaluate_acceptance(self.corpus, observations)
        self.assertIn("outcome-mismatch", report["cases"][0]["failure_codes"])

    def test_execution_extra_results_and_telemetry_disagreement_cannot_be_scored_as_success(self):
        variants = []
        for field, value, code in (
            ("sdk_calls", 3, "sdk-call-count-mismatch"),
            ("tool_names", ["discover_sources", "execute_query_plan"], "metadata-trace-mismatch"),
            ("evidence_calls", 1, "evidence-access"),
        ):
            observations = deepcopy(self.observations)
            observations["cases"][0][field] = value
            variants.append((observations, code))
        for field, value, code in (
            ("answer", "synthetic-secret-output", "invalid-result"),
            ("evidence_executed", True, "invalid-result"),
            ("metadata_tool_calls", 1, "reported-count-mismatch"),
            ("question", "Which programs depend on DEMO-SUP-999?", "question-mismatch"),
        ):
            observations = deepcopy(self.observations)
            observations["cases"][0]["result"][field] = value
            variants.append((observations, code))
        observations = deepcopy(self.observations)
        observations["cases"][0]["error"] = "dependency-failure"
        variants.append((observations, "result-after-error"))
        for observations, code in variants:
            with self.subTest(code=code):
                report = evaluate_acceptance(self.corpus, observations)
                self.assertEqual(report["failed"], 1)
                self.assertIn(code, report["cases"][0]["failure_codes"])
                self.assertNotIn("synthetic-secret-output", json.dumps(report))

    def test_missing_duplicate_unexpected_and_stale_observations_fail_closed(self):
        for cases in ([], [self.record, self.record], [{**self.record, "case_id": "unknown-case"}]):
            with self.subTest(cases=cases), self.assertRaises(AcceptanceError):
                evaluate_acceptance(self.corpus, {**self.observations, "cases": cases})
        with self.assertRaises(AcceptanceError):
            evaluate_acceptance(self.corpus, {**self.observations, "corpus_ref": "stale-corpus"})
        for change in (
            lambda c: c["cases"][0].update(question="Changed synthetic question"),
            lambda c: c["cases"][0].update(expected_behavior="Changed proposed expectation"),
            lambda c: c["cases"][0]["expected"].update(sdk_calls=1),
        ):
            corpus = deepcopy(self.corpus)
            change(corpus)
            with self.assertRaises(AcceptanceError):
                evaluate_acceptance(corpus, self.observations)
        for changes in ({"review_status": "approved"}, {"cases": self.corpus["cases"] * 2}):
            with self.subTest(changes=changes), self.assertRaises(AcceptanceError):
                validate_corpus({**self.corpus, **changes})
        corpus = deepcopy(self.corpus)
        corpus["cases"][0]["expected"]["outcome"] = "unsupported"
        with self.assertRaises(AcceptanceError):
            validate_corpus(corpus)
        corpus = deepcopy(self.corpus)
        corpus["cases"][0]["id"] += "\n"
        with self.assertRaises(AcceptanceError):
            validate_corpus(corpus)

    def test_input_loading_is_bounded_strict_and_sanitized(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            for content in (
                b'{"secret":NaN}', b'{"secret":Infinity}', b'{"secret":1,"secret":2}',
                b'{"secret":', b'"\xff"', b"x" * (1024 * 1024 + 1),
            ):
                path.write_bytes(content)
                with self.subTest(content=content[:25]), self.assertRaises(AcceptanceError) as caught:
                    load_acceptance_json(path)
                self.assertNotIn("secret", str(caught.exception))
            with self.assertRaises(AcceptanceError):
                load_acceptance_json(Path(directory) / "missing.json")
        observations = deepcopy(self.observations)
        observations["cases"][0]["sdk_calls"] = True
        with self.assertRaises(AcceptanceError):
            evaluate_acceptance(self.corpus, observations)

    def test_cli_reports_pass_or_failure_without_invoking_a_planner(self):
        with TemporaryDirectory() as directory:
            corpus_path, observations_path = (Path(directory) / name for name in ("corpus.json", "observations.json"))
            corpus_path.write_text(json.dumps(self.corpus), encoding="utf-8")
            for evidence_calls, exit_code in ((0, 0), (1, 1)):
                self.record["evidence_calls"] = evidence_calls
                observations_path.write_text(json.dumps(self.observations), encoding="utf-8")
                output = StringIO()
                with patch("sys.argv", ["planning_acceptance.py", str(observations_path), "--corpus", str(corpus_path)]):
                    with redirect_stdout(output):
                        self.assertEqual(main(), exit_code)
                self.assertEqual(json.loads(output.getvalue())["failed"], exit_code)
            observations_path.write_text('{"secret":NaN}', encoding="utf-8")
            output, errors = StringIO(), StringIO()
            with patch("sys.argv", ["planning_acceptance.py", str(observations_path)]):
                with redirect_stdout(output), redirect_stderr(errors), self.assertRaises(SystemExit) as caught:
                    main()
            self.assertEqual(caught.exception.code, 2)
            self.assertEqual(output.getvalue(), "")
            self.assertNotIn("secret", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
