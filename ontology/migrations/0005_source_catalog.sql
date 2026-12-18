-- Authored additive migration ONLY. No runner, activation, schema creation or
-- existing-table mutation. Execute only after separate target/DDL approval.
-- GO is a client batch separator, NOT T-SQL. Use sqlcmd -b -i with separately
-- approved exact-target authentication, or source_catalog_migration_batches()
-- and submit each returned batch separately. Never execute this whole file
-- (including GO) as one ODBC statement. The importer does not install schema.
CREATE TABLE ontology_i2.[SourceCatalogArtifact] (
    [artifact_id] varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [artifact_version] varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [artifact_sha256] char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [canonical_bytes] varbinary(max) NOT NULL,
    CONSTRAINT PK_SourceCatalogArtifact PRIMARY KEY ([artifact_id],[artifact_version]),
    CONSTRAINT UQ_SourceCatalogArtifact_Hash UNIQUE ([artifact_sha256]),
    CONSTRAINT UQ_SourceCatalogArtifact_IdentityHash UNIQUE ([artifact_id],[artifact_version],[artifact_sha256]),
    CONSTRAINT CK_SourceCatalogArtifact_Id CHECK (DATALENGTH([artifact_id]) BETWEEN 1 AND 128 AND DATALENGTH([artifact_version]) BETWEEN 1 AND 128),
    CONSTRAINT CK_SourceCatalogArtifact_Hash CHECK (DATALENGTH([artifact_sha256])=64 AND [artifact_sha256] NOT LIKE '%[^0-9a-f]%'),
    CONSTRAINT CK_SourceCatalogArtifact_Bytes CHECK (DATALENGTH([canonical_bytes]) BETWEEN 1 AND 65536)
);
GO

CREATE TABLE ontology_i2.[SourceCatalogImportReceipt] (
    [request_id] uniqueidentifier NOT NULL,
    [artifact_id] varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [artifact_version] varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [artifact_sha256] char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [imported_at] varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [operator_approval_ref] varchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    [receipt_bytes] varbinary(max) NOT NULL,
    CONSTRAINT PK_SourceCatalogImportReceipt PRIMARY KEY ([request_id]),
    CONSTRAINT UQ_SourceCatalogImportReceipt_Hash UNIQUE ([artifact_sha256]),
    CONSTRAINT FK_SourceCatalogImportReceipt_Artifact FOREIGN KEY ([artifact_id],[artifact_version],[artifact_sha256]) REFERENCES ontology_i2.[SourceCatalogArtifact] ([artifact_id],[artifact_version],[artifact_sha256]) ON DELETE NO ACTION ON UPDATE NO ACTION,
    CONSTRAINT CK_SourceCatalogImportReceipt_Hash CHECK (DATALENGTH([artifact_sha256])=64 AND [artifact_sha256] NOT LIKE '%[^0-9a-f]%'),
    CONSTRAINT CK_SourceCatalogImportReceipt_Time CHECK (DATALENGTH([imported_at]) BETWEEN 20 AND 27 AND RIGHT([imported_at],1)='Z'),
    CONSTRAINT CK_SourceCatalogImportReceipt_Approval CHECK (DATALENGTH([operator_approval_ref]) BETWEEN 1 AND 256),
    CONSTRAINT CK_SourceCatalogImportReceipt_Bytes CHECK (DATALENGTH([receipt_bytes]) BETWEEN 1 AND 4096)
);
GO

CREATE TRIGGER ontology_i2.TR_SourceCatalogArtifact_AppendOnly ON ontology_i2.SourceCatalogArtifact AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; THROW 51020, 'source-catalog-append-only', 1; END;
GO

CREATE TRIGGER ontology_i2.TR_SourceCatalogImportReceipt_AppendOnly ON ontology_i2.SourceCatalogImportReceipt AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; THROW 51020, 'source-catalog-append-only', 1; END;
GO
