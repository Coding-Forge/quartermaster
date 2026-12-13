"""Admitted immutable synthetic read projections; no store implementation.

Snapshots expose descriptor-only candidates first. Payload/proof bytes are read
only after current policy admits the complete descriptor closure. Exact retained
catalog validation and I1 row validation are supplied through the pure registry.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
from typing import Annotated, Protocol

from pydantic import Field, StringConstraints, TypeAdapter

from operational_records import OperationalError, canonical_bytes, decode_json
from api.authenticated_boundary import (
    CurrentObjectStatus, CurrentStatus, RequestContext, TargetDescriptor,
    instant, require, ticks, timestamp,
)
from api.authenticated_contract import (
    AssignmentView, BindingView, BoundaryFailure, Capabilities, CatalogCapability,
    CatalogPin, CatalogView, Completeness, Contract, ExecutionPin, Hash, HISTORY,
    HistoryEvent, HistoryGap, Id, MAX_BYTES, Operation, PAGE_TYPES, Page, PageState,
    Query, ReadIntent, RecordRevisionSummary, RecordView, SafeRef, SchemaView, SINGLE_TYPES,
    Stamp, UUID, UseCaseCapability, VersionSummary,
)


@dataclass(frozen=True)
class Candidate:
    target_ref: str
    stable_key: tuple[str | int, ...]
    version_uid: str | None = None


@dataclass(frozen=True, repr=False)
class Projection:
    """Canonical JSON bytes plus exact immutable validation artifacts.

    release_documents entries are (release_uid, canonical published document).
    group bytes are the existing I1 committed direct-dependency format, not a
    new operational schema. No artifact is returned as arbitrary wire metadata.
    """

    payload: bytes
    release_documents: tuple[tuple[str, bytes], ...] = ()
    operational_groups: tuple[bytes, ...] = ()
    change_fact: bytes | None = None


class GapProvenance(Contract):
    """Protected target attribution, not an extensible wire field.

    The attributed target's descriptor must register the exact gap/completeness
    and its entire linked closure must receive current disclosure admission.
    """

    target_ref: SafeRef
    gap: HistoryGap
    operation: Operation
    canonical_route: Annotated[str, StringConstraints(min_length=1, max_length=1024)]
    normalized_query: Query
    stamp: Stamp
    policy_epoch: SafeRef
    limit: Annotated[int, Field(strict=True, ge=1, le=100)]


@dataclass(frozen=True)
class ReadBatch:
    candidates: tuple[Candidate, ...]
    exhausted: bool
    history_completeness: Completeness
    gaps: tuple[HistoryGap, ...]
    gap_provenance: tuple[GapProvenance, ...] = ()


class ReadSnapshot(Protocol):
    """An injected in-memory fake only, not a repository/session adapter.

    stamp is the committed frontier. current_status is separately current and
    must cover publication/assignment/binding/dataset changes through authority.
    candidates returns a complete ordered suffix (<=200), or exhausted=False.
    There is no offset API. Hidden descriptors must never contain payload.
    """

    stamp: Stamp
    current_status: CurrentStatus

    async def root(self, intent: ReadIntent) -> TargetDescriptor: ...
    async def describe(self, target_ref: str) -> TargetDescriptor: ...
    async def candidates(
        self, intent: ReadIntent, stamp: Stamp,
        after: tuple[str | int, ...] | None, budget: int,
    ) -> ReadBatch: ...
    async def project(self, candidate: Candidate, stamp: Stamp) -> Projection: ...
    async def status_at(self, stamp: Stamp) -> tuple[CurrentObjectStatus, ...]:
        """Exact synthetic publication/assignment/binding/dataset state at stamp."""
        ...
    async def recheck(self, captured: CurrentStatus) -> bool: ...


def encode(model: Contract) -> bytes:
    data = model.model_dump(mode="json", by_alias=True)
    try:
        encoded = canonical_bytes(data)
    except OperationalError:
        raise BoundaryFailure("capacity-unavailable") from None
    require(len(encoded) <= MAX_BYTES, "capacity-unavailable")
    return encoded


async def admit_closure(
    context: RequestContext, intent: ReadIntent, snapshot: ReadSnapshot,
    root: TargetDescriptor,
) -> tuple[bool, tuple[TargetDescriptor, ...]]:
    """No actor, prior/new pin, endpoint or input escapes separate admission."""
    pending = [root]
    visited = {}
    descriptors = []
    actor = True
    while pending:
        descriptor = pending.pop()
        if descriptor.target_ref in visited:
            require(visited[descriptor.target_ref] == descriptor)
            continue
        require(len(visited) < 200, "capacity-unavailable")
        decision = await context.admit(intent, descriptor)
        actor = actor and decision.disclose_actor
        visited[descriptor.target_ref] = descriptor
        descriptors.append(descriptor)
        for ref in descriptor.linked_targets:
            linked = await snapshot.describe(ref)
            require(type(linked) is TargetDescriptor and linked.target_ref == ref,
                    "integrity-mismatch")
            pending.append(linked)
    return actor, tuple(descriptors)


async def admitted_page_coverage(context, intent, snapshot, batch, stamp):
    """Establish every gap's lawful scope independently of the row scan.

    A descriptor from an unscanned/filtered candidate is NOT implicitly admitted.
    In particular, null-ended redaction/disposition gaps receive exactly the
    same checks as ranged gaps. Missing attribution suppresses the whole page.
    """
    require(type(batch.gap_provenance) is tuple and len(batch.gap_provenance) <= 20,
            "capacity-unavailable")
    require(len(batch.gap_provenance) == len(batch.gaps), "capacity-unavailable")
    admitted_gaps = []
    for gap, provenance in zip(batch.gaps, batch.gap_provenance):
        require(type(provenance) is GapProvenance, "capacity-unavailable")
        TypeAdapter(SafeRef).validate_python(provenance.target_ref, strict=True)
        require(provenance.gap == gap and provenance.operation == intent.operation
                and provenance.canonical_route == intent.canonical_route
                and provenance.normalized_query == intent.query
                and provenance.stamp == stamp
                and provenance.policy_epoch == context.policy.epoch
                and type(provenance.limit) is int and provenance.limit == intent.limit,
                "capacity-unavailable")
        descriptor = await snapshot.describe(provenance.target_ref)
        require(type(descriptor) is TargetDescriptor
                and descriptor.target_ref == provenance.target_ref
                and descriptor.requires_history
                and gap in descriptor.history_gaps
                and descriptor.history_completeness == batch.history_completeness,
                "capacity-unavailable")
        scoped = False
        if intent.operation in {Operation.CATALOG_HISTORY, Operation.VERSIONS}:
            scoped = matches(descriptor, "catalog", catalog_id=intent.resource_id)
            if intent.operation == Operation.CATALOG_HISTORY:
                scoped = scoped and descriptor.catalog_version == intent.version
        elif intent.operation == Operation.ASSIGNMENT_HISTORY:
            scoped = matches(descriptor, "use-case", use_case_id=intent.resource_id)
        elif intent.operation == Operation.BINDING_HISTORY:
            scoped = matches(descriptor, "source", use_case_id=intent.resource_id,
                             source_id=intent.source_id)
        elif intent.operation == Operation.RECORD_HISTORY:
            scoped = matches(descriptor, "record", record_uid=intent.record_uid)
            require(scoped, "capacity-unavailable")
            scope = context.dependencies.settings.registry.record_scope(
                descriptor.release_uid, descriptor.source_uid,
                descriptor.record_uid, descriptor.record_revision,
            )
            require(type(scope) is tuple and 1 <= len(scope) <= 32
                    and len(set(scope)) == len(scope), "capacity-unavailable")
            for program in scope:
                TypeAdapter(Id).validate_python(program, strict=True)
            scoped = scoped and frozenset(scope) == frozenset(descriptor.required_programs)
        require(scoped, "capacity-unavailable")
        try:
            await admit_closure(context, intent, snapshot, descriptor)
        except BoundaryFailure as failure:
            if failure.code in {"scope-denied", "resource-unavailable"}:
                raise BoundaryFailure("capacity-unavailable") from None
            raise
        require(context.decisions[descriptor.target_ref].disclose_gaps, "capacity-unavailable")
        admitted_gaps.append(gap)
    return batch.history_completeness, admitted_gaps


def validate_identity(intent: ReadIntent, item: Contract) -> None:
    if isinstance(item, (VersionSummary, CatalogCapability)):
        if intent.resource_id is not None:
            require(item.catalog_id == intent.resource_id)
    if isinstance(item, (AssignmentView, UseCaseCapability)):
        if intent.resource_id is not None:
            require(item.use_case_id == intent.resource_id)
    if isinstance(item, (RecordView, RecordRevisionSummary)):
        require(item.record_uid == intent.record_uid)
    if isinstance(item, BindingView):
        require(item.source_id == intent.source_id)
    if isinstance(item, CatalogView):
        require(item.catalog.get("catalog_id") == intent.resource_id
                and item.catalog.get("catalog_version") == intent.version)


def validate_stamp(
    context: RequestContext, intent: ReadIntent, item: Contract, selected: Stamp,
) -> None:
    if hasattr(item, "stamp"):
        require(item.stamp == selected)
    if hasattr(item, "correlation_id"):
        require(item.correlation_id == context.correlation_id)
    if hasattr(item, "change_seq"):
        require(item.change_seq <= selected.recorded_checkpoint)
    historical = intent.operation in HISTORY or intent.query.checkpoint is not None
    if historical and hasattr(item, "inspection_only"):
        require(item.inspection_only is True)
    if isinstance(item, CatalogView):
        require(item.content_revision is None or item.content_revision <= item.revision)
        if item.current_state == "retired" or item.state == "retired":
            require(item.inspection_only is True)
        require(item.state not in ("published", "retired") or item.release is not None)
    if isinstance(item, VersionSummary):
        require(item.content_revision is None or item.content_revision <= item.revision)
    if isinstance(item, AssignmentView) and item.target is not None:
        require(item.target.store_generation == selected.store_generation)
        if item.state == "retired" or item.current_state == "retired":
            require(item.inspection_only is True)
    if isinstance(item, BindingView) and item.target is not None:
        require(item.target.catalog_pin.store_generation == selected.store_generation)


def released_documents(context: RequestContext, proof: Projection) -> dict[str, dict]:
    require(type(proof.release_documents) is tuple and len(proof.release_documents) <= 16)
    documents = {}
    for uid, encoded in proof.release_documents:
        TypeAdapter(UUID).validate_python(uid)
        require(uid not in documents and type(encoded) is bytes)
        document = decode_json(encoded)
        require(canonical_bytes(document) == encoded)
        require(context.dependencies.settings.registry.validate_catalog(encoded) is True)
        require(document["governance"]["status"] == "published")
        # Version128 applies to canonical documents as well as nested pins.
        from api.authenticated_contract import Version
        TypeAdapter(Version).validate_python(document["catalog_version"])
        documents[uid] = document
    return documents


def matches(descriptor: TargetDescriptor, kind: str, **bindings) -> bool:
    return descriptor.kind == kind and all(
        (frozenset(getattr(descriptor, key)) == frozenset(value)
         if key == "required_programs" else getattr(descriptor, key) == value)
        for key, value in bindings.items()
    )


def covered(context: RequestContext, *, kind: str, **bindings) -> None:
    # Never borrow admission from another candidate or a partially denied
    # closure. Metadata kinds can never stand in for record/input admission.
    require(any(matches(descriptor, kind, **bindings)
                for descriptor in context.projection_targets))


def record_bindings(context: RequestContext, group: dict, record: dict) -> dict:
    contracts = [contract for contract in group["contracts"]
                 if contract["contract_uid"] == record["contract_uid"]]
    require(len(contracts) == 1)
    scope = context.dependencies.settings.registry.record_scope(
        group["release"]["release_uid"], group["source"]["source_uid"],
        record["record_uid"], record["revision"],
    )
    require(type(scope) is tuple and 1 <= len(scope) <= 32 and len(set(scope)) == len(scope))
    for program in scope:
        TypeAdapter(Id).validate_python(program, strict=True)
    return {
        "record_uid": record["record_uid"], "resource_uid": record["record_uid"],
        "record_revision": record["revision"], "record_kind": record["kind"],
        "source_id": group["source"]["source_id"], "source_uid": record["source_uid"],
        "release_uid": record["release_uid"], "release_hash": group["release"]["release_hash"],
        "contract_hash": contracts[0]["schema_hash"], "required_programs": scope,
        "catalog_id": group["release"]["document"]["catalog_id"],
        "catalog_version": group["release"]["document"]["catalog_version"],
    }


def validate_candidate_binding(context, intent, item, candidate, descriptor, groups):
    """Bind the returned DTO to this candidate's admitted identity, not its key."""
    if isinstance(item, CatalogCapability):
        require(matches(descriptor, "catalog", catalog_id=item.catalog_id))
        require(descriptor.resource_uid is not None)
    elif isinstance(item, UseCaseCapability):
        require(matches(descriptor, "use-case", use_case_id=item.use_case_id))
        require(descriptor.resource_uid is not None)
    elif isinstance(item, (VersionSummary, CatalogView)):
        catalog_id = item.catalog_id if isinstance(item, VersionSummary) else item.catalog["catalog_id"]
        version = item.catalog_version if isinstance(item, VersionSummary) else item.catalog["catalog_version"]
        uid = candidate.version_uid if isinstance(item, VersionSummary) else item.version_uid
        require(uid is not None and matches(
            descriptor, "catalog", resource_uid=uid, catalog_id=catalog_id,
            catalog_version=version, release_uid=item.release.release_uid if item.release else None,
            release_hash=item.release.release_hash if item.release else None,
        ))
    elif isinstance(item, AssignmentView):
        require(matches(descriptor, "use-case", resource_uid=item.use_case_uid,
                        use_case_id=item.use_case_id))
    elif isinstance(item, BindingView):
        require(matches(descriptor, "source", source_id=item.source_id,
                        resource_uid=item.source_uid, source_uid=item.source_uid,
                        use_case_id=intent.resource_id))
        covered(context, kind="use-case", resource_uid=item.use_case_uid,
                use_case_id=intent.resource_id)
    elif isinstance(item, (RecordView, RecordRevisionSummary)):
        revision = item.record_revision
        eligible = [(group, record) for group in groups for record in group["records"]
                    if record["record_uid"] == item.record_uid and record["revision"] == revision]
        require(len(eligible) == 1)
        group, record = eligible[0]
        require(matches(descriptor, "record", **record_bindings(context, group, record)))
        if isinstance(item, RecordView):
            require(descriptor.segment_no == item.segment.segment_no)
    elif isinstance(item, HistoryEvent):
        require(matches(descriptor, "event", resource_uid=item.change_ref))
        require(descriptor.requires_history)
        if intent.operation == Operation.CATALOG_HISTORY:
            require(descriptor.catalog_id == intent.resource_id
                    and descriptor.catalog_version == intent.version)
        if intent.operation in {Operation.ASSIGNMENT_HISTORY, Operation.BINDING_HISTORY}:
            require(descriptor.use_case_id == intent.resource_id)
        if intent.operation == Operation.BINDING_HISTORY:
            require(descriptor.source_id == intent.source_id)
    elif isinstance(item, SchemaView):
        require(matches(descriptor, "schema", resource_uid=item.format_uid))
    elif isinstance(item, Capabilities):
        require(descriptor.kind == "operation")
    if isinstance(item, (CatalogCapability, UseCaseCapability)):
        decision = context.decisions[descriptor.target_ref]
        require(set(item.actions) <= set(decision.actions))


