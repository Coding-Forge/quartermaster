"""Default-disabled, Python-only I4 synthetic dependency execution.

Nothing mounts this service. There are no credentials, token/identity services,
environment lookups, models, SQL drivers, fixture fallbacks or write operations.
Local display/review is a caller workflow, NOT server-proven human approval.
Issuance tables below merely compare detached mock records with records this
instance prepared; they store no evidence and grant no authority by possession.
"""

from contextlib import AbstractContextManager
from asyncio import CancelledError
from dataclasses import dataclass, replace
from datetime import timedelta
import re
from typing import Callable, Protocol
from uuid import uuid4

from adapters.sql_profile import GovernmentDatabaseProfile
from dependency_resolution import (
    EVIDENCE_COLUMNS, OBJECT_NAME, OBJECT_SCHEMA, OPERATION, ORACLE_INSTANT, SOURCE_ID,
    DependencyClaims, DependencyPin, DependencyRegistration, DependencyStamp, EvidenceBatch,
    MetadataResolutionProof, PreparedDependencyPlan, ResolutionProof,
    SelectedGroupResolutionProof, SourceContext, VerifiedResolution,
    HistoryTarget, history_fingerprint,
    context_fingerprint, document, hash_value, identifier, metadata_fingerprint,
    one, plan_fingerprint, selected_evidence, strict_equal, supplier_identifier,
    verify_resolution_proof,
)
from operational_history import _counter, _uuid
from operational_records import (
    MAX_BYTES, OperationalError, OperationalValidator, canonical_bytes, digest, instant, require,
)
from sql_contract import RetainedFormat


_LIMITATIONS = (
    "Offline synthetic I4 with injected mock authority and storage; not authenticated or live.",
    "Only the registered Supplier-to-Part-to-Program direct dependency at the fixed synthetic instant.",
    "Scoped recorded dependencies do not establish global impact, readiness or delivery slip.",
    "Retained mock-import and inspection-only origins are not rewritten as authenticated facts.",
    "Missing historical state is not reconstructed; no-match is not no global impact.",
)


@dataclass(frozen=True, slots=True)
class DependencyExecutionSettings:
    enabled: bool = False

    def __post_init__(self):
        require(type(self.enabled) is bool)


@dataclass(frozen=True, slots=True)
class DependencyMockPermit:
    """Explicit local mock-purpose declaration, never signed/live permission."""

    registration_fingerprints: frozenset[str]
    purpose: str = "offline-synthetic-i4"

    def __post_init__(self):
        require(self.purpose == "offline-synthetic-i4"
                and type(self.registration_fingerprints) is frozenset
                and 1 <= len(self.registration_fingerprints) <= 8)
        for value in self.registration_fingerprints:
            hash_value(value)


@dataclass(frozen=True, slots=True)
class DependencyCallContext:
    """Protected caller injection, not fields accepted from a question/plan."""

    subject_binding: str
    tenant_uid: str
    workspace_uid: str

    def __post_init__(self):
        for value in (self.subject_binding, self.tenant_uid, self.workspace_uid):
            _uuid(value)


@dataclass(frozen=True, slots=True)
class DependencyAdmission:
    """Independent mock attestation of complete CURRENT admission and state.

    state_fingerprint equals metadata_fingerprint of freshly covered persisted
    state, including release/declaration bytes and all relevant heads/statuses.
    A recheck MUST independently read/attest that state, including after reader
    cleanup; returning the captured object without checking current state is NOT
    an implementation of DependencyAuthority. Missing coverage fails closed.
    """

    subject_binding: str
    tenant_uid: str
    workspace_uid: str
    policy_epoch: int
    store_generation: str
    authority_watermark: int
    state_fingerprint: str
    valid_until: str
    metadata_admitted: bool
    source_admitted: bool
    provenance_admitted: bool
    data_admitted: bool
    program_ids: frozenset[str]
    fence_clear: bool
    history_admitted: bool = False
    history_targets: tuple[HistoryTarget, ...] = ()
    history_state_fingerprint: str | None = None

    def __post_init__(self):
        for value in (self.subject_binding, self.tenant_uid, self.workspace_uid, self.store_generation):
            _uuid(value)
        _counter(self.policy_epoch, 1)
        _counter(self.authority_watermark)
        hash_value(self.state_fingerprint)
        instant(self.valid_until)
        require(all(type(value) is bool for value in (
            self.metadata_admitted, self.source_admitted, self.provenance_admitted,
            self.data_admitted, self.fence_clear, self.history_admitted,
        )))
        require(type(self.program_ids) is frozenset and len(self.program_ids) <= 128)
        require(all(type(value) is str and re.fullmatch(r"DEMO-PROG-[0-9]{3,8}", value, re.ASCII)
                    for value in self.program_ids))
        require(type(self.history_targets) is tuple and len(self.history_targets) <= 64
                and all(type(value) is HistoryTarget for value in self.history_targets))
        require(tuple(item.change_seq for item in self.history_targets)
                == tuple(sorted({item.change_seq for item in self.history_targets})))
        if self.history_state_fingerprint is not None:
            hash_value(self.history_state_fingerprint)
        require(not self.history_admitted or
                bool(self.history_targets) and self.history_state_fingerprint is not None)


