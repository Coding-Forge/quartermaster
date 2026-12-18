"""Source-owned inventories/guards for the separately approved empty v3 store."""

CORE_TABLES = (
    "FormatRegistry", "StoreState", "ChangeSet", "AuditTarget", "MutationReceipt",
    "SourceIdentity", "CatalogVersion", "CatalogRevision", "RecordContract",
    "SourceSnapshot", "Dataset", "DatasetState", "IngestRun", "ManagedRecord",
    "RecordRevision", "RecordSegment", "RelationshipEndpoint", "EvidenceLink",
    "DatasetRecord", "DatasetMember", "HistoryStatus", "Catalog", "DefinitionIdentity",
)
RETIRED_TABLES = (
    "BindingRevision", "ExecutionBinding", "AssignmentRevision", "UseCase",
    "GroupHistory", "ReleaseSource", "Release", "CalculationRun",
)
PROTECTED_TABLES = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
DEMO_TABLES = (
    "DemoRecord", "DemoCatalog", "DemoImportReceipt", "DemoExtension",
    "DemoPublishedCatalog", "DemoPublicationEvent", "DemoPublicationExtension",
)
ALLOWED_TABLES = CORE_TABLES + PROTECTED_TABLES + DEMO_TABLES


def names_sql(names):
    if not set(names) <= set(ALLOWED_TABLES + RETIRED_TABLES):
        raise ValueError("unsupported schema inventory")
    return ",".join("'" + name + "'" for name in names)


