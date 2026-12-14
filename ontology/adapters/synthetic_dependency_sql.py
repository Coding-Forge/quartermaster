"""Driver-free, request-local I4 SELECT reader over actual I2 projections.

No imports from delegated_sql, identity, network, fixtures or SQL mutation code.
Binary JSON is I1's ASCII-escaped UTF-8: CONVERT(varchar(max), bytes), NOT an
nvarchar reinterpretation of UTF-8 as UTF-16. Paths/objects/columns below are
module-owned constants. A single bound JSON array carries trusted program scope.
These statements are mock contracts, not qualified target SQL/locking claims.
"""

from contextlib import contextmanager
from dataclasses import dataclass
import json
from typing import Callable

from adapters.sql_profile import GovernmentDatabaseProfile, SqlSession, SyntheticSqlClient, begin
from dependency_resolution import (
    EVIDENCE_COLUMNS, MAX_ROWS, DependencyRegistration, EvidenceBatch,
    MetadataResolutionProof, SelectedGroupResolutionProof, StoredProjection,
    HistoricalGroupProof, HistoryTarget, RetainedHistoryProof,
    document, one, projection, supplier_identifier, strict_equal,
)
from operational_history import HistoryState, HistoryGap, _counter
from operational_records import MAX_BYTES, OperationalError, canonical_bytes, require


# All queries are SELECT-only. The injected session establishes SERIALIZABLE.
CONTROL_SQL = (
    "SELECT store_generation,last_change,physical_schema_version,format_id,restore_mode "
    "FROM ontology_i2.StoreState WITH (HOLDLOCK) WHERE singleton=1"
)
FORMAT_SQL = "SELECT format_bytes,format_hash FROM ontology_i2.FormatRegistry WHERE format_id=?"
RELEASE_SQL = (
    "SELECT version_uid,published_revision,canonical_bytes,release_hash,hash_domain,approval_origin "
    "FROM ontology_i2.Release WHERE release_uid=?"
)
CATALOG_SQL = (
    "SELECT v.head_revision,r.state,r.document_bytes,r.document_hash "
    "FROM ontology_i2.CatalogVersion v JOIN ontology_i2.CatalogRevision r "
    "ON r.version_uid=v.version_uid AND r.revision=v.head_revision WHERE v.version_uid=?"
)
CATALOG_MAX_SQL = "SELECT MAX(revision) FROM ontology_i2.CatalogRevision WHERE version_uid=?"
PUBLISHED_SQL = (
    "SELECT state,document_bytes,document_hash FROM ontology_i2.CatalogRevision "
    "WHERE version_uid=? AND revision=?"
)
SOURCE_SQL = (
    "SELECT tenant_uid,workspace_uid,source_id,source_bytes FROM ontology_i2.SourceIdentity "
    "WHERE source_uid=?"
)
DECLARATION_SQL = (
    "SELECT declaration_bytes FROM ontology_i2.ReleaseSource WHERE release_uid=? AND source_uid=?"
)
CONTRACTS_SQL = (
    "SELECT contract_uid,release_uid,source_uid,contract_bytes FROM ontology_i2.RecordContract "
    "WHERE release_uid=? AND source_uid=?"
)
ASSIGNMENT_SQL = (
    "SELECT u.head_revision,a.release_uid,a.release_hash,a.action FROM ontology_i2.UseCase u "
    "JOIN ontology_i2.AssignmentRevision a ON a.use_case_uid=u.use_case_uid "
    "AND a.revision=u.head_revision WHERE u.use_case_uid=?"
)
ASSIGNMENT_MAX_SQL = "SELECT MAX(revision) FROM ontology_i2.AssignmentRevision WHERE use_case_uid=?"
BINDING_SQL = (
    "SELECT b.head_revision,v.use_case_uid,v.assignment_revision,v.source_uid,v.release_uid,"
    "v.dataset_uid,v.dataset_manifest_hash,v.snapshot_uid,v.snapshot_manifest_hash,v.action "
    "FROM ontology_i2.ExecutionBinding b JOIN ontology_i2.BindingRevision v "
    "ON v.binding_uid=b.binding_uid AND v.revision=b.head_revision "
    "WHERE b.binding_uid=? AND b.use_case_uid=? AND b.source_uid=?"
)
BINDING_MAX_SQL = "SELECT MAX(revision) FROM ontology_i2.BindingRevision WHERE binding_uid=?"
SNAPSHOT_SQL = (
    "SELECT source_uid,manifest_hash,snapshot_bytes FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=?"
)
DATASET_SQL = (
    "SELECT release_uid,source_uid,snapshot_uid,manifest_hash,dataset_bytes,status "
    "FROM ontology_i2.Dataset WHERE dataset_uid=?"
)
DATASET_STATE_SQL = (
    "SELECT TOP (1) revision,change_seq,status FROM ontology_i2.DatasetState "
    "WHERE dataset_uid=? ORDER BY revision DESC"
)
INGESTS_SQL = (
    "SELECT ingest_uid,snapshot_uid,provenance_bytes,origin FROM ontology_i2.IngestRun "
    "WHERE snapshot_uid=?"
)
CALCULATIONS_SQL = (
    "SELECT calculation_uid,dataset_uid,ingest_uid,provenance_bytes FROM ontology_i2.CalculationRun "
    "WHERE dataset_uid=?"
)
MEMBERS_SQL = (
    "SELECT record_uid,revision,segment_no FROM ontology_i2.DatasetMember "
    "WHERE dataset_uid=? ORDER BY record_uid,revision,segment_no"
)
SELECTED_SQL = (
    "SELECT record_uid,selected_revision FROM ontology_i2.DatasetRecord "
    "WHERE dataset_uid=? ORDER BY record_uid"
)
HISTORY_STATUS_SQL = (
    "SELECT completeness,gaps_bytes FROM ontology_i2.HistoryStatus WHERE group_uid=?"
)

