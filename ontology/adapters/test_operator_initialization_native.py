"""Mocked ctypes only: ABI, bounded capture and real worker dispatch protocol."""

import base64
import ctypes as c
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import struct
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_operator_initialization import (
    CONFIG, NOW, USER, SECRET, OfflineCase, encode, oi, permit, queries,
)
from test_operator_initialization_lifecycle import envelope
from adapters import operator_initialization_odbc as odbc


def store(pointer, kind, value):
    c.cast(pointer, c.POINTER(kind))[0] = value


def write_wide(buffer, value):
    raw = value.encode("utf-16-le") + b"\0\0"
    c.memmove(buffer, raw, len(raw))


class FakeLibrary:
    """Python functions with ctypes-style writable signature attributes."""

    def __init__(self):
        names = (
            "SQLAllocHandle SQLFreeHandle SQLSetEnvAttr SQLSetConnectAttrW "
            "SQLGetConnectAttrW SQLDriverConnectW SQLDisconnect SQLSetStmtAttr "
            "SQLGetStmtAttr SQLExecDirectW SQLBindParameter SQLNumResultCols "
            "SQLDescribeColW SQLFetch SQLGetData SQLGetDiagRecW SQLMoreResults "
            "SQLCancelHandle SQLGetInfoW"
        ).split()
        for name in names:
            setattr(self, name, Mock(return_value=0))
        self.SQLGetDiagRecW.return_value = 100
        self.SQLMoreResults.return_value = 100
        self.SQLAllocHandle.side_effect = lambda kind, parent, out: (
            store(out, c.c_void_p, 42) or 0)


