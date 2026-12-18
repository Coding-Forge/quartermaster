"""Strict managed-record envelopes, separate from mock and cloud-pilot DTOs."""

from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from managed_canonical import canonical, validate_typed


PHYSICAL_VERSION = "ontology-managed-records-3"
RECORD_FORMAT = "ontology-source-record-v1"
CONTRACT = "ontology-managed-records-v1"
MODE = "source-backed-managed"
Guid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")]
Hash = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]*$", max_length=128)]
Version = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Counter = Annotated[int, Field(ge=0, le=9007199254740991)]
Revision = Annotated[int, Field(ge=1, le=9007199254740991)]
Kind = Literal["entity", "relationship", "evidence"]
Operation = Literal[
    "ontology.import-dataset", "ontology.save-catalog", "ontology.copy-catalog-version",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Stamp(Strict):
    store_generation: Guid
    checkpoint: Counter


class Subject(Strict):
    """Produced by an injected authenticator, never from browser JSON."""

    tenant_id: Guid
    oid: Guid
    actor_ref: str
    admission_fingerprint: Hash


class Coverage(Strict):
    source_uid: Guid | None
    disposition: Literal["included", "excluded", "blocked"]
    reference: str
    reason: str


class Completeness(Strict):
    status: Literal["complete", "partial", "baseline-only", "unavailable"]
    gaps: Annotated[list[str], Field(max_length=20)]


class TypedKey(Strict):
    name: str
    value: dict[str, Any]

    @field_validator("value")
    @classmethod
    def typed_value(cls, value):
        return validate_typed(value)


class RecordIdentity(Strict):
    source_uid: Guid
    kind: Kind
    definition_uid: Guid | None
    evidence_kind: Id | None
    key: Annotated[list[TypedKey], Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def identity_shape(self):
        from managed_canonical import require
        require(len({k.name for k in self.key}) == len(self.key)
                and all(k.value["t"] not in ("null", "float64") for k in self.key), "source-key-invalid")
        require((self.kind == "evidence" and self.definition_uid is None
                 and self.evidence_kind is not None)
                or (self.kind != "evidence" and self.definition_uid is not None
                    and self.evidence_kind is None), "identity-invalid")
        return self


class InputReference(Strict):
    record_uid: Guid
    revision: Revision
    segment_no: Annotated[int, Field(ge=1, le=32)]
    role: str


class RecordView(Strict):
    record_uid: Guid
    revision: Revision
    dataset_uid: Guid
    contract_uid: Guid
    catalog_revision: Revision
    identity: RecordIdentity
    content_hash: Hash
    payload: dict[str, Any]
    endpoints: dict[Literal["source", "target"], Guid]
    inputs: Annotated[list[InputReference], Field(max_length=200)]
    history: Completeness


T = TypeVar("T")


class Page(Strict, Generic[T]):
    stamp: Stamp
    items: Annotated[list[T], Field(max_length=100)]
    next_cursor: str | None
    history: Completeness
    coverage: Annotated[list[Coverage], Field(max_length=64)]


class SourceContext(Strict):
    source_object: str
    source_as_of: str | None
    dataset_version: str | None
    calculation_version: str | None
    captured_at: str | None


class DefinitionCounts(Strict):
    source_object: str
    kind: Kind
    definition_uid: Guid | None
    evidence_kind: Id | None
    source_rows: Counter | None
    captured_rows: Counter | None
    accepted_source_rows: Counter | None
    rejected_source_rows: Counter | None
    managed_records: Counter | None
    reused_revisions: Counter | None
    appended_revisions: Counter | None


class DatasetReconciliation(Strict):
    scope: Literal["current-admission"]
    count_scope: Literal["caller-visible", "admitted-whole-dataset"]
    disclosure: Literal["available", "withheld", "unavailable"]
    source_rows: Counter | None
    captured_rows: Counter | None
    accepted_source_rows: Counter | None
    rejected_source_rows: Counter | None
    membership_records: Counter | None
    managed_records: Counter | None
    entity_records: Counter | None
    relationship_records: Counter | None
    evidence_records: Counter | None
    reused_revisions: Counter | None
    appended_revisions: Counter | None
    by_definition: Annotated[list[DefinitionCounts], Field(max_length=100)] | None


class DatasetContext(Strict):
    disclosure: Literal["available", "withheld", "unavailable"]
    source_as_of: str | None
    dataset_version: str | None
    calculation_version: str | None
    capture_started_at: str | None
    capture_completed_at: str | None
    capture_consistency: Literal["sequential-not-atomic", "unavailable"]
    objects: Annotated[list[SourceContext], Field(max_length=64)] | None


class DatasetSummary(Strict):
    dataset_uid: Guid
    source_uid: Guid
    catalog_revision: Revision
    catalog_id: Id
    catalog_version: Version
    contract_uid: Guid
    snapshot_uid: Guid
    snapshot_manifest_hash: Hash
    manifest_hash: Hash
    mapping_hash: Hash
    history: Completeness
    context: DatasetContext
    reconciliation: DatasetReconciliation


class CatalogRecord(Strict):
    catalog_id: Id
    catalog_version: Version
    revision: Revision
    state: Literal["draft", "published", "retired"]
    document_hash: Hash
    source_manifest_hash: Hash
    mapping_hash: Hash
    catalog: dict[str, Any]
    datasets: Annotated[list[DatasetSummary], Field(max_length=100)]
    coverage: Annotated[list[Coverage], Field(max_length=64)]
    stamp: Stamp

    @field_validator("catalog")
    @classmethod
    def bounded_document(cls, value):
        canonical(value, 786432)
        return value


class SaveCatalog(Strict):
    expected_revision: Revision
    expected_source_manifest_hash: Hash
    catalog: dict[str, Any]


class CopyCatalog(Strict):
    source_catalog_id: Id
    source_version: Version
    expected_source_revision: Revision
    expected_source_manifest_hash: Hash
    catalog_version: Version
    name: Annotated[str, Field(min_length=1, max_length=2000)]
    description: Annotated[str, Field(min_length=1, max_length=2000)]
    change_summary: Annotated[str, Field(min_length=1, max_length=2000)]


class RevisionSummary(Strict):
    revision: Revision
    recorded_at: str
    content_hash: Hash | None
    action: str
    actor_ref: str | None


class RequestStatus(Strict):
    request_uuid: Guid
    status: Literal["pending", "unknown", "committed", "aborted"]
    operation: Operation
    result: dict[str, Any] | None
    authority_reference: str | None


class MutationIntent(Strict):
    operation: Operation
    operation_version: Literal["1"]
    request_uuid: Guid
    subject: Subject
    target: dict[str, Any]
    expected: Stamp
    policy_reference: str
    operator_approval_reference: str | None
    proposed: dict[str, Any]

    def request_hash(self) -> str:
        from managed_canonical import digest
        return digest("request", self.model_dump(mode="json"))


class Conflict(Strict):
    code: str
    outcome: Literal["not-applied"]
    request_uuid: Guid
    expected_revision: Revision | None
    current_revision: Revision | None
    expected_source_manifest_hash: Hash | None
    current_source_manifest_hash: Hash | None
