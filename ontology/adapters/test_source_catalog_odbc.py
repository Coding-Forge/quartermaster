"""Concrete operator bridge with DB-API transport fakes; NOT live SQL qualification."""

from copy import deepcopy
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ontology"))
sys.path.insert(0, str(ROOT / "foundry/tools"))

from adapters.operator_sql_preflight import OperatorConfig
from adapters.source_catalog_odbc import SourceCatalogOdbcStore, source_catalog_migration_batches
from adapters.sql_profile import GovernmentDatabaseProfile
from source_catalog_contract import SourceCatalogError, validate_source_artifact
from source_catalog_import import OperatorApproval, import_source_artifact, read_source_artifact
from operator_source_catalog_import import main as import_main, run_import
from test_source_catalog_contract import source_artifact_document


ARTIFACT_FIELDS = ("artifact_id", "artifact_version", "artifact_sha256", "canonical_bytes")
RECEIPT_FIELDS = (
    "request_id", "artifact_id", "artifact_version", "artifact_sha256",
    "imported_at", "operator_approval_ref", "receipt_bytes",
)


class DbApiConnection:
    """Relational rows staged by actual INSERT parameters, never proposal-based reads."""
    autocommit = True

    def __init__(self):
        self.persisted = {"SourceCatalogArtifact": [], "SourceCatalogImportReceipt": []}
        self.staged = None
        self.statements = []
        self.cursors = []
        self.closed = False
        self.fail_receipt = False
        self.lose_commit_ack = False
        self.oversized_length = False
        # Explicit transport/session faults, never replacement business records.
        self.fault = None
        self.fault_hits = 0
        self.after_repository_read = None

    def getinfo(self, code):
        return {6: "libmsodbcsql-18.so", 7: "18.6.1"}[code]

    def cursor(self):
        cursor = DbApiCursor(self)
        self.cursors.append(cursor)
        return cursor

    def close(self):
        self.closed = True


