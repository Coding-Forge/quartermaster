"""§19.8 native decoder/registry tests; ctypes calls are synthetic only."""

import ctypes as c
import hashlib
import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_read as read
from adapters import demo_read_odbc as adapter
from adapters import operator_initialization_odbc as native_module
from adapters.demo_population_odbc import COLUMNS, PRIMARY, SESSION
from adapters.operator_initialization_queries import QUERIES as INITIAL
from adapters.operator_initialization_queries import TABLES
from test_operator_initialization_native import FakeLibrary, store, write_wide

SOURCE_PATHS = (
    "ontology/demo_read.py", "ontology/operator_demo_read.py",
    "ontology/adapters/demo_read_odbc.py", "ontology/demo_population.py",
    "ontology/demo_population_registry.py", "ontology/demo_population_schema.py",
    "ontology/demo_population_custody.py", "ontology/demo_population_recovery.py",
    "ontology/operational_records.py", "ontology/operational_example.py",
    "ontology/adapters/demo_population_odbc.py",
    "ontology/adapters/operator_initialization.py",
    "ontology/adapters/operator_initialization_odbc.py",
    "ontology/adapters/operator_initialization_queries.py",
    "ontology/adapters/operator_sql_preflight.py", "ontology/adapters/sql_profile.py",
    "ontology/contracts/validate.py",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


class DemoReadRegistryTests(unittest.TestCase):
    def test_exact_finite_read_registry_and_independent_query_fingerprint(self):
        names = {"identity", "state"} | {
            "permission:" + t for t in TABLES + tuple(COLUMNS)
        } | set(adapter.METADATA) | {"Q13:" + t for t in TABLES} | {
            prefix + t for prefix in ("count:", "rows:") for t in COLUMNS
        }
        self.assertEqual(set(adapter.QUERIES), names)
        self.assertEqual(len([n for n in names if n.startswith("permission:")]), 33)
        for key in adapter.METADATA + tuple("Q13:" + t for t in TABLES):
            self.assertEqual(adapter.QUERIES[key].sql, INITIAL[key].sql)
            self.assertEqual(adapter.QUERIES[key].columns, INITIAL[key].columns)
            self.assertEqual(adapter.QUERIES[key].max_rows,
                             1 if key.startswith("Q13:") else 512)
        controls = {f"setup:{i}": statement + ";"
                    for i, statement in enumerate(SESSION, 1)}
        controls.update(isolation="SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;",
                        begin="BEGIN TRANSACTION;", rollback="ROLLBACK TRANSACTION;")
        self.assertEqual(dict(adapter.CONTROLS), controls)
        for query in adapter.QUERIES.values():
            self.assertTrue(query.sql.lstrip().startswith("SELECT"))
            self.assertNotIn("?", query.sql)
            for forbidden in ("UPDLOCK", "NOLOCK", "COMMIT", "INSERT ", "UPDATE ",
                              "DELETE ", "CREATE ", "GRANT "):
                self.assertNotIn(forbidden, query.sql.upper())
        expected = {
            "queries": {name: {"sql": q.sql, "columns": q.columns, "max_rows": q.max_rows}
                        for name, q in adapter.QUERIES.items()},
            "controls": controls, "sequence": adapter.SEQUENCE,
        }
        self.assertEqual(adapter.query_set_sha256(), sha(canonical(expected)))
        with self.assertRaises(TypeError):
            adapter.QUERIES["arbitrary"] = adapter.QUERIES["identity"]

    def test_exact_overflow_projection_types_order_and_no_selector(self):
        for table, count in zip(COLUMNS, (1, 2, 1, 6), strict=True):
            query = adapter.QUERIES["rows:" + table]
            self.assertEqual(query.max_rows, count)
            self.assertEqual(tuple(n for n, _ in query.columns), COLUMNS[table])
            self.assertTrue(query.sql.startswith(f"SELECT TOP ({count + 1}) "))
            self.assertIn(f" FROM ontology_i2.[{table}] ORDER BY ", query.sql)
            self.assertTrue(query.sql.endswith(
                ",".join("[" + key + "]" for key in PRIMARY[table]) + ";"))
            self.assertNotIn("WHERE", query.sql)
            for name, kind in query.columns:
                self.assertIn("[" + name + "]", query.sql)
                self.assertEqual(kind, -4 if name.endswith("_bytes") else
                                 4 if name == "row_count" else -9)
        self.assertIn("[checkpoint]", adapter.QUERIES["rows:DemoImportReceipt"].sql)
        self.assertIn("CONVERT(nvarchar(10),[as_of_date],23)",
                      adapter.QUERIES["rows:DemoRecord"].sql)
        self.assertIn("CAST([run_id] AS nvarchar(36)) AS [run_id]",
                      adapter.QUERIES["rows:DemoExtension"].sql)
        self.assertEqual(adapter.SEQUENCE.count("begin"), 1)
        self.assertEqual(adapter.SEQUENCE.count("rollback"), 1)
        self.assertEqual(adapter.SEQUENCE[-2:], ("rollback", "state"))
        start = adapter.SEQUENCE.index("begin") + 2
        self.assertEqual(adapter.SEQUENCE[start:-2], adapter.PASS + adapter.PASS)

    def test_explicit_repository_source_map_raw_fingerprint(self):
        self.assertEqual(read.SOURCE_PATHS, SOURCE_PATHS)
        expected = {name: sha((read.ROOT / name).read_bytes()) for name in SOURCE_PATHS}
        self.assertEqual(read.reader_source_sha256(), sha(canonical(expected)))


class DemoReadNativeTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("offline native test")))

    def session(self):
        library = FakeLibrary()
        with patch("ctypes.CDLL", return_value=library):
            native = native_module.NativeODBC(
                "/synthetic/libodbc.so.2",
                driver_path="/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.5.so.1.1")
        session = adapter.ReadSession.__new__(adapter.ReadSession)
        session.native = native
        session.check = read.check
        session.check_window = Mock()
        session.admission = {}
        session.deadline = time.monotonic() + 180
        session.index = 0
        session.transaction_deadline = None
        session.begin_possible = False
        session.trace = []
        return session, library

    def configure(self, session, library, operation, rows, *,
                  name_override=None, type_override=None, extra_set=False):
        query = adapter.QUERIES.get(operation)
        current = [-1]
        attributes = {}

        def set_attr(handle, attribute, value, size):
            attributes[attribute] = value.value
            return 0

        def get_attr(handle, attribute, out, size, length):
            store(out, c.c_ulong, attributes[attribute])
            store(length, c.c_int, 8)
            return 0

        def describe(handle, column, name, capacity, length, kind, size, scale, nullable):
            expected_name, expected_type = query.columns[column - 1]
            text = name_override if name_override is not None else expected_name
            write_wide(name, text)
            store(length, c.c_short, len(text))
            store(kind, c.c_short, type_override if type_override is not None else expected_type)
            return 0

        def fetch(handle):
            current[0] += 1
            return 0 if current[0] < len(rows) else 100

        def get_data(handle, column, target, out, capacity, indicator):
            name, _ = query.columns[column - 1]
            value = rows[current[0]][name]
            if value is None:
                store(indicator, c.c_long, -1)
            elif target == -2:
                c.memmove(out, value, len(value))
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
            return 0

        library.SQLSetStmtAttr.side_effect = set_attr
        library.SQLGetStmtAttr.side_effect = get_attr
        library.SQLNumResultCols.side_effect = lambda handle, out: (
            store(out, c.c_short, len(query.columns) if query else 0) or 0)
        library.SQLDescribeColW.side_effect = describe
        library.SQLFetch.side_effect = fetch
        library.SQLGetData.side_effect = get_data
        library.SQLMoreResults.return_value = 0 if extra_set else 100

    def position(self, session, operation):
        session.index = adapter.SEQUENCE.index(operation)

    def record_row(self):
        return {name: (
            b"\x00\xff\x00" if name.endswith("_bytes") else
            "ABCDEFAB-CDEF-4ABC-8DEF-ABCDEFABCDEF" if name == "import_id" else
            None if name in ("definition_id", "evidence_kind") else
            "x"
        ) for name in COLUMNS["DemoRecord"]}

    def test_native_custom_rowset_binary_zero_bytes_null_selectors_uuid_case(self):
        session, library = self.session()
        row = self.record_row()
        self.position(session, "rows:DemoRecord")
        self.configure(session, library, "rows:DemoRecord", [row])
        rows = session.dispatch("rows:DemoRecord")
        self.assertEqual(rows[0]["key_bytes"], "00ff00")
        self.assertEqual(rows[0]["record_bytes"], "00ff00")
        self.assertEqual(rows[0]["import_id"], row["import_id"].lower())
        self.assertIsNone(rows[0]["definition_id"])
        self.assertEqual(library.SQLGetData.call_count, len(row))
        library.SQLMoreResults.assert_called_once()
        library.SQLFreeHandle.assert_called_once()
        self.assertEqual(session.trace[-1]["rows_sha256"],
                         sha(canonical(rows)))

    def test_every_binary_cap_indicator_warning_null_and_unknown_length(self):
        for column, cap in {"raw_bytes": 65536, "canonical_bytes": 65536,
                            "manifest_bytes": 131072, "record_bytes": 8192,
                            "key_bytes": 2048}.items():
            for indicator, status, accepted in (
                (0, 0, True), (3, 0, True), (cap, 0, True),
                (-1, 0, False), (-4, 0, False), (cap + 1, 0, False), (3, 1, False),
            ):
                with self.subTest(column=column, indicator=indicator, status=status):
                    session, library = self.session()

                    def get_data(handle, index, target, buffer, capacity, length,
                                 cap=cap, indicator=indicator, status=status):
                        self.assertEqual((target, capacity), (-2, cap))
                        c.memmove(buffer, b"\x00\xff\x00", 3)
                        store(length, c.c_long, indicator)
                        return status
                    library.SQLGetData.side_effect = get_data
                    if accepted:
                        value = session._cell(1, column, -4, "rows:DemoRecord")
                        self.assertEqual(len(value), 2 * indicator)
                        if indicator >= 3:
                            self.assertTrue(value.startswith("00ff00"))
                    else:
                        with self.assertRaises((read.ReadError, native_module.InitializationError)):
                            session._cell(1, column, -4, "rows:DemoRecord")
                    self.assertEqual(library.SQLGetData.call_count, 1)

    def test_dispatch_rejects_sql_shape_parameters_and_operation_before_native(self):
        cases = [
            ("arbitrary", {}), ("begin", {}),
            ("setup:1", {"sql": "DELETE FROM ontology_i2.DemoRecord;"}),
            ("setup:1", {"sql_sha256": "0" * 64}),
            ("setup:1", {"columns": (("invented", 4),)}),
            ("setup:1", {"max_rows": 1}),
            ("setup:1", {"parameters": ("x",)}),
            ("setup:1", {"parameters": []}),
        ]
        for operation, kwargs in cases:
            with self.subTest(operation=operation, kwargs=kwargs):
                session, library = self.session()
                with self.assertRaises(read.ReadError):
                    session.dispatch(operation, **kwargs)
                library.SQLExecDirectW.assert_not_called()
                library.SQLAllocHandle.assert_not_called()

    def test_scalar_exactly_one_row_and_demo_overflow_sentinel(self):
        for operation, rows in (
            ("count:DemoRecord", []), ("count:DemoRecord", [{"row_count": 6}] * 2),
            ("rows:DemoRecord", [self.record_row()] * 7),
        ):
            with self.subTest(operation=operation, count=len(rows)):
                session, library = self.session()
                self.position(session, operation)
                self.configure(session, library, operation, rows)
                with self.assertRaises(read.ReadError):
                    session.dispatch(operation)
                self.assertLessEqual(library.SQLFetch.call_count,
                                     adapter.QUERIES[operation].max_rows + 1)
                library.SQLFreeHandle.assert_called_once()

    def test_native_exact_column_type_name_and_extra_result_rejected_and_freed(self):
        for options in ({"name_override": "wrong"}, {"type_override": 12},
                        {"extra_set": True}):
            with self.subTest(options=options):
                session, library = self.session()
                self.position(session, "count:DemoRecord")
                self.configure(session, library, "count:DemoRecord", [{"row_count": 6}],
                               **options)
                with self.assertRaises(read.ReadError):
                    session.dispatch("count:DemoRecord")
                library.SQLFreeHandle.assert_called_once()

    def test_text_declared_utf16_bounds_and_required_null(self):
        for value in ("x" * 129, "\U0001f600" * 65, None):
            with self.subTest(value=value):
                session, _library = self.session()
                session.native.get_cell = Mock(return_value=value)
                with self.assertRaises(read.ReadError):
                    session._cell(1, "record_id", -9, "rows:DemoRecord")
                session.native.get_cell.assert_called_once()
        session, _library = self.session()
        session.native.get_cell = Mock(return_value="x" * 128)
        self.assertEqual(session._cell(1, "record_id", -9, "rows:DemoRecord"), "x" * 128)

    def test_expired_invocation_transaction_and_illegal_cleanup_do_not_dispatch(self):
        for fault in ("invocation", "transaction", "cleanup"):
            with self.subTest(fault=fault):
                session, library = self.session()
                if fault == "invocation":
                    session.deadline = time.monotonic() - 1
                elif fault == "transaction":
                    session.transaction_deadline = time.monotonic() - 1
                with self.assertRaises(read.ReadError):
                    session.dispatch("setup:1", **({"_cleanup": True} if fault == "cleanup" else {}))
                library.SQLExecDirectW.assert_not_called()

    def test_cancel_and_close_delegate_to_native_without_reconnect(self):
        session, _ = self.session()
        session.native.cancel = Mock()
        session.native.close = Mock()
        session.cancel()
        session.close()
        session.native.cancel.assert_called_once_with()
        session.native.close.assert_called_once_with()
        self.assertLessEqual(session.native.dispatch_deadline, time.monotonic() + 5)


if __name__ == "__main__":
    unittest.main()
