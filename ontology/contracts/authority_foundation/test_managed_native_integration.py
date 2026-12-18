"""Real store/native-authority/AF2 flow with mocked HTTP and SQL boundaries.

Uses existing signed AF2 history and source-derived catalog definitions. Native
driver, remote HTTP, journal persistence and materializer are test doubles:
this is an integration regression, not live qualification or SQL durability.
"""

import asyncio
import base64
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID

import httpx

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY / "contracts" / "managed"))

from test_af2 import AF2Fixture, OPERATOR, TENANT, c, independent_history, signed
from test_managed_operations import FINGERPRINTS, binding_document
from test_managed_native import ALLOWLIST, PROFILE, install, qualification_document
from test_managed_store import GENERATION, REQUEST, TARGET, catalog_record, proposed
from adapters.managed_authority_native import WitnessProfile
from adapters.managed_native import NativeWorkerRegistry
from adapters.managed_outcome import SqlOutcomeVerifier
from adapters.managed_sql import CATALOG_PARAMETERS, CATALOG_SQL
from managed_canonical import ManagedError, canonical, digest
from managed_composition import _native_store
from managed_contracts import Stamp, Subject
from managed_store import ReadSelection
from ontology.authority_foundation.ontology_operations import (
    Binding, Coordinator, CurrentCall, Installation, PrepareCall,
    PreparedCurrentCall, Runtime, StatusCall,
)
from ontology.authority_foundation.provider import Provider


class RpcResponseStream(httpx.AsyncByteStream):
    """Unconsumed network-like body for the real client's bounded aiter_raw."""

    def __init__(self, raw):
        self.raw = raw
        self.iterations = 0
        self.bytes_yielded = 0
        self.closed = False

    async def __aiter__(self):
        if self.closed or self.iterations:
            raise AssertionError("RPC response stream reused or read after close")
        self.iterations += 1
        for offset in range(0, len(self.raw), 4096):
            chunk = self.raw[offset:offset + 4096]
            self.bytes_yielded += len(chunk)
            yield chunk

    async def aclose(self):
        self.closed = True


