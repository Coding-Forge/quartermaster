-- AUTHORED ONLY; no runner/startup installation, seed, grants or activation.
-- Physical version ontology-managed-records-2; retained readers/formats unchanged.
-- Execute ONLY under separately approved exact-target DDL/restore authority.
-- Requires the expected EMPTY 29-table core; protected SourceCatalog* bytes and
-- separate Demo objects are neither selected for mutation nor deleted here.
-- Metadata names below are resolved only within the fixed core allowlist.
SET XACT_ABORT ON;
SET NOCOUNT ON;
BEGIN TRANSACTION;

DECLARE @core TABLE (name sysname PRIMARY KEY);
INSERT @core VALUES
('FormatRegistry'),('StoreState'),('ChangeSet'),('AuditTarget'),('MutationReceipt'),
('SourceIdentity'),('CatalogVersion'),('CatalogRevision'),('Release'),('ReleaseSource'),
('RecordContract'),('UseCase'),('AssignmentRevision'),('SourceSnapshot'),('Dataset'),
('DatasetState'),('IngestRun'),('CalculationRun'),('ExecutionBinding'),('BindingRevision'),
('ManagedRecord'),('RecordRevision'),('RecordSegment'),('RelationshipEndpoint'),
('EvidenceLink'),('DatasetRecord'),('DatasetMember'),('GroupHistory'),('HistoryStatus');
IF (SELECT COUNT(*) FROM @core c JOIN sys.tables t ON t.name=c.name
    WHERE t.schema_id=SCHEMA_ID('ontology_i2'))<>29
    THROW 51060, 'managed-migration-baseline-incompatible', 1;
IF OBJECT_ID('ontology_i2.Catalog') IS NOT NULL
   OR OBJECT_ID('ontology_i2.DefinitionIdentity') IS NOT NULL
    THROW 51060, 'managed-migration-already-present', 1;
DECLARE @name sysname, @sql nvarchar(max);
DECLARE core_rows CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @core ORDER BY name;
OPEN core_rows;
FETCH NEXT FROM core_rows INTO @name;
WHILE @@FETCH_STATUS=0
BEGIN
    SET @sql=N'IF EXISTS (SELECT 1 FROM ontology_i2.'+QUOTENAME(@name)
        +N' WITH (TABLOCKX,HOLDLOCK)) THROW 51060, ''managed-migration-core-not-empty'', 1;';
    EXEC sys.sp_executesql @sql;
    FETCH NEXT FROM core_rows INTO @name;
END;
CLOSE core_rows;
DEALLOCATE core_rows;

CREATE TABLE ontology_i2.Catalog (
    catalog_uid uniqueidentifier NOT NULL CONSTRAINT PK_Managed_Catalog PRIMARY KEY,
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL
        CONSTRAINT UQ_Managed_CatalogId UNIQUE
);
CREATE TABLE ontology_i2.DefinitionIdentity (
    definition_uid uniqueidentifier NOT NULL CONSTRAINT PK_Managed_Definition PRIMARY KEY,
    catalog_uid uniqueidentifier NOT NULL
        CONSTRAINT FK_Managed_DefinitionCatalog REFERENCES ontology_i2.Catalog(catalog_uid),
    kind varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL
        CONSTRAINT CK_Managed_DefinitionKind CHECK (kind IN ('entity','relationship')),
    definition_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    CONSTRAINT UQ_Managed_DefinitionLogical UNIQUE (catalog_uid,kind,definition_id)
);

ALTER TABLE ontology_i2.CatalogVersion ADD
    catalog_uid uniqueidentifier NOT NULL,
    catalog_version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE ontology_i2.CatalogVersion ADD
    CONSTRAINT FK_Managed_VersionCatalog FOREIGN KEY(catalog_uid) REFERENCES ontology_i2.Catalog(catalog_uid),
    CONSTRAINT UQ_Managed_CatalogVersion UNIQUE(catalog_uid,catalog_version);
ALTER TABLE ontology_i2.CatalogRevision ADD
    parent_revision bigint NULL,
    source_manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    mapping_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE ontology_i2.CatalogRevision ADD CONSTRAINT FK_Managed_ParentCatalogRevision
    FOREIGN KEY(version_uid,parent_revision) REFERENCES ontology_i2.CatalogRevision(version_uid,revision);

-- Save the exact affected FK declarations, including the dormant binding FK.
-- No unrelated binding/pin/release constraints may be removed.
DECLARE @fks TABLE (ordinal int IDENTITY PRIMARY KEY, parent_name sysname,
    constraint_name sysname, drop_sql nvarchar(max), restore_sql nvarchar(max));
