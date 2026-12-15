"""Offline AF2 acceptance tests derived from api-contract.md sections 17.1–17.7.

Only external HTTP and native ODBC boundaries are replaced. The factory,
authentication, Session, transport methods, coordinator and verifier are real.
The SQL double models the approved atomic routine responses, not a SQL engine;
these tests make no platform/permission/durability qualification claim.
"""

import asyncio
import copy
import hashlib
import json
import socket
import struct
import threading
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

try:
    import httpx
    import jwt
    import pyodbc
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa, utils
    from cryptography.x509.oid import NameOID
    from fastapi.testclient import TestClient
except ImportError as error:
    # This isolated contracts subdirectory has no __init__.py, keeping optional
    # dependencies out of base contract discovery. Missing the AF2 extra is an
    # explicit blocker for this suite, never a skip.
    raise ImportError("AF2 tests require the locked authority-foundation extra") from error

from ontology.authority_foundation import contracts as c
from ontology.authority_foundation.api import create_app
from ontology.authority_foundation.config import (
    Budget, CertificateClient, PublicKey, Root, StartupGate,
)
from ontology.authority_foundation.provider import Provider
from ontology.authority_foundation import transports as t
from ontology.authority_foundation.verification import verify


UTC = timezone.utc
TENANT, OPERATOR, OTHER, SECURITY, RECORDS, EPOCH = [UUID(int=i) for i in range(1, 7)]
TARGET = "a" * 64


def wire(value):
    """Independent contract encoding/hash/signature oracle."""
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def hashed(kind, value):
    return hashlib.sha256(f"authority-foundation-{kind}-v1".encode() + wire(value)).hexdigest()


def signed(key, kind, value):
    return c.b64(key.sign(f"authority-foundation-{kind}-v1".encode() + wire(value),
                          padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                          hashes.SHA256()))


def public(key, reference):
    pem = key.public_key().public_bytes(serialization.Encoding.PEM,
                                        serialization.PublicFormat.SubjectPublicKeyInfo)
    return PublicKey(reference, pem, hashlib.sha256(pem).hexdigest())


def certificate(key, client_id, now):
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-af2")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(client_id.int)
            .not_valid_before(now - timedelta(days=2))
            .not_valid_after(now + timedelta(days=2)).sign(key, hashes.SHA256()))
    return CertificateClient(
        TENANT, client_id, cert.public_bytes(serialization.Encoding.PEM),
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                          serialization.NoEncryption()),
        hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest(),
    )


def policy(version=1, operators=(OPERATOR, OTHER)):
    subjects = [{"tenant_id": str(TENANT), "oid": str(oid), "roles": [role]}
                for oid, role in [*((o, "journal-operator") for o in operators),
                                  (SECURITY, "security-approver"),
                                  (RECORDS, "records-approver")]]
    return {
        "version": version, "subjects": subjects, "prospective_target_root_hash": TARGET,
        "permitted_actions": ["provider-check", "provider-policy-change",
                              "provider-receipt-inspect"],
        "ontology_operations_enabled": False,
    }


def make_root(keys, now):
    witness, security, records, human, obo, runtime = keys
    signing = public(witness, "witness-v1")
    approval_keys = {"security-approver": public(security, "security-v1"),
                     "records-approver": public(records, "records-v1")}
    human_pem = public(human, "human-v1").pem
    root = Root(
        manifest={}, manifest_hash="0" * 64, epoch=EPOCH, tenant_id=TENANT,
        target_root_hash=TARGET, journal_host="synthetic.high-database.fabric.microsoft.us",
        journal_database="SyntheticJournal",
        ledger_account="https://syntheticledger.blob.core.usgovcloudapi.net",
        ledger_container="records",
        head_account="https://synthetichead.blob.core.usgovcloudapi.net",
        head_container="heads", head_name="head.json", signing_key=signing,
        signing_key_uri="https://synthetic.vault.usgovcloudapi.net/keys/witness/version1",
        approval_keys=approval_keys, initial_policy=c.parse(c.Policy, policy()),
        start=now - timedelta(hours=1), end=now + timedelta(hours=1),
        retention_approval_ref="synthetic-retention", retained_genesis_checkpoint_hash=None,
        api_host="synthetic.azurewebsites.us", api_audience="synthetic-authority",
        approved_clients=frozenset({str(UUID(int=20))}), delegated_scope="Authority.Operator",
        preliminary_operator_oids=frozenset({OPERATOR, OTHER}),
        human_signing_keys={"human-v1": human_pem},
        obo_client=certificate(obo, UUID(int=21), now),
        witness_client=certificate(runtime, UUID(int=22), now),
        storage_scope="https://storage.azure.com/.default",
    )
    manifest = {
        "provider_epoch": str(EPOCH), "tenant_id": str(TENANT),
        "prospective_target_root_hash": TARGET, "journal_host": root.journal_host,
        "journal_database": root.journal_database, "ledger_account": root.ledger_account,
        "ledger_container": root.ledger_container, "head_account": root.head_account,
        "head_container": root.head_container, "head_name": root.head_name,
        "signing_key_version_ref": signing.reference, "signing_key_uri": root.signing_key_uri,
        "signing_public_key_sha256": signing.sha256,
        "approval_keys": {r: {"reference": k.reference, "sha256": k.sha256}
                          for r, k in approval_keys.items()},
        "initial_policy": policy(),
        "approved_operating_start": root.start.isoformat().replace("+00:00", "Z"),
        "approved_operating_end": root.end.isoformat().replace("+00:00", "Z"),
        "retention_approval_ref": root.retention_approval_ref,
        "physical_id": "authority-foundation-1", "format": "authority-foundation-json-1",
        "api_host": root.api_host, "api_audience": root.api_audience,
        "approved_clients": sorted(root.approved_clients), "delegated_scope": root.delegated_scope,
        "preliminary_operator_oids": sorted(map(str, root.preliminary_operator_oids)),
        "obo_client_id": str(root.obo_client.client_id),
        "obo_certificate_sha256": root.obo_client.certificate_sha256,
        "witness_client_id": str(root.witness_client.client_id),
        "witness_certificate_sha256": root.witness_client.certificate_sha256,
        "human_signing_keys": {"human-v1": hashlib.sha256(human_pem).hexdigest()},
        "sql_scope": root.sql_scope, "storage_scope": root.storage_scope,
        "vault_scope": root.vault_scope, "ontology_operations_enabled": False,
        "retained_build": "synthetic-af2-test", "custody_approval_ref": "synthetic-custody",
    }
    return replace(root, manifest=manifest, manifest_hash=hashed("root", manifest))


class BytesStream(httpx.AsyncByteStream):
    def __init__(self, value):
        self.value = value

    async def __aiter__(self):
        yield self.value


class Cursor:
    description = [("canonical_json",)]

    def __init__(self, cloud):
        self.cloud, self.sets, self.index = cloud, [], 0

    def execute(self, query, *parameters):
        cloud = self.cloud
        cloud.sql_calls.append((query, parameters))
        routine = query.split(".")[1].split()[0]
        if routine == "VerifyHistory":
            snap = cloud.snapshot
            self.sets = [
                [wire(snap["state"]).decode()] if snap["state"] is not None else [],
                [wire(e).decode() for e in snap["events"]],
                [wire(p).decode() for p in snap["policies"]],
                [wire(r).decode() for r in snap["receipts"]],
            ]
            return self
        phase = {"Genesis": "genesis", "PreparePolicy": "prepare",
                 "CommitPolicy": "commit", "AbortPolicy": "abort"}[routine]
        event = json.loads(parameters[-1])
        cloud.fail("sql-" + phase + "-before")
        if phase == "commit" and cloud.abort:
            self.sets = [[wire({"closure": "confirmed-abort",
                                "reference": "synthetic-closed-transaction",
                                "sha256": "b" * 64}).decode()]]
            return self
        # Model only the externally promised atomic routine transaction.
        snap = copy.deepcopy(cloud.snapshot)
        snap["events"].append(event)
        snap["state"] = event["after"]
        if phase in ("genesis", "commit"):
            snap["policies"].append(event["after_policy"])
        if phase != "prepare":
            snap["receipts"].append(event["receipt"])
        cloud.snapshot = snap
        cloud.fail("sql-" + phase + "-after")
        self.sets = [[wire({"closure": "committed"}).decode()]] if phase == "commit" else []
        return self

    def fetchmany(self, maximum):
        return [(s,) for s in self.sets[self.index][:maximum]]

    def nextset(self):
        self.index += 1
        return self.index < len(self.sets)

    def close(self):
        self.cloud.cursor_closes += 1


class Connection:
    def __init__(self, cloud):
        self.cloud = cloud
        self.timeout = 15

    def cursor(self):
        return Cursor(self.cloud)

    def close(self):
        self.cloud.trace.append("sql-close")
        self.cloud.fail("sql-close")


class Cloud:
    """Synthetic primary endpoints and native SQL boundary, no live I/O."""

    def __init__(self, root, signing_key):
        self.root, self.key = root, signing_key
        self.snapshot = {"state": None, "events": [], "policies": [], "receipts": []}
        self.head, self.etag, self.slots = None, 0, {}
        self.calls, self.sql_calls, self.connections, self.trace = [], [], [], []
        self.cursor_closes = self.cas_count = self.sign_count = self.inventory_count = 0
        self.fault = None
        self.abort = False
        self.on_cas = None
        self.list_xml = None
        self.retention_mode = "locked"
        self.retention_end = root.end
        self.token_failure = False

    def fail(self, stage):
        if self.fault == stage:
            raise RuntimeError("synthetic-secret-error-must-not-leak")

    def connect(self, connection_string, **kwargs):
        self.connections.append((connection_string, kwargs))
        self.fail("sql-connect")
        return Connection(self)

    def respond(self, status=200, data=b"", headers=None):
        return httpx.Response(status, headers=headers, stream=BytesStream(data))

    async def request(self, request):
        raw = await request.aread()
        self.calls.append((request.method, str(request.url), dict(request.headers), raw))
        url = urlsplit(str(request.url))
        if url.hostname == "login.microsoftonline.us":
            fields = parse_qs(raw.decode())
            self.trace.append("token:" + fields["scope"][0])
            if self.token_failure:
                return self.respond(403, b"{}")
            return self.respond(data=wire({"access_token": "synthetic-token",
                                           "token_type": "Bearer", "expires_in": 3600}))
        if url.hostname == "synthetic.vault.usgovcloudapi.net":
            self.sign_count += 1
            value = json.loads(raw)
            self.fail("sign-" + str(len(self.slots) + 1))
            signature = self.key.sign(c.unb64(value["value"]),
                                      padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                                      utils.Prehashed(hashes.SHA256()))
            return self.respond(data=wire({"kid": self.root.signing_key_uri,
                                           "value": c.b64(signature)}))
        if url.hostname == "synthetichead.blob.core.usgovcloudapi.net":
            if request.method == "GET":
                return (self.respond(404) if self.head is None else
                        self.respond(data=wire(self.head), headers={"etag": str(self.etag)}))
            self.cas_count += 1
            number = self.cas_count
            self.trace.append("cas-" + str(number))
            self.fail(f"cas-{number}-before")
            if self.on_cas:
                self.on_cas(number)
            matched = (request.headers.get("if-none-match") == "*" and self.head is None
                       or request.headers.get("if-match") == str(self.etag))
            if not matched:
                return self.respond(412)
            self.head, self.etag = json.loads(raw), self.etag + 1
            self.fail(f"cas-{number}-after")
            return self.respond(201, headers={"etag": str(self.etag)})
        if url.hostname == "syntheticledger.blob.core.usgovcloudapi.net":
            if request.method == "HEAD":
                return self.respond(headers={"x-ms-has-immutability-policy": "true",
                                              "x-ms-immutable-storage-with-versioning-enabled": "true"})
            if "comp=list" in url.query:
                self.inventory_count += 1
                listing = self.list_xml
                if listing is None:
                    listing = ("<EnumerationResults><Blobs>" + "".join(
                        f"<Blob><Name>{name}</Name><Properties><BlobType>BlockBlob</BlobType>"
                        "</Properties></Blob>" for name in sorted(self.slots)
                    ) + "</Blobs><NextMarker/></EnumerationResults>").encode()
                return self.respond(data=listing)
            name = url.path.split("/", 2)[2]
            sequence = int(name.rsplit("/", 1)[1].split(".")[0])
            if request.method == "PUT":
                self.fail(f"slot-{sequence}-before")
                if name in self.slots or request.headers.get("if-none-match") != "*":
                    return self.respond(412)
                self.slots[name] = raw
                self.fail(f"slot-{sequence}-after")
                return self.respond(201)
            self.fail(f"readback-{sequence}")
            return self.respond(data=self.slots[name], headers={
                "x-ms-immutability-policy-mode": self.retention_mode,
                "x-ms-immutability-policy-until-date":
                    format_datetime(self.retention_end + timedelta(seconds=1), usegmt=True),
            })
        raise AssertionError("Unexpected external endpoint")

    def reset_observations(self):
        self.calls.clear()
        self.sql_calls.clear()
        self.trace.clear()
        self.cas_count = self.sign_count = self.inventory_count = 0


