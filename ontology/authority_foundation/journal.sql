/*
 AF2 ONLY: authority-foundation-1 / authority-foundation-json-1.
 Separate, independently administered Fabric Government SQL DATABASE.
 NOT an ontology_i2 migration; never run by an application or initializer.

 Authored artifact, NOT installed/qualified. GO separates batches.
 No principals, grants, target discovery, deployment pins or content are created.
 DeploymentPin is installed only by separately approved deployment custody.
 Runtime callers need ONLY the four public closed write routines and
 VerifyHistory; WriteEvent and AssertCaller are internal ownership-chain helpers.
 Never grant table DML or helper EXECUTE. Never use EXECUTE AS OWNER.
 Qualification MUST establish that SUSER_SID() is the individual delegated
 Entra object SID (not a group, application or impersonated session), and that
 no app-only SQL permissions exist. Unsupported principal semantics FAIL CLOSED.
*/
CREATE SCHEMA authority_foundation;
GO
CREATE TABLE authority_foundation.DeploymentPin (
    Singleton tinyint NOT NULL PRIMARY KEY CHECK (Singleton = 1),
    TenantId uniqueidentifier NOT NULL,
    ProviderEpoch uniqueidentifier NOT NULL,
    RootHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    TargetRootHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    InitialPolicy varchar(32768) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(InitialPolicy) = 1),
    OperatingStart datetime2(7) NOT NULL,
    OperatingEnd datetime2(7) NOT NULL,
    CHECK (OperatingStart < OperatingEnd)
);
GO
CREATE TABLE authority_foundation.ProviderState (
    Singleton tinyint NOT NULL PRIMARY KEY CHECK (Singleton = 1),
    ProviderEpoch uniqueidentifier NOT NULL,
    LastSequence int NOT NULL CHECK (LastSequence BETWEEN 1 AND 128),
    LastEventHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    PolicyVersion int NOT NULL CHECK (PolicyVersion BETWEEN 1 AND 16),
    PolicyHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    TargetRootHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    MutationCount int NOT NULL CHECK (MutationCount BETWEEN 1 AND 32),
    PendingOperation uniqueidentifier NULL,
    FencedMode varchar(16) NOT NULL CHECK (FencedMode IN ('established', 'pending')),
    StateJson varchar(49152) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(StateJson) = 1),
    CHECK ((PendingOperation IS NULL AND FencedMode = 'established') OR
           (PendingOperation IS NOT NULL AND FencedMode = 'pending'))
);
GO
CREATE TABLE authority_foundation.JournalEvent (
    Sequence int NOT NULL PRIMARY KEY CHECK (Sequence BETWEEN 1 AND 128),
    EventId uniqueidentifier NOT NULL UNIQUE,
    OperationId uniqueidentifier NOT NULL,
    Phase varchar(8) NOT NULL CHECK (Phase IN ('genesis', 'prepare', 'commit', 'abort')),
    ProviderEpoch uniqueidentifier NOT NULL,
    PriorEventHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NULL,
    EventHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL UNIQUE,
    ActorTenantId uniqueidentifier NOT NULL,
    ActorOid uniqueidentifier NOT NULL,
    RequestHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    IntentHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    RecordedUtc datetime2(7) NOT NULL,
    CanonicalEvent varchar(49152) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(CanonicalEvent) = 1),
    UNIQUE (OperationId, Phase),
    CHECK ((Sequence = 1 AND Phase = 'genesis' AND PriorEventHash IS NULL) OR
           (Sequence > 1 AND Phase <> 'genesis' AND PriorEventHash IS NOT NULL))
);
GO
CREATE TABLE authority_foundation.ProviderPolicy (
    Version int NOT NULL PRIMARY KEY CHECK (Version BETWEEN 1 AND 16),
    PolicyHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL UNIQUE,
    OriginatingSequence int NOT NULL UNIQUE REFERENCES authority_foundation.JournalEvent(Sequence),
    CanonicalPolicy varchar(32768) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(CanonicalPolicy) = 1)
);
GO
CREATE TABLE authority_foundation.OperationReceipt (
    OperationId uniqueidentifier NOT NULL PRIMARY KEY,
    InitiatingTenantId uniqueidentifier NOT NULL,
    InitiatingOid uniqueidentifier NOT NULL,
    RequestHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    TerminalOutcome varchar(9) NOT NULL CHECK (TerminalOutcome IN ('committed', 'aborted')),
    TerminalSequence int NOT NULL UNIQUE REFERENCES authority_foundation.JournalEvent(Sequence),
    ResultHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL,
    CanonicalResult varchar(8192) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(CanonicalResult) = 1),
    CanonicalReceipt varchar(12288) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL CHECK (ISJSON(CanonicalReceipt) = 1)
);
GO
-- Durable, internal evidence that a specific failed effect transaction CLOSED.
-- Never written by callers; retained after a witnessed abort, never refunded.
CREATE TABLE authority_foundation.ConfirmedClosure (
    OperationId uniqueidentifier NOT NULL PRIMARY KEY,
    PrepareSequence int NOT NULL UNIQUE REFERENCES authority_foundation.JournalEvent(Sequence),
    ActorTenantId uniqueidentifier NOT NULL,
    ActorOid uniqueidentifier NOT NULL,
    EvidenceReference varchar(128) NOT NULL UNIQUE,
    EvidenceHash char(64) COLLATE Latin1_General_100_BIN2_UTF8 NOT NULL
);
GO
CREATE PROCEDURE authority_foundation.AssertCaller
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64)
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT = 0 THROW 51000, 'AF2_LOCK_REQUIRED', 1;
    IF NOT EXISTS (
        SELECT 1 FROM authority_foundation.DeploymentPin WITH (HOLDLOCK)
        WHERE Singleton = 1 AND TenantId = @Tenant AND ProviderEpoch = @Epoch AND RootHash = @Root
          AND SYSUTCDATETIME() >= OperatingStart AND SYSUTCDATETIME() < OperatingEnd
    ) THROW 51001, 'AF2_PIN_DENIED', 1;
    -- Caller-writable SESSION_CONTEXT/CONTEXT_INFO are NEVER consulted.
    -- Reject impersonation and group/application substitutions.
    IF SUSER_SNAME() <> ORIGINAL_LOGIN()
       OR DATALENGTH(SUSER_SID()) <> 16
       OR SUSER_SID() <> CONVERT(varbinary(16), @Oid)
       OR NOT EXISTS (
           SELECT 1 FROM sys.database_principals
           WHERE principal_id = DATABASE_PRINCIPAL_ID()
             AND type = 'E' AND authentication_type_desc = 'EXTERNAL'
             AND sid = SUSER_SID()
       ) THROW 51002, 'AF2_HUMAN_DELEGATION_REQUIRED', 1;
