"""Default-off SI2 operator tool, separate from application/runtime persistence.

The supervisor only handles bounded memory/IPC and process supervision. Filesystem
work is confined to fresh, supervised snapshot/custody roles. ODBC native calls
are confined to the ODBC worker; native custody checks stay in the custody role.
The supervisor's local protection syscalls are precredential prerequisites.
Dependency imports and supervisor protection setup precede the timed attempt:
that precredential setup is untimed and performs no input reads, identity work,
child creation or ODBC loading. The 1,860-second bound starts AFTER setup.
No role is an authorization service or a sandbox.
"""

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from asyncio import CancelledError
from concurrent.futures import CancelledError as FutureCancelledError
import base64
import hashlib
import json
import os
import re
import select
import signal
import stat
import struct
import subprocess
import sys
import time
from typing import Any, Literal
from types import MappingProxyType
from uuid import UUID, uuid4

# Private subprocess entry runs with -I, which deliberately drops sibling paths.
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adapters.operator_initialization_queries import (
    CONTROLS, QUERIES, QUERY_SET_SHA256, SEQUENCES, TABLES,
)
from adapters.operator_sql_preflight import OperatorConfig
from adapters.sql_profile import GovernmentDatabaseProfile


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.abspath(__file__)
LIMITS_ID = "operator-init-linux-v1"
CONTROL_LIMIT = 4096
ENVELOPE_LIMIT = 65536
TEXT_LIMIT = 16384
PRIVATE_LIMIT = 8 * 1024 * 1024
SOURCE_SHA256 = "e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3"
SOURCE_MANIFEST_SHA256 = "cb5b925b41f25c0317425bf8f50b4d6ab3a7e2c2dceb4236ae3167686334fe08"
CANDIDATE_SHA256 = "bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c"
CANDIDATE_MANIFEST_SHA256 = "8e863d266f2ece7f14a22555da8e6217d8f69cc4553799dedcdc4414561bceb3"
ARTIFACT_NAMES = (
    "0001_i2_direct_dependency.sql", "0001_i2_direct_dependency.manifest.json",
    "i2_schema_initialization.sql", "i2_schema_initialization.manifest.json",
)
CODES = frozenset({
    "disabled", "request-invalid", "platform-denied", "protection-failed",
    "snapshot-invalid", "permit-invalid", "permit-expired", "config-invalid",
    "artifact-invalid", "abi-unverified", "dependency-unavailable",
    "identity-context-denied", "token-unavailable", "ipc-invalid",
    "custody-failed", "permit-consumed", "timeout", "cancelled",
    "connect-failed", "native-failed", "diagnostic", "result-invalid",
    "eligibility-denied", "verification-failed", "closure-unconfirmed",
    "internal-failed", "capture-incomplete",
})
ADMISSION_CODES = frozenset({"result-invalid", "eligibility-denied", "verification-failed"})
NATIVE_DIAGNOSTIC_ATTRIBUTES = MappingProxyType({
    "SQLSetEnvAttr": frozenset({200}),
    "SQLSetConnectAttrW": frozenset({102, 103, 1256}),
    "SQLGetConnectAttrW": frozenset({102}),
    "SQLSetStmtAttr": frozenset({0, 27}),
    "SQLGetStmtAttr": frozenset({0, 27}),
    **dict.fromkeys((
        "SQLAllocHandle", "SQLFreeHandle", "SQLDriverConnectW", "SQLDisconnect",
        "SQLExecDirectW", "SQLBindParameter", "SQLNumResultCols",
        "SQLDescribeColW", "SQLFetch", "SQLGetData", "SQLMoreResults", "SQLGetInfoW",
    )),
})
NATIVE_DIAGNOSTIC_KEYS = frozenset({
    "call", "attribute", "sqlstate", "native_code", "return_code",
})
DIAGNOSTIC_PHASES = frozenset({"connect", "execute", "close"})
CAVEATS = (
    "Administrative coordination is not atomic exclusion.",
    "No rollback, reconnect, retry, adoption or automatic cleanup.",
    "Capture limits do not bound driver-internal allocation.",
    "Client termination does not prove server cancellation or rollback.",
    "Not platform, authorization, activation or operational-store qualification.",
    "Tool does not deliberately persist tokens; Azure CLI controls its own cache.",
    "No host-wide dump, swap, privileged-inspection or erasure guarantee.",
    "The 1860-second bound excludes prerequisite imports and precredential protection setup.",
)


class InitializationError(Exception):
    """Closed public error codes; optional validated diagnostics stay private."""

    def __init__(self, code: str, *, native_diagnostic: dict | None = None,
                 diagnostic_context: dict | None = None):
        self.code = code if code in CODES else "internal-failed"
        self._native_diagnostic = None
        self._diagnostic_phase = None
        if native_diagnostic is not None or diagnostic_context is not None:
            require(self.code == "diagnostic" and
                    not (native_diagnostic is not None and diagnostic_context is not None))
        if native_diagnostic is not None:
            self._native_diagnostic = validate_native_diagnostic(native_diagnostic)
        if diagnostic_context is not None:
            context = validate_diagnostic_context(diagnostic_context)
            self._diagnostic_phase = context.pop("phase")
            self._native_diagnostic = context
        super().__init__(self.code)

    @property
    def native_diagnostic(self) -> dict | None:
        return (dict(self._native_diagnostic)
                if self._native_diagnostic is not None else None)

    @property
    def diagnostic_context(self) -> dict | None:
        if self._diagnostic_phase is None:
            return None
        return {"phase": self._diagnostic_phase, **self._native_diagnostic}


def require(condition: bool, code: str = "ipc-invalid") -> None:
    if not condition:
        raise InitializationError(code)


def exact(value: Any, keys: set[str]) -> dict:
    require(type(value) is dict and set(value) == keys)
    return value


def validate_native_diagnostic(value: Any) -> dict:
    exact(value, NATIVE_DIAGNOSTIC_KEYS)
    call = value["call"]
    require(type(call) is str and call in NATIVE_DIAGNOSTIC_ATTRIBUTES)
    attributes = NATIVE_DIAGNOSTIC_ATTRIBUTES[call]
    attribute = value["attribute"]
    require(attribute is None if attributes is None else
            type(attribute) is int and attribute in attributes)
    require(type(value["sqlstate"]) is str and
            re.fullmatch(r"[A-Z0-9]{5}", value["sqlstate"], re.ASCII) is not None)
    for key, bits in (("native_code", 32), ("return_code", 16)):
        require(type(value[key]) is int and -(2 ** (bits - 1)) <= value[key] < 2 ** (bits - 1))
    return dict(value)


def validate_diagnostic_context(value: Any) -> dict:
    exact(value, NATIVE_DIAGNOSTIC_KEYS | {"phase"})
    require(type(value["phase"]) is str and value["phase"] in DIAGNOSTIC_PHASES)
    return {"phase": value["phase"], **validate_native_diagnostic(
        {key: value[key] for key in NATIVE_DIAGNOSTIC_KEYS})}


def error_control(exc: BaseException) -> dict:
    message = {"error": exc.code if isinstance(exc, InitializationError) else "internal-failed"}
    if isinstance(exc, InitializationError) and exc.diagnostic_context is not None:
        message["diagnostic_context"] = validate_diagnostic_context(exc.diagnostic_context)
    return message


def control_matches(value: Any, expected: dict) -> bool:
    """Flat control schemas never accept JSON true/false as integer ordinals."""
    return (type(value) is dict and value == expected and
            all(type(value[key]) is type(item) for key, item in expected.items()))