class ManagedNativeIntegrationTests(AF2Fixture):
    def setUp(self):
        super().setUp()
        head, checkpoints, snapshot = independent_history(self, aborted=True)
        self.root = replace(
            self.root, retained_genesis_checkpoint_hash=checkpoints[0].checkpoint_hash)
        self.subject = Subject(tenant_id=str(TENANT), oid=str(OPERATOR),
                               actor_ref="test-only-actor", admission_fingerprint="a" * 64)
        self.state = SimpleNamespace(
            head=head, etag="test-only-head-0", checkpoints=list(checkpoints), snapshot=snapshot,
            objects={}, intents=[], committed=False, receipt=None, envelope=None,
        )
        self.trace, self.writer_sessions, self.proof_sessions = [], [], []
        self.rpc_streams = []
        self.inventory = '{"columns":[],"foreign_keys":[],"checks":[],"indexes":[]}'
        document = binding_document(self.root)
        document["target_schema_fingerprint"] = hashlib.sha256(self.inventory.encode()).hexdigest()
        binding = c.parse(Binding, document)
        self.binding_hash = c.digest("ontology-binding", binding)
        installation = Installation(active_hash=self.binding_hash,
                                    bindings={self.binding_hash: document},
                                    installed_fingerprints=FINGERPRINTS)
        record = catalog_record()
        self.saved = record.model_copy(update={
            "document_hash": hashlib.sha256(canonical(record.catalog)).hexdigest(),
            "stamp": Stamp(store_generation=GENERATION, checkpoint=18),
        })
        self.verifier = SqlOutcomeVerifier(binding=SimpleNamespace(open=self.proof_open))
        abort = SimpleNamespace(
            worker_client=SimpleNamespace(profile=SimpleNamespace(
                origin=binding.worker_origin, scope=binding.worker_scope)),
            native_fingerprint="d" * 64)
        self.runtime = Runtime(root=self.root, installation=installation,
                               target_verifier=self.verifier, abort_verifier=abort)
        self.gate = SimpleNamespace(check=Mock())
        self.witness = Provider(root=self.root, clock=self.clock, startup_gate=self.gate,
                                audit=AsyncMock(), ontology=self.runtime)
        # Modeled established process; no real launch/custody qualification.
        self.witness.active = True
        self.coordinator = Coordinator(
            provider=self.witness, runtime=self.runtime, session_factory=self.journal_session)
        qualification = qualification_document()
        qualification.update(
            # This integration fixture uses test_managed_store's generation
            # (...0001), not the standalone native fixture's (...0003).
            # These are explicit mock custody pins, not package measurements
            # or values adopted from an untrusted request/proposed artifact.
            target_reference="test-only-target", store_generation=GENERATION,
            initialization_descriptor_hash=None,
            binding_hash=self.binding_hash, native_artifact_sha256="d" * 64,
            schema_sha256=binding.target_schema_fingerprint,
            approved_from=document["operating_start"], approved_until=document["operating_end"],
        )
        qualification["principals"][0].update(
            tenant_id=str(TENANT), oid=str(OPERATOR), admission_fingerprint="a" * 64)
        installed = install(qualification, artifact="d" * 64, clock=self.clock)
        self.policy = SimpleNamespace(admit=AsyncMock(return_value="a" * 64))
        self.worker_registry = NativeWorkerRegistry(native_fingerprint="d" * 64)
        self.store = _native_store(
            subject=self.subject,
            validated_caller=SimpleNamespace(object_id=str(OPERATOR), assertion="test-only-request"),
            settings=SimpleNamespace(tenant_id=str(TENANT)), profile=PROFILE,
            allowlist=ALLOWLIST, qualification=installed,
            witness_profile=WitnessProfile(
                origin="https://test-only.azurewebsites.us",
                scope="api://00000000-0000-4000-8000-000000000001/.default",
                binding_hash=self.binding_hash,
                allowed_origins=frozenset(("https://test-only.azurewebsites.us",))),
            authority_binding=document, policy=self.policy, cursors=Mock(),
            materials=SimpleNamespace(compiler=lambda **kw: SimpleNamespace(catalog=self.compile_catalog)),
            workers=self.worker_registry, operator=False,
        )
        self.enterContext(patch(
            "adapters.managed_native.NativeSession", side_effect=self.writer_session))
        self.enterContext(patch(
            "adapters.managed_native.ExistingCertificateObo.certificate_obo",
            new=AsyncMock(return_value="test-only-sql-token")))
        self.enterContext(patch(
            "adapters.managed_authority_native.ExistingWitnessCertificateObo.certificate_obo",
            new=AsyncMock(side_effect=lambda *args: self.token())))
        self.enterContext(patch(
            "httpx.AsyncHTTPTransport", side_effect=lambda **kw: httpx.MockTransport(self.rpc)))
        self.denied_other_subject = False

    def assert_owned(self):
        self.assertTrue(self.witness.inflight)
        self.assertIsNotNone(self.coordinator.pending)
        self.assertEqual(self.state.head.phase, "busy")
        self.assertEqual(self.state.head.busy_operation_id, UUID(REQUEST))

    def journal_session(self, root, budget, human, **kwargs):
        owner = self

        async def head():
            return self.state.head, self.state.etag

        async def cas(value, etag):
            self.assertEqual(etag, self.state.etag)
            self.state.head = value
            self.state.etag += "x"
            self.trace.append("head:" + value.phase)
            return self.state.etag

        async def create_object(name, raw):
            self.assertNotIn(name, self.state.objects)
            version = "test-only-version-" + str(len(self.state.objects))
            self.state.objects[name] = (raw, version)
            self.trace.append("immutable:" + name.rsplit(".", 1)[-1])
            return version

        async def append(event, **values):
            self.trace.append("journal:" + event.phase)
            snapshot = self.state.snapshot
            self.state.snapshot = snapshot.model_copy(update={
                "state": event.after, "events": snapshot.events + [event],
                "receipts": snapshot.receipts + ([event.receipt] if event.receipt else []),
            })
            if event.phase == "prepare":
                raw = values["intent_bytes"]
                self.state.intents.append({
                    "operation_id": str(event.operation_id), "operation": "ontology.save-catalog",
                    "tenant_id": str(TENANT), "oid": str(OPERATOR), "intent_bytes": raw,
                    "sha256": hashlib.sha256(raw).hexdigest(), "length": len(raw),
                    "binding_hash": self.binding_hash, "intent_hash": event.intent_hash,
                    "request_hash": event.request_hash, "prepare_sequence": event.sequence,
                })

        async def checkpoint(value):
            self.state.checkpoints.append(value)
            self.trace.append("checkpoint:" + value.event.phase)

        return SimpleNamespace(
            open=AsyncMock(), cleanup=AsyncMock(), close_head=AsyncMock(),
            head_blobs=SimpleNamespace(head=head, cas=cas),
            blobs=SimpleNamespace(
                ontology_objects=self.state.objects,
                inventory=AsyncMock(side_effect=lambda: list(self.state.checkpoints)),
                create_ontology_object=create_object, create=checkpoint),
            sql=SimpleNamespace(
                ontology_intents=AsyncMock(side_effect=lambda *a: list(self.state.intents)),
                snapshot=AsyncMock(side_effect=lambda: self.state.snapshot), append_ontology=append),
            signer=SimpleNamespace(sign=AsyncMock(side_effect=lambda value: signed(
                self.keys[0], c.checkpoint_domain(value), value))),
        )

    async def compile_catalog(self, session, intent, prepared):
        self.assert_owned()
        self.assertTrue(self.coordinator.pending.owner_rechecked)
        self.trace.append("compile")
        changes = [{"kind": "catalog-revision", "catalog_id": self.saved.catalog_id, "revision": 2}]
        self.state.receipt = {
            "request_uuid": intent.request_uuid, "request_hash": intent.request_hash(),
            "intent_hash": prepared.intent_hash, "intent_reference": prepared.reference,
            "binding_reference": prepared.binding_reference,
            "subject": {"tenant_id": self.subject.tenant_id, "oid": self.subject.oid},
            "operation": intent.operation, "target": intent.target,
            "store_generation": GENERATION, "change_seq": 18, "changes": changes,
            "saved_result": self.saved.model_dump(mode="json"), "submission_hash": "e" * 64,
        }
        self.state.envelope = {
            "request_id": intent.request_uuid, "request_hash": intent.request_hash(),
            "authority_intent_hash": prepared.intent_hash,
            "authority_intent_reference": prepared.reference,
            "actor_ref": intent.subject.actor_ref, "operation": intent.operation, "changes": changes,
        }
        parameters = {name: None for name in CATALOG_PARAMETERS}
        parameters.update(
            operation=intent.operation, generation=GENERATION, expected_checkpoint=17,
            request_id=REQUEST, request_hash=intent.request_hash(), actor_ref=intent.subject.actor_ref)
        return parameters, self.saved

    def writer_session(self, **kwargs):
        async def execute(sql, parameters, **bounds):
            self.assert_owned()
            self.assertTrue(self.coordinator.pending.owner_rechecked)
            if sql == CATALOG_SQL:
                self.trace.append("dispatch")
                return [{"revision": 2, "change_seq": 18}]
            self.assertIn("sp_getapplock", sql)
            return []

        async def commit():
            self.assert_owned()
            self.state.committed = True
            self.trace.append("target-commit")

        async def cleanup():
            self.assert_owned()
            self.trace.append("writer-cleanup")

        session = SimpleNamespace(connect=AsyncMock(), bind_mutation=Mock(),
                                  execute=execute, commit=commit, rollback_and_close=cleanup)
        self.writer_sessions.append(session)
        return session

    async def proof_open(self, subject, operation, *, witness_human, budget):
        self.assertEqual(subject, self.subject)
        self.assertEqual(str(witness_human.oid), str(OPERATOR))
        owner = self

        async def execute(sql, parameters=(), **bounds):
            if "AS inventory_json" in sql:
                return [{"inventory_json": self.inventory}]
            if "SELECT singleton" in sql:
                return [{"singleton": 1}]
            self.assertIn("FROM ontology_i2.MutationReceipt", sql)
            self.assert_owned()
            self.assertTrue(self.state.committed)
            self.trace.append("independent-readback")
            receipt, envelope = self.state.receipt, self.state.envelope
            change_hash = digest("record-content", envelope)
            return [{
                "store_generation": GENERATION, "request_hash": receipt["request_hash"],
                "receipt_hash": digest("record-content", receipt), "receipt_bytes": canonical(receipt),
                "envelope": canonical(envelope), "change_seq": 18, "change_hash": change_hash,
                "previous_audit_hash": "0" * 64,
                "audit_hash": digest("record-content", {
                    "format": "ontology-managed-audit-v1", "previous": "0" * 64,
                    "change_hash": change_hash, "sequence": 18}),
            }]

        async def catalog(session, target):
            self.assertEqual(target["revision"], 2)
            return self.saved

        session = SimpleNamespace(execute=execute, rollback_and_close=AsyncMock())
        self.proof_sessions.append(session)
        return SimpleNamespace(
            session=session, operation=operation, binding_reference=self.binding_hash,
            reader=SimpleNamespace(
                state=AsyncMock(return_value={"store_generation": GENERATION}),
                selection=AsyncMock(return_value=ReadSelection(
                    stamp=Stamp(store_generation=GENERATION, checkpoint=18),
                    retained_until=0, history={}, coverage=[])),
                catalog=catalog))

    def rpc_response(self, status, raw):
        stream = RpcResponseStream(raw)
        self.rpc_streams.append(stream)
        response = httpx.Response(status, stream=stream, headers={
            "Content-Type": "application/json", "Content-Length": str(len(raw)),
        })
        self.assertFalse(response.is_stream_consumed)
        self.assertFalse(response.is_closed)
        return response

    async def rpc(self, request):
        """Mock remote HTTP endpoint, validating the frozen closed RPC DTOs."""
        body = json.loads(await request.aread())
        assertion = request.headers["authorization"].removeprefix("Bearer ")
        self.assertEqual(body["binding_reference"], self.binding_hash)
        path = request.url.path.rsplit("/", 1)[-1]
        self.trace.append("rpc:" + body.get("kind", path))
        if path == "prepare":
            value = PrepareCall.model_validate(body)
            prepared = await self.coordinator.prepare(
                assertion=assertion, intent_bytes=base64.b64decode(value.intent_base64),
                binding_reference=value.binding_reference)
            result = vars(prepared)
        elif path == "status" and body["kind"] == "current":
            value = CurrentCall.model_validate(body)
            result = {"reference": await self.coordinator.current(
                assertion=assertion, subject=value.subject, operation=value.operation, target=value.target)}
        elif path == "status" and body["kind"] == "request":
            value = StatusCall.model_validate(body)
            # First submission has no retained request yet. This is the mocked
            # remote server's privacy-preserving not-found response.
            if not self.state.intents:
                return self.rpc_response(404, b"{}")
            result = (await self.coordinator.inspect(
                assertion=assertion, subject=value.subject, request_uuid=value.request_uuid,
                expected_operation=value.expected_operation,
                expected_target=value.expected_target)).model_dump(mode="json")
        elif path == "status" and body["kind"] == "prepared-current":
            value = PreparedCurrentCall.model_validate(body)
            self.assert_owned()
            # Ordinary current must still reject even the owner while busy.
            with self.assertRaises(c.Failure) as caught:
                await self.coordinator.current(
                    assertion=assertion, subject=value.subject, operation="ontology.read-catalog", target=TARGET)
            self.assertEqual(caught.exception.code, "provider-fenced")
            for subject in (
                value.subject.model_copy(update={"admission_fingerprint": "0" * 64}),
                value.subject.model_copy(update={"oid": GENERATION}),
            ):
                with self.assertRaises(c.Failure):
                    await self.coordinator.prepared_current(
                        assertion=assertion, subject=subject, request_uuid=value.request_uuid,
                        reference=value.reference, intent_hash=value.intent_hash,
                        request_hash=value.request_hash)
            self.denied_other_subject = True
            result = {"reference": await self.coordinator.prepared_current(
                assertion=assertion, subject=value.subject, request_uuid=value.request_uuid,
                reference=value.reference, intent_hash=value.intent_hash, request_hash=value.request_hash)}
        elif path == "ack":
            self.assert_owned()
            result = (await self.coordinator.finish(
                assertion=assertion, subject=Subject.model_validate(body["subject"]),
                request_uuid=body["request_uuid"], reference=body["reference"])).model_dump(mode="json")
        else:
            raise AssertionError("Unexpected native authority RPC")
        return self.rpc_response(200, canonical(result))

    def test_real_native_composition_crosses_prepare_owned_recheck_dispatch_and_independent_ack_without_unfencing(self):
        async def exercise():
            result = await self.store.mutate(
                self.subject, operation="ontology.save-catalog", request_uuid=REQUEST,
                target=TARGET, expected=Stamp(store_generation=GENERATION, checkpoint=17),
                proposed=proposed())
            self.assertEqual(result, self.saved)
            self.assertTrue(self.denied_other_subject)
            for before, after in (
                ("immutable:intent", "journal:prepare"),
                ("checkpoint:prepare", "rpc:prepared-current"),
                ("rpc:prepared-current", "dispatch"), ("dispatch", "target-commit"),
                ("writer-cleanup", "independent-readback"),
                ("independent-readback", "journal:commit"),
                ("checkpoint:commit", "head:idle"),
            ):
                self.assertLess(self.trace.index(before), self.trace.index(after))
            self.assertEqual(self.trace.count("dispatch"), 1)
            self.assertEqual(self.trace.count("rpc:prepared-current"), 1)
            self.assertEqual(len(self.writer_sessions), 1)
            self.assertTrue(self.proof_sessions)
            self.assertTrue(all(session is not self.writer_sessions[0] for session in self.proof_sessions))
            self.assertTrue(self.rpc_streams)
            for stream in self.rpc_streams:
                self.assertEqual(stream.iterations, 1)
                self.assertEqual(stream.bytes_yielded, len(stream.raw))
                self.assertTrue(stream.closed)
            self.assertFalse(self.witness.inflight)
            self.assertFalse(self.witness.quarantined)
            self.assertIsNone(self.coordinator.pending)
            self.assertEqual(self.state.head.phase, "idle")
        asyncio.run(exercise())
