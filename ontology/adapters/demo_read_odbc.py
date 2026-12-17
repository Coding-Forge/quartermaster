"""Closed native read registry. No driver loading, files or identity at import.

Only the supervised demo-read worker constructs ReadSession. This is deliberately
not an adapter for the governed repositories or the population operator.
"""

import time
from dataclasses import dataclass
from types import MappingProxyType

from adapters.demo_population_odbc import COLUMNS, PRIMARY, SESSION, Odbc
from adapters.operator_initialization_queries import QUERIES as INITIAL
from adapters.operator_initialization_queries import TABLES
from demo_population import DemoError, canonical, digest, now, sha


@dataclass(frozen=True)
class ReadQuery:
    sql: str
    columns: tuple[tuple[str, int], ...]
    max_rows: int


DEMO_COUNTS = MappingProxyType(dict(zip(COLUMNS, (1, 2, 1, 6), strict=True)))
METADATA = ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
            "Q11a", "Q11b", "Q12a", "Q12b")
# Only these columns inherit collation in the pinned initialization inventory.
# Do not normalize every occurrence of the database collation: an explicitly
# collated column can legitimately have that same value.
DATABASE_COLLATION_COLUMNS = frozenset(
    ("ontology_i2." + table, column) for table, column in (
        ("AssignmentRevision", "action"), ("AuditTarget", "target_kind"),
        ("BindingRevision", "action"), ("CatalogRevision", "state"),
        ("ChangeSet", "origin"), ("Dataset", "status"), ("DatasetState", "status"),
        ("HistoryStatus", "completeness"), ("IngestRun", "origin"),
        ("ManagedRecord", "record_kind"), ("RelationshipEndpoint", "direction"),
        ("Release", "approval_origin"),
    )
)
BINARY_CAPS = MappingProxyType({
    "raw_bytes": 65536, "canonical_bytes": 65536, "manifest_bytes": 131072,
    "record_bytes": 8192, "key_bytes": 2048,
})
STATE_SQL = (
    "DECLARE @entry_count int = @@TRANCOUNT; "
    "DECLARE @entry_state smallint = XACT_STATE(); "
    "SELECT @entry_count AS transaction_count, @entry_state AS transaction_state, "
    "@@LOCK_TIMEOUT AS lock_timeout_ms, "
    "CAST(CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS int) AS implicit_transactions, "
    "transaction_isolation_level AS isolation_level FROM sys.dm_exec_sessions "
    "WHERE session_id=@@SPID;"
)


def text_length(column):
    if column in ("run_id", "import_id"):
        return 36
    if column == "as_of_date":
        return 10
    if column.endswith("_sha256"):
        return 64
    if column in ("installed_at_utc", "recorded_at_utc"):
        return 32
    if column in ("extension_id", "checkpoint", "status", "record_kind", "evidence_kind"):
        return 64
    return 128


