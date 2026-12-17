"""Independent native SQL scripts, descriptors, bounds and parameter oracles.

Every ODBC function is a Python fake. No driver, token, process or network is
accessed. These tests do not establish native/Fabric compatibility.
"""

import ctypes as c
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contracts"))
import demo_publication as pub
from adapters import demo_publication_odbc as adapter
from adapters import operator_initialization_odbc as abi
from demo_population import DemoError
from test_demo_publication import NEW_COLUMNS, OID, OLD_COLUMNS, STAMP, OfflineCase, sha
from test_demo_publication_custody import ORIGINAL, PASS_ALL, PASS_OLD, SETUP
from test_operator_initialization_native import FakeLibrary, store, write_wide


def native_errors():
    # Import-inertness tests reload the publication module in the combined run.
    return (pub.PublicationError, abi.InitializationError, DemoError, UnicodeEncodeError)

STATE_SQL = (
    "DECLARE @entry_count int = @@TRANCOUNT; "
    "DECLARE @entry_state smallint = XACT_STATE(); "
    "SELECT @entry_count AS transaction_count, @entry_state AS transaction_state, "
    "@@LOCK_TIMEOUT AS lock_timeout_ms, "
    "CAST(CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS int) AS implicit_transactions, "
    "transaction_isolation_level AS isolation_level, "
    "CAST(CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS int) AS xact_abort "
    "FROM sys.dm_exec_sessions WHERE session_id=@@SPID;"
)
STATE_COLUMNS = (
    ("transaction_count", 4), ("transaction_state", 5), ("lock_timeout_ms", 4),
    ("implicit_transactions", 4), ("isolation_level", 5), ("xact_abort", 4),
)
EVENT_COLUMNS = (
    ("event_sequence", -6), ("event_id", -9), ("singleton", -6), ("run_id", -9),
    ("event_kind", -9), ("candidate_sha256", -9), ("previous_event_sha256", -9),
    ("event_bytes", -3), ("event_sha256", -9),
)
RECORD_COLUMNS = (
    ("catalog_id", -9), ("catalog_version", -9), ("record_id", -9), ("import_id", -9),
    ("record_kind", -9), ("definition_id", -9), ("evidence_kind", -9),
    ("source_id", -9), ("as_of_date", -9), ("key_bytes", -3), ("key_sha256", -9),
    ("record_bytes", -3), ("record_sha256", -9),
)
RELEASE_COLUMNS = (
    ("catalog_id", -9), ("catalog_version", -9), ("release_id", -9), ("singleton", -6),
    ("candidate_sha256", -9), ("original_raw_sha256", -9), ("original_canonical_sha256", -9),
    ("record_snapshot_bytes", -3), ("record_snapshot_sha256", -9),
    ("catalog_bytes", -3), ("catalog_bytes_sha256", -9), ("manifest_bytes", -3),
    ("manifest_sha256", -9), ("validation_event_id", -9), ("review_event_id", -9),
    ("publication_event_id", -9),
)
UUID_FIELDS = (
    "release_id", "validation_event_id", "review_event_id", "publication_event_id",
    "event_id", "run_id", "workflow_id", "install_run_id",
)


def event_row():
    return {
        "event_sequence": 1, "event_id": OID, "singleton": 1, "run_id": OID,
        "event_kind": "validated", "candidate_sha256": "a" * 64,
        "previous_event_sha256": None, "event_bytes": b'{"a":1}',
        "event_sha256": sha(b'{"a":1}'),
    }


