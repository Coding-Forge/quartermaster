-- AUTHORED ONLY. NEVER executed by the I2 library, startup or rehearsal.
-- Bounded physical format i2-direct-dependency-1, not a generic catalog store.
-- SQL Server/Fabric Government types, locking, collation, constraints and
-- routine-only permissions require independent target qualification.
-- No grants/routines/StoreState seed are supplied: real activation is REFUSED.
-- Trusted synthetic sessions emulate the routines' single transaction contract.
-- Every FK is immediate NO ACTION. Nullable heads are bootstrap-only; the
-- repository verifies nonnull heads before commit. No deferred FK is assumed.
CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;

CREATE TABLE ontology_i2.FormatRegistry (
    format_id varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    format_bytes varbinary(max) NOT NULL,
    format_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    CONSTRAINT CK_I2_FormatBytes CHECK (DATALENGTH(format_bytes) <= 1048576)
);
CREATE TABLE ontology_i2.StoreState (
    singleton tinyint NOT NULL PRIMARY KEY CHECK (singleton=1),
    store_generation uniqueidentifier NOT NULL,
    last_change bigint NOT NULL CHECK (last_change>=0 AND last_change<=9007199254740991),
    last_audit_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    physical_schema_version varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    format_id varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL
        REFERENCES ontology_i2.FormatRegistry(format_id),
    restore_mode bit NOT NULL
);
CREATE TABLE ontology_i2.ChangeSet (
    change_seq bigint NOT NULL PRIMARY KEY CHECK (change_seq>0),
    request_id uniqueidentifier NOT NULL UNIQUE,
    store_generation uniqueidentifier NOT NULL,
    recorded_at varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    actor_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    namespace_uid uniqueidentifier NOT NULL,
    origin varchar(16) NOT NULL CHECK (origin='mock-import'),
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    change_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    previous_audit_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    audit_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    envelope varbinary(max) NOT NULL CHECK (DATALENGTH(envelope)<=1048576)
);
CREATE TABLE ontology_i2.SourceIdentity (
    source_uid uniqueidentifier NOT NULL PRIMARY KEY,
    tenant_uid uniqueidentifier NOT NULL,
    workspace_uid uniqueidentifier NOT NULL,
    source_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    source_bytes varbinary(max) NOT NULL,
    UNIQUE (tenant_uid,workspace_uid,source_id)
);
CREATE TABLE ontology_i2.CatalogVersion (
    version_uid uniqueidentifier NOT NULL PRIMARY KEY,
    head_revision bigint NULL CHECK (head_revision IS NULL OR head_revision>0)
);
CREATE TABLE ontology_i2.CatalogRevision (
    version_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.CatalogVersion(version_uid),
    revision bigint NOT NULL CHECK (revision>0),
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    state varchar(16) NOT NULL CHECK (state IN ('published','retired')),
    document_bytes varbinary(max) NOT NULL CHECK (DATALENGTH(document_bytes)<=1048576),
    document_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    PRIMARY KEY (version_uid,revision)
);
ALTER TABLE ontology_i2.CatalogVersion ADD CONSTRAINT FK_I2_CatalogHead
    FOREIGN KEY (version_uid,head_revision)
    REFERENCES ontology_i2.CatalogRevision(version_uid,revision);
