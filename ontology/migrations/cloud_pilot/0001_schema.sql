-- Operator-only fresh installation. Never executed by the API.
-- Required native features (including REGEXP_LIKE and UTF8 collation) must be
-- qualified on the exact Government target; an unsupported feature stops deployment.
SET XACT_ABORT ON;
IF SCHEMA_ID(N'ontology_pilot_synthetic') IS NOT NULL
    THROW 51000, 'destination-exists', 1;
EXEC(N'CREATE SCHEMA ontology_pilot_synthetic AUTHORIZATION dbo');
GO
CREATE TABLE ontology_pilot_synthetic.SchemaMigration (
    version int NOT NULL PRIMARY KEY CHECK(version=1),
    artifact_digest binary(32) NOT NULL,
    manifest_digest binary(32) NOT NULL,
    schema_digest binary(32) NOT NULL,
    validator_digest binary(32) NOT NULL,
    schema_document nvarchar(max) NOT NULL CHECK(ISJSON(schema_document)=1),
    applied_at datetime2(7) NOT NULL,
    operator_principal_id int NOT NULL,
    operator_sid varbinary(85) NOT NULL
);
CREATE TABLE ontology_pilot_synthetic.StoreLock (
    singleton int NOT NULL PRIMARY KEY CHECK(singleton=1)
);
INSERT ontology_pilot_synthetic.StoreLock VALUES(1);
CREATE TABLE ontology_pilot_synthetic.PolicyState (
    singleton int NOT NULL PRIMARY KEY CHECK(singleton=1),
    manifest_digest binary(32) NOT NULL,
    version bigint NOT NULL CHECK(version>=1)
);
-- No policy or principal is manufactured by migration.
CREATE TABLE ontology_pilot_synthetic.PrincipalBinding (
    principal_id int NOT NULL PRIMARY KEY,
    principal_sid varbinary(85) NOT NULL UNIQUE,
    tenant_id uniqueidentifier NOT NULL,
    oid uniqueidentifier NOT NULL,
    person_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    enabled bit NOT NULL,
    CONSTRAINT UQ_pilot_subject UNIQUE(tenant_id,oid)
);
CREATE TABLE ontology_pilot_synthetic.CatalogGrant (
    principal_id int NOT NULL REFERENCES ontology_pilot_synthetic.PrincipalBinding(principal_id),
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    role varchar(12) COLLATE Latin1_General_100_BIN2 NOT NULL CHECK(role IN('editor','reviewer','publisher')),
    PRIMARY KEY(principal_id,catalog_id,role)
);
CREATE TABLE ontology_pilot_synthetic.UseCaseGrant (
    principal_id int NOT NULL REFERENCES ontology_pilot_synthetic.PrincipalBinding(principal_id),
    use_case_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    PRIMARY KEY(principal_id,use_case_id)
);
-- Separately approved synthetic draft seeds; protected operator policy, never
-- writable by runtime principals. Consumed by destination nonexistence, not reset.
CREATE TABLE ontology_pilot_synthetic.SeedPermit (
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    catalog_digest binary(32) NOT NULL,
    manifest_digest binary(32) NOT NULL,
    PRIMARY KEY(catalog_id,version)
);
CREATE TABLE ontology_pilot_synthetic.Catalog (
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    name nvarchar(2000) NOT NULL
);
CREATE TABLE ontology_pilot_synthetic.CatalogVersion (
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL REFERENCES ontology_pilot_synthetic.Catalog(catalog_id),
    version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    revision bigint NULL CHECK(revision BETWEEN 1 AND 9007199254740991),
    state varchar(12) NOT NULL CHECK(state IN('draft','validated','reviewed','published','retired')),
    release_id uniqueidentifier NULL,
    PRIMARY KEY(catalog_id,version)
);
CREATE UNIQUE INDEX UX_pilot_release_head ON ontology_pilot_synthetic.CatalogVersion(release_id) WHERE release_id IS NOT NULL;
CREATE TABLE ontology_pilot_synthetic.CatalogRevision (
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    revision bigint NOT NULL CHECK(revision BETWEEN 1 AND 9007199254740991),
    document_bytes varbinary(max) NOT NULL CHECK(DATALENGTH(document_bytes)<=786432),
    document_hash binary(32) NOT NULL,
    state varchar(12) NOT NULL CHECK(state IN('draft','validated','reviewed','published','retired')),
    validation_hash binary(32) NULL,
    schema_hash binary(32) NULL,
    validator_hash binary(32) NULL,
    reviewer_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NULL,
    reviewed_at datetime2(7) NULL,
    review_hash binary(32) NULL,
    release_id uniqueidentifier NULL,
    request_id uniqueidentifier NOT NULL UNIQUE,
    actor_tenant uniqueidentifier NOT NULL,
    actor_oid uniqueidentifier NOT NULL,
    actor_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    occurred_at datetime2(7) NOT NULL,
    action varchar(20) NOT NULL CHECK(action IN('seed-draft','copy-draft','save-draft','validate','review','publish','retire')),
    PRIMARY KEY(catalog_id,version,revision),
    FOREIGN KEY(catalog_id,version) REFERENCES ontology_pilot_synthetic.CatalogVersion(catalog_id,version),
    CHECK((reviewer_ref IS NULL AND reviewed_at IS NULL AND review_hash IS NULL)
        OR (reviewer_ref IS NOT NULL AND reviewed_at IS NOT NULL AND review_hash IS NOT NULL))
);
ALTER TABLE ontology_pilot_synthetic.CatalogVersion ADD CONSTRAINT FK_pilot_head_revision
    FOREIGN KEY(catalog_id,version,revision) REFERENCES ontology_pilot_synthetic.CatalogRevision(catalog_id,version,revision);
