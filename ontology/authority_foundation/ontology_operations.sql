/*
 Additive af2-ontology-operations-1 extension of the EXISTING AF2 journal.
 AUTHORING ONLY. Separate approved custody installation/qualification required.
 No grants, deployment pins, genesis, target initialization or activation.
 Never grant WriteOntologyEvent or direct table DML.
*/
CREATE TABLE authority_foundation.OntologyIntent (
    OperationId uniqueidentifier NOT NULL PRIMARY KEY,
    PrepareSequence int NOT NULL UNIQUE REFERENCES authority_foundation.JournalEvent(Sequence),
    InitiatingTenantId uniqueidentifier NOT NULL,
    InitiatingOid uniqueidentifier NOT NULL,
    Operation varchar(64) NOT NULL CHECK (Operation IN
        ('ontology.import-dataset','ontology.save-catalog','ontology.copy-catalog-version')),
    BindingHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    RequestHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    IntentHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    IntentSha256 char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    IntentLength int NOT NULL CHECK (IntentLength BETWEEN 1 AND 1048576),
    IntentBytes varbinary(max) NOT NULL,
    CHECK (DATALENGTH(IntentBytes)=IntentLength),
    CHECK (PrepareSequence BETWEEN 2 AND 127)
);
GO
CREATE TRIGGER authority_foundation.OntologyIntentAppendOnly
ON authority_foundation.OntologyIntent INSTEAD OF UPDATE, DELETE
AS
BEGIN
    THROW 51120, 'AF2_ONTOLOGY_INTENT_APPEND_ONLY', 1;