class NativeTests(OfflineCase):
    def native(self):
        library = FakeLibrary()
        with patch("ctypes.CDLL", return_value=library) as load:
            native = odbc.NativeODBC(
                "/synthetic/libodbc.so.2",
                driver_path="/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.5.so.1.1")
        load.assert_called_once_with("/synthetic/libodbc.so.2", mode=oi.os.RTLD_LOCAL | oi.os.RTLD_NOW)
        return native, library

    def setup_rows(self, native, library, operation, rows, *, metadata_type=None,
                   metadata_name=None):
        query = queries.QUERIES[operation]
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
            text = metadata_name if metadata_name is not None else expected_name
            write_wide(name, text)
            store(length, c.c_short, len(text))
            store(kind, c.c_short, metadata_type if metadata_type is not None else expected_type)
            return 0

        def fetch(handle):
            current[0] += 1
            return 0 if current[0] < len(rows) else 100

        def get_data(handle, column, target, out, capacity, indicator):
            value = rows[current[0]][column - 1]
            if value is None:
                store(indicator, c.c_long, -1)
            elif target == -25:
                store(out, c.c_long, value)
                store(indicator, c.c_long, 8)
            elif target == -7:
                store(out, c.c_ubyte, value)
                store(indicator, c.c_long, 1)
            else:
                raw = value.encode("utf-16-le")
                if len(raw) + 2 <= capacity:
                    c.memmove(out, raw + b"\0\0", len(raw) + 2)
                store(indicator, c.c_long, len(raw))
            return 0

        library.SQLSetStmtAttr.side_effect = set_attr
        library.SQLGetStmtAttr.side_effect = get_attr
        library.SQLNumResultCols.side_effect = lambda handle, out: (
            store(out, c.c_short, len(query.columns)) or 0)
        library.SQLDescribeColW.side_effect = describe
        library.SQLFetch.side_effect = fetch
        library.SQLGetData.side_effect = get_data

    def test_all_native_functions_have_explicit_lp64_signed_signatures(self):
        native, library = self.native()
        self.assertIs(native.wide, c.c_ushort)
        self.assertEqual(c.sizeof(native.wide), 2)
        self.assertEqual(c.sizeof(native.length), 8)
        self.assertEqual(native.length(-1).value, -1)
        self.assertEqual(native.ulength(-1).value, 2**64 - 1)
        for name, function in vars(library).items():
            with self.subTest(function=name):
                self.assertIs(function.restype, c.c_short)
                self.assertIsInstance(function.argtypes, list)
                self.assertNotIn(c.c_wchar, function.argtypes)
        self.assertEqual(library.SQLGetData.argtypes,
                         [c.c_void_p, c.c_ushort, c.c_short, c.c_void_p,
                          c.c_long, c.POINTER(c.c_long)])
        self.assertEqual(library.SQLBindParameter.argtypes,
                         [c.c_void_p, c.c_ushort, c.c_short, c.c_short, c.c_short,
                          c.c_ulong, c.c_short, c.c_void_p, c.c_long, c.POINTER(c.c_long)])
        self.assertEqual(library.SQLGetDiagRecW.argtypes,
                         [c.c_short, c.c_void_p, c.c_short, c.POINTER(c.c_ushort),
                          c.POINTER(c.c_int), c.POINTER(c.c_ushort), c.c_short,
                          c.POINTER(c.c_short)])

    def test_width_probe_rejects_wchar4_and_guard_corruption_before_connect(self):
        for wrong_width, corrupt in ((False, False), (True, False), (False, True)):
            with self.subTest(wrong_width=wrong_width, corrupt=corrupt):
                native, library = self.native()
                library.SQLSetEnvAttr.side_effect = lambda handle, attr, value, size: (
                    -1 if attr == -2147483647 else 0)

                def diagnostic(kind, handle, record, state, code, text, capacity, length):
                    raw = "HY092\0".encode("utf-32-le" if wrong_width else "utf-16-le")
                    c.memmove(state, raw, len(raw))
                    write_wide(text, "expected manager diagnostic")
                    store(length, c.c_short, 27)
                    if corrupt:
                        c.cast(text, c.POINTER(c.c_ubyte))[2050] = 0
                    return 0

                library.SQLGetDiagRecW.side_effect = diagnostic
                if wrong_width or corrupt:
                    self.rejects(native.verify_width, code="abi-unverified")
                else:
                    native.verify_width()
                library.SQLDriverConnectW.assert_not_called()

    def test_integer_bit_and_text_indicators_are_exact_not_coerced_or_retried(self):
        for kind, value, indicator, valid in (
            (4, 17, 8, True), (4, 17, 4, False), (4, 17, -4, False),
            (-7, 1, 1, True), (-7, 0, 1, True), (-7, 2, 1, False),
            (-7, 1, 8, False), (-9, "x", -4, False), (-9, "x", 1, False),
            (-9, "x", -1, True), (-9, "x", 32770, False),
        ):
            with self.subTest(kind=kind, indicator=indicator, value=value):
                native, library = self.native()

                def data(handle, column, target, out, capacity, ind):
                    if kind == -9:
                        write_wide(out, value)
                    else:
                        store(out, c.c_ubyte if kind == -7 else c.c_long, value)
                    store(ind, c.c_long, indicator)
                    return 0

                library.SQLGetData.side_effect = data
                if valid:
                    actual = native.get_cell(1, kind)
                    self.assertEqual(actual, None if indicator == -1 else
                                     bool(value) if kind == -7 else value)
                else:
                    self.rejects(native.get_cell, 1, kind, code="result-invalid")
                self.assertEqual(library.SQLGetData.call_count, 1)
        native, _ = self.native()
        self.rejects(native.get_cell, 1, 12, code="result-invalid")

    def test_text_utf8_limit_surrogates_terminator_and_buffer_bound(self):
        for text, accepted in (("x" * 16384, True), ("\u00e9" * 8192, True),
                               ("\u00e9" * 8193, False), ("\U0001f600" * 4097, False)):
            with self.subTest(length=len(text), accepted=accepted):
                native, library = self.native()

                def data(handle, column, target, out, capacity, indicator):
                    self.assertEqual(capacity, 16385 * 2)
                    write_wide(out, text)
                    store(indicator, c.c_long, len(text.encode("utf-16-le")))
                    return 0

                library.SQLGetData.side_effect = data
                if accepted:
                    self.assertEqual(native.get_cell(1, -9), text)
                else:
                    self.rejects(native.get_cell, 1, -9, code="result-invalid")
                self.assertEqual(library.SQLGetData.call_count, 1)
        for raw in (b"\x00\xd8", b"a\x00"):
            native, library = self.native()

            def malformed(handle, column, target, out, capacity, indicator):
                c.memmove(out, raw + b"x\x00", 4)  # second unit is not a terminator
                store(indicator, c.c_long, 2)
                return 0

            library.SQLGetData.side_effect = malformed
            self.rejects(native.get_cell, 1, -9, code="result-invalid")

    def test_exact_scalar_and_metadata_512_513_caps(self):
        for operation, count, accepted in (
            ("Q12b", 512, True), ("Q12b", 513, False),
            ("Q12a", 0, False), ("Q12a", 1, True), ("Q12a", 2, False),
        ):
            with self.subTest(operation=operation, count=count):
                native, library = self.native()
                rows = [[0] * len(queries.QUERIES[operation].columns) for _ in range(count)]
                self.setup_rows(native, library, operation, rows)
                if accepted:
                    raw = native.execute(operation, queries.QUERIES[operation].sql, "Synthetic")
                    self.assertEqual(json.loads(raw)["rows"], rows)
                    self.assertEqual(raw, encode(json.loads(raw)))
                else:
                    self.rejects(native.execute, operation, queries.QUERIES[operation].sql,
                                 "Synthetic", code="result-invalid")
                self.assertLessEqual(library.SQLFetch.call_count, 513)
                library.SQLBindParameter.assert_not_called()

    def test_q14_entry_batch_preserves_projection_types_and_one_resultset(self):
        row = [0, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0]
        for more_results in (100, 0):
            with self.subTest(more_results=more_results):
                native, library = self.native()
                self.setup_rows(native, library, "Q14", [row])
                library.SQLMoreResults.return_value = more_results
                sql = queries.QUERIES["Q14"].sql
                if more_results == 100:
                    raw = native.execute("Q14", sql, "Synthetic")
                    captured = json.loads(raw)
                    self.assertEqual(captured["rows"], [row])
                    self.assertEqual(captured["columns"], [
                        "transaction_count", "transaction_state", "lock_timeout_ms",
                        "implicit_transactions", "ansi_nulls", "ansi_padding",
                        "ansi_warnings", "arithabort", "concat_null_yields_null",
                        "quoted_identifier", "numeric_roundabort",
                    ])
                else:
                    self.rejects(native.execute, "Q14", sql, "Synthetic", code="result-invalid")
                library.SQLExecDirectW.assert_called_once()
                args = library.SQLExecDirectW.call_args.args
                self.assertEqual(bytes(args[1]).decode("utf-16-le"), sql + "\0")
                self.assertEqual(args[2], len(sql))
                library.SQLBindParameter.assert_not_called()
                library.SQLMoreResults.assert_called_once()

    def test_projection_type_and_extra_results_fail_without_drain_or_retry(self):
        for changes in ({"metadata_type": -9}, {"metadata_name": "unexpected"},
                        {"more_results": 0}):
            with self.subTest(changes=changes):
                native, library = self.native()
                self.setup_rows(native, library, "Q12a", [[0]],
                                **{k: v for k, v in changes.items() if k != "more_results"})
                if "more_results" in changes:
                    library.SQLMoreResults.return_value = 0
                self.rejects(native.execute, "Q12a", queries.QUERIES["Q12a"].sql,
                             "Synthetic", code="result-invalid")
                self.assertEqual(library.SQLExecDirectW.call_count, 1)
                self.assertLessEqual(library.SQLMoreResults.call_count, 1)

    def test_encoded_envelope_escape_expansion_is_capped_before_append(self):
        native, library = self.native()
        self.setup_rows(native, library, "Q7", [[1, 2, "\0" * 12000, "PK", 1, False]])
        self.rejects(native.execute, "Q7", queries.QUERIES["Q7"].sql, "Synthetic",
                     code="result-invalid")
        self.assertEqual(library.SQLFetch.call_count, 1)
        self.assertEqual(library.SQLGetData.call_count, 3)

    def test_native_envelope_exact_65536_and_one_byte_over_boundary(self):
        rows = [[1, 2, "\0" * 10000, "PK", 1, False], [1, 2, "", "PK", 1, False]]
        expected = {"columns": [name for name, _ in queries.QUERIES["Q7"].columns],
                    "diagnostics": [], "rows": rows}
        padding = 65536 - len(encode(expected))
        for extra in (0, 1):
            with self.subTest(extra=extra):
                native, library = self.native()
                rows[1][2] = "a" * (padding + extra)
                self.setup_rows(native, library, "Q7", rows)
                if extra:
                    self.rejects(native.execute, "Q7", queries.QUERIES["Q7"].sql, "Synthetic",
                                 code="result-invalid")
                else:
                    actual = native.execute("Q7", queries.QUERIES["Q7"].sql, "Synthetic")
                    self.assertEqual(actual, encode(expected))
                    self.assertEqual(len(actual), 65536)

    def test_q1_only_bound_private_catalog_and_controls_reject_resultsets(self):
        native, library = self.native()
        self.setup_rows(native, library, "Q1", [[1, 1, 1, 1, 7]])
        native.execute("Q1", queries.QUERIES["Q1"].sql, "PrivateSyntheticCatalog")
        self.assertEqual(library.SQLBindParameter.call_count, 1)
        parameter = library.SQLBindParameter.call_args.args[7]
        self.assertEqual(bytes(parameter).decode("utf-16-le").rstrip("\0"),
                         "PrivateSyntheticCatalog")
        for count, more in ((1, 100), (0, 0), (0, 100)):
            with self.subTest(count=count, more=more):
                native, library = self.native()
                attributes = {}
                library.SQLSetStmtAttr.side_effect = lambda handle, attr, value, size: (
                    attributes.update({attr: value.value}) or 0)
                library.SQLGetStmtAttr.side_effect = lambda handle, attr, out, size, length: (
                    store(out, c.c_ulong, attributes[attr]) or 0)
                library.SQLNumResultCols.side_effect = lambda handle, out: (
                    store(out, c.c_short, count) or 0)
                library.SQLMoreResults.return_value = more
                if count or more == 0:
                    self.rejects(native.execute, "C1", queries.CONTROLS["C1"], "Synthetic",
                                 code="result-invalid")
                else:
                    self.assertIsNone(native.execute("C1", queries.CONTROLS["C1"], "Synthetic"))
                library.SQLFetch.assert_not_called()
                library.SQLBindParameter.assert_not_called()
                self.assertLessEqual(library.SQLMoreResults.call_count, 1)

    def test_unexpected_diagnostics_bounded_transient_and_never_drained(self):
        for result, length in ((1, 1024), (0, -4), (0, 1025), (0, 1024), (0, 1)):
            with self.subTest(result=result, length=length):
                native, library = self.native()

                def diagnostic(kind, handle, record, state, code, text, capacity, out):
                    self.assertEqual(record, 1)
                    self.assertEqual(capacity, 1025)
                    write_wide(text, SECRET)
                    store(out, c.c_short, length)
                    return result

                library.SQLGetDiagRecW.side_effect = diagnostic
                error = self.rejects(native.diagnostic, 3, native.stmt, code="diagnostic")
                self.assertNotIn(SECRET, str(error))
                self.assertEqual(library.SQLGetDiagRecW.call_count, 1)

    def test_free_does_not_query_diagnostics_on_destroyed_handle(self):
        native, library = self.native()
        native.stmt = native.handle(42)
        native.free(3, native.stmt)
        library.SQLGetDiagRecW.assert_not_called()
        self.assertFalse(native.stmt)

    def test_terminal_no_data_fetch_and_more_results_still_inspect_diagnostics(self):
        for function in ("SQLFetch", "SQLMoreResults"):
            for diagnostic_return in (100, 0):
                with self.subTest(function=function, diagnostic_return=diagnostic_return):
                    native, library = self.native()
                    getattr(library, function).return_value = 100

                    def diagnostic(kind, handle, record, state, code, text, capacity, length):
                        if diagnostic_return == 0:
                            write_wide(text, SECRET)
                            store(length, c.c_short, len(SECRET))
                        return diagnostic_return

                    library.SQLGetDiagRecW.side_effect = diagnostic
                    if diagnostic_return == 0:
                        self.rejects(native.checked, function, 3, native.stmt,
                                     native.stmt, no_data=True, code="diagnostic")
                    else:
                        self.assertEqual(native.checked(function, 3, native.stmt,
                                                        native.stmt, no_data=True), 100)
                    self.assertEqual(library.SQLGetDiagRecW.call_count, 1)

    def test_deadline_and_stop_gate_native_dispatch_but_allow_disconnect(self):
        native, library = self.native()
        native.dispatch_deadline = 1
        with patch.object(odbc.time, "monotonic", return_value=1):
            self.rejects(native.checked, "SQLExecDirectW", 3, native.stmt,
                         native.stmt, None, 0, code="timeout")
            native.checked("SQLDisconnect", 2, native.dbc, native.dbc)
        library.SQLExecDirectW.assert_not_called()
        self.assertEqual(library.SQLDisconnect.call_count, 1)
        native.stop.set()
        self.rejects(native.allocate, 3, native.dbc, code="timeout")