INSERT @fks(parent_name,constraint_name,drop_sql,restore_sql)
SELECT pt.name,f.name,
    N'ALTER TABLE ontology_i2.'+QUOTENAME(pt.name)+N' DROP CONSTRAINT '+QUOTENAME(f.name),
    N'ALTER TABLE ontology_i2.'+QUOTENAME(pt.name)+N' WITH CHECK ADD CONSTRAINT '+QUOTENAME(f.name)
    +N' FOREIGN KEY ('+
    (SELECT STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(pc.name)),N',')
     WITHIN GROUP (ORDER BY fc.constraint_column_id)
     FROM sys.foreign_key_columns fc JOIN sys.columns pc
     ON pc.object_id=fc.parent_object_id AND pc.column_id=fc.parent_column_id
     WHERE fc.constraint_object_id=f.object_id)
    +N') REFERENCES ontology_i2.'+QUOTENAME(rt.name)+N' ('+
    (SELECT STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(rc.name)),N',')
     WITHIN GROUP (ORDER BY fc.constraint_column_id)
     FROM sys.foreign_key_columns fc JOIN sys.columns rc
     ON rc.object_id=fc.referenced_object_id AND rc.column_id=fc.referenced_column_id
     WHERE fc.constraint_object_id=f.object_id)+N')'
FROM sys.foreign_keys f JOIN sys.tables pt ON pt.object_id=f.parent_object_id
JOIN sys.tables rt ON rt.object_id=f.referenced_object_id
WHERE pt.schema_id=SCHEMA_ID('ontology_i2') AND rt.schema_id=SCHEMA_ID('ontology_i2')
AND ((pt.name IN ('RecordContract','Dataset') AND rt.name='ReleaseSource')
 OR (pt.name='RecordRevision' AND rt.name='Release')
 OR (pt.name='BindingRevision' AND rt.name='Dataset'))
AND f.delete_referential_action=0 AND f.update_referential_action=0
AND f.is_disabled=0 AND f.is_not_trusted=0;
IF (SELECT COUNT(*) FROM @fks)<>4
    THROW 51060, 'managed-release-dependencies-incompatible', 1;
DECLARE @i int=1;
WHILE @i<=4
BEGIN
    SELECT @sql=drop_sql FROM @fks WHERE ordinal=@i;
    EXEC sys.sp_executesql @sql;
    SET @i+=1;
END;
DECLARE @dataset_key sysname;
SELECT @dataset_key=kc.name FROM sys.key_constraints kc
WHERE kc.parent_object_id=OBJECT_ID('ontology_i2.Dataset') AND kc.type='UQ';
IF @dataset_key IS NULL OR (SELECT COUNT(*) FROM sys.key_constraints
    WHERE parent_object_id=OBJECT_ID('ontology_i2.Dataset') AND type='UQ')<>1
    THROW 51060, 'managed-dataset-key-incompatible', 1;
SET @sql=N'ALTER TABLE ontology_i2.Dataset DROP CONSTRAINT '+QUOTENAME(@dataset_key);
EXEC sys.sp_executesql @sql;
ALTER TABLE ontology_i2.RecordContract ALTER COLUMN release_uid uniqueidentifier NULL;
ALTER TABLE ontology_i2.Dataset ALTER COLUMN release_uid uniqueidentifier NULL;
ALTER TABLE ontology_i2.RecordRevision ALTER COLUMN release_uid uniqueidentifier NULL;
SET @sql=N'ALTER TABLE ontology_i2.Dataset ADD CONSTRAINT '+QUOTENAME(@dataset_key)
    +N' UNIQUE(dataset_uid,source_uid,release_uid,snapshot_uid,manifest_hash)';
EXEC sys.sp_executesql @sql;
SET @i=1;
WHILE @i<=4
BEGIN
    SELECT @sql=restore_sql FROM @fks WHERE ordinal=@i;
    EXEC sys.sp_executesql @sql;
    SET @i+=1;
END;

ALTER TABLE ontology_i2.RecordContract ADD
    version_uid uniqueidentifier NOT NULL, catalog_revision bigint NOT NULL;
ALTER TABLE ontology_i2.RecordContract ADD
    CONSTRAINT FK_Managed_ContractSource FOREIGN KEY(source_uid) REFERENCES ontology_i2.SourceIdentity(source_uid),
    CONSTRAINT FK_Managed_ContractCatalog FOREIGN KEY(version_uid,catalog_revision)
        REFERENCES ontology_i2.CatalogRevision(version_uid,revision),
    CONSTRAINT UQ_Managed_ContractScope UNIQUE(contract_uid,source_uid,version_uid,catalog_revision),
    CONSTRAINT UQ_Managed_ContractRevision UNIQUE(contract_uid,version_uid,catalog_revision);
