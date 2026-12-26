"""Default-off managed application/store boundary with explicit qualified DI.

No launcher, driver, environment lookup, bootstrap, migration or mock store.
The SQL unit of work is an operation-qualified collaborator; it must implement
the versioned routines, not delegate to I2's synthetic group or pilot storage.
"""

import asyncio
from dataclasses import dataclass
from typing import Any, Protocol

from managed_authority import OntologyAuthority, Prepared
from managed_canonical import ManagedError, canonical, digest, require
from managed_contracts import (
    CatalogRecord, Conflict, CopyCatalog, MutationIntent, Operation, Page,
    RecordView, RequestStatus, RevisionSummary, SaveCatalog, Stamp, Subject,
)
from managed_cursor import CursorProtector
from managed_import import PreparedDataset


class CurrentDataPolicy(Protocol):
    """Trusted data-policy implementation, independent of workflow roles.

    Check source permission and current catalog/source/history/program/data
    admission. Shared objects need an explicit scope rule. Every endpoint,
    evidence input, historical revision, gap and metadata reference belongs to
    the disclosure closure. Unmapped or partly denied closure denies the record,
    not just its inaccessible fields. Filtering MUST precede payload loading,
    counts and cursor construction. Return the CURRENT admission fingerprint.
    """

    async def admit(self, subject: Subject, operation: str, target: dict) -> str: ...
    async def filter_records(self, subject: Subject, selection: dict,
                             descriptors: list[dict]) -> list[str]: ...
    async def admit_closure(self, subject: Subject, selection: dict,
                            record_uids: list[str], *, history: bool) -> None: ...


@dataclass(frozen=True)
class ReadSelection:
    stamp: Stamp
    # Guaranteed retention from protected target configuration, never a request.
    retained_until: int
    history: dict
    coverage: list[dict]


class ManagedTransaction(Protocol):
    """A bounded SERIALIZABLE target transaction with StoreState serialization.

    No callback may grant permission from request fields. read_selection pins
    generation/checkpoint, rejects restore/fences and checks format readers.
    continuation requires the original retained checkpoint, never a new one.
    descriptors contain lookup IDs, not payload/keys/hidden counts. At most 201
    descriptors are allocated. load_records loads only pre-admitted closures.

    Mutation methods MUST call versioned routines in this same transaction.
    Check expected state/current source-manifest bundle under the lock; validate
    source/catalog/contract/release-NULL equality, stable definition identities,
    preserved keys/mappings/meaning, sealed membership, endpoint/input revisions.
    Persist all target content, heads, changes, audit and receipt atomically.
    Reuse existing canonical identity BYTES as well as digest; never merge on
    digest alone. New UUIDs are allocated once under the serialization lock.
    """

    async def read_selection(self, target: dict, checkpoint: Stamp | None) -> ReadSelection: ...
    async def catalog(self, target: dict) -> CatalogRecord: ...
    async def versions(self, target: dict, after: str | None, limit: int) -> list[dict]: ...
    async def descriptors(self, target: dict, after: str | None, limit: int) -> list[dict]: ...
    async def load_records(self, target: dict, record_uids: list[str]) -> list[RecordView]: ...
    async def history(self, target: dict, after: int, limit: int) -> list[RevisionSummary]: ...
    async def save_catalog(self, intent: MutationIntent, prepared: Prepared) -> CatalogRecord: ...
    async def copy_catalog(self, intent: MutationIntent, prepared: Prepared) -> CatalogRecord: ...
    async def import_dataset(self, intent: MutationIntent, prepared: Prepared) -> dict: ...
    async def commit(self) -> None: ...
    async def close(self) -> None: ...


class ManagedTarget(Protocol):
    """Qualified target connection factory, not synthetic I2's begin_synthetic.

    Before returning a transaction, enforce exact protected Government profile,
    source registry and operation binding, bounded deadlines/allocations, no
    retries, and applicable validated identity. Every hosted read, including
    history/receipt verification, uses request-local certificate-backed OBO.
    Operator import has its own separately qualified identity/approval path.
    close rolls back uncommitted work and proves cleanup, but absence of a
    receipt/connection closure alone MUST NOT be interpreted as confirmed abort.
    """

    async def open(self, subject: Subject, operation: str) -> ManagedTransaction: ...


