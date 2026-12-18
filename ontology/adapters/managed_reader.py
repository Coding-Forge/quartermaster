"""Parameterized native managed-store reads; no pilot routines or mock reader."""

import hashlib
from typing import Protocol

from contracts.validate import validate_catalog
from managed_canonical import ManagedError, canonical, decode, digest, require, validate_typed
from managed_contracts import (
    CatalogRecord, DatasetContext, DatasetReconciliation, DatasetSummary, PHYSICAL_VERSION,
    RECORD_FORMAT, RecordIdentity, RecordView, RevisionSummary, Stamp,
)
from managed_store import ReadSelection


class DatasetDisclosure(Protocol):
    async def project(self, *, dataset_uid: str, retained: dict,
                      selection: Stamp) -> tuple[DatasetContext, DatasetReconciliation]:
        """Current trusted source/program/data policy. Counts must use only
        admitted complete closures and deduplicate exact source keys; include
        per-definition reconciliation without disclosing global capture counts.
        No complete-count/zero assertion without an admitted absence proof.
        """
        ...


class WithheldDatasetDisclosure:
    async def project(self, *, dataset_uid, retained, selection):
        return (
            DatasetContext(
                disclosure="withheld", source_as_of=None, dataset_version=None,
                calculation_version=None, capture_started_at=None, capture_completed_at=None,
                capture_consistency="unavailable", objects=None,
            ),
            DatasetReconciliation(
                scope="current-admission", disclosure="withheld", source_rows=None,
                count_scope="caller-visible", captured_rows=None, accepted_source_rows=None,
                rejected_source_rows=None, membership_records=None,
                managed_records=None, entity_records=None, relationship_records=None,
                evidence_records=None, reused_revisions=None, appended_revisions=None,
                by_definition=None,
            ),
        )


def _bytes(row, name):
    require(type(row[name]) is bytes and row.get(name + "_length") == len(row[name])
            and len(row[name]) <= 1048576, "retained-content-invalid", 503)
    return row[name]


async def rows(session, sql, parameters=(), maximum=1, capacity=1048576):
    result = await session.execute(sql, tuple(parameters), max_rows=maximum, max_bytes=capacity)
    require(type(result) is list and len(result) <= maximum, "target-result-invalid", 503)
    return result