class AF2Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = [rsa.generate_private_key(public_exponent=65537, key_size=3072)
                    for _ in range(6)]

    def setUp(self):
        self.now = datetime.now(UTC).replace(microsecond=0)
        self.clock_now, self.clock_error = self.now, 0.25
        self.root = make_root(self.keys, self.now)
        self.cloud = Cloud(self.root, self.keys[0])
        self.temp = TemporaryDirectory(prefix="synthetic-af2-")
        self.addCleanup(self.temp.cleanup)
        self.retained, self.audits = [], []

        async def retain(value):
            self.retained.append(value)
            return True

        async def audit(value):
            self.cloud.fail("audit")
            self.audits.append(value)

        self.gate = StartupGate(Path(self.temp.name) / "launch",
                                lambda: True, lambda: True, retain)
        self.provider = Provider(root=self.root, clock=self.clock, startup_gate=self.gate,
                                 audit=audit, mode="genesis")
        original_init = t.Http.__init__
        original_close = t.Http.close
        cloud = self.cloud
        self.http_count = 0

        def http_init(instance, budget, client=None):
            self.http_count += 1
            instance.test_channel = "work" if self.http_count % 2 else "head"
            original_init(instance, budget,
                          httpx.AsyncClient(transport=httpx.MockTransport(cloud.request),
                                            trust_env=False, follow_redirects=False))

        async def http_close(instance):
            cloud.trace.append(instance.test_channel + "-close")
            await original_close(instance)
            cloud.fail(instance.test_channel + "-close")

        for mocker in (
            patch.object(t.Http, "__init__", http_init),
            patch.object(t.Http, "close", http_close),
            patch.object(pyodbc, "connect", cloud.connect),
            patch.object(socket.socket, "connect", side_effect=AssertionError("network forbidden")),
        ):
            mocker.start()
            self.addCleanup(mocker.stop)
        self.client = TestClient(create_app(enabled=True, provider=self.provider),
                                 base_url="https://" + self.root.api_host)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def clock(self):
        return self.clock_now, self.clock_error

    def token(self, oid=OPERATOR, **overrides):
        now = int(self.now.timestamp())
        claims = {
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0",
            "aud": self.root.api_audience, "exp": now + 7200, "nbf": now - 60,
            "iat": now - 60, "tid": str(TENANT), "oid": str(oid),
            "azp": next(iter(self.root.approved_clients)), "scp": self.root.delegated_scope,
        }
        claims.update(overrides)
        return jwt.encode(claims, self.keys[3], algorithm="RS256", headers={"kid": "human-v1"})

    def post(self, path, body, oid=OPERATOR, **kwargs):
        headers = {"Authorization": "Bearer " + self.token(oid)}
        headers.update(kwargs.pop("headers", {}))
        return self.client.post(c.PREFIX + path, content=wire(body), headers={
            "Content-Type": "application/json", **headers}, **kwargs)

    def approve(self, body, action, path, oid=OPERATOR):
        intent = {
            "body": {k: v for k, v in body.items() if k != "approvals"},
            "initiating_tenant_id": str(TENANT), "initiating_oid": str(oid),
            "action": action, "path": c.PREFIX + path, "root_hash": self.root.manifest_hash,
        }
        body["approvals"] = [
            {"role": role, "approval_key_version_ref": self.root.approval_keys[role].reference,
             "approver_tenant_id": str(TENANT), "approver_oid": str(approver),
             "signed_intent_hash": hashed("intent", intent),
             "signature": signed(key, "approvals", intent)}
            for role, approver, key in (("security-approver", SECURITY, self.keys[1]),
                                        ("records-approver", RECORDS, self.keys[2]))
        ]
        return body

    def genesis_body(self):
        return self.approve({
            "request_id": str(uuid4()), "expected_root_manifest_hash": self.root.manifest_hash,
            "provider_epoch": str(EPOCH), "initial_policy": policy(),
            "approved_operating_start": self.root.manifest["approved_operating_start"],
            "approved_operating_end": self.root.manifest["approved_operating_end"],
            "retention_approval_ref": self.root.retention_approval_ref,
            "raw_manifest_sha256": "c" * 64,
        }, "provider-genesis", "/genesis")

    def establish(self):
        body = self.genesis_body()
        response = self.post("/genesis", body)
        self.assertEqual(response.status_code, 201, response.text)
        self.cloud.reset_observations()
        return body, response.json()

    def frontier(self):
        return copy.deepcopy(self.cloud.snapshot["state"]["frontier"])

    def check_body(self):
        return {"request_id": str(uuid4()), "expected_frontier": self.frontier()}

    def unestablished_check_body(self):
        """Valid input for boundary tests that must never consult provider state."""
        return {"request_id": str(uuid4()), "expected_frontier": {
            "provider_epoch": str(EPOCH), "sequence": 0, "event_hash": None,
            "policy_version": 0, "policy_hash": None}}

    def policy_body(self, operators=(OPERATOR, OTHER), oid=OPERATOR):
        return self.approve({
            "request_id": str(uuid4()), "expected_frontier": self.frontier(),
            "policy": policy(self.frontier()["policy_version"] + 1, operators),
            "raw_manifest_sha256": "d" * 64,
        }, "provider-policy-change", "/policy-changes", oid)

    def receipt(self, operation_id, oid=OPERATOR, epoch=EPOCH):
        return self.client.get(c.PREFIX + "/operations/" + operation_id,
                               params={"provider_epoch": str(epoch)},
                               headers={"Authorization": "Bearer " + self.token(oid)})

    def assert_error(self, response, status, outcome=None, code=None):
        self.assertEqual(response.status_code, status, response.text)
        value = response.json()
        self.assertEqual(set(value), {"code", "request_id", "correlation_id", "outcome", "retryable"})
        self.assertFalse(value["retryable"])
        if outcome:
            self.assertEqual(value["outcome"], outcome)
        if code:
            self.assertEqual(value["code"], code)
        UUID(value["request_id"])
        UUID(value["correlation_id"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-ontology-contract"],
                         "authority-foundation-v1-proposed")
        self.assertLessEqual(len(response.content), 8192)
        self.assertNotIn("synthetic-secret-error", response.text)
        self.assertNotIn("retry-after", response.headers)
        return value

    def assert_no_effects(self):
        self.assertEqual(self.cloud.cas_count, 0)
        self.assertEqual(self.cloud.sign_count, 0)
        self.assertFalse(any("VerifyHistory" not in q for q, _ in self.cloud.sql_calls))


class AF2ProtocolTests(AF2Fixture):
    def test_genesis_check_policy_and_own_witnessed_receipt(self):
        genesis, result = self.establish()
        self.assertEqual((result["outcome"], result["frontier"]["sequence"],
                          result["frontier"]["policy_version"]), ("committed", 1, 1))
        self.assertEqual(result["ontology_state"], "uninitialized-and-fenced")
        self.assertEqual(len(self.retained), 1)
        self.assertEqual(json.loads(self.retained[0])["checkpoint_hash"], result["checkpoint_hash"])
        snapshot = copy.deepcopy(self.cloud.snapshot)
        check = self.post("/checks", self.check_body())
        self.assertEqual(check.status_code, 200, check.text)
        self.assertEqual(check.json()["outcome"], "observed")
        self.assertEqual(self.cloud.snapshot, snapshot)
        self.assertEqual(self.cloud.inventory_count, 3)
        self.cloud.reset_observations()
        body = self.policy_body()
        changed = self.post("/policy-changes", body)
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["frontier"]["sequence"], 3)
        self.assertEqual(changed.json()["frontier"]["policy_version"], 2)
        self.assertEqual([e["phase"] for e in self.cloud.snapshot["events"]],
                         ["genesis", "prepare", "commit"])
        self.assertEqual(self.cloud.snapshot["state"]["mutation_count"], 2)
        self.assertEqual(self.cloud.head["phase"], "idle")
        inspected = self.receipt(body["request_id"])
        self.assertEqual(inspected.status_code, 200, inspected.text)
        view = inspected.json()
        self.assertEqual(view["outcome"], "committed")
        self.assertEqual(view["terminal_event_sequence"], 3)
        self.assertEqual(view["checkpoint_hash"], changed.json()["checkpoint_hash"])
        self.assertEqual(view["request_hash"], hashed("request", body))
        old = self.receipt(genesis["request_id"])
        self.assertEqual(old.status_code, 200, old.text)
        self.assertEqual(old.json()["terminal_event_sequence"], 1)
        self.assertEqual(old.json()["frontier"]["sequence"], 3)
        self.assertNotEqual(old.json()["checkpoint_hash"], view["checkpoint_hash"])
        self.assertTrue(all(set(a) == {"correlation_id", "operation_id", "stage", "result", "events"}
                            for a in self.audits))

    def test_stale_frontier_and_wrong_epoch_reject_before_reservation(self):
        self.establish()
        stale = self.check_body()
        stale["expected_frontier"]["event_hash"] = "0" * 64
        self.assert_error(self.post("/checks", stale), 409, "not-applicable", "frontier-conflict")
        self.assert_no_effects()
        self.cloud.reset_observations()
        stale["expected_frontier"]["provider_epoch"] = str(uuid4())
        self.assert_error(self.post("/checks", stale), 409, "not-applicable", "epoch-conflict")
        self.assert_no_effects()
        self.assertEqual(self.cloud.inventory_count, 0)

    def test_receipt_requires_same_initiator_and_epoch_before_lookup(self):
        genesis, _ = self.establish()
        self.assert_error(self.receipt(genesis["request_id"], OTHER), 404, "not-applicable")
        self.assert_no_effects()
        self.cloud.reset_observations()
        self.assert_error(self.receipt(genesis["request_id"], epoch=uuid4()), 409,
                          "not-applicable", "epoch-conflict")
        self.assertEqual(self.cloud.inventory_count, 0)
        self.assert_no_effects()
        self.assert_error(self.receipt(str(uuid4())), 404, "not-applicable")
        self.assert_no_effects()

    def test_approval_is_bound_to_full_request_actor_action_and_frontier(self):
        self.establish()
        original = self.policy_body()
        for mutation in ("request-id", "raw-hash", "actor", "crypto"):
            with self.subTest(mutation=mutation):
                body = copy.deepcopy(original)
                oid = OPERATOR
                if mutation == "request-id":
                    body["request_id"] = str(uuid4())
                elif mutation == "raw-hash":
                    body["raw_manifest_sha256"] = "e" * 64
                elif mutation == "actor":
                    oid = OTHER
                else:
                    body["approvals"][0]["signature"] = c.b64(b"\0" * 384)
                self.assert_error(self.post("/policy-changes", body, oid), 403, "not-applied")
                self.assert_no_effects()

    def test_self_revocation_withholds_result_but_other_operator_can_continue(self):
        genesis, _ = self.establish()
        body = self.policy_body(operators=(OTHER,))
        self.assert_error(self.post("/policy-changes", body), 403, "unknown",
                          "current-admission-denied")
        self.assertEqual(self.frontier()["policy_version"], 2)
        self.assertEqual(self.cloud.head["phase"], "idle")
        self.assertFalse(self.provider.quarantined)
        self.cloud.reset_observations()
        self.assert_error(self.post("/checks", self.check_body()), 403, "not-applicable")
        self.assert_error(self.receipt(genesis["request_id"]), 403, "not-applicable")
        self.assert_error(self.receipt(body["request_id"]), 403, "not-applicable")
        self.assert_no_effects()
        self.assertEqual(self.post("/checks", self.check_body(), OTHER).status_code, 200)

    def test_confirmed_abort_is_witnessed_retains_history_and_does_not_consume_policy_version(self):
        self.establish()
        self.cloud.abort = True
        body = self.policy_body()
        response = self.post("/policy-changes", body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["outcome"], "aborted")
        self.assertEqual(self.frontier()["policy_version"], 1)
        self.assertEqual(self.frontier()["sequence"], 3)
        self.assertEqual(self.cloud.snapshot["state"]["mutation_count"], 2)
        self.assertEqual(len(self.cloud.snapshot["policies"]), 1)
        self.assertEqual([e["phase"] for e in self.cloud.snapshot["events"]],
                         ["genesis", "prepare", "abort"])
        view = self.receipt(body["request_id"])
        self.assertEqual(view.status_code, 200, view.text)
        self.assertEqual(view.json()["outcome"], "aborted")
        self.assertEqual(view.json()["terminal_event_sequence"], 3)
        self.cloud.reset_observations()
        replay = self.policy_body()
        replay["request_id"] = body["request_id"]
        self.approve(replay, "provider-policy-change", "/policy-changes")
        self.assert_error(self.post("/policy-changes", replay), 409, "not-applied")
        self.assert_no_effects()
        self.cloud.abort = False
        fresh = self.post("/policy-changes", self.policy_body())
        self.assertEqual(fresh.status_code, 200, fresh.text)
        self.assertEqual(self.frontier()["policy_version"], 2)

    def test_cas_conflict_does_not_retry_or_adopt_refreshed_head(self):
        self.establish()

        def competing_writer(number):
            if number == 1:
                self.cloud.etag += 1

        self.cloud.on_cas = competing_writer
        self.assert_error(self.post("/policy-changes", self.policy_body()), 409, "unknown",
                          "conditional-conflict")
        self.assertEqual(self.cloud.cas_count, 1)
        self.assertEqual(len(self.cloud.snapshot["events"]), 1)
        self.assertEqual(self.cloud.sign_count, 0)
        self.assertTrue(self.provider.quarantined)

    def test_cleanup_precedes_release_and_head_close_precedes_disclosure(self):
        self.establish()
        response = self.post("/checks", self.check_body())
        self.assertEqual(response.status_code, 200, response.text)
        trace = self.cloud.trace
        self.assertLess(trace.index("sql-close"), trace.index("cas-2"))
        self.assertLess(trace.index("work-close"), trace.index("cas-2"))
        self.assertLess(trace.index("cas-2"), trace.index("head-close"))

    def test_busy_or_missing_head_never_repairs_or_releases(self):
        self.establish()
        good = copy.deepcopy(self.cloud.head)
        for head in (None, {**good, "phase": "busy", "busy_operation_id": str(uuid4())}):
            with self.subTest(head="missing" if head is None else "busy"):
                self.cloud.head = head
                self.assert_error(self.post("/checks", self.check_body()), 503, "not-applicable")
                self.assert_no_effects()
        self.cloud.head = good

    def test_existing_genesis_and_request_id_replay_never_reexecute(self):
        genesis, _ = self.establish()
        self.assert_error(self.post("/genesis", genesis), 409, "not-applied")
        self.assert_no_effects()
        body = self.policy_body()
        self.assertEqual(self.post("/policy-changes", body).status_code, 200)
        self.cloud.reset_observations()
        body["expected_frontier"] = self.frontier()
        body["policy"]["version"] = 3
        self.approve(body, "provider-policy-change", "/policy-changes")
        self.assert_error(self.post("/policy-changes", body), 409, "not-applied")
        self.assert_no_effects()