# No group cache or payload query is used in metadata resolution. At execution,
# gate the WHOLE envelope, including every timeline, before returning its bytes.
# This deliberately refuses other suppliers and mixed/unknown program closures,
# rather than fetching their payloads and filtering them in Python.
GROUP_SQL = """
WITH protected AS (
 SELECT * FROM OPENJSON(?) WITH (
  role_id varchar(128) '$.role_id', kind varchar(16) '$.kind',
  definition_uid uniqueidentifier '$.definition_uid',
  evidence_kind varchar(128) '$.evidence_kind', contract_uid uniqueidentifier '$.contract_uid'
 )
), requested AS (
 SELECT CAST(? AS uniqueidentifier) group_uid,CAST(? AS bigint) change_seq,
 CAST(? AS uniqueidentifier) dataset_uid,CAST(? AS varchar(64)) dataset_manifest_hash,
 CAST(? AS uniqueidentifier) snapshot_uid,CAST(? AS varchar(64)) snapshot_manifest_hash,
 CAST(? AS uniqueidentifier) source_uid,CAST(? AS uniqueidentifier) release_uid,
 CAST(? AS varchar(64)) release_hash,CAST(? AS varchar(128)) supplier_id,
 CAST(? AS varchar(10)) as_of_date,CAST(? AS nvarchar(max)) programs,
 CAST(? AS varbinary(max)) source_identity
)
SELECT TOP (2) h.group_uid,h.change_seq,h.format_id,h.group_bytes
FROM ontology_i2.GroupHistory h CROSS JOIN requested q
JOIN ontology_i2.Dataset d ON d.dataset_uid=q.dataset_uid
WHERE h.group_uid=q.group_uid AND h.change_seq=q.change_seq
AND DATALENGTH(h.group_bytes)<=1048576 AND d.status='sealed'
AND (SELECT TOP (1) status FROM ontology_i2.DatasetState
     WHERE dataset_uid=d.dataset_uid ORDER BY revision DESC)='sealed'
AND d.source_uid=q.source_uid AND d.release_uid=q.release_uid
AND d.manifest_hash=q.dataset_manifest_hash AND d.snapshot_uid=q.snapshot_uid
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.dataset.dataset_uid')=CONVERT(varchar(36),q.dataset_uid)
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.dataset.manifest_hash')=q.dataset_manifest_hash
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.snapshot.snapshot_uid')=CONVERT(varchar(36),q.snapshot_uid)
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.snapshot.manifest_hash')=q.snapshot_manifest_hash
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.snapshot.as_of_date')=q.as_of_date
AND CONVERT(varbinary(max),CONVERT(varchar(max),
 JSON_QUERY(CONVERT(varchar(max),h.group_bytes),'$.source')))=q.source_identity
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.release.release_uid')=CONVERT(varchar(36),q.release_uid)
AND JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.release.release_hash')=q.release_hash
AND (SELECT COUNT(*) FROM OPENJSON(CONVERT(varchar(max),h.group_bytes)))=11
AND NOT EXISTS (SELECT 1 FROM OPENJSON(CONVERT(varchar(max),h.group_bytes))
 WHERE [key] NOT IN ('schema_version','mode','group_uid','release','source','snapshot',
                    'dataset','provenance','contracts','records','change'))
AND (SELECT COUNT(*) FROM ontology_i2.DatasetRecord WHERE dataset_uid=q.dataset_uid)=6
AND (SELECT COUNT(*) FROM OPENJSON(CONVERT(varchar(max),h.group_bytes),'$.records'))=6
AND (SELECT COUNT(DISTINCT JSON_VALUE(value,'$.record_uid'))
     FROM OPENJSON(CONVERT(varchar(max),h.group_bytes),'$.records'))=6
AND (SELECT COUNT(DISTINCT p.role_id) FROM ontology_i2.DatasetRecord dr
 JOIN ontology_i2.ManagedRecord m ON m.record_uid=dr.record_uid
 JOIN protected p ON p.kind=m.record_kind
  AND (p.definition_uid=m.definition_uid OR p.definition_uid IS NULL AND m.definition_uid IS NULL)
  AND (p.evidence_kind=m.evidence_kind OR p.evidence_kind IS NULL AND m.evidence_kind IS NULL)
 WHERE dr.dataset_uid=q.dataset_uid AND m.source_uid=q.source_uid)=6
AND NOT EXISTS (
 SELECT 1 FROM OPENJSON(CONVERT(varchar(max),h.group_bytes),'$.records') r
 WHERE r.type<>5 OR NOT EXISTS (
  SELECT 1 FROM ontology_i2.DatasetRecord dr
  JOIN ontology_i2.ManagedRecord m ON m.record_uid=dr.record_uid
  JOIN ontology_i2.RecordRevision rr ON rr.record_uid=dr.record_uid AND rr.revision=dr.selected_revision
  JOIN protected p ON p.kind=m.record_kind AND p.contract_uid=rr.contract_uid
   AND (p.definition_uid=m.definition_uid OR p.definition_uid IS NULL AND m.definition_uid IS NULL)
   AND (p.evidence_kind=m.evidence_kind OR p.evidence_kind IS NULL AND m.evidence_kind IS NULL)
  WHERE dr.dataset_uid=q.dataset_uid AND m.source_uid=q.source_uid AND rr.release_uid=q.release_uid
  AND DATALENGTH(m.identity_bytes)<=1048576
  AND CONVERT(varchar(36),m.record_uid)=JSON_VALUE(r.value,'$.record_uid')
  AND dr.selected_revision=TRY_CONVERT(bigint,JSON_VALUE(r.value,'$.revision'))
  AND rr.record_bytes=CONVERT(varbinary(max),CONVERT(varchar(max),r.value))
  AND JSON_VALUE(r.value,'$.kind')=m.record_kind
  AND COALESCE(JSON_VALUE(r.value,'$.definition_id'),'')=CASE WHEN p.role_id='direct-dependency' THEN '' ELSE p.role_id END
  AND COALESCE(JSON_VALUE(r.value,'$.definition_uid'),'')=COALESCE(CONVERT(varchar(36),m.definition_uid),'')
  AND COALESCE(JSON_VALUE(r.value,'$.evidence_kind'),'')=COALESCE(m.evidence_kind,'')
  AND JSON_VALUE(r.value,'$.key_hash')=m.key_hash
  AND JSON_VALUE(CONVERT(varchar(max),m.identity_bytes),'$.kind')=m.record_kind
  AND COALESCE(JSON_VALUE(CONVERT(varchar(max),m.identity_bytes),'$.definition_id'),'')
      =CASE WHEN p.role_id='direct-dependency' THEN '' ELSE p.role_id END
  AND COALESCE(JSON_VALUE(CONVERT(varchar(max),m.identity_bytes),'$.definition_uid'),'')
      =COALESCE(CONVERT(varchar(36),m.definition_uid),'')
  AND COALESCE(JSON_VALUE(CONVERT(varchar(max),m.identity_bytes),'$.evidence_kind'),'')=COALESCE(m.evidence_kind,'')
  AND CONVERT(varbinary(max),CONVERT(varchar(max),JSON_QUERY(CONVERT(varchar(max),m.identity_bytes),'$.source')))=q.source_identity
  AND CONVERT(varbinary(max),CONVERT(varchar(max),JSON_QUERY(CONVERT(varchar(max),m.identity_bytes),'$.key')))
      =CONVERT(varbinary(max),CONVERT(varchar(max),JSON_QUERY(r.value,'$.key')))
  AND m.identity_bytes=CONVERT(varbinary(max),CONVERT(varchar(max),CONCAT(
      '{"definition_id":',CASE WHEN p.role_id='direct-dependency' THEN 'null' ELSE CONCAT('"',p.role_id,'"') END,
      ',"definition_uid":',CASE WHEN p.definition_uid IS NULL THEN 'null' ELSE CONCAT('"',CONVERT(varchar(36),p.definition_uid),'"') END,
      ',"evidence_kind":',CASE WHEN p.evidence_kind IS NULL THEN 'null' ELSE CONCAT('"',p.evidence_kind,'"') END,
      ',"key":',JSON_QUERY(r.value,'$.key'),',"kind":"',p.kind,
      '","source":',CONVERT(varchar(max),q.source_identity),'}')))
  AND (SELECT COUNT(*) FROM OPENJSON(r.value,'$.segments')) BETWEEN 1 AND 32
  AND (SELECT COUNT(*) FROM OPENJSON(r.value,'$.segments'))=
      (SELECT COUNT(*) FROM ontology_i2.RecordSegment WHERE record_uid=m.record_uid AND revision=rr.revision)
  AND (SELECT COUNT(*) FROM OPENJSON(r.value,'$.segments'))=
      (SELECT COUNT(*) FROM ontology_i2.DatasetMember WHERE dataset_uid=q.dataset_uid AND record_uid=m.record_uid AND revision=rr.revision)
  AND NOT EXISTS (
   SELECT 1 FROM OPENJSON(r.value,'$.segments') s
   WHERE s.type<>5 OR NOT EXISTS (
    SELECT 1 FROM ontology_i2.RecordSegment rs
    JOIN ontology_i2.DatasetMember dm ON dm.dataset_uid=q.dataset_uid
     AND dm.record_uid=rs.record_uid AND dm.revision=rs.revision AND dm.segment_no=rs.segment_no
    WHERE rs.record_uid=m.record_uid AND rs.revision=rr.revision
     AND rs.segment_no=TRY_CONVERT(int,JSON_VALUE(s.value,'$.segment_no'))
     AND rs.snapshot_uid=q.snapshot_uid
     AND rs.segment_bytes=CONVERT(varbinary(max),CONVERT(varchar(max),s.value))
   )
   OR (p.role_id IN ('program','direct-dependency') AND NOT EXISTS (
      SELECT 1 FROM OPENJSON(q.programs) scope WHERE scope.type=1
      AND scope.value=JSON_VALUE(s.value,'$.payload."program-id"')))
   OR (p.role_id IN ('supplier','direct-dependency') AND (
      JSON_VALUE(s.value,'$.payload."supplier-id"') IS NULL
      OR JSON_VALUE(s.value,'$.payload."supplier-id"')<>q.supplier_id))
   OR (p.role_id='direct-dependency' AND (
      JSON_VALUE(s.value,'$.payload."as-of-date"') IS NULL
      OR JSON_VALUE(s.value,'$.payload."as-of-date"')<>q.as_of_date))
  )
 )
)
AND NOT EXISTS (
 SELECT 1 FROM ontology_i2.EvidenceLink l
 JOIN ontology_i2.DatasetMember owner ON owner.dataset_uid=q.dataset_uid
  AND owner.record_uid=l.record_uid AND owner.revision=l.revision AND owner.segment_no=l.segment_no
 WHERE NOT EXISTS (SELECT 1 FROM ontology_i2.DatasetMember i WHERE i.dataset_uid=q.dataset_uid
  AND i.record_uid=l.input_record_uid AND i.revision=l.input_revision AND i.segment_no=l.input_segment_no)
)
AND NOT EXISTS (
 SELECT 1 FROM ontology_i2.RelationshipEndpoint e
 JOIN ontology_i2.DatasetMember owner ON owner.dataset_uid=q.dataset_uid
  AND owner.record_uid=e.record_uid AND owner.revision=e.revision AND owner.segment_no=e.segment_no
 WHERE NOT EXISTS (SELECT 1 FROM ontology_i2.DatasetRecord i JOIN ontology_i2.ManagedRecord entity
  ON entity.record_uid=i.record_uid AND entity.record_kind='entity'
  WHERE i.dataset_uid=q.dataset_uid AND i.record_uid=e.entity_record_uid)
)
"""
IDENTITY_SQL = (
    "SELECT source_uid,record_kind,definition_uid,evidence_kind,key_hash,identity_bytes "
    "FROM ontology_i2.ManagedRecord WHERE record_uid=?"
)
RECORD_SQL = (
    "SELECT change_seq,release_uid,contract_uid,prior_revision,correction_of_revision,content_hash,"
    "record_bytes FROM ontology_i2.RecordRevision WHERE record_uid=? AND revision=? AND record_bytes=?"
)
SEGMENTS_SQL = (
    "SELECT segment_no,segment_bytes,snapshot_uid,ingest_uid,calculation_uid "
    "FROM ontology_i2.RecordSegment WHERE record_uid=? AND revision=? "
    "AND NOT EXISTS (SELECT 1 FROM ontology_i2.RecordSegment extra "
    "WHERE extra.record_uid=? AND extra.revision=? "
    "AND NOT EXISTS (SELECT 1 FROM OPENJSON(?) admitted "
    "WHERE admitted.type=1 AND CONVERT(varbinary(max),CONVERT(varchar(max),admitted.value))=extra.segment_bytes)) "
    "ORDER BY segment_no"
)
ENDPOINTS_SQL = (
    "SELECT direction,entity_record_uid FROM ontology_i2.RelationshipEndpoint "
    "WHERE record_uid=? AND revision=? AND segment_no=? ORDER BY direction"
)
LINKS_SQL = (
    "SELECT ordinal,input_record_uid,input_revision,input_segment_no,role "
    "FROM ontology_i2.EvidenceLink WHERE record_uid=? AND revision=? AND segment_no=? ORDER BY ordinal"
)
CHANGE_SQL = (
    "SELECT store_generation,namespace_uid,request_id,change_hash,request_hash,origin,"
    "previous_audit_hash,audit_hash,envelope FROM ontology_i2.ChangeSet WHERE change_seq=? "
    "AND CONVERT(varbinary(max),CONVERT(varchar(max),JSON_QUERY(CONVERT(varchar(max),envelope),'$.group')))=?"
    " AND JSON_VALUE(CONVERT(varchar(max),envelope),'$.selection.namespace_uid')=?"
    " AND JSON_VALUE(CONVERT(varchar(max),envelope),'$.selection.use_case_uid')=?"
    " AND JSON_VALUE(CONVERT(varchar(max),envelope),'$.selection.binding_uid')=?"
    " AND (SELECT COUNT(*) FROM OPENJSON(CONVERT(varchar(max),envelope)))=5"
    " AND NOT EXISTS (SELECT 1 FROM OPENJSON(CONVERT(varchar(max),envelope))"
    " WHERE [key] NOT IN ('domain','group','selection','sql_request_hash','previous_audit_hash'))"
    " AND (SELECT COUNT(*) FROM OPENJSON(CONVERT(varchar(max),envelope),'$.selection'))=7"
    " AND NOT EXISTS (SELECT 1 FROM OPENJSON(CONVERT(varchar(max),envelope),'$.selection')"
    " WHERE [key] NOT IN ('namespace_uid','use_case_uid','binding_uid','expected_catalog_revision',"
    " 'expected_assignment_revision','expected_binding_revision','import_release'))"
)