class SqlManagedReader:
    def __init__(self, *, retained_format_hash: str, now, retention_seconds=0,
                 disclosure: DatasetDisclosure | None = None):
        require(type(retention_seconds) is int and retention_seconds >= 0,
                "protected-configuration-invalid")
        self.format_hash, self.now = retained_format_hash, now
        self.retention_seconds = retention_seconds
        self.disclosure = disclosure or WithheldDatasetDisclosure()
        self._selection = None

    async def state(self, session):
        result = await rows(session,
            "SELECT s.store_generation,s.last_change,s.last_audit_hash,s.restore_mode,"
            "s.physical_schema_version,s.format_id,f.format_hash "
            "FROM ontology_i2.StoreState s WITH(UPDLOCK,HOLDLOCK) "
            "JOIN ontology_i2.FormatRegistry f ON f.format_id=s.format_id WHERE s.singleton=1")
        require(len(result) == 1, "store-uninitialized", 503)
        state = result[0]
        require(not state["restore_mode"] and state["physical_schema_version"] == PHYSICAL_VERSION
                and state["format_id"] == RECORD_FORMAT and state["format_hash"] == self.format_hash,
                "retained-format-unavailable", 503)
        return state

    async def selection(self, session, target, checkpoint):
        state = await self.state(session)
        current = Stamp(store_generation=state["store_generation"], checkpoint=state["last_change"])
        if checkpoint is None:
            checkpoint = current
        require(checkpoint.store_generation == current.store_generation
                and checkpoint.checkpoint <= current.checkpoint, "selection-stale", 409)
        if checkpoint.checkpoint != current.checkpoint:
            require(self.retention_seconds > 0, "selection-stale", 409)
        history = {"status": "unavailable", "gaps": ["History coverage not established."]}
        coverage = []
        if "dataset_uid" in target:
            dataset = await self._dataset(session, target["dataset_uid"], checkpoint.checkpoint)
            history = dataset["history"]
            coverage = dataset["coverage"]
        result = ReadSelection(
            stamp=checkpoint, retained_until=self.now() + self.retention_seconds,
            history=history, coverage=coverage,
        )
        self._selection = result
        return result

    def stamp(self):
        require(self._selection is not None, "selection-required", 503)
        return self._selection.stamp

    async def _dataset(self, session, dataset_uid, checkpoint):
        found = await rows(session,
            "SELECT d.dataset_uid,d.source_uid,d.contract_uid,d.version_uid,d.catalog_revision,"
            "d.snapshot_uid,d.snapshot_manifest_hash,d.manifest_hash,d.status,"
            "CASE WHEN DATALENGTH(d.dataset_bytes)<=1048576 THEN d.dataset_bytes END AS dataset_bytes,"
            "DATALENGTH(d.dataset_bytes) AS dataset_bytes_length "
            "FROM ontology_i2.Dataset d JOIN ontology_i2.DatasetState s ON s.dataset_uid=d.dataset_uid "
            "JOIN ontology_i2.RecordContract c ON c.contract_uid=d.contract_uid "
            "AND c.source_uid=d.source_uid AND c.version_uid=d.version_uid "
            "AND c.catalog_revision=d.catalog_revision "
            "WHERE d.dataset_uid=? AND s.revision=(SELECT MAX(s2.revision) "
            "FROM ontology_i2.DatasetState s2 WHERE s2.dataset_uid=d.dataset_uid AND s2.change_seq<=?) "
            "AND s.status='sealed' AND d.status='sealed' "
            "AND ((d.release_uid=c.release_uid) OR (d.release_uid IS NULL AND c.release_uid IS NULL)) "
            "AND EXISTS(SELECT 1 FROM ontology_i2.DatasetState current_state "
            "WHERE current_state.dataset_uid=d.dataset_uid AND current_state.status='sealed' "
            "AND current_state.revision=(SELECT MAX(cs.revision) FROM ontology_i2.DatasetState cs "
            "WHERE cs.dataset_uid=d.dataset_uid))", (dataset_uid, checkpoint))
        require(len(found) == 1, "resource-unavailable", 404)
        row = found[0]
        value = decode(_bytes(row, "dataset_bytes"))
        require(value["dataset_uid"] == dataset_uid and value["source_uid"] == row["source_uid"]
                and value["contract_uid"] == row["contract_uid"]
                and value["version_uid"] == row["version_uid"]
                and value["catalog_revision"] == row["catalog_revision"]
                and value["snapshot_uid"] == row["snapshot_uid"]
                and value["snapshot_manifest_hash"] == row["snapshot_manifest_hash"]
                and digest("dataset-manifest", value) == row["manifest_hash"],
                "integrity-mismatch", 503)
        snapshots = await rows(session,
            "SELECT CASE WHEN DATALENGTH(snapshot_bytes)<=1048576 THEN snapshot_bytes END AS snapshot_bytes "
            "FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=? AND source_uid=? AND manifest_hash=?",
            (row["snapshot_uid"], row["source_uid"], row["snapshot_manifest_hash"]))
        require(len(snapshots) == 1 and type(snapshots[0]["snapshot_bytes"]) is bytes
                and digest("source-manifest", decode(snapshots[0]["snapshot_bytes"]))
                == row["snapshot_manifest_hash"], "integrity-mismatch", 503)
        members = await rows(session,
            "SELECT d.record_uid,d.selected_revision AS revision,m.segment_no,"
            "r.key_hash AS identity_hash,v.content_hash "
            "FROM ontology_i2.DatasetRecord d JOIN ontology_i2.DatasetMember m "
            "ON m.dataset_uid=d.dataset_uid AND m.record_uid=d.record_uid AND m.revision=d.selected_revision "
            "JOIN ontology_i2.ManagedRecord r ON r.record_uid=d.record_uid "
            "JOIN ontology_i2.RecordRevision v ON v.record_uid=d.record_uid AND v.revision=d.selected_revision "
            "WHERE d.dataset_uid=? AND r.source_uid=? AND v.contract_uid=? "
            "AND v.version_uid=? AND v.catalog_revision=? "
            "ORDER BY CONVERT(char(36),d.record_uid) COLLATE Latin1_General_100_BIN2,m.segment_no",
            (dataset_uid, row["source_uid"], row["contract_uid"], row["version_uid"], row["catalog_revision"]),
            maximum=10001, capacity=4194304)
        require(members == value["members"] and len({m["record_uid"] for m in members}) == len(members),
                "dataset-membership-mismatch", 503)
        return {**value, **row}

    async def catalog(self, session, target):
        if self._selection is None:
            await self.selection(session, target, None)
        revision = target.get("revision")
        found = await rows(session,
            "SELECT v.version_uid,c.catalog_id,v.catalog_version,r.revision,r.state,r.document_hash,"
            "r.source_manifest_hash,r.mapping_hash,"
            "CASE WHEN DATALENGTH(r.document_bytes)<=1048576 THEN r.document_bytes END AS document_bytes,"
            "DATALENGTH(r.document_bytes) AS document_bytes_length "
            "FROM ontology_i2.Catalog c JOIN ontology_i2.CatalogVersion v ON v.catalog_uid=c.catalog_uid "
            "JOIN ontology_i2.CatalogRevision r ON r.version_uid=v.version_uid "
            "WHERE c.catalog_id=? AND v.catalog_version=? "
            "AND r.revision=COALESCE(?,v.head_revision) AND r.change_seq<=?",
            (target["catalog_id"], target["catalog_version"], revision, self.stamp().checkpoint))
        require(len(found) == 1, "resource-unavailable", 404)
        row = found[0]
        raw = _bytes(row, "document_bytes")
        require(hashlib.sha256(raw).hexdigest() == row["document_hash"], "integrity-mismatch", 503)
        catalog = decode(raw)
        try:
            validate_catalog(catalog)
        except (ValueError, KeyError, TypeError):
            raise ManagedError("retained-catalog-invalid", 503) from None
        require(catalog["catalog_id"] == target["catalog_id"]
                and catalog["catalog_version"] == target["catalog_version"],
                "integrity-mismatch", 503)
        datasets = await rows(session,
            "SELECT d.dataset_uid FROM ontology_i2.Dataset d "
            "WHERE d.version_uid=? AND d.catalog_revision=? AND d.status='sealed' "
            "ORDER BY CONVERT(char(36),d.dataset_uid) COLLATE Latin1_General_100_BIN2",
            (row["version_uid"], row["revision"]), maximum=101, capacity=16384)
        require(len(datasets) <= 100, "capacity-exceeded", 503)
        summaries, coverage = [], []
        for item in datasets:
            retained = await self._dataset(session, item["dataset_uid"], self.stamp().checkpoint)
            context, reconciliation = await self.disclosure.project(
                dataset_uid=item["dataset_uid"], retained=retained, selection=self.stamp(),
            )
            summaries.append(DatasetSummary(
                dataset_uid=item["dataset_uid"], source_uid=retained["source_uid"],
                catalog_revision=retained["catalog_revision"], contract_uid=retained["contract_uid"],
                snapshot_uid=retained["snapshot_uid"],
                snapshot_manifest_hash=retained["snapshot_manifest_hash"],
                manifest_hash=retained["manifest_hash"], history=retained["history"],
                catalog_id=target["catalog_id"], catalog_version=target["catalog_version"],
                mapping_hash=retained["mapping_hash"],
                context=context, reconciliation=reconciliation,
            ))
            for entry in retained["coverage"]:
                if entry not in coverage:
                    coverage.append(entry)
        # An unpopulated draft still retains blocked coverage in its immutable
        # source-wide contracts; absence of datasets is not "both sources done".
        contracts = await rows(session,
            "SELECT CASE WHEN DATALENGTH(contract_bytes)<=1048576 THEN contract_bytes END AS contract_bytes,"
            "DATALENGTH(contract_bytes) AS contract_bytes_length FROM ontology_i2.RecordContract "
            "WHERE version_uid=? AND catalog_revision=?",
            (row["version_uid"], row["revision"]), maximum=64, capacity=8388608)
        for item in contracts:
            contract = decode(_bytes(item, "contract_bytes"))
            for entry in contract["source_manifest"]["coverage"]:
                if entry not in coverage:
                    coverage.append(entry)
        return CatalogRecord(
            catalog_id=row["catalog_id"], catalog_version=row["catalog_version"],
            revision=row["revision"], state=row["state"], document_hash=row["document_hash"],
            source_manifest_hash=row["source_manifest_hash"], mapping_hash=row["mapping_hash"],
            catalog=catalog, datasets=summaries, coverage=coverage, stamp=self.stamp(),
        )

    async def versions(self, session, target, after, limit):
        return await rows(session,
            "SELECT TOP (?) v.catalog_version FROM ontology_i2.CatalogVersion v "
            "JOIN ontology_i2.Catalog c ON c.catalog_uid=v.catalog_uid "
            "CROSS APPLY (SELECT TOP(1) r.revision FROM ontology_i2.CatalogRevision r "
            "WHERE r.version_uid=v.version_uid AND r.change_seq<=? ORDER BY r.revision DESC) at_checkpoint "
            "WHERE c.catalog_id=? AND (? IS NULL OR v.catalog_version>?) "
            "ORDER BY v.catalog_version COLLATE Latin1_General_100_BIN2",
            (limit, self.stamp().checkpoint, target["catalog_id"], after, after),
            maximum=limit, capacity=32768)

    async def descriptors(self, session, target, after, limit):
        dataset = await self._dataset(session, target["dataset_uid"], self.stamp().checkpoint)
        scoped = await rows(session,
            "SELECT c.catalog_id,v.catalog_version FROM ontology_i2.CatalogVersion v "
            "JOIN ontology_i2.Catalog c ON c.catalog_uid=v.catalog_uid WHERE v.version_uid=?",
            (dataset["version_uid"],))
        require(len(scoped) == 1 and scoped[0]["catalog_id"] == target["catalog_id"]
                and scoped[0]["catalog_version"] == target["catalog_version"],
                "resource-unavailable", 404)
        return await rows(session,
            "SELECT TOP (?) m.record_uid,m.source_uid,m.record_kind,m.definition_uid,m.evidence_kind "
            "FROM ontology_i2.DatasetRecord d JOIN ontology_i2.ManagedRecord m ON m.record_uid=d.record_uid "
            "LEFT JOIN ontology_i2.DefinitionIdentity i ON i.definition_uid=m.definition_uid "
            "WHERE d.dataset_uid=? AND (? IS NULL OR m.record_kind=?) "
            "AND (? IS NULL OR i.definition_id=?) "
            "AND (? IS NULL OR CONVERT(char(36),m.record_uid) COLLATE Latin1_General_100_BIN2>?) "
            "ORDER BY CONVERT(char(36),m.record_uid) COLLATE Latin1_General_100_BIN2",
            (limit, target["dataset_uid"], target.get("kind"), target.get("kind"),
             target.get("definition_id"), target.get("definition_id"), after, after),
            maximum=limit, capacity=131072)

    async def records(self, session, target, record_uids):
        results = []
        await self._dataset(session, target["dataset_uid"], self.stamp().checkpoint)
        for uid in record_uids:
            found = await rows(session,
                "SELECT m.source_uid,m.record_kind,m.definition_uid,m.evidence_kind,m.key_hash,"
                "CASE WHEN DATALENGTH(m.identity_bytes)<=1048576 THEN m.identity_bytes END AS identity_bytes,"
                "DATALENGTH(m.identity_bytes) AS identity_bytes_length,"
                "r.revision,r.contract_uid,r.catalog_revision,r.content_hash,r.change_seq,"
                "CASE WHEN DATALENGTH(r.record_bytes)<=1048576 THEN r.record_bytes END AS record_bytes,"
                "DATALENGTH(r.record_bytes) AS record_bytes_length "
                "FROM ontology_i2.DatasetRecord d JOIN ontology_i2.ManagedRecord m ON m.record_uid=d.record_uid "
                "JOIN ontology_i2.RecordRevision r ON r.record_uid=m.record_uid "
                "JOIN ontology_i2.RecordContract c ON c.contract_uid=r.contract_uid "
                "WHERE d.dataset_uid=? AND m.record_uid=? AND r.revision=COALESCE(?,d.selected_revision) "
                "AND r.revision<=d.selected_revision AND r.change_seq<=? AND c.source_uid=m.source_uid "
                "AND r.catalog_revision=c.catalog_revision AND r.version_uid=c.version_uid "
                "AND ((r.release_uid=c.release_uid) OR (r.release_uid IS NULL AND c.release_uid IS NULL))",
                (target["dataset_uid"], uid, target.get("revision"), self.stamp().checkpoint))
            require(len(found) == 1, "resource-unavailable", 404)
            row = found[0]
            identity = decode(_bytes(row, "identity_bytes"))
            payload = decode(_bytes(row, "record_bytes"))
            require(digest("identity", identity) == row["key_hash"]
                    and digest("record-content", payload) == row["content_hash"]
                    and identity["source_uid"] == row["source_uid"]
                    and identity["kind"] == row["record_kind"]
                    and identity["definition_uid"] == row["definition_uid"]
                    and identity["evidence_kind"] == row["evidence_kind"],
                    "integrity-mismatch", 503)
            require(payload["contract_uid"] == row["contract_uid"]
                    and payload["catalog_revision"] == row["catalog_revision"]
                    and payload["state"] == "present", "integrity-mismatch", 503)
            anchored = await rows(session,
                "SELECT after_hash FROM ontology_i2.AuditTarget "
                "WHERE change_seq=? AND target_kind='record' AND target_uid=?",
                (row["change_seq"], uid))
            require(len(anchored) == 1 and anchored[0]["after_hash"] == row["content_hash"],
                    "integrity-mismatch", 503)
            segments = await rows(session,
                "SELECT segment_no,snapshot_uid,calculation_uid,"
                "CASE WHEN DATALENGTH(segment_bytes)<=1048576 THEN segment_bytes END AS segment_bytes "
                "FROM ontology_i2.RecordSegment WHERE record_uid=? AND revision=? ORDER BY segment_no",
                (uid, row["revision"]), maximum=33, capacity=1048576)
            require(len(segments) == 1 and segments[0]["segment_no"] == 1
                    and segments[0]["snapshot_uid"] == payload["snapshot_uid"]
                    and segments[0]["calculation_uid"] is None
                    and type(segments[0]["segment_bytes"]) is bytes,
                    "integrity-mismatch", 503)
            segment = decode(segments[0]["segment_bytes"])
            require(segment == {
                "snapshot_uid": payload["snapshot_uid"], "source_record": payload["source_record"],
                "validity": {"known": False}, "calculation_uid": None,
            }, "integrity-mismatch", 503)
            for value in payload["properties"].values():
                validate_typed(value)
            endpoints = await rows(session,
                "SELECT direction,entity_record_uid FROM ontology_i2.RelationshipEndpoint "
                "WHERE record_uid=? AND revision=? AND segment_no=1",
                (uid, row["revision"]), maximum=2, capacity=4096)
            inputs = await rows(session,
                "SELECT input_record_uid AS record_uid,input_revision AS revision,"
                "input_segment_no AS segment_no,role FROM ontology_i2.EvidenceLink "
                "WHERE record_uid=? AND revision=? AND segment_no=1 ORDER BY ordinal",
                (uid, row["revision"]), maximum=200, capacity=65536)
            endpoint_map = {e["direction"]: e["entity_record_uid"] for e in endpoints}
            require(endpoint_map == payload["endpoints"] and inputs == payload["inputs"],
                    "integrity-mismatch", 503)
            history = await self._history_status(session, "record", uid)
            results.append(RecordView(
                record_uid=uid, revision=row["revision"], dataset_uid=target["dataset_uid"],
                contract_uid=row["contract_uid"], catalog_revision=row["catalog_revision"],
                identity=RecordIdentity.model_validate(identity), payload=payload,
                content_hash=row["content_hash"], endpoints=endpoint_map, inputs=inputs, history=history,
            ))
        return results

    async def _history_status(self, session, kind, uid):
        found = await rows(session,
            "SELECT completeness,CASE WHEN DATALENGTH(gaps_bytes)<=1048576 THEN gaps_bytes END AS gaps_bytes,"
            "DATALENGTH(gaps_bytes) AS gaps_bytes_length FROM ontology_i2.HistoryStatus "
            "WHERE scope_kind=? AND scope_uid=?", (kind, uid))
        require(len(found) == 1, "history-unavailable", 503)
        return {"status": found[0]["completeness"], "gaps": decode(_bytes(found[0], "gaps_bytes"))}

    async def history(self, session, target, after, limit):
        if "record_uid" in target:
            result = await rows(session,
                "SELECT TOP (?) r.revision,c.recorded_at,r.content_hash,'source-import' AS action,c.actor_ref "
                "FROM ontology_i2.RecordRevision r JOIN ontology_i2.ChangeSet c ON c.change_seq=r.change_seq "
                "JOIN ontology_i2.DatasetRecord d ON d.record_uid=r.record_uid "
                "WHERE d.dataset_uid=? AND r.record_uid=? AND r.revision<=d.selected_revision "
                "AND r.revision>? AND r.change_seq<=? ORDER BY r.revision",
                (limit, target["dataset_uid"], target["record_uid"], after, self.stamp().checkpoint),
                maximum=limit, capacity=65536)
        else:
            result = await rows(session,
                "SELECT TOP (?) r.revision,c.recorded_at,r.document_hash AS content_hash,"
                "'catalog-draft' AS action,c.actor_ref "
                "FROM ontology_i2.CatalogRevision r JOIN ontology_i2.ChangeSet c ON c.change_seq=r.change_seq "
                "JOIN ontology_i2.CatalogVersion v ON v.version_uid=r.version_uid "
                "JOIN ontology_i2.Catalog cat ON cat.catalog_uid=v.catalog_uid "
                "WHERE cat.catalog_id=? AND v.catalog_version=? AND r.revision>? AND r.change_seq<=? "
                "ORDER BY r.revision", (limit, target["catalog_id"], target["catalog_version"],
                                       after, self.stamp().checkpoint),
                maximum=limit, capacity=65536)
        return [RevisionSummary.model_validate(r) for r in result]
