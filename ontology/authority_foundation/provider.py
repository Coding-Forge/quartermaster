"""Serialized administrative coordinator; no ontology-facing authority interface."""

import asyncio
from dataclasses import dataclass
from uuid import uuid4

from .config import Budget
from .contracts import (
    CheckBody, Checkpoint, Event, Failure, Frontier, GenesisBody, Head, PolicyBody,
    ProviderResult, Receipt, ReceiptView, State, canonical, checkpoint_unsigned,
    checkpoint_domain, digest, document, event_hash, parse, require,
)
from .transports import Session, authenticate
from .verification import admitted, approvals, intent_for, receipt_result, verify


@dataclass(frozen=True)
class ConfirmedAbort:
    """Only SQL's completed rollback/closure response may construct this evidence."""

    reference: str
    sha256: str


def empty_state(root):
    return State(
        frontier=Frontier(provider_epoch=root.epoch, sequence=0, event_hash=None,
                          policy_version=0, policy_hash=None),
        target_root_hash=root.target_root_hash, mutation_count=0,
        pending_operation_id=None, fenced_mode="established",
    )


def build_event(root, human, body, before, old_policy, new_policy, phase, now,
                *, prepare=None, closure=None):
    sequence = before.frontier.sequence + 1
    terminal = phase != "prepare"
    operation_id = body.request_id
    policy = old_policy if phase in ("prepare", "abort") else new_policy
    request_hash = digest("request", body)
    if prepare:
        intent = None
        intent_hash = prepare.event.intent_hash
    else:
        signed = intent_for(root, human, body,
                            "provider-genesis" if phase == "genesis" else "provider-policy-change",
                            "/genesis" if phase == "genesis" else "/policy-changes")
        intent = {"signed_intent": signed, "request": document(body)}
        canonical(intent, 32768)
        intent_hash = digest("intent", signed)
    after = State(
        frontier=Frontier(provider_epoch=root.epoch, sequence=sequence, event_hash="0" * 64,
                          policy_version=policy.version, policy_hash=digest("policy", policy)),
        target_root_hash=root.target_root_hash,
        mutation_count=before.mutation_count + (1 if phase in ("genesis", "prepare") else 0),
        pending_operation_id=None if terminal else operation_id,
        fenced_mode="established" if terminal else "pending",
    )
    receipt = None
    if terminal:
        outcome = "aborted" if phase == "abort" else "committed"
        result = receipt_result(operation_id, request_hash, after, outcome)
        result["frontier"]["event_hash"] = None
        receipt = Receipt(request_id=operation_id, tenant_id=human.tenant_id, oid=human.oid,
                          request_hash=request_hash, terminal_outcome=outcome,
                          terminal_event_sequence=sequence, result=result,
                          result_hash=digest("receipt", result))
    event = Event(
        sequence=sequence, event_id=uuid4(), operation_id=operation_id, phase=phase,
        provider_epoch=root.epoch, root_hash=root.manifest_hash,
        actor_tenant_id=human.tenant_id, actor_oid=human.oid, request_hash=request_hash,
        intent_hash=intent_hash, recorded_utc=now, prior_event_hash=before.frontier.event_hash,
        before=before, after=after, before_policy=old_policy, after_policy=policy,
        intent=intent, prepare_sequence=prepare.event.sequence if prepare else None,
        prepare_checkpoint_hash=prepare.checkpoint_hash if prepare else None,
        closure_evidence=({"reference": closure.reference, "sha256": closure.sha256,
                           "policy_not_applied": True} if closure else None),
        receipt=receipt, event_hash="0" * 64,
    )
    hashed = event_hash(event)
    after = after.model_copy(update={"frontier": after.frontier.model_copy(update={"event_hash": hashed})})
    event = event.model_copy(update={"event_hash": hashed, "after": after})
    canonical(event, 49152)
    return event


async def checkpoint_event(root, session, event, prior):
    unsigned = {
        "format": "authority-foundation-json-1", "event": document(event),
        "previous_checkpoint_hash": prior.checkpoint_hash if prior else None,
        "pending_operation_id": str(event.after.pending_operation_id) if event.after.pending_operation_id else None,
        "acknowledged_terminal_sequence": (
            event.sequence if event.phase != "prepare" else prior.acknowledged_terminal_sequence
        ),
        "frontier": document(event.after.frontier),
        "mutation_count": event.after.mutation_count,
        "target_root_hash": root.target_root_hash, "root_hash": root.manifest_hash,
        "signing_key_version_ref": root.signing_key.reference,
    }
    # Enforce the full signed checkpoint bound BEFORE invoking a signing effect.
    placeholder = {**unsigned, "checkpoint_hash": "0" * 64, "signature": "A" * 512}
    canonical(placeholder, 65536)
    value = {**unsigned, "checkpoint_hash": digest(checkpoint_domain(unsigned), unsigned)}
    signature = await session.signer.sign(value)
    checkpoint = parse(Checkpoint, {**value, "signature": signature})
    await session.blobs.create(checkpoint)
    return checkpoint


