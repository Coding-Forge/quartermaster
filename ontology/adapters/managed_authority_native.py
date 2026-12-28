"""Certificate-delegated native client of the separately operated AF2 witness.

The management process has NO journal/witness signing or Storage credentials.
Only fixed authenticated ontology-operation calls are available.
"""

import asyncio
import base64
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from managed_authority import Prepared
from managed_canonical import ManagedError, canonical, decode, require
from managed_contracts import RequestStatus

PREFIX = "/authority-foundation/v1/ontology"


@dataclass(frozen=True)
class WitnessProfile:
    origin: str
    scope: str
    binding_hash: str
    allowed_origins: frozenset[str]

    def check(self):
        uri = urlsplit(self.origin)
        require(type(self.allowed_origins) is frozenset and self.origin in self.allowed_origins
                and uri.scheme == "https" and uri.hostname and uri.path == ""
                and uri.username is None and uri.password is None and not uri.query and not uri.fragment
                and re.fullmatch(r"[0-9a-f]{64}", self.binding_hash)
                and re.fullmatch(r"api://[0-9a-f-]{36}/\.default", self.scope),
                "operation-binding-unqualified", 503)


class ExistingWitnessCertificateObo:
    """Request-local Government certificate OBO; NEVER witness custody keys."""

    def __init__(self, *, validated_caller, settings, approved_scope, certificate_materials=None):
        self.caller, self.settings, self.scope = validated_caller, settings, approved_scope
        self.certificate_materials = certificate_materials

    async def certificate_obo(self, subject, scope):
        require(scope == self.scope and self.caller.object_id == subject.oid
                and self.settings.tenant_id == subject.tenant_id,
                "delegation-denied", 403)

        def acquire():
            import msal
            service = str(Path(__file__).resolve().parents[2] / "foundry/service")
            if service not in sys.path:
                sys.path.insert(0, service)
            from delegated_probe import vault_certificate_credential
            credential = (self.certificate_materials.certificate_credential()
                          if self.certificate_materials is not None
                          else vault_certificate_credential(self.settings))
            try:
                client = msal.ConfidentialClientApplication(
                    self.settings.api_client_id, client_credential=credential,
                    authority=f"https://login.microsoftonline.us/{subject.tenant_id}",
                    token_cache=msal.TokenCache(), timeout=15, enable_pii_log=False)
                result = client.acquire_token_on_behalf_of(
                    user_assertion=self.caller.assertion, scopes=[scope])
                require(result.get("token_type", "").lower() == "bearer"
                        and type(result.get("access_token")) is str
                        and 0 < len(result["access_token"]) <= 24576,
                        "delegation-denied", 403)
                return result["access_token"]
            finally:
                credential.clear()
        try:
            async with asyncio.timeout(15):
                return await asyncio.to_thread(acquire)
        except Exception:
            raise ManagedError("authority-delegation-unavailable", 503) from None