def _registry():
    queries = {
        "identity": ReadQuery(
            "SELECT CAST(DB_NAME() AS nvarchar(128)) AS database_name, "
            "CAST(USER_NAME() AS nvarchar(128)) AS principal_name, "
            "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION') AS view_definition, "
            "CAST(DATABASEPROPERTYEX(DB_NAME(),'Collation') AS nvarchar(128)) "
            "AS database_collation, CAST(USER_NAME(s.principal_id) AS nvarchar(128)) "
            "AS schema_owner FROM sys.schemas AS s WHERE s.name=N'ontology_i2';",
            (("database_name", -9), ("principal_name", -9), ("view_definition", 4),
             ("database_collation", -9), ("schema_owner", -9)), 1),
        "state": ReadQuery(STATE_SQL, (
            ("transaction_count", 4), ("transaction_state", 5),
            ("lock_timeout_ms", 4), ("implicit_transactions", 4),
            ("isolation_level", 5)), 1),
    }
    for table in TABLES + tuple(COLUMNS):
        queries["permission:" + table] = ReadQuery(
            f"SELECT HAS_PERMS_BY_NAME(N'ontology_i2.{table}','OBJECT','SELECT') "
            "AS can_select;", (("can_select", 4),), 1)
    for key in METADATA:
        queries[key] = ReadQuery(INITIAL[key].sql, INITIAL[key].columns, 512)
    for table in TABLES:
        key = "Q13:" + table
        queries[key] = ReadQuery(INITIAL[key].sql, INITIAL[key].columns, 1)
    for table, count in DEMO_COUNTS.items():
        queries["count:" + table] = ReadQuery(
            f"SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[{table}];",
            (("row_count", -5),), 1)
        expressions, columns = [], []
        for column in COLUMNS[table]:
            quoted = f"[{column}]"
            if column in BINARY_CAPS:
                expression, kind = quoted, -4
            elif column == "row_count":
                expression, kind = quoted, 4
            elif column == "as_of_date":
                expression, kind = f"CONVERT(nvarchar(10),{quoted},23) AS {quoted}", -9
            else:
                expression = f"CAST({quoted} AS nvarchar({text_length(column)})) AS {quoted}"
                kind = -9
            expressions.append(expression)
            columns.append((column, kind))
        queries["rows:" + table] = ReadQuery(
            f"SELECT TOP ({count + 1}) " + ",".join(expressions)
            + f" FROM ontology_i2.[{table}] ORDER BY "
            + ",".join(f"[{column}]" for column in PRIMARY[table]) + ";",
            tuple(columns), count)
    return MappingProxyType(queries)


QUERIES = _registry()
CONTROLS = MappingProxyType({
    **{f"setup:{i}": sql + ";" for i, sql in enumerate(SESSION, 1)},
    "isolation": "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;",
    "begin": "BEGIN TRANSACTION;",
    "rollback": "ROLLBACK TRANSACTION;",
})
PASS = (
    ("identity",)
    + tuple("permission:" + t for t in TABLES + tuple(COLUMNS))
    + METADATA + tuple("Q13:" + t for t in TABLES)
    + tuple("count:" + t for t in COLUMNS) + tuple("rows:" + t for t in COLUMNS)
)
SEQUENCE = (tuple(k for k in CONTROLS if k.startswith("setup:"))
            + ("isolation", "state", "begin", "state")
            + PASS + PASS + ("rollback", "state"))


def query_set_sha256():
    return digest({
        "queries": {k: {"sql": v.sql, "columns": v.columns, "max_rows": v.max_rows}
                    for k, v in QUERIES.items()},
        "controls": dict(CONTROLS), "sequence": SEQUENCE,
    })


def normalize_schema(metadata, database_collation):
    """Unbound pure normalization only; no population Odbc construction."""
    from demo_read import ReadError
    try:
        if (type(database_collation) is not str or not database_collation
                or database_collation == "$database"):
            raise ReadError("schema-mismatch")
        schema = Odbc._schema(None, metadata, database_collation)
        for table in schema:
            for column in table[1]:
                if (table[0], column[0]) in DATABASE_COLLATION_COLUMNS:
                    if column[2] != database_collation:
                        raise ReadError("schema-mismatch")
                    column[2] = "$database"
        return schema
    except (DemoError, ReadError, AttributeError, LookupError, TypeError, ValueError):
        raise ReadError("schema-mismatch") from None