class AF2FailureTests(AF2Fixture):
    def assert_fenced_fault(self, fault, *, expected_events, expected_slots, head_phase="busy"):
        self.establish()
        self.cloud.fault = fault
        response = self.post("/policy-changes", self.policy_body())
        self.assert_error(response, 503, "unknown")
        self.assertTrue(self.provider.quarantined)
        self.assertEqual(len(self.cloud.snapshot["events"]), expected_events)
        self.assertEqual(len(self.cloud.slots), expected_slots)
        self.assertEqual(self.cloud.head["phase"], head_phase)
        calls = len(self.cloud.calls)
        self.assert_error(self.post("/checks", self.check_body()), 503, "not-applicable",
                          "operational-quarantine")
        self.assertEqual(len(self.cloud.calls), calls)

    def test_head_only_reservation_is_not_refunded_after_prepare_failure(self):
        self.assert_fenced_fault("sql-prepare-before", expected_events=1, expected_slots=1)
        self.assertEqual(self.cloud.head["mutation_count"], 2)
        self.assertEqual(self.cloud.snapshot["state"]["mutation_count"], 1)

    def test_prepare_sql_commit_lost_reply_is_unknown_and_fenced(self):
        self.assert_fenced_fault("sql-prepare-after", expected_events=2, expected_slots=1)

    def test_prepare_signing_failure_is_unknown_and_fenced(self):
        self.assert_fenced_fault("sign-2", expected_events=2, expected_slots=1)

    def test_prepare_immutable_create_failure_is_unknown_and_fenced(self):
        self.assert_fenced_fault("slot-2-before", expected_events=2, expected_slots=1)

    def test_prepare_readback_failure_does_not_adopt_or_delete_slot(self):
        self.assert_fenced_fault("readback-2", expected_events=2, expected_slots=2)

    def test_prepare_head_advance_failure_keeps_orphan_tail(self):
        self.assert_fenced_fault("cas-2-before", expected_events=2, expected_slots=2)
        self.assertEqual(self.cloud.head["frontier"]["sequence"], 1)

    def test_terminal_sql_failure_does_not_infer_abort(self):
        self.assert_fenced_fault("sql-commit-before", expected_events=2, expected_slots=2)
        self.assertEqual(len(self.cloud.snapshot["receipts"]), 1)
        self.assertEqual(self.cloud.head["pending_operation_id"],
                         self.cloud.snapshot["events"][-1]["operation_id"])

    def test_terminal_sql_commit_lost_reply_never_exposes_unwitnessed_receipt(self):
        self.assert_fenced_fault("sql-commit-after", expected_events=3, expected_slots=2)
        self.assertEqual(self.frontier()["policy_version"], 2)
        self.assertEqual(len(self.cloud.snapshot["receipts"]), 2)

    def test_terminal_checkpoint_failure_never_releases_committed_policy(self):
        self.assert_fenced_fault("slot-3-before", expected_events=3, expected_slots=2)

    def test_terminal_head_failure_does_not_adopt_signed_tail(self):
        self.assert_fenced_fault("cas-3-before", expected_events=3, expected_slots=3)
        self.assertEqual(self.cloud.head["frontier"]["sequence"], 2)

    def test_audit_failure_suppresses_success_and_retains_barrier(self):
        self.assert_fenced_fault("audit", expected_events=3, expected_slots=3)

    def test_sql_cleanup_failure_suppresses_success_and_retains_barrier(self):
        self.assert_fenced_fault("sql-close", expected_events=3, expected_slots=3)
        self.assertEqual(self.cloud.trace.count("sql-close"), 1)

    def test_work_http_cleanup_failure_suppresses_success_and_retains_barrier(self):
        self.assert_fenced_fault("work-close", expected_events=3, expected_slots=3)
        self.assertEqual(self.cloud.trace.count("work-close"), 1)

    def test_release_failure_before_exchange_quarantines_even_with_terminal_proof(self):
        self.assert_fenced_fault("cas-4-before", expected_events=3, expected_slots=3)
        self.assertEqual(self.cloud.cas_count, 4)

    def test_release_reply_loss_quarantines_even_if_head_is_idle(self):
        self.assert_fenced_fault("cas-4-after", expected_events=3, expected_slots=3,
                                 head_phase="idle")
        self.assertEqual(self.cloud.cas_count, 4)

    def test_head_channel_close_failure_quarantines_after_idle_release(self):
        self.assert_fenced_fault("head-close", expected_events=3, expected_slots=3,
                                 head_phase="idle")
        self.assertEqual(self.cloud.trace.count("head-close"), 1)

    def test_partial_genesis_remains_fenced_and_is_not_ordinary_abort(self):
        self.cloud.fault = "slot-1-before"
        self.assert_error(self.post("/genesis", self.genesis_body()), 503, "unknown")
        self.assertEqual(self.cloud.head["phase"], "busy")
        self.assertEqual(len(self.cloud.snapshot["events"]), 1)
        self.assertEqual(self.cloud.slots, {})
        self.assertTrue(self.provider.quarantined)
        self.assertEqual(self.provider.mode, "genesis")

    def test_restart_cannot_clear_consumed_startup_latch(self):
        self.establish()
        gate = StartupGate(self.gate.latch, lambda: True, lambda: True,
                           self.gate.retain_genesis)
        root = replace(self.root, retained_genesis_checkpoint_hash=self.provider.genesis_pin)
        restarted = Provider(root=root, clock=self.clock, startup_gate=gate,
                             audit=self.provider.audit)
        with self.assertRaises(c.Failure) as raised:
            restarted.start()
        self.assertEqual((raised.exception.status, raised.exception.code),
                         (503, "operational-quarantine"))
        self.assertFalse(restarted.active)


