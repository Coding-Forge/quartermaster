"""Closed SI2 operation registry. Not a general SQL interface or migration API."""

from dataclasses import dataclass
import hashlib
import json


TABLES = (
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity",
    "CatalogVersion", "CatalogRevision", "Release", "ReleaseSource",
    "RecordContract", "UseCase", "AssignmentRevision", "SourceSnapshot",
    "Dataset", "DatasetState", "IngestRun", "CalculationRun", "ExecutionBinding",
    "BindingRevision", "ManagedRecord", "RecordRevision", "RecordSegment",
    "RelationshipEndpoint", "EvidenceLink", "DatasetRecord", "DatasetMember",
    "GroupHistory", "HistoryStatus", "AuditTarget", "MutationReceipt",
)


@dataclass(frozen=True)
class Query:
    sql: str
    # Native SQL types: INTEGER=4, SMALLINT=5, TINYINT=-6, BIGINT=-5,
    # BIT=-7, CHAR=1, NVARCHAR=-9. No driver stringify/conversion fallback.
    columns: tuple[tuple[str, int], ...]
    scalar: bool = False


QUERIES = {
    "Q1": Query("""SELECT
    CAST(CASE WHEN
        DB_NAME() COLLATE Latin1_General_100_BIN2 =
        CAST(? AS nvarchar(128)) COLLATE Latin1_General_100_BIN2
        THEN 1 ELSE 0 END AS int) AS database_matches,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS view_definition,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONTROL') AS database_control,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SELECT') AS database_select,
    DATABASE_PRINCIPAL_ID(N'dbo') AS proposed_owner_id;""",
        (("database_matches", 4), ("view_definition", 4), ("database_control", 4),
         ("database_select", 4), ("proposed_owner_id", 4)), True),
    "Q2": Query("""SELECT TOP (513)
    schema_id, principal_id,
    CAST(CASE WHEN name COLLATE Latin1_General_100_BIN2 =
        N'ontology_i2' COLLATE Latin1_General_100_BIN2
        THEN 1 ELSE 0 END AS int) AS exact_name
FROM sys.schemas
WHERE name = N'ontology_i2'
ORDER BY schema_id;""",
        (("schema_id", 4), ("principal_id", 4), ("exact_name", 4))),
    "Q3": Query("""SELECT TOP (513)
    object_id, schema_id, parent_object_id, type, is_ms_shipped
FROM sys.objects
WHERE is_ms_shipped = 0 AND type <> 'IT'
ORDER BY schema_id, object_id;""",
        (("object_id", 4), ("schema_id", 4), ("parent_object_id", 4),
         ("type", 1), ("is_ms_shipped", -7))),
    "Q4": Query("""SELECT TOP (513)
    object_id, parent_class, is_disabled
FROM sys.triggers
WHERE parent_class = 0 AND is_ms_shipped = 0
ORDER BY object_id;""",
        (("object_id", 4), ("parent_class", -6), ("is_disabled", -7))),
    "Q5": Query("""SELECT TOP (513)
    object_id, parent_object_id, name, type, principal_id
FROM sys.objects
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
  AND is_ms_shipped = 0 AND type <> 'IT'
ORDER BY type, name, object_id;""",
        (("object_id", 4), ("parent_object_id", 4), ("name", -9),
         ("type", 1), ("principal_id", 4))),
    "Q6": Query("""SELECT TOP (513)
    c.object_id, c.column_id, c.name,
    SCHEMA_NAME(t.schema_id) AS type_schema, t.name AS type_name,
    c.system_type_id, c.user_type_id, c.max_length,
    c.precision, c.scale, c.collation_name, c.is_nullable,
    c.is_identity, c.is_computed, c.is_rowguidcol, c.is_sparse,
    c.default_object_id, c.rule_object_id, c.generated_always_type
FROM sys.columns AS c
JOIN sys.tables AS b ON b.object_id = c.object_id
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY c.object_id, c.column_id;""",
        (("object_id", 4), ("column_id", 4), ("name", -9),
         ("type_schema", -9), ("type_name", -9), ("system_type_id", -6),
         ("user_type_id", 4), ("max_length", 5), ("precision", -6),
         ("scale", -6), ("collation_name", -9), ("is_nullable", -7),
         ("is_identity", -7), ("is_computed", -7), ("is_rowguidcol", -7),
         ("is_sparse", -7), ("default_object_id", 4), ("rule_object_id", 4),
         ("generated_always_type", -6))),
    "Q7": Query("""SELECT TOP (513)
    parent_object_id, object_id, name, type,
    unique_index_id, is_system_named
FROM sys.key_constraints
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, type, object_id;""",
        (("parent_object_id", 4), ("object_id", 4), ("name", -9), ("type", 1),
         ("unique_index_id", 4), ("is_system_named", -7))),
    "Q8": Query("""SELECT TOP (513)
    parent_object_id, object_id, name, parent_column_id,
    definition, is_disabled, is_not_trusted, is_not_for_replication,
    uses_database_collation, is_system_named
FROM sys.check_constraints
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, object_id;""",
        (("parent_object_id", 4), ("object_id", 4), ("name", -9),
         ("parent_column_id", 4), ("definition", -9), ("is_disabled", -7),
         ("is_not_trusted", -7), ("is_not_for_replication", -7),
         ("uses_database_collation", -7), ("is_system_named", -7))),
    "Q9": Query("""SELECT TOP (513)
    object_id, name, parent_object_id, referenced_object_id,
    key_index_id, delete_referential_action, update_referential_action,
    is_disabled, is_not_trusted, is_not_for_replication, is_system_named
FROM sys.foreign_keys
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, object_id;""",
        (("object_id", 4), ("name", -9), ("parent_object_id", 4),
         ("referenced_object_id", 4), ("key_index_id", 4),
         ("delete_referential_action", -6), ("update_referential_action", -6),
         ("is_disabled", -7), ("is_not_trusted", -7),
         ("is_not_for_replication", -7), ("is_system_named", -7))),
    "Q10": Query("""SELECT TOP (513)
    x.constraint_object_id, x.constraint_column_id,
    x.parent_object_id, x.parent_column_id,
    x.referenced_object_id, x.referenced_column_id
FROM sys.foreign_key_columns AS x
JOIN sys.foreign_keys AS f ON f.object_id = x.constraint_object_id
WHERE f.schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY x.constraint_object_id, x.constraint_column_id;""",
        tuple((n, 4) for n in ("constraint_object_id", "constraint_column_id",
                              "parent_object_id", "parent_column_id",
                              "referenced_object_id", "referenced_column_id"))),
    "Q11a": Query("""SELECT TOP (513)
    i.object_id, i.index_id, i.name, i.type,
    i.is_unique, i.is_primary_key, i.is_unique_constraint,
    i.has_filter, i.filter_definition, i.is_disabled,
    i.is_hypothetical, i.ignore_dup_key
FROM sys.indexes AS i
JOIN sys.tables AS b ON b.object_id = i.object_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY i.object_id, i.index_id;""",
        (("object_id", 4), ("index_id", 4), ("name", -9), ("type", -6),
         ("is_unique", -7), ("is_primary_key", -7), ("is_unique_constraint", -7),
         ("has_filter", -7), ("filter_definition", -9), ("is_disabled", -7),
         ("is_hypothetical", -7), ("ignore_dup_key", -7))),
    "Q11b": Query("""SELECT TOP (513)
    x.object_id, x.index_id, x.index_column_id, x.column_id,
    x.key_ordinal, x.is_descending_key, x.is_included_column
FROM sys.index_columns AS x
JOIN sys.tables AS b ON b.object_id = x.object_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY x.object_id, x.index_id, x.index_column_id;""",
        (("object_id", 4), ("index_id", 4), ("index_column_id", 4),
         ("column_id", 4), ("key_ordinal", -6),
         ("is_descending_key", -7), ("is_included_column", -7))),
    "Q12a": Query("""SELECT COUNT_BIG(*) AS explicit_permission_count
FROM sys.database_permissions AS p
WHERE (p.class = 3 AND p.major_id = SCHEMA_ID(N'ontology_i2'))
   OR (p.class = 1 AND p.major_id IN
       (SELECT object_id FROM sys.objects
        WHERE schema_id = SCHEMA_ID(N'ontology_i2')));""",
        (("explicit_permission_count", -5),), True),
    "Q12b": Query("""SELECT TOP (513)
    object_id, parent_id, internal_type
FROM sys.internal_tables
WHERE is_ms_shipped = 0
ORDER BY parent_id, internal_type, object_id;""",
        (("object_id", 4), ("parent_id", 4), ("internal_type", -6))),
    "Q14": Query("""DECLARE @entry_count int = @@TRANCOUNT;
DECLARE @entry_state smallint = XACT_STATE();

SELECT
    @entry_count AS transaction_count,
    @entry_state AS transaction_state,
    @@LOCK_TIMEOUT AS lock_timeout_ms,
    CAST(CASE WHEN (@@OPTIONS & 2) = 2
        THEN 1 ELSE 0 END AS int) AS implicit_transactions,
    CAST(CASE WHEN (@@OPTIONS & 32) = 32
        THEN 1 ELSE 0 END AS int) AS ansi_nulls,
    CAST(CASE WHEN (@@OPTIONS & 16) = 16
        THEN 1 ELSE 0 END AS int) AS ansi_padding,
    CAST(CASE WHEN (@@OPTIONS & 8) = 8
        THEN 1 ELSE 0 END AS int) AS ansi_warnings,
    CAST(CASE WHEN (@@OPTIONS & 64) = 64
        THEN 1 ELSE 0 END AS int) AS arithabort,
    CAST(CASE WHEN (@@OPTIONS & 4096) = 4096
        THEN 1 ELSE 0 END AS int) AS concat_null_yields_null,
    CAST(CASE WHEN (@@OPTIONS & 256) = 256
        THEN 1 ELSE 0 END AS int) AS quoted_identifier,
    CAST(CASE WHEN (@@OPTIONS & 8192) = 8192
        THEN 1 ELSE 0 END AS int) AS numeric_roundabort;""",
        tuple((n, 5 if n == "transaction_state" else 4) for n in (
            "transaction_count", "transaction_state", "lock_timeout_ms",
            "implicit_transactions", "ansi_nulls", "ansi_padding", "ansi_warnings",
            "arithabort", "concat_null_yields_null", "quoted_identifier",
            "numeric_roundabort")), True),
}
for _table in TABLES:
    QUERIES[f"Q13:{_table}"] = Query(
        "SELECT CAST(CASE WHEN EXISTS\n"
        f"    (SELECT 1 FROM ontology_i2.{_table})\n"
        "    THEN 1 ELSE 0 END AS int) AS has_rows;",
        (("has_rows", 4),), True,
    )

