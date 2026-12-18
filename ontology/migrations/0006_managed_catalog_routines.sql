-- AUTHORED ONLY. Requires 0006_managed_records.sql, separate DDL approval and
-- independently qualified operation-specific wrappers/direct-DML denial.
-- This internal routine is NOT an authentication or ADR0006 authority boundary.
-- No EXECUTE grants, application mount, principal mapping or activation here.
-- A qualified caller owns one SERIALIZABLE transaction and StoreState lock.
-- It validates canonical bytes, schema/reference/source mappings, stable meaning,
-- preservation and current admission before dispatch. It retains full intent
-- independently BEFORE dispatch and verifies/acknowledges outcome AFTER commit.
-- No request may directly supply this routine's trusted projections.
CREATE PROCEDURE ontology_i2.ManagedSaveDraftCore
    @operation varchar(64),
    @generation uniqueidentifier,
    @expected_checkpoint bigint,
    @request_id uniqueidentifier,
    @request_hash char(64),
    @catalog_uid uniqueidentifier,
    @catalog_id nvarchar(128),
    @version_uid uniqueidentifier,
    @catalog_version nvarchar(128),
    @expected_revision bigint,
    @expected_source_manifest_hash char(64),
    @source_version_uid uniqueidentifier = NULL,
    @expected_source_revision bigint = NULL,
    @document_bytes varbinary(max),
    @document_hash char(64),
    @mapping_hash char(64),
    @definitions_json nvarchar(max),
    @contracts_json nvarchar(max),
    @change_seq bigint,
    @recorded_at varchar(32),
    @actor_ref nvarchar(128),
    @namespace_uid uniqueidentifier,
    @change_hash char(64),
    @previous_audit_hash char(64),
    @audit_hash char(64),
    @envelope varbinary(max),
    @receipt_bytes varbinary(max),
    @receipt_hash char(64)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @@TRANCOUNT<>1 OR XACT_STATE()<>1
        THROW 51061, 'managed-transaction-required', 1;
    IF @operation NOT IN ('ontology.save-catalog','ontology.copy-catalog-version')
        THROW 51061, 'managed-operation-unavailable', 1;
    IF NOT EXISTS(SELECT 1 FROM ontology_i2.StoreState WITH(UPDLOCK,HOLDLOCK)
        WHERE singleton=1 AND store_generation=@generation AND restore_mode=0
        AND physical_schema_version='ontology-managed-records-2'
        AND last_change=@expected_checkpoint
        AND ((last_audit_hash=@previous_audit_hash)
             OR (last_audit_hash IS NULL AND @previous_audit_hash IS NULL)))
        THROW 51062, 'managed-generation-conflict', 1;
    IF @change_seq<>@expected_checkpoint+1 OR DATALENGTH(@document_bytes)>786432
        OR DATALENGTH(@envelope)>1048576 OR DATALENGTH(@receipt_bytes)>1048576
        OR CONVERT(char(64),HASHBYTES('SHA2_256',@document_bytes),2)
            COLLATE Latin1_General_100_BIN2<>UPPER(@document_hash)
        OR ISJSON(@definitions_json)<>1 OR ISJSON(@contracts_json)<>1
        THROW 51061, 'managed-input-invalid', 1;
    IF EXISTS(SELECT 1 FROM ontology_i2.ChangeSet WHERE request_id=@request_id)
        THROW 51062, 'managed-request-id-conflict', 1;
    DECLARE @head bigint, @new_revision bigint;
    IF @operation='ontology.save-catalog'
    BEGIN
        SELECT @head=v.head_revision FROM ontology_i2.CatalogVersion v WITH(UPDLOCK,HOLDLOCK)
        JOIN ontology_i2.Catalog c ON c.catalog_uid=v.catalog_uid
        WHERE v.version_uid=@version_uid AND v.catalog_uid=@catalog_uid
          AND c.catalog_id=@catalog_id AND v.catalog_version=@catalog_version;
        IF @head IS NULL OR @head<>@expected_revision
            THROW 51062, 'managed-revision-conflict', 1;
        IF NOT EXISTS(SELECT 1 FROM ontology_i2.CatalogRevision
            WHERE version_uid=@version_uid AND revision=@head AND state='draft'
              AND source_manifest_hash=@expected_source_manifest_hash)
            THROW 51062, 'managed-source-manifest-conflict', 1;
        SET @new_revision=@head+1;
    END
    ELSE
    BEGIN
        IF @expected_revision<>0 OR @source_version_uid IS NULL OR @expected_source_revision IS NULL
            THROW 51061, 'managed-copy-input-invalid', 1;
        IF NOT EXISTS(SELECT 1 FROM ontology_i2.CatalogVersion v WITH(UPDLOCK,HOLDLOCK)
            JOIN ontology_i2.CatalogRevision r ON r.version_uid=v.version_uid
               AND r.revision=v.head_revision
            WHERE v.version_uid=@source_version_uid AND v.head_revision=@expected_source_revision
              AND r.source_manifest_hash=@expected_source_manifest_hash)
            THROW 51062, 'managed-source-revision-conflict', 1;
        IF EXISTS(SELECT 1 FROM ontology_i2.CatalogVersion WITH(UPDLOCK,HOLDLOCK)
            WHERE catalog_uid=@catalog_uid AND catalog_version=@catalog_version)
            THROW 51062, 'managed-destination-exists', 1;
        IF EXISTS(SELECT 1 FROM ontology_i2.Catalog
            WHERE (catalog_uid=@catalog_uid AND catalog_id<>@catalog_id)
               OR (catalog_id=@catalog_id AND catalog_uid<>@catalog_uid))
            THROW 51061, 'managed-catalog-identity-conflict', 1;
        IF NOT EXISTS(SELECT 1 FROM ontology_i2.Catalog WHERE catalog_uid=@catalog_uid)
            INSERT ontology_i2.Catalog(catalog_uid,catalog_id) VALUES(@catalog_uid,@catalog_id);
        INSERT ontology_i2.CatalogVersion(version_uid,head_revision,catalog_uid,catalog_version)
            VALUES(@version_uid,NULL,@catalog_uid,@catalog_version);
        SET @new_revision=1;
    END;
    DECLARE @definitions TABLE(definition_uid uniqueidentifier PRIMARY KEY,
        kind varchar(16),definition_id nvarchar(128) COLLATE Latin1_General_100_BIN2,
        UNIQUE(kind,definition_id));
    INSERT @definitions
        SELECT definition_uid,kind,definition_id FROM OPENJSON(@definitions_json) WITH(
            definition_uid uniqueidentifier,kind varchar(16),definition_id nvarchar(128));
    IF EXISTS(SELECT 1 FROM @definitions d JOIN ontology_i2.DefinitionIdentity i
        ON i.definition_uid=d.definition_uid
        WHERE i.catalog_uid<>@catalog_uid OR i.kind<>d.kind OR i.definition_id<>d.definition_id)
        OR EXISTS(SELECT 1 FROM @definitions d JOIN ontology_i2.DefinitionIdentity i
        ON i.catalog_uid=@catalog_uid AND i.kind=d.kind AND i.definition_id=d.definition_id
        WHERE i.definition_uid<>d.definition_uid)
        THROW 51061, 'managed-definition-identity-conflict', 1;
    INSERT ontology_i2.DefinitionIdentity(definition_uid,catalog_uid,kind,definition_id)
        SELECT d.definition_uid,@catalog_uid,d.kind,d.definition_id FROM @definitions d
        WHERE NOT EXISTS(SELECT 1 FROM ontology_i2.DefinitionIdentity i
            WHERE i.definition_uid=d.definition_uid);
    INSERT ontology_i2.ChangeSet(change_seq,request_id,store_generation,recorded_at,
        actor_ref,namespace_uid,origin,request_hash,change_hash,previous_audit_hash,audit_hash,envelope)
        VALUES(@change_seq,@request_id,@generation,@recorded_at,@actor_ref,@namespace_uid,
        'ui-catalog',@request_hash,@change_hash,@previous_audit_hash,@audit_hash,@envelope);
    INSERT ontology_i2.CatalogRevision(version_uid,revision,change_seq,state,document_bytes,
        document_hash,parent_revision,source_manifest_hash,mapping_hash)
        VALUES(@version_uid,@new_revision,@change_seq,'draft',@document_bytes,@document_hash,
        @head,@expected_source_manifest_hash,@mapping_hash);
    -- Exactly one source-wide immutable contract per source/revision/mapping.
    DECLARE @contracts TABLE(contract_uid uniqueidentifier PRIMARY KEY,
        source_uid uniqueidentifier UNIQUE,contract_hex varchar(max));
    INSERT @contracts SELECT contract_uid,source_uid,contract_hex
        FROM OPENJSON(@contracts_json) WITH(contract_uid uniqueidentifier,
            source_uid uniqueidentifier,contract_hex varchar(max));
    IF NOT EXISTS(SELECT 1 FROM @contracts)
        THROW 51061, 'managed-contract-required', 1;
    INSERT ontology_i2.RecordContract(contract_uid,release_uid,source_uid,contract_bytes,
        version_uid,catalog_revision)
        SELECT contract_uid,NULL,source_uid,CONVERT(varbinary(max),contract_hex,2),
        @version_uid,@new_revision FROM @contracts;
    UPDATE ontology_i2.CatalogVersion SET head_revision=@new_revision WHERE version_uid=@version_uid;
    INSERT ontology_i2.AuditTarget(change_seq,ordinal,target_kind,target_uid,before_hash,after_hash)
        VALUES(@change_seq,1,'catalog',@version_uid,NULL,@document_hash);
    INSERT ontology_i2.MutationReceipt(request_id,store_generation,request_hash,receipt_bytes,receipt_hash)
        VALUES(@request_id,@generation,@request_hash,@receipt_bytes,@receipt_hash);
    UPDATE ontology_i2.StoreState SET last_change=@change_seq,last_audit_hash=@audit_hash
        WHERE singleton=1;
    -- Caller commits ONCE, closes, independently reads proof and awaits the
    -- authority's durable acknowledgment. This projection is not a success ACK.
    SELECT @new_revision AS revision,@change_seq AS change_seq;
END;
