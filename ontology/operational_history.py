"""Pure I1 revision orchestration over explicitly injected synthetic transactions.

No repository implementation is supplied. In particular this is NOT an in-memory
storage engine, SQLite extension, SQL transaction proof or authority coordinator.
Repository and audit implementations must stage within the SAME transaction and
roll back clock, state and audit on precommit failure. Unknown commit stays unknown.
No automatic retries, request replay, execution tokens or authenticated claims.
"""

from contextlib import AbstractContextManager
from dataclasses import dataclass
import re
from typing import Protocol
from uuid import UUID

from operational_records import (
    MAX_INTEGER, OperationalError, OperationalValidator, canonical_bytes, change_hash,
    decode_json, digest, instant, qualified_identity, require,
)


_GAP_CODES = frozenset({
    "baseline-only", "overwritten-legacy-body", "missing-source-history",
    "retention-disposed", "redacted", "unsupported-format", "legacy-events-not-exposed",
})


def _uuid(value: str) -> None:
    try:
        require(type(value) is str and str(UUID(value)) == value)
    except (ValueError, AttributeError):
        raise OperationalError("validation-failed") from None


def _counter(value: int, minimum: int = 0) -> None:
    require(type(value) is int and minimum <= value <= MAX_INTEGER)


@dataclass(frozen=True)
class HistoryGap:
    """A claim about missing history, never synthetic replacement payload/events."""

    code: str
    from_revision: int | None = None
    to_revision: int | None = None

    def __post_init__(self) -> None:
        require(self.code in _GAP_CODES)
        for value in (self.from_revision, self.to_revision):
            if value is not None:
                _counter(value)
        require(self.from_revision is None or self.to_revision is None
                or self.from_revision <= self.to_revision)


@dataclass(frozen=True)
class HistoryState:
    """Immutable canonical committed bytes, not shared mutable document objects.

    committed_checkpoint may exceed this group's last change (other global
    writers). Baseline-only is intentional: checkpoint numbers before the first
    captured group are not reconstructed from that group's effective date.
    """

    store_generation: str
    committed_checkpoint: int = 0
    groups: tuple[bytes, ...] = ()
    history_completeness: str = "baseline-only"
    gaps: tuple[HistoryGap, ...] = (HistoryGap("baseline-only"),)

    def __post_init__(self) -> None:
        _uuid(self.store_generation)
        _counter(self.committed_checkpoint)
        require(type(self.groups) is tuple and len(self.groups) <= 64, "capacity-unavailable")
        require(all(type(group) is bytes for group in self.groups))
        require(self.history_completeness in {"complete", "partial", "baseline-only", "unavailable"})
        require(type(self.gaps) is tuple and len(self.gaps) <= 20
                and all(type(gap) is HistoryGap for gap in self.gaps))
        require((self.history_completeness == "complete") == (len(self.gaps) == 0))


@dataclass(frozen=True)
class RecordedStamp:
    """Trusted injected transactional clock output, NOT a source timestamp."""

    change_seq: int
    recorded_at: str

    def __post_init__(self) -> None:
        _counter(self.change_seq, 1)
        instant(self.recorded_at)


@dataclass(frozen=True)
class GroupCommand:
    """Full six-record replacement proposal (schema root WITHOUT ``change``).

    expected_revisions is a sorted tuple of (stable record UUID, expected head).
    Actor is trusted synthetic configuration, not request-authenticated identity.
    Creation still requires an explicit expected generation and all six zeros.
    """

    expected_store_generation: str
    expected_revisions: tuple[tuple[str, int], ...]
    request_id: str
    actor_ref: str
    reason: str
    proposal: bytes

    def __post_init__(self) -> None:
        _uuid(self.expected_store_generation)
        _uuid(self.request_id)
        require(type(self.actor_ref) is str and
                re.fullmatch(r"[a-z][a-z0-9-]{0,127}", self.actor_ref) is not None)
        require(type(self.reason) is str and 0 < len(self.reason) <= 2000 and bool(self.reason.strip()))
        require(type(self.expected_revisions) is tuple and len(self.expected_revisions) == 6)
        for pair in self.expected_revisions:
            require(type(pair) is tuple and len(pair) == 2)
            _uuid(pair[0])
            _counter(pair[1])
        require(tuple(sorted(self.expected_revisions)) == self.expected_revisions)
        require(len({uid for uid, _ in self.expected_revisions}) == 6)
        decode_json(self.proposal)