CONTROLS = dict(zip(
    (f"C{i}" for i in range(1, 10)),
    ("SET IMPLICIT_TRANSACTIONS OFF;", "SET LOCK_TIMEOUT 5000;",
     "SET ANSI_NULLS ON;", "SET ANSI_PADDING ON;", "SET ANSI_WARNINGS ON;",
     "SET ARITHABORT ON;", "SET CONCAT_NULL_YIELDS_NULL ON;",
     "SET QUOTED_IDENTIFIER ON;", "SET NUMERIC_ROUNDABORT OFF;"),
    strict=True,
))
PRELIMINARY = ("Q1", "Q2", "Q3", "Q4", "Q5", "Q12b")
VERIFICATION = (
    "Q14", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10",
    "Q11a", "Q11b", "Q12a", "Q12b",
) + tuple(f"Q13:{t}" for t in TABLES)
INITIALIZE = (PRELIMINARY + tuple(CONTROLS) + ("Q14",) + PRELIMINARY
              + ("Q14",) + tuple(f"D{i:02}" for i in range(1, 39))
              + VERIFICATION)
SEQUENCES = {"read": PRELIMINARY, "initialize": INITIALIZE}
QUERY_SET_SHA256 = hashlib.sha256(json.dumps({
    "queries": {k: {"sql": v.sql, "columns": v.columns, "scalar": v.scalar}
                for k, v in QUERIES.items()},
    "controls": CONTROLS, "sequences": SEQUENCES,
}, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()

# Prevent accidental in-process mutation of the closed executable registry.
from types import MappingProxyType

QUERIES = MappingProxyType(QUERIES)
CONTROLS = MappingProxyType(CONTROLS)
SEQUENCES = MappingProxyType(SEQUENCES)