class PublicationRegistryTests(OfflineCase):
    def test_exact_closed_query_vocabulary_read_projections_counts_and_lock_order(self):
        names = {"identity", "state", "modules", "lock:extension", "lock:events", "lock:release"}
        names |= {"permission:" + t for t in ORIGINAL + tuple(OLD_COLUMNS) + tuple(NEW_COLUMNS)}
        names |= {"Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
                  "Q11a", "Q11b", "Q12a", "Q12b"}
        names |= {"Q13:" + t for t in ORIGINAL}
        names |= {prefix + t for prefix in ("count:", "rows:") for t in (
            tuple(OLD_COLUMNS) + tuple(NEW_COLUMNS))}
        self.assertEqual(set(adapter.QUERIES), names)
        self.assertEqual(adapter.PRE_PASS, PASS_OLD)
        self.assertEqual(adapter.PASS, PASS_ALL)
        self.assertEqual(adapter.QUERIES["state"].sql, STATE_SQL)
        self.assertEqual(adapter.QUERIES["state"].columns, STATE_COLUMNS)
        expected_locks = {
            "lock:extension": "SELECT [singleton] FROM ontology_i2.[DemoPublicationExtension] "
                              "WITH (UPDLOCK,HOLDLOCK) WHERE [singleton]=1;",
            "lock:events": "SELECT TOP (4) [event_sequence] FROM ontology_i2.[DemoPublicationEvent] "
                           "WITH (UPDLOCK,HOLDLOCK) ORDER BY [event_sequence];",
            "lock:release": "SELECT TOP (2) [catalog_id],[catalog_version] FROM "
                            "ontology_i2.[DemoPublishedCatalog] WITH (UPDLOCK,HOLDLOCK) "
                            "ORDER BY [catalog_id],[catalog_version];",
        }
        for operation, sql in expected_locks.items():
            self.assertEqual(adapter.QUERIES[operation].sql, sql)
        descriptors = {
            "DemoPublicationEvent": EVENT_COLUMNS, "DemoPublishedCatalog": RELEASE_COLUMNS,
            "DemoRecord": RECORD_COLUMNS,
        }
        for table, columns in descriptors.items():
            self.assertEqual(adapter.QUERIES["rows:" + table].columns, columns)
        primary = {
            "DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
            "DemoCatalog": ("catalog_id", "catalog_version"),
            "DemoRecord": ("catalog_id", "catalog_version", "record_id"),
            "DemoPublicationExtension": ("singleton",), "DemoPublicationEvent": ("event_sequence",),
            "DemoPublishedCatalog": ("catalog_id", "catalog_version"),
        }
        for table, count in zip(
                tuple(OLD_COLUMNS) + tuple(NEW_COLUMNS), (1, 2, 1, 6, 1, 3, 1), strict=True):
            query = adapter.QUERIES["rows:" + table]
            self.assertEqual(query.max_rows, count)
            self.assertTrue(query.sql.startswith(f"SELECT TOP ({count + 1}) "))
            self.assertTrue(query.sql.endswith(
                " ORDER BY " + ",".join("[" + key + "]" for key in primary[table]) + ";"))
            self.assertNotIn("WHERE", query.sql)
            self.assertEqual(adapter.QUERIES["count:" + table].sql,
                             f"SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[{table}];")
            self.assertEqual(adapter.QUERIES["count:" + table].columns, (("row_count", -5),))
        self.assertIn("CONVERT(nvarchar(10),[as_of_date],23)",
                      adapter.QUERIES["rows:DemoRecord"].sql)
        self.assertIn("CAST([checkpoint] AS nvarchar(64)) AS [checkpoint]",
                      adapter.QUERIES["rows:DemoImportReceipt"].sql)
        for query in adapter.QUERIES.values():
            self.assertNotIn("?", query.sql)
            self.assertNotIn("NOLOCK", query.sql)

    def test_fixed_insert_and_control_vocabulary_cannot_interpolate_data_or_old_identifiers(self):
        expected = {
            table: f"INSERT INTO ontology_i2.[{table}] ("
            + ",".join("[" + name + "]" for name in columns) + ") VALUES ("
            + ",".join("?" for _ in columns) + ")"
            for table, columns in NEW_COLUMNS.items()}
        self.assertEqual(dict(adapter.INSERTS), expected)
        controls = {f"setup:{i}": value for i, value in enumerate(SETUP, 1)}
        controls.update(begin="BEGIN TRANSACTION;", commit="COMMIT TRANSACTION;",
                        rollback="ROLLBACK TRANSACTION;")
        self.assertEqual(dict(adapter.CONTROLS), controls)
        for statements in (adapter.INSERTS.values(), adapter.CONTROLS.values()):
            for sql in statements:
                for forbidden in ("SQLEndTran", "NOLOCK", "MERGE", "GRANT", "TRUNCATE", "DROP "):
                    self.assertNotIn(forbidden, sql)
        with self.assertRaises(TypeError):
            adapter.QUERIES["caller-sql"] = adapter.QUERIES["identity"]


