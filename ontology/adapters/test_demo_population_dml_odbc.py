"""Driver manual/implicit transaction regression model; no native SQL or I/O."""

from copy import deepcopy
import inspect
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters import demo_population_dml_odbc as dml
from adapters import demo_population_odbc as retained
from adapters.sql_profile import GovernmentDatabaseProfile
import demo_population as dp
import demo_population_operator as operator
from test_demo_population_odbc import Connection, Cursor


class ManualConnection(Connection):
    def __init__(self, autocommit=False):
        self.events = []
        self.count = self.state = self.implicit = 0
        self.xact_abort = 0
        self.isolation = 2
        self.leave_transaction_on_rollback = False
        self.rollback_exception = None
        self.reported_entry = self.reported_active = None
        super().__init__(autocommit)
        self.handle = ManualCursor(self)
        self.commit.side_effect = self.driver_commit
        # Completion is modeled as a driver action, never an injected commit.
        self.rollback = self.driver_rollback

    @property
    def autocommit(self):
        return self._autocommit

    @autocommit.setter
    def autocommit(self, value):
        self.events.append(("autocommit", value, self.count, self.state))
        self._autocommit = value
        # Native Driver 18 manual mode owns a transaction without setting
        # SQL Server's IMPLICIT_TRANSACTIONS option. Only SET changes that flag.

    def driver_rollback(self):
        self.events.append(("driver-rollback",))
        if self.rollback_exception is not None:
            raise self.rollback_exception
        if not self.leave_transaction_on_rollback:
            self.count = self.state = 0

    def driver_commit(self):
        self.events.append(("driver-commit",))
        self.count = self.state = 0


class ManualCursor(Cursor):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def execute(self, sql, parameters=()):
        owner = self.owner
        owner.events.append(("sql", sql))
        # Observed native Driver 18 behavior: manual-mode SQLExecute enters a
        # transaction BEFORE running the batch, even for SET or DECLARE/SELECT
        # without FROM. A captured-variable SQL probe cannot manufacture idle.
        if not owner.autocommit and owner.count == 0:
            owner.count = owner.state = 1
        if sql.startswith("SET IMPLICIT_TRANSACTIONS "):
            owner.implicit = int(sql.endswith(" ON"))
        elif sql == "SET XACT_ABORT ON":
            owner.xact_abort = 1
        elif sql == "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE":
            owner.isolation = 4
        elif sql == "BEGIN TRANSACTION":
            owner.count += 1
            owner.state = 1
        captured = {
            "transaction_count": owner.count, "transaction_state": owner.state,
            "lock_timeout_ms": 15000, "xact_abort": owner.xact_abort,
            "implicit_transactions": owner.implicit,
        }
        if sql == dml.ENTRY_SQL:
            self.answers[sql] = [deepcopy(owner.reported_entry or captured)]
        elif sql == dml.TRANSACTION_SQL:
            self.answers[sql] = [
                deepcopy(owner.reported_active or {**captured, "isolation_level": owner.isolation})]
        elif sql == retained.TRANSACTION_SQL:
            self.answers[sql] = [{
                "transaction_count": owner.count, "transaction_state": owner.state,
                "lock_timeout_ms": 15000, "xact_abort": owner.xact_abort,
                "isolation_level": owner.isolation,
            }]
        elif sql.startswith("SELECT ") and "WITH (UPDLOCK,HOLDLOCK)" in sql:
            self.answers[sql] = []
        return super().execute(sql, parameters)


class DemoDmlTransactionTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("offline DML model")))
        self.profile = GovernmentDatabaseProfile(
            host="synthetic.high-database.fabric.microsoft.us", database="SyntheticDatabase",
            authority="https://login.microsoftonline.us",
            scope="https://database.usgovcloudapi.net/.default",
            encrypt=True, trust_server_certificate=False, hostname_validation=True)

    def session(self):
        connected = []
        def connector(profile, token, *, autocommit):
            connection = ManualConnection(autocommit)
            connected.append(connection)
            return connection
        session = dml.Odbc(self.profile, "synthetic-token", autocommit=False,
                           deadline=time.monotonic() + 180,
                           connector=connector)
        self.addCleanup(session.close)
        self.assertEqual(len(connected), 1)
        return session, connected[0]

    def test_idle_probe_does_not_open_transaction_then_lock_reads_own_exactly_one(self):
        session, connection = self.session()
        initial = session.query(dml.ENTRY_SQL, (), 1)[0]
        self.assertEqual((initial["transaction_count"], initial["transaction_state"]), (0, 0))
        self.assertEqual((connection.count, connection.state), (0, 0))
        session.begin()
        self.assertEqual((connection.count, connection.state, connection.isolation), (1, 1, 4))
        self.assertEqual((connection.implicit, connection.xact_abort), (0, 1))
        statements = [sql for sql, _ in connection.handle.calls]
        self.assertNotIn("BEGIN TRANSACTION", statements)
        self.assertNotIn(retained.TRANSACTION_SQL, statements)
        self.assertEqual(sum("UPDLOCK,HOLDLOCK" in sql for sql in statements), 2)
        self.assertIn("SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)",
                      statements)
        self.assertLess(statements.index(dml.ENTRY_SQL),
                        next(i for i, sql in enumerate(statements) if "UPDLOCK,HOLDLOCK" in sql))
        self.assertLess(connection.events.index(("sql", "SET XACT_ABORT ON")),
                        connection.events.index(("autocommit", False, 0, 0)))
        connection.commit.assert_not_called()

    def test_old_dmv_probe_reproduces_implicit_transaction_without_business_dml(self):
        session, connection = self.session()
        # Adversarial pre-existing manual mode, not the production lifecycle.
        connection.autocommit = False
        result = session.query(retained.TRANSACTION_SQL, (), 1)[0]
        self.assertEqual((result["transaction_count"], result["transaction_state"]), (1, 1))
        self.assertFalse(any(sql.startswith(("INSERT ", "UPDATE ", "CREATE "))
                             for sql, _ in connection.handle.calls))
        with self.assertRaises(dp.DemoError) as caught:
            session.begin()
        self.assertEqual(caught.exception.code, "transaction-unsupported")
        self.assertNotIn(("sql", "BEGIN TRANSACTION"), connection.events)

    def test_nested_uncommittable_wrong_isolation_or_implicit_mode_is_not_adopted(self):
        for delta in (
            {"transaction_count": 2}, {"transaction_state": -1},
            {"transaction_count": 0, "transaction_state": 0},
            {"isolation_level": 2}, {"implicit_transactions": 1}, {"xact_abort": 0},
        ):
            with self.subTest(delta=delta):
                session, connection = self.session()
                connection.reported_active = {
                    "transaction_count": 1, "transaction_state": 1, "lock_timeout_ms": 15000,
                    "xact_abort": 1, "implicit_transactions": 0, "isolation_level": 4, **delta}
                with self.assertRaises(dp.DemoError) as caught:
                    session.begin()
                self.assertEqual(caught.exception.code, "transaction-unsupported")
                connection.commit.assert_not_called()
                self.assertNotIn(("sql", "BEGIN TRANSACTION"), connection.events)

    def test_nonidle_or_unsupported_entry_never_switches_to_manual_mode(self):
        for delta in (
            {"transaction_count": 1, "transaction_state": 1},
            {"transaction_state": -1}, {"implicit_transactions": 1},
            {"xact_abort": 0}, {"lock_timeout_ms": -1},
        ):
            with self.subTest(delta=delta):
                session, connection = self.session()
                connection.reported_entry = {
                    "transaction_count": 0, "transaction_state": 0,
                    "lock_timeout_ms": 15000, "xact_abort": 1,
                    "implicit_transactions": 0, **delta}
                start = len(connection.events)
                with self.assertRaises(dp.DemoError) as caught:
                    session.begin()
                self.assertEqual(caught.exception.code, "transaction-unsupported")
                self.assertIs(connection.autocommit, True)
                self.assertFalse(any(event[0] == "autocommit"
                                     for event in connection.events[start:]))
                self.assertFalse(any("UPDLOCK,HOLDLOCK" in sql
                                     for sql, _ in connection.handle.calls))
                connection.commit.assert_not_called()

    def test_acknowledged_rollback_precedes_autocommit_switch_and_idle_confirmation(self):
        session, connection = self.session()
        session.begin()
        start = len(connection.events)
        session.rollback()
        self.assertEqual(connection.events[start:], [
            ("driver-rollback",), ("autocommit", True, 0, 0),
            ("sql", dml.ENTRY_SQL)])
        self.assertEqual((connection.count, connection.state, connection.implicit), (0, 0, 0))
        connection.commit.assert_not_called()
        session.close()
        self.assertTrue(connection.closed)
        self.assertTrue(connection.handle.closed)

    def test_rollback_api_exception_never_switches_autocommit_or_runs_closure_query(self):
        session, connection = self.session()
        session.begin()
        connection.rollback_exception = RuntimeError("synthetic rollback acknowledgement loss")
        start = len(connection.events)
        with self.assertRaises(RuntimeError):
            session.rollback()
        self.assertIs(connection.autocommit, False)
        self.assertEqual(connection.events[start:], [("driver-rollback",)])
        self.assertEqual((connection.count, connection.state), (1, 1))
        connection.commit.assert_not_called()

    def test_acknowledged_commit_switches_mode_before_read_without_reopening_transaction(self):
        session, connection = self.session()
        session.begin()
        before = len(connection.events)
        session.commit()
        connection.commit.assert_called_once_with()
        self.assertEqual(connection.events[before:], [
            ("driver-commit",), ("autocommit", True, 0, 0),
            ("sql", dml.ENTRY_SQL)])
        self.assertEqual((connection.count, connection.state), (0, 0))
        self.assertIs(connection.autocommit, True)
        session.close()
        self.assertTrue(connection.closed)
        self.assertFalse(any(sql.startswith(("INSERT ", "UPDATE ", "CREATE "))
                             for sql, _ in connection.handle.calls))

    def test_commit_api_exception_never_switches_autocommit_or_runs_closure_query(self):
        session, connection = self.session()
        session.begin()
        connection.commit.side_effect = RuntimeError("synthetic commit acknowledgement loss")
        start = len(connection.events)
        with self.assertRaises(RuntimeError):
            session.commit()
        self.assertIs(connection.autocommit, False)
        self.assertEqual(connection.events[start:], [])
        self.assertEqual((connection.count, connection.state), (1, 1))

    def test_manual_mode_no_from_probe_still_enters_transaction_before_capture(self):
        connection = ManualConnection(False)
        connection.handle.execute(dml.ENTRY_SQL)
        row = dict(zip([column[0] for column in connection.handle.description],
                       connection.handle.fetchmany(1)[0], strict=True))
        self.assertEqual((row["transaction_count"], row["transaction_state"]), (1, 1))
        self.assertEqual(row["implicit_transactions"], 0)
        self.assertNotIn("FROM", dml.ENTRY_SQL.upper())

    def test_production_default_factory_is_corrected_and_legacy_artifact_remains_pinned(self):
        factory = inspect.signature(operator.run).parameters["session_factory"].default
        self.assertIs(factory, dml.Odbc)
        self.assertIsNot(factory, retained.Odbc)
        self.assertIs(dml.OriginalOdbc, retained.Odbc)
        self.assertTrue(issubclass(factory, retained.Odbc))
        # Real unchanged public pins still validate; no repinning old custody.
        bundle = dp.load_bundle(str(dp.ROOT / dp.RECOVERY_MANIFEST))
        adapter_path = "ontology/adapters/demo_population_odbc.py"
        pinned = [item["raw_sha256"] for manifest in bundle["manifests"].values()
                  for item in manifest["artifacts"] if item["path"] == adapter_path]
        self.assertTrue(pinned)
        self.assertEqual(set(pinned), {dp.sha((dp.ROOT / adapter_path).read_bytes())})

    def test_precaptured_state_sql_is_ordered_and_idle_probe_has_no_from(self):
        for statement in (dml.ENTRY_SQL, dml.TRANSACTION_SQL):
            self.assertTrue(statement.startswith(
                "DECLARE @entry_count int = @@TRANCOUNT;\n"
                "DECLARE @entry_state smallint = XACT_STATE();"))
            self.assertIn("@entry_count AS transaction_count", statement)
            self.assertIn("@entry_state AS transaction_state", statement)
        self.assertNotIn("FROM", dml.ENTRY_SQL.upper())
