"""INTERNAL §16: inert request, mock preparation admission and evidence binding.

There is deliberately no runner, execution port, clock or persistence here.
Unkeyed digests bind supplied content; they do not authenticate approvals,
executors, checkouts, retained validators or execution provenance. Full harness
observations remain in the caller's custody, not in this library.

Domain imports occur only after explicit opt-in. The already constructed
OperationalValidator is a trusted pure collaborator, not sandboxed code.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
import hashlib
import json
import re
from typing import TYPE_CHECKING, Literal, TypeAlias
from uuid import UUID

if TYPE_CHECKING:
    from operational_records import OperationalValidator
    from sql_contract import RetainedFormat
    from sql_validation_harness import HarnessObservation, Tally


Hash: TypeAlias = str
UTC: TypeAlias = str
Count: TypeAlias = int
SelectedCase: TypeAlias = Literal[
    "tx03-baseline-control", "tx03-correction-control",
    "tx03-correction-audit", "tx03-correction-receipt",
    "tx04-append-old-generation", "tx05-unknown-published",
    "tx10-append-precommit-fence", "tx10-append-postcommit-fence",
]
SelectedCases: TypeAlias = tuple[SelectedCase, ...]
Disposition: TypeAlias = Literal["PASS", "FAIL", "BLOCKED", "NOT RUN", "N/A"]
DispositionReason: TypeAlias = Literal[
    "executor-pass", "executor-fail", "executor-blocked", "executor-not-run",
    "executor-not-applicable", "evidence-incomplete", "capacity",
    "evidence-unavailable", "cleanup-uncertain", "fault-unreached",
]
IntegrationCode: TypeAlias = Literal[
    "integration-input-invalid", "integration-capacity",
    "integration-format-invalid", "integration-artifact-invalid",
    "integration-request-mismatch", "integration-permit-required",
    "integration-permit-invalid", "integration-permit-mismatch",
    "integration-permit-not-current", "integration-evidence-missing",
    "integration-evidence-invalid", "integration-disposition-invalid",
]

SELECTED_CASES: SelectedCases = (
    "tx03-baseline-control", "tx03-correction-control",
    "tx03-correction-audit", "tx03-correction-receipt",
    "tx04-append-old-generation", "tx05-unknown-published",
    "tx10-append-precommit-fence", "tx10-append-postcommit-fence",
)
_CODES = (
    "integration-input-invalid", "integration-capacity",
    "integration-format-invalid", "integration-artifact-invalid",
    "integration-request-mismatch", "integration-permit-required",
    "integration-permit-invalid", "integration-permit-mismatch",
    "integration-permit-not-current", "integration-evidence-missing",
    "integration-evidence-invalid", "integration-disposition-invalid",
)
_MAX_INT = 9007199254740991
_MIB = 1048576
_OLD_GENERATION = "00000000-0000-4000-8000-000000000099"
_MODE = "mock-preparation-only"
_CONTRACT = "sql-integration-preparation-v1"
_ASSURANCE = "supplied-bytes-and-declared-retained-validator"
_INPUT = "integration-input-invalid"
_EVIDENCE = "integration-evidence-invalid"
_HASH_RE = re.compile(r"[0-9a-f]{64}", re.ASCII)
_UTC_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


class IntegrationToolingError(ValueError):
    """Only a closed, payload-free code is displayed or retained in args."""

    def __init__(self, code: IntegrationCode):
        safe = code if type(code) is str and code in _CODES else _INPUT
        self.code = safe
        super().__init__(safe)


@dataclass(frozen=True, slots=True)
class Disabled:
    mode: Literal["disabled"] = "disabled"
    code: Literal["integration-disabled"] = "integration-disabled"


@dataclass(frozen=True, slots=True, repr=False)
class PreparationInput:
    fixture_bytes: bytes
    selection_bytes: bytes
    retained_format: RetainedFormat
    validator: OperationalValidator
    artifact_bytes: bytes
    manifest_bytes: bytes
    declared_code_revision_hash: Hash
    declared_design_revision_hash: Hash
    case_ids: SelectedCases


@dataclass(frozen=True, slots=True)
class IdentityScope:
    generation: str
    namespace_uid: str
    use_case_uid: str
    binding_uid: str
    catalog_version_uid: str
    record_uids: tuple[str, ...]
    baseline_request_id: str
    correction_request_id: str


@dataclass(frozen=True, slots=True)
class PreparedRequest:
    mode: Literal["mock-preparation-only"]
    contract: Literal["sql-integration-preparation-v1"]
    case_ids: SelectedCases
    fixture_hash: Hash
    selection_hash: Hash
    artifact_hash: Hash
    manifest_hash: Hash
    retained_format_hash: Hash
    harness_retained_format_hash: Hash
    declared_code_revision_hash: Hash
    declared_design_revision_hash: Hash
    fingerprint_assurance: Literal["supplied-bytes-and-declared-retained-validator"]
    identity_scope: IdentityScope
    request_digest: Hash


@dataclass(frozen=True, slots=True)
class MockPreparationPermit:
    scope: Literal["mock-preparation-only"]
    request_digest: Hash
    case_ids: SelectedCases
    not_before: UTC
    expires_at: UTC


@dataclass(frozen=True, slots=True)
class Blocker:
    code: str
    owner: str


@dataclass(frozen=True, slots=True)
class Readiness:
    execution_permitted: Literal[False]
    activation_permitted: Literal[False]
    open_levels: tuple[str, ...]
    blockers: tuple[Blocker, ...]


@dataclass(frozen=True, slots=True)
class AdmissionAssessment:
    mode: Literal["mock-preparation-only"]
    request_digest: Hash
    permit_digest: Hash
    assessed_at: UTC
    not_before: UTC
    expires_at: UTC
    admitted_for: Literal["local-evidence-preparation"]
    missing_evidence: SelectedCases
    readiness: Readiness
    admission_digest: Hash


@dataclass(frozen=True, slots=True, repr=False, kw_only=True)
class EvidenceLink:
    case_id: SelectedCase
    request_digest: Hash
    observation_digest: Hash
    executor_reference: Hash


@dataclass(frozen=True, slots=True, repr=False)
class EvidenceEntry:
    observation: HarnessObservation
    link: EvidenceLink
    disposition: Disposition
    reason_code: DispositionReason


@dataclass(frozen=True, slots=True)
class BoundStep:
    step_no: int
    selector: Literal["B", "C", "I10", "I25", "L"]
    outcome: Literal["returned", "raised", "not-started"]
    operation_code: str | None
    fault_status: Literal["none", "armed", "unreached", "fired", "invalid"]
    commit: Tally
    rollback: Tally
    close: Tally
    pre_digest: Hash | None
    boundary_digests: tuple[Hash, ...]
    post_digest: Hash | None
    result_digest: Hash | None


@dataclass(frozen=True, slots=True)
class CaseEvidence:
    case_id: SelectedCase
    matrix_id: Literal["TX03", "TX04", "TX05", "TX10"]
    observation_digest: Hash
    reported_harness_input_hash: Hash
    reported_executor_reference: Hash
    disposition: Disposition
    reason_code: DispositionReason
    completion: Literal["complete", "stopped", "cancelled"]
    evidence_code: str | None
    cleanup: Literal["closed", "uncertain"]
    evidence_availability: Literal["available", "unavailable"]
    steps: tuple[BoundStep, ...]


@dataclass(frozen=True, slots=True)
class EvidenceBundle:
    mode: Literal["mock-preparation-only"]
    request_digest: Hash
    permit_digest: Hash
    admission_digest: Hash
    bound_at: UTC
    provenance_assurance: Literal["executor-reported-not-attested"]
    cases: tuple[CaseEvidence, ...]
    readiness: Readiness
    bundle_digest: Hash


_BLOCKERS = (
    Blocker("target-permit-required", "SQL/Sec/Ops/Data"),
    Blocker("profile-identity-unqualified", "Operator/Identity/Network"),
    Blocker("routines-enforcement-unqualified", "Backend/SQL/Sec"),
    Blocker("authority-recovery-unqualified", "Sec/Ops"),
    Blocker("formats-domain-history-unaccepted", "Data/Ops"),
    Blocker("retention-custody-unaccepted", "Governance/Records/Ops"),
    Blocker("human-acceptance-required", "SQL/Sec/Ops/Data"),
)
_READINESS = Readiness(False, False, ("Q", "S", "R", "H"), _BLOCKERS)

# Explicit named-field encodings, not dataclass introspection/asdict or hooks.
_OUTPUT_FIELDS = (
    (IdentityScope, (
        "generation", "namespace_uid", "use_case_uid", "binding_uid",
        "catalog_version_uid", "record_uids", "baseline_request_id",
        "correction_request_id",
    )),
    (PreparedRequest, (
        "mode", "contract", "case_ids", "fixture_hash", "selection_hash",
        "artifact_hash", "manifest_hash", "retained_format_hash",
        "harness_retained_format_hash", "declared_code_revision_hash",
        "declared_design_revision_hash", "fingerprint_assurance",
        "identity_scope", "request_digest",
    )),
    (MockPreparationPermit, (
        "scope", "request_digest", "case_ids", "not_before", "expires_at",
    )),
    (Blocker, ("code", "owner")),
    (Readiness, (
        "execution_permitted", "activation_permitted", "open_levels", "blockers",
    )),
    (AdmissionAssessment, (
        "mode", "request_digest", "permit_digest", "assessed_at", "not_before",
        "expires_at", "admitted_for", "missing_evidence", "readiness",
        "admission_digest",
    )),
    (BoundStep, (
        "step_no", "selector", "outcome", "operation_code", "fault_status",
        "commit", "rollback", "close", "pre_digest", "boundary_digests",
        "post_digest", "result_digest",
    )),
    (CaseEvidence, (
        "case_id", "matrix_id", "observation_digest",
        "reported_harness_input_hash", "reported_executor_reference",
        "disposition", "reason_code", "completion", "evidence_code", "cleanup",
        "evidence_availability", "steps",
    )),
    (EvidenceBundle, (
        "mode", "request_digest", "permit_digest", "admission_digest", "bound_at",
        "provenance_assurance", "cases", "readiness", "bundle_digest",
    )),
)


def _fail(code: IntegrationCode) -> None:
    raise IntegrationToolingError(code) from None


def _need(condition: bool, code: IntegrationCode = _INPUT) -> None:
    if not condition:
        _fail(code)


@contextmanager
def _errors(code: IntegrationCode, domain_error: type | None = None):
    try:
        yield
    except IntegrationToolingError as error:
        raise error from None
    except Exception as error:
        if (domain_error is not None and type(error) is domain_error
                and error.code in ("request-too-large", "capacity-unavailable")):
            _fail("integration-capacity")
        _fail(code)


def _hash(value: object, code: IntegrationCode = _INPUT) -> str:
    _need(type(value) is str and len(value) == 64
          and _HASH_RE.fullmatch(value) is not None, code)
    return value


def _uuid(value: object, code: IntegrationCode = _INPUT) -> str:
    _need(type(value) is str and len(value) == 36, code)
    with _errors(code):
        _need(str(UUID(value)) == value, code)
    return value


def _utc(value: object, code: IntegrationCode = _INPUT) -> str:
    _need(type(value) is str and len(value) == 20
          and _UTC_RE.fullmatch(value) is not None, code)
    with _errors(code):
        datetime.fromisoformat(value[:-1] + "+00:00")
    return value


def _literal(value: object, expected: str, code: IntegrationCode = _INPUT):
    _need(type(value) is str and value == expected, code)


def _cases(value: object, code: IntegrationCode = _INPUT):
    _need(type(value) is tuple and len(value) == 8, code)
    _need(all(type(item) is str and item == expected
              for item, expected in zip(value, SELECTED_CASES)), code)


def _h(label: str, value: bytes) -> str:
    return hashlib.sha256(label.encode("ascii") + b"\0" + value).hexdigest()


def _canonical(value: object, limit: int) -> bytes:
    """Only called on bounded, explicitly projected internal JSON values."""
    output = bytearray()
    encoder = json.JSONEncoder(
        ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False,
    )
    for chunk in encoder.iterencode(value):
        encoded = chunk.encode("utf-8")
        _need(len(output) + len(encoded) <= limit, "integration-capacity")
        output.extend(encoded)
    return bytes(output)


def _output_wire(value: object, tally_type: type | None = None, depth: int = 0):
    _need(depth <= 12)
    if value is None or type(value) is bool:
        return value
    if type(value) is str:
        _need(len(value) <= 128)
        return value
    if type(value) is int:
        _need(0 <= value <= _MAX_INT)
        return value
    if type(value) is tuple:
        _need(len(value) <= 64, "integration-capacity")
        return [_output_wire(item, tally_type, depth + 1) for item in value]
    for cls, names in _OUTPUT_FIELDS:
        if type(value) is cls:
            return {
                name: _output_wire(getattr(value, name), tally_type, depth + 1)
                for name in names
            }
    if tally_type is not None and type(value) is tally_type:
        return {
            name: _output_wire(getattr(value, name), tally_type, depth + 1)
            for name in ("attempts", "returns", "raises")
        }
    _fail(_INPUT)


def _record_digest(label, value, digest_field, limit, tally_type=None):
    wire = _output_wire(value, tally_type)
    del wire[digest_field]
    return _h(label, _canonical(wire, limit))


def _finish(label, value, digest_field, limit, tally_type=None):
    result = replace(value, **{
        digest_field: _record_digest(label, value, digest_field, limit, tally_type),
    })
    _canonical(_output_wire(result, tally_type), limit)
    return result


def _keys(value: object, names: tuple[str, ...]):
    _need(type(value) is dict and len(value) == len(names)
          and set(value) == set(names))


def prepare_request(
    *, enabled: bool = False, input: PreparationInput | None = None,
) -> Disabled | PreparedRequest:
    if enabled is not True:
        return Disabled(mode="disabled", code="integration-disabled")
    with _errors(_INPUT):
        _need(type(input) is PreparationInput)
        for document in (
            input.fixture_bytes, input.selection_bytes,
            input.artifact_bytes, input.manifest_bytes,
        ):
            _need(type(document) is bytes and len(document) > 0)
            _need(len(document) <= _MIB, "integration-capacity")
        _hash(input.declared_code_revision_hash)
        _hash(input.declared_design_revision_hash)
        _cases(input.case_ids)

        from operational_example import synthetic_scenario
        from operational_history import (
            GroupCommand, HistoryState, RecordedStamp, request_hash,
            validate_history,
        )
        from operational_records import (
            OperationalError, OperationalValidator, canonical_bytes,
            change_hash, decode_json,
        )
        from sql_contract import RetainedFormat, Selection
        from sql_migrations import check_artifact

        _need(type(input.validator) is OperationalValidator)
        with _errors("integration-format-invalid", OperationalError):
            retained = input.retained_format
            _need(type(retained) is RetainedFormat, "integration-format-invalid")
            _need(set(vars(retained)) == {
                "format_id", "operational_schema_hash", "catalog_schema_hash",
                "reader_hash", "canonicalizer_hash",
            }, "integration-format-invalid")
            retained_bytes = RetainedFormat.encoded(retained)
            _hash(input.validator.schema_hash, "integration-format-invalid")
            _need(retained.operational_schema_hash == input.validator.schema_hash,
                  "integration-format-invalid")

        with _errors(_INPUT, OperationalError):
            fixture = decode_json(input.fixture_bytes)
            selections = decode_json(input.selection_bytes)
            _need(canonical_bytes(fixture) == input.fixture_bytes
                  and canonical_bytes(selections) == input.selection_bytes)
            _keys(fixture, (
                "baseline", "correction", "baseline_stamp", "correction_stamp",
                "requires_record_uid", "evidence_record_uid", "effective_at",
            ))
            _keys(selections, ("baseline", "correction"))

            def command(document):
                _keys(document, (
                    "expected_store_generation", "expected_revisions", "request_id",
                    "actor_ref", "reason", "proposal",
                ))
                revisions = document["expected_revisions"]
                _need(type(revisions) is list and len(revisions) == 6)
                _need(all(type(pair) is list and len(pair) == 2 for pair in revisions))
                _need(type(document["proposal"]) is dict)
                return GroupCommand(
                    document["expected_store_generation"],
                    tuple(tuple(pair) for pair in revisions), document["request_id"],
                    document["actor_ref"], document["reason"],
                    canonical_bytes(document["proposal"]),
                )

            baseline, correction = command(fixture["baseline"]), command(fixture["correction"])
            stamps = []
            choices = []
            for name in ("baseline", "correction"):
                stamp = fixture[name + "_stamp"]
                _keys(stamp, ("change_seq", "recorded_at"))
                stamps.append(RecordedStamp(**stamp))
                choice = selections[name]
                _keys(choice, (
                    "namespace_uid", "use_case_uid", "binding_uid",
                    "expected_catalog_revision", "expected_assignment_revision",
                    "expected_binding_revision", "import_release",
                ))
                choices.append(Selection(**choice))
            generation = _uuid(baseline.expected_store_generation)
            _need(generation != _OLD_GENERATION)
            original = synthetic_scenario(
                fixture["baseline"]["proposal"]["release"]["document"],
                validator=input.validator, store_generation=generation,
            )
            _need(baseline == original.baseline and correction == original.correction)
            _need(stamps[0] == original.baseline_stamp
                  and stamps[1] == original.correction_stamp)
            for name in ("requires_record_uid", "evidence_record_uid", "effective_at"):
                _literal(fixture[name], getattr(original, name))
            b, c = choices
            _need((b.expected_catalog_revision, b.expected_assignment_revision,
                   b.expected_binding_revision, b.import_release) == (1, 0, 0, True))
            _need((c.expected_catalog_revision, c.expected_assignment_revision,
                   c.expected_binding_revision, c.import_release) == (1, 1, 1, False))
            _need((b.namespace_uid, b.use_case_uid, b.binding_uid)
                  == (c.namespace_uid, c.use_case_uid, c.binding_uid))
            committed = []
            previous = None
            for cmd, stamp in zip((baseline, correction), stamps):
                group = decode_json(cmd.proposal)
                group["change"] = {
                    "store_generation": cmd.expected_store_generation,
                    "change_seq": stamp.change_seq, "recorded_at": stamp.recorded_at,
                    "request_id": cmd.request_id, "actor_ref": cmd.actor_ref,
                    "reason": cmd.reason, "origin": "mock-import",
                    "request_hash": request_hash(cmd), "previous_hash": previous,
                }
                previous = change_hash(group)
                group["change"]["change_hash"] = previous
                committed.append(canonical_bytes(group))
            validate_history(HistoryState(generation, 25, tuple(committed)), input.validator)
            proposal = fixture["baseline"]["proposal"]
            identity = IdentityScope(
                generation, b.namespace_uid, b.use_case_uid, b.binding_uid,
                proposal["release"]["version_uid"],
                tuple(sorted(record["record_uid"] for record in proposal["records"])),
                baseline.request_id, correction.request_id,
            )
        with _errors("integration-artifact-invalid", OperationalError):
            check_artifact(
                sql_bytes=input.artifact_bytes, manifest_bytes=input.manifest_bytes,
            )
        result = PreparedRequest(
            _MODE, _CONTRACT, SELECTED_CASES,
            _h("qm-sql-prep-fixture-v1", input.fixture_bytes),
            _h("qm-sql-prep-selection-v1", input.selection_bytes),
            _h("qm-sql-prep-artifact-v1", input.artifact_bytes),
            _h("qm-sql-prep-manifest-v1", input.manifest_bytes),
            _h("qm-sql-prep-retained-v1", retained_bytes),
            hashlib.sha256(retained_bytes).hexdigest(),
            input.declared_code_revision_hash, input.declared_design_revision_hash,
            _ASSURANCE, identity, "0" * 64,
        )
        return _finish(
            "qm-sql-prep-request-v1", result, "request_digest", 16384,
        )


def _prepared(value: object) -> PreparedRequest:
    _need(type(value) is PreparedRequest)
    _literal(value.mode, _MODE)
    _literal(value.contract, _CONTRACT)
    _literal(value.fingerprint_assurance, _ASSURANCE)
    _cases(value.case_ids)
    for name in (
        "fixture_hash", "selection_hash", "artifact_hash", "manifest_hash",
        "retained_format_hash", "harness_retained_format_hash",
        "declared_code_revision_hash", "declared_design_revision_hash", "request_digest",
    ):
        _hash(getattr(value, name))
    scope = value.identity_scope
    _need(type(scope) is IdentityScope)
    for name in (
        "generation", "namespace_uid", "use_case_uid", "binding_uid",
        "catalog_version_uid", "baseline_request_id", "correction_request_id",
    ):
        _uuid(getattr(scope, name))
    _need(scope.generation != _OLD_GENERATION)
    _need(scope.baseline_request_id != scope.correction_request_id)
    _need(type(scope.record_uids) is tuple and len(scope.record_uids) == 6)
    for uid in scope.record_uids:
        _uuid(uid)
    _need(tuple(sorted(set(scope.record_uids))) == scope.record_uids)
    digest = _record_digest(
        "qm-sql-prep-request-v1", value, "request_digest", 16384,
    )
    _need(digest == value.request_digest, "integration-request-mismatch")
    _canonical(_output_wire(value), 16384)
    return value


def _permit(prepared, permit, now):
    if permit is None:
        _fail("integration-permit-required")
    code = "integration-permit-invalid"
    _need(type(permit) is MockPreparationPermit, code)
    _literal(permit.scope, _MODE, code)
    _hash(permit.request_digest, code)
    _cases(permit.case_ids, code)
    _utc(permit.not_before, code)
    _utc(permit.expires_at, code)
    _utc(now)
    _need(permit.not_before < permit.expires_at, code)
    _need(permit.request_digest == prepared.request_digest
          and permit.case_ids == prepared.case_ids, "integration-permit-mismatch")
    _need(permit.not_before <= now < permit.expires_at, "integration-permit-not-current")
    return _h("qm-sql-prep-permit-v1", _canonical(_output_wire(permit), 16384))


def _readiness(value):
    _need(type(value) is Readiness)
    _need(value.execution_permitted is False and value.activation_permitted is False)
    _need(type(value.open_levels) is tuple and len(value.open_levels) == 4)
    for level, expected in zip(value.open_levels, ("Q", "S", "R", "H")):
        _literal(level, expected)
    _need(type(value.blockers) is tuple and len(value.blockers) == len(_BLOCKERS))
    for blocker, expected in zip(value.blockers, _BLOCKERS):
        _need(type(blocker) is Blocker)
        _literal(blocker.code, expected.code)
        _literal(blocker.owner, expected.owner)


def admit_mock_request(
    *, enabled: bool = False, prepared: PreparedRequest | None = None,
    permit: MockPreparationPermit | None = None, now: UTC | None = None,
) -> Disabled | AdmissionAssessment:
    if enabled is not True:
        return Disabled(mode="disabled", code="integration-disabled")
    with _errors(_INPUT):
        prepared = _prepared(prepared)
        permit_digest = _permit(prepared, permit, now)
        result = AdmissionAssessment(
            _MODE, prepared.request_digest, permit_digest, now,
            permit.not_before, permit.expires_at, "local-evidence-preparation",
            SELECTED_CASES, _READINESS, "0" * 64,
        )
        return _finish(
            "qm-sql-prep-admission-v1", result, "admission_digest", 16384,
        )


def _admission(value, prepared, permit, permit_digest, now):
    _need(type(value) is AdmissionAssessment)
    _literal(value.mode, _MODE)
    _literal(value.admitted_for, "local-evidence-preparation")
    for name in ("request_digest", "permit_digest", "admission_digest"):
        _hash(getattr(value, name))
    for name in ("assessed_at", "not_before", "expires_at"):
        _utc(getattr(value, name))
    _cases(value.missing_evidence)
    _readiness(value.readiness)
    _need(value.request_digest == prepared.request_digest, "integration-request-mismatch")
    _need(value.permit_digest == permit_digest
          and value.not_before == permit.not_before
          and value.expires_at == permit.expires_at, "integration-permit-mismatch")
    _need(value.not_before <= value.assessed_at < value.expires_at
          and value.assessed_at <= now, "integration-permit-not-current")
    _need(value.admission_digest == _record_digest(
        "qm-sql-prep-admission-v1", value, "admission_digest", 16384,
    ), "integration-request-mismatch")
    _canonical(_output_wire(value), 16384)


# The following vocabularies and schemas are §15's public observation contract.
# No SQL interpretation, state reconstruction or private harness hashes occur.
_TABLES = tuple(sorted((
    "ChangeSet", "SourceIdentity", "CatalogVersion", "CatalogRevision", "Release",
    "ReleaseSource", "RecordContract", "UseCase", "AssignmentRevision",
    "SourceSnapshot", "Dataset", "DatasetState", "IngestRun", "CalculationRun",
    "ExecutionBinding", "BindingRevision", "ManagedRecord", "RecordRevision",
    "RecordSegment", "RelationshipEndpoint", "EvidenceLink", "DatasetRecord",
    "DatasetMember", "GroupHistory", "HistoryStatus", "AuditTarget",
    "MutationReceipt", "StoreState", "FormatRegistry",
)))
_PHASES = ("cleanup", "final", "first", "postcommit", "precommit", "selected", "setup", "stage")
_PORTS = ("aborted", "acknowledge", "admit", "check", "clock", "prepare")
_VERBS = ("insert", "select", "update")
_HARNESS_CODES = (
    "harness-disabled", "harness-input-invalid", "harness-factory-unavailable",
    "harness-model-invalid", "harness-observation-unavailable", "harness-capacity",
    "harness-fault-invalid", "harness-cancelled", "harness-cleanup-uncertain",
    "harness-operation-failed",
)
_OPERATION_CODES = (
    "validation-failed", "request-too-large", "contract-unsupported",
    "duplicate-json-key", "store-generation-conflict", "revision-conflict",
    "capacity-unavailable", "checkpoint-conflict", "recorded-time-conflict",
    "request-id-conflict", "immutable-reference-conflict", "identity-mismatch",
    "identity-collision", "integrity-mismatch", "history-unavailable",
    "source-declaration-mismatch", "release-unavailable", "lineage-mismatch",
    "effective-state-unavailable", "selector-invalid", "audit-unavailable",
    "commit-outcome-unknown", "transaction-state-invalid", "schema-incompatible",
    "authority-unavailable", "admission-denied", "assignment-conflict",
    "binding-conflict", "binding-unavailable", "storage-unavailable",
    "receipt-unavailable", "profile-denied", "harness-operation-failed",
)
_EVENTS = (
    "armed", "reached", "fired", "disarmed", "begin", "clock", "admit",
    "fence-check", "prepare", "commit-attempt", "commit-return", "acknowledge",
    "aborted", "rollback", "close", "unsupported",
)
_FAULTS = ("none", "armed", "unreached", "fired", "invalid")
_SELECTORS = ("B", "C", "I10", "I25", "L")
_OUTCOMES = ("returned", "raised", "not-started")

# Schedule metadata is for completeness/linkage only, not expected outcomes.
# Each tuple is selector, role, required fault phase (or None).
_SCHEDULES = (
    (("B", "target", None), ("I10", "inspection", None)),
    (("B", "setup", None), ("C", "target", None),
     ("I10", "inspection", None), ("I25", "inspection", None)),
    (("B", "setup", None), ("C", "target", "stage")),
    (("B", "setup", None), ("C", "target", "stage")),
    (("B", "setup", None), ("C", "target", "first")),
    (("B", "target", "postcommit"), ("L", "receipt", None)),
    (("B", "target", "precommit"),),
    (("B", "target", "postcommit"),),
)

# Public §15.4 fault sites: table, occurrence, counter/lifecycle vocabulary.
# These identify witnesses only, not expected operation results or row state.
_FAULT_SITES = (
    None, None,
    ("ChangeSet", 1, "insert"),
    ("MutationReceipt", 1, "insert"),
    ("StoreState", 1, "select"),
    (None, 1, "commit"),
    (None, 2, "fence-check"),
    (None, 3, "fence-check"),
)


class _Budget:
    def __init__(self, limit):
        self.limit = limit
        self.used = 0

    def add(self, size):
        _need(self.used + size <= self.limit, "integration-capacity")
        self.used += size


def _enum(*values):
    return ("enum", values)


def _integer(maximum=_MAX_INT, minimum=0):
    return ("int", minimum, maximum)


def _array(element, maximum, minimum=0):
    return ("array", element, minimum, maximum)


def _nullable(element):
    return ("nullable", element)


def _record(cls, **fields):
    return ("record", cls, tuple(fields.items()))


def _project(value, spec, budget):
    """Explicit allowlisted record traversal; never discover dataclass fields."""
    tag = spec[0]
    if tag == "nullable":
        if value is None:
            budget.add(4)
            return None
        return _project(value, spec[1], budget)
    if tag == "union":
        for member in spec[1:]:
            if type(value) is member[1]:
                return _project(value, member, budget)
        _fail(_EVIDENCE)
    if tag == "record":
        _need(type(value) is spec[1], _EVIDENCE)
        fields = spec[2]
        budget.add(2 + max(0, len(fields) - 1))
        result = {}
        for name, child in fields:
            budget.add(len(name) + 3)
            result[name] = _project(getattr(value, name), child, budget)
        return result
    if tag == "array":
        _need(type(value) is tuple, _EVIDENCE)
        _need(len(value) <= spec[3], "integration-capacity")
        _need(len(value) >= spec[2], _EVIDENCE)
        budget.add(2 + max(0, len(value) - 1))
        return [_project(child, spec[1], budget) for child in value]
    if tag == "pair":
        _need(type(value) is tuple and len(value) == 2, _EVIDENCE)
        budget.add(3)
        return [_project(value[0], spec[1], budget), _project(value[1], spec[2], budget)]
    if tag == "hash":
        _hash(value, _EVIDENCE)
    elif tag == "uuid":
        _uuid(value, _EVIDENCE)
        _need(value in spec[1], _EVIDENCE)
    elif tag == "int":
        _need(type(value) is int and spec[1] <= value <= spec[2], _EVIDENCE)
    elif tag == "enum":
        _need(type(value) is str and len(value) <= 128 and value in spec[1], _EVIDENCE)
    else:
        _fail(_EVIDENCE)
    budget.add(len(json.dumps(value, ensure_ascii=True, separators=(",", ":"))))
    return value


def _observation_schema(h, scope):
    count = _integer()
    calls = _integer(4128)
    hash_value = ("hash",)
    record_id = ("uuid", scope.record_uids)
    request_id = ("uuid", (scope.baseline_request_id, scope.correction_request_id))
    generation = ("uuid", (scope.generation, _OLD_GENERATION))
    head_id = ("uuid", (
        scope.catalog_version_uid, scope.use_case_uid, scope.binding_uid,
        *scope.record_uids,
    ))
    tally = _record(h.Tally, attempts=calls, returns=calls, raises=calls)
    table = _enum(*_TABLES)
    phase = _enum(*_PHASES)
    harness_code = _enum(*_HARNESS_CODES)
    operation_code = _nullable(_enum(*_OPERATION_CODES))
    outcome = _enum(*_OUTCOMES)
    selector = _enum(*_SELECTORS)
    fault = _enum(*_FAULTS)
    table_digest = _record(
        h.TableDigest, table=table, count=_integer(2048), hash=hash_value,
    )
    head = _record(
        h.Head, table=_enum("CatalogVersion", "UseCase", "ExecutionBinding", "ManagedRecord"),
        uid=head_id, revision=_nullable(count),
    )
    control = _record(
        h.ControlState, generation=generation, checkpoint=count,
        last_audit_hash=_nullable(hash_value),
    )
    receipt = _record(
        h.ReceiptBytes, request_id=request_id, length=_integer(_MIB), sha256=hash_value,
    )
    state = _record(
        h.StateSummary, tables=_array(table_digest, 29, 29), state_hash=hash_value,
        heads=_array(head, 2048), control=control, audit_count=_integer(2048),
        receipt_count=_integer(2048), receipt_bytes=_array(receipt, 2048),
    )
    snapshot = _record(
        h.SnapshotSummary, committed=state,
        active=_array(_record(h.ActiveSummary, session_no=_integer(6, 1), state=state), 1),
    )
    image = ("union",
             _record(h.Available, availability=_enum("available"), value=snapshot),
             _record(h.Unavailable, availability=_enum("unavailable"), code=harness_code))
    append = _record(
        h.AppendProjection, kind=_enum("append"), store_generation=generation,
        recorded_checkpoint=count, request_id=request_id,
        revisions=_array(("pair", record_id, count), 6, 6), change_hash=hash_value,
    )
    inspect = _record(
        h.InspectProjection, kind=_enum("inspect"),
        availability=_enum("available", "unavailable"), recorded_checkpoint=count,
        record_revision=_nullable(count), segment_no=_nullable(_integer(32, 1)),
        segment_length=_nullable(_integer(_MIB)), segment_sha256=_nullable(hash_value),
        quantity=_nullable(count),
    )
    lookup = _record(
        h.ReceiptProjection, kind=_enum("receipt"), presence=_enum("present", "missing"),
        length=_nullable(_integer(_MIB)), sha256=_nullable(hash_value),
    )
    result = _nullable(("union", append, inspect, lookup))
    sql_tally = _record(
        h.SqlTally, verb=_enum(*_VERBS), table=table, tally=tally,
    )
    port_tally = _record(
        h.PortTally, method=_enum(*_PORTS), phase=phase, tally=tally,
    )
    counters = _record(
        h.StepCounters, begin=tally, commit=tally, rollback=tally, close=tally,
        sql=_array(sql_tally, 87, 87), ports=_array(port_tally, 48, 48),
        first_storage_read=_nullable(table), sessions_opened=_integer(1),
        sessions_open_after=_integer(1), unsupported_statements=calls,
        suppressed_calls=calls, authority_source=_enum("original", "receipt"),
    )
    event = _record(
        h.Event, step_no=_integer(6, 1), ordinal=_integer(512, 1),
        kind=_enum(*_EVENTS), edge=_enum("attempt", "return", "raise", "notice"),
        phase=phase, table=_nullable(table), occurrence=_nullable(_integer(4128, 1)),
    )
    boundary = _record(
        h.BoundaryObservation, labels=_array(_enum("fault", "commit"), 2, 1),
        call_no=_integer(4128, 1), image=image,
    )
    step = _record(
        h.StepObservation, step_no=_integer(6, 1),
        role=_enum("setup", "target", "inspection", "receipt"),
        operation=_enum("append", "inspect", "lookup-receipt"), selector=selector,
        outcome=outcome, operation_code=operation_code, result=result, pre=image,
        boundaries=_array(boundary, 2), post=image, events=_array(event, 512),
        counters=counters, fault_status=fault,
    )
    terminal = _record(
        h.StepTerminal, step_no=_integer(6, 1), selector=selector, outcome=outcome,
        operation_code=operation_code, result_state=_enum("projected", "withheld", "none"),
        commit=tally, rollback=tally, close=tally,
        evidence=_enum("available", "unavailable"), fault_status=fault,
    )
    action = _enum("not-needed", "returned", "raised")
    cleanup = _record(
        h.CleanupDetail, disarm=action, unbind=action, dispose=action,
        extra_close=action, sessions_open_after=_nullable(_integer(1)),
    )
    header = dict(
        mode=_enum("mock-sql-only"), case_id=_enum(*SELECTED_CASES),
        matrix_id=_enum("TX03", "TX04", "TX05", "TX10"), input_hash=hash_value,
        retained_format_hash=hash_value, completion=_enum("complete", "stopped", "cancelled"),
        evidence_code=_nullable(harness_code), cleanup=_enum("closed", "uncertain"),
        cleanup_detail=cleanup,
    )
    return ("union",
            _record(h.DetailedObservation, **header, kind=_enum("detailed"),
                    steps=_array(step, 6), stopped_steps=_array(terminal, 6)),
            _record(h.CapacityObservation, **header, kind=_enum("capacity"),
                    steps=_array(terminal, 6), detail_availability=_enum("unavailable"),
                    detail_code=_enum("harness-capacity")))


def _tally(value):
    _need(value["returns"] + value["raises"] == value["attempts"], _EVIDENCE)
    return value["attempts"]


def _state(value, scope):
    _need(tuple(item["table"] for item in value["tables"]) == _TABLES, _EVIDENCE)
    counts = {item["table"]: item["count"] for item in value["tables"]}
    _need(counts["StoreState"] == 1, _EVIDENCE)
    _need(value["audit_count"] == counts["ChangeSet"]
          and value["receipt_count"] == counts["MutationReceipt"], _EVIDENCE)
    _need(len(value["receipt_bytes"]) == value["receipt_count"], _EVIDENCE)
    expected_ids = {
        "CatalogVersion": (scope.catalog_version_uid,),
        "UseCase": (scope.use_case_uid,), "ExecutionBinding": (scope.binding_uid,),
        "ManagedRecord": scope.record_uids,
    }
    head_keys = []
    head_counts = {name: 0 for name in expected_ids}
    for head in value["heads"]:
        _need(head["uid"] in expected_ids[head["table"]], _EVIDENCE)
        head_keys.append((head["table"], head["uid"]))
        head_counts[head["table"]] += 1
    _need(head_keys == sorted(head_keys), _EVIDENCE)
    _need(all(head_counts[name] == counts[name] for name in head_counts), _EVIDENCE)
    receipt_keys = [item["request_id"] for item in value["receipt_bytes"]]
    _need(receipt_keys == sorted(receipt_keys), _EVIDENCE)
    return sum(counts.values())


def _image(value, scope):
    if value["availability"] == "unavailable":
        return False
    snapshot = value["value"]
    rows = _state(snapshot["committed"], scope)
    for active in snapshot["active"]:
        rows += _state(active["state"], scope)
    _need(rows <= 2048, "integration-capacity")
    return True


def _operation(value, terminal=False, capacity=False):
    outcome, code = value["outcome"], value["operation_code"]
    result = value.get("result")
    if outcome == "raised":
        _need(code is not None and result is None, _EVIDENCE)
    elif outcome == "not-started":
        _need(code is None and result is None, _EVIDENCE)
    else:
        _need(code is None, _EVIDENCE)
    if terminal:
        _need(value["evidence"] == "unavailable", _EVIDENCE)
        if capacity:
            _need(value["result_state"] == ("withheld" if outcome == "returned" else "none"),
                  _EVIDENCE)
        else:
            _need(outcome == "not-started" and value["result_state"] == "none", _EVIDENCE)
        for name in ("commit", "rollback", "close"):
            _tally(value[name])
        return
    if result is None:
        return
    _need(outcome == "returned" and result["kind"] == {
        "append": "append", "inspect": "inspect", "lookup-receipt": "receipt",
    }[value["operation"]], _EVIDENCE)
    if result["kind"] == "append":
        revisions = result["revisions"]
        _need(revisions == sorted(revisions) and len({pair[0] for pair in revisions}) == 6,
              _EVIDENCE)
    elif result["kind"] == "inspect":
        segment = ("segment_length", "segment_sha256", "quantity")
        if result["availability"] == "available":
            _need(all(result[name] is not None for name in (
                "record_revision", "segment_no", *segment,
            )), _EVIDENCE)
        else:
            _need(all(result[name] is None for name in segment), _EVIDENCE)
    else:
        present = result["presence"] == "present"
        _need((result["length"] is not None) == present
              and (result["sha256"] is not None) == present, _EVIDENCE)


def _counters(value):
    _need(tuple((item["verb"], item["table"]) for item in value["sql"])
          == tuple((verb, table) for verb in _VERBS for table in _TABLES), _EVIDENCE)
    _need(tuple((item["method"], item["phase"]) for item in value["ports"])
          == tuple((method, phase) for method in _PORTS for phase in _PHASES), _EVIDENCE)
    total = sum(_tally(value[name]) for name in ("begin", "commit", "rollback", "close"))
    cleanup = value["rollback"]["attempts"] + value["close"]["attempts"]
    for item in value["sql"]:
        total += _tally(item["tally"])
    for item in value["ports"]:
        attempts = _tally(item["tally"])
        total += attempts
        if item["phase"] == "cleanup":
            cleanup += attempts
    _need(value["sessions_open_after"] <= value["sessions_opened"]
          and value["sessions_opened"] <= value["begin"]["returns"], _EVIDENCE)
    _need(value["begin"]["attempts"] <= 1 and value["commit"]["attempts"] <= 1, _EVIDENCE)
    return total + value["suppressed_calls"], cleanup


def _terminal_counts(step):
    """Only count calls actually represented by a terminal's three tallies."""
    cleanup = step["rollback"]["attempts"] + step["close"]["attempts"]
    return step["commit"]["attempts"] + cleanup, cleanup


