from datetime import date
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from delegated_identity import Caller, CredentialUnavailable
from exploration import ExplorationSettings, UnsupportedQuery, explore, parse_query, settings_from_environment
from exploration_questions import ExplorationPlanError, explore_question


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

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_questions_bind_the_explicit_program_and_render_only_verified_rows(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        columns = [(VIEW, column, "varchar", 20) for column in ("ProgramId", "PartId", "SupplierId")]
        planner.return_value = json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["PartId", "SupplierId"]})
        settings = SimpleNamespace(exploration=self.settings)
        for program, rows in (("001", [("DEMO-PART-001", "DEMO-SUP-001")]), ("002", [])):
            with self.subTest(program=program):
                cursor.fetchmany.side_effect = [columns, rows]
                result = explore_question(settings, self.caller, f"Which supplier provides each part for Program {program}?")
                self.assertEqual(result["status"], "answered" if rows else "no_evidence")
                self.assertEqual(result["evidence"]["rows"], [list(row) for row in rows])
                sql, value = cursor.execute.call_args.args
                self.assertIn("SELECT TOP (101) [PartId], [SupplierId]", sql)
                self.assertTrue(sql.endswith("WHERE [ProgramId] = ?"))
                self.assertEqual(value, f"DEMO-PROG-{program}")
        open_cursor.assert_called_with(self.settings, self.caller)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_questions_project_recorded_fields_from_a_restricted_view(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        cursor.fetchmany.side_effect = [
            self.catalog + [(VIEW, "IsSynthetic", "bit", None), (VIEW, "RecordId", "bigint", None)],
            [(date(2026, 12, 1), True, 2**63 - 1), (None, False, 32)],
        ]
        columns = ["AsOfDate", "IsSynthetic", "RecordId"]
        planner.return_value = json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": columns})
        settings = SimpleNamespace(exploration=self.settings)
        question = "Show the snapshot date, synthetic status, and record ID for Program 001"
        result = explore_question(settings, self.caller, question)
        self.assertEqual(result["evidence"]["columns"], columns)
        self.assertEqual(result["evidence"]["rows"], [["2026-12-01", True, str(2**63 - 1)], [None, False, 32]])
        metadata = planner.call_args.args[-1][f"dbo.{VIEW}"]
        self.assertEqual([field["name"] for field in metadata], ["ProgramId", *columns])
        self.assertEqual(cursor.execute.call_args.args, (
            "SELECT TOP (101) [AsOfDate], [IsSynthetic], [RecordId] FROM [dbo].[qm_program_001] WHERE [ProgramId] = ?",
            "DEMO-PROG-001",
        ))

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_questions_without_a_program_can_clarify_without_accessing_fabric(self, open_cursor, planner):
        settings = SimpleNamespace(exploration=self.settings)
        question = "Show the snapshot date"
        planner.return_value = '{"intent":"clarify_program","view":null,"columns":[]}'
        result = explore_question(settings, self.caller, question)
        self.assertEqual(result["status"], "clarification")
        self.assertIn("Which program?", result["answer"])
        self.assertIsNone(result["evidence"])
        planner.assert_called_once_with(settings, question, None, {})

        planner.return_value = '{"intent":"unsupported","view":null,"columns":[]}'
        result = explore_question(settings, self.caller, "How many parts are there?")
        self.assertEqual(result["status"], "unsupported")
        self.assertIsNone(result["evidence"])

        for invalid in (
            {"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"]},
            {"intent": "clarify_program", "view": f"dbo.{VIEW}", "columns": []},
        ):
            with self.subTest(plan=invalid), self.assertRaises(ExplorationPlanError):
                planner.return_value = json.dumps(invalid)
                explore_question(settings, self.caller, question)
        open_cursor.assert_not_called()

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_broader_or_inaccessible_plans_never_execute_a_data_query(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        question = "Which supplier provides each part for Program 001?"
        for text, catalog, plan, outcome in (
            ("Compare Program 001 with Program 002", [], "", "unsupported"),
            (question, [self.catalog[1]], "", "unsupported"),
            (question, self.catalog, '{"intent":"unsupported","view":null,"columns":[]}', "planner_unsupported"),
            (question, self.catalog, '{"intent":"clarify_program","view":null,"columns":[]}', "error"),
            (question, self.catalog, '{"intent":"table","view":"dbo.another_view","columns":["AsOfDate"]}', "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["SupplierId"]}), "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate", "AsOfDate"]}), "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"], "program_id": "DEMO-PROG-002"}), "error"),
        ):
            with self.subTest(text=text, plan=plan):
                cursor.reset_mock()
                open_cursor.reset_mock()
                planner.reset_mock()
                cursor.fetchmany.return_value = catalog
                planner.return_value = plan
                if outcome == "error":
                    with self.assertRaises(ExplorationPlanError):
                        explore_question(settings, self.caller, text)
                else:
                    self.assertEqual(explore_question(settings, self.caller, text)["status"], "unsupported")
                if outcome == "unsupported":
                    planner.assert_not_called()
                self.assertEqual(cursor.execute.call_count, int(text == question))
