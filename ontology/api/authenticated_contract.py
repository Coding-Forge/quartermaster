"""Strict, disabled I3 read contracts. No application, storage or identity I/O."""

from datetime import date, datetime
from enum import StrEnum
import json
import re
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID as ParsedUUID

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, Field, JsonValue, StringConstraints,
    model_validator,
)


MAX_INTEGER = 9007199254740991
MAX_BYTES = 1024 * 1024


def canonical_uuid(value: str) -> str:
    if str(ParsedUUID(value)) != value:
        raise ValueError("UUID format")
    return value


def utc(value: str) -> str:
    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?Z", value,
        re.ASCII,
    ):
        raise ValueError("UTC format")
    datetime.fromisoformat(value[:-1] + "+00:00")
    return value


def iso_date(value: str) -> str:
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("date format")
    return value


def opaque(value: str) -> str:
    if not 1 <= len(value.encode("utf-8")) <= 4096:
        raise ValueError("opaque bound")
    return value


UUID = Annotated[str, AfterValidator(canonical_uuid)]
Hash = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$", min_length=64, max_length=64)]
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9]*([._-][a-z0-9]+)*$", min_length=1, max_length=128)]
Version = Annotated[str, StringConstraints(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$", max_length=128)]
Text = Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"\S")]
SqlIdentifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", min_length=1, max_length=128)]
Revision = Annotated[int, Field(strict=True, ge=1, le=MAX_INTEGER)]
Checkpoint = Annotated[int, Field(strict=True, ge=0, le=MAX_INTEGER)]
UtcInstant = Annotated[str, AfterValidator(utc)]
Date = Annotated[str, AfterValidator(iso_date)]
OpaqueCursor = Annotated[str, AfterValidator(opaque)]
SafeRef = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
Lifecycle = Literal["draft", "validated", "reviewed", "published", "retired"]
Completeness = Literal["complete", "partial", "baseline-only", "unavailable"]
Origin = Literal["authenticated", "mock-import", "operator-import", "recovery"]
SmallString = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, hide_input_in_errors=True)


class Stamp(Contract):
    store_generation: UUID
    recorded_checkpoint: Checkpoint


class ReleaseRef(Contract):
    release_uid: UUID
    hash_domain: Literal["ontology-published-canonical-document-v1"]
    release_hash: Hash


class HistoryGap(Contract):
    code: Literal[
        "baseline-only", "overwritten-legacy-body", "missing-source-history",
        "retention-disposed", "redacted", "unsupported-format", "legacy-events-not-exposed",
    ]
    from_revision: Checkpoint | None
    to_revision: Checkpoint | None

    @model_validator(mode="after")
    def ordered(self):
        if (self.from_revision is not None and self.to_revision is not None
                and self.from_revision > self.to_revision):
            raise ValueError("gap order")
        return self


class Capabilities(Contract):
    contract: Literal["ontology-v1-proposed"]
    mode: Literal["authenticated-synthetic-proposal"]
    stamp: Stamp
    correlation_id: UUID
    catalog_schema_versions: Annotated[list[SmallString], Field(min_length=1, max_length=8)]
    registered_tools: Annotated[list[str], Field(max_length=0)]

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.catalog_schema_versions)) != len(self.catalog_schema_versions):
            raise ValueError("duplicate schema")
        return self