def _call_budget(total, cleanup):
    _need(total <= 4128 and cleanup <= 32 and total - cleanup <= 4096,
          "integration-capacity")


def _cleanup_raises(counters, terminal=False):
    if counters["rollback"]["raises"] or counters["close"]["raises"]:
        return True
    return not terminal and any(
        item["tally"]["raises"]
        for item in counters["ports"]
        if item["phase"] == "cleanup" or item["method"] == "aborted"
    )


def _cleanup_header(value, raised):
    if raised:
        _need(value["cleanup"] == "uncertain"
              and value["completion"] != "complete"
              and value["evidence_code"] == "harness-cleanup-uncertain", _EVIDENCE)


def _observation(value, case_index, prepared):
    scope = prepared.identity_scope
    _need(value["case_id"] == SELECTED_CASES[case_index]
          and value["matrix_id"] == SELECTED_CASES[case_index].split("-")[0].upper(),
          _EVIDENCE)
    _need(value["retained_format_hash"] == prepared.harness_retained_format_hash, _EVIDENCE)
    detail = value["kind"] == "detailed"
    steps = value["steps"]
    stopped = value["stopped_steps"] if detail else []
    _need(len(steps) + len(stopped) <= 6, "integration-capacity")
    schedule = _SCHEDULES[case_index]
    allocated = sorted((*steps, *stopped), key=lambda item: item["step_no"])
    _need(len(allocated) <= len(schedule), _EVIDENCE)
    _need([step["step_no"] for step in allocated] == list(range(1, len(allocated) + 1)),
          _EVIDENCE)
    _need([step["step_no"] for step in steps] == sorted(step["step_no"] for step in steps),
          _EVIDENCE)
    _need([step["step_no"] for step in stopped]
          == sorted(step["step_no"] for step in stopped), _EVIDENCE)
    for step, expected in zip(allocated, schedule):
        _need(step["selector"] == expected[0], _EVIDENCE)
    cleanup = value["cleanup_detail"]
    cleanup_closed = cleanup["sessions_open_after"] == 0 and all(
        cleanup[name] != "raised" for name in ("disarm", "unbind", "dispose", "extra_close")
    )
    if value["cleanup"] == "closed":
        _need(cleanup_closed, _EVIDENCE)
    complete = value["completion"] == "complete"
    if complete:
        _need(value["evidence_code"] is None and value["cleanup"] == "closed"
              and detail and not stopped and len(steps) == len(schedule), _EVIDENCE)
    else:
        _need(value["evidence_code"] is not None, _EVIDENCE)
    if not detail:
        _need(value["evidence_code"] in ("harness-capacity", "harness-cleanup-uncertain"),
              _EVIDENCE)
    available = detail and complete and value["evidence_code"] is None and cleanup_closed
    event_ordinals = []
    call_total = cleanup_total = 0
    for step in stopped:
        _operation(step, terminal=True)
        calls, cleanup_calls = _terminal_counts(step)
        call_total += calls
        cleanup_total += cleanup_calls
        _cleanup_header(value, _cleanup_raises(step, terminal=True))
        available = False
    if not detail:
        for step in steps:
            _operation(step, terminal=True, capacity=True)
            calls, cleanup_calls = _terminal_counts(step)
            call_total += calls
            cleanup_total += cleanup_calls
            _cleanup_header(value, _cleanup_raises(step, terminal=True))
        _call_budget(call_total, cleanup_total)
        return False
    for step in steps:
        expected = schedule[step["step_no"] - 1]
        _need(step["role"] == expected[1], _EVIDENCE)
        _need(step["operation"] == (
            "append" if step["selector"] in ("B", "C")
            else "lookup-receipt" if step["selector"] == "L" else "inspect"
        ), _EVIDENCE)
        _operation(step)
        if step["outcome"] == "not-started" or (
            step["outcome"] == "returned" and step["result"] is None
        ):
            available = False
            _need(not complete, _EVIDENCE)
        for image in (step["pre"], step["post"]):
            if not _image(image, scope):
                available = False
                _need(not complete, _EVIDENCE)
        previous_call = 0
        for boundary in step["boundaries"]:
            _need(boundary["labels"] in (["fault"], ["commit"], ["fault", "commit"]),
                  _EVIDENCE)
            _need(boundary["call_no"] > previous_call, _EVIDENCE)
            previous_call = boundary["call_no"]
            if not _image(boundary["image"], scope):
                available = False
                _need(not complete, _EVIDENCE)
        forwarded, cleanup_calls = _counters(step["counters"])
        call_total += forwarded
        cleanup_total += cleanup_calls
        _cleanup_header(value, _cleanup_raises(step["counters"]))
        authority = "receipt" if case_index == 5 and step["selector"] == "L" else "original"
        _need(step["counters"]["authority_source"] == authority, _EVIDENCE)
        for event in step["events"]:
            _need(event["step_no"] == step["step_no"], _EVIDENCE)
            event_ordinals.append(event["ordinal"])
    _need(len(event_ordinals) <= 512, "integration-capacity")
    _need(event_ordinals == list(range(1, len(event_ordinals) + 1)), _EVIDENCE)
    _call_budget(call_total, cleanup_total)
    return available


