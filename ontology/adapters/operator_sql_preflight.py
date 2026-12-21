"""Bounded operator connectivity/metadata only, not OBO or emptiness qualification.

No import-time I/O or driver/identity imports. ``run_preflight`` is default off.
Injected runners receive an argv tuple and return captured JSON bytes; injected
connectors receive a validated profile and token and return a DB-API connection.
They must honor the same timeouts and must not log their arguments.
"""

from asyncio import CancelledError
from concurrent.futures import CancelledError as FutureCancelledError
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import selectors
import stat
import struct
import subprocess
import time
from typing import Any, Callable, Literal, TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from adapters.sql_profile import GovernmentDatabaseProfile


ErrorCode = Literal[
    "disabled", "config-invalid", "profile-denied", "dependency-unavailable",
    "identity-context-denied", "token-unavailable", "connect-failed",
    "target-mismatch", "probe-failed", "result-invalid", "timeout",
    "cancelled", "cleanup-failed",
]
ERROR_CODES = frozenset(ErrorCode.__args__)
CAVEATS = (
    "Metadata visibility is permission-filtered.",
    "Probes are not an atomic snapshot.",
    "Operator connectivity/metadata only; not hosted OBO or emptiness qualification.",
)
PROBE_IDS = ("connectivity", "database-match", "metadata-summary")
RESOURCE = "https://database.usgovcloudapi.net/"
CONFIG_LIMIT = 16 * 1024
OUTPUT_LIMIT = 64 * 1024

CONNECTIVITY_SQL = "SELECT CAST(1 AS int) AS connected"
DATABASE_SQL = (
    "SELECT CAST(CASE WHEN DB_NAME() = ? THEN 1 ELSE 0 END AS int) AS database_matches"
)
METADATA_SQL = (
    "SELECT "
    "(SELECT COUNT_BIG(*) FROM sys.tables WHERE is_ms_shipped = 0) AS table_count, "
    "(SELECT COUNT_BIG(*) FROM sys.views WHERE is_ms_shipped = 0) AS view_count, "
    "(SELECT COUNT_BIG(*) FROM sys.procedures WHERE is_ms_shipped = 0) AS procedure_count, "
    "HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS view_definition"
)


class PreflightError(Exception):
    """Only a closed, non-sensitive code crosses this boundary."""

    def __init__(self, code: ErrorCode):
        self.code = code if code in ERROR_CODES else "result-invalid"
        super().__init__(self.code)


@dataclass(frozen=True, repr=False)
class OperatorConfig:
    profile: "GovernmentDatabaseProfile"
    allowlist: frozenset[tuple[str, str]]
    expected_tenant_id: str
    expected_subscription_id: str

    def __repr__(self) -> str:
        return "OperatorConfig(<protected>)"


SOURCE_ID = "saleslt-mirror"
SOURCE_DATABASE = "ingots"
SOURCE_HOST_SUFFIX = ".high-datawarehouse.fabric.microsoft.us"
SOURCE_SQL_SCOPE = "https://database.usgovcloudapi.net/.default"


@dataclass(frozen=True, repr=False)
class SourceDatabaseProfile:
    """Source-only endpoint settings; deliberately unrelated to target profiles."""

    host: str = field(repr=False)
    database: str = field(repr=False)
    source_id: str
    authority: str
    scope: str
    encrypt: bool
    trust_server_certificate: bool
    hostname_validation: bool

    def validate(self, allowlist: frozenset[tuple[str, str, str]]) -> None:
        _validate_source_profile(self, allowlist)


@dataclass(frozen=True, repr=False)
class SourceOperatorBinding:
    profile: SourceDatabaseProfile = field(repr=False)
    allowlist: frozenset[tuple[str, str, str]] = field(repr=False)
    expected_tenant_id: str = field(repr=False)
    expected_subscription_id: str = field(repr=False)

    def __repr__(self) -> str:
        return "SourceOperatorBinding(<protected>)"