class NativeOperationBackend:
    def __init__(self, *, profile: WitnessProfile, tokens, subject):
        profile.check()
        self.profile, self.tokens, self.subject = profile, tokens, subject

    async def _call(self, action, body, *, absent=False):
        import httpx

        require(action in ("current", "prepared-current", "prepare", "ack", "status", "confirmed-abort"),
                "operation-unavailable", 404)
        self.profile.check()
        token = await self.tokens.certificate_obo(self.subject, self.profile.scope)
        if action in ("current", "prepared-current", "status"):
            body = {**body, "kind": "request" if action == "status" else action}
        path = "status" if action in ("current", "prepared-current") else action
        raw = canonical({**body, "binding_reference": self.profile.binding_hash}, 2097152)
        try:
            async with asyncio.timeout(15):
                async with httpx.AsyncClient(
                    transport=httpx.AsyncHTTPTransport(retries=0), follow_redirects=False,
                    trust_env=False, timeout=15,
                ) as client:
                    async with client.stream(
                        "POST", self.profile.origin + PREFIX + "/" + path,
                        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                                 "Accept-Encoding": "identity"}, content=raw,
                    ) as response:
                        require(response.headers.get("content-encoding", "identity") == "identity",
                                "authority-unavailable", 503)
                        data = bytearray()
                        async for chunk in response.aiter_raw(chunk_size=16384):
                            require(len(data) + len(chunk) <= 2097152, "authority-unavailable", 503)
                            data.extend(chunk)
                        if response.status_code == 404 and absent:
                            return None
                        if response.status_code != 200:
                            # No remote diagnostic, keys, SQL errors or claims
                            # are forwarded. Prepared/lost replies stay fenced.
                            raise ManagedError("outcome-unknown" if action in
                                ("prepare", "ack", "confirmed-abort") else "authority-unavailable", 503)
                        return decode(bytes(data), 2097152)
        except ManagedError:
            raise
        except (Exception, asyncio.CancelledError):
            raise ManagedError("outcome-unknown" if action in
                ("prepare", "ack", "confirmed-abort") else "authority-unavailable", 503) from None
        finally:
            token = None

    def _subject(self, subject):
        require(subject == self.subject, "authority-subject-mismatch", 403)

    async def qualified_binding(self, operation, target):
        self.profile.check()
        require(operation in ("ontology.import-dataset", "ontology.save-catalog",
                              "ontology.copy-catalog-version"), "operation-binding-unqualified", 503)
        return self.profile.binding_hash

    async def current(self, subject, operation, target):
        self._subject(subject)
        value = await self._call("current", {
            "subject": subject.model_dump(mode="json"), "operation": operation, "target": target})
        require(type(value) is dict and set(value) == {"reference"}
                and type(value["reference"]) is str, "authority-unavailable", 503)
        return value["reference"]

    async def prepare(self, intent_bytes, request_hash, binding_reference):
        require(binding_reference == self.profile.binding_hash, "operation-binding-unqualified", 503)
        value = await self._call("prepare", {
            "intent_base64": base64.b64encode(intent_bytes).decode("ascii")})
        require(set(value) == {"reference", "intent_hash", "request_hash", "binding_reference"}
                and value["request_hash"] == request_hash
                and value["binding_reference"] == binding_reference, "outcome-unknown", 503)
        return Prepared(**value)

    async def prepared_current(self, prepared, intent):
        self._subject(intent.subject)
        require(prepared.binding_reference == self.profile.binding_hash,
                "operation-binding-unqualified", 503)
        value = await self._call("prepared-current", {
            "subject": intent.subject.model_dump(mode="json"), "request_uuid": intent.request_uuid,
            "reference": prepared.reference, "intent_hash": prepared.intent_hash,
            "request_hash": prepared.request_hash})
        require(type(value) is dict and set(value) == {"reference"}
                and value["reference"] == prepared.reference, "authority-unavailable", 503)
        return value["reference"]

    async def verify_and_acknowledge(self, prepared, intent):
        self._subject(intent.subject)
        value = await self._call("ack", {
            "subject": intent.subject.model_dump(mode="json"), "request_uuid": intent.request_uuid,
            "reference": prepared.reference, "worker_reference": None})
        return RequestStatus.model_validate(value)


    async def inspect(self, subject, request_uuid, operation, target):
        self._subject(subject)
        value = await self._call("status", {
            "subject": subject.model_dump(mode="json"), "request_uuid": request_uuid,
            "expected_operation": operation, "expected_target": target}, absent=True)
        return None if value is None else RequestStatus.model_validate(value)

    async def inspect_scoped(self, subject, request_uuid):
        self._subject(subject)
        value = await self._call("status", {
            "subject": subject.model_dump(mode="json"), "request_uuid": request_uuid,
            "expected_operation": None, "expected_target": None}, absent=True)
        return None if value is None else RequestStatus.model_validate(value)

    async def confirm_abort(self, prepared, intent, closure_proof):
        self._subject(intent.subject)
        require(type(closure_proof) is dict and type(closure_proof.get("reference")) is str,
                "outcome-unknown", 503)
        # A reference is only a lookup selector. The witness independently
        # queries the qualified worker and locks/verifies the target itself.
        value = await self._call("confirmed-abort", {
            "subject": intent.subject.model_dump(mode="json"), "request_uuid": intent.request_uuid,
            "reference": prepared.reference, "worker_reference": closure_proof["reference"]})
        return RequestStatus.model_validate(value)


class NativeWorkerStatusClient:
    """Witness-only authenticated read of the actual native worker supervisor."""

    def __init__(self, *, root, profile: WitnessProfile):
        profile.check()
        self.root, self.profile = root, profile

    async def termination(self, *, prepared, intent, worker_reference, witness_human, budget):
        from authority_foundation.transports import Http, Tokens
        from adapters.managed_native import WorkerTermination

        require(str(witness_human.tenant_id) == intent.subject.tenant_id
                and str(witness_human.oid) == intent.subject.oid,
                "worker-termination-unavailable", 503)
        self.profile.check()
        http = Http(budget)
        try:
            token = await Tokens(self.root, budget, http).token(
                self.root.obo_client, self.profile.scope,
                assertion=witness_human.assertion, approved_ontology_scope=self.profile.scope)
            _, _, raw = await http.request(
                "POST", self.profile.origin + "/_ontology-worker/v1/termination",
                headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                content=canonical({
                    "request_uuid": intent.request_uuid, "intent_hash": prepared.intent_hash,
                    "worker_reference": worker_reference,
                }), limit=65536)
            return WorkerTermination.model_validate_json(raw).model_dump(mode="json")
        finally:
            await http.close()
