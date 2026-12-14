"""Private diagnostic regressions: fake ctypes, IPC and owned temporary custody."""

import ctypes as c
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from test_operator_initialization import CONFIG, NOW, SECRET, OfflineCase, encode, oi, permit
import test_operator_initialization_native as nt
import test_operator_initialization_lifecycle as lt

odbc = nt.odbc

# Independent transcription of the approved closed provenance matrix.
ATTRIBUTES = {
    "SQLSetEnvAttr": (200,),
    "SQLSetConnectAttrW": (102, 103, 1256),
    "SQLGetConnectAttrW": (102,),
    "SQLSetStmtAttr": (0, 27),
    "SQLGetStmtAttr": (0, 27),
    **{name: (None,) for name in (
        "SQLAllocHandle", "SQLFreeHandle", "SQLDriverConnectW", "SQLDisconnect",
        "SQLExecDirectW", "SQLBindParameter", "SQLNumResultCols", "SQLDescribeColW",
        "SQLFetch", "SQLGetData", "SQLMoreResults", "SQLGetInfoW",
    )},
}


def record(**changes):
    value = {"call": "SQLExecDirectW", "attribute": None, "sqlstate": "HY000",
             "native_code": -2147483648, "return_code": -1}
    value.update(changes)
    return value


def context(phase="execute", **changes):
    return {"phase": phase, **record(**changes)}


def malformed_contexts():
    good = context()
    return [
        None, [], {}, record(), {**good, "extra": 1},
        {key: value for key, value in good.items() if key != "attribute"},
        *({**good, "phase": value} for value in (None, True, "cancel", "Execute")),
        *({**good, "call": value} for value in (
            "SQLCancelHandle", "SQLGetDiagRecW", "SQLExecDirect", SECRET, None)),
        *({**good, "attribute": value} for value in (0, 7, True)),
        *({**good, "sqlstate": value} for value in (
            "hy000", "HY00", "HY0000", "HY00\n", "ＨY000", "HY00\0", None)),
        *({**good, key: value} for key, values in (
            ("native_code", (True, False, -2147483649, 2147483648, 1.0, "1")),
            ("return_code", (True, False, -32769, 32768, 0.0, None)),
        ) for value in values),
    ]


