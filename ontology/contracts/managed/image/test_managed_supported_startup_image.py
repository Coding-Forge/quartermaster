"""Positive supported-startup image smoke over real TLS sockets.

Runs the real entry/runtime/app/store/native reader. Only external delivery,
identity providers, ODBC and witness are doubled in the owned child process.
Both worker transport profiles use actual TLS; proxy HTTPS terminates in an
owned external gateway, never by rewriting ASGI scheme/identity.

This covers built asset delivery, JWT admission, a native version read and
worker guards. Browser interaction, record browsing and save/conflict/ack are
still separately required; serving HTML is not browser/complete-UI proof.
"""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import httpx
import jwt

sys.path.insert(0, "/app/ontology")
sys.path.append("/test-contracts/managed")

from test_managed_current_policy import OID
from test_managed_runtime_boundaries import API, TENANT, WEB, WITNESS
from test_managed_supported_startup_support import build_delivery, load_independent_pins


class ManagedSupportedStartupImageTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual((os.getuid(), os.geteuid(), os.getgid(), os.getegid()), (10001,) * 4)
        self.pins = load_independent_pins()  # Missing/mismatched input FAILS, never skips.
        self.assertEqual(json.loads(Path("/app/ontology/managed/image-release.json").read_text()),
                         self.pins["image_release"])
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.now = datetime.now(timezone.utc)
        self.jwt_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
        certificate = (
            x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(self.now - timedelta(hours=1))
            .not_valid_after(self.now + timedelta(hours=2))
            .add_extension(x509.SubjectAlternativeName([
                x509.DNSName("127.0.0.1"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                critical=False)
            .sign(key, hashes.SHA256()))
        self.certificate = certificate
        self.certificate_pem = certificate.public_bytes(serialization.Encoding.PEM).decode()
        self.key_pem = key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()).decode()
        self.ca_path, self.key_path = self.directory / "test-ca.pem", self.directory / "test-key.pem"
        self.ca_path.write_text(self.certificate_pem)
        self.key_path.write_text(self.key_pem)
        self.key_path.chmod(0o600)
        self.context = ssl.create_default_context(cafile=str(self.ca_path))

    def token(self, client=WEB, oid=OID):
        timestamp = int(datetime.now(timezone.utc).timestamp())
        return jwt.encode({
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0", "aud": API, "ver": "2.0",
            "tid": TENANT, "oid": oid, "azp": client, "scp": "access_as_user",
            "iat": timestamp - 60, "nbf": timestamp - 60, "exp": timestamp + 600,
        }, self.jwt_key, algorithm="RS256", headers={"kid": "image-test-jwk"})

    def proxy(self):
        """Owned real HTTPS gateway forwarding to the actual HTTP listener."""
        class Gateway(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def forward(self):
                if any(name.lower().startswith("x-forwarded-") for name in self.headers):
                    self.send_error(403)
                    return
                body = self.rfile.read(int(self.headers.get("content-length", "0")))
                headers = {name: value for name, value in self.headers.items()
                           if name.lower() not in ("connection", "transfer-encoding")}
                headers.update({
                    "X-Forwarded-Proto": "https", "X-Forwarded-Host": "127.0.0.1",
                    "X-Forwarded-For": self.client_address[0],
                })
                connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
                try:
                    connection.request(self.command, self.path, body=body, headers=headers)
                    response = connection.getresponse()
                    content = response.read()
                    self.send_response(response.status)
                    for name, value in response.getheaders():
                        if name.lower() not in ("content-length", "connection", "transfer-encoding"):
                            self.send_header(name, value)
                    self.send_header("Content-Length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                finally:
                    connection.close()

            do_GET = forward
            do_POST = forward

        server = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(self.ca_path), str(self.key_path))
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()

        def cleanup():
            server.shutdown()
            server.server_close()
            thread.join(5)
            self.assertFalse(thread.is_alive(), "owned HTTPS gateway leaked")

        return server.server_port, cleanup

    @staticmethod
    def events(path):
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_real_enabled_entry_tls_assets_jwt_native_read_and_worker_guards_under_both_profiles(self):
        for profile in ("direct-https", "appservice-proxy"):
            with self.subTest(profile=profile):
                # Never reuse an existing server on the fixed supported port.
                with socket.socket() as reservation:
                    reservation.bind(("0.0.0.0", 8000))
                delivery = build_delivery(
                    pins=self.pins, certificate_pin=self.certificate.fingerprint(hashes.SHA256()).hex(),
                    now=self.now, profile=profile)
                ledger = self.directory / (profile + ".events.jsonl")
                jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.jwt_key.public_key(), as_dict=True)
                fixture_path = self.directory / (profile + ".fixture.json")
                fixture_path.write_text(json.dumps({
                    "delivery": delivery, "ledger": str(ledger),
                    "certificate_bundle": self.certificate_pem + self.key_pem,
                    "jwks": {"keys": [jwk | {"kid": "image-test-jwk", "alg": "RS256", "use": "sig"}]},
                }))
                fixture_path.chmod(0o600)
                process = subprocess.Popen(
                    [sys.executable, "ontology/managed_startup.py"], cwd="/app",
                    env=dict(os.environ) | {
                        "PYTHONPATH": "/test-contracts/managed/fixtures/supported-startup",
                        "ONTOLOGY_TEST_STARTUP_FIXTURE": str(fixture_path),
                        "ONTOLOGY_MANAGED_ENABLED": "true",
                        "ONTOLOGY_MANAGED_BOOTSTRAP": json.dumps(delivery["bootstrap"]),
                    },
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                )
                proxy_cleanup = None
                client = None
                try:
                    port = 8000
                    if profile == "appservice-proxy":
                        port, proxy_cleanup = self.proxy()
                    client = httpx.Client(
                        base_url=f"https://127.0.0.1:{port}", headers={"Host": "127.0.0.1"},
                        verify=self.context, trust_env=False, follow_redirects=False, timeout=5)
                    deadline = time.monotonic() + 30
                    while True:
                        if process.poll() is not None:
                            stdout, stderr = process.communicate(timeout=3)
                            self.fail(f"supported startup exited: {process.returncode}; "
                                      f"stdout={stdout!r}; stderr={stderr!r}")
                        try:
                            response = client.get("/")
                            if response.status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                        if time.monotonic() >= deadline:
                            self.fail("owned supported startup never became ready")
                        time.sleep(0.1)
                    startup = self.events(ledger)
                    self.assertTrue(any(event["kind"] == "bundle" for event in startup))
                    self.assertTrue(any(event["kind"] == "kv" for event in startup))
                    self.assertFalse(any(event["kind"] in (
                        "sql", "sql-connect", "obo", "witness-current") for event in startup),
                        "startup performed SQL/OBO/authority work")
                    built = Path("/app/ontology/web/dist-managed")
                    manifest = json.loads((built / "managed-build.json").read_text())
                    self.assertEqual(hashlib.sha256(response.content).hexdigest(),
                                     manifest["assets"]["index.html"])
                    for asset in manifest["assets"]:
                        route = "/auth/redirect" if asset == "auth/redirect.html" else "/" + asset
                        asset_response = client.get(route)
                        self.assertEqual(asset_response.status_code, 200)
                        self.assertEqual(hashlib.sha256(asset_response.content).hexdigest(),
                                         manifest["assets"][asset])
                    config = client.get("/ontology/v1/web-config")
                    self.assertEqual(config.status_code, 200)
                    path = "/ontology/v1/catalogs/quartermaster-supply-chain/versions"
                    denied = client.get(path, headers={
                        "Authorization": "Bearer " + self.token(oid=API)})
                    self.assertEqual(denied.status_code, 403)
                    self.assertFalse(any(event["kind"] == "sql-connect" for event in self.events(ledger)))
                    allowed = client.get(path, headers={"Authorization": "Bearer " + self.token()})
                    self.assertEqual(allowed.status_code, 200, allowed.text)
                    actual_catalog = json.loads(Path(
                        "/test-contracts/fixtures/supply-chain.catalog.json").read_text())
                    self.assertEqual(allowed.json()["data"]["items"],
                                     [{"catalog_version": actual_catalog["catalog_version"]}])
                    native = self.events(ledger)
                    for boundary in ("jwks", "obo", "witness-current", "sql-connect", "sql-close"):
                        self.assertTrue(any(event["kind"] == boundary for event in native), boundary)
                    self.assertFalse(any("ManagedSaveDraftCore " in event.get("statement", "")
                                         for event in native), "read dispatched mutation")
                    query = {"request_uuid": "00000000-0000-4000-8000-000000000099",
                             "intent_hash": "1" * 64,
                             "worker_reference": "00000000-0000-4000-8000-000000000098"}
                    worker_path = "/_ontology-worker/v1/termination"
                    wrong_client = client.post(worker_path, json=query, headers={
                        "Authorization": "Bearer " + self.token()})
                    self.assertEqual(wrong_client.status_code, 401, wrong_client.text)
                    witness_headers = {"Authorization": "Bearer " + self.token(client=WITNESS)}
                    absent = client.post(worker_path, json=query, headers=witness_headers)
                    self.assertEqual(absent.status_code, 503)
                    self.assertEqual(absent.json(), {"code": "worker-termination-unavailable"})
                    browser_worker = client.post(worker_path, json=query, headers={
                        **witness_headers, "Origin": "https://127.0.0.1"})
                    self.assertEqual(browser_worker.status_code, 403)
                    if profile == "appservice-proxy":
                        # The proxy profile must not admit a direct caller
                        # lacking its qualified forwarding evidence.
                        with httpx.Client(trust_env=False) as direct:
                            unqualified = direct.post(
                                "http://127.0.0.1:8000" + worker_path, json=query,
                                headers={"Host": "127.0.0.1", **witness_headers})
                        self.assertEqual(unqualified.status_code, 403)
                finally:
                    if client:
                        client.close()
                    if proxy_cleanup:
                        proxy_cleanup()
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGTERM)
                    try:
                        stdout, stderr = process.communicate(timeout=20)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.communicate(timeout=3)
                        self.fail("supported startup failed bounded graceful shutdown")
                self.assertEqual(process.returncode, 0,
                                 f"stdout={stdout!r}; stderr={stderr!r}")
                final = self.events(ledger)
                self.assertEqual(sum(event["kind"] == "sql-connect" for event in final),
                                 sum(event["kind"] == "sql-close" for event in final))


if __name__ == "__main__":
    unittest.main()
