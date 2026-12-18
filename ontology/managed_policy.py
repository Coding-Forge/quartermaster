"""Fixed, current, closure-complete data authorization; no workflow-role grants."""

from datetime import datetime, timedelta
import hashlib
from typing import Annotated, Literal

from pydantic import Field, model_validator

from adapters.managed_reader import SqlManagedReader, WithheldDatasetDisclosure, rows
from managed_canonical import canonical, require
from managed_contracts import (
    DatasetContext, DatasetReconciliation, DefinitionCounts, Guid, Hash, Id, Strict, Subject,
)


class DataGrant(Strict):
    source_uid: Guid
    whole_source: bool
    identity_hashes: Annotated[list[Hash], Field(max_length=10000)]
    source_admission_evidence: Annotated[list[str], Field(min_length=1, max_length=32)]
    program_admission_evidence: Annotated[list[str], Field(min_length=1, max_length=32)]
    shared_object_admission_evidence: Annotated[list[str], Field(min_length=1, max_length=32)]
    whole_dataset_uids: Annotated[list[Guid], Field(max_length=100)]

    @model_validator(mode="after")
    def checked(self):
        require((self.whole_source and not self.identity_hashes)
                or (not self.whole_source and bool(self.identity_hashes)), "managed-policy-invalid", 503)
        require(all(self.source_admission_evidence + self.program_admission_evidence
                    + self.shared_object_admission_evidence), "managed-policy-invalid", 503)
        return self


class CatalogGrant(Strict):
    catalog_id: Id
    name: str
    read: bool
    edit: bool
    history: bool
    source_uids: Annotated[list[Guid], Field(min_length=1, max_length=64)]


class Principal(Strict):
    tenant_id: Guid
    oid: Guid
    actor_ref: str
    catalogs: Annotated[list[CatalogGrant], Field(min_length=1, max_length=64)]
    permitted_operations: Annotated[list[Literal[
        "ontology.read-catalog", "ontology.read-versions", "ontology.read-records",
        "ontology.read-record", "ontology.read-record-history", "ontology.read-catalog-history",
        "ontology.save-catalog", "ontology.copy-catalog-version",
    ]], Field(min_length=1, max_length=8)]
    data: Annotated[list[DataGrant], Field(min_length=1, max_length=64)]


class PolicyDocument(Strict):
    format: Literal["ontology-managed-data-policy-v1"]
    generation: str
    valid_from: str
    valid_until: str
    principals: Annotated[list[Principal], Field(min_length=1, max_length=64)]


class CurrentPolicy:
    def __init__(self, *, raw, clock, release_check):
        self.document = PolicyDocument.model_validate_json(raw)
        require(canonical(self.document.model_dump(mode="json")) == raw,
                "managed-policy-invalid", 503)
        self.clock, self.release_check = clock, release_check
        self.fingerprint = hashlib.sha256(raw).hexdigest()
        principals = self.document.principals
        require(len({(p.tenant_id, p.oid) for p in principals}) == len(principals)
                and all(len({g.source_uid for g in p.data}) == len(p.data)
                        and len({c.catalog_id for c in p.catalogs}) == len(p.catalogs)
                        and all(set(c.source_uids) <= {g.source_uid for g in p.data}
                                for c in p.catalogs) for p in principals),
                "managed-policy-invalid", 503)
        self.check()

    def check(self):
        self.release_check()
        now, error = self.clock()
        start, end = (datetime.fromisoformat(v.replace("Z", "+00:00"))
                      for v in (self.document.valid_from, self.document.valid_until))
        require(start.utcoffset() == end.utcoffset() == timedelta(0)
                and start <= now - timedelta(seconds=error)
                and now + timedelta(seconds=error) < end, "admission-expired", 403)

    def principal(self, oid):
        self.check()
        found = [p for p in self.document.principals if p.oid == oid]
        require(len(found) == 1, "access-denied", 403)
        return found[0]

    async def admission(self, caller):
        p = self.principal(caller.object_id)
        return Subject(tenant_id=p.tenant_id, oid=p.oid, actor_ref=p.actor_ref,
                       admission_fingerprint=self.fingerprint)

    def _principal(self, subject):
        p = self.principal(subject.oid)
        require(subject.tenant_id == p.tenant_id
                and subject.admission_fingerprint == self.fingerprint,
                "admission-changed", 403)
        return p

    async def admit(self, subject, operation, target):
        p = self._principal(subject)
        require(operation in p.permitted_operations, "access-denied", 403)
        historical = "history" in operation or any(k in target for k in (
            "revision", "catalog_revision", "record_revision", "checkpoint"))
        for field in ("catalog_id", "source_catalog_id"):
            if field not in target:
                continue
            found = [g for g in p.catalogs if g.catalog_id == target[field]]
            require(len(found) == 1 and found[0].read
                    and (not historical or found[0].history)
                    and (operation not in ("ontology.save-catalog", "ontology.copy-catalog-version")
                         or field == "source_catalog_id" or found[0].edit),
                    "access-denied", 403)
        return self.fingerprint

    def source(self, subject, source_uid):
        p = self._principal(subject)
        found = [g for g in p.data if g.source_uid == source_uid]
        require(len(found) == 1, "access-denied", 403)
        return found[0]

    def descriptor_allowed(self, subject, descriptor):
        found = [g for g in self._principal(subject).data if g.source_uid == descriptor["source_uid"]]
        if not found:
            return False
        grant = found[0]
        return grant.whole_source or descriptor["identity_hash"] in grant.identity_hashes

    async def filter_records(self, subject, selection, descriptors):
        self._principal(subject)
        return [d["record_uid"] for d in descriptors if d.get("closure_admitted") is True]

    async def admit_closure(self, subject, selection, record_uids, *, history):
        # Concrete PolicyReader resolves native descriptors before any payload.
        # This precheck never claims UID authorization from a request alone.
        self._principal(subject)
        if history:
            catalog = selection.get("catalog_id")
            require(any(g.history and g.read and (catalog is None or g.catalog_id == catalog)
                        for g in self._principal(subject).catalogs), "access-denied", 403)