CREATE TABLE ontology_i2.Release (
    release_uid uniqueidentifier NOT NULL PRIMARY KEY,
    version_uid uniqueidentifier NOT NULL UNIQUE REFERENCES ontology_i2.CatalogVersion(version_uid),
    published_revision bigint NOT NULL,
    canonical_bytes varbinary(max) NOT NULL CHECK (DATALENGTH(canonical_bytes)<=1048576),
    release_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    hash_domain varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    approval_origin varchar(16) NOT NULL CHECK (approval_origin='mock-import'),
    FOREIGN KEY (version_uid,published_revision)
        REFERENCES ontology_i2.CatalogRevision(version_uid,revision)
);
CREATE TABLE ontology_i2.ReleaseSource (
    release_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.Release(release_uid),
    source_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceIdentity(source_uid),
    declaration_bytes varbinary(max) NOT NULL,
    PRIMARY KEY (release_uid,source_uid)
);
CREATE TABLE ontology_i2.RecordContract (
    contract_uid uniqueidentifier NOT NULL PRIMARY KEY,
    release_uid uniqueidentifier NOT NULL,
    source_uid uniqueidentifier NOT NULL,
    contract_bytes varbinary(max) NOT NULL,
    FOREIGN KEY (release_uid,source_uid) REFERENCES ontology_i2.ReleaseSource(release_uid,source_uid)
);
CREATE TABLE ontology_i2.UseCase (
    use_case_uid uniqueidentifier NOT NULL PRIMARY KEY,
    head_revision bigint NOT NULL CHECK (head_revision>=0)
);
CREATE TABLE ontology_i2.AssignmentRevision (
    use_case_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.UseCase(use_case_uid),
    revision bigint NOT NULL CHECK (revision>0),
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    release_uid uniqueidentifier NULL REFERENCES ontology_i2.Release(release_uid),
    release_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    action varchar(8) NOT NULL CHECK (action IN ('assign','unassign')),
    prior_revision bigint NOT NULL CHECK (prior_revision>=0),
    PRIMARY KEY (use_case_uid,revision),
    CHECK ((action='assign' AND release_uid IS NOT NULL AND release_hash IS NOT NULL)
        OR (action='unassign' AND release_uid IS NULL AND release_hash IS NULL))
);
CREATE TABLE ontology_i2.SourceSnapshot (
    snapshot_uid uniqueidentifier NOT NULL PRIMARY KEY,
    source_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceIdentity(source_uid),
    manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    snapshot_bytes varbinary(max) NOT NULL,
    UNIQUE (snapshot_uid,source_uid,manifest_hash)
);
CREATE TABLE ontology_i2.Dataset (
    dataset_uid uniqueidentifier NOT NULL PRIMARY KEY,
    release_uid uniqueidentifier NOT NULL,
    source_uid uniqueidentifier NOT NULL,
    snapshot_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceSnapshot(snapshot_uid),
    manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    dataset_bytes varbinary(max) NOT NULL,
    status varchar(16) NOT NULL CHECK (status IN ('sealed','withdrawn')),
    FOREIGN KEY (release_uid,source_uid) REFERENCES ontology_i2.ReleaseSource(release_uid,source_uid),
    UNIQUE (dataset_uid,source_uid,release_uid,snapshot_uid,manifest_hash)
);
CREATE TABLE ontology_i2.DatasetState (
    dataset_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.Dataset(dataset_uid),
    revision bigint NOT NULL CHECK (revision>0),
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    status varchar(16) NOT NULL CHECK (status IN ('sealed','withdrawn')),
    PRIMARY KEY (dataset_uid,revision)
);
CREATE TABLE ontology_i2.IngestRun (
    ingest_uid uniqueidentifier NOT NULL PRIMARY KEY,
    snapshot_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceSnapshot(snapshot_uid),
    provenance_bytes varbinary(max) NOT NULL,
    origin varchar(16) NOT NULL CHECK (origin='mock-import')
);
CREATE TABLE ontology_i2.CalculationRun (
    calculation_uid uniqueidentifier NOT NULL PRIMARY KEY,
    dataset_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.Dataset(dataset_uid),
    ingest_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.IngestRun(ingest_uid),
    provenance_bytes varbinary(max) NOT NULL
);
CREATE TABLE ontology_i2.ExecutionBinding (
    binding_uid uniqueidentifier NOT NULL PRIMARY KEY,
    use_case_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.UseCase(use_case_uid),
    source_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceIdentity(source_uid),
    head_revision bigint NULL CHECK (head_revision IS NULL OR head_revision>0),
    UNIQUE (use_case_uid,source_uid)
);
CREATE TABLE ontology_i2.BindingRevision (
    binding_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.ExecutionBinding(binding_uid),
    revision bigint NOT NULL CHECK (revision>0),
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    use_case_uid uniqueidentifier NOT NULL,
    assignment_revision bigint NOT NULL,
    source_uid uniqueidentifier NOT NULL,
    release_uid uniqueidentifier NOT NULL,
    dataset_uid uniqueidentifier NULL,
    dataset_manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    snapshot_uid uniqueidentifier NULL,
    snapshot_manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    action varchar(8) NOT NULL CHECK (action IN ('bind','unbind')),
    prior_revision bigint NOT NULL CHECK (prior_revision>=0),
    PRIMARY KEY (binding_uid,revision),
    FOREIGN KEY (use_case_uid,assignment_revision)
        REFERENCES ontology_i2.AssignmentRevision(use_case_uid,revision),
    FOREIGN KEY (release_uid,source_uid) REFERENCES ontology_i2.ReleaseSource(release_uid,source_uid),
    FOREIGN KEY (dataset_uid,source_uid,release_uid,snapshot_uid,dataset_manifest_hash)
        REFERENCES ontology_i2.Dataset(dataset_uid,source_uid,release_uid,snapshot_uid,manifest_hash),
    FOREIGN KEY (snapshot_uid,source_uid,snapshot_manifest_hash)
        REFERENCES ontology_i2.SourceSnapshot(snapshot_uid,source_uid,manifest_hash),
    CHECK ((action='bind' AND dataset_uid IS NOT NULL AND dataset_manifest_hash IS NOT NULL
        AND snapshot_uid IS NOT NULL AND snapshot_manifest_hash IS NOT NULL)
        OR (action='unbind' AND dataset_uid IS NULL AND dataset_manifest_hash IS NULL
        AND snapshot_uid IS NULL AND snapshot_manifest_hash IS NULL))
);
ALTER TABLE ontology_i2.ExecutionBinding ADD CONSTRAINT FK_I2_BindingHead
    FOREIGN KEY (binding_uid,head_revision)
    REFERENCES ontology_i2.BindingRevision(binding_uid,revision);