HISTORY_INVENTORY_SQL = """
SELECT TOP (65) h.change_seq,h.format_id,d.dataset_uid,d.manifest_hash,
 ss.snapshot_uid,ss.manifest_hash,DATALENGTH(h.group_bytes),DATALENGTH(c.envelope),
 CONVERT(bigint,DATALENGTH(d.dataset_bytes))+DATALENGTH(ss.snapshot_bytes)
 +COALESCE(records.bytes,0)+COALESCE(segments.bytes,0)+COALESCE(contracts.bytes,0)
 +COALESCE(ingests.bytes,0)+COALESCE(calculations.bytes,0) AS closure_bytes
FROM ontology_i2.GroupHistory h
JOIN ontology_i2.ChangeSet c ON c.change_seq=h.change_seq
JOIN ontology_i2.Dataset d ON d.dataset_uid=TRY_CONVERT(uniqueidentifier,
 JSON_VALUE(CONVERT(varchar(max),h.group_bytes),'$.dataset.dataset_uid'))
JOIN ontology_i2.SourceSnapshot ss ON ss.snapshot_uid=d.snapshot_uid
OUTER APPLY (
 SELECT SUM(CONVERT(bigint,DATALENGTH(rr.record_bytes))+DATALENGTH(m.identity_bytes)) bytes
 FROM ontology_i2.DatasetRecord dr JOIN ontology_i2.RecordRevision rr
 ON rr.record_uid=dr.record_uid AND rr.revision=dr.selected_revision
 JOIN ontology_i2.ManagedRecord m ON m.record_uid=dr.record_uid WHERE dr.dataset_uid=d.dataset_uid
) records
OUTER APPLY (
 SELECT SUM(CONVERT(bigint,DATALENGTH(rs.segment_bytes))) bytes
 FROM ontology_i2.DatasetRecord dr JOIN ontology_i2.RecordSegment rs
 ON rs.record_uid=dr.record_uid AND rs.revision=dr.selected_revision WHERE dr.dataset_uid=d.dataset_uid
) segments
OUTER APPLY (
 SELECT SUM(CONVERT(bigint,DATALENGTH(contract_bytes))) bytes FROM ontology_i2.RecordContract
 WHERE release_uid=? AND source_uid=?
) contracts
OUTER APPLY (
 SELECT SUM(CONVERT(bigint,DATALENGTH(provenance_bytes))) bytes FROM ontology_i2.IngestRun
 WHERE snapshot_uid=ss.snapshot_uid
) ingests
OUTER APPLY (
 SELECT SUM(CONVERT(bigint,DATALENGTH(provenance_bytes))) bytes FROM ontology_i2.CalculationRun
 WHERE dataset_uid=d.dataset_uid
) calculations
WHERE h.group_uid=? AND h.change_seq<=?
ORDER BY h.change_seq
"""
HISTORICAL_BINDING_SQL = (
    "SELECT revision,change_seq,use_case_uid,assignment_revision,source_uid,release_uid,"
    "dataset_uid,dataset_manifest_hash,snapshot_uid,snapshot_manifest_hash,action,prior_revision "
    "FROM ontology_i2.BindingRevision WHERE binding_uid=? AND change_seq=?"
)
HISTORICAL_ASSIGNMENT_SQL = (
    "SELECT revision,change_seq,release_uid,release_hash,action,prior_revision "
    "FROM ontology_i2.AssignmentRevision WHERE use_case_uid=? AND revision=?"
)

