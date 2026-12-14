"""Optional real unixODBC transport for the closed SI2 operator worker.

No native library is loaded at import. Prototypes follow unixODBC 2.3.12
sqltypes.h, sql.h, sqlucode.h and sqlext.h (ODBC 3.8, nonlegacy LP64).
ctypes output/scratch limits are NOT driver-internal allocation guarantees.
"""

import os
import platform
import re
import select
import struct
import subprocess
import sys
import threading
import time

from adapters.operator_initialization import (
    ADMISSION_CODES, AdmissionState, Channel, CONTROL_LIMIT, DIAGNOSTIC_PHASES, ENVELOPE_LIMIT,
    InitializationError, NATIVE_DIAGNOSTIC_ATTRIBUTES,
    QUERIES, Runtime, SEQUENCES, TEXT_LIMIT, canonical, child_environment, error_control, exact,
    load_snapshots, read_snapshot, require, secure_open, sha256, strict_json,
    utc_value, validate_diagnostic_context, validate_token,
)
from adapters.operator_initialization_queries import CONTROLS


def _root_snapshot(path: str, limit: int) -> bytes:
    fd = secure_open(path, private=False)
    try:
        require(os.fstat(fd).st_uid == 0, "abi-unverified")
    finally:
        os.close(fd)
    return read_snapshot(path, limit, private=False)


def _bounded_command(argv: list[str], deadline: float) -> bytes:
    """Worker-only bounded local executable, within the parent's ABI watchdog."""
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, close_fds=True,
                               env=child_environment())
    raw = bytearray()
    try:
        fd = process.stdout.fileno()
        os.set_blocking(fd, False)
        while True:
            remaining = deadline - time.monotonic()
            require(remaining > 0, "abi-unverified")
            ready, _, _ = select.select([fd], [], [], remaining)
            require(bool(ready), "abi-unverified")
            chunk = os.read(fd, min(8192, ENVELOPE_LIMIT + 1 - len(raw)))
            if not chunk:
                break
            require(len(chunk) <= ENVELOPE_LIMIT - len(raw), "abi-unverified")
            raw.extend(chunk)
        while process.poll() is None:
            require(time.monotonic() < deadline, "abi-unverified")
            time.sleep(0.005)
        require(process.returncode == 0, "abi-unverified")
        return bytes(raw)
    finally:
        if process.poll() is None:
            process.kill()  # Specific child only; parent also supervises the whole group.
        process.stdout.close()
        # No blocking wait: parent observes/kills this role's entire process group.


def verify_installed_manager() -> tuple[str, str]:
    """Conservative Debian/Ubuntu trusted-installed-build provenance.

    No headers, compiler, package installation, driver load or connection. The
    root-owned dpkg database/checksums are a local trust assumption, not a package
    signature verifier. Other packaging layouts fail closed, not by guessing.
    """
    import hashlib

    require(sys.platform == "linux" and sys.byteorder == "little" and
            platform.python_implementation() == "CPython" and
            sys.version_info[:2] == (3, 13) and
            platform.machine() in {"aarch64", "x86_64"} and
            platform.libc_ver()[0] == "glibc", "platform-denied")
    machine = platform.machine()
    triplet, arch, elf_machine = (
        ("aarch64-linux-gnu", "arm64", 183) if machine == "aarch64" else
        ("x86_64-linux-gnu", "amd64", 62)
    )
    manager = os.path.realpath(f"/usr/lib/{triplet}/libodbc.so.2")
    executable = os.path.realpath("/usr/bin/odbcinst")
    require(manager.startswith(f"/usr/lib/{triplet}/libodbc.so.") and
            executable == "/usr/bin/odbcinst", "abi-unverified")
    database = _root_snapshot("/var/lib/dpkg/status", 32 * 1024**2).decode("utf-8")
    packages = {}
    for stanza in database.split("\n\n"):
        fields = {}
        for line in stanza.splitlines():
            if line and not line.startswith((" ", "\t")) and ": " in line:
                key, value = line.split(": ", 1)
                fields[key] = value
        if fields.get("Package") in {"libodbc2", "odbcinst"}:
            require(fields.get("Status") == "install ok installed" and
                    fields.get("Architecture") == arch and
                    fields.get("Source", "").split(" ")[0] == "unixodbc" and
                    re.fullmatch(r"2\.3\.12-[A-Za-z0-9.+~:-]+",
                                 fields.get("Version", "")) is not None, "abi-unverified")
            require(fields["Package"] not in packages, "abi-unverified")
            packages[fields["Package"]] = fields
    require(set(packages) == {"libodbc2", "odbcinst"} and
            packages["libodbc2"]["Version"] == packages["odbcinst"]["Version"],
            "abi-unverified")
    for package, target in (("libodbc2", manager), ("odbcinst", executable)):
        sums = None
        for suffix in (f":{arch}", ""):
            try:
                sums = _root_snapshot(
                    f"/var/lib/dpkg/info/{package}{suffix}.md5sums", 1024**2)
                break
            except FileNotFoundError:
                continue
        require(sums is not None, "abi-unverified")
        entries = [line.split() for line in sums.decode("ascii").splitlines()]
        matches = [line[0] for line in entries if len(line) == 2 and
                   line[1] == target.lstrip("/")]
        require(len(matches) == 1, "abi-unverified")
        data = _root_snapshot(target, 16 * 1024**2)
        require(hashlib.md5(data, usedforsecurity=False).hexdigest() == matches[0],
                "abi-unverified")
        require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01" and
                struct.unpack_from("<H", data, 18)[0] == elf_machine, "abi-unverified")
    output = _bounded_command([executable, "-j"], time.monotonic() + 3).decode("ascii")
    require(re.search(r"^unixODBC 2\.3\.12\s*$", output, re.MULTILINE) is not None,
            "abi-unverified")
    for name in ("SQLLEN", "SQLULEN", "SQLSETPOSIROW"):
        require(re.search(rf"^{name} Size\.*:\s*8\s*$", output, re.MULTILINE) is not None,
                "abi-unverified")
    return manager, triplet


