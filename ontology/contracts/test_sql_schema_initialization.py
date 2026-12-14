"""SI4: fixed-artifact offline assertions, never SQL execution/qualification.

The approved SI2 contract plus amendment supplies the literal inventory and
hashes below. Statement anchors apply only to the pinned I2 source: this is
not a SQL parser, public validator, generator, or deployment entry point.
"""

import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from operational_records import OperationalError
from sql_contract import require_operation
from sql_migrations import ARTIFACT_NAME, ARTIFACT_SHA256, check_artifact


SOURCE_NAME = "0001_i2_direct_dependency.sql"
SOURCE_HASH = "e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3"
SOURCE_MANIFEST_HASH = "cb5b925b41f25c0317425bf8f50b4d6ab3a7e2c2dceb4236ae3167686334fe08"
CANDIDATE_NAME = "i2_schema_initialization.sql"
CANDIDATE_HASH = "bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c"
OLD_SCHEMA = b"CREATE SCHEMA ontology_i2;\nGO\n"
NEW_SCHEMA = b"CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;\n"

# Unqualified name, PK, UQ, CHECK, FK (including subsequent head FKs).
TABLE_ROWS = (
    ("FormatRegistry", 1, 0, 1, 0),
    ("StoreState", 1, 0, 2, 1),
    ("ChangeSet", 1, 1, 3, 0),
    ("SourceIdentity", 1, 1, 0, 0),
    ("CatalogVersion", 1, 0, 1, 1),
    ("CatalogRevision", 1, 0, 3, 2),
    ("Release", 1, 1, 2, 2),
    ("ReleaseSource", 1, 0, 0, 2),
    ("RecordContract", 1, 0, 0, 1),
    ("UseCase", 1, 0, 1, 0),
    ("AssignmentRevision", 1, 0, 4, 3),
    ("SourceSnapshot", 1, 1, 0, 1),
    ("Dataset", 1, 1, 1, 2),
    ("DatasetState", 1, 0, 2, 2),
    ("IngestRun", 1, 0, 1, 1),
    ("CalculationRun", 1, 0, 0, 2),
    ("ExecutionBinding", 1, 1, 1, 3),
    ("BindingRevision", 1, 0, 4, 6),
    ("ManagedRecord", 1, 0, 3, 2),
    ("RecordRevision", 1, 0, 1, 6),
    ("RecordSegment", 1, 0, 1, 4),
    ("RelationshipEndpoint", 1, 0, 1, 2),
    ("EvidenceLink", 1, 0, 1, 2),
    ("DatasetRecord", 1, 1, 0, 2),
    ("DatasetMember", 1, 0, 0, 2),
    ("GroupHistory", 1, 0, 1, 2),
    ("HistoryStatus", 1, 0, 1, 0),
    ("AuditTarget", 1, 0, 1, 1),
    ("MutationReceipt", 1, 0, 1, 1),
)

