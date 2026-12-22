"""Explicit local operator metadata capture; never a hosted OBO provider.

No automatic configuration discovery, network access, or file writes occur at
import. The caller must supply an already approved exact source binding.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
from typing import Any, Callable
from uuid import UUID, uuid4

from adapters import operator_source_binding as source_binding
from adapters import operator_sql_preflight as preflight
from source_catalog_importer import (
    SALES_TABLES, ImporterError, _capture_saleslt_metadata,
    _COLUMNS_SQL, _EXCLUDED_FOREIGN_KEYS_SQL, _EXCLUDED_KEYS_SQL,
    _FOREIGN_KEYS_SQL, _INVENTORY_SQL, _KEYS_SQL, _VISIBILITY_SQL,
    _SENSITIVE,
)
from source_catalog_import_intent import _parse_capture


_DATABASE_SQL = "SELECT CONVERT(varbinary(256), DB_NAME())"
_EXPECTED_DATABASE_BYTES = "ingots".encode("utf-16-le")

# Returns only allowlisted source names and aggregate constraint facts. In
# particular, no name or column belonging to an out-of-scope target is read.
_COUNTS_SQL = """
WITH expected(name) AS (
 SELECT name FROM (VALUES
 (N'Address'), (N'Customer'), (N'CustomerAddress'), (N'Product'),
 (N'ProductCategory'), (N'ProductDescription'),
 (N'ProductModelProductDescription'), (N'SalesOrderDetail'),
 (N'SalesOrderHeader')) AS names(name)
), allowed(object_id) AS (
 SELECT t.object_id FROM expected e
 JOIN sys.schemas s ON s.name=N'SalesLT'
 JOIN sys.tables t ON t.schema_id=s.schema_id AND t.name=e.name
 WHERE t.is_ms_shipped=0
)
SELECT t.name,
 (SELECT COUNT_BIG(*) FROM sys.indexes i
  WHERE i.object_id=t.object_id AND i.is_unique=1 AND i.is_hypothetical=0),
 (SELECT COUNT_BIG(*) FROM sys.foreign_keys f WHERE f.parent_object_id=t.object_id),
 (SELECT COUNT_BIG(*) FROM sys.foreign_keys f
  WHERE f.parent_object_id=t.object_id
    AND NOT EXISTS (SELECT 1 FROM allowed a WHERE a.object_id=f.referenced_object_id))
FROM expected e
JOIN sys.schemas s ON s.name=N'SalesLT'
JOIN sys.tables t ON t.schema_id=s.schema_id AND t.name=e.name
WHERE t.is_ms_shipped=0
ORDER BY t.name
"""

# Constrain both sides even if source DDL changes between the count and read.
_TARGET_PREDICATE = """
 AND fk.referenced_object_id IN (
   SELECT target.object_id FROM sys.tables target
   JOIN sys.schemas target_schema ON target_schema.schema_id=target.schema_id
   WHERE target_schema.name=N'SalesLT'
     AND target.name IN (N'Address', N'Customer', N'CustomerAddress', N'Product',
       N'ProductCategory', N'ProductDescription', N'ProductModelProductDescription',
       N'SalesOrderDetail', N'SalesOrderHeader') AND target.is_ms_shipped=0
 )
"""
_LOCAL_FK_SQL = _FOREIGN_KEYS_SQL.replace(
    "WHERE source_t.is_ms_shipped=0",
    "WHERE source_t.is_ms_shipped=0" + _TARGET_PREDICATE,
)
_LOCAL_EXCLUDED_FK_SQL = _EXCLUDED_FOREIGN_KEYS_SQL.replace(
    "WHERE source_t.is_ms_shipped=0",
    "WHERE source_t.is_ms_shipped=0" + _TARGET_PREDICATE,
)
_QUERIES = {
    _VISIBILITY_SQL: _VISIBILITY_SQL,
    _INVENTORY_SQL: _INVENTORY_SQL,
    _COLUMNS_SQL: _COLUMNS_SQL,
    _KEYS_SQL: _KEYS_SQL,
    _EXCLUDED_KEYS_SQL: _EXCLUDED_KEYS_SQL,
    _EXCLUDED_FOREIGN_KEYS_SQL: _LOCAL_EXCLUDED_FK_SQL,
    _FOREIGN_KEYS_SQL: _LOCAL_FK_SQL,
    _DATABASE_SQL: _DATABASE_SQL,
    _COUNTS_SQL: _COUNTS_SQL,
}


class OperatorSourceError(Exception):
    """Only fixed, non-sensitive diagnostic codes cross this boundary."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class LocalCapture:
    document: bytes = field(repr=False)
    source_alias: str
    source_fingerprint: str
    capture_sha256: str
    query_sha256: str