class PublicationPredicateRecoveryTests(OfflineCase):
    def test_retained_sql_server_prefix_not_and_parentheses_match_literal_expected_ast(self):
        expected = (
            "and",
            (("=", ("datalength", ("column", "candidate_sha256")), ("integer", 64)),
             ("not-like", ("column", "candidate_sha256"), ("literal", "%[^0-9a-f]%"))),
        )
        forms = (
            "DATALENGTH([candidate_sha256])=64 AND "
            "[candidate_sha256] NOT LIKE '%[^0-9a-f]%'",
            "(datalength([candidate_sha256])=(64) AND "
            "NOT [candidate_sha256] like '%[^0-9a-f]%')",
            "DATALENGTH(candidate_sha256)=64 AND "
            "NOT (candidate_sha256 LIKE '%[^0-9a-f]%')",
            "DATALENGTH(candidate_sha256)=64 AND "
            "NOT ((([candidate_sha256]) LIKE ('%[^0-9a-f]%')))",
        )
        for expression in forms:
            with self.subTest(expression=expression):
                self.assertEqual(adapter._expression(expression), expected)

    def test_not_comparison_and_or_precedence_and_operand_order_are_preserved(self):
        negative = ("not-like", ("column", "a"), ("literal", "p"))
        b = ("=", ("column", "b"), ("integer", 1))
        c = ("=", ("column", "c"), ("integer", 2))
        self.assertEqual(
            adapter._expression("NOT a LIKE 'p' AND b=1 OR c=2"),
            ("or", (("and", (negative, b)), c)),
        )
        self.assertEqual(
            adapter._expression("c=2 OR NOT (a LIKE 'p') AND b=1"),
            ("or", (c, ("and", (negative, b)))),
        )
        self.assertNotEqual(
            adapter._expression("NOT a LIKE 'p' AND b=1 OR c=2"),
            adapter._expression("NOT a LIKE 'p' AND (b=1 OR c=2)"),
        )
        self.assertEqual(
            adapter._expression("NOT a LIKE 'NOT AND OR'"),
            ("not-like", ("column", "a"), ("literal", "NOT AND OR")),
        )
        self.assertEqual(
            adapter._expression("a BETWEEN 1 AND 3 AND NOT b LIKE 'p'"),
            ("and", ((">=", ("column", "a"), ("integer", 1)),
                     ("<=", ("column", "a"), ("integer", 3)),
                     ("not-like", ("column", "b"), ("literal", "p")))),
        )

    def test_prefix_not_rejects_non_like_operands_and_unsupported_sql(self):
        forbidden = (
            "NOT (a LIKE 'p' AND b=1)", "NOT (a LIKE 'p' OR b=1)",
            "NOT a=1", "NOT (a<>1)", "NOT a BETWEEN 1 AND 3", "NOT a IS NULL",
            "NOT NOT a LIKE 'p'", "NOT (a NOT LIKE 'p')", "NOT a",
            "NOT DATALENGTH(a) LIKE 'p'", "NOT 'a' LIKE 'p'",
            "NOT a LIKE b", "NOT a LIKE 1", "NOT CAST(a AS varchar(64)) LIKE 'p'",
            "NOT EXISTS (SELECT 1)", "NOT a LIKE 'p' ESCAPE '!'",
            "NOT a LIKE 'p';", "NOT a LIKE 'p' trailing", "NOT (a LIKE 'p'",
        )
        for expression in forbidden:
            with self.subTest(expression=expression):
                with self.assertRaises(pub.PublicationError) as caught:
                    adapter._expression(expression)
                self.assertEqual(caught.exception.code, "schema-mismatch")

    def test_normalization_does_not_equate_positive_like_or_different_pattern(self):
        negative = adapter._expression("NOT a LIKE '%[^0-9a-f]%'")
        for changed in ("a LIKE '%[^0-9a-f]%'", "NOT a LIKE '%[^0-9a-g]%'",
                        "NOT b LIKE '%[^0-9a-f]%'"):
            with self.subTest(changed=changed):
                self.assertNotEqual(negative, adapter._expression(changed))

    def test_parser_refuses_length_token_and_nesting_overflow_with_fixed_error(self):
        oversized = (
            "a=1" + " " * 16382,
            # Four tokens per repeated clause, plus the final three = 4099.
            "a=1 OR " * 1024 + "a=1",
            "(" * 33 + "a=1" + ")" * 33,
        )
        for expression in oversized:
            with self.subTest(length=len(expression)):
                with self.assertRaises(pub.PublicationError) as caught:
                    adapter._expression(expression)
                self.assertEqual(caught.exception.code, "schema-mismatch")


class PublicationNativeTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(pub, "now", return_value=STAMP))
        self.enterContext(patch("demo_population.now", return_value=STAMP))
        self.enterContext(patch.object(abi.Runtime, "utc", return_value=datetime.fromisoformat(STAMP)))

    def session(self, mode="validate-current", *, active=True):
        library = FakeLibrary()
        with patch("ctypes.CDLL", return_value=library):
            native = abi.NativeODBC(
                "/synthetic/libodbc.so.2",
                driver_path="/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.5.so.1.1")
        session = adapter.PublicationSession.__new__(adapter.PublicationSession)
        session.native = native
        session.deadline = time.monotonic() + 180
        session.permit = {
            "mode": mode, "not_before_utc": "2026-12-17T16:59:00.000000Z",
            "expires_utc": "2026-12-17T17:20:00.000000Z"}
        session.owner = None
        session.transaction_deadline = None
        session.begin_possible = active
        session.owned_transaction_seen = active
        session.commit_attempted = False
        session.setup_index = 11
        session.ddl_index = 0
        session.insert_index = 0
        session.slices = ()
        return session, library

    def script(self, library, descriptors, rows, *, metadata_type=None, metadata_name=None,
               type_overrides=None,
               indicator_override=None, status=0, extra_result=False):
        attributes, current = {}, [-1]

        def set_attribute(handle, attribute, value, size):
            attributes[attribute] = value.value
            return 0

        def get_attribute(handle, attribute, out, size, length):
            store(out, c.c_ulong, attributes[attribute])
            store(length, c.c_int, 8)
            return 0

        def describe(handle, ordinal, name, capacity, length, kind, size, scale, nullable):
            expected_name, expected_type = descriptors[ordinal - 1]
            text = metadata_name if metadata_name is not None else expected_name
            write_wide(name, text)
            store(length, c.c_short, len(text))
            store(kind, c.c_short, (type_overrides or {}).get(
                expected_name, metadata_type if metadata_type is not None else expected_type))
            return 0

        def fetch(handle):
            current[0] += 1
            return 0 if current[0] < len(rows) else 100

        def data(handle, ordinal, target, out, capacity, indicator):
            name, _ = descriptors[ordinal - 1]
            value = rows[current[0]][name]
            if value is None:
                store(indicator, c.c_long, -1)
            elif target == -2:
                c.memmove(out, value, min(len(value), capacity))
                store(indicator, c.c_long, len(value))
            elif target == -25:
                store(out, c.c_long, value)
                store(indicator, c.c_long, 8)
            elif target == -7:
                store(out, c.c_ubyte, int(value))
                store(indicator, c.c_long, 1)
            else:
                write_wide(out, value)
                store(indicator, c.c_long, len(value.encode("utf-16-le")))
            if indicator_override is not None and target == -2:
                store(indicator, c.c_long, indicator_override)
            return status

        library.SQLSetStmtAttr.side_effect = set_attribute
        library.SQLGetStmtAttr.side_effect = get_attribute
        library.SQLNumResultCols.side_effect = lambda handle, out: (
            store(out, c.c_short, len(descriptors)) or 0)
        library.SQLDescribeColW.side_effect = describe
        library.SQLFetch.side_effect = fetch
        library.SQLGetData.side_effect = data
        library.SQLMoreResults.return_value = 0 if extra_result else 100

    def test_exact_native_descriptors_binary_retrieval_and_nullable_event_predecessor(self):
        session, library = self.session()
        row = event_row()
        self.script(library, EVENT_COLUMNS, [row])
        rows = session.dispatch("rows:DemoPublicationEvent")
        self.assertEqual(rows, [{**row, "event_bytes": row["event_bytes"].hex()}])
        binary = [call.args for call in library.SQLGetData.call_args_list if call.args[2] == -2]
        self.assertEqual(len(binary), 1)
        self.assertEqual(binary[0][4], 32768)
        self.assertEqual(library.SQLGetData.call_count, 9)
        library.SQLMoreResults.assert_called_once()
        self.assertFalse(session.native.stmt)
        library.SQLFreeHandle.assert_called_once()

    def test_descriptor_name_types_and_extra_result_rejected_without_fallback(self):
        faults = (
            {"metadata_name": "unexpected"},
            {"type_overrides": {"event_bytes": -4}},
            {"type_overrides": {"event_bytes": -2}},
            {"type_overrides": {"event_bytes": 12}},
            {"extra_result": True},
        )
        for fault in faults:
            with self.subTest(fault=fault):
                session, library = self.session()
                self.script(library, EVENT_COLUMNS, [event_row()], **fault)
                with self.assertRaises(native_errors()):
                    session.dispatch("rows:DemoPublicationEvent")
                library.SQLExecDirectW.assert_called_once()
                library.SQLFreeHandle.assert_called_once()

    def test_binary_null_unknown_total_overflow_warning_and_empty_are_rejected(self):
        for indicator, status in ((-1, 0), (-4, 0), (0, 0), (32769, 0), (5, 1)):
            with self.subTest(indicator=indicator, status=status):
                session, library = self.session()
                self.script(library, EVENT_COLUMNS, [event_row()],
                            indicator_override=indicator, status=status)
                with self.assertRaises(native_errors()):
                    session.dispatch("rows:DemoPublicationEvent")
                self.assertEqual(library.SQLExecDirectW.call_count, 1)
                library.SQLFreeHandle.assert_called_once()

    def test_all_new_release_binary_caps_are_one_call_and_no_text_conversion(self):
        for column, cap in (("record_snapshot_bytes", 8192), ("catalog_bytes", 65536),
                            ("manifest_bytes", 32768)):
            with self.subTest(column=column):
                session, library = self.session(mode="inspect-release")
                row = {name: 1 if kind == -6 else b"x" if kind == -3 else
                       OID if name in UUID_FIELDS else "a" * 64 if name.endswith("_sha256")
                       else "quartermaster-supply-chain" if name == "catalog_id" else "0.1.0"
                       for name, kind in RELEASE_COLUMNS}
                row[column] = b"\x00" * cap
                self.script(library, RELEASE_COLUMNS, [row])
                actual = session.dispatch("rows:DemoPublishedCatalog")
                self.assertEqual(bytes.fromhex(actual[0][column]), b"\x00" * cap)
                ordinal = [name for name, _ in RELEASE_COLUMNS].index(column) + 1
                calls = [call.args for call in library.SQLGetData.call_args_list
                         if call.args[1] == ordinal]
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0][2], -2)
                self.assertEqual(calls[0][4], cap)

    def test_top_overflow_row_is_rejected_not_silently_truncated(self):
        session, library = self.session()
        self.script(library, EVENT_COLUMNS, [event_row()] * 4)
        with self.assertRaises(pub.PublicationError):
            session.dispatch("rows:DemoPublicationEvent")
        self.assertEqual(library.SQLFetch.call_count, 4)
        self.assertEqual(library.SQLGetData.call_count, 27)

    def test_typed_parameter_binding_copies_exact_values_not_sql_literals(self):
        session, library = self.session()
        native = session.native
        native.stmt = native.handle(42)
        native.dispatch_deadline = time.monotonic() + 15
        observed = []

        def bind(handle, ordinal, direction, c_type, sql_type, size, digits, buffer, length, indicator):
            value_length = c.cast(indicator, c.POINTER(c.c_long))[0]
            observed.append((ordinal, c_type, sql_type, size, value_length,
                             c.string_at(buffer, max(0, value_length))))
            return 0

        library.SQLBindParameter.side_effect = bind
        values = (
            ("DemoPublicationEvent", "event_bytes", b"\x00\xff'\x00".hex(), -2, -3, 32768, b"\x00\xff'\x00"),
            ("DemoPublicationEvent", "event_sequence", 2, -28, -6, 3, b"\x02"),
            ("DemoPublicationEvent", "event_id", OID, 1, -11, 36, OID.encode()),
            ("DemoPublishedCatalog", "catalog_id", "synthetic-'--\u2603", -8, -9, 128,
             "synthetic-'--\u2603".encode("utf-16-le")),
            ("DemoPublicationEvent", "candidate_sha256", "a" * 64, 1, 1, 64, b"a" * 64),
            ("DemoPublicationEvent", "event_kind", "published", 1, 12, 32, b"published"),
            ("DemoPublicationEvent", "previous_event_sha256", None, 1, 1, 64, b""),
        )
        keepalive = []
        for ordinal, (table, name, value, c_type, sql_type, size, expected) in enumerate(values, 1):
            keepalive.append(session._parameter(table, name, value, ordinal))
            actual = observed[-1]
            self.assertEqual(actual, (ordinal, c_type, sql_type, size,
                                      -1 if value is None else len(expected), expected))
        library.SQLExecDirectW.assert_not_called()
        self.assertEqual(len(keepalive), 7)

    def test_parameter_bounds_types_ascii_hash_uuid_and_nullability_fail_before_dispatch(self):
        invalid = (
            ("event_sequence", True), ("event_sequence", 0), ("event_sequence", 4),
            ("singleton", 2), ("event_id", "ABCDEFAB-CDEF-4ABC-8DEF-ABCDEFABCDEF"),
            ("event_id", "not-a-uuid"),
            ("event_kind", "\u2603"), ("event_kind", "x" * 33), ("event_kind", "x\0y"),
            ("event_bytes", ""), ("event_bytes", "00" * 32769), ("event_bytes", "A0"),
            ("event_bytes", "abc"), ("event_bytes", b"raw-not-hex"),
            ("candidate_sha256", "A" * 64), ("candidate_sha256", "a" * 63),
            ("candidate_sha256", None), ("event_id", None),
        )
        for name, value in invalid:
            with self.subTest(name=name, value=str(value)[:50]):
                session, library = self.session()
                with self.assertRaises(native_errors()):
                    session._parameter("DemoPublicationEvent", name, value, 1)
                library.SQLBindParameter.assert_not_called()
                library.SQLExecDirectW.assert_not_called()

    def test_bind_failure_frees_statement_and_never_dispatches_sql(self):
        session, library = self.session()
        self.script(library, (), [])
        library.SQLBindParameter.return_value = -1
        row = event_row()
        row["event_bytes"] = row["event_bytes"].hex()
        with self.assertRaises(native_errors()):
            session.dispatch("insert:DemoPublicationEvent", row=row)
        library.SQLExecDirectW.assert_not_called()
        library.SQLFreeHandle.assert_called_once()

    def test_insert_uses_placeholders_and_stable_typed_buffers_through_native_execution(self):
        session, library = self.session()
        self.script(library, (), [])
        row = event_row()
        row["event_bytes"] = row["event_bytes"].hex()
        bound = []

        def bind(handle, ordinal, direction, c_type, sql_type, size, digits, buffer, length, indicator):
            bound.append((ordinal, buffer, indicator, c_type))
            return 0

        def execute(handle, wide, length):
            sql = c.string_at(wide, length * 2).decode("utf-16-le")
            expected = "INSERT INTO ontology_i2.[DemoPublicationEvent] (" + ",".join(
                "[" + name + "]" for name, _ in EVENT_COLUMNS) + ") VALUES (?,?,?,?,?,?,?,?,?)"
            self.assertEqual(sql, expected)
            self.assertNotIn(OID, sql)
            self.assertEqual(len(bound), 9)
            # Re-read native pointers after all bindings: buffers must still live.
            raw_buffer = bound[7][1]
            length = c.cast(bound[7][2], c.POINTER(c.c_long))[0]
            self.assertEqual(c.string_at(raw_buffer, length), b'{"a":1}')
            return 0

        library.SQLBindParameter.side_effect = bind
        library.SQLExecDirectW.side_effect = execute
        self.assertEqual(session.dispatch("insert:DemoPublicationEvent", row=row), [])
        library.SQLExecDirectW.assert_called_once()

    def test_unknown_operations_wrong_phase_and_repeated_commit_never_reach_native(self):
        for operation in ("SELECT 1", "insert:DemoRecord", "ddl:7", "drop", "commit;SELECT 1"):
            with self.subTest(operation=operation):
                session, library = self.session()
                with self.assertRaises(pub.PublicationError):
                    session.dispatch(operation)
                library.SQLAllocHandle.assert_not_called()
        session, library = self.session(mode="inspect-release")
        with self.assertRaises(pub.PublicationError):
            session.dispatch("commit")
        library.SQLExecDirectW.assert_not_called()
        session, library = self.session()
        self.script(library, (), [])
        session.dispatch("commit")
        with self.assertRaises(pub.PublicationError):
            session.dispatch("commit")
        library.SQLExecDirectW.assert_called_once()

    def test_expired_permit_blocks_normal_dispatch_but_owned_rollback_can_cleanup(self):
        session, library = self.session()
        session.permit["expires_utc"] = STAMP
        self.script(library, (), [])
        with self.assertRaises(pub.PublicationError):
            session.dispatch("state")
        library.SQLExecDirectW.assert_not_called()
        self.assertEqual(session.dispatch("rollback", cleanup=True), [])
        library.SQLExecDirectW.assert_called_once()
        self.assertEqual(session.native.permit_windows, ())
        self.assertFalse(session.begin_possible)


if __name__ == "__main__":
    unittest.main()