def inventory_value(names, *, complete):
    names = names_sql(names)
    column_details = """
 ,SCHEMA_NAME(ty.schema_id) AS type_schema,c.is_identity,c.is_computed,
 OBJECT_DEFINITION(c.default_object_id) AS default_definition,
 cc.definition AS computed_definition,cc.is_persisted,
 CONVERT(nvarchar(128),idc.seed_value) AS identity_seed,
 CONVERT(nvarchar(128),idc.increment_value) AS identity_increment
""" if complete else ""
    column_joins = """
 LEFT JOIN sys.computed_columns cc ON cc.object_id=c.object_id AND cc.column_id=c.column_id
 LEFT JOIN sys.identity_columns idc ON idc.object_id=c.object_id AND idc.column_id=c.column_id
""" if complete else ""
    fk_details = " SCHEMA_NAME(pt.schema_id) AS parent_schema,f.name AS constraint_name," if complete else ""
    fk_filter = ("""
 OR (rt.schema_id=SCHEMA_ID('ontology_i2') AND rt.name IN (""" + names + "))") if complete else ""
    index_details = """
 ,i.type_desc,i.is_unique_constraint,i.is_hypothetical,i.has_filter,ic.is_descending_key
""" if complete else ""
    extra = """
 ,JSON_QUERY((SELECT t.name AS table_name,tr.name AS trigger_name,tr.is_disabled,
 tr.is_instead_of_trigger,m.definition
 FROM sys.triggers tr JOIN sys.tables t ON t.object_id=tr.parent_id
 JOIN sys.sql_modules m ON m.object_id=tr.object_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2')
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,tr.name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS triggers
 ,JSON_QUERY((SELECT p.name AS procedure_name,m.definition
 FROM sys.procedures p JOIN sys.sql_modules m ON m.object_id=p.object_id
 WHERE p.schema_id=SCHEMA_ID('ontology_i2')
 ORDER BY p.name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS modules
 ,JSON_QUERY((SELECT o.name AS object_name,dp.class,dp.major_id,dp.minor_id,
 dp.grantee_principal_id,dp.grantor_principal_id,dp.type,dp.state
 FROM sys.database_permissions dp LEFT JOIN sys.objects o ON o.object_id=dp.major_id
 WHERE (dp.class=1 AND o.schema_id=SCHEMA_ID('ontology_i2'))
 OR (dp.class=3 AND dp.major_id=SCHEMA_ID('ontology_i2'))
 ORDER BY dp.class,dp.major_id,dp.minor_id,dp.grantee_principal_id,dp.grantor_principal_id,dp.type
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS permissions
 ,JSON_QUERY((SELECT SCHEMA_NAME(o.schema_id) AS parent_schema,o.name AS parent_name,
 d.referenced_server_name,d.referenced_database_name,d.referenced_schema_name,
 d.referenced_entity_name,d.referenced_id,d.is_schema_bound_reference,
 d.is_caller_dependent,d.is_ambiguous
 FROM sys.sql_expression_dependencies d JOIN sys.objects o ON o.object_id=d.referencing_id
 LEFT JOIN sys.objects r ON r.object_id=d.referenced_id
 WHERE o.schema_id=SCHEMA_ID('ontology_i2') OR r.schema_id=SCHEMA_ID('ontology_i2')
 OR d.referenced_schema_name='ontology_i2'
 ORDER BY o.schema_id,o.name,d.referenced_server_name,d.referenced_database_name,
 d.referenced_schema_name,d.referenced_entity_name,d.referenced_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS dependencies
""" if complete else ""
    return """
(SELECT
 JSON_QUERY((SELECT t.name AS table_name,c.name AS column_name,c.column_id,
 ty.name AS type_name,c.max_length,c.precision,c.scale,c.is_nullable,c.collation_name
""" + column_details + """
 FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
 JOIN sys.types ty ON ty.user_type_id=c.user_type_id
""" + column_joins + """
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + names + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,c.column_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS columns,
 JSON_QUERY((SELECT """ + fk_details + """ pt.name AS parent_table,pc.name AS parent_column,
 SCHEMA_NAME(rt.schema_id) AS target_schema,
 rt.name AS target_table,rc.name AS target_column,fc.constraint_column_id,
 f.is_disabled,f.is_not_trusted,f.delete_referential_action,f.update_referential_action
 FROM sys.foreign_keys f JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=f.object_id
 JOIN sys.tables pt ON pt.object_id=f.parent_object_id
 JOIN sys.tables rt ON rt.object_id=f.referenced_object_id
 JOIN sys.columns pc ON pc.object_id=pt.object_id AND pc.column_id=fc.parent_column_id
 JOIN sys.columns rc ON rc.object_id=rt.object_id AND rc.column_id=fc.referenced_column_id
 WHERE (pt.schema_id=SCHEMA_ID('ontology_i2') AND pt.name IN (""" + names + """))
""" + fk_filter + """
 ORDER BY pt.schema_id,pt.name COLLATE Latin1_General_100_BIN2,f.name COLLATE Latin1_General_100_BIN2,
 fc.constraint_column_id FOR JSON PATH,INCLUDE_NULL_VALUES)) AS foreign_keys,
 JSON_QUERY((SELECT t.name AS table_name,k.definition,k.is_disabled,k.is_not_trusted
 FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + names + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,k.name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS checks,
 JSON_QUERY((SELECT t.name AS table_name,i.name AS index_name,i.is_unique,i.is_primary_key,i.is_disabled,
 i.filter_definition,c.name AS column_name,ic.key_ordinal,ic.is_included_column
""" + index_details + """
 FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
 JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
 JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + names + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,i.name COLLATE Latin1_General_100_BIN2,ic.index_column_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS indexes
""" + extra + " FOR JSON PATH,WITHOUT_ARRAY_WRAPPER)"