def canonical(value: Any, limit: int = CONTROL_LIMIT) -> bytes:
    """Incremental ASCII JSON; charge every escaped byte before appending.

    All recursion, containers, scalar sizes and integer widths are bounded. This
    encoder is also used on native rows, never json.dumps of a whole capture.
    """
    out = bytearray()

    def append(raw: bytes) -> None:
        require(len(raw) <= limit - len(out), "result-invalid")
        out.extend(raw)

    def emit(item: Any, depth: int) -> None:
        require(depth <= 12, "result-invalid")
        if item is None:
            append(b"null")
        elif type(item) is bool:
            append(b"true" if item else b"false")
        elif type(item) is int:
            require(-(2**63) <= item <= 2**64 - 1, "result-invalid")
            append(str(item).encode("ascii"))
        elif type(item) is str:
            require(len(item) <= TEXT_LIMIT, "result-invalid")
            # UTF-8 conversion has a fixed <=64KiB scratch bound here.
            require(len(item.encode("utf-8", errors="strict")) <= TEXT_LIMIT,
                    "result-invalid")
            append(b'"')
            for char in item:
                # One code point at a time; maximum twelve ASCII bytes.
                append(json.dumps(char, ensure_ascii=True)[1:-1].encode("ascii"))
            append(b'"')
        elif type(item) in (list, tuple):
            require(len(item) <= 1024, "result-invalid")
            append(b"[")
            for i, child in enumerate(item):
                if i:
                    append(b",")
                emit(child, depth + 1)
            append(b"]")
        elif type(item) is dict:
            require(len(item) <= 128 and all(type(k) is str for k in item),
                    "result-invalid")
            append(b"{")
            for i, key in enumerate(sorted(item)):
                if i:
                    append(b",")
                emit(key, depth + 1)
                append(b":")
                emit(item[key], depth + 1)
            append(b"}")
        else:
            raise InitializationError("result-invalid")

    emit(value, 0)
    return bytes(out)


def strict_json(raw: bytes, limit: int = CONTROL_LIMIT) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= limit)

    def pairs(items: list) -> dict:
        result = {}
        for key, value in items:
            require(key not in result)
            result[key] = value
        return result

    def invalid(_: str) -> None:
        raise InitializationError("ipc-invalid")

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_constant=invalid)
        require(type(value) is dict)
        return value
    except InitializationError:
        raise
    except (ValueError, UnicodeError, RecursionError):
        raise InitializationError("ipc-invalid") from None


@dataclass(frozen=True)
class OperatorResult:
    mode: str
    disposition: str = "BLOCKED_BEFORE_DDL"
    code: str | None = None
    attempt_id: str | None = None
    confirmed_prefix: int = 0
    inflight_ordinal: int | None = None
    closure_confirmed: bool = True
    capture_complete: bool = False
    artifact_hashes: dict[str, str] = field(default_factory=dict)
    custody_reference: str | None = None
    caveats: tuple[str, ...] = CAVEATS
    version: str = "1"

    def to_json(self) -> str:
        return canonical(asdict(self), ENVELOPE_LIMIT).decode("ascii")


class Runtime:
    """Explicit test seam; production always uses real fresh child processes.

    Tests may replace clock/utc/spawn/protect and return pipe-backed fake
    processes. They must never invoke real identity/native boundaries.
    """

    def clock(self) -> float:
        return time.monotonic()

    def utc(self) -> datetime:
        return datetime.now(timezone.utc)

    def protect(self) -> None:
        """Untimed, precredential prerequisite; never called by the active watchdog."""
        protect_process()

    def spawn(self, role: str) -> "Child":
        return spawn_role(role, self)


class Channel:
    """Two anonymous pipes. Nonblocking, exact length framing, no read-ahead."""

    def __init__(self, read_fd: int, write_fd: int, runtime: Runtime):
        self.read_fd, self.write_fd, self.runtime = read_fd, write_fd, runtime
        os.set_blocking(read_fd, False)
        os.set_blocking(write_fd, False)

    def _transfer(self, *, data: bytes | None, count: int, deadline: float) -> bytes:
        result = bytearray()
        offset = 0
        while offset < count:
            remaining = deadline - self.runtime.clock()
            require(remaining > 0, "timeout")
            if data is None:
                ready, _, _ = select.select([self.read_fd], [], [], remaining)
            else:
                _, ready, _ = select.select([], [self.write_fd], [], remaining)
            require(bool(ready), "timeout")
            try:
                if data is None:
                    chunk = os.read(self.read_fd, min(8192, count - offset))
                    require(bool(chunk))
                    result.extend(chunk)
                    offset += len(chunk)
                else:
                    offset += os.write(self.write_fd, memoryview(data)[offset:offset + 8192])
            except BlockingIOError:
                continue
        return bytes(result)

    def send(self, raw: bytes, deadline: float, limit: int = CONTROL_LIMIT) -> None:
        require(type(raw) is bytes and 0 < len(raw) <= limit)
        self._transfer(data=struct.pack("!I", len(raw)) + raw,
                       count=len(raw) + 4, deadline=deadline)

    def receive(self, deadline: float, limit: int = CONTROL_LIMIT) -> bytes:
        header = self._transfer(data=None, count=4, deadline=deadline)
        length, = struct.unpack("!I", header)
        # Header is checked BEFORE allocating/reading the payload.
        require(0 < length <= limit)
        return self._transfer(data=None, count=length, deadline=deadline)

    def send_control(self, value: dict, deadline: float) -> None:
        self.send(canonical(value), deadline)

    def control(self, deadline: float) -> dict:
        value = strict_json(self.receive(deadline))
        if "error" in value:
            require(set(value) in ({"error"}, {"error", "diagnostic_context"}))
            require(type(value["error"]) is str and value["error"] in CODES)
            context = None
            if "diagnostic_context" in value:
                require(value["error"] == "diagnostic")
                context = validate_diagnostic_context(value["diagnostic_context"])
            raise InitializationError(value["error"], diagnostic_context=context)
        return value

    def close(self) -> None:
        # Raw pipe descriptors only: no buffered file close/flush.
        os.close(self.read_fd)
        os.close(self.write_fd)


@dataclass
class Child:
    process: Any
    channel: Channel


def child_environment() -> dict[str, str]:
    # No PYTHONPATH, LD_*, ODBC*, extension directory or arbitrary CLI defaults.
    # HOME is required by the existing CLI's own cache; this tool does not read it.
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "ODBCSYSINI": "/etc", "ODBCINSTINI": "odbcinst.ini",
           "ODBCINI": "/dev/null", "AZURE_CORE_COLLECT_TELEMETRY": "0",
           "AZURE_EXTENSION_USE_DYNAMIC_INSTALL": "no",
           "AZURE_CORE_NO_COLOR": "true"}
    if "HOME" in os.environ:
        env["HOME"] = os.environ["HOME"]
    return env


def spawn_role(role: str, runtime: Runtime) -> Child:
    require(role in {"worker", "custody", "cli"}, "request-invalid")
    incoming, parent_write = os.pipe2(os.O_CLOEXEC)
    parent_read, outgoing = os.pipe2(os.O_CLOEXEC)
    environment = child_environment()
    if role != "cli":
        # No user ODBC profile/trace override. CLI alone retains its existing HOME.
        environment["HOME"] = "/dev/null"
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", SCRIPT, role, str(incoming), str(outgoing)],
            pass_fds=(incoming, outgoing), start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env=environment, close_fds=True,
        )
    except BaseException:
        os.close(parent_write)
        os.close(parent_read)
        raise
    finally:
        os.close(incoming)
        os.close(outgoing)
    return Child(process, Channel(parent_read, parent_write, runtime))