class SourceBindingError(Exception):
    """Only fixed, non-sensitive source-binding codes cross this boundary."""

    def __init__(self, code: Literal[
        "SOURCE_ENDPOINT_BINDING_INVALID", "SOURCE_ENDPOINT_BINDING_ABSENT",
    ]):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class PreflightResult:
    success: bool
    code: ErrorCode | None
    completed_probes: tuple[str, ...] = ()
    connected: bool = False
    database_matches: bool = False
    table_count: int | None = None
    view_count: int | None = None
    procedure_count: int | None = None
    view_definition: bool | None = None
    caveats: tuple[str, ...] = field(default=CAVEATS, init=False)

    def to_json(self) -> str:
        # Construct only from admitted scalar values; never serialize config,
        # connector objects, exceptions, rows or captured identity responses.
        value = {
            "success": self.success, "code": self.code,
            "completed_probes": list(self.completed_probes),
            "connected": self.connected, "database_matches": self.database_matches,
            "table_count": self.table_count, "view_count": self.view_count,
            "procedure_count": self.procedure_count,
            "view_definition": self.view_definition, "caveats": list(CAVEATS),
        }
        encoded = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
        if len(encoded.encode("ascii")) > 4096:
            raise PreflightError("result-invalid")
        return encoded


def _require(condition: bool, code: ErrorCode) -> None:
    if not condition:
        raise PreflightError(code)


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _json(raw: bytes) -> dict[str, Any]:
    def reject_constant(value: str) -> None:
        raise ValueError

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                        parse_constant=reject_constant)
    if type(result) is not dict:
        raise ValueError
    return result


def _uuid(value: Any) -> str:
    if type(value) is not str or str(UUID(value)) != value:
        raise ValueError
    return value


def _source_host_valid(host: Any) -> bool:
    if type(host) is not str:
        return False
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    return re.fullmatch(
        label + re.escape(SOURCE_HOST_SUFFIX), host, flags=re.ASCII,
    ) is not None


def _validate_source_profile(
    profile: SourceDatabaseProfile,
    allowlist: frozenset[tuple[str, str, str]],
) -> None:
    if type(profile) is not SourceDatabaseProfile:
        raise ValueError
    if (type(allowlist) is not frozenset or len(allowlist) != 1
            or type(profile.host) is not str
            or type(profile.database) is not str
            or type(profile.source_id) is not str
            or type(profile.authority) is not str
            or type(profile.scope) is not str
            or type(profile.encrypt) is not bool
            or type(profile.trust_server_certificate) is not bool
            or type(profile.hostname_validation) is not bool):
        raise ValueError
    if (not _source_host_valid(profile.host)
            or profile.database != SOURCE_DATABASE
            or profile.source_id != SOURCE_ID):
        raise ValueError
    if profile.authority != "https://login.microsoftonline.us":
        raise ValueError
    if profile.scope != SOURCE_SQL_SCOPE:
        raise ValueError
    if (profile.encrypt is not True
            or profile.trust_server_certificate is not False
            or profile.hostname_validation is not True):
        raise ValueError
    for entry in allowlist:
        if (type(entry) is not tuple or len(entry) != 3
                or any(type(value) is not str for value in entry)
                or not _source_host_valid(entry[0])
                or entry[1] != SOURCE_DATABASE
                or entry[2] != SOURCE_ID):
            raise ValueError
    if (profile.host, profile.database, profile.source_id) not in allowlist:
        raise ValueError


