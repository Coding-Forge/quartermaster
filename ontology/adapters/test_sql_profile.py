"""Government profile tests with no identity SDK or SQL driver."""

from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters.sql_profile import GovernmentDatabaseProfile, begin
from operational_records import OperationalError


class SqlProfileTests(unittest.TestCase):
    def test_id01_exact_government_allowlist_tls_and_scope_before_client(self):
        profile = GovernmentDatabaseProfile(
            "synthetic.high-database.fabric.microsoft.us", "synthetic",
            "https://login.microsoftonline.us",
            "https://database.usgovcloudapi.net/.default", True, False, True)
        allowlist = frozenset({(profile.host, profile.database)})
        client = Mock()
        client.begin_synthetic.return_value = object()
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            self.assertIs(begin(client, profile, allowlist), client.begin_synthetic.return_value)
            client.begin_synthetic.assert_called_once_with(
                profile, isolation="SERIALIZABLE", timeout_seconds=15)
            client.reset_mock()
            for changes in (
                {"host": "synthetic.database.windows.net"},
                {"host": "synthetic.high-database.fabric.microsoft.us.evil.test"},
                {"host": "other.high-database.fabric.microsoft.us"},
                {"database": "other"}, {"database": "synthetic;DROP"},
                {"authority": "https://login.microsoftonline.com"},
                {"scope": "https://database.windows.net/.default"},
                {"encrypt": False}, {"encrypt": 1},
                {"trust_server_certificate": True}, {"hostname_validation": False},
            ):
                with self.subTest(changes=changes):
                    with self.assertRaises(OperationalError) as caught:
                        begin(client, replace(profile, **changes), allowlist)
                    self.assertEqual(caught.exception.code, "profile-denied")
            client.begin_synthetic.assert_not_called()
            for untrusted in (set(allowlist), frozenset(), frozenset({(profile.host, "other")})):
                with self.subTest(allowlist=untrusted):
                    with self.assertRaises(OperationalError):
                        begin(client, profile, untrusted)
            client.begin_synthetic.assert_not_called()

    def test_tx07_missing_or_failed_client_has_safe_error_no_fallback(self):
        profile = GovernmentDatabaseProfile(
            "synthetic.high-database.fabric.microsoft.us", "synthetic",
            "https://login.microsoftonline.us",
            "https://database.usgovcloudapi.net/.default", True, False, True)
        allowlist = frozenset({(profile.host, profile.database)})
        client = Mock()
        client.begin_synthetic.side_effect = RuntimeError("private connection detail")
        for injected in (None, client):
            with self.subTest(injected=injected):
                with self.assertRaises(OperationalError) as caught:
                    begin(injected, profile, allowlist)
                self.assertEqual(caught.exception.code, "storage-unavailable")
                self.assertNotIn("private", str(caught.exception))
        self.assertEqual(client.begin_synthetic.call_count, 1)
