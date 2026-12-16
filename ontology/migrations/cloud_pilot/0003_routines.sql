-- Private finite RPC-envelope guard. No generic caller-supplied JSON schema.
CREATE PROCEDURE ontology_pilot_synthetic.assert_input @operation varchar(40),@input nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    IF ISJSON(@input,OBJECT)<>1 THROW 51000,'validation-failed',1;
    DECLARE @fields nvarchar(max),@required nvarchar(max);
    IF @operation IN('read_subject','list_catalogs') BEGIN SET @fields='[]'; SET @required='[]'; END;
    IF @operation='list_versions' BEGIN SET @fields='["catalog_id","limit","after_version"]'; SET @required='["catalog_id"]'; END;
    IF @operation IN('read_version','read_release') BEGIN SET @fields='["catalog_id","version"]'; SET @required=@fields; END;
    IF @operation='read_version_revision' BEGIN SET @fields='["catalog_id","version","revision"]'; SET @required=@fields; END;
    IF @operation='list_version_history' BEGIN SET @fields='["catalog_id","version","limit","after_revision"]'; SET @required='["catalog_id","version"]'; END;
    IF @operation IN('read_assignment','resolve_assignment') BEGIN SET @fields='["use_case_id"]'; SET @required=@fields; END;
    IF @operation='list_assignment_history' BEGIN SET @fields='["use_case_id","limit","after_revision"]'; SET @required='["use_case_id"]'; END;
    IF @operation='copy_draft'
    BEGIN
        SET @fields='["catalog_id","source_catalog_id","source_version","expected_source_revision","catalog_version","name","description","change_summary"]';
        SET @required=@fields;
    END;
    IF @operation='save_draft' BEGIN SET @fields='["catalog_id","version","expected_revision","catalog"]'; SET @required=@fields; END;
    IF @operation IN('validate_version','review_version','publish_version','retire_version')
        BEGIN SET @fields='["catalog_id","version","expected_revision"]'; SET @required=@fields; END;
    IF @operation='assign_release' BEGIN SET @fields='["use_case_id","expected_revision","target"]'; SET @required=@fields; END;
    IF @operation='unassign' BEGIN SET @fields='["use_case_id","expected_revision"]'; SET @required=@fields; END;
    IF @operation='seed_draft' BEGIN SET @fields='["catalog_id","catalog","catalog_sha256","manifest_sha256"]'; SET @required=@fields; END;
    IF @fields IS NULL OR EXISTS(SELECT 1 FROM OPENJSON(@input) i WHERE NOT EXISTS(
        SELECT 1 FROM OPENJSON(@fields) f WHERE CONVERT(varbinary(max),i.[key])=CONVERT(varbinary(max),f.value)))
        OR EXISTS(SELECT 1 FROM OPENJSON(@required) r WHERE NOT EXISTS(
            SELECT 1 FROM OPENJSON(@input) i WHERE CONVERT(varbinary(max),i.[key])=CONVERT(varbinary(max),r.value) AND i.type<>0))
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM OPENJSON(@input) WHERE
        ([key] IN('catalog','target') AND type<>5)
        OR ([key] IN('name','description','change_summary') AND
            (type<>1 OR LEN((value+N'#') COLLATE Latin1_General_100_BIN2_UTF8)-1 NOT BETWEEN 1 AND 2000
                OR NOT REGEXP_LIKE(value,'[^\p{Z}\t\n\v\f\r\x85\x1c-\x1f]','c')))
        OR ([key] IN('limit') AND (type<>2 OR NOT REGEXP_LIKE(value,'^[1-9][0-9]{0,2}$','c')
            OR TRY_CONVERT(int,value) NOT BETWEEN 1 AND 100))
        OR ([key] IN('catalog_sha256','manifest_sha256') AND (type<>1 OR NOT REGEXP_LIKE(value,'^[0-9a-f]{64}$','c'))))
        THROW 51000,'validation-failed',1;
