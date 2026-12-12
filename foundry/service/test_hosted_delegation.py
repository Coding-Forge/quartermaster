from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import os
from threading import Barrier, Event
import unittest
from unittest.mock import Mock, patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
import jwt
import pyodbc

from delegated_identity import (
    Caller, CredentialUnavailable, DelegationUnavailable, ProbeError, ReauthenticationRequired,
)
from delegated_chat import HostedChatSettings, settings_from_environment as chat_settings_from_environment
from delegated_probe import (
    HostedProbeSettings, run_hosted_probe, settings_from_environment as probe_settings_from_environment,
    vault_certificate_credential,
)
from hosted import Settings, create_app


TENANT = "11111111-1111-4111-8111-111111111111"
DEMO_API = "22222222-2222-4222-8222-222222222222"
DEMO_CLIENT = "33333333-3333-4333-8333-333333333333"
USER = "44444444-4444-4444-8444-444444444444"
OTHER = "55555555-5555-4555-8555-555555555555"
PROBE_API = "66666666-6666-4666-8666-666666666666"
PROBE_CLIENT = "77777777-7777-4777-8777-777777777777"
UNAPPROVED = "88888888-8888-4888-8888-888888888888"
SECRET_URL = "https://synthetic-vault.vault.usgovcloudapi.net/secrets/obo-certificate/" + "a" * 32


class HostedDelegationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic")])
        now = datetime.now(timezone.utc)
        certificate = (
            x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(cls.key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=1)).sign(cls.key, hashes.SHA256())
        )
        cls.bundle = cls.key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode() + certificate.public_bytes(serialization.Encoding.PEM).decode()

    def setUp(self):
        self.probe = HostedProbeSettings(
            TENANT, PROBE_API, (PROBE_CLIENT,), (USER, OTHER),
            "synthetic.high-datawarehouse.fabric.microsoft.us", "synthetic", SECRET_URL,
        )
        self.chat = HostedChatSettings(
            TENANT, DEMO_API, "synthetic.high-datawarehouse.fabric.microsoft.us", "synthetic", SECRET_URL,
        )
        self.settings = Settings(
            TENANT, DEMO_API, (DEMO_CLIENT,), {USER: ["DEMO-PROG-001"]},
            delegated_probe=self.probe,
        )
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        self.runner = Mock(return_value={"source": "synthetic", "synthetic_program_counts": []})
        self.demo = Mock(return_value={"answer": "demo", "tool_result": {}})
        self.pooling = patch.object(pyodbc, "pooling", pyodbc.pooling)
        self.pooling.start()
        self.addCleanup(self.pooling.stop)
        self.client = TestClient(create_app(
            self.settings, signing_keys=self.keys,
            answer_question=self.demo, delegated_runner=self.runner,
        ))

    def token(self, **changes):
        now = int(datetime.now(timezone.utc).timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": PROBE_API, "tid": TENANT, "oid": OTHER, "azp": PROBE_CLIENT,
            "scp": "access_as_user", "ver": "2.0",
            "iat": now - 60, "nbf": now - 60, "exp": now + 3600,
        } | changes
        return jwt.encode(claims, self.key, algorithm="RS256")

    def post(self, *, token=None, body=None):
        return self.client.post(
            "/delegated-probe", json={"mode": "restricted_view"} if body is None else body,
            headers={"Authorization": "Bearer " + (token if token is not None else self.token())},
        )

    def test_feature_is_absent_by_default_and_admission_is_separate_from_program_policy(self):
        disabled = TestClient(create_app(
            replace(self.settings, program_policies={USER: ["DEMO-PROG-001"]}, delegated_probe=None), signing_keys=self.keys,
            delegated_runner=self.runner,
        ))
        self.assertEqual(disabled.post("/delegated-probe", json={}).status_code, 404)
        self.runner.assert_not_called()
        response = self.post()
        self.assertEqual(response.status_code, 200)
        config, caller = self.runner.call_args.args
        self.assertIs(config, self.probe)
        self.assertEqual(caller.object_id, OTHER)
        self.assertEqual(self.runner.call_args.kwargs, {"restricted_view": True})
        self.assertNotIn(caller.assertion, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("request_id", response.json())
        demo_token = self.token(aud=DEMO_API, azp=DEMO_CLIENT)
        self.assertEqual(self.client.post(
            "/ask", json={"question": "synthetic"}, headers={"Authorization": "Bearer " + demo_token},
        ).status_code, 403)
        self.demo.assert_not_called()

    def test_wrong_tokens_and_user_input_cannot_override_probe_authorization(self):
        for token in (
            self.token(aud=DEMO_API), self.token(azp=DEMO_CLIENT), self.token(tid=UNAPPROVED),
            self.token(scp=None, roles=["access_as_user"]), self.token(exp=1),
            self.token(iss=f"https://login.microsoftonline.com/{TENANT}/v2.0"), "invalid",
        ):
            self.assertEqual(self.post(token=token).status_code, 401)
        self.assertEqual(self.post(token=self.token(oid=UNAPPROVED)).status_code, 403)
        self.assertEqual(self.client.post(
            "/delegated-probe", json={}, headers={"x-ms-client-principal": OTHER},
        ).status_code, 401)
        for body in (
            {"mode": "arbitrary"}, {"sql": "SELECT 1"}, {"server": "other"},
            {"allowed_user_ids": [UNAPPROVED]}, {"mode": "evidence", "token": "fake"},
        ):
            self.assertEqual(self.post(body=body).status_code, 422)
        self.runner.assert_not_called()
        self.demo.assert_not_called()
        self.assertEqual(self.client.post(
            "/ask", json={"question": "synthetic"}, headers={"Authorization": "Bearer " + self.token()},
        ).status_code, 401)

    def test_failures_are_sanitized_and_capacity_is_released_without_demo_fallback(self):
        secret = "private-token-key-or-server-message"
        for error, status in (
            (ReauthenticationRequired(secret), 401),
            (pyodbc.Error("42000", secret + " (373)"), 403),
            (pyodbc.Error("28000", secret + " (18456)"), 403),
            (pyodbc.Error("08S01", secret + " (373)"), 503),
            (ProbeError(secret), 502), (RuntimeError(secret), 503),
            (CredentialUnavailable(secret), 503), (DelegationUnavailable(secret), 503),
        ):
            self.runner.side_effect = error
            with self.subTest(error_type=type(error).__name__):
                response = self.post()
                self.assertEqual(response.status_code, status)
                self.assertIn("Request ID:", response.json()["detail"])
                self.assertNotIn(secret, response.text)
        self.runner.side_effect = None
        self.assertEqual(self.post().status_code, 200)
        self.demo.assert_not_called()

    def test_probe_and_demo_share_the_existing_concurrency_limit(self):
        entered = Barrier(3)
        release = Event()
        def wait_for_release(*args, **kwargs):
            entered.wait(timeout=10)
            release.wait(timeout=10)
            return {"source": "synthetic"}
        self.runner.side_effect = wait_for_release
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.post) for _ in range(2)]
            try:
                entered.wait(timeout=10)
                response = self.client.post(
                    "/ask", json={"question": "synthetic"},
                    headers={"Authorization": "Bearer " + self.token(oid=USER, aud=DEMO_API, azp=DEMO_CLIENT)},
                )
                self.assertEqual(response.status_code, 429)
                self.demo.assert_not_called()
            finally:
                release.set()
            self.assertEqual([future.result().status_code for future in futures], [200, 200])
        self.runner.side_effect = None
        self.assertEqual(self.post().status_code, 200)

    @patch("delegated_probe.connect_with_token")
    @patch("delegated_identity.msal.ConfidentialClientApplication")
    @patch("delegated_probe.vault_certificate_credential", return_value={"private_key": "synthetic"})
    def test_concurrent_users_keep_assertions_tokens_connections_and_results_isolated(self, cert, factory, connect):
        barrier = Barrier(2)
        tokens = {self.token(oid=user): user for user in (USER, OTHER)}
        connections = []

        def make_client(*args, **kwargs):
            client = Mock()
            def acquire(*, user_assertion, scopes):
                barrier.wait(timeout=10)
                return {"access_token": "sql-" + tokens[user_assertion], "token_type": "Bearer"}
            client.acquire_token_on_behalf_of.side_effect = acquire
            return client

        def make_connection(token, **kwargs):
            connection = Mock()
            user = token.removeprefix("sql-")
            cursor = connection.cursor.return_value
            cursor.fetchone.return_value = (user, user)
            cursor.fetchmany.return_value = [("DEMO-PROG-001" if user == OTHER else "DEMO-PROG-002", 4)]
            connections.append(connection)
            return connection

        factory.side_effect = make_client
        connect.side_effect = make_connection
        client = TestClient(create_app(self.settings, signing_keys=self.keys, answer_question=self.demo))
        def request(token):
            return client.post(
                "/delegated-probe", json={"mode": "evidence"},
                headers={"Authorization": "Bearer " + token},
            )
        with patch.dict(os.environ, {"QUARTERMASTER_SQL_SERVER": "unrelated-environment-value"}):
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(request, tokens))
            self.assertEqual(os.environ["QUARTERMASTER_SQL_SERVER"], "unrelated-environment-value")
        for response, user in zip(responses, tokens.values()):
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["validated_caller_object_id"], user)
            self.assertEqual(response.json()["sql_login"], user)
            expected = "DEMO-PROG-001" if user == OTHER else "DEMO-PROG-002"
            self.assertEqual(response.json()["synthetic_program_counts"][0]["program_id"], expected)
        first, second = factory.call_args_list
        self.assertIsNot(first.kwargs["token_cache"], second.kwargs["token_cache"])
        self.assertEqual(len(connections), 2)
        for connection in connections:
            connection.close.assert_called_once()
            connection.cursor.return_value.close.assert_called_once()
        for call in connect.call_args_list:
            self.assertEqual(call.kwargs, {"server": self.probe.sql_server, "database": self.probe.sql_database})
        self.assertFalse(pyodbc.pooling)
        self.demo.assert_not_called()

    @patch("delegated_probe.parse_certificate_credential")
    @patch("delegated_probe.SecretClient")
    @patch("delegated_probe.ManagedIdentityCredential")
    def test_vault_retrieves_only_the_pinned_secret_and_never_uses_local_credentials(self, identity, vault, parse):
        secret_client = vault.return_value.__enter__.return_value
        secret_client.get_secret.return_value.value = self.bundle
        parse.return_value = {"private_key": "synthetic"}
        self.assertEqual(vault_certificate_credential(self.probe), {"private_key": "synthetic"})
        self.assertEqual(vault.call_args.kwargs["vault_url"], "https://synthetic-vault.vault.usgovcloudapi.net")
        secret_client.get_secret.assert_called_once_with("obo-certificate", "a" * 32)
        self.assertEqual(parse.call_count, 1)
        self.assertIn("BEGIN PRIVATE KEY", parse.call_args.args[0])
        for bundle in ("", "x" * 65537, self.bundle + self.bundle, "-----BEGIN CERTIFICATE-----invalid-----END CERTIFICATE-----"):
            secret_client.get_secret.return_value.value = bundle
            with self.subTest(bundle_length=len(bundle)), self.assertRaises(ProbeError):
                vault_certificate_credential(self.probe)

    @patch("delegated_probe.connect_with_token")
    @patch("delegated_probe.exchange_token")
    @patch("delegated_probe.vault_certificate_credential", side_effect=RuntimeError("secret setup failure"))
    def test_vault_failure_stops_before_obo_and_sql(self, cert, exchange, connect):
        with self.assertRaises(RuntimeError):
            run_hosted_probe(self.probe, Caller(USER, "synthetic-assertion"))
        exchange.assert_not_called()
        connect.assert_not_called()

    def test_enablement_requires_pinned_government_configuration_and_separate_audience(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(probe_settings_from_environment(TENANT))
            os.environ["QUARTERMASTER_DELEGATED_PROBE_ENABLED"] = "1"
            with self.assertRaises(ValueError):
                probe_settings_from_environment(TENANT)
            os.environ.update({
                "QUARTERMASTER_DELEGATED_PROBE_ENABLED": "true",
                "QUARTERMASTER_DELEGATED_API_CLIENT_ID": PROBE_API,
                "QUARTERMASTER_DELEGATED_ALLOWED_CLIENT_IDS": json.dumps([PROBE_CLIENT]),
                "QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS": json.dumps([USER]),
                "QUARTERMASTER_SQL_SERVER": self.probe.sql_server,
                "QUARTERMASTER_SQL_DATABASE": self.probe.sql_database,
                "QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL": SECRET_URL,
            })
            self.assertEqual(probe_settings_from_environment(TENANT).api_client_id, PROBE_API)
            os.environ["QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS"] = "{}"
            with self.assertRaises(ValueError):
                probe_settings_from_environment(TENANT)
        for updates in (
            {"certificate_secret_url": SECRET_URL.replace(".usgovcloudapi.net", ".azure.net")},
            {"certificate_secret_url": SECRET_URL.rsplit("/", 1)[0]},
            {"allowed_user_ids": ()}, {"allowed_client_ids": (PROBE_API,)},
            {"sql_server": "commercial.database.windows.net"},
        ):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                replace(self.probe, **updates)
        with self.assertRaises(ValueError):
            replace(self.settings, program_policies={USER: ["DEMO-PROG-001"]}, delegated_probe=replace(self.probe, tenant_id=UNAPPROVED))
        with self.assertRaises(ValueError):
            replace(self.settings, program_policies={USER: ["DEMO-PROG-001"]}, delegated_probe=replace(self.probe, api_client_id=DEMO_API))

    def test_chat_enablement_requires_pinned_government_configuration_and_demo_audience(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(KeyError):
                chat_settings_from_environment(TENANT, DEMO_API)
            for value in ("false", "1", ""):
                os.environ["QUARTERMASTER_DELEGATED_CHAT_ENABLED"] = value
                with self.subTest(value=value), self.assertRaises(ValueError):
                    chat_settings_from_environment(TENANT, DEMO_API)
            os.environ.update({
                "QUARTERMASTER_DELEGATED_CHAT_ENABLED": "true",
                "QUARTERMASTER_SQL_SERVER": self.chat.sql_server,
                "QUARTERMASTER_SQL_DATABASE": self.chat.sql_database,
                "QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL": SECRET_URL,
            })
            self.assertEqual(chat_settings_from_environment(TENANT, DEMO_API).api_client_id, DEMO_API)
            del os.environ["QUARTERMASTER_DELEGATED_CHAT_ENABLED"]
            self.assertEqual(chat_settings_from_environment(TENANT, DEMO_API).api_client_id, DEMO_API)
            os.environ["QUARTERMASTER_DELEGATED_CHAT_API_CLIENT_ID"] = PROBE_API
            self.assertEqual(chat_settings_from_environment(TENANT, DEMO_API).api_client_id, PROBE_API)
            os.environ["QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL"] = "https://vault.azure.net/secrets/x/" + ("a" * 32)
            with self.assertRaises(ValueError):
                chat_settings_from_environment(TENANT, DEMO_API)
        with self.assertRaises(ValueError):
            replace(self.settings, delegated_chat=replace(self.chat, api_client_id=PROBE_API))


if __name__ == "__main__":
    unittest.main()