def protect_process(*, parent_death: bool = False) -> None:
    """Precredential setup; libc/module loading is NOT a timed watchdog operation.

    The supervisor calls this before starting its attempt clock. Child roles call
    it during startup under the supervisor's independent process deadline.
    """
    try:
        import ctypes
        import resource
        require(sys.platform == "linux", "platform-denied")
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                               ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        require(libc.prctl(4, 0, 0, 0, 0) == 0, "protection-failed")
        require(libc.prctl(3, 0, 0, 0, 0) == 0, "protection-failed")
        if parent_death:
            parent = os.getppid()
            require(parent > 1 and libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0
                    and os.getppid() == parent, "protection-failed")
    except InitializationError:
        raise
    except Exception:
        raise InitializationError("protection-failed") from None


def set_role_limits(role: str) -> None:
    import resource

    protect_process(parent_death=True)
    try:
        limits = {
            resource.RLIMIT_AS: (256 if role == "custody" else 1024) * 1024**2,
            resource.RLIMIT_STACK: 8 * 1024**2,
            resource.RLIMIT_NOFILE: 64,
        }
        if role == "worker":
            limits[resource.RLIMIT_FSIZE] = 0
        if role == "custody":
            limits[resource.RLIMIT_FSIZE] = PRIVATE_LIMIT
        for kind, value in limits.items():
            resource.setrlimit(kind, (value, value))
        resource.setrlimit(resource.RLIMIT_CPU, (8, 9) if role == "cli" else (120, 125))
    except Exception:
        raise InitializationError("protection-failed") from None


def secure_open(path: str, *, directory: bool = False, private: bool = True) -> int:
    """No-follow absolute traversal. Only supervised roles call this helper."""
    require(type(path) is str and path.startswith("/") and len(path) <= 2048,
            "snapshot-invalid")
    parts = path.split("/")[1:]
    require(bool(parts) and all(p not in ("", ".", "..") for p in parts),
            "snapshot-invalid")
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open("/", flags | os.O_DIRECTORY)
    try:
        for i, part in enumerate(parts):
            last = i == len(parts) - 1
            child = os.open(part, flags | (os.O_DIRECTORY if not last or directory else 0),
                            dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            trusted_sticky = (not last and stat.S_ISDIR(info.st_mode) and
                              info.st_uid == 0 and info.st_mode & stat.S_ISVTX != 0)
            require(info.st_uid in (0, os.geteuid()) and
                    (info.st_mode & 0o022 == 0 or trusted_sticky),
                    "snapshot-invalid")
            if last:
                require(stat.S_ISDIR(info.st_mode) if directory else
                        stat.S_ISREG(info.st_mode), "snapshot-invalid")
                if private:
                    require(info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0,
                            "snapshot-invalid")
                if not directory:
                    require(info.st_nlink == 1, "snapshot-invalid")
        result, fd = fd, -1
        return result
    finally:
        if fd >= 0:
            os.close(fd)


def read_snapshot(path: str, limit: int, *, private: bool = True) -> bytes:
    fd = secure_open(path, private=private)
    try:
        before = os.fstat(fd)
        require(0 < before.st_size <= limit, "snapshot-invalid")
        raw = bytearray()
        while len(raw) <= limit:
            chunk = os.read(fd, min(8192, limit + 1 - len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
        after = os.fstat(fd)
        require(0 < len(raw) <= limit and len(raw) == before.st_size and
                (before.st_size, before.st_mtime_ns, before.st_ctime_ns,
                 before.st_ino, before.st_dev, before.st_mode, before.st_uid,
                 before.st_nlink) ==
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns,
                 after.st_ino, after.st_dev, after.st_mode, after.st_uid,
                 after.st_nlink), "snapshot-invalid")
        return bytes(raw)
    finally:
        os.close(fd)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def uuid_value(value: Any, *, v4: bool = False) -> str:
    require(type(value) is str, "permit-invalid")
    try:
        parsed = UUID(value)
        require(str(parsed) == value and parsed.int != 0 and
                (not v4 or parsed.version == 4), "permit-invalid")
    except ValueError:
        raise InitializationError("permit-invalid") from None
    return value


def utc_value(value: Any) -> datetime:
    require(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
    ) is not None, "permit-invalid")
    try:
        # datetime.strptime lazily imports _strptime on first use. Constructing
        # directly keeps parsing on the active watchdog free of module loading.
        return datetime(int(value[0:4]), int(value[5:7]), int(value[8:10]),
                        int(value[11:13]), int(value[14:16]), int(value[17:19]),
                        tzinfo=timezone.utc)
    except ValueError:
        raise InitializationError("permit-invalid") from None


def utc_text(value: datetime) -> str:
    """Observed UTC seconds without strftime/locale's lazy-loading path."""
    require(type(value) is datetime and value.tzinfo is timezone.utc, "internal-failed")
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


COMMON_PERMIT = {
    "version", "permit_id", "mode", "approval_reference", "operator_reference",
    "config_sha256", "expected_user_oid", "not_before_utc", "expires_utc",
    "query_set_sha256", "limits_id", "custody_reference",
}
DDL_PERMIT = {
    "read_permit_sha256", "source_sql_sha256", "source_manifest_sha256",
    "candidate_sql_sha256", "candidate_manifest_sha256", "statement_map_sha256",
    "owner", "accept_existing_database_control", "accept_non_atomic_committed_prefix",
    "schema_change_window_reference", "allow_session_controls", "allow_verification_reads",
}


def validate_permit(data: dict, mode: str, now: datetime) -> dict:
    try:
        exact(data, COMMON_PERMIT | (DDL_PERMIT if mode == "initialize" else set()))
        require(data["version"] == "1" and data["mode"] == mode and
                data["limits_id"] == LIMITS_ID, "permit-invalid")
        uuid_value(data["permit_id"], v4=True)
        uuid_value(data["expected_user_oid"])
        for key, value in data.items():
            if key.endswith("_sha256"):
                require(type(value) is str and
                        re.fullmatch("[0-9a-f]{64}", value) is not None, "permit-invalid")
            if key.endswith("_reference"):
                require(type(value) is str and re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value, re.ASCII
                ) is not None, "permit-invalid")
        start, end = utc_value(data["not_before_utc"]), utc_value(data["expires_utc"])
        require(0 < (end - start).total_seconds() <= 3600, "permit-invalid")
        require(start <= now < end, "permit-expired")
        require(data["query_set_sha256"] == QUERY_SET_SHA256, "permit-invalid")
        if mode == "initialize":
            require(data["owner"] == "dbo" and all(data[k] is True for k in (
                "accept_existing_database_control", "accept_non_atomic_committed_prefix",
                "allow_session_controls", "allow_verification_reads",
            )), "permit-invalid")
        return data
    except InitializationError as exc:
        if exc.code == "ipc-invalid":
            raise InitializationError("permit-invalid") from None
        raise


