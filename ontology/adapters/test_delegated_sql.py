from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapters.delegated_sql import (
    DelegatedReadUnavailable, DelegatedSqlEvidence, InvalidSqlEvidence, SqlSource,
)
from delegated_identity import (
    CallerNotApproved, DelegationUnavailable, InvalidAssertion, ReauthenticationRequired, SQL_SCOPE,
)
from delegated_probe import HostedProbeSettings
from local_catalog import CatalogAccess, LocalCatalog
from offline_demo import dependency_plan


ROOT = Path(__file__).resolve().parents[1]
TENANT = "11111111-1111-1111-1111-111111111111"
API = "22222222-2222-2222-2222-222222222222"
CLIENT = "33333333-3333-3333-3333-333333333333"
USER = "44444444-4444-4444-4444-444444444444"
OTHER = "55555555-5555-5555-5555-555555555555"


class DelegatedSqlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.settings = HostedProbeSettings(
            TENANT, API, (CLIENT,), (USER, OTHER),
            "synthetic.high-datawarehouse.fabric.microsoft.us", "SyntheticGold",
            "https://synthetic-vault.vault.usgovcloudapi.net/secrets/delegated-cert/" + "a" * 32,
        )
        self.source = SqlSource(
            "quartermaster-gold", "quartermaster-gold", self.settings,
            frozenset({("dbo", "qm_gold_exposure_evidence")}),
        )
        self.access = CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        self.policies = {USER: self.access}
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        self.network = self.enterContext(patch(
            "socket.socket.connect", side_effect=AssertionError("Network calls are forbidden in adapter tests."),
        ))
        self.cli = self.enterContext(patch(
            "subprocess.run", side_effect=AssertionError("CLI fallback is forbidden in adapter tests."),
        ))
        self.certificate = self.enterContext(patch(
            "adapters.delegated_sql.vault_certificate_credential",
            return_value={"private_key": "synthetic-key", "thumbprint": "synthetic-thumbprint"},
        ))
        self.msal = self.enterContext(patch("delegated_identity.msal.ConfidentialClientApplication"))
        self.msal.return_value.acquire_token_on_behalf_of.return_value = {
            "access_token": "synthetic-user-sql-token", "token_type": "Bearer",
        }
        self.connect = self.enterContext(patch("adapters.delegated_sql.connect_with_token"))
        self.connection = self.connect.return_value
        self.cursor = self.connection.cursor.return_value
        self.data = json.loads((ROOT / "examples/supply-chain.evidence.json").read_text())
        self.catalog = json.loads((ROOT / "contracts/fixtures/supply-chain.catalog.json").read_text())
        self.catalog["governance"].update(
            status="published", reviewed_by="demo-reviewers",
            reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z",
        )
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.catalog_path = Path(directory.name) / "catalog.json"
        self.set_rows([self.data["rows"][0]])

    def tearDown(self):
        self.network.assert_not_called()
        self.cli.assert_not_called()

    def assertion(self, **changes):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": API, "tid": TENANT, "oid": USER, "azp": CLIENT,
            "scp": "access_as_user", "ver": "2.0",
            "iat": now - 60, "nbf": now - 60, "exp": now + 3600,
        } | changes
        return jwt.encode(claims, self.key, algorithm="RS256")

    def reader(self, **changes):
        arguments = {
            "source": self.source, "assertion": self.assertion(),
            "signing_keys": self.keys, "policies": self.policies,
        }
        return DelegatedSqlEvidence(**(arguments | changes))

    def plan(self):
        self.catalog_path.write_text(json.dumps(self.catalog))
        context = LocalCatalog(self.catalog_path).describe_source(self.access, "quartermaster-gold")
        return dependency_plan(context)

    def set_rows(self, rows, *, columns=None):
        columns = tuple(columns or sorted(self.data["rows"][0]))
        self.cursor.description = [(column,) for column in columns]
        self.cursor.fetchmany.return_value = [
            tuple(date.fromisoformat(row[column]) if column == "AsOfDate" else row[column] for column in columns)
            for row in rows
        ]

    def test_government_obo_parameterized_read_and_connection_cleanup(self):
        assertion = self.assertion()
        reader = self.reader(assertion=assertion)
        with patch.dict("os.environ", {"QUARTERMASTER_SQL_SERVER": "unapproved", "QUARTERMASTER_SQL_DATABASE": "unapproved"}):
            result = reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.certificate.assert_called_once_with(self.settings)
        client = self.msal.call_args
        self.assertEqual(client.args, (API,))
        self.assertEqual(client.kwargs["authority"], f"https://login.microsoftonline.us/{TENANT}")
        self.assertEqual(client.kwargs["client_credential"], self.certificate.return_value)
        self.msal.return_value.acquire_token_on_behalf_of.assert_called_once_with(
            user_assertion=assertion, scopes=[SQL_SCOPE],
        )
        self.connect.assert_called_once_with(
            "synthetic-user-sql-token", server=self.settings.sql_server, database=self.settings.sql_database,
        )
        query, *parameters = self.cursor.execute.call_args.args
        self.assertIn("SELECT TOP (?)", query)
        self.assertIn("FROM [dbo].[qm_gold_exposure_evidence]", query)
        self.assertIn("[ProgramId] IN (?)", query)
        self.assertNotIn("DEMO-SUP-001", query)
        self.assertEqual(parameters, [201, "DEMO-SUP-001", date(2026, 12, 1), "DEMO-PROG-001"])
        self.assertEqual(result["rows"][0]["AsOfDate"], "2026-12-01")
        self.cursor.execute.assert_called_once()
        self.cursor.fetchmany.assert_called_once_with(201)
        self.assertEqual(self.connection.timeout, 15)
        self.cursor.close.assert_called_once()
        self.connection.close.assert_called_once()

    def test_tokens_and_unconfigured_callers_fail_before_credentials_or_sql(self):
        for changes in (
            {"exp": 1}, {"aud": CLIENT}, {"azp": API}, {"tid": OTHER},
            {"scp": ""}, {"ver": "1.0"}, {"oid": API},
        ):
            with self.subTest(changes=changes), self.assertRaises((InvalidAssertion, CallerNotApproved)):
                self.reader(assertion=self.assertion(**changes))
        with self.assertRaises(PermissionError):
            self.reader(policies={})
        self.certificate.assert_not_called()
        self.msal.assert_not_called()
        self.connect.assert_not_called()

    def test_request_scope_cannot_be_substituted_after_token_validation(self):
        reader = self.reader()
        expanded = CatalogAccess(
            self.access.metadata_policy_refs, self.access.source_ids,
            frozenset({"DEMO-PROG-001", "DEMO-PROG-002"}),
        )
        with self.assertRaises(PermissionError):
            reader.read(self.plan(), expanded, "DEMO-SUP-001")
        self.certificate.assert_not_called()

    def test_signing_key_lookup_failure_is_sanitized_before_credentials(self):
        self.keys.get_signing_key_from_jwt.side_effect = RuntimeError("sensitive-discovery-detail")
        with self.assertRaises(DelegatedReadUnavailable) as caught:
            self.reader()
        self.assertNotIn("sensitive-discovery-detail", str(caught.exception))
        self.certificate.assert_not_called()
        self.connect.assert_not_called()

    def test_unapproved_or_malformed_plans_never_fetch_credentials(self):
        cases = [
            lambda p: p["catalog"].update(status="draft", development_draft=True),
            lambda p: p["catalog"].update(metadata_policy_ref="unresolved-policy"),
            lambda p: p["object"].update(object_name="qm_bronze_supplier"),
            lambda p: p["source"].update(connection_ref="another-connection"),
            lambda p: p["source"].update(authentication="service-principal"),
            lambda p: p["source"].update(read_only=False),
            lambda p: p["source"]["snapshot"].update(value="20261201"),
            lambda p: p["columns"].update(supplier="SupplierId] OR 1=1--"),
        ]
        reader = self.reader()
        for change in cases:
            plan = self.plan()
            change(plan)
            with self.subTest(plan=plan), self.assertRaises((ValueError, PermissionError)):
                reader.read(plan, reader.access, "DEMO-SUP-001")
        self.certificate.assert_not_called()
        self.connect.assert_not_called()

    def test_catalog_column_mappings_drive_the_sql_projection_and_filter(self):
        plan = self.plan()
        plan["columns"]["supplier"] = "VendorKey"
        for definition in plan["definitions"]:
            mapping = definition["binding"]["property_columns"]
            for key, column in list(mapping.items()):
                if column == "SupplierId":
                    mapping[key] = "VendorKey"
        row = deepcopy(self.data["rows"][0])
        row["VendorKey"] = row.pop("SupplierId")
        self.set_rows([row], columns=sorted(row))
        reader = self.reader()
        result = reader.read(plan, reader.access, "DEMO-SUP-001")
        self.assertIn("WHERE [VendorKey] = ?", self.cursor.execute.call_args.args[0])
        self.assertEqual(result["rows"][0]["VendorKey"], "DEMO-SUP-001")

    def test_obo_and_certificate_failures_never_connect_or_fall_back(self):
        reader = self.reader()
        for error, expected in (
            ("interaction_required", ReauthenticationRequired),
            ("invalid_grant", ReauthenticationRequired),
            ("unauthorized_client", DelegationUnavailable),
        ):
            self.msal.return_value.acquire_token_on_behalf_of.return_value = {
                "error": error, "error_description": "sensitive-identity-detail",
            }
            with self.subTest(error=error), self.assertRaises(expected) as caught:
                reader.read(self.plan(), reader.access, "DEMO-SUP-001")
            self.assertNotIn("sensitive-identity-detail", str(caught.exception))
        self.certificate.side_effect = RuntimeError("sensitive-keyvault-detail")
        with self.assertRaises(DelegatedReadUnavailable) as caught:
            reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.assertNotIn("sensitive-keyvault-detail", str(caught.exception))
        self.connect.assert_not_called()

    def test_returned_scope_versions_and_classification_are_rechecked(self):
        reader = self.reader()
        for field, value in (
            ("ProgramId", "DEMO-PROG-002"), ("SupplierId", "DEMO-SUP-002"),
            ("AsOfDate", "2026-12-02"), ("DatasetVersion", "different"),
            ("CalculationVersion", "different"), ("IsSynthetic", False),
            ("ScheduleImpactCalculated", True),
        ):
            self.set_rows([{**self.data["rows"][0], field: value}])
            with self.subTest(field=field), self.assertRaises(InvalidSqlEvidence):
                reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.assertEqual(self.cursor.close.call_count, 7)
        self.assertEqual(self.connection.close.call_count, 7)

    def test_projection_shape_and_overflow_fail_without_partial_results(self):
        reader = self.reader()
        self.set_rows([self.data["rows"][0]] * 201)
        with self.assertRaises(InvalidSqlEvidence):
            reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.cursor.description = [("unexpected_column",)]
        with self.assertRaises(InvalidSqlEvidence):
            reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.set_rows([self.data["rows"][0]])
        self.cursor.fetchmany.return_value = [("incomplete",)]
        with self.assertRaises(InvalidSqlEvidence):
            reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.assertEqual(self.connection.close.call_count, 3)

    def test_sql_failure_is_sanitized_and_resources_are_closed(self):
        self.cursor.execute.side_effect = RuntimeError("sensitive-backend-detail synthetic-user-sql-token")
        reader = self.reader()
        with self.assertRaises(DelegatedReadUnavailable) as caught:
            reader.read(self.plan(), reader.access, "DEMO-SUP-001")
        self.assertNotIn("sensitive-backend-detail", str(caught.exception))
        self.assertNotIn("synthetic-user-sql-token", str(caught.exception))
        self.cursor.close.assert_called_once()
        self.connection.close.assert_called_once()

    def test_per_request_user_assertion_policy_and_token_cache_are_not_reused(self):
        other_access = CatalogAccess(
            self.access.metadata_policy_refs, self.access.source_ids, frozenset({"DEMO-PROG-002"}),
        )
        self.policies[OTHER] = other_access
        first_assertion, second_assertion = self.assertion(), self.assertion(oid=OTHER)
        first = self.reader(assertion=first_assertion)
        second = self.reader(assertion=second_assertion)
        first.read(self.plan(), first.access, "DEMO-SUP-001")
        self.set_rows([self.data["rows"][1]])
        second.read(self.plan(), second.access, "DEMO-SUP-001")
        exchanges = self.msal.return_value.acquire_token_on_behalf_of.call_args_list
        self.assertEqual([call.kwargs["user_assertion"] for call in exchanges], [first_assertion, second_assertion])
        clients = self.msal.call_args_list
        self.assertIsNot(clients[0].kwargs["token_cache"], clients[1].kwargs["token_cache"])
        parameters = [call.args[-1] for call in self.cursor.execute.call_args_list]
        self.assertEqual(parameters, ["DEMO-PROG-001", "DEMO-PROG-002"])
        self.assertEqual(self.connect.call_count, 2)
        self.assertEqual(self.connection.close.call_count, 2)
        with self.assertRaises(PermissionError):
            second.read(self.plan(), first.access, "DEMO-SUP-001")

    def test_source_configuration_rejects_non_government_or_unbounded_targets(self):
        with self.assertRaises(ValueError):
            replace(self.settings, sql_server="commercial.database.windows.net")
        for objects in (frozenset(), frozenset({("dbo", "table]; DROP TABLE x;--")})):
            with self.subTest(objects=objects), self.assertRaises(ValueError):
                replace(self.source, allowed_objects=objects)


if __name__ == "__main__":
    unittest.main()