def verify_driver_registration() -> str:
    """Inspect only trusted registration/ELF metadata; do NOT load the driver."""
    import configparser

    registry = _root_snapshot("/etc/odbcinst.ini", ENVELOPE_LIMIT).decode("utf-8")
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.read_string(registry)
    for section in parser.sections():
        if section.casefold() == "odbc" and parser.has_option(section, "Trace"):
            require(parser.get(section, "Trace").lower() in {"no", "off", "0", "false"},
                    "abi-unverified")
    name = "ODBC Driver 18 for SQL Server"
    require(parser.has_section(name) and parser.has_option(name, "Driver"),
            "dependency-unavailable")
    registered = parser.get(name, "Driver", raw=True)
    require(registered.startswith("/") and len(registered) <= 1024,
            "dependency-unavailable")
    path = os.path.realpath(registered)
    require(path.startswith("/opt/microsoft/msodbcsql18/") and
            re.fullmatch(r"[A-Za-z0-9._/-]+", path, re.ASCII) is not None and
            re.fullmatch(r"libmsodbcsql-18[.A-Za-z0-9_-]*\.so[.0-9]*",
                         os.path.basename(path)) is not None, "dependency-unavailable")
    fd = secure_open(path, private=False)
    try:
        require(os.fstat(fd).st_uid == 0, "abi-unverified")
        header = os.read(fd, 64)
        require(len(header) == 64 and header[:6] == b"\x7fELF\x02\x01" and
                struct.unpack_from("<H", header, 18)[0] ==
                (183 if platform.machine() == "aarch64" else 62), "abi-unverified")
    finally:
        os.close(fd)
    return path