def check_pin(
    context: RequestContext, pin: CatalogPin, documents: dict, *,
    historical_ref=False, unavailable=False,
) -> dict:
    covered(context, kind="release", resource_uid=pin.release_uid,
            release_uid=pin.release_uid, release_hash=pin.release_hash,
            catalog_id=pin.catalog_id, catalog_version=pin.catalog_version)
    covered(context, resource_uid=pin.use_case_uid, kind="use-case", use_case_id=pin.use_case_id)
    covered(context, resource_uid=pin.catalog_uid, kind="catalog", catalog_id=pin.catalog_id)
    document = documents.get(pin.release_uid)
    require(document is not None)
    require(hashlib.sha256(canonical_bytes(document)).hexdigest() == pin.release_hash
            and document["catalog_id"] == pin.catalog_id
            and document["catalog_version"] == pin.catalog_version
            and pin.store_generation == context.authority.store_generation)
    publication = current_object(context, "catalog-version", pin.release_uid, historical=True)
    require(publication.state in (
        {"published", "retired", "unavailable"} if unavailable else {"published", "retired"}
    ))
    if not historical_ref and not unavailable:
        assignment = current_object(context, "use-case", pin.use_case_uid, historical=True)
        require(assignment.revision == pin.assignment_revision and assignment.target == pin)
        require(assignment.state == publication.state
                and publication.state in {"published", "retired"})
    return document