class DependencyAuthority(Protocol):
    def capture(self, *, call: DependencyCallContext, registration: DependencyRegistration,
                operation: str) -> DependencyAdmission: ...

    def recheck(
        self, *, captured: DependencyAdmission, call: DependencyCallContext,
        registration: DependencyRegistration, operation: str, state_fingerprint: str,
    ) -> DependencyAdmission:
        """Independently attest all current scopes, status/revisions and fence.

        Must remain usable after SQL rollback/close. No closed-session/cached
        snapshot attestation, authority-issued grants, or live-security claim.
        For execution, independently recheck history_admitted, exact history_targets
        and history_state_fingerprint, covering every required predecessor's
        CURRENT disclosure/data/provenance/history scope and dataset status.
        Metadata/preparation need no history permission and load no history bytes.
        """
        ...


class DependencyReadAudit(Protocol):
    def attempt(self, *, correlation_id: str, operation: str,
                registration_fingerprint: str) -> bool: ...

    def complete(self, *, correlation_id: str, operation: str,
                 registration_fingerprint: str, outcome: str, code: str | None) -> bool: ...


class DependencyClock(Protocol):
    def now(self) -> str:
        """UTC microsecond instant, e.g. 2026-12-13T23:00:00Z."""
        ...

    def monotonic(self) -> float: ...


class DependencyCancellation(Protocol):
    def cancelled(self) -> bool: ...


class DependencyReader(Protocol):
    def open(self, *, registration: DependencyRegistration, admission: DependencyAdmission,
             guard: "DependencyReadGuard") -> AbstractContextManager: ...

    def resolve_current(self, scope, *, phase: str = "metadata",
                        supplier_id: str | None = None) -> ResolutionProof: ...

    def read_evidence(self, scope, *, proof: SelectedGroupResolutionProof,
                      supplier_id: str) -> EvidenceBatch: ...

    def recheck_current(self, scope) -> MetadataResolutionProof: ...


@dataclass(frozen=True, slots=True, repr=False)
class DependencyExecutionDependencies:
    registry: tuple[DependencyRegistration, ...]
    permit: DependencyMockPermit
    profile: GovernmentDatabaseProfile
    allowlist: frozenset[tuple[str, str]]
    reader: DependencyReader
    authority: DependencyAuthority
    audit: DependencyReadAudit
    validator: OperationalValidator
    retained_format: RetainedFormat
    clock: DependencyClock
    cancellation: DependencyCancellation


@dataclass(slots=True, repr=False)
class DependencyReadGuard:
    clock: DependencyClock
    cancellation: DependencyCancellation
    started: float
    expires_at: str | None = None

    def monotonic(self):
        value = self.clock.monotonic()
        require(type(value) in {int, float} and value == value
                and float("-inf") < value < float("inf"), "internal-error")
        return value

    def __call__(self):
        cancelled = self.cancellation.cancelled()
        require(type(cancelled) is bool, "internal-error")
        require(not cancelled, "cancelled")
        elapsed = self.monotonic() - self.started
        require(0 <= elapsed <= 60, "deadline-exceeded")
        now = instant(self.clock.now())
        if self.expires_at is not None:
            require(now < instant(self.expires_at), "deadline-exceeded")


@dataclass(frozen=True, slots=True, repr=False)
class _AuthorityReadGuard:
    base: DependencyReadGuard
    check: Callable[[], None]

    def monotonic(self):
        return self.base.monotonic()

    def __call__(self):
        self.base()
        self.check()


@dataclass(frozen=True, slots=True)
class DependencyFailure:
    outcome: str
    code: str
    correlation_id: str
    message: str = "Offline dependency operation did not complete."


@dataclass(frozen=True, slots=True, repr=False)
class _Issuance:
    encoded: bytes
    authority_watermark: int
    state_fingerprint: str
    expires_at: str


@dataclass(frozen=True, slots=True)
class SourceOffer:
    source_id: str
    catalog_pin: bytes
    stamp: DependencyStamp
    supported_operations: tuple[str, ...]
    binding_state: str
    binding_revision: int
    pin: DependencyPin | None
    evidence_admission: str
    source: bytes
    description: str

    def document(self):
        return {
            "source_id": self.source_id, "catalog_pin": document(self.catalog_pin),
            "source": document(self.source), "description": self.description,
            "stamp": self.stamp.document(), "supported_operations": list(self.supported_operations),
            "binding": {"state": self.binding_state, "binding_revision": self.binding_revision,
                        "pin": None if self.pin is None else self.pin.document()},
            "evidence_admission": self.evidence_admission,
        }