def parse_config(data: dict) -> OperatorConfig:
    """Initialization-only parsing; never calls preflight's file loader."""
    try:
        exact(data, {"profile", "allowlist", "expected_tenant_id",
                     "expected_subscription_id"})
        strings = {"host", "database", "authority", "scope"}
        booleans = {"encrypt", "trust_server_certificate", "hostname_validation"}
        profile = exact(data["profile"], strings | booleans)
        require(all(type(profile[k]) is str for k in strings) and
                all(type(profile[k]) is bool for k in booleans), "config-invalid")
        entries = data["allowlist"]
        require(type(entries) is list and 1 <= len(entries) <= 8, "config-invalid")
        allowed = []
        for entry in entries:
            exact(entry, {"host", "database"})
            require(all(type(v) is str for v in entry.values()), "config-invalid")
            allowed.append((entry["host"], entry["database"]))
        allowlist = frozenset(allowed)
        require(len(allowlist) == len(entries), "config-invalid")
        for host, database in allowed:
            GovernmentDatabaseProfile(**{**profile, "host": host,
                                         "database": database}).validate(allowlist)
        selected = GovernmentDatabaseProfile(**profile)
        selected.validate(allowlist)
        return OperatorConfig(
            selected, allowlist, uuid_value(data["expected_tenant_id"]),
            uuid_value(data["expected_subscription_id"]),
        )
    except Exception:
        raise InitializationError("config-invalid") from None


@dataclass(frozen=True, repr=False)
class ConfigSnapshot:
    raw_hash: str
    config: Any
    data: dict


def load_initialization_config_snapshot(path: str) -> ConfigSnapshot:
    require(type(path) is str and path.startswith(ROOT + "/.local/"),
            "config-invalid")
    raw = read_snapshot(path, TEXT_LIMIT)
    data = strict_json(raw, TEXT_LIMIT)
    return ConfigSnapshot(sha256(raw), parse_config(data), data)


@dataclass(frozen=True, repr=False)
class Snapshots:
    config: ConfigSnapshot
    read_permit: dict
    ddl_permit: dict | None
    pins: dict
    slices: tuple[bytes, ...]


def load_snapshots(request: dict, now: datetime) -> Snapshots:
    """Worker-only. Exactly one secure read per input; execution never reopens."""
    config = load_initialization_config_snapshot(request["config"])
    read_raw = read_snapshot(request["read_permit"], TEXT_LIMIT)
    read = validate_permit(strict_json(read_raw, TEXT_LIMIT), "read", now)
    ddl_raw = None
    ddl = None
    if request["mode"] == "initialize":
        ddl_raw = read_snapshot(request["ddl_permit"], TEXT_LIMIT)
        ddl = validate_permit(strict_json(ddl_raw, TEXT_LIMIT), "initialize", now)
    raw = tuple(read_snapshot(ROOT + "/migrations/" + name,
                              1024**2 if name.endswith(".sql") else ENVELOPE_LIMIT,
                              private=False) for name in ARTIFACT_NAMES)
    expected = (SOURCE_SHA256, SOURCE_MANIFEST_SHA256,
                CANDIDATE_SHA256, CANDIDATE_MANIFEST_SHA256)
    require(tuple(map(sha256, raw)) == expected, "artifact-invalid")
    from sql_migrations import check_artifact
    check_artifact(sql_bytes=raw[0], manifest_bytes=raw[1])
    old = b"CREATE SCHEMA ontology_i2;\nGO\n"
    require(raw[0].count(old) == 1 and raw[0].replace(
        old, b"CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;\n"
    ) == raw[2], "artifact-invalid")
    manifest = strict_json(raw[3], ENVELOPE_LIMIT)
    require(canonical(manifest, ENVELOPE_LIMIT) == raw[3], "artifact-invalid")
    statements = manifest["statements"]
    require(type(statements) is list and len(statements) == 38, "artifact-invalid")
    slices = []
    end = 0
    for ordinal, statement in enumerate(statements, 1):
        exact(statement, {"ordinal", "kind", "object", "byte_offset",
                          "byte_length", "sha256"})
        offset, length = statement["byte_offset"], statement["byte_length"]
        require(type(statement["ordinal"]) is int and statement["ordinal"] == ordinal and
                type(offset) is int and type(length) is int and offset >= end and
                length > 0 and offset + length <= len(raw[2]), "artifact-invalid")
        part = raw[2][offset:offset + length]
        require(part.endswith(b";") and part.startswith((b"CREATE ", b"ALTER ")) and
                sha256(part) == statement["sha256"], "artifact-invalid")
        part.decode("utf-8", errors="strict")
        slices.append(part)
        end = offset + length
    hashes = dict(zip(ARTIFACT_NAMES, expected, strict=True))
    pins = {"artifacts": hashes, "config_sha256": config.raw_hash,
            "read_permit_sha256": sha256(read_raw),
            "ddl_permit_sha256": sha256(ddl_raw) if ddl_raw is not None else None,
            "statement_map_sha256": sha256(canonical(statements, ENVELOPE_LIMIT)),
            "query_set_sha256": QUERY_SET_SHA256}
    for permit in (read,) if ddl is None else (read, ddl):
        require(permit["config_sha256"] == config.raw_hash, "permit-invalid")
    if ddl:
        require(read["permit_id"] != ddl["permit_id"], "permit-invalid")
        for key in ("config_sha256", "operator_reference", "expected_user_oid",
                    "custody_reference", "query_set_sha256"):
            require(read[key] == ddl[key], "permit-invalid")
        for key, value in (
            ("read_permit_sha256", pins["read_permit_sha256"]),
            ("source_sql_sha256", expected[0]), ("source_manifest_sha256", expected[1]),
            ("candidate_sql_sha256", expected[2]), ("candidate_manifest_sha256", expected[3]),
            ("statement_map_sha256", pins["statement_map_sha256"]),
        ):
            require(ddl[key] == value, "permit-invalid")
    return Snapshots(config, read, ddl, pins, tuple(slices))


AUTHORIZATION_FIELDS = {
    "permit_id", "permit_sha256", "approval_reference", "operator_reference",
    "custody_reference", "not_before_utc", "expires_utc", "schema_change_window_reference",
}


def authorization_record(permit: dict, raw_hash: str) -> dict:
    """Private receipt projection only; never included in the shared summary."""
    return {
        "permit_id": permit["permit_id"], "permit_sha256": raw_hash,
        "approval_reference": permit["approval_reference"],
        "operator_reference": permit["operator_reference"],
        "custody_reference": permit["custody_reference"],
        "not_before_utc": permit["not_before_utc"], "expires_utc": permit["expires_utc"],
        "schema_change_window_reference": permit.get("schema_change_window_reference"),
    }


def validate_authorization_record(value: dict, label: str, pins: dict) -> dict:
    exact(value, AUTHORIZATION_FIELDS)
    uuid_value(value["permit_id"], v4=True)
    digest = value["permit_sha256"]
    require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest) is not None
            and digest == pins[label + "_permit_sha256"], "permit-invalid")
    for key in ("approval_reference", "operator_reference", "custody_reference"):
        require(type(value[key]) is str and re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value[key], re.ASCII
        ) is not None, "permit-invalid")
    window = value["schema_change_window_reference"]
    require((label == "read" and window is None) or
            (label == "ddl" and type(window) is str and re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", window, re.ASCII
            ) is not None), "permit-invalid")
    require(0 < (utc_value(value["expires_utc"]) -
                 utc_value(value["not_before_utc"])).total_seconds() <= 3600,
            "permit-invalid")
    return value


