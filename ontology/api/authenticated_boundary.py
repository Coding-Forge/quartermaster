"""Explicit mock collaborators and fail-closed request lifecycle for I3.

These protocols do not implement authentication, OBO, audit durability or fence
authority. In particular a mock permit cannot prevent a malicious collaborator
from performing I/O. There is deliberately no default collaborator.
"""

from contextlib import AbstractAsyncContextManager, AsyncExitStack
from dataclasses import dataclass, field, fields
from datetime import datetime, timedelta
import hashlib
from typing import Annotated, Callable, Literal, Protocol, TYPE_CHECKING
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, TypeAdapter, ValidationError, model_validator

from adapters.sql_profile import AUTHORITY, SQL_SCOPE, GovernmentDatabaseProfile
from api.authenticated_contract import (
    BoundaryFailure, CatalogPin, Checkpoint, Completeness, Contract, ExecutionPin,
    Hash, HistoryGap, Id, Operation, PageState,
    ReadIntent, Revision, SafeRef, SmallString, SourceDeclaration, Stamp, UUID, UtcInstant, Version,
)

if TYPE_CHECKING:
    from api.authenticated_reads import ReadSnapshot


def require(condition: bool, code: str = "integrity-mismatch") -> None:
    if not condition:
        raise BoundaryFailure(code)


def instant(value: str) -> datetime:
    TypeAdapter(UtcInstant).validate_python(value)
    return datetime.fromisoformat(value[:-1] + "+00:00")


def ticks(value: str) -> int:
    """Exact 100ns UTC comparison without rounding the seventh fractional digit."""
    at = instant(value)
    fraction = value.partition(".")[2][:-1] if "." in value else ""
    seconds = (at.toordinal() * 86400 + at.hour * 3600 + at.minute * 60 + at.second)
    return seconds * 10_000_000 + int(fraction.ljust(7, "0") or "0")


def timestamp(value: datetime) -> str:
    require(value.tzinfo is not None and value.utcoffset() == timedelta(0), "internal-error")
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


class MockOnlyPermit(Contract):
    mode: Literal["in-memory-mock-contracts-only"]


class VerifiedCaller(Contract):
    tenant_id: UUID = Field(repr=False)
    oid: UUID = Field(repr=False)
    client_id: UUID = Field(repr=False)
    issuer: SmallString = Field(repr=False)
    audience: SmallString = Field(repr=False)
    delegated_scopes: Annotated[tuple[SmallString, ...], Field(min_length=1, max_length=16, repr=False)]
    delegated: Literal[True]
    expires_at: UtcInstant = Field(repr=False)


class PolicySnapshot(Contract):
    subject_binding: SafeRef
    epoch: SafeRef
    tenant_id: UUID
    workspace_id: UUID


class TargetDescriptor(Contract):
    """Protected lookup result; no raw identity or request-selected grants.

    Every nested pin, input link and endpoint must have its own descriptor.
    Programs are conjunctive; the policy collaborator must admit all of them.
    """

    target_ref: SafeRef
    tenant_id: UUID
    workspace_id: UUID
    kind: Literal[
        "operation", "catalog", "use-case", "source", "release", "dataset",
        "snapshot", "record", "input", "event", "schema",
    ]
    catalog_id: Id | None
    use_case_id: Id | None
    source_id: Id | None
    release_uid: UUID | None
    record_uid: UUID | None
    contract_hash: Hash | None
    resource_uid: UUID | None
    catalog_version: Version | None
    record_revision: Revision | None
    segment_no: Revision | None
    requires_history: bool
    required_programs: Annotated[tuple[Id, ...], Field(max_length=32)]
    linked_targets: Annotated[tuple[SafeRef, ...], Field(max_length=200)]
    source_uid: UUID | None = None
    release_hash: Hash | None = None
    record_kind: Literal["entity", "relationship", "evidence"] | None = None
    history_gaps: Annotated[tuple[HistoryGap, ...], Field(max_length=20)] = ()
    history_completeness: Completeness | None = None

    @model_validator(mode="after")
    def unique_scope(self):
        if (len(set(self.required_programs)) != len(self.required_programs)
                or len(set(self.linked_targets)) != len(self.linked_targets)):
            raise ValueError("duplicate descriptor member")
        if self.kind in {"record", "input"} and (
            self.record_uid is None or self.source_id is None or self.release_uid is None
            or self.contract_hash is None or not self.required_programs
            or self.source_uid is None or self.record_kind is None
            or self.record_revision is None or self.resource_uid != self.record_uid
            or self.release_hash is None or self.catalog_id is None
            or self.catalog_version is None
        ):
            raise ValueError("record descriptor")
        if self.kind == "input" and self.segment_no is None:
            raise ValueError("input descriptor")
        if self.kind == "dataset" and not self.required_programs:
            raise ValueError("dataset descriptor")
        if self.history_gaps and (
            not self.requires_history or self.history_completeness in {None, "complete"}
        ):
            raise ValueError("gap descriptor")
        return self