class AF2IntegrityTests(AF2Fixture):
    def test_final_delta_sql_timestamp_spelling_tampering_is_not_hidden_by_typed_normalization(self):
        self.establish()
        response = self.post("/policy-changes", self.policy_body())
        self.assertEqual(response.status_code, 200, response.text)
        original = copy.deepcopy(self.cloud.snapshot)
        for index, phase in enumerate(("genesis", "prepare", "commit")):
            with self.subTest(phase=phase):
                self.cloud.snapshot = copy.deepcopy(original)
                self.cloud.reset_observations()
                event = self.cloud.snapshot["events"][index]
                before = event["recorded_utc"]
                self.assertNotIn(".", before)
                after = before.removesuffix("Z") + ".0000000Z"
                self.assertEqual(datetime.fromisoformat(before), datetime.fromisoformat(after))
                event["recorded_utc"] = after
                # Only SQL's retained timestamp bytes changed: the immutable
                # signed event and all hashes/projections remain untouched.
                self.assertNotEqual(wire(self.cloud.snapshot), wire(original))
                self.assert_error(self.post("/checks", self.check_body()), 502, "not-applicable")
                self.assert_no_effects()
                self.assertFalse(self.provider.quarantined)

    def test_complete_inventory_and_all_sql_projections_detect_tampering_before_cas(self):
        self.establish()
        self.assertEqual(self.post("/policy-changes", self.policy_body()).status_code, 200)
        baseline = (copy.deepcopy(self.cloud.snapshot), copy.deepcopy(self.cloud.head),
                    copy.deepcopy(self.cloud.slots))
        for fault in ("missing-first", "missing-tail", "orphan-tail", "sql-tail-missing",
                      "sql-ahead", "sql-historical-bytes", "state", "policy", "receipt",
                      "head-rollback", "signature", "root", "duplicate-event"):
            with self.subTest(fault=fault):
                self.cloud.snapshot, self.cloud.head, self.cloud.slots = copy.deepcopy(baseline)
                self.cloud.reset_observations()
                snapshot, head, slots = self.cloud.snapshot, self.cloud.head, self.cloud.slots
                names = sorted(slots)
                if fault == "missing-first":
                    del slots[names[0]]
                elif fault == "missing-tail":
                    del slots[names[-1]]
                elif fault == "orphan-tail":
                    slots[str(EPOCH) + "/004.json"] = slots[names[-1]]
                elif fault == "sql-tail-missing":
                    snapshot["events"].pop()
                elif fault == "sql-ahead":
                    snapshot["events"].append(copy.deepcopy(snapshot["events"][-1]))
                elif fault == "sql-historical-bytes":
                    snapshot["events"][0]["actor_oid"] = str(OTHER)
                elif fault == "state":
                    snapshot["state"]["mutation_count"] = 1
                elif fault == "policy":
                    snapshot["policies"][0]["subjects"][0]["oid"] = str(uuid4())
                elif fault == "receipt":
                    snapshot["receipts"][0]["result_hash"] = "0" * 64
                elif fault == "head-rollback":
                    cp = json.loads(slots[names[0]])
                    head.update(frontier=cp["frontier"], checkpoint_hash=cp["checkpoint_hash"],
                                mutation_count=1, acknowledged_terminal_sequence=1)
                elif fault in ("signature", "root"):
                    cp = json.loads(slots[names[0]])
                    cp["signature" if fault == "signature" else "root_hash"] = (
                        c.b64(b"\0" * 384) if fault == "signature" else "0" * 64)
                    slots[names[0]] = wire(cp)
                else:
                    snapshot["events"][1]["event_id"] = snapshot["events"][0]["event_id"]
                response = self.post("/checks", {
                    "request_id": str(uuid4()), "expected_frontier": baseline[0]["state"]["frontier"]})
                self.assert_error(response, 502, "not-applicable")
                self.assert_no_effects()
                self.assertFalse(self.provider.quarantined)

    def test_unlocked_or_insufficient_retention_never_admits(self):
        self.establish()
        for mode, end in (("unlocked", self.root.end),
                          ("locked", self.root.end - timedelta(seconds=10))):
            with self.subTest(mode=mode, end=end):
                self.cloud.retention_mode, self.cloud.retention_end = mode, end
                self.assert_error(self.post("/checks", self.check_body()), 502, "not-applicable",
                                  "immutable-protection-mismatch")
                self.assert_no_effects()

    def test_inventory_rejects_versions_deleted_duplicates_unknown_keys_and_continuation(self):
        self.establish()
        name = str(EPOCH) + "/001.json"
        normal = (f"<Blob><Name>{name}</Name><Properties><BlobType>BlockBlob</BlobType>"
                  "</Properties></Blob>")
        cases = {
            "duplicate": normal + normal,
            "snapshot": normal.replace("</Blob>", "<Snapshot>old</Snapshot></Blob>"),
            "deleted": normal.replace("</Blob>", "<Deleted>true</Deleted></Blob>"),
            "old-version": normal.replace("</Blob>",
                                          "<VersionId>old</VersionId><IsCurrentVersion>false"
                                          "</IsCurrentVersion></Blob>"),
            "unknown": "<BlobPrefix><Name>ignored/</Name></BlobPrefix>",
            "foreign-key": normal.replace(name, "other/001.json"),
            "overflow": normal * 129,
        }
        for label, blobs in cases.items():
            with self.subTest(label=label):
                self.cloud.reset_observations()
                self.cloud.list_xml = ("<EnumerationResults><Blobs>" + blobs +
                                       "</Blobs><NextMarker/></EnumerationResults>").encode()
                self.assert_error(self.post("/checks", self.check_body()), 502, "not-applicable")
                self.assert_no_effects()
        self.cloud.reset_observations()
        self.cloud.list_xml = (b"<EnumerationResults><Blobs/><NextMarker>more</NextMarker>"
                               b"</EnumerationResults>")
        self.assert_error(self.post("/checks", self.check_body()), 502, "not-applicable",
                          "inventory-incomplete")
        self.assertEqual(self.cloud.inventory_count, 16)
        self.assert_no_effects()

    def test_historical_approval_tampering_fails_even_with_rehashed_resigned_chain(self):
        self.establish()
        name = next(iter(self.cloud.slots))
        cp = json.loads(self.cloud.slots[name])
        event = cp["event"]
        event["intent"]["request"]["approvals"][0]["signature"] = c.b64(b"\0" * 384)
        event["request_hash"] = hashed("request", event["intent"]["request"])
        event["receipt"]["request_hash"] = event["request_hash"]
        event["receipt"]["result"]["request_hash"] = event["request_hash"]
        event["receipt"]["result_hash"] = hashed("receipt", event["receipt"]["result"])
        event_copy = copy.deepcopy(event)
        event_copy.pop("event_hash")
        event_copy["after"]["frontier"]["event_hash"] = None
        event["event_hash"] = hashed("event", event_copy)
        event["after"]["frontier"]["event_hash"] = event["event_hash"]
        cp["frontier"] = copy.deepcopy(event["after"]["frontier"])
        unsigned = {k: v for k, v in cp.items() if k not in ("signature", "checkpoint_hash")}
        cp["checkpoint_hash"] = hashed("checkpoint", unsigned)
        cp["signature"] = signed(self.keys[0], "checkpoint",
                                 {**unsigned, "checkpoint_hash": cp["checkpoint_hash"]})
        self.cloud.slots[name] = wire(cp)
        self.cloud.snapshot["events"] = [copy.deepcopy(event)]
        self.cloud.snapshot["state"] = copy.deepcopy(event["after"])
        self.cloud.snapshot["receipts"] = [copy.deepcopy(event["receipt"])]
        self.cloud.head["frontier"] = cp["frontier"]
        self.cloud.head["checkpoint_hash"] = cp["checkpoint_hash"]
        # Supply a matching retained pin so invalid historical approval, not a
        # stale pin or unsigned corruption, is the reason for refusal.
        self.provider.genesis_pin = cp["checkpoint_hash"]
        self.assert_error(self.post("/checks", self.check_body()), 502, "not-applicable")
        self.assert_no_effects()


class AF2BoundsTests(AF2Fixture):
    def test_operating_window_and_clock_error_reject_before_reads_or_reservation(self):
        self.establish()
        for now, error in ((self.root.start, 0.25), (self.root.end, 0),
                           (self.now, 1.01), (self.now, -0.1)):
            with self.subTest(now=now, error=error):
                self.clock_now, self.clock_error = now, error
                self.cloud.reset_observations()
                self.assert_error(self.post("/checks", self.check_body()), 503,
                                  "not-applicable", "operating-window-closed")
                self.assertEqual(self.cloud.calls, [])
                self.assert_no_effects()

    def test_reservation_requires_strict_full_sixty_second_window_margin(self):
        self.establish()
        self.clock_error = 0
        self.clock_now = self.root.end - timedelta(seconds=60)
        self.assert_error(self.post("/policy-changes", self.policy_body()), 503,
                          "not-applied", "operating-window-closed")
        self.assert_no_effects()
        self.clock_now -= timedelta(microseconds=1)
        response = self.post("/checks", self.check_body())
        self.assertEqual(response.status_code, 200, response.text)

    def test_window_expiry_after_reservation_never_aborts_or_releases(self):
        self.establish()

        def expire(number):
            if number == 1:
                self.clock_now = self.root.end

        self.cloud.on_cas = expire
        self.assert_error(self.post("/policy-changes", self.policy_body()), 503, "unknown",
                          "operating-window-closed")
        self.assertEqual(self.cloud.cas_count, 1)
        self.assertEqual(self.cloud.head["phase"], "busy")
        self.assertEqual(len(self.cloud.snapshot["events"]), 1)
        self.assertTrue(self.provider.quarantined)

    def test_mutation_allowances_include_aborts_but_not_checks_or_receipt_inspections(self):
        genesis, _ = self.establish()
        self.cloud.abort = True
        for _ in range(31):
            response = self.post("/policy-changes", self.policy_body())
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["outcome"], "aborted")
        self.assertEqual(self.cloud.snapshot["state"]["mutation_count"], 32)
        self.assertEqual(self.cloud.head["mutation_count"], 32)
        self.assertEqual(len(self.cloud.snapshot["events"]), 63)
        self.cloud.reset_observations()
        self.assert_error(self.post("/policy-changes", self.policy_body()), 413, "not-applied",
                          "mutation-capacity")
        self.assert_no_effects()
        self.assertEqual(self.post("/checks", self.check_body()).status_code, 200)
        self.assertEqual(self.receipt(genesis["request_id"]).status_code, 200)
        self.assertEqual(self.cloud.snapshot["state"]["mutation_count"], 32)
        self.assertEqual(len(self.cloud.snapshot["events"]), 63)

    def test_sixteen_effective_policy_versions_stop_writes_not_inspection(self):
        genesis, _ = self.establish()
        for _ in range(15):
            response = self.post("/policy-changes", self.policy_body())
            self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.frontier()["policy_version"], 16)
        self.cloud.reset_observations()
        self.assertEqual(self.post("/checks", self.check_body()).status_code, 200)
        self.assertEqual(self.receipt(genesis["request_id"]).status_code, 200)
        self.assertEqual(len(self.cloud.snapshot["policies"]), 16)
        self.cloud.reset_observations()
        body = self.policy_body()
        # An otherwise legal version at exhausted capacity must not reserve.
        body["policy"]["version"] = 16
        self.approve(body, "provider-policy-change", "/policy-changes")
        self.assert_error(self.post("/policy-changes", body), 413, "not-applied")
        self.assert_no_effects()

    def test_single_inflight_rejects_without_queue_even_for_reads(self):
        self.establish()
        self.provider.inflight = True
        try:
            self.assert_error(self.post("/checks", self.check_body()), 429,
                              "not-applicable", "single-inflight")
            self.assertEqual(self.cloud.calls, [])
        finally:
            self.provider.inflight = False

    def test_verification_scan_page_byte_and_deadline_budgets_are_finite(self):
        budget = Budget(self.root, self.clock, self.gate)
        for _ in range(3):
            budget.scan()
        with self.assertRaises(c.Failure) as raised:
            budget.scan()
        self.assertEqual(raised.exception.code, "verification-budget")
        for _ in range(48):
            budget.page()
        with self.assertRaises(c.Failure):
            budget.page()
        budget.inventory(24 * 1024 * 1024)
        with self.assertRaises(c.Failure):
            budget.inventory(1)
        budget.started -= 61
        with self.assertRaises(c.Failure) as raised:
            budget.check()
        self.assertEqual((raised.exception.status, raised.exception.code), (504, "deadline"))


