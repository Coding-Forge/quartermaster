"""Default-off operator bridge over the existing Government target connector.

Only the five source-catalog repository statements are admitted. No DDL,
publication/native adapter, source data connector, retries or hosted identity.
The existing optional sql-preflight extra supplies pyodbc; import is driver-free.
"""

from collections.abc import Callable
import math
from pathlib import Path
import time
from typing import Any
from uuid import UUID

from adapters.operator_sql_preflight import OperatorConfig, connect_odbc
from source_catalog_import import (
    _ARTIFACT_INSERT, _ARTIFACT_SELECT, _RECEIPT_BY_HASH,
    _RECEIPT_BY_REQUEST, _RECEIPT_INSERT,
)
from source_catalog_contract import SourceCatalogError, require


_ARTIFACT_FIELDS = (
    ("artifact_id", 128), ("artifact_version", 128),
    ("artifact_sha256", 64), ("canonical_bytes", 65536),
)
_RECEIPT_FIELDS = (
    ("request_id", 36), ("artifact_id", 128), ("artifact_version", 128),
    ("artifact_sha256", 64), ("imported_at", 32),
    ("operator_approval_ref", 256), ("receipt_bytes", 4096),
)
_READS = {
    _ARTIFACT_SELECT: (_ARTIFACT_FIELDS, 2),
    _RECEIPT_BY_REQUEST: (_RECEIPT_FIELDS, 1),
    _RECEIPT_BY_HASH: (_RECEIPT_FIELDS, 1),
}
_INSERTS = {_ARTIFACT_INSERT: _ARTIFACT_FIELDS, _RECEIPT_INSERT: _RECEIPT_FIELDS}
_SETUP = (
    "SET IMPLICIT_TRANSACTIONS OFF", "SET LOCK_TIMEOUT 15000",
    "SET ANSI_NULLS ON", "SET ANSI_PADDING ON", "SET ANSI_WARNINGS ON",
    "SET ARITHABORT ON", "SET CONCAT_NULL_YIELDS_NULL ON",
    "SET QUOTED_IDENTIFIER ON", "SET NUMERIC_ROUNDABORT OFF",
    "SET XACT_ABORT ON", "SET NOCOUNT OFF",
    "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE",
)
_STATE = (
    "DECLARE @entry_count int=@@TRANCOUNT; "
    "DECLARE @entry_state smallint=XACT_STATE(); "
    "SELECT @entry_count AS transaction_count,@entry_state AS transaction_state,"
    "@@LOCK_TIMEOUT AS lock_timeout_ms,"
    "CAST(CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS int) AS implicit_transactions,"
    "transaction_isolation_level AS isolation_level,"
    "CAST(CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS int) AS xact_abort "
    "FROM sys.dm_exec_sessions WHERE session_id=@@SPID"
)
_STATE_COLUMNS = (
    "transaction_count", "transaction_state", "lock_timeout_ms",
    "implicit_transactions", "isolation_level", "xact_abort",
)


def source_catalog_migration_batches() -> tuple[str, ...]:
    """Return four separate batches from ONLY the fixed 0005 resource.

    This performs no SQL. A separately authorized DDL caller may execute each
    returned string once, in order, on its approved target. GO never reaches
    ODBC; no arbitrary script path or schema-install path is offered.
    """
    path = Path(__file__).resolve().parents[1] / "migrations/0005_source_catalog.sql"
    with path.open("rb") as stream:
        raw = stream.read(32769)
    require(len(raw) <= 32768, "size_limit")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeError:
        raise SourceCatalogError("invalid_artifact") from None
    batches: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line == "GO":
            require(bool(current), "invalid_artifact")
            batches.append("\n".join(current).strip())
            current = []
        else:
            current.append(line)
    require(not any(line.strip() for line in current) and len(batches) == 4,
            "invalid_artifact")
    prefixes = (
        "CREATE TABLE ontology_i2.[SourceCatalogArtifact]",
        "CREATE TABLE ontology_i2.[SourceCatalogImportReceipt]",
        "CREATE TRIGGER ontology_i2.TR_SourceCatalogArtifact_AppendOnly",
        "CREATE TRIGGER ontology_i2.TR_SourceCatalogImportReceipt_AppendOnly",
    )
    for batch, prefix in zip(batches, prefixes, strict=True):
        executable = "\n".join(
            line for line in batch.splitlines() if not line.lstrip().startswith("--")
        ).strip()
        require(executable.startswith(prefix), "invalid_artifact")
    return tuple(batches)


