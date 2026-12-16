-- Private helpers. No runtime EXECUTE permission is granted on these modules.
-- REGEXP_LIKE is an explicit native target qualification requirement, not emulated.
CREATE FUNCTION ontology_pilot_synthetic.utf8(@document nvarchar(max))
RETURNS varbinary(max)
AS
BEGIN
    RETURN CONVERT(varbinary(max),CONVERT(varchar(max),@document COLLATE Latin1_General_100_BIN2_UTF8));
END;
GO
CREATE FUNCTION ontology_pilot_synthetic.text_document(@bytes varbinary(max))
RETURNS nvarchar(max)
AS
BEGIN
    RETURN CONVERT(nvarchar(max),CONVERT(varchar(max),@bytes) COLLATE Latin1_General_100_BIN2_UTF8);
END;
GO
CREATE FUNCTION ontology_pilot_synthetic.pin(@release uniqueidentifier)
RETURNS nvarchar(max)
AS
BEGIN
    RETURN (SELECT catalog_id,catalog_version=version,release_id=LOWER(CONVERT(varchar(36),release_id)),
        published_revision,release_sha256=LOWER(CONVERT(varchar(64),release_hash,2))
        FROM ontology_pilot_synthetic.Release WHERE release_id=@release
        FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
END;
GO
CREATE FUNCTION ontology_pilot_synthetic.record(@c nvarchar(128),@v nvarchar(128),@r bigint)
RETURNS nvarchar(max)
AS
BEGIN
    RETURN (SELECT catalog_id,catalog_version=version,revision,state,
        document_sha256=LOWER(CONVERT(varchar(64),document_hash,2)),
        release=JSON_QUERY(ontology_pilot_synthetic.pin(release_id)),
        catalog=JSON_QUERY(ontology_pilot_synthetic.text_document(document_bytes)),
        validation=JSON_QUERY(CASE WHEN validation_hash IS NOT NULL THEN
            (SELECT document_sha256=LOWER(CONVERT(varchar(64),validation_hash,2)),
                schema_sha256=LOWER(CONVERT(varchar(64),schema_hash,2))
                FOR JSON PATH,WITHOUT_ARRAY_WRAPPER) END),
        review=JSON_QUERY(CASE WHEN reviewer_ref IS NOT NULL THEN
            (SELECT reviewer_ref,reviewed_at=CONVERT(varchar(33),reviewed_at,126)+'Z',
                document_sha256=LOWER(CONVERT(varchar(64),review_hash,2))
                FOR JSON PATH,WITHOUT_ARRAY_WRAPPER) END)
        FROM ontology_pilot_synthetic.CatalogRevision
        WHERE catalog_id=@c AND version=@v AND revision=@r
        FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES);
END;
GO
CREATE PROCEDURE ontology_pilot_synthetic.assert_catalog @document nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    IF ISJSON(@document)<>1 OR DATALENGTH(ontology_pilot_synthetic.utf8(@document))>786432
        THROW 51000,'validation-failed',1;
    DECLARE @schema nvarchar(max)=(SELECT schema_document FROM ontology_pilot_synthetic.SchemaMigration WHERE version=1);
    IF @schema IS NULL THROW 51000,'configuration-mismatch',1;
    -- RFC3986 URI-reference grammar used only for the schema's optional $schema.
    -- Build a fixed native regex from the ABNF, not a permissive URL prefix test.
    DECLARE @unreserved varchar(max)='[A-Za-z0-9._~-]',@pct varchar(max)='%[0-9A-Fa-f]{2}',
        @sub varchar(max)='[!$&''()*+,;=]',@h16 varchar(max)='[0-9A-Fa-f]{1,4}',
        @octet varchar(max)='(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])';
    DECLARE @ipv4 varchar(max)='(?:'+@octet+'\.){3}'+@octet;
    DECLARE @ls32 varchar(max)='(?:'+@h16+':'+@h16+'|'+@ipv4+')';
    DECLARE @ipv6 varchar(max)='(?:(?:'+@h16+':){6}'+@ls32
        +'|::(?:'+@h16+':){5}'+@ls32
        +'|(?:'+@h16+')?::(?:'+@h16+':){4}'+@ls32
        +'|(?:(?:'+@h16+':){0,1}'+@h16+')?::(?:'+@h16+':){3}'+@ls32
        +'|(?:(?:'+@h16+':){0,2}'+@h16+')?::(?:'+@h16+':){2}'+@ls32
        +'|(?:(?:'+@h16+':){0,3}'+@h16+')?::'+@h16+':'+@ls32
        +'|(?:(?:'+@h16+':){0,4}'+@h16+')?::'+@ls32
        +'|(?:(?:'+@h16+':){0,5}'+@h16+')?::'+@h16
        +'|(?:(?:'+@h16+':){0,6}'+@h16+')?::)';
    DECLARE @namechar varchar(max)='(?:'+@unreserved+'|'+@pct+'|'+@sub+')',
        @pchar varchar(max)='(?:'+@unreserved+'|'+@pct+'|'+@sub+'|[:@])';
    DECLARE @host varchar(max)='(?:\[(?:'+@ipv6+'|[vV][0-9A-Fa-f]+\.(?:'+@unreserved+'|'+@sub+'|:)+)\]|'+@ipv4+'|'+@namechar+'*)';
    DECLARE @authority varchar(max)='(?:(?:'+@namechar+'|:)*@)?'+@host+'(?::[0-9]*)?';
    DECLARE @tail varchar(max)='(?:/'+@pchar+'*)*';
    DECLARE @absolute varchar(max)='/(?:'+@pchar+'+'+@tail+')?';
    DECLARE @hier varchar(max)='(?://'+@authority+@tail+'|'+@absolute+'|'+@pchar+'+'+@tail+'|)';
    DECLARE @relative varchar(max)='(?://'+@authority+@tail+'|'+@absolute+'|(?:'+@namechar+'|@)+'+@tail+'|)';
    DECLARE @uri varchar(max)='^(?:[A-Za-z][A-Za-z0-9+.-]*:'+@hier+'|'+@relative+')'
        +'(?:\?(?:'+@pchar+'|[/?])*)?(?:#(?:'+@pchar+'|[/?])*)?$';
    -- Fixed 1.0.0 schema walker: only its reviewed keyword subset is interpreted.
    -- It cannot accept a caller-supplied schema or resolve external references.
    DECLARE @queue TABLE(n int IDENTITY PRIMARY KEY,value nvarchar(max),type int,schema_node nvarchar(max),depth int);
    INSERT @queue(value,type,schema_node,depth) VALUES(@document,5,@schema,0);
    DECLARE @n int=1,@max int,@value nvarchar(max),@type int,@s nvarchar(max),@depth int,
        @kind nvarchar(20),@ref nvarchar(128),@format nvarchar(30),@pattern nvarchar(4000);
    WHILE @n<=(SELECT MAX(n) FROM @queue)
    BEGIN
        SELECT @value=value,@type=type,@s=schema_node,@depth=depth FROM @queue WHERE n=@n;
        IF @depth>32 THROW 51000,'validation-failed',1;
        SET @ref=JSON_VALUE(@s,'$."$ref"');
        IF @ref IS NOT NULL
        BEGIN
            IF LEFT(@ref,8)<>'#/$defs/' THROW 51000,'configuration-mismatch',1;
            SET @s=JSON_QUERY(@schema,'$."$defs"."'+SUBSTRING(@ref,9,128)+'"');
        END;
        IF JSON_QUERY(@s,'$.anyOf') IS NOT NULL
        BEGIN
            IF @type=0 BEGIN SET @n+=1; CONTINUE; END;
            SET @s=JSON_QUERY(@s,'$.anyOf[0]');
            SET @ref=JSON_VALUE(@s,'$."$ref"');
            IF @ref IS NOT NULL SET @s=JSON_QUERY(@schema,'$."$defs"."'+SUBSTRING(@ref,9,128)+'"');
        END;
        SET @kind=JSON_VALUE(@s,'$.type');
        IF (@kind='object' AND @type<>5) OR (@kind='array' AND @type<>4)
            OR (@kind='string' AND @type<>1) OR (@kind='boolean' AND @type<>3)
            OR (@kind='null' AND @type<>0)
            THROW 51000,'validation-failed',1;
        IF JSON_QUERY(@s,'$.type') IS NOT NULL AND NOT EXISTS(
            SELECT 1 FROM OPENJSON(@s,'$.type')
            WHERE (value='string' AND @type=1) OR (value='null' AND @type=0))
            THROW 51000,'validation-failed',1;
        IF EXISTS(SELECT 1 FROM OPENJSON(@s) WHERE [key]='const'
            AND (type<>@type OR CONVERT(varbinary(max),value)<>CONVERT(varbinary(max),@value)))
            THROW 51000,'validation-failed',1;
        IF JSON_QUERY(@s,'$.enum') IS NOT NULL AND NOT EXISTS(
            SELECT 1 FROM OPENJSON(@s,'$.enum') WHERE type=@type AND CONVERT(varbinary(max),value)=CONVERT(varbinary(max),@value))
            THROW 51000,'validation-failed',1;
        IF @type=1
        BEGIN
            IF CONVERT(varbinary(max),@value)<>CONVERT(varbinary(max),
                ontology_pilot_synthetic.text_document(ontology_pilot_synthetic.utf8(@value)))
                THROW 51000,'validation-failed',1;
            IF LEN((@value+N'#') COLLATE Latin1_General_100_BIN2_UTF8)-1<COALESCE(TRY_CONVERT(int,JSON_VALUE(@s,'$.minLength')),0)
                OR LEN((@value+N'#') COLLATE Latin1_General_100_BIN2_UTF8)-1>COALESCE(TRY_CONVERT(int,JSON_VALUE(@s,'$.maxLength')),2147483647)
                THROW 51000,'validation-failed',1;
            SET @pattern=JSON_VALUE(@s,'$.pattern');
            IF @pattern='\S' AND NOT REGEXP_LIKE(@value,'[^\p{Z}\t\n\v\f\r\x85\x1c-\x1f]','c')
                THROW 51000,'validation-failed',1;
            IF @pattern IS NOT NULL AND @pattern<>'\S' AND NOT REGEXP_LIKE(@value,@pattern,'c')
                THROW 51000,'validation-failed',1;
            SET @format=JSON_VALUE(@s,'$.format');
            IF @format='date' AND (NOT REGEXP_LIKE(@value,'^[0-9]{4}-[0-9]{2}-[0-9]{2}$','c')
                OR TRY_CONVERT(date,@value,23) IS NULL) THROW 51000,'validation-failed',1;
            IF @format='date-time' AND (NOT REGEXP_LIKE(@value,
                '^[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})$','c')
                OR TRY_CONVERT(datetimeoffset,@value,127) IS NULL) THROW 51000,'validation-failed',1;
            IF @format='uri-reference' AND NOT REGEXP_LIKE(@value,@uri,'c')
                THROW 51000,'validation-failed',1;
        END;
        IF @type=5
        BEGIN
            IF EXISTS(SELECT CONVERT(varbinary(max),[key]) FROM OPENJSON(@value) GROUP BY CONVERT(varbinary(max),[key]) HAVING COUNT(*)>1)
                THROW 51000,'validation-failed',1;
            IF EXISTS(SELECT 1 FROM OPENJSON(@s,'$.required') r WHERE NOT EXISTS(
                SELECT 1 FROM OPENJSON(@value) v WHERE CONVERT(varbinary(max),v.[key])=CONVERT(varbinary(max),r.value)))
                THROW 51000,'validation-failed',1;
            IF JSON_VALUE(@s,'$.additionalProperties')='false' AND EXISTS(
                SELECT 1 FROM OPENJSON(@value) v WHERE NOT EXISTS(
                    SELECT 1 FROM OPENJSON(@s,'$.properties') p WHERE CONVERT(varbinary(max),p.[key])=CONVERT(varbinary(max),v.[key])))
                THROW 51000,'validation-failed',1;
            INSERT @queue(value,type,schema_node,depth)
                SELECT v.value,v.type,COALESCE(p.value,JSON_QUERY(@s,'$.additionalProperties')),@depth+1
                FROM OPENJSON(@value) v LEFT JOIN OPENJSON(@s,'$.properties') p
                ON CONVERT(varbinary(max),p.[key])=CONVERT(varbinary(max),v.[key])
                WHERE COALESCE(p.value,JSON_QUERY(@s,'$.additionalProperties')) IS NOT NULL;
            IF JSON_QUERY(@s,'$.propertyNames') IS NOT NULL
                INSERT @queue(value,type,schema_node,depth)
                    SELECT [key],1,JSON_QUERY(@s,'$.propertyNames'),@depth+1 FROM OPENJSON(@value);
        END;
        IF @type=4
        BEGIN
            IF (SELECT COUNT(*) FROM OPENJSON(@value))<COALESCE(TRY_CONVERT(int,JSON_VALUE(@s,'$.minItems')),0)
                THROW 51000,'validation-failed',1;
            IF JSON_VALUE(@s,'$.uniqueItems')='true' AND EXISTS(
                SELECT CONVERT(varbinary(max),value),type FROM OPENJSON(@value)
                GROUP BY CONVERT(varbinary(max),value),type HAVING COUNT(*)>1)
                THROW 51000,'validation-failed',1;
            INSERT @queue(value,type,schema_node,depth)
                SELECT value,type,JSON_QUERY(@s,'$.items'),@depth+1 FROM OPENJSON(@value);
        END;
        SET @n+=1;
    END;
    IF LEN(JSON_VALUE(@document,'$.catalog_version'))>128 THROW 51000,'validation-failed',1;
    DECLARE @sources TABLE(id nvarchar(128) COLLATE Latin1_General_100_BIN2);
    DECLARE @entities TABLE(id nvarchar(128) COLLATE Latin1_General_100_BIN2,value nvarchar(max));
    DECLARE @nodes TABLE(id nvarchar(128) COLLATE Latin1_General_100_BIN2,value nvarchar(max),kind int);
    INSERT @sources SELECT JSON_VALUE(value,'$.id') FROM OPENJSON(@document,'$.sources');
    INSERT @entities SELECT JSON_VALUE(value,'$.id'),value FROM OPENJSON(@document,'$.entity_types');
    INSERT @nodes SELECT id,value,0 FROM @entities;
    INSERT @nodes SELECT JSON_VALUE(value,'$.id'),value,1 FROM OPENJSON(@document,'$.relationship_types');
    IF EXISTS(SELECT id FROM @sources GROUP BY id HAVING COUNT(*)>1)
        OR EXISTS(SELECT id,kind FROM @nodes GROUP BY id,kind HAVING COUNT(*)>1)
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @nodes n WHERE NOT EXISTS(
        SELECT 1 FROM @sources s WHERE s.id=JSON_VALUE(n.value,'$.binding.source_id')))
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @nodes n CROSS APPLY OPENJSON(n.value,'$.properties') p
        GROUP BY n.kind,n.id,JSON_VALUE(p.value,'$.id') COLLATE Latin1_General_100_BIN2 HAVING COUNT(*)>1)
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @nodes n CROSS APPLY OPENJSON(n.value,'$.properties') p
        WHERE NOT EXISTS(SELECT 1 FROM OPENJSON(n.value,'$.binding.property_columns') m
            WHERE m.[key] COLLATE Latin1_General_100_BIN2=JSON_VALUE(p.value,'$.id') COLLATE Latin1_General_100_BIN2))
        OR EXISTS(SELECT 1 FROM @nodes n CROSS APPLY OPENJSON(n.value,'$.binding.property_columns') m
            WHERE NOT EXISTS(SELECT 1 FROM OPENJSON(n.value,'$.properties') p
                WHERE m.[key] COLLATE Latin1_General_100_BIN2=JSON_VALUE(p.value,'$.id') COLLATE Latin1_General_100_BIN2))
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @entities e CROSS APPLY OPENJSON(e.value,'$.key') k
        WHERE NOT EXISTS(SELECT 1 FROM OPENJSON(e.value,'$.properties') p
            WHERE JSON_VALUE(p.value,'$.id') COLLATE Latin1_General_100_BIN2=k.value COLLATE Latin1_General_100_BIN2
                AND JSON_VALUE(p.value,'$.nullable')='false'))
        THROW 51000,'validation-failed',1;
    DECLARE @ends TABLE(value nvarchar(max),source_id nvarchar(128) COLLATE Latin1_General_100_BIN2);
    INSERT @ends
        SELECT JSON_QUERY(n.value,'$.source'),JSON_VALUE(n.value,'$.binding.source_id') FROM @nodes n WHERE kind=1
        UNION ALL SELECT JSON_QUERY(n.value,'$.target'),JSON_VALUE(n.value,'$.binding.source_id') FROM @nodes n WHERE kind=1;
    IF EXISTS(SELECT 1 FROM @ends x WHERE NOT EXISTS(SELECT 1 FROM @entities e
        WHERE e.id=JSON_VALUE(x.value,'$.entity_type_id')
        AND JSON_VALUE(e.value,'$.binding.source_id') COLLATE Latin1_General_100_BIN2=x.source_id))
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @ends x JOIN @entities e ON e.id=JSON_VALUE(x.value,'$.entity_type_id')
        CROSS APPLY OPENJSON(e.value,'$.key') k WHERE NOT EXISTS(
            SELECT 1 FROM OPENJSON(x.value,'$.key_columns') m WHERE m.[key] COLLATE Latin1_General_100_BIN2=k.value COLLATE Latin1_General_100_BIN2))
        OR EXISTS(SELECT 1 FROM @ends x JOIN @entities e ON e.id=JSON_VALUE(x.value,'$.entity_type_id')
            CROSS APPLY OPENJSON(x.value,'$.key_columns') m WHERE NOT EXISTS(
                SELECT 1 FROM OPENJSON(e.value,'$.key') k WHERE m.[key] COLLATE Latin1_General_100_BIN2=k.value COLLATE Latin1_General_100_BIN2))
        THROW 51000,'validation-failed',1;
    DECLARE @status nvarchar(20)=JSON_VALUE(@document,'$.governance.status'),
        @reviewer nvarchar(128)=JSON_VALUE(@document,'$.governance.reviewed_by'),
        @reviewed nvarchar(128)=JSON_VALUE(@document,'$.governance.reviewed_at'),
        @published nvarchar(128)=JSON_VALUE(@document,'$.governance.published_at');
    IF (@reviewer IS NULL AND @reviewed IS NOT NULL) OR (@reviewer IS NOT NULL AND @reviewed IS NULL)
        OR (@status='draft' AND @published IS NOT NULL)
        OR (@status IN('published','retired') AND (@reviewer IS NULL OR @reviewed IS NULL OR @published IS NULL))
        OR TRY_CONVERT(datetimeoffset,@reviewed)>TRY_CONVERT(datetimeoffset,@published)
        THROW 51000,'validation-failed',1;