# A fixed logical 16-column projection: 13 facts plus exact stored identity.
# No SQL aliases or JSON paths come from catalog/request text. Full proof checks
# the original JSON types; these CASE/TRY_CONVERT expressions are SQL projection,
# never request-side coercion or a substitute for that full proof.
EVIDENCE_SQL = """
SELECT TOP (201)
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."supplier-id"') AS SupplierId,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."part-number"') AS PartNumber,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."program-id"') AS ProgramId,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."bom-id"') AS BOMId,
 TRY_CONVERT(bigint,JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."bom-quantity"')) AS BOMQuantity,
 CASE JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."sole-source"')
  WHEN 'true' THEN CAST(1 AS bit) WHEN 'false' THEN CAST(0 AS bit) END AS SoleSource,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."as-of-date"') AS AsOfDate,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."dataset-version"') AS DatasetVersion,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."calculation-version"') AS CalculationVersion,
 CASE JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."is-synthetic"')
  WHEN 'true' THEN CAST(1 AS bit) WHEN 'false' THEN CAST(0 AS bit) END AS IsSynthetic,
 CASE JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."schedule-impact-calculated"')
  WHEN 'true' THEN CAST(1 AS bit) WHEN 'false' THEN CAST(0 AS bit) END AS ScheduleImpactCalculated,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."object-schema"') AS ObjectSchema,
 JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."object-name"') AS ObjectName,
 s.record_uid AS record_uid,s.revision AS record_revision,s.segment_no AS segment_no
FROM ontology_i2.DatasetMember dm
JOIN ontology_i2.DatasetRecord dr ON dr.dataset_uid=dm.dataset_uid
 AND dr.record_uid=dm.record_uid AND dr.selected_revision=dm.revision
JOIN ontology_i2.ManagedRecord m ON m.record_uid=dm.record_uid
JOIN ontology_i2.RecordSegment s ON s.record_uid=dm.record_uid
 AND s.revision=dm.revision AND s.segment_no=dm.segment_no
WHERE dm.dataset_uid=? AND m.source_uid=? AND m.record_kind='evidence'
AND m.evidence_kind='direct-dependency' AND s.snapshot_uid=?
AND s.record_uid=? AND s.revision=? AND s.segment_no=?
AND JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."supplier-id"')=?
AND JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."as-of-date"')=?
AND JSON_VALUE(CONVERT(varchar(max),s.segment_bytes),'$.payload."program-id"')
 IN (SELECT value FROM OPENJSON(?) WHERE type=1)
ORDER BY s.record_uid,s.revision,s.segment_no
"""


