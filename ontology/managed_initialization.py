"""Operator-only initialize-and-import descriptor and exact empty-core guard.

No separate bootstrap operation, web control, startup seed or generation choice.
The generation/target/schema/format pins and BOTH approvals come from the
independently approved descriptor retained outside the target.
"""

import base64
import hashlib
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from managed_canonical import canonical, require
from managed_contracts import Counter, Guid, Hash, RECORD_FORMAT, Strict
from adapters.managed_reader import rows


CORE_TABLES = (
    "FormatRegistry", "StoreState", "ChangeSet", "AuditTarget", "MutationReceipt",
    "SourceIdentity", "CatalogVersion", "CatalogRevision", "Release", "ReleaseSource",
    "RecordContract", "UseCase", "AssignmentRevision", "SourceSnapshot", "Dataset",
    "DatasetState", "IngestRun", "CalculationRun", "ExecutionBinding", "BindingRevision",
    "ManagedRecord", "RecordRevision", "RecordSegment", "RelationshipEndpoint",
    "EvidenceLink", "DatasetRecord", "DatasetMember", "GroupHistory", "HistoryStatus",
    "Catalog", "DefinitionIdentity",
)
PROTECTED_TABLES = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
DEMO_TABLES = (
    "DemoRecord", "DemoCatalog", "DemoImportReceipt", "DemoExtension",
    "DemoPublishedCatalog", "DemoPublicationEvent", "DemoPublicationExtension",
)
# Fixed source-owned names only; no request-supplied SQL identifier.
_TABLES_SQL = ",".join("'" + name + "'" for name in CORE_TABLES)
SCHEMA_INVENTORY_SQL = """
SELECT (
 SELECT
 JSON_QUERY((SELECT t.name AS table_name,c.name AS column_name,c.column_id,
 ty.name AS type_name,c.max_length,c.precision,c.scale,c.is_nullable,c.collation_name
 FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
 JOIN sys.types ty ON ty.user_type_id=c.user_type_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + _TABLES_SQL + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,c.column_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS columns,
 JSON_QUERY((SELECT pt.name AS parent_table,pc.name AS parent_column,
 SCHEMA_NAME(rt.schema_id) AS target_schema,
 rt.name AS target_table,rc.name AS target_column,fc.constraint_column_id,
 f.is_disabled,f.is_not_trusted,f.delete_referential_action,f.update_referential_action
 FROM sys.foreign_keys f JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=f.object_id
 JOIN sys.tables pt ON pt.object_id=f.parent_object_id
 JOIN sys.tables rt ON rt.object_id=f.referenced_object_id
 JOIN sys.columns pc ON pc.object_id=pt.object_id AND pc.column_id=fc.parent_column_id
 JOIN sys.columns rc ON rc.object_id=rt.object_id AND rc.column_id=fc.referenced_column_id
 WHERE pt.schema_id=SCHEMA_ID('ontology_i2') AND pt.name IN (""" + _TABLES_SQL + """)
 ORDER BY pt.name COLLATE Latin1_General_100_BIN2,f.name COLLATE Latin1_General_100_BIN2,
 fc.constraint_column_id FOR JSON PATH,INCLUDE_NULL_VALUES)) AS foreign_keys,
 JSON_QUERY((SELECT t.name AS table_name,k.definition,k.is_disabled,k.is_not_trusted
 FROM sys.check_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + _TABLES_SQL + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,k.name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS checks,
 JSON_QUERY((SELECT t.name AS table_name,i.name AS index_name,i.is_unique,i.is_primary_key,i.is_disabled,
 i.filter_definition,c.name AS column_name,ic.key_ordinal,ic.is_included_column
 FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id
 JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
 JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (""" + _TABLES_SQL + """)
 ORDER BY t.name COLLATE Latin1_General_100_BIN2,i.name COLLATE Latin1_General_100_BIN2,ic.index_column_id
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS indexes
 FOR JSON PATH,WITHOUT_ARRAY_WRAPPER
) AS inventory_json
"""

V2_CORE_TABLES = CORE_TABLES
V2_SCHEMA_INVENTORY_SQL = SCHEMA_INVENTORY_SQL
from managed_schema import (
    CORE_TABLES, RETIRED_TABLES, SCHEMA_INVENTORY_SQL, PRESERVED_GUARD_SQL, names_sql,
)
_TABLES_SQL = names_sql(CORE_TABLES + PROTECTED_TABLES + DEMO_TABLES)