class ReadSession:
    """Finite state machine plus the small isolated custom-rowset decoder."""

    def __init__(self, profile, token, *, deadline, admission):
        from adapters.operator_initialization_odbc import (
            NativeODBC,
            verify_driver_registration,
            verify_installed_manager,
        )
        from demo_read import check, check_window

        self.deadline, self.admission = deadline, admission
        self.native = None
        self.index = 0
        self.transaction_deadline = None
        self.begin_possible = False
        self.trace = []
        self.check, self.check_window = check, check_window
        check_window(admission)
        manager, _ = verify_installed_manager()
        driver = verify_driver_registration()
        self.native = NativeODBC(manager, driver_path=driver)
        self.native.dispatch_deadline = min(deadline, time.monotonic() + 15)
        self.native.verify_width()
        check_window(admission)
        self.native.connect(profile, token)
        check(time.monotonic() < deadline, "timeout")

    def _cell(self, index, name, kind, operation):
        n, check = self.native, self.check
        if kind == -4:
            cap = BINARY_CAPS[name]
            buffer, indicator = n.c.create_string_buffer(cap), n.length()
            check(n.checked("SQLGetData", 3, n.stmt, n.stmt, index, -2,
                            buffer, cap, n.c.byref(indicator)) == 0, "payload-invalid")
            check(0 <= indicator.value <= cap, "bounds-exceeded")
            return bytes(buffer.raw[:indicator.value]).hex()
        value = n.get_cell(index, kind)
        if operation.startswith("rows:"):
            check(value is not None or name in ("definition_id", "evidence_kind"),
                  "payload-invalid")
        if kind == -9 and value is not None:
            check(type(value) is str, "payload-invalid")
            if not operation.startswith("Q"):
                check(len(value.encode("utf-16-le")) <= 2 * text_length(name),
                      "bounds-exceeded")
            if name in ("run_id", "import_id"):
                from adapters.demo_population_odbc import uuid_result
                value = uuid_result(value)
        return value

    def dispatch(self, operation, *, sql=None, sql_sha256=None, columns=None,
                 max_rows=None, parameters=(), _cleanup=False):
        """Reject caller SQL/shape changes before native dispatch."""
        check = self.check
        check(parameters == () and type(parameters) is tuple, "request-invalid")
        check(operation in QUERIES or operation in CONTROLS, "request-invalid")
        query = QUERIES.get(operation)
        statement = query.sql if query else CONTROLS[operation]
        check(sql is None or sql == statement, "artifact-mismatch")
        check(sql_sha256 is None or sql_sha256 == sha(statement.encode()),
              "artifact-mismatch")
        check(columns is None or columns == (query.columns if query else ()),
              "artifact-mismatch")
        check(max_rows is None or max_rows == (query.max_rows if query else 0),
              "artifact-mismatch")
        if not _cleanup:
            check(self.index < len(SEQUENCE) and operation == SEQUENCE[self.index],
                  "request-invalid")
            self.check_window(self.admission)
            self.index += 1
        else:
            check(self.begin_possible and operation in ("rollback", "state"),
                  "request-invalid")
        end = min(self.deadline, time.monotonic() + 10)
        if self.transaction_deadline is not None and not _cleanup:
            end = min(end, self.transaction_deadline)
        check(time.monotonic() < end, "timeout")
        if operation == "begin":
            self.begin_possible = True
            self.transaction_deadline = min(self.deadline, time.monotonic() + 60)
        n, started = self.native, now()
        n.dispatch_deadline = end
        c = n.c
        n.stmt = n.allocate(3, n.dbc)
        try:
            for attribute, value in ((0, 10), (27, 1)):
                n.checked("SQLSetStmtAttr", 3, n.stmt, n.stmt, attribute, c.c_void_p(value), 0)
                observed, size = n.ulength(), n.integer()
                n.checked("SQLGetStmtAttr", 3, n.stmt, n.stmt, attribute,
                          c.byref(observed), c.sizeof(observed), c.byref(size))
                check(observed.value == value, "transaction-unsupported")
            wide = n.wide_input(statement)
            n.checked("SQLExecDirectW", 3, n.stmt, n.stmt, wide, len(wide) - 1)
            count = n.small()
            n.checked("SQLNumResultCols", 3, n.stmt, n.stmt, c.byref(count))
            check(count.value == (len(query.columns) if query else 0), "payload-invalid")
            rows, charged = [], 2
            if query:
                for index, (expected_name, expected_type) in enumerate(query.columns, 1):
                    name = (n.wide * 128)()
                    length, kind, scale, nullable = (n.small() for _ in range(4))
                    size = n.ulength()
                    n.checked("SQLDescribeColW", 3, n.stmt, n.stmt, index, name, 128,
                              c.byref(length), c.byref(kind), c.byref(size),
                              c.byref(scale), c.byref(nullable))
                    check(0 <= length.value < 128 and name[length.value] == 0,
                          "payload-invalid")
                    check(c.string_at(name, length.value * 2).decode("utf-16-le") ==
                          expected_name and kind.value == expected_type, "payload-invalid")
                while True:
                    result = n.checked("SQLFetch", 3, n.stmt, n.stmt, no_data=True)
                    if result == 100:
                        break
                    check(len(rows) < query.max_rows, "bounds-exceeded")
                    row = {}
                    for index, (name, kind) in enumerate(query.columns, 1):
                        value = self._cell(index, name, kind, operation)
                        size = len(canonical({name: value}))
                        check(charged + size <= 512 * 1024, "bounds-exceeded")
                        charged += size
                        row[name] = value
                    rows.append(row)
                if query.max_rows == 1:
                    check(len(rows) == 1, "payload-invalid")
            check(n.checked("SQLMoreResults", 3, n.stmt, n.stmt, no_data=True) == 100,
                  "sql-failed")
            self.trace.append({
                "operation": operation, "sql_sha256": sha(statement.encode()),
                "started_at_utc": started, "completed_at_utc": now(),
                "count": len(rows), "rows_sha256": digest(rows),
            })
            return rows
        finally:
            if n.stmt:
                n.free(3, n.stmt)

    def cancel(self):
        if self.native is not None:
            self.native.cancel()

    def close(self):
        if self.native is not None:
            self.native.dispatch_deadline = time.monotonic() + 5
            self.native.close()