@dataclass(slots=True, repr=False)
class DependencySqlScope:
    registration: DependencyRegistration
    admission: object
    guard: Callable[[], None]
    session: SqlSession
    closed: bool = False
    remaining_payload_bytes: int | None = None
    history: RetainedHistoryProof | None = None


class SyntheticDependencySqlReader:
    def __init__(
        self, *, client: SyntheticSqlClient, profile: GovernmentDatabaseProfile,
        allowlist: frozenset[tuple[str, str]],
    ):
        # Construction never probes a profile/client. Enabled service validates
        # protected configuration before opening an explicit request scope.
        self.client, self.profile, self.allowlist = client, profile, allowlist

    @contextmanager
    def open(self, *, registration, admission, guard):
        guard()
        session = begin(self.client, self.profile, self.allowlist)
        scope = DependencySqlScope(registration, admission, guard, session)
        try:
            guard()
            yield scope
        finally:
            failed = False
            try:
                session.rollback()
            except BaseException:
                failed = True
            try:
                session.close()
            except BaseException:
                failed = True
            scope.closed = True
            if failed:
                raise OperationalError("storage-unavailable") from None
            guard()

    def _fetch(self, scope, sql, parameters=(), *, limit=2, width):
        require(type(scope) is DependencySqlScope and not scope.closed, "storage-unavailable")
        scope.guard()
        started = scope.guard.monotonic()
        try:
            rows = scope.session.fetch(sql, parameters, max_rows=limit)
        except OperationalError:
            raise
        except Exception:
            raise OperationalError("storage-unavailable") from None
        scope.guard()
        require(0 <= scope.guard.monotonic() - started <= 15, "deadline-exceeded")
        require(type(rows) is tuple and len(rows) <= limit
                and all(type(row) is tuple and len(row) == width for row in rows),
                "capacity-unavailable")
        for row in rows:
            for value in row:
                require(value is None or type(value) in {str, int, bool, bytes},
                        "integrity-mismatch")
                if type(value) is bytes:
                    require(len(value) <= MAX_BYTES, "request-too-large")
                if type(value) is str:
                    require(len(value) <= 16384, "request-too-large")
        if scope.remaining_payload_bytes is not None:
            consumed = sum(len(value) for row in rows for value in row if type(value) is bytes)
            require(consumed <= scope.remaining_payload_bytes, "capacity-unavailable")
            scope.remaining_payload_bytes -= consumed
        return rows

    def resolve_current(self, scope, *, phase="metadata", supplier_id=None):
        require(phase in {"metadata", "execution", "final-delivery"})
        if phase != "metadata":
            supplier_identifier(supplier_id)
            self._programs(scope)  # deny before any group/evidence query
        r = scope.registration
        parts = []

        def load(name, sql, values=(), limit=2, width=1):
            part = StoredProjection(name, self._fetch(scope, sql, values, limit=limit, width=width))
            parts.append(part)
            return part.rows

        load("control", CONTROL_SQL, width=5)
        load("format", FORMAT_SQL, ("i1-canonical-json-0.1.0",), width=2)
        release = load("release", RELEASE_SQL, (r.release_uid,), width=6)
        require(len(release) == 1, "release-unavailable")
        load("catalog", CATALOG_SQL, (r.version_uid,), width=4)
        load("catalog-max", CATALOG_MAX_SQL, (r.version_uid,))
        load("published", PUBLISHED_SQL, (r.version_uid, release[0][1]), width=3)
        load("source", SOURCE_SQL, (r.source_uid,), width=4)
        load("declaration", DECLARATION_SQL, (r.release_uid, r.source_uid))
        contracts = load("contracts", CONTRACTS_SQL, (r.release_uid, r.source_uid), limit=7, width=4)
        # UUID ordering is not portable between SQL uniqueidentifier and strings.
        parts[-1] = StoredProjection("contracts", tuple(sorted(contracts, key=lambda row: row[0])))
        load("assignment", ASSIGNMENT_SQL, (r.use_case_uid,), width=4)
        load("assignment-max", ASSIGNMENT_MAX_SQL, (r.use_case_uid,))
        binding = load("binding", BINDING_SQL, (r.binding_uid, r.use_case_uid, r.source_uid), width=10)
        load("binding-max", BINDING_MAX_SQL, (r.binding_uid,))
        if not binding or len(binding) == 1 and binding[0][9] == "unbind":
            require(phase == "metadata", "binding-unavailable")
            return MetadataResolutionProof(tuple(parts))
        require(len(binding) == 1, "binding-unavailable")
        dataset_uid, snapshot_uid = binding[0][5], binding[0][7]
        load("snapshot", SNAPSHOT_SQL, (snapshot_uid,), width=3)
        load("dataset", DATASET_SQL, (dataset_uid,), width=6)
        load("dataset-state", DATASET_STATE_SQL, (dataset_uid,), limit=1, width=3)
        ingests = load("ingests", INGESTS_SQL, (snapshot_uid,), limit=2, width=4)
        parts[-1] = StoredProjection("ingests", tuple(sorted(ingests, key=lambda row: row[0])))
        calculations = load("calculations", CALCULATIONS_SQL, (dataset_uid,), limit=2, width=4)
        parts[-1] = StoredProjection("calculations", tuple(sorted(calculations, key=lambda row: row[0])))
        members = load("members", MEMBERS_SQL, (dataset_uid,), limit=193, width=3)
        parts[-1] = StoredProjection("members", tuple(sorted(members)))
        selected = load("selected", SELECTED_SQL, (dataset_uid,), limit=7, width=2)
        parts[-1] = StoredProjection("selected", tuple(sorted(selected)))
        load("history-status", HISTORY_STATUS_SQL, (r.group_uid,), width=2)
        metadata = MetadataResolutionProof(tuple(parts))
        if phase == "metadata":
            return metadata
        return self._execution_proof(scope, metadata, supplier_id)

    def _protected_roles(self, scope, metadata):
        """Only protected UID/contract registration can assign SQL scope roles."""
        r = scope.registration
        references = {item.contract_uid: item for item in r.contracts}
        definitions = dict(r.definitions)
        roles = []
        seen = set()
        for row in projection(metadata, "contracts"):
            require(len(row) == 4, "contract-unsupported")
            uid, release_uid, source_uid, encoded = row
            contract = document(encoded)
            name = contract.get("definition_id") or contract.get("evidence_kind")
            require(name in {"supplier", "part", "program", "supplies", "requires", "direct-dependency"}
                    and name not in seen and uid in references, "contract-unsupported")
            kind = ("entity" if name in {"supplier", "part", "program"} else
                    "evidence" if name == "direct-dependency" else "relationship")
            evidence_kind = "direct-dependency" if kind == "evidence" else None
            require(release_uid == r.release_uid and source_uid == r.source_uid
                    and contract.get("contract_uid") == uid and contract.get("kind") == kind
                    and contract.get("release_uid") == release_uid and contract.get("source_uid") == source_uid
                    and contract.get("definition_uid") == definitions.get(name)
                    and contract.get("evidence_kind") == evidence_kind
                    and contract.get("contract_version") == references[uid].contract_version
                    and contract.get("schema_hash") == references[uid].schema_hash,
                    "contract-unsupported")
            roles.append({"role_id": name, "kind": kind, "definition_uid": definitions.get(name),
                          "evidence_kind": evidence_kind, "contract_uid": uid})
            seen.add(name)
        require(len(roles) == 6 and len({item["contract_uid"] for item in roles}) == 6,
                "contract-unsupported")
        return json.dumps(roles, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                          allow_nan=False)

    def _execution_proof(self, scope, metadata, supplier_id):
        admission, r = scope.admission, scope.registration
        require(admission.history_admitted and bool(admission.history_targets), "scope-denied")
        require(type(admission.history_targets) is tuple
                and all(type(item) is HistoryTarget for item in admission.history_targets),
                "scope-denied")
        # Inventory returns only exact selectors and DATALENGTHs, never operational
        # bytes. Reserve the entire retained/physical/envelope allocation BEFORE
        # the first payload fetch. The SQL session remains SERIALIZABLE.
        selected_seq = one(metadata, "dataset-state", 3)[1]
        inventory_rows = self._fetch(scope, HISTORY_INVENTORY_SQL, (
            r.release_uid, r.source_uid, r.group_uid, selected_seq,
        ), limit=65, width=9)
        require(1 <= len(inventory_rows) <= 64, "capacity-unavailable" if inventory_rows else "history-unavailable")
        for row in inventory_rows:
            require(type(row[0]) is int and all(type(value) is int and value >= 0 for value in row[6:]),
                    "integrity-mismatch")
            require(0 < row[6] <= MAX_BYTES and 0 < row[7] <= MAX_BYTES, "request-too-large")
        require(sum(row[6] for row in inventory_rows) <= 8 * MAX_BYTES
                and sum(row[6] + row[7] + row[8] for row in inventory_rows) <= 8 * MAX_BYTES,
                "capacity-unavailable")
        targets = tuple(HistoryTarget(row[0], row[2], row[3], row[4], row[5]) for row in inventory_rows)
        require(targets == admission.history_targets, "history-unavailable")
        require(targets[-1].change_seq == selected_seq, "history-unavailable")
        selected_binding = one(metadata, "binding", 10)
        require((targets[-1].dataset_uid, targets[-1].dataset_manifest_hash,
                 targets[-1].snapshot_uid, targets[-1].snapshot_manifest_hash)
                == (selected_binding[5], selected_binding[6], selected_binding[7], selected_binding[8]),
                "binding-conflict")
        roles = self._protected_roles(scope, metadata)
        scope.remaining_payload_bytes = 8 * MAX_BYTES
        # Resolve the selected supplier first. Zero is unproven, not absence,
        # and must not trigger any predecessor payload fetch as a fallback.
        selected_payload = self._load_group(scope, metadata, targets[-1], supplier_id, roles)
        proofs = []
        for target in targets:
            payload = (selected_payload if target == targets[-1] else
                       self._load_group(scope, metadata, target, supplier_id, roles))
            dependencies = self._historical_dependencies(scope, target)
            proofs.append(HistoricalGroupProof(payload, dependencies))
        completeness, encoded_gaps = one(metadata, "history-status", 2)
        gap_doc = document(encoded_gaps)
        gaps = tuple(HistoryGap(**gap) for gap in gap_doc["gaps"])
        control = one(metadata, "control", 5)
        state = HistoryState(control[0], control[1], tuple(item.payload.group_bytes for item in proofs),
                             completeness, gaps)
        # References below are the ACTUAL admitted envelopes already loaded.
        # No cross-group envelope is fetched to close an external audit link.
        references = []
        for item in proofs:
            change = one(item.payload, "change", 9)
            seq = document(item.payload.group_bytes)["change"]["change_seq"]
            references.append((seq, change[7], change[6], change[8]))
        history = RetainedHistoryProof(
            state, tuple(proofs), StoredProjection("history-inventory", inventory_rows),
            StoredProjection("audit-references", tuple(references)))
        scope.history = history
        return SelectedGroupResolutionProof(
            metadata, selected_payload.group_bytes, selected_payload.projections,
            selected_payload.audit_envelope, history=history)

    def _load_group(self, scope, metadata, target, supplier_id, roles):
        r = scope.registration
        groups = self._fetch(scope, GROUP_SQL, (
            roles, r.group_uid, target.change_seq, target.dataset_uid, target.dataset_manifest_hash,
            target.snapshot_uid, target.snapshot_manifest_hash, r.source_uid, r.release_uid,
            r.release_hash, supplier_id, "2026-12-01", self._programs(scope),
            canonical_bytes({"tenant_uid": r.tenant_uid, "workspace_uid": r.workspace_uid,
                             "source_uid": r.source_uid, "source_id": "quartermaster-gold"}),
        ), limit=2, width=4)
        require(bool(groups), "selection-unproven")
        require(len(groups) == 1, "integrity-mismatch")
        group = document(groups[0][3])
        payload_parts = [StoredProjection("group", groups)]
        require(type(group.get("records")) is list and len(group["records"]) == 6,
                "contract-unsupported")
        allocation = len(groups[0][3])
        for record in group["records"]:
            uid, revision = record["record_uid"], record["revision"]
            prefix = uid + "-" + str(revision)
            require(type(record["segments"]) is list and 1 <= len(record["segments"]) <= 32,
                    "capacity-unavailable")
            segment_parameter = json.dumps(
                [canonical_bytes(segment).decode("ascii") for segment in record["segments"]],
                ensure_ascii=True, separators=(",", ":"), allow_nan=False)
            require(len(segment_parameter.encode("ascii")) <= MAX_BYTES, "request-too-large")
            queries = (
                (prefix + "-identity", IDENTITY_SQL, (uid,), 2, 6),
                (prefix + "-record", RECORD_SQL, (uid, revision, canonical_bytes(record)), 2, 7),
                (prefix + "-segments", SEGMENTS_SQL, (
                    uid, revision, uid, revision, segment_parameter,
                ), 33, 5),
            )
            for name, sql, values, limit, width in queries:
                rows = self._fetch(scope, sql, values, limit=limit, width=width)
                allocation += sum(len(value) for row in rows for value in row if type(value) is bytes)
                require(allocation <= 8 * MAX_BYTES, "capacity-unavailable")
                payload_parts.append(StoredProjection(name, rows))
            for segment in record["segments"]:
                number = segment["segment_no"]
                suffix = prefix + "-" + str(number)
                payload_parts.append(StoredProjection(suffix + "-endpoints", self._fetch(
                    scope, ENDPOINTS_SQL, (uid, revision, number), limit=3, width=2)))
                payload_parts.append(StoredProjection(suffix + "-links", self._fetch(
                    scope, LINKS_SQL, (uid, revision, number), limit=193, width=5)))
        changes = self._fetch(scope, CHANGE_SQL, (
            groups[0][1], groups[0][3], r.namespace_uid, r.use_case_uid, r.binding_uid,
        ), limit=2, width=9)
        require(len(changes) == 1 and type(changes[0][8]) is bytes, "history-unavailable")
        require(allocation + len(changes[0][8]) <= 8 * MAX_BYTES, "capacity-unavailable")
        payload_parts.append(StoredProjection("change", changes))
        return SelectedGroupResolutionProof(metadata, groups[0][3], tuple(payload_parts), changes[0][8])

    def _historical_dependencies(self, scope, target):
        r = scope.registration
        queries = (
            ("snapshot", SNAPSHOT_SQL, (target.snapshot_uid,), 2, 3),
            ("dataset", DATASET_SQL, (target.dataset_uid,), 2, 6),
            ("dataset-state", DATASET_STATE_SQL, (target.dataset_uid,), 1, 3),
            ("ingests", INGESTS_SQL, (target.snapshot_uid,), 2, 4),
            ("calculations", CALCULATIONS_SQL, (target.dataset_uid,), 2, 4),
            ("members", MEMBERS_SQL, (target.dataset_uid,), 193, 3),
            ("selected", SELECTED_SQL, (target.dataset_uid,), 7, 2),
            ("contracts", CONTRACTS_SQL, (r.release_uid, r.source_uid), 7, 4),
        )
        values = tuple(StoredProjection(name, tuple(sorted(self._fetch(
            scope, sql, parameters, limit=limit, width=width))))
            for name, sql, parameters, limit, width in queries)
        binding = self._fetch(scope, HISTORICAL_BINDING_SQL,
                              (r.binding_uid, target.change_seq), limit=2, width=12)
        require(len(binding) == 1, "history-unavailable")
        assignment = self._fetch(scope, HISTORICAL_ASSIGNMENT_SQL,
                                 (r.use_case_uid, binding[0][3]), limit=2, width=6)
        return values + (StoredProjection("historical-binding", binding),
                         StoredProjection("historical-assignment", assignment))

    def _programs(self, scope):
        programs = scope.admission.program_ids
        require(type(programs) is frozenset and 1 <= len(programs) <= 128, "scope-denied")
        require(all(type(value) is str and len(value) <= 128 for value in programs), "scope-denied")
        # Parameter only. Never interpolate this array into SQL/path text.
        return json.dumps(sorted(programs), separators=(",", ":"), ensure_ascii=True,
                          allow_nan=False)

    def read_evidence(self, scope, *, proof, supplier_id):
        supplier_identifier(supplier_id)
        programs = self._programs(scope)
        require(type(proof) is SelectedGroupResolutionProof, "history-unavailable")
        require(type(proof.history) is RetainedHistoryProof and scope.history is proof.history,
                "history-unavailable")
        from dependency_resolution import selected_evidence

        group = document(proof.group_bytes)
        record, segment = selected_evidence(proof.group_bytes)
        rows = self._fetch(scope, EVIDENCE_SQL, (
            group["dataset"]["dataset_uid"], scope.registration.source_uid,
            group["snapshot"]["snapshot_uid"], record["record_uid"], record["revision"],
            segment["segment_no"], supplier_id, "2026-12-01", programs,
        ), limit=MAX_ROWS + 1, width=len(EVIDENCE_COLUMNS))
        # Overflow checked before deduplication, including identical 201st rows.
        require(len(rows) <= MAX_ROWS, "capacity-unavailable")
        normalized = []
        for row in rows:
            values = list(row)
            # SqlSession explicitly permits bits as bool or exact 0/1. Only
            # these fixed SQL bit columns are normalized, never JSON/request
            # quantities, identifiers, nulls or arbitrary truthy values.
            for index in (5, 9, 10):
                value = values[index]
                require(type(value) is bool or type(value) is int and value in (0, 1),
                        "evidence-invalid")
                values[index] = value if type(value) is bool else value == 1
            normalized.append(tuple(values))
        return EvidenceBatch(EVIDENCE_COLUMNS, tuple(normalized))

    def recheck_current(self, scope):
        scope.remaining_payload_bytes = None  # metadata, not another payload load
        if scope.history is not None:
            for item, target in zip(scope.history.groups, scope.admission.history_targets):
                current = self._historical_dependencies(scope, target)
                require(len(current) == len(item.dependencies) and all(
                    left.name == right.name and strict_equal(left.rows, right.rows)
                    for left, right in zip(current, item.dependencies)), "history-unavailable")
        return self.resolve_current(scope, phase="metadata")
