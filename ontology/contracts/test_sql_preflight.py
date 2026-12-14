"""Offline tests of the explicitly admitted operator CLI boundary."""

import builtins
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sql_preflight
from adapters.operator_sql_preflight import PreflightResult


class SqlPreflightCliTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("offline")))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("no processes")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("no processes")))
        self.run = self.enterContext(patch("adapters.operator_sql_preflight.run_preflight"))

    def invoke(self, arguments):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = sql_preflight.main(arguments)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(len(stdout.getvalue().splitlines()), 1)
        return status, json.loads(stdout.getvalue())

    def test_default_off_precedes_imports_config_and_argument_validation(self):
        original_import = builtins.__import__

        def guarded_import(name, *args, **kwargs):
            if name.startswith("adapters"):
                self.fail("disabled CLI imported its optional adapter")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=guarded_import), patch(
            "builtins.open", side_effect=AssertionError("disabled CLI opened a file"),
        ):
            for arguments in ([], ["--config", "/private/synthetic.json"],
                              ["--unknown", "synthetic-secret"], ["--help"]):
                with self.subTest(arguments=arguments):
                    status, payload = self.invoke(arguments)
                    self.assertEqual(status, 1)
                    self.assertEqual(payload, {
                        "success": False, "code": "disabled", "completed_probes": [],
                    })
        self.run.assert_not_called()

    def test_opt_in_invalid_arguments_are_redacted_before_adapter_work(self):
        for arguments in (
            ["--allow-operator-preflight"],
            ["--allow-operator-preflight", "--config"],
            ["--allow-operator-preflight", "--config", "synthetic-secret", "--unknown"],
            ["--allow-operator-preflight", "--conf", "synthetic-secret"],
            ["--allow-operator-preflight=synthetic-secret", "--allow-operator-preflight"],
        ):
            with self.subTest(arguments=arguments):
                status, payload = self.invoke(arguments)
                self.assertEqual(status, 1)
                self.assertEqual(payload, {
                    "success": False, "code": "config-invalid", "completed_probes": [],
                })
        self.run.assert_not_called()

    def test_opt_in_forwards_only_explicit_path_and_serializes_result(self):
        for result, expected_status in (
            (PreflightResult(True, None), 0),
            (PreflightResult(False, "identity-context-denied"), 1),
        ):
            with self.subTest(success=result.success):
                self.run.reset_mock()
                self.run.return_value = result
                status, payload = self.invoke([
                    "--allow-operator-preflight", "--config", "/synthetic/config.json",
                ])
                self.assertEqual(status, expected_status)
                self.assertEqual(payload, json.loads(result.to_json()))
                self.run.assert_called_once_with(
                    allow_operator_preflight=True, config_path="/synthetic/config.json",
                )

    def test_none_argv_reads_explicit_process_arguments(self):
        self.run.return_value = PreflightResult(False, "config-invalid")
        with patch.object(sys, "argv", [
            "sql_preflight", "--allow-operator-preflight", "--config", "/synthetic/config.json",
        ]):
            status, payload = self.invoke(None)
        self.assertEqual(status, 1)
        self.assertEqual(payload["code"], "config-invalid")
        self.run.assert_called_once_with(
            allow_operator_preflight=True, config_path="/synthetic/config.json",
        )


if __name__ == "__main__":
    unittest.main()