class AF2HostnameTests(AF2Fixture):
    """HN: synthetic eligibility and exact authority, not DNS/TLS qualification."""

    def setUp(self):
        super().setUp()
        # Eligibility must not resolve or discover a target. TestClient uses
        # in-memory ASGI transport, never an IP listener.
        for target in (
            "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex",
            "socket.gethostbyaddr", "socket.socket.bind",
        ):
            guard = patch(target, side_effect=AssertionError("network forbidden"))
            guard.start()
            self.addCleanup(guard.stop)

    def hostname_root(self, host):
        manifest = copy.deepcopy(self.root.manifest)
        manifest["api_host"] = host
        return replace(self.root, api_host=host, manifest=manifest,
                       manifest_hash=hashed("root", manifest))

    def assert_hostname_rejected(self, host):
        root = self.hostname_root(host)
        with self.assertRaises(c.Failure) as raised:
            root.check()
        self.assertEqual((raised.exception.status, raised.exception.code),
                         (422, "invalid-protected-configuration"))
        # A failed check must not repair either the value or its protected pin.
        self.assertEqual(root.api_host, host)
        self.assertEqual(root.manifest["api_host"], host)
        self.assertEqual(self.cloud.calls, [])

    def test_hostname_accepts_exact_dns_and_conforming_legacy(self):
        for host in (
            "witness.example", "witness-1.azurewebsites.us",
            "a.b", "1.a", "a--b.c", "123.456.a", "a.b1", "a.b--c",
        ):
            with self.subTest(host=host):
                root = self.hostname_root(host)
                root.check()
                self.assertEqual(root.api_host, host)
                self.assertEqual(root.manifest["api_host"], host)
                self.assertEqual(root.manifest_hash, hashed("root", root.manifest))
        self.assertEqual(self.cloud.calls, [])

    def test_hostname_accepts_label_and_total_length_limits(self):
        # 63 + 63 + 63 + 61 label characters and three dots = 253.
        longest = ".".join(("a" * 63, "b" * 63, "c" * 63, "d" * 61))
        for host in ("a" * 63 + ".b", "a." + "b" * 63, longest):
            with self.subTest(host=host):
                self.hostname_root(host).check()
        self.assertEqual(self.cloud.calls, [])

    def test_hostname_rejects_label_and_total_length_overflow(self):
        # Every label of the 254-character case is individually within bounds.
        too_long = ".".join(("a" * 63, "b" * 63, "c" * 63, "d" * 62))
        for host in ("a" * 64 + ".b", "a." + "b" * 64, too_long):
            with self.subTest(host=host):
                self.assert_hostname_rejected(host)

    def test_hostname_rejects_invalid_labels_and_old_regex_exceptions(self):
        for host in (
            "", "a", "ab", "witness", ".a.b", "a..b", "a.b.",
            "-a.b", "a-.b", "a.1", "a.1b",
            # These four were eligible under the App-Service-only regex.
            "-witness.azurewebsites.us", "witness-.azurewebsites.us",
            "a" * 64 + ".azurewebsites.us", "xn--witness.azurewebsites.us",
            # IDNA exclusion applies to every label, not just the first.
            "a.xn--b.c", "a.xn--b",
        ):
            with self.subTest(host=host):
                self.assert_hostname_rejected(host)

    def test_hostname_rejects_case_unicode_and_normalization(self):
        for host in (
            "Witness.example", "witness.EXAMPLE",
            "w\u00e9tness.example", "we\u0301tness.example",
            "witness\u3002example", "witness\uff0eexample",
            " witness.example", "witness.example ", "witness.example\n",
            "\twitness.example", "wit ness.example", "wit_ness.example",
        ):
            with self.subTest(host=host):
                self.assert_hostname_rejected(host)

    def test_hostname_rejects_non_host_forms_and_ip_spellings(self):
        for host in (
            "*.example", "https://witness.example", "//witness.example",
            "user@witness.example", "witness.example/path",
            "witness.example?query", "witness.example#fragment",
            "witness%2eexample", "witness.example:443", "witness.example:8443",
            "[witness.example]", "127.0.0.1", "2130706433", "127.1",
            "0177.0.0.1", "0x7f000001", "0x7f.0x0.0x0.0x1",
            "::1", "[::1]", "[fe80::1%25eth0]",
        ):
            with self.subTest(host=host):
                self.assert_hostname_rejected(host)

    def test_hostname_preserves_exact_manifest_pin_and_retained_hash(self):
        root = self.hostname_root("witness.example")
        root.check()
        alternate = "other.example"
        changed_manifest = copy.deepcopy(root.manifest)
        changed_manifest["api_host"] = alternate
        for label, modified in (
            ("root-only", replace(root, api_host=alternate)),
            ("manifest-only-rehashed", replace(
                root, manifest=changed_manifest,
                manifest_hash=hashed("root", changed_manifest))),
            ("manifest-stale-digest", replace(root, manifest=changed_manifest)),
            ("both-stale-digest", replace(
                root, api_host=alternate, manifest=changed_manifest)),
        ):
            with self.subTest(change=label):
                with self.assertRaises(c.Failure) as raised:
                    modified.check()
                self.assertEqual((raised.exception.status, raised.exception.code),
                                 (503, "root-custody-unavailable"))
        self.hostname_root(alternate).check()
        self.assertEqual(self.cloud.calls, [])

    def test_hostname_raw_http_authority_rejects_before_authentication(self):
        root = self.hostname_root("witness.example")
        root.check()
        gate = StartupGate(Path(self.temp.name) / "hostname-launch",
                           lambda: True, lambda: True, self.gate.retain_genesis)
        provider = Provider(root=root, clock=self.clock, startup_gate=gate,
                            audit=self.provider.audit, mode="genesis")
        app = create_app(enabled=True, provider=provider)
        exact = [(b"host", b"witness.example")]
        cases = (
            ("exact-reaches-auth", "https", exact, 401, "human-assertion-invalid"),
            ("alternate", "https", [(b"host", b"other.example")], 403, "transport-denied"),
            ("legacy-alias", "https", [(b"host", b"synthetic.azurewebsites.us")],
             403, "transport-denied"),
            ("case", "https", [(b"host", b"Witness.example")], 403, "transport-denied"),
            ("terminal-dot", "https", [(b"host", b"witness.example.")],
             403, "transport-denied"),
            ("default-port", "https", [(b"host", b"witness.example:443")],
             403, "transport-denied"),
            ("other-port", "https", [(b"host", b"witness.example:8443")],
             403, "transport-denied"),
            ("missing", "https", [], 403, "transport-denied"),
            ("duplicate-identical", "https", exact + exact, 400, "invalid-headers"),
            ("duplicate-mixed-case", "https", exact + [(b"Host", b"other.example")],
             400, "invalid-headers"),
            ("http", "http", exact, 403, "transport-denied"),
            ("forwarded", "https", exact + [(b"forwarded", b"proto=https;host=witness.example")],
             403, "transport-denied"),
            ("forwarded-host", "https", exact + [(b"x-forwarded-host", b"witness.example")],
             403, "transport-denied"),
            ("forwarded-proto", "https", exact + [(b"x-forwarded-proto", b"https")],
             403, "transport-denied"),
            ("platform-identity", "https", exact + [(b"x-ms-client-principal", b"synthetic")],
             403, "transport-denied"),
            ("forwarded-cannot-rescue", "https",
             [(b"host", b"other.example"), (b"x-forwarded-host", b"witness.example")],
             403, "transport-denied"),
        )

        async def exercise():
            for label, scheme, headers, status, code in cases:
                with self.subTest(case=label):
                    # Raw bytes avoid client URL/Host case, port or dot normalization.
                    # No bearer: exact authority must reach the real auth dependency;
                    # transport failures must win over that same missing assertion.
                    scope = {
                        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                        "method": "POST", "scheme": scheme, "path": c.PREFIX + "/checks",
                        "raw_path": (c.PREFIX + "/checks").encode(), "query_string": b"",
                        "root_path": "", "server": ("witness.example", 443),
                        "client": ("127.0.0.1", 12345),
                        "headers": headers + [(b"content-type", b"application/json")],
                    }
                    messages = []

                    async def receive():
                        return {"type": "http.request", "body": b"{}", "more_body": False}

                    async def send(message):
                        messages.append(message)

                    await app(scope, receive, send)
                    starts = [m for m in messages if m["type"] == "http.response.start"]
                    self.assertEqual([m["status"] for m in starts], [status])
                    response = json.loads(b"".join(
                        m.get("body", b"") for m in messages
                        if m["type"] == "http.response.body"))
                    self.assertEqual(response["code"], code)
                    self.assertEqual(response["outcome"], "not-applicable")
                    self.assertEqual(self.cloud.calls, [])
                    self.assertEqual(self.cloud.sql_calls, [])

        with TestClient(app, base_url="https://witness.example"):
            asyncio.run(exercise())


