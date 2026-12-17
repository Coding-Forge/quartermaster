"""Closed Driver 18 registry and native typed bindings for §19.9 only.

No population/reader adapter is imported. NativeODBC is used solely for ABI,
driver admission, handles, checked calls, diagnostics and scalar retrieval.
Its initializer dispatcher is never invoked.
"""

import re
import time
from dataclasses import dataclass
from types import MappingProxyType
from uuid import UUID

from adapters.operator_initialization_queries import QUERIES as INITIAL
from adapters.operator_initialization_queries import TABLES as ORIGINAL
from demo_publication import (
    NEW_COLUMNS,
    OLD_COLUMNS,
    OLD_COUNTS,
    PRIMARY,
    canonical,
    check,
    check_window,
    digest,
    exact,
    sha,
    utc,
    uuid,
)

NEW_TABLES = tuple(NEW_COLUMNS)
METADATA = ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
            "Q11a", "Q11b", "Q12a", "Q12b")
COUNTS = {**OLD_COUNTS, **dict(zip(NEW_COLUMNS, (1, 3, 1), strict=True))}
STATE_SQL = (
    "DECLARE @entry_count int = @@TRANCOUNT; "
    "DECLARE @entry_state smallint = XACT_STATE(); "
    "SELECT @entry_count AS transaction_count, @entry_state AS transaction_state, "
    "@@LOCK_TIMEOUT AS lock_timeout_ms, "
    "CAST(CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS int) AS implicit_transactions, "
    "transaction_isolation_level AS isolation_level, "
    "CAST(CASE WHEN (@@OPTIONS & 16384)=16384 THEN 1 ELSE 0 END AS int) AS xact_abort "
    "FROM sys.dm_exec_sessions WHERE session_id=@@SPID;"
)
SETUP = (
    "SET IMPLICIT_TRANSACTIONS OFF;", "SET LOCK_TIMEOUT 15000;",
    "SET ANSI_NULLS ON;", "SET ANSI_PADDING ON;", "SET ANSI_WARNINGS ON;",
    "SET ARITHABORT ON;", "SET CONCAT_NULL_YIELDS_NULL ON;", "SET QUOTED_IDENTIFIER ON;",
    "SET NUMERIC_ROUNDABORT OFF;", "SET XACT_ABORT ON;",
    "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;",
)
CONTROLS = MappingProxyType({
    **{f"setup:{i}": value for i, value in enumerate(SETUP, 1)},
    "begin": "BEGIN TRANSACTION;", "commit": "COMMIT TRANSACTION;",
    "rollback": "ROLLBACK TRANSACTION;",
})
INSERTS = MappingProxyType({
    table: f"INSERT INTO ontology_i2.[{table}] ("
    + ",".join("[" + c + "]" for c in columns) + ") VALUES ("
    + ",".join("?" for _ in columns) + ")"
    for table, columns in NEW_COLUMNS.items()
})
UUID_COLUMNS = frozenset((
    "workflow_id", "install_run_id", "run_id", "import_id", "release_id",
    "event_id", "validation_event_id", "review_event_id", "publication_event_id",
))


@dataclass(frozen=True)
class PublicationQuery:
    sql: str
    columns: tuple[tuple[str, int], ...]
    max_rows: int


def binary_cap(table, name):
    if name == "manifest_bytes":
        return 131072 if table == "DemoImportReceipt" else 32768
    return {"raw_bytes": 65536, "canonical_bytes": 65536, "catalog_bytes": 65536,
            "record_bytes": 8192, "key_bytes": 2048, "event_bytes": 32768,
            "record_snapshot_bytes": 8192}[name]


def column_type(table, name):
    """Declared INSERT type, capacity and nullability; no inference from values."""
    nullable = table == "DemoPublicationEvent" and name == "previous_event_sha256"
    if name.endswith("_bytes"):
        return (-3, binary_cap(table, name), False)
    if name in UUID_COLUMNS:
        return (-11, 36, False)
    if name in ("singleton", "event_sequence"):
        return (-6, 3, False)
    if name.endswith("_sha256"):
        return (1, 64, nullable)
    if name in ("catalog_id", "catalog_version"):
        return (-9, 128, False)
    return (12, 64 if name == "extension_id" else 32, False)