CREATE TABLE ontology_pilot_synthetic.VersionEditor (
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    tenant_id uniqueidentifier NOT NULL,
    oid uniqueidentifier NOT NULL,
    person_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    first_revision bigint NOT NULL,
    PRIMARY KEY(catalog_id,version,tenant_id,oid),
    FOREIGN KEY(catalog_id,version,first_revision) REFERENCES ontology_pilot_synthetic.CatalogRevision(catalog_id,version,revision)
);
CREATE TABLE ontology_pilot_synthetic.Release (
    release_id uniqueidentifier NOT NULL PRIMARY KEY,
    catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    published_revision bigint NOT NULL,
    release_bytes varbinary(max) NOT NULL CHECK(DATALENGTH(release_bytes)<=786432),
    release_hash binary(32) NOT NULL,
    format varchar(32) NOT NULL CHECK(format='pilot-release-utf8-v1'),
    schema_hash binary(32) NOT NULL,
    validator_hash binary(32) NOT NULL,
    UNIQUE(catalog_id,version),
    FOREIGN KEY(catalog_id,version,published_revision) REFERENCES ontology_pilot_synthetic.CatalogRevision(catalog_id,version,revision)
);
ALTER TABLE ontology_pilot_synthetic.CatalogVersion ADD CONSTRAINT FK_pilot_head_release
    FOREIGN KEY(release_id) REFERENCES ontology_pilot_synthetic.Release(release_id);
ALTER TABLE ontology_pilot_synthetic.CatalogRevision ADD CONSTRAINT FK_pilot_revision_release
    FOREIGN KEY(release_id) REFERENCES ontology_pilot_synthetic.Release(release_id);
CREATE TABLE ontology_pilot_synthetic.UseCaseAssignment (
    use_case_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    revision bigint NULL CHECK(revision BETWEEN 1 AND 9007199254740991),
    release_id uniqueidentifier NULL REFERENCES ontology_pilot_synthetic.Release(release_id)
);
CREATE TABLE ontology_pilot_synthetic.AssignmentRevision (
    use_case_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    revision bigint NOT NULL CHECK(revision BETWEEN 1 AND 9007199254740991),
    target uniqueidentifier NULL REFERENCES ontology_pilot_synthetic.Release(release_id),
    previous_target uniqueidentifier NULL REFERENCES ontology_pilot_synthetic.Release(release_id),
    action varchar(12) NOT NULL CHECK(action IN('assign','unassign')),
    actor_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    request_id uniqueidentifier NOT NULL UNIQUE,
    occurred_at datetime2(7) NOT NULL,
    PRIMARY KEY(use_case_id,revision),
    FOREIGN KEY(use_case_id) REFERENCES ontology_pilot_synthetic.UseCaseAssignment(use_case_id)
);
ALTER TABLE ontology_pilot_synthetic.UseCaseAssignment ADD CONSTRAINT FK_pilot_assignment_head
    FOREIGN KEY(use_case_id,revision) REFERENCES ontology_pilot_synthetic.AssignmentRevision(use_case_id,revision);
CREATE TABLE ontology_pilot_synthetic.AuditEvent (
    request_id uniqueidentifier NOT NULL PRIMARY KEY,
    domain varchar(12) NOT NULL CHECK(domain IN('catalog','assignment')),
    domain_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    domain_version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    revision bigint NOT NULL CHECK(revision BETWEEN 1 AND 9007199254740991),
    action varchar(20) NOT NULL,
    actor_tenant uniqueidentifier NOT NULL,
    actor_oid uniqueidentifier NOT NULL,
    actor_ref nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    principal_id int NOT NULL REFERENCES ontology_pilot_synthetic.PrincipalBinding(principal_id),
    principal_sid varbinary(85) NOT NULL,
    previous_target uniqueidentifier NULL REFERENCES ontology_pilot_synthetic.Release(release_id),
    target uniqueidentifier NULL REFERENCES ontology_pilot_synthetic.Release(release_id),
    document_hash binary(32) NULL,
    occurred_at datetime2(7) NOT NULL,
    UNIQUE(domain,domain_id,domain_version,revision)
);
GO