END;
GO
CREATE PROCEDURE authority_foundation.VerifyHistory
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 15000;
    SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC authority_foundation.AssertCaller @Tenant, @Oid, @Epoch, @Root;
        IF EXISTS (SELECT 1 FROM authority_foundation.ProviderState WITH (UPDLOCK, HOLDLOCK)
                   WHERE ProviderEpoch <> @Epoch) THROW 51003, 'AF2_EPOCH_CONFLICT', 1;
        -- Relational columns and canonical projections must describe the SAME
        -- history. Return no successful inventory for a damaged projection.
        IF EXISTS (
            SELECT 1 FROM authority_foundation.ProviderState
            WHERE LastSequence <> TRY_CONVERT(int, JSON_VALUE(StateJson, '$.frontier.sequence'))
               OR LastEventHash <> JSON_VALUE(StateJson, '$.frontier.event_hash')
               OR PolicyVersion <> TRY_CONVERT(int, JSON_VALUE(StateJson, '$.frontier.policy_version'))
               OR PolicyHash <> JSON_VALUE(StateJson, '$.frontier.policy_hash')
               OR TargetRootHash <> JSON_VALUE(StateJson, '$.target_root_hash')
               OR MutationCount <> TRY_CONVERT(int, JSON_VALUE(StateJson, '$.mutation_count'))
               OR FencedMode <> JSON_VALUE(StateJson, '$.fenced_mode')
               OR COALESCE(CONVERT(varchar(36), PendingOperation), '') <>
                  COALESCE(JSON_VALUE(StateJson, '$.pending_operation_id'), '')
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        IF EXISTS (
            SELECT 1 FROM authority_foundation.JournalEvent
            WHERE Sequence <> TRY_CONVERT(int, JSON_VALUE(CanonicalEvent, '$.sequence'))
               OR EventId <> TRY_CONVERT(uniqueidentifier, JSON_VALUE(CanonicalEvent, '$.event_id'))
               OR OperationId <> TRY_CONVERT(uniqueidentifier, JSON_VALUE(CanonicalEvent, '$.operation_id'))
               OR Phase <> JSON_VALUE(CanonicalEvent, '$.phase')
               OR ProviderEpoch <> TRY_CONVERT(uniqueidentifier, JSON_VALUE(CanonicalEvent, '$.provider_epoch'))
               OR EventHash <> JSON_VALUE(CanonicalEvent, '$.event_hash')
               OR COALESCE(PriorEventHash, '') <> COALESCE(JSON_VALUE(CanonicalEvent, '$.prior_event_hash'), '')
               OR ActorTenantId <> TRY_CONVERT(uniqueidentifier, JSON_VALUE(CanonicalEvent, '$.actor_tenant_id'))
               OR ActorOid <> TRY_CONVERT(uniqueidentifier, JSON_VALUE(CanonicalEvent, '$.actor_oid'))
               OR RequestHash <> JSON_VALUE(CanonicalEvent, '$.request_hash')
               OR IntentHash <> JSON_VALUE(CanonicalEvent, '$.intent_hash')
               OR RecordedUtc <> TRY_CONVERT(datetime2(7), JSON_VALUE(CanonicalEvent, '$.recorded_utc'), 127)
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        IF EXISTS (
            SELECT 1 FROM authority_foundation.ProviderPolicy p
            JOIN authority_foundation.JournalEvent e ON e.Sequence = p.OriginatingSequence
            WHERE p.Version <> TRY_CONVERT(int, JSON_VALUE(p.CanonicalPolicy, '$.version'))
               OR p.PolicyHash <> LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256',
                  'authority-foundation-policy-v1' + p.CanonicalPolicy), 2))
               OR p.CanonicalPolicy <> JSON_QUERY(e.CanonicalEvent, '$.after_policy')
               OR e.Phase NOT IN ('genesis', 'commit')
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        IF EXISTS (
            SELECT 1 FROM authority_foundation.OperationReceipt r
            JOIN authority_foundation.JournalEvent e ON e.Sequence = r.TerminalSequence
            WHERE r.OperationId <> e.OperationId OR r.InitiatingTenantId <> e.ActorTenantId
               OR r.InitiatingOid <> e.ActorOid OR r.RequestHash <> e.RequestHash
               OR r.CanonicalReceipt <> JSON_QUERY(e.CanonicalEvent, '$.receipt')
               OR r.CanonicalResult <> JSON_QUERY(r.CanonicalReceipt, '$.result')
               OR r.ResultHash <> JSON_VALUE(r.CanonicalReceipt, '$.result_hash')
               OR r.TerminalOutcome <> JSON_VALUE(r.CanonicalReceipt, '$.terminal_outcome')
               OR r.ResultHash <> LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256',
                  'authority-foundation-receipt-v1' + r.CanonicalResult), 2))
               OR e.Phase NOT IN ('genesis', 'commit', 'abort')
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        IF EXISTS (
            SELECT 1 FROM authority_foundation.ConfirmedClosure c
            LEFT JOIN authority_foundation.JournalEvent p ON p.Sequence = c.PrepareSequence
            LEFT JOIN authority_foundation.JournalEvent e ON e.OperationId = c.OperationId AND e.Phase = 'abort'
            WHERE p.Sequence IS NULL OR p.Phase <> 'prepare' OR p.OperationId <> c.OperationId
               OR p.ActorTenantId <> c.ActorTenantId OR p.ActorOid <> c.ActorOid
               OR (e.Sequence IS NULL AND NOT EXISTS (
                   SELECT 1 FROM authority_foundation.ProviderState s WHERE s.PendingOperation = c.OperationId
               ))
               OR (e.Sequence IS NOT NULL AND (
                c.EvidenceReference <> JSON_VALUE(e.CanonicalEvent, '$.closure_evidence.reference')
                OR c.EvidenceHash <> JSON_VALUE(e.CanonicalEvent, '$.closure_evidence.sha256')
                OR c.ActorTenantId <> e.ActorTenantId OR c.ActorOid <> e.ActorOid
                OR c.PrepareSequence <> TRY_CONVERT(int, JSON_VALUE(e.CanonicalEvent, '$.prepare_sequence'))
            ))
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        IF EXISTS (
            SELECT 1 FROM authority_foundation.JournalEvent e
            LEFT JOIN authority_foundation.ConfirmedClosure c ON c.OperationId = e.OperationId
            WHERE e.Phase = 'abort' AND c.OperationId IS NULL
        ) THROW 51016, 'AF2_PROJECTION_MISMATCH', 1;
        SELECT TOP (2) StateJson FROM authority_foundation.ProviderState WITH (HOLDLOCK) ORDER BY Singleton;
        SELECT TOP (129) CanonicalEvent FROM authority_foundation.JournalEvent WITH (HOLDLOCK) ORDER BY Sequence;
        SELECT TOP (17) CanonicalPolicy FROM authority_foundation.ProviderPolicy WITH (HOLDLOCK) ORDER BY Version;
        SELECT TOP (33) CanonicalReceipt FROM authority_foundation.OperationReceipt WITH (HOLDLOCK) ORDER BY TerminalSequence;
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO
CREATE PROCEDURE authority_foundation.WriteEvent
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier,
    @Root char(64), @Event varchar(max), @RequiredPhase varchar(8)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 15000;
    SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
    DECLARE @ClosureId uniqueidentifier = NEWID();
    DECLARE @ClosedAbort bit = 0;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC authority_foundation.AssertCaller @Tenant, @Oid, @Epoch, @Root;
        IF DATALENGTH(@Event) > 49152 OR ISJSON(@Event) <> 1
           OR JSON_VALUE(@Event, '$.format') <> 'authority-foundation-json-1'
           OR JSON_VALUE(@Event, '$.physical_id') <> 'authority-foundation-1'
           OR JSON_VALUE(@Event, '$.phase') <> @RequiredPhase
           OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Event, '$.provider_epoch')) <> @Epoch
           OR JSON_VALUE(@Event, '$.root_hash') <> @Root
           OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Event, '$.actor_tenant_id')) <> @Tenant
           OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Event, '$.actor_oid')) <> @Oid
           THROW 51004, 'AF2_INVALID_EVENT', 1;
        DECLARE @Seq int = CONVERT(int, JSON_VALUE(@Event, '$.sequence'));
        DECLARE @Op uniqueidentifier = CONVERT(uniqueidentifier, JSON_VALUE(@Event, '$.operation_id'));
        DECLARE @Hash char(64) = JSON_VALUE(@Event, '$.event_hash');
        DECLARE @Intent char(64) = JSON_VALUE(@Event, '$.intent_hash');
        DECLARE @Request char(64) = JSON_VALUE(@Event, '$.request_hash');
        DECLARE @Before varchar(49152) = JSON_QUERY(@Event, '$.before');
        DECLARE @After varchar(49152) = JSON_QUERY(@Event, '$.after');
        DECLARE @Policy varchar(32768) = JSON_QUERY(@Event, '$.after_policy');
        DECLARE @OldPolicy varchar(32768) = JSON_QUERY(@Event, '$.before_policy');
        DECLARE @Version int = CONVERT(int, JSON_VALUE(@After, '$.frontier.policy_version'));
        DECLARE @PolicyHash char(64) = JSON_VALUE(@After, '$.frontier.policy_hash');
        DECLARE @Mutation int = CONVERT(int, JSON_VALUE(@After, '$.mutation_count'));
        DECLARE @Pending uniqueidentifier = TRY_CONVERT(uniqueidentifier, JSON_VALUE(@After, '$.pending_operation_id'));
        DECLARE @Target char(64) = JSON_VALUE(@After, '$.target_root_hash');
        DECLARE @Fenced varchar(16) = JSON_VALUE(@After, '$.fenced_mode');
        DECLARE @Receipt varchar(12288) = JSON_QUERY(@Event, '$.receipt');
        DECLARE @Current varchar(49152);
        SELECT @Current = StateJson FROM authority_foundation.ProviderState WITH (UPDLOCK, HOLDLOCK) WHERE Singleton = 1;
        -- Absent singleton is still range locked for concurrent genesis.
        IF @RequiredPhase = 'genesis'
        BEGIN
            IF @Current IS NOT NULL OR @Seq <> 1 OR @Version <> 1 OR @Mutation <> 1
               OR @Pending IS NOT NULL OR @Fenced <> 'established'
               OR EXISTS (SELECT 1 FROM authority_foundation.JournalEvent WITH (UPDLOCK, HOLDLOCK))
               OR EXISTS (SELECT 1 FROM authority_foundation.ProviderPolicy WITH (UPDLOCK, HOLDLOCK))
               OR EXISTS (SELECT 1 FROM authority_foundation.OperationReceipt WITH (UPDLOCK, HOLDLOCK))
               OR EXISTS (SELECT 1 FROM authority_foundation.ConfirmedClosure WITH (UPDLOCK, HOLDLOCK))
               OR @Policy <> (SELECT InitialPolicy FROM authority_foundation.DeploymentPin WHERE Singleton = 1)
               THROW 51005, 'AF2_GENESIS_CONFLICT', 1;
        END
        ELSE
        BEGIN
            IF @Current IS NULL OR @Current <> @Before
               OR @Seq <> CONVERT(int, JSON_VALUE(@Current, '$.frontier.sequence')) + 1
               OR JSON_VALUE(@Event, '$.prior_event_hash') <> JSON_VALUE(@Current, '$.frontier.event_hash')
               OR @OldPolicy <> (SELECT CanonicalPolicy FROM authority_foundation.ProviderPolicy
                                  WHERE Version = CONVERT(int, JSON_VALUE(@Current, '$.frontier.policy_version')))
               THROW 51006, 'AF2_FRONTIER_CONFLICT', 1;
            IF @RequiredPhase = 'prepare'
            BEGIN
                IF JSON_VALUE(@Current, '$.pending_operation_id') IS NOT NULL
                   OR @Mutation <> CONVERT(int, JSON_VALUE(@Current, '$.mutation_count')) + 1
                   OR @Policy <> @OldPolicy OR @Pending <> @Op OR @Fenced <> 'pending'
                   OR @Receipt IS NOT NULL
                   OR EXISTS (SELECT 1 FROM authority_foundation.JournalEvent WHERE OperationId = @Op)
                   OR @Seq > 127
                   OR JSON_QUERY(@Event, '$.intent.signed_intent.body.expected_frontier') <>
                      JSON_QUERY(@Current, '$.frontier')
                   OR CONVERT(int, JSON_VALUE(@Event, '$.intent.request.policy.version')) <> @Version + 1
                   THROW 51007, 'AF2_PREPARE_CONFLICT', 1;
            END
            ELSE
            BEGIN
                IF TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Current, '$.pending_operation_id')) <> @Op
                   OR @Mutation <> CONVERT(int, JSON_VALUE(@Current, '$.mutation_count'))
                   OR @Pending IS NOT NULL OR @Fenced <> 'established'
                   OR NOT EXISTS (
                       SELECT 1 FROM authority_foundation.JournalEvent
                       WHERE Sequence = CONVERT(int, JSON_VALUE(@Event, '$.prepare_sequence'))
                         AND OperationId = @Op AND Phase = 'prepare' AND IntentHash = @Intent
                         AND RequestHash = @Request AND ActorTenantId = @Tenant AND ActorOid = @Oid
                   ) THROW 51008, 'AF2_TERMINAL_CONFLICT', 1;
                IF @RequiredPhase = 'commit'
                BEGIN
                    IF EXISTS (SELECT 1 FROM authority_foundation.ConfirmedClosure WHERE OperationId = @Op)
                       OR @Version <> CONVERT(int, JSON_VALUE(@Current, '$.frontier.policy_version')) + 1
                       OR @Policy <> (
                           SELECT JSON_QUERY(CanonicalEvent, '$.intent.request.policy')
                           FROM authority_foundation.JournalEvent WHERE OperationId = @Op AND Phase = 'prepare'
                       ) THROW 51009, 'AF2_POLICY_CONFLICT', 1;
                END
                ELSE IF @RequiredPhase = 'abort'
                BEGIN
                    IF @Policy <> @OldPolicy OR @PolicyHash <> JSON_VALUE(@Current, '$.frontier.policy_hash')
                       OR JSON_VALUE(@Event, '$.closure_evidence.policy_not_applied') <> 'true'
                       OR JSON_VALUE(@Event, '$.closure_evidence.reference') IS NULL
                       OR LEN(JSON_VALUE(@Event, '$.closure_evidence.sha256')) <> 64
                       OR NOT EXISTS (
                           SELECT 1 FROM authority_foundation.ConfirmedClosure
                           WHERE OperationId = @Op AND ActorTenantId = @Tenant AND ActorOid = @Oid
                             AND PrepareSequence = CONVERT(int, JSON_VALUE(@Event, '$.prepare_sequence'))
                             AND EvidenceReference = JSON_VALUE(@Event, '$.closure_evidence.reference')
                             AND EvidenceHash = JSON_VALUE(@Event, '$.closure_evidence.sha256')
                       )
                       THROW 51010, 'AF2_ABORT_CONFLICT', 1;
                END
                ELSE THROW 51011, 'AF2_PHASE_DENIED', 1;
            END
        END;
        IF @Target <> (SELECT TargetRootHash FROM authority_foundation.DeploymentPin WHERE Singleton = 1)
           OR JSON_VALUE(@After, '$.frontier.event_hash') <> @Hash
           OR CONVERT(int, JSON_VALUE(@After, '$.frontier.sequence')) <> @Seq
           OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@After, '$.frontier.provider_epoch')) <> @Epoch
           OR JSON_VALUE(@Policy, '$.ontology_operations_enabled') <> 'false'
           OR JSON_VALUE(@Policy, '$.prospective_target_root_hash') <> @Target
           THROW 51012, 'AF2_SCOPE_DENIED', 1;
        -- The prepared policy is data, never a dynamic SQL/grant expression.
        IF @RequiredPhase IN ('genesis', 'commit')
        BEGIN
            IF (SELECT COUNT(*) FROM OPENJSON(@Policy, '$.subjects')) NOT BETWEEN 3 AND 16
               OR JSON_QUERY(@Policy, '$.permitted_actions') <>
                  '["provider-check","provider-policy-change","provider-receipt-inspect"]'
               THROW 51013, 'AF2_POLICY_DENIED', 1;
            IF EXISTS (
                SELECT 1 FROM OPENJSON(@Policy, '$.subjects') s
                WHERE (SELECT COUNT(*) FROM OPENJSON(s.value, '$.roles')) <> 1
                   OR JSON_VALUE(s.value, '$.roles[0]') NOT IN
                      ('journal-operator','security-approver','records-approver')
                   OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(s.value, '$.tenant_id')) <> @Tenant
            ) THROW 51013, 'AF2_POLICY_DENIED', 1;
            IF EXISTS (
                SELECT JSON_VALUE(value, '$.oid') FROM OPENJSON(@Policy, '$.subjects')
                GROUP BY JSON_VALUE(value, '$.oid') HAVING COUNT(*) > 1
            ) THROW 51013, 'AF2_POLICY_DENIED', 1;
            IF (SELECT COUNT(DISTINCT JSON_VALUE(value, '$.roles[0]')) FROM OPENJSON(@Policy, '$.subjects')) <> 3
               THROW 51013, 'AF2_POLICY_DENIED', 1;
        END;
        INSERT authority_foundation.JournalEvent
        (Sequence, EventId, OperationId, Phase, ProviderEpoch, PriorEventHash, EventHash,
         ActorTenantId, ActorOid, RequestHash, IntentHash, RecordedUtc, CanonicalEvent)
        VALUES (@Seq, CONVERT(uniqueidentifier, JSON_VALUE(@Event, '$.event_id')), @Op, @RequiredPhase,
                @Epoch, JSON_VALUE(@Event, '$.prior_event_hash'), @Hash, @Tenant, @Oid, @Request,
                @Intent, CONVERT(datetime2(7), JSON_VALUE(@Event, '$.recorded_utc'), 127), @Event);
        IF @RequiredPhase IN ('genesis', 'commit')
            INSERT authority_foundation.ProviderPolicy (Version, PolicyHash, OriginatingSequence, CanonicalPolicy)
            VALUES (@Version, @PolicyHash, @Seq, @Policy);
        IF @RequiredPhase <> 'prepare'
        BEGIN
            IF @Receipt IS NULL
               OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Receipt, '$.request_id')) <> @Op
               OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Receipt, '$.tenant_id')) <> @Tenant
               OR TRY_CONVERT(uniqueidentifier, JSON_VALUE(@Receipt, '$.oid')) <> @Oid
               OR JSON_VALUE(@Receipt, '$.request_hash') <> @Request
               OR CONVERT(int, JSON_VALUE(@Receipt, '$.terminal_event_sequence')) <> @Seq
               OR JSON_VALUE(@Receipt, '$.terminal_outcome') <>
                  CASE WHEN @RequiredPhase = 'abort' THEN 'aborted' ELSE 'committed' END
               THROW 51014, 'AF2_RECEIPT_DENIED', 1;
            INSERT authority_foundation.OperationReceipt
            (OperationId, InitiatingTenantId, InitiatingOid, RequestHash, TerminalOutcome,
             TerminalSequence, ResultHash, CanonicalResult, CanonicalReceipt)
            VALUES (@Op, @Tenant, @Oid, @Request, JSON_VALUE(@Receipt, '$.terminal_outcome'), @Seq,
                    JSON_VALUE(@Receipt, '$.result_hash'), JSON_QUERY(@Receipt, '$.result'), @Receipt);
        END;
        IF @RequiredPhase = 'genesis'
            INSERT authority_foundation.ProviderState
            (Singleton, ProviderEpoch, LastSequence, LastEventHash, PolicyVersion, PolicyHash,
             TargetRootHash, MutationCount, PendingOperation, FencedMode, StateJson)
            VALUES (1, @Epoch, @Seq, @Hash, @Version, @PolicyHash, @Target, @Mutation, @Pending, @Fenced, @After);
        ELSE
            UPDATE authority_foundation.ProviderState
            SET LastSequence = @Seq, LastEventHash = @Hash, PolicyVersion = @Version,
                PolicyHash = @PolicyHash, MutationCount = @Mutation, PendingOperation = @Pending,
                FencedMode = @Fenced, StateJson = @After WHERE Singleton = 1 AND ProviderEpoch = @Epoch;
        IF SYSUTCDATETIME() >= (SELECT OperatingEnd FROM authority_foundation.DeploymentPin WHERE Singleton = 1)
            THROW 51015, 'AF2_WINDOW_CLOSED', 1;
        COMMIT TRANSACTION;
        IF @RequiredPhase = 'commit' SELECT '{"closure":"committed"}' AS ClosureJson;
    END TRY
    BEGIN CATCH
        DECLARE @Error int = ERROR_NUMBER();
        -- A positive rollback response is only possible after ROLLBACK has
        -- returned. Lost connection/reply, timeout and arbitrary errors are
        -- never classified as abort. Do not retry the effect transaction.
        IF XACT_STATE() <> 0
        BEGIN
            ROLLBACK TRANSACTION;
            IF @RequiredPhase = 'commit' AND @Error = 51013 SET @ClosedAbort = 1;
        END;
        IF @ClosedAbort = 1
        BEGIN
            -- A separate bounded transaction durably records the positive
            -- closure before any abort may be appended. Losing this reply is
            -- UNKNOWN, not permission to replay or manufacture an abort.
            DECLARE @EvidenceHash char(64) = LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256',
                'authority-foundation-sql-closure-v1' + CONVERT(varchar(36), @ClosureId) + @Event), 2));
            BEGIN TRANSACTION;
            EXEC authority_foundation.AssertCaller @Tenant, @Oid, @Epoch, @Root;
            IF NOT EXISTS (
                SELECT 1 FROM authority_foundation.ProviderState WITH (UPDLOCK, HOLDLOCK)
                WHERE StateJson = @Before AND PendingOperation = @Op
            ) THROW 51017, 'AF2_CLOSURE_UNCERTAIN', 1;
            INSERT authority_foundation.ConfirmedClosure
            (OperationId, PrepareSequence, ActorTenantId, ActorOid, EvidenceReference, EvidenceHash)
            VALUES (@Op, CONVERT(int, JSON_VALUE(@Event, '$.prepare_sequence')), @Tenant, @Oid,
                    'closure-' + CONVERT(varchar(36), @ClosureId), @EvidenceHash);
            COMMIT TRANSACTION;
            SELECT '{"closure":"confirmed-abort","reference":"closure-' + CONVERT(varchar(36), @ClosureId) +
                   '","sha256":"' + @EvidenceHash + '"}' AS ClosureJson;
            RETURN;
        END;
        THROW;
    END CATCH;
END;
GO
CREATE PROCEDURE authority_foundation.Genesis
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64), @Event varchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteEvent @Tenant, @Oid, @Epoch, @Root, @Event, 'genesis';
END;
GO
CREATE PROCEDURE authority_foundation.PreparePolicy
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64), @Event varchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteEvent @Tenant, @Oid, @Epoch, @Root, @Event, 'prepare';
END;
GO
CREATE PROCEDURE authority_foundation.CommitPolicy
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64), @Event varchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteEvent @Tenant, @Oid, @Epoch, @Root, @Event, 'commit';
END;
GO
CREATE PROCEDURE authority_foundation.AbortPolicy
    @Tenant uniqueidentifier, @Oid uniqueidentifier, @Epoch uniqueidentifier, @Root char(64), @Event varchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    EXEC authority_foundation.WriteEvent @Tenant, @Oid, @Epoch, @Root, @Event, 'abort';
END;
GO