CREATE TABLE ontology_i2.ManagedRecord (
    record_uid uniqueidentifier NOT NULL PRIMARY KEY,
    source_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceIdentity(source_uid),
    record_kind varchar(16) NOT NULL CHECK (record_kind IN ('entity','relationship','evidence')),
    definition_uid uniqueidentifier NULL,
    evidence_kind nvarchar(128) COLLATE Latin1_General_100_BIN2 NULL,
    key_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    identity_bytes varbinary(max) NOT NULL,
    head_revision bigint NULL CHECK (head_revision IS NULL OR head_revision>0),
    CHECK ((record_kind='evidence' AND definition_uid IS NULL AND evidence_kind IS NOT NULL)
        OR (record_kind IN ('entity','relationship') AND definition_uid IS NOT NULL AND evidence_kind IS NULL))
);
CREATE UNIQUE INDEX UX_I2_RecordDefinitionKey
    ON ontology_i2.ManagedRecord(source_uid,definition_uid,key_hash)
    WHERE definition_uid IS NOT NULL;
CREATE UNIQUE INDEX UX_I2_RecordEvidenceKey
    ON ontology_i2.ManagedRecord(source_uid,evidence_kind,key_hash)
    WHERE evidence_kind IS NOT NULL;
CREATE TABLE ontology_i2.RecordRevision (
    record_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.ManagedRecord(record_uid),
    revision bigint NOT NULL CHECK (revision>0),
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    release_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.Release(release_uid),
    contract_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.RecordContract(contract_uid),
    prior_revision bigint NULL,
    correction_of_revision bigint NULL,
    content_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    record_bytes varbinary(max) NOT NULL,
    PRIMARY KEY (record_uid,revision),
    FOREIGN KEY (record_uid,prior_revision) REFERENCES ontology_i2.RecordRevision(record_uid,revision),
    FOREIGN KEY (record_uid,correction_of_revision) REFERENCES ontology_i2.RecordRevision(record_uid,revision)
);
ALTER TABLE ontology_i2.ManagedRecord ADD CONSTRAINT FK_I2_RecordHead
    FOREIGN KEY (record_uid,head_revision)
    REFERENCES ontology_i2.RecordRevision(record_uid,revision);