END;
GO
CREATE PROCEDURE ontology_pilot_synthetic.assert_preserved @old nvarchar(max),@new nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    -- Compare protected subtrees structurally, independent of JSON object key order.
    DECLARE @pairs TABLE(n int IDENTITY PRIMARY KEY,a nvarchar(max),b nvarchar(max),type int);
    IF JSON_VALUE(@old,'$.catalog_id') COLLATE Latin1_General_100_BIN2<>JSON_VALUE(@new,'$.catalog_id') COLLATE Latin1_General_100_BIN2
        OR JSON_VALUE(@old,'$.catalog_version') COLLATE Latin1_General_100_BIN2<>JSON_VALUE(@new,'$.catalog_version') COLLATE Latin1_General_100_BIN2
        THROW 51000,'validation-failed',1;
    INSERT @pairs(a,b,type)
        SELECT JSON_VALUE(@old,'$.governance.owner_ref'),JSON_VALUE(@new,'$.governance.owner_ref'),1
        UNION ALL SELECT JSON_VALUE(@old,'$.governance.metadata_policy_ref'),JSON_VALUE(@new,'$.governance.metadata_policy_ref'),1;
    IF (SELECT COUNT(*) FROM OPENJSON(@old,'$.sources'))<>(SELECT COUNT(*) FROM OPENJSON(@new,'$.sources'))
        OR EXISTS(SELECT 1 FROM OPENJSON(@old,'$.sources') a WHERE NOT EXISTS(
            SELECT 1 FROM OPENJSON(@new,'$.sources') b
            WHERE JSON_VALUE(a.value,'$.id') COLLATE Latin1_General_100_BIN2=JSON_VALUE(b.value,'$.id') COLLATE Latin1_General_100_BIN2))
        THROW 51000,'validation-failed',1;
    INSERT @pairs(a,b,type)
        SELECT JSON_MODIFY(a.value,'$.description',NULL),JSON_MODIFY(b.value,'$.description',NULL),5
        FROM OPENJSON(@old,'$.sources') a JOIN OPENJSON(@new,'$.sources') b
        ON JSON_VALUE(a.value,'$.id') COLLATE Latin1_General_100_BIN2=JSON_VALUE(b.value,'$.id') COLLATE Latin1_General_100_BIN2;
    DECLARE @nodes TABLE(kind nvarchar(30),id nvarchar(128) COLLATE Latin1_General_100_BIN2,a nvarchar(max),b nvarchar(max));
    INSERT @nodes SELECT 'entity_types',JSON_VALUE(o.value,'$.id'),o.value,n.value
        FROM OPENJSON(@old,'$.entity_types') o LEFT JOIN OPENJSON(@new,'$.entity_types') n
        ON JSON_VALUE(o.value,'$.id') COLLATE Latin1_General_100_BIN2=JSON_VALUE(n.value,'$.id') COLLATE Latin1_General_100_BIN2;
    INSERT @nodes SELECT 'relationship_types',JSON_VALUE(o.value,'$.id'),o.value,n.value
        FROM OPENJSON(@old,'$.relationship_types') o LEFT JOIN OPENJSON(@new,'$.relationship_types') n
        ON JSON_VALUE(o.value,'$.id') COLLATE Latin1_General_100_BIN2=JSON_VALUE(n.value,'$.id') COLLATE Latin1_General_100_BIN2;
    IF EXISTS(SELECT 1 FROM @nodes WHERE b IS NULL) THROW 51000,'validation-failed',1;
    INSERT @pairs(a,b,type)
        SELECT JSON_QUERY(a,'$.key'),JSON_QUERY(b,'$.key'),4 FROM @nodes WHERE kind='entity_types'
        UNION ALL SELECT JSON_QUERY(a,'$.source'),JSON_QUERY(b,'$.source'),5 FROM @nodes WHERE kind='relationship_types'
        UNION ALL SELECT JSON_QUERY(a,'$.target'),JSON_QUERY(b,'$.target'),5 FROM @nodes WHERE kind='relationship_types'
        UNION ALL SELECT JSON_QUERY(a,'$.cardinality'),JSON_QUERY(b,'$.cardinality'),5 FROM @nodes WHERE kind='relationship_types';
    -- Existing properties and their mappings cannot be removed/rebound; metadata can change.
    IF EXISTS(SELECT 1 FROM @nodes n CROSS APPLY OPENJSON(n.a,'$.properties') p
        WHERE NOT EXISTS(SELECT 1 FROM OPENJSON(n.b,'$.properties') q
            WHERE JSON_VALUE(p.value,'$.id') COLLATE Latin1_General_100_BIN2=JSON_VALUE(q.value,'$.id') COLLATE Latin1_General_100_BIN2))
        THROW 51000,'validation-failed',1;
    IF EXISTS(SELECT 1 FROM @nodes n CROSS APPLY OPENJSON(n.a,'$.binding.property_columns') p
        WHERE NOT EXISTS(SELECT 1 FROM OPENJSON(n.b,'$.binding.property_columns') q
            WHERE p.[key] COLLATE Latin1_General_100_BIN2=q.[key] COLLATE Latin1_General_100_BIN2
            AND p.value COLLATE Latin1_General_100_BIN2=q.value COLLATE Latin1_General_100_BIN2))
        THROW 51000,'validation-failed',1;
    INSERT @pairs(a,b,type)
        SELECT JSON_MODIFY(JSON_QUERY(a,'$.binding'),'$.property_columns',NULL),
               JSON_MODIFY(JSON_QUERY(b,'$.binding'),'$.property_columns',NULL),5 FROM @nodes;
    DECLARE @i int=1,@a nvarchar(max),@b nvarchar(max),@type int;
    WHILE @i<=(SELECT MAX(n) FROM @pairs)
    BEGIN
        SELECT @a=a,@b=b,@type=type FROM @pairs WHERE n=@i;
        IF @a IS NULL OR @b IS NULL THROW 51000,'validation-failed',1;
        IF @type IN(4,5)
        BEGIN
            IF EXISTS(SELECT [key],type FROM OPENJSON(@a) EXCEPT SELECT [key],type FROM OPENJSON(@b))
                OR EXISTS(SELECT [key],type FROM OPENJSON(@b) EXCEPT SELECT [key],type FROM OPENJSON(@a))
                THROW 51000,'validation-failed',1;
            INSERT @pairs(a,b,type) SELECT x.value,y.value,x.type FROM OPENJSON(@a) x JOIN OPENJSON(@b) y
                ON x.[key] COLLATE Latin1_General_100_BIN2=y.[key] COLLATE Latin1_General_100_BIN2;
        END
        ELSE IF @a COLLATE Latin1_General_100_BIN2<>@b COLLATE Latin1_General_100_BIN2
            THROW 51000,'validation-failed',1;
        SET @i+=1;
    END;
END;
GO