def _validate_binding(binding: Any) -> None:
    if binding is None:
        raise OperatorSourceError("SOURCE_ENDPOINT_BINDING_ABSENT")
    try:
        if type(binding) is not source_binding.SourceOperatorBinding:
            raise ValueError
        profile = binding.profile
        if type(profile) is not source_binding.SourceDatabaseProfile:
            raise ValueError
        profile.validate(binding.allowlist)
        preflight._uuid(binding.expected_tenant_id)
        preflight._uuid(binding.expected_subscription_id)
    except Exception:
        raise OperatorSourceError("SOURCE_ENDPOINT_BINDING_INVALID") from None


def _connect(profile: Any, token: str) -> Any:
    try:
        import pyodbc

        if type(profile) is not source_binding.SourceDatabaseProfile:
            raise ValueError
        pyodbc.pooling = False
        if "ODBC Driver 18 for SQL Server" not in pyodbc.drivers():
            raise ValueError
        encoded = token.encode("utf-16-le")
        credential = struct.pack("<I", len(encoded)) + encoded
        # SQL_ATTR_ACCESS_MODE=SQL_MODE_READ_ONLY is set before connect.
        return pyodbc.connect(
            "Driver={ODBC Driver 18 for SQL Server};"
            f"Server=tcp:{profile.host},1433;Database={profile.database};"
            "Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0;"
            "ApplicationIntent=ReadOnly;",
            attrs_before={101: 1, 1256: credential}, timeout=10, autocommit=False,
        )
    except Exception:
        raise OperatorSourceError("SOURCE_CONNECTION_FAILED") from None


class _Session:
    def __init__(self, cursor: Any):
        self.cursor = cursor

    def fetch(self, sql: str, values: tuple = (), *, max_rows: int) -> tuple:
        if sql not in _QUERIES or values != () or type(max_rows) is not int or max_rows < 1:
            raise OperatorSourceError("SOURCE_QUERY_DENIED")
        self.cursor.execute(_QUERIES[sql])
        rows = []
        while True:
            batch = self.cursor.fetchmany(min(128, max_rows + 1 - len(rows)))
            if not batch:
                break
            for row in batch:
                item = tuple(row)
                if (len(item) > 16 or any(
                    isinstance(value, (str, bytes)) and len(value) > 512 for value in item
                )):
                    raise OperatorSourceError("SOURCE_CATALOG_RESULT_INVALID")
                rows.append(item)
                if len(rows) > max_rows:
                    raise OperatorSourceError("SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW")
        if self.cursor.nextset() not in (None, False):
            raise OperatorSourceError("SOURCE_CATALOG_RESULT_INVALID")
        return tuple(rows)


def _counts(session: _Session) -> dict[str, tuple[int, int, int]]:
    rows = session.fetch(_COUNTS_SQL, max_rows=9)
    result = {}
    for row in rows:
        if (len(row) != 4 or row[0] not in SALES_TABLES or row[0] in result
                or any(type(v) is not int or v < 0 for v in row[1:])):
            raise OperatorSourceError("SOURCE_CATALOG_RESULT_INVALID")
        result[row[0]] = row[1:]
    if set(result) != set(SALES_TABLES):
        raise OperatorSourceError("SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW")
    if any(v[2] for v in result.values()):
        raise OperatorSourceError("SOURCE_FOREIGN_KEY_TARGET_OUTSIDE_SCOPE")
    return result


