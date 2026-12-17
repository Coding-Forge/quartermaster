"""Closed §19.9 CLI grammar and safe output; no subprocess/native access."""

import importlib
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch

from test_demo_publication import OfflineCase


class PublicationCommandTests(OfflineCase):
    def invoke(self, arguments):
        cli = importlib.import_module("operator_demo_publication")
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = cli.main(arguments)
        self.assertLessEqual(len(output.getvalue().encode()), 4096)
        self.assertNotIn("SECRET", output.getvalue() + errors.getvalue())
        self.assertNotIn("/private/", output.getvalue() + errors.getvalue())
        self.assertEqual(errors.getvalue(), "")
        return code, json.loads(output.getvalue())

    def test_missing_opt_in_is_disabled_even_with_malformed_arguments(self):
        for arguments in (
            [], ["--mode", "publish"], ["--unknown", "SECRET"],
            ["--config", "/private/SECRET.json"],
        ):
            with self.subTest(arguments=arguments):
                code, result = self.invoke(arguments)
                self.assertEqual(code, 1)
                self.assertEqual(result["code"], "disabled")
                self.assertIsNone(result["run_id"])

    def test_unknown_duplicate_abbreviated_and_partial_switches_are_redacted(self):
        base = [
            "--allow-demo-publication", "--mode", "publish",
            "--config", "/private/config.json", "--permit", "/private/permit.json",
        ]
        malformed = [
            base + ["--sql", "SECRET"],
            base + ["--mode", "publish"],
            base + ["--allow-demo-publication"],
            base + ["--config", "/private/SECRET.json"],
            base + ["--permit"],
            ["--allow-demo-publication", "--mod", "publish"],
            ["--allow-demo-publication", "--mode=publish"],
            ["--allow-demo-publication", "--config", "relative.json"],
            ["--allow-demo-publication", "--config", "/private/../SECRET"],
            ["--allow-demo-publication", "--mode", "install"],
            ["--allow-demo-publication", "--mode", "validate"],
            ["--allow-demo-publication", "--mode", "inspect-release", "--target", "SECRET"],
        ]
        forbidden = Mock(side_effect=AssertionError("malformed CLI reached library"))
        publication = importlib.import_module("demo_publication")
        with patch.object(publication, "run", forbidden):
            for arguments in malformed:
                with self.subTest(arguments=arguments):
                    code, result = self.invoke(arguments)
                    self.assertEqual(code, 1)
                    self.assertEqual(result["code"], "request-invalid")
                    self.assertIsNone(result["run_id"])
        forbidden.assert_not_called()

    def test_import_of_cli_does_not_open_files_start_identity_or_import_driver(self):
        # Dependencies may already have been imported by discovery. Reloading the
        # CLI itself must remain inert; its explicit main is the only entry.
        cli = importlib.import_module("operator_demo_publication")
        forbidden = Mock(side_effect=AssertionError("CLI import performed I/O"))
        with patch("builtins.open", forbidden), patch("os.open", forbidden):
            importlib.reload(cli)
        forbidden.assert_not_called()
        self.assertNotIn("azure.identity", sys.modules)


if __name__ == "__main__":
    unittest.main()
