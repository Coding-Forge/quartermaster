"""Exhaustive independent history/projection checks; no longest-chain adoption."""

from dataclasses import dataclass
from uuid import UUID

from .contracts import (
    ACTIONS, PREFIX, Checkpoint, Event, Failure, OntologyEvent, Policy, Snapshot, canonical,
    checkpoint_domain,
    checkpoint_unsigned, digest, document, event_hash, parse, require, signing_bytes,
)


def admitted(root, policy, human, action):
    require(action in ACTIONS and policy.prospective_target_root_hash == root.target_root_hash
            and any(s.tenant_id == human.tenant_id and s.oid == human.oid
                    and s.roles == ["journal-operator"] for s in policy.subjects),
            403, "current-admission-denied")


def intent_for(root, human, body, action, path):
    return {
        "body": {k: v for k, v in document(body).items() if k != "approvals"},
        "initiating_tenant_id": str(human.tenant_id), "initiating_oid": str(human.oid),
        "action": action, "path": PREFIX + path, "root_hash": root.manifest_hash,
    }


def approvals(root, policy, human, body, intent):
    """Verify role binding, distinct custody and exact intent using retained keys."""
    signature_hash = digest("intent", intent)
    require({a.role for a in body.approvals} == {"security-approver", "records-approver"},
            403, "approval-denied")
    identities = [(a.approver_tenant_id, a.approver_oid) for a in body.approvals]
    require(len(set(identities)) == 2 and (human.tenant_id, human.oid) not in identities,
            403, "approval-denied")
    for approval in body.approvals:
        key = root.approval_keys[approval.role]
        require(approval.approval_key_version_ref == key.reference
                and approval.signed_intent_hash == signature_hash
                and any(s.tenant_id == approval.approver_tenant_id
                        and s.oid == approval.approver_oid and s.roles == [approval.role]
                        for s in policy.subjects), 403, "approval-denied")
        # Approvals sign the domain-separated full canonical intent, not a label
        # or file digest. signed_intent_hash is a separately checked convenience.
        key.verify(approval.signature, signing_bytes("approvals", intent))
    canonical(intent, 32768)
    return signature_hash


def receipt_result(operation_id, request_hash, state, outcome):
    return {
        "request_id": str(operation_id), "request_hash": request_hash,
        "frontier": document(state.frontier), "outcome": outcome,
        "ontology_state": "uninitialized-and-fenced",
    }


@dataclass(frozen=True)
class Proof:
    snapshot: Snapshot
    checkpoints: list[Checkpoint]

    @property
    def policy(self):
        return self.snapshot.policies[-1]

    @property
    def state(self):
        return self.snapshot.state

    @property
    def checkpoint(self):
        return self.checkpoints[-1]