class ProjectionDecision(Contract):
    """Only whole admitted projections are supported; no guessed partial mask."""

    disclose: bool
    disclose_actor: bool
    actions: Annotated[tuple[Literal["read", "history"], ...], Field(max_length=2)] = ()
    disclose_gaps: bool = False

    @model_validator(mode="after")
    def unique_actions(self):
        if (len(set(self.actions)) != len(self.actions)
                or ((self.actions or self.disclose_gaps) and not self.disclose)):
            raise ValueError("projection actions")
        return self


class AuthoritySnapshot(Contract):
    store_generation: UUID
    watermark: Checkpoint
    fence_revision: Checkpoint
    status_fingerprint: Hash
    clear: Literal[True]


class DelegationLease(Contract):
    """Synthetic request lease metadata only; never holds a SQL token."""

    tenant_id: UUID = Field(repr=False)
    oid: UUID = Field(repr=False)
    subject_binding: SafeRef
    profile_fingerprint: Hash = Field(repr=False)
    certificate_version: SmallString = Field(repr=False)
    scope: Literal["https://database.usgovcloudapi.net/.default"] = Field(repr=False)
    expires_at: UtcInstant


class CurrentStatus(Contract):
    """Fingerprint covers publication, assignment, binding and dataset state.

    Reader rechecks and the independent authority revision must both cover
    these changes. Merely returning the same generation does not suffice.
    """

    stamp: Stamp
    fingerprint: Hash
    authority_revision: Checkpoint
    objects: Annotated[tuple["CurrentObjectStatus", ...], Field(max_length=200)]


class CurrentObjectStatus(Contract):
    kind: Literal["catalog-version", "use-case", "binding", "dataset"]
    resource_uid: UUID
    source_uid: UUID | None
    state: Literal[
        "draft", "validated", "reviewed", "published", "retired", "unavailable",
        "unassigned", "bound", "unbound", "sealed", "withdrawn",
    ]
    revision: Checkpoint | None
    target: CatalogPin | ExecutionPin | None = None

    @model_validator(mode="after")
    def state_kind(self):
        states = {
            "catalog-version": {"draft", "validated", "reviewed", "published", "retired", "unavailable"},
            "use-case": {"unassigned", "draft", "validated", "reviewed", "published", "retired", "unavailable"},
            "binding": {"bound", "unbound", "unavailable"},
            "dataset": {"sealed", "withdrawn", "unavailable"},
        }
        if self.state not in states[self.kind]:
            raise ValueError("status kind")
        if self.kind != "binding" and self.source_uid is not None:
            raise ValueError("status source")
        if self.kind == "binding" and self.source_uid is None:
            raise ValueError("status source")
        if self.kind == "use-case":
            if self.target is not None and type(self.target) is not CatalogPin:
                raise ValueError("assignment status target")
            if self.state == "unassigned" and self.target is not None:
                raise ValueError("unassigned status target")
            if self.state not in {"unassigned", "unavailable"} and self.target is None:
                raise ValueError("missing assignment status target")
            if self.target is not None and (
                self.target.use_case_uid != self.resource_uid
                or self.target.assignment_revision != self.revision
            ):
                raise ValueError("assignment status identity")
        elif self.kind == "binding":
            if self.target is not None and type(self.target) is not ExecutionPin:
                raise ValueError("binding status target")
            if self.state == "unbound" and self.target is not None:
                raise ValueError("unbound status target")
            if self.state == "bound" and self.target is None:
                raise ValueError("missing binding status target")
            if self.target is not None and (
                self.target.catalog_pin.use_case_uid != self.resource_uid
                or self.target.bound_dataset.source.source_uid != self.source_uid
                or self.target.bound_dataset.binding_revision != self.revision
            ):
                raise ValueError("binding status identity")
        elif self.target is not None:
            raise ValueError("unexpected status target")
        return self