END;
GO
CREATE PROCEDURE authority_foundation.ReadOntologyIntents
    @Tenant uniqueidentifier,@Oid uniqueidentifier,@Epoch uniqueidentifier,@Root char(64),
    @ExpectedExtensionSchemaHash char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 15000;
    SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC authority_foundation.AssertCaller @Tenant,@Oid,@Epoch,@Root;
        -- Independently pinned installed schema/reader boundary. No startup DDL
        -- or adoption of whatever schema a target happens to return.
        DECLARE @schema nvarchar(max)=(
          SELECT
          JSON_QUERY((SELECT t.name AS table_name,c.name AS column_name,c.column_id,
            SCHEMA_NAME(ty.schema_id) AS type_schema,ty.name AS type_name,
            c.max_length,c.precision,c.scale,c.is_nullable,c.collation_name,
            c.is_identity,c.is_computed,OBJECT_DEFINITION(c.default_object_id) AS default_definition
            FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
            JOIN sys.types ty ON ty.user_type_id=c.user_type_id
            WHERE t.schema_id=SCHEMA_ID('authority_foundation')
            ORDER BY t.name COLLATE Latin1_General_100_BIN2,c.column_id
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS columns,
          JSON_QUERY((SELECT SCHEMA_NAME(p.schema_id) AS parent_schema,p.name AS parent_name,
            f.name AS constraint_name,pc.name AS parent_column,
            SCHEMA_NAME(r.schema_id) AS target_schema,r.name AS target_name,rc.name AS target_column,
            k.constraint_column_id,f.is_disabled,f.is_not_trusted,
            f.delete_referential_action,f.update_referential_action
            FROM sys.foreign_keys f JOIN sys.foreign_key_columns k ON k.constraint_object_id=f.object_id
            JOIN sys.tables p ON p.object_id=f.parent_object_id JOIN sys.tables r ON r.object_id=f.referenced_object_id
            JOIN sys.columns pc ON pc.object_id=p.object_id AND pc.column_id=k.parent_column_id
            JOIN sys.columns rc ON rc.object_id=r.object_id AND rc.column_id=k.referenced_column_id
            WHERE p.schema_id=SCHEMA_ID('authority_foundation') OR r.schema_id=SCHEMA_ID('authority_foundation')
            ORDER BY p.schema_id,p.name,f.name,k.constraint_column_id
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS foreign_keys,
          JSON_QUERY((SELECT t.name AS table_name,k.name,k.definition,k.is_disabled,k.is_not_trusted
            FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
            WHERE t.schema_id=SCHEMA_ID('authority_foundation') ORDER BY t.name,k.name
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS checks,
          JSON_QUERY((SELECT t.name AS table_name,i.name,i.type_desc,i.is_unique,i.is_primary_key,
            i.is_unique_constraint,i.is_disabled,i.is_hypothetical,i.filter_definition,
            c.name AS column_name,ic.key_ordinal,ic.is_included_column,ic.is_descending_key
            FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
            JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE t.schema_id=SCHEMA_ID('authority_foundation') ORDER BY t.name,i.name,ic.index_column_id
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS indexes,
          JSON_QUERY((SELECT o.name,o.type,m.definition,tr.is_disabled
            FROM sys.objects o JOIN sys.sql_modules m ON m.object_id=o.object_id
            LEFT JOIN sys.triggers tr ON tr.object_id=o.object_id
            WHERE o.schema_id=SCHEMA_ID('authority_foundation') ORDER BY o.name
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS modules,
          JSON_QUERY((SELECT o.name AS object_name,dp.class,dp.major_id,dp.minor_id,
            dp.grantee_principal_id,dp.grantor_principal_id,dp.type,dp.state
            FROM sys.database_permissions dp LEFT JOIN sys.objects o ON o.object_id=dp.major_id
            WHERE (dp.class=1 AND o.schema_id=SCHEMA_ID('authority_foundation'))
             OR (dp.class=3 AND dp.major_id=SCHEMA_ID('authority_foundation'))
            ORDER BY dp.class,dp.major_id,dp.minor_id,dp.grantee_principal_id,dp.grantor_principal_id,dp.type
            FOR JSON PATH,INCLUDE_NULL_VALUES)) AS permissions
          FOR JSON PATH,WITHOUT_ARRAY_WRAPPER);
        IF @ExpectedExtensionSchemaHash IS NULL OR LEN(@ExpectedExtensionSchemaHash)<>64
          OR LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varbinary(max),
             CONVERT(varchar(max),@schema COLLATE Latin1_General_100_BIN2_UTF8))),2))
             <>@ExpectedExtensionSchemaHash
          OR EXISTS(SELECT 1 FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id
             WHERE t.schema_id=SCHEMA_ID('authority_foundation') AND (f.is_disabled=1 OR f.is_not_trusted=1))
          OR EXISTS(SELECT 1 FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
             WHERE t.schema_id=SCHEMA_ID('authority_foundation') AND (k.is_disabled=1 OR k.is_not_trusted=1))
          OR EXISTS(SELECT 1 FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
             WHERE t.schema_id=SCHEMA_ID('authority_foundation') AND i.is_unique=1 AND i.is_disabled=1)
          OR EXISTS(SELECT 1 FROM sys.triggers tr JOIN sys.objects o ON o.object_id=tr.parent_id
             WHERE o.schema_id=SCHEMA_ID('authority_foundation') AND tr.is_disabled=1)
          THROW 51129,'AF2_ONTOLOGY_EXTENSION_SCHEMA_UNQUALIFIED',1;
        IF EXISTS(SELECT 1 FROM authority_foundation.OntologyIntent i
            LEFT JOIN authority_foundation.JournalEvent e ON e.Sequence=i.PrepareSequence
            WHERE e.Sequence IS NULL OR e.OperationId<>i.OperationId OR e.Phase<>'prepare'
                OR e.ActorTenantId<>i.InitiatingTenantId OR e.ActorOid<>i.InitiatingOid
                OR e.RequestHash<>i.RequestHash OR e.IntentHash<>i.IntentHash
                OR JSON_VALUE(e.CanonicalEvent,'$.format')<>'af2-ontology-operations-1'
                OR i.IntentLength<>DATALENGTH(i.IntentBytes)
                OR i.IntentSha256<>LOWER(CONVERT(varchar(64),HASHBYTES('SHA2_256',i.IntentBytes),2))
                OR i.BindingHash<>JSON_VALUE(e.CanonicalEvent,'$.intent.binding_hash')
                OR i.IntentSha256<>JSON_VALUE(e.CanonicalEvent,'$.intent.sha256'))
            THROW 51121, 'AF2_ONTOLOGY_INTENT_MISMATCH', 1;
        SELECT TOP(33)
            LOWER(CONVERT(char(36),OperationId)) AS operation_id,
            PrepareSequence AS prepare_sequence,
            LOWER(CONVERT(char(36),InitiatingTenantId)) AS tenant_id,
            LOWER(CONVERT(char(36),InitiatingOid)) AS oid,
            Operation AS operation,BindingHash AS binding_hash,RequestHash AS request_hash,
            IntentHash AS intent_hash,IntentSha256 AS sha256,IntentLength AS length,
            CASE WHEN DATALENGTH(IntentBytes)<=1048576 THEN IntentBytes END AS intent_bytes
        FROM authority_foundation.OntologyIntent WITH(HOLDLOCK) ORDER BY PrepareSequence;
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO
CREATE PROCEDURE authority_foundation.WriteOntologyEvent
    @Tenant uniqueidentifier,@Oid uniqueidentifier,@Epoch uniqueidentifier,@Root char(64),
    @Event varchar(max),@Phase varchar(8),@Intent varbinary(max)=NULL,
    @ClosureProof varbinary(max)=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 15000;
    SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC authority_foundation.AssertCaller @Tenant,@Oid,@Epoch,@Root;
        IF @Phase NOT IN ('prepare','commit','abort') OR ISJSON(@Event)<>1
            OR DATALENGTH(@Event)>49152
            OR JSON_VALUE(@Event,'$.format')<>'af2-ontology-operations-1'
            OR JSON_VALUE(@Event,'$.physical_id')<>'authority-foundation-1'
            OR JSON_VALUE(@Event,'$.phase')<>@Phase
            OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Event,'$.provider_epoch'))<>@Epoch
            OR JSON_VALUE(@Event,'$.root_hash')<>@Root
            OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Event,'$.actor_tenant_id'))<>@Tenant
            OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Event,'$.actor_oid'))<>@Oid
            THROW 51122, 'AF2_ONTOLOGY_EVENT_INVALID', 1;
        DECLARE @Seq int=CONVERT(int,JSON_VALUE(@Event,'$.sequence')),
            @Op uniqueidentifier=CONVERT(uniqueidentifier,JSON_VALUE(@Event,'$.operation_id')),
            @Before varchar(49152)=JSON_QUERY(@Event,'$.before'),
            @After varchar(49152)=JSON_QUERY(@Event,'$.after'),
            @Hash char(64)=JSON_VALUE(@Event,'$.event_hash'),
            @Request char(64)=JSON_VALUE(@Event,'$.request_hash'),
            @IntentHash char(64)=JSON_VALUE(@Event,'$.intent_hash'),
            @Policy varchar(32768)=JSON_QUERY(@Event,'$.after_policy'),
            @Current varchar(49152),@Receipt varchar(12288)=JSON_QUERY(@Event,'$.receipt');
        SELECT @Current=StateJson FROM authority_foundation.ProviderState WITH(UPDLOCK,HOLDLOCK)
            WHERE Singleton=1 AND ProviderEpoch=@Epoch;
        IF @Current IS NULL OR @Current<>@Before
            OR @Seq<>CONVERT(int,JSON_VALUE(@Current,'$.frontier.sequence'))+1
            OR @Seq>128
            OR JSON_VALUE(@Event,'$.prior_event_hash')<>JSON_VALUE(@Current,'$.frontier.event_hash')
            OR JSON_QUERY(@Event,'$.before_policy')<>@Policy
            OR @Policy<>(SELECT CanonicalPolicy FROM authority_foundation.ProviderPolicy
                WHERE Version=CONVERT(int,JSON_VALUE(@Current,'$.frontier.policy_version')))
            OR JSON_VALUE(@After,'$.frontier.policy_hash')<>JSON_VALUE(@Current,'$.frontier.policy_hash')
            OR JSON_VALUE(@After,'$.frontier.policy_version')<>JSON_VALUE(@Current,'$.frontier.policy_version')
            OR JSON_VALUE(@After,'$.target_root_hash')<>JSON_VALUE(@Current,'$.target_root_hash')
            OR JSON_VALUE(@After,'$.frontier.event_hash')<>@Hash
            OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@After,'$.frontier.provider_epoch'))<>@Epoch
            OR TRY_CONVERT(int,JSON_VALUE(@After,'$.frontier.sequence'))<>@Seq
            THROW 51123, 'AF2_ONTOLOGY_FRONTIER_CONFLICT', 1;
        IF @Phase='prepare'
        BEGIN
            IF @Intent IS NULL OR DATALENGTH(@Intent) NOT BETWEEN 1 AND 1048576
                OR JSON_VALUE(@Current,'$.pending_operation_id') IS NOT NULL
                OR TRY_CONVERT(int,JSON_VALUE(@After,'$.mutation_count'))<>
                    CONVERT(int,JSON_VALUE(@Current,'$.mutation_count'))+1
                OR TRY_CONVERT(int,JSON_VALUE(@After,'$.mutation_count'))>32 OR @Seq>127
                OR ISNULL(JSON_VALUE(@After,'$.pending_operation_id'),'')<>CONVERT(varchar(36),@Op)
                OR JSON_VALUE(@After,'$.fenced_mode')<>'pending' OR @Receipt IS NOT NULL
                OR EXISTS(SELECT 1 FROM authority_foundation.JournalEvent WHERE OperationId=@Op)
                OR DATALENGTH(@Intent)<>TRY_CONVERT(int,JSON_VALUE(@Event,'$.intent.length'))
                OR LOWER(CONVERT(varchar(64),HASHBYTES('SHA2_256',@Intent),2))<>
                    JSON_VALUE(@Event,'$.intent.sha256')
                THROW 51124, 'AF2_ONTOLOGY_PREPARE_CONFLICT', 1;
        END
        ELSE
        BEGIN
            IF TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Current,'$.pending_operation_id'))<>@Op
                OR JSON_VALUE(@After,'$.mutation_count')<>JSON_VALUE(@Current,'$.mutation_count')
                OR JSON_VALUE(@After,'$.pending_operation_id') IS NOT NULL
                OR JSON_VALUE(@After,'$.fenced_mode')<>'established' OR @Intent IS NOT NULL
                OR NOT EXISTS(SELECT 1 FROM authority_foundation.OntologyIntent
                    WHERE OperationId=@Op AND InitiatingTenantId=@Tenant AND InitiatingOid=@Oid
                    AND RequestHash=@Request AND IntentHash=@IntentHash
                    AND PrepareSequence=TRY_CONVERT(int,JSON_VALUE(@Event,'$.prepare_sequence')))
                THROW 51125, 'AF2_ONTOLOGY_TERMINAL_CONFLICT', 1;
            IF @Phase='abort'
            BEGIN
                IF @ClosureProof IS NULL OR DATALENGTH(@ClosureProof) NOT BETWEEN 1 AND 1048576
                    OR LOWER(CONVERT(varchar(64),HASHBYTES('SHA2_256',@ClosureProof),2))<>
                        JSON_VALUE(@Event,'$.closure_evidence.sha256')
                    THROW 51126, 'AF2_ONTOLOGY_CLOSURE_REQUIRED', 1;
                -- Only the independently qualified witness coordinator may
                -- reach this closed routine after native termination/locking
                -- verification. Caller booleans are not that qualification.
                INSERT authority_foundation.ConfirmedClosure(OperationId,PrepareSequence,
                    ActorTenantId,ActorOid,EvidenceReference,EvidenceHash)
                    VALUES(@Op,CONVERT(int,JSON_VALUE(@Event,'$.prepare_sequence')),@Tenant,@Oid,
                        JSON_VALUE(@Event,'$.closure_evidence.reference'),
                        JSON_VALUE(@Event,'$.closure_evidence.sha256'));
            END;
        END;
        INSERT authority_foundation.JournalEvent(Sequence,EventId,OperationId,Phase,ProviderEpoch,
            PriorEventHash,EventHash,ActorTenantId,ActorOid,RequestHash,IntentHash,RecordedUtc,CanonicalEvent)
            VALUES(@Seq,CONVERT(uniqueidentifier,JSON_VALUE(@Event,'$.event_id')),@Op,@Phase,@Epoch,
                JSON_VALUE(@Event,'$.prior_event_hash'),@Hash,@Tenant,@Oid,@Request,@IntentHash,
                CONVERT(datetime2(7),JSON_VALUE(@Event,'$.recorded_utc'),127),@Event);
        IF @Phase='prepare'
            INSERT authority_foundation.OntologyIntent(OperationId,PrepareSequence,InitiatingTenantId,
                InitiatingOid,Operation,BindingHash,RequestHash,IntentHash,IntentSha256,IntentLength,IntentBytes)
                VALUES(@Op,@Seq,@Tenant,@Oid,JSON_VALUE(@Event,'$.intent.operation'),
                    JSON_VALUE(@Event,'$.intent.binding_hash'),@Request,@IntentHash,
                    JSON_VALUE(@Event,'$.intent.sha256'),DATALENGTH(@Intent),@Intent);
        ELSE
        BEGIN
            IF @Receipt IS NULL OR DATALENGTH(@Receipt)>12288
                OR DATALENGTH(JSON_QUERY(@Receipt,'$.result'))>8192
                OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Receipt,'$.request_id'))<>@Op
                OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Receipt,'$.tenant_id'))<>@Tenant
                OR TRY_CONVERT(uniqueidentifier,JSON_VALUE(@Receipt,'$.oid'))<>@Oid
                OR JSON_VALUE(@Receipt,'$.request_hash')<>@Request
                OR TRY_CONVERT(int,JSON_VALUE(@Receipt,'$.terminal_event_sequence'))<>@Seq
                OR JSON_VALUE(@Receipt,'$.terminal_outcome')<>
                    CASE WHEN @Phase='abort' THEN 'aborted' ELSE 'committed' END
                THROW 51127, 'AF2_ONTOLOGY_RECEIPT_INVALID', 1;
            INSERT authority_foundation.OperationReceipt(OperationId,InitiatingTenantId,InitiatingOid,
                RequestHash,TerminalOutcome,TerminalSequence,ResultHash,CanonicalResult,CanonicalReceipt)
                VALUES(@Op,@Tenant,@Oid,@Request,JSON_VALUE(@Receipt,'$.terminal_outcome'),@Seq,
                    JSON_VALUE(@Receipt,'$.result_hash'),JSON_QUERY(@Receipt,'$.result'),@Receipt);
        END;
        UPDATE authority_foundation.ProviderState SET LastSequence=@Seq,LastEventHash=@Hash,
            MutationCount=CONVERT(int,JSON_VALUE(@After,'$.mutation_count')),
            PendingOperation=TRY_CONVERT(uniqueidentifier,JSON_VALUE(@After,'$.pending_operation_id')),
            FencedMode=JSON_VALUE(@After,'$.fenced_mode'),StateJson=@After WHERE Singleton=1;
        IF SYSUTCDATETIME()>=(SELECT OperatingEnd FROM authority_foundation.DeploymentPin WHERE Singleton=1)
            THROW 51128, 'AF2_ONTOLOGY_WINDOW_CLOSED', 1;
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO
CREATE PROCEDURE authority_foundation.PrepareOntology
    @Tenant uniqueidentifier,@Oid uniqueidentifier,@Epoch uniqueidentifier,@Root char(64),
    @Event varchar(max),@Intent varbinary(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteOntologyEvent @Tenant,@Oid,@Epoch,@Root,@Event,'prepare',@Intent,NULL;
END;
GO
CREATE PROCEDURE authority_foundation.CommitOntology
    @Tenant uniqueidentifier,@Oid uniqueidentifier,@Epoch uniqueidentifier,@Root char(64),@Event varchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteOntologyEvent @Tenant,@Oid,@Epoch,@Root,@Event,'commit',NULL,NULL;
END;
GO
CREATE PROCEDURE authority_foundation.AbortOntology
    @Tenant uniqueidentifier,@Oid uniqueidentifier,@Epoch uniqueidentifier,@Root char(64),
    @Event varchar(max),@ClosureProof varbinary(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteOntologyEvent @Tenant,@Oid,@Epoch,@Root,@Event,'abort',NULL,@ClosureProof;
END;
GO
