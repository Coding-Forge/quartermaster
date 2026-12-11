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
            "SELECT COUNT_BIG(*) FROM dbo.qm_program_001",
            "SELECT COUNT_BIG(DISTINCT ProgramId) FROM dbo.qm_program_001",
            "SELECT SupplierId, COUNT_BIG(*) FROM dbo.qm_program_001 GROUP BY SupplierId",
            "SELECT ProgramId FROM dbo.qm_program_001 WHERE ProgramId = 'DEMO-PROG-001' AND SupplierId = 'DEMO-SUP-001'",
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
        planner.return_value = json.dumps({
            "intent": "table", "view": f"dbo.{VIEW}", "columns": ["PartId", "SupplierId"], "filter": None,
        })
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
        planner.return_value = json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": columns, "filter": None})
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
    def test_count_questions_use_full_view_aggregates_with_the_callers_program(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        for intent, columns, program, value, projection, alias in (
            ("row_count", [], "001", 137, "COUNT_BIG(*)", "RowCount"),
            ("row_count", [], "002", 0, "COUNT_BIG(*)", "RowCount"),
            ("distinct_count", ["SupplierId"], "001", 4, "COUNT_BIG(DISTINCT [SupplierId])", "DistinctCount"),
            ("distinct_count", ["SupplierId"], "001", 0, "COUNT_BIG(DISTINCT [SupplierId])", "DistinctCount"),
            ("row_count", [], "001", 2**63 - 1, "COUNT_BIG(*)", "RowCount"),
        ):
            with self.subTest(intent=intent, program=program, value=value):
                catalog = self.catalog + ([(VIEW, "SupplierId", "varchar", 20)] if columns else [])
                cursor.fetchmany.side_effect = [catalog, [(value,)]]
                planner.return_value = json.dumps({
                    "intent": intent, "view": f"dbo.{VIEW}", "columns": columns, "filter": None,
                })
                question = (f"How many distinct suppliers are recorded for Program {program}?" if columns
                            else f"How many rows are recorded for Program {program}?")
                result = explore_question(settings, self.caller, question)
                expected_value = str(value) if value >= 2**53 else value
                self.assertEqual(result["status"], "answered")
                self.assertEqual(result["evidence"], {
                    "view": f"dbo.{VIEW}", "columns": [alias], "rows": [[expected_value]], "truncated": False,
                })
                self.assertIn(str(value), result["answer"])
                self.assertIn("non-null SupplierId" if columns else "not necessarily distinct entities", result["answer"])
                self.assertEqual(cursor.execute.call_args.args, (
                    f"SELECT {projection} AS [{alias}] FROM [dbo].[{VIEW}] WHERE [ProgramId] = ?",
                    f"DEMO-PROG-{program}",
                ))
                open_cursor.assert_called_with(self.settings, self.caller)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_inaccessible_or_broader_count_plans_never_query_data(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        for plan in (
            {"intent": "distinct_count", "view": f"dbo.{VIEW}", "columns": ["SupplierId"]},
            {"intent": "distinct_count", "view": f"dbo.{VIEW}", "columns": []},
            {"intent": "distinct_count", "view": f"dbo.{VIEW}", "columns": ["ProgramId", "AsOfDate"]},
            {"intent": "row_count", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"]},
            {"intent": "row_count", "view": "dbo.qm_fixture", "columns": []},
            {"intent": "sum", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"]},
            {"intent": "distinct_count", "view": f"dbo.{VIEW}", "columns": ["ProgramId); DELETE FROM dbo.qm_fixture;--"]},
            {"intent": "row_count", "view": f"dbo.{VIEW}", "columns": [], "program_id": "DEMO-PROG-002"},
        ):
            with self.subTest(plan=plan):
                cursor.reset_mock()
                cursor.fetchmany.return_value = self.catalog
                planner.return_value = json.dumps({**plan, "filter": None})
                with self.assertRaises(ExplorationPlanError):
                    explore_question(settings, self.caller, "How many distinct suppliers are recorded for Program 001?")
                self.assertEqual(cursor.execute.call_count, 1)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_invalid_count_results_fail_closed(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        planner.return_value = json.dumps({"intent": "row_count", "view": f"dbo.{VIEW}", "columns": [], "filter": None})
        for rows in ([], [(None,)], [(True,)], [(-1,)], [(2**63,)], [(1,), (2,)], [(1, 2)]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "Unexpected count result"):
                cursor.fetchmany.side_effect = [self.catalog, rows]
                explore_question(settings, self.caller, "How many rows are recorded for Program 001?")

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_filtered_lookups_and_counts_bind_and_disclose_the_exact_value(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        metadata = self.catalog + [
            (VIEW, "SupplierId", "nvarchar", 256), (VIEW, "PartId", "varchar", 20),
        ]
        for intent, value, rows, expected_rows in (
            ("table", "DEMO-SUP-001", [("DEMO-PART-001",)], [["DEMO-PART-001"]]),
            ("table", "O'Brien", [], []),
            ("table", "x' OR 1 = 1;--", [("DEMO-PART-001",)] * 101, [["DEMO-PART-001"]] * 100),
            ("row_count", "DEMO-SUP-%", [(0,)], [[0]]),
            ("row_count", "\u00e9" * 256, [(137,)], [[137]]),
            ("distinct_count", "001", [(2**63 - 1,)], [[str(2**63 - 1)]]),
        ):
            with self.subTest(intent=intent, value=value):
                columns = [] if intent == "row_count" else ["PartId"]
                planner.return_value = json.dumps({
                    "intent": intent, "view": f"dbo.{VIEW}", "columns": columns,
                    "filter": {"column": "SupplierId", "value": value},
                })
                cursor.fetchmany.side_effect = [metadata, rows]
                result = explore_question(
                    settings, self.caller,
                    f"For Program 1, show parts or their count where SupplierId equals {value}",
                )
                self.assertEqual(result["status"], "answered" if expected_rows else "no_evidence")
                self.assertEqual(result["evidence"]["rows"], expected_rows)
                self.assertEqual(result["evidence"]["truncated"], len(rows) > 100)
                self.assertIn(f"SupplierId equals {json.dumps(value, ensure_ascii=False)}", result["answer"])
                projection = {
                    "table": "TOP (101) [PartId]", "row_count": "COUNT_BIG(*) AS [RowCount]",
                    "distinct_count": "COUNT_BIG(DISTINCT [PartId]) AS [DistinctCount]",
                }[intent]
                self.assertEqual(cursor.execute.call_args.args, (
                    f"SELECT {projection} FROM [dbo].[{VIEW}] WHERE [ProgramId] = ? AND [SupplierId] = ?",
                    "DEMO-PROG-001", value,
                ))
                open_cursor.assert_called_with(self.settings, self.caller)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_grouped_counts_bind_scope_and_preserve_null_and_exact_counts(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        metadata = self.catalog + [
            (VIEW, name, "nvarchar", 256) for name in ("SupplierId", "PartId", "RowCount", "DistinctCount")
        ]
        for intent, group, text_filter, rows in (
            ("grouped_row_count", "SupplierId", None, [("DEMO-SUP-001", 137), (None, 2)]),
            ("grouped_distinct_count", "SupplierId", None, [("DEMO-SUP-001", 2**63 - 1), (None, 0)]),
            ("grouped_row_count", "SupplierId", {"column": "PartId", "value": "O'Brien' OR 1=1--"}, [("DEMO-SUP-001", 1)]),
            ("grouped_row_count", "RowCount", None, [("recorded-group", 1)]),
            ("grouped_distinct_count", "DistinctCount", None, [("recorded-group", 1)]),
            ("grouped_row_count", "SupplierId", None, []),
            ("grouped_distinct_count", "SupplierId", {"column": "PartId", "value": "UNKNOWN"}, []),
        ):
            with self.subTest(intent=intent, group=group, text_filter=text_filter):
                columns = [group] + (["PartId"] if intent == "grouped_distinct_count" else [])
                planner.return_value = json.dumps({
                    "intent": intent, "view": f"dbo.{VIEW}", "columns": columns, "filter": text_filter,
                })
                cursor.fetchmany.side_effect = [metadata, rows]
                question = f"For Program 1, count rows or distinct parts by {group}"
                if text_filter:
                    question += f" where PartId equals {text_filter['value']}"
                result = explore_question(settings, self.caller, question)
                evidence = result["evidence"]
                self.assertEqual(result["status"], "answered" if rows else "no_evidence")
                self.assertEqual(evidence["view"], f"dbo.{VIEW}")
                self.assertEqual(evidence["columns"][0], group)
                self.assertEqual(len({name.lower() for name in evidence["columns"]}), 2)
                self.assertEqual(evidence["rows"], [
                    [name, str(value) if value >= 2**53 else value] for name, value in rows
                ])
                self.assertFalse(evidence["truncated"])
                if rows:
                    self.assertIn(f"by {group}", result["answer"])
                    self.assertIn("null groups are included", result["answer"])
                projection = "COUNT_BIG(DISTINCT [PartId])" if len(columns) == 2 else "COUNT_BIG(*)"
                alias = evidence["columns"][1]
                where = "WHERE [ProgramId] = ?"
                parameters = ("DEMO-PROG-001",)
                if text_filter:
                    where += " AND [PartId] = ?"
                    parameters += (text_filter["value"],)
                    self.assertIn(f'PartId equals {json.dumps(text_filter["value"])}', result["answer"])
                self.assertEqual(cursor.execute.call_args.args, (
                    f"SELECT TOP (101) [{group}], {projection} AS [{alias}] FROM [dbo].[{VIEW}] "
                    f"{where} GROUP BY [{group}] ORDER BY [{group}]",
                    *parameters,
                ))
                cursor.fetchmany.assert_called_with(101)
                open_cursor.assert_called_with(self.settings, self.caller)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_grouped_counts_enforce_row_and_byte_limits(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        planner.return_value = json.dumps({
            "intent": "grouped_row_count", "view": f"dbo.{VIEW}", "columns": ["SupplierId"], "filter": None,
        })
        for suffix in ("x", "\u00e9" * 253):
            with self.subTest(group_length=len(suffix)):
                rows = [(f"{index:03}{suffix}", index + 1) for index in range(101)]
                cursor.fetchmany.side_effect = [self.catalog + [(VIEW, "SupplierId", "nvarchar", 256)], rows]
                result = explore_question(settings, self.caller, "Count rows by supplier for Program 001")
                self.assertTrue(result["evidence"]["truncated"])
                self.assertLessEqual(len(json.dumps(result["evidence"])), 32000)
                if suffix == "x":
                    self.assertEqual(len(result["evidence"]["rows"]), 100)
                else:
                    self.assertLess(len(result["evidence"]["rows"]), 100)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_invalid_or_inaccessible_grouped_plans_never_query_data(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        metadata = self.catalog + [(VIEW, "SupplierId", "varchar", 20), (VIEW, "PartId", "varchar", 20)]
        for intent, columns, catalog in (
            ("grouped_row_count", ["SupplierId"], self.catalog),
            ("grouped_row_count", ["ProgramId"], metadata),
            ("grouped_row_count", ["AsOfDate"], metadata),
            ("grouped_row_count", [], metadata),
            ("grouped_row_count", ["SupplierId", "PartId"], metadata),
            ("grouped_distinct_count", ["SupplierId"], metadata),
            ("grouped_distinct_count", ["SupplierId", "PartId", "AsOfDate"], metadata),
            ("grouped_distinct_count", ["SupplierId", "SupplierId"], metadata),
            ("grouped_distinct_count", ["SupplierId", "Hidden"], metadata),
            ("grouped_row_count", ["SupplierId]; DELETE FROM dbo.qm_fixture;--"], metadata),
        ):
            with self.subTest(intent=intent, columns=columns):
                cursor.reset_mock()
                cursor.fetchmany.return_value = catalog
                planner.return_value = json.dumps({
                    "intent": intent, "view": f"dbo.{VIEW}", "columns": columns, "filter": None,
                })
                with self.assertRaises(ExplorationPlanError):
                    explore_question(settings, self.caller, "Count distinct parts by supplier for Program 001")
                self.assertEqual(cursor.execute.call_count, 1)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_invalid_grouped_count_results_fail_closed(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        planner.return_value = json.dumps({
            "intent": "grouped_row_count", "view": f"dbo.{VIEW}", "columns": ["SupplierId"], "filter": None,
        })
        for row in (
            (), ("DEMO-SUP-001",), ("DEMO-SUP-001", 1, 2), (1, 2), ("x" * 257, 1),
            ("DEMO-SUP-001", None), ("DEMO-SUP-001", True), ("DEMO-SUP-001", -1),
            ("DEMO-SUP-001", 2**63), ("DEMO-SUP-001", "1"), ("DEMO-SUP-001", 1.5),
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "Unexpected grouped count result"):
                cursor.fetchmany.side_effect = [self.catalog + [(VIEW, "SupplierId", "varchar", 20)], [row]]
                explore_question(settings, self.caller, "Count rows by supplier for Program 001")

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_invalid_or_inaccessible_text_filters_never_query_data(self, open_cursor, planner):
        cursor = open_cursor.return_value.__enter__.return_value
        settings = SimpleNamespace(exploration=self.settings)
        metadata = self.catalog + [(VIEW, "SupplierId", "varchar", 20), (VIEW, "IsSynthetic", "bit", None)]
        for text_filter in (
            {"column": "Missing", "value": "DEMO-SUP-001"},
            {"column": "ProgramId", "value": "DEMO-PROG-001"},
            {"column": "AsOfDate", "value": "2026-12-01"},
            {"column": "IsSynthetic", "value": "true"},
            {"column": "SupplierId", "value": "DEMO-SUP-002"},
            {"column": "SupplierId", "value": ""},
            {"column": "SupplierId", "value": "x" * 257},
            {"column": "SupplierId", "value": None},
            {"column": "SupplierId", "value": 1},
            {"column": "SupplierId", "value": ["DEMO-SUP-001"]},
            {"column": "SupplierId", "value": "DEMO-SUP-001", "operator": "LIKE"},
            {"column": "SupplierId"},
            {"column": ["SupplierId"], "value": "DEMO-SUP-001"},
            {"column": "SupplierId] OR 1=1--", "value": "DEMO-SUP-001"},
            [{"column": "SupplierId", "value": "DEMO-SUP-001"}],
        ):
            for intent, columns in (
                ("table", ["AsOfDate"]), ("row_count", []), ("distinct_count", ["AsOfDate"]),
                ("grouped_row_count", ["SupplierId"]), ("grouped_distinct_count", ["SupplierId", "AsOfDate"]),
            ):
                with self.subTest(intent=intent, text_filter=text_filter):
                    cursor.reset_mock()
                    cursor.fetchmany.return_value = metadata
                    planner.return_value = json.dumps({
                        "intent": intent, "view": f"dbo.{VIEW}",
                        "columns": columns, "filter": text_filter,
                    })
                    with self.assertRaises(ExplorationPlanError):
                        explore_question(
                            settings, self.caller,
                            "For Program 001, show dates or their count where SupplierId equals DEMO-SUP-001",
                        )
                    self.assertEqual(cursor.execute.call_count, 1)

        cursor.reset_mock()
        cursor.fetchmany.return_value = self.catalog
        planner.return_value = json.dumps({
            "intent": "row_count", "view": f"dbo.{VIEW}", "columns": [],
            "filter": {"column": "SupplierId", "value": "DEMO-SUP-001"},
        })
        with self.assertRaises(ExplorationPlanError):
            explore_question(settings, self.caller, "Count rows for Program 001 where SupplierId equals DEMO-SUP-001")
        self.assertEqual(cursor.execute.call_count, 1)

    @patch("exploration_questions.model_plan")
    @patch("exploration_questions.exploration_cursor")
    def test_questions_without_a_program_can_clarify_without_accessing_fabric(self, open_cursor, planner):
        settings = SimpleNamespace(exploration=self.settings)
        for question in (
            "Show the snapshot date", "How many rows are recorded?", "How many distinct suppliers are recorded?",
            "Show parts supplied by DEMO-SUP-001", "Count rows where SupplierId equals DEMO-SUP-001",
            "How many rows are recorded per supplier?", "How many distinct parts are recorded per supplier?",
        ):
            planner.reset_mock()
            planner.return_value = '{"intent":"clarify_program","view":null,"columns":[],"filter":null}'
            result = explore_question(settings, self.caller, question)
            self.assertEqual(result["status"], "clarification")
            self.assertIn("Which program?", result["answer"])
            self.assertIsNone(result["evidence"])
            planner.assert_called_once_with(settings, question, None, {})

        planner.return_value = '{"intent":"unsupported","view":null,"columns":[],"filter":null}'
        result = explore_question(settings, self.caller, "What is the average part cost?")
        self.assertEqual(result["status"], "unsupported")
        self.assertIsNone(result["evidence"])

        for invalid in (
            {"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"]},
            {"intent": "clarify_program", "view": f"dbo.{VIEW}", "columns": []},
        ):
            with self.subTest(plan=invalid), self.assertRaises(ExplorationPlanError):
                planner.return_value = json.dumps({**invalid, "filter": None})
                explore_question(settings, self.caller, question)
        planner.return_value = json.dumps({
            "intent": "clarify_program", "view": None, "columns": [],
            "filter": {"column": "SupplierId", "value": "DEMO-SUP-001"},
        })
        with self.assertRaises(ExplorationPlanError):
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
            ("Count rows by supplier for Program 001 and Program 002", [], "", "unsupported"),
            (question, [self.catalog[1]], "", "unsupported"),
            (question, self.catalog, '{"intent":"unsupported","view":null,"columns":[],"filter":null}', "planner_unsupported"),
            (question, self.catalog, '{"intent":"clarify_program","view":null,"columns":[],"filter":null}', "error"),
            (question, self.catalog, '{"intent":"table","view":"dbo.another_view","columns":["AsOfDate"],"filter":null}', "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["SupplierId"], "filter": None}), "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate", "AsOfDate"], "filter": None}), "error"),
            (question, self.catalog, json.dumps({"intent": "table", "view": f"dbo.{VIEW}", "columns": ["AsOfDate"], "program_id": "DEMO-PROG-002", "filter": None}), "error"),
            (question, self.catalog, '{"intent":"table","view":"dbo.qm_program_001","columns":["AsOfDate"]}', "error"),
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