class ContextContractTests(OfflineCase):
    def test_exact_matrix_signed_bounds_and_copying(self):
        for call, attributes in ATTRIBUTES.items():
            for attribute in attributes:
                for native_code, return_code in ((-2147483648, -32768),
                                                 (2147483647, 32767), (0, 0)):
                    with self.subTest(call=call, attribute=attribute,
                                      native=native_code, result=return_code):
                        source = record(call=call, attribute=attribute,
                                        native_code=native_code, return_code=return_code)
                        validated = oi.validate_native_diagnostic(source)
                        self.assertEqual(validated, source)
                        self.assertIsNot(validated, source)
                        for phase in ("connect", "execute", "close"):
                            full = {"phase": phase, **source}
                            validated_full = oi.validate_diagnostic_context(full)
                            self.assertEqual(validated_full, full)
                            self.assertIsNot(validated_full, full)
                for invalid in (True, False, -1, 7, "102", 102.0, None, 200, 1256):
                    if type(invalid) is int and invalid in attributes or (
                            invalid is None and attributes == (None,)):
                        continue
                    with self.subTest(call=call, invalid_attribute=invalid):
                        self.rejects(oi.validate_native_diagnostic,
                                     record(call=call, attribute=invalid), code="ipc-invalid")

    def test_malformed_contexts_and_native_records_fail_closed(self):
        for bad in malformed_contexts():
            with self.subTest(value=bad):
                self.rejects(oi.validate_diagnostic_context, bad, code="ipc-invalid")
                if isinstance(bad, dict) and bad.get("phase") == "execute":
                    self.rejects(oi.validate_native_diagnostic,
                                 {k: v for k, v in bad.items() if k != "phase"},
                                 code="ipc-invalid")
        self.rejects(oi.validate_native_diagnostic, context(), code="ipc-invalid")

    def test_error_metadata_is_copy_returning_private_and_code_gated(self):
        full = context()
        original = deepcopy(full)
        error = oi.InitializationError("diagnostic", diagnostic_context=full)
        full["sqlstate"] = "ZZ999"
        self.assertEqual(error.diagnostic_context, original)
        error.diagnostic_context["phase"] = "close"
        error.native_diagnostic["native_code"] = 42
        self.assertEqual(error.diagnostic_context, original)
        self.assertEqual(str(error), "diagnostic")
        self.assertEqual(repr(error), "InitializationError('diagnostic')")
        self.assertEqual(oi.error_control(error),
                         {"error": "diagnostic", "diagnostic_context": original})
        native = record()
        unbound = oi.InitializationError("diagnostic", native_diagnostic=native)
        native["call"] = "SQLCancelHandle"
        self.assertEqual(unbound.native_diagnostic, record())
        self.assertIsNone(unbound.diagnostic_context)
        self.assertEqual(oi.error_control(unbound), {"error": "diagnostic"})
        self.assertEqual(oi.error_control(ValueError(SECRET)), {"error": "internal-failed"})
        for code in ("native-failed", "timeout"):
            self.rejects(oi.InitializationError, code, diagnostic_context=original,
                         code="ipc-invalid")
        self.rejects(oi.InitializationError, "diagnostic",
                     diagnostic_context=original, native_diagnostic=record(), code="ipc-invalid")

    def read_frame(self, frame):
        channel = object.__new__(oi.Channel)
        channel.receive = Mock(return_value=encode(frame))
        return channel.control(10)

    def test_error_wire_roundtrip_and_legacy_frames(self):
        for code in sorted(oi.CODES):
            with self.subTest(code=code):
                exc = self.rejects(self.read_frame, {"error": code}, code=code)
                self.assertIsNone(exc.diagnostic_context)
        frame = oi.error_control(oi.InitializationError(
            "diagnostic", diagnostic_context=context("close")))
        error = self.rejects(self.read_frame, frame, code="diagnostic")
        self.assertEqual(error.diagnostic_context, context("close"))
        self.assertEqual(self.read_frame({"ack": "final"}), {"ack": "final"})

    def test_error_wire_rejects_null_partial_extra_and_wrong_code(self):
        frames = [{"error": "diagnostic", "diagnostic_context": bad}
                  for bad in malformed_contexts()]
        frames += [
            {"error": "timeout", "diagnostic_context": context()},
            {"error": "diagnostic", "diagnostic_context": context(), "extra": 1},
            {"error": "diagnostic", "native_diagnostic": record()},
            {"error": True}, {"error": "unregistered"},
        ]
        for frame in frames:
            with self.subTest(frame=frame):
                self.rejects(self.read_frame, frame, code="ipc-invalid")


