"""Real synthetic JWT signatures; certificate/OBO/SQL/network always mocked."""

from copy import deepcopy
from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_cloud_pilot_support import (
    API, EDITOR, REVIEWER, SPA, TENANT, block_external_io, configuration,
)

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from pydantic import ValidationError
from pilot.contracts import PilotError
from pilot.identity import GovernmentKeys, Identity
from pilot.settings import Settings


class PilotIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ephemeral test-only key: never serialized, persisted, or used remotely.
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        block_external_io(self)
        self.settings = Settings.model_validate(configuration())
        self.identity = Identity(self.settings)
        self.identity.keys = Mock()
        self.identity.keys.get_signing_key_from_jwt.return_value = SimpleNamespace(
            key=self.key.public_key())
        self.certificate = self.enterContext(patch(
            "pilot.identity.vault_certificate_credential",
            side_effect=lambda _: {"private_key": "synthetic-only", "thumbprint": "synthetic-only"},
        ))
        self.msal = self.enterContext(patch("delegated_identity.msal.ConfidentialClientApplication"))
        self.msal.return_value.acquire_token_on_behalf_of.return_value = {
            "access_token": "synthetic-obo-sql-token", "token_type": "Bearer",
        }
        self.sql = self.enterContext(patch("pilot.store.pyodbc.connect"))

    def assertion(self, changes=None, *, omit=(), key=None):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": API, "tid": TENANT, "oid": EDITOR, "azp": SPA,
            "ver": "2.0", "scp": "access_as_user",
            "iat": now - 60, "nbf": now - 60, "exp": now + 300,
        } | (changes or {})
        for field in omit:
            claims.pop(field, None)
        return jwt.encode(claims, key or self.key, algorithm="RS256", headers={"kid": "synthetic"})

    def test_signed_gov_assertion_admits_before_certificate_and_request_local_obo(self):
        for oid in (EDITOR, REVIEWER):
            token = self.assertion({"oid": oid})
            caller, admission = self.identity.authenticate("Bearer " + token)
            self.assertEqual((caller.object_id, admission.oid), (oid, oid))
            self.assertEqual(self.identity.sql_token(caller), "synthetic-obo-sql-token")
            self.assertEqual(
                self.msal.call_args.kwargs["authority"],
                f"https://login.microsoftonline.us/{TENANT}",
            )
            self.assertEqual(self.msal.call_args.args, (API,))
            self.msal.return_value.acquire_token_on_behalf_of.assert_called_with(
                user_assertion=token, scopes=["https://database.usgovcloudapi.net/.default"])
        self.assertEqual(self.certificate.call_count, 2)
        self.assertEqual(self.msal.call_count, 2, "Confidential clients must not be shared across users")
        self.sql.assert_not_called()

    def test_invalid_claims_signature_and_missing_oid_never_reach_obo_or_sql(self):
        cases = [
            ({}, ("oid",), None),
            ({"aud": SPA}, (), None),
            ({"aud": [API]}, (), None),
            ({"iss": f"https://login.microsoftonline.com/{TENANT}/v2.0"}, (), None),
            ({"scp": ""}, (), None),
            ({"scp": "other_access_as_user"}, (), None),
            ({"azp": API}, (), None),
            ({"oid": API}, (), None),
            ({"exp": 1}, (), None),
            ({"exp": True}, (), None),
            ({}, (), self.wrong_key),
        ]
        for changes, omit, key in cases:
            with self.subTest(changes=changes, omit=omit, wrong_key=key is not None):
                with self.assertRaises(PilotError) as caught:
                    self.identity.authenticate("Bearer " + self.assertion(changes, omit=omit, key=key))
                self.assertIn(caught.exception.status, (401, 403))
        self.certificate.assert_not_called()
        self.msal.assert_not_called()
        self.sql.assert_not_called()

    def test_missing_certificate_or_denied_obo_has_no_service_identity_fallback(self):
        caller, _ = self.identity.authenticate("Bearer " + self.assertion())
        self.certificate.side_effect = RuntimeError("synthetic-private-diagnostic")
        with self.assertRaises(PilotError) as caught:
            self.identity.sql_token(caller)
        self.assertEqual(caught.exception.code, "identity-unavailable")
        self.assertNotIn("synthetic-private-diagnostic", str(caught.exception))
        self.msal.assert_not_called()
        self.certificate.side_effect = lambda _: {"private_key": "synthetic-only"}
        self.msal.return_value.acquire_token_on_behalf_of.return_value = {"error": "access_denied"}
        with self.assertRaises(PilotError) as caught:
            self.identity.sql_token(caller)
        self.assertEqual(caught.exception.code, "delegation-denied")
        self.msal.return_value.acquire_token_for_client.assert_not_called()
        self.sql.assert_not_called()