def _read_config(path: str) -> bytes:
    """Walk relative to a pinned ontology directory; never follow config symlinks."""
    _require(os.name == "posix" and type(path) is str, "config-invalid")
    root = Path(__file__).absolute().parent.parent
    candidate = Path(os.path.abspath(path))
    try:
        parts = candidate.relative_to(root).parts
    except ValueError:
        raise PreflightError("config-invalid") from None
    _require(len(parts) >= 2 and parts[0] == ".local", "config-invalid")
    descriptors: list[int] = []
    try:
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        descriptors.append(os.open(root, directory_flags))
        for part in parts[:-1]:
            descriptors.append(os.open(part, directory_flags, dir_fd=descriptors[-1]))
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                     dir_fd=descriptors[-1])
        descriptors.append(fd)
        before = os.fstat(fd)
        _require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                 and before.st_mode & 0o077 == 0 and before.st_nlink == 1
                 and 0 < before.st_size <= CONFIG_LIMIT, "config-invalid")
        chunks = bytearray()
        while len(chunks) <= CONFIG_LIMIT:
            chunk = os.read(fd, CONFIG_LIMIT + 1 - len(chunks))
            if not chunk:
                break
            chunks.extend(chunk)
        after = os.fstat(fd)
        _require(len(chunks) <= CONFIG_LIMIT and
                 (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                 (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "config-invalid")
        return bytes(chunks)
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def load_config(path: str) -> OperatorConfig:
    """Read one <=16KiB owner-only JSON file under ignored ontology/.local/."""
    try:
        data = _json(_read_config(path))
        _require(set(data) == {
            "profile", "allowlist", "expected_tenant_id", "expected_subscription_id",
        }, "config-invalid")
        profile_data = data["profile"]
        string_fields = {"host", "database", "authority", "scope"}
        bool_fields = {"encrypt", "trust_server_certificate", "hostname_validation"}
        _require(type(profile_data) is dict and
                 set(profile_data) == string_fields | bool_fields, "config-invalid")
        _require(all(type(profile_data[key]) is str for key in string_fields)
                 and all(type(profile_data[key]) is bool for key in bool_fields),
                 "config-invalid")
        entries = data["allowlist"]
        _require(type(entries) is list and 1 <= len(entries) <= 8, "config-invalid")
        allowlist = set()
        for entry in entries:
            _require(type(entry) is dict and set(entry) == {"host", "database"}
                     and all(type(value) is str for value in entry.values()), "config-invalid")
            allowlist.add((entry["host"], entry["database"]))
        _require(len(allowlist) == len(entries), "config-invalid")
        tenant = _uuid(data["expected_tenant_id"])
        subscription = _uuid(data["expected_subscription_id"])
        # Only the existing profile validation/constants are reused, not I2 clients.
        from adapters.sql_profile import GovernmentDatabaseProfile

        profile = GovernmentDatabaseProfile(**profile_data)
        admitted = frozenset(allowlist)
        try:
            profile.validate(admitted)
            # Validate every allowlist entry, not only the selected target.
            for host, database in admitted:
                GovernmentDatabaseProfile(
                    **{**profile_data, "host": host, "database": database},
                ).validate(admitted)
        except Exception:
            raise PreflightError("profile-denied") from None
        return OperatorConfig(profile, admitted, tenant, subscription)
    except PreflightError:
        raise
    except Exception:
        raise PreflightError("config-invalid") from None


def load_source_config(path: str | None) -> SourceOperatorBinding:
    """Load a separately typed, owner-only source binding from ontology/.local."""
    if path is None:
        raise SourceBindingError("SOURCE_ENDPOINT_BINDING_ABSENT")
    try:
        data = _json(_read_config(path))
        allowlist_data = data.get("source_allowlist")
        if allowlist_data is None or allowlist_data == []:
            raise SourceBindingError("SOURCE_ENDPOINT_BINDING_ABSENT")
        _require(set(data) == {
            "source_profile", "source_allowlist",
            "expected_tenant_id", "expected_subscription_id",
        }, "config-invalid")
        profile_data = data["source_profile"]
        string_fields = {
            "host", "database", "source_id", "authority", "scope",
        }
        bool_fields = {
            "encrypt", "trust_server_certificate", "hostname_validation",
        }
        _require(type(profile_data) is dict
                 and set(profile_data) == string_fields | bool_fields
                 and all(type(profile_data[key]) is str for key in string_fields)
                 and all(type(profile_data[key]) is bool for key in bool_fields),
                 "config-invalid")
        _require(type(allowlist_data) is list and len(allowlist_data) == 1,
                 "config-invalid")
        allowed: set[tuple[str, str, str]] = set()
        for entry in allowlist_data:
            _require(type(entry) is dict and set(entry) == {
                "host", "database", "source_id",
            } and all(type(value) is str for value in entry.values()), "config-invalid")
            allowed.add((entry["host"], entry["database"], entry["source_id"]))
        _require(len(allowed) == len(allowlist_data), "config-invalid")
        profile = SourceDatabaseProfile(**profile_data)
        binding = SourceOperatorBinding(
            profile=profile,
            allowlist=frozenset(allowed),
            expected_tenant_id=_uuid(data["expected_tenant_id"]),
            expected_subscription_id=_uuid(data["expected_subscription_id"]),
        )
        profile.validate(binding.allowlist)
        return binding
    except SourceBindingError:
        raise
    except Exception:
        raise SourceBindingError("SOURCE_ENDPOINT_BINDING_INVALID") from None


def run_azure_cli(argv: tuple[str, ...]) -> bytes:
    """Capture bounded stdout in memory; discard stderr; no shell or file outputs."""
    process = subprocess.Popen(
        argv, shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 10
        output = bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                if not selector.select(remaining):
                    raise TimeoutError
                chunk = os.read(process.stdout.fileno(), min(8192, OUTPUT_LIMIT + 1 - len(output)))
                if not chunk:
                    selector.unregister(process.stdout)
                else:
                    output.extend(chunk)
                    if len(output) > OUTPUT_LIMIT:
                        raise ValueError
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        if process.wait(timeout=remaining) != 0:
            raise ValueError
        return bytes(output)
    finally:
        if process.poll() is None:
            process.kill()
        try:
            process.wait(timeout=10)
        finally:
            process.stdout.close()


def _identity(config: OperatorConfig, runner: Callable[[tuple[str, ...]], bytes]) -> str:
    stage: ErrorCode = "identity-context-denied"
    try:
        raw = runner(("az", "account", "show", "--output", "json", "--only-show-errors"))
        _require(type(raw) is bytes and len(raw) <= OUTPUT_LIMIT, stage)
        account = _json(raw)
        _require(account.get("environmentName") == "AzureUSGovernment"
                 and _uuid(account.get("tenantId")) == config.expected_tenant_id
                 and _uuid(account.get("id")) == config.expected_subscription_id
                 and type(account.get("user")) is dict
                 and account["user"].get("type") == "user", stage)
        stage = "token-unavailable"
        raw = runner((
            "az", "account", "get-access-token",
            "--resource", RESOURCE,
            "--subscription", config.expected_subscription_id,
            "--output", "json", "--only-show-errors",
        ))
        _require(type(raw) is bytes and len(raw) <= OUTPUT_LIMIT, stage)
        token_data = _json(raw)
        _require(_uuid(token_data.get("tenant")) == config.expected_tenant_id
                 and _uuid(token_data.get("subscription")) == config.expected_subscription_id
                 and token_data.get("tokenType") == "Bearer", stage)
        token = token_data.get("accessToken")
        _require(type(token) is str and 1 <= len(token) <= 32768
                 and re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token, re.ASCII) is not None, stage)
        return token
    except (KeyboardInterrupt, CancelledError, FutureCancelledError):
        raise PreflightError("cancelled") from None
    except (TimeoutError, subprocess.TimeoutExpired):
        raise PreflightError("timeout") from None
    except PreflightError:
        raise
    except Exception:
        raise PreflightError(stage) from None


def connect_odbc(profile: "GovernmentDatabaseProfile", token: str) -> Any:
    """Real optional Driver 18 connector, invoked only after explicit admission."""
    try:
        import pyodbc
    except (ImportError, OSError):
        raise PreflightError("dependency-unavailable") from None
    pyodbc.pooling = False
    try:
        available = "ODBC Driver 18 for SQL Server" in pyodbc.drivers()
    except Exception:
        raise PreflightError("dependency-unavailable") from None
    if not available:
        raise PreflightError("dependency-unavailable")
    encoded = token.encode("utf-16-le")
    access_token = struct.pack("<I", len(encoded)) + encoded
    connection_string = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{profile.host},1433;Database={profile.database};"
        "Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0;"
    )
    return pyodbc.connect(
        connection_string, attrs_before={1256: access_token},
        timeout=10, autocommit=True,
    )


def _row(cursor: Any, sql: str, parameters: tuple[Any, ...],
         columns: tuple[str, ...]) -> tuple[Any, ...]:
    cursor.execute(sql, parameters)
    description = cursor.description
    _require(description is not None and
             tuple(column[0] for column in description) == columns, "result-invalid")
    rows = cursor.fetchmany(2)
    _require(len(rows) == 1 and len(rows[0]) == len(columns), "result-invalid")
    row = tuple(rows[0])
    # ODBC builds can return either sentinel when no result sets remain.
    next_set = cursor.nextset()
    _require(next_set is None or next_set is False, "result-invalid")
    return row


def _failure(exc: BaseException, stage: ErrorCode) -> ErrorCode:
    if isinstance(exc, PreflightError):
        return exc.code
    if isinstance(exc, (KeyboardInterrupt, CancelledError, FutureCancelledError)):
        return "cancelled"
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
        return "timeout"
    # SQLSTATE only; never format or expose a driver diagnostic message.
    if isinstance(exc, Exception) and exc.args and exc.args[0] in ("HYT00", "HYT01"):
        return "timeout"
    return stage


def run_preflight(
    *, allow_operator_preflight: bool = False, config_path: str | None = None,
    cli_runner: Callable[[tuple[str, ...]], bytes] | None = None,
    connector: Callable[["GovernmentDatabaseProfile", str], Any] | None = None,
) -> PreflightResult:
    """Synchronous bounded CLI/library entry; no environment/default profile discovery."""
    if allow_operator_preflight is not True:
        return PreflightResult(False, "disabled")
    connection = cursor = None
    completed: list[str] = []
    values: dict[str, Any] = {}
    error: ErrorCode | None = None
    stage: ErrorCode = "config-invalid"
    try:
        _require(type(config_path) is str, "config-invalid")
        config = load_config(config_path)
        stage = "identity-context-denied"
        token = _identity(config, run_azure_cli if cli_runner is None else cli_runner)
        stage = "connect-failed"
        connection = (connect_odbc if connector is None else connector)(config.profile, token)
        token = None
        # pyodbc's connection timeout property is its statement/query timeout.
        connection.timeout = 5
        stage = "probe-failed"
        cursor = connection.cursor()
        row = _row(cursor, CONNECTIVITY_SQL, (), ("connected",))
        _require(type(row[0]) is int and row[0] == 1, "result-invalid")
        values["connected"] = True
        completed.append(PROBE_IDS[0])
        row = _row(cursor, DATABASE_SQL, (config.profile.database,), ("database_matches",))
        _require(type(row[0]) is int and row[0] in (0, 1), "result-invalid")
        _require(row[0] == 1, "target-mismatch")
        values["database_matches"] = True
        completed.append(PROBE_IDS[1])
        row = _row(cursor, METADATA_SQL, (), (
            "table_count", "view_count", "procedure_count", "view_definition",
        ))
        _require(all(type(value) is int and 0 <= value <= 2**63 - 1 for value in row[:3])
                 and (row[3] is None or type(row[3]) is int and row[3] in (0, 1)),
                 "result-invalid")
        values.update(table_count=row[0], view_count=row[1], procedure_count=row[2],
                      view_definition=None if row[3] is None else bool(row[3]))
        completed.append(PROBE_IDS[2])
    except BaseException as exc:
        error = _failure(exc, stage)
    finally:
        # Attempt both independently, including cancellation; never commit/rollback.
        for resource in (cursor, connection):
            if resource is not None:
                try:
                    resource.close()
                except BaseException:
                    if error is None:
                        error = "cleanup-failed"
    return PreflightResult(error is None, error, tuple(completed), **values)