def worker(connection, inputs, deadline, cli_runner, session_factory):
    """Killable worker. Parent holds custody; no inherited ledger writes."""
    import os
    os.setsid()
    # No worker/native stdout, traceback, user ODBC profile or telemetry channel.
    null = os.open(os.devnull, os.O_RDWR)
    try:
        for descriptor in (0, 1, 2):
            os.dup2(null, descriptor)
    finally:
        if null > 2:
            os.close(null)
    import base64
    import threading

    from adapters.operator_initialization import child_environment, validate_token
    from adapters.operator_sql_preflight import OperatorConfig, _identity, run_azure_cli
    from adapters.sql_profile import GovernmentDatabaseProfile
    from demo_population import decode, utc
    from demo_read import (
        ReadError,
        check,
        check_window,
        failure_code,
        validate_capture,
    )

    environment = child_environment()
    os.environ.clear()
    os.environ.update(environment)
    session = None
    result = {"code": None, "cleanup_code": None, "rollback_confirmed": False,
              "closed": False, "passes": [], "trace": []}

    def send(value):
        connection.send_bytes(canonical(value))

    def call(function, seconds, operation):
        check_window(inputs["admission"])
        send({"event": "dispatch", "operation": operation, "seconds": seconds})
        return bounded(function, seconds)

    pending = []

    def bounded(function, seconds):
        check(not pending or pending[-1].is_set(), "cleanup-failed")
        ready, cell = threading.Event(), {}
        pending.append(ready)

        def invoke():
            try:
                cell["value"] = function()
            except BaseException as exc:  # noqa: BLE001 -- Thread must report unknown client failures/cancellation.
                cell["error"] = failure_code(exc)
            finally:
                ready.set()
        threading.Thread(target=invoke, daemon=True).start()
        check(ready.wait(max(0, min(seconds, deadline - time.monotonic()))), "timeout")
        if "error" in cell:
            raise ReadError(cell["error"])
        return cell.get("value")

    try:
        config, admission = inputs["population"], inputs["admission"]
        profile = GovernmentDatabaseProfile(**config["profile"])
        operator = OperatorConfig(profile, frozenset({(profile.host, profile.database)}),
                                  config["expected_tenant_id"],
                                  config["expected_subscription_id"])
        token = call(lambda: _identity(operator, cli_runner or run_azure_cli), 45, "identity")
        validate_token(token, operator, {"expected_user_oid": config["expected_operator_oid"]},
                       utc(now()), max(0, deadline - time.monotonic()))
        encoded = token.split(".")[1]
        claims = decode(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)), 32768)
        result["identity_comparisons"] = {
            "cloud": "AzureUSGovernment", "human_account": True,
            "tenant_id": claims["tid"], "operator_oid": claims["oid"],
            "subscription_id": config["expected_subscription_id"],
            "issuer": claims["iss"], "audience": claims["aud"],
            "expires_epoch": claims["exp"], "not_before_epoch": claims["nbf"],
            "matched": True, "claim_inspection_not_signature_verification": True,
        }
        # Identity uses the already signed-in CLI cache; SQL never uses user ODBC config.
        os.environ["HOME"] = "/dev/null"
        # Assign before native connect so partial handle acquisition is cleanable.
        if session_factory is None:
            session = ReadSession.__new__(ReadSession)
            call(lambda: session.__init__(profile, token, deadline=deadline,
                                         admission=admission), 25, "connect")
        else:
            session = call(lambda: session_factory(
                profile, token, deadline=deadline, admission=admission), 25, "connect")
        token = None

        def dispatch(operation):
            return call(lambda: session.dispatch(operation), 15, operation)

        for operation in tuple(k for k in CONTROLS if k.startswith("setup:")) + ("isolation",):
            dispatch(operation)
        idle = [{"transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
                 "implicit_transactions": 0, "isolation_level": 4}]
        active = [{**idle[0], "transaction_count": 1, "transaction_state": 1}]
        check(canonical(dispatch("state")) == canonical(idle), "transaction-unsupported")
        result["begin_possible"] = True
        transaction_end = min(deadline, time.monotonic() + 60)
        dispatch("begin")
        check(canonical(dispatch("state")) == canonical(active), "transaction-unsupported")
        for pass_index in range(2):
            capture, charged = {}, 2
            for operation in PASS:
                check(time.monotonic() < transaction_end, "timeout")
                rows = dispatch(operation)
                charged += len(canonical({operation: rows}))
                check(charged <= 512 * 1024, "bounds-exceeded")
                capture[operation] = rows
                # Incremental bounded observations survive later worker failure.
                send({"event": "observation", "pass": pass_index,
                      "operation": operation, "rows": rows})
            result["passes"].append(capture)
            validate_capture(capture, inputs)
            if pass_index:
                check(canonical(capture) == canonical(result["passes"][0]), "drift-detected")
        dispatch("rollback")
        check(canonical(dispatch("state")) == canonical(idle), "rollback-unconfirmed")
        result["rollback_confirmed"] = True
    except BaseException as exc:  # noqa: BLE001 -- Every worker failure must enter bounded rollback/cleanup.
        result["code"] = failure_code(exc)
    finally:
        send({"event": "cleanup", "seconds": 5})
        cleanup_end = time.monotonic() + 5
        # Never dispatch rollback/free concurrently with an outstanding native call.
        # Cancellation is the only allowed concurrent native operation.
        if pending and not pending[-1].is_set() and session is not None:
            threading.Thread(target=session.cancel, daemon=True).start()
            pending[-1].wait(max(0, cleanup_end - time.monotonic()))
        usable = not pending or pending[-1].is_set()
        if session is not None:
            if usable and result.get("begin_possible") and not result["rollback_confirmed"]:
                try:
                    # Cleanup alone may run after admission expiry.
                    session.deadline = cleanup_end
                    bounded(lambda: session.dispatch("rollback", _cleanup=True), 2)
                    state = bounded(lambda: session.dispatch("state", _cleanup=True), 1)
                    check(canonical(state) == canonical([{
                        "transaction_count": 0, "transaction_state": 0,
                        "lock_timeout_ms": 15000, "implicit_transactions": 0,
                        "isolation_level": 4}]), "rollback-unconfirmed")
                    result["rollback_confirmed"] = True
                except BaseException:  # noqa: BLE001 -- Unknown session rollback failures remain unconfirmed.
                    result["cleanup_code"] = "rollback-unconfirmed"
                    threading.Thread(target=session.cancel, daemon=True).start()
            try:
                check(usable, "cleanup-failed")
                bounded(session.close, max(0, cleanup_end - time.monotonic()))
                result["closed"] = True
            except BaseException:  # noqa: BLE001 -- Redact unknown session close failures; never claim closure.
                result["cleanup_code"] = result["cleanup_code"] or "cleanup-failed"
            result["trace"] = getattr(session, "trace", [])
        result["code"] = result["code"] or result["cleanup_code"]
        result.pop("passes", None)  # Parent has bounded incremental observations.
        send({"event": "finished", "result": result})
        connection.close()