CurrentStatus.model_rebuild()


class ApiTokenVerifier(Protocol):
    async def verify(
        self, assertion: SecretStr, settings: "BoundarySettings",
        now: str, deadline: str,
    ) -> VerifiedCaller: ...


class CurrentPolicy(Protocol):
    async def load(self, caller: VerifiedCaller, workspace_id: str) -> PolicySnapshot: ...
    async def admit(
        self, snapshot: PolicySnapshot, intent: ReadIntent, target: TargetDescriptor,
    ) -> ProjectionDecision: ...
    async def recheck(
        self, caller: VerifiedCaller, snapshot: PolicySnapshot,
        admitted_targets: tuple[TargetDescriptor, ...],
    ) -> bool: ...


class CertificateObo(Protocol):
    def acquire(
        self, caller: VerifiedCaller, assertion: SecretStr,
        policy: PolicySnapshot, profile: GovernmentDatabaseProfile,
        certificate_version: str, deadline: str,
    ) -> AbstractAsyncContextManager[DelegationLease]: ...


class ReadAuthority(Protocol):
    async def check(
        self, caller: VerifiedCaller, policy_epoch: str, expected_generation: str | None,
    ) -> AuthoritySnapshot: ...


class SyntheticReadFactory(Protocol):
    def open(
        self, permit: MockOnlyPermit, subject_binding: str, policy: PolicySnapshot,
        authority: AuthoritySnapshot, lease: DelegationLease, intent: ReadIntent,
        deadline: str,
    ) -> AbstractAsyncContextManager["ReadSnapshot"]: ...


class ReadAudit(Protocol):
    async def attempt(
        self, correlation_id: str, subject_ref: str, operation: Operation,
        status: Literal["attempt"],
    ) -> str: ...
    async def complete(
        self, handle: str, response_digest: str | None, stamp: Stamp | None,
        policy_epoch: str, result: str,
    ) -> bool: ...


class CursorProtector(Protocol):
    async def issue(self, state: PageState) -> str: ...
    async def resolve(
        self, cursor: SecretStr, subject_binding: str, tenant_id: str,
        workspace_id: str, canonical_route: str, now: str,
    ) -> PageState: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class Cancellation(Protocol):
    def cancelled(self) -> bool: ...


class DiagnosticSink(Protocol):
    def record(self, correlation_id: str, operation: Operation, code: str) -> None: ...


class FormatRegistry(Protocol):
    """Pure injected retained-artifact registry, never a discovery mechanism.

    Implementations use the existing catalog reference/key/governance validator
    and I1 OperationalValidator with explicitly supplied retained schemas.
    No files, environment, URLs or dynamic code loading are allowed here.
    """

    def schema_versions(self) -> tuple[str, ...]: ...
    def schema(self, version: str) -> tuple[str, str, bytes]:
        """Return (format_uid, schema_hash, canonical exact schema bytes)."""
        ...
    def validate_catalog(self, encoded: bytes) -> bool:
        """Includes existing reference/key/governance checks; True only on success."""
        ...
    def validate_operational_group(self, encoded: bytes) -> dict:
        """Use I1 OperationalValidator.validate; return detached checked group."""
        ...
    def source(self, release_uid: str, source_uid: str) -> SourceDeclaration:
        """Exact protected registered release/source declaration; no discovery."""
        ...
    def record_scope(
        self, release_uid: str, source_uid: str, record_uid: str, record_revision: int,
    ) -> tuple[str, ...]:
        """Exact conjunctive program scope from protected registration, not rows."""
        ...