class PolicyReader(SqlManagedReader):
    """Resolve native identity/revision/endpoint/input descriptors, not payloads."""

    def __init__(self, *, policy, subject, operation, **kwargs):
        self.policy, self.subject = policy, subject
        self._historical = "history" in operation
        self._authorization_metadata = {}
        self._authorization_edges = {}
        self._authorized_roots = {}
        self._member_revisions = {}
        self._inventory_selection = None
        super().__init__(disclosure=PolicyDisclosure(policy, subject), **kwargs)

    async def selection(self, session, target, checkpoint):
        self._historical = self._historical or checkpoint is not None or any(k in target for k in (
            "revision", "catalog_revision", "record_revision", "checkpoint"))
        return await super().selection(session, target, checkpoint)

    async def closure(self, session, uid, revision=None, *, checkpoint=None, dataset_uid):
        checkpoint = self.stamp().checkpoint if checkpoint is None else checkpoint
        cache_key = (dataset_uid, uid, revision, checkpoint)
        if cache_key in self._authorized_roots:
            self.policy.check()
            return self._authorized_roots[cache_key]
        pending, visited = [(uid, revision)], set()
        while pending:
            require(len(visited) + len(pending) <= 512, "authorization-capacity-exceeded", 503)
            current, rev = pending.pop()
            metadata_key = (current, rev, checkpoint)
            found = self._authorization_metadata.get(metadata_key)
            if found is None:
                found = await rows(session,
                "SELECT m.source_uid,m.key_hash AS identity_hash,r.revision "
                "FROM ontology_i2.ManagedRecord m JOIN ontology_i2.RecordRevision r "
                "ON r.record_uid=m.record_uid WHERE m.record_uid=? AND "
                "r.revision=COALESCE(?,(SELECT MAX(v.revision) FROM ontology_i2.RecordRevision v "
                "WHERE v.record_uid=m.record_uid AND v.change_seq<=?)) AND r.change_seq<=?",
                (current, rev, checkpoint, checkpoint))
                self._authorization_metadata[metadata_key] = found
            require(len(found) == 1, "resource-unavailable", 404)
            descriptor = found[0]
            key = (current, descriptor["revision"])
            if key in visited:
                continue
            visited.add(key)
            if not self.policy.descriptor_allowed(self.subject, descriptor):
                self._authorized_roots[cache_key] = False
                return False
            edge_key = (dataset_uid, current, descriptor["revision"], checkpoint)
            edges = self._authorization_edges.get(edge_key)
            if edges is None:
                endpoints = await rows(session,
                "SELECT e.entity_record_uid AS record_uid,d.selected_revision AS revision "
                "FROM ontology_i2.RelationshipEndpoint e LEFT JOIN ontology_i2.DatasetRecord d "
                "ON d.dataset_uid=? AND d.record_uid=e.entity_record_uid "
                "WHERE e.record_uid=? AND e.revision=?",
                (dataset_uid, current, descriptor["revision"]), maximum=33, capacity=16384)
                inputs = await rows(session,
                "SELECT input_record_uid AS record_uid,input_revision AS revision "
                "FROM ontology_i2.EvidenceLink WHERE record_uid=? AND revision=?",
                (current, descriptor["revision"]), maximum=201, capacity=65536)
                self._authorization_edges[edge_key] = (endpoints, inputs)
            else:
                endpoints, inputs = edges
            require(len(endpoints) <= 32 and len(inputs) <= 200
                    and all(type(e["revision"]) is int and e["revision"] > 0 for e in endpoints),
                    "authorization-capacity-exceeded", 503)
            pending.extend((r["record_uid"], r["revision"]) for r in endpoints + inputs
                           if (r["record_uid"], r["revision"]) not in visited)
        self.policy.check()
        self._authorized_roots[cache_key] = True
        return True

    async def authorization_inventory(self, session, dataset_uid, checkpoint):
        """Bounded metadata-only batching, never per-record payload prefetch."""
        if self._inventory_selection == (dataset_uid, checkpoint):
            return
        self._authorization_metadata.clear()
        self._authorization_edges.clear()
        self._authorized_roots.clear()
        self._member_revisions.clear()
        members = await rows(session,
            "SELECT d.record_uid,d.selected_revision AS revision,m.source_uid,m.key_hash AS identity_hash "
            "FROM ontology_i2.DatasetRecord d JOIN ontology_i2.ManagedRecord m ON m.record_uid=d.record_uid "
            "JOIN ontology_i2.RecordRevision r ON r.record_uid=d.record_uid AND r.revision=d.selected_revision "
            "WHERE d.dataset_uid=? AND r.change_seq<=?",
            (dataset_uid, checkpoint), maximum=10001, capacity=4194304)
        require(len(members) <= 10000, "authorization-capacity-exceeded", 503)
        endpoints = await rows(session,
            "SELECT e.record_uid,e.revision,e.entity_record_uid AS target_uid,t.selected_revision AS target_revision "
            "FROM ontology_i2.RelationshipEndpoint e JOIN ontology_i2.DatasetRecord d "
            "ON d.record_uid=e.record_uid AND d.selected_revision=e.revision "
            "LEFT JOIN ontology_i2.DatasetRecord t ON t.dataset_uid=d.dataset_uid "
            "AND t.record_uid=e.entity_record_uid WHERE d.dataset_uid=?",
            (dataset_uid,), maximum=20001, capacity=4194304)
        inputs = await rows(session,
            "SELECT e.record_uid,e.revision,e.input_record_uid AS target_uid,e.input_revision AS target_revision "
            "FROM ontology_i2.EvidenceLink e JOIN ontology_i2.DatasetRecord d "
            "ON d.record_uid=e.record_uid AND d.selected_revision=e.revision WHERE d.dataset_uid=?",
            (dataset_uid,), maximum=32001, capacity=4194304)
        require(len(endpoints) <= 20000 and len(inputs) <= 32000,
                "authorization-capacity-exceeded", 503)
        for member in members:
            key = (member["record_uid"], member["revision"], checkpoint)
            self._authorization_metadata[key] = [member]
            self._member_revisions[(dataset_uid, member["record_uid"])] = member["revision"]
            self._authorization_edges[(dataset_uid, *key)] = ([], [])
        for index, collection in enumerate((endpoints, inputs)):
            for edge in collection:
                key = (dataset_uid, edge["record_uid"], edge["revision"], checkpoint)
                require(key in self._authorization_edges, "integrity-mismatch", 503)
                self._authorization_edges[key][index].append({
                    "record_uid": edge["target_uid"], "revision": edge["target_revision"]})
        self._inventory_selection = (dataset_uid, checkpoint)

    async def _dataset(self, session, dataset_uid, checkpoint):
        # Admission precedes retained payload/count allocation.
        found = await rows(session,
            "SELECT d.source_uid,c.catalog_id FROM ontology_i2.Dataset d "
            "JOIN ontology_i2.CatalogVersion v ON v.version_uid=d.version_uid "
            "JOIN ontology_i2.Catalog c ON c.catalog_uid=v.catalog_uid WHERE d.dataset_uid=?",
            (dataset_uid,))
        require(len(found) == 1, "resource-unavailable", 404)
        catalog = [c for c in self.policy._principal(self.subject).catalogs
                   if c.catalog_id == found[0]["catalog_id"]]
        require(len(catalog) == 1 and catalog[0].read
                and (not self._historical or catalog[0].history)
                and found[0]["source_uid"] in catalog[0].source_uids, "access-denied", 403)
        grant = self.policy.source(self.subject, found[0]["source_uid"])
        retained = await super()._dataset(session, dataset_uid, checkpoint)
        await self.authorization_inventory(session, dataset_uid, checkpoint)
        admitted = []
        for member in retained["members"]:
            if await self.closure(session, member["record_uid"], member["revision"],
                                  checkpoint=checkpoint, dataset_uid=dataset_uid):
                admitted.append(member)
        retained["admitted_members"] = admitted
        retained["whole_closure_admitted"] = (
            grant.whole_source and dataset_uid in grant.whole_dataset_uids
            and len(admitted) == len(retained["members"]))
        return retained

    async def descriptors(self, session, target, after, limit):
        descriptors = await super().descriptors(session, target, after, limit)
        result = []
        for descriptor in descriptors:
            revision = self._member_revisions.get((target["dataset_uid"], descriptor["record_uid"]))
            require(revision is not None, "integrity-mismatch", 503)
            result.append({**descriptor, "closure_admitted": await self.closure(
                session, descriptor["record_uid"], revision,
                dataset_uid=target["dataset_uid"])})
        return result

    async def records(self, session, target, record_uids):
        for uid in record_uids:
            selected = await rows(session,
                "SELECT selected_revision FROM ontology_i2.DatasetRecord WHERE dataset_uid=? AND record_uid=?",
                (target["dataset_uid"], uid))
            require(len(selected) == 1 and await self.closure(
                session, uid, target.get("revision") or selected[0]["selected_revision"],
                dataset_uid=target["dataset_uid"]),
                "access-denied", 403)
        return await super().records(session, target, record_uids)

    async def history(self, session, target, after, limit):
        if "record_uid" in target:
            revisions = await rows(session,
                "SELECT TOP (?) revision FROM ontology_i2.RecordRevision "
                "WHERE record_uid=? AND revision>? AND change_seq<=? ORDER BY revision",
                (limit, target["record_uid"], after, self.stamp().checkpoint),
                maximum=limit, capacity=16384)
            for entry in revisions:
                require(await self.closure(session, target["record_uid"], entry["revision"],
                                           dataset_uid=target["dataset_uid"]),
                        "access-denied", 403)
        return await super().history(session, target, after, limit)