V3_INVENTORY_VALUE = inventory_value(ALLOWED_TABLES, complete=True)
SCHEMA_INVENTORY_SQL = (
    "SELECT CASE WHEN DATALENGTH(CONVERT(varchar(max),v.inventory "
    "COLLATE Latin1_General_100_BIN2_UTF8))<=1048576 THEN v.inventory END AS inventory_json "
    "FROM(SELECT " + V3_INVENTORY_VALUE + " AS inventory)v"
)
V2_INVENTORY_VALUE = inventory_value(CORE_TABLES + RETIRED_TABLES, complete=False)
DEPENDENCY_VALUE = """
(SELECT JSON_QUERY((SELECT SCHEMA_NAME(p.schema_id) AS parent_schema,p.name AS parent_name,
 f.name AS constraint_name,SCHEMA_NAME(r.schema_id) AS target_schema,r.name AS target_name,
 pc.name AS parent_column,rc.name AS target_column,k.constraint_column_id,
 f.is_disabled,f.is_not_trusted
 FROM sys.foreign_keys f JOIN sys.foreign_key_columns k ON k.constraint_object_id=f.object_id
 JOIN sys.tables p ON p.object_id=f.parent_object_id JOIN sys.tables r ON r.object_id=f.referenced_object_id
 JOIN sys.columns pc ON pc.object_id=p.object_id AND pc.column_id=k.parent_column_id
 JOIN sys.columns rc ON rc.object_id=r.object_id AND rc.column_id=k.referenced_column_id
 WHERE p.schema_id=SCHEMA_ID('ontology_i2') OR r.schema_id=SCHEMA_ID('ontology_i2')
 ORDER BY p.schema_id,p.name,f.name,k.constraint_column_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS foreign_keys,
 JSON_QUERY((SELECT SCHEMA_NAME(o.schema_id) AS parent_schema,o.name AS parent_name,
 d.referenced_server_name,d.referenced_database_name,d.referenced_schema_name,
 d.referenced_entity_name,d.referenced_id,d.is_schema_bound_reference,
 d.is_caller_dependent,d.is_ambiguous
 FROM sys.sql_expression_dependencies d JOIN sys.objects o ON o.object_id=d.referencing_id
 LEFT JOIN sys.objects r ON r.object_id=d.referenced_id
 WHERE o.schema_id=SCHEMA_ID('ontology_i2') OR r.schema_id=SCHEMA_ID('ontology_i2')
 OR d.referenced_schema_name='ontology_i2'
 ORDER BY o.schema_id,o.name,d.referenced_server_name,d.referenced_database_name,
 d.referenced_schema_name,d.referenced_entity_name,d.referenced_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS expressions,
 JSON_QUERY((SELECT SCHEMA_NAME(o.schema_id) AS schema_name,o.name,o.type,m.definition
 FROM sys.objects o JOIN sys.sql_modules m ON m.object_id=o.object_id
 WHERE o.schema_id=SCHEMA_ID('ontology_i2') ORDER BY o.name
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS modules
 FOR JSON PATH,WITHOUT_ARRAY_WRAPPER)
"""

