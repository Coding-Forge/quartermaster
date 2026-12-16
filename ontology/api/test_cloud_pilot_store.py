"""Exercise the actual ODBC adapter against scripted DB-API result packets.

The driver double models cursor metadata/rows/errors only, not SQL semantics.
No assertion here establishes Fabric transactions, locking, or permissions.
"""

import asyncio
from copy import deepcopy
import hashlib
import json
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_cloud_pilot_support import (
    EDITOR, ONTOLOGY, REQUEST, TENANT, block_external_io, configuration, wire,
)
from pilot.contracts import PilotError
from pilot.settings import Settings
from pilot.store import Session, Store, connect


class PacketCursor:
    """A single RPC response, deliberately incapable of executing SQL."""

    def __init__(self, *, payload=None, committed=True, code="ok",
                 columns=("committed", "code", "payload"), extra_set=False,
                 execute_error=None):
        self.description = [(column,) for column in columns]
        self.rows = [(committed, code, None if payload is None else wire(payload).decode())]
        self.extra_set = extra_set
        self.execute_error = execute_error
        self.executions = []
        self.fetch_sizes = []
        self.closed = False

    def execute(self, sql, *parameters):
        self.executions.append((sql, parameters))
        if self.execute_error is not None:
            raise self.execute_error
        return self

    def fetchmany(self, size):
        self.fetch_sizes.append(size)
        return self.rows[:size]

    def nextset(self):
        return self.extra_set

    def close(self):
        self.closed = True


class PacketConnection:
    def __init__(self, *packets):
        self.packets = list(packets)
        self.opened = []
        self.closed = False

    def cursor(self):
        if not self.packets:
            raise AssertionError("Unexpected RPC or automatic retry")
        cursor = self.packets.pop(0)
        self.opened.append(cursor)
        return cursor

    def close(self):
        self.closed = True


def version_record(revision=1):
    catalog = json.loads((ONTOLOGY / "contracts/fixtures/supply-chain.catalog.json").read_bytes())
    catalog["catalog_id"] = "supply-chain"
    return {
        "catalog_id": "supply-chain", "catalog_version": catalog["catalog_version"],
        "revision": revision, "state": "draft", "catalog": catalog,
        "document_sha256": hashlib.sha256(wire(catalog)).hexdigest(),
        "release": None, "validation": None, "review": None,
    }


