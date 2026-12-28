"""Positive registered termination over actual runtime/native jobs and TLS.

Reuses frozen core crypto/proxy fixture functions without editing that core.
This tests worker closure proof, NOT AF2 confirmed-abort/commit acknowledgment
or a successful catalog mutation. Lifecycle conflict metadata is test-only.
"""

import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import unittest

from cryptography.hazmat.primitives import hashes
import httpx
import jwt

sys.path.insert(0, "/app/ontology")
sys.path.append("/test-contracts/managed")

import test_managed_supported_startup_image as core
from test_managed_runtime_boundaries import WITNESS
from test_managed_supported_startup_support import build_delivery


class ManagedRegisteredWorkerImageTests(unittest.TestCase):
    def setUp(self):
        # Test fixture reuse only: never inherit/discover the core test again.
        core.ManagedSupportedStartupImageTests.setUp(self)

    def token(self, client=None):
        if client is None:
            return core.ManagedSupportedStartupImageTests.token(self)
        return core.ManagedSupportedStartupImageTests.token(self, client=client)

    def test_registered_native_rollback_produces_exact_worker_proof_but_live_or_commit_dispatched_does_not(self):
        for profile in ("direct-https", "appservice-proxy"):
            with self.subTest(profile=profile):
                with socket.socket() as reservation:
                    reservation.bind(("0.0.0.0", 8000))
                delivery = build_delivery(
                    pins=self.pins, certificate_pin=self.certificate.fingerprint(hashes.SHA256()).hex(),
                    now=self.now, profile=profile)
                ledger = self.directory / (profile + ".worker-ledger.jsonl")
                fixture = self.directory / (profile + ".registered.json")
                response_path = self.directory / (profile + ".control.json")
                jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.jwt_key.public_key(), as_dict=True)
                fixture.write_text(json.dumps({
                    "delivery": delivery, "ledger": str(ledger),
                    "certificate_bundle": self.certificate_pem + self.key_pem,
                    "jwks": {"keys": [jwk | {"kid": "image-test-jwk", "alg": "RS256", "use": "sig"}]},
                }))
                fixture.chmod(0o600)
                process = subprocess.Popen(
                    [sys.executable, "/test-contracts/managed/test_managed_registered_worker_support.py",
                     str(fixture), str(response_path)],
                    cwd="/app", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    start_new_session=True,
                )
                client, proxy_cleanup = None, None
                command_id = 0

                def control(action, request_uuid, **fields):
                    nonlocal command_id
                    command_id += 1
                    message = {"action": action, "request_uuid": request_uuid,
                               "command_id": command_id, **fields}
                    process.stdin.write(json.dumps(message).encode() + b"\n")
                    process.stdin.flush()
                    deadline = time.monotonic() + 15
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            self.fail("owned registered-worker runtime exited during control operation")
                        if response_path.exists():
                            value = json.loads(response_path.read_text())
                            if value.get("command_id") == command_id:
                                self.assertTrue(value["ok"], value)
                                return value
                        time.sleep(0.025)
                    self.fail("native worker control operation exceeded bounded wait")

                try:
                    port = 8000
                    if profile == "appservice-proxy":
                        port, proxy_cleanup = core.ManagedSupportedStartupImageTests.proxy(self)
                    client = httpx.Client(
                        base_url=f"https://127.0.0.1:{port}", headers={"Host": "127.0.0.1"},
                        verify=self.context, trust_env=False, timeout=5, follow_redirects=False)
                    deadline = time.monotonic() + 30
                    while True:
                        self.assertIsNone(process.poll(), "owned runtime exited before ready")
                        try:
                            ready = client.get("/")
                            if ready.status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                        if time.monotonic() >= deadline:
                            self.fail("owned registered-worker runtime never became ready")
                        time.sleep(0.1)
                    initial = core.ManagedSupportedStartupImageTests.events(ledger)
                    self.assertFalse(any(event["kind"] in (
                        "sql", "sql-connect", "obo", "witness-current") for event in initial))
                    headers = {"Authorization": "Bearer " + self.token(client=WITNESS)}
                    route = "/_ontology-worker/v1/termination"
                    for commit_boundary, suffix in ((False, "0011"), (True, "0012")):
                        request_uuid = "00000000-0000-4000-8000-00000000" + suffix
                        registered = control("register", request_uuid, assertion=self.token())
                        self.assertEqual(registered["conflict"], "revision-conflict")
                        self.assertFalse(registered["effects_dispatched"])
                        query = {key: registered[key] for key in (
                            "request_uuid", "intent_hash", "worker_reference")}
                        live = client.post(route, json=query, headers=headers)
                        self.assertEqual(live.status_code, 503)
                        self.assertEqual(live.json(), {"code": "worker-termination-unavailable"})
                        closed = control("close", request_uuid, commit_boundary=commit_boundary)
                        query["worker_reference"] = closed["worker_reference"]
                        result = client.post(route, json=query, headers=headers)
                        if commit_boundary:
                            self.assertTrue(closed["closure"]["commit_dispatched"])
                            self.assertEqual(result.status_code, 503)
                            self.assertEqual(result.json(), {"code": "worker-termination-unavailable"})
                            continue
                        self.assertEqual(result.status_code, 200, result.text)
                        proof = result.json()
                        self.assertEqual(proof["format"], "managed-native-worker-termination-v1")
                        self.assertEqual(proof["native_fingerprint"],
                                         self.pins["fingerprints"]["native_transport_fingerprint"])
                        self.assertEqual(proof["request_uuid"], request_uuid)
                        self.assertEqual(proof["intent_hash"], registered["intent_hash"])
                        self.assertEqual(proof["binding_reference"], registered["binding_reference"])
                        self.assertEqual(proof["prepared_reference"], registered["prepared_reference"])
                        self.assertEqual(proof["closure"], closed["closure"])
                        self.assertFalse(proof["closure"]["commit_dispatched"])
                        self.assertTrue(proof["closure"]["worker_closed"])
                        self.assertEqual((proof["closure"]["transaction_count"],
                                          proof["closure"]["transaction_state"]), (0, 0))
                        self.assertTrue(proof["connection_closed"])
                        self.assertTrue(proof["native_jobs_complete"])
                        # Exact binding must survive repeat proof reads. A
                        # status read neither changes lifecycle nor clears it.
                        self.assertEqual(client.post(route, json=query, headers=headers).json(), proof)
                        for changed, status in (
                            (query | {"intent_hash": "0" * 64}, 404),
                            (query | {"worker_reference": "00000000-0000-4000-8000-000000000097"}, 503),
                        ):
                            denied = client.post(route, json=changed, headers=headers)
                            self.assertEqual(denied.status_code, status)
                            self.assertNotIn("closure", denied.json())
                        self.assertEqual(hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).digest(),
                                         hashlib.sha256(json.dumps(
                                             client.post(route, json=query, headers=headers).json(),
                                             sort_keys=True).encode()).digest())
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
                        self.fail("registered-worker runtime failed bounded shutdown")
                self.assertEqual(process.returncode, 0, f"stdout={stdout!r}; stderr={stderr!r}")
                final = core.ManagedSupportedStartupImageTests.events(ledger)
                self.assertEqual(sum(event["kind"] == "sql-connect" for event in final),
                                 sum(event["kind"] == "sql-close" for event in final))


if __name__ == "__main__":
    unittest.main()
