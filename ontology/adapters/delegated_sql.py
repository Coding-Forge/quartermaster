"""Request-local delegated SQL reader; not exposed by an API or live CLI."""

from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import re
import sys

from local_catalog import CatalogAccess
from offline_demo import MAX_EVIDENCE_ROWS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "foundry" / "service"))
from delegated_identity import ProbeError, validate_assertion, exchange_token
from delegated_probe import HostedProbeSettings, vault_certificate_credential
from exposure import AccessPolicy, connect_with_token


IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
LOGICAL_ID = re.compile(r"[a-z][a-z0-9]*([._-][a-z0-9]+)*")
MAX_COLUMNS = 16


class InvalidSqlEvidence(ValueError):
    pass


class DelegatedReadUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class SqlSource:
    source_id: str
    connection_ref: str
    settings: HostedProbeSettings = field(repr=False)
    allowed_objects: frozenset

    def __post_init__(self):
        if any(
            not isinstance(value, str) or not LOGICAL_ID.fullmatch(value) or len(value) > 128
            for value in (self.source_id, self.connection_ref)
        ):
            raise ValueError("Configure explicit logical source and connection references.")
        if not isinstance(self.settings, HostedProbeSettings):
            raise ValueError("Validated Government delegated settings are required.")
        if (
            not isinstance(self.allowed_objects, frozenset)
            or not 1 <= len(self.allowed_objects) <= 8
            or any(
                not isinstance(item, tuple) or len(item) != 2
                or any(not isinstance(value, str) or not IDENTIFIER.fullmatch(value) for value in item)
                for item in self.allowed_objects
            )
        ):
            raise ValueError("Configure a bounded immutable allowlist of SQL schema/object pairs.")


def quote_identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid SQL identifier in the catalog plan.")
    return f"[{value}]"


def read_query(plan, source, access, supplier_id):
    try:
        catalog, binding, declared = plan["catalog"], plan["object"], plan["source"]
        if (
            catalog["status"] != "published" or catalog["development_draft"] is not False
            or catalog["schema_version"] != "1.0.0"
            or catalog["metadata_policy_ref"] not in access.metadata_policy_refs
        ):
            raise PermissionError("Published, caller-admitted catalog metadata is required for SQL reads.")
        if (
            declared["id"] != source.source_id or binding["source_id"] != source.source_id
            or declared["connection_ref"] != source.connection_ref
            or source.source_id not in access.source_ids
            or declared["adapter"] != "fabric-sql" or declared["authentication"] != "delegated-user"
            or declared["read_only"] is not True
            or declared["calculation_version"] != "direct-dependency-v1"
            or (binding["object_schema"], binding["object_name"]) not in source.allowed_objects
        ):
            raise PermissionError("The catalog plan does not match the approved SQL source.")
        if not isinstance(supplier_id, str) or not re.fullmatch(r"DEMO-SUP-[0-9]{3,8}", supplier_id):
            raise ValueError("A synthetic supplier identifier is required.")
        policy = AccessPolicy(tuple(sorted(access.program_ids)), binding["object_schema"])
        snapshot = date.fromisoformat(declared["snapshot"]["value"])
        if snapshot.isoformat() != declared["snapshot"]["value"]:
            raise ValueError("An exact ISO snapshot is required.")
        if not isinstance(declared["dataset_version"], str) or not LOGICAL_ID.fullmatch(declared["dataset_version"]):
            raise ValueError("An explicit dataset version is required.")
        roles = plan["columns"]
        if set(roles) != {"supplier", "program", "part", "bom"} or len(set(roles.values())) != 4:
            raise ValueError("The dependency plan must declare four distinct identity columns.")
        columns = {
            *roles.values(), declared["snapshot"]["column"],
            "DatasetVersion", "CalculationVersion", "IsSynthetic", "ScheduleImpactCalculated",
        }
        for definition in plan["definitions"]:
            item = definition["binding"]
            if any(item[key] != binding[key] for key in ("source_id", "object_schema", "object_name")):
                raise ValueError("The SQL adapter does not support joins or cross-source bindings.")
            columns.update(item["property_columns"].values())
        if not 1 <= len(columns) <= MAX_COLUMNS or len({column.lower() for column in columns}) != len(columns):
            raise ValueError("Projection exceeds the supported column budget or contains ambiguous names.")
        columns = tuple(sorted(columns))
        projection = ", ".join(quote_identifier(column) for column in columns)
        table = ".".join(quote_identifier(binding[key]) for key in ("object_schema", "object_name"))
        parameters = (MAX_EVIDENCE_ROWS + 1, supplier_id, snapshot, *policy.allowed_program_ids)
        markers = ", ".join("?" for _ in policy.allowed_program_ids)
        query = (
            f"SELECT TOP (?) {projection} FROM {table}"
            f" WHERE {quote_identifier(roles['supplier'])} = ?"
            f" AND {quote_identifier(declared['snapshot']['column'])} = ?"
            f" AND {quote_identifier(roles['program'])} IN ({markers})"
            f" ORDER BY {quote_identifier(roles['program'])}, {quote_identifier(roles['part'])}, {quote_identifier(roles['bom'])}"
        )
        return query, parameters, columns
    except (KeyError, TypeError, AttributeError):
        raise ValueError("Incomplete or invalid dependency plan.") from None