def check_execution(
    context: RequestContext, pin: ExecutionPin, documents: dict, groups: tuple[dict, ...],
    *, checkpoint: int, unavailable=False, historical_ref=False,
) -> None:
    document = check_pin(
        context, pin.catalog_pin, documents, historical_ref=unavailable or historical_ref,
        unavailable=unavailable,
    )
    bound = pin.bound_dataset
    registered = context.dependencies.settings.registry.source(
        pin.catalog_pin.release_uid, bound.source.source_uid,
    )
    require(registered == bound.source)
    covered(context, resource_uid=bound.source.source_uid, kind="source",
            source_uid=bound.source.source_uid, source_id=bound.source.source_id,
            release_uid=pin.catalog_pin.release_uid)
    covered(context, resource_uid=bound.dataset_uid, kind="dataset",
            source_uid=bound.source.source_uid, source_id=bound.source.source_id,
            release_uid=pin.catalog_pin.release_uid)
    covered(context, resource_uid=bound.snapshot_uid, kind="snapshot",
            source_uid=bound.source.source_uid, source_id=bound.source.source_id,
            release_uid=pin.catalog_pin.release_uid)
    matches = [source for source in document["sources"] if source["id"] == bound.source.source_id]
    require(len(matches) == 1)
    source = matches[0]
    require(source["snapshot"] == bound.source.snapshot.model_dump()
            and source["dataset_version"] == bound.source.dataset_version
            and source["calculation_version"] == bound.source.calculation_version)
    eligible = [group for group in groups if group["dataset"]["dataset_uid"] == bound.dataset_uid]
    require(len(eligible) == 1)
    group = eligible[0]
    require(group["change"]["change_seq"] <= checkpoint)
    publication = current_object(context, "catalog-version", pin.catalog_pin.release_uid, historical=True)
    dataset_status = current_object(context, "dataset", bound.dataset_uid, historical=True)
    if not unavailable and not historical_ref:
        require(publication.state == "published" and dataset_status.state == "sealed")
        assignment = current_object(context, "use-case", pin.catalog_pin.use_case_uid, historical=True)
        require(assignment.state == "published")
    else:
        publication_states = {"published", "retired"}
        dataset_states = {"sealed", "withdrawn"}
        if unavailable:
            publication_states.add("unavailable")
            dataset_states.add("unavailable")
        require(publication.state in publication_states and dataset_status.state in dataset_states)
    dataset, snapshot = group["dataset"], group["snapshot"]
    require(group["release"]["release_uid"] == pin.catalog_pin.release_uid
            and group["release"]["release_hash"] == pin.catalog_pin.release_hash
            and group["source"]["source_uid"] == bound.source.source_uid
            and group["source"]["source_id"] == bound.source.source_id
            and dataset["manifest_hash"] == bound.dataset_manifest_hash
            and snapshot["snapshot_uid"] == bound.snapshot_uid
            and snapshot["manifest_hash"] == bound.snapshot_manifest_hash
            and snapshot["as_of_date"] == bound.source.snapshot.value
            and dataset["dataset_version"] == bound.source.dataset_version
            and dataset["calculation_version"] == bound.source.calculation_version)
    expected_contracts = sorted(
        (contract["contract_uid"], contract["contract_version"], contract["schema_hash"])
        for contract in group["contracts"]
    )
    require(sorted((ref.contract_uid, ref.contract_version, ref.schema_hash)
                   for ref in bound.record_contracts) == expected_contracts)
    require(bound.calculation_code_hash == group["provenance"]["calculation_code_hash"])