class PolicyDisclosure(WithheldDatasetDisclosure):
    def __init__(self, policy, subject):
        self.policy, self.subject = policy, subject

    async def project(self, *, dataset_uid, retained, selection):
        grant = self.policy.source(self.subject, retained["source_uid"])
        if not (grant.whole_source and dataset_uid in grant.whole_dataset_uids
                and retained.get("whole_closure_admitted") is True):
            context, result = await super().project(
                dataset_uid=dataset_uid, retained=retained, selection=selection)
            # Sealed membership supplies an admitted closure count, not raw
            # source/capture/rejected totals. Those remain truthfully withheld.
            if "admitted_members" in retained:
                visible = len({m["record_uid"] for m in retained["admitted_members"]})
                result = result.model_copy(update={
                    "disclosure": "available", "membership_records": visible,
                    "managed_records": visible})
            return context, result
        # Whole-source and explicit whole-dataset grants are BOTH necessary.
        # Cross-source closure still needs independent grants.
        members = retained["members"]
        require(all(type(m.get("identity_hash")) is str for m in members),
                "integrity-mismatch", 503)
        raw = retained["raw_reconciliation"]
        context = DatasetContext(
            disclosure="available", source_as_of=None, dataset_version=None,
            calculation_version=None, capture_started_at=None, capture_completed_at=None,
            capture_consistency="sequential-not-atomic", objects=None)
        result = DatasetReconciliation(
            scope="current-admission", count_scope="admitted-whole-dataset", disclosure="available",
            source_rows=raw["captured_rows"], captured_rows=raw["captured_rows"],
            accepted_source_rows=raw["accepted_source_rows"], rejected_source_rows=raw["rejected_source_rows"],
            membership_records=len(members), managed_records=raw["managed_records"],
            entity_records=raw["membership_by_kind"]["entity"],
            relationship_records=raw["membership_by_kind"]["relationship"],
            evidence_records=raw["membership_by_kind"]["evidence"],
            reused_revisions=raw["reused_revisions"], appended_revisions=raw["appended_revisions"],
            by_definition=[DefinitionCounts.model_validate(x) for x in raw["by_definition"]])
        self.policy.check()
        return context, result
