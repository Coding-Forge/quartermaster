"""Driver 18 transaction-owning operator adapter. No import-time driver access.

The connector is explicit and injectable. No I2 synthetic session, initialization
permit, hosted credential, SQLite store, retries or automatic cleanup SQL.
"""

from datetime import date
import struct
import time
from uuid import UUID

from adapters.operator_initialization_queries import QUERIES, TABLES as ORIGINAL
from demo_population import (
    DemoError, TABLES, canonical, now, require, sha,
)
from demo_population_schema import expression

SESSION = (
    "SET IMPLICIT_TRANSACTIONS OFF",
    "SET LOCK_TIMEOUT 15000",
    "SET ANSI_NULLS ON",
    "SET ANSI_PADDING ON",
    "SET ANSI_WARNINGS ON",
    "SET ARITHABORT ON",
    "SET CONCAT_NULL_YIELDS_NULL ON",
    "SET QUOTED_IDENTIFIER ON",
    "SET NUMERIC_ROUNDABORT OFF",
)
IDENTITY_SQL = """SELECT DB_NAME() AS database_name, USER_NAME() AS principal_name,
    HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION') AS view_definition,
    CAST(DATABASEPROPERTYEX(DB_NAME(),'Collation') AS nvarchar(128)) AS database_collation,
    USER_NAME(s.principal_id) AS schema_owner,
    HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE TABLE') AS create_table,
    HAS_PERMS_BY_NAME(N'ontology_i2','SCHEMA','ALTER') AS alter_schema
FROM sys.schemas AS s WHERE s.name=N'ontology_i2'"""
TRANSACTION_SQL = """SELECT @@TRANCOUNT AS transaction_count, XACT_STATE() AS transaction_state,
    @@LOCK_TIMEOUT AS lock_timeout_ms,
    CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS xact_abort,
    transaction_isolation_level AS isolation_level
FROM sys.dm_exec_sessions WHERE session_id=@@SPID"""
COLUMNS = {
    "DemoExtension": ("extension_id", "migration_sha256", "manifest_sha256",
                      "base_schema_sha256", "run_id", "installed_at_utc", "operator_reference"),
    "DemoImportReceipt": ("import_id", "extension_id", "checkpoint", "run_id",
                          "manifest_bytes", "manifest_sha256", "payload_sha256",
                          "catalog_sha256", "row_count", "recorded_at_utc", "operator_reference"),
    "DemoCatalog": ("catalog_id", "catalog_version", "import_id", "status", "raw_bytes",
                    "raw_sha256", "canonical_bytes", "canonical_sha256",
                    "schema_sha256", "validator_sha256"),
    "DemoRecord": ("catalog_id", "catalog_version", "record_id", "import_id", "record_kind",
                   "definition_id", "evidence_kind", "source_id", "as_of_date",
                   "key_bytes", "key_sha256", "record_bytes", "record_sha256"),
}
PRIMARY = {
    "DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
    "DemoCatalog": ("catalog_id", "catalog_version"),
    "DemoRecord": ("catalog_id", "catalog_version", "record_id"),
}
INSERTS = {
    table: f"INSERT INTO ontology_i2.[{table}] ("
    + ",".join("[checkpoint]" if c == "checkpoint" else c for c in columns) + ") VALUES ("
    + ",".join("?" for _ in columns) + ")"
    for table, columns in COLUMNS.items() if table != "DemoExtension"
}
READS = {
    table: "SELECT " + ",".join(
        f"CONVERT(varchar(36),{c}) AS {c}" if c in ("run_id", "import_id")
        else "[checkpoint]" if c == "checkpoint" else c
        for c in columns
    ) + f" FROM ontology_i2.[{table}] ORDER BY " + ",".join(PRIMARY[table])
    for table, columns in COLUMNS.items()
}


def connect(profile, token, *, autocommit):
    import pyodbc

    pyodbc.pooling = False
    require("ODBC Driver 18 for SQL Server" in pyodbc.drivers(), "transaction-unsupported")
    encoded = token.encode("utf-16-le")
    return pyodbc.connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{profile.host},1433;Database={profile.database};"
        "Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0;",
        attrs_before={1256: struct.pack("<I", len(encoded)) + encoded},
        timeout=15, autocommit=autocommit,
    )


def json_scalar(value):
    if type(value) in (str, bool, int) or value is None:
        return value
    if type(value) in (bytes, bytearray, memoryview):
        require(len(value) <= 131072, "bounds-exceeded")
        return bytes(value).hex()
    if type(value) is date:
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    raise DemoError("readback-mismatch")