class SourceCatalogOdbcStore:
    """Single-use store, explicitly enabled and bound to protected target config.

    token_provider must use the operator's separately approved Government user
    identity. The CLI wrapper reuses the existing preflight identity checks.
    Neither tokens nor connection objects are retained in diagnostics.
    """

    def __init__(
        self, config: OperatorConfig, *, enabled: bool = False,
        token_provider: Callable[[], str],
        connector: Callable[[Any, str], Any] | None = None,
    ):
        require(enabled is True and type(config) is OperatorConfig, "storage_unavailable")
        config.profile.validate(config.allowlist)
        self._config = config
        self._token_provider = token_provider
        self._connector = connect_odbc if connector is None else connector
        self._used = False
        self.commit_attempted = False

    def begin(self, *, isolation: str, timeout_seconds: int) -> "SourceCatalogOdbcSession":
        require(not self._used and isolation == "SERIALIZABLE"
                and type(timeout_seconds) is int and timeout_seconds == 15,
                "storage_unavailable")
        self._used = True  # includes failed connection/identity attempts; no retry
        self._config.profile.validate(self._config.allowlist)
        deadline = time.monotonic() + timeout_seconds
        connection = session = None
        try:
            token = self._token_provider()
            require(type(token) is str and 0 < len(token) <= 32768, "storage_unavailable")
            require(time.monotonic() < deadline, "storage_unavailable")
            connection = self._connector(self._config.profile, token)
            token = None
            session = SourceCatalogOdbcSession(connection, deadline=deadline, owner=self)
            session.start(self._config.profile.database)
            return session
        except BaseException:
            if session is not None:
                try:
                    session.rollback()
                except BaseException:
                    pass
            if connection is not None:
                try:
                    connection.close()
                except BaseException:
                    pass
            raise SourceCatalogError("storage_unavailable") from None