def _validate_capture(document: bytes, counts: dict[str, tuple[int, int, int]]) -> None:
    _parse_capture(document)
    parsed = json.loads(document)
    if parsed["completeness"] != "complete":
        raise OperatorSourceError("SOURCE_CATALOG_INCOMPLETE")
    objects = {o["object_name"]: o for o in parsed["objects"]}
    if set(objects) != set(SALES_TABLES):
        raise OperatorSourceError("SOURCE_CATALOG_INCOMPLETE")
    for name, obj in objects.items():
        columns = [c["name"] for c in obj["columns"]]
        if (len(set(columns)) != len(columns) or any(
            _SENSITIVE.search(c) or c.casefold() in {"passwordhash", "passwordsalt"}
            for c in columns
        )):
            raise OperatorSourceError("SOURCE_CATALOG_RESULT_INVALID")
        keys = obj["primary_keys"] + obj["unique_keys"]
        if (obj["completeness"] != "complete"
                or any(obj[state] != "complete" for state in (
                    "primary_key_capture_state",
                    "unique_key_capture_state",
                    "foreign_key_capture_state",
                ))
                or len(obj["primary_keys"]) > 1
                or len(keys) != counts[name][0]
                or len(obj["foreign_keys"]) != counts[name][1]):
            raise OperatorSourceError("SOURCE_CATALOG_INCOMPLETE")
        for key in keys:
            if not set(key["columns"]) <= set(columns):
                raise OperatorSourceError("SOURCE_KEY_INVENTORY_INVALID")
        for fk in obj["foreign_keys"]:
            if not set(fk["source_columns"]) <= set(columns):
                raise OperatorSourceError("SOURCE_FOREIGN_KEY_INVENTORY_INVALID")
            targets = [target for target in objects.values()
                       if target["object_ref"] == fk["target_object_ref"]]
            if len(targets) != 1:
                raise OperatorSourceError("SOURCE_FOREIGN_KEY_TARGET_OUTSIDE_SCOPE")
            target_keys = targets[0]["primary_keys"] + targets[0]["unique_keys"]
            matching = [key for key in target_keys
                        if key["constraint_ref"] == fk["target_constraint_ref"]]
            if (len(matching) != 1
                    or set(matching[0]["columns"]) != set(fk["target_columns"])
                    or len(matching[0]["columns"]) != len(fk["target_columns"])):
                raise OperatorSourceError("SOURCE_FOREIGN_KEY_REFERENCE_UNKNOWN")


def capture(*, enabled: bool = False, binding: Any = None,
            cli_runner: Callable | None = None, connector: Callable | None = None) -> LocalCapture:
    """Return sanitized capture in memory; no files, hosted wiring or OBO claims."""
    if enabled is not True:
        raise OperatorSourceError("SOURCE_READER_DISABLED")
    _validate_binding(binding)
    connection = cursor = None
    token = None
    failed = True
    try:
        runner = cli_runner or preflight.run_azure_cli
        cloud = preflight._json(runner(("az", "cloud", "show", "--output", "json",
                                       "--only-show-errors")))
        if cloud.get("name") != "AzureUSGovernment":
            raise OperatorSourceError("SOURCE_GOVERNMENT_CLOUD_REQUIRED")
        token = preflight._identity(binding, runner)
        connection = (connector or _connect)(binding.profile, token)
        token = None
        connection.timeout = 5
        cursor = connection.cursor()
        session = _Session(cursor)
        database_rows = session.fetch(_DATABASE_SQL, max_rows=1)
        if (len(database_rows) != 1 or len(database_rows[0]) != 1
                or type(database_rows[0][0]) is not bytes
                or database_rows[0][0] != _EXPECTED_DATABASE_BYTES):
            raise OperatorSourceError("SOURCE_DATABASE_MISMATCH")
        before = _counts(session)

        @contextmanager
        def admitted_session():
            yield session

        captured_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        document = _capture_saleslt_metadata(
            capture_id=str(uuid4()), captured_at=captured_at, open_session=admitted_session,
        )
        if _counts(session) != before:
            raise OperatorSourceError("SOURCE_CATALOG_CHANGED")
        _validate_capture(document, before)
        query_bytes = "\n".join(sorted(_QUERIES.values())).encode("utf-8")
        result = LocalCapture(
            document=document, source_alias=source_binding.SOURCE_ID,
            source_fingerprint=hashlib.sha256(source_binding.SOURCE_ID.encode("ascii")).hexdigest(),
            capture_sha256=hashlib.sha256(document).hexdigest(),
            query_sha256=hashlib.sha256(query_bytes).hexdigest(),
        )
        failed = False
    except OperatorSourceError:
        raise
    except ImporterError as exc:
        raise OperatorSourceError(exc.code) from None
    except BaseException:
        raise OperatorSourceError("SOURCE_CAPTURE_FAILED") from None
    finally:
        # Drop the local reference promptly; this does not claim memory erasure.
        token = None
        cleanup_failed = False
        for resource, operation in ((cursor, "close"), (connection, "rollback"),
                                    (connection, "close")):
            if resource is not None:
                try:
                    getattr(resource, operation)()
                except BaseException:
                    cleanup_failed = True
        if cleanup_failed and not failed:
            raise OperatorSourceError("SOURCE_CLEANUP_FAILED") from None
    return result