def _verify(root, head, checkpoints, snapshot, *, owner=None, genesis_pin=None, allow_empty=False,
            ontology=None):
    """Compare every byte, event, receipt, policy and projected frontier.

    No SQL-ahead/head-ahead/immutable-ahead discrepancy is repaired here. A
    reservation may differ ONLY in phase/owner and a single consumed allowance.
    """
    if allow_empty:
        require(head is None and not checkpoints and snapshot.state is None
                and not snapshot.events and not snapshot.policies and not snapshot.receipts,
                409, "genesis-exists")
        return None
    require(head is not None and snapshot.state is not None and checkpoints)
    require(len(checkpoints) == len(snapshot.events) <= 128)
    require(head.root_hash == root.manifest_hash
            and head.target_root_hash == root.target_root_hash
            and head.frontier.provider_epoch == root.epoch)
    if owner is None:
        require(head.phase == "idle" and head.busy_operation_id is None
                and head.pending_operation_id is None, 503, "provider-fenced")
    else:
        require(head.phase == "busy" and head.busy_operation_id == owner,
                503, "provider-fenced")
    expected_policies, expected_receipts = [], []
    seen_events, operations = set(), {}
    prior = None
    terminal_sequence = 0
    pending = None
    for index, (checkpoint, sql_event) in enumerate(zip(checkpoints, snapshot.events), 1):
        event = checkpoint.event
        canonical(event, 49152)
        canonical(checkpoint, 65536)
        require(event == sql_event and event.sequence == index
                and event.event_id not in seen_events and event.provider_epoch == root.epoch
                and event.root_hash == root.manifest_hash)
        seen_events.add(event.event_id)
        require(event.event_hash == event_hash(event))
        require(checkpoint.root_hash == root.manifest_hash
                and checkpoint.target_root_hash == root.target_root_hash
                and checkpoint.signing_key_version_ref == root.signing_key.reference
                and checkpoint.checkpoint_hash == digest(checkpoint_domain(checkpoint),
                                                        checkpoint_unsigned(checkpoint)))
        root.signing_key.verify(checkpoint.signature, signing_bytes(checkpoint_domain(checkpoint), {
            **checkpoint_unsigned(checkpoint), "checkpoint_hash": checkpoint.checkpoint_hash,
        }))
        require(checkpoint.previous_checkpoint_hash == (prior.checkpoint_hash if prior else None)
                and event.prior_event_hash == (prior.event.event_hash if prior else None))
        if prior:
            require(event.before == prior.event.after
                    and event.before_policy == prior.event.after_policy)
        else:
            pin = genesis_pin or root.retained_genesis_checkpoint_hash
            require(pin is not None and checkpoint.checkpoint_hash == pin,
                    503, "root-custody-unavailable")
            require(event.phase == "genesis" and event.before.frontier.sequence == 0
                    and event.before.frontier.provider_epoch == root.epoch
                    and event.before.mutation_count == 0
                    and event.before.pending_operation_id is None
                    and event.before.target_root_hash == root.target_root_hash
                    and event.before_policy is None
                    and event.after_policy == root.initial_policy)
        after = event.after
        require(after.frontier.provider_epoch == root.epoch
                and after.frontier.sequence == index and after.frontier.event_hash == event.event_hash
                and after.target_root_hash == root.target_root_hash
                and after.frontier.policy_version == event.after_policy.version
                and after.frontier.policy_hash == digest("policy", event.after_policy)
                and all(s.tenant_id == root.tenant_id
                        and (s.roles != ["journal-operator"] or s.oid in root.preliminary_operator_oids)
                        for s in event.after_policy.subjects))
        require(event.actor_tenant_id == root.tenant_id
                and event.recorded_utc.tzinfo is not None
                and root.start <= event.recorded_utc < root.end)
        if isinstance(event, OntologyEvent):
            require(ontology is not None, 503, "ontology-extension-unqualified")
            ontology.verify_event(event, checkpoint, pending)
            require(prior is not None and event.after_policy == event.before_policy)
            if event.phase == "prepare":
                require(pending is None and event.operation_id not in operations
                        and event.prepare_sequence is None and event.prepare_checkpoint_hash is None
                        and event.closure_evidence is None and event.receipt is None
                        and after.mutation_count == event.before.mutation_count + 1 <= 32)
                operations[event.operation_id] = checkpoint
                pending = checkpoint
            else:
                require(pending is not None and isinstance(pending.event, OntologyEvent)
                        and pending.event.operation_id == event.operation_id
                        and event.actor_tenant_id == pending.event.actor_tenant_id
                        and event.actor_oid == pending.event.actor_oid
                        and event.request_hash == pending.event.request_hash
                        and event.intent_hash == pending.event.intent_hash
                        and event.prepare_sequence == pending.event.sequence
                        and event.prepare_checkpoint_hash == pending.checkpoint_hash
                        and event.intent is None
                        and after.mutation_count == event.before.mutation_count)
                pending = None
        elif event.phase in ("genesis", "prepare"):
            require(pending is None and event.operation_id not in operations
                    and event.intent is not None and event.prepare_sequence is None
                    and event.prepare_checkpoint_hash is None and event.closure_evidence is None)
            require(event.intent_hash == digest("intent", event.intent["signed_intent"])
                    and event.intent["signed_intent"]["root_hash"] == root.manifest_hash)
            # Reconstruct and revalidate every historical approval, actor and
            # request under the policy in force at that event.
            from .contracts import GenesisBody, PolicyBody
            from .transports import Human

            body_type = GenesisBody if event.phase == "genesis" else PolicyBody
            body = parse(body_type, event.intent["request"])
            historical = Human(event.actor_tenant_id, event.actor_oid, "", float("inf"))
            action, path = (("provider-genesis", "/genesis") if event.phase == "genesis"
                            else ("provider-policy-change", "/policy-changes"))
            intent = intent_for(root, historical, body, action, path)
            require(intent == event.intent["signed_intent"] and body.request_id == event.operation_id
                    and event.request_hash == digest("request", body))
            approvals(root, root.initial_policy if event.phase == "genesis" else event.before_policy,
                      historical, body, intent)
            admitted(root, root.initial_policy if event.phase == "genesis" else event.before_policy,
                     historical, "provider-policy-change")
            require(after.mutation_count == event.before.mutation_count + 1 <= 32)
            operations[event.operation_id] = checkpoint
            if event.phase == "genesis":
                require(index == 1 and body.initial_policy == root.initial_policy
                        and body.provider_epoch == root.epoch
                        and body.expected_root_manifest_hash == root.manifest_hash
                        and body.approved_operating_start == root.manifest["approved_operating_start"]
                        and body.approved_operating_end == root.manifest["approved_operating_end"]
                        and body.retention_approval_ref == root.retention_approval_ref)
                expected_policies.append(event.after_policy)
            else:
                require(body.expected_frontier == event.before.frontier
                        and body.policy.version == event.before_policy.version + 1
                        and body.policy.prospective_target_root_hash == root.target_root_hash
                        and all(s.tenant_id == root.tenant_id
                                and (s.roles != ["journal-operator"] or s.oid in root.preliminary_operator_oids)
                                for s in body.policy.subjects)
                        and event.after_policy == event.before_policy and event.receipt is None)
                pending = checkpoint
        else:
            require(pending is not None and event.operation_id == pending.event.operation_id
                    and event.actor_tenant_id == pending.event.actor_tenant_id
                    and event.actor_oid == pending.event.actor_oid
                    and event.intent is None
                    and event.intent_hash == pending.event.intent_hash
                    and event.request_hash == pending.event.request_hash
                    and event.prepare_sequence == pending.event.sequence
                    and event.prepare_checkpoint_hash == pending.checkpoint_hash
                    and after.mutation_count == event.before.mutation_count)
            require(not isinstance(pending.event, OntologyEvent))
            proposed = parse(Policy, pending.event.intent["request"]["policy"])
            if event.phase == "commit":
                require(event.after_policy == proposed and event.closure_evidence is None)
                expected_policies.append(proposed)
            else:
                require(event.after_policy == event.before_policy
                        and isinstance(event.closure_evidence, dict)
                        and set(event.closure_evidence) == {"reference", "sha256", "policy_not_applied"}
                        and event.closure_evidence["policy_not_applied"] is True)
                from .contracts import Hash, Id
                from pydantic import TypeAdapter

                TypeAdapter(Hash).validate_python(event.closure_evidence["sha256"])
                TypeAdapter(Id).validate_python(event.closure_evidence["reference"])
            pending = None
        terminal = event.phase in ("genesis", "commit", "abort")
        require(after.pending_operation_id == (None if terminal else event.operation_id)
                and after.fenced_mode == ("established" if terminal else "pending"))
        if terminal:
            terminal_sequence = index
            outcome = "aborted" if event.phase == "abort" else "committed"
            receipt = event.receipt
            result = (ontology.receipt_result(event, after, outcome)
                      if isinstance(event, OntologyEvent)
                      else receipt_result(event.operation_id, event.request_hash, after, outcome))
            # Result frontier excludes event_hash for the receipt/event self-hash.
            result["frontier"]["event_hash"] = None
            require(receipt is not None and receipt.request_id == event.operation_id
                    and receipt.tenant_id == event.actor_tenant_id and receipt.oid == event.actor_oid
                    and receipt.request_hash == event.request_hash
                    and receipt.terminal_outcome == outcome and receipt.terminal_event_sequence == index
                    and receipt.result == result and receipt.result_hash == digest("receipt", result))
            expected_receipts.append(receipt)
        require(checkpoint.frontier == after.frontier
                and checkpoint.mutation_count == after.mutation_count
                and checkpoint.pending_operation_id == after.pending_operation_id
                and checkpoint.acknowledged_terminal_sequence == terminal_sequence)
        prior = checkpoint
    require(pending is None or (
        ontology is not None and owner == pending.event.operation_id
        and isinstance(pending.event, OntologyEvent)
    ), 503, "provider-fenced")
    require(snapshot.policies == expected_policies and snapshot.receipts == expected_receipts
            and snapshot.state == checkpoints[-1].event.after)
    last = checkpoints[-1]
    require(head.frontier == last.frontier and head.checkpoint_hash == last.checkpoint_hash
            and head.pending_operation_id == last.pending_operation_id
            and head.acknowledged_terminal_sequence == last.acknowledged_terminal_sequence)
    # At under-barrier proof a new mutation has reserved its allowance, not yet
    # appended the prepare. No other head/SQL mismatch is tolerated.
    require(head.mutation_count == last.mutation_count
            or (owner is not None and owner not in operations
                and head.mutation_count == last.mutation_count + 1))
    require(owner is not None or head.mutation_count == last.mutation_count)
    return Proof(snapshot, checkpoints)


def verify(root, head, checkpoints, snapshot, *, owner=None, genesis_pin=None, allow_empty=False,
           ontology=None):
    """Stored invalid formats/signatures are integrity failures, not client errors."""
    try:
        return _verify(root, head, checkpoints, snapshot, owner=owner, genesis_pin=genesis_pin,
                       allow_empty=allow_empty, ontology=ontology)
    except Failure as error:
        if error.status in (400, 401, 403, 404, 413, 422):
            raise Failure(502, "integrity-mismatch") from None
        raise
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise Failure(502, "integrity-mismatch") from None
