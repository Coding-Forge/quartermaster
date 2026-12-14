"""Explicit, driver-free serial composition of the INTERNAL §15 mock cases.

Nothing runs on import. Supply every collaborator and synthetic_only=True to
run_case. This module contains neither a SQL interpreter nor an expected-state
oracle. Its snapshots describe an injected model, not SQL qualification.

Public record constructors are deliberately inert. Untrusted input, observer
records, notices and collaborator results are checked at the runner boundary.
Raw/collaborator records have no diagnostic repr. Outputs contain only the
closed safe projections below; no logging or serialization sink is installed.
"""

from dataclasses import dataclass, field, fields, is_dataclass, replace
import hashlib
import json
import re
from typing import Any, Callable, Generic, Literal, Protocol, TypeAlias, TypeVar
from uuid import UUID

from operational_example import SyntheticScenario, synthetic_scenario
from operational_history import (
    GroupCommand, HistoryState, Inspection, MutationResult, RecordedStamp, request_hash,
    validate_history,
)
from operational_records import (
    MAX_INTEGER, OperationalError, OperationalValidator, canonical_bytes,
    change_hash, decode_json, digest,
)
from sql_contract import (
    FORMAT, PHYSICAL_VERSION, AuthorityFence, CurrentAdmission, RetainedFormat,
    Selection,
)
from sql_repository import (
    SqlClock, SqlDependencies, SqlGroupTransaction, SqlHistoryRepository,
    _COLUMNS, _SAFE_CODES, append_group,
)


CaseId: TypeAlias = Literal[
    "tx03-baseline-control", "tx03-correction-control",
    "tx03-baseline-audit", "tx03-correction-audit",
    "tx03-baseline-projection", "tx03-correction-projection",
    "tx03-baseline-receipt", "tx03-correction-receipt",
    "tx03-baseline-closure", "tx03-correction-closure",
    "tx04-append-old-generation", "tx04-inspect-old-generation",
    "tx04-receipt-old-generation", "tx05-unknown-not-published",
    "tx05-unknown-published", "tx05-acknowledgement-lost",
    "tx05-missing-then-unavailable", "tx10-append-first-fence",
    "tx10-append-precommit-fence", "tx10-append-postcommit-fence",
    "tx10-inspect-first-fence", "tx10-inspect-final-fence",
    "tx10-receipt-first-fence", "tx10-receipt-final-fence",
]
CASE_IDS: tuple[CaseId, ...] = (
    "tx03-baseline-control", "tx03-correction-control",
    "tx03-baseline-audit", "tx03-correction-audit",
    "tx03-baseline-projection", "tx03-correction-projection",
    "tx03-baseline-receipt", "tx03-correction-receipt",
    "tx03-baseline-closure", "tx03-correction-closure",
    "tx04-append-old-generation", "tx04-inspect-old-generation",
    "tx04-receipt-old-generation", "tx05-unknown-not-published",
    "tx05-unknown-published", "tx05-acknowledgement-lost",
    "tx05-missing-then-unavailable", "tx10-append-first-fence",
    "tx10-append-precommit-fence", "tx10-append-postcommit-fence",
    "tx10-inspect-first-fence", "tx10-inspect-final-fence",
    "tx10-receipt-first-fence", "tx10-receipt-final-fence",
)
Phase: TypeAlias = Literal[
    "setup", "first", "stage", "selected", "precommit", "postcommit",
    "final", "cleanup",
]
Method: TypeAlias = Literal[
    "begin", "fetch", "execute", "commit", "rollback", "close", "clock",
    "admit", "check", "prepare", "acknowledge", "aborted",
]
SqlVerb: TypeAlias = Literal["select", "insert", "update"]
HarnessCode: TypeAlias = Literal[
    "harness-disabled", "harness-input-invalid", "harness-factory-unavailable",
    "harness-model-invalid", "harness-observation-unavailable", "harness-capacity",
    "harness-fault-invalid", "harness-cancelled", "harness-cleanup-uncertain",
    "harness-operation-failed",
]
Cell: TypeAlias = bool | int | str | bytes | None
_PHASES = ("cleanup", "final", "first", "postcommit", "precommit", "selected", "setup", "stage")
_PORTS = ("aborted", "acknowledge", "admit", "check", "clock", "prepare")
_VERBS = ("insert", "select", "update")
_OLD_GENERATION = "00000000-0000-4000-8000-000000000099"
_PRECEDENCE: tuple[HarnessCode, ...] = (
    "harness-cleanup-uncertain", "harness-capacity", "harness-fault-invalid",
    "harness-model-invalid", "harness-observation-unavailable",
    "harness-factory-unavailable", "harness-cancelled",
)
_HASH = re.compile(r"[0-9a-f]{64}")
_T = TypeVar("_T")


@dataclass(frozen=True, slots=True, repr=False)
class HarnessInput:
    case_id: CaseId
    scenario: SyntheticScenario
    baseline_selection: Selection
    correction_selection: Selection
    validator: OperationalValidator
    retained_format: RetainedFormat
    synthetic_only: bool = False


class RunControl(Protocol):
    def cancelled(self) -> bool: ...


@dataclass(frozen=True, slots=True, repr=False)
class TableRows:
    table: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]


StateImage: TypeAlias = tuple[TableRows, ...]


@dataclass(frozen=True, slots=True, repr=False)
class ActiveImage:
    session_no: int
    closed: bool
    tables: StateImage


@dataclass(frozen=True, slots=True, repr=False)
class ModelSnapshot:
    model_identity: object
    committed: StateImage
    active: tuple[ActiveImage, ...]


@dataclass(frozen=True, slots=True)
class StepContext:
    step_no: int
    role: Literal["setup", "target", "inspection", "receipt"]
    operation: Literal["append", "inspect", "lookup-receipt"]
    selector: Literal["B", "C", "I10", "I25", "L"]
    authority_source: Literal["original", "receipt"]
    target_dataset_uid: str
    supplied_generation: str


@dataclass(frozen=True, slots=True)
class CallSite:
    step_no: int
    call_no: int
    method: Method
    phase: Phase
    table: str | None
    verb: SqlVerb | None
    occurrence: int


@dataclass(frozen=True, slots=True)
class FaultNotice:
    call_no: int
    kind: Literal["reached", "fired", "unsupported"]


@dataclass(frozen=True, slots=True)
class InsertError:
    table: Literal["ChangeSet", "RecordSegment", "MutationReceipt"]
    kind: Literal["insert-error"] = field(default="insert-error", init=False)


@dataclass(frozen=True, slots=True)
class RemoveStagedMember:
    kind: Literal["remove-staged-member"] = field(default="remove-staged-member", init=False)


@dataclass(frozen=True, slots=True)
class OldGeneration:
    kind: Literal["old-generation"] = field(default="old-generation", init=False)


@dataclass(frozen=True, slots=True)
class UnknownCommit:
    publish: bool
    kind: Literal["unknown-commit"] = field(default="unknown-commit", init=False)


@dataclass(frozen=True, slots=True)
class AcknowledgeFalse:
    kind: Literal["acknowledge-false"] = field(default="acknowledge-false", init=False)


@dataclass(frozen=True, slots=True)
class FenceFalse:
    phase: Literal["first", "precommit", "postcommit", "final"]
    kind: Literal["fence-false"] = field(default="fence-false", init=False)


@dataclass(frozen=True, slots=True)
class ReceiptFetchError:
    kind: Literal["receipt-fetch-error"] = field(default="receipt-fetch-error", init=False)


FaultSpec: TypeAlias = (
    InsertError | RemoveStagedMember | OldGeneration | UnknownCommit
    | AcknowledgeFalse | FenceFalse | ReceiptFetchError
)


class ModelObserver(Protocol):
    model_identity: object

    def capture(self) -> ModelSnapshot: ...


