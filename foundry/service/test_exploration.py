from datetime import date
import json
import unittest
from unittest.mock import Mock, patch

from delegated_identity import Caller, CredentialUnavailable
from exploration import ExplorationSettings, UnsupportedQuery, explore, parse_query, settings_from_environment


TENANT = "11111111-1111-4111-8111-111111111111"
API = "22222222-2222-4222-8222-222222222222"
USER = "33333333-3333-4333-8333-333333333333"
SERVER = "explore.high-datawarehouse.fabric.microsoft.us"
SECRET = "https://explore.vault.usgovcloudapi.net/secrets/certificate/" + "a" * 32
VIEW = "qm_program_001"


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        self.settings = ExplorationSettings(TENANT, API, SERVER, "Exploration", SECRET, (USER,), (VIEW,))
        self.caller = Caller(USER, "synthetic-assertion")
        self.catalog = [
            (VIEW, "ProgramId", "varchar", 20),
            (VIEW, "AsOfDate", "date", None),
            (VIEW, "Unbounded", "varchar", -1),
        ]

    def test_parser_rejects_queries_outside_single_view_contract(self):
        for sql in (
            "SELECT ProgramId INTO NewTable FROM dbo.qm_program_001",
            "SELECT ProgramId FROM dbo.qm_program_001; DELETE FROM dbo.qm_program_001",
            "SELECT ProgramId FROM dbo.qm_fixture",
            "SELECT ProgramId FROM otherdb.dbo.qm_program_001",
            "SELECT * FROM dbo.qm_program_001",
            "SELECT TOP (1) ProgramId FROM dbo.qm_program_001",
            "SELECT ProgramId FROM dbo.qm_program_001 UNION SELECT ProgramId FROM dbo.qm_fixture",
            "SELECT ProgramId FROM dbo.qm_program_001 WHERE ProgramId = (SELECT ProgramId FROM dbo.qm_fixture)",
            "SELECT ProgramId FROM dbo.qm_program_001 OPTION (MAXDOP 2)",
            "SELECT ProgramId FROM dbo.qm_program_001 WITH (NOLOCK)",
            "SELECT ProgramId FROM dbo.qm_program_001 JOIN dbo.qm_fixture ON 1 = 1",
        ):
            with self.subTest(sql=sql), self.assertRaises(UnsupportedQuery):
                parse_query(sql, {VIEW})

    @patch("exploration.connect_with_token")
    @patch("exploration.exchange_token", return_value="sql-token")
    @patch("exploration.vault_certificate_credential", return_value={"thumbprint": "synthetic"})
    def test_discovery_uses_caller_and_query_is_rebuilt_with_metadata_and_parameters(self, vault, exchange, connect):
        connection = connect.return_value
        cursor = connection.cursor.return_value
        cursor.fetchmany.side_effect = [self.catalog, [("DEMO-PROG-001", date(2026, 12, 1))]]
        result = explore(
            self.settings, self.caller,
            "select programid, [AsOfDate] from dbo.qm_program_001 where ProgramId = 'O''Brien'",
        )
        self.assertEqual(result["rows"], [["DEMO-PROG-001", "2026-12-01"]])
        exchange.assert_called_once_with(self.caller, self.settings, vault.return_value)
        connect.assert_called_once_with("sql-token", server=SERVER, database="Exploration")
        metadata_sql, view = cursor.execute.call_args_list[0].args
        self.assertIn("INFORMATION_SCHEMA.VIEWS", metadata_sql)
        self.assertIn("HAS_PERMS_BY_NAME", metadata_sql)
        self.assertEqual(view, VIEW)
        sql, parameter = cursor.execute.call_args_list[1].args
        self.assertEqual(sql, "SELECT TOP (101) [ProgramId], [AsOfDate] FROM [dbo].[qm_program_001] WHERE [ProgramId] = ?")
        self.assertEqual(parameter, "O'Brien")
        cursor.close.assert_called_once()
        connection.close.assert_called_once()

    @patch("exploration.connect_with_token")
    @patch("exploration.exchange_token")
    @patch("exploration.vault_certificate_credential")
    def test_undiscovered_view_or_column_is_never_queried(self, vault, exchange, connect):
        cursor = connect.return_value.cursor.return_value
        for catalog, sql in (
            ([], "SELECT ProgramId FROM dbo.qm_program_001"),
            (self.catalog, "SELECT Unbounded FROM dbo.qm_program_001"),
            (self.catalog, "SELECT ProgramId FROM dbo.qm_program_001 WHERE Hidden = 1"),
        ):
            with self.subTest(sql=sql):
                cursor.reset_mock()
                cursor.fetchmany.return_value = catalog
                with self.assertRaises(UnsupportedQuery):
                    explore(self.settings, self.caller, sql)
                self.assertEqual(cursor.execute.call_count, 1)

    @patch("exploration.connect_with_token")
    @patch("exploration.exchange_token")
    @patch("exploration.vault_certificate_credential")
    def test_rows_and_response_bytes_are_bounded(self, vault, exchange, connect):
        cursor = connect.return_value.cursor.return_value
        for value, expected_rows in (("x", 100), ("\u00e9" * 256, 20)):
            with self.subTest(value_length=len(value)):
                cursor.fetchmany.side_effect = [self.catalog, [(value,)] * 101]
                result = explore(self.settings, self.caller, "SELECT ProgramId FROM dbo.qm_program_001")
                self.assertTrue(result["truncated"])
                self.assertEqual(len(result["rows"]), expected_rows)
                self.assertLessEqual(len(json.dumps(result)), 32000)

    @patch("exploration.connect_with_token")
    @patch("exploration.exchange_token")
    @patch("exploration.vault_certificate_credential", side_effect=CredentialUnavailable("unavailable"))
    def test_invalid_queries_and_missing_credentials_never_connect(self, vault, exchange, connect):
        with self.assertRaises(UnsupportedQuery):
            explore(self.settings, self.caller, "SELECT ProgramId FROM dbo.qm_fixture")
        vault.assert_not_called()
        with self.assertRaises(CredentialUnavailable):
            explore(self.settings, self.caller)
        exchange.assert_not_called()
        connect.assert_not_called()

    def test_disabled_needs_no_config_and_enabled_rejects_shared_database(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(settings_from_environment(TENANT, API))
        with patch.dict("os.environ", {
            "QUARTERMASTER_EXPLORATION_ENABLED": "true",
            "QUARTERMASTER_EXPLORATION_SQL_SERVER": SERVER,
            "QUARTERMASTER_EXPLORATION_SQL_DATABASE": "Exploration",
            "QUARTERMASTER_EXPLORATION_ALLOWED_USER_IDS": json.dumps([USER]),
            "QUARTERMASTER_EXPLORATION_VIEWS": json.dumps([VIEW]),
            "QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL": SECRET,
            "QUARTERMASTER_SQL_SERVER": SERVER.upper(),
            "QUARTERMASTER_SQL_DATABASE": " exploration ",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "separate"):
                settings_from_environment(TENANT, API)