class WorkerProtocolTests(OfflineCase):
    def test_worker_forwards_rejected_capture_but_still_blocks_next_native_dispatch(self):
        sequence = queries.SEQUENCES["initialize"][:16]
        token = "offline-only"
        rejected = json.loads(envelope("Q14"))
        rejected["rows"][0][0] = 1
        for malformed, next_execute in ((False, False), (False, True), (True, False)):
            with self.subTest(malformed=malformed, next_execute=next_execute):
                config = oi.ConfigSnapshot("0" * 64, oi.parse_config(CONFIG), CONFIG)
                snapshots = oi.Snapshots(
                    config, permit(), permit("initialize"), {},
                    tuple(b"CREATE TABLE synthetic (id int);" for _ in range(38)))
                channel = Mock()
                channel.control.side_effect = [
                    {"type": "snapshot", "mode": "initialize", "config": "/synthetic/config",
                     "read_permit": "/synthetic/read", "ddl_permit": "/synthetic/ddl"},
                    {"type": "abi"}, {"type": "token", "length": len(token),
                                      "sha256": oi.sha256(token.encode())},
                    {"type": "token-part", "offset": 0, "value": token}, {"type": "connect"},
                ] + [{"type": "execute", "index": i, "operation": op}
                     for i, op in enumerate(sequence)] + [
                    {"type": "execute", "index": 16, "operation": "Q1"} if next_execute
                    else {"type": "close"}]
                native = Mock()
                rejected_raw = encode({**rejected, "diagnostics": [SECRET]}
                                      if malformed else rejected)

                def execute(operation, sql, database):
                    if operation == "Q14":
                        return rejected_raw
                    return envelope(operation) if operation in queries.QUERIES else None

                native.execute.side_effect = execute
                real_thread_call = odbc._thread_call

                def immediate(function, *, phase=None):
                    event, cell = real_thread_call(function, phase=phase)
                    self.assertTrue(event.wait(2))
                    return event, cell

                with patch.object(odbc, "load_snapshots", return_value=snapshots), \
                     patch.object(odbc, "verify_installed_manager",
                                  return_value=("/fixed/manager", "triplet")), \
                     patch.object(odbc, "verify_driver_registration", return_value="/fixed/driver"), \
                     patch.object(odbc, "NativeODBC", return_value=native), \
                     patch.object(odbc, "validate_token", return_value=token), \
                     patch.object(oi.Runtime, "utc", return_value=NOW), \
                     patch.object(odbc, "_thread_call", side_effect=immediate), \
                     patch.object(odbc.select, "select", return_value=([1], [], [])):
                    if next_execute:
                        self.rejects(odbc.worker_role, channel, code="ipc-invalid")
                    else:
                        odbc.worker_role(channel)
                self.assertEqual(
                    [call.args[0] for call in native.execute.call_args_list], list(sequence))
                sent = [call.args[0] for call in channel.send_control.call_args_list]
                captures = [call.args[0] for call in channel.send.call_args_list]
                if malformed:
                    self.assertIn({"error": "result-invalid"}, sent)
                    self.assertNotIn(rejected_raw, captures)
                    self.assertFalse(any("admission_error" in frame for frame in sent))
                else:
                    self.assertIn({
                        "type": "completed", "index": 15, "operation": "Q14",
                        "capture": True, "admission_error": "eligibility-denied",
                    }, sent)
                    self.assertIn(rejected_raw, captures)
                    self.assertFalse(any("error" in frame for frame in sent))
                if not next_execute:
                    native.close.assert_called_once()

    def test_real_worker_resolves_fixed_queries_controls_and_retained_slices(self):
        # All files here are public pinned artifacts, never .local operator files.
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "migrations/i2_schema_initialization.manifest.json").read_bytes())
        raw = (root / "migrations/i2_schema_initialization.sql").read_bytes()
        slices = tuple(raw[s["byte_offset"]:s["byte_offset"] + s["byte_length"]]
                       for s in manifest["statements"])
        config = oi.ConfigSnapshot("0" * 64, oi.parse_config(CONFIG), CONFIG)
        snapshots = oi.Snapshots(config, permit(), permit("initialize"), {}, slices)
        channel = Mock()
        token = "offline-only"
        sequence = queries.SEQUENCES["initialize"]
        channel.control.side_effect = [
            {"type": "snapshot", "mode": "initialize", "config": "/synthetic/config",
             "read_permit": "/synthetic/read", "ddl_permit": "/synthetic/ddl"},
            {"type": "abi"}, {"type": "token", "length": len(token),
                              "sha256": oi.sha256(token.encode())},
            {"type": "token-part", "offset": 0, "value": token}, {"type": "connect"},
        ] + [{"type": "execute", "index": i, "operation": op}
             for i, op in enumerate(sequence)] + [{"type": "close"}]
        native = Mock()
        created = [False]

        def execute(operation, sql, database):
            if operation == "D38":
                created[0] = True
            return envelope(operation, created=created[0]) if operation in queries.QUERIES else None

        native.execute.side_effect = execute

        real_thread_call = odbc._thread_call
        phases = []

        def immediate(function, *, phase=None):
            phases.append(phase)
            event, cell = real_thread_call(function, phase=phase)
            self.assertTrue(event.wait(2), "mock-native task did not finish")
            return event, cell

        with patch.object(odbc, "load_snapshots", return_value=snapshots), \
             patch.object(odbc, "verify_installed_manager", return_value=("/fixed/manager", "triplet")), \
             patch.object(odbc, "verify_driver_registration", return_value="/fixed/driver"), \
             patch.object(odbc, "NativeODBC", return_value=native) as constructor, \
             patch.object(odbc, "validate_token", return_value=token), \
             patch.object(oi.Runtime, "utc", return_value=NOW), \
             patch.object(odbc, "_thread_call", side_effect=immediate), \
             patch.object(odbc.select, "select", return_value=([1], [], [])):
            odbc.worker_role(channel)
        constructor.assert_called_once_with("/fixed/manager", driver_path="/fixed/driver")
        self.assertEqual(native.execute.call_count, len(sequence))
        for invocation, operation in zip(native.execute.call_args_list, sequence, strict=True):
            expected_sql = (queries.QUERIES[operation].sql if operation in queries.QUERIES
                            else queries.CONTROLS[operation] if operation in queries.CONTROLS
                            else slices[int(operation[1:]) - 1].decode())
            self.assertEqual(invocation.args, (operation, expected_sql, "SyntheticDatabase"))
        native.connect.assert_called_once_with(config.config.profile, token)
        native.close.assert_called_once()
        self.assertEqual(phases, ["connect"] + ["execute"] * len(sequence) + ["close"])
        self.assertEqual(channel.send_control.call_args.args[0], {"type": "closed"})