def operational_groups(context: RequestContext, proof: Projection, stamp: Stamp) -> tuple[dict, ...]:
    require(type(proof.operational_groups) is tuple and len(proof.operational_groups) <= 64)
    require(sum(len(encoded) for encoded in proof.operational_groups) <= 8 * MAX_BYTES,
            "capacity-unavailable")
    result = []
    for encoded in proof.operational_groups:
        require(type(encoded) is bytes)
        group = context.dependencies.settings.registry.validate_operational_group(encoded)
        require(type(group) is dict and canonical_bytes(group) == encoded)
        require(group["source"]["tenant_uid"] == context.dependencies.settings.tenant_id
                and group["source"]["workspace_uid"] == context.dependencies.settings.workspace_id)
        declared = context.dependencies.settings.registry.source(
            group["release"]["release_uid"], group["source"]["source_uid"],
        )
        require(declared.source_uid == group["source"]["source_uid"]
                and declared.source_id == group["source"]["source_id"]
                and declared.snapshot.value == group["snapshot"]["as_of_date"]
                and declared.dataset_version == group["dataset"]["dataset_version"]
                and declared.calculation_version == group["dataset"]["calculation_version"])
        declarations = [source for source in group["release"]["document"]["sources"]
                        if source["id"] == declared.source_id]
        require(len(declarations) == 1)
        released = declarations[0]
        require(declared.snapshot.model_dump() == released["snapshot"]
                and declared.dataset_version == released["dataset_version"]
                and declared.calculation_version == released["calculation_version"])
        # I1's existing validator proves six-record topology, source/contract/
        # manifest equalities and exact endpoint/input revision/segment closure.
        # All six identities must also have independent current admission.
        for record in group["records"]:
            covered(context, kind="record", **record_bindings(context, group, record))
            for segment in record["segments"]:
                for link in segment["input_links"]:
                    targets = [target for target in group["records"]
                               if target["record_uid"] == link["record_uid"]
                               and target["revision"] == link["revision"]]
                    require(len(targets) == 1)
                    covered(context, kind="input", segment_no=link["segment_no"],
                            **record_bindings(context, group, targets[0]))
        release = group["release"]
        source = group["source"]
        covered(context, kind="release", resource_uid=release["release_uid"],
                release_uid=release["release_uid"], release_hash=release["release_hash"],
                catalog_id=release["document"]["catalog_id"],
                catalog_version=release["document"]["catalog_version"])
        covered(context, kind="source", resource_uid=source["source_uid"],
                source_uid=source["source_uid"], source_id=source["source_id"],
                release_uid=release["release_uid"])
        dataset_programs = tuple(sorted({
            program for record in group["records"]
            for program in record_bindings(context, group, record)["required_programs"]
        }))
        covered(context, resource_uid=group["dataset"]["dataset_uid"], kind="dataset",
                source_uid=source["source_uid"], source_id=source["source_id"],
                release_uid=release["release_uid"], required_programs=dataset_programs)
        covered(context, resource_uid=group["snapshot"]["snapshot_uid"], kind="snapshot",
                source_uid=source["source_uid"], source_id=source["source_id"],
                release_uid=release["release_uid"])
        require(group["change"]["store_generation"] == stamp.store_generation
                and group["change"]["change_seq"] <= stamp.recorded_checkpoint)
        result.append(group)
    require(len({group["change"]["change_seq"] for group in result}) == len(result))
    require([group["change"]["change_seq"] for group in result]
            == sorted(group["change"]["change_seq"] for group in result))
    return tuple(result)


