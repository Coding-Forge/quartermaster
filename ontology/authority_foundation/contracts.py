"""Closed AF2 wire/storage formats, canonical encoding and retained hash domains."""

import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Annotated, Literal, get_args
from uuid import UUID

from pydantic import (
    BaseModel, ConfigDict, Discriminator, Field, StrictInt, StringConstraints, Tag,
    field_validator, model_validator,
)

Hash = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{64}$")]
Id = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=128,
                                    pattern=r"^[a-z][a-z0-9]*([._-][a-z0-9]+)*$")]
UtcInstant = Annotated[str, StringConstraints(
    strict=True, pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?Z$",
)]
Signature = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=1024, pattern=r"^[A-Za-z0-9_-]+$")]
Counter = Annotated[StrictInt, Field(ge=0, le=128)]
Role = Literal["journal-operator", "security-approver", "records-approver"]
Action = Literal["provider-check", "provider-policy-change", "provider-receipt-inspect"]
ACTIONS = ["provider-check", "provider-policy-change", "provider-receipt-inspect"]
PREFIX = "/authority-foundation/v1"
FORMAT = "authority-foundation-json-1"
PHYSICAL = "authority-foundation-1"


class Failure(Exception):
    """Only these fixed, safe details may cross the HTTP boundary."""

    def __init__(self, status=503, code="provider-unavailable", outcome=None):
        self.status, self.code, self.outcome = status, code, outcome
        super().__init__(code)


def require(condition, status=502, code="integrity-mismatch"):
    if not condition:
        raise Failure(status, code)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Failure(400, "malformed-json")
        result[key] = value
    return result


def _walk(value, depth=0, *, canonical_fields=False):
    require(depth <= 12, 413, "input-capacity")
    if isinstance(value, str):
        require(len(value) <= 1024, 413, "input-capacity")
    elif isinstance(value, dict):
        for key, item in value.items():
            _walk(key, depth + 1)
            _walk(item, depth + 1, canonical_fields=canonical_fields)
    elif isinstance(value, list):
        require(len(value) <= 128, 413, "input-capacity")
        for item in value:
            _walk(item, depth + 1, canonical_fields=canonical_fields)
    elif value is not None and type(value) not in (int, bool):
        raise Failure(400, "malformed-json")


def decode(raw: bytes, limit=65536):
    require(len(raw) <= limit, 413, "input-capacity")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        _walk(value)
        return value
    except (UnicodeError, ValueError, RecursionError):
        raise Failure(400, "malformed-json") from None


def document(value):
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    return value


def canonical(value, limit=65536):
    try:
        raw = json.dumps(document(value), sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False).encode("ascii")
    except (ValueError, TypeError, RecursionError):
        raise Failure(422, "invalid-document") from None
    require(len(raw) <= limit, 413, "input-capacity")
    return raw


def digest(kind, value):
    return hashlib.sha256(f"authority-foundation-{kind}-v1".encode() + canonical(value)).hexdigest()


def signing_bytes(kind, value):
    return f"authority-foundation-{kind}-v1".encode() + canonical(value)


def b64(value: bytes):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def unb64(value: str):
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        require(b64(raw) == value, 422, "invalid-signature-format")
        return raw
    except (ValueError, TypeError):
        raise Failure(422, "invalid-signature-format") from None


class Model(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    @field_validator("*", mode="before")
    @classmethod
    def canonical_primitives(cls, value, info):
        annotation = cls.model_fields[info.field_name].annotation
        if get_args(annotation) == (False,):
            require(value is False, 422, "invalid-request")
        if isinstance(value, str) and (annotation is UUID or UUID in get_args(annotation)):
            try:
                require(str(UUID(value)) == value, 422, "invalid-uuid")
            except ValueError:
                raise Failure(422, "invalid-uuid") from None
        if isinstance(value, str) and annotation is datetime:
            require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?Z", value),
                    422, "invalid-utc")
            if info.mode == "json":
                # A before validator hands its result to the strict Python
                # datetime validator, even when the enclosing input is JSON.
                # Convert ONLY this validated JSON UTC representation; Python
                # strings and every other primitive retain strict validation.
                try:
                    return datetime.fromisoformat(value)
                except ValueError:
                    raise Failure(422, "invalid-utc") from None
        return value


