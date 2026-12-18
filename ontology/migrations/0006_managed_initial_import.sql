-- AUTHORED ONLY. Internal subroutine of ontology.import-dataset, never a
-- standalone bootstrap API/entry/permission. No grants/DDL/startup execution.
-- The operation-qualified authority prepare MUST bind the complete initialization
-- descriptor, absent StoreState, externally pinned generation, both approvals,
-- exact schema/format/source/capture/catalog/contract and dataset inputs.
CREATE PROCEDURE ontology_i2.ManagedInitializeImportCore
    @generation uniqueidentifier,
    @batch_json nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @@TRANCOUNT<>1 OR XACT_STATE()<>1 OR ISJSON(@batch_json)<>1
        THROW 51061, 'managed-transaction-required', 1;
    DECLARE @initial nvarchar(max)=JSON_QUERY(@batch_json,'$.initialization');
    IF @initial IS NULL OR JSON_VALUE(@initial,'$.initialize_empty_store')<>'true'
        OR JSON_VALUE(@initial,'$.expected_store_state')<>'absent'
        OR CONVERT(uniqueidentifier,JSON_VALUE(@initial,'$.store_generation'))<>@generation
        OR JSON_VALUE(@initial,'$.schema_fingerprint_method')<>'managed-schema-inventory-v2-utf8-sql-json'
        OR NULLIF(JSON_VALUE(@initial,'$.generation_custody_reference'),'') IS NULL
        OR NULLIF(JSON_VALUE(@initial,'$.initialization_approval_reference'),'') IS NULL
        OR NULLIF(JSON_VALUE(@initial,'$.import_approval_reference'),'') IS NULL
        OR NULLIF(JSON_VALUE(@initial,'$.approved_target_reference'),'') IS NULL
        OR JSON_VALUE(@initial,'$.request_uuid')<>JSON_VALUE(@batch_json,'$.request_id')
        THROW 51061, 'managed-initialization-input-invalid', 1;
    DECLARE @core TABLE(name sysname PRIMARY KEY);
    INSERT @core VALUES
    ('FormatRegistry'),('StoreState'),('ChangeSet'),('AuditTarget'),('MutationReceipt'),
    ('SourceIdentity'),('CatalogVersion'),('CatalogRevision'),('Release'),('ReleaseSource'),
    ('RecordContract'),('UseCase'),('AssignmentRevision'),('SourceSnapshot'),('Dataset'),
    ('DatasetState'),('IngestRun'),('CalculationRun'),('ExecutionBinding'),('BindingRevision'),
    ('ManagedRecord'),('RecordRevision'),('RecordSegment'),('RelationshipEndpoint'),
    ('EvidenceLink'),('DatasetRecord'),('DatasetMember'),('GroupHistory'),('HistoryStatus'),
    ('Catalog'),('DefinitionIdentity');
    IF (SELECT COUNT(*) FROM @core c JOIN sys.tables t ON t.name=c.name
        WHERE t.schema_id=SCHEMA_ID('ontology_i2'))<>31
        THROW 51061, 'managed-initial-schema-incompatible', 1;
    IF EXISTS(SELECT 1 FROM sys.tables t WHERE t.schema_id=SCHEMA_ID('ontology_i2')
        AND t.name NOT IN (SELECT name FROM @core)
        AND t.name NOT IN ('SourceCatalogArtifact','SourceCatalogImportReceipt',
        'DemoRecord','DemoCatalog','DemoImportReceipt','DemoExtension',
        'DemoPublishedCatalog','DemoPublicationEvent','DemoPublicationExtension'))
        THROW 51061, 'managed-initial-schema-incompatible', 1;
    DECLARE @table sysname,@sql nvarchar(max);
    DECLARE guard_tables CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @core ORDER BY name;
    OPEN guard_tables;
    FETCH NEXT FROM guard_tables INTO @table;
    WHILE @@FETCH_STATUS=0
    BEGIN
        SET @sql=N'IF EXISTS(SELECT 1 FROM ontology_i2.'+QUOTENAME(@table)
            +N' WITH(TABLOCKX,HOLDLOCK)) THROW 51061,''managed-initial-core-not-empty'',1;';
        EXEC sys.sp_executesql @sql;
        FETCH NEXT FROM guard_tables INTO @table;
    END;
    CLOSE guard_tables;
    DEALLOCATE guard_tables;
    -- Same fixed inventory interpretation as managed_initialization.py.
    DECLARE @inventory nvarchar(max)=(
      SELECT
      JSON_QUERY((SELECT t.name AS table_name,c.name AS column_name,c.column_id,
       ty.name AS type_name,c.max_length,c.precision,c.scale,c.is_nullable,c.collation_name
       FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
       JOIN sys.types ty ON ty.user_type_id=c.user_type_id
       WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @core)
       ORDER BY t.name COLLATE Latin1_General_100_BIN2,c.column_id
       FOR JSON PATH,INCLUDE_NULL_VALUES)) AS columns,
      JSON_QUERY((SELECT pt.name AS parent_table,pc.name AS parent_column,
       SCHEMA_NAME(rt.schema_id) AS target_schema,
       rt.name AS target_table,rc.name AS target_column,fc.constraint_column_id,
       f.is_disabled,f.is_not_trusted,f.delete_referential_action,f.update_referential_action
       FROM sys.foreign_keys f JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=f.object_id
       JOIN sys.tables pt ON pt.object_id=f.parent_object_id
       JOIN sys.tables rt ON rt.object_id=f.referenced_object_id
       JOIN sys.columns pc ON pc.object_id=pt.object_id AND pc.column_id=fc.parent_column_id
       JOIN sys.columns rc ON rc.object_id=rt.object_id AND rc.column_id=fc.referenced_column_id
       WHERE pt.schema_id=SCHEMA_ID('ontology_i2') AND pt.name IN(SELECT name FROM @core)
       ORDER BY pt.name COLLATE Latin1_General_100_BIN2,f.name COLLATE Latin1_General_100_BIN2,
       fc.constraint_column_id FOR JSON PATH,INCLUDE_NULL_VALUES)) AS foreign_keys,
      JSON_QUERY((SELECT t.name AS table_name,k.definition,k.is_disabled,k.is_not_trusted
       FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
       WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @core)
       ORDER BY t.name COLLATE Latin1_General_100_BIN2,k.name COLLATE Latin1_General_100_BIN2
       FOR JSON PATH,INCLUDE_NULL_VALUES)) AS checks,
      JSON_QUERY((SELECT t.name AS table_name,i.name AS index_name,i.is_unique,i.is_primary_key,i.is_disabled,
       i.filter_definition,c.name AS column_name,ic.key_ordinal,ic.is_included_column
       FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
       JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
       JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
       WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @core)
       ORDER BY t.name COLLATE Latin1_General_100_BIN2,i.name COLLATE Latin1_General_100_BIN2,ic.index_column_id
       FOR JSON PATH,INCLUDE_NULL_VALUES)) AS indexes
      FOR JSON PATH,WITHOUT_ARRAY_WRAPPER
    );
    IF EXISTS(SELECT 1 FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
        WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @core)
        AND i.is_unique=1 AND i.is_disabled=1)
        THROW 51061, 'managed-initial-schema-incompatible', 1;
    IF LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',
        CONVERT(varbinary(max),CONVERT(varchar(max),@inventory COLLATE Latin1_General_100_BIN2_UTF8))),2))
        <>JSON_VALUE(@initial,'$.physical_schema_fingerprint')
        THROW 51061, 'managed-initial-schema-incompatible', 1;

    INSERT ontology_i2.FormatRegistry(format_id,format_bytes,format_hash)
      SELECT format_id,CONVERT(varbinary(max),format_hex,2),format_hash
      FROM OPENJSON(@initial,'$.format_rows') WITH(
        format_id varchar(64),format_hex varchar(max),format_hash char(64));
    IF NOT EXISTS(SELECT 1 FROM ontology_i2.FormatRegistry
        WHERE format_id='ontology-source-record-v1')
        THROW 51061, 'managed-initial-format-invalid', 1;
    INSERT ontology_i2.SourceIdentity(source_uid,tenant_uid,workspace_uid,source_id,source_bytes)
      SELECT source_uid,tenant_uid,workspace_uid,source_id,CONVERT(varbinary(max),source_hex,2)
      FROM OPENJSON(@initial,'$.source_rows') WITH(source_uid uniqueidentifier,
        tenant_uid uniqueidentifier,workspace_uid uniqueidentifier,source_id nvarchar(128),source_hex varchar(max));
    DECLARE @catalog_uid uniqueidentifier=CONVERT(uniqueidentifier,JSON_VALUE(@initial,'$.catalog_uid')),
      @version_uid uniqueidentifier=CONVERT(uniqueidentifier,JSON_VALUE(@initial,'$.version_uid'));
    INSERT ontology_i2.Catalog(catalog_uid,catalog_id)
      VALUES(@catalog_uid,JSON_VALUE(@initial,'$.catalog_id'));
    INSERT ontology_i2.CatalogVersion(version_uid,head_revision,catalog_uid,catalog_version)
      VALUES(@version_uid,NULL,@catalog_uid,JSON_VALUE(@initial,'$.catalog_version'));
    INSERT ontology_i2.DefinitionIdentity(definition_uid,catalog_uid,kind,definition_id)
      SELECT definition_uid,@catalog_uid,kind,definition_id
      FROM OPENJSON(@initial,'$.definitions') WITH(
        definition_uid uniqueidentifier,kind varchar(16),definition_id nvarchar(128));
    INSERT ontology_i2.ChangeSet(change_seq,request_id,store_generation,recorded_at,actor_ref,
      namespace_uid,origin,request_hash,change_hash,previous_audit_hash,audit_hash,envelope)
      SELECT 1,request_id,@generation,recorded_at,actor_ref,namespace_uid,'operator-import',
      request_hash,change_hash,NULL,audit_hash,CONVERT(varbinary(max),envelope_hex,2)
      FROM OPENJSON(@batch_json) WITH(request_id uniqueidentifier,recorded_at varchar(32),
        actor_ref nvarchar(128),namespace_uid uniqueidentifier,request_hash char(64),
        change_hash char(64),audit_hash char(64),envelope_hex varchar(max));
    INSERT ontology_i2.CatalogRevision(version_uid,revision,change_seq,state,document_bytes,
      document_hash,parent_revision,source_manifest_hash,mapping_hash)
      SELECT @version_uid,1,1,'draft',CONVERT(varbinary(max),document_hex,2),document_hash,
      NULL,source_manifest_hash,mapping_hash
      FROM OPENJSON(@initial) WITH(document_hex varchar(max),document_hash char(64),
        source_manifest_hash char(64),mapping_hash char(64));
    UPDATE ontology_i2.CatalogVersion SET head_revision=1 WHERE version_uid=@version_uid;
    INSERT ontology_i2.RecordContract(contract_uid,release_uid,source_uid,contract_bytes,
      version_uid,catalog_revision)
      SELECT contract_uid,NULL,source_uid,CONVERT(varbinary(max),contract_hex,2),@version_uid,1
      FROM OPENJSON(@initial,'$.contract_rows') WITH(
        contract_uid uniqueidentifier,source_uid uniqueidentifier,contract_hex varchar(max));
    -- The FIRST stored checkpoint is 1. There is no committed or staged zero
    -- StoreState row and no independently usable empty-store bootstrap.
    INSERT ontology_i2.StoreState(singleton,store_generation,last_change,last_audit_hash,
      physical_schema_version,format_id,restore_mode)
      VALUES(1,@generation,1,JSON_VALUE(@batch_json,'$.audit_hash'),
      'ontology-managed-records-2','ontology-source-record-v1',0);
    -- No COMMIT here. Parent imports records/dataset/audit/receipt in this SAME
    -- transaction; any failure rolls the entire initialization/import back.
END;