class CatalogCapability(Contract):
    catalog_id: Id
    name: Text
    actions: Annotated[list[Literal["read", "history"]], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def unique(self):
        if len(self.actions) != len(set(self.actions)):
            raise ValueError("duplicate action")
        return self


class UseCaseCapability(Contract):
    use_case_id: Id
    name: Text
    actions: Annotated[list[Literal["read", "history"]], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def unique(self):
        if len(self.actions) != len(set(self.actions)):
            raise ValueError("duplicate action")
        return self


class CatalogPin(Contract):
    store_generation: UUID
    use_case_uid: UUID
    use_case_id: Id
    assignment_revision: Revision
    catalog_uid: UUID
    catalog_id: Id
    catalog_version: Version
    release_uid: UUID
    release_hash: Hash
    hash_domain: Literal["ontology-published-canonical-document-v1"]


class SnapshotDeclaration(Contract):
    column: SqlIdentifier
    value: Date


class SourceDeclaration(Contract):
    source_uid: UUID
    source_id: Id
    snapshot: SnapshotDeclaration
    dataset_version: Id
    calculation_version: Id


class ContractRef(Contract):
    contract_uid: UUID
    contract_version: SmallString
    schema_hash: Hash


class BoundDataset(Contract):
    binding_uid: UUID
    binding_revision: Revision
    source: SourceDeclaration
    dataset_uid: UUID
    dataset_manifest_hash: Hash
    snapshot_uid: UUID
    snapshot_manifest_hash: Hash
    record_contracts: Annotated[list[ContractRef], Field(min_length=1, max_length=16)]
    calculation_code_hash: Hash


class ExecutionPin(Contract):
    catalog_pin: CatalogPin
    bound_dataset: BoundDataset


class VersionSummary(Contract):
    catalog_id: Id
    catalog_version: Version
    revision: Revision
    content_revision: Revision | None
    state: Lifecycle
    current_state: Lifecycle
    release: ReleaseRef | None


class CatalogView(Contract):
    catalog: dict[str, JsonValue]
    catalog_uid: UUID
    version_uid: UUID
    revision: Revision
    content_revision: Revision | None
    state: Lifecycle
    current_state: Lifecycle
    document_hash: Hash
    release: ReleaseRef | None
    stamp: Stamp
    inspection_only: bool
    history_completeness: Completeness
    gaps: Annotated[list[HistoryGap], Field(max_length=20)]

    @model_validator(mode="after")
    def history(self):
        if (self.history_completeness == "complete") != (len(self.gaps) == 0):
            raise ValueError("history completeness")
        if self.content_revision is None and not self.gaps:
            raise ValueError("unknown content history")
        return self


class SchemaView(Contract):
    schema_version: SmallString
    schema_hash: Hash
    format_uid: UUID
    schema_: dict[str, JsonValue] = Field(alias="schema")
    stamp: Stamp
    correlation_id: UUID


class AssignmentView(Contract):
    use_case_uid: UUID
    use_case_id: Id
    assignment_revision: Checkpoint
    target: CatalogPin | None
    state: Literal["unassigned", "draft", "validated", "reviewed", "published", "retired"]
    current_state: Literal["unassigned", "draft", "validated", "reviewed", "published", "retired"]
    stamp: Stamp
    inspection_only: bool
    correlation_id: UUID
    history_completeness: Completeness

    @model_validator(mode="after")
    def consistent(self):
        if (self.target is None) != (self.state == "unassigned"):
            raise ValueError("assignment state")
        if self.target is not None and (
            self.assignment_revision != self.target.assignment_revision
            or self.use_case_uid != self.target.use_case_uid
            or self.use_case_id != self.target.use_case_id
        ):
            raise ValueError("assignment target")
        return self


class BindingView(Contract):
    use_case_uid: UUID
    source_uid: UUID
    source_id: Id
    binding_uid: UUID | None
    binding_revision: Checkpoint
    state: Literal["bound", "unbound", "unavailable"]
    current_state: Literal["bound", "unbound", "unavailable"]
    target: ExecutionPin | None
    stamp: Stamp
    inspection_only: Literal[True]
    correlation_id: UUID
    history_completeness: Completeness

    @model_validator(mode="after")
    def consistent(self):
        if self.binding_revision == 0 and (
            self.binding_uid is not None or self.state != "unbound" or self.target is not None
        ):
            raise ValueError("binding initial state")
        if self.binding_revision > 0 and self.binding_uid is None:
            raise ValueError("binding identity")
        if (self.state == "unbound" and self.target is not None
                or self.state == "bound" and self.target is None):
            raise ValueError("binding state")
        if self.target is not None:
            dataset = self.target.bound_dataset
            if (dataset.binding_uid != self.binding_uid
                    or dataset.binding_revision != self.binding_revision
                    or dataset.source.source_uid != self.source_uid
                    or dataset.source.source_id != self.source_id
                    or self.target.catalog_pin.use_case_uid != self.use_case_uid):
                raise ValueError("binding target")
        return self


class CatalogTarget(Contract):
    kind: Literal["catalog-pin"]
    pin: CatalogPin


class ExecutionTarget(Contract):
    kind: Literal["execution-pin"]
    pin: ExecutionPin


class RecordTarget(Contract):
    kind: Literal["record"]
    record_uid: UUID
    record_revision: Revision
    segment_no: Revision | None


TargetRef = Annotated[CatalogTarget | ExecutionTarget | RecordTarget, Field(discriminator="kind")]


class HistoryEvent(Contract):
    change_ref: UUID
    change_seq: Checkpoint
    recorded_at: UtcInstant
    action: Id
    revision: Revision
    content_revision: Revision | None
    actor_ref: Id | None
    origin: Origin
    prior_target: TargetRef | None
    new_target: TargetRef | None
    inspection_only: Literal[True]
    availability: Literal["available", "unavailable"]
    history_completeness: Completeness


class EffectiveRange(Contract):
    from_: UtcInstant = Field(alias="from")
    to: UtcInstant | None


class RecordRevisionSummary(Contract):
    record_uid: UUID
    record_revision: Revision
    change_seq: Checkpoint
    recorded_at: UtcInstant
    effective_ranges: Annotated[list[EffectiveRange], Field(max_length=2000)]
    content_hash: Hash | None
    origin: Origin
    history_completeness: Completeness


class Endpoint(Contract):
    direction: Literal["source", "target"]
    entity_record_uid: UUID


class InputLink(Contract):
    record_uid: UUID
    record_revision: Revision
    segment_no: Revision
    role: Id


class ReadOperationalSegment(Contract):
    segment_no: Revision
    effective_from: UtcInstant
    effective_to: UtcInstant | None
    operation: Literal["upsert", "tombstone"]
    snapshot_uid: UUID
    ingest_uid: UUID
    calculation_uid: UUID | None
    payload: dict[str, JsonValue] | None
    endpoints: Annotated[list[Endpoint], Field(max_length=2)]
    input_links: Annotated[list[InputLink], Field(max_length=200)]

    @model_validator(mode="after")
    def payload_state(self):
        if (self.payload is None) != (self.operation == "tombstone"):
            raise ValueError("segment payload")
        return self


class DatasetInspectionSelection(Contract):
    dataset_uid: UUID
    dataset_manifest_hash: Hash
    snapshot_uid: UUID
    snapshot_manifest_hash: Hash
    source_uid: UUID
    snapshot_as_of_date: Date
    dataset_version: Id
    calculation_version: Id
    dataset_state_at_checkpoint: Literal["sealed", "withdrawn"]
    current_dataset_state: Literal["sealed", "withdrawn", "unavailable"]


class RecordView(Contract):
    record_uid: UUID
    record_kind: Literal["entity", "relationship", "evidence"]
    record_revision: Revision
    source_uid: UUID
    definition_uid: UUID | None
    evidence_kind: Id | None
    key: Annotated[list[tuple[Id, SmallString, str | int | bool]], Field(min_length=1, max_length=32)]
    release: ReleaseRef
    contract_hash: Hash
    stamp: Stamp
    segment: ReadOperationalSegment | None
    historical_availability: Literal["available", "tombstoned", "redacted", "unavailable"]
    release_state_at_checkpoint: Lifecycle
    current_release_state: Literal["draft", "validated", "reviewed", "published", "retired", "unavailable"]
    selected_dataset: DatasetInspectionSelection | None
    inspection_only: Literal[True]
    history_completeness: Completeness
    gaps: Annotated[list[HistoryGap], Field(max_length=20)]
    correlation_id: UUID

    @model_validator(mode="after")
    def variant(self):
        if (self.history_completeness == "complete") != (len(self.gaps) == 0):
            raise ValueError("history completeness")
        if ((self.definition_uid is None) == (self.evidence_kind is None)
                or (self.record_kind == "evidence") != (self.evidence_kind is not None)):
            raise ValueError("record variant")
        if self.historical_availability not in ("available", "tombstoned"):
            raise ValueError("unavailable requires error")
        if self.segment is None:
            raise ValueError("missing segment")
        if (self.segment.operation == "tombstone") != (self.historical_availability == "tombstoned"):
            raise ValueError("record availability")
        for _, kind, value in self.key:
            expected = {"string": str, "integer": int, "boolean": bool}.get(kind)
            if expected is None or type(value) is not expected:
                raise ValueError("typed key")
            if type(value) is int and abs(value) > MAX_INTEGER:
                raise ValueError("key range")
        return self


T = TypeVar("T")


class Page(Contract, Generic[T]):
    items: Annotated[list[T], Field(max_length=100)]
    next_cursor: OpaqueCursor | None
    stamp: Stamp
    inspection_only: bool
    correlation_id: UUID
    history_completeness: Completeness
    gaps: Annotated[list[HistoryGap], Field(max_length=20)]

    @model_validator(mode="after")
    def no_cursor_only(self):
        if (self.history_completeness == "complete") != (len(self.gaps) == 0):
            raise ValueError("history completeness")
        if not self.items and self.next_cursor is not None:
            raise ValueError("cursor-only page")
        return self


class RecordUnavailableStub(Contract):
    kind: Literal["record"]
    record_uid: UUID
    record_revision: Revision | None
    segment_no: Revision | None
    availability: Literal["redacted", "unavailable", "disposed"]


class CatalogUnavailableStub(Contract):
    kind: Literal["catalog-version"]
    catalog_id: Id
    catalog_version: Version
    revision: Revision | None
    availability: Literal["redacted", "unavailable", "disposed"]


class HistoryUnavailableDetail(Contract):
    kind: Literal["history-availability"]
    history_completeness: Completeness
    gaps: Annotated[list[HistoryGap], Field(max_length=5)]
    stub: Annotated[RecordUnavailableStub | CatalogUnavailableStub, Field(discriminator="kind")] | None


class FieldIssue(Contract):
    path: Annotated[list[Literal["$unknown", "catalog_version"] | Annotated[int, Field(ge=0, le=MAX_INTEGER)]], Field(max_length=16)]
    code: Literal["required", "type", "range", "format", "unknown-field", "reference", "invariant", "unsupported"]

    @model_validator(mode="after")
    def bounded_path(self):
        if len(json.dumps(self.path, separators=(",", ":"), ensure_ascii=True)) > 256:
            raise ValueError("issue path bound")
        return self


# Fixed catalog: neither collaborator exception messages nor request text is used.
ERRORS = {
    "request-invalid": (400, "Invalid request."),
    "authentication-required": (401, "Authentication required."),
    "reauthentication-required": (401, "Reauthentication required."),
    "scope-denied": (403, "Operation denied."),
    "delegation-denied": (403, "Delegation denied."),
    "origin-denied": (403, "Origin denied."),
    "resource-unavailable": (404, "Resource unavailable."),
    "operation-unavailable": (404, "Operation unavailable."),
    "store-generation-conflict": (409, "Store generation changed."),
    "pin-conflict": (409, "Pin changed."),
    "binding-conflict": (409, "Binding changed."),
    "cursor-stale": (409, "Cursor is stale."),
    "history-unavailable": (410, "History unavailable."),
    "history-redacted": (410, "History unavailable."),
    "history-disposed": (410, "History unavailable."),
    "effective-state-unavailable": (410, "Effective state unavailable."),
    "format-unavailable": (410, "Format unavailable."),
    "request-too-large": (413, "Request too large."),
    "media-type-unsupported": (415, "Unsupported media type."),
    "validation-failed": (422, "Validation failed."),
    "selector-invalid": (422, "Invalid selector."),
    "storage-format-unsupported": (422, "Storage format unsupported."),
    "contract-unsupported": (422, "Contract unsupported."),
    "request-budget-exceeded": (429, "Request budget exceeded."),
    "internal-error": (500, "Internal error."),
    "evidence-invalid": (502, "Invalid evidence."),
    "integrity-mismatch": (502, "Integrity mismatch."),
    "storage-unavailable": (503, "Read service unavailable."),
    "delegation-unavailable": (503, "Delegation unavailable."),
    "audit-unavailable": (503, "Audit unavailable."),
    "authority-fenced": (503, "Authority unavailable."),
    "capacity-unavailable": (503, "Capacity unavailable."),
    "deadline-exceeded": (504, "Deadline exceeded."),
}


class Error(Contract):
    code: SmallString
    message: Annotated[str, StringConstraints(max_length=256)]
    request_id: UUID
    correlation_id: UUID
    retryable: Literal[False]
    outcome: Literal["not-applicable"]
    issues: Annotated[list[FieldIssue], Field(max_length=20)]
    issues_truncated: bool
    detail: HistoryUnavailableDetail | None

    @model_validator(mode="after")
    def fixed(self):
        if self.code not in ERRORS or self.message != ERRORS[self.code][1]:
            raise ValueError("fixed error")
        if self.detail is not None and ERRORS[self.code][0] != 410:
            raise ValueError("error detail")
        return self


class Operation(StrEnum):
    CAPABILITIES = "capabilities"
    CATALOGS = "catalogs"
    USE_CASES = "use-cases"
    SCHEMA = "catalog-schema"
    VERSIONS = "versions"
    CATALOG = "catalog"
    CATALOG_HISTORY = "catalog-history"
    ASSIGNMENT = "assignment"
    ASSIGNMENT_HISTORY = "assignment-history"
    BINDING = "binding"
    BINDING_HISTORY = "binding-history"
    RECORD = "record"
    RECORD_HISTORY = "record-history"


PAGE_TYPES = {
    Operation.CATALOGS: CatalogCapability,
    Operation.USE_CASES: UseCaseCapability,
    Operation.VERSIONS: VersionSummary,
    Operation.CATALOG_HISTORY: HistoryEvent,
    Operation.ASSIGNMENT_HISTORY: HistoryEvent,
    Operation.BINDING_HISTORY: HistoryEvent,
    Operation.RECORD_HISTORY: RecordRevisionSummary,
}
SINGLE_TYPES = {
    Operation.CAPABILITIES: Capabilities, Operation.SCHEMA: SchemaView,
    Operation.CATALOG: CatalogView, Operation.ASSIGNMENT: AssignmentView,
    Operation.BINDING: BindingView, Operation.RECORD: RecordView,
}
HISTORY = frozenset({
    Operation.CATALOG_HISTORY, Operation.ASSIGNMENT_HISTORY,
    Operation.BINDING_HISTORY, Operation.RECORD_HISTORY, Operation.RECORD,
})


class Query(Contract):
    store_generation: UUID | None = None
    checkpoint: Checkpoint | None = None
    effective_at: UtcInstant | None = None
    dataset_uid: UUID | None = None
    dataset_manifest_hash: Hash | None = None
    schema_version: SmallString | None = None

    @model_validator(mode="after")
    def pairs(self):
        if ((self.store_generation is None) != (self.checkpoint is None)
                or (self.dataset_uid is None) != (self.dataset_manifest_hash is None)):
            raise ValueError("selector pair")
        return self


class ReadIntent(Contract):
    operation: Operation
    canonical_route: Annotated[str, StringConstraints(min_length=1, max_length=1024)]
    resource_id: Id | None = None
    version: Version | None = None
    source_id: Id | None = None
    record_uid: UUID | None = None
    query: Query
    limit: Annotated[int, Field(strict=True, ge=1, le=100)] = 50
    cursor: OpaqueCursor | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def closed_shape(self):
        catalog_ops = {Operation.VERSIONS, Operation.CATALOG, Operation.CATALOG_HISTORY}
        use_case_ops = {
            Operation.ASSIGNMENT, Operation.ASSIGNMENT_HISTORY,
            Operation.BINDING, Operation.BINDING_HISTORY,
        }
        record_ops = {Operation.RECORD, Operation.RECORD_HISTORY}
        if (self.resource_id is not None) != (self.operation in catalog_ops | use_case_ops):
            raise ValueError("resource shape")
        if (self.version is not None) != (self.operation in {Operation.CATALOG, Operation.CATALOG_HISTORY}):
            raise ValueError("version shape")
        if (self.source_id is not None) != (self.operation in {Operation.BINDING, Operation.BINDING_HISTORY}):
            raise ValueError("source shape")
        if (self.record_uid is not None) != (self.operation in record_ops):
            raise ValueError("record shape")
        validate_query(self.operation, self.query)
        if self.cursor is not None and (self.operation not in PAGE_TYPES or self.query != Query() or self.limit != 50):
            raise ValueError("cursor alternative")
        return self


def validate_query(operation: Operation, query: Query) -> None:
    if operation == Operation.CAPABILITIES and query != Query():
        raise ValueError("capabilities query")
    if operation == Operation.SCHEMA:
        if query != Query(schema_version=query.schema_version):
            raise ValueError("schema query")
    elif query.schema_version is not None:
        raise ValueError("schema query")
    if operation == Operation.RECORD:
        if query.store_generation is None or query.effective_at is None:
            raise ValueError("record selector")
    elif (query.effective_at is not None or query.dataset_uid is not None
          or query.dataset_manifest_hash is not None):
        raise ValueError("record selector")


class PageState(Contract):
    operation: Operation
    canonical_route: Annotated[str, StringConstraints(min_length=1, max_length=1024)]
    normalized_query: Query
    limit: Annotated[int, Field(strict=True, ge=1, le=100)]
    subject_binding: SafeRef
    tenant_id: UUID
    workspace_id: UUID
    policy_epoch: SafeRef
    store_generation: UUID
    recorded_checkpoint: Checkpoint
    relevant_assignment_binding_status_fingerprint: Hash
    last_admitted_stable_key: Annotated[tuple[SmallString | Checkpoint, ...], Field(min_length=1, max_length=3)]
    issued_at: UtcInstant
    expires_at: UtcInstant

    @model_validator(mode="after")
    def closed_shape(self):
        if self.operation not in PAGE_TYPES:
            raise ValueError("page operation")
        validate_query(self.operation, self.normalized_query)
        if (self.normalized_query.store_generation is not None
                and (self.normalized_query.store_generation != self.store_generation
                     or self.normalized_query.checkpoint != self.recorded_checkpoint)):
            raise ValueError("page selector")
        return self


class BoundaryFailure(Exception):
    """Only a closed code crosses collaborator boundaries; no free-form detail."""

    def __init__(self, code: str):
        self.code = code if code in ERRORS else "internal-error"
        super().__init__(self.code)