def _fault_witnesses(step, case_index, phase, fault_events):
    """Check observable witness identity/order, without interpreting effects."""
    if [event["kind"] for event in fault_events] != [
        "armed", "reached", "fired", "disarmed",
    ]:
        return False
    armed, reached, fired, disarmed = fault_events
    if not (armed["ordinal"] < reached["ordinal"]
            < fired["ordinal"] < disarmed["ordinal"]):
        return False
    for event in (armed, disarmed):
        if (event["edge"] != "notice" or event["phase"] != "setup"
                or event["table"] is not None or event["occurrence"] is not None):
            return False
    table, occurrence, site = _FAULT_SITES[case_index]
    for event in (reached, fired):
        if (event["edge"] != "notice" or event["phase"] != phase
                or event["table"] != table or event["occurrence"] != occurrence):
            return False
    if table is not None:
        # SQL calls are deliberately absent from the lifecycle event stream.
        return any(
            item["verb"] == site and item["table"] == table
            and item["tally"]["attempts"] >= occurrence
            for item in step["counters"]["sql"]
        )
    attempt_kind = "commit-attempt" if site == "commit" else site
    finish_kind = "commit-return" if site == "commit" else site
    attempts = [
        event for event in step["events"]
        if event["kind"] == attempt_kind and event["edge"] == "attempt"
        and event["phase"] == phase and event["table"] is None
        and event["occurrence"] == occurrence
    ]
    finishes = [
        event for event in step["events"]
        if event["kind"] == finish_kind and event["edge"] in ("return", "raise")
        and event["phase"] == phase and event["table"] is None
        and event["occurrence"] == occurrence
    ]
    if len(attempts) != 1 or len(finishes) != 1:
        return False
    attempt, finish = attempts[0], finishes[0]
    if site == "commit":
        # Unknown-commit firing is observed after the actual delegate outcome.
        return (reached["ordinal"] < attempt["ordinal"] < finish["ordinal"]
                < fired["ordinal"] < disarmed["ordinal"])
    # A fence-denial fault fires before its matching forwarded check.
    return (fired["ordinal"] < attempt["ordinal"] < finish["ordinal"]
            < disarmed["ordinal"])


