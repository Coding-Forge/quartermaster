"""Fixed managed-routine boundary over an explicitly qualified SQL session.

No driver, connection settings, credential lookup, synthetic-session adaptation
or default qualification. Source/definition materialization and scoped readers
are separate injected operation bindings, not guessed source mappings.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from managed_authority import Prepared
from managed_canonical import canonical, digest, require
from managed_contracts import CatalogRecord, MutationIntent, RecordView, RevisionSummary, Stamp, Subject
from managed_store import ReadSelection


CATALOG_PARAMETERS = (
    "operation", "generation", "expected_checkpoint", "request_id", "request_hash",
    "catalog_uid", "catalog_id", "version_uid", "catalog_version", "expected_revision",
    "expected_source_manifest_hash", "source_version_uid", "expected_source_revision",
    "document_bytes", "document_hash", "mapping_hash", "definitions_json", "contracts_json",
    "change_seq", "recorded_at", "actor_ref", "namespace_uid", "change_hash",
    "previous_audit_hash", "audit_hash", "envelope", "receipt_bytes", "receipt_hash",
)
CATALOG_SQL = "EXEC ontology_i2.ManagedSaveDraftCore " + ",".join(
    "@" + name + "=?" for name in CATALOG_PARAMETERS
)
IMPORT_SQL = (
    "EXEC ontology_i2.ManagedImportDatasetCore "
    "@generation=?,@expected_checkpoint=?,@batch_json=?"
)


class Session(Protocol):
    """Actual bounded target session; no begin_synthetic or arbitrary reconnect.

    All parameter/result allocation and driver time is bounded before materializing
    data (15s call/60s request maxima). No retries. Exactly one SERIALIZABLE
    transaction; the qualified binding owns a StoreState UPDLOCK/HOLDLOCK.
    """

    async def execute(self, sql: str, parameters: tuple, *, max_rows: int,
                      max_bytes: int) -> list[dict]: ...
    async def commit(self) -> None: ...
    async def rollback_and_close(self) -> None: ...


class ScopedReader(Protocol):
    """Qualified scoped read implementation, not I3's synthetic reader.

    Before returning any payload, require current certificate OBO, protected
    retained format/schema/codec fingerprints and exact hash/byte/projection
    integrity. Selections retain immutable checkpoint and current health
    separately. Dataset/record/catalog/history admission and full descriptor
    closure are mandatory, including scopes of returned gaps/coverage.
    No count or payload prefetch for unadmitted records. Expired/unavailable
    checkpoint or generation drift returns selection-stale; never latest.
    """

    async def selection(self, session: Session, target: dict, checkpoint: Stamp | None) -> ReadSelection: ...
    async def catalog(self, session: Session, target: dict) -> CatalogRecord: ...
    async def versions(self, session: Session, target: dict, after: str | None,
                       limit: int) -> list[dict]: ...
    async def descriptors(self, session: Session, target: dict, after: str | None,
                          limit: int) -> list[dict]: ...
    async def records(self, session: Session, target: dict, record_uids: list[str]) -> list[RecordView]: ...
    async def history(self, session: Session, target: dict, after: int,
                      limit: int) -> list[RevisionSummary]: ...


class ProjectionCompiler(Protocol):
    """Independently qualified trusted materializer, never a request-selected hook.

    Under the target lock: run the existing catalog schema/reference validator,
    admitted-source mapping checks and preservation across ALL catalog versions.
    Resolve/create persisted catalog-scoped DefinitionIdentity UUIDs; do not
    merge/recycle removed definitions or accept changed keys/source/meaning.
    Derive source-wide contracts containing the exact source manifest/mapping.

    For import, revalidate complete capture bytes/fidelity proof and per-object/
    per-definition reconciliation; resolve canonical identity bytes AND hashes
    to existing UUIDs or allocate once. Compare heads/content/contract, reuse
    unchanged revisions, otherwise append. Resolve ALL endpoints and evidence
    inputs to exact selected revisions/segments before computing final canonical
    bytes/content hashes and the sorted dataset-membership manifest. Never infer
    missing-record tombstones, source validity, calculation runs or joins.

    Both paths supply reconstructable changes, prior/new hashes, authority intent
    reference/hash, submitted/request hash, exact retained result and target
    receipt proof in the SAME transaction. Actor comes only from validated
    intent.subject. Source captures must already be durably retained by prepare.
    Absent compiler/qualification is not a request option or a bypass flag.
    """

    async def catalog(self, session: Session, intent: MutationIntent,
                      prepared: Prepared) -> tuple[dict[str, Any], CatalogRecord]: ...
    async def dataset(self, session: Session, intent: MutationIntent,
                      prepared: Prepared) -> tuple[dict[str, Any], dict]: ...


@dataclass(frozen=True)
class QualifiedSession:
    session: Session
    reader: ScopedReader
    compiler: ProjectionCompiler
    operation: str
    binding_reference: str


class SessionBinding(Protocol):
    """External qualification gate. No implementation is assumed by this module.

    Must independently qualify exact Government target/TLS/profile and operation,
    principal-to-validated-subject correspondence, routine-only permissions,
    bounded transaction/isolation/closure and SQL compatibility. Hosted reads
    use that same user's request-local certificate OBO; operator import uses its
    separately approved operation/identity. No MI/SP/mock-role/CLI fallback for
    hosted reads. All new ontology operations remain unqualified by default.
    """

    async def open(self, subject: Subject, operation: str) -> QualifiedSession: ...


class ManagedSqlTarget:
    def __init__(self, binding: SessionBinding | None = None):
        self._binding = binding

    async def open(self, subject: Subject, operation: str):
        require(self._binding is not None, "sql-operation-binding-unqualified", 503)
        qualified = await self._binding.open(subject, operation)
        require(type(qualified) is QualifiedSession and qualified.operation == operation
                and bool(qualified.binding_reference), "sql-operation-binding-unqualified", 503)
        return ManagedSqlTransaction(qualified)


class ManagedSqlTransaction:
    def __init__(self, qualified: QualifiedSession):
        self.q = qualified
        self.closed = False
        self.committed = False
        self.effects_dispatched = False
        self.closure_proof = None

    def _open(self):
        require(not self.closed and not self.committed, "transaction-unavailable", 503)

    async def read_selection(self, target, checkpoint):
        self._open()
        return await self.q.reader.selection(self.q.session, target, checkpoint)

    async def catalog(self, target):
        self._open()
        return await self.q.reader.catalog(self.q.session, target)

    async def versions(self, target, after, limit):
        self._open()
        return await self.q.reader.versions(self.q.session, target, after, limit)

    async def descriptors(self, target, after, limit):
        self._open()
        require(limit <= 201, "capacity-exceeded", 503)
        return await self.q.reader.descriptors(self.q.session, target, after, limit)

    async def load_records(self, target, record_uids):
        self._open()
        require(len(record_uids) <= 100, "capacity-exceeded", 503)
        return await self.q.reader.records(self.q.session, target, record_uids)

    async def history(self, target, after, limit):
        self._open()
        require(limit <= 101, "capacity-exceeded", 503)
        return await self.q.reader.history(self.q.session, target, after, limit)

    def _prepared(self, intent, prepared):
        self._open()
        require(intent.operation == self.q.operation
                and prepared.binding_reference == self.q.binding_reference
                and prepared.request_hash == intent.request_hash(),
                "operation-binding-mismatch", 503)
        self.q.session.bind_mutation(intent, prepared)

    async def _request_lock(self, intent):
        await self.q.session.execute(
            "DECLARE @r int; EXEC @r=sys.sp_getapplock @Resource=?,@LockMode='Exclusive',"
            "@LockOwner='Transaction',@LockTimeout=15000; "
            "IF @r<0 THROW 51063,'managed-request-lock-unavailable',1;",
            ("ontology-managed:" + intent.request_uuid,), max_rows=0, max_bytes=1024)

    async def _catalog(self, intent, prepared):
        self._prepared(intent, prepared)
        await self._request_lock(intent)
        params, result = await self.q.compiler.catalog(self.q.session, intent, prepared)
        require(set(params) == set(CATALOG_PARAMETERS), "routine-projection-invalid", 503)
        require(params["operation"] == intent.operation
                and params["generation"] == intent.expected.store_generation
                and params["expected_checkpoint"] == intent.expected.checkpoint
                and params["request_id"] == intent.request_uuid
                and params["request_hash"] == intent.request_hash()
                and params["actor_ref"] == intent.subject.actor_ref,
                "routine-projection-invalid", 503)
        self.effects_dispatched = True
        rows = await self.q.session.execute(
            CATALOG_SQL, tuple(params[name] for name in CATALOG_PARAMETERS),
            max_rows=1, max_bytes=4096,
        )
        require(len(rows) == 1 and rows[0]["revision"] == result.revision
                and rows[0]["change_seq"] == intent.expected.checkpoint + 1,
                "target-outcome-unverified", 503)
        return result

    async def save_catalog(self, intent, prepared):
        require(intent.operation == "ontology.save-catalog", "operation-unavailable", 404)
        return await self._catalog(intent, prepared)

    async def copy_catalog(self, intent, prepared):
        require(intent.operation == "ontology.copy-catalog-version", "operation-unavailable", 404)
        return await self._catalog(intent, prepared)

    async def import_dataset(self, intent, prepared):
        self._prepared(intent, prepared)
        await self._request_lock(intent)
        require(intent.operation == "ontology.import-dataset", "operation-unavailable", 404)
        batch, result = await self.q.compiler.dataset(self.q.session, intent, prepared)
        require(batch.get("request_id") == intent.request_uuid
                and batch.get("request_hash") == intent.request_hash()
                and batch.get("actor_ref") == intent.subject.actor_ref,
                "routine-projection-invalid", 503)
        raw = canonical(batch, 4194304).decode("utf-8")
        self.effects_dispatched = True
        rows = await self.q.session.execute(
            IMPORT_SQL, (intent.expected.store_generation, intent.expected.checkpoint, raw),
            max_rows=1, max_bytes=4096,
        )
        require(len(rows) == 1 and rows[0]["dataset_uid"] == result["dataset_uid"]
                and rows[0]["change_seq"] == intent.expected.checkpoint + 1,
                "target-outcome-unverified", 503)
        return result

    async def commit(self):
        self._open()
        await self.q.session.commit()
        self.committed = True

    async def close(self):
        if not self.closed:
            # Failure remains failure; never retry cleanup or assert that close
            # proves a prepared target transaction could not have committed.
            self.closed = True
            self.closure_proof = await self.q.session.rollback_and_close()