class Frontier(Model):
    provider_epoch: UUID
    sequence: Counter
    event_hash: Hash | None
    policy_version: Annotated[StrictInt, Field(ge=0, le=16)]
    policy_hash: Hash | None

    @model_validator(mode="after")
    def consistent(self):
        require((self.sequence == 0) == (self.event_hash is None), 422, "invalid-frontier")
        require((self.policy_version == 0) == (self.policy_hash is None), 422, "invalid-frontier")
        require((self.sequence == 0) == (self.policy_version == 0), 422, "invalid-frontier")
        return self


class Subject(Model):
    tenant_id: UUID
    oid: UUID
    roles: Annotated[list[Role], Field(min_length=1, max_length=3)]

    @model_validator(mode="after")
    def separation(self):
        require(len(self.roles) == 1, 422, "role-exclusion")
        return self


class Policy(Model):
    version: Annotated[StrictInt, Field(ge=1, le=16)]
    subjects: Annotated[list[Subject], Field(min_length=3, max_length=16)]
    prospective_target_root_hash: Hash
    permitted_actions: Annotated[list[Action], Field(min_length=3, max_length=3)]
    ontology_operations_enabled: Literal[False]

    @model_validator(mode="after")
    def closed(self):
        require(self.permitted_actions == ACTIONS, 422, "unsupported-operation")
        identities = [(s.tenant_id, s.oid) for s in self.subjects]
        require(len(set(identities)) == len(identities), 422, "role-exclusion")
        require({r for s in self.subjects for r in s.roles} == {
            "journal-operator", "security-approver", "records-approver"
        }, 422, "role-exclusion")
        return self


class Approval(Model):
    role: Literal["security-approver", "records-approver"]
    approval_key_version_ref: Id
    approver_tenant_id: UUID
    approver_oid: UUID
    signed_intent_hash: Hash
    signature: Signature

    @field_validator("signature")
    @classmethod
    def signature_size(cls, value):
        require(len(unb64(value)) == 384, 422, "invalid-signature-format")
        return value


Approvals = Annotated[list[Approval], Field(min_length=2, max_length=2)]


class GenesisBody(Model):
    request_id: UUID
    expected_root_manifest_hash: Hash
    provider_epoch: UUID
    initial_policy: Policy
    approved_operating_start: UtcInstant
    approved_operating_end: UtcInstant
    retention_approval_ref: Id
    raw_manifest_sha256: Hash
    approvals: Approvals

    @field_validator("approved_operating_start", "approved_operating_end")
    @classmethod
    def utc(cls, value):
        try:
            datetime.fromisoformat(value)
        except ValueError:
            raise Failure(422, "invalid-utc") from None
        return value


class PolicyBody(Model):
    request_id: UUID
    expected_frontier: Frontier
    policy: Policy
    raw_manifest_sha256: Hash
    approvals: Approvals


class CheckBody(Model):
    request_id: UUID
    expected_frontier: Frontier


class ProviderResult(Model):
    request_id: UUID
    frontier: Frontier
    checkpoint_hash: Hash
    provider_state: Literal["established"] = "established"
    ontology_state: Literal["uninitialized-and-fenced"] = "uninitialized-and-fenced"
    outcome: Literal["committed", "aborted", "observed"]
    correlation_id: UUID


class ReceiptView(Model):
    request_id: UUID
    request_hash: Hash
    frontier: Frontier
    outcome: Literal["committed", "aborted", "unknown"]
    terminal_event_sequence: Annotated[StrictInt, Field(ge=1, le=128)] | None
    checkpoint_hash: Hash | None
    ontology_state: Literal["uninitialized-and-fenced"] = "uninitialized-and-fenced"
    correlation_id: UUID


class FoundationError(Model):
    code: str
    request_id: UUID
    correlation_id: UUID
    outcome: Literal["not-applied", "unknown", "not-applicable"]
    retryable: Literal[False] = False


class State(Model):
    frontier: Frontier
    target_root_hash: Hash
    mutation_count: Annotated[StrictInt, Field(ge=0, le=32)]
    pending_operation_id: UUID | None
    fenced_mode: Literal["established", "pending"]


class Receipt(Model):
    request_id: UUID
    tenant_id: UUID
    oid: UUID
    request_hash: Hash
    terminal_outcome: Literal["committed", "aborted"]
    terminal_event_sequence: Annotated[StrictInt, Field(ge=1, le=128)]
    result_hash: Hash
    result: dict