def text_length(name):
    if name in UUID_COLUMNS:
        return 36
    if name.endswith("_sha256"):
        return 64
    if name == "as_of_date":
        return 10
    if name in ("installed_at_utc", "recorded_at_utc", "event_kind"):
        return 32
    if name in ("extension_id", "checkpoint", "status", "record_kind", "evidence_kind"):
        return 64
    return 128


def _queries():
    result = {
        "identity": PublicationQuery(
            "SELECT CAST(DB_NAME() AS nvarchar(128)) AS database_name, "
            "CAST(USER_NAME() AS nvarchar(128)) AS principal_name, "
            "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION') AS view_definition, "
            "CAST(DATABASEPROPERTYEX(DB_NAME(),'Collation') AS nvarchar(128)) "
            "AS database_collation, CAST(USER_NAME(s.principal_id) AS nvarchar(128)) "
            "AS schema_owner, HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE TABLE') "
            "AS create_table, HAS_PERMS_BY_NAME(N'ontology_i2','SCHEMA','ALTER') AS alter_schema "
            "FROM sys.schemas AS s WHERE s.name=N'ontology_i2';",
            (("database_name", -9), ("principal_name", -9), ("view_definition", 4),
             ("database_collation", -9), ("schema_owner", -9), ("create_table", 4),
             ("alter_schema", 4)), 1),
        "state": PublicationQuery(STATE_SQL, (
            ("transaction_count", 4), ("transaction_state", 5),
            ("lock_timeout_ms", 4), ("implicit_transactions", 4),
            ("isolation_level", 5), ("xact_abort", 4)), 1),
        "modules": PublicationQuery(
            "SELECT TOP (513) t.object_id,t.parent_id,t.name,t.is_disabled,"
            "t.is_instead_of_trigger,m.definition,m.uses_ansi_nulls,m.uses_quoted_identifier,"
            "m.is_schema_bound,m.execute_as_principal_id FROM sys.triggers AS t "
            "JOIN sys.sql_modules AS m ON m.object_id=t.object_id "
            "WHERE t.parent_class=1 AND t.is_ms_shipped=0 "
            "AND OBJECT_SCHEMA_NAME(t.object_id)=N'ontology_i2' ORDER BY t.name,t.object_id;",
            (("object_id", 4), ("parent_id", 4), ("name", -9), ("is_disabled", -7),
             ("is_instead_of_trigger", -7), ("definition", -9), ("uses_ansi_nulls", -7),
             ("uses_quoted_identifier", -7), ("is_schema_bound", -7),
             ("execute_as_principal_id", 4)), 512),
        "lock:extension": PublicationQuery(
            "SELECT [singleton] FROM ontology_i2.[DemoPublicationExtension] "
            "WITH (UPDLOCK,HOLDLOCK) WHERE [singleton]=1;", (("singleton", -6),), 1),
        "lock:events": PublicationQuery(
            "SELECT TOP (4) [event_sequence] FROM ontology_i2.[DemoPublicationEvent] "
            "WITH (UPDLOCK,HOLDLOCK) ORDER BY [event_sequence];", (("event_sequence", -6),), 3),
        "lock:release": PublicationQuery(
            "SELECT TOP (2) [catalog_id],[catalog_version] FROM ontology_i2.[DemoPublishedCatalog] "
            "WITH (UPDLOCK,HOLDLOCK) ORDER BY [catalog_id],[catalog_version];",
            (("catalog_id", -9), ("catalog_version", -9)), 1),
    }
    for table in ORIGINAL + tuple(OLD_COLUMNS) + NEW_TABLES:
        result["permission:" + table] = PublicationQuery(
            f"SELECT HAS_PERMS_BY_NAME(N'ontology_i2.{table}','OBJECT','SELECT') AS can_select,"
            f"HAS_PERMS_BY_NAME(N'ontology_i2.{table}','OBJECT','INSERT') AS can_insert;",
            (("can_select", 4), ("can_insert", 4)), 1)
    for key in METADATA:
        result[key] = PublicationQuery(INITIAL[key].sql, INITIAL[key].columns, 512)
    for table in ORIGINAL:
        key = "Q13:" + table
        result[key] = PublicationQuery(INITIAL[key].sql, INITIAL[key].columns, 1)
    for table, columns in {**OLD_COLUMNS, **NEW_COLUMNS}.items():
        cap = COUNTS[table]
        result["count:" + table] = PublicationQuery(
            f"SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[{table}];",
            (("row_count", -5),), 1)
        expressions, kinds = [], []
        for name in columns:
            quoted = "[" + name + "]"
            if name.endswith("_bytes"):
                expression, kind = quoted, -3
            elif name == "row_count":
                expression, kind = quoted, 4
            elif name in ("singleton", "event_sequence"):
                expression, kind = quoted, -6
            elif name == "as_of_date":
                expression, kind = f"CONVERT(nvarchar(10),{quoted},23) AS {quoted}", -9
            else:
                expression = f"CAST({quoted} AS nvarchar({text_length(name)})) AS {quoted}"
                kind = -9
            expressions.append(expression)
            kinds.append((name, kind))
        result["rows:" + table] = PublicationQuery(
            f"SELECT TOP ({cap + 1}) " + ",".join(expressions)
            + f" FROM ontology_i2.[{table}] ORDER BY "
            + ",".join("[" + k + "]" for k in PRIMARY[table]) + ";", tuple(kinds), cap)
    return MappingProxyType(result)