@dataclass(frozen=True, slots=True)
class SourceDiscovery:
    sources: tuple[SourceOffer, ...]
    correlation_id: str
    evidence_executed: bool = False
    payload_validation: str = "not-performed"
    catalog_pin: bytes | None = None
    stamp: DependencyStamp | None = None

    def document(self):
        return {
            "sources": [source.document() for source in self.sources],
            "catalog_pin": None if self.catalog_pin is None else document(self.catalog_pin),
            "stamp": None if self.stamp is None else self.stamp.document(),
            "correlation_id": self.correlation_id, "evidence_executed": False,
            "payload_validation": self.payload_validation,
        }


@dataclass(frozen=True, slots=True)
class SemanticContextResult:
    offer: SourceOffer
    semantics: bytes
    context: SourceContext | None
    correlation_id: str
    evidence_executed: bool = False
    payload_validation: str = "not-performed"

    def document(self):
        return {
            "offer": self.offer.document(), "semantics": document(self.semantics),
            "context": None if self.context is None else self.context.document(),
            "correlation_id": self.correlation_id, "evidence_executed": False,
            "payload_validation": self.payload_validation,
        }


@dataclass(frozen=True, slots=True)
class DependencyResult:
    """Bounded internal record; quantity/provenance do not change S4 wire DTOs."""

    status: str
    supplier_id: str
    pin: DependencyPin
    stamp: DependencyStamp
    programs: bytes
    evidence: bytes
    provenance: bytes
    history_completeness: str
    gaps: bytes
    correlation_id: str
    operation: str = OPERATION
    mode: str = "offline-synthetic-i4"
    payload_validation: str = "complete-selected-group-validated"
    schedule_impact_calculated: bool = False
    limitations: tuple[str, ...] = _LIMITATIONS

    def document(self):
        return {
            "mode": self.mode, "operation": self.operation, "status": self.status,
            "supplier_id": self.supplier_id, "pin": self.pin.document(),
            "stamp": self.stamp.document(), "programs": document(self.programs)["programs"],
            "evidence": document(self.evidence)["evidence"],
            "provenance": document(self.provenance), "history_completeness": self.history_completeness,
            "gaps": document(self.gaps)["gaps"], "correlation_id": self.correlation_id,
            "payload_validation": self.payload_validation,
            "schedule_impact_calculated": self.schedule_impact_calculated,
            "limitations": list(self.limitations),
        }


_OUTCOMES = {
    "scope-denied": "access_denied", "resource-unavailable": "access_denied",
    "admission-denied": "access_denied",
    "operation-unavailable": "unsupported", "contract-unsupported": "unsupported",
    "schema-incompatible": "unsupported", "profile-denied": "unsupported",
    "pin-conflict": "stale_conflict", "binding-conflict": "stale_conflict",
    "binding-unavailable": "stale_conflict", "assignment-conflict": "stale_conflict",
    "store-generation-conflict": "stale_conflict", "release-unavailable": "stale_conflict",
    "history-unavailable": "evidence_unavailable", "effective-state-unavailable": "evidence_unavailable",
    "selection-unproven": "evidence_unavailable",
    "evidence-invalid": "invalid_evidence", "integrity-mismatch": "invalid_evidence",
    "lineage-mismatch": "invalid_evidence", "source-declaration-mismatch": "invalid_evidence",
    "identity-mismatch": "invalid_evidence",
    "request-too-large": "capacity_exceeded", "capacity-unavailable": "capacity_exceeded",
    "storage-unavailable": "backend_failure", "audit-unavailable": "backend_failure",
    "authority-fenced": "backend_failure", "authority-unavailable": "backend_failure",
    "internal-error": "backend_failure", "cancelled": "cancelled",
    "deadline-exceeded": "deadline_exceeded", "validation-failed": "invalid_request",
}