def _pass_allowed(value, case_index, available):
    if not (available and value["kind"] == "detailed"
            and value["completion"] == "complete" and value["evidence_code"] is None
            and value["cleanup"] == "closed" and not value["stopped_steps"]):
        return False
    if len(value["steps"]) != len(_SCHEDULES[case_index]):
        return False
    for step, expected in zip(value["steps"], _SCHEDULES[case_index]):
        counters = step["counters"]
        if (step["outcome"] == "not-started" or counters["unsupported_statements"]
                or counters["suppressed_calls"] or counters["sessions_open_after"] != 0
                or _cleanup_raises(counters)
                or (step["outcome"] == "returned" and step["result"] is None)):
            return False
        labels = [label for boundary in step["boundaries"] for label in boundary["labels"]]
        if labels.count("commit") != counters["commit"]["attempts"]:
            return False
        fault_phase = expected[2]
        fault_events = [event for event in step["events"]
                        if event["kind"] in ("armed", "reached", "fired", "disarmed")]
        if fault_phase is None:
            if step["fault_status"] != "none" or "fault" in labels or fault_events:
                return False
        else:
            if step["fault_status"] != "fired" or labels.count("fault") != 1:
                return False
            if not _fault_witnesses(step, case_index, fault_phase, fault_events):
                return False
    return True