class ManagerProvenanceTests(OfflineCase):
    def verify_manager(self, *, size=8, version="2.3.12-1", mismatch=False, machine=62):
        library = "/usr/lib/x86_64-linux-gnu/libodbc.so.2.0.0"
        executable = "/usr/bin/odbcinst"
        elf = bytearray(64)
        elf[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", elf, 18, machine)
        data = bytes(elf)
        md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
        status = "\n\n".join(
            f"Package: {package}\nStatus: install ok installed\nArchitecture: amd64\n"
            f"Source: unixodbc\nVersion: {version if package == 'libodbc2' else '2.3.12-1'}"
            for package in ("libodbc2", "odbcinst")).encode()
        files = {
            "/var/lib/dpkg/status": status, library: data, executable: data,
            "/var/lib/dpkg/info/libodbc2:amd64.md5sums":
                f'{"0" * 32 if mismatch else md5}  {library.lstrip("/")}\n'.encode(),
            "/var/lib/dpkg/info/odbcinst:amd64.md5sums":
                f'{md5}  {executable.lstrip("/")}\n'.encode(),
        }
        output = ("unixODBC 2.3.12\n" + "".join(
            f"{name} Size.......: {size}\n" for name in ("SQLLEN", "SQLULEN", "SQLSETPOSIROW"))
        ).encode()
        with patch.object(odbc.sys, "platform", "linux"), \
             patch.object(odbc.sys, "byteorder", "little"), \
             patch.object(odbc.sys, "version_info", (3, 13)), \
             patch.object(odbc.platform, "machine", return_value="x86_64"), \
             patch.object(odbc.platform, "python_implementation", return_value="CPython"), \
             patch.object(odbc.platform, "libc_ver", return_value=("glibc", "2.39")), \
             patch.object(odbc.os.path, "realpath", side_effect=lambda path:
                          library if path.endswith("libodbc.so.2") else path), \
             patch.object(odbc, "_root_snapshot", side_effect=lambda path, limit: files[path]), \
             patch.object(odbc, "_bounded_command", return_value=output):
            return odbc.verify_installed_manager()

    def test_manager_requires_exact_same_build_checksums_elf_and_nonlegacy_sizes(self):
        self.assertEqual(self.verify_manager(),
                         ("/usr/lib/x86_64-linux-gnu/libodbc.so.2.0.0", "x86_64-linux-gnu"))
        for changes in ({"size": 4}, {"version": "2.3.11-1"}, {"version": "2.3.12-2"},
                        {"mismatch": True}, {"machine": 183}):
            with self.subTest(changes=changes):
                self.rejects(self.verify_manager, **changes, code="abi-unverified")

    def test_unqualified_platform_fails_before_library_or_provenance_reads(self):
        with patch.object(odbc.platform, "machine", return_value="riscv64"), \
             patch.object(odbc, "_root_snapshot") as read:
            self.rejects(odbc.verify_installed_manager, code="platform-denied")
        read.assert_not_called()


class IdentityAndLimitsTests(OfflineCase):
    def token(self, changes=None):
        claims = {
            "tid": CONFIG["expected_tenant_id"], "oid": USER,
            "aud": "https://database.usgovcloudapi.net/",
            "iss": f'https://sts.windows.net/{CONFIG["expected_tenant_id"]}/',
            "exp": int(NOW.timestamp()) + 3600, "nbf": int(NOW.timestamp()) - 1,
        }
        claims.update(changes or {})
        return "a." + base64.urlsafe_b64encode(encode(claims)).decode().rstrip("=") + ".b"

    def test_token_claim_identity_audience_shape_expiry_and_user_only(self):
        config = oi.parse_config(CONFIG)
        self.assertEqual(oi.validate_token(self.token(), config, permit(), NOW, 100), self.token())
        for changes in ({"oid": CONFIG["expected_tenant_id"]}, {"idtyp": "app"},
                        {"aud": "https://database.windows.net/"},
                        {"exp": True}, {"nbf": False},
                        {"exp": int(NOW.timestamp()) + 100},
                        {"nbf": int(NOW.timestamp()) + 1}, {"iss": "https://example.invalid"}):
            with self.subTest(changes=changes):
                self.rejects(oi.validate_token, self.token(changes), config, permit(), NOW, 100,
                             code="token-unavailable")

    def test_role_limits_preexec_cli_has_no_worker_zero_file_size(self):
        import resource
        for role, memory, cpu in (("worker", 1024, (120, 125)), ("custody", 256, (120, 125)),
                                  ("cli", 1024, (8, 9))):
            with self.subTest(role=role), \
                 patch.object(oi, "protect_process") as protect, \
                 patch.object(resource, "setrlimit") as limits:
                oi.set_role_limits(role)
                protect.assert_called_once_with(parent_death=True)
                values = dict(call.args for call in limits.call_args_list)
                self.assertEqual(values[resource.RLIMIT_AS], (memory * 1024**2,) * 2)
                self.assertEqual(values[resource.RLIMIT_CPU], cpu)
                self.assertEqual(values[resource.RLIMIT_NOFILE], (64, 64))
                if role == "cli":
                    self.assertNotIn(resource.RLIMIT_FSIZE, values)
                else:
                    self.assertEqual(values[resource.RLIMIT_FSIZE],
                                     (0, 0) if role == "worker" else (8 * 1024**2,) * 2)
        with patch.object(oi, "protect_process"), \
             patch.object(resource, "setrlimit", side_effect=OSError(SECRET)):
            error = self.rejects(oi.set_role_limits, "worker", code="protection-failed")
        self.assertNotIn(SECRET, str(error))


if __name__ == "__main__":
    unittest.main()