@dataclass(frozen=True, repr=False)
class BoundarySettings:
    tenant_id: str
    workspace_id: str
    authority: str
    issuer: str
    api_audience: str
    approved_clients: frozenset[str]
    delegated_scope: str
    hosts: frozenset[str]
    origins: frozenset[str]
    profile: GovernmentDatabaseProfile
    profile_allowlist: frozenset[tuple[str, str]]
    certificate_version: str
    registry: FormatRegistry
    default_schema_version: str
    total_seconds: int = 60
    read_seconds: int = 15
    cursor_seconds: int = 300

    def __post_init__(self):
        for value in (self.tenant_id, self.workspace_id):
            TypeAdapter(UUID).validate_python(value)
        require(self.authority == AUTHORITY, "storage-unavailable")
        require(self.issuer == f"{AUTHORITY}/{self.tenant_id}/v2.0", "storage-unavailable")
        TypeAdapter(SmallString).validate_python(self.api_audience)
        require(type(self.approved_clients) is frozenset and 1 <= len(self.approved_clients) <= 16,
                "storage-unavailable")
        for client in self.approved_clients:
            TypeAdapter(UUID).validate_python(client)
        require(self.delegated_scope == "access_as_user", "storage-unavailable")
        require(type(self.hosts) is frozenset and 1 <= len(self.hosts) <= 8,
                "storage-unavailable")
        require(type(self.origins) is frozenset and 1 <= len(self.origins) <= 8,
                "storage-unavailable")
        for origin in self.origins:
            parsed = urlsplit(origin)
            require(parsed.scheme == "https" and parsed.netloc in self.hosts
                    and not parsed.username and not parsed.password
                    and not parsed.path and not parsed.query and not parsed.fragment,
                    "storage-unavailable")
        require(all(host and host == host.lower() and "/" not in host and "@" not in host
                    and not any(c.isspace() for c in host) for host in self.hosts),
                "storage-unavailable")
        self.profile.validate(self.profile_allowlist)
        TypeAdapter(SmallString).validate_python(self.certificate_version)
        versions = self.registry.schema_versions()
        require(type(versions) is tuple and 1 <= len(versions) <= 8
                and len(set(versions)) == len(versions)
                and self.default_schema_version in versions, "storage-unavailable")
        for version in versions:
            TypeAdapter(SmallString).validate_python(version)
        require(type(self.total_seconds) is int and 1 <= self.total_seconds <= 60
                and type(self.read_seconds) is int and 1 <= self.read_seconds <= 15
                and self.read_seconds <= self.total_seconds
                and type(self.cursor_seconds) is int and 1 <= self.cursor_seconds <= 300,
                "storage-unavailable")

    @property
    def profile_fingerprint(self) -> str:
        # Never serialized into cursor, diagnostics, audit or HTTP output.
        return hashlib.sha256(
            (self.profile.host + "\0" + self.profile.database + "\0" + SQL_SCOPE).encode()
        ).hexdigest()

    def operation_target(self) -> TargetDescriptor:
        return TargetDescriptor(
            target_ref="operation", tenant_id=self.tenant_id, workspace_id=self.workspace_id,
            kind="operation", catalog_id=None, use_case_id=None, source_id=None,
            release_uid=None, record_uid=None, contract_hash=None, requires_history=False,
            required_programs=(), linked_targets=(), resource_uid=None,
            catalog_version=None, record_revision=None, segment_no=None,
        )


@dataclass(frozen=True, repr=False)
class BoundaryDependencies:
    settings: BoundarySettings
    permit: MockOnlyPermit
    verifier: ApiTokenVerifier
    policy: CurrentPolicy
    obo: CertificateObo
    authority: ReadAuthority
    reader: SyntheticReadFactory
    audit: ReadAudit
    cursors: CursorProtector
    clock: Clock
    cancellation: Cancellation
    correlation_ids: Callable[[], str]
    diagnostics: DiagnosticSink

    def __post_init__(self):
        require(all(getattr(self, member.name) is not None for member in fields(self)),
                "storage-unavailable")
        require(type(self.permit) is MockOnlyPermit and type(self.settings) is BoundarySettings,
                "storage-unavailable")
        for collaborator, methods in (
            (self.verifier, ("verify",)),
            (self.policy, ("load", "admit", "recheck")),
            (self.obo, ("acquire",)),
            (self.authority, ("check",)),
            (self.reader, ("open",)),
            (self.audit, ("attempt", "complete")),
            (self.cursors, ("issue", "resolve")),
            (self.clock, ("now",)),
            (self.cancellation, ("cancelled",)),
            (self.diagnostics, ("record",)),
            (self.settings.registry, (
                "schema_versions", "schema", "validate_catalog",
                "validate_operational_group", "source", "record_scope",
            )),
        ):
            require(all(callable(getattr(collaborator, method, None)) for method in methods),
                    "storage-unavailable")
        require(callable(self.correlation_ids), "storage-unavailable")


