"""Pure I4 proof records. No transport, identity, fixture or application wiring.

All document-valued fields are detached canonical bytes, not mutable mappings.
``document()`` returns a fresh object. Physical version_uid and logical catalog_uid
are deliberately different registration fields; I2 has no catalog_uid column.
Only trusted orchestration chooses the verification phase.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import re
from typing import Literal

from operational_history import (
    _counter, _uuid, request_hash, GroupCommand, HistoryGap, HistoryState, validate_history,
)
from operational_records import (
    MAX_BYTES, RELEASE_DOMAIN, ROLES, OperationalValidator, canonical_bytes,
    decode_json, digest, instant, qualified_identity, require, role,
)
from sql_contract import FORMAT, PHYSICAL_VERSION, RetainedFormat


ProofPhase = Literal["metadata", "execution", "final-delivery"]
PayloadValidation = Literal["not-performed", "complete-selected-group-validated"]
ORACLE_INSTANT = "2026-12-01T12:00:00Z"
SOURCE_ID = "quartermaster-gold"
OBJECT_SCHEMA = "dbo"
OBJECT_NAME = "qm_gold_exposure_evidence"
OPERATION = "supplier_dependencies"
MAX_ROWS = 200
MAX_COLUMNS = 16
_ID = re.compile(r"[a-z][a-z0-9]*([._-][a-z0-9]+)*", re.ASCII)
_HASH = re.compile(r"[0-9a-f]{64}", re.ASCII)
_SUPPLIER = re.compile(r"DEMO-SUP-[0-9]{3,8}", re.ASCII)


def identifier(value: str) -> None:
    require(type(value) is str and len(value) <= 128 and _ID.fullmatch(value) is not None)


def hash_value(value: str) -> None:
    require(type(value) is str and _HASH.fullmatch(value) is not None)


def supplier_identifier(value: str) -> None:
    require(type(value) is str and _SUPPLIER.fullmatch(value) is not None)


def document(encoded: bytes) -> dict:
    result = decode_json(encoded)
    require(canonical_bytes(result) == encoded, "integrity-mismatch")
    return result


def fields(value: dict, expected: str) -> None:
    require(type(value) is dict and set(value) == set(expected.split()))


def strict_equal(left, right) -> bool:
    """Prevent bool/int and container-coercion equality at synthetic boundaries."""
    if type(left) is not type(right):
        return False
    if type(left) in {tuple, list}:
        return len(left) == len(right) and all(map(
            lambda pair: strict_equal(*pair), zip(left, right),
        ))
    if type(left) is dict:
        return left.keys() == right.keys() and all(strict_equal(left[k], right[k]) for k in left)
    return left == right


@dataclass(frozen=True, slots=True)
class ContractReference:
    contract_uid: str
    contract_version: str
    schema_hash: str

    def __post_init__(self):
        _uuid(self.contract_uid)
        require(self.contract_version == "0.1.0", "contract-unsupported")
        hash_value(self.schema_hash)

    def document(self):
        return {"contract_uid": self.contract_uid, "contract_version": self.contract_version,
                "schema_hash": self.schema_hash}


@dataclass(frozen=True, slots=True)
class DependencyRegistration:
    """Protected exact synthetic registration, never supplied as tool arguments.

    The logical handles and physical UUID mapping MUST be arranged explicitly.
    No label-to-UUID inference, registration discovery, or current-head fallback.
    declaration_bytes is the exact released source subdocument. release_hash also
    binds every mapping/property/duplicate rule in the retained catalog.
    """

    tenant_uid: str
    workspace_uid: str
    use_case_uid: str
    use_case_id: str
    catalog_uid: str
    version_uid: str
    catalog_id: str
    catalog_version: str
    release_uid: str
    release_hash: str
    source_uid: str
    binding_uid: str
    group_uid: str
    namespace_uid: str
    declaration_bytes: bytes
    definitions: tuple[tuple[str, str], ...]
    contracts: tuple[ContractReference, ...]
    calculation_code_hash: str
    transform_hash: str
    parameter_hash: str
    duplicate_rule: str = "collapse-identical-reject-conflicting"

    def __post_init__(self):
        for value in (self.tenant_uid, self.workspace_uid, self.use_case_uid, self.catalog_uid,
                      self.version_uid, self.release_uid, self.source_uid, self.binding_uid,
                      self.group_uid, self.namespace_uid):
            _uuid(value)
        identifier(self.use_case_id)
        identifier(self.catalog_id)
        require(type(self.catalog_version) is str and 0 < len(self.catalog_version) <= 128)
        for value in (self.release_hash, self.calculation_code_hash, self.transform_hash,
                      self.parameter_hash):
            hash_value(value)
        declared = document(self.declaration_bytes)
        require(declared.get("id") == SOURCE_ID
                and declared.get("snapshot", {}).get("value") == "2026-12-01"
                and declared.get("dataset_version") == "quartermaster-starter-v1"
                and declared.get("calculation_version") == "direct-dependency-v1",
                "contract-unsupported")
        require(type(self.definitions) is tuple and len(self.definitions) == 5)
        require(tuple(sorted(self.definitions)) == self.definitions
                and {item[0] for item in self.definitions} == set(ROLES[:-1]))
        for item in self.definitions:
            require(type(item) is tuple and len(item) == 2)
            _uuid(item[1])
        require(len({item[1] for item in self.definitions}) == 5)
        require(type(self.contracts) is tuple and len(self.contracts) == 6
                and all(type(item) is ContractReference for item in self.contracts))
        require(tuple(sorted(self.contracts, key=lambda x: x.contract_uid)) == self.contracts
                and len({item.contract_uid for item in self.contracts}) == 6)
        require(self.duplicate_rule == "collapse-identical-reject-conflicting",
                "contract-unsupported")

    def document(self):
        return {
            "tenant_uid": self.tenant_uid, "workspace_uid": self.workspace_uid,
            "use_case_uid": self.use_case_uid, "use_case_id": self.use_case_id,
            "catalog_uid": self.catalog_uid, "version_uid": self.version_uid,
            "catalog_id": self.catalog_id, "catalog_version": self.catalog_version,
            "release_uid": self.release_uid, "release_hash": self.release_hash,
            "source_uid": self.source_uid, "binding_uid": self.binding_uid,
            "group_uid": self.group_uid, "namespace_uid": self.namespace_uid,
            "declaration": document(self.declaration_bytes),
            "definitions": [list(item) for item in self.definitions],
            "contracts": [item.document() for item in self.contracts],
            "calculation_code_hash": self.calculation_code_hash,
            "transform_hash": self.transform_hash, "parameter_hash": self.parameter_hash,
            "duplicate_rule": self.duplicate_rule,
        }

    @property
    def fingerprint(self):
        return digest(self.document())


@dataclass(frozen=True, slots=True)
class DependencyPin:
    """Exact S4 field structure, represented internally by two canonical blobs."""

    catalog_pin: bytes
    bound_dataset: bytes

    def __post_init__(self):
        catalog, bound = document(self.catalog_pin), document(self.bound_dataset)
        fields(catalog, "store_generation use_case_uid use_case_id assignment_revision catalog_uid "
               "catalog_id catalog_version release_uid release_hash hash_domain")
        for name in ("store_generation", "use_case_uid", "catalog_uid", "release_uid"):
            _uuid(catalog[name])
        for name in ("use_case_id", "catalog_id"):
            identifier(catalog[name])
        _counter(catalog["assignment_revision"], 1)
        require(type(catalog["catalog_version"]) is str
                and 0 < len(catalog["catalog_version"]) <= 128)
        hash_value(catalog["release_hash"])
        require(catalog["hash_domain"] == RELEASE_DOMAIN)
        fields(bound, "binding_uid binding_revision source dataset_uid dataset_manifest_hash "
               "snapshot_uid snapshot_manifest_hash record_contracts calculation_code_hash")
        for name in ("binding_uid", "dataset_uid", "snapshot_uid"):
            _uuid(bound[name])
        for name in ("dataset_manifest_hash", "snapshot_manifest_hash", "calculation_code_hash"):
            hash_value(bound[name])
        _counter(bound["binding_revision"], 1)
        source = bound["source"]
        fields(source, "source_uid source_id snapshot dataset_version calculation_version")
        _uuid(source["source_uid"])
        require(source["source_id"] == SOURCE_ID)
        fields(source["snapshot"], "column value")
        require(type(source["snapshot"]["column"]) is str
                and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", source["snapshot"]["column"]))
        require(source["snapshot"]["value"] == "2026-12-01"
                and source["dataset_version"] == "quartermaster-starter-v1"
                and source["calculation_version"] == "direct-dependency-v1")
        refs = bound["record_contracts"]
        require(type(refs) is list and len(refs) == 6)
        for ref in refs:
            fields(ref, "contract_uid contract_version schema_hash")
            ContractReference(**ref)
        require(refs == sorted(refs, key=lambda x: x["contract_uid"])
                and len({ref["contract_uid"] for ref in refs}) == 6)

    def document(self):
        return {"catalog_pin": document(self.catalog_pin),
                "bound_dataset": document(self.bound_dataset)}


@dataclass(frozen=True, slots=True)
class DependencyStamp:
    store_generation: str
    recorded_checkpoint: int

    def __post_init__(self):
        _uuid(self.store_generation)
        _counter(self.recorded_checkpoint)

    def document(self):
        return {"store_generation": self.store_generation,
                "recorded_checkpoint": self.recorded_checkpoint}


@dataclass(frozen=True, slots=True)
class DependencyClaims:
    purpose: str
    subject_binding: str
    tenant_uid: str
    workspace_uid: str
    policy_epoch: int
    issued_at: str
    expires_at: str

    def __post_init__(self):
        require(self.purpose in {"source-context", "dependency-plan"})
        for value in (self.subject_binding, self.tenant_uid, self.workspace_uid):
            _uuid(value)
        _counter(self.policy_epoch, 1)
        start, end = instant(self.issued_at), instant(self.expires_at)
        require(0 < (end - start).total_seconds() <= 300)

    def document(self):
        return {name: getattr(self, name) for name in self.__slots__}


@dataclass(frozen=True, slots=True)
class SourceContext:
    pin: DependencyPin
    semantics: bytes
    context_fingerprint: str
    claims: DependencyClaims
    stamp: DependencyStamp
    payload_validation: str = "not-performed"

    def __post_init__(self):
        require(type(self.pin) is DependencyPin and type(self.claims) is DependencyClaims
                and type(self.stamp) is DependencyStamp)
        document(self.semantics)
        fields(document(self.semantics), "source entity_types relationship_types")
        hash_value(self.context_fingerprint)
        require(self.claims.purpose == "source-context"
                and self.context_fingerprint == context_fingerprint(self.pin)
                and self.payload_validation == "not-performed")
        require(document(self.pin.catalog_pin)["store_generation"] == self.stamp.store_generation)

    def document(self):
        return {"pin": self.pin.document(), "semantics": document(self.semantics),
                "context_fingerprint": self.context_fingerprint, "claims": self.claims.document(),
                "stamp": self.stamp.document(), "payload_validation": self.payload_validation}


@dataclass(frozen=True, slots=True)
class PreparedDependencyPlan:
    operation: str
    source_id: str
    supplier_id: str
    expected_pin: DependencyPin
    context_fingerprint: str
    plan_fingerprint: str
    claims: DependencyClaims
    stamp: DependencyStamp
    fingerprint_domain: str = "ontology-dependency-plan-v1"
    payload_validation: str = "not-performed"

    def __post_init__(self):
        require(self.operation == OPERATION and self.source_id == SOURCE_ID)
        supplier_identifier(self.supplier_id)
        require(type(self.expected_pin) is DependencyPin and type(self.claims) is DependencyClaims
                and type(self.stamp) is DependencyStamp)
        require(self.claims.purpose == "dependency-plan"
                and self.payload_validation == "not-performed"
                and self.fingerprint_domain == "ontology-dependency-plan-v1")
        require(self.context_fingerprint == context_fingerprint(self.expected_pin)
                and self.plan_fingerprint == plan_fingerprint(
                    self.expected_pin, self.supplier_id, self.source_id, self.operation))
        require(document(self.expected_pin.catalog_pin)["store_generation"]
                == self.stamp.store_generation)

    def document(self):
        return {
            "operation": self.operation, "source_id": self.source_id, "supplier_id": self.supplier_id,
            "expected_pin": self.expected_pin.document(),
            "context_fingerprint": self.context_fingerprint,
            "fingerprint_domain": self.fingerprint_domain, "plan_fingerprint": self.plan_fingerprint,
            "claims": self.claims.document(), "stamp": self.stamp.document(),
            "payload_validation": self.payload_validation,
        }


def context_fingerprint(pin: DependencyPin) -> str:
    return digest({"domain": "ontology-source-context-v1", "pin": pin.document()})


def plan_fingerprint(pin: DependencyPin, supplier_id: str, source_id=SOURCE_ID,
                     operation=OPERATION) -> str:
    supplier_identifier(supplier_id)
    require(source_id == SOURCE_ID and operation == OPERATION, "contract-unsupported")
    return digest({
        "domain": "ontology-dependency-plan-v1", "context_fingerprint": context_fingerprint(pin),
        "operation": operation, "source_id": source_id, "supplier_id": supplier_id,
        "expected_pin": pin.document(),
    })


@dataclass(frozen=True, slots=True)
class StoredProjection:
    """Bounded physical query result; bytes retain their actual I2 encoding."""

    name: str
    rows: tuple[tuple, ...]

    def __post_init__(self):
        require(type(self.name) is str and len(self.name) <= 128
                and re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.name, re.ASCII) is not None)
        require(type(self.rows) is tuple and len(self.rows) <= 193, "capacity-unavailable")
        size = 0
        for row in self.rows:
            require(type(row) is tuple and len(row) <= 16, "integrity-mismatch")
            for value in row:
                require(value is None or type(value) in {str, int, bool, bytes},
                        "integrity-mismatch")
                if type(value) is bytes:
                    require(len(value) <= MAX_BYTES, "request-too-large")
                    size += len(value)
                elif type(value) is str:
                    require(len(value) <= 16384, "request-too-large")
                    size += len(value.encode("utf-8"))
                elif type(value) is int:
                    _counter(value)
        require(size <= 8 * MAX_BYTES, "capacity-unavailable")


@dataclass(frozen=True, slots=True)
class MetadataResolutionProof:
    projections: tuple[StoredProjection, ...]
    payload_validation: str = "not-performed"

    def __post_init__(self):
        require(type(self.projections) is tuple and len(self.projections) <= 24
                and all(type(item) is StoredProjection for item in self.projections))
        require(len({item.name for item in self.projections}) == len(self.projections))
        require(self.payload_validation == "not-performed")
        require(not ({"group", "records", "segments", "envelope"} &
                     {item.name for item in self.projections}), "integrity-mismatch")


@dataclass(frozen=True, slots=True)
class SelectedGroupResolutionProof:
    metadata: MetadataResolutionProof
    group_bytes: bytes
    projections: tuple[StoredProjection, ...]
    audit_envelope: bytes
    payload_validation: str = "complete-selected-group-validated"
    history: RetainedHistoryProof | None = None

    def __post_init__(self):
        require(type(self.metadata) is MetadataResolutionProof)
        document(self.group_bytes)
        document(self.audit_envelope)
        require(type(self.projections) is tuple and len(self.projections) <= 405
                and all(type(item) is StoredProjection for item in self.projections))
        require(len({item.name for item in self.projections}) == len(self.projections))
        require(sum(len(value) for item in self.projections for row in item.rows
                    for value in row if type(value) is bytes) <= 8 * MAX_BYTES,
                "capacity-unavailable")
        require(self.payload_validation == "complete-selected-group-validated")


@dataclass(frozen=True, slots=True)
class HistoryTarget:
    """Protected current history admission for one exact retained selection."""

    change_seq: int
    dataset_uid: str
    dataset_manifest_hash: str
    snapshot_uid: str
    snapshot_manifest_hash: str

    def __post_init__(self):
        _counter(self.change_seq, 1)
        _uuid(self.dataset_uid)
        _uuid(self.snapshot_uid)
        hash_value(self.dataset_manifest_hash)
        hash_value(self.snapshot_manifest_hash)

    def document(self):
        return {name: getattr(self, name) for name in self.__slots__}


@dataclass(frozen=True, slots=True)
class HistoricalGroupProof:
    payload: SelectedGroupResolutionProof
    dependencies: tuple[StoredProjection, ...]

    def __post_init__(self):
        require(type(self.payload) is SelectedGroupResolutionProof and self.payload.history is None,
                "integrity-mismatch")
        require(type(self.dependencies) is tuple and len(self.dependencies) == 10
                and all(type(item) is StoredProjection for item in self.dependencies))
        require({item.name for item in self.dependencies} == {
            "snapshot", "dataset", "dataset-state", "ingests", "calculations", "members",
            "selected", "contracts",
            "historical-binding", "historical-assignment",
        }, "integrity-mismatch")

    @property
    def projections(self):
        return self.dependencies


@dataclass(frozen=True, slots=True)
class RetainedHistoryProof:
    state: HistoryState
    groups: tuple[HistoricalGroupProof, ...]
    inventory: StoredProjection
    audit_references: StoredProjection

    def __post_init__(self):
        require(type(self.state) is HistoryState and type(self.groups) is tuple
                and 1 <= len(self.groups) <= 64
                and all(type(item) is HistoricalGroupProof for item in self.groups),
                "history-unavailable")
        require(sum(len(value) for value in self.state.groups) <= 8 * MAX_BYTES,
                "capacity-unavailable")
        require(type(self.inventory) is StoredProjection and self.inventory.name == "history-inventory"
                and type(self.audit_references) is StoredProjection
                and self.audit_references.name == "audit-references", "integrity-mismatch")


def _projection_fingerprint(parts: tuple[StoredProjection, ...]) -> str:
    return digest({"projections": [
        {"name": item.name, "rows": [
            [{"binary_sha256": hashlib.sha256(value).hexdigest(), "byte_length": len(value)}
             if type(value) is bytes else value for value in row] for row in item.rows
        ]} for item in sorted(parts, key=lambda x: x.name)
    ]})


def history_fingerprint(history: RetainedHistoryProof) -> str:
    """Comparison input for independent CURRENT history admission/status checks.

    This is not a persisted validation attestation and never replaces pure proof
    validation. Authority must independently cover these exact retained targets,
    current statuses/physical references and its watermark after SQL cleanup.
    """
    require(type(history) is RetainedHistoryProof)
    return digest({
        "domain": "ontology-i4-history-state-v1",
        "inventory": _projection_fingerprint((history.inventory,)),
        "audit_references": _projection_fingerprint((history.audit_references,)),
        "groups": [{
            "payload_hash": hashlib.sha256(item.payload.group_bytes).hexdigest(),
            "envelope_hash": hashlib.sha256(item.payload.audit_envelope).hexdigest(),
            "dependencies": _projection_fingerprint(item.dependencies),
            "physical": _projection_fingerprint(item.payload.projections),
        } for item in history.groups],
        "completeness": history.state.history_completeness,
        "gaps": [{"code": gap.code, "from_revision": gap.from_revision,
                  "to_revision": gap.to_revision} for gap in history.state.gaps],
    })


ResolutionProof = MetadataResolutionProof | SelectedGroupResolutionProof


def projection(proof, name: str) -> tuple:
    values = [item.rows for item in proof.projections if item.name == name]
    require(len(values) == 1, "history-unavailable")
    return values[0]


def one(proof, name: str, width: int) -> tuple:
    values = projection(proof, name)
    require(len(values) == 1 and len(values[0]) == width, "history-unavailable")
    return values[0]


def expect(proof, name: str, expected: tuple) -> None:
    require(strict_equal(projection(proof, name), expected), "integrity-mismatch")


def metadata_fingerprint(proof: MetadataResolutionProof) -> str:
    """Independent authority must attest exactly these current metadata values.

    Includes release/declarations, all heads/MAX revisions, manifests, contracts,
    lineage references, dataset status, history annotations and captured frontier.
    No authority is derived from this hash; it is an attestation comparison input.
    """
    require(type(proof) is MetadataResolutionProof)
    return digest({
        "domain": "ontology-i4-current-state-v1",
        "projections": [
            {"name": item.name, "rows": [
                [{"binary_sha256": hashlib.sha256(value).hexdigest(), "byte_length": len(value)}
                 if type(value) is bytes else value
                 for value in row] for row in item.rows
            ]} for item in sorted(proof.projections, key=lambda x: x.name)
        ],
    })


@dataclass(frozen=True, slots=True)
class VerifiedResolution:
    pin: DependencyPin | None
    stamp: DependencyStamp
    semantics: bytes
    state_fingerprint: str
    payload_validation: str
    group_bytes: bytes | None
    history_completeness: str
    gaps: tuple[HistoryGap, ...]
    catalog_pin: bytes
    binding_revision: int
    binding_state: str
    source: bytes
    history: RetainedHistoryProof | None = None


_METADATA_NAMES = frozenset({
    "control", "format", "release", "catalog", "published", "catalog-max", "source",
    "declaration", "contracts", "assignment", "assignment-max", "binding", "binding-max",
    "snapshot", "dataset", "dataset-state", "ingests", "calculations", "members",
    "selected", "history-status",
})
_UNBOUND_NAMES = frozenset({
    "control", "format", "release", "catalog", "published", "catalog-max", "source",
    "declaration", "contracts", "assignment", "assignment-max", "binding", "binding-max",
})


def verify_resolution_proof(
    proof: ResolutionProof, *, phase: ProofPhase, registration: DependencyRegistration,
    validator: OperationalValidator, retained_format: RetainedFormat,
    expected_pin: DependencyPin | None = None,
) -> VerifiedResolution:
    """Pure phase-strict validation. Callers must still prove current admission.

    Missing required lineage metadata is unavailable, not fabricated. This closed
    I4 reader needs all lineage references to issue an executable source context.
    No quantity/typed-key/segment/input-closure assertion is made for metadata.
    """
    require(phase in {"metadata", "execution", "final-delivery"})
    require(type(registration) is DependencyRegistration)
    if phase == "metadata":
        require(type(proof) is MetadataResolutionProof, "integrity-mismatch")
        meta = proof
    else:
        require(type(proof) is SelectedGroupResolutionProof, "history-unavailable")
        meta = proof.metadata
    names = {item.name for item in meta.projections}
    require(names in (_METADATA_NAMES, _UNBOUND_NAMES), "integrity-mismatch")
    r = registration
    generation, frontier, physical, format_id, restore = one(meta, "control", 5)
    _uuid(generation)
    _counter(frontier)
    require(physical == PHYSICAL_VERSION and format_id == FORMAT, "schema-incompatible")
    require(restore is False or type(restore) is int and restore == 0, "authority-fenced")
    require(retained_format.operational_schema_hash == validator.schema_hash,
            "schema-incompatible")
    require(retained_format.catalog_schema_hash == digest(validator._catalog.schema),
            "schema-incompatible")
    encoded_format = retained_format.encoded()
    expect(meta, "format", ((encoded_format, digest(document(encoded_format))),))
    version, published_revision, release_bytes, release_hash, domain, origin = one(meta, "release", 6)
    catalog = document(release_bytes)
    require(version == r.version_uid and release_hash == r.release_hash
            and domain == RELEASE_DOMAIN and origin == "mock-import", "release-unavailable")
    _counter(published_revision, 1)
    require(digest(catalog) == release_hash
            and catalog.get("catalog_id") == r.catalog_id
            and catalog.get("catalog_version") == r.catalog_version
            and catalog.get("is_synthetic") is True
            and catalog.get("governance", {}).get("status") == "published",
            "release-unavailable")
    require(validator._catalog.is_valid(catalog), "contract-unsupported")
    try:
        validator._catalog_check(document(release_bytes))
    except Exception:
        require(False, "contract-unsupported")
    expect(meta, "catalog", ((published_revision, "published", release_bytes, release_hash),))
    expect(meta, "published", (("published", release_bytes, release_hash),))
    expect(meta, "catalog-max", ((published_revision,),))
    source = {"tenant_uid": r.tenant_uid, "workspace_uid": r.workspace_uid,
              "source_uid": r.source_uid, "source_id": SOURCE_ID}
    expect(meta, "source", ((r.tenant_uid, r.workspace_uid, SOURCE_ID, canonical_bytes(source)),))
    expect(meta, "declaration", ((r.declaration_bytes,),))
    declaration = document(r.declaration_bytes)
    require([item for item in catalog["sources"] if item["id"] == SOURCE_ID] == [declaration],
            "source-declaration-mismatch")
    contracts = []
    for row in projection(meta, "contracts"):
        require(len(row) == 4, "contract-unsupported")
        uid, rel, src, encoded = row
        contract = document(encoded)
        fields(contract, "contract_uid contract_version schema_hash release_uid source_uid kind "
               "definition_uid definition_id evidence_kind")
        require(rel == r.release_uid and src == r.source_uid
                and contract["contract_uid"] == uid
                and contract["release_uid"] == rel and contract["source_uid"] == src,
                "contract-unsupported")
        contracts.append(contract)
    require(len(contracts) == 6 and {role(item) for item in contracts} == set(ROLES),
            "contract-unsupported")
    require(sorted([ContractReference(item["contract_uid"], item["contract_version"],
                                     item["schema_hash"]) for item in contracts],
                   key=lambda item: item.contract_uid) == list(r.contracts),
            "contract-unsupported")
    for item in contracts:
        name = role(item)
        require(item["schema_hash"] == validator.schema_hash
                and item["definition_uid"] == dict(r.definitions).get(name)
                and item["definition_id"] == (None if name == "direct-dependency" else name)
                and item["evidence_kind"] == ("direct-dependency" if name == "direct-dependency" else None)
                and item["kind"] == ("entity" if name in ROLES[:3] else
                                     "relationship" if name in ROLES[3:5] else "evidence"),
                "contract-unsupported")
    assignment_revision, assigned_release, assigned_hash, action = one(meta, "assignment", 4)
    _counter(assignment_revision, 1)
    require((assigned_release, assigned_hash, action) == (r.release_uid, r.release_hash, "assign"),
            "pin-conflict")
    expect(meta, "assignment-max", ((assignment_revision,),))
    catalog_pin = canonical_bytes({
        "store_generation": generation, "use_case_uid": r.use_case_uid,
        "use_case_id": r.use_case_id, "assignment_revision": assignment_revision,
        "catalog_uid": r.catalog_uid, "catalog_id": r.catalog_id, "catalog_version": r.catalog_version,
        "release_uid": r.release_uid, "release_hash": release_hash, "hash_domain": domain,
    })
    semantics = _source_semantics(catalog, declaration)
    declared_source = canonical_bytes({
        "source_uid": r.source_uid, "source_id": SOURCE_ID, "snapshot": declaration["snapshot"],
        "dataset_version": declaration["dataset_version"],
        "calculation_version": declaration["calculation_version"],
    })
    if names == _UNBOUND_NAMES:
        require(phase == "metadata" and expected_pin is None, "binding-conflict")
        bindings = projection(meta, "binding")
        if not bindings:
            expect(meta, "binding-max", ((None,),))
            binding_revision = 0
        else:
            binding = one(meta, "binding", 10)
            binding_revision = binding[0]
            _counter(binding_revision, 1)
            expect(meta, "binding-max", ((binding_revision,),))
            require(binding[1] == r.use_case_uid and binding[3] == r.source_uid
                    and binding[9] == "unbind"
                    and all(value is None for value in binding[5:9]), "binding-conflict")
        return VerifiedResolution(
            None, DependencyStamp(generation, frontier), canonical_bytes(semantics),
            metadata_fingerprint(meta), "not-performed", None, "unavailable", (),
            catalog_pin, binding_revision, "unbound", declared_source)
    binding = one(meta, "binding", 10)
    binding_revision, use_case, assigned_revision, src, rel, dataset_uid, dataset_hash, snapshot_uid, snapshot_hash, action = binding
    _counter(binding_revision, 1)
    require(strict_equal((use_case, assigned_revision, src, rel, action),
                         (r.use_case_uid, assignment_revision, r.source_uid, r.release_uid, "bind")),
            "binding-conflict")
    expect(meta, "binding-max", ((binding_revision,),))
    _uuid(dataset_uid)
    _uuid(snapshot_uid)
    hash_value(dataset_hash)
    hash_value(snapshot_hash)
    snapshot_source, stored_snapshot_hash, snapshot_bytes = one(meta, "snapshot", 3)
    snapshot = document(snapshot_bytes)
    fields(snapshot, "snapshot_uid source_uid as_of_date manifest manifest_hash")
    require((snapshot_source, stored_snapshot_hash) == (r.source_uid, snapshot_hash)
            and snapshot["snapshot_uid"] == snapshot_uid and snapshot["source_uid"] == r.source_uid
            and snapshot["manifest_hash"] == snapshot_hash
            and digest(snapshot["manifest"]) == snapshot_hash
            and snapshot["as_of_date"] == declaration["snapshot"]["value"] == "2026-12-01",
            "source-declaration-mismatch")
    manifest = snapshot["manifest"]
    fields(manifest, "domain source snapshot_uid as_of_date object_schema object_name completeness "
           "effective_time_assumption input_hash")
    require(manifest["domain"] == "ontology-synthetic-source-manifest-v1"
            and manifest["source"] == source and manifest["snapshot_uid"] == snapshot_uid
            and manifest["as_of_date"] == snapshot["as_of_date"]
            and manifest["object_schema"] == OBJECT_SCHEMA and manifest["object_name"] == OBJECT_NAME
            and manifest["completeness"] == "one-synthetic-group-only"
            and manifest["effective_time_assumption"] == "synthetic-daily-interval-not-source-history",
            "integrity-mismatch")
    hash_value(manifest["input_hash"])
    ds_release, ds_source, ds_snapshot, ds_hash, ds_bytes, ds_status = one(meta, "dataset", 6)
    dataset = document(ds_bytes)
    fields(dataset, "dataset_uid release_uid source_uid snapshot_uid snapshot_manifest_hash "
           "dataset_version calculation_version manifest manifest_hash")
    require((ds_release, ds_source, ds_snapshot, ds_hash, ds_status)
            == (r.release_uid, r.source_uid, snapshot_uid, dataset_hash, "sealed")
            and dataset["dataset_uid"] == dataset_uid
            and dataset["release_uid"] == r.release_uid and dataset["source_uid"] == r.source_uid
            and dataset["snapshot_uid"] == snapshot_uid
            and dataset["snapshot_manifest_hash"] == snapshot_hash
            and dataset["manifest_hash"] == dataset_hash
            and digest(dataset["manifest"]) == dataset_hash, "binding-conflict")
    require(dataset["dataset_version"] == declaration["dataset_version"] == "quartermaster-starter-v1"
            and dataset["calculation_version"] == declaration["calculation_version"] == "direct-dependency-v1",
            "source-declaration-mismatch")
    ds_manifest = dataset["manifest"]
    fields(ds_manifest, "domain dataset_uid release_uid source_uid snapshot_uid snapshot_manifest_hash "
           "dataset_version calculation_version members")
    require(ds_manifest["domain"] == "ontology-synthetic-dataset-manifest-v1"
            and all(ds_manifest[key] == dataset[key] for key in (
                "dataset_uid", "release_uid", "source_uid", "snapshot_uid",
                "snapshot_manifest_hash", "dataset_version", "calculation_version")),
            "integrity-mismatch")
    state_revision, state_seq, status = one(meta, "dataset-state", 3)
    _counter(state_revision, 1)
    _counter(state_seq, 1)
    require(state_revision == 1 and status == "sealed" and state_seq <= frontier,
            "binding-conflict")
    members = ds_manifest["members"]
    require(type(members) is list and 6 <= len(members) <= 192, "capacity-unavailable")
    for member in members:
        fields(member, "record_uid revision segment_no content_hash")
        _uuid(member["record_uid"])
        _counter(member["revision"], 1)
        require(type(member["segment_no"]) is int and 1 <= member["segment_no"] <= 32)
        hash_value(member["content_hash"])
    member_keys = [(m["record_uid"], m["revision"], m["segment_no"]) for m in members]
    require(member_keys == sorted(set(member_keys)), "integrity-mismatch")
    require(strict_equal(tuple(sorted(projection(meta, "members"))), tuple(member_keys)),
            "integrity-mismatch")
    selected = tuple(sorted({(m["record_uid"], m["revision"]) for m in members}))
    require(len(selected) == 6 and len({uid for uid, _ in selected}) == 6, "contract-unsupported")
    require(strict_equal(tuple(sorted(projection(meta, "selected"))), selected), "integrity-mismatch")
    ingests, calculations = projection(meta, "ingests"), projection(meta, "calculations")
    require(len(ingests) == len(calculations) == 1, "history-unavailable")
    ingest_uid, ingest_snapshot, provenance_bytes, ingest_origin = ingests[0]
    calculation_uid, calculation_dataset, calculation_ingest, calculation_bytes = calculations[0]
    provenance = document(provenance_bytes)
    fields(provenance, "ingest_uid snapshot_uid input_manifest_hash transform_version transform_hash "
           "calculation_uid calculation_version calculation_code_hash parameter_hash")
    _uuid(ingest_uid)
    _uuid(calculation_uid)
    require((ingest_snapshot, ingest_origin, calculation_dataset, calculation_ingest)
            == (snapshot_uid, "mock-import", dataset_uid, ingest_uid)
            and provenance_bytes == calculation_bytes
            and provenance["ingest_uid"] == ingest_uid and provenance["snapshot_uid"] == snapshot_uid
            and provenance["calculation_uid"] == calculation_uid
            and provenance["input_manifest_hash"] == snapshot_hash
            and provenance["calculation_version"] == dataset["calculation_version"]
            and provenance["calculation_code_hash"] == r.calculation_code_hash
            and provenance["transform_version"] == "proposed-synthetic-import-v1"
            and provenance["transform_hash"] == r.transform_hash
            and provenance["parameter_hash"] == r.parameter_hash, "lineage-mismatch")
    completeness, gaps_bytes = one(meta, "history-status", 2)
    gap_doc = document(gaps_bytes)
    fields(gap_doc, "gaps")
    require(type(gap_doc["gaps"]) is list and len(gap_doc["gaps"]) <= 20, "history-unavailable")
    gaps = tuple(HistoryGap(**gap) for gap in gap_doc["gaps"])
    require(completeness in {"complete", "partial", "baseline-only", "unavailable"}
            and ((completeness == "complete") == (not gaps)), "history-unavailable")
    pin = DependencyPin(catalog_pin, canonical_bytes({
        "binding_uid": r.binding_uid, "binding_revision": binding_revision,
        "source": {"source_uid": r.source_uid, "source_id": SOURCE_ID,
                   "snapshot": declaration["snapshot"], "dataset_version": dataset["dataset_version"],
                   "calculation_version": dataset["calculation_version"]},
        "dataset_uid": dataset_uid, "dataset_manifest_hash": dataset_hash,
        "snapshot_uid": snapshot_uid, "snapshot_manifest_hash": snapshot_hash,
        "record_contracts": [item.document() for item in r.contracts],
        "calculation_code_hash": r.calculation_code_hash,
    }))
    if expected_pin is not None:
        require(type(expected_pin) is DependencyPin and expected_pin == pin, "pin-conflict")
    if phase != "metadata":
        _verify_selected(proof, registration=r, validator=validator, pin=pin,
                         contracts=contracts, snapshot=snapshot, dataset=dataset,
                         provenance=provenance, state_seq=state_seq, frontier=frontier)
        _verify_retained_history(proof, registration=r, validator=validator, pin=pin,
                                 contracts=contracts, frontier=frontier,
                                 completeness=completeness, gaps=gaps)
    return VerifiedResolution(pin, DependencyStamp(generation, frontier), canonical_bytes(semantics),
                              metadata_fingerprint(meta), proof.payload_validation,
                              None if phase == "metadata" else proof.group_bytes, completeness, gaps,
                              catalog_pin, binding_revision, "bound", declared_source,
                              None if phase == "metadata" else proof.history)


def _source_semantics(catalog, declaration):
    semantics = {
        "catalog_id": catalog["catalog_id"], "catalog_version": catalog["catalog_version"],
        "schema_version": catalog["schema_version"], "status": "published",
        "development_draft": False,
        "metadata_policy_ref": catalog["governance"]["metadata_policy_ref"],
        "source": declaration,
        "entity_types": [item for item in catalog["entity_types"]
                         if item["binding"]["source_id"] == SOURCE_ID],
        "relationship_types": [item for item in catalog["relationship_types"]
                               if item["binding"]["source_id"] == SOURCE_ID],
    }
    require({item["id"] for item in semantics["entity_types"]} == set(ROLES[:3])
            and {item["id"] for item in semantics["relationship_types"]} == set(ROLES[3:5]),
            "contract-unsupported")
    return semantics


def _verify_selected(proof, *, registration, validator, pin, contracts, snapshot,
                     dataset, provenance, state_seq, frontier):
    r = registration
    group = validator.validate(proof.group_bytes)
    require(canonical_bytes(group) == proof.group_bytes, "integrity-mismatch")
    require(group["group_uid"] == r.group_uid
            and group["source"] == {"tenant_uid": r.tenant_uid, "workspace_uid": r.workspace_uid,
                                    "source_uid": r.source_uid, "source_id": SOURCE_ID}
            and group["release"]["release_uid"] == r.release_uid
            and group["release"]["version_uid"] == r.version_uid
            and group["release"]["published_revision"] == one(proof.metadata, "release", 6)[1]
            and canonical_bytes(group["release"]["document"])
            == one(proof.metadata, "release", 6)[2]
            and sorted(group["contracts"], key=lambda x: x["contract_uid"])
            == sorted(contracts, key=lambda x: x["contract_uid"])
            and strict_equal(group["snapshot"], snapshot)
            and strict_equal(group["dataset"], dataset)
            and strict_equal(group["provenance"], provenance), "integrity-mismatch")
    require(provenance["calculation_code_hash"] == r.calculation_code_hash
            and provenance["transform_hash"] == r.transform_hash
            and provenance["parameter_hash"] == r.parameter_hash, "lineage-mismatch")
    change = group["change"]
    require(change["store_generation"] == document(pin.catalog_pin)["store_generation"]
            and change["change_seq"] == state_seq <= frontier, "store-generation-conflict")
    reconstructed = GroupCommand(
        change["store_generation"],
        tuple(sorted((record["record_uid"], record["revision"] - 1) for record in group["records"])),
        change["request_id"], change["actor_ref"], change["reason"],
        canonical_bytes({key: value for key, value in group.items() if key != "change"}),
    )
    require(request_hash(reconstructed) == change["request_hash"], "integrity-mismatch")
    expected_names = {"group", "change"}
    for record in group["records"]:
        uid, rev = record["record_uid"], record["revision"]
        prefix = uid + "-" + str(rev)
        names = {prefix + "-identity", prefix + "-record", prefix + "-segments"}
        expected_names.update(names)
        expect(proof, prefix + "-identity", ((
            r.source_uid, record["kind"], record["definition_uid"], record["evidence_kind"],
            record["key_hash"], qualified_identity(group, record),
        ),))
        expect(proof, prefix + "-record", ((
            change["change_seq"], record["release_uid"], record["contract_uid"],
            record["prior_revision"], record["correction_of_revision"], record["content_hash"],
            canonical_bytes(record),
        ),))
        expect(proof, prefix + "-segments", tuple((
            seg["segment_no"], canonical_bytes(seg), seg["snapshot_uid"], seg["ingest_uid"],
            seg["calculation_uid"],
        ) for seg in record["segments"]))
        live = [seg for seg in record["segments"] if instant(seg["effective_from"])
                <= instant(ORACLE_INSTANT) < instant(seg["effective_to"])]
        require(len(live) == 1, "effective-state-unavailable")
        for seg in record["segments"]:
            suffix = prefix + "-" + str(seg["segment_no"])
            expected_names.update({suffix + "-endpoints", suffix + "-links"})
            expect(proof, suffix + "-endpoints", tuple(sorted(
                (end["direction"], end["record_uid"]) for end in seg["endpoints"])))
            expect(proof, suffix + "-links", tuple(
                (number, link["record_uid"], link["revision"], link["segment_no"], link["role"])
                for number, link in enumerate(seg["input_links"], 1)))
    require({item.name for item in proof.projections} == expected_names, "integrity-mismatch")
    expect(proof, "group", ((r.group_uid, change["change_seq"], FORMAT, proof.group_bytes),))
    envelope = document(proof.audit_envelope)
    fields(envelope, "domain group selection sql_request_hash previous_audit_hash")
    require(envelope["domain"] == "ontology-i2-audit-v1"
            and canonical_bytes(envelope["group"]) == proof.group_bytes, "integrity-mismatch")
    selection = envelope["selection"]
    fields(selection, "namespace_uid use_case_uid binding_uid expected_catalog_revision "
           "expected_assignment_revision expected_binding_revision import_release")
    require(selection["namespace_uid"] == r.namespace_uid
            and selection["use_case_uid"] == r.use_case_uid
            and selection["binding_uid"] == r.binding_uid
            and type(selection["import_release"]) is bool, "integrity-mismatch")
    for key in ("expected_catalog_revision", "expected_assignment_revision", "expected_binding_revision"):
        _counter(selection[key])
    require(selection["expected_catalog_revision"] == group["release"]["published_revision"],
            "integrity-mismatch")
    current_assignment = document(pin.catalog_pin)["assignment_revision"]
    current_binding = document(pin.bound_dataset)["binding_revision"]
    require(selection["expected_binding_revision"] + 1 <= current_binding
            and ((selection["import_release"] and selection["expected_assignment_revision"] == 0
                  and selection["expected_binding_revision"] == 0)
                 or (not selection["import_release"]
                     and 1 <= selection["expected_assignment_revision"] <= current_assignment)),
            "integrity-mismatch")
    require(envelope["sql_request_hash"] == digest({
        "domain": "ontology-i2-sql-request-v1", "operation": "append-direct-dependency-group",
        "i1_request_hash": change["request_hash"], "selection": selection,
    }), "integrity-mismatch")
    expect(proof, "change", ((
        change["store_generation"], r.namespace_uid, change["request_id"], change["change_hash"],
        envelope["sql_request_hash"], "mock-import", envelope["previous_audit_hash"],
        digest(envelope), proof.audit_envelope,
    ),))


def _verify_retained_history(proof, *, registration, validator, pin, contracts,
                             frontier, completeness, gaps):
    history = proof.history
    require(type(history) is RetainedHistoryProof, "history-unavailable")
    state = history.state
    require(state.store_generation == document(pin.catalog_pin)["store_generation"]
            and state.committed_checkpoint == frontier
            and state.history_completeness == completeness and state.gaps == gaps,
            "integrity-mismatch")
    require(len(state.groups) == len(history.groups)
            and state.groups == tuple(item.payload.group_bytes for item in history.groups),
            "integrity-mismatch")
    groups = validate_history(state, validator)
    require(groups and state.groups[-1] == proof.group_bytes, "history-unavailable")
    require(history.groups[-1].payload.group_bytes == proof.group_bytes
            and history.groups[-1].payload.projections == proof.projections
            and history.groups[-1].payload.audit_envelope == proof.audit_envelope,
            "integrity-mismatch")
    inventory = history.inventory.rows
    require(len(inventory) == len(groups) and all(len(row) == 9 for row in inventory),
            "history-unavailable")
    require(all(all(type(value) is int and value >= 0 for value in row[6:]) for row in inventory),
            "integrity-mismatch")
    require(sum(row[6] for row in inventory) <= 8 * MAX_BYTES
            and sum(row[6] + row[7] + row[8] for row in inventory) <= 8 * MAX_BYTES,
            "capacity-unavailable")
    # Each retained change owns its own complete dependency projection. Never
    # substitute the current dataset or current record heads for a predecessor.
    admitted_audits = {}
    for row in history.audit_references.rows:
        require(len(row) == 4, "integrity-mismatch")
        seq, audit_hash, previous_audit_hash, encoded = row
        _counter(seq, 1)
        hash_value(audit_hash)
        if previous_audit_hash is not None:
            hash_value(previous_audit_hash)
        envelope = document(encoded)
        require(digest(envelope) == audit_hash
                and envelope["previous_audit_hash"] == previous_audit_hash,
                "integrity-mismatch")
        require(audit_hash not in admitted_audits, "integrity-mismatch")
        admitted_audits[audit_hash] = (seq, previous_audit_hash, encoded)
    used_audits = set()
    previous_seq = 0
    for position, (group, item, inv) in enumerate(zip(groups, history.groups, inventory)):
        payload = replace(item.payload, metadata=proof.metadata)
        change, dataset, snapshot = group["change"], group["dataset"], group["snapshot"]
        require(group["group_uid"] == registration.group_uid
                and strict_equal(inv[:6], (
                    change["change_seq"], FORMAT, dataset["dataset_uid"], dataset["manifest_hash"],
                    snapshot["snapshot_uid"], snapshot["manifest_hash"])),
                "integrity-mismatch")
        require(inv[6] == len(payload.group_bytes) and inv[7] == len(payload.audit_envelope),
                "integrity-mismatch")
        state_row = one(item, "dataset-state", 3)
        expect(item, "snapshot", ((snapshot["source_uid"], snapshot["manifest_hash"],
                                   canonical_bytes(snapshot)),))
        expect(item, "dataset", ((dataset["release_uid"], dataset["source_uid"],
                                  dataset["snapshot_uid"], dataset["manifest_hash"],
                                  canonical_bytes(dataset), "sealed"),))
        require(strict_equal(state_row, (1, change["change_seq"], "sealed")),
                "history-unavailable")
        provenance = group["provenance"]
        expect(item, "ingests", ((provenance["ingest_uid"], snapshot["snapshot_uid"],
                                  canonical_bytes(provenance), "mock-import"),))
        expect(item, "calculations", ((provenance["calculation_uid"], dataset["dataset_uid"],
                                       provenance["ingest_uid"], canonical_bytes(provenance)),))
        expected_members = tuple(sorted(
            (record["record_uid"], record["revision"], segment["segment_no"])
            for record in group["records"] for segment in record["segments"]))
        require(strict_equal(tuple(sorted(projection(item, "members"))), expected_members),
                "integrity-mismatch")
        require(strict_equal(tuple(sorted(projection(item, "selected"))), tuple(sorted(
            (record["record_uid"], record["revision"]) for record in group["records"]))),
                "integrity-mismatch")
        require(strict_equal(tuple(sorted(projection(item, "contracts"))), tuple(sorted(
            (contract["contract_uid"], contract["release_uid"], contract["source_uid"],
             canonical_bytes(contract)) for contract in contracts))), "integrity-mismatch")
        _verify_selected(
            payload, registration=registration, validator=validator, pin=pin, contracts=contracts,
            snapshot=snapshot, dataset=dataset, provenance=provenance,
            state_seq=change["change_seq"], frontier=frontier)
        selection = document(payload.audit_envelope)["selection"]
        assignment_revision = 1 if selection["import_release"] else selection["expected_assignment_revision"]
        expect(item, "historical-binding", ((
            selection["expected_binding_revision"] + 1, change["change_seq"],
            registration.use_case_uid, assignment_revision, registration.source_uid,
            registration.release_uid, dataset["dataset_uid"], dataset["manifest_hash"],
            snapshot["snapshot_uid"], snapshot["manifest_hash"], "bind",
            selection["expected_binding_revision"],
        ),))
        assignment = one(item, "historical-assignment", 6)
        require(strict_equal(
            (assignment[0], assignment[2], assignment[3], assignment[4], assignment[5]),
            (assignment_revision, registration.release_uid, registration.release_hash,
             "assign", assignment_revision - 1)), "integrity-mismatch")
        require(type(assignment[1]) is int and 1 <= assignment[1] <= change["change_seq"],
                "integrity-mismatch")
        if selection["import_release"]:
            require(assignment[1] == change["change_seq"], "integrity-mismatch")
        physical_size = sum(len(value) for part in payload.projections if part.name not in {"group", "change"}
                            for row in part.rows for value in row if type(value) is bytes)
        physical_size += sum(len(value) for part in item.dependencies for row in part.rows
                             for value in row if type(value) is bytes)
        require(inv[8] == physical_size, "integrity-mismatch")
        envelope = document(payload.audit_envelope)
        audit_hash = digest(envelope)
        require(admitted_audits.get(audit_hash) == (
            change["change_seq"], envelope["previous_audit_hash"], payload.audit_envelope),
            "integrity-mismatch")
        used_audits.add(audit_hash)
        prior_hash = envelope["previous_audit_hash"]
        if position == 0:
            # This bounded adapter refuses an external global predecessor: no
            # broader payload read is authorized merely to close an audit link.
            require(prior_hash is None, "history-unavailable")
        else:
            require(prior_hash in admitted_audits, "history-unavailable")
            require(admitted_audits[prior_hash][0] < change["change_seq"]
                    and admitted_audits[prior_hash][0] >= previous_seq,
                    "integrity-mismatch")
        previous_seq = change["change_seq"]
    require(used_audits == set(admitted_audits), "integrity-mismatch")


def selected_evidence(group_bytes: bytes) -> tuple[dict, dict]:
    """Only call after full verification; quantity remains available internally."""
    group = document(group_bytes)
    record = next(item for item in group["records"] if role(item) == "direct-dependency")
    segment = next(item for item in record["segments"]
                   if instant(item["effective_from"]) <= instant(ORACLE_INSTANT)
                   < instant(item["effective_to"]))
    return record, segment


EVIDENCE_COLUMNS = (
    "SupplierId", "PartNumber", "ProgramId", "BOMId", "BOMQuantity", "SoleSource",
    "AsOfDate", "DatasetVersion", "CalculationVersion", "IsSynthetic",
    "ScheduleImpactCalculated", "ObjectSchema", "ObjectName",
    "record_uid", "record_revision", "segment_no",
)


@dataclass(frozen=True, slots=True)
class EvidenceBatch:
    columns: tuple[str, ...]
    rows: tuple[tuple, ...]

    def __post_init__(self):
        require(type(self.columns) is tuple and len(self.columns) <= MAX_COLUMNS
                and self.columns == EVIDENCE_COLUMNS, "evidence-invalid")
        require(type(self.rows) is tuple and len(self.rows) <= MAX_ROWS, "capacity-unavailable")
        require(all(type(row) is tuple and len(row) == len(self.columns) for row in self.rows),
                "evidence-invalid")
        # A binary/string envelope cannot evade the logical projection budget.
        for row in self.rows:
            require(all(value is None or type(value) in {str, int, bool} for value in row),
                    "evidence-invalid")
            for value in row:
                if type(value) is str:
                    require(len(value) <= 256, "evidence-invalid")
        canonical_bytes({"columns": list(self.columns), "rows": [list(row) for row in self.rows]})
