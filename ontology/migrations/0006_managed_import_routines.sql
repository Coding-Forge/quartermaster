-- AUTHORED ONLY; same independently qualified caller/transaction/authority
-- requirements as ManagedSaveDraftCore. No driver, grants or activation.
-- Fixed relational projections compiled from validated captured bytes while
-- holding the target StoreState lock. Never accept this projection from HTTP.
-- Full canonical identities, payloads, segment/input references and membership
-- manifests are independently verified against the prepared intent after commit.
CREATE PROCEDURE ontology_i2.ManagedImportDatasetCore
    @generation uniqueidentifier,
    @expected_checkpoint bigint,
    @batch_json nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @@TRANCOUNT<>1 OR XACT_STATE()<>1
        THROW 51061, 'managed-transaction-required', 1;
    IF ISJSON(@batch_json)<>1 OR DATALENGTH(@batch_json)>8388608
        THROW 51061, 'managed-import-input-invalid', 1;
    DECLARE @initialization nvarchar(max)=JSON_QUERY(@batch_json,'$.initialization');
    IF @initialization IS NOT NULL
    BEGIN
        IF @expected_checkpoint<>0
            THROW 51061, 'managed-initial-state-invalid', 1;
        EXEC ontology_i2.ManagedInitializeImportCore @generation,@batch_json;
    END;
    DECLARE @previous_hash char(64),@change_seq bigint=@expected_checkpoint+1;
    SELECT @previous_hash=CASE WHEN @initialization IS NULL THEN last_audit_hash ELSE NULL END
        FROM ontology_i2.StoreState WITH(UPDLOCK,HOLDLOCK)
        WHERE singleton=1 AND store_generation=@generation AND restore_mode=0
        AND physical_schema_version='ontology-managed-records-2'
        AND last_change=CASE WHEN @initialization IS NULL THEN @expected_checkpoint ELSE 1 END;
    IF @@ROWCOUNT<>1 THROW 51062, 'managed-generation-conflict', 1;

    DECLARE @source_uid uniqueidentifier,@contract_uid uniqueidentifier,
        @version_uid uniqueidentifier,@catalog_revision bigint,
        @release_uid uniqueidentifier,@snapshot_uid uniqueidentifier,
        @snapshot_hash char(64),@snapshot_bytes varbinary(max),
        @dataset_uid uniqueidentifier,@dataset_hash char(64),@dataset_bytes varbinary(max),
        @ingest_uid uniqueidentifier,@ingest_bytes varbinary(max),
        @request_id uniqueidentifier,@request_hash char(64),@actor_ref nvarchar(128),
        @namespace_uid uniqueidentifier,@recorded_at varchar(32),@envelope varbinary(max),
        @change_hash char(64),@audit_hash char(64),@receipt_bytes varbinary(max),@receipt_hash char(64);
    SELECT @source_uid=source_uid,@contract_uid=contract_uid,@version_uid=version_uid,
        @catalog_revision=catalog_revision,@snapshot_uid=snapshot_uid,
        @snapshot_hash=snapshot_hash,@snapshot_bytes=CONVERT(varbinary(max),snapshot_hex,2),
        @dataset_uid=dataset_uid,@dataset_hash=dataset_hash,
        @dataset_bytes=CONVERT(varbinary(max),dataset_hex,2),
        @ingest_uid=ingest_uid,@ingest_bytes=CONVERT(varbinary(max),ingest_hex,2),
        @request_id=request_id,@request_hash=request_hash,@actor_ref=actor_ref,
        @namespace_uid=namespace_uid,@recorded_at=recorded_at,
        @envelope=CONVERT(varbinary(max),envelope_hex,2),@change_hash=change_hash,
        @audit_hash=audit_hash,@receipt_bytes=CONVERT(varbinary(max),receipt_hex,2),@receipt_hash=receipt_hash
    FROM OPENJSON(@batch_json) WITH(
        source_uid uniqueidentifier,contract_uid uniqueidentifier,version_uid uniqueidentifier,
        catalog_revision bigint,snapshot_uid uniqueidentifier,snapshot_hash char(64),
        snapshot_hex varchar(max),dataset_uid uniqueidentifier,dataset_hash char(64),
        dataset_hex varchar(max),ingest_uid uniqueidentifier,ingest_hex varchar(max),
        request_id uniqueidentifier,request_hash char(64),actor_ref nvarchar(128),
        namespace_uid uniqueidentifier,recorded_at varchar(32),envelope_hex varchar(max),
        change_hash char(64),audit_hash char(64),receipt_hex varchar(max),receipt_hash char(64));
    IF NOT EXISTS(SELECT 1 FROM ontology_i2.RecordContract WITH(HOLDLOCK)
        WHERE contract_uid=@contract_uid AND source_uid=@source_uid
        AND version_uid=@version_uid AND catalog_revision=@catalog_revision)
        THROW 51061, 'managed-contract-mismatch', 1;
    SELECT @release_uid=release_uid FROM ontology_i2.RecordContract WHERE contract_uid=@contract_uid;
    -- This slice only imports draft inspection data, never creates/releases
    -- publication or activates any execution binding.
    IF @release_uid IS NOT NULL OR NOT EXISTS(
        SELECT 1 FROM ontology_i2.CatalogRevision WHERE version_uid=@version_uid
        AND revision=@catalog_revision AND state='draft')
        THROW 51061, 'managed-draft-contract-required', 1;
    IF @initialization IS NULL AND EXISTS(SELECT 1 FROM ontology_i2.ChangeSet WHERE request_id=@request_id)
        THROW 51062, 'managed-request-id-conflict', 1;
    IF EXISTS(SELECT 1 FROM ontology_i2.Dataset WHERE dataset_uid=@dataset_uid)
        THROW 51062, 'managed-dataset-exists', 1;
    IF EXISTS(SELECT 1 FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=@snapshot_uid
        AND (source_uid<>@source_uid OR manifest_hash<>@snapshot_hash OR snapshot_bytes<>@snapshot_bytes))
        THROW 51061, 'managed-snapshot-conflict', 1;
    IF NOT EXISTS(SELECT 1 FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=@snapshot_uid)
        INSERT ontology_i2.SourceSnapshot(snapshot_uid,source_uid,manifest_hash,snapshot_bytes)
            VALUES(@snapshot_uid,@source_uid,@snapshot_hash,@snapshot_bytes);
    INSERT ontology_i2.IngestRun(ingest_uid,snapshot_uid,provenance_bytes,origin)
        VALUES(@ingest_uid,@snapshot_uid,@ingest_bytes,'operator-import');
    IF @initialization IS NULL
      INSERT ontology_i2.ChangeSet(change_seq,request_id,store_generation,recorded_at,
        actor_ref,namespace_uid,origin,request_hash,change_hash,previous_audit_hash,audit_hash,envelope)
        VALUES(@change_seq,@request_id,@generation,@recorded_at,@actor_ref,@namespace_uid,
        'operator-import',@request_hash,@change_hash,@previous_hash,@audit_hash,@envelope);

    DECLARE @records TABLE(
        record_uid uniqueidentifier PRIMARY KEY,record_kind varchar(16),
        definition_uid uniqueidentifier NULL,evidence_kind nvarchar(128) NULL,
        identity_hash char(64),identity_bytes varbinary(max),expected_revision bigint,
        selected_revision bigint,content_hash char(64),record_bytes varbinary(max),
        segment_bytes varbinary(max));
    INSERT @records SELECT record_uid,record_kind,definition_uid,evidence_kind,
        identity_hash,CONVERT(varbinary(max),identity_hex,2),expected_revision,
        selected_revision,content_hash,CONVERT(varbinary(max),record_hex,2),
        CONVERT(varbinary(max),segment_hex,2)
    FROM OPENJSON(@batch_json,'$.records') WITH(
        record_uid uniqueidentifier,record_kind varchar(16),definition_uid uniqueidentifier,
        evidence_kind nvarchar(128),identity_hash char(64),identity_hex varchar(max),
        expected_revision bigint,selected_revision bigint,content_hash char(64),
        record_hex varchar(max),segment_hex varchar(max));
    IF (SELECT COUNT(*) FROM @records)>10000
        OR EXISTS(SELECT 1 FROM @records WHERE expected_revision<0
            OR selected_revision NOT IN (expected_revision,expected_revision+1)
            OR selected_revision<1 OR DATALENGTH(record_bytes)>1048576
            OR DATALENGTH(identity_bytes)>1048576 OR DATALENGTH(segment_bytes)>1048576)
        THROW 51061, 'managed-record-input-invalid', 1;
    IF EXISTS(SELECT 1 FROM @records r JOIN ontology_i2.ManagedRecord m ON m.record_uid=r.record_uid
        WHERE m.source_uid<>@source_uid OR m.record_kind<>r.record_kind
        OR m.identity_bytes<>r.identity_bytes OR m.key_hash<>r.identity_hash
        OR ISNULL(m.head_revision,0)<>r.expected_revision
        OR ISNULL(CONVERT(varchar(36),m.definition_uid),'')<>ISNULL(CONVERT(varchar(36),r.definition_uid),'')
        OR ISNULL(m.evidence_kind,'')<>ISNULL(r.evidence_kind,''))
        OR EXISTS(SELECT 1 FROM @records r WHERE r.expected_revision>0 AND NOT EXISTS(
            SELECT 1 FROM ontology_i2.ManagedRecord m WHERE m.record_uid=r.record_uid))
        THROW 51062, 'managed-record-identity-or-revision-conflict', 1;
    IF EXISTS(SELECT 1 FROM @records r WHERE r.selected_revision=r.expected_revision
        AND NOT EXISTS(SELECT 1 FROM ontology_i2.RecordRevision v
            WHERE v.record_uid=r.record_uid AND v.revision=r.selected_revision
            AND v.content_hash=r.content_hash AND v.record_bytes=r.record_bytes
            AND v.contract_uid=@contract_uid AND v.version_uid=@version_uid
            AND v.catalog_revision=@catalog_revision AND v.release_uid IS NULL))
        THROW 51061, 'managed-unchanged-revision-mismatch', 1;
    IF EXISTS(SELECT 1 FROM @records r JOIN ontology_i2.DefinitionIdentity d
        ON d.definition_uid=r.definition_uid JOIN ontology_i2.CatalogVersion v
        ON v.version_uid=@version_uid
        WHERE d.catalog_uid<>v.catalog_uid OR d.kind<>r.record_kind)
        THROW 51061, 'managed-definition-scope-mismatch', 1;
    INSERT ontology_i2.ManagedRecord(record_uid,source_uid,record_kind,definition_uid,
        evidence_kind,key_hash,identity_bytes,head_revision)
        SELECT r.record_uid,@source_uid,r.record_kind,r.definition_uid,r.evidence_kind,
        r.identity_hash,r.identity_bytes,NULL FROM @records r
        WHERE r.expected_revision=0;
    INSERT ontology_i2.RecordRevision(record_uid,revision,change_seq,release_uid,contract_uid,
        prior_revision,correction_of_revision,content_hash,record_bytes,version_uid,catalog_revision)
        SELECT record_uid,selected_revision,@change_seq,NULL,@contract_uid,
        NULLIF(expected_revision,0),NULL,content_hash,record_bytes,@version_uid,@catalog_revision
        FROM @records WHERE selected_revision=expected_revision+1;
    INSERT ontology_i2.RecordSegment(record_uid,revision,segment_no,segment_bytes,
        snapshot_uid,ingest_uid,calculation_uid)
        SELECT record_uid,selected_revision,1,segment_bytes,@snapshot_uid,@ingest_uid,NULL
        FROM @records WHERE selected_revision=expected_revision+1;
    INSERT ontology_i2.Dataset(dataset_uid,release_uid,source_uid,snapshot_uid,manifest_hash,
        dataset_bytes,status,contract_uid,version_uid,catalog_revision,snapshot_manifest_hash)
        VALUES(@dataset_uid,NULL,@source_uid,@snapshot_uid,@dataset_hash,@dataset_bytes,'sealed',
        @contract_uid,@version_uid,@catalog_revision,@snapshot_hash);
    INSERT ontology_i2.DatasetRecord(dataset_uid,record_uid,selected_revision)
        SELECT @dataset_uid,record_uid,selected_revision FROM @records;
    INSERT ontology_i2.DatasetMember(dataset_uid,record_uid,revision,segment_no)
        SELECT @dataset_uid,record_uid,selected_revision,1 FROM @records;
    INSERT ontology_i2.DatasetState(dataset_uid,revision,change_seq,status)
        VALUES(@dataset_uid,1,@change_seq,'sealed');

    DECLARE @endpoints TABLE(record_uid uniqueidentifier,direction varchar(6),
        entity_record_uid uniqueidentifier,PRIMARY KEY(record_uid,direction));
    INSERT @endpoints SELECT record_uid,direction,entity_record_uid
        FROM OPENJSON(@batch_json,'$.endpoints') WITH(
            record_uid uniqueidentifier,direction varchar(6),entity_record_uid uniqueidentifier);
    IF EXISTS(SELECT 1 FROM @endpoints e LEFT JOIN @records r ON r.record_uid=e.record_uid
        LEFT JOIN @records entity ON entity.record_uid=e.entity_record_uid
        WHERE r.record_uid IS NULL OR r.record_kind<>'relationship'
           OR entity.record_uid IS NULL OR entity.record_kind<>'entity')
        OR EXISTS(SELECT 1 FROM @records r WHERE r.record_kind='relationship'
            AND (SELECT COUNT(*) FROM @endpoints e WHERE e.record_uid=r.record_uid)<>2)
        THROW 51061, 'managed-endpoint-closure-invalid', 1;
    INSERT ontology_i2.RelationshipEndpoint(record_uid,revision,segment_no,direction,entity_record_uid)
        SELECT r.record_uid,r.selected_revision,1,e.direction,e.entity_record_uid
        FROM @endpoints e JOIN @records r ON r.record_uid=e.record_uid
        WHERE r.selected_revision=r.expected_revision+1;
    DECLARE @inputs TABLE(record_uid uniqueidentifier,ordinal int,input_record_uid uniqueidentifier,
        input_revision bigint,input_segment_no int,role varchar(128),PRIMARY KEY(record_uid,ordinal));
    INSERT @inputs SELECT record_uid,ordinal,input_record_uid,input_revision,input_segment_no,role
        FROM OPENJSON(@batch_json,'$.inputs') WITH(record_uid uniqueidentifier,ordinal int,
            input_record_uid uniqueidentifier,input_revision bigint,input_segment_no int,role varchar(128));
    IF EXISTS(SELECT 1 FROM @inputs i LEFT JOIN @records r ON r.record_uid=i.record_uid
        LEFT JOIN @records input ON input.record_uid=i.input_record_uid
        WHERE r.record_uid IS NULL OR r.record_kind<>'evidence' OR input.record_uid IS NULL
            OR i.input_revision<>input.selected_revision OR i.input_segment_no<>1)
        OR EXISTS(SELECT 1 FROM @records r WHERE r.record_kind='evidence'
            AND NOT EXISTS(SELECT 1 FROM @inputs i WHERE i.record_uid=r.record_uid))
        THROW 51061, 'managed-evidence-closure-invalid', 1;
    INSERT ontology_i2.EvidenceLink(record_uid,revision,segment_no,ordinal,input_record_uid,
        input_revision,input_segment_no,role)
        SELECT r.record_uid,r.selected_revision,1,i.ordinal,i.input_record_uid,
        i.input_revision,i.input_segment_no,i.role
        FROM @inputs i JOIN @records r ON r.record_uid=i.record_uid
        WHERE r.selected_revision=r.expected_revision+1;
    UPDATE m SET head_revision=r.selected_revision FROM ontology_i2.ManagedRecord m
        JOIN @records r ON r.record_uid=m.record_uid;
    INSERT ontology_i2.HistoryStatus(group_uid,completeness,gaps_bytes,scope_kind,scope_uid)
        VALUES(NULL,'baseline-only',CONVERT(varbinary(max),JSON_VALUE(@batch_json,'$.gaps_hex'),2),
        'dataset',@dataset_uid);
    INSERT ontology_i2.HistoryStatus(group_uid,completeness,gaps_bytes,scope_kind,scope_uid)
        SELECT NULL,'baseline-only',CONVERT(varbinary(max),JSON_VALUE(@batch_json,'$.gaps_hex'),2),
        'record',r.record_uid FROM @records r WHERE NOT EXISTS(
            SELECT 1 FROM ontology_i2.HistoryStatus h WHERE h.scope_kind='record' AND h.scope_uid=r.record_uid);
    INSERT ontology_i2.AuditTarget(change_seq,ordinal,target_kind,target_uid,before_hash,after_hash)
        SELECT @change_seq,ROW_NUMBER() OVER(ORDER BY CONVERT(char(36),r.record_uid)
            COLLATE Latin1_General_100_BIN2),'record',r.record_uid,prior.content_hash,r.content_hash
        FROM @records r LEFT JOIN ontology_i2.RecordRevision prior
            ON prior.record_uid=r.record_uid AND prior.revision=r.expected_revision;
    INSERT ontology_i2.AuditTarget(change_seq,ordinal,target_kind,target_uid,before_hash,after_hash)
        SELECT @change_seq,COUNT(*)+1,'dataset',@dataset_uid,NULL,@dataset_hash FROM @records;
    IF @initialization IS NOT NULL
      INSERT ontology_i2.AuditTarget(change_seq,ordinal,target_kind,target_uid,before_hash,after_hash)
        SELECT @change_seq,COUNT(*)+2,'catalog',
            CONVERT(uniqueidentifier,JSON_VALUE(@initialization,'$.version_uid')),NULL,
            JSON_VALUE(@initialization,'$.document_hash') FROM @records;
    INSERT ontology_i2.MutationReceipt(request_id,store_generation,request_hash,receipt_bytes,receipt_hash)
        VALUES(@request_id,@generation,@request_hash,@receipt_bytes,@receipt_hash);
    UPDATE ontology_i2.StoreState SET last_change=@change_seq,last_audit_hash=@audit_hash WHERE singleton=1;
    SELECT @dataset_uid AS dataset_uid,@change_seq AS change_seq;
END;
