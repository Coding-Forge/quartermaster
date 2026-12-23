"""Verify that the offline checkpoint exposes no live source-capture path."""

import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operator_source_catalog as reader


class OperatorSourceCaptureTests(unittest.TestCase):
    def test_capture_is_disabled_without_explicit_opt_in(self):
        cli = Mock()
        connector = Mock()
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(cli_runner=cli, connector=connector)
        self.assertEqual(caught.exception.code, "SOURCE_READER_DISABLED")
        cli.assert_not_called()
        connector.assert_not_called()

    def test_live_capture_remains_unqualified_even_with_injected_clients(self):
        cli = Mock()
        connector = Mock()
        with self.assertRaises(reader.OperatorSourceError) as caught:
            reader.capture(
                enabled=True,
                binding=object(),
                cli_runner=cli,
                connector=connector,
            )
        self.assertEqual(caught.exception.code, "SOURCE_LIVE_CAPTURE_UNQUALIFIED")
        cli.assert_not_called()
        connector.assert_not_called()

    def test_command_fails_closed_without_parsing_config_or_running_clients(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = reader.main()
        self.assertEqual(result, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "SOURCE_LIVE_CAPTURE_UNQUALIFIED\n")


if __name__ == "__main__":
    unittest.main()