class SerialFaultController(Protocol):
    model_identity: object

    def bind_step(self, context: StepContext,
                  witness: Callable[[FaultNotice], None]) -> None: ...
    def arm(self, spec: FaultSpec) -> None: ...
    def before_call(self, site: CallSite) -> None: ...
    def after_call(self, site: CallSite,
                   disposition: Literal["returned", "raised"]) -> None: ...
    def disarm(self) -> None: ...
    def unbind_step(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class ReceiptAuthority:
    admission: CurrentAdmission
    fence: AuthorityFence
    generation: str
    synthetic_reconciled: Literal[True]


@dataclass(frozen=True, slots=True, repr=False)
class SyntheticCase:
    model_identity: object
    dependencies: SqlDependencies
    observer: ModelObserver
    faults: SerialFaultController
    receipt_authority: ReceiptAuthority | None
    dispose: Callable[[], None]


class SyntheticCaseFactory(Protocol):
    def create(self, input: HarnessInput) -> SyntheticCase: ...


@dataclass(frozen=True, slots=True)
class Available(Generic[_T]):
    value: _T
    availability: Literal["available"] = field(default="available", init=False)


@dataclass(frozen=True, slots=True)
class Unavailable:
    code: HarnessCode
    availability: Literal["unavailable"] = field(default="unavailable", init=False)


Evidence: TypeAlias = Available[_T] | Unavailable


@dataclass(frozen=True, slots=True)
class TableDigest:
    table: str
    count: int
    hash: str


@dataclass(frozen=True, slots=True)
class Head:
    table: Literal["CatalogVersion", "UseCase", "ExecutionBinding", "ManagedRecord"]
    uid: str
    revision: int | None


@dataclass(frozen=True, slots=True)
class ControlState:
    generation: str
    checkpoint: int
    last_audit_hash: str | None


@dataclass(frozen=True, slots=True)
class ReceiptBytes:
    request_id: str
    length: int
    sha256: str


@dataclass(frozen=True, slots=True)
class StateSummary:
    tables: tuple[TableDigest, ...]
    state_hash: str
    heads: tuple[Head, ...]
    control: ControlState
    audit_count: int
    receipt_count: int
    receipt_bytes: tuple[ReceiptBytes, ...]


@dataclass(frozen=True, slots=True)
class ActiveSummary:
    session_no: int
    state: StateSummary


@dataclass(frozen=True, slots=True)
class SnapshotSummary:
    committed: StateSummary
    active: tuple[ActiveSummary, ...]


@dataclass(frozen=True, slots=True)
class Tally:
    attempts: int = 0
    returns: int = 0
    raises: int = 0


@dataclass(frozen=True, slots=True)
class SqlTally:
    verb: SqlVerb
    table: str
    tally: Tally


@dataclass(frozen=True, slots=True)
class PortTally:
    method: str
    phase: Phase
    tally: Tally


@dataclass(frozen=True, slots=True)
class StepCounters:
    begin: Tally
    commit: Tally
    rollback: Tally
    close: Tally
    sql: tuple[SqlTally, ...]
    ports: tuple[PortTally, ...]
    first_storage_read: str | None
    sessions_opened: int
    sessions_open_after: int
    unsupported_statements: int
    suppressed_calls: int
    authority_source: Literal["original", "receipt"]


@dataclass(frozen=True, slots=True)
class AppendProjection:
    store_generation: str
    recorded_checkpoint: int
    request_id: str
    revisions: tuple[tuple[str, int], ...]
    change_hash: str
    kind: Literal["append"] = field(default="append", init=False)


@dataclass(frozen=True, slots=True)
class InspectProjection:
    availability: Literal["available", "unavailable"]
    recorded_checkpoint: int
    record_revision: int | None
    segment_no: int | None
    segment_length: int | None
    segment_sha256: str | None
    quantity: int | None
    kind: Literal["inspect"] = field(default="inspect", init=False)


@dataclass(frozen=True, slots=True)
class ReceiptProjection:
    presence: Literal["present", "missing"]
    length: int | None
    sha256: str | None
    kind: Literal["receipt"] = field(default="receipt", init=False)


ResultProjection: TypeAlias = AppendProjection | InspectProjection | ReceiptProjection


@dataclass(frozen=True, slots=True)
class Event:
    step_no: int
    ordinal: int
    kind: str
    edge: Literal["attempt", "return", "raise", "notice"]
    phase: Phase
    table: str | None
    occurrence: int | None


@dataclass(frozen=True, slots=True)
class BoundaryObservation:
    labels: tuple[Literal["fault", "commit"], ...]
    call_no: int
    image: Evidence[SnapshotSummary]


@dataclass(frozen=True, slots=True)
class StepObservation:
    step_no: int
    role: Literal["setup", "target", "inspection", "receipt"]
    operation: Literal["append", "inspect", "lookup-receipt"]
    selector: Literal["B", "C", "I10", "I25", "L"]
    outcome: Literal["returned", "raised", "not-started"]
    operation_code: str | None
    result: ResultProjection | None
    pre: Evidence[SnapshotSummary]
    boundaries: tuple[BoundaryObservation, ...]
    post: Evidence[SnapshotSummary]
    events: tuple[Event, ...]
    counters: StepCounters
    fault_status: Literal["none", "armed", "unreached", "fired", "invalid"]


@dataclass(frozen=True, slots=True)
class StepTerminal:
    step_no: int
    selector: Literal["B", "C", "I10", "I25", "L"]
    outcome: Literal["returned", "raised", "not-started"]
    operation_code: str | None
    result_state: Literal["projected", "withheld", "none"]
    commit: Tally
    rollback: Tally
    close: Tally
    evidence: Literal["available", "unavailable"]
    fault_status: Literal["none", "armed", "unreached", "fired", "invalid"]


@dataclass(frozen=True, slots=True)
class CleanupDetail:
    disarm: Literal["not-needed", "returned", "raised"]
    unbind: Literal["not-needed", "returned", "raised"]
    dispose: Literal["not-needed", "returned", "raised"]
    extra_close: Literal["not-needed", "returned", "raised"]
    sessions_open_after: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservationHeader:
    mode: Literal["mock-sql-only"]
    case_id: CaseId
    matrix_id: Literal["TX03", "TX04", "TX05", "TX10"]
    input_hash: str
    retained_format_hash: str
    completion: Literal["complete", "stopped", "cancelled"]
    evidence_code: HarnessCode | None
    cleanup: Literal["closed", "uncertain"]
    cleanup_detail: CleanupDetail


@dataclass(frozen=True, slots=True, kw_only=True)
class DetailedObservation(ObservationHeader):
    steps: tuple[StepObservation, ...]
    stopped_steps: tuple[StepTerminal, ...]
    kind: Literal["detailed"] = field(default="detailed", init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class CapacityObservation(ObservationHeader):
    steps: tuple[StepTerminal, ...]
    detail_availability: Literal["unavailable"] = field(default="unavailable", init=False)
    detail_code: Literal["harness-capacity"] = field(default="harness-capacity", init=False)
    kind: Literal["capacity"] = field(default="capacity", init=False)


HarnessObservation: TypeAlias = DetailedObservation | CapacityObservation


class _Invalid(Exception):
    """Private fixed diagnostic; never serialize a collaborator exception."""

    def __init__(self, code: HarnessCode):
        self.code = code
        super().__init__(code)


class _Stop(Exception):
    def __init__(self):
        super().__init__("harness-stop")


def _need(condition: bool, code: HarnessCode = "harness-model-invalid") -> None:
    if not condition:
        raise _Invalid(code)


def _integer(value: Any, minimum: int = 0) -> int:
    _need(type(value) is int and minimum <= value <= MAX_INTEGER)
    return value


def _uuid(value: Any) -> str:
    _need(type(value) is str)
    try:
        _need(str(UUID(value)) == value)
    except (ValueError, AttributeError):
        raise _Invalid("harness-model-invalid") from None
    return value


def _hash(value: Any) -> str:
    _need(type(value) is str and _HASH.fullmatch(value) is not None)
    return value


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"),
                      sort_keys=True, allow_nan=False).encode("utf-8")


def _array_hash(value: list) -> str:
    return _sha(_json(value))


def _wire(value: Any) -> Any:
    """Only our safe output DTOs reach this encoder; no arbitrary repr/default."""
    if is_dataclass(value):
        return {item.name: _wire(getattr(value, item.name)) for item in fields(value)}
    if type(value) is tuple:
        return [_wire(item) for item in value]
    _need(value is None or type(value) in (str, bool, int),
          "harness-observation-unavailable")
    return value


def _wire_fits(value: Any, limit: int) -> bool:
    encoder = json.JSONEncoder(ensure_ascii=True, separators=(",", ":"),
                               sort_keys=True, allow_nan=False)
    total = 0
    for chunk in encoder.iterencode(_wire(value)):
        total += len(chunk.encode("utf-8"))
        if total > limit:
            return False
    return True


def _command_metadata(command: GroupCommand) -> dict:
    return {
        "expected_store_generation": command.expected_store_generation,
        "expected_revisions": [[uid, revision] for uid, revision in command.expected_revisions],
        "request_id": command.request_id, "actor_ref": command.actor_ref,
        "reason": command.reason,
    }


@dataclass(frozen=True, slots=True, repr=False)
class _Inputs:
    input_hash: str
    retained_hash: str
    baseline: dict
    correction: dict
    ids: frozenset[str]


def _inputs(input: HarnessInput) -> _Inputs:
    """Check inputs, not modeled effects; never construct fake SQL responses."""
    if type(input) is not HarnessInput or input.synthetic_only is not True:
        raise OperationalError("harness-disabled") from None
    try:
        _need(type(input.case_id) is str and input.case_id in CASE_IDS)
        _need(type(input.scenario) is SyntheticScenario)
        _need(type(input.validator) is OperationalValidator)
        _need(type(input.retained_format) is RetainedFormat)
        s = input.scenario
        for command in (s.baseline, s.correction):
            _need(type(command) is GroupCommand)
            command.__post_init__()
        for stamp in (s.baseline_stamp, s.correction_stamp):
            _need(type(stamp) is RecordedStamp)
            stamp.__post_init__()
        for selection in (input.baseline_selection, input.correction_selection):
            _need(type(selection) is Selection)
            selection.__post_init__()
        b, c = decode_json(s.baseline.proposal), decode_json(s.correction.proposal)
        _need(canonical_bytes(b) == s.baseline.proposal
              and canonical_bytes(c) == s.correction.proposal)
        # Reuse the existing pure example constructor as domain admission, not
        # as an observed-state source. The supplied bytes still drive all calls.
        original = synthetic_scenario(
            b["release"]["document"], validator=input.validator,
            store_generation=s.baseline.expected_store_generation,
        )
        _need(s.baseline.proposal == original.baseline.proposal
              and s.correction.proposal == original.correction.proposal)
        _need(s.effective_at == "2026-12-01T12:00:00Z"
              and s.evidence_record_uid == original.evidence_record_uid
              and s.requires_record_uid == original.requires_record_uid)
        _need(s.baseline.expected_store_generation == s.correction.expected_store_generation)
        _need(s.baseline.expected_store_generation != _OLD_GENERATION)
        _need(s.baseline.request_id != s.correction.request_id)
        _need(s.baseline.expected_revisions == original.baseline.expected_revisions
              and s.correction.expected_revisions == original.correction.expected_revisions)
        _need(s.baseline_stamp.change_seq == 10 and s.correction_stamp.change_seq == 25)
        a, z = input.baseline_selection, input.correction_selection
        _need((a.expected_catalog_revision, a.expected_assignment_revision,
               a.expected_binding_revision, a.import_release) == (1, 0, 0, True))
        _need(z == replace(a, expected_assignment_revision=1,
                           expected_binding_revision=1, import_release=False))
        retained = input.retained_format.encoded()
        _need(input.retained_format.operational_schema_hash == input.validator.schema_hash
              and digest(input.validator._rows.schema) == input.validator.schema_hash
              and input.retained_format.catalog_schema_hash
              == digest(input.validator._catalog.schema))
        committed: list[bytes] = []
        previous = None
        for command, proposal, stamp in (
            (s.baseline, b, s.baseline_stamp), (s.correction, c, s.correction_stamp),
        ):
            proposal = decode_json(command.proposal)
            proposal["change"] = {
                "store_generation": command.expected_store_generation,
                "change_seq": stamp.change_seq, "recorded_at": stamp.recorded_at,
                "request_id": command.request_id, "actor_ref": command.actor_ref,
                "reason": command.reason, "origin": "mock-import",
                "request_hash": request_hash(command), "previous_hash": previous,
            }
            proposal["change"]["change_hash"] = change_hash(proposal)
            encoded = canonical_bytes(proposal)
            input.validator.validate(encoded)
            committed.append(encoded)
            previous = proposal["change"]["change_hash"]
        validate_history(HistoryState(s.baseline.expected_store_generation, 25,
                                     tuple(committed)), input.validator)
        stamps = {
            "baseline": {"change_seq": s.baseline_stamp.change_seq,
                         "recorded_at": s.baseline_stamp.recorded_at},
            "correction": {"change_seq": s.correction_stamp.change_seq,
                           "recorded_at": s.correction_stamp.recorded_at},
        }
        fingerprint = _array_hash([
            "ontology-mock-sql-input-v1", _sha(s.baseline.proposal),
            _sha(s.correction.proposal), digest(_command_metadata(s.baseline)),
            digest(_command_metadata(s.correction)), digest(a.document()),
            digest(z.document()), digest(stamps), _sha(retained),
        ])
        ids = {_OLD_GENERATION, a.namespace_uid, a.use_case_uid, a.binding_uid,
               s.baseline.expected_store_generation, s.baseline.request_id,
               s.correction.request_id}

        def gather(value: Any) -> None:
            if type(value) is dict:
                for child in value.values():
                    gather(child)
            elif type(value) is list:
                for child in value:
                    gather(child)
            elif type(value) is str:
                try:
                    if str(UUID(value)) == value:
                        ids.add(value)
                except ValueError:
                    pass

        gather(b)
        gather(c)
        return _Inputs(fingerprint, _sha(retained), b, c, frozenset(ids))
    except Exception:
        raise OperationalError("harness-input-invalid") from None


@dataclass(frozen=True, slots=True)
class _Step:
    selector: Literal["B", "C", "I10", "I25", "L"]
    role: Literal["setup", "target", "inspection", "receipt"]
    fault: FaultSpec | None = None
    receipt_authority: bool = False


def _schedule(case: CaseId) -> tuple[_Step, ...]:
    b = _Step("B", "setup")
    inspect = _Step("I10", "inspection")
    lookup = _Step("L", "receipt")
    if case == "tx03-baseline-control":
        return (_Step("B", "target"), inspect)
    if case == "tx03-correction-control":
        return (b, _Step("C", "target"), inspect, _Step("I25", "inspection"))
    if case.startswith("tx03-"):
        site = case.rsplit("-", 1)[1]
        fault = {
            "audit": InsertError("ChangeSet"),
            "projection": InsertError("RecordSegment"),
            "receipt": InsertError("MutationReceipt"),
            "closure": RemoveStagedMember(),
        }[site]
        target = _Step("C" if "-correction-" in case else "B", "target", fault)
        return (b, target) if target.selector == "C" else (target,)
    if case.startswith("tx04-"):
        selector = {"append": "C", "inspect": "I10", "receipt": "L"}[case.split("-")[1]]
        return (b, _Step(selector, "target", OldGeneration()))
    if case == "tx05-unknown-not-published":
        return (_Step("B", "target", UnknownCommit(False)),)
    if case == "tx05-unknown-published":
        return (_Step("B", "target", UnknownCommit(True)),
                replace(lookup, receipt_authority=True))
    if case == "tx05-acknowledgement-lost":
        return (_Step("B", "target", AcknowledgeFalse()),)
    if case == "tx05-missing-then-unavailable":
        return (_Step("B", "target", UnknownCommit(False)),
                replace(lookup, receipt_authority=True),
                replace(lookup, fault=ReceiptFetchError(), receipt_authority=True))
    operation, phase = case.split("-")[1:3]
    selector = {"append": "B", "inspect": "I10", "receipt": "L"}[operation]
    target = _Step(selector, "target", FenceFalse(phase))
    return (target,) if selector == "B" else (b, target)


def _columns() -> dict[str, tuple[str, ...]]:
    return {
        **{table: tuple(columns.split()) for table, columns in _COLUMNS.items()},
        "StoreState": ("singleton", "store_generation", "last_change",
                       "last_audit_hash", "physical_schema_version", "format_id", "restore_mode"),
        "FormatRegistry": ("format_id", "format_bytes", "format_hash"),
    }


def _statements() -> frozenset[str]:
    """Inventory installed I2 static statements without reading source or DDL."""
    statements: set[str] = set()
    for cls in (SqlGroupTransaction, SqlClock, SqlHistoryRepository):
        for method in vars(cls).values():
            code = getattr(method, "__code__", None)
            if code is not None:
                for constant in code.co_consts:
                    if type(constant) is str and constant.startswith(("SELECT ", "UPDATE ")):
                        statements.add(constant)
    for table, columns in _COLUMNS.items():
        names = columns.split()
        statements.add(f"INSERT INTO ontology_i2.{table} ({','.join(names)}) "
                       f"VALUES ({','.join('?' for _ in names)})")
    return frozenset(statements)


def _stream_hash(value: list) -> str:
    hasher = hashlib.sha256()
    encoder = json.JSONEncoder(ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    for chunk in encoder.iterencode(value):
        hasher.update(chunk.encode("utf-8"))
    return hasher.hexdigest()


class _Reader:
    """Bounded raw-state consumer. No proposal/receipt is a substitute for rows."""

    def __init__(self, run: "_Run"):
        self.run = run
        self.rows = 0
        self.size = 0

    def cell(self, value: Any) -> list:
        if value is None:
            encoded = ["null"]
        elif type(value) is bool:
            encoded = ["bool", value]
        elif type(value) is int:
            _need(abs(value) <= MAX_INTEGER)
            encoded = ["int", str(value)]
        elif type(value) is str:
            _need(len(value) <= 16384, "harness-capacity")
            encoded = ["str", value]
        elif type(value) is bytes:
            _need(len(value) <= 1048576, "harness-capacity")
            self.size += len(value)
            encoded = ["bytes", len(value), _sha(value)]
        else:
            raise _Invalid("harness-model-invalid")
        # Count typed framing as well as binary raw input, not only its digest.
        self.size += len(_json(encoded))
        _need(self.size <= 33554432, "harness-capacity")
        return encoded

    def state(self, image: StateImage) -> StateSummary:
        columns = self.run.columns
        _need(type(image) is tuple and len(image) == len(columns))
        seen: set[str] = set()
        digests: list[TableDigest] = []
        heads: list[Head] = []
        receipts: list[ReceiptBytes] = []
        control: ControlState | None = None
        counts: dict[str, int] = {}
        for table in image:
            _need(type(table) is TableRows and type(table.table) is str
                  and table.table in columns and table.table not in seen)
            seen.add(table.table)
            name = table.table
            _need(type(table.columns) is tuple
                  and all(type(column) is str for column in table.columns)
                  and table.columns == columns[name])
            _need(type(table.rows) is tuple)
            self.rows += len(table.rows)
            _need(self.rows <= 2048, "harness-capacity")
            self.size += len(_json([name, list(table.columns)]))
            _need(self.size <= 33554432, "harness-capacity")
            counts[name] = len(table.rows)
            sorted_rows: list[tuple[bytes, list]] = []
            for row in table.rows:
                _need(type(row) is tuple and len(row) == len(table.columns))
                encoded = [self.cell(value) for value in row]
                sorted_rows.append((_json(encoded), encoded))
                if name in {"CatalogVersion", "UseCase", "ExecutionBinding", "ManagedRecord"}:
                    key = {"CatalogVersion": "version_uid", "UseCase": "use_case_uid",
                           "ExecutionBinding": "binding_uid", "ManagedRecord": "record_uid"}[name]
                    uid = row[table.columns.index(key)]
                    self.run.safe_uid(uid)
                    revision = row[table.columns.index("head_revision")]
                    if revision is not None:
                        _integer(revision)
                    heads.append(Head(name, uid, revision))
                elif name == "StoreState":
                    _need(len(table.rows) == 1)
                    singleton, generation, checkpoint, audit, version, fmt, restore = row
                    _need(type(singleton) is int and singleton == 1)
                    self.run.safe_uid(generation)
                    _integer(checkpoint)
                    if audit is not None:
                        _hash(audit)
                    _need(type(version) is str and version == PHYSICAL_VERSION
                          and type(fmt) is str and fmt == FORMAT
                          and (type(restore) is bool
                               or type(restore) is int and restore in (0, 1)))
                    control = ControlState(generation, checkpoint, audit)
                elif name == "MutationReceipt":
                    request_id = row[table.columns.index("request_id")]
                    self.run.safe_uid(request_id)
                    data = row[table.columns.index("receipt_bytes")]
                    _need(type(data) is bytes)
                    receipts.append(ReceiptBytes(request_id, len(data), _sha(data)))
            sorted_rows.sort(key=lambda pair: pair[0])
            table_hash = _stream_hash([
                "ontology-mock-sql-table-v1", name, list(table.columns),
                [encoded for _, encoded in sorted_rows],
            ])
            digests.append(TableDigest(name, len(table.rows), table_hash))
        _need(seen == set(columns) and control is not None)
        digests.sort(key=lambda item: item.table)
        heads.sort(key=lambda item: (item.table, item.uid,
                                    -1 if item.revision is None else item.revision))
        receipts.sort(key=lambda item: (item.request_id, item.length, item.sha256))
        return StateSummary(
            tuple(digests),
            _array_hash(["ontology-mock-sql-state-v1",
                         [[item.table, item.count, item.hash] for item in digests]]),
            tuple(heads), control, counts["ChangeSet"], counts["MutationReceipt"],
            tuple(receipts),
        )

    def read(self, raw: ModelSnapshot, *, initial: bool) -> SnapshotSummary:
        r = self.run
        _need(type(raw) is ModelSnapshot and raw.model_identity is r.case.model_identity)
        _need(type(raw.active) is tuple and len(raw.active) <= 1)
        committed = self.state(raw.committed)
        active: list[ActiveSummary] = []
        for image in raw.active:
            _need(type(image) is ActiveImage and image.closed is False)
            _integer(image.session_no, 1)
            active.append(ActiveSummary(image.session_no, self.state(image.tables)))
        _need(tuple(sorted(item.session_no for item in active))
              == tuple(session.session_no for session in r.sessions if not session.closed))
        if initial:
            _need(not active and committed.control == ControlState(
                r.input.scenario.baseline.expected_store_generation, 0, None))
            for table in raw.committed:
                if table.table == "StoreState":
                    row = table.rows[0]
                    _need(row[4] == PHYSICAL_VERSION and row[5] == FORMAT
                          and (row[6] is False or type(row[6]) is int and row[6] == 0))
                elif table.table == "FormatRegistry":
                    encoded = r.input.retained_format.encoded()
                    _need(table.rows == ((FORMAT, encoded, digest(decode_json(encoded))),))
                else:
                    _need(not table.rows)
        return SnapshotSummary(committed, tuple(active))


class _Ledger:
    def __init__(self, context: StepContext, names: tuple[str, ...]):
        self.context = context
        self.tallies: dict[tuple, list[int]] = {
            (method,): [0, 0, 0] for method in ("begin", "commit", "rollback", "close")
        }
        self.tallies.update({
            ("sql", verb, table): [0, 0, 0] for verb in _VERBS for table in names
        })
        self.tallies.update({
            ("port", method, phase): [0, 0, 0]
            for method in _PORTS for phase in _PHASES
        })
        self.occurrences: dict[tuple, int] = {}
        self.first_read: str | None = None
        self.sessions_opened = 0
        self.unsupported = 0
        self.suppressed = 0

    def key(self, site: CallSite) -> tuple:
        if site.method in ("fetch", "execute"):
            return ("sql", site.verb, site.table)
        if site.method in _PORTS:
            return ("port", site.method, site.phase)
        return (site.method,)

    def count(self, site: CallSite, column: int) -> None:
        self.tallies[self.key(site)][column] += 1
        if column == 0 and site.method == "fetch" and site.verb == "select":
            if self.first_read is None:
                self.first_read = site.table

    def tally(self, key: tuple) -> Tally:
        return Tally(*self.tallies[key])

    def snapshot(self, run: "_Run") -> StepCounters:
        return StepCounters(
            self.tally(("begin",)), self.tally(("commit",)),
            self.tally(("rollback",)), self.tally(("close",)),
            tuple(SqlTally(verb, table, self.tally(("sql", verb, table)))
                  for verb in _VERBS for table in run.names),
            tuple(PortTally(method, phase, self.tally(("port", method, phase)))
                  for method in _PORTS for phase in _PHASES),
            self.first_read, self.sessions_opened,
            sum(not session.closed for session in run.sessions),
            self.unsupported, self.suppressed, self.context.authority_source,
        )


class _Session:
    """Forwarding only. model_session is for the independent clock adapter."""

    def __init__(self, run: "_Run", session: Any, number: int):
        self.run = run
        self.model_session = session
        self.session_no = number
        self.closed = False

    def fetch(self, sql: str, parameters: tuple, *, max_rows: int) -> tuple:
        result = self.run.call(
            "fetch", lambda: self.model_session.fetch(sql, parameters, max_rows=max_rows),
            sql=sql,
        )
        if (self.run.context.operation == "lookup-receipt"
                and "FROM ontology_i2.MutationReceipt " in sql):
            self.run.missing_receipt = type(result) is tuple and not result
        return result

    def execute(self, sql: str, parameters: tuple) -> int:
        return self.run.call("execute", lambda: self.model_session.execute(sql, parameters), sql=sql)

    def commit(self) -> bool:
        return self.run.call("commit", self.model_session.commit)

    def rollback(self) -> None:
        return self.run.call("rollback", self.model_session.rollback)

    def close(self) -> None:
        def close() -> None:
            result = self.model_session.close()
            self.closed = True
            return result

        return self.run.call("close", close)


class _Client:
    def __init__(self, run: "_Run"):
        self.run = run
        self.model_identity = run.case.model_identity

    def begin_synthetic(self, profile: Any, *, isolation: str, timeout_seconds: int) -> _Session:
        r = self.run
        session = r.call("begin", lambda: r.case.dependencies.client.begin_synthetic(
            profile, isolation=isolation, timeout_seconds=timeout_seconds))
        try:
            _need(all(callable(getattr(session, method, None)) for method in
                      ("fetch", "execute", "commit", "rollback", "close")))
            _need(not any(not item.closed for item in r.sessions))
        except Exception:
            # A returned but malformed session may still own resources.
            r.unknown_resources = True
            r.latch("harness-model-invalid")
            close = getattr(session, "close", None)
            if callable(close):
                r.orphan = close
            raise _Stop() from None
        wrapped = _Session(r, session, len(r.sessions) + 1)
        r.sessions.append(wrapped)
        r.ledger.sessions_opened += 1
        return wrapped


class _Clock:
    def __init__(self, run: "_Run"):
        self.run = run

    def allocate(self, session: _Session, generation: str, after: int) -> Any:
        return self.run.call("clock", lambda: self.run.case.dependencies.clock.allocate(
            session, generation, after))


class _Admission:
    def __init__(self, run: "_Run", admission: CurrentAdmission):
        self.run = run
        self.admission = admission

    def admit(self, *, operation: str, operation_hash: str, actor_ref: str,
              generation: str, selection: Selection, group: bytes | None) -> str:
        return self.run.call("admit", lambda: self.admission.admit(
            operation=operation, operation_hash=operation_hash, actor_ref=actor_ref,
            generation=generation, selection=selection, group=group))


class _Fence:
    def __init__(self, run: "_Run", fence: AuthorityFence):
        self.run = run
        self.fence = fence

    def check(self, generation: str) -> bool:
        return self.run.call("check", lambda: self.fence.check(generation))

    def prepare(self, generation: str, request_id: str, intent: bytes, intent_hash: str) -> str:
        return self.run.call("prepare", lambda: self.fence.prepare(
            generation, request_id, intent, intent_hash))

    def acknowledge(self, ticket: str, change_hash: str) -> bool:
        return self.run.call("acknowledge", lambda: self.fence.acknowledge(ticket, change_hash))

    def aborted(self, ticket: str) -> bool:
        return self.run.call("aborted", lambda: self.fence.aborted(ticket))


class _Run:
    def __init__(self, input: HarnessInput, admitted: _Inputs, control: RunControl):
        self.input, self.admitted, self.control = input, admitted, control
        self.columns = _columns()
        self.names = tuple(sorted(self.columns))
        self.statements = _statements()
        self.case: SyntheticCase | None = None
        self.sessions: list[_Session] = []
        self.orphan: Callable[[], None] | None = None
        self.unknown_resources = False
        self.errors: set[HarnessCode] = set()
        self.cancelled = False
        self.control_broken = False
        self.stopped = False
        self.call_no = 0
        self.event_no = 0
        self.details: list[StepObservation] = []
        self.terminals: list[StepTerminal] = []
        self.stopped_steps: list[StepTerminal] = []
        self.context: StepContext | None = None
        self.ledger: _Ledger | None = None
        self.spec: FaultSpec | None = None
        self.events: list[Event] = []
        self.boundaries: list[BoundaryObservation] = []
        self.hook_site: CallSite | None = None
        self.hook_edge: str | None = None
        self.token: object | None = None
        self.hooks_broken = False
        self.finalizing = False
        self.armed = False
        self.reached = False
        self.fired = False
        self.fault_invalid = False
        self.missing_receipt = False
        self.read_final = False
        self.clock_seen = False
        self.unsupported_calls: set[int] = set()
        self.disarm_status = "not-needed"
        self.unbind_status = "not-needed"
        self.dispose_status = "not-needed"
        self.extra_close_status = "not-needed"

    def latch(self, code: HarnessCode) -> None:
        self.errors.add(code)
        if code == "harness-cancelled":
            self.cancelled = True
        else:
            self.stopped = True

    def poll(self) -> None:
        if self.cancelled or self.control_broken:
            return
        try:
            value = self.control.cancelled()
            if type(value) is not bool:
                self.control_broken = True
                self.latch("harness-fault-invalid")
            elif value:
                self.latch("harness-cancelled")
        except Exception:
            self.control_broken = True
            self.latch("harness-fault-invalid")

    def safe_uid(self, value: Any) -> str:
        _uuid(value)
        _need(value in self.admitted.ids)
        return value

    def capture(self, *, initial: bool = False) -> Evidence[SnapshotSummary]:
        if "harness-capacity" in self.errors:
            return Unavailable("harness-capacity")
        try:
            try:
                raw = self.case.observer.capture()
            except Exception:
                raise _Invalid("harness-observation-unavailable") from None
            summary = _Reader(self).read(raw, initial=initial)
            result: Evidence[SnapshotSummary] = Available(summary)
        except _Invalid as error:
            self.latch(error.code)
            result = Unavailable(error.code)
        except Exception:
            self.latch("harness-observation-unavailable")
            result = Unavailable("harness-observation-unavailable")
        self.poll()
        return result

    def event(self, kind: str, edge: str = "notice", site: CallSite | None = None) -> None:
        if self.finalizing:
            return
        if self.event_no >= 512:
            self.latch("harness-capacity")
            return
        self.event_no += 1
        self.events.append(Event(
            self.context.step_no, self.event_no, kind, edge,
            site.phase if site else "setup", site.table if site else None,
            site.occurrence if site else None,
        ))

    def boundary(self, site: CallSite, label: Literal["fault", "commit"]) -> None:
        for index, boundary in enumerate(self.boundaries):
            if boundary.call_no == site.call_no:
                labels = tuple(item for item in ("fault", "commit")
                               if item in boundary.labels or item == label)
                self.boundaries[index] = replace(boundary, labels=labels)
                return
        if len(self.boundaries) >= 2:
            self.latch("harness-fault-invalid")
            return
        self.boundaries.append(BoundaryObservation((label,), site.call_no, self.capture()))

    def phase(self, method: str, table: str | None, occurrence: int) -> Phase:
        if method in ("rollback", "close", "aborted"):
            return "cleanup"
        if method == "begin":
            return "first"
        if method == "clock":
            return "stage"
        if method in ("commit", "acknowledge"):
            return "postcommit"
        if method == "prepare":
            return "precommit"
        if method == "check":
            if occurrence == 1:
                return "first"
            if self.context.operation == "append":
                return "precommit" if occurrence == 2 else "postcommit"
            return "final"
        if method == "admit":
            if self.context.operation == "append":
                return ("first", "stage", "precommit", "postcommit")[min(occurrence, 4) - 1]
            if occurrence == 1:
                return "first"
            if occurrence >= 3 or self.missing_receipt:
                return "final"
            return "selected"
        if self.context.operation == "append":
            return "stage" if self.clock_seen else "first"
        if self.read_final:
            return "final"
        if table in ("StoreState", "FormatRegistry"):
            return "first"
        return "selected"

    def matches(self, site: CallSite) -> bool:
        spec = self.spec
        if type(spec) is InsertError:
            return (site.method == "execute" and site.verb == "insert"
                    and site.table == spec.table and site.occurrence == 1)
        if type(spec) is RemoveStagedMember:
            return (site.method == "fetch" and site.verb == "select"
                    and site.table == "DatasetMember"
                    and site.occurrence == (2 if self.context.selector == "C" else 1))
        if type(spec) is UnknownCommit:
            return site.method == "commit" and site.occurrence == 1
        if type(spec) is AcknowledgeFalse:
            return site.method == "acknowledge" and site.occurrence == 1
        if type(spec) is FenceFalse:
            return site.method == "check" and site.phase == spec.phase
        if type(spec) is ReceiptFetchError:
            return (site.method == "fetch" and site.verb == "select"
                    and site.table == "MutationReceipt" and site.occurrence == 1)
        return False

    def unsupported(self, site: CallSite) -> None:
        if site.call_no not in self.unsupported_calls:
            self.unsupported_calls.add(site.call_no)
            self.ledger.unsupported += 1
            self.event("unsupported", site=site)
        self.latch("harness-fault-invalid")

    def witness(self, token: object, notice: FaultNotice) -> None:
        """A notice witnesses a real active hook, never a new call or effect."""
        try:
            _need(token is self.token and self.hook_site is not None)
            _need(type(notice) is FaultNotice and type(notice.call_no) is int
                  and notice.call_no == self.hook_site.call_no
                  and type(notice.kind) is str)
            site = self.hook_site
            if notice.kind == "unsupported":
                self.unsupported(site)
                return
            _need(self.armed and self.matches(site)
                  and notice.kind in ("reached", "fired"))
            if notice.kind == "reached":
                _need(not self.reached and not self.fired and self.hook_edge == "before")
                self.reached = True
                self.event("reached", site=site)
            else:
                _need(self.reached and not self.fired)
                _need(self.hook_edge == ("after" if type(self.spec) is UnknownCommit else "before"))
                self.fired = True
                self.event("fired", site=site)
                self.boundary(site, "fault")
        except Exception:
            self.fault_invalid = True
            self.latch("harness-fault-invalid")

    def hook(self, site: CallSite, edge: str, disposition: str | None = None) -> bool:
        if self.hooks_broken or self.finalizing:
            return True
        self.hook_site, self.hook_edge = site, edge
        try:
            if edge == "before":
                self.case.faults.before_call(site)
            else:
                self.case.faults.after_call(site, disposition)
            return True
        except Exception:
            self.hooks_broken = True
            self.fault_invalid = True
            self.latch("harness-fault-invalid")
            return False
        finally:
            self.hook_site = self.hook_edge = None

    def call(self, method: Method, delegate: Callable[[], Any], *, sql: str | None = None) -> Any:
        cleanup = method in ("rollback", "close", "aborted")
        table = verb = None
        unsupported = False
        if method in ("fetch", "execute"):
            unsupported = type(sql) is not str or sql not in self.statements
            if not unsupported:
                verb = sql.split(" ", 1)[0].lower()
                match = re.search(r"(?:FROM|INTO|UPDATE) ontology_i2\.(\w+)", sql)
                unsupported = match is None or match[1] not in self.columns
                if not unsupported:
                    table = match[1]
        self.call_no += 1
        key = (method, table, verb) if method in ("fetch", "execute") else (method,)
        occurrence = self.ledger.occurrences.get(key, 0) + 1
        self.ledger.occurrences[key] = occurrence
        site = CallSite(self.context.step_no, min(self.call_no, 4128), method,
                        self.phase(method, table, occurrence), table, verb, occurrence)
        if method == "clock":
            self.clock_seen = True
        if method == "check" and occurrence == 2 and self.context.operation != "append":
            self.read_final = True
        if self.call_no > (4128 if cleanup else 4096):
            self.latch("harness-capacity")
            self.ledger.suppressed += 1
            if cleanup:
                self.latch("harness-cleanup-uncertain")
            raise _Stop() from None
        if unsupported:
            self.unsupported(site)
            self.ledger.suppressed += 1
            raise _Stop() from None
        if not cleanup:
            self.poll()
            if (self.cancelled or "harness-fault-invalid" in self.errors
                    or "harness-capacity" in self.errors):
                self.ledger.suppressed += 1
                raise _Stop() from None
        if not self.hook(site, "before") and not cleanup:
            self.ledger.suppressed += 1
            raise _Stop() from None
        # A before hook can synchronously capture a fault boundary. That capture
        # can latch cancellation, a broken control port, or capacity exhaustion.
        # Recheck immediately before the pending delegate's attempt is counted;
        # no underlying outcome exists yet. Cleanup remains unconditional.
        if not cleanup:
            self.poll()
            if (self.cancelled or self.fault_invalid
                    or "harness-fault-invalid" in self.errors
                    or "harness-capacity" in self.errors):
                self.ledger.suppressed += 1
                raise _Stop() from None
        self.ledger.count(site, 0)
        event_kind = {
            "begin": "begin", "clock": "clock", "admit": "admit",
            "check": "fence-check", "prepare": "prepare", "commit": "commit-attempt",
            "acknowledge": "acknowledge", "aborted": "aborted",
            "rollback": "rollback", "close": "close",
        }.get(method)
        if event_kind:
            self.event(event_kind, "attempt", site)
        try:
            result = delegate()
        except BaseException:
            self.ledger.count(site, 2)
            if cleanup:
                self.latch("harness-cleanup-uncertain")
            if event_kind:
                self.event("commit-return" if method == "commit" else event_kind, "raise", site)
            self.hook(site, "after", "raised")
            if method == "commit":
                self.boundary(site, "commit")
            if not cleanup:
                self.poll()
            raise
        self.ledger.count(site, 1)
        if method == "aborted" and result is not True:
            self.latch("harness-cleanup-uncertain")
        if event_kind:
            self.event("commit-return" if method == "commit" else event_kind, "return", site)
        self.hook(site, "after", "returned")
        if (type(self.spec) is OldGeneration and self.armed
                and method == "fetch" and table == "StoreState"
                and self.ledger.first_read == "StoreState" and not self.reached):
            self.reached = self.fired = True
            self.event("reached", site=site)
            self.event("fired", site=site)
            self.boundary(site, "fault")
        if method == "commit":
            self.boundary(site, "commit")
        if not cleanup:
            self.poll()
            # Append's final admission has no later noncleanup call. Stop on
            # cancellation or invalid control inside its repository
            # normalization window, after recording the
            # delegate return and any persistence boundary, rather than
            # relabeling an already-returned repository result in execute().
            if ((self.cancelled or self.control_broken)
                    and method == "admit" and site.phase == "postcommit"):
                raise _Stop() from None
        return result

    def fault_status(self) -> str:
        if self.spec is None:
            return "invalid" if self.fault_invalid else "none"
        if self.fault_invalid:
            return "invalid"
        if self.fired:
            return "fired"
        return "unreached" if self.armed else "none"

    def bundle(self, alternate: bool) -> SqlDependencies:
        d = self.case.dependencies
        authority = self.case.receipt_authority if alternate else None
        return replace(
            d, client=_Client(self), clock=_Clock(self),
            admission=_Admission(self, authority.admission if authority else d.admission),
            fence=_Fence(self, authority.fence if authority else d.fence),
        )

    def model_check(self) -> None:
        case = self.case
        _need(type(case) is SyntheticCase and type(case.dependencies) is SqlDependencies)
        d = case.dependencies
        d.__post_init__()
        _need(d.validator is self.input.validator
              and d.retained_format == self.input.retained_format)
        _need(case.model_identity is not None
              and case.observer.model_identity is case.model_identity
              and case.faults.model_identity is case.model_identity
              and d.client.model_identity is case.model_identity)
        _need(callable(case.dispose) and callable(case.observer.capture))
        for method in ("bind_step", "arm", "before_call", "after_call", "disarm", "unbind_step"):
            _need(callable(getattr(case.faults, method, None)))
        needs_authority = self.input.case_id in (
            "tx05-unknown-published", "tx05-missing-then-unavailable",
        )
        authority = case.receipt_authority
        if needs_authority:
            _need(type(authority) is ReceiptAuthority
                  and authority.synthetic_reconciled is True
                  and authority.generation == self.input.scenario.baseline.expected_store_generation
                  and authority.admission is not d.admission and authority.fence is not d.fence)
            _need(callable(authority.admission.admit)
                  and all(callable(getattr(authority.fence, method, None))
                          for method in ("check", "prepare", "acknowledge", "aborted")))
        else:
            _need(authority is None)

    def project(self, result: Any) -> ResultProjection:
        if self.context.operation == "append":
            _need(type(result) is MutationResult)
            self.safe_uid(result.store_generation)
            self.safe_uid(result.request_id)
            _integer(result.recorded_checkpoint, 1)
            _hash(result.change_hash)
            _need(type(result.revisions) is tuple and len(result.revisions) == 6)
            for pair in result.revisions:
                _need(type(pair) is tuple and len(pair) == 2)
                self.safe_uid(pair[0])
                _integer(pair[1], 1)
            _need(len({pair[0] for pair in result.revisions}) == 6)
            return AppendProjection(
                result.store_generation, result.recorded_checkpoint, result.request_id,
                tuple(sorted(result.revisions)), result.change_hash,
            )
        if self.context.operation == "lookup-receipt":
            _need(result is None or type(result) is bytes)
            if result is None:
                return ReceiptProjection("missing", None, None)
            _need(len(result) <= 1048576, "harness-capacity")
            return ReceiptProjection("present", len(result), _sha(result))
        _need(type(result) is Inspection and type(result.availability) is str
              and result.availability in ("available", "unavailable"))
        self.safe_uid(result.record_uid)
        _integer(result.recorded_checkpoint)
        for value in (result.record_revision, result.segment_no):
            if value is not None:
                _integer(value, 1)
        length = segment_hash = quantity = None
        if result.availability == "available":
            _need(result.record_revision is not None and result.segment_no is not None
                  and type(result.segment) is bytes)
            _need(len(result.segment) <= 1048576, "harness-capacity")
            segment = decode_json(result.segment)
            quantity = segment["payload"]["bom-quantity"]
            _integer(quantity)
            length, segment_hash = len(result.segment), _sha(result.segment)
        else:
            _need(result.segment is None)
        return InspectProjection(
            result.availability, result.recorded_checkpoint, result.record_revision,
            result.segment_no, length, segment_hash, quantity,
        )

    def invoke(self, step: _Step, dependencies: SqlDependencies) -> Any:
        s = self.input.scenario
        if step.selector in ("B", "C"):
            command = s.baseline if step.selector == "B" else s.correction
            selection = (self.input.baseline_selection if step.selector == "B"
                         else self.input.correction_selection)
            if type(step.fault) is OldGeneration:
                command = replace(command, expected_store_generation=_OLD_GENERATION)
            return append_group(command, selection=selection, dependencies=dependencies)
        reader = SqlHistoryRepository(dependencies=dependencies)
        if step.selector == "L":
            command = s.baseline
            if type(step.fault) is OldGeneration:
                command = replace(command, expected_store_generation=_OLD_GENERATION)
            return reader.lookup_receipt(command, selection=self.input.baseline_selection)
        selection = replace(
            self.input.correction_selection, expected_binding_revision=self.binding_revision,
        )
        group = self.admitted.baseline if step.selector == "I10" else self.admitted.correction
        return reader.inspect(
            store_generation=self.context.supplied_generation, actor_ref=s.baseline.actor_ref,
            selection=selection, group_uid=group["group_uid"],
            checkpoint=10 if step.selector == "I10" else 25, effective_at=s.effective_at,
            record_uid=s.evidence_record_uid, dataset_uid=group["dataset"]["dataset_uid"],
            dataset_manifest_hash=group["dataset"]["manifest_hash"],
        )

    def cleanup_action(self, name: str, action: Callable[[], None]) -> None:
        try:
            action()
            status = "returned"
        except Exception:
            self.latch("harness-cleanup-uncertain")
            status = "raised"
        attribute = name + "_status"
        previous = getattr(self, attribute)
        if previous != "raised":
            setattr(self, attribute, status)

    def execute(self, step: _Step, number: int) -> None:
        selector = step.selector
        operation = ("append" if selector in ("B", "C") else
                     "lookup-receipt" if selector == "L" else "inspect")
        # These are closed registry selectors, not state refreshed from a receipt.
        self.binding_revision = (2 if self.input.case_id == "tx03-correction-control"
                                 and selector in ("I10", "I25") else 1)
        group = self.admitted.correction if selector in ("C", "I25") else self.admitted.baseline
        generation = (_OLD_GENERATION if type(step.fault) is OldGeneration
                      else self.input.scenario.baseline.expected_store_generation)
        self.context = StepContext(
            number, step.role, operation, selector,
            "receipt" if step.receipt_authority else "original",
            group["dataset"]["dataset_uid"], generation,
        )
        self.ledger = _Ledger(self.context, self.names)
        self.events, self.boundaries = [], []
        self.spec = step.fault
        self.armed = self.reached = self.fired = self.fault_invalid = False
        self.hooks_broken = self.missing_receipt = self.read_final = self.clock_seen = False
        self.token = token = object()
        bound = arm_attempted = False
        outcome = "not-started"
        code = None
        projection = None
        pre: Evidence[SnapshotSummary] = Unavailable("harness-observation-unavailable")
        post: Evidence[SnapshotSummary] = Unavailable("harness-observation-unavailable")
        try:
            bound = True
            try:
                self.case.faults.bind_step(
                    self.context, lambda notice: self.witness(token, notice))
            except Exception:
                self.fault_invalid = True
                self.latch("harness-fault-invalid")
            if not self.errors:
                pre = self.capture(initial=number == 1)
            self.poll()
            if not self.errors:
                try:
                    dependencies = self.bundle(step.receipt_authority)
                except Exception:
                    self.latch("harness-model-invalid")
            if not self.errors and self.spec is not None:
                arm_attempted = self.armed = True
                try:
                    self.case.faults.arm(self.spec)
                    self.event("armed")
                except Exception:
                    self.fault_invalid = True
                    self.latch("harness-fault-invalid")
            if not self.errors:
                try:
                    result = self.invoke(step, dependencies)
                except OperationalError as error:
                    outcome = "raised"
                    code = (error.code if type(error.code) is str and error.code in _SAFE_CODES
                            else "harness-operation-failed")
                except Exception:
                    outcome, code = "raised", "harness-operation-failed"
                else:
                    outcome = "returned"
                    try:
                        projection = self.project(result)
                    except _Invalid as error:
                        self.latch("harness-capacity" if error.code == "harness-capacity"
                                   else "harness-observation-unavailable")
                    except Exception:
                        self.latch("harness-observation-unavailable")
        finally:
            # A terminating BaseException still reaches best-effort cleanup.
            # No exception object or its context is retained in observations.
            try:
                post = self.capture()
            finally:
                try:
                    if arm_attempted:
                        self.cleanup_action("disarm", self.case.faults.disarm)
                        self.event("disarmed")
                finally:
                    try:
                        if bound:
                            self.cleanup_action("unbind", self.case.faults.unbind_step)
                    finally:
                        self.token = None
                        self.hook_site = self.hook_edge = None
        if self.spec is not None and self.armed and not self.fired and not self.errors:
            self.latch("harness-fault-invalid")
        if self.errors and projection is not None:
            # Withholding an already validated projection is intentional, not
            # a new projection/observer failure. Preserve the existing reason.
            projection = None
        if self.cancelled and isinstance(post, Available):
            post = Unavailable("harness-cancelled")
        if "harness-cleanup-uncertain" in self.errors and isinstance(post, Available):
            post = Unavailable("harness-cleanup-uncertain")
        counters = self.ledger.snapshot(self)
        status = self.fault_status()
        observation = StepObservation(
            number, step.role, operation, selector, outcome, code, projection,
            pre, tuple(self.boundaries), post, tuple(self.events), counters, status,
        )
        self.details.append(observation)
        evidence_available = (
            isinstance(pre, Available) and isinstance(post, Available)
            and all(isinstance(item.image, Available) for item in self.boundaries)
            and not self.errors
        )
        self.terminals.append(StepTerminal(
            number, selector, outcome, code,
            "projected" if projection is not None else "withheld" if outcome == "returned" else "none",
            counters.commit, counters.rollback, counters.close,
            "available" if evidence_available else "unavailable", status,
        ))
        # Reserve the small header/terminal envelope before retaining more
        # detail or beginning another repository operation.
        if not _wire_fits(tuple(self.details), 245760):
            self.latch("harness-capacity")
        if outcome == "not-started" or step.role == "setup" and outcome != "returned":
            self.stopped = True

    def dispose(self) -> None:
        self.finalizing = True
        # Failed repository close is uncertainty even if this one extra attempt
        # subsequently releases the local object. It cannot establish rollback.
        outstanding = [session for session in self.sessions if not session.closed]
        try:
            if outstanding or self.orphan is not None:
                self.latch("harness-cleanup-uncertain")
                if len(outstanding) > 1:
                    self.unknown_resources = True
                if outstanding:
                    self.cleanup_action("extra_close", outstanding[0].close)
                elif self.orphan is not None:
                    # Invalid begin result never entered the repository context.
                    # Use the same instrumented close/reserved cleanup budget.
                    if self.ledger is not None:
                        self.cleanup_action("extra_close", lambda: self.call("close", self.orphan))
                    else:
                        self.cleanup_action("extra_close", self.orphan)
        finally:
            if self.case is not None:
                try:
                    dispose = self.case.dispose
                    _need(callable(dispose))
                except Exception:
                    self.dispose_status = "raised"
                    self.latch("harness-cleanup-uncertain")
                else:
                    self.cleanup_action("dispose", dispose)

    def report(self) -> HarnessObservation:
        sessions = (None if self.unknown_resources
                    else sum(not session.closed for session in self.sessions))
        # A throwing factory owns its unobserved partial cleanup. §15.6(1)
        # requires uncertain cleanup without inventing a cleanup failure that
        # would supersede the fixed factory-unavailable evidence code.
        factory_cleanup_unobserved = (
            self.case is None and "harness-factory-unavailable" in self.errors)
        if (sessions is None or sessions) and not factory_cleanup_unobserved:
            self.latch("harness-cleanup-uncertain")
        if self.errors and self.details and self.details[-1].result is not None:
            failure = next(item for item in _PRECEDENCE if item in self.errors)
            self.details[-1] = replace(
                self.details[-1], result=None, post=Unavailable(failure))
            self.terminals[-1] = replace(
                self.terminals[-1], result_state="withheld", evidence="unavailable")
        cleanup = CleanupDetail(
            self.disarm_status, self.unbind_status, self.dispose_status,
            self.extra_close_status, sessions,
        )
        code = next((item for item in _PRECEDENCE if item in self.errors), None)
        header = dict(
            mode="mock-sql-only", case_id=self.input.case_id,
            matrix_id=self.input.case_id[:4].upper(),
            input_hash=self.admitted.input_hash, retained_format_hash=self.admitted.retained_hash,
            completion=("cancelled" if self.cancelled else "stopped" if self.stopped else "complete"),
            evidence_code=code,
            cleanup=("uncertain" if factory_cleanup_unobserved
                     or "harness-cleanup-uncertain" in self.errors else "closed"),
            cleanup_detail=cleanup,
        )
        detailed = DetailedObservation(
            **header, steps=tuple(self.details), stopped_steps=tuple(self.stopped_steps))
        if "harness-capacity" not in self.errors and _wire_fits(detailed, 262144):
            return detailed
        self.latch("harness-capacity")
        header["completion"] = "cancelled" if self.cancelled else "stopped"
        header["evidence_code"] = next(item for item in _PRECEDENCE if item in self.errors)
        terminals = tuple(replace(
            item, evidence="unavailable",
            result_state="withheld" if item.outcome == "returned" else "none",
        ) for item in self.terminals)
        # Terminal records have only bounded closed labels/hashes/counts. Raw
        # rows/results/events cannot enter this reserved, <=6-slot envelope.
        return CapacityObservation(**header, steps=terminals)


def run_case(input: HarnessInput, *, factory: SyntheticCaseFactory,
             control: RunControl) -> HarnessObservation:
    """Run exactly one closed synthetic case; no defaults, retries or I/O.

    Invalid input raises OperationalError with harness-disabled/input-invalid.
    After admission, collaborator failures become fixed safe observations.
    Factory implementations own partial-allocation cleanup if create raises.
    Process-termination BaseExceptions propagate after best-effort cleanup.
    """
    admitted = _inputs(input)
    run = _Run(input, admitted, control)
    try:
        run.poll()
        if not run.errors:
            try:
                run.case = factory.create(input)
            except Exception:
                run.unknown_resources = True
                run.latch("harness-factory-unavailable")
            else:
                try:
                    run.model_check()
                except Exception:
                    run.latch("harness-model-invalid")
        if not run.errors:
            for number, step in enumerate(_schedule(input.case_id), 1):
                run.poll()
                if run.errors or run.stopped:
                    break
                run.execute(step, number)
    finally:
        run.dispose()
    run.poll()
    return run.report()