class AF2HttpIdentityTransportTests(AF2Fixture):
    def test_default_off_and_no_implicit_startup_seed(self):
        self.assertEqual(self.cloud.snapshot["events"], [])
        self.assertEqual(self.cloud.calls, [])
        with TestClient(create_app(), base_url="https://" + self.root.api_host) as client:
            self.assert_error(client.post(c.PREFIX + "/checks", json={}), 503,
                              "not-applicable", "provider-disabled")
        self.assertEqual(self.cloud.calls, [])

    def test_http_strict_guards_reject_before_authentication_or_external_calls(self):
        body = self.unestablished_check_body()
        for headers, status in (
            ({"Origin": "https://browser.invalid"}, 403),
            ({"Cookie": "session=synthetic"}, 403),
            ({"X-Forwarded-Host": self.root.api_host}, 403),
            ({"Forwarded": "proto=https"}, 403),
            ({"X-Demo-Actor": "operator"}, 403),
            ({"X-Role": "journal-operator"}, 403),
            ({"X-MS-Client-Principal": "synthetic"}, 403),
            ({"Host": "unapproved.azurewebsites.us"}, 403),
            ({"Content-Encoding": "gzip"}, 415),
            ({"Content-Type": "text/plain"}, 415),
        ):
            with self.subTest(headers=headers):
                self.assert_error(self.post("/checks", body, headers=headers), status,
                                  "not-applicable")
                self.assertEqual(self.cloud.calls, [])
        self.assert_error(self.post("/checks?access_token=synthetic", body), 400)
        response = self.client.post("http://" + self.root.api_host + c.PREFIX + "/checks",
                                    json=body)
        self.assert_error(response, 403, "not-applicable")
        self.assertEqual(self.cloud.calls, [])

    def test_strict_schema_duplicate_keys_primitive_types_and_input_limits(self):
        body = self.unestablished_check_body()
        cases = [
            (b'{"request_id":"bad","request_id":"bad"}', 400),
            (b'{"x":NaN}', 400),
            (b"x" * 65537, 413),
            (wire({**body, "connection": "request-selected"}), 422),
            (wire({**body, "request_id": "not-a-uuid"}), 422),
            (wire({**body, "expected_frontier": {
                **body["expected_frontier"], "sequence": True}}), 422),
            (wire({**body, "expected_frontier": {
                **body["expected_frontier"], "sequence": "1"}}), 422),
            (wire({"x": "a" * 1025}), 413),
            (b'{"x":' * 13 + b"null" + b"}" * 13, 413),
        ]
        for raw, status in cases:
            with self.subTest(status=status, prefix=raw[:40]):
                response = self.client.post(c.PREFIX + "/checks", content=raw, headers={
                    "Content-Type": "application/json", "Authorization": "Bearer " + self.token()})
                value = self.assert_error(response, status, "not-applicable")
                self.assertNotEqual(value["request_id"], "not-a-uuid")
                self.assertEqual(self.cloud.calls, [])
        body = {"request_id": str(uuid4()), "expected_frontier": body["expected_frontier"],
                "policy": policy(2), "raw_manifest_sha256": "d" * 64}
        self.approve(body, "provider-policy-change", "/policy-changes")
        body["policy"]["ontology_operations_enabled"] = True
        self.assert_error(self.post("/policy-changes", body), 422, "not-applied")
        self.assert_no_effects()

    def test_missing_app_only_wrong_issuer_audience_client_scope_and_subject_are_denied(self):
        body = self.unestablished_check_body()
        invalid = [
            ({}, ""),
            ({"idtyp": "app"}, None),
            ({"roles": ["application-role"]}, None),
            ({"iss": f"https://login.microsoftonline.com/{TENANT}/v2.0"}, None),
            ({"aud": "wrong-audience"}, None),
            ({"azp": str(uuid4())}, None),
            ({"scp": "unapproved"}, None),
            ({"tid": str(uuid4())}, None),
            ({"exp": int(self.now.timestamp()) - 1}, None),
            ({"oid": str(OPERATOR).upper()}, None),
        ]
        # Use a UUID containing hex letters to exercise the canonical form check.
        invalid[-1] = ({"oid": "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"}, None)
        for claims, override in invalid:
            with self.subTest(claims=claims, missing=override == ""):
                assertion = override if override is not None else self.token(**claims)
                self.assert_error(self.post("/checks", body, headers={
                    "Authorization": "Bearer " + assertion}), 401, "not-applicable")
                self.assertEqual(self.cloud.calls, [])
        self.assert_error(self.post("/checks", body, headers={
            "Authorization": "Bearer " + self.token(SECURITY)}), 403, "not-applicable")
        self.assertEqual(self.cloud.calls, [])

    def test_human_obo_and_witness_credentials_are_separate_and_sql_is_delegated(self):
        self.establish()
        response = self.post("/checks", self.check_body())
        self.assertEqual(response.status_code, 200, response.text)
        requests = [parse_qs(raw.decode()) for method, url, _, raw in self.cloud.calls
                    if "login.microsoftonline.us" in url]
        self.assertEqual(len(requests), 3)
        obo, storage, vault = requests
        self.assertEqual(obo["client_id"], [str(self.root.obo_client.client_id)])
        self.assertEqual(obo["scope"], [self.root.sql_scope])
        self.assertEqual(obo["requested_token_use"], ["on_behalf_of"])
        self.assertEqual(obo["grant_type"], ["urn:ietf:params:oauth:grant-type:jwt-bearer"])
        self.assertIn("assertion", obo)
        self.assertEqual(storage["scope"], ["https://storage.azure.com/.default"])
        for fields, scope in ((storage, self.root.storage_scope), (vault, self.root.vault_scope)):
            self.assertEqual(fields["client_id"], [str(self.root.witness_client.client_id)])
            self.assertEqual(fields["scope"], [scope])
            self.assertEqual(fields["grant_type"], ["client_credentials"])
            self.assertNotIn("assertion", fields)
        connection, kwargs = self.cloud.connections[-1]
        self.assertIn("Encrypt=yes;TrustServerCertificate=no;", connection)
        self.assertIn("ConnectRetryCount=0;", connection)
        self.assertNotIn("UID=", connection)
        self.assertNotIn("PWD=", connection)
        token = "synthetic-token".encode("utf-16-le")
        self.assertEqual(kwargs["attrs_before"], {1256: struct.pack("<I", len(token)) + token})
        self.assertTrue(kwargs["autocommit"])
        for query, params in self.cloud.sql_calls:
            self.assertEqual(query, "EXEC authority_foundation.VerifyHistory ?, ?, ?, ?")
            self.assertEqual(params, (str(TENANT), str(OPERATOR), str(EPOCH), self.root.manifest_hash))

    def test_delegation_failure_has_no_credential_or_sql_fallback(self):
        self.establish()
        before = len(self.cloud.connections)
        self.cloud.token_failure = True
        self.assert_error(self.post("/checks", self.check_body()), 503, "not-applicable")
        self.assertEqual(len(self.cloud.connections), before)
        self.assertEqual(len(self.cloud.calls), 1)
        self.assert_no_effects()

    def test_token_client_scope_guards_deny_application_sql_and_obo_witness_access(self):
        budget = Budget(self.root, self.clock, self.gate)
        http = unittest.mock.AsyncMock()
        tokens = t.Tokens(self.root, budget, http)
        for client, scope, assertion in (
            (self.root.witness_client, self.root.sql_scope, None),
            (self.root.obo_client, self.root.sql_scope, None),
            (self.root.witness_client, self.root.storage_scope, "human"),
            (self.root.obo_client, self.root.storage_scope, "human"),
            (self.root.witness_client, "https://storage.azure.us/.default", None),
            (self.root.witness_client, "https://storage.azure.com/", None),
            (self.root.witness_client, "https://storage.azure.com/.default extra", None),
        ):
            with self.subTest(client=client.client_id, scope=scope, assertion=assertion):
                with self.assertRaises(c.Failure) as raised:
                    asyncio.run(tokens.token(client, scope, assertion=assertion))
                self.assertEqual((raised.exception.status, raised.exception.code),
                                 (403, "delegation-denied"))
        http.request.assert_not_awaited()

    def test_storage_token_form_uses_global_resource_at_exact_government_entra_endpoint(self):
        async def exercise():
            budget = Budget(self.root, self.clock, self.gate)
            http = t.Http(budget)
            try:
                token = await t.Tokens(self.root, budget, http).token(
                    self.root.witness_client, "https://storage.azure.com/.default")
                self.assertEqual(token, "synthetic-token")
            finally:
                await http.close()

        asyncio.run(exercise())
        self.assertEqual(len(self.cloud.calls), 1)
        method, endpoint, headers, raw = self.cloud.calls[0]
        expected_endpoint = f"https://login.microsoftonline.us/{TENANT}/oauth2/v2.0/token"
        self.assertEqual((method, endpoint), ("POST", expected_endpoint))
        self.assertEqual(headers["content-type"], "application/x-www-form-urlencoded")
        form = parse_qs(raw.decode("ascii"))
        self.assertEqual(form["scope"], ["https://storage.azure.com/.default"])
        self.assertEqual(form["client_id"], [str(self.root.witness_client.client_id)])
        self.assertEqual(form["grant_type"], ["client_credentials"])
        self.assertNotIn("assertion", form)
        claims = jwt.decode(form["client_assertion"][0], self.keys[5].public_key(),
                            algorithms=["RS256"], audience=expected_endpoint)
        self.assertEqual(claims["aud"], expected_endpoint)
        self.assertEqual(claims["iss"], str(self.root.witness_client.client_id))
        self.assertEqual(self.root.ledger_account,
                         "https://syntheticledger.blob.core.usgovcloudapi.net")
        self.assertEqual(self.root.head_account,
                         "https://synthetichead.blob.core.usgovcloudapi.net")

    def test_exact_storage_scope_and_government_endpoints_reject_even_if_manifest_repinned(self):
        for field, value in (
            ("storage_scope", "https://storage.azure.us/.default"),
            ("storage_scope", "https://storage.azure.com/"),
            ("storage_scope", "https://storage.azure.com/.default extra"),
            ("ledger_account", "https://syntheticledger.blob.core.windows.net"),
            ("head_account", "https://synthetichead.blob.core.windows.net"),
        ):
            with self.subTest(field=field, value=value):
                manifest = copy.deepcopy(self.root.manifest)
                manifest[field] = value
                modified = replace(self.root, **{
                    field: value, "manifest": manifest, "manifest_hash": hashed("root", manifest)})
                with self.assertRaises(c.Failure) as raised:
                    modified.check()
                self.assertEqual((raised.exception.status, raised.exception.code),
                                 (422, "invalid-protected-configuration"))
        self.assertEqual(self.cloud.calls, [])

    def test_protected_endpoint_key_and_credential_pins_fail_closed(self):
        for change in (
            {"ledger_account": "https://commercial.blob.core.windows.net"},
            {"signing_key_uri": "https://synthetic.vault.usgovcloudapi.net/keys/witness/latest"},
            {"witness_client": self.root.obo_client},
            {"head_account": self.root.ledger_account},
            {"journal_host": "commercial.database.windows.net"},
            {"target_root_hash": "0" * 64},
            {"sql_scope": "https://database.windows.net/.default"},
        ):
            with self.subTest(change=list(change)):
                with self.assertRaises(c.Failure):
                    replace(self.root, **change).check()
        bad = replace(self.root.obo_client, private_key_pem=self.root.witness_client.private_key_pem)
        with self.assertRaises(c.Failure) as raised:
            bad.check()
        self.assertEqual(raised.exception.code, "credential-unavailable")

    def test_config_separation_rejects_same_storage_account_url_aliases_with_repinned_root(self):
        for field, other in (("head_account", self.root.ledger_account),
                             ("ledger_account", self.root.head_account)):
            parsed = urlsplit(other)
            aliases = (
                other + "/",
                "https://" + parsed.hostname.upper(),
                other + ":443",
                "https://" + parsed.hostname.upper() + ":443/",
            )
            for alias in aliases:
                with self.subTest(field=field, alias=alias):
                    self.assertNotEqual(alias, other)
                    self.assertEqual(urlsplit(alias).hostname, parsed.hostname)
                    self.assertEqual(urlsplit(alias).port or 443, 443)
                    manifest = copy.deepcopy(self.root.manifest)
                    manifest[field] = alias
                    modified = replace(self.root, **{
                        field: alias, "manifest": manifest, "manifest_hash": hashed("root", manifest)})
                    with self.assertRaises(c.Failure) as raised:
                        modified.check()
                    self.assertEqual((raised.exception.status, raised.exception.code),
                                     (422, "role-exclusion"))
        self.assertEqual(self.cloud.calls, [])

    def test_config_separation_rejects_same_rsa_key_in_distinct_valid_pem_encodings(self):
        original_keys = {"signing": self.root.signing_key, **self.root.approval_keys}
        for source, target in (("signing", "security-approver"),
                               ("signing", "records-approver"),
                               ("security-approver", "records-approver")):
            source_key = original_keys[source]
            source_public = source_key.load()
            forms = {
                "pkcs1": source_public.public_bytes(
                    serialization.Encoding.PEM, serialization.PublicFormat.PKCS1),
                "crlf": source_key.pem.replace(b"\n", b"\r\n"),
                "whitespace": b"\n" + source_key.pem + b"\n",
            }
            for encoding, pem in forms.items():
                with self.subTest(source=source, target=target, encoding=encoding):
                    duplicate = PublicKey(original_keys[target].reference, pem,
                                          hashlib.sha256(pem).hexdigest())
                    self.assertNotEqual(duplicate.sha256, source_key.sha256)
                    self.assertEqual(duplicate.load().public_numbers(), source_public.public_numbers())
                    approval_keys = {**self.root.approval_keys, target: duplicate}
                    manifest = copy.deepcopy(self.root.manifest)
                    manifest["approval_keys"] = {
                        role: {"reference": key.reference, "sha256": key.sha256}
                        for role, key in approval_keys.items()}
                    modified = replace(
                        self.root, approval_keys=approval_keys, manifest=manifest,
                        manifest_hash=hashed("root", manifest))
                    with self.assertRaises(c.Failure) as raised:
                        modified.check()
                    self.assertEqual((raised.exception.status, raised.exception.code),
                                     (422, "role-exclusion"))
        self.assertEqual(self.cloud.calls, [])

    def test_config_separation_accepts_distinct_accounts_and_distinct_rsa_keys(self):
        self.root.check()
        # Valid PEM representation changes do not merge distinct RSA identities
        # and must not become an accidental blanket ban on alternate encodings.
        signing_pem = self.root.signing_key.load().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.PKCS1)
        signing = replace(self.root.signing_key, pem=signing_pem,
                          sha256=hashlib.sha256(signing_pem).hexdigest())
        approvals = {}
        for role, key in self.root.approval_keys.items():
            pem = (b"\n" + key.pem + b"\n" if role == "security-approver"
                   else key.pem.replace(b"\n", b"\r\n"))
            approvals[role] = replace(key, pem=pem, sha256=hashlib.sha256(pem).hexdigest())
        self.assertEqual(len({(key.load().public_numbers().n, key.load().public_numbers().e)
                              for key in (signing, *approvals.values())}), 3)
        manifest = copy.deepcopy(self.root.manifest)
        manifest["signing_public_key_sha256"] = signing.sha256
        manifest["approval_keys"] = {
            role: {"reference": key.reference, "sha256": key.sha256}
            for role, key in approvals.items()}
        modified = replace(self.root, signing_key=signing, approval_keys=approvals,
                           manifest=manifest, manifest_hash=hashed("root", manifest))
        modified.check()
        self.assertEqual(self.cloud.calls, [])

    def test_final_delta_runtime_certificate_keys_cannot_reuse_signing_or_approval_keys(self):
        for client_field in ("obo_client", "witness_client"):
            for key_index, role in enumerate(("signing", "security-approver", "records-approver")):
                with self.subTest(client=client_field, reused_key=role):
                    original_client = getattr(self.root, client_field)
                    reused = certificate(self.keys[key_index], original_client.client_id, self.now)
                    cert, private_key = reused.check()
                    protected = (self.root.signing_key if role == "signing"
                                 else self.root.approval_keys[role])
                    self.assertEqual(cert.public_key().public_numbers(), protected.load().public_numbers())
                    self.assertEqual(private_key.public_key().public_numbers(),
                                     protected.load().public_numbers())
                    manifest = copy.deepcopy(self.root.manifest)
                    manifest[client_field.removesuffix("_client") + "_certificate_sha256"] = (
                        reused.certificate_sha256)
                    modified = replace(self.root, **{
                        client_field: reused, "manifest": manifest,
                        "manifest_hash": hashed("root", manifest)})
                    with self.assertRaises(c.Failure) as raised:
                        modified.check()
                    self.assertEqual((raised.exception.status, raised.exception.code),
                                     (422, "role-exclusion"))
        self.assertEqual(self.cloud.calls, [])

    def test_final_delta_distinct_runtime_certificates_cannot_share_one_rsa_key(self):
        # Different client IDs, certificate serials and DER fingerprints do not
        # create independently controlled identities when the RSA key is reused.
        original = self.root.obo_client
        reused = certificate(self.keys[4], self.root.witness_client.client_id, self.now)
        self.assertNotEqual(original.client_id, reused.client_id)
        self.assertNotEqual(original.certificate_pem, reused.certificate_pem)
        self.assertNotEqual(original.certificate_sha256, reused.certificate_sha256)
        self.assertEqual(original.check()[0].public_key().public_numbers(),
                         reused.check()[0].public_key().public_numbers())
        manifest = copy.deepcopy(self.root.manifest)
        manifest["witness_certificate_sha256"] = reused.certificate_sha256
        modified = replace(self.root, witness_client=reused, manifest=manifest,
                           manifest_hash=hashed("root", manifest))
        with self.assertRaises(c.Failure) as raised:
            modified.check()
        self.assertEqual((raised.exception.status, raised.exception.code), (422, "role-exclusion"))
        self.assertEqual(self.cloud.calls, [])

    def test_final_delta_five_distinct_runtime_and_approval_key_identities_are_accepted(self):
        keys = [key.load() for key in (self.root.signing_key, *self.root.approval_keys.values())]
        keys.extend(client.check()[0].public_key()
                    for client in (self.root.obo_client, self.root.witness_client))
        self.assertEqual(len({(key.public_numbers().n, key.public_numbers().e) for key in keys}), 5)
        self.root.check()
        self.assertEqual(self.cloud.calls, [])

    def test_http_transport_never_retries_redirects_compression_or_oversized_response(self):
        async def exercise(status, headers, raw, expected, limit=65536):
            seen = []

            async def downstream(request):
                seen.append(request)
                return self.cloud.respond(status, raw, headers)

            budget = Budget(self.root, self.clock, self.gate)
            # Constructor is injected for coordinator tests; explicit client
            # assignment keeps this transport fault test fully deterministic.
            transport = t.Http(budget)
            await transport.client.aclose()
            transport.client = httpx.AsyncClient(transport=httpx.MockTransport(downstream),
                                                trust_env=False)
            try:
                with self.assertRaises(c.Failure) as raised:
                    await transport.request("GET", "https://synthetic.azurewebsites.us/fixed",
                                            limit=limit)
                self.assertEqual((raised.exception.status, raised.exception.code), expected)
                self.assertEqual(len(seen), 1)
            finally:
                await transport.client.aclose()

        for status, headers, raw, expected, limit in (
            (302, {"location": "https://unapproved.invalid"}, b"", (503, "downstream-unavailable"), 100),
            (412, {}, b"", (409, "conditional-conflict"), 100),
            (200, {"content-encoding": "gzip"}, b"not-gzip", (502, "downstream-format"), 100),
            (200, {}, b"x" * 101, (502, "downstream-capacity"), 100),
        ):
            with self.subTest(status=status, headers=headers):
                asyncio.run(exercise(status, headers, raw, expected, limit))