class DependencyExecutionService:
    """Manually constructed service; public operations are async Python calls.

    Injected ports are synchronous and must be bounded mock implementations.
    No event-loop executor, background work, network client or default transport
    is created. Cancellation/deadline is checked at every collaborator boundary.
    """

    def __init__(
        self, *, settings: DependencyExecutionSettings | None = None,
        dependencies: DependencyExecutionDependencies | None = None,
    ):
        self.settings = settings if settings is not None else DependencyExecutionSettings()
        require(type(self.settings) is DependencyExecutionSettings)
        self._d = dependencies
        self._contexts: dict[str, _Issuance] = {}
        self._plans: dict[str, _Issuance] = {}
        self._offers: dict[tuple[str, str, str], tuple[str, str]] = {}
        if not self.settings.enabled:
            return  # zero collaborator/profile/client/clock calls
        require(type(dependencies) is DependencyExecutionDependencies, "operation-unavailable")
        d = dependencies
        require(type(d.registry) is tuple and 1 <= len(d.registry) <= 8
                and all(type(item) is DependencyRegistration for item in d.registry),
                "operation-unavailable")
        require(type(d.permit) is DependencyMockPermit
                and d.permit.registration_fingerprints == frozenset(
                    item.fingerprint for item in d.registry), "operation-unavailable")
        require(len({(item.use_case_id, SOURCE_ID) for item in d.registry}) == len(d.registry),
                "contract-unsupported")
        require(type(d.profile) is GovernmentDatabaseProfile, "profile-denied")
        d.profile.validate(d.allowlist)
        require(all(value is not None for value in (
            d.reader, d.authority, d.audit, d.validator, d.retained_format, d.clock, d.cancellation,
        )), "operation-unavailable")
        require(type(d.validator) is OperationalValidator and type(d.retained_format) is RetainedFormat,
                "schema-incompatible")
        d.retained_format.encoded()
        require(d.retained_format.operational_schema_hash == d.validator.schema_hash
                and d.retained_format.catalog_schema_hash == digest(d.validator._catalog.schema),
                "schema-incompatible")

    def _enabled(self):
        require(self.settings.enabled and self._d is not None, "operation-unavailable")
        return self._d

    def _guard(self):
        d = self._enabled()
        value = d.clock.monotonic()
        require(type(value) in {int, float}, "internal-error")
        guard = DependencyReadGuard(d.clock, d.cancellation, value)
        guard()
        return guard

    def _registration(self, call, use_case_id, source_id=SOURCE_ID):
        require(type(call) is DependencyCallContext, "scope-denied")
        identifier(use_case_id)
        require(source_id == SOURCE_ID, "operation-unavailable")
        values = [item for item in self._enabled().registry
                  if item.use_case_id == use_case_id and item.tenant_uid == call.tenant_uid
                  and item.workspace_uid == call.workspace_uid]
        require(len(values) == 1, "resource-unavailable")
        return values[0]

    def _admission(self, admission, *, call, registration, guard, data=False):
        require(type(admission) is DependencyAdmission, "authority-unavailable")
        # Revalidate the strict record even if a hostile injected collaborator
        # bypassed a frozen dataclass constructor.
        DependencyAdmission(**{
            name: getattr(admission, name) for name in DependencyAdmission.__slots__
        })
        require((admission.subject_binding, admission.tenant_uid, admission.workspace_uid)
                == (call.subject_binding, call.tenant_uid, call.workspace_uid)
                == (call.subject_binding, registration.tenant_uid, registration.workspace_uid),
                "scope-denied")
        require(admission.metadata_admitted and admission.source_admitted
                and admission.provenance_admitted, "scope-denied")
        require(admission.fence_clear, "authority-fenced")
        require(instant(self._d.clock.now()) < instant(admission.valid_until), "scope-denied")
        if data:
            require(admission.data_admitted and bool(admission.program_ids), "scope-denied")
        guard()
        return admission

    def _capture(self, call, registration, operation, guard, *, data=False):
        guard()
        try:
            admission = self._d.authority.capture(
                call=call, registration=registration, operation=operation)
        except OperationalError:
            raise
        except Exception:
            raise OperationalError("authority-unavailable") from None
        return self._admission(admission, call=call, registration=registration, guard=guard, data=data)

    def _recheck(self, admission, call, registration, operation, guard, state, *, data=False):
        guard()
        try:
            current = self._d.authority.recheck(
                captured=admission, call=call, registration=registration,
                operation=operation, state_fingerprint=state)
        except OperationalError:
            raise
        except Exception:
            raise OperationalError("authority-unavailable") from None
        self._admission(current, call=call, registration=registration, guard=guard, data=data)
        if operation == "execute_query_plan":
            require(current.history_admitted and current.history_targets == admission.history_targets,
                    "scope-denied")
        require(current.store_generation == admission.store_generation, "store-generation-conflict")
        require(current == admission and current.state_fingerprint == state, "pin-conflict")
        return current

    def _verify(self, proof, registration, admission, *, phase, expected_pin=None):
        try:
            result = verify_resolution_proof(
                proof, phase=phase, registration=registration, validator=self._d.validator,
                retained_format=self._d.retained_format, expected_pin=expected_pin)
        except OperationalError as error:
            if error.code in {"validation-failed", "duplicate-json-key"}:
                raise OperationalError("integrity-mismatch") from None
            raise
        require(result.stamp.store_generation == admission.store_generation, "store-generation-conflict")
        require(result.state_fingerprint == admission.state_fingerprint, "pin-conflict")
        if phase != "metadata":
            require(admission.history_admitted, "scope-denied")
            require(history_fingerprint(proof.history) == admission.history_state_fingerprint,
                    "pin-conflict")
            targets = tuple(HistoryTarget(row[0], row[2], row[3], row[4], row[5])
                            for row in proof.history.inventory.rows)
            require(targets == admission.history_targets, "scope-denied")
        return result

    def _audit(self, name, correlation, operation, registration, **values):
        try:
            accepted = getattr(self._d.audit, name)(
                correlation_id=correlation, operation=operation,
                registration_fingerprint=registration.fingerprint, **values)
        except Exception:
            raise OperationalError("audit-unavailable") from None
        require(accepted is True, "audit-unavailable")

    def _offer(self, verified, admission):
        pin = verified.pin
        return SourceOffer(
            SOURCE_ID, verified.catalog_pin, verified.stamp, (OPERATION,), verified.binding_state,
            verified.binding_revision, pin,
            "admitted" if admission.data_admitted and admission.program_ids else "metadata-only",
            verified.source, document(verified.semantics)["source"]["description"],
        )

    def _semantics(self, proof, verified, admission):
        # Import/reuse the established detached local semantic reader only on an
        # explicitly enabled/admitted operation. Never use its file constructor.
        from local_catalog import CatalogAccess, LocalCatalog
        from offline_demo import dependency_plan

        catalog = document(one(proof, "release", 6)[2])
        access = CatalogAccess(frozenset({catalog["governance"]["metadata_policy_ref"]}),
                               frozenset({SOURCE_ID}), admission.program_ids)
        context = LocalCatalog.from_published_document(catalog).describe_source(access, SOURCE_ID)
        require(canonical_bytes(context) == verified.semantics, "integrity-mismatch")
        try:
            plan = dependency_plan(context)
        except ValueError:
            raise OperationalError("contract-unsupported") from None
        require(plan["source"]["id"] == SOURCE_ID
                and plan["source"].get("adapter") == "fabric-sql"
                and plan["source"].get("authentication") == "delegated-user"
                and plan["source"].get("read_only") is True
                and (plan["object"]["object_schema"], plan["object"]["object_name"])
                == (OBJECT_SCHEMA, OBJECT_NAME), "contract-unsupported")
        mappings = {
            "supplier": {"supplier-id": "SupplierId"},
            "part": {"part-number": "PartNumber", "sole-source": "SoleSource"},
            "program": {"program-id": "ProgramId"},
            "supplies": {},
            "requires": {"bom-id": "BOMId", "bom-quantity": "BOMQuantity"},
        }
        require(context["source"]["snapshot"]["column"] == "AsOfDate", "contract-unsupported")
        for definition in plan["definitions"]:
            require(definition["binding"]["property_columns"] == mappings[definition["id"]]
                    and definition["binding"]["duplicate_policy"]
                    == "collapse-identical-reject-conflicting", "contract-unsupported")
        return canonical_bytes({key: context[key]
                                for key in ("source", "entity_types", "relationship_types")})

    def _claims(self, purpose, call, admission, guard, *, not_after=None):
        now = self._d.clock.now()
        expiry = min(instant(now) + timedelta(minutes=5), instant(admission.valid_until))
        if not_after is not None:
            expiry = min(expiry, instant(not_after))
        require(instant(now) < expiry, "deadline-exceeded")
        return DependencyClaims(purpose, call.subject_binding, call.tenant_uid, call.workspace_uid,
                                admission.policy_epoch, now,
                                expiry.isoformat(timespec="microseconds").replace("+00:00", "Z"))

    def _check_claims(self, claims, call, admission, guard, purpose):
        require(type(claims) is DependencyClaims and claims.purpose == purpose, "scope-denied")
        require((claims.subject_binding, claims.tenant_uid, claims.workspace_uid)
                == (call.subject_binding, call.tenant_uid, call.workspace_uid), "scope-denied")
        require(claims.policy_epoch == admission.policy_epoch, "pin-conflict")
        now = instant(self._d.clock.now())
        require(instant(claims.issued_at) <= now < instant(claims.expires_at), "scope-denied")
        require(instant(claims.expires_at) <= instant(admission.valid_until), "scope-denied")
        guard.expires_at = claims.expires_at
        guard()

    def _issued(self, record, records, kind):
        self._reclaim_expired()
        expected = SourceContext if kind == "context" else PreparedDependencyPlan
        require(type(record) is expected, "validation-failed")
        encoded = canonical_bytes(record.document())
        issuance = records.get(digest(record.document()))
        require(type(issuance) is _Issuance and issuance.encoded == encoded, "scope-denied")
        return issuance

    def _remember(self, record, records, admission):
        now = self._reclaim_expired()
        require(instant(record.claims.expires_at) > now, "scope-denied")
        encoded = canonical_bytes(record.document())
        key = digest(record.document())
        require(key in records or len(records) < 64, "capacity-unavailable")
        records[key] = _Issuance(
            encoded, admission.authority_watermark, admission.state_fingerprint,
            record.claims.expires_at)

    def _reclaim_expired(self):
        """Bounded metadata-only housekeeping; never evict a live issuance."""
        now = instant(self._d.clock.now())
        for records in (self._contexts, self._plans):
            expired = [key for key, value in records.items() if instant(value.expires_at) <= now]
            for key in expired:
                del records[key]
        return now

    def _check_issuance(self, issuance, admission):
        require(issuance.authority_watermark == admission.authority_watermark
                and issuance.state_fingerprint == admission.state_fingerprint, "pin-conflict")

    def _failure(self, error, correlation):
        code = ("cancelled" if isinstance(error, CancelledError) else
                error.code if isinstance(error, OperationalError) else "internal-error")
        if type(code) is not str or code not in _OUTCOMES:
            code = "internal-error"
        message = ("Unable to determine dependencies from the approved selection."
                   if code == "selection-unproven"
                   else "Offline dependency operation did not complete.")
        return DependencyFailure(_OUTCOMES[code], code, correlation, message)

    def _metadata_operation(self, *, call, registration, operation, correlation, guard,
                            require_data=False, work: Callable):
        """All returns are buffered until audit, cleanup AND independent recheck."""
        admission = self._capture(call, registration, operation, guard, data=require_data)
        self._audit("attempt", correlation, operation, registration)
        failure = None
        verified = None
        output = None
        completed = False
        try:
            with self._d.reader.open(registration=registration, admission=admission, guard=guard) as scope:
                try:
                    proof = self._d.reader.resolve_current(scope, phase="metadata")
                    # Check current admission before disclosing stored-integrity errors.
                    self._recheck(admission, call, registration, operation, guard,
                                  admission.state_fingerprint, data=require_data)
                    verified = self._verify(proof, registration, admission, phase="metadata")
                    semantics = self._semantics(proof, verified, admission)
                    output = work(verified, semantics, admission)
                    canonical_bytes(output.document())
                    fresh = self._d.reader.recheck_current(scope)
                    self._recheck(admission, call, registration, operation, guard,
                                  admission.state_fingerprint, data=require_data)
                    final = self._verify(fresh, registration, admission, phase="metadata",
                                         expected_pin=verified.pin)
                    require(final.state_fingerprint == verified.state_fingerprint, "pin-conflict")
                except (Exception, CancelledError) as error:
                    failure = error
                completed = True
                self._audit("complete", correlation, operation, registration,
                            outcome="completed" if failure is None else self._failure(
                                failure, correlation).outcome,
                            code=None if failure is None else self._failure(failure, correlation).code)
                self._recheck(admission, call, registration, operation, guard,
                              admission.state_fingerprint, data=require_data)
        except (Exception, CancelledError) as error:
            failure = error
        if not completed:
            try:
                self._audit("complete", correlation, operation, registration,
                            outcome=self._failure(failure, correlation).outcome,
                            code=self._failure(failure, correlation).code)
            except (Exception, CancelledError) as error:
                failure = error
        # The independent authority must work after request-local sessions close.
        try:
            self._recheck(admission, call, registration, operation, guard,
                          admission.state_fingerprint, data=require_data)
        except (Exception, CancelledError) as error:
            failure = error
        if failure is not None:
            raise failure
        return output, admission

    async def discover_sources(self, *, call, use_case_id):
        correlation = str(uuid4())
        try:
            self._enabled()
            guard = self._guard()
            require(type(call) is DependencyCallContext, "scope-denied")
            identifier(use_case_id)
            registrations = [item for item in self._d.registry if item.use_case_id == use_case_id
                             and item.tenant_uid == call.tenant_uid
                             and item.workspace_uid == call.workspace_uid]
            require(len(registrations) <= 8, "capacity-unavailable")
            offers = []
            for registration in registrations:
                try:
                    (offer, _) = self._metadata_operation(
                        call=call, registration=registration, operation="discover_sources",
                        correlation=correlation, guard=guard,
                        work=lambda verified, semantics, admission: self._offer(verified, admission))
                except OperationalError as error:
                    if error.code in {"scope-denied", "resource-unavailable", "admission-denied"}:
                        continue  # no placeholder or existence disclosure
                    raise
                offers.append(offer)
            canonical_bytes({"sources": [offer.document() for offer in offers]})
            if not offers:
                guard()
            # Only successfully delivered discoveries establish offered identity.
            for offer, registration in ((offer, next(
                item for item in registrations if item.use_case_id == use_case_id))
                for offer in offers):
                key = (call.subject_binding, use_case_id, offer.source_id)
                require(key in self._offers or len(self._offers) < 64, "capacity-unavailable")
                self._offers[key] = (registration.fingerprint, digest(offer.document()))
            result = SourceDiscovery(
                tuple(offers), correlation,
                catalog_pin=None if not offers else offers[0].catalog_pin,
                stamp=None if not offers else offers[0].stamp)
            canonical_bytes(result.document())
            return result
        except (Exception, CancelledError) as error:
            return self._failure(error, correlation)

    async def get_semantic_context(self, *, call, use_case_id, source_id):
        correlation = str(uuid4())
        try:
            self._enabled()
            guard = self._guard()
            registration = self._registration(call, use_case_id, source_id)
            offered = self._offers.get((call.subject_binding, use_case_id, source_id))
            require(offered is not None and offered[0] == registration.fingerprint, "scope-denied")

            def work(verified, semantics, admission):
                offer = self._offer(verified, admission)
                context = None
                if offer.evidence_admission == "admitted" and offer.pin is not None:
                    context = SourceContext(
                        verified.pin, semantics, context_fingerprint(verified.pin),
                        self._claims("source-context", call, admission, guard), verified.stamp)
                return SemanticContextResult(offer, semantics, context, correlation)

            result, admission = self._metadata_operation(
                call=call, registration=registration, operation="get_semantic_context",
                correlation=correlation, guard=guard, work=work)
            if result.context is not None:
                self._remember(result.context, self._contexts, admission)
            self._recheck(admission, call, registration, "get_semantic_context", guard,
                          admission.state_fingerprint)
            return result
        except (Exception, CancelledError) as error:
            return self._failure(error, correlation)

    async def prepare_dependency_plan(
        self, *, call, use_case_id, context, expected_pin, operation, source_id, supplier_id,
    ):
        correlation = str(uuid4())
        try:
            self._enabled()
            guard = self._guard()
            registration = self._registration(call, use_case_id, source_id)
            require(operation == OPERATION, "operation-unavailable")
            supplier_identifier(supplier_id)
            issuance = self._issued(context, self._contexts, "context")
            require(type(expected_pin) is DependencyPin and context.pin == expected_pin, "pin-conflict")

            def work(verified, semantics, admission):
                self._check_issuance(issuance, admission)
                self._check_claims(context.claims, call, admission, guard, "source-context")
                require(verified.pin == expected_pin and semantics == context.semantics, "pin-conflict")
                return PreparedDependencyPlan(
                    operation, source_id, supplier_id, expected_pin, context.context_fingerprint,
                    plan_fingerprint(expected_pin, supplier_id, source_id, operation),
                    self._claims("dependency-plan", call, admission, guard,
                                 not_after=context.claims.expires_at), verified.stamp)

            result, admission = self._metadata_operation(
                call=call, registration=registration, operation="prepare_dependency_plan",
                correlation=correlation, guard=guard, require_data=True, work=work)
            self._remember(result, self._plans, admission)
            self._recheck(admission, call, registration, "prepare_dependency_plan", guard,
                          admission.state_fingerprint, data=True)
            return result
        except (Exception, CancelledError) as error:
            return self._failure(error, correlation)

    def _validate_rows(self, batch, verified, admission, supplier_id):
        require(type(batch) is EvidenceBatch and batch.columns == EVIDENCE_COLUMNS,
                "evidence-invalid")
        # Reconstructing the strict batch also defends against altered/mock instances.
        EvidenceBatch(batch.columns, batch.rows)
        group = document(verified.group_bytes)
        record, segment = selected_evidence(verified.group_bytes)
        payload = segment["payload"]
        expected = (
            payload["supplier-id"], payload["part-number"], payload["program-id"], payload["bom-id"],
            payload["bom-quantity"], payload["sole-source"], payload["as-of-date"],
            payload["dataset-version"], payload["calculation-version"], payload["is-synthetic"],
            payload["schedule-impact-calculated"], payload["object-schema"], payload["object-name"],
            record["record_uid"], record["revision"], segment["segment_no"],
        )
        # Independently admit EVERY input/timeline, not only the returned segment.
        for item in group["records"]:
            for part in item["segments"]:
                facts = part["payload"]
                if item["definition_id"] == "program" or item["evidence_kind"] == "direct-dependency":
                    require(facts["program-id"] in admission.program_ids, "scope-denied")
        require(payload["supplier-id"] == supplier_id, "selection-unproven")
        unique = {}
        for row in batch.rows:
            require(strict_equal(row, expected), "evidence-invalid")
            require(row[0] == supplier_id and row[2] in admission.program_ids
                    and type(row[4]) is int and row[4] > 0
                    and row[6] == "2026-12-01" and row[7] == "quartermaster-starter-v1"
                    and row[8] == "direct-dependency-v1" and row[9] is True and row[10] is False
                    and (row[11], row[12]) == (OBJECT_SCHEMA, OBJECT_NAME), "evidence-invalid")
            identity = (row[13], row[14], row[15])
            if identity in unique:
                require(strict_equal(unique[identity], row), "evidence-invalid")
            unique[identity] = row
        require(bool(unique), "evidence-invalid")
        return tuple(unique.values())

    def _result(self, verified, rows, supplier_id, correlation):
        require(bool(rows), "evidence-invalid")
        group = document(verified.group_bytes)
        evidence = []
        programs = {}
        for row in rows:
            programs.setdefault(row[2], set()).add(row[1])
            evidence.append({
                "record_uid": row[13], "record_revision": row[14], "segment_no": row[15],
                "bom_id": row[3], "supplier_id": row[0], "program_id": row[2], "part_id": row[1],
                "quantity": row[4], "source_snapshot_uid": group["snapshot"]["snapshot_uid"],
                "source_snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
                "ingest_uid": group["provenance"]["ingest_uid"],
                "calculation_uid": group["provenance"]["calculation_uid"],
            })
        provenance = {
            "source": group["source"], "object_schema": OBJECT_SCHEMA, "object_name": OBJECT_NAME,
            "snapshot_uid": group["snapshot"]["snapshot_uid"],
            "snapshot_date": group["snapshot"]["as_of_date"],
            "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
            "dataset_uid": group["dataset"]["dataset_uid"],
            "dataset_manifest_hash": group["dataset"]["manifest_hash"],
            "dataset_version": group["dataset"]["dataset_version"],
            "calculation": group["provenance"],
            "origin": group["change"]["origin"], "retained_mode": group["mode"],
            "retained_inspection_only": True, "effective_at": ORACLE_INSTANT,
        }
        result = DependencyResult(
            "answered", supplier_id,
            verified.pin, verified.stamp,
            canonical_bytes({"programs": [
                {"program_id": key, "part_ids": sorted(values)} for key, values in sorted(programs.items())
            ]}), canonical_bytes({"evidence": evidence}), canonical_bytes(provenance),
            verified.history_completeness, canonical_bytes({"gaps": [
                {"code": gap.code, "from_revision": gap.from_revision, "to_revision": gap.to_revision}
                for gap in verified.gaps
            ]}), correlation)
        canonical_bytes(result.document())  # enforce total 1 MiB output, no truncation
        return result

    async def execute_query_plan(self, *, call, use_case_id, plan):
        correlation = str(uuid4())
        try:
            self._enabled()
            guard = self._guard()
            issuance = self._issued(plan, self._plans, "plan")
            registration = self._registration(call, use_case_id, plan.source_id)
            # Reconstruct and recompute rather than trust detached fields/hashes.
            PreparedDependencyPlan(
                plan.operation, plan.source_id, plan.supplier_id, plan.expected_pin,
                plan.context_fingerprint, plan.plan_fingerprint, plan.claims, plan.stamp,
                plan.fingerprint_domain, plan.payload_validation)
            admission = self._capture(call, registration, "execute_query_plan", guard, data=True)
            require(admission.history_admitted and bool(admission.history_targets), "scope-denied")
            self._check_issuance(issuance, admission)
            self._check_claims(plan.claims, call, admission, guard, "dependency-plan")
            self._audit("attempt", correlation, "execute_query_plan", registration)
            failure, output, completed = None, None, False
            read_guard = _AuthorityReadGuard(guard, lambda: self._recheck(
                admission, call, registration, "execute_query_plan", guard,
                admission.state_fingerprint, data=True))
            try:
                with self._d.reader.open(registration=registration, admission=admission,
                                         guard=read_guard) as scope:
                    try:
                        metadata = self._d.reader.resolve_current(scope, phase="metadata")
                        self._recheck(admission, call, registration, "execute_query_plan", guard,
                                      admission.state_fingerprint, data=True)
                        prepared = self._verify(metadata, registration, admission, phase="metadata",
                                                expected_pin=plan.expected_pin)
                        self._semantics(metadata, prepared, admission)
                        proof = self._d.reader.resolve_current(
                            scope, phase="execution", supplier_id=plan.supplier_id)
                        self._recheck(admission, call, registration, "execute_query_plan", guard,
                                      admission.state_fingerprint, data=True)
                        verified = self._verify(proof, registration, admission, phase="execution",
                                                expected_pin=plan.expected_pin)
                        # Scope/closure validation precedes the evidence query too.
                        self._validate_group_admission(verified, admission)
                        batch = self._d.reader.read_evidence(
                            scope, proof=proof, supplier_id=plan.supplier_id)
                        self._recheck(admission, call, registration, "execute_query_plan", guard,
                                      admission.state_fingerprint, data=True)
                        rows = self._validate_rows(batch, verified, admission, plan.supplier_id)
                        fresh = self._d.reader.recheck_current(scope)
                        self._recheck(admission, call, registration, "execute_query_plan", guard,
                                      admission.state_fingerprint, data=True)
                        final_proof = replace(proof, metadata=fresh)
                        final = self._verify(final_proof, registration, admission,
                                             phase="final-delivery", expected_pin=plan.expected_pin)
                        self._validate_group_admission(final, admission)
                        self._validate_rows(batch, final, admission, plan.supplier_id)
                        output = self._result(final, rows, plan.supplier_id, correlation)
                    except (Exception, CancelledError) as error:
                        failure = error
                    completed = True
                    self._audit("complete", correlation, "execute_query_plan", registration,
                                outcome=output.status if failure is None else self._failure(
                                    failure, correlation).outcome,
                                code=None if failure is None else self._failure(failure, correlation).code)
                    self._recheck(admission, call, registration, "execute_query_plan", guard,
                                  admission.state_fingerprint, data=True)
            except (Exception, CancelledError) as error:
                failure = error
            if not completed:
                try:
                    self._audit("complete", correlation, "execute_query_plan", registration,
                                outcome=self._failure(failure, correlation).outcome,
                                code=self._failure(failure, correlation).code)
                except (Exception, CancelledError) as error:
                    failure = error
            try:
                self._check_claims(plan.claims, call, admission, guard, "dependency-plan")
                self._recheck(admission, call, registration, "execute_query_plan", guard,
                              admission.state_fingerprint, data=True)
            except (Exception, CancelledError) as error:
                failure = error
            if failure is not None:
                raise failure
            return output
        except (Exception, CancelledError) as error:
            return self._failure(error, correlation)

    def _validate_group_admission(self, verified, admission):
        require(admission.data_admitted and bool(admission.program_ids), "scope-denied")
        require(admission.history_admitted and verified.history is not None, "scope-denied")
        for encoded in verified.history.state.groups:
            group = document(encoded)
            for record in group["records"]:
                for segment in record["segments"]:
                    if record["definition_id"] == "program" or record["evidence_kind"] == "direct-dependency":
                        require(segment["payload"]["program-id"] in admission.program_ids, "scope-denied")