def checked_rows(fetched, columns, plan, access, supplier_id):
    if len(fetched) > MAX_EVIDENCE_ROWS:
        raise InvalidSqlEvidence("SQL evidence exceeds the row bound; no partial answer returned.")
    rows = []
    roles, declared = plan["columns"], plan["source"]
    for values in fetched:
        if len(values) != len(columns):
            raise InvalidSqlEvidence("SQL evidence does not match the planned projection.")
        row = dict(zip(columns, values))
        snapshot_column = declared["snapshot"]["column"]
        if type(row[snapshot_column]) is date:
            row[snapshot_column] = row[snapshot_column].isoformat()
        if (
            row[roles["supplier"]] != supplier_id
            or not isinstance(row[roles["program"]], str)
            or row[roles["program"]] not in access.program_ids
            or row[snapshot_column] != declared["snapshot"]["value"]
            or row["DatasetVersion"] != declared["dataset_version"]
            or row["CalculationVersion"] != declared["calculation_version"]
            or row["IsSynthetic"] is not True
            or row["ScheduleImpactCalculated"] is not False
        ):
            raise InvalidSqlEvidence("SQL evidence violates caller scope, snapshot or calculation/classification.")
        rows.append(row)
    return rows


class DelegatedSqlEvidence:
    def __init__(self, source, assertion, *, signing_keys, policies):
        if not isinstance(source, SqlSource):
            raise ValueError("An approved SQL source is required.")
        self._source = source
        try:
            self._caller = validate_assertion(assertion, source.settings, signing_keys)
        except ProbeError:
            raise
        except Exception:
            raise DelegatedReadUnavailable("Caller validation unavailable; no SQL request sent.") from None
        access = policies.get(self._caller.object_id)
        if not isinstance(access, CatalogAccess) or source.source_id not in access.source_ids:
            raise PermissionError("No catalog source access is configured for this caller.")
        self._access = access

    @property
    def access(self):
        return self._access

    def read(self, plan, access, supplier_id):
        if access != self._access:
            raise PermissionError("SQL scope must match the validated caller's server-controlled policy.")
        query, parameters, columns = read_query(plan, self._source, access, supplier_id)
        try:
            settings = self._source.settings
            credential = vault_certificate_credential(settings)
            token = exchange_token(self._caller, settings, credential)
            with closing(connect_with_token(
                token, server=settings.sql_server, database=settings.sql_database,
            )) as connection:
                connection.timeout = 15
                with closing(connection.cursor()) as cursor:
                    cursor.execute(query, *parameters)
                    if (
                        cursor.description is None
                        or tuple(item[0] for item in cursor.description) != columns
                    ):
                        raise InvalidSqlEvidence("SQL returned unexpected projection metadata.")
                    rows = checked_rows(
                        cursor.fetchmany(MAX_EVIDENCE_ROWS + 1), columns, plan, access, supplier_id,
                    )
        except (ProbeError, InvalidSqlEvidence):
            raise
        except Exception:
            raise DelegatedReadUnavailable("Delegated SQL read unavailable; no fallback attempted.") from None
        return {
            **{key: plan["object"][key] for key in ("source_id", "object_schema", "object_name")},
            "rows": rows,
        }