@dataclass(frozen=True)
class MutationResult:
    store_generation: str
    recorded_checkpoint: int
    request_id: str
    revisions: tuple[tuple[str, int], ...]
    change_hash: str
    mode: str = "proposed-synthetic-offline"
    inspection_only: bool = True


@dataclass(frozen=True)
class Inspection:
    """No executable authority. Payload is immutable canonical segment bytes."""

    availability: str
    record_uid: str
    record_revision: int | None
    segment_no: int | None
    segment: bytes | None
    recorded_checkpoint: int
    recorded_at: str | None
    history_completeness: str
    gaps: tuple[HistoryGap, ...]
    selected_dataset_uid: str | None = None
    inspection_only: bool = True


class GroupTransaction(Protocol):
    """All methods run under one repository-owned serialized transaction.

    snapshot locks/checks the current generation. allocate_stamp advances a
    rollbackable global committed clock; no clock allocation before preconditions.
    stage is a CAS against that snapshot and stages immutable replacement state.
    commit includes the staged audit, returns its change hash only after confirmed
    commit, and raises on failure/ambiguity. __exit__ must rollback if uncommitted;
    it must never suppress failures. This interface is not SQL qualification.
    """

    def snapshot(self) -> HistoryState: ...
    def allocate_stamp(self) -> RecordedStamp: ...
    def stage(self, state: HistoryState, committed_group: bytes) -> None: ...
    def commit(self) -> str: ...


class GroupRepository(Protocol):
    def transaction(self) -> AbstractContextManager[GroupTransaction]: ...


class GroupAudit(Protocol):
    def stage(self, transaction: GroupTransaction, committed_group: bytes) -> str:
        """Stage authoritative audit in transaction; return exact change_hash.

        A diagnostic logger or independently committed write does not implement
        this contract. The bytes include reconstructable old-revision links,
        full new content, actor/reason, generation, request and canonical hashes.
        No external authority journal is implemented or selected in I1.
        """
        ...


def request_hash(command: GroupCommand) -> str:
    return digest({
        "domain": "ontology-synthetic-group-request-v1",
        "operation": "append-direct-dependency-group",
        "expected_store_generation": command.expected_store_generation,
        "expected_revisions": [list(pair) for pair in command.expected_revisions],
        "request_id": command.request_id, "actor_ref": command.actor_ref,
        "reason": command.reason, "proposal_hash": digest(decode_json(command.proposal)),
    })


def _stable_fields(group: dict, record: dict) -> bytes:
    return canonical_bytes({
        "identity": decode_json(qualified_identity(group, record)),
        "contract_uid": record["contract_uid"], "release_uid": record["release_uid"],
    })


def _transition(previous: dict, current: dict) -> None:
    """Only same-release/source declarations and linked full-timeline corrections."""
    for field in ("group_uid", "release", "source", "contracts"):
        require(previous[field] == current[field], "contract-unsupported")
    require(previous["dataset"]["dataset_uid"] != current["dataset"]["dataset_uid"], "immutable-reference-conflict")
    prior = {item["record_uid"]: item for item in previous["records"]}
    require(set(prior) == {item["record_uid"] for item in current["records"]}, "identity-mismatch")
    for record in current["records"]:
        old = prior[record["record_uid"]]
        require(_stable_fields(previous, old) == _stable_fields(current, record), "identity-mismatch")
        require(record["revision"] == old["revision"] + 1 and
                record["prior_revision"] == old["revision"] and
                record["correction_of_revision"] == old["revision"], "revision-conflict")
    # Snapshot identity can stay fixed only if its entire manifest stays fixed.
    if previous["snapshot"]["snapshot_uid"] == current["snapshot"]["snapshot_uid"]:
        require(previous["snapshot"] == current["snapshot"], "immutable-reference-conflict")