QUERIES = _queries()
PRE_PASS = (
    ("identity",) + tuple("permission:" + t for t in ORIGINAL + tuple(OLD_COLUMNS))
    + METADATA + ("modules",) + tuple("Q13:" + t for t in ORIGINAL)
    + tuple("count:" + t for t in OLD_COLUMNS) + tuple("rows:" + t for t in OLD_COLUMNS)
)
PASS = (
    ("identity",) + tuple("permission:" + t for t in ORIGINAL + tuple(OLD_COLUMNS) + NEW_TABLES)
    + METADATA + ("modules",) + tuple("Q13:" + t for t in ORIGINAL)
    + tuple("count:" + t for t in OLD_COLUMNS) + tuple("rows:" + t for t in OLD_COLUMNS)
    + tuple("count:" + t for t in NEW_TABLES) + tuple("rows:" + t for t in NEW_TABLES)
)


def registry_document():
    return {
        "queries": {k: {"sql_sha256": sha(q.sql.encode("ascii")),
                        "columns": [list(c) for c in q.columns],
                        "max_rows": q.max_rows} for k, q in QUERIES.items()},
        "controls": {k: sha(v.encode("ascii")) for k, v in CONTROLS.items()},
        "inserts": {k: sha(v.encode("ascii")) for k, v in INSERTS.items()},
        "pre_install_pass": list(PRE_PASS), "installed_pass": list(PASS),
        "bindings": {t: {c: list(column_type(t, c)) for c in cols}
                     for t, cols in NEW_COLUMNS.items()},
        "lock_order": ["lock:extension", "lock:events", "lock:release"],
    }


def query_set_sha256():
    return digest(registry_document())


def validate_capture_shape(capture, *, installed=True):
    operations = PASS if installed else PRE_PASS
    exact(capture, " ".join(operations))
    charged = 0
    for operation in operations:
        query = QUERIES[operation]
        rows = capture[operation]
        check(type(rows) is list and len(rows) <= query.max_rows, "bounds-exceeded")
        for row in rows:
            exact(row, " ".join(k for k, _ in query.columns))
            for name, kind in query.columns:
                value = row[name]
                check(value is None or
                      type(value) is (str if kind in (1, -9, -3) else
                                      bool if kind == -7 else int))
        charged += len(canonical({operation: rows}))
        check(charged <= 768 * 1024, "bounds-exceeded")