class DbApiCursor:
    def __init__(self, connection):
        self.connection = connection
        self.description = None
        self.messages = []
        self.rowcount = -1
        self.rows = []
        self.closed = False
        self.extra_result = False

    def execute(self, sql, parameters):
        db = self.connection
        db.statements.append((sql, parameters))
        if sql.startswith("SET "):
            return self
        if sql.startswith("DECLARE @entry_count"):
            self.description = [(field,) for field in (
                "transaction_count", "transaction_state", "lock_timeout_ms",
                "implicit_transactions", "isolation_level", "xact_abort",
            )]
            active = int(db.staged is not None)
            self.rows = [(active, active, 15000, 0, 4, 1)]
            committed = any(statement == "COMMIT TRANSACTION" for statement, _ in db.statements)
            if (
                (db.fault == "entry_state" and not active and not committed)
                or (db.fault == "active_state" and active and not committed)
                or (db.fault == "postcommit_idle" and not active and committed)
            ):
                db.fault_hits += 1
                self.rows = [(active, active, 15000, 0, 4, 0)]
        elif sql.startswith("SELECT CAST(CASE WHEN DB_NAME()"):
            self.description = [("database_matches",)]
            self.rows = [(1,)]
        elif sql == "BEGIN TRANSACTION":
            assert db.staged is None
            db.staged = deepcopy(db.persisted)
        elif sql == "COMMIT TRANSACTION":
            assert db.staged is not None
            db.persisted = deepcopy(db.staged)
            db.staged = None
            if db.fault == "commit_cancel":
                db.fault_hits += 1
                raise KeyboardInterrupt("mock cancellation after modeled commit")
            if db.lose_commit_ack:
                raise RuntimeError("mock lost commit acknowledgement")
        elif sql == "IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION":
            db.staged = None
        elif sql.startswith("INSERT INTO ontology_i2."):
            assert db.staged is not None
            table = sql.split("ontology_i2.", 1)[1].split()[0]
            assert table in db.staged
            if table == "SourceCatalogImportReceipt" and db.fail_receipt:
                raise RuntimeError("mock receipt insert unavailable")
            db.staged[table].append(tuple(parameters))
            self.rowcount = 1
            if table == "SourceCatalogArtifact" and db.fault in (
                "rowcount", "extra_result", "messages",
            ):
                db.fault_hits += 1
                if db.fault == "rowcount":
                    self.rowcount = 0
                elif db.fault == "extra_result":
                    self.extra_result = True
                else:
                    self.messages = [("01000", "mock transport warning")]
        elif sql.startswith("SELECT ") and " FROM ontology_i2." in sql:
            assert db.staged is not None
            table = sql.split(" FROM ontology_i2.", 1)[1].split()[0]
            assert table in db.staged and "WITH (UPDLOCK,HOLDLOCK)" in sql
            fields = ARTIFACT_FIELDS if table == "SourceCatalogArtifact" else RECEIPT_FIELDS
            binary_capacity = 65536 if table == "SourceCatalogArtifact" else 4096
            assert f"SUBSTRING([{fields[-1]}],1,{binary_capacity + 1})" in sql
            assert f"DATALENGTH([{fields[-1]}])" in sql
            self.description = [(name,) for field in fields for name in (field, field + "_length")]
            if table == "SourceCatalogArtifact":
                assert "WHERE artifact_id=? AND artifact_version=?" in sql
                selected = [row for row in db.staged[table] if row[:2] == parameters]
            elif "WHERE request_id=?" in sql:
                selected = [row for row in db.staged[table] if (row[0],) == parameters]
            else:
                assert "WHERE artifact_sha256=?" in sql
                selected = [row for row in db.staged[table] if (row[3],) == parameters]
            self.rows = []
            for row in selected:
                projected = []
                for index, value in enumerate(row):
                    length = len(value)
                    if db.oversized_length and index == len(fields) - 1:
                        length = binary_capacity + 1  # Mock transport length corruption only.
                    projected.extend((value, length))
                self.rows.append(tuple(projected))
            if db.fault == "metadata":
                db.fault_hits += 1
                self.description = self.description[:-1]
            if db.after_repository_read is not None:
                db.after_repository_read()
        else:
            raise AssertionError("Unexpected bridge statement; never silently accept SQL.")
        return self

    def fetchmany(self, size):
        assert size in (2, 3)
        return self.rows[:size]

    def nextset(self):
        return True if self.extra_result else None

    def close(self):
        self.closed = True


