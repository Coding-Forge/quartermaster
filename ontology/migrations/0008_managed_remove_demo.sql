/*
 VERSION: ontology-managed-demo-cleanup-v1. Exact-seven, separate from 0007.
 SOURCE TEMPLATE ONLY: managed_demo_cleanup.render_demo_cleanup supplies five
 source-owned markers; one bound parameter is canonical plan JSON, not SQL.

 OFFLINE-AUTHORED; NO LIVE APPROVAL IS SUPPLIED BY THIS SOURCE.
 Rendering requires a qualified external verifier to authenticate exact plan,
 observation and rendered-SQL approval. Execute ONLY the returned SQL with its
 returned bound parameter, unchanged, in one batch/session after that approval.
 No startup installer, public route or automatic execution/retry exists.

 External operator prerequisites: authenticate exact approval and freshness,
 full metadata/actual target identity,
 durable lossless archives of ALL seven definitions/rows with independently
 verified restore, external/dynamic consumer retirement and exclusive writer/DDL
 maintenance. Preparation references and hashes are NOT authenticated approval;
 this SQL does NOT implement an approval service or a backup/restore service.
 SQL/DDL transaction semantics require independent platform qualification.
 On success, guards reconcile retained definitions and protected bytes BEFORE
 COMMIT; on failure the transaction rolls back. The operator must independently
 capture postcommit readback before declaring success or initializing anything.
 Neither sys dependencies nor absence of references proves no dynamic consumers.

 Sequence: separately complete 0007; cleanup empty v3 BEFORE first initialization;
 postcommit readback/reconciliation; re-capture initialization fingerprints with
 seven absent Demo baselines. No populated-store support, adoption or retry.
 Lost/failed outcome requires reconciliation, never rerun or automatic restore.
 No DELETE/TRUNCATE, wildcard, CASCADE, grants, routine edits or protected DML.
 SQL JSON hashes: SHA2_256 of UTF-8 Latin1_General_100_BIN2_UTF8 bytes.
 SourceCatalog guard hashes every column as binary, in PK order, plus row/byte
 totals, using the existing preserved-table method before AND after. External
 custody must also retain exact original SourceCatalog bytes for independent
 readback; a digest alone is not a backup.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET LOCK_TIMEOUT 15000;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
DECLARE @approved nvarchar(max)=?;
IF @@TRANCOUNT<>0 OR ISNULL(ISJSON(@approved),0)<>1 OR DATALENGTH(@approved)>131072
 OR ISNULL(JSON_VALUE(@approved,'$.format'),'')<>'ontology-managed-demo-cleanup-v1'
 OR ISNULL(JSON_VALUE(@approved,'$.schema_name'),'')<>'ontology_i2'
 OR ISNULL(JSON_VALUE(@approved,'$.sequencing'),'')<>'after-0007-before-first-initialization'
 THROW 51080,'demo-cleanup-plan-invalid',1;

BEGIN TRY
 BEGIN TRANSACTION;
 DECLARE @lock int;
 EXEC @lock=sys.sp_getapplock @Resource='ontology-managed:maintenance-schema',
  @LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=15000;
 IF @lock<0 THROW 51080,'demo-cleanup-maintenance-lock-required',1;
 -- Cooperative application lock is NOT proof all external writers are stopped.
 -- The approved operator must also control DDL and noncooperating consumers.
 IF ISNULL(HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION'),0)<>1
  THROW 51080,'demo-cleanup-complete-metadata-required',1;
 DECLARE @captured datetimeoffset=TRY_CONVERT(datetimeoffset,JSON_VALUE(@approved,'$.captured_at')),
  @expires datetimeoffset=TRY_CONVERT(datetimeoffset,JSON_VALUE(@approved,'$.valid_until'));
 IF @captured IS NULL OR @expires IS NULL OR @captured>SYSUTCDATETIME()
  OR @expires<=SYSUTCDATETIME() OR @expires<=@captured
  OR DATEDIFF_BIG(millisecond,@captured,@expires)>300000
  THROW 51080,'demo-cleanup-fresh-evidence-required',1;
 DECLARE @purposes TABLE(name nvarchar(128) PRIMARY KEY);
 INSERT @purposes VALUES('exact-seven-removal'),('recovery-restored-and-durable'),
  ('external-and-dynamic-consumers-retired'),('exclusive-maintenance'),
  ('complete-metadata-and-exact-target'),('protected-source-catalog-bytes');
 IF (SELECT COUNT(*) FROM OPENJSON(@approved,'$.approval_references'))<>6
  OR EXISTS(SELECT 1 FROM @purposes p LEFT JOIN OPENJSON(@approved,'$.approval_references') j
   ON j.[key] COLLATE Latin1_General_100_BIN2=p.name
   WHERE j.type<>1 OR NULLIF(LTRIM(RTRIM(j.value)),'') IS NULL)
  THROW 51080,'demo-cleanup-evidence-references-required',1;
 -- This presence check is deliberately NOT called authentication.
 DECLARE @demo TABLE(name sysname PRIMARY KEY,rows_expected bigint);
 -- Fixed names, but no historical/default counts. Expected counts are loaded
 -- only from the authenticated plan after the preserved-baseline guard below.
 INSERT @demo VALUES('DemoRecord',NULL),('DemoCatalog',NULL),('DemoImportReceipt',NULL),
  ('DemoExtension',NULL),('DemoPublishedCatalog',NULL),('DemoPublicationEvent',NULL),
  ('DemoPublicationExtension',NULL);
 IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
   AND name COLLATE Latin1_General_100_BIN2 IN(SELECT name FROM @demo))<>7
  OR (SELECT COUNT(*) FROM OPENJSON(@approved,'$.recovery'))<>7
  OR EXISTS(SELECT 1 FROM @demo d LEFT JOIN OPENJSON(@approved,'$.recovery') r
   ON r.[key] COLLATE Latin1_General_100_BIN2=d.name WHERE r.type<>5 OR r.value IS NULL
   OR NULLIF(JSON_VALUE(r.value,'$.custody_reference'),'') IS NULL
   OR LEN(ISNULL(JSON_VALUE(r.value,'$.definitions_archive_sha256'),''))<>64
   OR LEN(ISNULL(JSON_VALUE(r.value,'$.rows_archive_sha256'),''))<>64
   OR LEN(ISNULL(JSON_VALUE(r.value,'$.restored_evidence_sha256'),''))<>64)
  THROW 51080,'demo-cleanup-exact-seven-recovery-required',1;

 -- Source-owned queries are loaded once, then reused before and after.
 DECLARE @schema_query nvarchar(max)=N'SELECT @v=__SCHEMA_VALUE__',
  @dependency_query nvarchar(max)=N'SELECT @v=__DEPENDENCY_VALUE__',
  @target_query nvarchar(max)=N'SELECT @v=__TARGET_VALUE__',
  @retained_query nvarchar(max)=N'SELECT @v=__RETAINED_VALUE__',
  @empty_guard nvarchar(max)=N'__EMPTY_GUARD__';
 DECLARE @initial nvarchar(max)=JSON_MODIFY(
  JSON_MODIFY(@approved,'$.schema_fingerprint_method','managed-schema-inventory-v3-utf8-sql-json'),
  '$.physical_schema_fingerprint',JSON_VALUE(@approved,'$.before_schema_sha256'));
 -- Enforces exact 23 empty core + 2 protected + optional seven, eight legacy
 -- tables absent, constraints trusted, full schema pin and all nine byte pins.
 EXEC sys.sp_executesql @empty_guard,N'@initial nvarchar(max)',@initial;
 -- The guard has validated all nine exact, unique baselines and their live
 -- row/byte/hash matches. Bind counts to those approved baselines, NOT to the
 -- live counts or the last historical observation. A changed baseline requires
 -- fresh matching capture, archive evidence and a newly approved plan hash.
 UPDATE d SET rows_expected=TRY_CONVERT(bigint,JSON_VALUE(b.value,'$.rows'))
  FROM @demo d JOIN OPENJSON(@approved,'$.preserved_tables') b
   ON b.[key] COLLATE Latin1_General_100_BIN2=d.name;
 IF EXISTS(SELECT 1 FROM @demo WHERE rows_expected IS NULL OR rows_expected NOT BETWEEN 0 AND 4096)
  THROW 51080,'demo-cleanup-approved-counts-required',1;

 DECLARE @fk TABLE(name sysname PRIMARY KEY,parent_name sysname,target_name sysname);
 INSERT @fk VALUES
  ('FK_DemoCatalog_Receipt','DemoCatalog','DemoImportReceipt'),
  ('FK_DemoImportReceipt_Extension','DemoImportReceipt','DemoExtension'),
  ('FK_DemoPublicationEvent_Extension','DemoPublicationEvent','DemoPublicationExtension'),
  ('FK_DemoPublishedCatalog_Extension','DemoPublishedCatalog','DemoPublicationExtension'),
  ('FK_DemoPublishedCatalog_Publication','DemoPublishedCatalog','DemoPublicationEvent'),
  ('FK_DemoPublishedCatalog_Review','DemoPublishedCatalog','DemoPublicationEvent'),
  ('FK_DemoPublishedCatalog_Validation','DemoPublishedCatalog','DemoPublicationEvent'),
  ('FK_DemoRecord_Catalog','DemoRecord','DemoCatalog'),
  ('FK_DemoRecord_Receipt','DemoRecord','DemoImportReceipt');
 DECLARE @actual_fk TABLE(name sysname,parent_name sysname,target_name sysname,
  parent_schema sysname,target_schema sysname);
 INSERT @actual_fk SELECT f.name,p.name,r.name,SCHEMA_NAME(p.schema_id),SCHEMA_NAME(r.schema_id)
  FROM sys.foreign_keys f JOIN sys.tables p ON p.object_id=f.parent_object_id
  JOIN sys.tables r ON r.object_id=f.referenced_object_id
  WHERE (p.schema_id=SCHEMA_ID('ontology_i2') AND p.name IN(SELECT name FROM @demo))
   OR (r.schema_id=SCHEMA_ID('ontology_i2') AND r.name IN(SELECT name FROM @demo));
 IF (SELECT COUNT(*) FROM @actual_fk)<>9
  OR EXISTS(SELECT 1 FROM @actual_fk a LEFT JOIN @fk f
   ON a.name COLLATE Latin1_General_100_BIN2=f.name
    AND a.parent_name COLLATE Latin1_General_100_BIN2=f.parent_name
    AND a.target_name COLLATE Latin1_General_100_BIN2=f.target_name
   WHERE f.name IS NULL OR a.parent_schema COLLATE Latin1_General_100_BIN2<>'ontology_i2'
    OR a.target_schema COLLATE Latin1_General_100_BIN2<>'ontology_i2')
  THROW 51080,'demo-cleanup-unexpected-foreign-key',1;
 DECLARE @tr TABLE(name sysname PRIMARY KEY,parent_name sysname);
 INSERT @tr VALUES('TR_DemoPublicationExtension_AppendOnly','DemoPublicationExtension'),
  ('TR_DemoPublicationEvent_AppendOnly','DemoPublicationEvent'),
  ('TR_DemoPublishedCatalog_AppendOnly','DemoPublishedCatalog');
 IF (SELECT COUNT(*) FROM sys.triggers tr JOIN sys.tables t ON t.object_id=tr.parent_id
   WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @demo))<>3
  OR EXISTS(SELECT 1 FROM sys.triggers tr JOIN sys.tables t ON t.object_id=tr.parent_id
   LEFT JOIN @tr expected ON expected.name=tr.name COLLATE Latin1_General_100_BIN2
    AND expected.parent_name=t.name COLLATE Latin1_General_100_BIN2
   WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN(SELECT name FROM @demo)
    AND (expected.name IS NULL OR tr.is_disabled=1 OR tr.is_instead_of_trigger=1))
  THROW 51080,'demo-cleanup-unexpected-trigger',1;
 -- Only expressions owned by the seven, their exact three triggers, or CHECK
 -- constraints parented by those seven may touch Demo, and ALL references must
 -- resolve inside those seven. The schema pin above and dependency pin below
 -- bind CHECK definitions/dependencies before any drops. A CHECK is not a blanket
 -- exemption: any external/unresolved/cross-boundary reference still rejects.
 -- Dynamic/external consumer retirement remains external.
 IF EXISTS(
  SELECT 1 FROM sys.sql_expression_dependencies d
  LEFT JOIN sys.objects p ON p.object_id=d.referencing_id
  LEFT JOIN sys.objects r ON r.object_id=d.referenced_id
  WHERE (
   (r.schema_id=SCHEMA_ID('ontology_i2') AND r.name IN(SELECT name FROM @demo))
   OR (d.referenced_entity_name IN(SELECT name FROM @demo)
       AND (d.referenced_schema_name='ontology_i2' OR d.referenced_schema_name IS NULL))
   OR (p.schema_id=SCHEMA_ID('ontology_i2') AND
       (p.name IN(SELECT name FROM @demo) OR p.parent_object_id IN(
        SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
         AND name IN(SELECT name FROM @demo)))))
  AND (d.referenced_id IS NULL OR p.object_id IS NULL OR NOT(
   p.schema_id=SCHEMA_ID('ontology_i2')
   AND (p.name IN(SELECT name FROM @demo) OR p.name IN(SELECT name FROM @tr)
    OR EXISTS(SELECT 1 FROM sys.check_constraints ck
     JOIN sys.tables owner_table ON owner_table.object_id=ck.parent_object_id
     WHERE ck.object_id=p.object_id AND owner_table.schema_id=SCHEMA_ID('ontology_i2')
      AND owner_table.name IN(SELECT name FROM @demo)))
   AND r.schema_id=SCHEMA_ID('ontology_i2') AND r.name IN(SELECT name FROM @demo)
   AND d.referenced_server_name IS NULL AND d.referenced_database_name IS NULL)))
  OR EXISTS(SELECT 1 FROM sys.synonyms)
  THROW 51080,'demo-cleanup-unexpected-expression-or-synonym',1;

 DECLARE @v nvarchar(max),@hash char(64),@expected char(64),@q nvarchar(max),@kind sysname;
 DECLARE @pins TABLE(kind sysname PRIMARY KEY,query nvarchar(max),expected char(64));
 INSERT @pins VALUES
  ('target',@target_query,JSON_VALUE(@approved,'$.target_identity_sha256')),
  ('dependencies',@dependency_query,JSON_VALUE(@approved,'$.before_dependency_sha256')),
  ('retained',@retained_query,JSON_VALUE(@approved,'$.retained_definition_sha256'));
 DECLARE pins CURSOR LOCAL FAST_FORWARD FOR SELECT kind,query,expected FROM @pins ORDER BY kind;
 OPEN pins;
 FETCH NEXT FROM pins INTO @kind,@q,@expected;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @v=NULL;
  EXEC sys.sp_executesql @q,N'@v nvarchar(max) OUTPUT',@v OUTPUT;
  SET @hash=LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
   CONVERT(varchar(max),@v COLLATE Latin1_General_100_BIN2_UTF8))),2));
  IF @v IS NULL OR DATALENGTH(@v)>2097152 OR @expected IS NULL OR @hash<>@expected
   THROW 51080,'demo-cleanup-target-or-dependency-or-definition-drift',1;
  FETCH NEXT FROM pins INTO @kind,@q,@expected;
 END;
 CLOSE pins;
 DEALLOCATE pins;
 DECLARE @name sysname,@rows bigint,@count bigint;
 DECLARE counts CURSOR LOCAL FAST_FORWARD FOR SELECT name,rows_expected FROM @demo ORDER BY name;
 OPEN counts;
 FETCH NEXT FROM counts INTO @name,@rows;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @q=N'SELECT @n=COUNT_BIG(*) FROM ontology_i2.'+QUOTENAME(@name)
   +N' WITH(TABLOCKX,HOLDLOCK);';
  SET @count=NULL;
  EXEC sys.sp_executesql @q,N'@n bigint OUTPUT',@count OUTPUT;
  IF @count IS NULL OR @count<>@rows THROW 51080,'demo-cleanup-unexpected-rows',1;
  FETCH NEXT FROM counts INTO @name,@rows;
 END;
 CLOSE counts;
 DEALLOCATE counts;

 -- Fixed exact constraints/triggers only; no discovered identifier is dropped.
 ALTER TABLE ontology_i2.DemoCatalog DROP CONSTRAINT FK_DemoCatalog_Receipt;
 ALTER TABLE ontology_i2.DemoImportReceipt DROP CONSTRAINT FK_DemoImportReceipt_Extension;
 ALTER TABLE ontology_i2.DemoPublicationEvent DROP CONSTRAINT FK_DemoPublicationEvent_Extension;
 ALTER TABLE ontology_i2.DemoPublishedCatalog DROP CONSTRAINT FK_DemoPublishedCatalog_Extension;
 ALTER TABLE ontology_i2.DemoPublishedCatalog DROP CONSTRAINT FK_DemoPublishedCatalog_Publication;
 ALTER TABLE ontology_i2.DemoPublishedCatalog DROP CONSTRAINT FK_DemoPublishedCatalog_Review;
 ALTER TABLE ontology_i2.DemoPublishedCatalog DROP CONSTRAINT FK_DemoPublishedCatalog_Validation;
 ALTER TABLE ontology_i2.DemoRecord DROP CONSTRAINT FK_DemoRecord_Catalog;
 ALTER TABLE ontology_i2.DemoRecord DROP CONSTRAINT FK_DemoRecord_Receipt;
 DROP TRIGGER ontology_i2.TR_DemoPublicationExtension_AppendOnly;
 DROP TRIGGER ontology_i2.TR_DemoPublicationEvent_AppendOnly;
 DROP TRIGGER ontology_i2.TR_DemoPublishedCatalog_AppendOnly;
 DROP TABLE ontology_i2.DemoRecord;
 DROP TABLE ontology_i2.DemoCatalog;
 DROP TABLE ontology_i2.DemoImportReceipt;
 DROP TABLE ontology_i2.DemoExtension;
 DROP TABLE ontology_i2.DemoPublishedCatalog;
 DROP TABLE ontology_i2.DemoPublicationEvent;
 DROP TABLE ontology_i2.DemoPublicationExtension;

 IF EXISTS(SELECT 1 FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
   AND name IN(SELECT name FROM @demo))
  THROW 51080,'demo-cleanup-incomplete',1;
 -- Post guard still expects nine entries: replace seven with explicit absent
 -- baselines, NEVER adjust the two protected row/byte/hash baselines.
 DECLARE absent_baselines CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @demo ORDER BY name;
 OPEN absent_baselines;
 FETCH NEXT FROM absent_baselines INTO @name;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @initial=JSON_MODIFY(@initial,'$.preserved_tables.'+@name,
   JSON_QUERY(N'{"present":false,"rows":null,"bytes":null,"sha256":null}'));
  FETCH NEXT FROM absent_baselines INTO @name;
 END;
 CLOSE absent_baselines;
 DEALLOCATE absent_baselines;
 SET @initial=JSON_MODIFY(@initial,'$.physical_schema_fingerprint',
  JSON_VALUE(@approved,'$.after_schema_sha256'));
 EXEC sys.sp_executesql @empty_guard,N'@initial nvarchar(max)',@initial;
 -- Full post-schema guard covers retained modules, permissions and constraints;
 -- separate retained definition comparison cannot hide changes in Demo removal.
 UPDATE @pins SET expected=JSON_VALUE(@approved,'$.after_dependency_sha256')
  WHERE kind='dependencies';
 DECLARE post_pins CURSOR LOCAL FAST_FORWARD FOR SELECT kind,query,expected FROM @pins ORDER BY kind;
 OPEN post_pins;
 FETCH NEXT FROM post_pins INTO @kind,@q,@expected;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @v=NULL;
  EXEC sys.sp_executesql @q,N'@v nvarchar(max) OUTPUT',@v OUTPUT;
  SET @hash=LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
   CONVERT(varchar(max),@v COLLATE Latin1_General_100_BIN2_UTF8))),2));
  IF @v IS NULL OR DATALENGTH(@v)>2097152 OR @expected IS NULL OR @hash<>@expected
   THROW 51080,'demo-cleanup-postcondition-drift',1;
  FETCH NEXT FROM post_pins INTO @kind,@q,@expected;
 END;
 CLOSE post_pins;
 DEALLOCATE post_pins;
 IF @expires<=SYSUTCDATETIME() THROW 51080,'demo-cleanup-maintenance-evidence-expired',1;
 IF @@TRANCOUNT<>1 OR XACT_STATE()<>1
  THROW 51080,'demo-cleanup-committable-transaction-required',1;
 COMMIT TRANSACTION;
 SELECT 'ontology-managed-demo-cleanup-v1' AS cleanup_format,
  'committed-requires-independent-readback' AS outcome,
  JSON_VALUE(@approved,'$.target_identity_sha256') AS target_identity_sha256,
  JSON_VALUE(@approved,'$.after_schema_sha256') AS physical_schema_fingerprint,
  JSON_VALUE(@approved,'$.after_dependency_sha256') AS dependency_fingerprint;
END TRY
BEGIN CATCH
 IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
 THROW;
END CATCH;
