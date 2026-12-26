/*
 SOURCE TEMPLATE: render ONLY with managed_retirement.render_retirement.
 The five markers are source-owned SQL, NOT descriptor SQL or identifiers.
 One bound parameter is the independently hash-pinned approved descriptor.
 AUTHORED OFFLINE ONLY. No grants, genesis, Demo cleanup or protected-table DML.
 Recoverable v2 definitions remain in 0001/0006 artifacts. Live use additionally
 requires fresh dependencies/external-consumer/maintenance/recovery approval,
 independent rendered-artifact validation and postcommit readback/pin transition.
 A failed/lost maintenance outcome is reconciled, NEVER rerun or blindly restored.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET LOCK_TIMEOUT 15000;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
DECLARE @approved nvarchar(max)=?;
IF @@TRANCOUNT<>0 OR ISJSON(@approved)<>1 OR DATALENGTH(@approved)>131072
 OR JSON_VALUE(@approved,'$.format')<>'ontology-managed-retirement-v1'
 OR JSON_VALUE(@approved,'$.transition')<>'ontology-managed-records-2->ontology-managed-records-3'
 OR NULLIF(JSON_VALUE(@approved,'$.maintenance_approval_reference'),'') IS NULL
 OR NULLIF(JSON_VALUE(@approved,'$.recovery_approval_reference'),'') IS NULL
 OR NULLIF(JSON_VALUE(@approved,'$.external_consumer_retirement_reference'),'') IS NULL
 OR NULLIF(JSON_VALUE(@approved,'$.protected_byte_evidence_reference'),'') IS NULL
 THROW 51070,'managed-retirement-approval-required',1;
BEGIN TRY
 BEGIN TRANSACTION;
 DECLARE @lock int;
 EXEC @lock=sys.sp_getapplock @Resource='ontology-managed:maintenance-schema',
  @LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=15000;
 IF @lock<0 THROW 51070,'managed-retirement-serialization-unavailable',1;
 DECLARE @v2 TABLE(name sysname PRIMARY KEY);
 INSERT @v2 VALUES
 ('FormatRegistry'),('StoreState'),('ChangeSet'),('AuditTarget'),('MutationReceipt'),
 ('SourceIdentity'),('CatalogVersion'),('CatalogRevision'),('Release'),('ReleaseSource'),
 ('RecordContract'),('UseCase'),('AssignmentRevision'),('SourceSnapshot'),('Dataset'),
 ('DatasetState'),('IngestRun'),('CalculationRun'),('ExecutionBinding'),('BindingRevision'),
 ('ManagedRecord'),('RecordRevision'),('RecordSegment'),('RelationshipEndpoint'),
 ('EvidenceLink'),('DatasetRecord'),('DatasetMember'),('GroupHistory'),('HistoryStatus'),
 ('Catalog'),('DefinitionIdentity');
 IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
  AND name IN(SELECT name FROM @v2))<>31
  OR (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
   AND name IN('SourceCatalogArtifact','SourceCatalogImportReceipt'))<>2
  OR EXISTS(SELECT 1 FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
   AND name NOT IN(SELECT name FROM @v2) AND name NOT IN(
   'SourceCatalogArtifact','SourceCatalogImportReceipt','DemoRecord','DemoCatalog',
   'DemoImportReceipt','DemoExtension','DemoPublishedCatalog','DemoPublicationEvent','DemoPublicationExtension'))
  THROW 51070,'managed-retirement-not-exact-v2',1;
 DECLARE @tn sysname,@sql nvarchar(max);
 DECLARE v2_tables CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @v2 ORDER BY name;
 OPEN v2_tables;
 FETCH NEXT FROM v2_tables INTO @tn;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @sql=N'IF EXISTS(SELECT 1 FROM ontology_i2.'+QUOTENAME(@tn)
   +N' WITH(TABLOCKX,HOLDLOCK)) THROW 51070,''managed-retirement-core-not-empty'',1;';
  EXEC sys.sp_executesql @sql;
  FETCH NEXT FROM v2_tables INTO @tn;
 END;
 CLOSE v2_tables;
 DEALLOCATE v2_tables;
 DECLARE @inventory nvarchar(max),@dependency nvarchar(max);
 EXEC sys.sp_executesql N'SELECT @v=__V2_INVENTORY__',N'@v nvarchar(max) OUTPUT',@inventory OUTPUT;
 EXEC sys.sp_executesql N'SELECT @v=__DEPENDENCY_INVENTORY__',N'@v nvarchar(max) OUTPUT',@dependency OUTPUT;
 IF LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
  CONVERT(varchar(max),@inventory COLLATE Latin1_General_100_BIN2_UTF8))),2))
   <>JSON_VALUE(@approved,'$.v2_schema_sha256')
  OR LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
  CONVERT(varchar(max),@dependency COLLATE Latin1_General_100_BIN2_UTF8))),2))
   <>JSON_VALUE(@approved,'$.v2_dependency_sha256')
  THROW 51070,'managed-retirement-schema-or-dependency-drift',1;
 DECLARE @initial nvarchar(max)=@approved;
 EXEC sys.sp_executesql N'__PRESERVED_GUARD__',N'@initial nvarchar(max)',@initial;
 DECLARE @modules TABLE(name sysname PRIMARY KEY,definition nvarchar(max));
 INSERT @modules SELECT p.name,m.definition FROM sys.procedures p
  JOIN sys.sql_modules m ON m.object_id=p.object_id
  WHERE p.schema_id=SCHEMA_ID('ontology_i2') AND p.name IN(
  'ManagedSaveDraftCore','ManagedImportDatasetCore','ManagedInitializeImportCore');
 IF (SELECT COUNT(*) FROM @modules)<>3 OR EXISTS(
  SELECT 1 FROM @modules m LEFT JOIN OPENJSON(@approved,'$.v2_module_sha256') j ON j.[key]=m.name
  WHERE j.value IS NULL OR LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
   CONVERT(varchar(max),m.definition COLLATE Latin1_General_100_BIN2_UTF8))),2))<>j.value)
  THROW 51070,'managed-retirement-module-drift',1;
 -- The preceding approved inventory/dependency hashes admit the exact CHECK
 -- definitions, trust state, names and dependency edges. Only an enabled,
 -- trusted CHECK's schema-bound reference to its OWN retired table's column
 -- is internal to that drop. Retained-table checks, cross-table references,
 -- modules and unresolved references are not exempt.
 IF EXISTS(
  SELECT 1 FROM sys.sql_expression_dependencies d
  LEFT JOIN sys.objects r ON r.object_id=d.referenced_id
  WHERE ((r.schema_id=SCHEMA_ID('ontology_i2') AND r.name IN(
    'BindingRevision','ExecutionBinding','AssignmentRevision','UseCase','GroupHistory',
    'ReleaseSource','Release','CalculationRun'))
   OR (d.referenced_id IS NULL
    AND (d.referenced_schema_name='ontology_i2' OR d.referenced_schema_name IS NULL)
    AND d.referenced_entity_name IN(
     'BindingRevision','ExecutionBinding','AssignmentRevision','UseCase','GroupHistory',
     'ReleaseSource','Release','CalculationRun')))
  AND NOT EXISTS(
   SELECT 1 FROM sys.check_constraints k
   JOIN sys.columns c ON c.object_id=k.parent_object_id
    AND c.column_id=d.referenced_minor_id
   WHERE k.object_id=d.referencing_id AND k.parent_object_id=r.object_id
    AND k.schema_id=SCHEMA_ID('ontology_i2')
    AND k.is_disabled=0 AND k.is_not_trusted=0 AND k.is_not_for_replication=0
    AND d.referencing_class=1 AND d.referenced_class=1
    AND d.referencing_minor_id=0
    AND d.is_schema_bound_reference=1 AND d.is_caller_dependent=0 AND d.is_ambiguous=0
    AND d.referenced_server_name IS NULL AND d.referenced_database_name IS NULL))
  THROW 51070,'managed-retirement-dependent-module',1;
 ALTER TABLE ontology_i2.ExecutionBinding DROP CONSTRAINT FK_I2_BindingHead;
 DECLARE @release_fks TABLE(table_name sysname,constraint_name sysname);
 INSERT @release_fks
 SELECT p.name,f.name FROM sys.foreign_keys f JOIN sys.tables p ON p.object_id=f.parent_object_id
  JOIN sys.tables r ON r.object_id=f.referenced_object_id
  WHERE p.schema_id=SCHEMA_ID('ontology_i2') AND r.schema_id=SCHEMA_ID('ontology_i2')
  AND ((p.name IN('RecordContract','Dataset') AND r.name='ReleaseSource')
   OR(p.name='RecordRevision' AND r.name='Release')
   OR(p.name='RecordSegment' AND r.name='CalculationRun'));
 IF (SELECT COUNT(*) FROM @release_fks)<>4 THROW 51070,'managed-retirement-release-fk-drift',1;
 DECLARE @fk sysname;
 DECLARE release_fks CURSOR LOCAL FAST_FORWARD FOR
  SELECT table_name,constraint_name FROM @release_fks ORDER BY table_name,constraint_name;
 OPEN release_fks;
 FETCH NEXT FROM release_fks INTO @tn,@fk;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @sql=N'ALTER TABLE ontology_i2.'+QUOTENAME(@tn)+N' DROP CONSTRAINT '+QUOTENAME(@fk)+N';';
  EXEC sys.sp_executesql @sql;
  FETCH NEXT FROM release_fks INTO @tn,@fk;
 END;
 CLOSE release_fks;
 DEALLOCATE release_fks;
 ALTER TABLE ontology_i2.RecordContract WITH CHECK ADD CONSTRAINT CK_Managed3_ContractNoRelease CHECK(release_uid IS NULL);
 ALTER TABLE ontology_i2.Dataset WITH CHECK ADD CONSTRAINT CK_Managed3_DatasetNoRelease CHECK(release_uid IS NULL);
 ALTER TABLE ontology_i2.RecordRevision WITH CHECK ADD CONSTRAINT CK_Managed3_RevisionNoRelease CHECK(release_uid IS NULL);
 ALTER TABLE ontology_i2.RecordSegment WITH CHECK ADD CONSTRAINT CK_Managed3_NoLocalCalculation CHECK(calculation_uid IS NULL);
 ALTER TABLE ontology_i2.HistoryStatus WITH CHECK ADD CONSTRAINT CK_Managed3_NoGroupHistory
  CHECK(group_uid IS NULL AND scope_kind IN('record','dataset'));
 DROP TABLE ontology_i2.BindingRevision;
 DROP TABLE ontology_i2.ExecutionBinding;
 DROP TABLE ontology_i2.AssignmentRevision;
 DROP TABLE ontology_i2.UseCase;
 DROP TABLE ontology_i2.GroupHistory;
 DROP TABLE ontology_i2.ReleaseSource;
 DROP TABLE ontology_i2.Release;
 DROP TABLE ontology_i2.CalculationRun;
 EXEC sys.sp_executesql N'__V3_GUARD_PROCEDURE__';
 DECLARE @definition nvarchar(max),@begin int,@end int;
 DECLARE routine_transition CURSOR LOCAL FAST_FORWARD FOR SELECT name,definition FROM @modules ORDER BY name;
 OPEN routine_transition;
 FETCH NEXT FROM routine_transition INTO @tn,@definition;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @begin=CHARINDEX(N'CREATE PROCEDURE ontology_i2.'+@tn,@definition);
  IF @begin=0 OR CHARINDEX(N'CREATE PROCEDURE ontology_i2.'+@tn,@definition,@begin+1)<>0
   THROW 51070,'managed-retirement-module-shape-drift',1;
  SET @definition=STUFF(@definition,@begin,LEN(N'CREATE PROCEDURE'),N'CREATE OR ALTER PROCEDURE');
  IF @tn='ManagedInitializeImportCore'
  BEGIN
   SET @begin=CHARINDEX(N'    DECLARE @core TABLE(name sysname PRIMARY KEY);',@definition);
   SET @end=CHARINDEX(N'    INSERT ontology_i2.FormatRegistry',@definition);
   IF @begin=0 OR @end<=@begin THROW 51070,'managed-retirement-module-shape-drift',1;
   SET @definition=STUFF(@definition,@begin,@end-@begin,
    N'    EXEC ontology_i2.ManagedAssertV3EmptyCore @initial;'+NCHAR(10));
   SET @definition=REPLACE(@definition,N'managed-schema-inventory-v2-utf8-sql-json',
    N'managed-schema-inventory-v3-utf8-sql-json');
  END;
  SET @definition=REPLACE(@definition,N'ontology-managed-records-2',N'ontology-managed-records-3');
  EXEC sys.sp_executesql @definition;
  FETCH NEXT FROM routine_transition INTO @tn,@definition;
 END;
 CLOSE routine_transition;
 DEALLOCATE routine_transition;
 IF (SELECT COUNT(*) FROM OPENJSON(@approved,'$.v3_module_sha256'))<>4 OR EXISTS(
  SELECT 1 FROM OPENJSON(@approved,'$.v3_module_sha256') j
  LEFT JOIN sys.procedures p ON p.schema_id=SCHEMA_ID('ontology_i2') AND p.name=j.[key]
  LEFT JOIN sys.sql_modules m ON m.object_id=p.object_id WHERE m.definition IS NULL
  OR LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
   CONVERT(varchar(max),m.definition COLLATE Latin1_General_100_BIN2_UTF8))),2))<>j.value)
  THROW 51070,'managed-retirement-v3-module-mismatch',1;
 EXEC sys.sp_executesql N'SELECT @v=__V3_INVENTORY__',N'@v nvarchar(max) OUTPUT',@inventory OUTPUT;
 IF LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
  CONVERT(varchar(max),@inventory COLLATE Latin1_General_100_BIN2_UTF8))),2))
   <>JSON_VALUE(@approved,'$.v3_schema_sha256')
  THROW 51070,'managed-retirement-v3-schema-mismatch',1;
 -- Recheck all 23 empty, the eight absent, constraints, protected/Demo state,
 -- and the final V3 definition inventory under the SAME serialized transaction.
 SET @initial=JSON_MODIFY(@approved,'$.schema_fingerprint_method','managed-schema-inventory-v3-utf8-sql-json');
 SET @initial=JSON_MODIFY(@initial,'$.physical_schema_fingerprint',JSON_VALUE(@approved,'$.v3_schema_sha256'));
 EXEC ontology_i2.ManagedAssertV3EmptyCore @initial;
 COMMIT TRANSACTION;
 SELECT 'ontology-managed-records-3' AS physical_schema_version,
  JSON_VALUE(@approved,'$.v3_schema_sha256') AS physical_schema_fingerprint;
END TRY
BEGIN CATCH
 IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
 THROW;
END CATCH;
