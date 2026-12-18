"""Empty-core guard using an injected read-only session; never executes SQL.

The inventory bytes below are a structural guard fixture, not evidence that
the production migration has this shape or that a physical database is empty.
"""

import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_initialization import InitializationDescriptor, require_empty_core


# Independent approved v3 inventory. Never derive expectations from production.
EXPECTED_CORE = (
    "FormatRegistry", "StoreState", "ChangeSet", "AuditTarget", "MutationReceipt",
    "SourceIdentity", "CatalogVersion", "CatalogRevision",
    "RecordContract", "SourceSnapshot", "Dataset",
    "DatasetState", "IngestRun",
    "ManagedRecord", "RecordRevision", "RecordSegment", "RelationshipEndpoint",
    "EvidenceLink", "DatasetRecord", "DatasetMember", "HistoryStatus",
    "Catalog", "DefinitionIdentity",
)
RETIRED = (
    "GroupHistory", "BindingRevision", "ExecutionBinding", "AssignmentRevision",
    "UseCase", "ReleaseSource", "Release", "CalculationRun",
)
RETAINED = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
DEMO = (
    "DemoRecord", "DemoCatalog", "DemoImportReceipt", "DemoExtension",
    "DemoPublishedCatalog", "DemoPublicationEvent", "DemoPublicationExtension",
)
INVENTORY = '{"columns":[],"foreign_keys":[],"checks":[],"indexes":[]}'
FORMAT_BYTES = b'{"format":"ontology-source-record-v1"}'


def descriptor_document():
    return {
        "initialize_empty_store": True, "expected_store_state": "absent",
        "approved_target_reference": "test-only-target-not-live-approval",
        "physical_schema_fingerprint": hashlib.sha256(INVENTORY.encode()).hexdigest(),
        "schema_fingerprint_method": "managed-schema-inventory-v3-utf8-sql-json",
        # Structural metadata only, not captured business rows or live evidence.
        "preserved_tables": {
            name: {"present": True, "rows": 1, "bytes": 17, "sha256": "a" * 64}
            for name in RETAINED + DEMO
        },
        "store_generation": "00000000-0000-4000-8000-000000000001",
        "generation_custody_reference": "test-only-generation-custody",
        "initialization_approval_reference": "test-only-initialization-approval",
        "import_approval_reference": "test-only-import-approval",
        "request_uuid": "00000000-0000-4000-8000-000000000002",
        "catalog_uid": "00000000-0000-4000-8000-000000000003",
        "version_uid": "00000000-0000-4000-8000-000000000004",
        "initial_catalog": json.loads((
            Path(__file__).resolve().parents[1] / "fixtures/supply-chain.catalog.json").read_text()),
        "source_wide_contracts": [],
        "formats": [{
            "format_id": "ontology-source-record-v1",
            "format_bytes_base64": base64.b64encode(FORMAT_BYTES).decode("ascii"),
            "format_hash": hashlib.sha256(FORMAT_BYTES).hexdigest(),
        }],
    }