class AdmissionState:
    """Online eligibility/sanity only. Full semantic reconciliation is offline."""

    def __init__(self):
        self.owner = None
        self.schema = None

    def check(self, operation: str, envelope: dict, *, after_ddl: bool) -> None:
        query = QUERIES[operation]
        exact(envelope, {"columns", "rows", "diagnostics"})
        require(envelope["diagnostics"] == [] and
                envelope["columns"] == [n for n, _ in query.columns], "result-invalid")
        rows = envelope["rows"]
        require(type(rows) is list and len(rows) <= (1 if query.scalar else 512)
                and (not query.scalar or len(rows) == 1), "result-invalid")
        for row in rows:
            require(type(row) is list and len(row) == len(query.columns), "result-invalid")
            for value, (_, kind) in zip(row, query.columns, strict=True):
                valid = value is None
                if kind == -7:
                    valid |= type(value) is bool
                elif kind in (-6, 5, 4, -5):
                    valid |= type(value) is int and -(2**63) <= value < 2**63
                else:
                    valid |= type(value) is str and len(value.encode("utf-8")) <= TEXT_LIMIT
                require(bool(valid), "result-invalid")
        code = "verification-failed" if after_ddl else "eligibility-denied"
        if operation == "Q1":
            require(all(type(v) is int and v == 1 for v in rows[0][:4]) and
                    type(rows[0][4]) is int and rows[0][4] > 0, code)
            require(self.owner is None or self.owner == rows[0][4], code)
            self.owner = rows[0][4]
        elif operation == "Q14":
            require(rows == [[0, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0]], code)
        elif operation == "Q4":
            require(rows == [], code)
        elif operation in ("Q2", "Q3", "Q5") and not after_ddl:
            require(rows == [], code)
        elif operation == "Q2" and after_ddl:
            require(len(rows) == 1 and rows[0][1:] == [self.owner, 1], code)
            self.schema = rows[0][0]
        elif operation == "Q3" and after_ddl:
            require(len(rows) == 155 and all(r[1] == self.schema and r[4] is False
                                            for r in rows), code)
        elif operation == "Q5" and after_ddl:
            require(len(rows) == 155 and
                    {r[2] for r in rows if r[3] in ("U", "U ")} == set(TABLES), code)
            for kind, count in (("U", 29), ("PK", 29), ("UQ", 7), ("C", 37), ("F", 53)):
                # SQL CHAR(2) may include its significant trailing space for U/C/F.
                require(sum(r[3].rstrip(" ") == kind for r in rows) == count, code)
        elif operation == "Q12a" or operation.startswith("Q13:"):
            require(rows == [[0]] and type(rows[0][0]) is int, code)


def validate_envelope(raw: bytes, operation: str) -> dict:
    require(operation in QUERIES)
    envelope = strict_json(raw, ENVELOPE_LIMIT)
    exact(envelope, {"columns", "rows", "diagnostics"})
    require(type(envelope["columns"]) is list and type(envelope["rows"]) is list
            and envelope["diagnostics"] == [], "result-invalid")
    require(canonical(envelope, ENVELOPE_LIMIT) == raw, "result-invalid")
    # AdmissionState performs projection, shape and scalar-type checks.
    return envelope


def custody_role(channel: Channel) -> None:
    """Only this process owns custody descriptors. No token reaches this role."""
    import fcntl
    import ctypes

    start = channel.control(time.monotonic() + 20)
    exact(start, {"type", "directory", "attempt", "pins", "mode", "started_utc"})
    require(start["type"] == "open" and start["mode"] in SEQUENCES)
    uuid_value(start["attempt"], v4=True)
    utc_value(start["started_utc"])
    root = secure_open(start["directory"], directory=True)
    lock = attempt = -1
    total = 0
    try:
        # Linux fstatfs: reject anything except a small explicit local-disk list.
        # Oversized aligned storage avoids depending on architecture struct tail.
        libc = ctypes.CDLL(None, use_errno=True)
        libc.fstatfs.argtypes = [ctypes.c_int, ctypes.c_void_p]
        libc.fstatfs.restype = ctypes.c_int
        buffer = (ctypes.c_long * 64)()
        require(libc.fstatfs(root, buffer) == 0 and buffer[0] in {
            0xEF53, 0x58465342, 0x9123683E, 0x2FC12FC1,
        }, "custody-failed")  # ext*, XFS, btrfs, ZFS; not FUSE/network/tmpfs.
        flags = os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
        lock = os.open(".operator-initialization.lock", flags, 0o600, dir_fd=root)
        lock_info = os.fstat(lock)
        require(stat.S_ISREG(lock_info.st_mode) and lock_info.st_uid == os.geteuid()
                and lock_info.st_mode & 0o077 == 0 and lock_info.st_nlink == 1,
                "custody-failed")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.mkdir(start["attempt"], 0o700, dir_fd=root)
        attempt = os.open(start["attempt"], os.O_RDONLY | os.O_DIRECTORY |
                          os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=root)

        def write(directory: int, name: str, raw: bytes) -> None:
            nonlocal total
            require(0 < len(raw) <= PRIVATE_LIMIT - total, "custody-failed")
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=directory)
            try:
                offset = 0
                while offset < len(raw):
                    written = os.write(fd, memoryview(raw)[offset:offset + 8192])
                    require(written > 0, "custody-failed")
                    offset += written
                os.fsync(fd)
                total += len(raw)
            finally:
                os.close(fd)
            os.fsync(directory)

        observed_startup = utc_text(channel.runtime.utc())
        write(attempt, "pins.json", canonical({**start, "observed_utc": observed_startup}))
        os.fsync(root)
        channel.send_control({"ack": "open"}, time.monotonic() + 2)
        expected_consumptions = ("read", "ddl") if start["mode"] == "initialize" else ("read",)
        authorizations = {}
        for label in expected_consumptions:
            message = channel.control(time.monotonic() + 60)
            exact(message, {"type", "permit_id", "label", "authorization"})
            require(message["type"] == "consume" and message["label"] == label)
            uuid_value(message["permit_id"], v4=True)
            authorization = validate_authorization_record(
                message["authorization"], label, start["pins"])
            require(authorization["permit_id"] == message["permit_id"], "permit-invalid")
            record = {
                "attempt": start["attempt"], "label": label, **authorization,
                "observed_utc": utc_text(channel.runtime.utc()),
            }
            try:
                write(root, "consumed-" + message["permit_id"] + ".json", canonical(record))
            except FileExistsError:
                raise InitializationError("permit-consumed") from None
            authorizations[label] = record
            channel.send_control({"ack": label}, time.monotonic() + 2)
        # Lock held for the attempt. Nonblocking acquisition makes concurrency fail closed.
        sequence = SEQUENCES[start["mode"]]
        next_index = 0
        pending = False
        while True:
            message = channel.control(time.monotonic() + 1860)
            if message.get("type") == "final":
                exact(message, {"type", "result"} |
                      ({"diagnostic_context"} if "diagnostic_context" in message else set()))
                require(type(message["result"]) is dict and
                        "diagnostic_context" not in message["result"])
                context = {}
                if "diagnostic_context" in message:
                    context["diagnostic_context"] = validate_diagnostic_context(
                        message["diagnostic_context"])
                # Extend the EXISTING private terminal receipt, not the public
                # OperatorResult or a new qualification/evidence layer.
                private_receipt = {
                    **message["result"], "authorizations": authorizations,
                    "started_utc": start["started_utc"],
                    "observed_startup_utc": observed_startup,
                    "observed_final_utc": utc_text(channel.runtime.utc()),
                    **context,
                }
                write(attempt, "final.json", canonical(private_receipt, ENVELOPE_LIMIT))
                channel.send_control({"ack": "final"}, time.monotonic() + 2)
                return
            exact(message, {"type", "index", "operation", "capture"})
            require(type(message["index"]) is int and message["index"] == next_index and
                    next_index < len(sequence) and message["operation"] == sequence[next_index])
            if message["type"] == "intent":
                require(not pending and message["capture"] is False)
                write(attempt, f"{next_index:03}-intent.json", canonical(message))
                pending = True
            elif message["type"] == "complete":
                require(pending and type(message["capture"]) is bool)
                if message["capture"]:
                    raw = channel.receive(time.monotonic() + 2, ENVELOPE_LIMIT)
                    validate_envelope(raw, sequence[next_index])
                    write(attempt, f"{next_index:03}-capture.json", raw)
                else:
                    write(attempt, f"{next_index:03}-complete.json", canonical(message))
                next_index += 1
                pending = False
            else:
                raise InitializationError("ipc-invalid")
            channel.send_control({"ack": message["type"], "index": message["index"]},
                                 time.monotonic() + 2)
    finally:
        for fd in (attempt, lock, root):
            if fd >= 0:
                os.close(fd)