class SourceCatalogOdbcSession:
    """Explicit SQL transaction with autocommit ON, never driver-manual probes.

    Server-side SUBSTRING/LEFT bounds binary/text retrieval before DB-API
    allocation. Original DATALENGTH must equal the returned length, preventing
    truncated values from being mistaken for valid artifacts/receipts.
    """

    def __init__(self, connection: Any, *, deadline: float, owner: SourceCatalogOdbcStore):
        self.connection = connection
        self.deadline = deadline
        self.owner = owner
        self._closed = False
        self._active = False
        self._commit_attempted = False

    def _cursor(self, *, cleanup: bool = False) -> Any:
        require(not self._closed and self.connection.autocommit is True, "storage_unavailable")
        remaining = self.deadline - time.monotonic()
        require(cleanup or remaining > 0, "storage_unavailable")
        self.connection.timeout = 1 if cleanup else min(15, max(1, math.ceil(remaining)))
        return self.connection.cursor()

    def _finish(self, cursor: Any) -> None:
        require(not cursor.messages and cursor.nextset() in (None, False)
                and not cursor.messages, "storage_unavailable")

    def _control(self, sql: str, parameters: tuple[Any, ...] = (), *,
                 cleanup: bool = False) -> None:
        cursor = self._cursor(cleanup=cleanup)
        try:
            cursor.execute(sql, parameters)
            require(cursor.description is None, "storage_unavailable")
            self._finish(cursor)
        finally:
            cursor.close()
        require(cleanup or time.monotonic() < self.deadline, "storage_unavailable")

    def _one(self, sql: str, parameters: tuple[Any, ...],
             columns: tuple[str, ...]) -> tuple[Any, ...]:
        cursor = self._cursor()
        try:
            cursor.execute(sql, parameters)
            require(cursor.description is not None
                    and tuple(c[0] for c in cursor.description) == columns, "integrity_mismatch")
            rows = cursor.fetchmany(2)
            require(len(rows) == 1 and len(rows[0]) == len(columns), "integrity_mismatch")
            result = tuple(rows[0])
            self._finish(cursor)
        finally:
            cursor.close()
        require(time.monotonic() < self.deadline, "storage_unavailable")
        return result

    def _state(self, active: bool) -> None:
        row = self._one(_STATE, (), _STATE_COLUMNS)
        require(all(type(value) is int for value in row)
                and row == (1 if active else 0, 1 if active else 0, 15000, 0, 4, 1),
                "storage_unavailable")

    def start(self, database: str) -> None:
        require(self.connection.autocommit is True, "storage_unavailable")
        name, version = self.connection.getinfo(6), self.connection.getinfo(7)
        require(type(name) is str and "msodbcsql" in name.lower()
                and type(version) is str and version.startswith("18."), "storage_unavailable")
        for sql in _SETUP:
            self._control(sql)
        self._state(False)
        matched = self._one(
            "SELECT CAST(CASE WHEN DB_NAME() COLLATE Latin1_General_100_BIN2 = "
            "CAST(? AS nvarchar(128)) COLLATE Latin1_General_100_BIN2 "
            "THEN 1 ELSE 0 END AS int) AS database_matches",
            (database,), ("database_matches",),
        )
        require(type(matched[0]) is int and matched == (1,), "integrity_mismatch")
        # Mark potentially active before submission: failed BEGIN still closes.
        self._active = True
        self._control("BEGIN TRANSACTION")
        self._state(True)

    def fetch(self, sql: str, parameters: tuple[Any, ...], *,
              max_rows: int, max_bytes: int) -> tuple[tuple[Any, ...], ...]:
        require(self._active and not self._commit_attempted
                and sql in _READS and type(parameters) is tuple
                and type(max_rows) is int and 1 <= max_rows <= 2, "storage_unavailable")
        fields, parameter_count = _READS[sql]
        require(len(parameters) == parameter_count
                and type(max_bytes) is int and max_bytes == fields[-1][1],
                "storage_unavailable")
        projection, columns = [], []
        for name, capacity in fields:
            expression = f"[{name}]" if name.endswith("_bytes") else f"CONVERT(varchar(max),[{name}])"
            projection.extend((
                f"SUBSTRING({expression},1,{capacity + 1}) AS [{name}]",
                f"DATALENGTH({expression}) AS [{name}_length]",
            ))
            columns.extend((name, name + "_length"))
        bounded_sql = "SELECT " + ",".join(projection) + sql[sql.index(" FROM "):]
        cursor = self._cursor()
        try:
            cursor.execute(bounded_sql, parameters)
            require(cursor.description is not None
                    and tuple(c[0] for c in cursor.description) == tuple(columns),
                    "integrity_mismatch")
            fetched = cursor.fetchmany(max_rows + 1)
            require(len(fetched) <= max_rows, "size_limit")
            result = []
            for row in fetched:
                require(len(row) == len(fields) * 2, "integrity_mismatch")
                values = []
                for index, (name, capacity) in enumerate(fields):
                    value, length = row[index * 2:index * 2 + 2]
                    require(type(length) is int and 0 < length <= capacity, "size_limit")
                    if name.endswith("_bytes"):
                        require(type(value) in (bytes, bytearray, memoryview)
                                and len(value) == length, "integrity_mismatch")
                        value = bytes(value)
                    else:
                        require(type(value) is str and value.isascii()
                                and len(value) == length, "integrity_mismatch")
                        if name == "request_id":
                            try:
                                normalized = str(UUID(value))
                            except ValueError:
                                raise SourceCatalogError("integrity_mismatch") from None
                            require(normalized == value.lower(), "integrity_mismatch")
                            value = normalized
                    values.append(value)
                result.append(tuple(values))
            self._finish(cursor)
        finally:
            cursor.close()
        require(time.monotonic() < self.deadline, "storage_unavailable")
        return tuple(result)

    def execute(self, sql: str, parameters: tuple[Any, ...]) -> int:
        require(self._active and not self._commit_attempted and sql in _INSERTS
                and type(parameters) is tuple and len(parameters) == len(_INSERTS[sql]),
                "storage_unavailable")
        for value, (name, capacity) in zip(parameters, _INSERTS[sql], strict=True):
            expected_type = bytes if name.endswith("_bytes") else str
            require(type(value) is expected_type and 0 < len(value) <= capacity, "size_limit")
        cursor = self._cursor()
        try:
            cursor.execute(sql, parameters)
            require(cursor.description is None, "storage_unavailable")
            affected = cursor.rowcount
            require(type(affected) is int and affected == 1, "storage_unavailable")
            self._finish(cursor)
        finally:
            cursor.close()
        require(time.monotonic() < self.deadline, "storage_unavailable")
        return affected

    def commit(self) -> bool:
        require(self._active and not self._commit_attempted, "commit_outcome_unknown")
        self._commit_attempted = self.owner.commit_attempted = True
        try:
            self._state(True)
            self._control("COMMIT TRANSACTION")
            self._state(False)
            self._active = False
            return True
        except BaseException:
            raise SourceCatalogError("commit_outcome_unknown") from None

    def rollback(self) -> None:
        if not self._closed and self._active:
            self._control("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION", cleanup=True)
            self._active = False

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self.connection.close()
