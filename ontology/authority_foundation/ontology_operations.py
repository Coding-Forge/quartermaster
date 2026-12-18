"""Default-off, witness-owned ontology extension of the existing AF2 provider.

No separate journal, root, signing credential, genesis, deployment selection or
authority inferred from administrative roles. Installation is protected custody
configuration; this module never installs or qualifies itself.
"""

import asyncio
import base64
from dataclasses import dataclass
from datetime import datetime
import hashlib
import re
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field

from managed_authority import Prepared, TargetProof
from managed_canonical import canonical as managed_canonical, decode as managed_decode
from managed_canonical import digest as managed_digest
from managed_capture_inputs import CaptureReference, references
from managed_contracts import Guid, MutationIntent, RequestStatus, Strict, Subject as ManagedSubject
from .config import Budget
from .contracts import (
    Failure, Hash, Model, OntologyEvent, Receipt, State, canonical, digest, document,
    event_hash, parse, require,
)
from .provider import checkpoint_event, head_for
from .transports import Session, authenticate

EXTENSION = "af2-ontology-operations-1"
OPERATIONS = ("ontology.import-dataset", "ontology.save-catalog", "ontology.copy-catalog-version")
READS = (
    "ontology.read-catalog", "ontology.read-versions", "ontology.read-records",
    "ontology.read-record", "ontology.read-record-history", "ontology.read-catalog-history",
)


class CurrentCall(Strict):
    kind: Literal["current"]
    subject: ManagedSubject
    binding_reference: Hash
    operation: str
    target: dict


class PreparedCurrentCall(Strict):
    kind: Literal["prepared-current"]
    subject: ManagedSubject
    binding_reference: Hash
    request_uuid: Guid
    reference: str
    intent_hash: Hash
    request_hash: Hash


class PrepareCall(Strict):
    binding_reference: Hash
    intent_base64: Annotated[str, Field(min_length=1, max_length=1398104)]


class StatusCall(Strict):
    kind: Literal["request"]
    subject: ManagedSubject
    binding_reference: Hash
    request_uuid: Guid
    expected_operation: str | None
    expected_target: dict | None


class FinishCall(Strict):
    subject: ManagedSubject
    binding_reference: Hash
    request_uuid: Guid
    reference: str
    worker_reference: str | None


class Scope(Model):
    tenant_id: UUID
    oid: UUID
    admission_fingerprint: Hash
    operations: Annotated[list[Literal[
        "ontology.import-dataset", "ontology.save-catalog", "ontology.copy-catalog-version"
    ]], Field(max_length=3)]
    read: bool
    history: bool
    catalog_ids: Annotated[list[str], Field(max_length=64)]
    source_uids: Annotated[list[UUID], Field(max_length=64)]
    version_uids: Annotated[list[UUID], Field(max_length=64)]
    scope_policy_reference: str


class Binding(Model):
    format: Literal["af2-ontology-operations-1"]
    provider_epoch: UUID
    root_hash: Hash
    genesis_checkpoint_hash: Hash
    target_reference: str
    store_generation: UUID
    initialization_descriptor_hash: Hash | None
    target_schema_fingerprint: Hash
    journal_extension_schema_fingerprint: Hash
    physical_version: Literal["ontology-managed-records-3"]
    extension_reader_fingerprint: Hash
    coordinator_fingerprint: Hash
    target_verifier_fingerprint: Hash
    native_transport_fingerprint: Hash
    worker_origin: str
    worker_scope: str
    approval_references: Annotated[list[str], Field(min_length=2, max_length=16)]
    operating_start: datetime
    operating_end: datetime
    retained_until: datetime
    maximum_reference_count: Annotated[int, Field(ge=0, le=64)]
    maximum_object_bytes: Annotated[int, Field(ge=1, le=8388608)]
    maximum_inventory_bytes: Annotated[int, Field(ge=1, le=8388608)]
    maximum_reconstruction_seconds: Annotated[int, Field(ge=1, le=15)]
    retained_captures: Annotated[list[CaptureReference], Field(max_length=64)]
    scopes: Annotated[list[Scope], Field(min_length=1, max_length=64)]

    def admit(self, subject, operation, target):
        matches = [s for s in self.scopes if str(s.tenant_id) == subject.tenant_id
                   and str(s.oid) == subject.oid
                   and s.admission_fingerprint == subject.admission_fingerprint]
        require(len(matches) == 1, 403, "ontology-admission-denied")
        scope = matches[0]
        require(bool(scope.scope_policy_reference)
                and ((operation in OPERATIONS and operation in scope.operations)
                     or (operation in READS and scope.read))
                and (scope.history or (
                    "history" not in operation and not (
                        operation in READS and any(field in target for field in (
                            "revision", "catalog_revision", "record_revision", "checkpoint"))))),
                403, "ontology-admission-denied")
        for field in ("catalog_id", "source_catalog_id"):
            require(field not in target or target[field] in scope.catalog_ids,
                    403, "ontology-admission-denied")
        require("source_uid" not in target or target["source_uid"] in
                {str(uid) for uid in scope.source_uids}, 403, "ontology-admission-denied")
        require("version_uid" not in target or target["version_uid"] in
                {str(uid) for uid in scope.version_uids}, 403, "ontology-admission-denied")