def check_record(
    context: RequestContext, intent: ReadIntent, item: RecordView,
    groups: tuple[dict, ...], stamp: Stamp,
) -> None:
    query = intent.query
    eligible = [group for group in groups
                if group["change"]["change_seq"] <= stamp.recorded_checkpoint]
    if query.dataset_uid is not None:
        eligible = [group for group in eligible
                    if group["dataset"]["dataset_uid"] == query.dataset_uid
                    and group["dataset"]["manifest_hash"] == query.dataset_manifest_hash]
    require(bool(eligible), "effective-state-unavailable")
    group = eligible[-1]
    records = [record for record in group["records"] if record["record_uid"] == item.record_uid]
    require(len(records) == 1)
    record = records[0]
    require(item.record_revision == record["revision"]
            and item.record_kind == record["kind"]
            and item.definition_uid == record["definition_uid"]
            and item.evidence_kind == record["evidence_kind"]
            and item.source_uid == record["source_uid"])
    contracts = [contract for contract in group["contracts"]
                 if contract["contract_uid"] == record["contract_uid"]]
    require(len(contracts) == 1 and item.contract_hash == contracts[0]["schema_hash"])
    require(item.key == [tuple(key) for key in record["key"]])
    effective = ticks(query.effective_at)
    segments = [segment for segment in record["segments"]
                if ticks(segment["effective_from"]) <= effective
                and (segment["effective_to"] is None or effective < ticks(segment["effective_to"]))]
    require(len(segments) == 1, "effective-state-unavailable")
    stored = segments[0]
    wire_segment = {
        key: value for key, value in stored.items()
        if key not in {"classification", "endpoints", "input_links"}
    }
    wire_segment["endpoints"] = [
        {"direction": endpoint["direction"], "entity_record_uid": endpoint["record_uid"]}
        for endpoint in stored["endpoints"]
    ]
    wire_segment["input_links"] = [
        {"record_uid": link["record_uid"], "record_revision": link["revision"],
         "segment_no": link["segment_no"], "role": link["role"]}
        for link in stored["input_links"]
    ]
    require(item.segment.model_dump(mode="json") == wire_segment)
    require(item.release.release_uid == group["release"]["release_uid"]
            and item.release.release_hash == group["release"]["release_hash"])
    if query.dataset_uid is None:
        require(item.selected_dataset is None)
    else:
        selection = item.selected_dataset
        require(selection is not None)
        require(selection.dataset_uid == query.dataset_uid
                and selection.dataset_manifest_hash == query.dataset_manifest_hash
                and selection.snapshot_uid == group["snapshot"]["snapshot_uid"]
                and selection.snapshot_manifest_hash == group["snapshot"]["manifest_hash"]
                and selection.source_uid == group["source"]["source_uid"]
                and selection.snapshot_as_of_date == group["snapshot"]["as_of_date"]
                and selection.dataset_version == group["dataset"]["dataset_version"]
                and selection.calculation_version == group["dataset"]["calculation_version"])