def cli_role(channel: Channel) -> None:
    """Apply limits, then exec fixed Azure CLI argv (exec may reset dumpability).

    This role has a separate stdout pipe supplied by spawn_cli, not the framed
    role writer. RLIMIT_CORE is inherited across exec; nondumpability is not
    promised after exec, nor against privileged crash collectors.
    """
    message = channel.control(time.monotonic() + 2)
    exact(message, {"type", "kind", "subscription"})
    require(message["type"] == "cli" and message["kind"] in {"account", "token"})
    # Resolve only the standard root-owned installation, never PATH/user scripts.
    executable = os.path.realpath("/usr/bin/az")
    require(executable == "/usr/bin/az" or executable.startswith("/opt/az/"),
            "dependency-unavailable")
    fd = secure_open(executable, private=False)
    try:
        info = os.fstat(fd)
        require(info.st_uid == 0 and info.st_mode & 0o111 != 0, "dependency-unavailable")
    finally:
        os.close(fd)
    argv = [executable, "account"]
    if message["kind"] == "account":
        require(message["subscription"] is None)
        argv += ["show"]
    else:
        subscription = uuid_value(message["subscription"])
        argv += ["get-access-token", "--resource", "https://database.usgovcloudapi.net/",
                 "--subscription", subscription]
    argv += ["--output", "json", "--only-show-errors"]
    # stdout is the designated private inherited pipe, not logs or a terminal.
    os.dup2(channel.write_fd, 1)
    channel.close()
    os.execve(executable, argv, child_environment())


def terminate_group(child: Child, runtime: Runtime, deadline: float, *,
                    term_grace: float = 0.0) -> bool:
    """No blocking wait/join; group death is observed, not inferred from leader."""
    try:
        os.killpg(child.process.pid, signal.SIGTERM if term_grace else signal.SIGKILL)
    except ProcessLookupError:
        pass
    term_end = min(deadline, runtime.clock() + term_grace)
    while True:
        child.process.poll()
        try:
            os.killpg(child.process.pid, 0)
            alive = True
        except ProcessLookupError:
            alive = False
        if not alive and child.process.poll() is not None:
            return True
        now = runtime.clock()
        if now >= deadline:
            return False
        if term_grace and now >= term_end:
            try:
                os.killpg(child.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            term_grace = 0
        select.select([], [], [], min(0.01, deadline - now))


def collect_cli(child: Child, runtime: Runtime, deadline: float) -> bytes:
    """Raw stdout only for CLI; bound before append, never drain descendants."""
    raw = bytearray()
    while True:
        remaining = deadline - runtime.clock()
        require(remaining > 0, "timeout")
        ready, _, _ = select.select([child.channel.read_fd], [], [], remaining)
        require(bool(ready), "timeout")
        try:
            chunk = os.read(child.channel.read_fd, min(8192, ENVELOPE_LIMIT + 1 - len(raw)))
        except BlockingIOError:
            continue
        if not chunk:
            break
        require(len(chunk) <= ENVELOPE_LIMIT - len(raw), "token-unavailable")
        raw.extend(chunk)
    # EOF alone is not successful CLI exit or proof descendants terminated.
    while child.process.poll() is None:
        require(runtime.clock() < deadline, "timeout")
        select.select([], [], [], min(0.01, deadline - runtime.clock()))
    require(child.process.returncode == 0, "identity-context-denied")
    return bytes(raw)


def run_cli(kind: str, subscription: str | None, runtime: Runtime,
            overall_deadline: float) -> bytes:
    started = runtime.clock()
    require(started + 10 <= overall_deadline, "timeout")
    child = runtime.spawn("cli")
    execution_end = min(overall_deadline, started + 8)
    try:
        child.channel.send_control({"type": "cli", "kind": kind,
                                    "subscription": subscription}, execution_end)
        raw = collect_cli(child, runtime, execution_end)
        return raw
    finally:
        # Never let subprocess context-manager __exit__ introduce a blocking wait.
        cleanup_started = runtime.clock()
        try:
            require(terminate_group(child, runtime, min(overall_deadline, started + 10,
                                                       cleanup_started + 2),
                                    term_grace=0.5), "closure-unconfirmed")
        finally:
            child.channel.close()


def validate_token(token: Any, config: Any, permit: dict, now: datetime,
                   minimum_seconds: float) -> str:
    """Unsigned claim inspection is admission, not bearer authentication."""
    require(type(token) is str and 1 <= len(token) <= 32768 and
            re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",
                         token, re.ASCII) is not None, "token-unavailable")
    try:
        encoded = token.split(".")[1]
        claims = strict_json(base64.urlsafe_b64decode(
            encoded + "=" * (-len(encoded) % 4)), 32768)
        tenant = config.expected_tenant_id
        require(uuid_value(claims.get("tid")) == tenant and
                uuid_value(claims.get("oid")) == permit["expected_user_oid"] and
                claims.get("aud") in {"https://database.usgovcloudapi.net/",
                                      "https://database.usgovcloudapi.net"} and
                claims.get("iss") in {
                    f"https://sts.windows.net/{tenant}/",
                    f"https://login.microsoftonline.us/{tenant}/v2.0",
                } and claims.get("idtyp") != "app", "token-unavailable")
        require(type(claims.get("exp")) is int and
                claims["exp"] > now.timestamp() + minimum_seconds and
                type(claims.get("nbf")) is int and claims["nbf"] <= now.timestamp(),
                "token-unavailable")
    except InitializationError:
        raise InitializationError("token-unavailable") from None
    except Exception:
        raise InitializationError("token-unavailable") from None
    return token


def acquire_token(config: Any, permit: dict, runtime: Runtime, deadline: float,
                  minimum_seconds: float) -> str:
    account = strict_json(run_cli("account", None, runtime, deadline), ENVELOPE_LIMIT)
    require(account.get("environmentName") == "AzureUSGovernment" and
            account.get("tenantId") == config.expected_tenant_id and
            account.get("id") == config.expected_subscription_id and
            type(account.get("user")) is dict and
            account["user"].get("type") == "user", "identity-context-denied")
    response = strict_json(run_cli("token", config.expected_subscription_id,
                                  runtime, deadline), ENVELOPE_LIMIT)
    require(response.get("tenant") == config.expected_tenant_id and
            response.get("subscription") == config.expected_subscription_id and
            response.get("tokenType") == "Bearer", "token-unavailable")
    return validate_token(response.get("accessToken"), config, permit, runtime.utc(),
                          minimum_seconds)