class GuardSession:
    """Models only the stable guard's bounded metadata/occupancy SELECTs."""

    def __init__(self):
        self.names = list(EXPECTED_CORE + RETAINED + DEMO)
        self.occupied = set()
        self.inventory = INVENTORY
        self.calls = []
        self.checked = []
        self.disabled_unique = False
        self.preserved_descriptor = None

    async def execute(self, sql, parameters, *, max_rows, max_bytes):
        self.calls.append((sql, parameters, max_rows, max_bytes))
        if sql.startswith("DECLARE @initial nvarchar(max)=?;"):
            if len(parameters) != 1 or (max_rows, max_bytes) != (0, 4096):
                raise AssertionError("Preserved-state descriptor must be one bounded bound parameter")
            self.preserved_descriptor = json.loads(parameters[0])
            # Do not simulate SQL custody checks or claim physical preservation.
            if re.search(r"\b(?:INSERT|UPDATE|DELETE|TRUNCATE|DROP)\s+(?:INTO\s+)?ontology_i2\.", sql, re.I):
                raise AssertionError("Preserved-state guard attempted target DML/DDL")
            return []
        if parameters or not sql.lstrip().startswith("SELECT"):
            raise AssertionError("Guard attempted effects or parameterized target discovery")
        if sql == "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('ontology_i2')":
            if (max_rows, max_bytes) != (64, 16384):
                raise AssertionError("Unbounded schema discovery")
            return [{"name": name} for name in self.names]
        match = re.fullmatch(
            r"SELECT TOP \(1\) 1 AS occupied FROM ontology_i2\.\[([A-Za-z]+)\] WITH\(TABLOCKX,HOLDLOCK\)",
            sql,
        )
        if match:
            table = match.group(1)
            if table not in EXPECTED_CORE or (max_rows, max_bytes) != (1, 1048576):
                raise AssertionError("Unexpected content probe or weakened occupancy bound")
            self.checked.append(table)
            return [{"occupied": 1}] if table in self.occupied else []
        if "AS disabled FROM sys.indexes" in sql:
            if "i.is_unique=1 AND i.is_disabled=1" not in sql:
                raise AssertionError("Disabled unique-index admission guard missing")
            return [{"disabled": 1}] if self.disabled_unique else []
        if "AS inventory_json" in sql and "sys.foreign_keys" in sql and "sys.check_constraints" in sql:
            if (max_rows, max_bytes) != (1, 1048576):
                raise AssertionError("Unbounded physical schema inventory")
            return [{"inventory_json": self.inventory}]
        raise AssertionError("Unrecognized guard SQL")


class ManagedInitializationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.session = GuardSession()
        self.document = descriptor_document()
        self.descriptor = InitializationDescriptor.model_validate(self.document)

    async def rejects(self, code, descriptor=None):
        with self.assertRaises(ManagedError) as caught:
            await require_empty_core(self.session, descriptor or self.descriptor)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    async def test_empty_v3_locks_all_23_core_tables_and_binds_nonempty_preserved_baselines_without_dml(self):
        await require_empty_core(self.session, self.descriptor)
        self.assertEqual(self.session.checked, list(EXPECTED_CORE))
        self.assertEqual(len(self.session.calls), 27)
        self.assertEqual(self.session.preserved_descriptor["preserved_tables"],
                         self.document["preserved_tables"])
        for sql, _, _, _ in self.session.calls[:-1]:
            self.assertTrue(sql.lstrip().startswith("SELECT"))
            for name in RETIRED + RETAINED + DEMO:
                self.assertNotIn("ontology_i2.[" + name + "]", sql)
                self.assertNotIn("FROM ontology_i2." + name, sql)

    async def test_any_unexpected_core_row_blocks_without_backfill_deletion_or_following_probes(self):
        for index, table in enumerate(EXPECTED_CORE):
            with self.subTest(table=table):
                self.session = GuardSession()
                self.session.occupied = {table}
                error = await self.rejects("initial-core-not-empty")
                self.assertEqual(error.status, 409)
                self.assertEqual(self.session.checked, list(EXPECTED_CORE[:index + 1]))
                self.assertFalse(any("AS inventory_json" in call[0] for call in self.session.calls))

    async def test_missing_new_or_original_core_table_refuses_before_occupancy_probes(self):
        for table in EXPECTED_CORE + RETAINED:
            with self.subTest(table=table):
                self.session = GuardSession()
                self.session.names.remove(table)
                await self.rejects("initial-schema-incompatible")
                self.assertEqual(self.session.checked, [])

    async def test_unknown_table_refuses_instead_of_silently_adopting_an_extension(self):
        self.session.names.append("UnapprovedExtension")
        await self.rejects("initial-schema-incompatible")
        self.assertEqual(self.session.checked, [])

    async def test_each_retired_table_refuses_before_any_occupancy_or_preserved_probe(self):
        for table in RETIRED:
            with self.subTest(table=table):
                self.session = GuardSession()
                self.session.names.append(table)
                await self.rejects("initial-schema-incompatible")
                self.assertEqual(self.session.checked, [])
                self.assertIsNone(self.session.preserved_descriptor)

    async def test_demo_absence_is_explicitly_bound_but_protected_tables_remain_required(self):
        self.session.names = list(EXPECTED_CORE + RETAINED)
        document = deepcopy(self.document)
        for name in DEMO:
            document["preserved_tables"][name] = {
                "present": False, "rows": None, "bytes": None, "sha256": None,
            }
        await require_empty_core(self.session, InitializationDescriptor.model_validate(document))
        self.assertEqual(self.session.checked, list(EXPECTED_CORE))
        self.assertEqual(self.session.preserved_descriptor["preserved_tables"],
                         document["preserved_tables"])

    async def test_disabled_unique_index_refuses_before_fingerprint_and_preserved_guard(self):
        self.session.disabled_unique = True
        await self.rejects("initial-schema-incompatible")
        self.assertFalse(any("AS inventory_json" in call[0] for call in self.session.calls))
        self.assertIsNone(self.session.preserved_descriptor)

    def test_preserved_inventory_requires_protected_presence_exact_names_and_bounded_evidence(self):
        for field, value in (("present", False), ("rows", 4097), ("bytes", 8388609),
                             ("sha256", None)):
            with self.subTest(field=field):
                document = deepcopy(self.document)
                document["preserved_tables"][RETAINED[0]][field] = value
                with self.assertRaises((ManagedError, ValueError)):
                    InitializationDescriptor.model_validate(document)
        for name in RETAINED + DEMO:
            with self.subTest(missing=name):
                document = deepcopy(self.document)
                del document["preserved_tables"][name]
                with self.assertRaises(ManagedError) as caught:
                    InitializationDescriptor.model_validate(document)
                self.assertEqual(caught.exception.code, "preserved-baseline-invalid")

    def test_old_schema_fingerprint_methods_are_not_relabelled_as_v3(self):
        for version in (1, 2):
            with self.subTest(version=version):
                with self.assertRaises(ValueError):
                    InitializationDescriptor.model_validate(self.document | {
                        "schema_fingerprint_method":
                            f"managed-schema-inventory-v{version}-utf8-sql-json",
                    })

    async def test_both_approvals_target_and_generation_custody_are_required_before_any_session_read(self):
        for field in ("approved_target_reference", "generation_custody_reference",
                      "initialization_approval_reference", "import_approval_reference"):
            with self.subTest(field=field):
                self.session = GuardSession()
                value = self.descriptor.model_copy(update={field: ""})
                error = await self.rejects("initialization-approval-required", value)
                self.assertEqual(error.status, 403)
                self.assertEqual(self.session.calls, [])

    async def test_physical_inventory_fingerprint_binds_exact_utf8_bytes_not_reencoded_json(self):
        # A semantically equal but byte-distinct inventory is not the approved pin.
        self.session.inventory = INVENTORY + "\n"
        await self.rejects("initial-schema-incompatible")
        self.assertEqual(self.session.checked, list(EXPECTED_CORE))

    async def test_inventory_query_and_fingerprint_distinguish_fk_target_schema_and_disabled_unique_index(self):
        # Structural SQL-metadata fixtures, never operational business rows.
        # Assert the query actually projects the distinguishing fields before
        # the mock returns them; otherwise unconditional mock JSON could mask
        # the missing projection that this regression is intended to detect.
        owner = self

        class PhysicalMetadataSession(GuardSession):
            target_schema = "ontology_i2"
            unique_disabled = False

            async def execute(inner, sql, parameters, *, max_rows, max_bytes):
                if "AS inventory_json" not in sql:
                    return await super().execute(
                        sql, parameters, max_rows=max_rows, max_bytes=max_bytes)
                inner.calls.append((sql, parameters, max_rows, max_bytes))
                owner.assertRegex(sql, (
                    r"(?:SCHEMA_NAME\s*\(\s*rt\.schema_id\s*\)"
                    r"|OBJECT_SCHEMA_NAME\s*\(\s*f\.referenced_object_id\s*\)"
                    r"|JOIN\s+sys\.schemas\b[\s\S]*?rt\.schema_id)"
                ))
                owner.assertRegex(sql, r"\bi\.is_disabled\b")
                document = {
                    "columns": [],
                    "foreign_keys": [{
                        "parent_table": "ManagedRecord", "parent_column": "definition_uid",
                        "target_schema": inner.target_schema,
                        "target_table": "DefinitionIdentity", "target_column": "definition_uid",
                    }],
                    "checks": [],
                    "indexes": [{
                        "table_name": "DefinitionIdentity", "index_name": "test-unique-definition",
                        "is_unique": True, "is_disabled": inner.unique_disabled,
                        "column_name": "definition_uid", "key_ordinal": 1,
                    }],
                }
                return [{"inventory_json": json.dumps(
                    document, sort_keys=True, separators=(",", ":"))}]

        baseline = PhysicalMetadataSession()
        # The independently modeled descriptor describes an enabled unique
        # index and an FK to ontology_i2, not whichever metadata is observed.
        expected_inventory = {
            "columns": [],
            "foreign_keys": [{
                "parent_table": "ManagedRecord", "parent_column": "definition_uid",
                "target_schema": "ontology_i2",
                "target_table": "DefinitionIdentity", "target_column": "definition_uid",
            }],
            "checks": [],
            "indexes": [{
                "table_name": "DefinitionIdentity", "index_name": "test-unique-definition",
                "is_unique": True, "is_disabled": False,
                "column_name": "definition_uid", "key_ordinal": 1,
            }],
        }
        expected_bytes = json.dumps(
            expected_inventory, sort_keys=True, separators=(",", ":")).encode("utf-8")
        descriptor = self.descriptor.model_copy(update={
            "physical_schema_fingerprint": hashlib.sha256(expected_bytes).hexdigest(),
        })
        await require_empty_core(baseline, descriptor)
        self.assertEqual(baseline.checked, list(EXPECTED_CORE))
        for field, value in (("target_schema", "not_ontology_i2"), ("unique_disabled", True)):
            with self.subTest(field=field):
                self.session = PhysicalMetadataSession()
                setattr(self.session, field, value)
                error = await self.rejects("initial-schema-incompatible", descriptor)
                self.assertEqual(error.status, 409)

    async def test_initial_format_hash_mismatch_cannot_pass_even_after_empty_schema_checks(self):
        value = deepcopy(self.document)
        value["formats"][0]["format_hash"] = "0" * 64
        await self.rejects("initial-format-invalid", InitializationDescriptor.model_validate(value))

    def test_format_rows_preserve_exact_bytes_and_reject_duplicate_or_missing_record_format(self):
        self.assertEqual(self.descriptor.format_rows(), [{
            "format_id": "ontology-source-record-v1", "format_hex": FORMAT_BYTES.hex(),
            "format_hash": hashlib.sha256(FORMAT_BYTES).hexdigest(),
        }])
        for mutate in ("duplicate", "missing"):
            with self.subTest(mutate=mutate):
                value = deepcopy(self.document)
                if mutate == "duplicate":
                    value["formats"].append(deepcopy(value["formats"][0]))
                else:
                    value["formats"][0]["format_id"] = "unadmitted-format"
                with self.assertRaises(ManagedError) as caught:
                    InitializationDescriptor.model_validate(value).format_rows()
                self.assertEqual(caught.exception.code, "initial-format-invalid")

    def test_initialization_opt_in_is_literal_true_not_numeric_coercion(self):
        for value in (1, "true", False, None):
            with self.subTest(value=value):
                document = self.document | {"initialize_empty_store": value}
                with self.assertRaises(ManagedError):
                    InitializationDescriptor.model_validate(document)


if __name__ == "__main__":
    unittest.main()