@dataclass(frozen=True)
class Installation:
    """All expected hashes are retained OUTSIDE the target by deployment custody.

    Fingerprints are independently measured packaged artifacts, not flags or
    values copied out of a submitted binding. Old bindings remain pinned so
    mixed history can be exhaustively verified after a qualified replacement.
    """

    active_hash: str
    bindings: dict[str, dict]
    installed_fingerprints: dict[str, str]

    def checked(self, root):
        result = {}
        require(0 < len(self.bindings) <= 16 and self.active_hash in self.bindings,
                503, "ontology-extension-unqualified")
        for expected, value in self.bindings.items():
            binding = parse(Binding, value)
            require(expected == digest("ontology-binding", binding)
                    and binding.provider_epoch == root.epoch and binding.root_hash == root.manifest_hash
                    and binding.genesis_checkpoint_hash == root.retained_genesis_checkpoint_hash
                    and binding.operating_start.tzinfo is not None
                    and binding.operating_end.tzinfo is not None
                    and binding.retained_until.tzinfo is not None
                    and root.start <= binding.operating_start < binding.operating_end <= root.end
                    and binding.retained_until >= root.end
                    and all(bool(ref) for ref in binding.approval_references)
                    and len(binding.retained_captures) <= binding.maximum_reference_count
                    and sum(r.length for r in binding.retained_captures) <= binding.maximum_inventory_bytes,
                    503, "ontology-extension-unqualified")
            for field in ("extension_reader_fingerprint", "coordinator_fingerprint",
                          "target_verifier_fingerprint", "native_transport_fingerprint"):
                require(getattr(binding, field) == self.installed_fingerprints.get(field),
                        503, "ontology-extension-unqualified")
            result[expected] = binding
        return result


def policy_reference(root, binding_hash, checkpoint):
    return f"af2op:{root.epoch}:{binding_hash}:{checkpoint.checkpoint_hash}"


def prepared_reference(root, binding_hash, checkpoint):
    return (f"af2op:{root.epoch}:{checkpoint.event.operation_id}:"
            f"{checkpoint.event.sequence}:{checkpoint.checkpoint_hash}:{binding_hash}")


def object_name(root, request_uuid, suffix):
    require(str(UUID(str(request_uuid))) == str(request_uuid))
    require(suffix in ("intent", "outcome"))
    return root.namespace + "ontology/" + str(request_uuid) + "." + suffix