# Explicit order, including interleaved cyclic-head constraints and indexes.
STATEMENT_IDENTITIES = (
    ("create-schema", "ontology_i2"),
    ("create-table", "ontology_i2.FormatRegistry"),
    ("create-table", "ontology_i2.StoreState"),
    ("create-table", "ontology_i2.ChangeSet"),
    ("create-table", "ontology_i2.SourceIdentity"),
    ("create-table", "ontology_i2.CatalogVersion"),
    ("create-table", "ontology_i2.CatalogRevision"),
    ("add-head-foreign-key", "ontology_i2.CatalogVersion.FK_I2_CatalogHead"),
    ("create-table", "ontology_i2.Release"),
    ("create-table", "ontology_i2.ReleaseSource"),
    ("create-table", "ontology_i2.RecordContract"),
    ("create-table", "ontology_i2.UseCase"),
    ("create-table", "ontology_i2.AssignmentRevision"),
    ("create-table", "ontology_i2.SourceSnapshot"),
    ("create-table", "ontology_i2.Dataset"),
    ("create-table", "ontology_i2.DatasetState"),
    ("create-table", "ontology_i2.IngestRun"),
    ("create-table", "ontology_i2.CalculationRun"),
    ("create-table", "ontology_i2.ExecutionBinding"),
    ("create-table", "ontology_i2.BindingRevision"),
    ("add-head-foreign-key", "ontology_i2.ExecutionBinding.FK_I2_BindingHead"),
    ("create-table", "ontology_i2.ManagedRecord"),
    ("create-index", "ontology_i2.ManagedRecord.UX_I2_RecordDefinitionKey"),
    ("create-index", "ontology_i2.ManagedRecord.UX_I2_RecordEvidenceKey"),
    ("create-table", "ontology_i2.RecordRevision"),
    ("add-head-foreign-key", "ontology_i2.ManagedRecord.FK_I2_RecordHead"),
    ("create-table", "ontology_i2.RecordSegment"),
    ("create-table", "ontology_i2.RelationshipEndpoint"),
    ("create-table", "ontology_i2.EvidenceLink"),
    ("create-table", "ontology_i2.DatasetRecord"),
    ("create-table", "ontology_i2.DatasetMember"),
    ("create-table", "ontology_i2.GroupHistory"),
    ("create-table", "ontology_i2.HistoryStatus"),
    ("create-table", "ontology_i2.AuditTarget"),
    ("create-table", "ontology_i2.MutationReceipt"),
    ("create-index", "ontology_i2.RecordRevision.IX_I2_RecordCheckpoint"),
    ("create-index", "ontology_i2.AssignmentRevision.IX_I2_AssignmentCheckpoint"),
    ("create-index", "ontology_i2.BindingRevision.IX_I2_BindingCheckpoint"),
)