def uuid_result(value):
    """Canonicalize SQL UUID text, accepting casing but no alternate encoding."""
    require(type(value) is str and len(value) == 36, "readback-mismatch")
    try:
        normalized = str(UUID(value))
    except ValueError:
        raise DemoError("readback-mismatch") from None
    require(normalized == value.lower(), "readback-mismatch")
    return normalized


class Odbc:
    def __init__(self, profile, token, *, autocommit, deadline, connector=None):
        self.deadline = deadline
        self.trace = []
        self.connection = (connector or connect)(profile, token, autocommit=autocommit)
        self.cursor = None
        try:
            require(self.connection.autocommit is autocommit, "transaction-unsupported")
            # SQLGetInfo values: SQL_DRIVER_NAME=6, SQL_DRIVER_VER=7.
            name, version = self.connection.getinfo(6), self.connection.getinfo(7)
            require(type(name) is str and "msodbcsql" in name.lower()
                    and type(version) is str and version.startswith("18."),
                    "transaction-unsupported")
            self.connection.timeout = 15
            self.cursor = self.connection.cursor()
            for statement in SESSION:
                self.execute(statement)
            if autocommit:
                settings = self.query(QUERIES["Q14"].sql, (), 1)[0]
                require([settings[k] for k, _ in QUERIES["Q14"].columns] ==
                        [0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0],
                        "transaction-unsupported")
            self.trace.append({"driver_name": name, "driver_version": version,
                               "autocommit": autocommit})
        except BaseException:
            self.close()
            raise

    def budget(self):
        require(time.monotonic() < self.deadline, "timeout")

    def _drain(self):
        # No unexpected result sets, warnings, diagnostic success or rowsets.
        require(not self.cursor.messages, "sql-failed")
        require(self.cursor.nextset() in (None, False), "sql-failed")
        require(not self.cursor.messages, "sql-failed")

    def execute(self, sql, parameters=()):
        self.budget()
        start = now()
        self.acknowledged_failure = False
        try:
            self.cursor.execute(sql, parameters)
        except Exception as exc:
            self.acknowledged_failure = bool(
                exc.args and exc.args[0] in ("42000", "42S01", "42S02", "42S22", "23000",
                                            "42501", "28000"))
            raise
        require(self.cursor.description is None, "sql-failed")
        self._drain()
        self.trace.append({"kind": "execute", "sql_sha256": sha(sql.encode("utf-8")),
                           "started_at_utc": start, "completed_at_utc": now()})
        self.budget()

    def query(self, sql, parameters=(), maximum=512):
        self.budget()
        start = now()
        self.cursor.execute(sql, parameters)
        require(self.cursor.description is not None, "readback-mismatch")
        columns = [c[0] for c in self.cursor.description]
        require(len(columns) == len(set(columns)), "readback-mismatch")
        rows = self.cursor.fetchmany(maximum + 1)
        require(len(rows) <= maximum, "bounds-exceeded")
        rows = [{key: json_scalar(value) for key, value in zip(columns, row, strict=True)}
                for row in rows]
        self._drain()
        self.trace.append({"kind": "query", "sql_sha256": sha(sql.encode("utf-8")),
                           "started_at_utc": start, "completed_at_utc": now(),
                           "columns": columns, "rows": rows})
        self.budget()
        if sql in READS.values():
            # Keep raw SQL text in private trace rows; return separate typed
            # rows so engine UUID casing cannot change equality/projections.
            return [{key: uuid_result(value) if key in ("run_id", "import_id") else value
                     for key, value in row.items()} for row in rows]
        return rows

    def begin(self):
        require(self.connection.autocommit is False, "transaction-unsupported")
        try:
            self.execute("SET XACT_ABORT ON")
            self.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            entry = self.query(TRANSACTION_SQL, (), 1)
            require(len(entry) == 1 and entry[0]["transaction_count"] == 0
                    and entry[0]["transaction_state"] == 0, "transaction-unsupported")
            # Own an explicit transaction, not a driver-dependent assumption
            # about which SELECT first begins an implicit transaction.
            self.execute("BEGIN TRANSACTION")
            self.query(
                "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)",
                (), 1)
            self.query(
                "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)",
                (), 2)
            settings = self.query(TRANSACTION_SQL, (), 1)
            require(settings == [{
                "transaction_count": 1, "transaction_state": 1, "lock_timeout_ms": 15000,
                "xact_abort": 1, "isolation_level": 4,
            }], "transaction-unsupported")
            self.transaction_deadline = min(self.deadline, time.monotonic() + 60)
        except DemoError:
            raise
        except Exception:
            raise DemoError("transaction-unsupported") from None

    def commit(self):
        self.budget()
        require(time.monotonic() < self.transaction_deadline, "timeout")
        self.connection.commit()
        # Do not query on this connection after commit: an autocommit-off SELECT
        # can begin another transaction. Independent readback owns a fresh one.

    def rollback(self):
        self.connection.rollback()
        # A verification SELECT must not silently open another transaction.
        self.connection.autocommit = True
        require(self.connection.autocommit is True, "rollback-unconfirmed")
        result = self.query(TRANSACTION_SQL, (), 1)
        require(result[0]["transaction_count"] == 0
                and result[0]["transaction_state"] == 0, "rollback-unconfirmed")

    def insert(self, table, row):
        require(table in INSERTS, "request-invalid")
        values = tuple(bytes.fromhex(row[c]) if c.endswith("_bytes") else row[c]
                       for c in COLUMNS[table])
        self.execute(INSERTS[table], values)

    def observe(self, config, target, *, migration=False, write_stage=None):
        identity = self.query(IDENTITY_SQL, (), 1)
        require(len(identity) == 1, "target-mismatch")
        identity = identity[0]
        require(identity["database_name"] == config["profile"]["database"]
                and identity["principal_name"] == config["expected_sql_principal"],
                "target-mismatch")
        require(identity["view_definition"] == 1
                and identity["schema_owner"] == "dbo", "permission-denied")
        require(identity["database_collation"] == target["database_collation"],
                "schema-mismatch")
        if migration:
            require(identity["create_table"] == identity["alter_schema"] == 1,
                    "permission-denied")
        metadata = {}
        for key in ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "Q11a",
                    "Q11b", "Q12a", "Q12b"):
            metadata[key] = self.query(QUERIES[key].sql)
        require(metadata["Q12a"] == [{"explicit_permission_count": 0}], "schema-mismatch")
        schema = self._schema(metadata, target["database_collation"])
        tables = {}
        for qualified, *_ in schema:
            table = qualified.split(".")[1]
            require(table in ORIGINAL + TABLES, "schema-mismatch")
            permissions = self.query(
                "SELECT HAS_PERMS_BY_NAME(?, 'OBJECT', 'SELECT') AS can_select,"
                " HAS_PERMS_BY_NAME(?, 'OBJECT', 'INSERT') AS can_insert",
                (qualified, qualified), 1)[0]
            require(permissions["can_select"] == 1, "permission-denied")
            needed = (("DemoImportReceipt", "DemoCatalog") if write_stage == "definitions"
                      else ("DemoImportReceipt", "DemoRecord") if write_stage == "instances"
                      else ())
            if not self.connection.autocommit and table in needed:
                require(permissions["can_insert"] == 1, "permission-denied")
            count = self.query(f"SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[{table}]",
                               (), 1)[0]["row_count"]
            require(type(count) is int and count >= 0, "readback-mismatch")
            if table in ORIGINAL:
                require(count == 0, "existing-target")
                tables[table] = []
            else:
                require(count <= (6 if table == "DemoRecord" else 2), "existing-target")
                tables[table] = self.query(READS[table], (), 6)
                require(len(tables[table]) == count, "readback-mismatch")
        return {"schema": schema, "tables": tables, "identity": identity,
                "metadata": metadata, "observed_at_utc": now()}

    def _schema(self, data, database_collation):
        require(len(data["Q2"]) == 1 and data["Q2"][0]["exact_name"] == 1
                and data["Q4"] == [], "schema-mismatch")
        schema_id = data["Q2"][0]["schema_id"]
        require(all(r["schema_id"] == schema_id for r in data["Q3"]), "schema-mismatch")
        objects = {r["object_id"]: r for r in data["Q5"]}
        require(len(objects) == len(data["Q5"]) == len(data["Q3"]), "schema-mismatch")
        require(set(objects) == {r["object_id"] for r in data["Q3"]}, "schema-mismatch")
        require(all(r["principal_id"] is None and r["type"].rstrip() in
                    ("U", "PK", "UQ", "C", "F") for r in objects.values()), "schema-mismatch")
        tables = {oid: ["ontology_i2." + r["name"], [], [], [], [], []]
                  for oid, r in objects.items() if r["type"].rstrip() == "U"}
        columns = {}
        type_lengths = {"uniqueidentifier": 16, "date": 3, "bit": 1,
                        "tinyint": 1, "int": 4, "bigint": 8}
        for c in data["Q6"]:
            require(c["object_id"] in tables and c["type_schema"] == "sys"
                    and c["system_type_id"] == c["user_type_id"]
                    and all(not c[k] for k in (
                        "is_identity", "is_computed", "is_rowguidcol", "is_sparse",
                        "default_object_id", "rule_object_id", "generated_always_type")),
                    "schema-mismatch")
            kind = c["type_name"]
            require(c["column_id"] == len(tables[c["object_id"]][1]) + 1,
                    "schema-mismatch")
            require(kind in tuple(type_lengths) + ("varchar", "nvarchar", "char", "varbinary"),
                    "schema-mismatch")
            precision = {"uniqueidentifier": 0, "date": 10, "bit": 1,
                         "tinyint": 3, "int": 10, "bigint": 19}.get(kind, 0)
            require(c["precision"] == precision and c["scale"] == 0, "schema-mismatch")
            if kind in type_lengths:
                require(c["max_length"] == type_lengths[kind] and c["collation_name"] is None,
                        "schema-mismatch")
            else:
                length = c["max_length"]
                require(length == -1 if kind == "varbinary" else length > 0, "schema-mismatch")
                kind += "(" + ("max" if length == -1 else
                               str(length // (2 if kind == "nvarchar" else 1))) + ")"
            tables[c["object_id"]][1].append([
                c["name"], kind, c["collation_name"], bool(c["is_nullable"])])
            columns[c["object_id"], c["column_id"]] = c["name"]
        indexes = {(r["object_id"], r["index_id"]): r for r in data["Q11a"]}
        index_columns = {}
        for r in data["Q11b"]:
            require(r["key_ordinal"] > 0 and not r["is_included_column"]
                    and not r["is_descending_key"], "schema-mismatch")
            index_columns.setdefault((r["object_id"], r["index_id"]), []).append(
                (r["key_ordinal"], columns[r["object_id"], r["column_id"]]))
        for key in indexes:
            index_columns[key] = [name for _, name in sorted(index_columns.get(key, []))]
        constraint_indexes = set()
        for r in data["Q7"]:
            table = tables[r["parent_object_id"]]
            key = (r["parent_object_id"], r["unique_index_id"])
            index = indexes[key]
            require(index["is_unique"] and index["is_primary_key"] == (r["type"] == "PK")
                    and index["is_unique_constraint"] == (r["type"] == "UQ")
                    and index["type"] == (1 if r["type"] == "PK" else 2)
                    and not index["has_filter"],
                    "schema-mismatch")
            table[2].append([None if r["is_system_named"] else r["name"],
                              r["type"], index_columns[key]])
            constraint_indexes.add(key)
        for r in data["Q8"]:
            require(not any(r[k] for k in
                            ("is_disabled", "is_not_trusted", "is_not_for_replication")),
                    "schema-mismatch")
            tables[r["parent_object_id"]][3].append(
                [None if r["is_system_named"] else r["name"], expression(r["definition"])])
        for r in data["Q9"]:
            require(not any(r[k] for k in (
                "delete_referential_action", "update_referential_action",
                "is_disabled", "is_not_trusted", "is_not_for_replication")),
                "schema-mismatch")
            pairs = sorted((p for p in data["Q10"]
                            if p["constraint_object_id"] == r["object_id"]),
                           key=lambda p: p["constraint_column_id"])
            source = [columns[p["parent_object_id"], p["parent_column_id"]] for p in pairs]
            refs = [columns[p["referenced_object_id"], p["referenced_column_id"]] for p in pairs]
            require(refs == index_columns[r["referenced_object_id"], r["key_index_id"]],
                    "schema-mismatch")
            tables[r["parent_object_id"]][4].append([
                None if r["is_system_named"] else r["name"], source,
                tables[r["referenced_object_id"]][0], refs])
        for key, index in indexes.items():
            require(index["type"] in (1, 2) and not any(index[k] for k in (
                "is_disabled", "is_hypothetical", "ignore_dup_key")), "schema-mismatch")
            if key not in constraint_indexes:
                require(not index["is_primary_key"] and not index["is_unique_constraint"],
                        "schema-mismatch")
                require(index["type"] == 2, "schema-mismatch")
                tables[key[0]][5].append([
                    index["name"], bool(index["is_unique"]), index_columns[key],
                    expression(index["filter_definition"]) if index["has_filter"] else None])
        for table in tables.values():
            for members in table[2:]:
                members.sort(key=canonical)
                require(len({canonical(m) for m in members}) == len(members), "schema-mismatch")
        return sorted(tables.values(), key=lambda t: t[0].encode("utf-8"))

    def close(self):
        failed = False
        for resource in (self.cursor, self.connection):
            if resource is not None:
                try:
                    resource.close()
                except BaseException:
                    failed = True
        self.cursor = self.connection = None
        require(not failed, "cleanup-failed")