def validate_history(state: HistoryState, validator: OperationalValidator) -> tuple[dict, ...]:
    """Validate retained bytes without repairing gaps, hashes or old revisions."""
    groups = []
    requests = set()
    datasets = set()
    snapshots = {}
    for encoded in state.groups:
        group = validator.validate(encoded)
        require(canonical_bytes(group) == encoded, "integrity-mismatch")
        change = group["change"]
        reconstructed = GroupCommand(
            change["store_generation"],
            tuple(sorted((record["record_uid"], record["revision"] - 1) for record in group["records"])),
            change["request_id"], change["actor_ref"], change["reason"],
            canonical_bytes({key: value for key, value in group.items() if key != "change"}),
        )
        require(change["request_hash"] == request_hash(reconstructed), "integrity-mismatch")
        require(change["store_generation"] == state.store_generation, "store-generation-conflict")
        require(change["change_seq"] <= state.committed_checkpoint, "checkpoint-conflict")
        require(change["request_id"] not in requests, "request-id-conflict")
        requests.add(change["request_id"])
        dataset_uid = group["dataset"]["dataset_uid"]
        require(dataset_uid not in datasets, "immutable-reference-conflict")
        datasets.add(dataset_uid)
        snapshot = group["snapshot"]
        snapshot_uid = snapshot["snapshot_uid"]
        if snapshot_uid in snapshots:
            require(snapshots[snapshot_uid] == snapshot, "immutable-reference-conflict")
        snapshots[snapshot_uid] = snapshot
        if groups:
            previous = groups[-1]
            require(change["change_seq"] > previous["change"]["change_seq"], "checkpoint-conflict")
            require(instant(change["recorded_at"]) >= instant(previous["change"]["recorded_at"]),
                    "recorded-time-conflict")
            require(change["previous_hash"] == previous["change"]["change_hash"], "integrity-mismatch")
            _transition(previous, group)
        else:
            require(change["previous_hash"] is None, "history-unavailable")
            require(all(record["revision"] == 1 for record in group["records"]), "history-unavailable")
        groups.append(group)
    return tuple(groups)


def apply_group(
    command: GroupCommand, *, validator: OperationalValidator,
    repository: GroupRepository, audit: GroupAudit,
) -> MutationResult:
    """Append one entire group, never partial success. No retry or replay.

    Generation/head checks precede clock allocation/audit/staging. Collaborator
    failures have unknown outcome unless that collaborator proves rollback; this
    library does not fabricate a receipt or claim distributed/SQL atomicity.
    """
    completed = False
    try:
        with repository.transaction() as transaction:
            state = transaction.snapshot()
            require(state.store_generation == command.expected_store_generation,
                    "store-generation-conflict")
            groups = validate_history(state, validator)
            require(state.history_completeness != "unavailable", "history-unavailable")
            require(len(groups) < 64, "capacity-unavailable")
            require(all(group["change"]["request_id"] != command.request_id for group in groups),
                    "request-id-conflict")
            expected = dict(command.expected_revisions)
            heads = {record["record_uid"]: record["revision"] for record in groups[-1]["records"]} if groups else {}
            proposal = decode_json(command.proposal)
            require("change" not in proposal)
            records = proposal.get("records")
            require(type(records) is list and len(records) == 6)
            require(all(type(record) is dict and type(record.get("record_uid")) is str for record in records))
            require({record["record_uid"] for record in records} == set(expected), "revision-conflict")
            require(set(heads) == set(expected) if groups else all(value == 0 for value in expected.values()),
                    "revision-conflict")
            require(all(expected[uid] == heads.get(uid, 0) for uid in expected), "revision-conflict")
            require(all(type(record.get("revision")) is int and
                        record["revision"] == expected[record["record_uid"]] + 1 for record in records),
                    "revision-conflict")
            stamp = transaction.allocate_stamp()
            require(stamp.change_seq > state.committed_checkpoint, "checkpoint-conflict")
            proposal["change"] = {
                "store_generation": state.store_generation, "change_seq": stamp.change_seq,
                "recorded_at": stamp.recorded_at, "request_id": command.request_id,
                "actor_ref": command.actor_ref, "reason": command.reason, "origin": "mock-import",
                "request_hash": request_hash(command),
                "previous_hash": groups[-1]["change"]["change_hash"] if groups else None,
            }
            proposal["change"]["change_hash"] = change_hash(proposal)
            committed = canonical_bytes(proposal)
            new_state = HistoryState(
                state.store_generation, stamp.change_seq, (*state.groups, committed),
                state.history_completeness, state.gaps,
            )
            validate_history(new_state, validator)
            try:
                acknowledgement = audit.stage(transaction, committed)
            except Exception:
                raise OperationalError("audit-unavailable") from None
            require(type(acknowledgement) is str and acknowledgement == proposal["change"]["change_hash"],
                    "audit-unavailable")
            transaction.stage(new_state, committed)
            require(transaction.commit() == acknowledgement, "commit-outcome-unknown")
            result = MutationResult(
                state.store_generation, stamp.change_seq, command.request_id,
                tuple(sorted((record["record_uid"], record["revision"]) for record in records)),
                acknowledgement,
            )
            completed = True
        require(completed, "commit-outcome-unknown")
        return result
    except OperationalError:
        raise
    except Exception:
        raise OperationalError("commit-outcome-unknown") from None