NAMED_CONSTRAINTS = [
    {
        "schema": "ontology_i2", "table": "FormatRegistry",
        "name": "CK_I2_FormatBytes", "kind": "CHECK",
        "columns": ["format_bytes"],
        "expression": "DATALENGTH(format_bytes) <= 1048576",
    },
    {
        "schema": "ontology_i2", "table": "CatalogVersion",
        "name": "FK_I2_CatalogHead", "kind": "FOREIGN KEY",
        "columns": ["version_uid", "head_revision"],
        "referenced_schema": "ontology_i2", "referenced_table": "CatalogRevision",
        "referenced_columns": ["version_uid", "revision"],
        "on_update": "NO ACTION", "on_delete": "NO ACTION",
    },
    {
        "schema": "ontology_i2", "table": "ExecutionBinding",
        "name": "FK_I2_BindingHead", "kind": "FOREIGN KEY",
        "columns": ["binding_uid", "head_revision"],
        "referenced_schema": "ontology_i2", "referenced_table": "BindingRevision",
        "referenced_columns": ["binding_uid", "revision"],
        "on_update": "NO ACTION", "on_delete": "NO ACTION",
    },
    {
        "schema": "ontology_i2", "table": "ManagedRecord",
        "name": "FK_I2_RecordHead", "kind": "FOREIGN KEY",
        "columns": ["record_uid", "head_revision"],
        "referenced_schema": "ontology_i2", "referenced_table": "RecordRevision",
        "referenced_columns": ["record_uid", "revision"],
        "on_update": "NO ACTION", "on_delete": "NO ACTION",
    },
]
INDEX_ROWS = (
    ("ManagedRecord", "UX_I2_RecordDefinitionKey",
     ["source_uid", "definition_uid", "key_hash"], True, "definition_uid IS NOT NULL"),
    ("ManagedRecord", "UX_I2_RecordEvidenceKey",
     ["source_uid", "evidence_kind", "key_hash"], True, "evidence_kind IS NOT NULL"),
    ("RecordRevision", "IX_I2_RecordCheckpoint", ["record_uid", "change_seq"], False, None),
    ("AssignmentRevision", "IX_I2_AssignmentCheckpoint", ["use_case_uid", "change_seq"], False, None),
    ("BindingRevision", "IX_I2_BindingCheckpoint", ["binding_uid", "change_seq"], False, None),
)
INERT_FLAGS = (
    "execution_permitted", "activation_permitted", "store_state_seeded",
    "authenticated_use_permitted", "permissions_qualified",
    "target_syntax_qualified", "transactional_ddl_qualified", "old_bytes_rewritten",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


class SchemaInitializationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = ROOT / "migrations"
        cls.source = (directory / SOURCE_NAME).read_bytes()
        cls.source_manifest = (directory / "0001_i2_direct_dependency.manifest.json").read_bytes()
        # Missing/incomplete SI3 artifacts are failures, never silently skipped.
        cls.sql = (directory / CANDIDATE_NAME).read_bytes()
        cls.manifest_bytes = (directory / "i2_schema_initialization.manifest.json").read_bytes()

    def setUp(self):
        self.assertEqual(hashlib.sha256(self.source).hexdigest(), SOURCE_HASH)
        self.assertEqual(hashlib.sha256(self.source_manifest).hexdigest(), SOURCE_MANIFEST_HASH)
        self.assertEqual(self.source.count(OLD_SCHEMA), 1)
        self.expected_sql = self.source.replace(OLD_SCHEMA, NEW_SCHEMA, 1)
        self.expected = {
            "manifest_version": "1", "artifact": CANDIDATE_NAME,
            "artifact_sha256": CANDIDATE_HASH,
            "source_artifact": SOURCE_NAME, "source_artifact_sha256": SOURCE_HASH,
            "source_manifest": "0001_i2_direct_dependency.manifest.json",
            "source_manifest_sha256": SOURCE_MANIFEST_HASH,
            "transform": "i2-schema-shell-explicit-dbo-no-go-v1",
            "from_version": "absent", "to_version": "i2-direct-dependency-1",
            "format_id": "i1-canonical-json-0.1.0",
            "catalog_schema_version": "1.0.0", "operational_schema_version": "0.1.0",
            "canonicalizer": "i1-sorted-ascii-json-preserve-arrays-v1",
            "schema": "ontology_i2", "schema_owner": "dbo",
            "supported_transition": "offline-schema-initialization-preparation-only",
            **dict.fromkeys(INERT_FLAGS, False),
            "routine_deployment": "not-supplied-real-activation-refused",
            "submission_policy": "ordered-38-single-statement-batches-autocommit-stop-v1",
            "verification_contract": "si2-fixed-metadata-and-29-empty-checks-v1",
            "inventory": {
                "table_count": 29, "primary_key_count": 29,
                "unique_constraint_count": 7, "check_constraint_count": 37,
                "foreign_key_count": 53, "explicit_index_count": 5,
                "constraint_backed_index_count": 36,
                "tables": [
                    dict(zip(("name", "primary_keys", "unique_constraints", "checks",
                              "foreign_keys"), row)) for row in TABLE_ROWS
                ],
                "named_constraints": copy.deepcopy(NAMED_CONSTRAINTS),
                "explicit_indexes": [
                    dict(schema="ontology_i2", table=table, name=name,
                         columns=list(columns), unique=unique, filter=predicate)
                    for table, name, columns, unique, predicate in INDEX_ROWS
                ],
            },
            "statements": self._source_statement_map(),
        }

    def _source_statement_map(self):
        """Locate only the 38 contract anchors in the hash-pinned source transform."""
        result = []
        for ordinal, (kind, identity) in enumerate(STATEMENT_IDENTITIES, 1):
            if kind == "create-schema":
                anchor = b"CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;"
            elif kind == "create-table":
                anchor = f"CREATE TABLE {identity} (".encode("ascii")
            elif kind == "add-head-foreign-key":
                table, name = identity.rsplit(".", 1)
                anchor = f"ALTER TABLE {table} ADD CONSTRAINT {name}\n".encode("ascii")
            else:
                name = identity.rsplit(".", 1)[1]
                unique = "UNIQUE " if name.startswith("UX_") else ""
                anchor = f"CREATE {unique}INDEX {name}".encode("ascii")
            self.assertEqual(self.expected_sql.count(anchor), 1, identity)
            start = self.expected_sql.index(anchor)
            # In this pinned source no statement has a semicolon in a literal
            # or internal comment. This deliberately is not a general splitter.
            end = self.expected_sql.index(b";", start) + 1
            result.append(dict(
                ordinal=ordinal, kind=kind, object=identity, byte_offset=start,
                byte_length=end - start,
                sha256=hashlib.sha256(self.expected_sql[start:end]).hexdigest(),
            ))
        return result

    def _assert_exact_tree(self, actual, expected, path="manifest"):
        # unittest equality alone admits True == 1 and 1.0 == 1.
        self.assertIs(type(actual), type(expected), path)
        if type(expected) is dict:
            self.assertEqual(set(actual), set(expected), path)
            for key in expected:
                self._assert_exact_tree(actual[key], expected[key], f"{path}.{key}")
        elif type(expected) is list:
            self.assertEqual(len(actual), len(expected), path)
            for index, value in enumerate(expected):
                self._assert_exact_tree(actual[index], value, f"{path}[{index}]")
        else:
            self.assertEqual(actual, expected, path)

    def _assert_manifest(self, raw):
        self.assertGreater(len(raw), 0)
        self.assertLessEqual(len(raw), 65536)

        def closed_pairs(pairs):
            value = {}
            for key, item in pairs:
                self.assertNotIn(key, value, "duplicate JSON member")
                value[key] = item
            return value

        try:
            actual = json.loads(raw.decode("utf-8"), object_pairs_hook=closed_pairs)
        except (ValueError, UnicodeError) as error:
            self.fail(f"invalid manifest encoding: {type(error).__name__}")
        self._assert_exact_tree(actual, self.expected)
        self.assertEqual(raw, canonical(actual), "noncanonical manifest bytes")
        return actual

    def _assert_preparation(self, sql, raw):
        self.assertGreater(len(sql), 0)
        self.assertLessEqual(len(sql), 1024 * 1024)
        self.assertEqual(sql, self.expected_sql, "only the approved source transform is allowed")
        self.assertEqual(len(sql), 16932)
        self.assertEqual(hashlib.sha256(sql).hexdigest(), CANDIDATE_HASH)
        return self._assert_manifest(raw)

    def test_exact_source_preserving_transform_and_immutable_hashes(self):
        self.assertEqual((ARTIFACT_NAME, ARTIFACT_SHA256), (SOURCE_NAME, SOURCE_HASH))
        self.assertTrue(0 < len(self.source) <= 1024 * 1024)
        self.assertEqual(len(self.source), 16917)
        self._assert_preparation(self.sql, self.manifest_bytes)
        self.assertNotIn(b"\r", self.sql)
        self.assertFalse(self.sql.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(self.sql.decode("utf-8").encode("utf-8"), self.sql)
        self.assertNotRegex(self.sql.decode("utf-8"), r"(?im)^\s*GO\s*$")
        self.assertEqual(self.sql.count(NEW_SCHEMA), 1)
        # Warnings and all bytes both before and after the edit are retained.
        before, after = self.source.split(OLD_SCHEMA)
        self.assertEqual(self.sql, before + NEW_SCHEMA + after)

    def test_canonical_closed_type_strict_manifest_and_inert_flags(self):
        manifest = self._assert_manifest(self.manifest_bytes)
        for flag in INERT_FLAGS:
            self.assertIs(manifest[flag], False, flag)
        self.assertEqual(manifest["artifact_sha256"], hashlib.sha256(self.sql).hexdigest())
        self.assertEqual(manifest["source_manifest_sha256"],
                         hashlib.sha256(self.source_manifest).hexdigest())
        for entry in manifest["statements"]:
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")

    def test_all_38_ordered_slices_identities_hashes_and_complete_coverage(self):
        manifest = self._assert_preparation(self.sql, self.manifest_bytes)
        entries = manifest["statements"]
        self.assertEqual(len(entries), 38)
        self.assertEqual([(e["kind"], e["object"]) for e in entries],
                         list(STATEMENT_IDENTITIES))
        end = 0
        for ordinal, entry in enumerate(entries, 1):
            start = entry["byte_offset"]
            stop = start + entry["byte_length"]
            self.assertEqual(entry["ordinal"], ordinal)
            self.assertGreater(entry["byte_length"], 0)
            self.assertGreaterEqual(start, end)
            self.assertLessEqual(stop, len(self.sql))
            gap = self.sql[end:start]
            self.assertEqual(re.sub(rb"--[^\n]*", b"", gap).strip(), b"")
            statement = self.sql[start:stop]
            self.assertTrue(statement.startswith((b"CREATE ", b"ALTER ")))
            self.assertTrue(statement.endswith(b";"))
            self.assertEqual(statement.count(b";"), 1)
            self.assertEqual(hashlib.sha256(statement).hexdigest(), entry["sha256"])
            end = stop
        self.assertEqual(re.sub(rb"--[^\n]*", b"", self.sql[end:]).strip(), b"")
        first = entries[0]
        self.assertEqual(self.sql[first["byte_offset"]:
                                  first["byte_offset"] + first["byte_length"]],
                         b"CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;")

    def test_full_29_table_126_constraint_41_index_inventory(self):
        manifest = self._assert_preparation(self.sql, self.manifest_bytes)
        statements = {
            entry["object"]: self.sql[entry["byte_offset"]:
                                     entry["byte_offset"] + entry["byte_length"]].decode("ascii")
            for entry in manifest["statements"]
        }
        self.assertEqual(len(TABLE_ROWS), 29)
        self.assertEqual([sum(row[i] for row in TABLE_ROWS) for i in range(1, 5)],
                         [29, 7, 37, 53])
        self.assertEqual(29 + 7 + 37 + 53, 126)
        self.assertEqual(29 + 7 + len(INDEX_ROWS), 41)
        heads = {item["table"]: item for item in NAMED_CONSTRAINTS[1:]}
        for name, pk, uq, checks, fk in TABLE_ROWS:
            with self.subTest(table=name):
                text = statements[f"ontology_i2.{name}"]
                if name in heads:
                    text += statements[f"ontology_i2.{name}.{heads[name]['name']}"]
                observed = [len(re.findall(pattern, text)) for pattern in (
                    r"\bPRIMARY KEY\b", r"\bUNIQUE\b", r"\bCHECK\s*\(", r"\bREFERENCES\b",
                )]
                self.assertEqual(observed, [pk, uq, checks, fk])
        self.assertEqual(re.findall(rb"\bCONSTRAINT ([A-Za-z0-9_]+)", self.sql),
                         [item["name"].encode("ascii") for item in NAMED_CONSTRAINTS])
        for item in NAMED_CONSTRAINTS[1:]:
            text = statements[f"ontology_i2.{item['table']}.{item['name']}"]
            self.assertIn("FOREIGN KEY (" + ",".join(item["columns"]) + ")", text)
            self.assertIn("REFERENCES ontology_i2." + item["referenced_table"] +
                          "(" + ",".join(item["referenced_columns"]) + ")", text)
        self.assertIn("CONSTRAINT CK_I2_FormatBytes CHECK (DATALENGTH(format_bytes) <= 1048576)",
                      statements["ontology_i2.FormatRegistry"])
        for table, name, columns, unique, predicate in INDEX_ROWS:
            expected = (f"CREATE {'UNIQUE ' if unique else ''}INDEX {name} "
                        f"ON ontology_i2.{table}({','.join(columns)})"
                        + (f" WHERE {predicate}" if predicate else "") + ";")
            self.assertEqual(" ".join(statements[f"ontology_i2.{table}.{name}"].split()),
                             expected)
        # All FK actions are implicit NO ACTION in the immutable SQL.
        self.assertNotRegex(self.sql.decode("ascii"), r"\b(?:CASCADE|ON DELETE|ON UPDATE)\b")

    def test_sql_mutations_forbidden_additions_and_structural_changes_fail(self):
        additions = (
            b"INSERT INTO ontology_i2.StoreState DEFAULT VALUES;",
            b"INSERT INTO ontology_i2.FormatRegistry DEFAULT VALUES;",
            b"UPDATE ontology_i2.StoreState SET last_change=1;",
            b"DELETE FROM ontology_i2.StoreState;",
            b"MERGE ontology_i2.StoreState AS t USING (SELECT 1 AS n) AS s ON 1=0;",
            b"SELECT * INTO ontology_i2.Seeded FROM ontology_i2.StoreState;",
            b"GRANT SELECT ON SCHEMA::ontology_i2 TO public;",
            b"DENY DELETE ON SCHEMA::ontology_i2 TO public;",
            b"CREATE USER unauthorized WITHOUT LOGIN;",
            b"CREATE ROLE unauthorized;",
            b"ALTER AUTHORIZATION ON SCHEMA::ontology_i2 TO public;",
            b"CREATE VIEW ontology_i2.Extra AS SELECT 1 AS n;",
            b"CREATE PROCEDURE ontology_i2.Activate AS SELECT 1;",
            b"CREATE FUNCTION ontology_i2.Extra() RETURNS int AS BEGIN RETURN 1; END;",
            b"CREATE TRIGGER ontology_i2.Extra ON ontology_i2.StoreState AFTER INSERT AS SELECT 1;",
            b"EXEC ontology_i2.Activate;",
            b"DROP TABLE ontology_i2.StoreState;",
            b"TRUNCATE TABLE ontology_i2.StoreState;",
            b"BEGIN TRANSACTION;", b"COMMIT;", b"ROLLBACK;",
            b"SET IMPLICIT_TRANSACTIONS OFF;", b"SET LOCK_TIMEOUT 5000;",
            b"IF SCHEMA_ID('ontology_i2') IS NULL SELECT 1;",
            b"GO",
        )
        for addition in additions:
            with self.subTest(addition=addition):
                with self.assertRaises(AssertionError):
                    self._assert_preparation(self.sql + b"\n" + addition, self.manifest_bytes)
        changes = (
            (b"AUTHORIZATION dbo", b"AUTHORIZATION public"),
            (b"Latin1_General_100_BIN2", b"Latin1_General_100_CI_AS"),
            (b"varchar(64)", b"varchar(63)"),
            (b"head_revision bigint NULL", b"head_revision bigint NOT NULL"),
            (b"PRIMARY KEY (version_uid,revision)", b"PRIMARY KEY (revision,version_uid)"),
            (b"CHECK (singleton=1)", b"CHECK (singleton>=1)"),
            (b"REFERENCES ontology_i2.FormatRegistry(format_id)",
             b"REFERENCES ontology_i2.FormatRegistry(format_id) ON DELETE CASCADE"),
            (b"WHERE definition_uid IS NOT NULL", b"WHERE definition_uid IS NULL"),
            (b"FOREIGN KEY (version_uid,head_revision)",
             b"FOREIGN KEY (head_revision,version_uid)"),
        )
        for old, new in changes:
            with self.subTest(change=old):
                self.assertIn(old, self.sql)
                with self.assertRaises(AssertionError):
                    self._assert_preparation(self.sql.replace(old, new, 1), self.manifest_bytes)
        for changed in (b"", self.sql + b"\n", self.sql.replace(b"\n", b"\r\n"),
                        b"\xef\xbb\xbf" + self.sql, self.sql + b" " * (1024 * 1024)):
            with self.subTest(length=len(changed)):
                with self.assertRaises(AssertionError):
                    self._assert_preparation(changed, self.manifest_bytes)

    def test_manifest_missing_extra_wrong_types_hashes_and_permissions_fail(self):
        original = self._assert_manifest(self.manifest_bytes)
        # Every object field is mandatory and closed, including both named
        # constraint variants and all table/index/statement entries.
        objects = [()]
        objects += [("inventory",)]
        for field in ("tables", "named_constraints", "explicit_indexes"):
            objects += [("inventory", field, i) for i in range(len(original["inventory"][field]))]
        objects += [("statements", i) for i in range(38)]
        for path in objects:
            target = original
            for key in path:
                target = target[key]
            for field in (*target, "unexpected"):
                altered = copy.deepcopy(original)
                current = altered
                for key in path:
                    current = current[key]
                if field == "unexpected":
                    current[field] = None
                else:
                    del current[field]
                with self.subTest(path=path, field=field):
                    with self.assertRaises(AssertionError):
                        self._assert_manifest(canonical(altered))

        mutations = [
            *(([flag], True) for flag in INERT_FLAGS),
            *(([flag], 0) for flag in INERT_FLAGS),
            (["inventory", "explicit_indexes", 0, "unique"], 1),
            (["inventory", "explicit_indexes", 2, "filter"], ""),
            (["inventory", "named_constraints", 1, "on_delete"], "CASCADE"),
            (["schema_owner"], "public"), (["supported_transition"], "execute"),
            (["artifact_sha256"], "0" * 64), (["source_artifact_sha256"], "0" * 64),
            (["source_manifest_sha256"], "0" * 64),
            (["artifact_sha256"], CANDIDATE_HASH.upper()),
            (["manifest_version"], 1), (["schema"], "Ontology_i2"),
        ]
        for path in (["inventory", "table_count"], ["inventory", "tables", 0, "primary_keys"],
                     ["statements", 0, "ordinal"], ["statements", 0, "byte_offset"],
                     ["statements", 0, "byte_length"]):
            mutations += [(path, value) for value in (True, False, 1.0, "1", None, -1)]
        for path, value in mutations:
            altered = copy.deepcopy(original)
            current = altered
            for key in path[:-1]:
                current = current[key]
            current[path[-1]] = value
            with self.subTest(path=path, value=value):
                with self.assertRaises(AssertionError):
                    self._assert_manifest(canonical(altered))

    def test_manifest_encoding_bounds_duplicates_and_noncanonical_bytes_fail(self):
        original = self._assert_manifest(self.manifest_bytes)
        variants = (
            b"", b" " * 65537, self.manifest_bytes + b"\n",
            b"\xef\xbb\xbf" + self.manifest_bytes, b"\xff",
            json.dumps(original, indent=2).encode("ascii"),
            b'{"manifest_version":"1",' + self.manifest_bytes[1:],
            self.manifest_bytes.replace(b'"ordinal":1,', b'"ordinal":1.0,', 1),
            self.manifest_bytes.replace(b'"ordinal":1,', b'"ordinal":NaN,', 1),
            self.manifest_bytes.replace(b'"ordinal":1,', b'"ordinal":Infinity,', 1),
            self.manifest_bytes.replace(b'"schema":"ontology_i2"',
                                        b'"schema":"\\u006fntology_i2"', 1),
            canonical(dict(reversed(list(original.items())))).replace(
                b'"manifest_version":"1"', b'"manifest_version": "1"', 1),
        )
        for raw in variants:
            with self.subTest(length=len(raw), prefix=raw[:30]):
                self.assertNotEqual(raw, self.manifest_bytes)
                with self.assertRaises(AssertionError):
                    self._assert_manifest(raw)

    def test_altered_reordered_missing_or_incomplete_statement_and_inventory_maps_fail(self):
        original = self._assert_manifest(self.manifest_bytes)
        mutations = []
        for field, value in (
            ("ordinal", 2), ("kind", "create-index"), ("object", "ontology_i2.StoreState"),
            ("byte_offset", 0), ("byte_length", 1), ("sha256", "0" * 64),
        ):
            altered = copy.deepcopy(original)
            altered["statements"][0][field] = value
            mutations.append(altered)
        for field in ("statements", "tables", "named_constraints", "explicit_indexes"):
            for operation in ("reverse", "remove", "duplicate"):
                altered = copy.deepcopy(original)
                array = altered["statements"] if field == "statements" else altered["inventory"][field]
                if operation == "reverse":
                    array.reverse()
                elif operation == "remove":
                    array.pop()
                else:
                    array.append(copy.deepcopy(array[0]))
                mutations.append(altered)
        # Index identity includes its table; key and FK column order matter.
        for path, value in (
            (["inventory", "explicit_indexes", 0, "table"], "RecordRevision"),
            (["inventory", "explicit_indexes", 0, "columns"], ["key_hash", "source_uid", "definition_uid"]),
            (["inventory", "named_constraints", 1, "columns"], ["head_revision", "version_uid"]),
            (["inventory", "named_constraints", 1, "referenced_columns"], ["revision", "version_uid"]),
            (["statements", 22, "object"], "ontology_i2.UX_I2_RecordDefinitionKey"),
            (["statements", 7, "object"], "ontology_i2.FK_I2_CatalogHead"),
        ):
            altered = copy.deepcopy(original)
            current = altered
            for key in path[:-1]:
                current = current[key]
            current[path[-1]] = value
            mutations.append(altered)
        for index, altered in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises(AssertionError):
                    self._assert_manifest(canonical(altered))
        # Also refuse removing/reordering executable bytes, even with freshly
        # recomputed candidate and slice hashes in a self-consistent manifest.
        first, second = original["statements"][1:3]
        start = first["byte_offset"]
        middle = second["byte_offset"]
        stop = middle + second["byte_length"]
        for sql in (
            self.sql[:start] + self.sql[middle:],
            self.sql[:start] + self.sql[middle:stop] + b"\n" +
            self.sql[start:middle] + self.sql[stop:],
        ):
            altered = copy.deepcopy(original)
            altered["artifact_sha256"] = hashlib.sha256(sql).hexdigest()
            with self.assertRaises(AssertionError):
                self._assert_preparation(sql, canonical(altered))

    def test_original_checker_remains_original_only_and_never_activates(self):
        assessment = check_artifact(sql_bytes=self.source, manifest_bytes=self.source_manifest)
        self.assertEqual(assessment.artifact_sha256, SOURCE_HASH)
        self.assertIs(assessment.execution_permitted, False)
        self.assertIs(assessment.activation_permitted, False)
        # Raw original-manifest fingerprint is not the decoded canonical hash.
        self.assertEqual(assessment.manifest_hash,
                         hashlib.sha256(canonical(json.loads(self.source_manifest))).hexdigest())
        self.assertNotEqual(assessment.manifest_hash, SOURCE_MANIFEST_HASH)
        for sql, manifest in (
            (self.sql, self.manifest_bytes),
            (self.sql, self.source_manifest),
            (self.source, self.manifest_bytes),
            (self.source + b"\n", self.source_manifest),
        ):
            with self.subTest(candidate_sql=sql is self.sql,
                              candidate_manifest=manifest is self.manifest_bytes):
                with self.assertRaises(OperationalError) as raised:
                    check_artifact(sql_bytes=sql, manifest_bytes=manifest)
                self.assertEqual(raised.exception.code, "migration-artifact-invalid")
        for operation in ("execute-sql", "bootstrap", "activate-schema"):
            with self.subTest(operation=operation):
                with self.assertRaises(OperationalError):
                    require_operation(operation)


if __name__ == "__main__":
    unittest.main()