class Event(Model):
    format: Literal["authority-foundation-json-1"] = FORMAT
    physical_id: Literal["authority-foundation-1"] = PHYSICAL
    sequence: Annotated[StrictInt, Field(ge=1, le=128)]
    event_id: UUID
    operation_id: UUID
    phase: Literal["genesis", "prepare", "commit", "abort"]
    provider_epoch: UUID
    root_hash: Hash
    actor_tenant_id: UUID
    actor_oid: UUID
    request_hash: Hash
    intent_hash: Hash
    recorded_utc: datetime
    prior_event_hash: Hash | None
    before: State
    after: State
    # Frontier.event_hash is null in hash input to avoid a self-reference.
    before_policy: Policy | None
    after_policy: Policy
    intent: dict | None
    prepare_sequence: Annotated[StrictInt, Field(ge=1, le=128)] | None
    prepare_checkpoint_hash: Hash | None
    closure_evidence: dict | None
    receipt: Receipt | None
    event_hash: Hash


class OntologyEvent(Event):
    """Explicit extension variant; legacy Event serialization is unchanged."""

    format: Literal["af2-ontology-operations-1"] = "af2-ontology-operations-1"
    phase: Literal["prepare", "commit", "abort"]


def _journal_event_format(value):
    """Select an explicit raw tag without running/coercing field validators.

    Pydantic forbids before validators on a field-name discriminator. Preserve
    the inherited strict primitive guard instead of removing it or defaulting
    missing/unknown formats to an administrative event. Model instances are
    also accepted here because serialization invokes callable discriminators.
    """
    if isinstance(value, dict):
        tag = value.get("format")
    elif isinstance(value, Event):
        tag = value.format
    else:
        return None
    return tag if type(tag) is str else None


JournalEvent = Annotated[
    Annotated[Event, Tag("authority-foundation-json-1")]
    | Annotated[OntologyEvent, Tag("af2-ontology-operations-1")],
    Discriminator(_journal_event_format),
]


class Checkpoint(Model):
    format: Literal["authority-foundation-json-1"] = FORMAT
    event: JournalEvent
    previous_checkpoint_hash: Hash | None
    pending_operation_id: UUID | None
    acknowledged_terminal_sequence: Counter
    frontier: Frontier
    mutation_count: Annotated[StrictInt, Field(ge=1, le=32)]
    target_root_hash: Hash
    root_hash: Hash
    signing_key_version_ref: Id
    checkpoint_hash: Hash
    signature: Signature


class Head(Model):
    frontier: Frontier
    checkpoint_hash: Hash | None
    mutation_count: Annotated[StrictInt, Field(ge=0, le=32)]
    pending_operation_id: UUID | None
    acknowledged_terminal_sequence: Counter
    target_root_hash: Hash
    root_hash: Hash
    phase: Literal["idle", "busy"]
    busy_operation_id: UUID | None


class Snapshot(Model):
    state: State | None
    events: Annotated[list[JournalEvent], Field(max_length=128)]
    policies: Annotated[list[Policy], Field(max_length=16)]
    receipts: Annotated[list[Receipt], Field(max_length=32)]


def parse(model, value):
    """Strict JSON validation without changing the canonical retained document."""
    raw = canonical(value, 8 * 1024 * 1024)
    parsed = model.model_validate_json(raw)
    # Typed datetime parsing can normalize valid-looking timestamp spellings.
    # That must never erase representation-only tampering in retained SQL or
    # witness bytes before full-history equality/signature verification.
    require(canonical(parsed, 8 * 1024 * 1024) == raw, 422, "noncanonical-document")
    return parsed


def event_hash(event):
    value = document(event).copy()
    value.pop("event_hash", None)
    value["after"] = {**value["after"], "frontier": {
        **value["after"]["frontier"], "event_hash": None,
    }}
    return digest("ontology-event" if isinstance(event, OntologyEvent) else "event", value)


def checkpoint_domain(value):
    value = document(value)
    return ("ontology-checkpoint" if value["event"]["format"] == "af2-ontology-operations-1"
            else "checkpoint")


def checkpoint_unsigned(checkpoint):
    return {k: v for k, v in document(checkpoint).items() if k not in ("signature", "checkpoint_hash")}