ALTER TABLE ontology_i2.Dataset ADD contract_uid uniqueidentifier NOT NULL,
    version_uid uniqueidentifier NOT NULL, catalog_revision bigint NOT NULL,
    snapshot_manifest_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE ontology_i2.Dataset ADD
    CONSTRAINT FK_Managed_DatasetContract FOREIGN KEY(contract_uid,source_uid,version_uid,catalog_revision)
        REFERENCES ontology_i2.RecordContract(contract_uid,source_uid,version_uid,catalog_revision),
    CONSTRAINT FK_Managed_DatasetSnapshot FOREIGN KEY(snapshot_uid,source_uid,snapshot_manifest_hash)
        REFERENCES ontology_i2.SourceSnapshot(snapshot_uid,source_uid,manifest_hash);
ALTER TABLE ontology_i2.RecordRevision ADD
    version_uid uniqueidentifier NOT NULL, catalog_revision bigint NOT NULL;
ALTER TABLE ontology_i2.RecordRevision ADD CONSTRAINT FK_Managed_RevisionContract
    FOREIGN KEY(contract_uid,version_uid,catalog_revision)
    REFERENCES ontology_i2.RecordContract(contract_uid,version_uid,catalog_revision);
ALTER TABLE ontology_i2.ManagedRecord ADD CONSTRAINT FK_Managed_RecordDefinition
    FOREIGN KEY(definition_uid) REFERENCES ontology_i2.DefinitionIdentity(definition_uid);

-- Replace only column-bound closed-origin/state checks; preserve every other
-- check, especially mock Release.approval_origin and dormant binding checks.
DECLARE @checks TABLE(ordinal int IDENTITY PRIMARY KEY, drop_sql nvarchar(max));
INSERT @checks(drop_sql)
SELECT N'ALTER TABLE ontology_i2.'+QUOTENAME(t.name)+N' DROP CONSTRAINT '+QUOTENAME(k.name)
FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
JOIN sys.columns c ON c.object_id=k.parent_object_id AND c.column_id=k.parent_column_id
WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND
 ((t.name IN ('ChangeSet','IngestRun') AND c.name='origin')
  OR (t.name='CatalogRevision' AND c.name='state'));
IF (SELECT COUNT(*) FROM @checks)<>3
    THROW 51060, 'managed-check-dependencies-incompatible', 1;
SET @i=1;
WHILE @i<=3
BEGIN
    SELECT @sql=drop_sql FROM @checks WHERE ordinal=@i;
    EXEC sys.sp_executesql @sql;
    SET @i+=1;
END;
ALTER TABLE ontology_i2.ChangeSet ADD CONSTRAINT CK_Managed_ChangeOrigin
    CHECK(origin IN ('mock-import','operator-import','ui-catalog'));
ALTER TABLE ontology_i2.IngestRun ADD CONSTRAINT CK_Managed_IngestOrigin
    CHECK(origin IN ('mock-import','operator-import'));
ALTER TABLE ontology_i2.CatalogRevision ADD CONSTRAINT CK_Managed_CatalogState
    CHECK(state IN ('draft','published','retired'));

-- Keep the legacy group projection available to retained readers; new history
-- authority is explicitly dataset/record scoped, never GroupHistory.
DECLARE @history_pk sysname;
SELECT @history_pk=name FROM sys.key_constraints
WHERE parent_object_id=OBJECT_ID('ontology_i2.HistoryStatus') AND type='PK';
IF @history_pk IS NULL THROW 51060, 'managed-history-key-incompatible', 1;
SET @sql=N'ALTER TABLE ontology_i2.HistoryStatus DROP CONSTRAINT '+QUOTENAME(@history_pk);
EXEC sys.sp_executesql @sql;
ALTER TABLE ontology_i2.HistoryStatus ALTER COLUMN group_uid uniqueidentifier NULL;
ALTER TABLE ontology_i2.HistoryStatus ADD scope_kind varchar(16) NOT NULL,
    scope_uid uniqueidentifier NOT NULL;
ALTER TABLE ontology_i2.HistoryStatus ADD
    CONSTRAINT PK_Managed_HistoryScope PRIMARY KEY(scope_kind,scope_uid),
    CONSTRAINT CK_Managed_HistoryScope CHECK(scope_kind IN ('group','dataset','record')),
    CONSTRAINT CK_Managed_LegacyHistory CHECK(
        (scope_kind='group' AND group_uid=scope_uid AND group_uid IS NOT NULL)
        OR (scope_kind IN ('dataset','record') AND group_uid IS NULL));
CREATE UNIQUE INDEX UX_Managed_LegacyHistory ON ontology_i2.HistoryStatus(group_uid)
    WHERE group_uid IS NOT NULL;

IF EXISTS(SELECT 1 FROM sys.foreign_keys WHERE parent_object_id IN
    (SELECT t.object_id FROM @core c JOIN sys.tables t ON t.name=c.name
     WHERE t.schema_id=SCHEMA_ID('ontology_i2')) AND (is_disabled=1 OR is_not_trusted=1))
    THROW 51060, 'managed-constraints-untrusted', 1;
-- No StoreState/FormatRegistry seed or update: activation is a separate gate.
COMMIT TRANSACTION;
