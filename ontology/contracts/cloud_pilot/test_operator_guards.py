"""Synthetic operator target guards; no credentials, SQL target or real writes."""

import io
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "api"))
from test_cloud_pilot_support import EDITOR, REVIEWER, TENANT, block_external_io, configuration, wire
from test_cloud_pilot_store import PacketConnection, PacketCursor, version_record
from pilot import operator
from pilot.settings import Settings


class PilotOperatorGuardTests(unittest.TestCase):
    def setUp(self):
        block_external_io(self)
        self.settings = Settings.model_validate(configuration())

    def test_exact_target_reviewed_digest_and_enabled_settings_precede_identity_or_sql(self):
        digest, _, _ = operator.artifacts()
        configured = self.settings.model_copy(update={"migration_sha256": digest})
        expected_target = (
            f"{configured.sql_server}/{configured.sql_database}/{configured.sql_schema}")
        cases = [
            (None, "wrong", digest),
            (configured, "wrong", digest),
            (configured, expected_target, "0" * 64),
            (self.settings, expected_target, digest),
        ]
        for settings, target, reviewed in cases:
            argv = ["pilot-operator", "migrate-fresh", "--confirm-target", target,
                    "--reviewed-artifact-sha256", reviewed]
            with self.subTest(target=target, configured=settings is not None), \
                 patch.object(sys, "argv", argv), \
                 patch.object(operator, "load_settings", return_value=settings), \
                 patch.object(operator, "Identity") as identity, \
                 patch.object(operator, "connect") as connect, \
                 patch.object(sys, "stderr", new_callable=io.StringIO), \
                 self.assertRaises(SystemExit) as caught:
                operator.main()
            self.assertEqual(caught.exception.code, 2)
            identity.assert_not_called()
            connect.assert_not_called()

    def test_unrecognized_existing_schema_is_never_adopted_or_overwritten(self):
        connection = Mock()
        binding = SimpleNamespace(principal_id=5, sid_hex="aa")
        with patch.object(operator, "fixed_query", return_value=[(123,)]) as query:
            with self.assertRaisesRegex(ValueError, "destination-exists"):
                operator.migrate(connection, binding, "a" * 64, "b" * 64, ["CREATE TABLE forbidden(x int)"])
        query.assert_called_once_with(connection, "SELECT SCHEMA_ID(N'ontology_pilot_synthetic')")
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()

    def test_actual_migration_batches_and_digest_journal_are_bound_once_no_commit_retry(self):
        digest, manifest_digest, scripts = operator.artifacts()
        connection = Mock()
        connection.commit.side_effect = TimeoutError("synthetic-lost-commit-response")
        binding = SimpleNamespace(principal_id=5, sid_hex="aa")

        def metadata_and_batches(conn, sql, *args):
            return [(None,)] if sql == "SELECT SCHEMA_ID(N'ontology_pilot_synthetic')" else []

        with patch.object(operator, "fixed_query", side_effect=metadata_and_batches) as query:
            with self.assertRaises(TimeoutError):
                operator.migrate(connection, binding, digest, manifest_digest, scripts)
        connection.commit.assert_called_once()
        connection.rollback.assert_called_once()
        self.assertIs(connection.autocommit, True)
        journal = [call for call in query.call_args_list
                   if "INSERT ontology_pilot_synthetic.SchemaMigration" in call.args[1]]
        self.assertEqual(len(journal), 1)
        self.assertNotIn(digest, journal[0].args[1])
        self.assertEqual(journal[0].args[2], bytes.fromhex(digest))
        self.assertEqual(journal[0].args[3], bytes.fromhex(manifest_digest))
        self.assertEqual(journal[0].args[-2:], (5, b"\xaa"))
        actual_batches = [call.args[1] for call in query.call_args_list[1:-1]]
        import re
        expected_batches = [batch for script in scripts
                            for batch in re.split(r"(?m)^\s*GO\s*$", script) if batch.strip()]
        self.assertEqual(actual_batches, expected_batches)

    def policy_environment(self):
        return {
            "ONTOLOGY_PILOT_PRINCIPAL_BINDINGS": wire([
                {"oid": EDITOR, "principal_id": 5, "sid_hex": "aa"},
                {"oid": REVIEWER, "principal_id": 6, "sid_hex": "bb"},
            ]).decode(),
            "ONTOLOGY_PILOT_SEED_MANIFEST": "[]",
        }

    def raw_connection(self, *result_sets):
        packets = []
        for rows in result_sets:
            packet = PacketCursor()
            packet.description = None if rows is None else [("synthetic_column",)]
            packet.rows = rows or []
            packets.append(packet)
        connection = PacketConnection(*packets)
        connection.commit = Mock()
        connection.rollback = Mock()
        return connection

    def installed_row(self):
        return [(1, bytes.fromhex(self.settings.migration_sha256),
                 bytes.fromhex(self.settings.schema_sha256),
                 bytes.fromhex(self.settings.validator_sha256))]

    def test_policy_install_refuses_existing_policy_without_insert_or_commit(self):
        connection = self.raw_connection(
            None, [(1,)], self.installed_row(), [(1, 0, 0, 0, 0)])
        with patch.dict("os.environ", self.policy_environment(), clear=True):
            with self.assertRaisesRegex(ValueError, "policy-already-initialized"):
                operator.install_policy(connection, self.settings, object())
        connection.commit.assert_not_called()
        connection.rollback.assert_called_once()
        self.assertIs(connection.autocommit, True)
        sql = [cursor.executions[0][0] for cursor in connection.opened]
        self.assertEqual(len(sql), 4)
        self.assertIn("StoreLock WITH(UPDLOCK,HOLDLOCK)", sql[1])
        self.assertTrue(all(not statement.startswith("INSERT") for statement in sql))
        self.assertTrue(all(cursor.closed for cursor in connection.opened))

    def test_policy_bad_manifest_or_native_sid_refuses_and_never_grants_rights(self):
        environment = self.policy_environment()
        environment["ONTOLOGY_PILOT_PRINCIPAL_BINDINGS"] = wire([
            {"oid": EDITOR, "principal_id": 5, "sid_hex": "aa"},
            {"oid": EDITOR, "principal_id": 6, "sid_hex": "bb"},
        ]).decode()
        connection = self.raw_connection()
        with patch.dict("os.environ", environment, clear=True):
            with self.assertRaisesRegex(ValueError, "principal-bindings-invalid"):
                operator.install_policy(connection, self.settings, object())
        self.assertEqual(connection.opened, [])
        # Native principal SID does not match the protected operator mapping.
        connection = self.raw_connection(
            None, [(1,)], self.installed_row(), [(0, 0, 0, 0, 0)], [(b"\xcc", "E")])
        with patch.dict("os.environ", self.policy_environment(), clear=True):
            with self.assertRaisesRegex(ValueError, "principal-binding-denied"):
                operator.install_policy(connection, self.settings, object())
        connection.commit.assert_not_called()
        connection.rollback.assert_called_once()
        self.assertEqual(connection.opened[-1].executions[0][1], (5,))
        self.assertTrue(all("INSERT " not in c.executions[0][0] and "GRANT " not in c.executions[0][0]
                            for c in connection.opened))

    def seed_main(self, catalog, *, seed_packet=None, catalog_hash=None):
        """Real CLI validation + real Session; identity and DB driver are scripted."""
        digest, _, _ = operator.artifacts()
        settings = self.settings.model_copy(update={"migration_sha256": digest})
        subject = {
            "tenant_id": TENANT, "oid": EDITOR, "person_ref": "synthetic-editor",
            "policy_digest": settings.admission_sha256, "schema_sha256": settings.schema_sha256,
            "validator_sha256": settings.validator_sha256, "migration_sha256": digest,
        }
        packets = [PacketCursor(payload=subject)]
        if seed_packet is not None:
            packets.append(seed_packet)
        connection = PacketConnection(*packets)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-catalog.json"
            path.write_bytes(wire(catalog))
            argv = [
                "pilot-operator", "seed-draft", "--confirm-target",
                f"{settings.sql_server}/{settings.sql_database}/{settings.sql_schema}",
                "--reviewed-artifact-sha256", digest, "--catalog", str(path),
                "--catalog-sha256", catalog_hash or hashlib.sha256(wire(catalog)).hexdigest(),
                "--seed-manifest-sha256", "d" * 64,
            ]
            identity = Mock()
            identity.authenticate.return_value = (SimpleNamespace(object_id=EDITOR), settings.subject(EDITOR))
            identity.sql_token.return_value = "synthetic-user-sql-token"
            with patch.object(sys, "argv", argv), \
                 patch.object(operator, "load_settings", return_value=settings), \
                 patch.object(sys.stdin, "isatty", return_value=True), \
                 patch.object(operator, "getpass", return_value="synthetic-assertion"), \
                 patch.object(operator, "Identity", return_value=identity), \
                 patch.object(operator, "connect", return_value=connection), \
                 patch.object(operator, "check_operator", return_value=object()), \
                 patch.object(sys, "stdout", new_callable=io.StringIO) as stdout, \
                 patch.object(sys, "stderr", new_callable=io.StringIO) as stderr:
                try:
                    operator.main()
                except SystemExit as error:
                    return connection, error.code, stdout.getvalue(), stderr.getvalue()
                return connection, 0, stdout.getvalue(), stderr.getvalue()

    def test_draft_seed_success_uses_digest_permit_and_fresh_revision_one_no_local_approval(self):
        record = version_record(1)
        packet = PacketCursor(payload=record)
        connection, code, stdout, stderr = self.seed_main(record["catalog"], seed_packet=packet)
        self.assertEqual((code, stdout, stderr), (0, "confirmed-complete\n", ""))
        self.assertEqual(len(connection.opened), 2)
        sql, bindings = packet.executions[0]
        self.assertIn(".seed_draft ", sql)
        payload = json.loads(bindings[1])
        self.assertEqual(set(payload), {"catalog_id", "catalog", "catalog_sha256", "manifest_sha256"})
        self.assertEqual(payload["catalog"], record["catalog"])
        self.assertEqual(payload["catalog_sha256"], hashlib.sha256(wire(record["catalog"])).hexdigest())
        self.assertEqual(payload["manifest_sha256"], "d" * 64)
        self.assertTrue(connection.closed)

    def test_seed_non_synthetic_wrong_digest_or_native_draft_denial_never_reports_success(self):
        draft = version_record(1)["catalog"]
        for catalog, submitted_hash, seed_packet in (
            (draft | {"is_synthetic": False}, None, None),
            (draft, "0" * 64, None),
            # SQL owns the draft/unused-destination/seed-permit guard even when
            # the full catalog is otherwise schema-valid.
            (draft, None, PacketCursor(committed=False, code="destination-exists")),
            (draft, None, PacketCursor(committed=False, code="validation-failed")),
        ):
            connection, code, stdout, stderr = self.seed_main(
                catalog, seed_packet=seed_packet, catalog_hash=submitted_hash)
            self.assertEqual(code, 1)
            self.assertEqual(stdout, "")
            self.assertIn("operator-failed-no-retry", stderr)
            self.assertTrue(connection.closed)
            self.assertEqual(len(connection.opened), 0 if seed_packet is None else 2)
            if seed_packet is not None:
                self.assertEqual(len(seed_packet.executions), 1)
        published = json.loads(wire(draft))
        published["governance"].update(
            status="published", reviewed_by="synthetic-reviewer",
            reviewed_at="2026-12-15T12:00:00Z", published_at="2026-12-15T12:01:00Z")
        denied = PacketCursor(committed=False, code="validation-failed")
        connection, code, stdout, stderr = self.seed_main(published, seed_packet=denied)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("operator-failed-no-retry", stderr)
        self.assertEqual(len(denied.executions), 1)


if __name__ == "__main__":
    unittest.main()
