from copy import deepcopy
from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt

from hosted import GOVERNMENT_SCOPE, SQL_SCOPE, Settings, create_app, managed_answer


TENANT = "11111111-1111-4111-8111-111111111111"
AUDIENCE = "22222222-2222-4222-8222-222222222222"
CLIENT = "33333333-3333-4333-8333-333333333333"
USER = "44444444-4444-4444-8444-444444444444"
OTHER = "55555555-5555-4555-8555-555555555555"


class HostedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.settings = Settings(
            TENANT, AUDIENCE, (CLIENT,), {USER: ["DEMO-PROG-001"]},
        )
        self.keys = Mock()
        self.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        self.runner = Mock(return_value={
            "answer": "Verified synthetic exposure",
            "tool_result": {"programs": [{"program_id": "DEMO-PROG-001"}]},
        })
        self.app = create_app(self.settings, signing_keys=self.keys, answer_question=self.runner)
        self.client = TestClient(self.app)

    def claims(self, **changes):
        now = int(datetime.now(timezone.utc).timestamp())
        return {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": AUDIENCE, "tid": TENANT, "oid": USER, "azp": CLIENT,
            "scp": "access_as_user", "ver": "2.0",
            "iat": now - 60, "nbf": now - 60, "exp": now + 3600,
        } | changes

    def headers(self, claims=None, key=None):
        token = jwt.encode(
            claims if claims is not None else self.claims(),
            key if key is not None else self.key,
            algorithm="RS256", headers={"kid": "synthetic-test-key"},
        )
        return {"Authorization": "Bearer " + token}

    def post(self, **kwargs):
        return self.client.post("/ask", json={"question": "Synthetic exposure question"}, **kwargs)

    def test_signed_caller_gets_server_policy_not_model_permissions(self):
        response = self.post(headers=self.headers())
        self.assertEqual(response.status_code, 200)
        _, policy, question = self.runner.call_args.args
        self.assertEqual(policy.allowed_program_ids, ("DEMO-PROG-001",))
        self.assertEqual(question, "Synthetic exposure question")
        self.assertNotIn("DEMO-PROG-002", response.text)
        self.assertIn("request_id", response.json())

    def test_missing_auth_and_spoofed_identity_header_fail(self):
        response = self.post(headers={"x-ms-client-principal": json.dumps({"oid": USER})})
        self.assertEqual(response.status_code, 401)
        self.keys.get_signing_key_from_jwt.assert_not_called()
        self.runner.assert_not_called()

    def test_invalid_claims_and_signature_never_reach_sql_or_model(self):
        cases = [
            self.claims(iss=f"https://login.microsoftonline.com/{TENANT}/v2.0"),
            self.claims(tid=OTHER), self.claims(aud=OTHER), self.claims(azp=OTHER),
            self.claims(scp="unrelated"), self.claims(ver="1.0"),
            self.claims(exp=1), self.claims(oid="not-an-object-id"),
        ]
        app_only = self.claims()
        app_only.pop("scp")
        app_only["roles"] = ["access_as_user"]
        cases.append(app_only)
        for claims in cases:
            with self.subTest(claims=claims):
                self.assertEqual(self.post(headers=self.headers(claims)).status_code, 401)
        self.assertEqual(self.post(headers=self.headers(key=self.other_key)).status_code, 401)
        self.runner.assert_not_called()

    def test_authenticated_but_unassigned_user_is_denied(self):
        response = self.post(headers=self.headers(self.claims(oid=OTHER)))
        self.assertEqual(response.status_code, 403)
        self.runner.assert_not_called()

    def test_request_cannot_supply_scope_or_unbounded_prompt(self):
        for body in (
            {"question": "Synthetic question", "allowed_programs": ["DEMO-PROG-002"]},
            {"question": "x" * 4001}, {"question": "   "},
        ):
            with self.subTest(body=body):
                response = self.client.post("/ask", headers=self.headers(), json=body)
                self.assertEqual(response.status_code, 422)
        self.runner.assert_not_called()

    def test_backend_failure_returns_only_correlation_not_secrets(self):
        self.runner.side_effect = RuntimeError("sensitive backend details")
        response = self.post(headers=self.headers())
        self.assertEqual(response.status_code, 503)
        self.assertIn("Request ID:", response.json()["detail"])
        self.assertNotIn("sensitive", response.text)

    def test_health_is_liveness_only_and_docs_disabled(self):
        self.assertEqual(self.client.get("/healthz").json(), {"status": "up"})
        self.assertEqual(self.client.get("/docs").status_code, 404)
        self.runner.assert_not_called()

    def test_configuration_fails_closed_and_freezes_entitlements(self):
        policies = {USER: ["DEMO-PROG-001"]}
        settings = Settings(TENANT, AUDIENCE, (CLIENT,), policies)
        policies[USER].append("DEMO-PROG-002")
        self.assertEqual(settings.program_policies[USER].allowed_program_ids, ("DEMO-PROG-001",))
        for clients, mapping in (((), policies), ((CLIENT,), {}), ((CLIENT,), {USER: []})):
            with self.subTest(clients=clients, mapping=mapping), self.assertRaises(ValueError):
                Settings(TENANT, AUDIENCE, clients, deepcopy(mapping))
        with self.assertRaises(ValueError):
            Settings(TENANT, AUDIENCE, (CLIENT,), {USER: ["DEMO-PROG-001"]},
                     project_endpoint="https://example.services.ai.azure.com/api/projects/test")

    def test_environment_requires_list_shaped_clients_and_explicit_version(self):
        environment = {
            "AZURE_GOV_TENANT_ID": TENANT,
            "QUARTERMASTER_API_CLIENT_ID": AUDIENCE,
            "QUARTERMASTER_ALLOWED_CLIENT_IDS": json.dumps([CLIENT]),
            "QUARTERMASTER_PROGRAM_POLICIES": json.dumps({USER: ["DEMO-PROG-001"]}),
            "QUARTERMASTER_AGENT_VERSION": "1",
        }
        with patch.dict("os.environ", environment, clear=True):
            self.assertEqual(Settings.from_environment().allowed_client_ids, (CLIENT,))
        with patch.dict("os.environ", environment | {
            "QUARTERMASTER_ALLOWED_CLIENT_IDS": json.dumps({CLIENT: "not a list"}),
        }, clear=True), self.assertRaises(ValueError):
            Settings.from_environment()
        environment.pop("QUARTERMASTER_AGENT_VERSION")
        with patch.dict("os.environ", environment, clear=True), self.assertRaises(KeyError):
            Settings.from_environment()

    @patch("azure.identity.get_bearer_token_provider")
    @patch("hosted.run_question")
    @patch("hosted.connect_with_token")
    @patch("azure.ai.projects.AIProjectClient")
    @patch("azure.identity.ManagedIdentityCredential")
    def test_hosted_path_uses_only_managed_identity_and_government_scopes(
        self, identity_type, project_type, sql_connect, run, bearer_provider,
    ):
        credential = identity_type.return_value.__enter__.return_value
        credential.get_token.return_value = SimpleNamespace(token="synthetic-placeholder")
        project = project_type.return_value.__enter__.return_value
        sql_connect.return_value = Mock()
        policy = self.settings.program_policies[USER]
        managed_answer(self.settings, policy, "Synthetic question")
        credential.get_token.assert_called_once_with(SQL_SCOPE)
        sql_connect.assert_called_once_with("synthetic-placeholder")
        bearer_provider.assert_called_once_with(credential, GOVERNMENT_SCOPE)
        self.assertEqual(project_type.call_args.kwargs["credential_scopes"], [GOVERNMENT_SCOPE])
        self.assertEqual(run.call_args.kwargs["agent_version"], "1")
        sql_connect.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
