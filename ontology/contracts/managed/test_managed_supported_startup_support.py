"""Source-derived supported-startup fixture; no replacement app/store/authority.

Only external MI/KV/JWKS/OBO/ODBC/witness delivery is doubled. Target schema,
permission and custody evidence here is explicitly TEST-ONLY boundary metadata,
not SQL/platform qualification. Runtime code pins MUST be supplied independently.
"""

import base64
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import jwt

from test_managed_acquisition import AsyncDownloadStream, DownloadStream, bootstrap_document, clock_qualification, encode
from test_managed_current_policy import OID, actual_prepared_dataset, policy_document
from test_managed_native import GENERATION, qualification_document
from test_managed_portable_support import FIXTURES, projected_inputs, source_mapping
from test_managed_runtime_boundaries import API, TENANT, WEB, WITNESS, settings_document


PIN_NAMES = {
    "extension_reader_fingerprint", "coordinator_fingerprint",
    "target_verifier_fingerprint", "native_transport_fingerprint",
}
SCHEMA_INVENTORY = "test-only ODBC metadata inventory; not SQL Server qualification"
FORMAT_BYTES = b'{"test-only":"native format boundary metadata"}'
PUBLIC_ORIGIN = "https://127.0.0.1"


def load_independent_pins():
    """No defaults, skips, embedded candidate pins or self-measure/adopt path."""
    path = Path(os.environ["ONTOLOGY_TEST_RUNTIME_PINS"])
    expected = os.environ["ONTOLOGY_TEST_RUNTIME_PINS_SHA256"]
    if not path.is_absolute() or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
        raise ValueError("test-runtime-pins-required")
    raw = path.read_bytes()
    if len(raw) > 16384 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("test-runtime-pins-mismatch")
    value = json.loads(raw)
    if (set(value) != {"format", "fingerprints", "image_release"}
            or value["format"] != "ontology-managed-test-runtime-pins-v1"
            or set(value["fingerprints"]) != PIN_NAMES
            or any(re.fullmatch(r"[0-9a-f]{64}", p) is None
                   for p in value["fingerprints"].values())
            or set(value["image_release"]) != {
                "format", "build_id", "contract_fingerprint", "asset_manifest_sha256"}
            or value["image_release"]["format"] != "ontology-managed-image-v1"):
        raise ValueError("test-runtime-pins-invalid")
    return value