END;
GO
-- All modules run AS CALLER. Ownership chaining, SID visibility, execute-only
-- permission denials, JSON/UTF8/hash semantics and SERIALIZABLE locks require
-- real-target qualification before an owner enables deployment.
CREATE PROCEDURE ontology_pilot_synthetic.dispatch
    @operation varchar(40), @policy_digest varchar(64),
    @input nvarchar(max), @request_id uniqueidentifier=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 15000;
    SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
    DECLARE @output nvarchar(max),@pid int=USER_ID(),@sid varbinary(85),
        @tenant uniqueidentifier,@oid uniqueidentifier,@person nvarchar(128),
        @now datetime2(7)=SYSUTCDATETIME(),@mutation bit=0;
    IF @operation IN('copy_draft','save_draft','validate_version','review_version','publish_version','retire_version','assign_release','unassign','seed_draft')
        SET @mutation=1;
    BEGIN TRY
        IF @@TRANCOUNT<>0 THROW 51000,'store-unavailable',1;
        BEGIN TRANSACTION;
        DECLARE @lock int;
        SELECT @lock=singleton FROM ontology_pilot_synthetic.StoreLock WITH(UPDLOCK,HOLDLOCK);
        IF @lock<>1 OR @lock IS NULL OR (SELECT COUNT(*) FROM ontology_pilot_synthetic.StoreLock)<>1
            THROW 51000,'store-unavailable',1;
        IF NOT REGEXP_LIKE(@policy_digest,'^[0-9a-f]{64}$','c') OR NOT EXISTS(
            SELECT 1 FROM ontology_pilot_synthetic.PolicyState WHERE singleton=1
            AND manifest_digest=CONVERT(binary(32),@policy_digest,2))
            THROW 51000,'configuration-mismatch',1;
        SELECT @sid=sid FROM sys.database_principals WHERE principal_id=@pid AND type='E';
        SELECT @tenant=tenant_id,@oid=oid,@person=person_ref
            FROM ontology_pilot_synthetic.PrincipalBinding
            WHERE principal_id=@pid AND principal_sid=@sid AND enabled=1;
        IF @tenant IS NULL OR @pid IN(0,1,2,3,4) OR @sid IS NULL
            THROW 51000,'identity-binding-denied',1;
        IF ISJSON(@input)<>1 OR DATALENGTH(@input)>2097152
            THROW 51000,'validation-failed',1;
        EXEC ontology_pilot_synthetic.assert_input @operation,@input;
        IF @mutation=1 AND @request_id IS NULL THROW 51000,'validation-failed',1;
        IF @mutation=1 AND EXISTS(SELECT 1 FROM ontology_pilot_synthetic.AuditEvent WHERE request_id=@request_id)
            THROW 51000,'state-conflict',1;
        -- Validate direct-RPC selectors before narrowing into bounded variables.
        IF EXISTS(SELECT 1 FROM OPENJSON(@input) WHERE
            ([key] IN('catalog_id','source_catalog_id','use_case_id')
                AND (type<>1 OR LEN(value)>128 OR NOT REGEXP_LIKE(value,'^[a-z][a-z0-9]*([._-][a-z0-9]+)*$','c')))
            OR ([key] IN('version','catalog_version','source_version','after_version')
                AND type<>0 AND (type<>1 OR LEN(value)>128 OR NOT REGEXP_LIKE(value,'^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$','c')))
            OR ([key] IN('revision','expected_revision','expected_source_revision','after_revision')
                AND type<>0 AND (type<>2 OR NOT REGEXP_LIKE(value,'^(0|[1-9][0-9]*)$','c')
                    OR TRY_CONVERT(bigint,value) NOT BETWEEN 0 AND 9007199254740991)))
            THROW 51000,'validation-failed',1;
        IF EXISTS(SELECT [key] COLLATE Latin1_General_100_BIN2 FROM OPENJSON(@input) GROUP BY [key] COLLATE Latin1_General_100_BIN2 HAVING COUNT(*)>1)
            THROW 51000,'validation-failed',1;
        DECLARE @c nvarchar(128)=JSON_VALUE(@input,'$.catalog_id'),
            @v nvarchar(128)=JSON_VALUE(@input,'$.version'),
            @u nvarchar(128)=JSON_VALUE(@input,'$.use_case_id'),
            @expected bigint=TRY_CONVERT(bigint,JSON_VALUE(@input,'$.expected_revision')),
            @limit int=COALESCE(TRY_CONVERT(int,JSON_VALUE(@input,'$.limit')),50),
            @after bigint=COALESCE(TRY_CONVERT(bigint,JSON_VALUE(@input,'$.after_revision')),0),
            @afterv nvarchar(128)=JSON_VALUE(@input,'$.after_version'),
            @r bigint,@state varchar(12),@release uniqueidentifier,@previous uniqueidentifier,
            @doc nvarchar(max),@old nvarchar(max),@bytes varbinary(max),@hash binary(32),
            @validation binary(32),@reviewhash binary(32),@reviewer nvarchar(128),@reviewed datetime2(7),
            @schema binary(32),@validator binary(32),@action varchar(20),@role varchar(12),@next bigint;
        SELECT @schema=schema_digest,@validator=validator_digest
            FROM ontology_pilot_synthetic.SchemaMigration WHERE version=1;
        IF @schema IS NULL OR @validator IS NULL THROW 51000,'configuration-mismatch',1;
        IF @limit NOT BETWEEN 1 AND 100 THROW 51000,'validation-failed',1;
        IF @c IS NOT NULL AND NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant WHERE principal_id=@pid AND catalog_id=@c)
            THROW 51000,'access-denied',1;
        IF @u IS NOT NULL AND NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.UseCaseGrant WHERE principal_id=@pid AND use_case_id=@u)
            THROW 51000,'access-denied',1;
        IF @operation='read_subject'
            SET @output=(SELECT tenant_id=LOWER(CONVERT(varchar(36),@tenant)),oid=LOWER(CONVERT(varchar(36),@oid)),
                person_ref=@person,policy_digest=@policy_digest,
                schema_sha256=LOWER(CONVERT(varchar(64),schema_digest,2)),
                validator_sha256=LOWER(CONVERT(varchar(64),validator_digest,2)),
                migration_sha256=LOWER(CONVERT(varchar(64),artifact_digest,2))
                FROM ontology_pilot_synthetic.SchemaMigration WHERE version=1 FOR JSON PATH,WITHOUT_ARRAY_WRAPPER);
        ELSE IF @operation='list_catalogs'
            SET @output=(SELECT c.catalog_id,c.name FROM ontology_pilot_synthetic.Catalog c
                WHERE EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant g WHERE g.principal_id=@pid AND g.catalog_id=c.catalog_id)
                ORDER BY c.catalog_id FOR JSON PATH);
        ELSE IF @operation='list_versions'
        BEGIN
            IF @c IS NULL THROW 51000,'validation-failed',1;
            DECLARE @versions TABLE(version nvarchar(128) COLLATE Latin1_General_100_BIN2 PRIMARY KEY,record nvarchar(max));
            INSERT @versions SELECT TOP(@limit+1) version,ontology_pilot_synthetic.record(catalog_id,version,revision)
                FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@c AND (@afterv IS NULL OR version>@afterv)
                ORDER BY version;
            SET @output=(SELECT items=JSON_QUERY((SELECT TOP(@limit)
                    catalog_id=JSON_VALUE(record,'$.catalog_id'),catalog_version=version,
                    revision=TRY_CONVERT(bigint,JSON_VALUE(record,'$.revision')),state=JSON_VALUE(record,'$.state'),
                    document_sha256=JSON_VALUE(record,'$.document_sha256'),release=JSON_QUERY(record,'$.release')
                    FROM @versions ORDER BY version FOR JSON PATH,INCLUDE_NULL_VALUES)),
                next_after=CASE WHEN (SELECT COUNT(*) FROM @versions)>@limit
                    THEN (SELECT MAX(version) FROM (SELECT TOP(@limit) version FROM @versions ORDER BY version) x) END
                FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
        END
        ELSE IF @u IS NOT NULL
        BEGIN
            SELECT @r=revision,@release=release_id FROM ontology_pilot_synthetic.UseCaseAssignment WHERE use_case_id=@u;
            SET @r=COALESCE(@r,0);
            IF @release IS NOT NULL
            BEGIN
                SELECT @c=catalog_id,@v=version FROM ontology_pilot_synthetic.Release WHERE release_id=@release;
                IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant WHERE principal_id=@pid AND catalog_id=@c)
                    THROW 51000,'access-denied',1;
                SELECT @state=state FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@c AND version=@v;
            END;
            IF @operation='list_assignment_history'
            BEGIN
                DECLARE @ah TABLE(revision bigint PRIMARY KEY,request_id uniqueidentifier,action varchar(20),
                    actor_ref nvarchar(128),occurred_at datetime2(7),previous_target uniqueidentifier,target uniqueidentifier);
                INSERT @ah SELECT TOP(@limit+1) revision,request_id,action,actor_ref,occurred_at,previous_target,target
                    FROM ontology_pilot_synthetic.AssignmentRevision WHERE use_case_id=@u AND revision>@after ORDER BY revision;
                SET @output=(SELECT items=JSON_QUERY((
                    SELECT h.revision,h.action,request_id=LOWER(CONVERT(varchar(36),h.request_id)),h.actor_ref,
                        occurred_at=CONVERT(varchar(33),h.occurred_at,126)+'Z',document_sha256=CONVERT(varchar(64),NULL),
                        previous_target=JSON_QUERY(ontology_pilot_synthetic.pin(h.previous_target)),
                        target=JSON_QUERY(ontology_pilot_synthetic.pin(h.target))
                    FROM (SELECT TOP(@limit) * FROM @ah ORDER BY revision) h
                    WHERE NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.Release x
                        WHERE x.release_id IN(h.previous_target,h.target) AND NOT EXISTS(
                            SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant g WHERE g.principal_id=@pid AND g.catalog_id=x.catalog_id))
                    ORDER BY h.revision FOR JSON PATH,INCLUDE_NULL_VALUES)),
                    next_after=CASE WHEN (SELECT COUNT(*) FROM @ah)>@limit
                        THEN (SELECT MAX(revision) FROM (SELECT TOP(@limit) revision FROM @ah ORDER BY revision) x) END
                    FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
            END
            ELSE
            BEGIN
                IF @operation IN('assign_release','unassign')
                BEGIN
                    IF @expected IS NULL OR @expected<>@r THROW 51000,'revision-conflict',1;
                    IF @r>=9007199254740991 THROW 51000,'state-conflict',1;
                    IF @release IS NOT NULL AND NOT EXISTS(
                        SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant WHERE principal_id=@pid AND catalog_id=@c AND role='publisher')
                        THROW 51000,'access-denied',1;
                    SET @previous=@release;
                    IF @operation='unassign'
                    BEGIN
                        IF @release IS NULL THROW 51000,'assignment-unassigned',1;
                        SET @release=NULL; SET @state=NULL; SET @action='unassign';
                    END
                    ELSE
                    BEGIN
                        DECLARE @target nvarchar(max)=JSON_QUERY(@input,'$.target'),@pin nvarchar(max);
                        SET @c=JSON_VALUE(@target,'$.catalog_id'); SET @v=JSON_VALUE(@target,'$.catalog_version');
                        IF @c IS NULL OR @v IS NULL OR NOT EXISTS(
                            SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant WHERE principal_id=@pid AND catalog_id=@c AND role='publisher')
                            THROW 51000,'access-denied',1;
                        SELECT @release=release_id,@state=state FROM ontology_pilot_synthetic.CatalogVersion
                            WHERE catalog_id=@c AND version=@v;
                        IF @state='retired' THROW 51000,'target-retired',1;
                        IF @state IS NULL OR @state<>'published' OR @release IS NULL THROW 51000,'state-conflict',1;
                        SET @pin=ontology_pilot_synthetic.pin(@release);
                        IF EXISTS(SELECT CONVERT(varbinary(max),[key]),CONVERT(varbinary(max),value),type FROM OPENJSON(@pin)
                            EXCEPT SELECT CONVERT(varbinary(max),[key]),CONVERT(varbinary(max),value),type FROM OPENJSON(@target))
                            OR EXISTS(SELECT CONVERT(varbinary(max),[key]),CONVERT(varbinary(max),value),type FROM OPENJSON(@target)
                            EXCEPT SELECT CONVERT(varbinary(max),[key]),CONVERT(varbinary(max),value),type FROM OPENJSON(@pin))
                            THROW 51000,'pin-mismatch',1;
                        SET @action='assign';
                    END;
                    SET @r+=1;
                    IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.UseCaseAssignment WHERE use_case_id=@u)
                        INSERT ontology_pilot_synthetic.UseCaseAssignment VALUES(@u,NULL,NULL);
                    INSERT ontology_pilot_synthetic.AssignmentRevision
                        VALUES(@u,@r,@release,@previous,@action,@person,@request_id,@now);
                    UPDATE ontology_pilot_synthetic.UseCaseAssignment SET revision=@r,release_id=@release WHERE use_case_id=@u;
                    INSERT ontology_pilot_synthetic.AuditEvent VALUES(
                        @request_id,'assignment',@u,'',@r,@action,@tenant,@oid,@person,@pid,@sid,@previous,@release,NULL,@now);
                    IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.UseCaseAssignment h
                        JOIN ontology_pilot_synthetic.AssignmentRevision s ON s.use_case_id=h.use_case_id AND s.revision=h.revision
                        JOIN ontology_pilot_synthetic.AuditEvent a ON a.request_id=s.request_id
                        WHERE h.use_case_id=@u AND h.revision=@r AND a.revision=@r
                        AND (h.release_id=s.target OR (h.release_id IS NULL AND s.target IS NULL)))
                        THROW 51000,'store-unavailable',1;
                END;
                IF @operation='resolve_assignment'
                BEGIN
                    IF @release IS NULL THROW 51000,'assignment-unassigned',1;
                    IF @state='retired' THROW 51000,'target-retired',1;
                    IF @state IS NULL OR @state<>'published' THROW 51000,'state-conflict',1;
                    SET @output=(SELECT assignment_revision=@r,target=JSON_QUERY(ontology_pilot_synthetic.pin(@release))
                        FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
                END
                ELSE IF @operation IN('read_assignment','assign_release','unassign')
                    SET @output=(SELECT use_case_id=@u,revision=@r,target=JSON_QUERY(ontology_pilot_synthetic.pin(@release)),
                        target_state=@state FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
            END;
        END
        ELSE IF @c IS NOT NULL
        BEGIN
            IF @operation IN('copy_draft','seed_draft')
            BEGIN
                SET @v=JSON_VALUE(@input,'$.catalog_version');
                IF @operation='seed_draft'
                BEGIN
                    SET @doc=JSON_QUERY(@input,'$.catalog');
                    SET @v=JSON_VALUE(@doc,'$.catalog_version');
                    IF JSON_VALUE(@doc,'$.catalog_id') COLLATE Latin1_General_100_BIN2<>@c
                        OR LOWER(CONVERT(varchar(64),HASHBYTES('SHA2_256',ontology_pilot_synthetic.utf8(@doc)),2))<>JSON_VALUE(@input,'$.catalog_sha256')
                        OR NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.SeedPermit
                            WHERE catalog_id=@c AND version=@v
                            AND catalog_digest=HASHBYTES('SHA2_256',ontology_pilot_synthetic.utf8(@doc))
                            AND LOWER(CONVERT(varchar(64),manifest_digest,2))=JSON_VALUE(@input,'$.manifest_sha256'))
                        THROW 51000,'validation-failed',1;
                    SET @action='seed-draft';
                END
                ELSE
                BEGIN
                    DECLARE @sc nvarchar(128)=JSON_VALUE(@input,'$.source_catalog_id'),
                        @sv nvarchar(128)=JSON_VALUE(@input,'$.source_version'),@sr bigint;
                    IF @sc IS NULL OR @sv IS NULL OR NOT EXISTS(
                        SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant WHERE principal_id=@pid AND catalog_id=@sc)
                        THROW 51000,'access-denied',1;
                    SELECT @sr=revision FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@sc AND version=@sv;
                    IF @sr IS NULL THROW 51000,'not-found',1;
                    IF @sr<>TRY_CONVERT(bigint,JSON_VALUE(@input,'$.expected_source_revision'))
                        OR JSON_VALUE(@input,'$.expected_source_revision') IS NULL THROW 51000,'revision-conflict',1;
                    IF @sc<>@c AND EXISTS(SELECT 1 FROM ontology_pilot_synthetic.Catalog WHERE catalog_id=@c)
                        THROW 51000,'destination-exists',1;
                    SELECT @doc=ontology_pilot_synthetic.text_document(document_bytes)
                        FROM ontology_pilot_synthetic.CatalogRevision WHERE catalog_id=@sc AND version=@sv AND revision=@sr;
                    SET @doc=JSON_MODIFY(@doc,'$.catalog_id',@c);
                    SET @doc=JSON_MODIFY(@doc,'$.catalog_version',@v);
                    SET @doc=JSON_MODIFY(@doc,'$.name',JSON_VALUE(@input,'$.name'));
                    SET @doc=JSON_MODIFY(@doc,'$.description',JSON_VALUE(@input,'$.description'));
                    SET @doc=JSON_MODIFY(@doc,'$.governance.change_summary',JSON_VALUE(@input,'$.change_summary'));
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.status','draft');
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.reviewed_by',NULL);
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.reviewed_at',NULL);
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.published_at',NULL);
                    SET @action='copy-draft';
                END;
                IF @v IS NULL OR EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@c AND version=@v)
                    THROW 51000,'destination-exists',1;
                SET @r=0; SET @role='editor'; SET @state='draft';
            END
            ELSE
            BEGIN
                SELECT @r=revision,@state=state,@release=release_id FROM ontology_pilot_synthetic.CatalogVersion
                    WHERE catalog_id=@c AND version=@v;
                IF @r IS NULL THROW 51000,'not-found',1;
                SELECT @doc=ontology_pilot_synthetic.text_document(document_bytes),@bytes=document_bytes,@hash=document_hash,
                    @validation=validation_hash,@reviewhash=review_hash,@reviewer=reviewer_ref,@reviewed=reviewed_at
                    FROM ontology_pilot_synthetic.CatalogRevision WHERE catalog_id=@c AND version=@v AND revision=@r;
            END;
            IF @operation IN('read_version','read_version_revision')
            BEGIN
                SET @next=CASE WHEN @operation='read_version_revision' THEN TRY_CONVERT(bigint,JSON_VALUE(@input,'$.revision')) ELSE @r END;
                SET @output=ontology_pilot_synthetic.record(@c,@v,@next);
                IF @output IS NULL THROW 51000,'not-found',1;
            END
            ELSE IF @operation='read_release'
            BEGIN
                IF @release IS NULL THROW 51000,'not-found',1;
                DECLARE @rb varbinary(max);
                SELECT @rb=release_bytes FROM ontology_pilot_synthetic.Release WHERE release_id=@release;
                SET @output=(SELECT catalog_id=@c,catalog_version=@v,
                    bytes=CAST(N'' AS xml).value('xs:base64Binary(sql:variable("@rb"))','varchar(max)'),
                    release_id=LOWER(CONVERT(varchar(36),@release)),
                    release_sha256=LOWER(CONVERT(varchar(64),release_hash,2)),published_revision,current_revision=@r
                    FROM ontology_pilot_synthetic.Release WHERE release_id=@release
                    FOR JSON PATH,WITHOUT_ARRAY_WRAPPER);
            END
            ELSE IF @operation='list_version_history'
            BEGIN
                DECLARE @vh TABLE(revision bigint PRIMARY KEY,action varchar(20),request_id uniqueidentifier,
                    actor_ref nvarchar(128),occurred_at datetime2(7),document_hash binary(32));
                INSERT @vh SELECT TOP(@limit+1) revision,action,request_id,actor_ref,occurred_at,document_hash
                    FROM ontology_pilot_synthetic.CatalogRevision WHERE catalog_id=@c AND version=@v AND revision>@after ORDER BY revision;
                SET @output=(SELECT items=JSON_QUERY((SELECT TOP(@limit) revision,action,
                    request_id=LOWER(CONVERT(varchar(36),request_id)),actor_ref,occurred_at=CONVERT(varchar(33),occurred_at,126)+'Z',
                    document_sha256=LOWER(CONVERT(varchar(64),document_hash,2)),
                    previous_target=CONVERT(nvarchar(max),NULL),target=CONVERT(nvarchar(max),NULL)
                    FROM @vh ORDER BY revision FOR JSON PATH,INCLUDE_NULL_VALUES)),
                    next_after=CASE WHEN (SELECT COUNT(*) FROM @vh)>@limit THEN
                        (SELECT MAX(revision) FROM (SELECT TOP(@limit) revision FROM @vh ORDER BY revision) x) END
                    FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
            END
            ELSE IF @mutation=1
            BEGIN
                IF @r>=9007199254740991 THROW 51000,'state-conflict',1;
                IF @operation NOT IN('copy_draft','seed_draft') AND (@expected IS NULL OR @expected<>@r)
                    THROW 51000,'revision-conflict',1;
                IF @operation='save_draft'
                BEGIN
                    IF @state NOT IN('draft','validated','reviewed') THROW 51000,'state-conflict',1;
                    SET @old=@doc; SET @doc=JSON_QUERY(@input,'$.catalog');
                    EXEC ontology_pilot_synthetic.assert_catalog @doc;
                    EXEC ontology_pilot_synthetic.assert_preserved @old,@doc;
                    SET @state='draft'; SET @validation=NULL; SET @reviewer=NULL; SET @reviewed=NULL; SET @reviewhash=NULL;
                    SET @role='editor'; SET @action='save-draft';
                END;
                IF @operation IN('copy_draft','seed_draft','save_draft') AND (
                    JSON_VALUE(@doc,'$.governance.status')<>'draft'
                    OR JSON_VALUE(@doc,'$.governance.reviewed_by') IS NOT NULL
                    OR JSON_VALUE(@doc,'$.governance.reviewed_at') IS NOT NULL
                    OR JSON_VALUE(@doc,'$.governance.published_at') IS NOT NULL)
                    THROW 51000,'validation-failed',1;
                IF @operation='validate_version'
                BEGIN
                    IF @state<>'draft' THROW 51000,'state-conflict',1;
                    SET @state='validated'; SET @role='editor'; SET @action='validate';
                    SET @validation=@hash;
                END;
                IF @operation IN('review_version','publish_version')
                BEGIN
                    IF @validation IS NULL OR @validation<>@hash OR EXISTS(
                        SELECT 1 FROM ontology_pilot_synthetic.CatalogRevision
                        WHERE catalog_id=@c AND version=@v AND revision=@r AND
                        (schema_hash IS NULL OR validator_hash IS NULL OR schema_hash<>@schema OR validator_hash<>@validator))
                        THROW 51000,'state-conflict',1;
                    IF EXISTS(SELECT 1 FROM ontology_pilot_synthetic.VersionEditor WHERE catalog_id=@c AND version=@v
                        AND ((tenant_id=@tenant AND oid=@oid) OR person_ref=@person))
                        THROW 51000,'access-denied',1;
                END;
                IF @operation='review_version'
                BEGIN
                    IF @state<>'validated' THROW 51000,'state-conflict',1;
                    SET @reviewer=@person; SET @reviewed=@now; SET @reviewhash=@hash;
                    SET @state='reviewed'; SET @role='reviewer'; SET @action='review';
                END;
                IF @operation='publish_version'
                BEGIN
                    IF @state<>'reviewed' OR @reviewhash IS NULL OR @reviewhash<>@hash OR @reviewer IS NULL
                        THROW 51000,'state-conflict',1;
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.status','published');
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.reviewed_by',@reviewer);
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.reviewed_at',CONVERT(varchar(33),@reviewed,126)+'Z');
                    SET @doc=JSON_MODIFY(@doc,'strict $.governance.published_at',CONVERT(varchar(33),@now,126)+'Z');
                    SET @release=NEWID(); SET @state='published'; SET @role='publisher'; SET @action='publish';
                END;
                IF @operation='retire_version'
                BEGIN
                    IF @state<>'published' OR @release IS NULL THROW 51000,'state-conflict',1;
                    SET @state='retired'; SET @role='publisher'; SET @action='retire';
                END;
                IF @action IS NULL OR @role IS NULL THROW 51000,'validation-failed',1;
                IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogGrant
                    WHERE principal_id=@pid AND catalog_id=@c AND role=@role)
                    THROW 51000,'access-denied',1;
                EXEC ontology_pilot_synthetic.assert_catalog @doc;
                SET @bytes=ontology_pilot_synthetic.utf8(@doc); SET @hash=HASHBYTES('SHA2_256',@bytes); SET @r+=1;
                IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.Catalog WHERE catalog_id=@c)
                    INSERT ontology_pilot_synthetic.Catalog VALUES(@c,JSON_VALUE(@doc,'$.name'));
                IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogVersion WHERE catalog_id=@c AND version=@v)
                    INSERT ontology_pilot_synthetic.CatalogVersion VALUES(@c,@v,NULL,'draft',NULL);
                INSERT ontology_pilot_synthetic.CatalogRevision VALUES(
                    @c,@v,@r,@bytes,@hash,@state,@validation,CASE WHEN @validation IS NOT NULL THEN @schema END,
                    CASE WHEN @validation IS NOT NULL THEN @validator END,@reviewer,@reviewed,@reviewhash,
                    CASE WHEN @action<>'publish' THEN @release END,@request_id,@tenant,@oid,@person,@now,@action);
                IF @action IN('copy-draft','seed-draft','save-draft') AND NOT EXISTS(
                    SELECT 1 FROM ontology_pilot_synthetic.VersionEditor WHERE catalog_id=@c AND version=@v AND tenant_id=@tenant AND oid=@oid)
                    INSERT ontology_pilot_synthetic.VersionEditor VALUES(@c,@v,@tenant,@oid,@person,@r);
                IF @action='publish'
                BEGIN
                    INSERT ontology_pilot_synthetic.Release VALUES(@release,@c,@v,@r,@bytes,@hash,'pilot-release-utf8-v1',@schema,@validator);
                    -- Complete cyclic bootstrap before commit; never update an existing committed snapshot.
                    UPDATE ontology_pilot_synthetic.CatalogRevision SET release_id=@release
                        WHERE catalog_id=@c AND version=@v AND revision=@r AND request_id=@request_id AND release_id IS NULL;
                END;
                UPDATE ontology_pilot_synthetic.CatalogVersion SET revision=@r,state=@state,release_id=@release
                    WHERE catalog_id=@c AND version=@v;
                UPDATE ontology_pilot_synthetic.Catalog SET name=JSON_VALUE(@doc,'$.name') WHERE catalog_id=@c;
                INSERT ontology_pilot_synthetic.AuditEvent VALUES(
                    @request_id,'catalog',@c,@v,@r,@action,@tenant,@oid,@person,@pid,@sid,NULL,@release,@hash,@now);
                IF NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.CatalogVersion h
                    JOIN ontology_pilot_synthetic.CatalogRevision s ON s.catalog_id=h.catalog_id AND s.version=h.version AND s.revision=h.revision
                    JOIN ontology_pilot_synthetic.AuditEvent a ON a.request_id=s.request_id
                    WHERE h.catalog_id=@c AND h.version=@v AND h.revision=@r AND h.state=s.state
                    AND s.document_hash=HASHBYTES('SHA2_256',s.document_bytes) AND a.document_hash=s.document_hash
                    AND a.revision=s.revision AND a.action=s.action
                    AND EXISTS(SELECT 1 FROM ontology_pilot_synthetic.VersionEditor e WHERE e.catalog_id=@c AND e.version=@v))
                    THROW 51000,'store-unavailable',1;
                IF @release IS NOT NULL AND NOT EXISTS(SELECT 1 FROM ontology_pilot_synthetic.Release
                    WHERE release_id=@release AND catalog_id=@c AND version=@v AND release_hash=HASHBYTES('SHA2_256',release_bytes)
                    AND release_bytes=@bytes) THROW 51000,'store-unavailable',1;
                SET @output=ontology_pilot_synthetic.record(@c,@v,@r);
            END;
        END;
        IF @output IS NULL OR ISJSON(@output)<>1 OR DATALENGTH(ontology_pilot_synthetic.utf8(@output))>
            CASE WHEN @operation='read_release' THEN 1049600 ELSE 1048000 END
            THROW 51000,'store-unavailable',1;
        COMMIT TRANSACTION;
        SELECT committed=CAST(1 AS bit),code=CAST('ok' AS varchar(40)),payload=@output;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        IF ERROR_NUMBER()=51000 AND ERROR_MESSAGE() IN(
            'access-denied','identity-binding-denied','configuration-mismatch','not-found',
            'revision-conflict','destination-exists','state-conflict','assignment-unassigned',
            'target-retired','pin-mismatch','validation-failed','store-unavailable')
            SELECT committed=CAST(0 AS bit),code=CONVERT(varchar(40),ERROR_MESSAGE()),payload=CONVERT(nvarchar(max),NULL);
        ELSE
            -- A returned denial follows observed full rollback; transport loss is still unknown.
            SELECT committed=CAST(0 AS bit),code=CAST('store-unavailable' AS varchar(40)),payload=CONVERT(nvarchar(max),NULL);
    END CATCH;