def _disposition(entry, observation, case_index, available):
    code = "integration-disposition-invalid"
    _need(type(entry.disposition) is str and type(entry.reason_code) is str, code)
    reasons = {
        "PASS": ("executor-pass",), "FAIL": ("executor-fail",),
        "NOT RUN": ("executor-not-run",), "N/A": ("executor-not-applicable",),
        "BLOCKED": (
            "executor-blocked", "evidence-incomplete", "capacity",
            "evidence-unavailable", "cleanup-uncertain", "fault-unreached",
        ),
    }
    _need(entry.disposition in reasons and entry.reason_code in reasons[entry.disposition],
          code)
    if entry.disposition == "PASS":
        _need(_pass_allowed(observation, case_index, available), code)


def _image_digest(image):
    if image["availability"] == "unavailable":
        return None
    return _h("qm-sql-prep-snapshot-v1", _canonical(image["value"], 262144))


def _bound_steps(raw, wire):
    result = []
    detailed = wire["kind"] == "detailed"
    for original, step in zip(raw.steps, wire["steps"]):
        if detailed:
            counters = original.counters
            before, after = _image_digest(step["pre"]), _image_digest(step["post"])
            boundaries = tuple(
                _image_digest(boundary["image"]) for boundary in step["boundaries"]
                if boundary["image"]["availability"] == "available"
            )
            projection = None if step["result"] is None else _h(
                "qm-sql-prep-result-v1", _canonical(step["result"], 262144),
            )
        else:
            counters = original
            before = after = projection = None
            boundaries = ()
        result.append(BoundStep(
            step["step_no"], step["selector"], step["outcome"], step["operation_code"],
            step["fault_status"], counters.commit, counters.rollback, counters.close,
            before, boundaries, after, projection,
        ))
    if detailed:
        for original, step in zip(raw.stopped_steps, wire["stopped_steps"]):
            result.append(BoundStep(
                step["step_no"], step["selector"], step["outcome"], step["operation_code"],
                step["fault_status"], original.commit, original.rollback, original.close,
                None, (), None, None,
            ))
    return tuple(sorted(result, key=lambda step: step.step_no))


