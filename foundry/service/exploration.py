"""Default-off, delegated read-only exploration of configured Fabric views."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
import json
import os
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from delegated_chat import HostedChatSettings
from delegated_identity import canonical_guid, exchange_token
from delegated_probe import vault_certificate_credential
from exposure import connect_with_token


MAX_SQL_LENGTH = 1024
MAX_VIEWS = 8
MAX_COLUMNS = 16
MAX_ROWS = 100
MAX_BYTES = 32000
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
SCALAR_TYPES = {"bigint", "bit", "date", "int", "smallint", "tinyint"}
TEXT_TYPES = {"char", "nchar", "varchar", "nvarchar"}


class UnsupportedQuery(ValueError):
    pass


@dataclass(frozen=True)
class ExplorationSettings(HostedChatSettings):
    allowed_user_ids: tuple
    views: tuple

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.allowed_user_ids, tuple) or not 1 <= len(self.allowed_user_ids) <= 16:
            raise ValueError("Configure a nonempty exploration admission list of at most 16 users.")
        users = tuple(canonical_guid(value) for value in self.allowed_user_ids)
        object.__setattr__(self, "allowed_user_ids", users)
        if (
            not isinstance(self.views, tuple) or not 1 <= len(self.views) <= MAX_VIEWS
            or any(not isinstance(view, str) or not IDENTIFIER.fullmatch(view) for view in self.views)
            or len({view.lower() for view in self.views}) != len(self.views)
        ):
            raise ValueError("Configure distinct unqualified exploration view names.")


def settings_from_environment(tenant_id, api_client_id):
    def configured_list(name):
        values = json.loads(os.environ[name])
        if not isinstance(values, list):
            raise ValueError(f"{name} must be a JSON list.")
        return tuple(values)

    enabled = os.environ.get("QUARTERMASTER_EXPLORATION_ENABLED", "false")
    if enabled not in ("true", "false"):
        raise ValueError("QUARTERMASTER_EXPLORATION_ENABLED must be true or false.")
    if enabled == "false":
        return None
    settings = ExplorationSettings(
        tenant_id, api_client_id,
        os.environ["QUARTERMASTER_EXPLORATION_SQL_SERVER"],
        os.environ["QUARTERMASTER_EXPLORATION_SQL_DATABASE"],
        os.environ["QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL"],
        configured_list("QUARTERMASTER_EXPLORATION_ALLOWED_USER_IDS"),
        configured_list("QUARTERMASTER_EXPLORATION_VIEWS"),
    )
    if (
        settings.sql_server.lower() == os.environ["QUARTERMASTER_SQL_SERVER"].strip().lower()
        and settings.sql_database.strip().lower() == os.environ["QUARTERMASTER_SQL_DATABASE"].strip().lower()
    ):
        raise ValueError("Exploration requires a separate Fabric SQL database from /ask.")
    return settings


def shape(node, kind, *allowed_args):
    if type(node) is not kind or any(
        value and key not in allowed_args for key, value in node.args.items()
    ):
        raise UnsupportedQuery()
    return node


def identifier(node):
    node = shape(node, exp.Identifier, "this", "quoted")
    if not IDENTIFIER.fullmatch(node.name):
        raise UnsupportedQuery()
    return node.name.lower()


def column(node):
    return identifier(shape(node, exp.Column, "this").this)


def parse_query(sql, allowed_views):
    if not isinstance(sql, str) or not 1 <= len(sql) <= MAX_SQL_LENGTH:
        raise UnsupportedQuery()
    try:
        parsed = sqlglot.parse(sql, read="tsql")
    except (SqlglotError, RecursionError):
        raise UnsupportedQuery() from None
    if len(parsed) != 1:
        raise UnsupportedQuery()
    select = shape(parsed[0], exp.Select, "expressions", "from_", "where")
    source = shape(select.args.get("from_"), exp.From, "this")
    table = shape(source.this, exp.Table, "this", "db")
    view = identifier(table.this)
    if identifier(table.args.get("db")) != "dbo" or view not in allowed_views:
        raise UnsupportedQuery()
    columns = tuple(column(item) for item in select.expressions)
    if not 1 <= len(columns) <= MAX_COLUMNS or len(set(columns)) != len(columns):
        raise UnsupportedQuery()

    predicate = None
    if (where := select.args.get("where")) is not None:
        comparison = shape(shape(where, exp.Where, "this").this, exp.EQ, "this", "expression")
        name = column(comparison.this)
        literal = shape(comparison.expression, exp.Literal, "this", "is_string")
        value = literal.this
        if literal.is_string and len(value) <= 256:
            predicate = (name, value)
        elif not literal.is_string and re.fullmatch(r"[0-9]{1,18}", value):
            predicate = (name, int(value))
        else:
            raise UnsupportedQuery()
    return view, columns, predicate


def discover(cursor, settings):
    markers = ", ".join("?" for _ in settings.views)
    cursor.execute(
        "SELECT c.TABLE_NAME, c.COLUMN_NAME, c.DATA_TYPE, c.CHARACTER_MAXIMUM_LENGTH "
        "FROM INFORMATION_SCHEMA.COLUMNS c JOIN INFORMATION_SCHEMA.VIEWS v "
        "ON v.TABLE_CATALOG = c.TABLE_CATALOG AND v.TABLE_SCHEMA = c.TABLE_SCHEMA "
        "AND v.TABLE_NAME = c.TABLE_NAME "
        f"WHERE c.TABLE_SCHEMA = 'dbo' AND c.TABLE_NAME IN ({markers}) "
        "AND HAS_PERMS_BY_NAME(QUOTENAME(c.TABLE_SCHEMA) + '.' + QUOTENAME(c.TABLE_NAME), "
        "'OBJECT', 'SELECT') = 1 ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION",
        *settings.views,
    )
    limit = len(settings.views) * MAX_COLUMNS
    rows = cursor.fetchmany(limit + 1)
    if len(rows) > limit:
        raise ValueError("Exploration catalog exceeds its column budget.")
    allowed = {name.lower() for name in settings.views}
    catalog = {}
    for view, name, data_type, length in rows:
        if (
            not IDENTIFIER.fullmatch(view) or view.lower() not in allowed
            or not IDENTIFIER.fullmatch(name)
        ):
            raise ValueError("Unexpected metadata identifier.")
        if data_type in SCALAR_TYPES or data_type in TEXT_TYPES and 1 <= length <= 256:
            columns = catalog.setdefault(view, {})
            if len(columns) == MAX_COLUMNS or name.lower() in columns:
                raise ValueError("Unexpected exploration view shape.")
            columns[name.lower()] = {"name": name, "type": data_type}
    return catalog


def text_filter_clause(available, text_filter):
    if text_filter is None:
        return "", ()
    name, value = text_filter
    if (
        name == "programid" or available.get(name, {}).get("type") not in TEXT_TYPES
        or not isinstance(value, str) or not 1 <= len(value) <= 256
    ):
        raise UnsupportedQuery()
    return f" AND [{available[name]['name']}] = ?", (value,)


def query_view(cursor, catalog, query, *, browser_integers=False, text_filter=None):
    requested_view, requested_columns, predicate = query
    candidates = [name for name in catalog if name.lower() == requested_view]
    if len(candidates) != 1:
        raise UnsupportedQuery()
    view, = candidates
    available = catalog[view]
    if any(column not in available for column in requested_columns) or predicate and predicate[0] not in available:
        raise UnsupportedQuery()
    if text_filter is not None and (
        predicate is None or predicate[0] != "programid"
        or available.get("programid", {}).get("type") not in TEXT_TYPES
    ):
        raise UnsupportedQuery()
    extra_sql, extra_parameters = text_filter_clause(available, text_filter)

    columns = [available[name]["name"] for name in requested_columns]
    projection = ", ".join(f"[{name}]" for name in columns)
    # Build SQL from the verified catalog, never from the caller's SQL text.
    sql = f"SELECT TOP ({MAX_ROWS + 1}) {projection} FROM [dbo].[{view}]"
    parameters = ()
    if predicate is not None:
        name, value = predicate
        sql += f" WHERE [{available[name]['name']}] = ?"
        parameters = (value,)
    cursor.execute(sql + extra_sql, *parameters, *extra_parameters)
    result = {"view": f"dbo.{view}", "columns": columns, "rows": [], "truncated": False}
    budget = MAX_BYTES - len(json.dumps(result))
    for row in cursor.fetchmany(MAX_ROWS + 1):
        values = [value.isoformat() if isinstance(value, date) else value for value in row]
        if browser_integers:
            # Keep large integers exact in browser JSON and count the encoded bytes.
            values = [str(value) if type(value) is int and abs(value) >= 2**53 else value for value in values]
        cost = len(json.dumps(values, allow_nan=False)) + 2
        if len(result["rows"]) == MAX_ROWS or cost > budget:
            result["truncated"] = True
            break
        result["rows"].append(values)
        budget -= cost
    return result


def count_view(cursor, catalog, requested_view, program_id, *, column=None, text_filter=None):
    candidates = [name for name in catalog if name.lower() == requested_view]
    if len(candidates) != 1:
        raise UnsupportedQuery()
    view, = candidates
    available = catalog[view]
    if (
        available.get("programid", {}).get("type") not in TEXT_TYPES
        or column is not None and column not in available
    ):
        raise UnsupportedQuery()
    extra_sql, extra_parameters = text_filter_clause(available, text_filter)

    projection = "COUNT_BIG(*)" if column is None else f"COUNT_BIG(DISTINCT [{available[column]['name']}])"
    alias = "RowCount" if column is None else "DistinctCount"
    cursor.execute(
        f"SELECT {projection} AS [{alias}] FROM [dbo].[{view}] "
        f"WHERE [{available['programid']['name']}] = ?{extra_sql}",
        program_id, *extra_parameters,
    )
    rows = cursor.fetchmany(2)
    if len(rows) != 1 or len(rows[0]) != 1 or type(rows[0][0]) is not int or not 0 <= rows[0][0] < 2**63:
        raise ValueError("Unexpected count result.")
    value = rows[0][0]
    return {
        "view": f"dbo.{view}", "columns": [alias],
        "rows": [[str(value) if value >= 2**53 else value]], "truncated": False,
    }


def grouped_count_view(cursor, catalog, requested_view, program_id, group, *, column=None, text_filter=None):
    candidates = [name for name in catalog if name.lower() == requested_view]
    if len(candidates) != 1:
        raise UnsupportedQuery()
    view, = candidates
    available = catalog[view]
    if (
        available.get("programid", {}).get("type") not in TEXT_TYPES
        or group == "programid" or available.get(group, {}).get("type") not in TEXT_TYPES
        or column is not None and (column not in available or column == group)
    ):
        raise UnsupportedQuery()
    extra_sql, extra_parameters = text_filter_clause(available, text_filter)
    group_name = available[group]["name"]
    projection = "COUNT_BIG(*)" if column is None else f"COUNT_BIG(DISTINCT [{available[column]['name']}])"
    alias = "RowCount" if column is None else "DistinctCount"
    if group_name.lower() == alias.lower():
        alias = "AggregateCount"
    cursor.execute(
        f"SELECT TOP ({MAX_ROWS + 1}) [{group_name}], {projection} AS [{alias}] FROM [dbo].[{view}] "
        f"WHERE [{available['programid']['name']}] = ?{extra_sql} "
        f"GROUP BY [{group_name}] ORDER BY [{group_name}]",
        program_id, *extra_parameters,
    )
    result = {"view": f"dbo.{view}", "columns": [group_name, alias], "rows": [], "truncated": False}
    budget = MAX_BYTES - len(json.dumps(result))
    for row in cursor.fetchmany(MAX_ROWS + 1):
        if (
            len(row) != 2 or row[0] is not None and (not isinstance(row[0], str) or len(row[0]) > 256)
            or type(row[1]) is not int or not 0 <= row[1] < 2**63
        ):
            raise ValueError("Unexpected grouped count result.")
        values = [row[0], str(row[1]) if row[1] >= 2**53 else row[1]]
        cost = len(json.dumps(values)) + 2
        if len(result["rows"]) == MAX_ROWS or cost > budget:
            result["truncated"] = True
            break
        result["rows"].append(values)
        budget -= cost
    return result


@contextmanager
def exploration_cursor(settings, caller):
    credential = vault_certificate_credential(settings)
    token = exchange_token(caller, settings, credential)
    with closing(connect_with_token(token, server=settings.sql_server, database=settings.sql_database)) as connection:
        connection.timeout = 15
        with closing(connection.cursor()) as cursor:
            yield cursor


def explore(settings, caller, sql=None):
    query = None if sql is None else parse_query(sql, {name.lower() for name in settings.views})
    with exploration_cursor(settings, caller) as cursor:
        catalog = discover(cursor, settings)
        if query is None:
            return {"views": [
                {"name": f"dbo.{name}", "columns": list(columns.values())}
                for name, columns in catalog.items()
            ]}
        return query_view(cursor, catalog, query)
