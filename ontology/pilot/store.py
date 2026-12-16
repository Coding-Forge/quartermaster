"""Real caller-token ODBC RPC boundary. No retries, DDL, or fallback identities."""

from asyncio import CancelledError
import hashlib
import struct
from contextlib import contextmanager, suppress

import pyodbc
from pydantic import TypeAdapter

from pilot.contracts import (
    Assignment, CatalogName, Event, Page, PilotError, Resolution, Subject,
    VersionRecord, VersionSummary, decode_json, json_bytes,
)

pyodbc.pooling = False

READS = {
    "read_subject": Subject,
    "list_catalogs": list[CatalogName],
    "list_versions": Page[VersionSummary],
    "read_version": VersionRecord,
    "list_version_history": Page[Event],
    "read_version_revision": VersionRecord,
    "read_assignment": Assignment,
    "list_assignment_history": Page[Event],
    "resolve_assignment": Resolution,
}
WRITES = {
    **{name: VersionRecord for name in (
        "copy_draft", "save_draft", "validate_version", "review_version",
        "publish_version", "retire_version", "seed_draft",
    )},
    "assign_release": Assignment, "unassign": Assignment,
}
# The SQL wire format has exactly one post-COMMIT row, including denials.
DENIALS = {
    "access-denied": 403, "identity-binding-denied": 403, "configuration-mismatch": 503,
    "not-found": 404, "revision-conflict": 409, "destination-exists": 409,
    "state-conflict": 409, "assignment-unassigned": 409, "target-retired": 409,
    "pin-mismatch": 409, "validation-failed": 422, "store-unavailable": 503,
}


def connect(token: str, settings):
    encoded = token.encode("utf-16-le")
    packed = struct.pack("<I", len(encoded)) + encoded
    return pyodbc.connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{settings.sql_server},1433;Database={{{settings.sql_database}}};"
        "Encrypt=yes;TrustServerCertificate=no;"
        f"HostNameInCertificate={settings.sql_server};"
        "ConnectRetryCount=0;Connection Timeout=30;",
        attrs_before={1256: packed}, autocommit=True, timeout=30,
    )


class Store:
    def __init__(self, settings, identity):
        self.settings, self.identity = settings, identity

    @contextmanager
    def session(self, caller, admission):
        connection = None
        try:
            token = self.identity.sql_token(caller)
            connection = connect(token, self.settings)
            token = None
            connection.timeout = 15
            session = Session(connection, self.settings, admission)
            subject = session.call("read_subject", {})
            if (subject.tenant_id != admission.tenant_id or subject.oid != admission.oid
                    or subject.person_ref != admission.person_ref):
                raise PilotError(403, "identity-binding-denied")
            if (subject.policy_digest != self.settings.admission_sha256
                    or subject.schema_sha256 != self.settings.schema_sha256
                    or subject.validator_sha256 != self.settings.validator_sha256
                    or subject.migration_sha256 != self.settings.migration_sha256):
                raise PilotError(503, "configuration-mismatch")
            yield session
        except PilotError:
            raise
        except Exception:
            raise PilotError(503, "store-unavailable") from None
        finally:
            if connection is not None:
                with suppress(Exception, CancelledError):
                    connection.close()