class Materials:
    def __init__(self, *, runtime, root, bindings, intents, objects, checkpoints):
        self.runtime, self.root, self.bindings = runtime, root, bindings
        self.intents, self.objects = intents, objects
        self.checkpoints = checkpoints

    def receipt_result(self, event, after, outcome):
        return {
            "format": "af2-ontology-outcome-1", "request_id": str(event.operation_id),
            "request_hash": event.request_hash, "frontier": document(after.frontier),
            "outcome": outcome, "target_proof": event.closure_evidence,
        }

    def verify_event(self, event, checkpoint, pending):
        uid = str(event.operation_id)
        require(uid in self.intents)
        row, intent = self.intents[uid]
        binding = self.bindings[row["binding_hash"]]
        require(event.intent_hash == row["intent_hash"]
                and event.request_hash == row["request_hash"] == intent.request_hash()
                and str(event.actor_tenant_id) == intent.subject.tenant_id == row["tenant_id"]
                and str(event.actor_oid) == intent.subject.oid == row["oid"]
                and binding.operating_start <= event.recorded_utc < binding.operating_end
                and str(binding.store_generation) == intent.expected.store_generation)
        binding.admit(intent.subject, intent.operation, intent.target)
        if "initialization" in intent.proposed:
            descriptor = intent.proposed["initialization"]
            require(intent.operation == "ontology.import-dataset"
                    and intent.expected.checkpoint == 0
                    and binding.initialization_descriptor_hash is not None
                    and managed_digest("request", descriptor) == binding.initialization_descriptor_hash
                    and descriptor["approved_target_reference"] == binding.target_reference
                    and descriptor["physical_schema_fingerprint"] == binding.target_schema_fingerprint)
        if event.phase == "prepare":
            pointer = {
                "format": "af2-ontology-intent-reference-1", "operation": intent.operation,
                "binding_hash": row["binding_hash"], "sha256": row["sha256"],
                "length": row["length"], "name": object_name(self.root, uid, "intent"),
                "version": self.objects[object_name(self.root, uid, "intent")][1],
            }
            require(event.intent == pointer and row["prepare_sequence"] == event.sequence)
            require(intent.policy_reference == policy_reference(
                self.root, row["binding_hash"], self.checkpoints[event.sequence - 2]))
        else:
            require(pending is not None and event.closure_evidence is not None)
            evidence = event.closure_evidence
            require(set(evidence) == {"reference", "version", "sha256", "length"}
                    and evidence["reference"] == object_name(self.root, uid, "outcome"))
            raw, version = self.objects[evidence["reference"]]
            require(version == evidence["version"] and len(raw) == evidence["length"]
                    and hashlib.sha256(raw).hexdigest() == evidence["sha256"])
            prepared = Prepared(
                reference=prepared_reference(self.root, row["binding_hash"], pending),
                intent_hash=row["intent_hash"], request_hash=row["request_hash"],
                binding_reference=row["binding_hash"],
            )
            if event.phase == "commit":
                self.runtime.target_verifier.verify_retained(
                    raw=raw, prepared=prepared, intent=intent, retained_objects=self.objects)
            else:
                self.runtime.abort_verifier.verify_retained(
                    raw=raw, prepared=prepared, intent=intent)


class Runtime:
    """Native immutable inventory extension; no independent/alternate journal."""

    def __init__(self, *, root, installation: Installation, target_verifier, abort_verifier):
        self.root, self.installation = root, installation
        self.target_verifier, self.abort_verifier = target_verifier, abort_verifier
        self.bindings = installation.checked(root)
        active = self.bindings[installation.active_hash]
        self.maximum_object_bytes = active.maximum_object_bytes
        self.retained_until = max(b.retained_until for b in self.bindings.values())
        require(abort_verifier.worker_client.profile.origin == active.worker_origin
                and abort_verifier.worker_client.profile.scope == active.worker_scope
                and abort_verifier.native_fingerprint == active.native_transport_fingerprint,
                503, "ontology-extension-unqualified")

    def current_binding(self, budget):
        self.bindings = self.installation.checked(self.root)
        binding = self.bindings[self.installation.active_hash]
        require(binding.operating_start <= budget.check() < binding.operating_end,
                503, "ontology-operating-window-closed")
        return self.installation.active_hash, binding

    def accepts_name(self, root, name):
        return re.fullmatch(re.escape(root.namespace) + (
            r"(?:ontology/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\.(?:intent|outcome)"
            r"|captures/[0-9a-f]{64}\.bin)"
        ), name) is not None

    def expected_version(self, root, name, checkpoints):
        versions = {r.version for b in self.bindings.values()
                    for r in b.retained_captures if r.name == name}
        for checkpoint in checkpoints:
            event = checkpoint.event
            if isinstance(event, OntologyEvent):
                pointer = event.intent if event.phase == "prepare" else event.closure_evidence
                if pointer and pointer.get("name", pointer.get("reference")) == name:
                    versions.add(pointer["version"])
        require(len(versions) == 1, 502, "unexpected-immutable-object")
        return versions.pop()

    async def verify_inventory(self, session, budget, checkpoints, snapshot):
        bindings = self.installation.checked(self.root)
        rows = await session.sql.ontology_intents(
            bindings[self.installation.active_hash].journal_extension_schema_fingerprint)
        objects = session.blobs.ontology_objects
        expected, intents = set(), {}
        for binding in bindings.values():
            for ref in binding.retained_captures:
                require(ref.name == self.root.namespace + "captures/" + ref.sha256 + ".bin")
                ref.checked_bytes(objects)
                expected.add(ref.name)
        prepares = [c.event for c in checkpoints if isinstance(c.event, OntologyEvent)
                    and c.event.phase == "prepare"]
        require(len(rows) == len(prepares))
        async with asyncio.timeout(min(b.maximum_reconstruction_seconds for b in bindings.values())):
            for row in rows:
                require(row["binding_hash"] in bindings and row["operation_id"] not in intents)
                raw = row["intent_bytes"]
                require(hashlib.sha256(raw).hexdigest() == row["sha256"]
                        and len(raw) == row["length"] <= 1048576)
                intent = MutationIntent.model_validate_json(raw)
                require(managed_canonical(intent.model_dump(mode="json")) == raw
                        and intent.request_uuid == row["operation_id"]
                        and intent.operation == row["operation"]
                        and managed_digest("request", {"intent": intent.model_dump(mode="json")})
                        == row["intent_hash"])
                binding = bindings[row["binding_hash"]]
                approved = [r.model_dump(mode="json") for r in binding.retained_captures]
                refs = references(intent.proposed)
                require(len(refs) <= binding.maximum_reference_count
                        and all(r.model_dump(mode="json") in approved for r in refs))
                for ref in refs:
                    ref.checked_bytes(objects)
                name = object_name(self.root, intent.request_uuid, "intent")
                require(name in objects and objects[name][0] == raw)
                expected.add(name)
                intents[intent.request_uuid] = (row, intent)
                await asyncio.sleep(0)
        for checkpoint in checkpoints:
            if isinstance(checkpoint.event, OntologyEvent) and checkpoint.event.phase != "prepare":
                expected.add(object_name(self.root, checkpoint.event.operation_id, "outcome"))
        require(set(objects) == expected
                and sum(len(raw) for raw, _ in objects.values()) <= min(
                    b.maximum_inventory_bytes for b in bindings.values()),
                502, "ontology-inventory-mismatch")
        budget.check()
        return Materials(runtime=self, root=self.root, bindings=bindings, intents=intents,
                         objects=objects, checkpoints=checkpoints)