def _expression(value):
    """Finite CHECK AST: parentheses and AND/OR precedence remain meaningful."""
    check(type(value) is str and len(value) <= 16384, "schema-mismatch")
    raw = re.findall(r"N?'(?:''|[^'])*'|\[[^\]]+\]|[A-Za-z_][A-Za-z_0-9]*|\d+|>=|<=|<>|[^\s]",
                     value)
    check(len(raw) <= 4096, "schema-mismatch")
    depth = 0
    for token in raw:
        if token == "(":
            depth += 1
            check(depth <= 32, "schema-mismatch")
        elif token == ")":
            depth -= 1
            check(depth >= 0, "schema-mismatch")
    check(depth == 0, "schema-mismatch")
    tokens = [t if t.startswith(("'", "N'")) else
              t[1:-1].lower() if t.startswith("[") else t.lower() for t in raw]
    position = 0

    def peek(token):
        return position < len(tokens) and tokens[position] == token

    def take(token=None):
        nonlocal position
        check(position < len(tokens), "schema-mismatch")
        result = tokens[position]
        check(token is None or token == result, "schema-mismatch")
        position += 1
        return result

    def atom():
        if peek("("):
            take("(")
            result = disjunction()
            take(")")
            return result
        token = take()
        if token.startswith(("'", "N'")):
            return ("literal", token[token.index("'") + 1:-1].replace("''", "'"))
        if token.isdigit():
            return ("integer", int(token))
        if peek("("):
            check(token == "datalength", "schema-mismatch")
            take("(")
            result = atom()
            take(")")
            return ("datalength", result)
        check(re.fullmatch("[a-z_][a-z_0-9]*", token) is not None, "schema-mismatch")
        return ("column", token)

    def comparison():
        left = atom()
        if peek("is"):
            take("is")
            negate = peek("not")
            if negate:
                take("not")
            take("null")
            return ("is-not-null" if negate else "is-null", left)
        if peek("between"):
            take("between")
            lower = atom()
            take("and")
            upper = atom()
            return ("and", ((">=", left, lower), ("<=", left, upper)))
        negate = peek("not")
        if negate:
            take("not")
        if peek("like"):
            take("like")
            return ("not-like" if negate else "like", left, atom())
        check(not negate, "schema-mismatch")
        if position < len(tokens) and tokens[position] in ("=", ">=", "<=", ">", "<", "<>"):
            return (take(), left, atom())
        return left

    def join(kind, members):
        flattened = []
        for member in members:
            flattened.extend(member[1] if member[0] == kind else (member,))
        return (kind, tuple(flattened)) if len(flattened) > 1 else flattened[0]

    def negation():
        if not peek("not"):
            return comparison()
        take("not")
        check(not peek("not"), "schema-mismatch")
        operand = comparison()
        check(operand[0] == "like" and operand[1][0] == "column"
              and operand[2][0] == "literal", "schema-mismatch")
        return ("not-like", operand[1], operand[2])

    def conjunction():
        members = [negation()]
        while peek("and"):
            take("and")
            members.append(negation())
        return join("and", members)

    def disjunction():
        members = [conjunction()]
        while peek("or"):
            take("or")
            members.append(conjunction())
        return join("or", members)

    result = disjunction()
    check(position == len(tokens), "schema-mismatch")
    return result


