-- Authored additive metadata-only extension. NEVER executed by application
-- startup, rehearsal, or import DML. Existing I2, mock-import, Demo, and
-- protected SourceCatalogArtifact/SourceCatalogImportReceipt objects are
-- neither referenced as sinks nor altered.
-- No target/catalog/generation/head is seeded. The writer requires an exact,
-- independently provisioned metadata head and refuses to bootstrap one.
-- Execution remains gated on complete inventory/count/protected-byte
-- preflight, SQL transaction/recovery qualification, and independent authority.

CREATE SCHEMA ontology_catalog_import AUTHORIZATION dbo;
GO

CREATE TABLE ontology_catalog_import.MetadataCatalogChange (
    change_uid uniqueidentifier NOT NULL PRIMARY KEY,
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version_uid uniqueidentifier NOT NULL,
    store_generation uniqueidentifier NOT NULL,
    request_id uniqueidentifier NOT NULL UNIQUE,
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    prior_revision bigint NOT NULL CHECK (prior_revision > 0),
    resulting_revision bigint NOT NULL
        CHECK (resulting_revision = prior_revision + 1),
    change_seq bigint NOT NULL CHECK (change_seq > 0),
    actor_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    operation_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    change_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    previous_audit_hash char(64) COLLATE Latin1_General_100_BIN2 NULL,
    audit_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    recorded_at varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    outcome varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (outcome = 'committed'),
    receipt_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    receipt_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(receipt_bytes) BETWEEN 1 AND 65536),
    CONSTRAINT UQ_MetadataCatalogChangeIdentity
        UNIQUE (target_ref, catalog_uid, catalog_version_uid, change_uid),
    CONSTRAINT UQ_MetadataCatalogChangeSequence
        UNIQUE (catalog_version_uid, change_seq)
);

CREATE TABLE ontology_catalog_import.MetadataCatalogRevision (
    catalog_version_uid uniqueidentifier NOT NULL,
    revision bigint NOT NULL CHECK (revision > 0),
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    store_generation uniqueidentifier NOT NULL,
    document_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(document_bytes) BETWEEN 1 AND 1048576),
    document_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    provenance_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(provenance_bytes) BETWEEN 1 AND 1048576),
    provenance_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    change_uid uniqueidentifier NOT NULL UNIQUE,
    CONSTRAINT PK_MetadataCatalogRevision
        PRIMARY KEY (catalog_version_uid, revision),
    CONSTRAINT FK_MetadataCatalogRevisionChange
        FOREIGN KEY (change_uid)
        REFERENCES ontology_catalog_import.MetadataCatalogChange(change_uid)
);

CREATE TABLE ontology_catalog_import.ArtifactRevision (
    artifact_uid uniqueidentifier NOT NULL PRIMARY KEY,
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version_uid uniqueidentifier NOT NULL,
    catalog_revision bigint NOT NULL CHECK (catalog_revision > 0),
    store_generation uniqueidentifier NOT NULL,
    request_id uniqueidentifier NOT NULL UNIQUE,
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    artifact_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    semantic_manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    provenance_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    artifact_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(artifact_bytes) BETWEEN 1 AND 1048576),
    provenance_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(provenance_bytes) BETWEEN 1 AND 1048576),
    CONSTRAINT UQ_MetadataCatalogArtifactVersionRevision
        UNIQUE (catalog_version_uid, catalog_revision),
    CONSTRAINT FK_MetadataCatalogArtifactRevision
        FOREIGN KEY (catalog_version_uid, catalog_revision)
        REFERENCES ontology_catalog_import.MetadataCatalogRevision
            (catalog_version_uid, revision)
);

CREATE TABLE ontology_catalog_import.MetadataCatalogHead (
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version_uid uniqueidentifier NOT NULL,
    store_generation uniqueidentifier NOT NULL,
    head_revision bigint NOT NULL CHECK (head_revision > 0),
    document_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    provenance_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    last_change_uid uniqueidentifier NOT NULL,
    last_audit_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    CONSTRAINT PK_MetadataCatalogHead
        PRIMARY KEY (target_ref, catalog_uid, catalog_version_uid),
    CONSTRAINT FK_MetadataCatalogHeadRevision
        FOREIGN KEY (catalog_version_uid, head_revision)
        REFERENCES ontology_catalog_import.MetadataCatalogRevision
            (catalog_version_uid, revision),
    CONSTRAINT FK_MetadataCatalogHeadChange
        FOREIGN KEY (last_change_uid)
        REFERENCES ontology_catalog_import.MetadataCatalogChange(change_uid)
);

CREATE TABLE ontology_catalog_import.CommitReceipt (
    request_id uniqueidentifier NOT NULL PRIMARY KEY,
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version_uid uniqueidentifier NOT NULL,
    store_generation uniqueidentifier NOT NULL,
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    result_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    artifact_uid uniqueidentifier NOT NULL,
    change_uid uniqueidentifier NOT NULL,
    prior_revision bigint NOT NULL CHECK (prior_revision > 0),
    resulting_revision bigint NOT NULL
        CHECK (resulting_revision = prior_revision + 1),
    prior_head_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    resulting_head_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    change_seq bigint NOT NULL CHECK (change_seq > 0),
    audit_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    receipt_bytes varbinary(max) NOT NULL
        CHECK (DATALENGTH(receipt_bytes) BETWEEN 1 AND 65536),
    CONSTRAINT UQ_MetadataCatalogReceiptChange UNIQUE (change_uid),
    CONSTRAINT FK_MetadataCatalogReceiptArtifact
        FOREIGN KEY (artifact_uid)
        REFERENCES ontology_catalog_import.ArtifactRevision(artifact_uid),
    CONSTRAINT FK_MetadataCatalogReceiptChange
        FOREIGN KEY (change_uid)
        REFERENCES ontology_catalog_import.MetadataCatalogChange(change_uid)
);

-- An UNKNOWN row is an intentionally permanent local write fence. Only an
-- independently authorized recovery process may reconcile/remove such a
-- fence; importer code never retries or clears it.
CREATE TABLE ontology_catalog_import.UnknownImportFence (
    request_id uniqueidentifier NOT NULL PRIMARY KEY,
    target_ref uniqueidentifier NOT NULL,
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version_uid uniqueidentifier NOT NULL,
    store_generation uniqueidentifier NOT NULL,
    request_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    reason_code varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    recorded_at varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    fence_state varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (fence_state = 'unknown')
);
GO