CREATE TABLE ontology_i2.RecordSegment (
    record_uid uniqueidentifier NOT NULL,
    revision bigint NOT NULL,
    segment_no int NOT NULL CHECK (segment_no>0 AND segment_no<=32),
    segment_bytes varbinary(max) NOT NULL,
    snapshot_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.SourceSnapshot(snapshot_uid),
    ingest_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.IngestRun(ingest_uid),
    calculation_uid uniqueidentifier NULL REFERENCES ontology_i2.CalculationRun(calculation_uid),
    PRIMARY KEY (record_uid,revision,segment_no),
    FOREIGN KEY (record_uid,revision) REFERENCES ontology_i2.RecordRevision(record_uid,revision)
);
CREATE TABLE ontology_i2.RelationshipEndpoint (
    record_uid uniqueidentifier NOT NULL,
    revision bigint NOT NULL,
    segment_no int NOT NULL,
    direction varchar(6) NOT NULL CHECK (direction IN ('source','target')),
    entity_record_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.ManagedRecord(record_uid),
    PRIMARY KEY (record_uid,revision,segment_no,direction),
    FOREIGN KEY (record_uid,revision,segment_no)
        REFERENCES ontology_i2.RecordSegment(record_uid,revision,segment_no)
);
CREATE TABLE ontology_i2.EvidenceLink (
    record_uid uniqueidentifier NOT NULL,
    revision bigint NOT NULL,
    segment_no int NOT NULL,
    ordinal int NOT NULL CHECK (ordinal>0),
    input_record_uid uniqueidentifier NOT NULL,
    input_revision bigint NOT NULL,
    input_segment_no int NOT NULL,
    role varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    PRIMARY KEY (record_uid,revision,segment_no,ordinal),
    FOREIGN KEY (record_uid,revision,segment_no)
        REFERENCES ontology_i2.RecordSegment(record_uid,revision,segment_no),
    FOREIGN KEY (input_record_uid,input_revision,input_segment_no)
        REFERENCES ontology_i2.RecordSegment(record_uid,revision,segment_no)
);
CREATE TABLE ontology_i2.DatasetRecord (
    dataset_uid uniqueidentifier NOT NULL REFERENCES ontology_i2.Dataset(dataset_uid),
    record_uid uniqueidentifier NOT NULL,
    selected_revision bigint NOT NULL,
    PRIMARY KEY (dataset_uid,record_uid),
    UNIQUE (dataset_uid,record_uid,selected_revision),
    FOREIGN KEY (record_uid,selected_revision) REFERENCES ontology_i2.RecordRevision(record_uid,revision)
);
CREATE TABLE ontology_i2.DatasetMember (
    dataset_uid uniqueidentifier NOT NULL,
    record_uid uniqueidentifier NOT NULL,
    revision bigint NOT NULL,
    segment_no int NOT NULL,
    PRIMARY KEY (dataset_uid,record_uid,revision,segment_no),
    FOREIGN KEY (dataset_uid,record_uid,revision)
        REFERENCES ontology_i2.DatasetRecord(dataset_uid,record_uid,selected_revision),
    FOREIGN KEY (record_uid,revision,segment_no)
        REFERENCES ontology_i2.RecordSegment(record_uid,revision,segment_no)
);
CREATE TABLE ontology_i2.GroupHistory (
    group_uid uniqueidentifier NOT NULL,
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    format_id varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL
        REFERENCES ontology_i2.FormatRegistry(format_id),
    group_bytes varbinary(max) NOT NULL CHECK (DATALENGTH(group_bytes)<=1048576),
    PRIMARY KEY (group_uid,change_seq)
);
CREATE TABLE ontology_i2.HistoryStatus (
    group_uid uniqueidentifier NOT NULL PRIMARY KEY,
    completeness varchar(16) NOT NULL CHECK (completeness IN ('complete','partial','baseline-only','unavailable')),
    gaps_bytes varbinary(max) NOT NULL
);
CREATE TABLE ontology_i2.AuditTarget (
    change_seq bigint NOT NULL REFERENCES ontology_i2.ChangeSet(change_seq),
    ordinal int NOT NULL CHECK (ordinal>0),
    target_kind varchar(32) NOT NULL,
    target_uid uniqueidentifier NOT NULL,
    before_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    after_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    PRIMARY KEY (change_seq,ordinal)
);
CREATE TABLE ontology_i2.MutationReceipt (
    request_id uniqueidentifier NOT NULL PRIMARY KEY REFERENCES ontology_i2.ChangeSet(request_id),
    store_generation uniqueidentifier NOT NULL,
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    receipt_bytes varbinary(max) NOT NULL CHECK (DATALENGTH(receipt_bytes)<=1048576),
    receipt_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL
);
CREATE INDEX IX_I2_RecordCheckpoint ON ontology_i2.RecordRevision(record_uid,change_seq);
CREATE INDEX IX_I2_AssignmentCheckpoint ON ontology_i2.AssignmentRevision(use_case_uid,change_seq);
CREATE INDEX IX_I2_BindingCheckpoint ON ontology_i2.BindingRevision(binding_uid,change_seq);
-- No DDL runner exists. All mutations/ordinary DML on a real target remain
-- prohibited until transaction-owning routines and direct-DML denial qualify.