def bind_mock_evidence(
    *, enabled: bool = False, prepared: PreparedRequest | None = None,
    permit: MockPreparationPermit | None = None,
    admission: AdmissionAssessment | None = None, now: UTC | None = None,
    entries: tuple[EvidenceEntry, ...] | None = None,
) -> Disabled | EvidenceBundle:
    if enabled is not True:
        return Disabled(mode="disabled", code="integration-disabled")
    with _errors(_EVIDENCE):
        if entries is None:
            _fail("integration-evidence-missing")
        _need(type(entries) is tuple, _EVIDENCE)
        _need(len(entries) <= 8, _EVIDENCE)
        # Inspect bounded outer types before interpreting any payload.
        for entry in entries:
            _need(type(entry) is EvidenceEntry and type(entry.link) is EvidenceLink, _EVIDENCE)
        prepared = _prepared(prepared)
        permit_digest = _permit(prepared, permit, now)
        _admission(admission, prepared, permit, permit_digest, now)
        from sql_validation_harness import (
            AppendProjection, Available, BoundaryObservation, CapacityObservation,
            CleanupDetail, ControlState, DetailedObservation, Event, Head,
            InspectProjection, PortTally, ReceiptBytes, ReceiptProjection,
            SnapshotSummary, StateSummary, ActiveSummary, StepCounters,
            StepObservation, StepTerminal, TableDigest, Tally, SqlTally, Unavailable,
        )

        # A local namespace of the explicitly imported public DTOs only.
        # No module-owned runner, schedules, validators or private helpers.
        class ObservationTypes:
            pass

        types = ObservationTypes()
        for name, cls in (
            ("AppendProjection", AppendProjection), ("Available", Available),
            ("BoundaryObservation", BoundaryObservation),
            ("CapacityObservation", CapacityObservation), ("CleanupDetail", CleanupDetail),
            ("ControlState", ControlState), ("DetailedObservation", DetailedObservation),
            ("Event", Event), ("Head", Head), ("InspectProjection", InspectProjection),
            ("PortTally", PortTally), ("ReceiptBytes", ReceiptBytes),
            ("ReceiptProjection", ReceiptProjection), ("SnapshotSummary", SnapshotSummary),
            ("StateSummary", StateSummary), ("ActiveSummary", ActiveSummary),
            ("StepCounters", StepCounters), ("StepObservation", StepObservation),
            ("StepTerminal", StepTerminal), ("TableDigest", TableDigest), ("Tally", Tally),
            ("SqlTally", SqlTally), ("Unavailable", Unavailable),
        ):
            setattr(types, name, cls)
        schema = _observation_schema(types, prepared.identity_scope)
        seen = set()
        validated = []
        total_bytes = 0
        for entry in entries:
            link = entry.link
            _need(type(link.case_id) is str and link.case_id in SELECTED_CASES, _EVIDENCE)
            _need(link.case_id not in seen, _EVIDENCE)
            seen.add(link.case_id)
            for name in ("request_digest", "observation_digest", "executor_reference"):
                _hash(getattr(link, name), _EVIDENCE)
            budget = _Budget(262144)
            observation = _project(entry.observation, schema, budget)
            index = SELECTED_CASES.index(link.case_id)
            available = _observation(observation, index, prepared)
            encoded = _canonical(observation, 262144)
            total_bytes += len(encoded)
            _need(total_bytes <= 2097152, "integration-capacity")
            digest = _h("qm-sql-prep-observation-v1", encoded)
            _need(link.request_digest == prepared.request_digest
                  and link.case_id == observation["case_id"]
                  and link.observation_digest == digest, _EVIDENCE)
            validated.append((entry, observation, available, digest, index))
        if len(entries) < 8:
            _fail("integration-evidence-missing")
        _need(tuple(entry.link.case_id for entry in entries) == SELECTED_CASES, _EVIDENCE)
        # Disposition assertions are interpreted only after every observation.
        for entry, observation, available, digest, index in validated:
            _disposition(entry, observation, index, available)
        cases = tuple(CaseEvidence(
            observation["case_id"], observation["matrix_id"], digest,
            observation["input_hash"], entry.link.executor_reference,
            entry.disposition, entry.reason_code, observation["completion"],
            observation["evidence_code"], observation["cleanup"],
            "available" if available else "unavailable",
            _bound_steps(entry.observation, observation),
        ) for entry, observation, available, digest, index in validated)
        bundle = EvidenceBundle(
            _MODE, prepared.request_digest, permit_digest, admission.admission_digest,
            now, "executor-reported-not-attested", cases, _READINESS, "0" * 64,
        )
        return _finish(
            "qm-sql-prep-bundle-v1", bundle, "bundle_digest", 65536, Tally,
        )