def validate_metadata(capture, inputs, *, installed):
    """Original raw metadata stays byte-equivalent, including database-wide Q12b."""
    retained = inputs["reconciliation"]["observations"][0]["metadata"]
    old_objects = {r["object_id"] for r in retained["Q5"]}
    new_objects = [r for r in capture["Q5"] if r["object_id"] not in old_objects]
    if not installed:
        check(not new_objects and capture["modules"] == [], "existing-target")
        for key in METADATA:
            check(capture[key] == retained[key], "schema-mismatch")
        return
    objects = {r["object_id"]: r for r in new_objects}
    check(len(objects) == len(new_objects), "schema-mismatch")
    table_ids = {r["name"]: r["object_id"] for r in new_objects if r["type"].rstrip() == "U"}
    check(set(table_ids) == set(NEW_TABLES), "schema-mismatch")
    new_ids = set(objects)
    check({r["object_id"] for r in capture["Q3"] if r["object_id"] in new_ids} == new_ids,
          "schema-mismatch")

    def checked_object(oid, name, kind, parent):
        check(oid in objects and objects[oid]["name"] == name
              and objects[oid]["type"].rstrip() == kind
              and objects[oid]["parent_object_id"] == parent, "schema-mismatch")
    for key in METADATA:
        rows = capture[key]
        if key == "Q12b":
            retained_ids = {r["object_id"] for r in retained[key]}
            check([r for r in rows if r["object_id"] in retained_ids] == retained[key],
                  "schema-mismatch")
            extras = [r for r in rows if r["object_id"] not in retained_ids]
            check(len({r["object_id"] for r in rows}) == len(rows)
                  and all(r["parent_id"] in table_ids.values()
                          and r["internal_type"] in inputs["manifest"]["allowed_internal_types"]
                          for r in extras), "schema-mismatch")
        elif key in ("Q2", "Q4", "Q12a"):
            check(rows == retained[key], "schema-mismatch")
        else:
            id_column = "parent_object_id" if key in ("Q7", "Q8", "Q9", "Q10") else "object_id"
            check([r for r in rows if r[id_column] not in new_ids] == retained[key],
                  "schema-mismatch")
    expected_names = set(NEW_TABLES)
    schema_id = retained["Q2"][0]["schema_id"]
    for table, table_id in table_ids.items():
        obj = objects[table_id]
        check(obj["principal_id"] is None and obj["parent_object_id"] == 0,
              "schema-mismatch")
        spec = inputs["manifest"]["new_inventory"][table]
        columns = [r for r in capture["Q6"] if r["object_id"] == table_id]
        check(len(columns) == len(NEW_COLUMNS[table]), "schema-mismatch")
        names = {}
        for ordinal, (column, expected) in enumerate(zip(columns, spec["columns"], strict=True), 1):
            names[ordinal] = column["name"]
            check(column["column_id"] == ordinal and column["name"] == expected["name"]
                  and column["type_schema"] == "sys"
                  and column["system_type_id"] == column["user_type_id"]
                  and column["type_name"] == expected["type"]
                  and column["max_length"] == expected["max_length"]
                  and column["precision"] == expected["precision"] and column["scale"] == 0
                  and column["collation_name"] == expected["collation"]
                  and column["is_nullable"] is expected["nullable"]
                  and not any(column[k] for k in (
                      "is_identity", "is_computed", "is_rowguidcol", "is_sparse",
                      "default_object_id", "rule_object_id", "generated_always_type")),
                  "schema-mismatch")
        keys = [r for r in capture["Q7"] if r["parent_object_id"] == table_id]
        check(len(keys) == len(spec["keys"]), "schema-mismatch")
        indexes = [r for r in capture["Q11a"] if r["object_id"] == table_id]
        check(len(indexes) == len(keys), "schema-mismatch")
        for key in keys:
            checked_object(key["object_id"], key["name"], key["type"], table_id)
            expected_names.add(key["name"])
            check(key["name"] in spec["keys"] and not key["is_system_named"],
                  "schema-mismatch")
            expected = spec["keys"][key["name"]]
            check(key["type"] == expected["type"], "schema-mismatch")
            idx = [r for r in indexes if r["index_id"] == key["unique_index_id"]]
            check(len(idx) == 1, "schema-mismatch")
            idx = idx[0]
            check(idx["name"] == key["name"] and idx["is_unique"] is True
                  and idx["type"] == (1 if key["type"] == "PK" else 2)
                  and idx["is_primary_key"] is (key["type"] == "PK")
                  and idx["is_unique_constraint"] is (key["type"] == "UQ")
                  and idx["filter_definition"] is None
                  and not any(idx[k] for k in (
                      "has_filter", "is_disabled", "is_hypothetical", "ignore_dup_key")),
                  "schema-mismatch")
            members = [r for r in capture["Q11b"]
                       if r["object_id"] == table_id and r["index_id"] == idx["index_id"]]
            check([names[r["column_id"]] for r in members] == expected["columns"]
                  and [r["index_column_id"] for r in members] == list(range(1, len(members) + 1))
                  and [r["key_ordinal"] for r in members] == list(range(1, len(members) + 1))
                  and all(not r["is_included_column"] and not r["is_descending_key"]
                          for r in members), "schema-mismatch")
        check(all((r["object_id"], r["index_id"]) in
                  {(table_id, i["index_id"]) for i in indexes}
                  for r in capture["Q11b"] if r["object_id"] == table_id), "schema-mismatch")
        checks = [r for r in capture["Q8"] if r["parent_object_id"] == table_id]
        check(len(checks) == len(spec["checks"]), "schema-mismatch")
        for constraint in checks:
            checked_object(constraint["object_id"], constraint["name"], "C", table_id)
            expected_names.add(constraint["name"])
            check(constraint["name"] in spec["checks"]
                  and not any(constraint[k] for k in (
                      "is_disabled", "is_not_trusted", "is_not_for_replication", "is_system_named"))
                  and _expression(constraint["definition"]) ==
                  _expression(spec["checks"][constraint["name"]]), "schema-mismatch")
        foreign = [r for r in capture["Q9"] if r["parent_object_id"] == table_id]
        check(len(foreign) == len(spec["foreign_keys"]), "schema-mismatch")
        for fk in foreign:
            checked_object(fk["object_id"], fk["name"], "F", table_id)
            expected_names.add(fk["name"])
            check(fk["name"] in spec["foreign_keys"] and not any(fk[k] for k in (
                "delete_referential_action", "update_referential_action", "is_disabled",
                "is_not_trusted", "is_not_for_replication", "is_system_named")), "schema-mismatch")
            expected = spec["foreign_keys"][fk["name"]]
            ref_id = table_ids[expected["table"]]
            check(fk["referenced_object_id"] == ref_id, "schema-mismatch")
            ref_columns = {r["column_id"]: r["name"] for r in capture["Q6"]
                           if r["object_id"] == ref_id}
            members = [r for r in capture["Q10"] if r["constraint_object_id"] == fk["object_id"]]
            check([names[r["parent_column_id"]] for r in members] == expected["columns"]
                  and [r["constraint_column_id"] for r in members] ==
                  list(range(1, len(members) + 1))
                  and [ref_columns[r["referenced_column_id"]] for r in members] ==
                  expected["references"], "schema-mismatch")
            ref_index_members = [r for r in capture["Q11b"]
                                 if r["object_id"] == ref_id and r["index_id"] == fk["key_index_id"]]
            check([ref_columns[r["column_id"]] for r in ref_index_members] ==
                  expected["references"], "schema-mismatch")
        check(all(r["constraint_object_id"] in {fk["object_id"] for fk in foreign}
                  for r in capture["Q10"] if r["parent_object_id"] == table_id),
              "schema-mismatch")
        trigger_name = "TR_" + table + "_AppendOnly"
        expected_names.add(trigger_name)
        modules = [r for r in capture["modules"] if r["name"] == trigger_name]
        check(len(modules) == 1, "schema-mismatch")
        module = modules[0]
        checked_object(module["object_id"], trigger_name, "TR", table_id)
        check(module["parent_id"] == table_id and module["is_disabled"] is False
              and module["is_instead_of_trigger"] is False and module["uses_ansi_nulls"] is True
              and module["uses_quoted_identifier"] is True and module["is_schema_bound"] is False
              and module["execute_as_principal_id"] is None
              and module["definition"].strip() == inputs["manifest"]["triggers"][table],
              "schema-mismatch")
    check({r["name"] for r in new_objects} == expected_names
          and all(r["principal_id"] is None and r["type"].rstrip() in ("U", "PK", "UQ", "C", "F", "TR")
                  for r in new_objects), "schema-mismatch")
    check(all(r["schema_id"] == schema_id and not r["is_ms_shipped"]
              for r in capture["Q3"] if r["object_id"] in new_ids)
          and len(capture["modules"]) == 3, "schema-mismatch")
    if "installed_capture" in inputs:
        for key in METADATA + ("modules",):
            check(capture[key] == inputs["installed_capture"][key],
                  "drift-detected" if inputs.get("recovery") else "schema-mismatch")