def validate_projection(
    context: RequestContext, intent: ReadIntent, item: Contract, proof: Projection,
    stamp: Stamp, candidate: Candidate, descriptor: TargetDescriptor,
) -> None:
    validate_identity(intent, item)
    validate_stamp(context, intent, item, stamp)
    documents = released_documents(context, proof)
    groups = operational_groups(context, proof, stamp)
    validate_candidate_binding(context, intent, item, candidate, descriptor, groups)
    if isinstance(item, Capabilities):
        require(item.catalog_schema_versions == list(context.dependencies.settings.registry.schema_versions()))
    if isinstance(item, SchemaView):
        version = intent.query.schema_version or context.dependencies.settings.default_schema_version
        require(version in context.dependencies.settings.registry.schema_versions(), "format-unavailable")
        uid, schema_hash, encoded = context.dependencies.settings.registry.schema(version)
        require(item.schema_version == version and item.format_uid == uid
                and item.schema_hash == schema_hash
                and canonical_bytes(item.schema_) == encoded
                and hashlib.sha256(encoded).hexdigest() == schema_hash)
    if isinstance(item, CatalogView):
        encoded = canonical_bytes(item.catalog)
        require(context.dependencies.settings.registry.validate_catalog(encoded) is True)
        require(hashlib.sha256(encoded).hexdigest() == item.document_hash)
        governance = "draft" if item.state in {"draft", "validated", "reviewed"} else item.state
        require(item.catalog["governance"]["status"] == governance)
        covered(context, resource_uid=item.catalog_uid, kind="catalog",
                catalog_id=item.catalog["catalog_id"])
        covered(context, resource_uid=item.version_uid, kind="catalog",
                catalog_id=item.catalog["catalog_id"], catalog_version=item.catalog["catalog_version"])
        if item.release is not None:
            covered(context, kind="release", resource_uid=item.release.release_uid,
                    release_uid=item.release.release_uid, release_hash=item.release.release_hash,
                    catalog_id=item.catalog["catalog_id"], catalog_version=item.catalog["catalog_version"])
            document = documents.get(item.release.release_uid)
            require(document is not None
                    and hashlib.sha256(canonical_bytes(document)).hexdigest() == item.release.release_hash)
            if item.state == "published":
                require(document == item.catalog)
    if isinstance(item, VersionSummary) and item.release is not None:
        covered(context, kind="release", resource_uid=item.release.release_uid,
                release_uid=item.release.release_uid, release_hash=item.release.release_hash,
                catalog_id=item.catalog_id, catalog_version=item.catalog_version)
        document = documents.get(item.release.release_uid)
        require(document is not None and document["catalog_id"] == item.catalog_id
                and document["catalog_version"] == item.catalog_version
                and hashlib.sha256(canonical_bytes(document)).hexdigest() == item.release.release_hash)
    if isinstance(item, AssignmentView) and item.target is not None:
        check_pin(context, item.target, documents)
    if isinstance(item, BindingView) and item.target is not None:
        check_execution(
            context, item.target, documents, groups, checkpoint=stamp.recorded_checkpoint,
            unavailable=item.state == "unavailable",
        )
    if isinstance(item, HistoryEvent):
        # The snapshot is a protected synthetic ChangeSet source, not a legacy
        # event translator. Exact actual checkpoint/time/refs are never invented.
        require(type(proof.change_fact) is bytes)
        fact = HistoryEvent.model_validate_json(proof.change_fact, strict=True)
        require(canonical_bytes(decode_json(proof.change_fact)) == proof.change_fact)
        # Actor filtering is the only permitted change from the protected
        # synthetic SQL ChangeSet-shaped fact.
        require(fact.model_copy(update={"actor_ref": item.actor_ref}) == item)
        if item.actor_ref is not None:
            require(item.actor_ref == fact.actor_ref)
        for ref in (item.prior_target, item.new_target):
            if ref is None:
                continue
            if ref.kind == "catalog-pin":
                check_pin(context, ref.pin, documents, historical_ref=True,
                          unavailable=item.availability == "unavailable")
            elif ref.kind == "execution-pin":
                check_execution(
                    context, ref.pin, documents, groups, checkpoint=item.change_seq,
                    historical_ref=True, unavailable=item.availability == "unavailable",
                )
            else:
                matches = [(group, record) for group in groups for record in group["records"]
                           if record["record_uid"] == ref.record_uid
                           and record["revision"] == ref.record_revision
                           and group["change"]["change_seq"] <= item.change_seq]
                require(bool(matches))
                for group, record in matches:
                    bindings = record_bindings(context, group, record)
                    if ref.segment_no is not None:
                        bindings["segment_no"] = ref.segment_no
                    covered(context, kind="record", **bindings)
                if ref.segment_no is not None:
                    require(any(segment["segment_no"] == ref.segment_no
                                for _, record in matches for segment in record["segments"]))
    if isinstance(item, RecordView):
        check_record(context, intent, item, groups, stamp)
    if isinstance(item, RecordRevisionSummary):
        matching = [(group, record) for group in groups for record in group["records"]
                    if record["record_uid"] == item.record_uid
                    and record["revision"] == item.record_revision]
        require(len(matching) == 1)
        group, record = matching[0]
        require(item.change_seq == group["change"]["change_seq"]
                and item.recorded_at == group["change"]["recorded_at"]
                and item.content_hash == record["content_hash"]
                and item.origin == "mock-import")
        require([value.model_dump(by_alias=True) for value in item.effective_ranges] == [
            {"from": segment["effective_from"], "to": segment["effective_to"]}
            for segment in record["segments"]
        ])


def stable_key(item: Contract, candidate: Candidate) -> tuple:
    if isinstance(item, CatalogCapability):
        return (item.catalog_id,)
    if isinstance(item, UseCaseCapability):
        return (item.use_case_id,)
    if isinstance(item, VersionSummary):
        TypeAdapter(UUID).validate_python(candidate.version_uid)
        return (item.catalog_version, candidate.version_uid)
    if isinstance(item, HistoryEvent):
        return (item.change_seq, item.change_ref)
    if isinstance(item, RecordRevisionSummary):
        return (item.change_seq, item.record_revision)
    return candidate.stable_key


def current_object(context, kind, uid, source_uid=None, *, historical=False):
    objects = context.selected_status if historical else context.status.objects
    matches = [obj for obj in objects
               if obj.kind == kind and obj.resource_uid == uid and obj.source_uid == source_uid]
    require(len(matches) == 1)
    return matches[0]