def independent_history(case, *, revoke=False, aborted=False):
    """Construct retained typed records independently, without production builders.

    These represent an already established external history, not a way of
    bypassing a failed genesis request. Wire decoding is tested separately.
    """
    root = case.root
    old_policy = root.initial_policy
    before = c.State(frontier=c.Frontier(
        provider_epoch=EPOCH, sequence=0, event_hash=None, policy_version=0, policy_hash=None),
        target_root_hash=TARGET, mutation_count=0, pending_operation_id=None,
        fenced_mode="established")
    checkpoints, events, policies, receipts = [], [], [], []

    def append(phase, body, proposed=None):
        nonlocal before, old_policy
        prior = checkpoints[-1] if checkpoints else None
        prepare = prior if phase in ("commit", "abort") else None
        sequence = len(events) + 1
        terminal = phase != "prepare"
        request_id = UUID(body["request_id"])
        effective = old_policy if phase in ("prepare", "abort") else proposed
        frontier = c.Frontier(provider_epoch=EPOCH, sequence=sequence, event_hash="0" * 64,
                              policy_version=effective.version,
                              policy_hash=hashed("policy", effective))
        after = c.State(
            frontier=frontier, target_root_hash=TARGET,
            mutation_count=before.mutation_count + int(phase in ("genesis", "prepare")),
            pending_operation_id=None if terminal else request_id,
            fenced_mode="established" if terminal else "pending",
        )
        request_hash = hashed("request", body)
        if prepare:
            intent, intent_hash = None, prepare.event.intent_hash
        else:
            intent_signed = {
                "body": {k: v for k, v in body.items() if k != "approvals"},
                "initiating_tenant_id": str(TENANT), "initiating_oid": str(OPERATOR),
                "action": "provider-genesis" if phase == "genesis" else "provider-policy-change",
                "path": c.PREFIX + ("/genesis" if phase == "genesis" else "/policy-changes"),
                "root_hash": root.manifest_hash,
            }
            intent = {"signed_intent": intent_signed, "request": copy.deepcopy(body)}
            intent_hash = hashed("intent", intent_signed)
        receipt = None
        if terminal:
            outcome = "aborted" if phase == "abort" else "committed"
            result = {"request_id": str(request_id), "request_hash": request_hash,
                      "frontier": frontier.model_dump(mode="json"),
                      "outcome": outcome, "ontology_state": "uninitialized-and-fenced"}
            result["frontier"]["event_hash"] = None
            receipt = c.Receipt(
                request_id=request_id, tenant_id=TENANT, oid=OPERATOR,
                request_hash=request_hash, terminal_outcome=outcome,
                terminal_event_sequence=sequence, result=result, result_hash=hashed("receipt", result))
        event = c.Event(
            sequence=sequence, event_id=uuid4(), operation_id=request_id, phase=phase,
            provider_epoch=EPOCH, root_hash=root.manifest_hash,
            actor_tenant_id=TENANT, actor_oid=OPERATOR, request_hash=request_hash,
            intent_hash=intent_hash, recorded_utc=case.now,
            prior_event_hash=prior.event.event_hash if prior else None,
            before=before, after=after, before_policy=old_policy if prior else None,
            after_policy=effective, intent=intent,
            prepare_sequence=prepare.event.sequence if prepare else None,
            prepare_checkpoint_hash=prepare.checkpoint_hash if prepare else None,
            closure_evidence=({"reference": "synthetic-closure", "sha256": "f" * 64,
                               "policy_not_applied": True} if phase == "abort" else None),
            receipt=receipt, event_hash="0" * 64,
        )
        unsigned_event = event.model_dump(mode="json")
        unsigned_event.pop("event_hash")
        unsigned_event["after"]["frontier"]["event_hash"] = None
        event_digest = hashed("event", unsigned_event)
        after = after.model_copy(update={"frontier": frontier.model_copy(
            update={"event_hash": event_digest})})
        event = event.model_copy(update={"event_hash": event_digest, "after": after})
        unsigned = {
            "format": "authority-foundation-json-1", "event": event.model_dump(mode="json"),
            "previous_checkpoint_hash": prior.checkpoint_hash if prior else None,
            "pending_operation_id": None if terminal else str(request_id),
            "acknowledged_terminal_sequence":
                sequence if terminal else prior.acknowledged_terminal_sequence,
            "frontier": after.frontier.model_dump(mode="json"),
            "mutation_count": after.mutation_count, "target_root_hash": TARGET,
            "root_hash": root.manifest_hash, "signing_key_version_ref": root.signing_key.reference,
        }
        cp_hash = hashed("checkpoint", unsigned)
        checkpoint = c.Checkpoint(
            event=event, previous_checkpoint_hash=unsigned["previous_checkpoint_hash"],
            pending_operation_id=after.pending_operation_id,
            acknowledged_terminal_sequence=unsigned["acknowledged_terminal_sequence"],
            frontier=after.frontier, mutation_count=after.mutation_count,
            target_root_hash=TARGET, root_hash=root.manifest_hash,
            signing_key_version_ref=root.signing_key.reference, checkpoint_hash=cp_hash,
            signature=signed(case.keys[0], "checkpoint", {**unsigned, "checkpoint_hash": cp_hash}),
        )
        events.append(event)
        checkpoints.append(checkpoint)
        if phase in ("genesis", "commit"):
            policies.append(effective)
        if receipt:
            receipts.append(receipt)
        before, old_policy = after, effective

    genesis = case.genesis_body()
    append("genesis", genesis, old_policy)
    if revoke or aborted:
        body = case.approve({
            "request_id": str(uuid4()), "expected_frontier": before.frontier.model_dump(mode="json"),
            "policy": policy(2, operators=(OTHER,) if revoke else (OPERATOR, OTHER)),
            "raw_manifest_sha256": "d" * 64,
        }, "provider-policy-change", "/policy-changes")
        append("prepare", body)
        append("abort" if aborted else "commit", body, c.parse(c.Policy, body["policy"]))
    last = checkpoints[-1]
    head = c.Head(frontier=last.frontier, checkpoint_hash=last.checkpoint_hash,
                  mutation_count=last.mutation_count, pending_operation_id=None,
                  acknowledged_terminal_sequence=last.acknowledged_terminal_sequence,
                  target_root_hash=TARGET, root_hash=root.manifest_hash,
                  phase="idle", busy_operation_id=None)
    snapshot = c.Snapshot(state=before, events=events, policies=policies, receipts=receipts)
    return head, checkpoints, snapshot


class TypedExternalSession:
    """Mock delegated/storage boundary with typed, independently retained history."""

    def __init__(self, case, root, budget, human):
        self.case, self.budget = case, budget
        self.sql = self.blobs = self.head_blobs = self

    async def open(self):
        return self

    async def snapshot(self):
        self.budget.check()
        return self.case.typed_snapshot

    async def inventory(self):
        self.budget.check()
        return self.case.typed_checkpoints

    async def head(self):
        self.budget.check()
        return self.case.typed_head, str(self.case.typed_etag)

    async def cas(self, head, etag):
        self.budget.check()
        if str(self.case.typed_etag) != etag:
            raise c.Failure(409, "conditional-conflict")
        self.case.typed_cas += 1
        self.case.typed_head = head
        self.case.typed_etag += 1
        return str(self.case.typed_etag)

    async def cleanup(self):
        self.budget.check()

    async def close_head(self):
        self.budget.check()