class Session:
    def __init__(self, connection, settings, admission=None):
        self.connection, self.settings, self.admission = connection, settings, admission

    def check_bindings(self, operation, body, result):
        catalog = body.get("catalog_id")
        version = body.get("catalog_version") if operation == "copy_draft" else body.get("version")
        if operation == "seed_draft":
            version = body["catalog"]["catalog_version"]
        if isinstance(result, (VersionRecord, VersionSummary)):
            if result.catalog_id != catalog or result.catalog_version != version:
                raise ValueError()
            if isinstance(result, VersionRecord) and (
                result.catalog["catalog_id"] != catalog or result.catalog["catalog_version"] != version
            ):
                raise ValueError()
            if operation == "read_version_revision" and result.revision != body["revision"]:
                raise ValueError()
            expected = 1 if operation in ("copy_draft", "seed_draft") else body.get("expected_revision", 0) + 1
            if operation in WRITES and result.revision != expected:
                raise ValueError()
            states = {"copy_draft": "draft", "seed_draft": "draft", "save_draft": "draft",
                      "validate_version": "validated", "review_version": "reviewed",
                      "publish_version": "published", "retire_version": "retired"}
            if operation in states and result.state != states[operation]:
                raise ValueError()
            if (result.state in ("published", "retired")) != (result.release is not None):
                raise ValueError()
            if result.release is not None and (
                result.release.catalog_id != catalog or result.release.catalog_version != version
                or result.release.published_revision > result.revision
            ):
                raise ValueError()
        if isinstance(result, Assignment):
            if result.use_case_id != body["use_case_id"] or (
                (result.target is None) != (result.target_state is None)
            ):
                raise ValueError()
            if operation in ("assign_release", "unassign") and result.revision != body["expected_revision"] + 1:
                raise ValueError()
            if operation == "assign_release" and (
                result.target is None or result.target.model_dump() != body["target"] or result.target_state != "published"
            ):
                raise ValueError()
            if operation == "unassign" and result.target is not None:
                raise ValueError()
        if isinstance(result, Page):
            if len(result.items) > body["limit"]:
                raise ValueError()
            if result.next_after is not None and type(result.next_after) is not (
                str if operation == "list_versions" else int
            ):
                raise ValueError()
            keys = [item.catalog_version if isinstance(item, VersionSummary) else item.revision for item in result.items]
            after = body.get("after_version", body.get("after_revision"))
            if keys != sorted(set(keys)) or (after is not None and any(key <= after for key in keys)):
                raise ValueError()
            if result.next_after is not None and (
                (after is not None and result.next_after <= after)
                or (keys and result.next_after < keys[-1])
            ):
                raise ValueError()
            for item in result.items:
                if isinstance(item, VersionSummary) and item.catalog_id != catalog:
                    raise ValueError()
        def admitted_pin(pin):
            if pin is not None and self.admission is not None and pin.catalog_id not in self.admission.catalogs:
                raise ValueError()
        if isinstance(result, (VersionSummary, Assignment, Resolution)):
            admitted_pin(result.release if isinstance(result, VersionSummary) else result.target)
        if isinstance(result, Page):
            for item in result.items:
                if isinstance(item, Event):
                    admitted_pin(item.previous_target)
                    admitted_pin(item.target)
                elif isinstance(item, VersionSummary):
                    admitted_pin(item.release)
        if isinstance(result, list) and self.admission is not None:
            ids = [item.catalog_id for item in result]
            if ids != sorted(set(ids)) or len(ids) > 50 or any(c not in self.admission.catalogs for c in ids):
                raise ValueError()

    def call(self, operation: str, body: dict, request_id: str | None = None):
        mutation = operation in WRITES
        if operation not in READS and not mutation and operation != "read_release":
            raise ValueError("routine-not-allowed")
        cursor = None
        sent = False
        try:
            cursor = self.connection.cursor()
            # Identifiers come exclusively from the static registry above.
            sql = f"EXEC ontology_pilot_synthetic.{operation} @policy_digest=?, @input=?, @request_id=?"
            sent = True
            cursor.execute(sql, self.settings.admission_sha256, json_bytes(body).decode(), request_id)
            expected = ["committed", "code", "payload"]
            if cursor.description is None or [c[0] for c in cursor.description] != expected:
                raise ValueError()
            rows = cursor.fetchmany(2)
            if len(rows) != 1 or len(rows[0]) != 3:
                raise ValueError()
            committed, code, payload = rows[0]
            if type(committed) is not bool or not isinstance(code, str):
                raise ValueError()
            if cursor.nextset():
                raise ValueError()
            if not committed:
                if code not in DENIALS or payload is not None:
                    raise ValueError()
                raise PilotError(DENIALS[code], code, "not-applied" if mutation else "not-applicable")
            if code != "ok" or not isinstance(payload, str):
                raise ValueError()
            parsed = decode_json(payload.encode(), 1049600 if operation == "read_release" else 1048576)
            if operation == "read_release":
                # Byte payload and headers are verified separately, never reserialized.
                return parsed
            result = TypeAdapter((WRITES if mutation else READS)[operation]).validate_python(parsed, strict=True)
            self.check_bindings(operation, body, result)
            serialized = (result.model_dump(mode="json") if hasattr(result, "model_dump")
                          else [item.model_dump(mode="json") for item in result])
            if len(json_bytes(serialized)) > 1048000:
                raise ValueError()
            return result
        except PilotError as error:
            if error.code in DENIALS:
                raise
            if mutation and sent:
                raise PilotError(503, "outcome-unknown", "unknown") from None
            raise PilotError(502, "store-result-invalid") from None
        except CancelledError:
            if mutation and sent:
                raise PilotError(503, "outcome-unknown", "unknown") from None
            raise
        except Exception:
            if mutation and sent:
                raise PilotError(503, "outcome-unknown", "unknown") from None
            raise PilotError(502 if sent else 503, "store-result-invalid" if sent else "store-unavailable") from None
        finally:
            if cursor is not None:
                with suppress(Exception, CancelledError):
                    cursor.close()