# @initial is a bound approved descriptor. Identifiers come only from the fixed
# allowlist and QUOTENAME(sys metadata); no caller-supplied SQL/identifier exists.
PRESERVED_GUARD_SQL = """
DECLARE @preserve TABLE(name sysname PRIMARY KEY);
INSERT @preserve VALUES """ + ",".join("('" + n + "')" for n in PROTECTED_TABLES + DEMO_TABLES) + """;
IF (SELECT COUNT(*) FROM OPENJSON(@initial,'$.preserved_tables'))<>9
 OR (SELECT COUNT(DISTINCT [key] COLLATE Latin1_General_100_BIN2)
     FROM OPENJSON(@initial,'$.preserved_tables'))<>9
 OR EXISTS(SELECT 1 FROM OPENJSON(@initial,'$.preserved_tables') p
 WHERE p.[key] COLLATE Latin1_General_100_BIN2 NOT IN(SELECT name FROM @preserve) OR p.type<>5)
 THROW 51064,'managed-preserved-baseline-invalid',1;
DECLARE @pn sysname,@pq nvarchar(max),@pk nvarchar(max),@cols nvarchar(max),@sizes nvarchar(max),
 @row_count bigint,@byte_count bigint,@data_hash char(64),@present bit,@baseline nvarchar(max);
DECLARE preserve_tables CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @preserve ORDER BY name;
OPEN preserve_tables;
FETCH NEXT FROM preserve_tables INTO @pn;
WHILE @@FETCH_STATUS=0
BEGIN
 SET @baseline=NULL;
 SELECT @baseline=value FROM OPENJSON(@initial,'$.preserved_tables') WHERE [key]=@pn;
 SET @present=CASE WHEN OBJECT_ID(N'ontology_i2.'+QUOTENAME(@pn),'U') IS NULL THEN 0 ELSE 1 END;
 IF @baseline IS NULL OR ISNULL(JSON_VALUE(@baseline,'$.present'),'') NOT IN('true','false')
  OR @present<>CASE JSON_VALUE(@baseline,'$.present') WHEN 'true' THEN 1 ELSE 0 END
  OR (@pn IN('SourceCatalogArtifact','SourceCatalogImportReceipt') AND @present<>1)
  THROW 51064,'managed-preserved-baseline-mismatch',1;
 IF (SELECT COUNT(*) FROM OPENJSON(@baseline))<>4
  OR (SELECT COUNT(DISTINCT [key] COLLATE Latin1_General_100_BIN2) FROM OPENJSON(@baseline))<>4
  OR EXISTS(SELECT 1 FROM OPENJSON(@baseline)
    WHERE [key] COLLATE Latin1_General_100_BIN2 NOT IN('present','rows','bytes','sha256')
    OR ([key]='present' AND type<>3)
    OR (@present=1 AND [key] IN('rows','bytes') AND type<>2)
    OR (@present=1 AND [key]='sha256' AND type<>1))
  THROW 51064,'managed-preserved-baseline-invalid',1;
 IF @present=1
 BEGIN
  IF TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.rows')) IS NULL
   OR TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.bytes')) IS NULL
   OR TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.rows')) NOT BETWEEN 0 AND 4096
   OR TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.bytes')) NOT BETWEEN 0 AND 8388608
   OR LEN(ISNULL(JSON_VALUE(@baseline,'$.sha256'),''))<>64
   OR JSON_VALUE(@baseline,'$.sha256') COLLATE Latin1_General_100_BIN2 LIKE '%[^0-9a-f]%'
   THROW 51064,'managed-preserved-baseline-invalid',1;
  SELECT @pk=STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(c.name)),N',')
   WITHIN GROUP(ORDER BY ic.key_ordinal)
   FROM sys.indexes i JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
   JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
   WHERE i.object_id=OBJECT_ID(N'ontology_i2.'+QUOTENAME(@pn)) AND i.is_primary_key=1 AND i.is_disabled=0;
  SELECT @cols=STRING_AGG(CONVERT(nvarchar(max),N'CONVERT(varbinary(max),'+QUOTENAME(name)+N') AS '
      +QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
   @sizes=STRING_AGG(CONVERT(nvarchar(max),N'CONVERT(bigint,COALESCE(DATALENGTH('+QUOTENAME(name)
      +N'),0))'),N'+') WITHIN GROUP(ORDER BY column_id)
   FROM sys.columns WHERE object_id=OBJECT_ID(N'ontology_i2.'+QUOTENAME(@pn));
  IF @pk IS NULL OR @cols IS NULL THROW 51064,'managed-preserved-baseline-mismatch',1;
  SET @pq=N'SELECT @n=COUNT_BIG(*),@b=COALESCE(SUM('+@sizes+N'),0) FROM ontology_i2.'
   +QUOTENAME(@pn)+N' WITH(TABLOCKX,HOLDLOCK);';
  EXEC sys.sp_executesql @pq,N'@n bigint OUTPUT,@b bigint OUTPUT',@row_count OUTPUT,@byte_count OUTPUT;
  IF @row_count<>TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.rows'))
   OR @byte_count<>TRY_CONVERT(bigint,JSON_VALUE(@baseline,'$.bytes'))
   OR @row_count>4096 OR @byte_count>8388608
   THROW 51064,'managed-preserved-baseline-mismatch',1;
  SET @pq=N'SELECT @h=LOWER(CONVERT(char(64),HASHBYTES(''SHA2_256'',CONVERT(varbinary(max),'
   +N'CONVERT(varchar(max),(SELECT '+@cols+N' FROM ontology_i2.'+QUOTENAME(@pn)
   +N' ORDER BY '+@pk+N' FOR JSON PATH,INCLUDE_NULL_VALUES) COLLATE Latin1_General_100_BIN2_UTF8))),2));';
  EXEC sys.sp_executesql @pq,N'@h char(64) OUTPUT',@data_hash OUTPUT;
  IF @data_hash<>JSON_VALUE(@baseline,'$.sha256') THROW 51064,'managed-preserved-baseline-mismatch',1;
 END
 ELSE IF EXISTS(SELECT 1 FROM OPENJSON(@baseline) WHERE [key] IN('rows','bytes','sha256') AND type<>0)
  THROW 51064,'managed-preserved-baseline-invalid',1;
 FETCH NEXT FROM preserve_tables INTO @pn;
END;
CLOSE preserve_tables;
DEALLOCATE preserve_tables;
"""