class Budget:
    def __init__(self, runtime: Runtime, started: float, permits: tuple[dict, ...],
                 *, started_utc: datetime | None = None):
        self.runtime = runtime
        self.overall = started + 1860
        self.connected: float | None = None
        now, utc = ((runtime.clock(), runtime.utc()) if started_utc is None else
                    (started, started_utc))
        self.windows = tuple((utc_value(p["not_before_utc"]), utc_value(p["expires_utc"]))
                             for p in permits)
        self.expiries = tuple(now + (end - utc).total_seconds() for _, end in self.windows)

    def end(self) -> float:
        return min(self.overall, *(self.expiries),
                   self.connected if self.connected is not None else self.overall)

    def check(self, remaining: int, *, connecting: bool = False) -> None:
        utc = self.runtime.utc()
        require(all(start <= utc < end for start, end in self.windows), "permit-expired")
        reserve = 15 * remaining + 4 + 3 + (16 if connecting else 0)
        require(self.runtime.clock() + reserve <= self.end(), "timeout")


def run_initialization(
    *, enabled: bool = False, mode: Literal["read", "initialize"] = "read",
    config_path: str | None = None, read_permit_path: str | None = None,
    ddl_permit_path: str | None = None, custody_directory: str | None = None,
    runtime: Runtime | None = None,
) -> OperatorResult:
    """Explicit default-off entry, not an application runtime endpoint.

    Dependency loading (module import) and supervisor protection setup are
    untimed precredential prerequisites. Only then does the 1,860-second attempt
    clock start. No config, permit, artifact, custody, CLI or ODBC work precedes
    that clock. Worker-side filesystem/native work remains independently timed.
    """
    if enabled is not True:
        return OperatorResult(mode=mode if type(mode) is str and mode in SEQUENCES else "read",
                              code="disabled")
    runtime = runtime if runtime is not None else Runtime()
    try:
        # This can load ctypes/libc: establish it BEFORE timed supervision.
        runtime.protect()
    except (KeyboardInterrupt, SystemExit, CancelledError, FutureCancelledError):
        return OperatorResult(mode=mode if type(mode) is str and mode in SEQUENCES else "read",
                              code="cancelled")
    except BaseException as exc:
        return OperatorResult(
            mode=mode if type(mode) is str and mode in SEQUENCES else "read",
            code=exc.code if isinstance(exc, InitializationError) else "protection-failed",
        )
    started = runtime.clock()
    started_utc = runtime.utc()
    bootstrap_end = started + 60
    worker = writer = None
    budget = None
    attempt = None
    pins: dict = {}
    read = ddl = None
    prefix = 0
    inflight = None
    outstanding = False
    connected = False
    closed = True
    complete = False
    code = None
    diagnostic_context = None
    writer_ready = False
    sequence = ()
    try:
        require(type(mode) is str and mode in SEQUENCES, "request-invalid")
        paths = (config_path, read_permit_path, custody_directory)
        require(all(type(p) is str and p.startswith("/") and len(p) <= 1024 for p in paths),
                "request-invalid")
        require((mode == "read" and ddl_permit_path is None) or
                (mode == "initialize" and type(ddl_permit_path) is str and
                 ddl_permit_path.startswith("/") and len(ddl_permit_path) <= 1024),
                "request-invalid")
        worker = runtime.spawn("worker")
        snapshot_end = min(bootstrap_end, runtime.clock() + 20)
        worker.channel.send_control({
            "type": "snapshot", "mode": mode, "config": config_path,
            "read_permit": read_permit_path, "ddl_permit": ddl_permit_path,
        }, snapshot_end)
        messages = []
        for expected in ("config", "read", "ddl", "pins"):
            message = worker.channel.control(snapshot_end)
            exact(message, {"type", "value"})
            require(message["type"] == expected)
            messages.append(message["value"])
        config_data, read, ddl, pins = messages
        config = parse_config(config_data)
        validate_permit(read, "read", runtime.utc())
        require((mode == "read" and ddl is None) or
                (mode == "initialize" and type(ddl) is dict))
        if ddl is not None:
            validate_permit(ddl, "initialize", runtime.utc())
            for key in ("config_sha256", "operator_reference", "expected_user_oid",
                        "custody_reference", "query_set_sha256"):
                require(read[key] == ddl[key], "permit-invalid")
        exact(pins, {"artifacts", "config_sha256", "read_permit_sha256", "ddl_permit_sha256",
                     "statement_map_sha256", "query_set_sha256"})
        for label in ("read", "ddl"):
            digest = pins[label + "_permit_sha256"]
            if label == "ddl" and ddl is None:
                require(digest is None, "permit-invalid")
            else:
                require(type(digest) is str and
                        re.fullmatch("[0-9a-f]{64}", digest) is not None, "permit-invalid")
        require(pins["artifacts"] == dict(zip(ARTIFACT_NAMES, (
            SOURCE_SHA256, SOURCE_MANIFEST_SHA256, CANDIDATE_SHA256,
            CANDIDATE_MANIFEST_SHA256), strict=True)) and
            pins["query_set_sha256"] == QUERY_SET_SHA256 and
            pins["config_sha256"] == read["config_sha256"], "artifact-invalid")
        if ddl:
            require(ddl["read_permit_sha256"] == pins["read_permit_sha256"] and
                    ddl["statement_map_sha256"] == pins["statement_map_sha256"],
                    "permit-invalid")
        sequence = SEQUENCES[mode]
        permits = (read,) if ddl is None else (read, ddl)
        budget = Budget(runtime, started, permits, started_utc=started_utc)
        budget.check(len(sequence), connecting=True)
        attempt = str(uuid4())
        writer = runtime.spawn("custody")
        end = min(bootstrap_end, budget.end(), runtime.clock() + 2)
        writer.channel.send_control({"type": "open", "directory": custody_directory,
                                     "attempt": attempt, "pins": pins, "mode": mode,
                                     "started_utc": utc_text(started_utc)}, end)
        require(control_matches(writer.channel.control(end), {"ack": "open"}))
        for label, permit in (("read", read), ("ddl", ddl)):
            if permit is None:
                continue
            end = min(bootstrap_end, budget.end(), runtime.clock() + 2)
            writer.channel.send_control({"type": "consume", "permit_id": permit["permit_id"],
                                         "label": label, "authorization": authorization_record(
                                             permit, pins[label + "_permit_sha256"])}, end)
            require(control_matches(writer.channel.control(end), {"ack": label}))
        writer_ready = True
        # ABI checks occur without a token and without loading a driver.
        end = min(bootstrap_end, budget.end(), runtime.clock() + 10)
        worker.channel.send_control({"type": "abi"}, end)
        require(control_matches(worker.channel.control(end), {"type": "abi-verified"}))
        budget.check(len(sequence), connecting=True)
        token = acquire_token(config, read, runtime, min(bootstrap_end, budget.end()),
                              16 + 15 * len(sequence) + 7)
        # Token chunks fit separate 4096-byte control frames. Never argv/files.
        end = min(bootstrap_end, budget.end())
        worker.channel.send_control({"type": "token", "length": len(token),
                                     "sha256": sha256(token.encode("ascii"))}, end)
        for index in range(0, len(token), 3072):
            worker.channel.send_control({"type": "token-part", "offset": index,
                                         "value": token[index:index + 3072]}, end)
        token = None
        require(control_matches(worker.channel.control(end), {"type": "token-admitted"}))
        require(runtime.clock() <= bootstrap_end, "timeout")
        budget.connected = runtime.clock() + 1800
        budget.check(len(sequence), connecting=True)
        end = min(budget.end(), runtime.clock() + 15)
        connected, closed = True, False  # connect may itself become uncertain
        worker.channel.send_control({"type": "connect"}, end)
        require(control_matches(worker.channel.control(end), {"type": "connected"}))
        state = AdmissionState()
        for index, operation in enumerate(sequence):
            budget.check(len(sequence) - index)
            end = min(budget.end(), runtime.clock() + 2)
            intent = {"type": "intent", "index": index,
                      "operation": operation, "capture": False}
            writer.channel.send_control(intent, end)
            require(control_matches(writer.channel.control(end),
                                    {"ack": "intent", "index": index}))
            # Acknowledgement time is charged, not reset, by the new reserve check.
            budget.check(len(sequence) - index)
            execution_end = min(budget.end(), runtime.clock() + 10)
            inflight = int(operation[1:]) if operation.startswith("D") else None
            outstanding = True
            worker.channel.send_control({"type": "execute", "index": index,
                                         "operation": operation}, execution_end)
            response = worker.channel.control(execution_end)
            expected_response = {
                "type": "completed", "index": index, "operation": operation,
                "capture": operation in QUERIES,
            }
            admission_error = response.get("admission_error")
            if "admission_error" in response:
                require(operation in QUERIES and type(admission_error) is str
                        and admission_error in ADMISSION_CODES)
                expected_response["admission_error"] = admission_error
            require(control_matches(response, expected_response))
            raw = None
            if operation in QUERIES:
                raw = worker.channel.receive(execution_end, ENVELOPE_LIMIT)
            outstanding = False
            if inflight is not None:
                prefix = inflight
                inflight = None
            local_started = runtime.clock()
            envelope = validate_envelope(raw, operation) if raw is not None else None
            validation_seconds = runtime.clock() - local_started
            require(validation_seconds <= 1, "timeout")
            end = min(budget.end(), runtime.clock() + 2)
            writer.channel.send_control({"type": "complete", "index": index,
                                         "operation": operation, "capture": raw is not None}, end)
            if raw is not None:
                writer.channel.send(raw, end, ENVELOPE_LIMIT)
            require(control_matches(writer.channel.control(end),
                                    {"ack": "complete", "index": index}))
            # Preserve rejected evidence without making custody acknowledgment admission.
            if envelope is not None:
                local_started = runtime.clock()
                state.check(operation, envelope, after_ddl=prefix > 0)
                require(validation_seconds + runtime.clock() - local_started <= 1, "timeout")
            if admission_error is not None:
                raise InitializationError(admission_error)
        complete = True
    except (KeyboardInterrupt, SystemExit, CancelledError, FutureCancelledError):
        code = "cancelled"
    except InitializationError as exc:
        code = exc.code
        diagnostic_context = exc.diagnostic_context
    except BaseException:
        code = "internal-failed"
    finally:
        # Cleanup reserves remain available even after permit expiry. No SQL dispatch.
        if worker is not None:
            cleanup_start = runtime.clock()
            cleanup_end = min(started + 1860,
                              budget.connected if budget and budget.connected else started + 1860,
                              cleanup_start + 4)
            try:
                if connected:
                    if outstanding:
                        worker.channel.send_control({"type": "cancel"},
                                                    min(cleanup_end, cleanup_start + 1))
                    close_end = min(cleanup_end, cleanup_start + (3 if outstanding else 2))
                    worker.channel.send_control({"type": "close"}, close_end)
                    while runtime.clock() < close_end:
                        message = worker.channel.control(close_end)
                        if message == {"type": "closed"}:
                            closed = True
                            break
                        # Only an outstanding completion/cancel notification may precede close.
                        require(outstanding and message.get("type") in {"completed", "cancelled"})
                        if message.get("capture") is True:
                            worker.channel.receive(close_end, ENVELOPE_LIMIT)
                if not connected:
                    closed = True  # no driver connection has been authorized
            except BaseException as exc:
                if (diagnostic_context is None and isinstance(exc, InitializationError)
                        and exc.diagnostic_context is not None):
                    diagnostic_context = exc.diagnostic_context
                if connected:
                    closed = False
            try:
                death = terminate_group(worker, runtime, cleanup_end)
                closed = closed and death
            except BaseException:
                closed = False
            try:
                worker.channel.close()
            except BaseException:
                closed = False
        if inflight is not None or not closed or code == "closure-unconfirmed":
            disposition = "UNKNOWN"
            code = code or "closure-unconfirmed"
        elif mode == "initialize" and prefix == 38:
            disposition = "CREATED_UNVERIFIED"
        elif prefix:
            disposition = "CONFIRMED_DDL_PREFIX"
        elif complete and mode == "read":
            disposition = "READ_CHECKS_PASSED"
        else:
            disposition = "BLOCKED_BEFORE_DDL"
        final_end = min(started + 1860, runtime.clock() + 3,
                        budget.connected if budget and budget.connected else started + 1860)
        result = OperatorResult(
            mode=mode if type(mode) is str and mode in SEQUENCES else "read",
            disposition=disposition,
            code=code, attempt_id=attempt, confirmed_prefix=prefix,
            inflight_ordinal=inflight, closure_confirmed=closed, capture_complete=complete,
            artifact_hashes=pins.get("artifacts", {}),
            custody_reference=read.get("custody_reference") if type(read) is dict else None,
        )
        if writer is not None:
            receipt_ok = False
            if writer_ready:
                try:
                    end = min(final_end - 1, runtime.clock() + 2)
                    final_message = {
                        "type": "final",
                        "result": strict_json(result.to_json().encode(), ENVELOPE_LIMIT),
                    }
                    if diagnostic_context is not None:
                        final_message["diagnostic_context"] = validate_diagnostic_context(
                            diagnostic_context)
                    writer.channel.send_control(final_message, end)
                    receipt_ok = control_matches(writer.channel.control(end), {"ack": "final"})
                except BaseException:
                    pass
            try:
                writer_dead = terminate_group(writer, runtime,
                                              min(final_end, runtime.clock() + 1))
            except BaseException:
                writer_dead = False
            try:
                writer.channel.close()
            except BaseException:
                writer_dead = False
            if not receipt_ok or not writer_dead:
                result = replace(
                    result, code=code or "custody-failed", capture_complete=False,
                    disposition=("UNKNOWN" if inflight is not None or not closed or
                                 not writer_dead or code == "closure-unconfirmed" else
                                 "CREATED_UNVERIFIED" if prefix == 38 else
                                 "CONFIRMED_DDL_PREFIX" if prefix else "BLOCKED_BEFORE_DDL"),
                )
    return result


def role_main() -> int:
    """Private executable entry, using inherited descriptors, never CLI secrets."""
    channel = None
    try:
        require(len(sys.argv) == 4)
        role = sys.argv[1]
        require(role in {"worker", "custody", "cli"})
        read_fd, write_fd = int(sys.argv[2]), int(sys.argv[3])
        require(read_fd >= 3 and write_fd >= 3 and read_fd != write_fd)
        os.umask(0o077)
        set_role_limits(role)
        channel = Channel(read_fd, write_fd, Runtime())
        if role == "worker":
            from adapters.operator_initialization_odbc import worker_role
            worker_role(channel)
        elif role == "custody":
            custody_role(channel)
        else:
            cli_role(channel)
        return 0
    except BaseException as exc:
        if channel is not None and sys.argv[1] != "cli":
            try:
                channel.send_control(error_control(exc), time.monotonic() + 0.2)
            except BaseException:
                pass
        return 1


if __name__ == "__main__":
    # -I drops sibling imports. Add ONLY the fixed repository ontology directory.
    sys.path.insert(0, ROOT)
    # Canonical import identity avoids two independent exception/class registries.
    from adapters.operator_initialization import role_main as _role_main
    raise SystemExit(_role_main())