class PreservedTableBaseline(Strict):
    present: bool
    rows: Counter | None
    bytes: Counter | None
    sha256: Hash | None

    @model_validator(mode="after")
    def bounded_baseline(self):
        require((self.present and self.rows is not None and self.rows <= 4096
                 and self.bytes is not None and self.bytes <= 8388608 and self.sha256 is not None)
                or (not self.present and self.rows is None and self.bytes is None and self.sha256 is None),
                "preserved-baseline-invalid")
        return self


class InitialFormat(Strict):
    format_id: str
    format_bytes_base64: str
    format_hash: Hash


class InitializationDescriptor(Strict):
    initialize_empty_store: Literal[True]
    expected_store_state: Literal["absent"]
    approved_target_reference: str
    physical_schema_fingerprint: Hash
    # Neither V1 nor V2 evidence is relabelled: custody must independently
    # inventory/pin V3, including incoming FKs, defaults and preserved state.
    schema_fingerprint_method: Literal["managed-schema-inventory-v3-utf8-sql-json"]
    preserved_tables: dict[str, PreservedTableBaseline]
    store_generation: Guid
    generation_custody_reference: str
    initialization_approval_reference: str
    import_approval_reference: str
    request_uuid: Guid
    catalog_uid: Guid
    version_uid: Guid
    initial_catalog: dict[str, Any]
    source_wide_contracts: list[dict[str, Any]]
    formats: list[InitialFormat] = Field(min_length=1, max_length=16)

    @field_validator("initialize_empty_store", mode="before")
    @classmethod
    def literal_true(cls, value):
        require(value is True, "initialization-input-invalid")
        return value

    @model_validator(mode="after")
    def preserved_inventory(self):
        require(set(self.preserved_tables) == set(PROTECTED_TABLES + DEMO_TABLES)
                and all(self.preserved_tables[name].present for name in PROTECTED_TABLES),
                "preserved-baseline-invalid")
        return self

    def format_rows(self):
        require(len({f.format_id for f in self.formats}) == len(self.formats)
                and RECORD_FORMAT in {f.format_id for f in self.formats}, "initial-format-invalid")
        result = []
        for value in self.formats:
            raw = base64.b64decode(value.format_bytes_base64, validate=True)
            require(len(raw) <= 1048576 and hashlib.sha256(raw).hexdigest() == value.format_hash,
                    "initial-format-invalid")
            result.append({"format_id": value.format_id, "format_hex": raw.hex(),
                           "format_hash": value.format_hash})
        return result


async def require_empty_core(session, descriptor: InitializationDescriptor):
    require(all(bool(getattr(descriptor, key)) for key in (
        "approved_target_reference", "generation_custody_reference",
        "initialization_approval_reference", "import_approval_reference",
    )), "initialization-approval-required", 403)
    names = await rows(session,
        "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')",
        maximum=64, capacity=16384)
    observed = {r["name"] for r in names}
    require(set(CORE_TABLES + PROTECTED_TABLES) <= observed
            and not set(RETIRED_TABLES).intersection(observed)
            and observed <= set(CORE_TABLES + PROTECTED_TABLES + DEMO_TABLES),
            "initial-schema-incompatible", 409)
    for table in CORE_TABLES:
        # All 23 locks remain held through the ONE initialization/import commit.
        occupied = await rows(session,
            "SELECT TOP (1) 1 AS occupied FROM ontology_i2.[" + table + "] WITH(TABLOCKX,HOLDLOCK)")
        require(not occupied, "initial-core-not-empty", 409)
    disabled = await rows(session,
        "SELECT TOP(1) 1 AS disabled FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id "
        "WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN (" + _TABLES_SQL + ") "
        "AND i.is_unique=1 AND i.is_disabled=1")
    require(not disabled, "initial-schema-incompatible", 409)
    inventory = await rows(session, SCHEMA_INVENTORY_SQL, capacity=1048576)
    require(len(inventory) == 1 and type(inventory[0]["inventory_json"]) is str
            and hashlib.sha256(inventory[0]["inventory_json"].encode("utf-8")).hexdigest()
            == descriptor.physical_schema_fingerprint, "initial-schema-incompatible", 409)
    descriptor.format_rows()
    await session.execute("DECLARE @initial nvarchar(max)=?;\n" + PRESERVED_GUARD_SQL,
                          (canonical(descriptor.model_dump(mode="json")).decode("utf-8"),),
                          max_rows=0, max_bytes=4096)


from managed_import import PreparedDataset


class InitialImport(Strict):
    initialization: InitializationDescriptor
    dataset: PreparedDataset