class SourceCatalogOperatorBridgeTests(unittest.TestCase):
    def setUp(self):
        # Entire profile, identity IDs, token and approval are MOCK test configuration.
        self.profile = GovernmentDatabaseProfile(
            "mock-target.high-database.fabric.microsoft.us", "mock-target",
            "https://login.microsoftonline.us", "https://database.usgovcloudapi.net/.default",
            True, False, True,
        )
        self.config = OperatorConfig(
            self.profile, frozenset({(self.profile.host, self.profile.database)}),
            "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
        )
        self.connection = DbApiConnection()
        self.connector = Mock(return_value=self.connection)
        self.token = Mock(return_value="mock-operator-user-token")
        self.artifact = validate_source_artifact(json.dumps(source_artifact_document()).encode())

    def store(self, **changes):
        return SourceCatalogOdbcStore(
            self.config, enabled=True, token_provider=self.token, connector=self.connector, **changes,
        )

    def import_once(self, store):
        return import_source_artifact(
            self.artifact, request_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            operator_approval=OperatorApproval("mock-approval-reference", self.artifact.artifact_sha256),
            target_store=store,
        )

    def test_real_bridge_imports_exact_artifact_and_receipt_using_bounded_sql_and_explicit_transaction(self):
        store = self.store()
        receipt = self.import_once(store)
        self.assertEqual(self.connection.persisted["SourceCatalogArtifact"], [(
            self.artifact.artifact_id, self.artifact.artifact_version,
            self.artifact.artifact_sha256, self.artifact.canonical_bytes,
        )])
        self.assertEqual(
            self.connection.persisted["SourceCatalogImportReceipt"][0][-1], receipt.canonical_bytes,
        )
        self.connector.assert_called_once_with(self.profile, "mock-operator-user-token")
        controls = [sql for sql, _ in self.connection.statements]
        self.assertEqual(controls.count("BEGIN TRANSACTION"), 1)
        self.assertEqual(controls.count("COMMIT TRANSACTION"), 1)
        self.assertIn("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE", controls)
        self.assertTrue(self.connection.closed)
        self.assertTrue(all(cursor.closed for cursor in self.connection.cursors))
        self.assertTrue(store.commit_attempted)
        with self.assertRaises(SourceCatalogError):
            store.begin(isolation="SERIALIZABLE", timeout_seconds=15)
        self.connector.assert_called_once()
        batches = source_catalog_migration_batches()
        self.assertEqual(len(batches), 4)
        for batch in batches:
            self.assertNotRegex(batch, r"(?m)^GO$")
        self.assertTrue(batches[2].startswith("CREATE TRIGGER"))
        self.assertTrue(batches[3].startswith("CREATE TRIGGER"))

    def test_concrete_bridge_receipt_failure_rolls_back_but_lost_commit_ack_preserves_committed_rows(self):
        for lost_ack in (False, True):
            with self.subTest(lost_ack=lost_ack):
                self.connection = DbApiConnection()
                self.connector.return_value = self.connection
                self.connection.fail_receipt = not lost_ack
                self.connection.lose_commit_ack = lost_ack
                store = self.store()
                with self.assertRaises(SourceCatalogError) as failure:
                    self.import_once(store)
                self.assertEqual(failure.exception.code, "commit_outcome_unknown" if lost_ack else "storage_unavailable")
                self.assertEqual(store.commit_attempted, lost_ack)
                self.assertEqual(len(self.connection.persisted["SourceCatalogArtifact"]), int(lost_ack))
                self.assertEqual(len(self.connection.persisted["SourceCatalogImportReceipt"]), int(lost_ack))
                self.assertEqual(sum(sql == "COMMIT TRANSACTION" for sql, _ in self.connection.statements), int(lost_ack))
                self.assertTrue(self.connection.closed)

    def test_invalid_entry_or_active_state_and_failed_postcommit_idle_withhold_success(self):
        for fault in ("entry_state", "active_state", "postcommit_idle"):
            with self.subTest(fault=fault):
                self.connection = DbApiConnection()
                self.connection.fault = fault
                self.connector.reset_mock()
                self.connector.return_value = self.connection
                self.token.reset_mock()
                store = self.store()
                with self.assertRaises(SourceCatalogError) as failure:
                    self.import_once(store)
                committed = fault == "postcommit_idle"
                self.assertEqual(
                    failure.exception.code,
                    "commit_outcome_unknown" if committed else "storage_unavailable",
                )
                self.assertEqual(self.connection.fault_hits, 1)
                self.assertEqual(store.commit_attempted, committed)
                self.assertEqual(len(self.connection.persisted["SourceCatalogArtifact"]), int(committed))
                self.assertEqual(len(self.connection.persisted["SourceCatalogImportReceipt"]), int(committed))
                statements = [sql for sql, _ in self.connection.statements]
                self.assertEqual(statements.count("COMMIT TRANSACTION"), int(committed))
                self.assertEqual(statements.count("BEGIN TRANSACTION"), int(fault != "entry_state"))
                self.assertEqual(
                    statements.count("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION"),
                    int(fault != "entry_state"),
                )
                self.assertIsNone(self.connection.staged)
                self.assertTrue(self.connection.closed)
                self.assertTrue(all(cursor.closed for cursor in self.connection.cursors))
                self.connector.assert_called_once()
                self.token.assert_called_once()
                with self.assertRaises(SourceCatalogError):
                    store.begin(isolation="SERIALIZABLE", timeout_seconds=15)
                self.connector.assert_called_once()
                self.token.assert_called_once()

    def test_bad_metadata_rowcount_or_result_completion_rejects_staged_work_without_commit(self):
        for fault in ("metadata", "rowcount", "extra_result", "messages"):
            with self.subTest(fault=fault):
                self.connection = DbApiConnection()
                self.connection.fault = fault
                self.connector.reset_mock()
                self.connector.return_value = self.connection
                self.token.reset_mock()
                store = self.store()
                with self.assertRaises(SourceCatalogError) as failure:
                    self.import_once(store)
                self.assertEqual(
                    failure.exception.code,
                    "integrity_mismatch" if fault == "metadata" else "storage_unavailable",
                )
                self.assertEqual(self.connection.fault_hits, 1)
                self.assertFalse(store.commit_attempted)
                self.assertEqual(self.connection.persisted, {
                    "SourceCatalogArtifact": [], "SourceCatalogImportReceipt": [],
                })
                statements = [sql for sql, _ in self.connection.statements]
                self.assertEqual(statements.count("BEGIN TRANSACTION"), 1)
                self.assertEqual(statements.count("COMMIT TRANSACTION"), 0)
                self.assertEqual(statements.count("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION"), 1)
                artifact_inserts = [sql for sql in statements if sql.startswith(
                    "INSERT INTO ontology_i2.SourceCatalogArtifact ",
                )]
                self.assertEqual(len(artifact_inserts), int(fault != "metadata"))
                self.assertIsNone(self.connection.staged)
                self.assertTrue(self.connection.closed)
                self.assertTrue(all(cursor.closed for cursor in self.connection.cursors))
                self.connector.assert_called_once()
                self.token.assert_called_once()

    def test_deadline_expiry_or_postcommit_cancellation_never_returns_receipt_or_retries(self):
        for fault in ("deadline", "commit_cancel"):
            with self.subTest(fault=fault):
                self.connection = DbApiConnection()
                self.connection.fault = fault
                self.connector.reset_mock()
                self.connector.return_value = self.connection
                self.token.reset_mock()
                store = self.store()
                with patch("adapters.source_catalog_odbc.time.monotonic", return_value=100.0) as clock:
                    if fault == "deadline":
                        def expire_after_read():
                            self.connection.fault_hits += 1
                            clock.return_value = 200.0
                        self.connection.after_repository_read = expire_after_read
                    with self.assertRaises(SourceCatalogError) as failure:
                        self.import_once(store)
                committed = fault == "commit_cancel"
                self.assertEqual(
                    failure.exception.code,
                    "commit_outcome_unknown" if committed else "storage_unavailable",
                )
                self.assertEqual(self.connection.fault_hits, 1)
                self.assertEqual(store.commit_attempted, committed)
                self.assertEqual(len(self.connection.persisted["SourceCatalogArtifact"]), int(committed))
                self.assertEqual(len(self.connection.persisted["SourceCatalogImportReceipt"]), int(committed))
                statements = [sql for sql, _ in self.connection.statements]
                self.assertEqual(statements.count("BEGIN TRANSACTION"), 1)
                self.assertEqual(statements.count("COMMIT TRANSACTION"), int(committed))
                self.assertEqual(statements.count("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION"), 1)
                if not committed:
                    self.assertFalse(any(sql.startswith("INSERT ") for sql in statements))
                    self.assertEqual(self.connection.timeout, 1)
                self.assertIsNone(self.connection.staged)
                self.assertTrue(self.connection.closed)
                self.assertTrue(all(cursor.closed for cursor in self.connection.cursors))
                self.connector.assert_called_once()
                self.token.assert_called_once()

    def test_disabled_profile_or_corrupt_server_length_fails_without_fallback_or_truncated_artifact(self):
        with self.assertRaises(SourceCatalogError):
            SourceCatalogOdbcStore(
                self.config, token_provider=self.token, connector=self.connector,
            )
        self.token.assert_not_called()
        self.connector.assert_not_called()
        self.import_once(self.store())
        before = deepcopy(self.connection.persisted)
        self.connection.closed = False
        self.connection.oversized_length = True
        with self.assertRaises(SourceCatalogError):
            read_source_artifact(
                artifact_id=self.artifact.artifact_id, artifact_version=self.artifact.artifact_version,
                artifact_sha256=self.artifact.artifact_sha256, target_store=self.store(),
            )
        self.assertEqual(self.connection.persisted, before)
        self.assertTrue(self.connection.closed)

    def test_operator_cli_disabled_or_wrong_exact_target_stops_before_credentials_or_connector(self):
        parameters = {
            "artifact_path": "/mock/not-read-while-disabled",
            "target_config_path": "/mock/protected-test-config",
            "expected_artifact_sha256": self.artifact.artifact_sha256,
            "request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "operator_approval_ref": "mock-approval-reference",
            "confirm_target_host": self.profile.host,
            "confirm_target_database": self.profile.database,
            "cli_runner": self.token, "connector": self.connector,
        }
        with patch("os.open", side_effect=AssertionError("Disabled CLI must not read files.")):
            with self.assertRaises(SourceCatalogError):
                run_import(**parameters)
        self.token.assert_not_called()
        self.connector.assert_not_called()
        output = StringIO()
        with redirect_stdout(output), patch(
            "operator_source_catalog_import.run_import", side_effect=AssertionError("Disabled native handler.")
        ) as handler:
            self.assertEqual(import_main(["--artifact", "/mock/not-echoed"]), 1)
            handler.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), {"code": "disabled"})
        with TemporaryDirectory() as directory:
            artifact_path = Path(directory) / "source-artifact.json"
            artifact_path.write_bytes(self.artifact.canonical_bytes)
            with patch("adapters.operator_sql_preflight.load_config", return_value=self.config):
                with self.assertRaises(SourceCatalogError) as failure:
                    run_import(**{
                        **parameters, "enabled": True, "artifact_path": str(artifact_path),
                        "confirm_target_database": "mock-unconfirmed-target",
                    })
        self.assertEqual(failure.exception.code, "integrity_mismatch")
        self.token.assert_not_called()
        self.connector.assert_not_called()

    def test_operator_cli_uses_actual_artifact_through_real_identity_checks_and_bridge_without_retry(self):
        account = {
            "environmentName": "AzureUSGovernment", "tenantId": self.config.expected_tenant_id,
            "id": self.config.expected_subscription_id, "user": {"type": "user"},
        }
        token = {
            "tenant": self.config.expected_tenant_id, "subscription": self.config.expected_subscription_id,
            "tokenType": "Bearer", "accessToken": "mock-operator-user-token",
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / "source-artifact.json"
            path.write_bytes(self.artifact.canonical_bytes)
            for unknown in (False, True):
                with self.subTest(unknown=unknown):
                    self.connection = DbApiConnection()
                    self.connection.lose_commit_ack = unknown
                    self.connector.reset_mock()
                    self.connector.return_value = self.connection
                    runner = Mock(side_effect=[json.dumps(account).encode(), json.dumps(token).encode()])
                    parameters = {
                        "enabled": True, "artifact_path": str(path),
                        "target_config_path": "/mock/protected-test-config",
                        "expected_artifact_sha256": self.artifact.artifact_sha256,
                        "request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                        "operator_approval_ref": "mock-approval-reference",
                        "confirm_target_host": self.profile.host,
                        "confirm_target_database": self.profile.database,
                        "cli_runner": runner, "connector": self.connector,
                    }
                    # Mock only protected config acquisition. The CLI's artifact,
                    # identity response, exact-target, importer and bridge checks run.
                    with patch("adapters.operator_sql_preflight.load_config", return_value=self.config):
                        if unknown:
                            with self.assertRaises(SourceCatalogError) as failure:
                                run_import(**parameters)
                            self.assertEqual(failure.exception.code, "commit_outcome_unknown")
                        else:
                            receipt = run_import(**parameters)
                            self.assertEqual(receipt.artifact_sha256, self.artifact.artifact_sha256)
                    self.assertEqual(runner.call_count, 2)
                    self.assertEqual(runner.call_args_list[0].args[0][:3], ("az", "account", "show"))
                    self.assertEqual(runner.call_args_list[1].args[0][:3], ("az", "account", "get-access-token"))
                    self.connector.assert_called_once_with(self.profile, "mock-operator-user-token")
                    self.assertEqual(self.connection.persisted["SourceCatalogArtifact"][0][-1], self.artifact.canonical_bytes)
                    self.assertEqual(len(self.connection.persisted["SourceCatalogImportReceipt"]), 1)
                    self.assertTrue(self.connection.closed)


if __name__ == "__main__":
    unittest.main()