@dataclass
class Reservation:
    session: object
    budget: Budget
    human: object
    intent: MutationIntent
    binding_hash: str
    binding: Binding
    head: object
    etag: str
    prepared_checkpoint: object = None
    prepared: Prepared | None = None
    prepared_proof: object = None
    owner_rechecked: bool = False
    rechecking: bool = False


def build_ontology_event(root, human, intent, binding_hash, before, policy, now, *,
                         pointer=None, prepared=None, outcome=None, aborted=False):
    phase = "prepare" if prepared is None else "abort" if aborted else "commit"
    sequence = before.frontier.sequence + 1
    terminal = phase != "prepare"
    after = before.model_copy(update={
        "frontier": before.frontier.model_copy(update={"sequence": sequence, "event_hash": "0" * 64}),
        "mutation_count": before.mutation_count + (0 if terminal else 1),
        "pending_operation_id": None if terminal else UUID(intent.request_uuid),
        "fenced_mode": "established" if terminal else "pending",
    })
    receipt = None
    if terminal:
        result = {
            "format": "af2-ontology-outcome-1", "request_id": intent.request_uuid,
            "request_hash": intent.request_hash(), "frontier": document(after.frontier),
            "outcome": "aborted" if aborted else "committed", "target_proof": outcome,
        }
        result["frontier"]["event_hash"] = None
        receipt = Receipt(
            request_id=UUID(intent.request_uuid), tenant_id=human.tenant_id, oid=human.oid,
            request_hash=intent.request_hash(), terminal_outcome=result["outcome"],
            terminal_event_sequence=sequence, result_hash=digest("receipt", result), result=result,
        )
    event = OntologyEvent(
        sequence=sequence, event_id=uuid4(), operation_id=UUID(intent.request_uuid), phase=phase,
        provider_epoch=root.epoch, root_hash=root.manifest_hash,
        actor_tenant_id=human.tenant_id, actor_oid=human.oid,
        request_hash=intent.request_hash(),
        intent_hash=managed_digest("request", {"intent": intent.model_dump(mode="json")}),
        recorded_utc=now, prior_event_hash=before.frontier.event_hash,
        before=before, after=after, before_policy=policy, after_policy=policy,
        intent=pointer, prepare_sequence=prepared.event.sequence if prepared else None,
        prepare_checkpoint_hash=prepared.checkpoint_hash if prepared else None,
        closure_evidence=outcome, receipt=receipt, event_hash="0" * 64,
    )
    hashed = event_hash(event)
    event = event.model_copy(update={
        "event_hash": hashed, "after": after.model_copy(update={
            "frontier": after.frontier.model_copy(update={"event_hash": hashed}),
        }),
    })
    canonical(event, 49152)
    return event