@dataclass(repr=False)
class RequestContext:
    dependencies: BoundaryDependencies
    correlation_id: str
    started_at: datetime
    deadline: datetime
    caller: VerifiedCaller | None = None
    policy: PolicySnapshot | None = None
    authority: AuthoritySnapshot | None = None
    lease: DelegationLease | None = None
    page: PageState | None = None
    status: CurrentStatus | None = None
    selected_status: tuple[CurrentObjectStatus, ...] = ()
    projection_targets: tuple[TargetDescriptor, ...] = ()
    admitted: dict[str, TargetDescriptor] = field(default_factory=dict)
    decisions: dict[str, ProjectionDecision] = field(default_factory=dict)

    def fresh(self, read_deadline: datetime | None = None) -> str:
        deps = self.dependencies
        now = deps.clock.now()
        require(now.tzinfo is not None and now.utcoffset() == timedelta(0), "internal-error")
        require(now >= self.started_at, "deadline-exceeded")
        require(not deps.cancellation.cancelled() and now < self.deadline
                and (read_deadline is None or now < read_deadline), "deadline-exceeded")
        if self.caller is not None:
            require(ticks(timestamp(now)) < ticks(self.caller.expires_at), "reauthentication-required")
        if self.lease is not None:
            require(ticks(timestamp(now)) < ticks(self.lease.expires_at), "reauthentication-required")
        return timestamp(now)

    async def admit(self, intent: ReadIntent, descriptor: TargetDescriptor) -> ProjectionDecision:
        require(type(descriptor) is TargetDescriptor, "integrity-mismatch")
        settings = self.dependencies.settings
        require(descriptor.tenant_id == settings.tenant_id
                and descriptor.workspace_id == settings.workspace_id, "resource-unavailable")
        prior = self.admitted.get(descriptor.target_ref)
        require(prior is None or prior == descriptor, "integrity-mismatch")
        try:
            decision = await self.dependencies.policy.admit(self.policy, intent, descriptor)
        except BoundaryFailure as failure:
            if descriptor.kind != "operation" and failure.code in {
                "scope-denied", "resource-unavailable",
            }:
                raise BoundaryFailure("resource-unavailable") from None
            raise
        require(type(decision) is ProjectionDecision, "integrity-mismatch")
        require(decision.disclose, "scope-denied" if descriptor.kind == "operation" else "resource-unavailable")
        self.admitted[descriptor.target_ref] = descriptor
        self.decisions[descriptor.target_ref] = decision
        self.fresh()
        return decision

    async def recheck(self) -> None:
        self.fresh()
        require(await self.dependencies.policy.recheck(
            self.caller, self.policy, tuple(self.admitted.values()),
        ) is True, "scope-denied")
        current = await self.dependencies.authority.check(
            self.caller, self.policy.epoch, self.authority.store_generation,
        )
        require(type(current) is AuthoritySnapshot and current == self.authority,
                "authority-fenced")
        self.fresh()