class PilotSettingsTests(unittest.TestCase):
    def test_explicit_synthetic_database_target_is_accepted_without_sql_probe(self):
        block_external_io(self)
        with patch("pilot.store.pyodbc.connect") as connect:
            settings = Settings.model_validate(configuration())
        self.assertEqual(settings.sql_schema, "ontology_pilot_synthetic")
        connect.assert_not_called()

    def test_unknown_cloud_target_mock_flags_and_incomplete_human_workflow_fail_closed(self):
        cases = [
            {"sql_server": "synthetic.high-datawarehouse.fabric.microsoft.us"},
            {"sql_server": "synthetic.high-database.fabric.microsoft.com"},
            {"allowed_sql_targets": [("other.high-database.fabric.microsoft.us", "SyntheticPilot")]},
            {"certificate_secret_url": "https://synthetic-vault.vault.usgovcloudapi.net/secrets/pilot-cert"},
            {"certificate_secret_url": "https://synthetic-vault.vault.azure.net/secrets/pilot-cert/" + "a" * 32},
            {"target_qualified": False},
            {"sql_schema": "ontology_i2"},
            {"allow_mock_contracts": True},
            {"schema_sha256": "0" * 64},
            {"admission_sha256": "0" * 64},
            {"api_client_id": SPA},
        ]
        for delta in cases:
            with self.subTest(delta=delta), self.assertRaises(ValidationError):
                Settings.model_validate(configuration() | delta)
        from test_cloud_pilot_support import wire
        import hashlib
        for mutation in ("same-person", "no-reviewer", "single-user"):
            config = deepcopy(configuration())
            if mutation == "same-person":
                config["admission"][1]["person_ref"] = config["admission"][0]["person_ref"]
            elif mutation == "no-reviewer":
                config["admission"][1]["catalogs"]["supply-chain"] = ["publisher"]
            else:
                config["admission"].pop()
            config["admission_sha256"] = hashlib.sha256(wire(config["admission"])).hexdigest()
            with self.subTest(mutation=mutation), self.assertRaises(ValidationError):
                Settings.model_validate(config)


class PilotSigningKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        block_external_io(self)
        from test_cloud_pilot_support import wire
        self.clock = self.enterContext(patch("pilot.identity.time.monotonic", return_value=1000))
        self.http = self.enterContext(patch("pilot.identity.httpx.Client"))
        self.response = self.http.return_value.__enter__.return_value.stream.return_value.__enter__.return_value
        self.response.status_code = 200
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        self.response.iter_bytes.return_value = [wire({"keys": [jwk | {"kid": "synthetic"}]})]
        self.keys = GovernmentKeys(TENANT)

    def assertion(self, kid="synthetic", **header):
        return jwt.encode({"synthetic": True}, self.key, algorithm="RS256",
                          headers={"kid": kid} | header)

    def test_jwks_uses_only_fixed_gov_endpoint_and_bounded_tls_client(self):
        # Header-controlled discovery URLs must remain inert.
        key = self.keys.get_signing_key_from_jwt(self.assertion(
            jku="https://attacker.invalid/keys", x5u="https://attacker.invalid/cert"))
        self.assertEqual(key.key.public_numbers(), self.key.public_key().public_numbers())
        self.http.assert_called_once_with(timeout=10, follow_redirects=False, trust_env=False)
        self.http.return_value.__enter__.return_value.stream.assert_called_once_with(
            "GET", f"https://login.microsoftonline.us/{TENANT}/discovery/v2.0/keys")
        self.keys.get_signing_key_from_jwt(self.assertion())
        self.assertEqual(self.http.call_count, 1)

    def test_unknown_kid_refreshes_once_and_expired_cache_cannot_mask_unavailable_jwks(self):
        from delegated_identity import InvalidAssertion
        self.keys.get_signing_key_from_jwt(self.assertion())
        with self.assertRaises(InvalidAssertion):
            self.keys.get_signing_key_from_jwt(self.assertion(kid="unknown"))
        self.assertEqual(self.http.call_count, 2)
        self.clock.return_value = 1301
        self.response.status_code = 503
        with self.assertRaises(PilotError) as caught:
            self.keys.get_signing_key_from_jwt(self.assertion())
        self.assertEqual(caught.exception.code, "identity-unavailable")
        self.assertEqual(self.http.call_count, 3)

    def test_oversized_or_excessive_jwks_fails_closed(self):
        from test_cloud_pilot_support import wire
        for raw in (b"x" * 262145, wire({"keys": [{}] * 33})):
            self.response.iter_bytes.return_value = [raw]
            with self.subTest(size=len(raw)), self.assertRaises(PilotError) as caught:
                GovernmentKeys(TENANT).get_signing_key_from_jwt(self.assertion())
            self.assertEqual(caught.exception.code, "identity-unavailable")


if __name__ == "__main__":
    unittest.main()
