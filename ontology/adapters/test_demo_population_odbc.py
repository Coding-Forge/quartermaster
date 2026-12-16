"""Network-blocked Driver 18 adapter protocol tests, not SQL qualification."""

from datetime import date
import ast
from pathlib import Path
import sys
import time
import re
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters import demo_population_odbc as adapter
from adapters.operator_initialization_queries import QUERIES
from adapters.sql_profile import GovernmentDatabaseProfile
from demo_population import DemoError, ROOT, SQL, load_bundle, MANIFESTS


RUN = "abcdefab-cdef-4abc-8def-abcdefabcdef"
IMPORT = "fedcbafe-dcba-4fed-8cba-fedcbafedcba"
Q14 = dict(zip([k for k, _ in QUERIES["Q14"].columns],
               [0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0], strict=True))
ENTRY = {"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
         "xact_abort": 1, "isolation_level": 4}
ACTIVE = {**ENTRY, "transaction_count": 1, "transaction_state": 1}


class Cursor:
    def __init__(self):
        self.calls = []
        self.answers = {QUERIES["Q14"].sql: [Q14]}
        self.messages = []
        self.description = None
        self.rows = []
        self.extra_set = None
        self.closed = False

    def execute(self, sql, parameters=()):
        self.calls.append((sql, parameters))
        answer = self.answers.get(sql)
        if callable(answer):
            answer = answer()
        if isinstance(answer, BaseException):
            raise answer
        self.description = [(key,) for key in answer[0]] if answer else (
            [("empty",)] if answer == [] else None)
        self.rows = [tuple(row.values()) for row in answer] if answer else []

    def fetchmany(self, maximum):
        return self.rows[:maximum]

    def nextset(self):
        return self.extra_set

    def close(self):
        self.closed = True


class Connection:
    def __init__(self, autocommit):
        self.autocommit = autocommit
        self.handle = Cursor()
        self.commit = Mock()
        self.rollback = Mock()
        self.closed = False
        self.driver = "libmsodbcsql-18.so"
        self.version = "18.5"

    def cursor(self):
        return self.handle

    def getinfo(self, code):
        return self.driver if code == 6 else self.version

    def close(self):
        self.closed = True


class DemoOdbcTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("offline adapter")))
        self.profile = GovernmentDatabaseProfile(
            host="synthetic.high-database.fabric.microsoft.us", database="SyntheticDatabase",
            authority="https://login.microsoftonline.us",
            scope="https://database.usgovcloudapi.net/.default",
            encrypt=True, trust_server_certificate=False, hostname_validation=True)
        self.sessions = []

    def create(self, autocommit=True, connection=None):
        connection = connection or Connection(autocommit)
        connector = Mock(return_value=connection)
        instance = adapter.Odbc(
            self.profile, "synthetic-token", autocommit=autocommit,
            deadline=time.monotonic() + 180, connector=connector)
        self.addCleanup(instance.close)
        self.sessions.append(instance)
        connector.assert_called_once_with(self.profile, "synthetic-token", autocommit=autocommit)
        return instance, connection, connection.handle

    def test_sql_uppercase_uuid_typed_rows_are_canonical_but_raw_trace_is_lossless(self):
        session, _, cursor = self.create()
        for table in ("DemoExtension", "DemoImportReceipt", "DemoCatalog", "DemoRecord"):
            wire = {}
            for name in adapter.COLUMNS[table]:
                wire[name] = RUN.upper() if name == "run_id" else (
                    IMPORT.upper() if name == "import_id" else "synthetic-value")
            cursor.answers[adapter.READS[table]] = [wire]
            typed = session.query(adapter.READS[table], (), 6)[0]
            for name in ("run_id", "import_id"):
                if name in wire:
                    self.assertEqual(typed[name], wire[name].lower())
                    self.assertEqual(session.trace[-1]["rows"][0][name], wire[name])
            self.assertIsNot(typed, session.trace[-1]["rows"][0])

    def test_malformed_uuid_text_refused_in_typed_readback(self):
        session, _, cursor = self.create()
        for value in (RUN.replace("-", ""), "{" + RUN + "}", "x" * 36, None, 1,
                      RUN + " ", RUN.replace("-", "_", 1)):
            cursor.answers[adapter.READS["DemoExtension"]] = [{"run_id": value}]
            with self.subTest(value=value), self.assertRaises(DemoError) as caught:
                session.query(adapter.READS["DemoExtension"], (), 1)
            self.assertEqual(caught.exception.code, "readback-mismatch")

    def test_dml_begin_verifies_session_support_and_holds_target_range_locks(self):
        session, connection, cursor = self.create(False)
        replies = iter([[ENTRY], [ACTIVE]])
        cursor.answers[adapter.TRANSACTION_SQL] = lambda: next(replies)
        cursor.answers[
            "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)"] = []
        cursor.answers[
            "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)"] = []
        session.begin()
        sql = [call[0] for call in cursor.calls]
        self.assertIn("SET XACT_ABORT ON", sql)
        self.assertIn("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE", sql)
        self.assertIn("BEGIN TRANSACTION", sql)
        self.assertEqual(sum("UPDLOCK,HOLDLOCK" in statement for statement in sql), 2)
        connection.commit.assert_not_called()
        session.insert("DemoRecord", {
            name: "00ff" if name.endswith("_bytes") else "synthetic"
            for name in adapter.COLUMNS["DemoRecord"]})
        statement, parameters = cursor.calls[-1]
        self.assertEqual(statement, adapter.INSERTS["DemoRecord"])
        self.assertEqual(statement.count("?"), len(adapter.COLUMNS["DemoRecord"]))
        self.assertIn(b"\x00\xff", parameters)
        connection.commit.assert_not_called()
        session.commit()
        connection.commit.assert_called_once_with()
        self.assertEqual(cursor.calls[-1][0], adapter.INSERTS["DemoRecord"])

    def test_invalid_entry_or_unsupported_active_session_never_inserts_or_commits(self):
        for replies in (
            [{**ENTRY, "transaction_count": 1}],
            [ENTRY, {**ACTIVE, "xact_abort": 0}],
            [ENTRY, {**ACTIVE, "isolation_level": 2}],
            [ENTRY, {**ACTIVE, "lock_timeout_ms": -1}],
        ):
            with self.subTest(replies=replies):
                session, connection, cursor = self.create(False)
                pending = iter([[row] for row in replies])
                cursor.answers[adapter.TRANSACTION_SQL] = lambda: next(pending)
                cursor.answers[
                    "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)"] = []
                cursor.answers[
                    "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)"] = []
                with self.assertRaises(DemoError) as caught:
                    session.begin()
                self.assertEqual(caught.exception.code, "transaction-unsupported")
                self.assertFalse(any(sql.startswith("INSERT") for sql, _ in cursor.calls))
                connection.commit.assert_not_called()

    def test_wrong_driver_autocommit_or_entry_transaction_refused_and_closed(self):
        for fault in ("autocommit", "driver", "version", "entry"):
            with self.subTest(fault=fault):
                connection = Connection(True)
                if fault == "autocommit":
                    connection.autocommit = False
                elif fault == "driver":
                    connection.driver = "unapproved-driver"
                elif fault == "version":
                    connection.version = "17.10"
                else:
                    connection.handle.answers[QUERIES["Q14"].sql] = [
                        {**Q14, next(iter(Q14)): 1}]
                with self.assertRaises(DemoError) as caught:
                    self.create(True, connection)
                self.assertEqual(caught.exception.code, "transaction-unsupported")
                self.assertTrue(connection.closed)

    def test_exact_physical_database_and_sql_caller_checked_not_public_user_id(self):
        config = {"profile": {"database": "SyntheticDatabase"},
                  "expected_sql_principal": "synthetic-human-caller"}
        target = {"database_collation": "SQL_Latin1_General_CP1_CI_AS"}
        good = {"database_name": "SyntheticDatabase", "principal_name": "synthetic-human-caller",
                "view_definition": 1, "database_collation": target["database_collation"],
                "schema_owner": "dbo", "create_table": 1, "alter_schema": 1}
        for key, value, code in (
            ("database_name", "wrong-physical-database", "target-mismatch"),
            ("principal_name", "wrong-sql-caller", "target-mismatch"),
            ("view_definition", 0, "permission-denied"),
            ("create_table", 0, "permission-denied"),
            ("alter_schema", 0, "permission-denied"),
            ("schema_owner", "unknown", "permission-denied"),
        ):
            with self.subTest(key=key):
                session, _, cursor = self.create()
                cursor.answers[adapter.IDENTITY_SQL] = [{**good, key: value}]
                with self.assertRaises(DemoError) as caught:
                    session.observe(config, target, migration=True)
                self.assertEqual(caught.exception.code, code)
        # No USER_ID/name-lookup diagnostic is used as a substitute for caller
        # equality. Public implicit access is not itself an identity denial.
        self.assertNotIn("USER_ID(", adapter.IDENTITY_SQL)

    def test_original_table_nonempty_or_select_denied_stops_observation(self):
        config = {"profile": {"database": "SyntheticDatabase"},
                  "expected_sql_principal": "synthetic-human-caller"}
        target = {"database_collation": "SQL_Latin1_General_CP1_CI_AS"}
        for count, can_select, code in ((1, 1, "existing-target"), (0, 0, "permission-denied")):
            session, _, cursor = self.create()
            cursor.answers[adapter.IDENTITY_SQL] = [{
                "database_name": "SyntheticDatabase", "principal_name": "synthetic-human-caller",
                "view_definition": 1, "database_collation": target["database_collation"],
                "schema_owner": "dbo", "create_table": 1, "alter_schema": 1}]
            for key in ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
                        "Q11a", "Q11b", "Q12a", "Q12b"):
                cursor.answers[QUERIES[key].sql] = (
                    [{"explicit_permission_count": 0}] if key == "Q12a" else [])
            permission_sql = (
                "SELECT HAS_PERMS_BY_NAME(?, 'OBJECT', 'SELECT') AS can_select,"
                " HAS_PERMS_BY_NAME(?, 'OBJECT', 'INSERT') AS can_insert")
            cursor.answers[permission_sql] = [{"can_select": can_select, "can_insert": 1}]
            cursor.answers["SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[Release]"] = [
                {"row_count": count}]
            with patch.object(session, "_schema", return_value=[
                    ["ontology_i2.Release", [], [], [], [], []]]):
                with self.assertRaises(DemoError) as caught:
                    session.observe(config, target)
                self.assertEqual(caught.exception.code, code)

    def test_warnings_extra_result_sets_and_read_overflow_are_not_success(self):
        session, _, cursor = self.create()
        cursor.answers["SELECT synthetic"] = [{"value": i} for i in range(3)]
        with self.assertRaises(DemoError) as caught:
            session.query("SELECT synthetic", (), 2)
        self.assertEqual(caught.exception.code, "bounds-exceeded")
        cursor.answers["SELECT synthetic"] = [{"value": 1}]
        for warnings, extra in ((["synthetic warning"], None), ([], True)):
            cursor.messages, cursor.extra_set = warnings, extra
            with self.subTest(warnings=warnings, extra=extra), self.assertRaises(DemoError):
                session.query("SELECT synthetic")

    def test_binary_date_and_uuid_values_preserve_exact_scalar_semantics(self):
        self.assertEqual(adapter.json_scalar(memoryview(b"\x00\xff")), "00ff")
        self.assertEqual(adapter.json_scalar(date(2026, 12, 1)), "2026-12-01")
        self.assertEqual(adapter.uuid_result(RUN.upper()), RUN)
        with self.assertRaises(DemoError):
            adapter.json_scalar(2.0)

    def test_reserved_checkpoint_is_quoted_in_ddl_insert_read_and_lock_sql(self):
        # Include the exact reviewed corrected DDL, generated SQL maps and
        # executable SELECT literals (not logical Python field-name strings).
        bundle = load_bundle(str(ROOT / MANIFESTS["migration"]))
        statements = [bundle["artifacts"][SQL].decode()]
        statements.extend(adapter.INSERTS.values())
        statements.extend(adapter.READS.values())
        for path in (Path(adapter.__file__), ROOT / "ontology/demo_population_recovery.py"):
            tree = ast.parse(path.read_text())
            statements.extend(node.value for node in ast.walk(tree)
                              if isinstance(node, ast.Constant) and isinstance(node.value, str)
                              and node.value.lstrip().upper().startswith(("SELECT ", "INSERT ")))
        references = 0
        for sql in statements:
            for match in re.finditer(r"\bcheckpoint\b", sql, re.IGNORECASE):
                references += 1
                self.assertEqual(sql[match.start() - 1:match.end() + 1],
                                 "[checkpoint]", sql)
        self.assertGreaterEqual(references, 6)
        self.assertIn("[checkpoint]", adapter.INSERTS["DemoImportReceipt"])
        self.assertIn("[checkpoint]", adapter.READS["DemoImportReceipt"])
        self.assertIn(
            "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)",
            statements)
