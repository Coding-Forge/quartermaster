"""Operation-specific ADR 0006 adapter. No administrative-operation aliases.

The existing foundation does not implement these operations. There is deliberately
no default backend, qualification factory, credentials, provider-policy call,
mock permit or flag that can qualify one. Independent integration must provide
the operation binding and full currentness/prepare/outcome machinery.
"""

from dataclasses import dataclass
from typing import Protocol

from managed_canonical import canonical, digest, require
from managed_contracts import MutationIntent, Operation, RequestStatus, Subject


@dataclass(frozen=True)
class Prepared:
    reference: str
    intent_hash: str
    request_hash: str
    binding_reference: str


@dataclass(frozen=True)
class TargetProof:
    """Independently read target proof, not a worker's commit boolean."""

    receipt_bytes: bytes
    content_bytes: tuple[bytes, ...]
    serialization_reference: str


class OperationBackend(Protocol):
    """External independently qualified operation binding, not AF2 Provider.

    Lock order: witness barrier -> journal lock -> target StoreState lock.
    Preparation retains full immutable intent/capture bytes before target
    dispatch. verify_and_acknowledge independently reads target through the
    applicable human identity (hosted reads: certificate OBO), verifies exact
    request/intent/generation/change/content, journals and witnesses the outcome,
    performs cleanup/currentness checks and only then releases the barrier.
    Uncertainty retains the existing fence/quarantine. No timeout abort.
    """

    async def qualified_binding(self, operation: Operation, target: dict) -> str: ...
    async def current(self, subject: Subject, operation: str, target: dict) -> str: ...
    async def prepared_current(self, prepared: Prepared, intent: MutationIntent) -> str:
        """Recheck ONLY this live prepared owner under its retained barrier.

        Fresh admission/currentness is mandatory; ordinary current(), releasing
        the reservation or interpreting a reference as authorization is forbidden.
        """
        ...
    async def prepare(self, intent_bytes: bytes, request_hash: str,
                      binding_reference: str) -> Prepared: ...
    async def verify_and_acknowledge(self, prepared: Prepared,
                                     intent: MutationIntent) -> RequestStatus: ...
    async def inspect(self, subject: Subject, request_uuid: str,
                      operation: Operation, target: dict) -> RequestStatus | None: ...
    async def inspect_scoped(self, subject: Subject, request_uuid: str) -> RequestStatus | None:
        """Privately resolve target/operation, then enforce same initiating
        tenant/OID and CURRENT complete operation/catalog/source admission.
        No identifier/receipt discovery before that check; unknown/hidden = None.
        """
        ...
    async def confirm_abort(self, prepared: Prepared, intent: MutationIntent,
                            closure_proof: dict) -> RequestStatus:
        """Only after independently verifying qualified worker rollback/closure
        and no matching commit under the operation's serialization barrier.
        Append/witness a terminal abort; absent receipts alone do not suffice.
        Missing proof, failed cleanup or uncertain worker remains fenced.
        """
        ...


class OntologyAuthority:
    def __init__(self, backend: OperationBackend | None = None):
        self._backend = backend

    def backend(self) -> OperationBackend:
        require(self._backend is not None, "operation-binding-unqualified", 503)
        return self._backend

    async def current(self, subject: Subject, operation: str, target: dict) -> str:
        reference = await self.backend().current(subject, operation, target)
        require(type(reference) is str and bool(reference), "authority-unavailable", 503)
        return reference

    async def prepare(self, intent: MutationIntent) -> Prepared:
        backend = self.backend()
        binding = await backend.qualified_binding(intent.operation, intent.target)
        require(type(binding) is str and bool(binding), "operation-binding-unqualified", 503)
        policy = await self.current(intent.subject, intent.operation, intent.target)
        require(policy == intent.policy_reference, "selection-stale", 409)
        raw = canonical(intent.model_dump(mode="json"))
        prepared = await backend.prepare(raw, intent.request_hash(), binding)
        require(type(prepared) is Prepared and prepared.binding_reference == binding
                and prepared.request_hash == intent.request_hash()
                and prepared.intent_hash == digest("request", {"intent": intent.model_dump(mode="json")})
                and bool(prepared.reference), "authority-unavailable", 503)
        return prepared

    async def acknowledge(self, prepared: Prepared, intent: MutationIntent) -> RequestStatus:
        result = await self.backend().verify_and_acknowledge(prepared, intent)
        require(isinstance(result, RequestStatus) and result.status == "committed"
                and result.request_uuid == intent.request_uuid
                and result.operation == intent.operation
                and result.authority_reference is not None,
                "outcome-unknown", 503)
        await self.current(intent.subject, intent.operation, intent.target)
        return result

    async def prepared_current(self, prepared: Prepared, intent: MutationIntent) -> None:
        require(type(prepared) is Prepared and prepared.request_hash == intent.request_hash()
                and prepared.intent_hash == digest("request", {"intent": intent.model_dump(mode="json")}),
                "authority-unavailable", 503)
        reference = await self.backend().prepared_current(prepared, intent)
        require(reference == prepared.reference, "authority-unavailable", 503)

    async def inspect(self, subject: Subject, request_uuid: str,
                      operation: Operation, target: dict) -> RequestStatus | None:
        await self.current(subject, operation, target)
        result = await self.backend().inspect(subject, request_uuid, operation, target)
        if result is not None:
            require(result.request_uuid == request_uuid and result.operation == operation,
                    "integrity-mismatch", 503)
        await self.current(subject, operation, target)
        return result

    async def inspect_scoped(self, subject: Subject, request_uuid: str) -> RequestStatus | None:
        result = await self.backend().inspect_scoped(subject, request_uuid)
        require(result is None or result.request_uuid == request_uuid,
                "integrity-mismatch", 503)
        return result

    async def confirm_abort(self, prepared, intent, closure_proof):
        require(type(closure_proof) is dict and closure_proof.get("commit_dispatched") is False,
                "outcome-unknown", 503)
        result = await self.backend().confirm_abort(prepared, intent, closure_proof)
        require(result.request_uuid == intent.request_uuid and result.operation == intent.operation
                and result.status == "aborted" and result.authority_reference is not None,
                "outcome-unknown", 503)
        return result