class NativeContextTests(OfflineCase):
    native = nt.NativeTests.native

    def install_record(self, library, *, state="HY000", message=SECRET, result=0,
                       length=None, state_nul=True, text_nul=True, native_code=-123):
        def diagnostic(kind, handle, number, state_out, code, text, capacity, out):
            self.assertEqual(number, 1)
            self.assertEqual(capacity, 1025)
            self.assertEqual(bytes(state_out), b"\xa5" * 12)
            nt.write_wide(state_out, state) if state_nul else c.memmove(
                state_out, state.encode("utf-16-le"), 10)
            raw = message.encode("utf-16-le", errors="surrogatepass")
            c.memmove(text, raw + (b"\0\0" if text_nul else b""), len(raw) +
                      (2 if text_nul else 0))
            nt.store(code, c.c_int, native_code)
            nt.store(out, c.c_short, len(raw) // 2 if length is None else length)
            return result
        library.SQLGetDiagRecW.side_effect = diagnostic

    def test_checked_captures_triggering_call_actual_return_and_exact_attribute(self):
        for call, attributes in ATTRIBUTES.items():
            if call in ("SQLAllocHandle", "SQLFreeHandle"):
                continue
            for attribute in attributes:
                for return_code in (0, 1, -1, 100):
                    with self.subTest(call=call, attribute=attribute, result=return_code):
                        native, library = self.native()
                        self.install_record(library)
                        getattr(library, call).return_value = return_code
                        error = self.rejects(
                            native.checked, call, 3, native.handle(42),
                            native.handle(42), 7 if call == "SQLGetInfoW" else attribute,
                            no_data=return_code == 100, code="diagnostic")
                        self.assertEqual(error.native_diagnostic, record(
                            call=call, attribute=attribute, native_code=-123,
                            return_code=return_code))
                        self.assertIsNone(error.diagnostic_context)
                        self.assertEqual(library.SQLGetDiagRecW.call_count, 1)
                        self.assertNotIn(SECRET, repr(error))

    def test_complete_record_at_text_caps_retains_codes_but_is_always_fatal(self):
        for text in ("", "x" * 1024, "\u00e9" * 512, "\U0001f600" * 256):
            with self.subTest(length=len(text)):
                native, library = self.native()
                self.install_record(library, message=text)
                native.capture_bytes = oi.ENVELOPE_LIMIT - len(text.encode("utf-8"))
                error = self.rejects(native.diagnostic, 3, native.handle(42),
                                     call="SQLFetch", return_code=100, code="diagnostic")
                self.assertEqual(error.native_diagnostic,
                                 record(call="SQLFetch", return_code=100, native_code=-123))
                self.assertEqual(library.SQLGetDiagRecW.call_count, 1)

    def test_truncated_malformed_or_unterminated_record_has_no_partial_context_no_drain(self):
        cases = [
            {"result": 1}, {"result": -1}, {"result": -2},
            {"length": -1}, {"length": 1025},
            {"state": "hy000"}, {"state": "HY0é0"}, {"state": "HY00"},
            {"state": "HY0\0A"}, {"state_nul": False},
            {"text_nul": False}, {"message": "\ud800"},
            {"message": "\u00e9" * 513}, {"message": "x", "length": 2},
            {"aggregate": True},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                native, library = self.native()
                options = dict(changes)
                if options.pop("aggregate", False):
                    native.capture_bytes = oi.ENVELOPE_LIMIT
                self.install_record(library, **options)
                error = self.rejects(native.diagnostic, 3, native.handle(42),
                                     call="SQLFetch", return_code=1, code="diagnostic")
                self.assertIsNone(error.native_diagnostic)
                self.assertIsNone(error.diagnostic_context)
                self.assertEqual(library.SQLGetDiagRecW.call_count, 1)
        native, library = self.native()
        self.assertIsNone(native.diagnostic(3, native.handle(42),
                                           call="SQLFetch", return_code=0))
        self.assertEqual(library.SQLGetDiagRecW.call_count, 1)  # SQL_NO_DATA only

    def test_statement_free_failure_inside_execute_is_execute_not_close(self):
        native, library = self.native()
        nt.NativeTests.setup_rows(self, native, library, "Q12a", [[0]])
        def free(kind, handle):
            self.install_record(library)
            return -1
        library.SQLFreeHandle.side_effect = free
        ready, cell = odbc._thread_call(
            lambda: native.execute("Q12a", nt.queries.QUERIES["Q12a"].sql, "Synthetic"),
            phase="execute")
        self.assertTrue(ready.wait(2))
        self.assertEqual(cell, {
            "error": "diagnostic",
            "diagnostic_context": context(call="SQLFreeHandle", native_code=-123),
        })
        library.SQLExecDirectW.assert_called_once()
        library.SQLFreeHandle.assert_called_once()

    def test_allocate_parent_failure_and_free_provenance_never_inspect_freed_handle(self):
        for result in (0, -1, 1):
            with self.subTest(result=result):
                native, library = self.native()
                self.install_record(library)
                library.SQLAllocHandle.side_effect = lambda kind, parent, out: (
                    nt.store(out, c.c_void_p, 84) or result)
                error = self.rejects(native.allocate, 3, native.handle(42), code="diagnostic")
                self.assertEqual(error.native_diagnostic,
                                 record(call="SQLAllocHandle", return_code=result, native_code=-123))
                args = library.SQLGetDiagRecW.call_args.args
                self.assertEqual(args[0], 3 if result == 0 else 2)
                self.assertEqual(args[1].value, 84 if result == 0 else 42)
        for kind in (1, 2, 3):
            for result in (0, -1, 1):
                with self.subTest(kind=kind, free_result=result):
                    native, library = self.native()
                    handle = native.handle(42)
                    setattr(native, {1: "env", 2: "dbc", 3: "stmt"}[kind], handle)
                    library.SQLFreeHandle.return_value = result
                    self.install_record(library)
                    if result:
                        error = self.rejects(native.free, kind, handle, code="diagnostic")
                        self.assertEqual(error.native_diagnostic, record(
                            call="SQLFreeHandle", return_code=result, native_code=-123))
                        self.assertEqual(library.SQLGetDiagRecW.call_args.args[:2], (kind, handle))
                    else:
                        native.free(kind, handle)
                        library.SQLGetDiagRecW.assert_not_called()
                        self.assertFalse(getattr(native, {1: "env", 2: "dbc", 3: "stmt"}[kind]))

    def test_abi_probe_and_raw_cancellation_never_acquire_unexpected_context(self):
        native, library = self.native()
        library.SQLSetEnvAttr.side_effect = lambda handle, attr, value, size: (
            -1 if attr == -2147483647 else 0)
        self.install_record(library, state="HY092", message="probe")
        # Probe uses deliberately larger guarded storage, not diagnostic().
        def probe(kind, handle, number, state, code, text, capacity, out):
            nt.write_wide(state, "HY092")
            nt.write_wide(text, "probe")
            nt.store(out, c.c_short, 5)
            return 0
        library.SQLGetDiagRecW.side_effect = probe
        with patch.object(native, "diagnostic", side_effect=AssertionError("unexpected path")):
            native.verify_width()
        library.SQLGetDiagRecW.reset_mock()
        native.stmt = native.handle(42)
        library.SQLCancelHandle.return_value = -1
        native.cancel()
        library.SQLCancelHandle.assert_called_once()
        library.SQLGetDiagRecW.assert_not_called()
        library.SQLSetEnvAttr.side_effect = None
        library.SQLSetEnvAttr.return_value = 1
        error = self.rejects(native.verify_width, code="abi-unverified")
        self.assertIsNone(error.native_diagnostic)


class ConnectionNoticeTests(OfflineCase):
    native = nt.NativeTests.native

    def install_chain(self, library, records):
        def diagnostic(kind, handle, number, state, code, text, capacity, out):
            self.assertEqual(kind, 2)
            self.assertEqual(capacity, 1025)
            self.assertEqual(bytes(state), b"\xa5" * 12)
            if number > len(records):
                return 100
            item = records[number - 1]
            state_text = item.get("state", "01000")
            raw_state = state_text.encode("utf-16-le")
            c.memmove(state, raw_state, len(raw_state))
            if item.get("state_nul", True):
                state[5] = 0
            message = item.get("message", "synthetic connection notice")
            raw = message.encode("utf-16-le", errors="surrogatepass")
            c.memmove(text, raw, len(raw))
            if item.get("text_nul", True):
                text[len(raw) // 2] = 0
            nt.store(code, c.c_int, item.get("native", 5701))
            nt.store(out, c.c_short, item.get("length", len(raw) // 2))
            return item.get("result", 0)
        library.SQLGetDiagRecW.side_effect = diagnostic

    def connect_call(self, native):
        return native.checked("SQLDriverConnectW", 2, native.handle(42),
                              native.handle(42))

    def test_only_complete_known_connection_notice_chains_pass(self):
        for records in (
            [{"native": 5701}], [{"native": 5703}],
            [{"native": 5701}, {"native": 5703}, {"native": 5701}],
            [{"native": 5701}] * 8,
        ):
            with self.subTest(records=len(records)):
                native, library = self.native()
                library.SQLDriverConnectW.return_value = 1
                self.install_chain(library, records)
                self.assertEqual(self.connect_call(native), 1)
                self.assertTrue(native.connected)
                self.assertEqual(
                    [call.args[2] for call in library.SQLGetDiagRecW.call_args_list],
                    list(range(1, len(records) + 2)))
                library.SQLDriverConnectW.assert_called_once()

    def test_unexpected_record_after_notices_is_retained_and_never_skipped(self):
        for bad in (
            {"native": 9999}, {"state": "01S02", "native": 5701},
            {"state": "28000", "native": 18456},
        ):
            with self.subTest(bad=bad):
                native, library = self.native()
                library.SQLDriverConnectW.return_value = 1
                self.install_chain(library, [{"native": 5701}, bad, {"native": 5703}])
                error = self.rejects(self.connect_call, native, code="diagnostic")
                self.assertEqual(error.native_diagnostic, record(
                    call="SQLDriverConnectW", sqlstate=bad.get("state", "01000"),
                    native_code=bad["native"], return_code=1))
                self.assertEqual(library.SQLGetDiagRecW.call_count, 2)
                self.assertNotIn("synthetic connection notice", repr(error))
                self.assertTrue(native.connected)

    def test_malformed_later_record_fails_without_partial_context(self):
        for bad in (
            {"result": 1}, {"result": -1}, {"length": -1}, {"length": 1025},
            {"state_nul": False}, {"text_nul": False},
            {"state": "0100a"}, {"message": "\ud800"},
        ):
            with self.subTest(bad=bad):
                native, library = self.native()
                library.SQLDriverConnectW.return_value = 1
                self.install_chain(library, [{"native": 5703}, bad, {"native": 5701}])
                error = self.rejects(self.connect_call, native, code="diagnostic")
                self.assertIsNone(error.native_diagnostic)
                self.assertEqual(library.SQLGetDiagRecW.call_count, 2)

    def test_ninth_record_or_failed_terminal_probe_never_passes(self):
        for ninth in ({"native": 5701}, {"result": 1}, {"result": -1}):
            with self.subTest(ninth=ninth):
                native, library = self.native()
                library.SQLDriverConnectW.return_value = 1
                self.install_chain(library, [{"native": 5701}] * 8 + [ninth])
                error = self.rejects(self.connect_call, native, code="diagnostic")
                self.assertIsNone(error.native_diagnostic)
                self.assertEqual(library.SQLGetDiagRecW.call_count, 9)

    def test_entire_chain_shares_existing_text_and_aggregate_caps(self):
        for second, capture, passes in (
            ("x" * 512, 0, True), ("x" * 513, 0, False),
            ("\u00e9" * 256, oi.ENVELOPE_LIMIT - 1024, True),
            ("\u00e9" * 256, oi.ENVELOPE_LIMIT - 1023, False),
        ):
            with self.subTest(second_bytes=len(second.encode("utf-8")),
                              capture=capture):
                native, library = self.native()
                library.SQLDriverConnectW.return_value = 1
                native.capture_bytes = capture
                self.install_chain(library, [{"message": "x" * 512}, {"message": second}])
                if passes:
                    self.assertEqual(self.connect_call(native), 1)
                    self.assertEqual(library.SQLGetDiagRecW.call_count, 3)
                else:
                    error = self.rejects(self.connect_call, native, code="diagnostic")
                    self.assertIsNone(error.native_diagnostic)
                    self.assertEqual(library.SQLGetDiagRecW.call_count, 2)

    def test_notice_exception_never_applies_to_other_calls_handles_or_returns(self):
        for function, kind, result, attribute in (
            ("SQLDriverConnectW", 2, 0, None),
            ("SQLDriverConnectW", 2, -1, None),
            ("SQLDriverConnectW", 2, 100, None),
            ("SQLDriverConnectW", 3, 1, None),
            ("SQLExecDirectW", 2, 1, None),
            ("SQLSetConnectAttrW", 2, 1, 102),
            ("SQLGetInfoW", 2, 1, None),
        ):
            with self.subTest(function=function, kind=kind, result=result):
                native, library = self.native()
                getattr(library, function).return_value = result
                self.install_chain(library, [{"native": 5701}])
                # This test deliberately checks a non-DBC handle too.
                if kind != 2:
                    original = library.SQLGetDiagRecW.side_effect
                    library.SQLGetDiagRecW.side_effect = (
                        lambda ignored, *args: original(2, *args))
                error = self.rejects(
                    native.checked, function, kind, native.handle(42),
                    native.handle(42), attribute, no_data=result == 100,
                    code="diagnostic")
                self.assertEqual(error.native_diagnostic["return_code"], result)
                self.assertEqual(library.SQLGetDiagRecW.call_count, 1)

    def test_success_with_info_without_records_still_fails(self):
        native, library = self.native()
        library.SQLDriverConnectW.return_value = 1
        self.rejects(self.connect_call, native, code="native-failed")
        self.assertTrue(native.connected)
        self.assertEqual(library.SQLGetDiagRecW.call_count, 1)

    def test_admitted_notices_do_not_skip_postconnection_verification(self):
        for autocommit, version, passes in ((1, "18.7", True), (0, "18.7", False),
                                            (1, "17.9", False)):
            with self.subTest(autocommit=autocommit, version=version):
                native, library = self.native()
                self.install_chain(library, [{"native": 5701}, {"native": 5703}])
                diagnostic = library.SQLGetDiagRecW.side_effect
                active = [False]
                def connect(*args):
                    active[0] = True
                    return 1
                def inspect(*args):
                    if not active[0]:
                        return 100
                    result = diagnostic(*args)
                    if result == 100:
                        active[0] = False
                    return result
                def get_attribute(handle, attribute, out, capacity, length):
                    nt.store(out, c.c_uint, autocommit)
                    nt.store(length, c.c_int, 4)
                    return 0
                def get_info(handle, info, out, capacity, length):
                    nt.write_wide(out, version)
                    nt.store(length, c.c_short, len(version) * 2)
                    return 0
                library.SQLDriverConnectW.side_effect = connect
                library.SQLGetDiagRecW.side_effect = inspect
                library.SQLGetConnectAttrW.side_effect = get_attribute
                library.SQLGetInfoW.side_effect = get_info
                profile = oi.parse_config(CONFIG).profile
                if passes:
                    native.connect(profile, "synthetic-token")
                    library.SQLGetInfoW.assert_called_once()
                else:
                    self.rejects(native.connect, profile, "synthetic-token",
                                 code="connect-failed")
                library.SQLGetConnectAttrW.assert_called_once()
                library.SQLExecDirectW.assert_not_called()
                self.assertTrue(native.connected)

    def test_cancellation_between_notices_stops_before_next_diagnostic(self):
        native, library = self.native()
        library.SQLDriverConnectW.return_value = 1
        self.install_chain(library, [{"native": 5701}, {"native": 5703}])
        original = library.SQLGetDiagRecW.side_effect
        def cancel_after_record(*args):
            result = original(*args)
            native.stop.set()
            return result
        library.SQLGetDiagRecW.side_effect = cancel_after_record
        self.rejects(self.connect_call, native, code="timeout")
        self.assertEqual(library.SQLGetDiagRecW.call_count, 1)
        self.assertTrue(native.connected)


class PhaseAndCustodyTests(OfflineCase):
    def test_thread_copies_primitive_metadata_before_completion_and_binds_phase(self):
        for phase in ("connect", "execute", "close"):
            with self.subTest(phase=phase):
                source = record()
                error = oi.InitializationError("diagnostic", native_diagnostic=source)
                def fail():
                    raise error
                ready, cell = odbc._thread_call(fail, phase=phase)
                self.assertTrue(ready.wait(2))
                source["call"] = "SQLCancelHandle"
                error.native_diagnostic["sqlstate"] = "ZZ999"
                self.assertEqual(cell, {"error": "diagnostic",
                                        "diagnostic_context": context(phase)})
                cell["diagnostic_context"]["native_code"] = 12
                self.assertEqual(error.native_diagnostic, record())
        ready, cell = odbc._thread_call(lambda: 42, phase="execute")
        self.assertTrue(ready.wait(2))
        self.assertEqual(cell, {"value": 42})
        for phase in ("cancel", True, 1):
            self.rejects(odbc._thread_call, lambda: None, phase=phase, code="ipc-invalid")

    def custody(self, message):
        directory = Path(self.enterContext(TemporaryDirectory()))
        directory.chmod(0o700)
        attempt = str(uuid4())
        channel = Mock()
        channel.runtime.utc.return_value = NOW
        channel.control.side_effect = [
            {"type": "open", "directory": str(directory), "attempt": attempt,
             "pins": {"read_permit_sha256": "0" * 64}, "mode": "read",
             "started_utc": "2026-12-14T17:00:00Z"},
            {"type": "consume", "permit_id": permit()["permit_id"], "label": "read",
             "authorization": oi.authorization_record(permit(), "0" * 64)},
            message,
        ]
        def fstatfs(fd, buffer):
            buffer[0] = 0xEF53
            return 0
        self.enterContext(patch("ctypes.CDLL", return_value=SimpleNamespace(
            fstatfs=Mock(side_effect=fstatfs))))
        return channel, directory / attempt / "final.json"

    def test_private_final_roundtrip_and_legacy_receipt_shape(self):
        for full in (None, context("close")):
            with self.subTest(context=full):
                message = {"type": "final", "result": {"disposition": "UNKNOWN"}}
                if full is not None:
                    message["diagnostic_context"] = full
                channel, path = self.custody(message)
                oi.custody_role(channel)
                receipt = json.loads(path.read_bytes())
                expected_keys = {"disposition", "authorizations", "started_utc",
                                 "observed_startup_utc", "observed_final_utc"}
                if full is not None:
                    expected_keys.add("diagnostic_context")
                    self.assertEqual(receipt["diagnostic_context"], full)
                self.assertEqual(set(receipt), expected_keys)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(channel.send_control.call_args.args[0], {"ack": "final"})

    def test_parent_private_message_roundtrips_through_real_custody_writer(self):
        runtime = lt.FakeRuntime()
        def fault(role, kind, value):
            if (role, kind) == ("worker", "ack-execute"):
                raise oi.InitializationError("diagnostic", diagnostic_context=context())
        runtime.fault = fault
        result, _, _ = lt.SupervisorTests.run_attempt(self, runtime)
        message, = [v for r, k, v, _ in runtime.events
                    if (r, k) == ("custody", "send") and v["type"] == "final"]
        channel, path = self.custody(message)
        oi.custody_role(channel)
        receipt = json.loads(path.read_bytes())
        self.assertEqual(receipt["diagnostic_context"], context())
        self.assertEqual(receipt["code"], result.code)
        self.assertEqual(receipt["disposition"], result.disposition)
        public = json.loads(result.to_json())
        self.assertEqual({key: receipt[key] for key in public}, public)
        self.assertNotIn("diagnostic_context", public)

    def test_controller_rejects_malformed_error_frames_before_private_finalization(self):
        original = lt.ScriptChannel.control
        for bad in malformed_contexts():
            with self.subTest(context=bad):
                runtime = lt.FakeRuntime()
                def wire_control(channel, deadline):
                    if channel.role == "worker" and channel.last["type"] == "execute":
                        wire = object.__new__(oi.Channel)
                        wire.receive = Mock(return_value=encode({
                            "error": "diagnostic", "diagnostic_context": bad,
                        }))
                        return wire.control(deadline)
                    return original(channel, deadline)
                with patch.object(lt.ScriptChannel, "control", wire_control):
                    result, _, _ = lt.SupervisorTests.run_attempt(self, runtime)
                self.assertEqual(result.code, "ipc-invalid")
                final, = [v for r, k, v, _ in runtime.events
                          if (r, k) == ("custody", "send") and v["type"] == "final"]
                self.assertNotIn("diagnostic_context", final)
                self.assertNotIn("diagnostic_context", final["result"])

    def test_custody_independently_rejects_malformed_null_extra_and_result_smuggling(self):
        messages = [{"type": "final", "result": {}, "diagnostic_context": bad}
                    for bad in malformed_contexts()]
        messages += [
            {"type": "final", "result": {}, "diagnostic_context": context(), "extra": 1},
            {"type": "final", "result": {"diagnostic_context": context()}},
            {"type": "final", "result": {"diagnostic_context": None}},
            {"type": "final", "result": []},
        ]
        for message in messages:
            with self.subTest(message=message):
                channel, path = self.custody(message)
                self.rejects(oi.custody_role, channel, code="ipc-invalid")
                self.assertFalse(path.exists())
                self.assertNotIn({"ack": "final"},
                                 [call.args[0] for call in channel.send_control.call_args_list])

    def test_parent_first_context_cleanup_public_code_and_unknown_precedence(self):
        for primary, primary_context, close_context, death in (
            ("diagnostic", context(), context("close", call="SQLDisconnect"), True),
            ("timeout", None, context("close", call="SQLDisconnect"), True),
            ("diagnostic", context(), None, False),
            (None, None, context("close", call="SQLDisconnect"), True),
            ("timeout", None, None, True),
        ):
            with self.subTest(primary=primary, first=primary_context, death=death):
                runtime = lt.FakeRuntime("initialize")
                def fault(role, kind, value):
                    if role == "worker" and kind == "ack-execute" and (
                            value["operation"] == "D02") and primary:
                        raise oi.InitializationError(primary, diagnostic_context=primary_context)
                    if role == "worker" and kind == "ack-close" and close_context:
                        raise oi.InitializationError("diagnostic", diagnostic_context=close_context)
                runtime.fault = fault
                result, _, _ = lt.SupervisorTests.run_attempt(self, runtime, death=death)
                final = [v for r, k, v, _ in runtime.events
                         if (r, k) == ("custody", "send") and v["type"] == "final"]
                self.assertEqual(len(final), 1)
                first = primary_context or close_context
                if first is None:
                    self.assertNotIn("diagnostic_context", final[0])
                else:
                    self.assertEqual(final[0]["diagnostic_context"], first)
                self.assertNotIn("diagnostic_context", final[0]["result"])
                self.assertNotIn("diagnostic_context", result.to_json())
                self.assertNotIn("sqlstate", result.to_json())
                self.assertNotIn("HY000", repr(result))
                if primary:
                    self.assertEqual(result.code, primary)
                    self.assertEqual(result.confirmed_prefix, 1)
                    self.assertEqual(result.inflight_ordinal, 2)
                else:
                    self.assertEqual(result.code, "closure-unconfirmed")
                    self.assertEqual(result.confirmed_prefix, 38)
                self.assertEqual(result.disposition, "UNKNOWN")
                self.assertEqual(result.closure_confirmed,
                                 death and close_context is None)

    def test_real_worker_delayed_execute_after_close_keeps_execute_and_close_error_context(self):
        config = oi.ConfigSnapshot("0" * 64, oi.parse_config(CONFIG), CONFIG)
        snapshots = oi.Snapshots(config, permit(), None, {}, ())
        native = Mock()
        entered, release = threading.Event(), threading.Event()
        execute_done = threading.Event()
        def execute(*args):
            entered.set()
            if not release.wait(2):
                raise AssertionError("test failed to release owned native task")
            try:
                raise oi.InitializationError("diagnostic", native_diagnostic=record())
            finally:
                execute_done.set()
        native.execute.side_effect = execute
        close_record = record(call="SQLDisconnect", native_code=42)
        native.close.side_effect = oi.InitializationError(
            "diagnostic", native_diagnostic=close_record)
        token = "offline-only"
        bootstrap = iter([
            {"type": "snapshot", "mode": "read", "config": "/synthetic/config",
             "read_permit": "/synthetic/read", "ddl_permit": None},
            {"type": "abi"}, {"type": "token", "length": len(token),
                              "sha256": oi.sha256(token.encode())},
            {"type": "token-part", "offset": 0, "value": token}, {"type": "connect"},
        ])
        channel = Mock()
        stage = [0]
        stop_at = odbc.time.monotonic() + 5
        def control(deadline):
            if stage[0] == 0:
                try:
                    return next(bootstrap)
                except StopIteration:
                    stage[0] = 1
            if stage[0] == 1:
                stage[0] = 2
                return {"type": "execute", "index": 0, "operation": "Q1"}
            self.assertEqual(stage[0], 2)
            self.assertTrue(entered.wait(2))
            stage[0] = 3
            return {"type": "close"}
        channel.control.side_effect = control
        def selected(*args):
            self.assertLess(odbc.time.monotonic(), stop_at, "worker protocol did not terminate")
            if stage[0] == 0:
                connected = any(call.args[0] == {"type": "connected"}
                                for call in channel.send_control.call_args_list)
                return ([1], [], []) if connected else ([], [], [])
            if stage[0] == 2:
                return [1], [], []
            if stage[0] == 3:
                release.set()  # close command already accepted by worker
            return [], [], []
        real_thread_call = odbc._thread_call
        phases, tasks = [], []
        def launch(function, *, phase=None):
            phases.append(phase)
            task = real_thread_call(function, phase=phase)
            tasks.append(task)
            return task
        try:
            with patch.object(odbc, "load_snapshots", return_value=snapshots), \
                 patch.object(odbc, "verify_installed_manager", return_value=("/fixed", "triplet")), \
                 patch.object(odbc, "verify_driver_registration", return_value="/fixed/driver"), \
                 patch.object(odbc, "NativeODBC", return_value=native), \
                 patch.object(odbc, "validate_token", return_value=token), \
                 patch.object(oi.Runtime, "utc", return_value=NOW), \
                 patch.object(odbc, "_thread_call", side_effect=launch), \
                 patch.object(odbc.select, "select", side_effect=selected):
                error = self.rejects(odbc.worker_role, channel, code="diagnostic")
            self.assertEqual(error.diagnostic_context, {"phase": "close", **close_record})
            frames = [call.args[0] for call in channel.send_control.call_args_list]
            self.assertIn({"error": "diagnostic", "diagnostic_context": context()}, frames)
            self.assertNotIn({"type": "closed"}, frames)
            self.assertFalse(any(frame.get("type") == "completed" for frame in frames))
            self.assertEqual(phases, ["connect", "execute", "close"])
            native.close.assert_called_once()
            self.assertTrue(execute_done.is_set())
        finally:
            release.set()
            for ready, _ in tasks:
                self.assertTrue(ready.wait(2), "owned mock task did not terminate")


if __name__ == "__main__":
    unittest.main()