class PilotStoreTests(unittest.TestCase):
    def setUp(self):
        block_external_io(self)
        self.settings = Settings.model_validate(configuration())

    def test_native_connection_uses_only_bound_user_token_with_tls_and_zero_recovery(self):
        with patch("pilot.store.pyodbc.connect") as driver:
            connect("synthetic-user-token", self.settings)
        driver.assert_called_once()
        connection_string = driver.call_args.args[0]
        self.assertIn("Driver={ODBC Driver 18 for SQL Server}", connection_string)
        self.assertIn("Server=tcp:synthetic.high-database.fabric.microsoft.us,1433", connection_string)
        self.assertIn("Encrypt=yes;TrustServerCertificate=no;", connection_string)
        self.assertIn("HostNameInCertificate=synthetic.high-database.fabric.microsoft.us", connection_string)
        self.assertIn("ConnectRetryCount=0", connection_string)
        for forbidden in ("UID=", "PWD=", "Authentication=", "ActiveDirectoryMsi"):
            self.assertNotIn(forbidden, connection_string)
        encoded = "synthetic-user-token".encode("utf-16-le")
        self.assertEqual(driver.call_args.kwargs["attrs_before"], {
            1256: struct.pack("<I", len(encoded)) + encoded})
        self.assertIs(driver.call_args.kwargs["autocommit"], True)
        self.assertEqual(driver.call_args.kwargs["timeout"], 30)

    def test_real_rpc_binds_json_policy_and_request_id_and_bounds_result_reads(self):
        payload = version_record(2)
        cursor = PacketCursor(payload=payload)
        connection = PacketConnection(cursor)
        body = {"catalog_id": "supply-chain", "version": "0.1.0",
                "expected_revision": 1, "catalog": payload["catalog"]}
        result = Session(connection, self.settings).call("save_draft", body, REQUEST)
        self.assertEqual(result.revision, 2)
        self.assertEqual(len(cursor.executions), 1)
        sql, parameters = cursor.executions[0]
        self.assertEqual(sql, "EXEC ontology_pilot_synthetic.save_draft @policy_digest=?, @input=?, @request_id=?")
        self.assertEqual(parameters, (self.settings.admission_sha256, wire(body).decode(), REQUEST))
        self.assertNotIn("supply-chain", sql)
        self.assertNotIn(REQUEST, sql)
        self.assertEqual(cursor.fetch_sizes, [2])
        self.assertTrue(cursor.closed)
        with self.assertRaises(ValueError):
            Session(connection, self.settings).call("save_draft; DROP TABLE x", {})
        self.assertEqual(len(connection.opened), 1)

    def test_sql_subject_must_match_jwt_person_and_policy_before_domain_rpc(self):
        admission = self.settings.subject(EDITOR)
        expected = {
            "tenant_id": TENANT, "oid": EDITOR, "person_ref": admission.person_ref,
            "policy_digest": self.settings.admission_sha256,
            "schema_sha256": self.settings.schema_sha256,
            "validator_sha256": self.settings.validator_sha256,
            "migration_sha256": self.settings.migration_sha256,
        }
        for change in (
            {"oid": REQUEST}, {"tenant_id": REQUEST},
            {"person_ref": "another-person"},
        ):
            cursor = PacketCursor(payload=expected | change)
            connection = PacketConnection(cursor)
            identity = Mock()
            identity.sql_token.return_value = "synthetic-user-token"
            with self.subTest(change=change), patch("pilot.store.connect", return_value=connection):
                with self.assertRaises(PilotError) as caught:
                    with Store(self.settings, identity).session(object(), admission):
                        self.fail("Domain operation permitted after SQL identity mismatch")
                self.assertEqual(caught.exception.code, "identity-binding-denied")
                self.assertEqual(len(cursor.executions), 1)
                self.assertIn(".read_subject ", cursor.executions[0][0])
                self.assertTrue(cursor.closed)
                self.assertTrue(connection.closed)

    def test_valid_subject_and_domain_operation_share_one_request_local_connection(self):
        admission = self.settings.subject(EDITOR)
        subject = PacketCursor(payload={
            "tenant_id": TENANT, "oid": EDITOR, "person_ref": admission.person_ref,
            "policy_digest": self.settings.admission_sha256,
            "schema_sha256": self.settings.schema_sha256,
            "validator_sha256": self.settings.validator_sha256,
            "migration_sha256": self.settings.migration_sha256,
        })
        read = PacketCursor(payload=version_record(3))
        connection = PacketConnection(subject, read)
        identity = Mock()
        identity.sql_token.return_value = "synthetic-user-token"
        caller = object()
        with patch("pilot.store.connect", return_value=connection) as opener:
            with Store(self.settings, identity).session(caller, admission) as session:
                record = session.call("read_version", {
                    "catalog_id": "supply-chain", "version": "0.1.0"})
                self.assertEqual(record.revision, 3)
            opener.assert_called_once_with("synthetic-user-token", self.settings)
        identity.sql_token.assert_called_once_with(caller)
        self.assertEqual(connection.timeout, 15)
        self.assertEqual(connection.opened, [subject, read])
        self.assertTrue(connection.closed)

    def test_failed_obo_never_opens_sql_and_confirmed_conflict_is_not_replayed(self):
        identity = Mock()
        identity.sql_token.side_effect = PilotError(403, "delegation-denied")
        with patch("pilot.store.connect") as opener:
            with self.assertRaises(PilotError):
                with Store(self.settings, identity).session(object(), self.settings.subject(EDITOR)):
                    self.fail("Unexpected session")
            opener.assert_not_called()
        cursor = PacketCursor(committed=False, code="revision-conflict")
        connection = PacketConnection(cursor)
        with self.assertRaises(PilotError) as caught:
            Session(connection, self.settings).call("save_draft", {}, REQUEST)
        self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.outcome),
                         (409, "revision-conflict", "not-applied"))
        self.assertEqual(len(cursor.executions), 1)
        self.assertTrue(cursor.closed)

    def test_disconnect_missing_commit_bad_revision_or_extra_result_is_unknown_never_retried(self):
        invalid_revision = version_record(True)
        packets = [
            PacketCursor(execute_error=TimeoutError("synthetic-sensitive-driver-error")),
            PacketCursor(columns=("payload",)),
            PacketCursor(payload=version_record(), committed=1),
            PacketCursor(payload=invalid_revision),
            PacketCursor(payload=version_record(), extra_set=True),
            PacketCursor(committed=False, code="unrecognized-error"),
        ]
        for cursor in packets:
            with self.subTest(packet=packets.index(cursor)):
                connection = PacketConnection(cursor)
                with self.assertRaises(PilotError) as caught:
                    Session(connection, self.settings).call("save_draft", {}, REQUEST)
                self.assertEqual((caught.exception.code, caught.exception.outcome),
                                 ("outcome-unknown", "unknown"))
                self.assertNotIn("synthetic-sensitive-driver-error", str(caught.exception))
                self.assertEqual(len(cursor.executions), 1)
                self.assertTrue(cursor.closed)

    def test_cancellation_after_dispatch_is_unknown_and_never_automatically_replayed(self):
        cursor = PacketCursor(execute_error=asyncio.CancelledError())
        connection = PacketConnection(cursor)
        with self.assertRaises(PilotError) as caught:
            Session(connection, self.settings).call("save_draft", {}, REQUEST)
        self.assertEqual((caught.exception.code, caught.exception.outcome),
                         ("outcome-unknown", "unknown"))
        self.assertEqual(len(cursor.executions), 1)
        self.assertTrue(cursor.closed)

    def test_digest_mismatch_and_wrong_revision_result_fail_closed_without_domain_retry(self):
        admission = self.settings.subject(EDITOR)
        expected = {
            "tenant_id": TENANT, "oid": EDITOR, "person_ref": admission.person_ref,
            "policy_digest": self.settings.admission_sha256,
            "schema_sha256": self.settings.schema_sha256,
            "validator_sha256": self.settings.validator_sha256,
            "migration_sha256": self.settings.migration_sha256,
        }
        for field in ("policy_digest", "schema_sha256", "validator_sha256", "migration_sha256"):
            packet = PacketCursor(payload=expected | {field: "0" * 64})
            connection = PacketConnection(packet)
            identity = Mock()
            with self.subTest(field=field), patch("pilot.store.connect", return_value=connection):
                with self.assertRaises(PilotError) as caught:
                    with Store(self.settings, identity).session(object(), admission):
                        self.fail("Domain RPC after manifest/schema mismatch")
                self.assertEqual(caught.exception.code, "configuration-mismatch")
                self.assertEqual(len(connection.opened), 1)
                self.assertTrue(connection.closed)
        for record in (version_record(1), version_record(3)):
            packet = PacketCursor(payload=record)
            with self.subTest(revision=record["revision"]), self.assertRaises(PilotError) as caught:
                Session(PacketConnection(packet), self.settings).call("save_draft", {
                    "catalog_id": "supply-chain", "version": "0.1.0", "expected_revision": 1,
                    "catalog": record["catalog"]}, REQUEST)
            self.assertEqual(caught.exception.code, "outcome-unknown")
            self.assertEqual(len(packet.executions), 1)

    def test_exact_assignment_pin_unassign_revision_and_current_scope_history_outputs(self):
        pin = {
            "catalog_id": "supply-chain", "catalog_version": "0.1.0",
            "release_id": REQUEST, "published_revision": 4, "release_sha256": "a" * 64,
        }
        assignment = {"use_case_id": "dependencies", "revision": 1,
                      "target": pin, "target_state": "published"}
        packet = PacketCursor(payload=assignment)
        result = Session(PacketConnection(packet), self.settings).call("assign_release", {
            "use_case_id": "dependencies", "expected_revision": 0, "target": pin}, REQUEST)
        self.assertEqual(result.target.model_dump(), pin)
        self.assertEqual(json.loads(packet.executions[0][1][1])["target"], pin)
        unassigned = PacketCursor(payload=assignment | {
            "revision": 2, "target": None, "target_state": None})
        result = Session(PacketConnection(unassigned), self.settings).call("unassign", {
            "use_case_id": "dependencies", "expected_revision": 1}, REQUEST)
        self.assertEqual(result.revision, 2)
        self.assertIsNone(result.target)
        # A filtered empty page with a physical-row continuation is legitimate.
        empty_page = PacketCursor(payload={"items": [], "next_after": 7})
        page_body = {"use_case_id": "dependencies", "limit": 50, "after_revision": 2}
        session = Session(PacketConnection(empty_page), self.settings, self.settings.subject(EDITOR))
        self.assertEqual(session.call("list_assignment_history", page_body).next_after, 7)
        event = {
            "revision": 3, "action": "assign", "request_id": REQUEST,
            "actor_ref": "synthetic-reviewer", "occurred_at": "2026-12-15T12:00:00Z",
            "document_sha256": None, "previous_target": pin | {"catalog_id": "unadmitted"},
            "target": pin,
        }
        bad_page = PacketCursor(payload={"items": [event], "next_after": None})
        with self.assertRaises(PilotError) as caught:
            Session(PacketConnection(bad_page), self.settings, self.settings.subject(EDITOR)).call(
                "list_assignment_history", page_body)
        self.assertEqual(caught.exception.code, "store-result-invalid")

    def test_exact_pin_or_revision_mismatch_cannot_be_accepted_as_assign_success(self):
        pin = {
            "catalog_id": "supply-chain", "catalog_version": "0.1.0",
            "release_id": REQUEST, "published_revision": 4, "release_sha256": "a" * 64,
        }
        assignment = {"use_case_id": "dependencies", "revision": 1,
                      "target": pin, "target_state": "published"}
        for change in (
            {"revision": 0}, {"revision": 2}, {"target_state": "retired"},
            {"target": pin | {"catalog_version": "9.0.0"}},
            {"target": pin | {"release_sha256": "b" * 64}},
            {"target": pin | {"published_revision": 5}},
        ):
            cursor = PacketCursor(payload=assignment | change)
            with self.subTest(change=change), self.assertRaises(PilotError) as caught:
                Session(PacketConnection(cursor), self.settings).call("assign_release", {
                    "use_case_id": "dependencies", "expected_revision": 0, "target": pin}, REQUEST)
            self.assertEqual(caught.exception.code, "outcome-unknown")
            self.assertEqual(len(cursor.executions), 1)


if __name__ == "__main__":
    unittest.main()