class NativeODBC:
    """Native boundary test seam; construct only in an admitted isolated worker."""

    def __init__(self, library: str, *, driver_path: str):
        import ctypes as c

        self.c = c
        require(type(driver_path) is str and
                driver_path.startswith("/opt/microsoft/msodbcsql18/") and
                re.fullmatch(r"[A-Za-z0-9._/-]+", driver_path, re.ASCII) is not None,
                "abi-unverified")
        self.driver_path = driver_path
        self.small, self.usmall = c.c_short, c.c_ushort
        self.integer, self.uinteger = c.c_int, c.c_uint
        self.length, self.ulength = c.c_long, c.c_ulong
        self.handle = c.c_void_p
        self.wide = c.c_ushort
        for kind, size in ((c.c_short, 2), (c.c_ushort, 2), (c.c_int, 4),
                           (c.c_uint, 4), (c.c_long, 8), (c.c_ulong, 8),
                           (c.c_void_p, 8)):
            require(c.sizeof(kind) == size and c.alignment(kind) == size,
                    "abi-unverified")
        self.lib = c.CDLL(library, mode=os.RTLD_LOCAL | os.RTLD_NOW)
        H, I, S, U, L, UL, P, W = (
            self.handle, self.integer, self.small, self.usmall,
            self.length, self.ulength, c.c_void_p, c.POINTER(self.wide),
        )
        signatures = {
            "SQLAllocHandle": [S, H, c.POINTER(H)],
            "SQLFreeHandle": [S, H],
            "SQLSetEnvAttr": [H, I, P, I],
            "SQLSetConnectAttrW": [H, I, P, I],
            "SQLGetConnectAttrW": [H, I, P, I, c.POINTER(I)],
            "SQLDriverConnectW": [H, H, W, S, W, S, c.POINTER(S), U],
            "SQLDisconnect": [H],
            "SQLSetStmtAttr": [H, I, P, I],
            "SQLGetStmtAttr": [H, I, P, I, c.POINTER(I)],
            "SQLExecDirectW": [H, W, I],
            "SQLBindParameter": [H, U, S, S, S, UL, S, P, L, c.POINTER(L)],
            "SQLNumResultCols": [H, c.POINTER(S)],
            "SQLDescribeColW": [H, U, W, S, c.POINTER(S), c.POINTER(S),
                                c.POINTER(UL), c.POINTER(S), c.POINTER(S)],
            "SQLFetch": [H],
            "SQLGetData": [H, U, S, P, L, c.POINTER(L)],
            "SQLGetDiagRecW": [S, H, S, W, c.POINTER(I), W, S, c.POINTER(S)],
            "SQLMoreResults": [H],
            "SQLCancelHandle": [S, H],
            "SQLGetInfoW": [H, U, P, S, c.POINTER(S)],
        }
        for name, arguments in signatures.items():
            function = getattr(self.lib, name)
            function.argtypes, function.restype = arguments, S
        self.env, self.dbc, self.stmt = H(), H(), H()
        self.token_buffer = None
        self.connected = False
        # A concurrent cancellation call may never race handle destruction.
        # Acquiring this lock can block ONLY worker daemon/native threads.
        self._handle_lock = threading.Lock()
        self.stop = threading.Event()
        self.dispatch_deadline = float("inf")
        self.permit_windows = ()
        self.capture_bytes = 0

    def guard(self) -> None:
        require(not self.stop.is_set() and time.monotonic() < self.dispatch_deadline,
                "timeout")
        now = Runtime().utc()
        require(all(start <= now < end for start, end in self.permit_windows),
                "permit-expired")

    def wide_input(self, value: str):
        raw = value.encode("utf-16-le", errors="strict")
        require(len(raw) <= 65534, "result-invalid")
        return (self.wide * (len(raw) // 2 + 1)).from_buffer_copy(raw + b"\0\0")

    def diagnostic(self, kind: int, handle, *, call: str | None = None,
                   return_code: int | None = None, attribute: int | None = None) -> bool | None:
        """Only a bounded, complete chain of known connection notices may pass."""
        c = self.c
        connection_notices = (kind == 2 and call == "SQLDriverConnectW"
                              and return_code == 1 and attribute is None)
        total_bytes = 0
        for number in range(1, 10 if connection_notices else 2):
            if number > 1:
                self.guard()
            state = (self.wide * 6)()
            text = (self.wide * 1025)()
            c.memset(state, 0xA5, c.sizeof(state))
            c.memset(text, 0xA5, c.sizeof(text))
            native, length = self.integer(), self.small(-1)
            result = self.lib.SQLGetDiagRecW(kind, handle, number, state, c.byref(native),
                                             text, 1025, c.byref(length))
            if result == 100:
                return True if number > 1 else None
            # Record nine is only a terminal probe, never another admitted record.
            require(number <= 8 and result == 0 and 0 <= length.value < 1025, "diagnostic")
            raw = c.string_at(text, length.value * 2)
            try:
                message = raw.decode("utf-16-le", errors="strict")
                total_bytes += len(message.encode("utf-8"))
                require(total_bytes <= 1024 and
                        total_bytes <= ENVELOPE_LIMIT - self.capture_bytes, "diagnostic")
                require(text[length.value] == 0, "diagnostic")
            except UnicodeError:
                raise InitializationError("diagnostic") from None
            require(all(48 <= state[i] <= 57 or 65 <= state[i] <= 90 for i in range(5))
                    and state[5] == 0, "diagnostic")
            sqlstate = "".join(chr(state[i]) for i in range(5))
            if connection_notices and sqlstate == "01000" and native.value in {5701, 5703}:
                continue
            diagnostic = None
            if call is not None:
                diagnostic = {
                    "call": call, "attribute": attribute, "sqlstate": sqlstate,
                    "native_code": native.value, "return_code": return_code,
                }
            raise InitializationError("diagnostic", native_diagnostic=diagnostic)
        raise InitializationError("diagnostic")

    def checked(self, function: str, kind: int, handle, *args,
                no_data: bool = False) -> int:
        if function != "SQLDisconnect":  # teardown remains allowed after expiry
            self.guard()
        result = getattr(self.lib, function)(*args)
        attribute = (args[1] if NATIVE_DIAGNOSTIC_ATTRIBUTES.get(function) is not None
                     else None)
        if function == "SQLDriverConnectW" and result in (0, 1):
            self.connected = True  # close even if a subsequent diagnostic fails
        if result == 100 and no_data:
            # SQL_NO_DATA is a terminal result, not a diagnostic exemption.
            # Inspect before accepting end-of-rows or end-of-results, under the
            # same independent submission watchdog and bounded native buffers.
            self.diagnostic(kind, handle, call=function, return_code=result,
                            attribute=attribute)
            return result
        notices_complete = False
        if result in (0, 1, -1):
            notices_complete = self.diagnostic(kind, handle, call=function, return_code=result,
                                               attribute=attribute)
        require(result == 0 or (result == 1 and notices_complete), "native-failed")
        return result

    def allocate(self, kind: int, parent):
        self.guard()
        handle = self.handle()
        result = self.lib.SQLAllocHandle(kind, parent, self.c.byref(handle))
        if result != 0:
            if parent:
                self.diagnostic(kind - 1, parent, call="SQLAllocHandle", return_code=result)
            raise InitializationError("native-failed")
        setattr(self, {1: "env", 2: "dbc", 3: "stmt"}[kind], handle)
        self.diagnostic(kind, handle, call="SQLAllocHandle", return_code=result)
        return handle

    def free(self, kind: int, handle) -> None:
        # A successfully freed handle must NEVER be passed to GetDiagRec.
        with self._handle_lock:
            result = self.lib.SQLFreeHandle(kind, handle)
            if result != 0:
                self.diagnostic(kind, handle, call="SQLFreeHandle", return_code=result)
                raise InitializationError("native-failed")
            # Clear under the same lock used by cancellation.
            if kind == 3:
                self.stmt = self.handle()
            elif kind == 2:
                self.dbc = self.handle()
            elif kind == 1:
                self.env = self.handle()

    def verify_width(self) -> None:
        """Environment-only probe, guarded for BOTH candidate WCHAR widths."""
        c = self.c
        # Process-global pooling switch precedes creation of any environment.
        require(self.lib.SQLSetEnvAttr(None, 201, None, 0) == 0, "abi-unverified")
        require(self.lib.SQLAllocHandle(1, None, c.byref(self.env)) == 0,
                "abi-unverified")
        require(self.lib.SQLSetEnvAttr(self.env, 200, c.c_void_p(380), 0) == 0,
                "abi-unverified")
        result = self.lib.SQLSetEnvAttr(self.env, -2147483647, None, 0)
        require(result == -1, "abi-unverified")
        state = (c.c_uint32 * 64)()
        message = (c.c_uint32 * 2048)()
        c.memset(state, 0xA5, c.sizeof(state))
        c.memset(message, 0xA5, c.sizeof(message))
        native, length = self.integer(), self.small()
        result = self.lib.SQLGetDiagRecW(
            1, self.env, 1, c.cast(state, c.POINTER(self.wide)), c.byref(native),
            c.cast(message, c.POINTER(self.wide)), 1025, c.byref(length),
        )
        require(result == 0 and 0 <= length.value < 1025, "abi-unverified")
        observed = bytes(state)
        require(observed[:12] == "HY092\0".encode("utf-16-le") and
                observed[12:] == b"\xA5" * (len(observed) - 12), "abi-unverified")
        observed_message = bytes(message)
        require(observed_message[length.value * 2:length.value * 2 + 2] == b"\0\0" and
                observed_message[2050:] == b"\xA5" * (len(observed_message) - 2050),
                "abi-unverified")
        try:
            observed_message[:length.value * 2].decode("utf-16-le", errors="strict")
        except UnicodeError:
            raise InitializationError("abi-unverified") from None
        # Clear the deliberately generated diagnostic before normal operations.
        require(self.lib.SQLFreeHandle(1, self.env) == 0, "abi-unverified")
        self.env = self.handle()

    def connect(self, profile, token: str) -> None:
        c = self.c
        self.env = self.allocate(1, None)
        self.checked("SQLSetEnvAttr", 1, self.env, self.env, 200, c.c_void_p(380), 0)
        self.dbc = self.allocate(2, self.env)
        # LOGIN_TIMEOUT bounds the ODBC connection attempt, independently of the
        # parent's 15s watchdog. Do not require CONNECTION_TIMEOUT (not uniformly
        # implemented by Driver 18).
        for attribute, value in ((103, 15), (102, 1)):
            self.checked("SQLSetConnectAttrW", 2, self.dbc,
                         self.dbc, attribute, c.c_void_p(value), 0)
        raw_token = token.encode("utf-16-le")
        packed = struct.pack("<I", len(raw_token)) + raw_token
        self.token_buffer = c.create_string_buffer(packed)
        self.checked("SQLSetConnectAttrW", 2, self.dbc, self.dbc, 1256,
                     c.cast(self.token_buffer, c.c_void_p), -4)
        connection = self.wide_input(
            # Use the verified absolute Driver 18 library, not a second registry
            # lookup that a user ~/.odbcinst.ini could override after admission.
            f"Driver={{{self.driver_path}}};"
            f"Server=tcp:{profile.host},1433;Database={profile.database};"
            "Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0;"
        )
        # No output connection string: it may contain private/credential material.
        self.checked("SQLDriverConnectW", 2, self.dbc, self.dbc, None, connection,
                     len(connection) - 1, None, 0, None, 0)
        self.connected = True
        autocommit, length = self.uinteger(), self.integer()
        self.checked("SQLGetConnectAttrW", 2, self.dbc, self.dbc, 102,
                     c.byref(autocommit), c.sizeof(autocommit), c.byref(length))
        require(autocommit.value == 1, "connect-failed")
        version, size = (self.wide * 128)(), self.small()
        self.checked("SQLGetInfoW", 2, self.dbc, self.dbc, 7, version,
                     c.sizeof(version), c.byref(size))
        require(0 < size.value < c.sizeof(version) and size.value % 2 == 0,
                "connect-failed")
        require(c.string_at(version, size.value).decode("utf-16-le").startswith("18."),
                "connect-failed")

    def get_cell(self, column: int, sql_type: int):
        c = self.c
        indicator = self.length(0x7FFFFFFFFFFFFFFF)
        if sql_type in (-6, 5, 4, -5):
            value = c.c_long()
            self.checked("SQLGetData", 3, self.stmt, self.stmt, column, -25,
                         c.byref(value), 8, c.byref(indicator))
            if indicator.value == -1:
                return None
            require(indicator.value == 8, "result-invalid")
            return value.value
        if sql_type == -7:
            value = c.c_ubyte(0xA5)
            self.checked("SQLGetData", 3, self.stmt, self.stmt, column, -7,
                         c.byref(value), 1, c.byref(indicator))
            if indicator.value == -1:
                return None
            require(indicator.value == 1 and value.value in (0, 1), "result-invalid")
            return bool(value.value)
        require(sql_type in (1, -9), "result-invalid")
        buffer = (self.wide * 16385)()
        self.checked("SQLGetData", 3, self.stmt, self.stmt, column, -8, buffer,
                     c.sizeof(buffer), c.byref(indicator))
        if indicator.value == -1:
            return None
        require(0 <= indicator.value <= 32768 and indicator.value % 2 == 0 and
                buffer[indicator.value // 2] == 0, "result-invalid")
        # A fixed <=32768-byte scratch conversion, never a repeated GetData loop.
        try:
            text = c.string_at(buffer, indicator.value).decode("utf-16-le", errors="strict")
            require(len(text.encode("utf-8", errors="strict")) <= TEXT_LIMIT, "result-invalid")
            return text
        except UnicodeError:
            raise InitializationError("result-invalid") from None

    def execute(self, operation: str, sql: str, database: str) -> bytes | None:
        c = self.c
        self.capture_bytes = 0
        self.stmt = self.allocate(3, self.dbc)
        # Fresh statement per submission; no bindings/results carried forward.
        for attribute, value in ((0, 10), (27, 1)):  # QUERY_TIMEOUT, ROW_ARRAY_SIZE
            self.checked("SQLSetStmtAttr", 3, self.stmt,
                         self.stmt, attribute, c.c_void_p(value), 0)
            observed, size = self.ulength(), self.integer()
            self.checked("SQLGetStmtAttr", 3, self.stmt, self.stmt, attribute,
                         c.byref(observed), c.sizeof(observed), c.byref(size))
            require(observed.value == value, "native-failed")
        parameter = indicator = None
        if operation == "Q1":
            parameter = self.wide_input(database)
            indicator = self.length((len(parameter) - 1) * 2)
            self.checked("SQLBindParameter", 3, self.stmt, self.stmt, 1, 1, -8,
                         -9, 128, 0, parameter, c.sizeof(parameter), c.byref(indicator))
        statement = self.wide_input(sql)
        self.checked("SQLExecDirectW", 3, self.stmt, self.stmt, statement, len(statement) - 1)
        count = self.small()
        self.checked("SQLNumResultCols", 3, self.stmt, self.stmt, c.byref(count))
        envelope = None
        if operation in QUERIES:
            query = QUERIES[operation]
            require(count.value == len(query.columns), "result-invalid")
            for index, (expected_name, expected_type) in enumerate(query.columns, 1):
                name = (self.wide * 128)()
                length, kind, scale, nullable = (self.small() for _ in range(4))
                size = self.ulength()
                self.checked("SQLDescribeColW", 3, self.stmt, self.stmt, index,
                             name, 128, c.byref(length), c.byref(kind),
                             c.byref(size), c.byref(scale), c.byref(nullable))
                require(0 <= length.value < 128 and name[length.value] == 0,
                        "result-invalid")
                actual_name = c.string_at(name, length.value * 2).decode("utf-16-le")
                require(actual_name == expected_name and kind.value == expected_type,
                        "result-invalid")
            # Retain only encoded rows in a capped sink, not an unbounded rows list.
            prefix = canonical({"columns": [n for n, _ in query.columns],
                                "diagnostics": [], "rows": []}, ENVELOPE_LIMIT)
            require(prefix.endswith(b"[]}"))
            sink = bytearray(prefix[:-2])  # keep rows' opening '['; append rows then ']}'.
            self.capture_bytes = len(prefix)
            rows = 0
            while True:
                result = self.checked("SQLFetch", 3, self.stmt, self.stmt, no_data=True)
                if result == 100:
                    break
                rows += 1
                require(rows <= (1 if query.scalar else 512), "result-invalid")
                require(len(sink) + (1 if rows > 1 else 0) + 4 <= ENVELOPE_LIMIT,
                        "result-invalid")
                if rows > 1:
                    sink.extend(b",")
                sink.extend(b"[")
                for i, (_, kind) in enumerate(query.columns, 1):
                    if i > 1:
                        require(len(sink) + 4 <= ENVELOPE_LIMIT, "result-invalid")
                        sink.extend(b",")
                    # Keep only ONE decoded cell outside the charged sink.
                    self.capture_bytes = len(sink) + 3
                    value = self.get_cell(i, kind)
                    encoded = canonical(value, ENVELOPE_LIMIT - len(sink) - 3)
                    sink.extend(encoded)
                    del value, encoded
                sink.extend(b"]")
                self.capture_bytes = len(sink) + 2
            require(not query.scalar or rows == 1, "result-invalid")
            sink.extend(b"]}")
            envelope = bytes(sink)
            self.capture_bytes = len(envelope)
        else:
            require(count.value == 0, "result-invalid")
        # Even another non-tabular result is unexpected, never drain to success.
        require(self.checked("SQLMoreResults", 3, self.stmt, self.stmt,
                             no_data=True) == 100, "result-invalid")
        self.free(3, self.stmt)
        self.stmt = self.handle()
        return envelope

    def cancel(self) -> None:
        with self._handle_lock:
            if self.stmt:
                # This may block; it runs in a killable worker daemon thread.
                self.lib.SQLCancelHandle(3, self.stmt)
            elif self.dbc:
                self.lib.SQLCancelHandle(2, self.dbc)

    def close(self) -> None:
        self.capture_bytes = 0  # teardown diagnostics are separate from SQL captures
        if self.stmt:
            self.free(3, self.stmt)
            self.stmt = self.handle()
        if self.connected:
            with self._handle_lock:
                self.checked("SQLDisconnect", 2, self.dbc, self.dbc)
                self.connected = False
        if self.dbc:
            self.free(2, self.dbc)
            self.dbc = self.handle()
        if self.env:
            self.free(1, self.env)
            self.env = self.handle()
        self.token_buffer = None


def _thread_call(function, *, phase: str | None = None):
    """Result cell bounded by the native function's contract; no Future.join."""
    require(phase is None or type(phase) is str and phase in DIAGNOSTIC_PHASES)
    ready = threading.Event()
    cell = {}

    def invoke():
        try:
            cell["value"] = function()
        except BaseException as exc:
            cell["error"] = exc.code if isinstance(exc, InitializationError) else "native-failed"
            if isinstance(exc, InitializationError) and exc.native_diagnostic is not None:
                try:
                    cell["diagnostic_context"] = validate_diagnostic_context({
                        "phase": phase, **exc.native_diagnostic,
                    })
                except InitializationError:
                    cell["error"] = "ipc-invalid"
        finally:
            ready.set()

    threading.Thread(target=invoke, daemon=True).start()
    return ready, cell


def worker_role(channel: Channel) -> None:
    """Finite protocol, independently pinned snapshots and one authorized step."""
    request = channel.control(time.monotonic() + 20)
    exact(request, {"type", "mode", "config", "read_permit", "ddl_permit"})
    require(request["type"] == "snapshot" and request["mode"] in SEQUENCES)
    admitted_clock, admitted_utc = time.monotonic(), Runtime().utc()
    snapshots = load_snapshots(request, admitted_utc)
    for kind, value in (
        ("config", snapshots.config.data), ("read", snapshots.read_permit),
        ("ddl", snapshots.ddl_permit), ("pins", snapshots.pins),
    ):
        channel.send_control({"type": kind, "value": value}, time.monotonic() + 2)
    require(channel.control(time.monotonic() + 60) == {"type": "abi"})
    try:
        manager, _ = verify_installed_manager()
        driver_path = verify_driver_registration()
        native = NativeODBC(manager, driver_path=driver_path)
        native.verify_width()
    except InitializationError:
        raise
    except Exception:
        raise InitializationError("abi-unverified") from None
    channel.send_control({"type": "abi-verified"}, time.monotonic() + 2)
    message = channel.control(time.monotonic() + 30)
    exact(message, {"type", "length", "sha256"})
    require(message["type"] == "token" and type(message["length"]) is int and
            1 <= message["length"] <= 32768)
    token = ""
    while len(token) < message["length"]:
        part = channel.control(time.monotonic() + 2)
        exact(part, {"type", "offset", "value"})
        require(part["type"] == "token-part" and type(part["offset"]) is int and
                part["offset"] == len(token) and type(part["value"]) is str and
                0 < len(part["value"]) <= 3072 and
                len(token) + len(part["value"]) <= message["length"])
        token += part["value"]
    require(sha256(token.encode("ascii")) == message["sha256"])
    sequence = SEQUENCES[request["mode"]]
    validate_token(token, snapshots.config.config, snapshots.read_permit, Runtime().utc(),
                   16 + 15 * len(sequence) + 7)
    permits = ((snapshots.read_permit,) if snapshots.ddl_permit is None else
               (snapshots.read_permit, snapshots.ddl_permit))
    expiry = min(utc_value(p["expires_utc"]) for p in permits)
    expiry_mono = admitted_clock + (expiry - admitted_utc).total_seconds()
    native.permit_windows = tuple(
        (utc_value(p["not_before_utc"]), utc_value(p["expires_utc"])) for p in permits)
    channel.send_control({"type": "token-admitted"}, time.monotonic() + 2)
    require(channel.control(time.monotonic() + 5) == {"type": "connect"})
    connected_end = time.monotonic() + 1800
    native.dispatch_deadline = min(connected_end, expiry_mono, time.monotonic() + 15)
    next_index = 0
    prefix = 0
    state = AdmissionState()
    task, cell = _thread_call(
        lambda token=token: native.connect(snapshots.config.config.profile, token),
        phase="connect")
    token = None
    task_kind = "connect"
    operation = None
    stopping = closing = False
    cancelled = False
    while True:
        # No native call or joining on this control thread; cancellation stays
        # responsive even when execute/connect/disconnect/free is hung.
        if task is not None and task.is_set():
            error = cell.get("error")
            if task_kind == "close":
                if error is not None:
                    raise InitializationError(
                        error, diagnostic_context=cell.get("diagnostic_context"))
                channel.send_control({"type": "closed"}, time.monotonic() + 1)
                return
            if error is not None:
                channel.send_control(error_control(InitializationError(
                    error, diagnostic_context=cell.get("diagnostic_context"))),
                    time.monotonic() + 1)
                stopping = True
            elif task_kind == "connect":
                channel.send_control({"type": "connected"}, time.monotonic() + 1)
            elif not stopping:
                raw = cell["value"]
                admission_error = None
                if raw is not None:
                    from adapters.operator_initialization import validate_envelope
                    try:
                        envelope = validate_envelope(raw, operation)
                    except BaseException as exc:
                        channel.send_control(
                            {"error": exc.code if isinstance(exc, InitializationError)
                             else "result-invalid"}, time.monotonic() + 1)
                        stopping = True
                    if not stopping:
                        try:
                            state.check(operation, envelope, after_ddl=prefix > 0)
                        except BaseException as exc:
                            admission_error = (
                                exc.code if isinstance(exc, InitializationError)
                                and exc.code in ADMISSION_CODES else "result-invalid")
                            stopping = True
                if not stopping or admission_error is not None:
                    if operation.startswith("D"):
                        prefix = int(operation[1:])
                    completed = {"type": "completed", "index": next_index,
                                 "operation": operation, "capture": raw is not None}
                    if admission_error is not None:
                        completed["admission_error"] = admission_error
                    channel.send_control(completed, time.monotonic() + 1)
                    if raw is not None:
                        channel.send(raw, time.monotonic() + 1, ENVELOPE_LIMIT)
                    next_index += 1
            task = None
            cell = {}
            if closing:
                task_kind = "close"
                task, cell = _thread_call(native.close, phase="close")
        now = time.monotonic()
        if now >= min(connected_end, expiry_mono):
            stopping = closing = True
            native.stop.set()
            if task is None:
                task_kind = "close"
                task, cell = _thread_call(native.close, phase="close")
        ready, _, _ = select.select([channel.read_fd], [], [], 0.01)
        if not ready:
            continue
        command = channel.control(time.monotonic() + 1)
        if command == {"type": "cancel"}:
            require(not cancelled)
            cancelled = stopping = True
            native.stop.set()
            _thread_call(native.cancel)
            continue
        if command == {"type": "close"}:
            stopping = closing = True
            native.stop.set()
            if task is None:
                task_kind = "close"
                task, cell = _thread_call(native.close, phase="close")
            continue
        exact(command, {"type", "index", "operation"})
        require(not stopping and task is None and next_index < len(sequence) and
                command["type"] == "execute" and type(command["index"]) is int and
                command["index"] == next_index and
                command["operation"] == sequence[next_index])
        now_utc = Runtime().utc()
        require(time.monotonic() < expiry_mono and
                all(utc_value(p["not_before_utc"]) <= now_utc <
                    utc_value(p["expires_utc"]) for p in permits),
                "permit-expired")
        operation = sequence[next_index]
        if operation in QUERIES:
            sql = QUERIES[operation].sql
        elif operation in CONTROLS:
            require(snapshots.ddl_permit is not None, "permit-invalid")
            sql = CONTROLS[operation]
        else:
            require(snapshots.ddl_permit is not None and
                    re.fullmatch(r"D(?:0[1-9]|[12][0-9]|3[0-8])", operation) is not None)
            sql = snapshots.slices[int(operation[1:]) - 1].decode("utf-8")
        task_kind = "execute"
        native.dispatch_deadline = min(connected_end, expiry_mono, time.monotonic() + 10)
        task, cell = _thread_call(
            lambda sql=sql, operation=operation: native.execute(
                operation, sql, snapshots.config.config.profile.database),
            phase="execute")