class Coordinator:
    """Runs ONLY inside the independently operated witness process.

    A reservation is deliberately NOT restart-adoptable. The durable head,
    intent and checkpoints survive; loss of this live owner fences recovery.
    """

    def __init__(self, *, provider, runtime: Runtime, session_factory=Session):
        require(provider.root is runtime.root and provider.ontology is runtime,
                503, "ontology-extension-unqualified")
        self.provider, self.runtime = provider, runtime
        self.pending = None
        self.session_factory = session_factory
        # Administrative operations keep their authorization/bytes, but must
        # inventory the SAME mixed namespace once this explicit extension is
        # installed. There is still only one provider/inflight/head barrier.
        provider.session_factory = lambda root, budget, human: session_factory(
            root, budget, human, ontology=runtime)

    def _ready(self, *, status=False):
        require(self.provider.active and self.provider.mode == "established"
                and (status or not self.provider.quarantined), 503, "operational-quarantine")

    def _identity(self, assertion, subject, budget):
        _, binding = self.runtime.current_binding(budget)
        human = authenticate(self.provider.root, budget, assertion,
                             approved_oids=frozenset(s.oid for s in binding.scopes))
        require(str(human.tenant_id) == subject.tenant_id and str(human.oid) == subject.oid,
                403, "ontology-admission-denied")
        return human

    def _session(self, budget, human):
        return self.session_factory(self.provider.root, budget, human, ontology=self.runtime)

    async def _dispose(self, session, budget):
        try:
            async with asyncio.timeout(budget.remaining()):
                await session.cleanup()
                await session.close_head()
        except BaseException:
            self.provider.quarantined = True
            raise

    async def current(self, *, assertion, subject, operation, target):
        self._ready()
        require(not self.provider.inflight, 503, "provider-fenced")
        self.provider.inflight = True
        budget = Budget(self.provider.root, self.provider.clock, self.provider.gate)
        session = None
        try:
            human = self._identity(assertion, subject, budget)
            binding_hash, binding = self.runtime.current_binding(budget)
            binding.admit(subject, operation, target)
            session = self._session(budget, human)
            await session.open()
            head, etag = await session.head_blobs.head()
            proof, checked_etag = await self.provider.proof(session, budget, head)
            require(etag == checked_etag)
            await self.runtime.target_verifier.current(
                subject=subject, operation=operation, target=target, binding=binding,
                binding_reference=binding_hash, witness_human=human, budget=budget)
            again, again_etag = await session.head_blobs.head()
            require(again == head and again_etag == etag, 503, "provider-fenced")
            human.recheck(budget)
            binding.admit(subject, operation, target)
            result = policy_reference(self.provider.root, binding_hash, proof.checkpoint)
            await self._dispose(session, budget)
            session = None
            return result
        finally:
            if session is not None:
                await self._dispose(session, budget)
            self.provider.inflight = False

    async def prepare(self, *, assertion, intent_bytes, binding_reference):
        self._ready()
        require(not self.provider.inflight, 429, "single-inflight")
        self.provider.inflight = True
        budget = Budget(self.provider.root, self.provider.clock, self.provider.gate)
        session, reserved = None, False
        try:
            require(type(intent_bytes) is bytes and 0 < len(intent_bytes) <= 1048576,
                    413, "input-capacity")
            intent = MutationIntent.model_validate_json(intent_bytes)
            require(managed_canonical(intent.model_dump(mode="json")) == intent_bytes)
            human = self._identity(assertion, intent.subject, budget)
            binding_hash, binding = self.runtime.current_binding(budget)
            require(binding_hash == binding_reference, 403, "ontology-extension-unqualified")
            binding.admit(intent.subject, intent.operation, intent.target)
            require(intent.operation in OPERATIONS, 403, "ontology-admission-denied")
            if "initialization" in intent.proposed:
                initial = intent.proposed["initialization"]
                require(intent.operation == "ontology.import-dataset"
                        and managed_digest("request", initial) == binding.initialization_descriptor_hash
                        and initial["approved_target_reference"] == binding.target_reference
                        and initial["physical_schema_fingerprint"] == binding.target_schema_fingerprint,
                        403, "ontology-initialization-unqualified")
            require(intent.expected.store_generation == str(binding.store_generation),
                    409, "generation-conflict")
            session = self._session(budget, human)
            await session.open()
            head, etag = await session.head_blobs.head()
            proof, checked_etag = await self.provider.proof(session, budget, head)
            require(checked_etag == etag and intent.policy_reference == policy_reference(
                self.provider.root, binding_hash, proof.checkpoint), 409, "frontier-conflict")
            require(all(str(e.operation_id) != intent.request_uuid for e in proof.snapshot.events),
                    409, "request-id-conflict")
            require(proof.state.mutation_count < 32 and proof.state.frontier.sequence <= 126,
                    413, "mutation-capacity")
            retained_bytes = sum(len(canonical(c)) for c in proof.checkpoints) + sum(
                len(raw) for raw, _ in session.blobs.ontology_objects.values())
            require(len(proof.checkpoints) + len(session.blobs.ontology_objects) + 4 <= 128
                    and 4 * (retained_bytes + len(intent_bytes) + binding.maximum_object_bytes
                             + 131072) <= 24 * 1024 * 1024,
                    413, "ontology-retention-capacity")
            approved = [r.model_dump(mode="json") for r in binding.retained_captures]
            refs = references(intent.proposed)
            require(len(refs) <= binding.maximum_reference_count
                    and all(r.model_dump(mode="json") in approved for r in refs),
                    403, "retained-capture-unqualified")
            for ref in refs:
                ref.checked_bytes(session.blobs.ontology_objects)
            await self.runtime.target_verifier.current(
                subject=intent.subject, operation=intent.operation, target=intent.target,
                binding=binding, binding_reference=binding_hash, witness_human=human, budget=budget)
            budget.check(reserve=True)
            head = head.model_copy(update={
                "phase": "busy", "busy_operation_id": UUID(intent.request_uuid),
                "mutation_count": head.mutation_count + 1,
            })
            reserved = budget.reserved = True
            etag = await session.head_blobs.cas(head, etag)
            context = Reservation(session, budget, human, intent, binding_hash, binding, head, etag)
            self.pending = context
            name = object_name(self.provider.root, intent.request_uuid, "intent")
            version = await session.blobs.create_ontology_object(name, intent_bytes)
            pointer = {
                "format": "af2-ontology-intent-reference-1", "operation": intent.operation,
                "binding_hash": binding_hash, "sha256": hashlib.sha256(intent_bytes).hexdigest(),
                "length": len(intent_bytes), "name": name, "version": version,
            }
            event = build_ontology_event(
                self.provider.root, human, intent, binding_hash, proof.state, proof.policy,
                budget.check(), pointer=pointer)
            await session.sql.append_ontology(event, intent_bytes=intent_bytes)
            checkpoint = await checkpoint_event(
                self.provider.root, session, event, proof.checkpoint)
            head = head_for(self.provider.root, checkpoint, UUID(intent.request_uuid))
            etag = await session.head_blobs.cas(head, etag)
            context.head, context.etag = head, etag
            context.prepared_checkpoint = checkpoint
            checked, checked_etag = await self.provider.proof(
                session, budget, head, owner=UUID(intent.request_uuid))
            require(checked_etag == etag and checked.checkpoint == checkpoint)
            context.prepared_proof = checked
            human.recheck(budget)
            self.runtime.current_binding(budget)[1].admit(
                intent.subject, intent.operation, intent.target)
            context.prepared = Prepared(
                reference=prepared_reference(self.provider.root, binding_hash, checkpoint),
                intent_hash=event.intent_hash, request_hash=intent.request_hash(),
                binding_reference=binding_hash,
            )
            # Keep the SAME witness barrier/live owner. No target dispatch was
            # possible before this complete SQL+immutable+checkpoint agreement.
            return context.prepared
        except BaseException:
            if reserved:
                self.provider.quarantined = True
            if session is not None:
                await self._dispose(session, budget)
            if not reserved:
                self.provider.inflight = False
            raise

    def _owner(self, assertion, subject, request_uuid, reference):
        self._ready()
        context = self.pending
        require(context is not None and context.prepared is not None
                and context.intent.request_uuid == request_uuid
                and context.prepared.reference == reference, 503, "provider-fenced")
        human = self._identity(assertion, subject, context.budget)
        require(self.runtime.current_binding(context.budget)[0] == context.binding_hash,
                503, "provider-fenced")
        require(human.tenant_id == context.human.tenant_id and human.oid == context.human.oid
                and subject == context.intent.subject, 403, "ontology-admission-denied")
        context.budget.check()
        return context

    async def prepared_current(self, *, assertion, subject, request_uuid, reference,
                               intent_hash, request_hash):
        """One dispatch recheck, never an exception for unrelated ordinary reads.

        Reuse the complete locked immutable inventory verified immediately
        before Prepared. Under the SAME owned busy head, freshly verify SQL
        frontier/intents, signatures, admission, delegation and target health.
        No fourth full inventory scan or increased AF2 allowance is introduced.
        """
        from .verification import verify

        context = self._owner(assertion, subject, request_uuid, reference)
        require(self.provider.inflight and context.prepared_proof is not None
                and not context.rechecking and not context.owner_rechecked
                and intent_hash == context.prepared.intent_hash
                and request_hash == context.prepared.request_hash,
                503, "provider-fenced")
        context.rechecking = True
        session, budget = context.session, context.budget
        try:
            binding_hash, binding = self.runtime.current_binding(budget)
            require(binding_hash == context.binding_hash, 503, "provider-fenced")
            binding.admit(subject, context.intent.operation, context.intent.target)
            context.human.recheck(budget)
            self.provider.root.check()
            head, etag = await session.head_blobs.head()
            require(head == context.head and etag == context.etag
                    and head.phase == "busy" and head.busy_operation_id == UUID(request_uuid),
                    503, "provider-fenced")
            snapshot = await session.sql.snapshot()
            require(snapshot == context.prepared_proof.snapshot, 503, "provider-fenced")
            materials = await self.runtime.verify_inventory(
                session, budget, context.prepared_proof.checkpoints, snapshot)
            checked = verify(
                self.provider.root, head, context.prepared_proof.checkpoints, snapshot,
                owner=UUID(request_uuid), genesis_pin=self.provider.genesis_pin, ontology=materials)
            require(checked.checkpoint == context.prepared_checkpoint, 503, "provider-fenced")
            await self.runtime.target_verifier.current(
                subject=subject, operation=context.intent.operation, target=context.intent.target,
                binding=binding, binding_reference=binding_hash, witness_human=context.human, budget=budget)
            again, again_etag = await session.head_blobs.head()
            require(again == context.head and again_etag == context.etag, 503, "provider-fenced")
            context.human.recheck(budget)
            active_hash, active = self.runtime.current_binding(budget)
            require(active_hash == context.binding_hash, 503, "provider-fenced")
            active.admit(subject, context.intent.operation, context.intent.target)
            context.owner_rechecked = True
            return context.prepared.reference
        except BaseException:
            self.provider.quarantined = True
            await self._dispose(session, budget)
            raise
        finally:
            context.rechecking = False

    async def finish(self, *, assertion, subject, request_uuid, reference,
                     abort=False, worker_reference=None, on_release=None):
        context = self._owner(assertion, subject, request_uuid, reference)
        require(context.owner_rechecked and not context.rechecking, 503, "provider-fenced")
        session, budget = context.session, context.budget
        try:
            if abort:
                raw = await self.runtime.abort_verifier.verify(
                    prepared=context.prepared, intent=context.intent,
                    worker_reference=worker_reference, witness_human=context.human, budget=budget)
            else:
                proof = await self.runtime.target_verifier.verify(
                    prepared=context.prepared, intent=context.intent,
                    retained_objects=session.blobs.ontology_objects,
                    witness_human=context.human, budget=budget)
                raw = managed_canonical({
                    "format": "af2-ontology-target-proof-1",
                    "receipt_base64": base64.b64encode(proof.receipt_bytes).decode("ascii"),
                    "content_base64": [base64.b64encode(b).decode("ascii") for b in proof.content_bytes],
                    "serialization_reference": proof.serialization_reference,
                }, 8388608)
                self.runtime.target_verifier.verify_retained(
                    raw=raw, prepared=context.prepared, intent=context.intent,
                    retained_objects=session.blobs.ontology_objects)
            name = object_name(self.provider.root, request_uuid, "outcome")
            version = await session.blobs.create_ontology_object(name, raw)
            outcome = {
                "reference": name, "version": version,
                "sha256": hashlib.sha256(raw).hexdigest(), "length": len(raw),
            }
            event = build_ontology_event(
                self.provider.root, context.human, context.intent, context.binding_hash,
                context.prepared_checkpoint.event.after,
                context.prepared_checkpoint.event.after_policy, budget.check(),
                prepared=context.prepared_checkpoint, outcome=outcome, aborted=abort)
            await session.sql.append_ontology(event, closure_bytes=raw if abort else None)
            checkpoint = await checkpoint_event(
                self.provider.root, session, event, context.prepared_checkpoint)
            head = head_for(self.provider.root, checkpoint, UUID(request_uuid))
            etag = await session.head_blobs.cas(head, context.etag)
            checked, checked_etag = await self.provider.proof(
                session, budget, head, owner=UUID(request_uuid))
            require(checked_etag == etag and checked.checkpoint == checkpoint)
            context.human.recheck(budget)
            self.runtime.current_binding(budget)[1].admit(subject, context.intent.operation,
                                                         context.intent.target)
            result = self._status(context.intent, checkpoint, session.blobs.ontology_objects)
            await session.cleanup()
            context.human.recheck(budget)
            await session.head_blobs.cas(
                head.model_copy(update={"phase": "idle", "busy_operation_id": None}), etag)
            if on_release is not None:
                on_release()
            await session.close_head()
            context.human.recheck(budget)
            self.pending = None
            self.provider.inflight = False
            return result
        except BaseException:
            self.provider.quarantined = True
            await self._dispose(session, budget)
            raise

    def _status(self, intent, checkpoint, objects):
        if checkpoint.event.phase == "prepare":
            return RequestStatus(request_uuid=intent.request_uuid, operation=intent.operation,
                                 status="pending", result=None,
                                 authority_reference=checkpoint.checkpoint_hash)
        result = None
        if checkpoint.event.phase == "commit":
            name = object_name(self.provider.root, intent.request_uuid, "outcome")
            proof = managed_decode(objects[name][0], 8388608)
            receipt = managed_decode(base64.b64decode(proof["receipt_base64"], validate=True))
            saved = receipt["saved_result"]
            result = {"submission_hash": receipt["submission_hash"], "saved_result": saved}
            result.update({k: saved[k] for k in ("catalog_id", "catalog_version", "revision")
                           if k in saved})
        return RequestStatus(
            request_uuid=intent.request_uuid, operation=intent.operation,
            status="aborted" if checkpoint.event.phase == "abort" else "committed",
            result=result, authority_reference=checkpoint.checkpoint_hash)

    async def inspect(self, *, assertion, subject, request_uuid,
                      expected_operation=None, expected_target=None):
        self._ready(status=True)
        budget = Budget(self.provider.root, self.provider.clock, self.provider.gate)
        human = self._identity(assertion, subject, budget)
        session = self._session(budget, human)
        try:
            await session.open()
            # Resolve privately before using the pending-owner exception.
            intents = await session.sql.ontology_intents(
                self.runtime.current_binding(budget)[1].journal_extension_schema_fingerprint)
            row = next((r for r in intents if r["operation_id"] == request_uuid), None)
            require(row is not None and row["tenant_id"] == subject.tenant_id
                    and row["oid"] == subject.oid, 404, "operation-not-found")
            intent = MutationIntent.model_validate_json(row["intent_bytes"])
            binding_hash, binding = self.runtime.current_binding(budget)
            try:
                binding.admit(subject, intent.operation, intent.target)
            except Failure as error:
                if error.status == 403:
                    raise Failure(404, "operation-not-found") from None
                raise
            require((expected_operation is None or expected_operation == intent.operation)
                    and (expected_target is None or expected_target == intent.target),
                    404, "operation-not-found")
            await self.runtime.target_verifier.current(
                subject=subject, operation=intent.operation, target=intent.target,
                binding=binding, binding_reference=binding_hash, witness_human=human, budget=budget)
            head, etag = await session.head_blobs.head()
            owner = UUID(request_uuid) if head is not None and head.phase == "busy" else None
            if owner is not None:
                require(head.busy_operation_id == owner, 503, "provider-fenced")
            proof, checked_etag = await self.provider.proof(session, budget, head, owner=owner)
            require(checked_etag == etag)
            matching = [c for c in proof.checkpoints if str(c.event.operation_id) == request_uuid]
            require(bool(matching), 404, "operation-not-found")
            result = self._status(intent, matching[-1], session.blobs.ontology_objects)
            human.recheck(budget)
            return result
        finally:
            await self._dispose(session, budget)


@dataclass(frozen=True)
class OntologySqlArtifact:
    sha256: str
    batches: tuple[str, ...]


def ontology_sql_artifact(*, approved_sql_sha256: str) -> OntologySqlArtifact:
    """Pure fixed additive migration batches; no connection/grants/execution."""
    from pathlib import Path

    raw = Path(__file__).with_suffix(".sql").read_bytes()
    require(0 < len(raw) <= 1048576 and hashlib.sha256(raw).hexdigest() == approved_sql_sha256,
            403, "ontology-sql-artifact-unapproved")
    batches = tuple(part.strip() for part in re.split(
        r"(?m)^[ \t]*GO[ \t]*\r?$", raw.decode("utf-8")) if part.strip())
    require(len(batches) == 7, 422, "ontology-sql-artifact-invalid")
    return OntologySqlArtifact(sha256=approved_sql_sha256, batches=batches)