class CatalogValidation(Protocol):
    """Existing JSON Schema/reference validator plus admitted source mappings.

    Pure preliminary validation is repeated transactionally by the target.
    Complete preservation checks compare existing keys, meanings, mappings,
    source/governance handles; new identities are append-only and catalog scoped.
    """

    def validate(self, document: dict) -> None: ...


@dataclass(frozen=True)
class ManagedDependencies:
    target: ManagedTarget
    authority: OntologyAuthority
    policy: CurrentDataPolicy
    catalog_validation: CatalogValidation
    cursors: CursorProtector


class ManagedStore:
    def __init__(self, dependencies: ManagedDependencies | None = None):
        self._dependencies = dependencies

    def dependencies(self) -> ManagedDependencies:
        require(self._dependencies is not None, "managed-store-unavailable", 503)
        return self._dependencies

    async def _admit(self, subject: Subject, operation: str, target: dict) -> str:
        deps = self.dependencies()
        fingerprint = await deps.policy.admit(subject, operation, target)
        require(fingerprint == subject.admission_fingerprint, "admission-changed", 403)
        return await deps.authority.current(subject, operation, target)

    async def read_catalog(self, subject: Subject, target: dict) -> CatalogRecord:
        await self._admit(subject, "ontology.read-catalog", target)
        tx = await self.dependencies().target.open(subject, "ontology.read-catalog")
        try:
            result = await tx.catalog(target)
            canonical(result.model_dump(mode="json"))
        finally:
            await tx.close()
        await self._admit(subject, "ontology.read-catalog", target)
        return result

    @staticmethod
    def _binding(subject: Subject, target: dict, selection: ReadSelection, operation: str) -> dict:
        return {"subject": {"tenant_id": subject.tenant_id, "oid": subject.oid},
                "admission": subject.admission_fingerprint, "operation": operation,
                "target": target, "stamp": selection.stamp.model_dump(mode="json"),
                "order": "revision-ascending" if operation.endswith("history") else "uuid-text-binary"}

    async def page(self, subject: Subject, target: dict, *, operation: str,
                   cursor: str | None = None, limit: int | None = None) -> Page:
        require(operation in ("ontology.read-records", "ontology.read-record-history",
                              "ontology.read-catalog-history", "ontology.read-versions"),
                "operation-unavailable", 404)
        require(not (cursor is not None and limit is not None), "invalid-cursor", 400)
        limit = 50 if limit is None else limit
        require(type(limit) is int and 1 <= limit <= 100, "selector-invalid")
        deps = self.dependencies()
        # Only a MAC/subject/selector-verified cursor may supply a checkpoint.
        # Admit that historical selector before opening/reading the retained
        # selection, without changing the original cursor target/MAC domain.
        checkpoint = None
        if cursor is not None:
            cursor_target, last, limit = deps.cursors.selection(
                cursor, subject=subject.model_dump(mode="json"),
                target=target, operation=operation,
            )
            checkpoint = Stamp.model_validate(cursor_target["stamp"])
        else:
            last = None
        admission_target = (target if checkpoint is None else {
            **target, "checkpoint": checkpoint.model_dump(mode="json")})
        await self._admit(subject, operation, admission_target)
        tx = await deps.target.open(subject, operation)
        try:
            selection = await tx.read_selection(target, checkpoint)
            binding = self._binding(subject, target, selection, operation)
            if cursor is not None:
                last, limit = deps.cursors.resolve(cursor, binding=binding)
            if operation == "ontology.read-records":
                descriptors = await tx.descriptors(target, last, 201)
                require(len(descriptors) <= 201, "capacity-exceeded", 503)
                ids = [d["record_uid"] for d in descriptors]
                require(ids == sorted(set(ids)) and all(last is None or uid > last for uid in ids),
                        "integrity-mismatch", 503)
                admitted = await deps.policy.filter_records(subject, admission_target, descriptors)
                require(len(set(admitted)) == len(admitted)
                        and set(admitted) <= set(ids), "integrity-mismatch", 503)
                allowed = [uid for uid in ids if uid in set(admitted)]
                require(len(descriptors) < 201 or len(allowed) > limit,
                        "safe-page-unavailable", 503)
                chosen = allowed[:limit]
                await deps.policy.admit_closure(
                    subject, admission_target, chosen, history=checkpoint is not None)
                items = await tx.load_records(target, chosen)
                require([r.record_uid for r in items] == chosen, "integrity-mismatch", 503)
                more = len(allowed) > limit
                require(not more or bool(items), "safe-page-unavailable", 503)
                last_key = chosen[-1] if chosen else None
            elif operation == "ontology.read-versions":
                items = await tx.versions(target, last, limit + 1)
                require(len(items) <= limit + 1, "integrity-mismatch", 503)
                more = len(items) > limit
                items = items[:limit]
                last_key = items[-1]["catalog_version"] if items else None
            else:
                record_uids = [target["record_uid"]] if "record_uid" in target else []
                await deps.policy.admit_closure(subject, admission_target, record_uids, history=True)
                items = await tx.history(target, int(last) if last else 0, limit + 1)
                require(len(items) <= limit + 1
                        and [r.revision for r in items] == sorted({r.revision for r in items}),
                        "integrity-mismatch", 503)
                more = len(items) > limit
                items = items[:limit]
                last_key = str(items[-1].revision) if items else None
            next_cursor = None
            if more:
                next_cursor = deps.cursors.issue(
                    binding, last_key=last_key, limit=limit,
                    checkpoint_retained_until=selection.retained_until,
                )
                require(next_cursor is not None, "continuation-unavailable", 503)
            result = Page(
                stamp=selection.stamp, items=items, next_cursor=next_cursor,
                history=selection.history, coverage=selection.coverage,
            )
            canonical(result.model_dump(mode="json"))
        finally:
            await tx.close()
        await self._admit(subject, operation, admission_target)
        return result

    async def read_record(self, subject: Subject, target: dict) -> RecordView:
        operation = "ontology.read-record"
        deps = self.dependencies()
        await self._admit(subject, operation, target)
        tx = await deps.target.open(subject, operation)
        try:
            await tx.read_selection(target, None)
            await deps.policy.admit_closure(
                subject, target, [target["record_uid"]], history=target.get("revision") is not None,
            )
            rows = await tx.load_records(target, [target["record_uid"]])
            require(len(rows) == 1 and rows[0].record_uid == target["record_uid"],
                    "resource-unavailable", 404)
            result = rows[0]
            canonical(result.model_dump(mode="json"))
        finally:
            await tx.close()
        await self._admit(subject, operation, target)
        return result

    async def mutate(self, subject: Subject, *, operation: Operation, request_uuid: str,
                     target: dict, expected: Stamp, proposed: dict,
                     operator_approval_reference: str | None = None):
        deps = self.dependencies()
        policy = await self._admit(subject, operation, target)
        intent = MutationIntent(
            operation=operation, operation_version="1", request_uuid=request_uuid,
            subject=subject, target=target, expected=expected, policy_reference=policy,
            proposed=proposed, operator_approval_reference=operator_approval_reference,
        )
        canonical(intent.model_dump(mode="json"))
        submission_hash = digest("request", {
            "operation": operation, "operation_version": "1", "request_uuid": request_uuid,
            "subject": {"tenant_id": subject.tenant_id, "oid": subject.oid},
            "target": target, "proposed": proposed,
        })
        prior = await deps.authority.inspect(subject, request_uuid, operation, target)
        if prior is not None:
            require(prior.status not in ("pending", "unknown"), "outcome-unknown", 503)
            require(prior.result is not None
                    and prior.result.get("submission_hash") == submission_hash,
                    "request-id-conflict", 409)
            require(prior.status == "committed", "request-already-aborted", 409)
            return prior.result["saved_result"]
        if operation == "ontology.save-catalog":
            request = SaveCatalog.model_validate(proposed)
            deps.catalog_validation.validate(request.catalog)
        elif operation == "ontology.copy-catalog-version":
            CopyCatalog.model_validate(proposed)
        else:
            if "retained_capture_references" in proposed:
                from managed_capture_inputs import references
                from managed_initialization import InitializationDescriptor
                require(bool(references(proposed)), "retained-capture-invalid")
                retained = PreparedDataset.model_validate_json(canonical(proposed["dataset"]))
                require(retained.raw_manifest_base64 == "" and retained.raw_captures_base64 == {},
                        "retained-capture-invalid")
                if "initialization" in proposed:
                    InitializationDescriptor.model_validate(proposed["initialization"])
            elif "initialization" in proposed:
                from managed_initialization import InitialImport
                InitialImport.model_validate_json(canonical(proposed))
            else:
                PreparedDataset.model_validate_json(canonical(proposed))
            require(bool(operator_approval_reference), "operator-approval-required", 403)
        # This is NOT a call to provider-policy-change. The adapter refuses
        # missing ontology-operation qualification before any target dispatch.
        prepared = await deps.authority.prepare(intent)
        tx, dispatched = None, False
        try:
            tx = await deps.target.open(subject, operation)
            fingerprint = await deps.policy.admit(subject, operation, target)
            require(fingerprint == subject.admission_fingerprint, "admission-changed", 403)
            await deps.authority.prepared_current(prepared, intent)
            dispatched = True
            if operation == "ontology.save-catalog":
                result = await tx.save_catalog(intent, prepared)
            elif operation == "ontology.copy-catalog-version":
                result = await tx.copy_catalog(intent, prepared)
            else:
                result = await tx.import_dataset(intent, prepared)
            await tx.commit()
            await tx.close()
            tx = None
            await deps.authority.acknowledge(prepared, intent)
            await self._admit(subject, operation, target)
            return result
        except ManagedError as error:
            if (error.status == 409 and tx is not None
                    and getattr(tx, "effects_dispatched", True) is False):
                await tx.close()
                closure = getattr(tx, "closure_proof", None)
                tx = None
                await deps.authority.confirm_abort(prepared, intent, closure)
                raise
            raise ManagedError("outcome-unknown", 503) from None
        except (Exception, asyncio.CancelledError):
            # A prepared intent is never automatically aborted, replayed or
            # unfenced. The independent coordinator owns confirmed recovery.
            if dispatched:
                raise ManagedError("outcome-unknown", 503) from None
            raise
        finally:
            if tx is not None:
                await tx.close()

    async def request_status(self, subject: Subject, request_uuid: str,
                             ) -> RequestStatus:
        result = await self.dependencies().authority.inspect_scoped(subject, request_uuid)
        require(result is not None, "resource-unavailable", 404)
        # Internal retained result may carry request hash/content for exact
        # reconciliation. HTTP exposes only the minimal acknowledged references.
        public = None
        if result.status == "committed" and result.result is not None:
            public = {key: result.result[key] for key in (
                "catalog_id", "catalog_version", "revision",
            ) if key in result.result}
        return result.model_copy(update={"result": public})

    async def write_catalog(self, subject: Subject, *, catalog_id: str,
                            version: str | None, request_uuid: str,
                            body: SaveCatalog | CopyCatalog):
        if isinstance(body, SaveCatalog):
            operation = "ontology.save-catalog"
            target = {"catalog_id": catalog_id, "catalog_version": version}
        else:
            operation = "ontology.copy-catalog-version"
            target = {"catalog_id": catalog_id, "catalog_version": body.catalog_version,
                      "source_catalog_id": body.source_catalog_id,
                      "source_version": body.source_version}
        await self._admit(subject, operation, target)
        tx = await self.dependencies().target.open(subject, operation)
        try:
            selection = await tx.read_selection(target, None)
        finally:
            await tx.close()
        return await self.mutate(
            subject, operation=operation, request_uuid=request_uuid,
            target=target, expected=selection.stamp, proposed=body.model_dump(mode="json"),
        )

    async def import_dataset(self, subject: Subject, *, dataset: PreparedDataset,
                             request_uuid: str, expected: Stamp,
                             operator_approval_reference: str, initialization=None,
                             capture_references=None):
        """Operator library only, never registered on HTTP or run at startup."""
        mapping = dataset.mapping
        target = {
            "source_uid": mapping.source_uid, "version_uid": mapping.version_uid,
            "catalog_revision": mapping.catalog_revision, "dataset_uid": mapping.dataset_uid,
        }
        proposed = dataset.model_dump(mode="json")
        if capture_references is not None:
            from managed_capture_inputs import reference_dataset
            proposed = reference_dataset(dataset, capture_references)
        if initialization is not None:
            require(initialization.request_uuid == request_uuid
                    and initialization.store_generation == expected.store_generation
                    and expected.checkpoint == 0
                    and initialization.import_approval_reference == operator_approval_reference,
                    "initialization-intent-mismatch")
            target.update(
                initialize_empty_store=True,
                physical_schema_fingerprint=initialization.physical_schema_fingerprint,
                generation_custody_reference=initialization.generation_custody_reference,
            )
            if capture_references is None:
                proposed = {"dataset": proposed}
            proposed = {**proposed, "initialization": initialization.model_dump(mode="json")}
        return await self.mutate(
            subject, operation="ontology.import-dataset", request_uuid=request_uuid,
            target=target, expected=expected, proposed=proposed,
            operator_approval_reference=operator_approval_reference,
        )