def head_for(root, checkpoint, operation_id, *, mutation_count=None):
    return Head(
        frontier=checkpoint.frontier, checkpoint_hash=checkpoint.checkpoint_hash,
        mutation_count=checkpoint.mutation_count if mutation_count is None else mutation_count,
        pending_operation_id=checkpoint.pending_operation_id,
        acknowledged_terminal_sequence=checkpoint.acknowledged_terminal_sequence,
        target_root_hash=root.target_root_hash, root_hash=root.manifest_hash,
        phase="busy", busy_operation_id=operation_id,
    )


class Provider:
    def __init__(self, *, root, clock, startup_gate, audit, mode="established",
                 session_factory=Session, authenticator=authenticate, ontology=None):
        require(mode in ("genesis", "established"), 422, "invalid-deployment-mode")
        self.root, self.clock, self.gate, self.mode = root, clock, startup_gate, mode
        self.audit = audit
        self.session_factory, self.authenticator = session_factory, authenticator
        self.quarantined = False
        self.inflight = False
        self.active = False
        self.genesis_pin = root.retained_genesis_checkpoint_hash
        self.ontology = ontology

    def start(self):
        require(not self.active, 503, "operational-quarantine")
        self.root.check()
        require(self.mode == "genesis" or self.genesis_pin is not None,
                503, "root-custody-unavailable")
        self.gate.claim(self.root)
        self.active = True

    def stop(self):
        self.active = False
        self.quarantined = True

    async def proof(self, session, budget, head, *, owner=None, empty=False):
        budget.scan()
        checkpoints = await session.blobs.inventory()
        snapshot = await session.sql.snapshot()
        ontology = None
        if self.ontology is not None:
            ontology = await self.ontology.verify_inventory(session, budget, checkpoints, snapshot)
        proof = verify(self.root, head, checkpoints, snapshot, owner=owner,
                       genesis_pin=self.genesis_pin, allow_empty=empty, ontology=ontology)
        again, etag = await session.head_blobs.head()
        require(again == head, 502, "head-changed-during-proof")
        return proof, etag

    def current(self, budget, human, proof, action, receipt_id=None):
        human.recheck(budget)
        self.root.check()
        admitted(self.root, proof.policy, human, action)
        if receipt_id is not None:
            receipt = next((r for r in proof.snapshot.receipts if r.request_id == receipt_id), None)
            require(receipt is not None, 404, "operation-not-found")
            require(receipt.tenant_id == human.tenant_id and receipt.oid == human.oid,
                    404, "operation-not-found")
            return receipt

    async def execute(self, *, kind, body, assertion, correlation_id, epoch=None,
                      session_factory=None, started=None, on_barrier_release=None):
        # This synchronous check/set precedes any await: no queue, even for
        # malformed/auth-rejected requests admitted by the outer HTTP boundary.
        require(self.active and not self.quarantined, 503, "operational-quarantine")
        require(not self.inflight, 429, "single-inflight")
        self.inflight = True
        budget = Budget(self.root, self.clock, self.gate)
        if started is not None:
            budget.started = started
        session, reserved, released = None, False, False
        cleanup_attempted = head_close_attempted = False
        mutating = kind in ("genesis", "policy")
        op = body.request_id if kind != "receipt" else body
        try:
            async with asyncio.timeout(60):
                budget.check()
                human = self.authenticator(self.root, budget, assertion)
                session = (session_factory or self.session_factory)(self.root, budget, human)
                await session.open()
                if kind == "genesis":
                    require(self.mode == "genesis", 409, "genesis-exists")
                    require(body.provider_epoch == self.root.epoch
                            and body.expected_root_manifest_hash == self.root.manifest_hash
                            and body.initial_policy == self.root.initial_policy
                            and body.initial_policy.version == 1
                            and body.approved_operating_start == self.root.manifest["approved_operating_start"]
                            and body.approved_operating_end == self.root.manifest["approved_operating_end"]
                            and body.retention_approval_ref == self.root.retention_approval_ref,
                            409, "root-conflict")
                    admitted(self.root, self.root.initial_policy, human, "provider-policy-change")
                    intent = intent_for(self.root, human, body, "provider-genesis", "/genesis")
                    approvals(self.root, self.root.initial_policy, human, body, intent)
                    head, initial_etag = await session.head_blobs.head()
                    _, etag = await self.proof(session, budget, head, empty=True)
                    require(initial_etag == etag)
                    budget.check(reserve=True)
                    head = Head(frontier=empty_state(self.root).frontier, checkpoint_hash=None,
                                mutation_count=1, pending_operation_id=None,
                                acknowledged_terminal_sequence=0, target_root_hash=self.root.target_root_hash,
                                root_hash=self.root.manifest_hash, phase="busy", busy_operation_id=op)
                    # Mark possible effect BEFORE the exchange (lost reply is not absence).
                    reserved = budget.reserved = True
                    etag = await session.head_blobs.cas(head, None)
                    # Genesis absence must still hold under the new barrier.
                    budget.scan()
                    inventory = await session.blobs.inventory()
                    snapshot = await session.sql.snapshot()
                    verify(self.root, None, inventory, snapshot, allow_empty=True)
                    observed, check_etag = await session.head_blobs.head()
                    require(observed == head and check_etag == etag)
                    event = build_event(self.root, human, body, empty_state(self.root), None,
                                        body.initial_policy, "genesis", budget.check())
                    await session.sql.append(event)
                    checkpoint = await checkpoint_event(self.root, session, event, None)
                    # Independent retained custody is fallible and completes while busy.
                    require(await self.gate.retain_genesis(canonical(checkpoint)),
                            503, "root-custody-unavailable")
                    self.genesis_pin = checkpoint.checkpoint_hash
                    head = head_for(self.root, checkpoint, op)
                    etag = await session.head_blobs.cas(head, etag)
                    action = "provider-policy-change"
                else:
                    require(self.mode == "established", 503, "provider-not-established")
                    if kind == "receipt":
                        require(epoch == self.root.epoch, 409, "epoch-conflict")
                        action = "provider-receipt-inspect"
                    else:
                        require(body.expected_frontier.provider_epoch == self.root.epoch,
                                409, "epoch-conflict")
                        action = "provider-policy-change" if kind == "policy" else "provider-check"
                    head, etag = await session.head_blobs.head()
                    require(head is not None and head.phase == "idle", 503, "provider-fenced")
                    proof, verified_etag = await self.proof(session, budget, head)
                    require(etag == verified_etag)
                    self.current(budget, human, proof, action, op if kind == "receipt" else None)
                    if kind != "receipt":
                        require(body.expected_frontier == proof.state.frontier, 409, "frontier-conflict")
                    if kind == "policy":
                        require(all(e.operation_id != op for e in proof.snapshot.events),
                                409, "request-id-conflict")
                        require(proof.state.mutation_count < 32 and proof.state.frontier.sequence <= 126
                                and proof.policy.version < 16, 413, "mutation-capacity")
                        require(body.policy.version == proof.policy.version + 1
                                and body.policy.prospective_target_root_hash == self.root.target_root_hash
                                and all(s.tenant_id == self.root.tenant_id
                                        and (s.roles != ["journal-operator"]
                                             or s.oid in self.root.preliminary_operator_oids)
                                        for s in body.policy.subjects),
                                422, "invalid-policy")
                        intent = intent_for(self.root, human, body, action, "/policy-changes")
                        approvals(self.root, proof.policy, human, body, intent)
                    budget.check(reserve=True)
                    head = head.model_copy(update={
                        "phase": "busy", "busy_operation_id": op,
                        "mutation_count": head.mutation_count + (1 if kind == "policy" else 0),
                    })
                    reserved = budget.reserved = True
                    etag = await session.head_blobs.cas(head, etag)
                    proof, verified_etag = await self.proof(session, budget, head, owner=op)
                    require(etag == verified_etag)
                    self.current(budget, human, proof, action, op if kind == "receipt" else None)
                    if kind == "policy":
                        approvals(self.root, proof.policy, human, body, intent)
                        event = build_event(self.root, human, body, proof.state, proof.policy,
                                            body.policy, "prepare", budget.check())
                        await session.sql.append(event)
                        prepared = await checkpoint_event(self.root, session, event, proof.checkpoint)
                        head = head_for(self.root, prepared, op)
                        etag = await session.head_blobs.cas(head, etag)
                        human.recheck(budget)
                        terminal = build_event(self.root, human, body, event.after, proof.policy,
                                               body.policy, "commit", budget.check(), prepare=prepared)
                        closure = await session.sql.append(terminal)
                        if isinstance(closure, ConfirmedAbort):
                            # The failed effect transaction has positively closed.
                            # The abort itself is a NEW atomic terminal SQL append.
                            closed = await session.sql.snapshot()
                            require(closed.state == event.after
                                    and closed.events == [*proof.snapshot.events, event]
                                    and closed.policies == proof.snapshot.policies
                                    and closed.receipts == proof.snapshot.receipts)
                            terminal = build_event(
                                self.root, human, body, event.after, proof.policy, body.policy,
                                "abort", budget.check(), prepare=prepared, closure=closure,
                            )
                            await session.sql.append(terminal)
                        checkpoint = await checkpoint_event(self.root, session, terminal, prepared)
                        head = head_for(self.root, checkpoint, op)
                        etag = await session.head_blobs.cas(head, etag)
                # Third and final full scan; use ACTUAL terminal policy, including
                # self-revocation. No old-policy fallback on a disclosure denial.
                proof, final_etag = await self.proof(session, budget, head, owner=op)
                require(final_etag == etag)
                disclosure_denied = False
                try:
                    receipt = self.current(budget, human, proof, action, op if kind == "receipt" else None)
                except Failure as error:
                    if kind == "policy" and error.status == 403:
                        disclosure_denied = True
                    else:
                        raise
                if kind == "receipt":
                    checkpoint = proof.checkpoints[receipt.terminal_event_sequence - 1]
                    result = ReceiptView(
                        request_id=op, request_hash=receipt.request_hash,
                        frontier=proof.state.frontier, outcome=receipt.terminal_outcome,
                        terminal_event_sequence=receipt.terminal_event_sequence,
                        checkpoint_hash=checkpoint.checkpoint_hash, correlation_id=correlation_id,
                    )
                else:
                    outcome = ("observed" if kind == "check"
                               else "aborted" if proof.checkpoint.event.phase == "abort" else "committed")
                    result = ProviderResult(request_id=op, frontier=proof.state.frontier,
                                            checkpoint_hash=proof.checkpoint.checkpoint_hash,
                                            outcome=outcome, correlation_id=correlation_id)
                canonical(result, 131072)
                budget.check()
                await self.audit({
                    "correlation_id": str(correlation_id), "operation_id": str(op),
                    "stage": "terminal-verified", "result": "withheld" if disclosure_denied else result.outcome,
                    "events": len(proof.snapshot.events),
                })
                cleanup_attempted = True
                await session.cleanup()
                human.recheck(budget)
                if not disclosure_denied:
                    admitted(self.root, proof.policy, human, action)
                budget.check()
                idle = head.model_copy(update={"phase": "idle", "busy_operation_id": None})
                # Uncertain release OR subsequent transport closure is operational
                # quarantine; an idle head is never an automatic reopening signal.
                await session.head_blobs.cas(idle, etag)
                if on_barrier_release is not None:
                    # Report the actual barrier exchange independently of the
                    # eventual HTTP status (self-revocation returns 403).
                    on_barrier_release()
                head_close_attempted = True
                await session.close_head()
                human.recheck(budget)
                released = True
                if kind == "genesis":
                    self.mode = "established"
                if disclosure_denied:
                    raise Failure(403, "current-admission-denied", "unknown")
                return result
        except BaseException as error:
            if ((reserved and not released)
                    or budget.native_closure_uncertain
                    or (session is not None and getattr(session, "native_closure_uncertain", False))):
                self.quarantined = True
            # Best-effort bounded resource disposal NEVER releases the head.
            if session is not None and not released:
                try:
                    async with asyncio.timeout(budget.remaining()):
                        if not cleanup_attempted:
                            cleanup_attempted = True
                            await session.cleanup()
                        if not head_close_attempted:
                            head_close_attempted = True
                            await session.close_head()
                except BaseException:
                    self.quarantined = True
            if isinstance(error, asyncio.CancelledError):
                raise
            outcome = ("unknown" if reserved and mutating else
                       "not-applied" if mutating else "not-applicable")
            if isinstance(error, Failure):
                if error.outcome is None:
                    error.outcome = outcome
                raise
            if isinstance(error, TimeoutError):
                raise Failure(504, "deadline", outcome) from None
            self.quarantined = True
            raise Failure(503, "provider-unavailable", outcome) from None
        finally:
            self.inflight = False