def build_delivery(*, pins, certificate_pin, now, profile):
    """Wrap unchanged actual projections and explicit one-identity UI admission."""
    from authority_foundation.contracts import digest, parse
    from authority_foundation.ontology_operations import Binding

    start, end = ((now - timedelta(hours=1)).isoformat(), (now + timedelta(hours=1)).isoformat())
    dataset, portable = actual_prepared_dataset(), projected_inputs()
    # One admitted SOURCE-DERIVED identity, never all 123 operator-captured rows.
    entity = next(record for record in dataset.records if record.identity["kind"] == "entity")
    policy = policy_document(dataset, {entity.identity_hash}, history=True)
    policy.update(generation=GENERATION, valid_from=start, valid_until=end)
    operations = policy["principals"][0]["permitted_operations"]
    policy_hash = hashlib.sha256(encode(policy)).hexdigest()
    settings, transport = settings_document(profile)
    settings.update(
        generation=GENERATION, public_origin=PUBLIC_ORIGIN, certificate_sha256=certificate_pin,
        asset_build_id=pins["image_release"]["build_id"],
        contract_fingerprint=pins["image_release"]["contract_fingerprint"],
        asset_manifest_sha256=pins["image_release"]["asset_manifest_sha256"])
    transport.update(public_origin=PUBLIC_ORIGIN, valid_from=start, valid_until=end)
    settings["transport"]["qualification_sha256"] = hashlib.sha256(encode(transport)).hexdigest()
    if profile == "direct-https":
        settings["transport"]["tls_certificate_sha256"] = certificate_pin
    fingerprints = pins["fingerprints"]
    test_hash = lambda label: hashlib.sha256(("test-only:" + label).encode()).hexdigest()
    binding = {
        "format": "af2-ontology-operations-1", "provider_epoch": GENERATION,
        "root_hash": test_hash("external-witness-root"),
        "genesis_checkpoint_hash": test_hash("external-witness-genesis"),
        "target_reference": "test-only-target", "store_generation": GENERATION,
        "initialization_descriptor_hash": None,
        "target_schema_fingerprint": hashlib.sha256(SCHEMA_INVENTORY.encode()).hexdigest(),
        "journal_extension_schema_fingerprint": test_hash("external-witness-extension"),
        "physical_version": "ontology-managed-records-3", **fingerprints,
        "worker_origin": PUBLIC_ORIGIN, "worker_scope": f"api://{API}/.default",
        "approval_references": ["test-only-custodian-a", "test-only-custodian-b"],
        "operating_start": start, "operating_end": end, "retained_until": end,
        "maximum_reference_count": 64, "maximum_object_bytes": 1048576,
        "maximum_inventory_bytes": 8388608, "maximum_reconstruction_seconds": 15,
        "retained_captures": [],
        "scopes": [{
            "tenant_id": TENANT, "oid": OID, "admission_fingerprint": policy_hash,
            "operations": ["ontology.save-catalog", "ontology.copy-catalog-version"],
            "read": True, "history": True,
            "catalog_ids": [policy["principals"][0]["catalogs"][0]["catalog_id"]],
            "source_uids": [dataset.mapping.source_uid], "version_uids": [],
            "scope_policy_reference": "test-only-explicit-data-policy",
        }],
    }
    binding_hash = digest("ontology-binding", parse(Binding, binding))
    qualification = qualification_document()
    qualification.update(
        binding_hash=binding_hash, schema_sha256=binding["target_schema_fingerprint"],
        native_artifact_sha256=fingerprints["native_transport_fingerprint"],
        approved_from=start, approved_until=end,
        format_hash=hashlib.sha256(FORMAT_BYTES).hexdigest())
    qualification["principals"][0].update(
        admission_fingerprint=policy_hash, operations=operations)
    settings.update(binding_hash=binding_hash,
                    qualification_sha256=hashlib.sha256(encode(qualification)).hexdigest())
    clock = clock_qualification() | {"valid_from": start, "valid_until": end}
    artifacts = {
        "settings": encode(settings), "policy": encode(policy), "binding": encode(binding),
        "qualification": encode(qualification), "packaging": encode(fingerprints),
        "transport-qualification": encode(transport), "clock-source": encode(clock),
    }
    portable_pins = json.loads((FIXTURES / "portable-projection-pins.json").read_text())
    mapping = source_mapping(manifest_pin=portable_pins["manifest_sha256"],
                             fidelity_pin=portable_pins["float64_fidelity_sha256"])
    uid = mapping.source_uid
    artifacts["mapping/" + uid] = encode(mapping.model_dump(mode="json"))
    artifacts["manifest/" + uid] = portable.raw_manifest
    artifacts["fidelity/" + uid] = portable.raw_fidelity
    captures = {}
    for name, raw in portable.captures.items():
        logical_id = "capture/" + uid + "/" + name
        artifacts[logical_id], captures[name] = raw, logical_id
    artifacts["materials-index"] = encode({
        "format": "ontology-managed-material-index-v1",
        "capture_manifest_sha256": portable_pins["manifest_sha256"],
        "float64_fidelity_sha256": portable_pins["float64_fidelity_sha256"],
        "sources": [{"source_uid": uid, "mapping": "mapping/" + uid, "manifest": "manifest/" + uid,
                     "captures": captures, "fidelity": "fidelity/" + uid,
                     "fidelity_capture": "qm_silver_supplier"}],
    })
    artifacts["release"] = encode({
        "format": "ontology-managed-release-v1", "generation": GENERATION,
        "valid_from": start, "valid_until": end,
        "artifacts": {name: {"length": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                      for name, raw in artifacts.items()},
    })
    raw = encode({
        "format": "ontology-managed-materials-v1", "generation": GENERATION,
        "artifacts": [{
            "id": name, "length": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "encoding": "utf-8", "base64": base64.b64encode(content).decode(),
        } for name, content in artifacts.items()],
    })
    return {"raw_base64": base64.b64encode(raw).decode(), "bootstrap": bootstrap_document(raw),
            "settings": settings, "qualification": qualification}


def install_external_boundaries(path):
    """Install only external doubles before executing the supported command."""
    fixture = json.loads(Path(path).read_text())
    delivery = fixture["delivery"]
    raw = base64.b64decode(delivery["raw_base64"], validate=True)
    settings, qualification = delivery["settings"], delivery["qualification"]
    now = datetime.now(timezone.utc)
    lock = threading.Lock()

    def event(kind, **fields):
        with lock, open(fixture["ledger"], "a") as output:
            output.write(json.dumps({"kind": kind, **fields}, sort_keys=True) + "\n")

    def secret(name, version):
        event("kv", name=name)
        reference = (settings["cursor"]["secret_url"] if name == "cursor"
                     else settings["certificate_secret_url"])
        return SimpleNamespace(
            id=reference, value=(base64.b64encode(b"k" * 32).decode()
                                 if name == "cursor" else fixture["certificate_bundle"]),
            properties=SimpleNamespace(
                version=version, enabled=True, not_before=now - timedelta(hours=1),
                expires_on=now + timedelta(hours=1)))

    async def external_async(request):
        if request.url.host == "testonlymaterials.blob.core.usgovcloudapi.net":
            event("bundle")
            return httpx.Response(200, headers={
                "Date": format_datetime(datetime.now(timezone.utc), usegmt=True),
                "Content-Length": str(len(raw)),
                "x-ms-version-id": delivery["bootstrap"]["bundle_version"],
            }, stream=AsyncDownloadStream([raw]))
        if str(request.url) == settings["witness_origin"] + "/authority-foundation/v1/ontology/status":
            body = json.loads(request.content)
            if body.get("kind") != "current" or body["binding_reference"] != settings["binding_hash"]:
                raise AssertionError("unexpected external witness request")
            event("witness-current", operation=body["operation"])
            return httpx.Response(200, stream=AsyncDownloadStream([
                encode({"reference": "test-only-verified-external-witness-current"})]))
        raise AssertionError("unapproved outbound HTTP")

    def external_sync(request):
        expected = f"https://login.microsoftonline.us/{TENANT}/discovery/v2.0/keys"
        if str(request.url) != expected:
            raise AssertionError("unapproved outbound JWKS request")
        event("jwks")
        return httpx.Response(200, stream=DownloadStream([encode(fixture["jwks"])]))

    class ConfidentialClient:
        def __init__(self, client_id, **kwargs):
            if client_id != API or kwargs.get("authority") != f"https://login.microsoftonline.us/{TENANT}":
                raise AssertionError("unexpected OBO client")

        def acquire_token_on_behalf_of(self, *, user_assertion, scopes):
            claims = jwt.decode(user_assertion, options={"verify_signature": False})
            # Signature/client/lifetime were checked by REAL ManagedIdentity
            # before this external token endpoint boundary can be reached.
            if claims["oid"] != OID or scopes not in (
                ["https://database.usgovcloudapi.net/.default"], [settings["witness_scope"]]):
                raise AssertionError("unexpected request-local OBO")
            event("obo", oid=claims["oid"], scope=scopes[0])
            return {"access_token": "test-only-delegated-token", "token_type": "Bearer"}

    class Cursor:
        description = None

        def execute(self, sql, *parameters):
            event("sql", statement=sql)
            self.result, self.description = [], None
            if sql.startswith("SET NOCOUNT") or sql.startswith("IF @@TRANCOUNT"):
                return self
            if "SELECT SUSER_SID()" in sql:
                self.result = [(b"test-only-sid", "test_only_principal")]
            elif " AS inventory)v" in sql:
                self.result = [(SCHEMA_INVENTORY,)]
            elif "FROM sys.procedures p JOIN sys.sql_modules" in sql:
                self.result = list(qualification["routine_sha256"].items())
            elif "SELECT TOP(1) 1 FROM sys.tables" in sql:
                pass
            elif "SELECT HAS_PERMS_BY_NAME(DB_NAME()" in sql:
                self.result = [(0, 0, 0, 1, 0)]
            elif sql.startswith("SELECT LOWER(CONVERT(char(36),s.store_generation))"):
                self.result = [(GENERATION, "ontology-managed-records-3", False,
                                qualification["format_hash"], FORMAT_BYTES)]
            elif "FROM ontology_i2.StoreState s WITH(UPDLOCK,HOLDLOCK)" in sql:
                self.description = [(name,) for name in (
                    "store_generation", "last_change", "last_audit_hash", "restore_mode",
                    "physical_schema_version", "format_id", "format_hash")]
                self.result = [(GENERATION, 17, "0" * 64, False, "ontology-managed-records-3",
                                "ontology-source-record-v1", qualification["format_hash"])]
            elif "at_checkpoint" in sql and "CatalogVersion" in sql:
                catalog = json.loads((FIXTURES.parent / "supply-chain.catalog.json").read_text())
                self.description = [("catalog_version",)]
                self.result = [(catalog["catalog_version"],)]
            elif sql.startswith("SELECT @@TRANCOUNT"):
                self.result = [(0, 0)]
            else:
                raise AssertionError("unsupported ODBC query; do not fabricate target facts")
            return self

        def fetchone(self):
            return self.result.pop(0) if self.result else None

        def fetchmany(self, limit):
            rows, self.result = self.result[:limit], self.result[limit:]
            return rows

        def nextset(self):
            return None

        def close(self):
            pass

    class Connection:
        def cursor(self):
            return Cursor()

        def close(self):
            event("sql-close")

    def connect(connection_string, **kwargs):
        if "Encrypt=yes;TrustServerCertificate=no;" not in connection_string:
            raise AssertionError("unqualified SQL TLS")
        if set(kwargs) != {"attrs_before", "autocommit", "timeout"} or set(kwargs["attrs_before"]) != {1256}:
            raise AssertionError("non-token SQL connection")
        event("sql-connect")
        return Connection()

    real_client = httpx.Client
    identity, vault = MagicMock(), MagicMock()
    identity.__enter__.return_value = identity
    identity.get_token.return_value = SimpleNamespace(token="test-only-existing-uami-token")
    vault.__enter__.return_value = vault
    vault.get_secret.side_effect = secret
    stack = ExitStack()
    stack.enter_context(patch.dict(os.environ, {
        "ONTOLOGY_MANAGED_ENABLED": "true",
        "ONTOLOGY_MANAGED_BOOTSTRAP": encode(delivery["bootstrap"]).decode(),
    }))
    for target, replacement in (
        ("azure.identity.ManagedIdentityCredential", identity),
        ("azure.keyvault.secrets.SecretClient", vault),
    ):
        stack.enter_context(patch(target, return_value=replacement))
    stack.enter_context(patch("httpx.AsyncHTTPTransport",
                             side_effect=lambda **kw: httpx.MockTransport(external_async)))
    stack.enter_context(patch("pilot.identity.httpx.Client",
                             side_effect=lambda **kw: real_client(
                                 transport=httpx.MockTransport(external_sync), **kw)))
    stack.enter_context(patch("msal.ConfidentialClientApplication", ConfidentialClient))
    stack.enter_context(patch("pyodbc.connect", side_effect=connect))
    for target in ("socket.socket.connect", "socket.socket.connect_ex",
                   "socket.create_connection", "socket.getaddrinfo"):
        stack.enter_context(patch(target, side_effect=AssertionError("real outbound network forbidden")))
    # No app/store/reader/authority/runtime/server factory substitution.
    event("external-fixture-installed")
    return stack