async def execute_read(
    context: RequestContext, assertion: SecretStr, intent: ReadIntent,
) -> bytes:
    """Buffer, admit, validate, acknowledge, close, then recheck before release."""
    from api.authenticated_reads import render_read

    deps, settings = context.dependencies, context.dependencies.settings
    handle = None
    stack = AsyncExitStack()
    try:
        now = context.fresh()
        caller = await deps.verifier.verify(assertion, settings, now, timestamp(context.deadline))
        require(type(caller) is VerifiedCaller, "authentication-required")
        require(caller.tenant_id == settings.tenant_id
                and caller.issuer == settings.issuer and caller.audience == settings.api_audience
                and caller.client_id in settings.approved_clients
                and settings.delegated_scope in caller.delegated_scopes
                and len(set(caller.delegated_scopes)) == len(caller.delegated_scopes),
                "authentication-required")
        context.caller = caller
        context.fresh()
        policy = await deps.policy.load(caller, settings.workspace_id)
        require(type(policy) is PolicySnapshot and policy.tenant_id == caller.tenant_id
                and policy.workspace_id == settings.workspace_id, "scope-denied")
        context.policy = policy
        await context.admit(intent, settings.operation_target())
        if intent.cursor is not None:
            # Only cursor binding/expiry failures are cursor-stale. Caller
            # expiry, cancellation and dependency failures keep their own codes.
            now = context.fresh()
            page = await deps.cursors.resolve(
                SecretStr(intent.cursor), policy.subject_binding, caller.tenant_id,
                settings.workspace_id, intent.canonical_route, now,
            )
            now_at = ticks(context.fresh())
            require(type(page) is PageState, "cursor-stale")
            try:
                # Cursor-state schema failures, unlike collaborator failures or
                # context.fresh(), are specifically invalid continuation state.
                page = PageState.model_validate_json(page.model_dump_json(), strict=True)
            except ValidationError:
                raise BoundaryFailure("cursor-stale") from None
            require(page.operation == intent.operation
                    and page.canonical_route == intent.canonical_route
                    and page.subject_binding == policy.subject_binding
                    and page.tenant_id == caller.tenant_id
                    and page.workspace_id == settings.workspace_id
                    and page.policy_epoch == policy.epoch
                    and ticks(page.issued_at) <= now_at < ticks(page.expires_at)
                    and 0 < ticks(page.expires_at) - ticks(page.issued_at)
                    <= settings.cursor_seconds * 10_000_000, "cursor-stale")
            context.page = page
            intent = ReadIntent(
                operation=intent.operation, canonical_route=intent.canonical_route,
                resource_id=intent.resource_id, version=intent.version,
                source_id=intent.source_id, record_uid=intent.record_uid,
                query=page.normalized_query, limit=page.limit,
            )
        authority = await deps.authority.check(
            caller, policy.epoch, context.page.store_generation if context.page else None,
        )
        require(type(authority) is AuthoritySnapshot, "authority-fenced")
        context.authority = authority
        if context.page is not None:
            require(context.page.store_generation == authority.store_generation, "cursor-stale")
        try:
            handle = await deps.audit.attempt(
                context.correlation_id, policy.subject_binding, intent.operation, "attempt",
            )
            TypeAdapter(SafeRef).validate_python(handle)
        except Exception:
            raise BoundaryFailure("audit-unavailable") from None
        context.fresh()
        manager = deps.obo.acquire(
            caller, assertion, policy, settings.profile, settings.certificate_version,
            timestamp(context.deadline),
        )
        try:
            lease = await manager.__aenter__()
        except BoundaryFailure:
            raise
        except Exception:
            raise BoundaryFailure("delegation-unavailable") from None
        # Callback form ignores __aexit__'s suppression return. Each entered
        # resource closes exactly once, including cancellation/failure paths.
        stack.push_async_callback(manager.__aexit__, None, None, None)
        require(type(lease) is DelegationLease
                and lease.tenant_id == caller.tenant_id and lease.oid == caller.oid
                and lease.subject_binding == policy.subject_binding
                and lease.profile_fingerprint == settings.profile_fingerprint
                and lease.certificate_version == settings.certificate_version
                and ticks(lease.expires_at) <= ticks(caller.expires_at),
                "delegation-denied")
        context.lease = lease
        context.fresh()
        read_deadline = min(
            context.deadline, deps.clock.now() + timedelta(seconds=settings.read_seconds),
        )
        manager = deps.reader.open(
            deps.permit, policy.subject_binding, policy, authority, lease, intent,
            timestamp(read_deadline),
        )
        snapshot = await manager.__aenter__()
        stack.push_async_callback(manager.__aexit__, None, None, None)
        encoded, stamp = await render_read(context, intent, snapshot, read_deadline)
        context.fresh(read_deadline)
        await context.recheck()
        require(await snapshot.recheck(context.status) is True, "pin-conflict")
        try:
            acknowledged = await deps.audit.complete(
                handle, hashlib.sha256(encoded).hexdigest(), stamp, policy.epoch, "success",
            )
            require(acknowledged is True, "audit-unavailable")
        except Exception:
            raise BoundaryFailure("audit-unavailable") from None
        await context.recheck()
        require(await snapshot.recheck(context.status) is True, "pin-conflict")
        context.fresh(read_deadline)
        await stack.aclose()
        await context.recheck()
        context.fresh()
        return encoded
    except BaseException:
        if handle is not None:
            try:
                await deps.audit.complete(handle, None, None, context.policy.epoch, "failed")
            except BaseException:
                pass
        raise
    finally:
        await stack.aclose()