def _store_capture(result: LocalCapture) -> str:
    """Write a new capture and evidence sidecar only into private ignored storage."""
    root_fd = directory_fd = None
    created: list[str] = []
    try:
        capture_id = json.loads(result.document)["capture_id"]
        # The ID was generated internally; never accept an output path.
        if str(UUID(capture_id)) != capture_id:
            raise ValueError
        root_fd = os.open(Path(__file__).absolute().parent,
                          os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        directory_fd = os.open(".local", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                               dir_fd=root_fd)
        info = os.fstat(directory_fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError
        evidence = json.dumps({
            "source_alias": result.source_alias,
            "source_fingerprint": result.source_fingerprint,
            "capture_sha256": result.capture_sha256,
            "query_sha256": result.query_sha256,
            "fact_origin": "source-observed",
        }, sort_keys=True, separators=(",", ":")).encode("ascii")
        for name, content in (
            (f"source-capture-{capture_id}.json", result.document),
            (f"source-capture-{capture_id}.evidence.json", evidence),
        ):
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory_fd)
            created.append(name)
            try:
                data = memoryview(content)
                while data:
                    written = os.write(fd, data)
                    if written <= 0:
                        raise OSError
                    data = data[written:]
                os.fsync(fd)
            finally:
                os.close(fd)
        os.fsync(directory_fd)
        return capture_id
    except BaseException:
        if directory_fd is not None:
            for name in created:
                try:
                    os.unlink(name, dir_fd=directory_fd)
                except OSError:
                    pass
        raise OperatorSourceError("SOURCE_CAPTURE_STORAGE_FAILED") from None
    finally:
        if directory_fd is not None:
            os.close(directory_fd)
        if root_fd is not None:
            os.close(root_fd)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Explicit local source metadata reader",
        exit_on_error=False,
        allow_abbrev=False,
    )
    parser.add_argument("--operator-source-capture", action="store_true")
    parser.add_argument("--config")
    arguments = list(sys.argv[1:])
    try:
        args, extra = parser.parse_known_args(arguments)
        if extra:
            raise ValueError
        if not args.operator_source_capture:
            raise OperatorSourceError("SOURCE_READER_DISABLED")
        if args.config is None:
            raise OperatorSourceError("SOURCE_ENDPOINT_BINDING_ABSENT")
        try:
            binding = source_binding.load_source_config(args.config)
        except source_binding.SourceBindingError as exc:
            raise OperatorSourceError(exc.code) from None
        result = capture(enabled=True, binding=binding)
        capture_id = _store_capture(result)
        print(json.dumps({"capture_id": capture_id, "source_alias": result.source_alias,
                          "source_fingerprint": result.source_fingerprint,
                          "capture_sha256": result.capture_sha256,
                          "query_sha256": result.query_sha256}))
        return 0
    except OperatorSourceError as exc:
        print(exc.code)
        return 1
    except (argparse.ArgumentError, ValueError):
        print("SOURCE_ENDPOINT_BINDING_INVALID")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