def validate_current_status(context, intent, item, candidate):
    if isinstance(item, CatalogView):
        status = current_object(context, "catalog-version", item.version_uid)
        require(item.current_state == status.state)
        selected = current_object(context, "catalog-version", item.version_uid, historical=True)
        require(item.revision == selected.revision and item.state == selected.state)
    if isinstance(item, VersionSummary):
        status = current_object(context, "catalog-version", candidate.version_uid)
        require(item.current_state == status.state)
        selected = current_object(context, "catalog-version", candidate.version_uid, historical=True)
        require(item.revision == selected.revision and item.state == selected.state)
    if isinstance(item, AssignmentView):
        status = current_object(context, "use-case", item.use_case_uid)
        require(item.current_state == status.state)
        selected = current_object(context, "use-case", item.use_case_uid, historical=True)
        require(item.assignment_revision == selected.revision and item.state == selected.state
                and item.target == selected.target)
    if isinstance(item, BindingView):
        status = current_object(context, "binding", item.use_case_uid, item.source_uid)
        require(item.current_state == status.state)
        selected = current_object(context, "binding", item.use_case_uid, item.source_uid, historical=True)
        require(item.binding_revision == selected.revision and item.state == selected.state
                and item.target == selected.target)
        # A historical inspection retains its selected pin even after a valid
        # rebind. Current health belongs to the current binding's own target,
        # not to the historical target returned in this inspection.
        if intent.query.checkpoint is None and context.page is None:
            require(item.binding_revision == status.revision
                    and item.state == status.state and item.target == status.target)
        if status.state == "bound":
            require(type(status.target) is ExecutionPin)
            pin = status.target.catalog_pin
            dataset = status.target.bound_dataset
            assignment = current_object(context, "use-case", pin.use_case_uid)
            publication = current_object(context, "catalog-version", pin.release_uid)
            dataset_status = current_object(context, "dataset", dataset.dataset_uid)
            require(assignment.state == "published" and assignment.target == pin
                    and assignment.revision == pin.assignment_revision
                    and publication.state == "published" and dataset_status.state == "sealed")
        if item.state == "unavailable" or item.current_state == "unavailable":
            require(item.inspection_only is True)
    if isinstance(item, RecordView):
        # Release UID is the immutable published version identity for this
        # inspection status, including a currently unavailable/retired release.
        status = current_object(context, "catalog-version", item.release.release_uid)
        require(item.current_release_state == status.state)
        selected = current_object(context, "catalog-version", item.release.release_uid, historical=True)
        require(selected.state != "unavailable", "history-unavailable")
        require(item.release_state_at_checkpoint == selected.state)
        if item.selected_dataset is not None:
            status = current_object(context, "dataset", item.selected_dataset.dataset_uid)
            require(item.selected_dataset.current_dataset_state == status.state)
            selected = current_object(
                context, "dataset", item.selected_dataset.dataset_uid, historical=True,
            )
            require(selected.state != "unavailable", "history-unavailable")
            require(item.selected_dataset.dataset_state_at_checkpoint == selected.state)


async def render_read(
    context: RequestContext, intent: ReadIntent, snapshot: ReadSnapshot,
    read_deadline: datetime,
) -> tuple[bytes, Stamp]:
    try:
        return await _render_read(context, intent, snapshot, read_deadline)
    except BoundaryFailure:
        raise
    except Exception:
        # Never turn stored data or validator failures into client field issues.
        raise BoundaryFailure("integrity-mismatch") from None