V3_EMPTY_GUARD_SQL = """
IF @@TRANCOUNT<>1 OR XACT_STATE()<>1 THROW 51064,'managed-transaction-required',1;
IF ISNULL(JSON_VALUE(@initial,'$.schema_fingerprint_method'),'')<>'managed-schema-inventory-v3-utf8-sql-json'
 OR LEN(ISNULL(JSON_VALUE(@initial,'$.physical_schema_fingerprint'),''))<>64
 OR JSON_VALUE(@initial,'$.physical_schema_fingerprint') COLLATE Latin1_General_100_BIN2 LIKE '%[^0-9a-f]%'
 THROW 51064,'managed-initial-schema-incompatible',1;
DECLARE @core TABLE(name sysname PRIMARY KEY);
INSERT @core VALUES """ + ",".join("('" + n + "')" for n in CORE_TABLES) + """;
IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
 AND name IN(SELECT name FROM @core))<>23
 OR (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
 AND name IN('SourceCatalogArtifact','SourceCatalogImportReceipt'))<>2
 OR EXISTS(SELECT 1 FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')
 AND name NOT IN(""" + names_sql(ALLOWED_TABLES) + """))
 THROW 51064,'managed-initial-schema-incompatible',1;
DECLARE @tn sysname,@tq nvarchar(max);
DECLARE empty_tables CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @core ORDER BY name;
OPEN empty_tables;
FETCH NEXT FROM empty_tables INTO @tn;
WHILE @@FETCH_STATUS=0
BEGIN
 SET @tq=N'IF EXISTS(SELECT 1 FROM ontology_i2.'+QUOTENAME(@tn)
  +N' WITH(TABLOCKX,HOLDLOCK)) THROW 51064,''managed-initial-core-not-empty'',1;';
 EXEC sys.sp_executesql @tq;
 FETCH NEXT FROM empty_tables INTO @tn;
END;
CLOSE empty_tables;
DEALLOCATE empty_tables;
IF EXISTS(SELECT 1 FROM sys.foreign_keys WHERE (parent_object_id IN(
 SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2'))
 OR referenced_object_id IN(SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')))
 AND (is_disabled=1 OR is_not_trusted=1))
 OR EXISTS(SELECT 1 FROM sys.check_constraints WHERE parent_object_id IN(
 SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2'))
 AND (is_disabled=1 OR is_not_trusted=1))
 OR EXISTS(SELECT 1 FROM sys.indexes WHERE object_id IN(
 SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')) AND is_unique=1 AND is_disabled=1)
 THROW 51064,'managed-initial-schema-incompatible',1;
DECLARE @schema_inventory nvarchar(max)=""" + V3_INVENTORY_VALUE + """;
IF LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
 CONVERT(varchar(max),@schema_inventory COLLATE Latin1_General_100_BIN2_UTF8))),2))
 <>JSON_VALUE(@initial,'$.physical_schema_fingerprint')
 THROW 51064,'managed-initial-schema-incompatible',1;
""" + PRESERVED_GUARD_SQL