class PublicationSession:
    def __init__(self, profile, token, *, deadline, permit, owner=None, slices=()):
        from adapters.operator_initialization_odbc import (
            NativeODBC,
            verify_driver_registration,
            verify_installed_manager,
        )
        self.deadline, self.permit, self.owner = deadline, permit, owner
        self.native = None
        self.transaction_deadline = None
        self.begin_possible = False
        self.owned_transaction_seen = False
        self.commit_attempted = False
        self.setup_index = 0
        self.ddl_index = 0
        self.insert_index = 0
        self.slices = tuple(slices)
        try:
            check_window(permit, owner)
            manager, _ = verify_installed_manager()
            driver = verify_driver_registration()
            self.native = NativeODBC(manager, driver_path=driver)
            self.native.dispatch_deadline = min(deadline, time.monotonic() + 15)
            self.native.verify_width()
            self.native.connect(profile, token)
        except BaseException:
            if self.native is not None:
                self.native.close()
            raise

    def _parameter(self, table, column, value, ordinal):
        n, c = self.native, self.native.c
        sql_type, size, nullable = column_type(table, column)
        indicator = n.length()
        if value is None:
            check(nullable, "payload-invalid")
            buffer, c_type, length = c.create_string_buffer(1), 1, 1
            indicator.value = -1  # SQL_NULL_DATA; only event 1 predecessor.
        elif sql_type == -3:
            check(type(value) is str and 0 < len(value) <= 2 * size and len(value) % 2 == 0
                  and re.fullmatch("[0-9a-f]+", value) is not None)
            raw = bytes.fromhex(value)
            buffer, c_type, length = c.create_string_buffer(raw, len(raw)), -2, len(raw)
            indicator.value = length
        elif sql_type == -6:
            check(type(value) is int and 1 <= value <= (3 if column == "event_sequence" else 1))
            buffer, c_type, length = c.c_ubyte(value), -28, 1
            indicator.value = 1
        else:
            check(type(value) is str and "\0" not in value and len(value) <= size)
            if sql_type == -11:
                uuid(value)
            if column.endswith("_sha256"):
                check(re.fullmatch("[0-9a-f]{64}", value) is not None)
            raw = value.encode("utf-16-le" if sql_type == -9 else "ascii", "strict")
            check(len(raw) <= size * (2 if sql_type == -9 else 1), "bounds-exceeded")
            c_type = -8 if sql_type == -9 else 1
            buffer = c.create_string_buffer(raw + (b"\0\0" if c_type == -8 else b"\0"))
            length, indicator.value = c.sizeof(buffer), len(raw)
        n.checked("SQLBindParameter", 3, n.stmt, n.stmt, ordinal, 1, c_type,
                  sql_type, size, 0, c.byref(buffer), length, c.byref(indicator))
        return buffer, indicator

    def dispatch(self, operation, *, row=None, cleanup=False):
        check(operation in QUERIES or operation in CONTROLS
              or operation in tuple("insert:" + t for t in NEW_TABLES)
              or operation in tuple(f"ddl:{i}" for i in range(1, 7)), "request-invalid")
        if not cleanup:
            check_window(self.permit, self.owner)
        else:
            check(operation in ("rollback", "state") and self.owned_transaction_seen,
                  "request-invalid")
        check(time.monotonic() < self.deadline + (5 if cleanup else 0), "timeout")
        if operation.startswith("setup:"):
            self.setup_index += 1
            check(self.setup_index <= len(SETUP) and operation == f"setup:{self.setup_index}"
                  and not self.begin_possible, "request-invalid")
        elif operation not in ("state", "rollback"):
            check(self.setup_index == len(SETUP), "transaction-unsupported")
        if operation == "begin":
            check(not self.begin_possible, "transaction-unsupported")
            self.begin_possible = True
            self.owned_transaction_seen = True
            self.transaction_deadline = min(self.deadline, time.monotonic() + 60)
        if operation == "commit":
            check(self.begin_possible and self.permit["mode"] in ("validate-current", "publish")
                  and not self.commit_attempted, "request-invalid")
            self.commit_attempted = True
        table = None
        query = QUERIES.get(operation)
        if operation.startswith("insert:"):
            table = operation.split(":", 1)[1]
            allowed = {
                "install": ("DemoPublicationExtension",),
                "validate-current": ("DemoPublicationEvent",),
                "publish": ("DemoPublicationEvent", "DemoPublicationEvent", "DemoPublishedCatalog"),
            }.get(self.permit["mode"], ())
            check(self.insert_index < len(allowed) and table == allowed[self.insert_index],
                  "request-invalid")
            check((self.permit["mode"] == "install" and self.ddl_index == 6 and not self.begin_possible)
                  or self.begin_possible, "transaction-unsupported")
            self.insert_index += 1
            exact(row, " ".join(NEW_COLUMNS[table]))
            if table == "DemoPublicationEvent":
                sequence = 1 if self.permit["mode"] == "validate-current" else self.insert_index + 1
                check(type(row["event_sequence"]) is int and row["event_sequence"] == sequence
                      and row["event_kind"] == ("validated", "review-accepted", "published")[sequence - 1]
                      and (row["previous_event_sha256"] is None) == (sequence == 1))
            statement = INSERTS[table]
            if table == "DemoPublicationExtension":
                statement = self.slices[6]
        elif operation.startswith("ddl:"):
            check(self.permit["mode"] == "install" and not self.begin_possible
                  and len(self.slices) == 7 and operation == f"ddl:{self.ddl_index + 1}",
                  "request-invalid")
            statement = self.slices[self.ddl_index]
            self.ddl_index += 1
        else:
            check(row is None, "request-invalid")
            statement = query.sql if query else CONTROLS[operation]
        n = self.native
        window_owner = self.owner if self.permit["mode"] == "publish" else None
        n.permit_windows = () if cleanup else tuple(
            (utc(w["not_before_utc"]), utc(w["expires_utc"]))
            for w in ((self.permit,) if window_owner is None else (self.permit, window_owner)))
        n.dispatch_deadline = min(self.deadline + (5 if cleanup else 0), time.monotonic() + 15)
        if self.transaction_deadline is not None and not cleanup:
            n.dispatch_deadline = min(n.dispatch_deadline, self.transaction_deadline)
        if cleanup:
            n.permit_windows = ()
        c, bound = n.c, []
        n.stmt = n.allocate(3, n.dbc)
        try:
            for attribute, value in ((0, 15), (27, 1)):
                n.checked("SQLSetStmtAttr", 3, n.stmt, n.stmt, attribute, c.c_void_p(value), 0)
                observed, length = n.ulength(), n.integer()
                n.checked("SQLGetStmtAttr", 3, n.stmt, n.stmt, attribute,
                          c.byref(observed), c.sizeof(observed), c.byref(length))
                check(observed.value == value, "transaction-unsupported")
            if table is not None:
                for ordinal, name in enumerate(NEW_COLUMNS[table], 1):
                    bound.append(self._parameter(table, name, row[name], ordinal))
            wide = n.wide_input(statement)
            n.checked("SQLExecDirectW", 3, n.stmt, n.stmt, wide, len(wide) - 1)
            count = n.small()
            n.checked("SQLNumResultCols", 3, n.stmt, n.stmt, c.byref(count))
            check(count.value == (len(query.columns) if query else 0), "payload-invalid")
            if query:
                for ordinal, (name, kind) in enumerate(query.columns, 1):
                    text = (n.wide * 129)()
                    size, sql_type, digits, nullable = n.small(), n.small(), n.small(), n.small()
                    capacity = n.ulength()
                    n.checked("SQLDescribeColW", 3, n.stmt, n.stmt, ordinal, text, 129,
                              c.byref(size), c.byref(sql_type), c.byref(capacity),
                              c.byref(digits), c.byref(nullable))
                    check(0 < size.value < 129 and text[size.value] == 0
                          and c.string_at(text, size.value * 2).decode("utf-16-le") == name
                          and sql_type.value == kind, "payload-invalid")
            rows, charged = [], 0
            if query:
                while True:
                    result = n.checked("SQLFetch", 3, n.stmt, n.stmt, no_data=True)
                    if result == 100:
                        break
                    check(len(rows) < query.max_rows, "bounds-exceeded")
                    values = {}
                    for ordinal, (name, kind) in enumerate(query.columns, 1):
                        if kind == -3:
                            source_table = operation.split(":", 1)[1]
                            cap = binary_cap(source_table, name)
                            buffer, indicator = c.create_string_buffer(cap), n.length()
                            n.checked("SQLGetData", 3, n.stmt, n.stmt, ordinal, -2,
                                      buffer, cap, c.byref(indicator))
                            check(0 < indicator.value <= cap, "bounds-exceeded")
                            value = bytes(buffer.raw[:indicator.value]).hex()
                        else:
                            value = n.get_cell(ordinal, kind)
                        if operation.startswith("rows:"):
                            check(value is not None or name in (
                                "definition_id", "evidence_kind", "previous_event_sha256"))
                            if kind == -9 and value is not None:
                                check(len(value.encode("utf-16-le")) <= 2 * text_length(name),
                                      "bounds-exceeded")
                                if name in UUID_COLUMNS:
                                    check(len(value) == 36 and str(UUID(value)) == value.lower())
                                    value = value.lower()
                        values[name] = value
                    charged += len(canonical(values))
                    check(charged <= 512 * 1024, "bounds-exceeded")
                    rows.append(values)
            check(n.checked("SQLMoreResults", 3, n.stmt, n.stmt,
                            no_data=True) == 100, "sql-failed")
            if operation in ("commit", "rollback"):
                self.begin_possible = False
                self.transaction_deadline = None
            return rows
        finally:
            if n.stmt:
                n.free(3, n.stmt)
                n.stmt = n.handle()
            bound.clear()  # Parameter buffers must survive statement completion.

    def cancel(self):
        if self.native is not None:
            self.native.cancel()

    def close(self):
        if self.native is not None:
            self.native.close()