class AF2RetainedFixtureTests(AF2Fixture):
    def install_history(self, **kwargs):
        self.typed_head, self.typed_checkpoints, self.typed_snapshot = independent_history(self, **kwargs)
        self.typed_etag, self.typed_cas = 1, 0
        self.provider.mode = "established"
        self.provider.genesis_pin = self.typed_checkpoints[0].checkpoint_hash
        self.provider.session_factory = lambda *args: TypedExternalSession(self, *args)
        return {"request_id": str(uuid4()),
                "expected_frontier": self.typed_head.frontier.model_dump(mode="json")}

    def test_event_canonical_datetime_uuid_roundtrip_preserves_exact_bytes(self):
        for micros in (0, 123456):
            with self.subTest(microseconds=micros):
                self.now = self.now.replace(microsecond=micros)
                _, _, snapshot = independent_history(self)
                event = snapshot.events[0]
                raw = wire(event)
                restored = c.parse(c.Event, json.loads(raw))
                self.assertEqual(restored, event)
                self.assertEqual(wire(restored), raw)
                self.assertEqual(restored.recorded_utc.utcoffset(), timedelta(0))
                self.assertIsInstance(restored.provider_epoch, UUID)

    def test_checkpoint_canonical_datetime_uuid_roundtrip_preserves_exact_bytes(self):
        _, checkpoints, _ = independent_history(self)
        original = checkpoints[0]
        self.assertEqual(wire(c.parse(c.Checkpoint, json.loads(wire(original)))), wire(original))

    def test_snapshot_canonical_datetime_uuid_roundtrip_preserves_complete_history_bytes(self):
        _, _, original = independent_history(self, aborted=True)
        self.assertEqual(wire(c.parse(c.Snapshot, json.loads(wire(original)))), wire(original))

    def test_independently_signed_complete_commit_and_abort_histories_verify(self):
        for kwargs in ({}, {"revoke": True}, {"aborted": True}):
            with self.subTest(kwargs=kwargs):
                head, checkpoints, snapshot = independent_history(self, **kwargs)
                proof = verify(self.root, head, checkpoints, snapshot,
                               genesis_pin=checkpoints[0].checkpoint_hash)
                self.assertEqual(proof.state, snapshot.state)
                self.assertEqual(proof.policy, snapshot.policies[-1])

    def test_verified_read_and_own_receipt_use_fresh_proof_without_mutating_history(self):
        body = self.install_history(aborted=True)
        original = wire(self.typed_snapshot)
        response = self.post("/checks", body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["outcome"], "observed")
        self.assertEqual(self.typed_cas, 2)
        self.assertEqual(wire(self.typed_snapshot), original)
        operation = str(self.typed_snapshot.receipts[-1].request_id)
        response = self.receipt(operation)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["outcome"], "aborted")
        self.assertEqual(response.json()["terminal_event_sequence"], 3)
        self.assertEqual(self.typed_cas, 4)
        self.assertEqual(wire(self.typed_snapshot), original)

    def test_revoked_subject_cannot_reserve_check_policy_or_receipt(self):
        body = self.install_history(revoke=True)
        self.assert_error(self.post("/checks", body), 403, "not-applicable")
        operation = str(self.typed_snapshot.receipts[0].request_id)
        self.assert_error(self.receipt(operation), 403, "not-applicable")
        proposed = self.approve({
            "request_id": str(uuid4()), "expected_frontier": body["expected_frontier"],
            "policy": policy(3), "raw_manifest_sha256": "d" * 64,
        }, "provider-policy-change", "/policy-changes")
        self.assert_error(self.post("/policy-changes", proposed), 403, "not-applied")
        self.assertEqual(self.typed_cas, 0)
        self.assertEqual(self.typed_head.phase, "idle")
        self.assertFalse(self.provider.quarantined)

    def test_complete_chain_sql_state_policy_and_receipt_tampering_never_reserves(self):
        for fault in ("missing-first", "missing-tail", "orphan", "head-rollback",
                      "sql-ahead", "sql-historical-bytes", "state", "policy", "receipt",
                      "signature", "duplicate-event"):
            with self.subTest(fault=fault):
                body = self.install_history(aborted=True)
                snap, cps = self.typed_snapshot, self.typed_checkpoints
                if fault == "missing-first":
                    self.typed_checkpoints = cps[1:]
                elif fault == "missing-tail":
                    self.typed_checkpoints = cps[:-1]
                elif fault == "orphan":
                    self.typed_checkpoints = [*cps, cps[-1]]
                elif fault == "head-rollback":
                    self.typed_head = self.typed_head.model_copy(update={
                        "frontier": cps[0].frontier, "checkpoint_hash": cps[0].checkpoint_hash,
                        "mutation_count": 1, "acknowledged_terminal_sequence": 1})
                elif fault == "sql-ahead":
                    self.typed_snapshot = snap.model_copy(update={"events": [*snap.events, snap.events[-1]]})
                elif fault == "sql-historical-bytes":
                    event = snap.events[0].model_copy(update={"actor_oid": OTHER})
                    self.typed_snapshot = snap.model_copy(update={"events": [event, *snap.events[1:]]})
                elif fault == "state":
                    self.typed_snapshot = snap.model_copy(update={
                        "state": snap.state.model_copy(update={"mutation_count": 1})})
                elif fault == "policy":
                    self.typed_snapshot = snap.model_copy(update={"policies": []})
                elif fault == "receipt":
                    receipt = snap.receipts[0].model_copy(update={"result_hash": "0" * 64})
                    self.typed_snapshot = snap.model_copy(update={
                        "receipts": [receipt, *snap.receipts[1:]]})
                elif fault == "signature":
                    self.typed_checkpoints = [cps[0].model_copy(update={
                        "signature": c.b64(b"\0" * 384)}), *cps[1:]]
                else:
                    event = snap.events[1].model_copy(update={"event_id": snap.events[0].event_id})
                    self.typed_snapshot = snap.model_copy(update={
                        "events": [snap.events[0], event, snap.events[2]]})
                self.assert_error(self.post("/checks", body), 502, "not-applicable")
                self.assertEqual(self.typed_cas, 0)
                self.assertEqual(self.typed_head.phase, "idle")

    def test_epoch_and_expected_frontier_rejections_do_not_reserve(self):
        body = self.install_history()
        body["expected_frontier"]["event_hash"] = "0" * 64
        self.assert_error(self.post("/checks", body), 409, "not-applicable", "frontier-conflict")
        self.assertEqual(self.typed_cas, 0)
        body["expected_frontier"]["provider_epoch"] = str(uuid4())
        self.assert_error(self.post("/checks", body), 409, "not-applicable", "epoch-conflict")
        self.assertEqual(self.typed_cas, 0)

    def test_direct_sql_connect_late_return_is_disposed_after_timeout(self):
        async def exercise():
            arrived, closed = threading.Event(), threading.Event()
            connection = Connection(self.cloud)
            connection.close = closed.set

            def slow_connect(*args, **kwargs):
                arrived.wait(0.1)
                return connection

            budget = Budget(self.root, self.clock, self.gate)
            human = t.Human(TENANT, OPERATOR, "synthetic", self.now.timestamp() + 7200)
            with patch.object(pyodbc, "connect", slow_connect), \
                    patch.object(budget, "remaining", return_value=0.02):
                try:
                    with self.assertRaises((TimeoutError, c.Failure)):
                        await t.SqlJournal.connect(self.root, budget, human, "synthetic-token")
                finally:
                    arrived.set()
                await asyncio.sleep(0.1)
                self.assertTrue(closed.is_set(), "late native connection was leaked")

        asyncio.run(exercise())

    def test_uncertain_late_native_connect_closure_quarantines_before_reservation(self):
        async def exercise():
            returned = threading.Event()
            closed = threading.Event()

            class LateConnection:
                timeout = 15

                def close(inner):
                    closed.set()
                    raise RuntimeError("synthetic-close-uncertain")

            def slow_connect(*args, **kwargs):
                returned.wait(0.1)
                return LateConnection()

            class ConnectingSession:
                def __init__(inner, root, budget, human):
                    inner.root, inner.budget, inner.human = root, budget, human

                async def open(inner):
                    with patch.object(inner.budget, "remaining", return_value=0.02):
                        await t.SqlJournal.connect(inner.root, inner.budget, inner.human,
                                                   "synthetic-token")

                async def cleanup(inner):
                    pass

                async def close_head(inner):
                    pass

            with patch.object(pyodbc, "connect", slow_connect):
                try:
                    with self.assertRaises(c.Failure):
                        await self.provider.execute(
                            kind="check", body=c.parse(c.CheckBody, self.unestablished_check_body()),
                            assertion=self.token(), correlation_id=uuid4(),
                            session_factory=ConnectingSession)
                finally:
                    returned.set()
                await asyncio.sleep(0.1)
                self.assertTrue(self.provider.quarantined,
                                "pre-reservation native closure uncertainty must quarantine")
                self.assertTrue(closed.is_set(), "late native connection disposal was never attempted")
                self.assertEqual(self.cloud.cas_count, 0)

        asyncio.run(exercise())

    def asgi_request(self, body, path="/checks"):
        raw = wire(body)
        return {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "https", "path": c.PREFIX + path,
            "raw_path": (c.PREFIX + path).encode(), "query_string": b"",
            "root_path": "", "server": (self.root.api_host, 443),
            "client": ("127.0.0.1", 12345),
            "headers": [(b"host", self.root.api_host.encode()),
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(raw)).encode()),
                        (b"authorization", ("Bearer " + self.token()).encode())],
        }, raw

    async def invoke_asgi(self, app, body, send, path="/checks"):
        scope, raw = self.asgi_request(body, path)
        received = False

        async def receive():
            nonlocal received
            if not received:
                received = True
                return {"type": "http.request", "body": raw, "more_body": False}
            return {"type": "http.disconnect"}

        await app(scope, receive, send)

    def assert_revoked_delivery_quarantined(self, messages):
        starts = [m for m in messages if m["type"] == "http.response.start"]
        self.assertEqual(len(starts), 1, "failed delivery must not send a second response")
        self.assertEqual(starts[0]["status"], 403)
        value = json.loads(b"".join(m.get("body", b"") for m in messages
                                   if m["type"] == "http.response.body"))
        self.assertEqual(value["outcome"], "unknown")
        self.assertEqual(value["code"], "current-admission-denied")
        self.assertNotIn("frontier", value)
        self.assertNotIn("checkpoint_hash", value)
        self.assertEqual(self.cloud.head["phase"], "idle")
        self.assertEqual(self.frontier()["policy_version"], 2)
        self.assertEqual([e["phase"] for e in self.cloud.snapshot["events"]],
                         ["genesis", "prepare", "commit"])
        current_operators = [s["oid"] for s in self.cloud.snapshot["policies"][-1]["subjects"]
                             if s["roles"] == ["journal-operator"]]
        self.assertEqual(current_operators, [str(OTHER)])
        self.assertTrue(self.provider.quarantined,
                        "committed/released 403 delivery uncertainty must quarantine")
        calls = len(self.cloud.calls)
        self.assert_error(self.post("/checks", self.check_body(), OTHER), 503,
                          "not-applicable", "operational-quarantine")
        self.assertEqual(len(self.cloud.calls), calls)

    def test_final_delta_self_revocation_403_sender_failure_quarantines_after_release(self):
        self.establish()
        body = self.policy_body(operators=(OTHER,))
        messages = []

        async def exercise():
            app = create_app(enabled=True, provider=self.provider)

            async def fail_send(message):
                messages.append(message)
                if message["type"] == "http.response.body":
                    raise OSError("synthetic-self-revocation-reply-lost")

            with self.assertRaises(OSError):
                await self.invoke_asgi(app, body, fail_send, "/policy-changes")

        asyncio.run(exercise())
        self.assert_revoked_delivery_quarantined(messages)

    def test_final_delta_self_revocation_403_cancelled_delivery_quarantines_after_release(self):
        self.establish()
        body = self.policy_body(operators=(OTHER,))
        messages = []

        async def exercise():
            app = create_app(enabled=True, provider=self.provider)
            sending = asyncio.Event()

            async def blocked_send(message):
                messages.append(message)
                if message["type"] == "http.response.body":
                    sending.set()
                    await asyncio.Event().wait()

            task = asyncio.create_task(self.invoke_asgi(app, body, blocked_send, "/policy-changes"))
            try:
                await asyncio.wait_for(sending.wait(), 10)
                self.assertEqual(self.cloud.head["phase"], "idle")
                self.assertEqual(self.frontier()["policy_version"], 2)
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task

        asyncio.run(exercise())
        self.assert_revoked_delivery_quarantined(messages)

    def test_final_delta_self_revocation_403_timed_out_delivery_quarantines_after_release(self):
        self.establish()
        body = self.policy_body(operators=(OTHER,))
        messages = []

        async def exercise():
            app = create_app(enabled=True, provider=self.provider)
            sending = asyncio.Event()
            real_timeout = asyncio.timeout

            async def blocked_send(message):
                messages.append(message)
                if message["type"] == "http.response.body":
                    sending.set()
                    await asyncio.Event().wait()

            # Keep real asynchronous cancellation, but scale the two overall
            # request guards to ten seconds; do not mock coordinator outcomes.
            def short_overall(delay):
                return real_timeout(10 if delay == 60 else delay)

            with patch("asyncio.timeout", short_overall):
                task = asyncio.create_task(self.invoke_asgi(
                    app, body, blocked_send, "/policy-changes"))
                try:
                    await asyncio.wait_for(sending.wait(), 10.5)
                    done, _ = await asyncio.wait({task}, timeout=10.5)
                    self.assertIn(task, done, "403 delivery escaped the overall request deadline")
                    with self.assertRaises((TimeoutError, c.Failure)):
                        await task
                finally:
                    if not task.done():
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass

        asyncio.run(exercise())
        self.assert_revoked_delivery_quarantined(messages)

    def test_asgi_sender_failure_after_release_quarantines_without_second_response(self):
        async def exercise():
            body = self.install_history()
            app = create_app(enabled=True, provider=self.provider)
            messages = []

            async def fail_send(message):
                messages.append(message)
                if message["type"] == "http.response.body":
                    raise OSError("synthetic-client-disconnected")

            try:
                await self.invoke_asgi(app, body, fail_send)
            except OSError:
                pass
            self.assertEqual(self.typed_head.phase, "idle")
            self.assertTrue(self.provider.quarantined, "lost post-release delivery must quarantine")
            self.assertEqual(sum(m["type"] == "http.response.start" for m in messages), 1)

        asyncio.run(exercise())

    def test_asgi_blocked_delivery_keeps_admission_until_cancel_and_quarantines(self):
        async def exercise():
            body = self.install_history()
            app = create_app(enabled=True, provider=self.provider)
            sending, blocked = asyncio.Event(), asyncio.Event()
            first_messages, second_messages = [], []

            async def blocked_send(message):
                first_messages.append(message)
                if message["type"] == "http.response.body":
                    sending.set()
                    await blocked.wait()

            async def second_send(message):
                second_messages.append(message)

            task = asyncio.create_task(self.invoke_asgi(app, body, blocked_send))
            try:
                await asyncio.wait_for(sending.wait(), 1)
                self.assertEqual(self.typed_head.phase, "idle")
                await self.invoke_asgi(app, body, second_send)
                second_status = next(m["status"] for m in second_messages
                                     if m["type"] == "http.response.start")
                self.assertEqual(second_status, 429, "admission was released before delivery completed")
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            self.assertTrue(self.provider.quarantined)
            self.assertEqual(sum(m["type"] == "http.response.start" for m in first_messages), 1)

        asyncio.run(exercise())

    def test_asgi_blocked_delivery_uses_original_overall_deadline(self):
        async def exercise():
            body = self.install_history()
            app = create_app(enabled=True, provider=self.provider)
            sending = asyncio.Event()
            messages = []
            real_timeout = asyncio.timeout

            async def blocked_send(message):
                messages.append(message)
                if message["type"] == "http.response.body":
                    sending.set()
                    await asyncio.Event().wait()

            # Scale only the 60-second overall guards for a bounded offline
            # regression. Downstream call limits and actual cancellation remain real.
            def short_overall(delay):
                return real_timeout(0.15 if delay == 60 else delay)

            with patch("asyncio.timeout", short_overall):
                task = asyncio.create_task(self.invoke_asgi(app, body, blocked_send))
                try:
                    await asyncio.wait_for(sending.wait(), 1)
                    done, _ = await asyncio.wait({task}, timeout=0.5)
                    self.assertIn(task, done, "ASGI delivery escaped the overall request deadline")
                    try:
                        await task
                    except (TimeoutError, c.Failure, OSError):
                        pass
                finally:
                    if not task.done():
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass
            self.assertTrue(self.provider.quarantined)
            self.assertEqual(sum(m["type"] == "http.response.start" for m in messages), 1)

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
