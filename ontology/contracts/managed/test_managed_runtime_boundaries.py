"""Concrete managed identity/settings/transport inspection, not startup E2E.

JWT verification/key acquisition is real with external JWKS HTTP mocked. Scope
objects below are inspection unit inputs, not an ASGI scheme/header rewrite or
evidence that a TLS/proxy listener was exercised.
"""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.requests import Request

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_policy import CurrentPolicy
from managed_runtime import ManagedIdentity, ManagedTransport
from managed_settings import Settings
from pilot.contracts import PilotError
from test_managed_acquisition import DownloadStream, NOW, encode
from test_managed_current_policy import OID, TENANT, actual_prepared_dataset, policy_document


API, WEB, WITNESS = [f"00000000-0000-4000-8000-{i:012x}" for i in (10, 11, 12)]
ORIGIN = "https://managed-test.invalid"


def settings_document(profile="appservice-proxy"):
    certificate = "https://test-only-vault.vault.usgovcloudapi.net/secrets/delegation/" + "a" * 32
    cursor = "https://test-only-vault.vault.usgovcloudapi.net/secrets/cursor/" + "b" * 32
    peers = ["127.0.0.1/32"] if profile == "appservice-proxy" else []
    qualification = {
        "format": "ontology-managed-transport-qualification-v1", "profile": profile,
        "public_origin": ORIGIN, "trusted_proxy_cidrs": peers,
        "qualification_reference": "test-only-explicit-transport-qualification",
        "valid_from": (NOW - timedelta(hours=1)).isoformat(),
        "valid_until": (NOW + timedelta(hours=1)).isoformat(),
    }
    return {
        "format": "ontology-managed-settings-v1", "generation": "test-only-generation",
        "public_origin": ORIGIN, "tenant_id": TENANT, "api_client_id": API,
        "spa_client_ids": [WEB], "web_client_id": WEB, "witness_client_id": WITNESS,
        "certificate_secret_url": certificate, "certificate_sha256": "a" * 64,
        "certificate_reference_sha256": hashlib.sha256(certificate.encode()).hexdigest(),
        "cursor": {"key_id": "test", "secret_url": cursor,
                   "reference_sha256": hashlib.sha256(cursor.encode()).hexdigest()},
        "transport": {
            "profile": profile, "trusted_proxy_cidrs": peers,
            "qualification_reference": qualification["qualification_reference"],
            "qualification_sha256": hashlib.sha256(encode(qualification)).hexdigest(),
            "tls_secret_url": None if peers else certificate,
            "tls_certificate_sha256": None if peers else "a" * 64,
        },
        "sql_host": "test-only.high-database.fabric.microsoft.us", "sql_database": "test_only",
        "allowed_sql_targets": [["test-only.high-database.fabric.microsoft.us", "test_only"]],
        "witness_origin": "https://test-only-witness.azurewebsites.us",
        "witness_scope": f"api://{WITNESS}/.default",
        "allowed_witness_origins": ["https://test-only-witness.azurewebsites.us"],
        "binding_hash": "b" * 64, "qualification_sha256": "c" * 64,
        "asset_manifest_sha256": "d" * 64, "asset_build_id": "test-only-build",
        "contract_fingerprint": "e" * 64,
    }, qualification


class ManagedTransportBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def transport(self, profile):
        document, qualification = settings_document(profile)
        settings = Settings.model_validate_json(encode(document))
        acquisition = SimpleNamespace(
            materials=SimpleNamespace(read=Mock(return_value=encode(qualification))),
            clock=lambda: (NOW, 0.1), check_release=Mock())
        return ManagedTransport(settings=settings, acquisition=acquisition)

    @staticmethod
    def request(*, scheme="http", headers=(), peer="127.0.0.1", query=b"", path="/_ontology-worker/v1/termination"):
        return Request({
            "type": "http", "http_version": "1.1", "method": "POST",
            "scheme": scheme, "path": path, "raw_path": path.encode(),
            "query_string": query, "headers": [(b"host", b"managed-test.invalid"), *headers],
            "server": ("managed-test.invalid", 443), "client": (peer, 12345),
        })

    async def test_direct_and_qualified_proxy_are_explicit_and_never_rewrite_scheme_peer_or_headers(self):
        direct = self.transport("direct-https")
        proxy = self.transport("appservice-proxy")
        for transport, request in (
            (direct, self.request(scheme="https")),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https")])),
        ):
            with self.subTest(profile=transport.settings.transport.profile):
                original = deepcopy(request.scope)
                result = await transport.worker(request)
                self.assertEqual(result.profile, transport.settings.transport.profile)
                self.assertTrue(result.worker)
                self.assertEqual(result.host, "managed-test.invalid")
                self.assertEqual(request.scope, original)
        for transport, request in (
            (direct, self.request()),
            (direct, self.request(scheme="https", headers=[(b"x-forwarded-proto", b"https")])),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https")], peer="127.0.0.2")),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https,http")])),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https"),
                                         (b"x-forwarded-proto", b"https")])),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https"),
                                         (b"x-forwarded-host", b"other.invalid")])),
            (proxy, self.request(headers=[(b"x-forwarded-proto", b"https"),
                                         (b"forwarded", b"proto=https")])),
        ):
            with self.subTest(scope=request.scope, profile=transport.settings.transport.profile):
                with self.assertRaises(ManagedError) as caught:
                    await transport.worker(request)
                self.assertEqual((caught.exception.status, caught.exception.code), (403, "transport-denied"))

    async def test_worker_rejects_browser_state_asserted_identity_and_query_under_both_profiles(self):
        for profile in ("direct-https", "appservice-proxy"):
            transport = self.transport(profile)
            base = [] if profile == "direct-https" else [(b"x-forwarded-proto", b"https")]
            scheme = "https" if profile == "direct-https" else "http"
            for name, value in (
                (b"origin", ORIGIN.encode()), (b"cookie", b"session=test-only"),
                (b"x-ms-client-principal", b"test-only"), (b"x-role", b"editor"),
            ):
                with self.subTest(profile=profile, header=name):
                    with self.assertRaises(ManagedError) as caught:
                        await transport.worker(self.request(scheme=scheme, headers=base + [(name, value)]))
                    self.assertEqual(caught.exception.code, "transport-denied")
            with self.assertRaises(ManagedError):
                await transport.worker(self.request(scheme=scheme, headers=base, query=b"x=1"))

    async def test_expired_or_mixed_transport_qualification_blocks_before_request_inspection(self):
        document, qualification = settings_document()
        settings = Settings.model_validate_json(encode(document))
        for raw, now in ((encode(qualification | {"public_origin": "https://other.invalid"}), NOW),
                         (encode(qualification), NOW + timedelta(hours=2))):
            with self.subTest(now=now):
                acquisition = SimpleNamespace(
                    materials=SimpleNamespace(read=Mock(return_value=raw)),
                    clock=lambda: (now, 0.1), check_release=Mock())
                with self.assertRaises(ManagedError) as caught:
                    ManagedTransport(settings=settings, acquisition=acquisition)
                self.assertEqual(caught.exception.code, "transport-unqualified")

    def test_settings_forbid_identity_scope_mix_unversioned_secret_and_global_proxy_trust(self):
        document, _ = settings_document()
        changes = [
            {"witness_client_id": WEB},
            {"certificate_secret_url": document["certificate_secret_url"].rsplit("/", 1)[0]},
            {"cursor": document["cursor"] | {"reference_sha256": "0" * 64}},
            {"transport": document["transport"] | {"trusted_proxy_cidrs": ["0.0.0.0/0"]}},
            {"unknown": "denied"},
        ]
        for change in changes:
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    Settings.model_validate_json(encode(document | change))


class ManagedIdentityBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.dataset = actual_prepared_dataset()

    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.now = datetime.now(timezone.utc)
        document = policy_document(self.dataset, {self.dataset.records[0].identity_hash})
        document.update(valid_from=(self.now - timedelta(hours=1)).isoformat(),
                        valid_until=(self.now + timedelta(hours=1)).isoformat())
        self.policy = CurrentPolicy(raw=encode(document), clock=lambda: (self.now, 0.1), release_check=Mock())
        settings, _ = settings_document()
        self.settings = Settings.model_validate_json(encode(settings))
        self.jwks_requests, self.streams = [], []
        public = jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        self.jwks = {"keys": [public | {"kid": "test-key", "alg": "RS256", "use": "sig"}]}

        def response(request):
            self.jwks_requests.append(request)
            self.assertEqual(str(request.url),
                             f"https://login.microsoftonline.us/{TENANT}/discovery/v2.0/keys")
            stream = DownloadStream([encode(self.jwks)])
            self.streams.append(stream)
            return httpx.Response(200, stream=stream)

        real_client = httpx.Client

        def jwks_client(**kwargs):
            self.assertEqual(kwargs, {
                "timeout": 10, "follow_redirects": False, "trust_env": False,
            })
            # HTTPX's default transport constructor uses its own bound import;
            # replacing the public HTTPTransport export does not intercept it.
            # Keep the real Client/streaming/JWKS/JWT verification, injecting
            # only the external HTTP transport explicitly.
            return real_client(transport=httpx.MockTransport(response), **kwargs)

        self.enterContext(patch("pilot.identity.httpx.Client", side_effect=jwks_client))

    def token(self, client, **updates):
        timestamp = int(self.now.timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0", "aud": API, "ver": "2.0",
            "tid": TENANT, "oid": OID, "azp": client, "scp": "access_as_user",
            "iat": timestamp - 60, "nbf": timestamp - 60, "exp": timestamp + 120,
        }
        return jwt.encode(claims | updates, self.key, algorithm="RS256", headers={"kid": "test-key"})

    def test_management_and_worker_verify_real_jwt_but_admit_only_their_distinct_clients(self):
        for worker, accepted, denied in ((False, WEB, WITNESS), (True, WITNESS, WEB)):
            with self.subTest(worker=worker):
                identity = ManagedIdentity(self.settings, self.policy, lambda: (self.now, 0.1), worker=worker)
                caller, principal = identity.authenticate("Bearer " + self.token(accepted))
                self.assertEqual(caller.object_id, OID)
                self.assertEqual(principal.oid, OID)
                with self.assertRaises(PilotError) as caught:
                    identity.authenticate("Bearer " + self.token(denied))
                self.assertEqual(caught.exception.status, 401)
        self.assertTrue(self.jwks_requests)
        self.assertTrue(all(stream.closed for stream in self.streams))

    def test_wrong_audience_scope_or_subject_and_qualified_clock_expiry_deny(self):
        identity = ManagedIdentity(self.settings, self.policy, lambda: (self.now, 0.1))
        for updates in ({"aud": WEB}, {"scp": "unrelated"}, {"oid": API}):
            with self.subTest(updates=updates):
                with self.assertRaises(PilotError):
                    identity.authenticate("Bearer " + self.token(WEB, **updates))
        token = self.token(WEB)
        self.now += timedelta(seconds=121)
        with self.assertRaises(ManagedError) as caught:
            identity.authenticate("Bearer " + token)
        self.assertEqual((caught.exception.status, caught.exception.code), (401, "token-invalid"))


if __name__ == "__main__":
    unittest.main()