async def _render_read(context, intent, snapshot, read_deadline):
    context.fresh(read_deadline)
    frontier = snapshot.stamp
    status = snapshot.current_status
    require(type(frontier) is Stamp and type(status) is CurrentStatus)
    objects = [obj.model_dump(mode="json") for obj in status.objects]
    require(len({(obj.kind, obj.resource_uid, obj.source_uid) for obj in status.objects})
            == len(status.objects))
    require(hashlib.sha256(canonical_bytes(objects)).hexdigest() == status.fingerprint)
    require(frontier.store_generation == context.authority.store_generation
            and status.stamp.store_generation == frontier.store_generation
            and status.stamp.recorded_checkpoint >= frontier.recorded_checkpoint
            and context.authority.watermark >= status.stamp.recorded_checkpoint
            and status.authority_revision == context.authority.fence_revision
            and status.fingerprint == context.authority.status_fingerprint,
            "authority-fenced")
    context.status = status
    root = await snapshot.root(intent)
    require(type(root) is TargetDescriptor)
    if intent.operation in {Operation.VERSIONS, Operation.CATALOG, Operation.CATALOG_HISTORY}:
        require(root.catalog_id == intent.resource_id)
        if intent.version is not None:
            require(root.catalog_version == intent.version)
    if intent.operation in {
        Operation.ASSIGNMENT, Operation.ASSIGNMENT_HISTORY,
        Operation.BINDING, Operation.BINDING_HISTORY,
    }:
        require(root.use_case_id == intent.resource_id)
    if intent.source_id is not None:
        require(root.source_id == intent.source_id)
    if intent.record_uid is not None:
        require(root.record_uid == intent.record_uid)
    if intent.operation in HISTORY or intent.query.checkpoint is not None:
        require(root.requires_history is True)
    await admit_closure(context, intent, snapshot, root)
    page = context.page
    query = intent.query
    if page is not None:
        require(page.relevant_assignment_binding_status_fingerprint == status.fingerprint
                and page.store_generation == frontier.store_generation
                and page.recorded_checkpoint <= frontier.recorded_checkpoint, "cursor-stale")
        selected = Stamp(store_generation=page.store_generation, recorded_checkpoint=page.recorded_checkpoint)
    elif query.store_generation is not None:
        require(query.store_generation == frontier.store_generation, "history-unavailable")
        require(query.checkpoint <= frontier.recorded_checkpoint, "store-generation-conflict")
        selected = Stamp(store_generation=query.store_generation, recorded_checkpoint=query.checkpoint)
    else:
        selected = frontier
    selected_status = await snapshot.status_at(selected)
    require(type(selected_status) is tuple and len(selected_status) <= 200
            and all(type(obj) is CurrentObjectStatus for obj in selected_status))
    require(len({(obj.kind, obj.resource_uid, obj.source_uid) for obj in selected_status})
            == len(selected_status))
    if selected == frontier:
        require(selected_status == status.objects)
    context.selected_status = selected_status
    if intent.operation == Operation.SCHEMA and query.schema_version is not None:
        require(query.schema_version in context.dependencies.settings.registry.schema_versions(),
                "format-unavailable")
    batch = await snapshot.candidates(
        intent, selected, page.last_admitted_stable_key if page else None, 200,
    )
    require(type(batch) is ReadBatch and type(batch.candidates) is tuple
            and type(batch.exhausted) is bool and len(batch.candidates) <= 200,
            "capacity-unavailable")
    require(type(batch.gaps) is tuple and len(batch.gaps) <= 20)
    require(batch.history_completeness in ("complete", "partial", "baseline-only", "unavailable"))
    require((batch.history_completeness == "complete") == (len(batch.gaps) == 0))
    for gap in batch.gaps:
        require(type(gap) is HistoryGap)
    is_page = intent.operation in PAGE_TYPES
    if not is_page:
        require(batch.exhausted and len(batch.candidates) == 1, "resource-unavailable")
    admitted = []
    keys = []
    wire_size = 0
    after = page.last_admitted_stable_key if page else None
    previous = after
    for candidate in batch.candidates:
        context.projection_targets = ()
        context.fresh(read_deadline)
        require(type(candidate) is Candidate and type(candidate.stable_key) is tuple)
        require(1 <= len(candidate.stable_key) <= 3)
        # Validate key types/bounds via the same closed PageState key type.
        TypeAdapter(PageState.model_fields["last_admitted_stable_key"].annotation).validate_python(
            candidate.stable_key, strict=True,
        )
        require(previous is None or candidate.stable_key > previous)
        previous = candidate.stable_key
        descriptor = await snapshot.describe(candidate.target_ref)
        require(type(descriptor) is TargetDescriptor and descriptor.target_ref == candidate.target_ref)
        try:
            disclose_actor, closure = await admit_closure(context, intent, snapshot, descriptor)
        except BoundaryFailure as failure:
            if is_page and failure.code == "resource-unavailable":
                continue
            raise
        context.projection_targets = closure
        proof = await snapshot.project(candidate, selected)
        require(type(proof) is Projection and type(proof.payload) is bytes)
        require(len(proof.payload) <= MAX_BYTES, "capacity-unavailable")
        # decode_json rejects duplicates, floats, oversized ints and nesting.
        decoded = decode_json(proof.payload)
        require(canonical_bytes(decoded) == proof.payload)
        model = PAGE_TYPES[intent.operation] if is_page else SINGLE_TYPES[intent.operation]
        item = model.model_validate_json(proof.payload, strict=True)
        if isinstance(item, HistoryEvent) and not disclose_actor:
            item = item.model_copy(update={"actor_ref": None})
        validate_projection(context, intent, item, proof, selected, candidate, descriptor)
        validate_current_status(context, intent, item, candidate)
        require(stable_key(item, candidate) == candidate.stable_key)
        wire_size += len(encode(item))
        require(wire_size <= MAX_BYTES, "capacity-unavailable")
        admitted.append(item)
        keys.append(candidate.stable_key)
        if is_page and len(admitted) > intent.limit:
            break
    context.fresh(read_deadline)
    if not is_page:
        require(len(admitted) == 1, "resource-unavailable")
        return encode(admitted[0]), selected
    completeness, gaps = await admitted_page_coverage(context, intent, snapshot, batch, selected)
    context.fresh(read_deadline)
    more = len(admitted) > intent.limit
    # Without a known admitted lookahead, an unexhausted scan cannot safely
    # establish a continuation. Never emit hidden-run or empty cursor pages.
    require(batch.exhausted or more, "capacity-unavailable")
    if more:
        admitted = admitted[:intent.limit]
        keys = keys[:intent.limit]
    cursor = None
    if more:
        now = instant(context.fresh())
        expiry = min(
            now + timedelta(seconds=context.dependencies.settings.cursor_seconds),
            instant(context.caller.expires_at), instant(context.lease.expires_at),
        )
        state = PageState(
            operation=intent.operation, canonical_route=intent.canonical_route,
            normalized_query=query, limit=intent.limit,
            subject_binding=context.policy.subject_binding,
            tenant_id=context.caller.tenant_id,
            workspace_id=context.dependencies.settings.workspace_id,
            policy_epoch=context.policy.epoch,
            store_generation=selected.store_generation,
            recorded_checkpoint=selected.recorded_checkpoint,
            relevant_assignment_binding_status_fingerprint=status.fingerprint,
            last_admitted_stable_key=keys[-1], issued_at=timestamp(now),
            expires_at=timestamp(expiry),
        )
        cursor = await context.dependencies.cursors.issue(state)
        from api.authenticated_contract import OpaqueCursor
        TypeAdapter(OpaqueCursor).validate_python(cursor)
    history = intent.operation in HISTORY or query.checkpoint is not None
    result = Page[PAGE_TYPES[intent.operation]](
        items=admitted, next_cursor=cursor, stamp=selected,
        inspection_only=history, correlation_id=context.correlation_id,
        history_completeness=completeness, gaps=gaps,
    )
    return encode(result), selected