END;
GO
CREATE PROCEDURE ontology_pilot_synthetic.read_subject @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'read_subject',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.list_catalogs @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'list_catalogs',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.list_versions @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'list_versions',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.read_version @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'read_version',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.list_version_history @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'list_version_history',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.read_version_revision @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'read_version_revision',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.read_release @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'read_release',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.read_assignment @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'read_assignment',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.list_assignment_history @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'list_assignment_history',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.resolve_assignment @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'resolve_assignment',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.copy_draft @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'copy_draft',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.save_draft @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'save_draft',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.validate_version @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'validate_version',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.review_version @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'review_version',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.publish_version @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'publish_version',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.retire_version @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'retire_version',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.assign_release @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'assign_release',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.unassign @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'unassign',@policy_digest,@input,@request_id;
GO
CREATE PROCEDURE ontology_pilot_synthetic.seed_draft @policy_digest varchar(64),@input nvarchar(max),@request_id uniqueidentifier=NULL
AS EXEC ontology_pilot_synthetic.dispatch 'seed_draft',@policy_digest,@input,@request_id;
GO
-- NO GRANT statements. Security owners separately admit contained human users,
-- populate immutable principal/SID + policy mappings under StoreLock, inspect
-- inherited rights, revoke unexpected public access, and grant EXECUTE only
-- on the 18 enumerated runtime wrappers (seed_draft is operator-only).
-- Never grant schema EXECUTE, base-table DML/SELECT, validator/dispatch EXECUTE,
-- impersonation, module creation or schema ownership to runtime principals.