def inspect_record(
    state: HistoryState, *, validator: OperationalValidator,
    store_generation: str, checkpoint: int, effective_at: str, record_uid: str,
    dataset_uid: str | None = None, dataset_manifest_hash: str | None = None,
) -> Inspection:
    """Pure inspection, not authorization or execution. No current-head fallback.

    Callers must enforce current history/data/disclosure admission before invoking
    or disclosing this offline result. Missing effective state is unavailable,
    not no dependency. Dataset selection pins an exact retained member revision.
    """
    _uuid(store_generation)
    _uuid(record_uid)
    _counter(checkpoint)
    require(store_generation == state.store_generation, "store-generation-conflict")
    require(checkpoint <= state.committed_checkpoint, "checkpoint-conflict")
    effective = instant(effective_at)
    require((dataset_uid is None) == (dataset_manifest_hash is None), "selector-invalid")
    if dataset_uid is not None:
        _uuid(dataset_uid)
        require(type(dataset_manifest_hash) is str and
                re.fullmatch(r"[0-9a-f]{64}", dataset_manifest_hash) is not None, "selector-invalid")
    groups = validate_history(state, validator)
    eligible = [group for group in groups if group["change"]["change_seq"] <= checkpoint]
    if dataset_uid is not None:
        eligible = [group for group in eligible if group["dataset"]["dataset_uid"] == dataset_uid
                    and group["dataset"]["manifest_hash"] == dataset_manifest_hash]
    selected = eligible[-1] if eligible else None
    gaps = state.gaps
    revision, number, payload, recorded_at = None, None, None, None
    availability = "unavailable"
    if selected is not None and state.history_completeness != "unavailable":
        matching = [record for record in selected["records"] if record["record_uid"] == record_uid]
        if matching:
            record = matching[0]
            revision = record["revision"]
            blocked = any(
                (gap.from_revision is None or revision >= gap.from_revision)
                and (gap.to_revision is None or revision <= gap.to_revision)
                and gap.code not in {"baseline-only", "legacy-events-not-exposed"}
                for gap in gaps
            )
            if not blocked:
                segments = [segment for segment in record["segments"]
                            if instant(segment["effective_from"]) <= effective
                            and (segment["effective_to"] is None or effective < instant(segment["effective_to"]))]
                require(len(segments) <= 1, "integrity-mismatch")
                if segments:
                    segment = segments[0]
                    number, payload = segment["segment_no"], canonical_bytes(segment)
                    recorded_at = selected["change"]["recorded_at"]
                    availability = "available"
    return Inspection(
        availability, record_uid, revision, number, payload, checkpoint,
        recorded_at, state.history_completeness, gaps, dataset_uid,
    )
