"""Injected-fake end-to-end tests for the default-off source catalog importer."""

import hashlib
import importlib
import json
import copy
import re
import socket
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import source_catalog_importer as imp
import source_catalog_import_sql as ims
import test_source_catalog_import_intent as intent_fixture


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


TABLES = (
    "Address", "Customer", "CustomerAddress", "Product", "ProductCategory",
    "ProductDescription", "ProductModelProductDescription",
    "SalesOrderDetail", "SalesOrderHeader",
)
LAKE = "quartermaster-lakehouse"
REQUEST = "12345678-1234-4234-8234-123456789abc"


def request_digest(document, binding):
    """Encode the public request envelope without invoking a validation helper."""
    return hashlib.sha256(canonical({
        "domain": "source-catalog-import-request-v1",
        "request_id": REQUEST,
        "document_sha256": hashlib.sha256(document).hexdigest(),
        "target_binding": binding.document(),
    })).hexdigest()


def import_document(binding):
    """Craft a boundary input from existing synthetic evidence, without the builder."""
    captures, mapping = intent_fixture.baseline_documents()
    intent = imp.prepare_offline_evidence(captures, mapping).intent
    links = sorted(intent_fixture.expected_pinned_links())
    objects = []
    mappings = []
    for candidate in sorted(intent.document["candidate_objects"], key=lambda item: item["object_ref"]):
        if candidate["admission"] != "admitted":
            continue
        mappings.append({
            "object_ref": candidate["object_ref"],
            "catalog_definition_id": "definition_" + str(len(mappings)),
            "description": "Synthetic admitted object", "grain": "Synthetic grain",
            "source_mapping": {
                "source_ref": candidate["source_ref"],
                "schema_name": candidate["schema_name"],
                "object_name": candidate["object_name"],
                "columns": [
                    {"source_column": col["name"], "target_property_id": "property_" + str(i)}
                    for i, col in enumerate(candidate["columns"])
                ],
            },
        })
        source_metadata = copy.deepcopy(candidate)
        # Supply incident links for both endpoints from the unchanged PR111 evidence.
        source_metadata["lineage"] = [
            {"source_object_ref": source, "output_object_ref": output,
             "relation_kind": "notebook-derived-from", "completeness": "complete",
             "evidence": {"notebook_ref": notebook, "notebook_sha256": digest}}
            for source, output, notebook, digest in sorted(
                links, key=lambda link: (link[1], link[0]))
            if candidate["object_ref"] in (source, output)
        ]
        objects.append({**mappings[-1], "source_metadata": source_metadata})
    return canonical({
        "contract": "source-catalog-import-document-1.0.0",
        "source_intent_sha256": hashlib.sha256(intent.canonical_bytes).hexdigest(),
        "semantic_manifest_sha256": hashlib.sha256(canonical({
            "contract": "source-catalog-semantic-manifest-1.0.0", "mappings": mappings,
        })).hexdigest(),
        "objects": objects,
        "lineage": [
            {"source_object_ref": source, "output_object_ref": output,
             "relation_kind": "notebook-derived-from", "completeness": "complete",
             "evidence": {"notebook_ref": notebook, "notebook_sha256": digest}}
            for source, output, notebook, digest in links
        ],
        "provenance": intent.document["provenance"],
        "target_binding": binding.document(),
    })


class MemorySqlFactory:
    """Tiny SQL storage collaborator, not an import validator or a live client."""

    def __init__(self):
        self.inventory = tuple(ims._EXPECTED_INVENTORY)
        self.protected = {
            "SourceCatalogArtifact": (("synthetic-artifact",),),
            "SourceCatalogImportReceipt": (("synthetic-receipt",),),
        }
        self.tables = {name: [] for name in ims._IMPORT_TABLES}
        self.calls = []
        self.executions = []
        self.fail_commit = False
        self.mutable_counts = {}
        self.target = ims.SqlTargetIdentity(
            server_name="synthetic.database.fabric.microsoft.us", database_name="SyntheticI2",
            target_ref=make_binding().target_ref, catalog_uid=make_binding().catalog_uid,
            catalog_version_uid=make_binding().catalog_version_uid,
            actor_ref="synthetic-operator",
            namespace_uid="52345678-1234-4234-8234-123456789abc",
        )
        prior_document = b'{"synthetic":"prior-document"}'
        prior_provenance = b'{"synthetic":"prior-provenance"}'
        prior_hash = hashlib.sha256(prior_document).hexdigest()
        provenance_hash = hashlib.sha256(prior_provenance).hexdigest()
        self.binding = replace(
            make_binding(), expected_head_hash=prior_hash,
            protected_source_catalog_hashes=tuple(
                (name, hashlib.sha256(canonical({
                    "table": name, "rows": [canonical(list(rows[0])).hex()],
                })).hexdigest())
                for name, rows in self.protected.items()
            ),
        )
        common = {
            "target_ref": self.binding.target_ref, "catalog_uid": self.binding.catalog_uid,
            "catalog_version_uid": self.binding.catalog_version_uid,
            "store_generation": self.binding.store_generation,
        }
        change_uid = "62345678-1234-4234-8234-123456789abc"
        self.tables["MetadataCatalogHead"].append({
            **common, "head_revision": 1, "document_hash": prior_hash,
            "provenance_hash": provenance_hash, "last_change_uid": change_uid,
            "last_audit_hash": "e" * 64,
        })
        self.tables["MetadataCatalogRevision"].append({
            **common, "revision": 1, "document_bytes": prior_document,
            "document_hash": prior_hash, "provenance_bytes": prior_provenance,
            "provenance_hash": provenance_hash, "change_uid": change_uid,
        })
        self.tables["MetadataCatalogChange"].append({
            **common, "change_uid": change_uid, "change_seq": 1,
            "audit_hash": "e" * 64, "outcome": "committed",
        })
        self.binding = replace(
            self.binding,
            preflight_inventory_hash=hashlib.sha256(canonical({
                "inventory": [list(item) for item in self.inventory],
                "counts": [[schema, table, self.count(schema, table)]
                           for schema, table in ims._COUNT_TABLES],
            })).hexdigest(),
        )

    def count(self, schema, table):
        if (schema, table) in self.mutable_counts:
            return self.mutable_counts[(schema, table)]
        if schema == "dbo":
            return dict(imp._EXPECTED_COUNTS)[table]
        if schema == "ontology_i2":
            return 0
        return len(self.tables[table])

    def begin(self, *, target, isolation, timeout_seconds):
        if target != self.target or isolation != "SERIALIZABLE":
            raise AssertionError("unexpected transaction target/isolation")
        return MemorySqlSession(self)

    def repository(self, authority):
        return ims.SqlTargetImportRepository(
            target=self.target, connection_factory=self,
            qualification=make_qualification(), authority=authority,
        )


class MemorySqlSession:
    def __init__(self, factory):
        self.factory = factory
        self.snapshot = copy.deepcopy(factory.tables)

    def fetch(self, sql, values=(), *, max_rows):
        f = self.factory
        f.calls.append((sql, values))
        if sql.startswith("SELECT DB_NAME()"):
            return ((f.target.database_name, f.target.server_name),)
        if "SYSUTCDATETIME()" in sql:
            return (("2026-12-21T12:34:56Z",),)
        if "FROM sys.tables" in sql:
            return f.inventory
        if sql.startswith("SELECT * FROM [dbo]"):
            return f.protected[re.search(r"\[dbo\]\.\[(\w+)\]", sql)[1]]
        if sql.startswith("SELECT COUNT_BIG(*)"):
            schema, table = re.search(r"FROM \[(\w+)\]\.\[(\w+)\]", sql).groups()
            return ((f.count(schema, table),),)
        table = re.search(r"FROM ontology_catalog_import\.(\w+)", sql)[1]
        rows = f.tables[table]
        if "JOIN ontology_catalog_import." in sql:
            head = f.tables["MetadataCatalogHead"][0]
            revision = next(row for row in f.tables["MetadataCatalogRevision"]
                            if row["revision"] == head["head_revision"])
            change = next(row for row in f.tables["MetadataCatalogChange"]
                          if row["change_uid"] == revision["change_uid"])
            aliases = {"h": head, "r": revision, "c": change}
            columns = sql.removeprefix("SELECT ").split(" FROM ", 1)[0].split(",")
            return (tuple(aliases[col.split(".")[0]][col.split(".")[1]]
                          for col in columns),)
        if "WHERE request_id=?" in sql:
            rows = [row for row in rows if row.get("request_id") == values[0]]
        elif table == "MetadataCatalogRevision":
            rows = [row for row in rows if row["revision"] == values[-1]]
        elif table == "UnknownImportFence":
            rows = [row for row in rows if row["target_ref"] == values[0]
                    and row["store_generation"] == values[1]]
        columns = sql.removeprefix("SELECT ").split(" FROM ", 1)[0].split(",")
        return tuple(tuple(row[col] for col in columns) for row in rows)

    def execute(self, sql, values=()):
        f = self.factory
        f.executions.append((sql, values))
        if sql.startswith("INSERT INTO ontology_catalog_import."):
            match = re.fullmatch(
                r"INSERT INTO ontology_catalog_import\.(\w+) \(([^)]+)\) VALUES \((.+)\)",
                sql,
            )
            if match is None:
                raise AssertionError("unsupported fake INSERT")
            table, columns, placeholders = match.groups()
            bound = iter(values)
            row = {
                column: next(bound) if token.strip() == "?" else token.strip().strip("'")
                for column, token in zip(columns.split(","), placeholders.split(","), strict=True)
            }
            f.tables[table].append(row)
        elif sql.startswith("UPDATE ontology_catalog_import.MetadataCatalogHead SET "):
            assignments = sql.split(" SET ", 1)[1].split(" WHERE ", 1)[0].split(",")
            f.tables["MetadataCatalogHead"][0].update({
                assignment.split("=")[0]: value
                for assignment, value in zip(assignments, values)
            })
        else:
            raise AssertionError("unexpected fake write")
        return 1

    def commit(self):
        self.factory.calls.append(("commit", ()))
        return not self.factory.fail_commit

    def rollback(self):
        self.factory.calls.append(("rollback", ()))
        self.factory.tables = self.snapshot

    def close(self):
        self.factory.calls.append(("close", ()))


def make_binding():
    counts = tuple(imp._EXPECTED_COUNTS)
    return imp.ExactTargetBinding(
        target_ref="12345678-1234-4234-8234-123456789abc",
        catalog_uid="22345678-1234-4234-8234-123456789abc",
        catalog_version_uid="32345678-1234-4234-8234-123456789abc",
        store_generation="42345678-1234-4234-8234-123456789abc",
        expected_head_revision=1,
        expected_head_hash="a" * 64,
        preflight_inventory_hash="b" * 64,
        protected_source_catalog_hashes=(
            ("SourceCatalogArtifact", "c" * 64),
            ("SourceCatalogImportReceipt", "d" * 64),
        ),
        table_counts=counts,
    )


def make_qualification():
    return imp.ImportQualification(
        government_source_profile=True, government_target_profile=True,
        source_obo=True, target_obo=True, source_odbc=True, target_odbc=True,
        exact_existing_target_binding=True,
        complete_preflight_and_protected_snapshots=True,
        additive_migration_qualified=True,
        transaction_boundary_qualified=True, recovery_qualified=True,
    )


def make_authority_qualification():
    return imp.AuthorityQualification(
        genesis_verified=True, provider_verified=True,
        current_policy_allows_import=True,
        prepare_ack_witness_abort_unknown_durable=True,
        independent_of_af2_closed_action_allowlist=True,
    )


def make_receipt(request_id, request_hash, document, binding):
    artifact = hashlib.sha256(document).hexdigest()
    receipt = {
        "contract": "source-catalog-import-receipt-1.0.0",
        "request_id": request_id,
        "request_hash": request_hash,
        "artifact_sha256": artifact,
        "target_ref": binding.target_ref,
        "catalog_uid": binding.catalog_uid,
        "catalog_version_uid": binding.catalog_version_uid,
        "store_generation": binding.store_generation,
        "prior_head_revision": binding.expected_head_revision,
        "resulting_head_revision": binding.expected_head_revision + 1,
        "prior_head_hash": binding.expected_head_hash,
        "resulting_head_hash": artifact,
        "prior_provenance_hash": "e" * 64,
        "resulting_provenance_hash": "f" * 64,
        "change_seq": binding.expected_head_revision + 1,
    }
    audit_payload = {
        "domain": "source-catalog-import-audit-v1",
        "request_id": request_id,
        "request_hash": request_hash,
        "artifact_sha256": artifact,
        "target_ref": binding.target_ref,
        "catalog_uid": binding.catalog_uid,
        "catalog_version_uid": binding.catalog_version_uid,
        "store_generation": binding.store_generation,
        "prior_head_revision": binding.expected_head_revision,
        "resulting_head_revision": binding.expected_head_revision + 1,
        "prior_head_hash": binding.expected_head_hash,
        "resulting_head_hash": artifact,
        "prior_provenance_hash": "e" * 64,
        "resulting_provenance_hash": "f" * 64,
        "change_seq": binding.expected_head_revision + 1,
    }
    receipt["audit_hash"] = hashlib.sha256(canonical(audit_payload)).hexdigest()
    receipt["result_hash"] = hashlib.sha256(
        b"source-catalog-import-result-v1" + canonical(receipt)
    ).hexdigest()
    return canonical(receipt)


class ReaderSession:
    def __init__(self, inject=None):
        self.inject = inject or {}
        self.queries = []

    def fetch(self, sql, values=(), *, max_rows):
        self.queries.append((sql, values, max_rows))
        if sql == imp._VISIBILITY_SQL:
            return ((1,),)
        if sql == imp._INVENTORY_SQL:
            mode = self.inject.get("inventory")
            if mode == "unreplicated":
                return tuple((name, "U") for name in TABLES[:-1])
            if mode == "system":
                return tuple((name, "U") for name in TABLES) + (("sysdiagrams", "S"),)
            object_type = self.inject.get("inventory_type", "U")
            return tuple((name, object_type) for name in TABLES)
        if sql == imp._COLUMNS_SQL:
            if self.inject.get("credential"):
                return (("Address", 1, "PasswordHash", "nvarchar", 0, 40, 10, 0, None),)
            rows = []
            for table in TABLES:
                rows.append((table, 1, "Id", "int", 0, 4, 10, 0, None))
            return tuple(rows)
        if sql == imp._KEYS_SQL:
            return (
                ("Address", 1, "PK_Address", 1, 1, "Id", 0, 0),
                ("Address", 2, "UQ_Address", 0, 1, "Id", 0, 0),
            )
        if sql == imp._EXCLUDED_KEYS_SQL:
            return ()
        if sql == imp._EXCLUDED_FOREIGN_KEYS_SQL:
            return ()
        if sql == imp._FOREIGN_KEYS_SQL:
            return (
                ("CustomerAddress", "FK_CustomerAddress_Address", 1, "AddressId",
                 "SalesLT", "Address", "PK_Address", 1, "Id", 0, 0),
            )
        raise AssertionError("unexpected fixed reader query")


class ReaderProvider:
    def __init__(self, inject=None):
        self.inject = inject
        self.opened = 0
        self.qualification_checked = False

    def verify_qualification(self, source_ref):
        self.qualification_checked = True
        if source_ref != "saleslt-mirror":
            return None
        return imp.SourceReadQualification(
            government_profile_verified=True, obo_identity_verified=True,
            odbc_driver_qualified=True, read_only_connection=True,
            source_scope_verified=True,
        )

    @contextmanager
    def open_readonly(self, source_ref):
        self.opened += 1
        session = ReaderSession(self.inject)
        yield session


class FakeAuthority:
    def __init__(self, qualified=True, ack=True, witness=True):
        self.qualified = qualified
        self.ack_result = ack
        self.witness_result = witness
        self.prepared = 0
        self.unknown_calls = 0

    def verify_qualification(self):
        return make_authority_qualification() if self.qualified else None

    def prepare(self, *, request_id, request_hash, intent):
        self.prepared += 1
        return "synthetic-ticket"

    def acknowledge(self, *, ticket, result_hash):
        return self.ack_result

    def witness(self, *, ticket, result_hash):
        return self.witness_result

    def abort(self, *, ticket, reason_code):
        return True

    def unknown(self, *, ticket, request_hash):
        self.unknown_calls += 1


class FakeTransaction:
    def __init__(self, receipt=None, commit=True, readback=True):
        self.receipt = receipt
        self.commit = commit
        self.readback = readback
        self.rollback_confirmed = False
        self.calls = []
        self.document = None
        self.result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            self.calls.append("commit")
        else:
            self.rollback_confirmed = True
            self.calls.append("rollback")
        return False

    def verify_target_identity(self, binding):
        self.calls.append("verify_target_identity")

    def verify_invariant_preflight(self, binding):
        self.calls.append("verify_invariant_preflight")

    def verify_mutable_baseline(self, binding):
        self.calls.append("verify_mutable_baseline")

    def lookup_receipt(self, request_id, request_hash):
        self.calls.append("lookup_receipt")
        return self.receipt

    def verify_expected_head(self, binding):
        self.calls.append("verify_expected_head")

    def compare_and_append(self, *, binding, document, request_id, request_hash):
        self.calls.append("compare_and_append")
        self.document = document
        self.result = make_receipt(request_id, request_hash, document, binding)
        return self.result

    def readback_exact(self, *, binding, request_id, request_hash):
        self.calls.append("readback_exact")
        receipt = self.receipt or self.result or make_receipt(
            request_id, request_hash, self.document, binding)
        return receipt if self.readback else b"tampered"


class FakeRepository:
    def __init__(self, tx=None):
        self.tx = tx or FakeTransaction()
        self.verify_calls = 0
        self.fence_calls = 0

    def verify_qualification(self, binding):
        self.verify_calls += 1
        return make_qualification()

    def transaction(self):
        return self.tx

    def fence_unknown(self, **kwargs):
        self.fence_calls += 1


class SourceCatalogImportE2ETests(unittest.TestCase):
    def setUp(self):
        self.external_io_guards = []
        for target in (
            "socket.create_connection", "socket.getaddrinfo",
            "socket.socket.connect", "socket.socket.connect_ex",
            "subprocess.Popen", "os.system",
        ):
            self.external_io_guards.append(self.enterContext(
                patch(target, side_effect=AssertionError("external I/O forbidden"))
            ))
        self.addCleanup(self._assert_no_external_io, self.external_io_guards)

    def _assert_no_external_io(self, guards):
        for guard in guards:
            guard.assert_not_called()

    def test_external_io_guard_detects_attempt_even_if_repository_catches_it(self):
        memory = MemorySqlFactory()

        class NetworkFactory:
            def begin(self, **kwargs):
                socket.create_connection(("127.0.0.1", 1))

        repository = ims.SqlTargetImportRepository(
            target=memory.target, connection_factory=NetworkFactory(),
            qualification=make_qualification(), authority=FakeAuthority(),
        )
        try:
            with self.assertRaises(ims.ImporterError) as rejected:
                with repository.transaction():
                    self.fail("transaction should not open")
            self.assertEqual(rejected.exception.code, "TARGET_CONNECT_FAILED")
            with self.assertRaises(AssertionError):
                self._assert_no_external_io(self.external_io_guards)
        finally:
            self.external_io_guards[0].reset_mock()

    def test_crafted_canonical_requests_rejected_at_commit_boundary(self):
        self._assert_crafted_requests_rejected("commit")

    def test_crafted_canonical_requests_rejected_at_sql_write_boundary(self):
        self._assert_crafted_requests_rejected("sql")

    def _assert_crafted_requests_rejected(self, boundary):
        baseline = json.loads(import_document(make_binding()))
        # Mutations are supplied inputs, not a second implementation of validation.
        cases = (
            ("missing_object", ("objects",), baseline["objects"][:-1],
             "IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID"),
            ("wrong_object_scope", ("objects", 0, "source_metadata", "schema_name"), "sys",
             "IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID"),
            ("unresolved_object", ("objects", 0, "source_metadata", "admission"), "unresolved",
             "IMPORT_DOCUMENT_SOURCE_SCOPE_INVALID"),
            ("unpinned_lineage", ("lineage", 0, "evidence", "notebook_sha256"), "0" * 64,
             "IMPORT_DOCUMENT_LINEAGE_INVALID"),
            ("missing_lineage", ("lineage",), baseline["lineage"][:-1],
             "IMPORT_DOCUMENT_LINEAGE_INVALID"),
            ("unpinned_provenance",
             ("provenance", "mapping_evidence", "notebooks", 0, "notebook_sha256"), "0" * 64,
             "IMPORT_DOCUMENT_PROVENANCE_INVALID"),
            ("incomplete_pk", ("objects", 0, "source_metadata", "primary_key_capture_state"),
             "unknown", "IMPORT_DOCUMENT_KEY_INVENTORY_INCOMPLETE"),
            ("incomplete_unique", ("objects", 0, "source_metadata", "unique_key_capture_state"),
             "not-captured", "IMPORT_DOCUMENT_KEY_INVENTORY_INCOMPLETE"),
            ("incomplete_fk", ("objects", 0, "source_metadata", "foreign_key_capture_state"),
             "unavailable", "IMPORT_DOCUMENT_FOREIGN_KEY_INVENTORY_INCOMPLETE"),
            ("empty_declared_key", ("objects", 0, "source_metadata", "primary_keys"),
             [intent_fixture.key_fact("pk-synthetic", [])], "IMPORT_DOCUMENT_KEY_INVALID"),
            ("missing_fk_contents", ("objects", 0, "source_metadata", "foreign_keys"),
             [{}], "IMPORT_DOCUMENT_FOREIGN_KEY_INVALID"),
            ("sensitive_hash", ("objects", 0, "source_metadata", "columns", 0, "name"),
             "pAsSwOrDhAsH", "IMPORT_DOCUMENT_COLUMNS_INVALID"),
            ("sensitive_salt", ("objects", 0, "source_metadata", "columns", 0, "name"),
             "PASSWORDSALT", "IMPORT_DOCUMENT_COLUMNS_INVALID"),
            ("sensitive_description", ("objects", 0, "description"), "PasswordHash",
             "IMPORT_DOCUMENT_SEMANTIC_MAPPING_INVALID"),
        )
        for name, path, replacement, expected in cases:
            with self.subTest(case=name, boundary=boundary):
                factory = MemorySqlFactory()
                binding = factory.binding
                payload = copy.deepcopy(baseline)
                payload["target_binding"] = binding.document()
                parent = payload
                for part in path[:-1]:
                    parent = parent[part]
                parent[path[-1]] = copy.deepcopy(replacement)
                document = canonical(payload)
                digest = request_digest(document, binding)
                self.assertEqual(document, canonical(json.loads(document)))
                authority = FakeAuthority()
                repository = factory.repository(authority)
                with self.assertRaises(imp.ImporterError) as rejected:
                    if boundary == "commit":
                        imp.commit_catalog_import(
                            request_id=REQUEST, request_hash=digest, document=document,
                            binding=binding, repository=repository, authority=authority,
                        )
                    else:
                        with repository.transaction() as tx:
                            tx.verify_target_identity(binding)
                            tx.verify_invariant_preflight(binding)
                            self.assertIsNone(tx.lookup_receipt(REQUEST, digest))
                            tx.verify_mutable_baseline(binding)
                            tx.verify_expected_head(binding)
                            tx.compare_and_append(
                                binding=binding, document=document,
                                request_id=REQUEST, request_hash=digest,
                            )
                self.assertEqual(rejected.exception.code,
                                 expected if boundary == "commit" else "IMPORT_DOCUMENT_INVALID")
                self.assertEqual(factory.executions, [], "rejection must precede all DML")
                self.assertEqual(authority.prepared, 0)
                if boundary == "commit":
                    self.assertEqual(factory.calls, [], "reject before target acquisition")
                else:
                    self.assertIn(("rollback", ()), factory.calls)

    def _committed_sql_import(self):
        factory = MemorySqlFactory()
        binding = factory.binding
        document = import_document(binding)
        digest = request_digest(document, binding)
        self.assertEqual(digest, imp.import_request_hash(
            request_id=REQUEST, document=document, binding=binding))
        authority = FakeAuthority()
        repository = factory.repository(authority)
        receipt = imp.commit_catalog_import(
            request_id=REQUEST, request_hash=digest, document=document,
            binding=binding, repository=repository, authority=authority,
        )
        self.assertEqual(receipt, factory.tables["CommitReceipt"][0]["receipt_bytes"])
        self.assertEqual(factory.tables["MetadataCatalogHead"][0]["head_revision"], 2)
        self.assertEqual(len(factory.executions), 5)
        self.assertTrue(any("COUNT_BIG" in sql for sql, _ in factory.calls))
        factory.calls.clear()
        factory.executions.clear()
        return factory, binding, document, digest, receipt

    def test_repository_committed_replay_skips_only_mutable_baseline_and_reads_exact_receipt(self):
        factory, binding, document, digest, receipt = self._committed_sql_import()
        self.assertEqual(factory.count("ontology_catalog_import", "CommitReceipt"), 1)
        self.assertEqual(factory.count("ontology_catalog_import", "MetadataCatalogRevision"), 2)
        # This is still the original binding/hash, not a rebased preflight.
        state = copy.deepcopy(factory.tables)
        mutable_schema, mutable_table = ims._COUNT_TABLES[0]
        factory.mutable_counts[(mutable_schema, mutable_table)] = (
            factory.count(mutable_schema, mutable_table) + 1000)
        authority = FakeAuthority()
        result = imp.commit_catalog_import(
            request_id=REQUEST, request_hash=digest, document=document,
            binding=binding, repository=factory.repository(authority), authority=authority,
        )
        self.assertEqual(result, receipt)
        self.assertEqual(factory.tables, state)
        self.assertEqual(factory.executions, [])
        queries = [sql for sql, _ in factory.calls]
        self.assertFalse(any("COUNT_BIG" in sql for sql in queries))
        self.assertTrue(any("FROM sys.tables" in sql for sql in queries))
        for table in ("SourceCatalogArtifact", "SourceCatalogImportReceipt"):
            self.assertIn(f"SELECT * FROM [dbo].[{table}]", queries)
        for table in ("CommitReceipt", "ArtifactRevision", "MetadataCatalogChange",
                      "MetadataCatalogRevision", "MetadataCatalogHead"):
            self.assertTrue(any(f"FROM ontology_catalog_import.{table}" in sql
                                for sql in queries), table)
        self.assertIn(("commit", ()), factory.calls)
        self.assertEqual(authority.unknown_calls, 0)

    def test_repository_replay_inventory_protected_and_receipt_failures_stay_closed(self):
        for case, expected in (
            ("inventory", "TARGET_INVENTORY_MISMATCH"),
            ("protected_bytes", "PROTECTED_TABLE_SNAPSHOT_MISMATCH"),
            ("missing_receipt", "TARGET_INVENTORY_MISMATCH"),
            ("invalid_receipt", "TARGET_INVENTORY_MISMATCH"),
            ("invalid_readback", "TARGET_INVENTORY_MISMATCH"),
            ("receipt_request_hash", "TARGET_INVENTORY_MISMATCH"),
            ("unknown_fence", "IMPORT_OUTCOME_FENCED"),
        ):
            with self.subTest(case=case):
                factory, binding, document, digest, _ = self._committed_sql_import()
                if case == "inventory":
                    factory.inventory = factory.inventory[:-1]
                elif case == "protected_bytes":
                    factory.protected["SourceCatalogArtifact"] = (("changed-same-row-count",),)
                elif case == "missing_receipt":
                    factory.tables["CommitReceipt"].clear()
                elif case == "invalid_receipt":
                    factory.tables["CommitReceipt"][0]["receipt_bytes"] = b"{}"
                elif case == "invalid_readback":
                    factory.tables["ArtifactRevision"][0]["artifact_bytes"] = b"tampered"
                elif case == "receipt_request_hash":
                    factory.tables["CommitReceipt"][0]["request_hash"] = "0" * 64
                else:
                    authority = FakeAuthority()
                    factory.repository(authority).fence_unknown(
                        binding=binding, request_id=REQUEST, request_hash=digest,
                        reason_code="IMPORT_COMMIT_OUTCOME_UNKNOWN",
                    )
                    factory.calls.clear()
                    factory.executions.clear()
                state = copy.deepcopy(factory.tables)
                authority = FakeAuthority()
                with self.assertRaises(imp.ImporterError) as rejected:
                    imp.commit_catalog_import(
                        request_id=REQUEST, request_hash=digest, document=document,
                        binding=binding, repository=factory.repository(authority),
                        authority=authority,
                    )
                self.assertEqual(rejected.exception.code, expected)
                self.assertEqual(factory.tables, state)
                self.assertEqual(factory.executions, [])
                self.assertIn(("rollback", ()), factory.calls)
                self.assertNotIn(("commit", ()), factory.calls)
                count_queries = [sql for sql, _ in factory.calls if "COUNT_BIG" in sql]
                self.assertEqual(bool(count_queries), case in {
                    "missing_receipt", "invalid_receipt", "invalid_readback", "receipt_request_hash",
                })

    def test_repository_replay_unknown_acknowledgement_persists_fence_without_reappend(self):
        factory, binding, document, digest, _ = self._committed_sql_import()
        authority = FakeAuthority(ack=False)
        with self.assertRaises(imp.ImporterError) as unknown:
            imp.commit_catalog_import(
                request_id=REQUEST, request_hash=digest, document=document,
                binding=binding, repository=factory.repository(authority), authority=authority,
            )
        self.assertEqual(unknown.exception.code, "IMPORT_COMMIT_OUTCOME_UNKNOWN")
        self.assertEqual(authority.unknown_calls, 1)
        self.assertEqual(len(factory.executions), 1)
        self.assertTrue(factory.executions[0][0].startswith(
            "INSERT INTO ontology_catalog_import.UnknownImportFence "))
        self.assertEqual(factory.tables["UnknownImportFence"][0]["request_hash"], digest)
        self.assertEqual(len(factory.tables["CommitReceipt"]), 1)
        self.assertEqual(len(factory.tables["MetadataCatalogRevision"]), 2)
        factory.calls.clear()
        factory.executions.clear()
        with self.assertRaises(imp.ImporterError) as fenced:
            authority = FakeAuthority()
            imp.commit_catalog_import(
                request_id=REQUEST, request_hash=digest, document=document,
                binding=binding, repository=factory.repository(authority), authority=authority,
            )
        self.assertEqual(fenced.exception.code, "IMPORT_OUTCOME_FENCED")
        self.assertEqual(factory.executions, [])

    def test_fixed_allowlist_reader_and_ordered_keys(self):
        provider = ReaderProvider()
        data = imp.capture_saleslt_metadata(
            provider=provider, capture_id="12345678-1234-4234-8234-123456789abc",
            captured_at="2026-12-21T12:34:56Z",
        )
        document = json.loads(data)
        self.assertEqual(provider.opened, 1)
        self.assertTrue(provider.qualification_checked)
        objects = {item["object_name"]: item for item in document["objects"]}
        self.assertEqual(set(objects), set(TABLES))
        address = objects["Address"]
        self.assertEqual(address["primary_keys"][0]["columns"], ["Id"])
        self.assertEqual(address["unique_keys"][0]["columns"], ["Id"])
        ca = objects["CustomerAddress"]
        fk = ca["foreign_keys"][0]
        self.assertEqual(fk["source_columns"], ["AddressId"])
        self.assertEqual(fk["target_columns"], ["Id"])
        self.assertEqual(fk["target_object_ref"], imp.object_ref(
            "saleslt-mirror", "SalesLT", "Address"))
        self.assertNotIn("PasswordHash", json.dumps(document))

    def test_reader_accepts_fixed_width_user_type_and_rejects_non_user_types(self):
        data = imp.capture_saleslt_metadata(
            provider=ReaderProvider({"inventory_type": "U "}),
            capture_id="12345678-1234-4234-8234-123456789abc",
            captured_at="2026-12-21T12:34:56Z",
        )
        document = json.loads(data)
        self.assertEqual(document["completeness"], "complete")
        self.assertEqual(
            {item["object_name"] for item in document["objects"]}, set(TABLES),
        )

        for object_type in ("V ", "S "):
            with self.subTest(object_type=object_type):
                with self.assertRaises(imp.ImporterError) as raised:
                    imp.capture_saleslt_metadata(
                        provider=ReaderProvider({"inventory_type": object_type}),
                        capture_id="12345678-1234-4234-8234-123456789abc",
                        captured_at="2026-12-21T12:34:56Z",
                    )
                self.assertEqual(
                    raised.exception.code, "SOURCE_CATALOG_SCOPE_MISMATCH",
                )

    def test_reader_filters_credentials_system_objects_and_unreplicated_scope(self):
        for inject, code in (
            ({"credential": True}, "SOURCE_CATALOG_SCOPE_MISMATCH"),
            ({"inventory": "system"}, "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
            ({"inventory": "unreplicated"}, "SOURCE_CATALOG_VISIBILITY_OR_OVERFLOW"),
        ):
            with self.subTest(inject=inject):
                with self.assertRaises(imp.ImporterError) as raised:
                    imp.capture_saleslt_metadata(
                        provider=ReaderProvider(inject),
                        capture_id="12345678-1234-4234-8234-123456789abc",
                        captured_at="2026-12-21T12:34:56Z",
                    )
                self.assertEqual(raised.exception.code, code)

    def test_exact_scope_lineage_unresolved_and_no_cross_source_edges(self):
        captures, mapping = intent_fixture.baseline_documents()
        prepared = imp.prepare_offline_evidence(captures, mapping)
        document = prepared.intent.document
        self.assertEqual(len(document["candidate_objects"]), 25)
        self.assertEqual(len(document["lineage"]), 14)
        for link in document["lineage"]:
            pair = (link["source_object_ref"], link["output_object_ref"])
            self.assertIn(pair, imp._EXPECTED_LINEAGE_PAIRS)
        supplier = next(item for item in document["candidate_objects"]
                         if item["object_name"] == "qm_silver_supplier")
        lifecycle = next(item for item in document["candidate_objects"]
                         if item["object_name"] == "qm_silver_part_lifecycle")
        self.assertEqual(supplier["admission"], "unresolved")
        self.assertEqual(lifecycle["admission"], "unresolved")
        self.assertEqual(
            {
                next(
                    item["source_ref"] for item in document["candidate_objects"]
                    if item["object_ref"] == link["source_object_ref"]
                )
                for link in document["lineage"]
            },
            {LAKE},
        )

    def test_builder_exact_scope_binding_and_supplied_counts_unverified(self):
        captures, mapping = intent_fixture.baseline_documents()
        intent = imp.prepare_offline_evidence(captures, mapping).intent
        bindings = make_binding()
        admitted = {
            item["object_ref"]: item for item in intent.document["candidate_objects"]
            if item["admission"] == "admitted"
        }
        mappings = []
        for ref in sorted(imp._IMPORTABLE_REFS):
            candidate = admitted[ref]
            mappings.append({
                "object_ref": ref,
                "catalog_definition_id": "definition_" + str(len(mappings)),
                "description": "Synthetic admitted object",
                "grain": "One synthetic source row",
                "source_mapping": {
                    "source_ref": candidate["source_ref"],
                    "schema_name": candidate["schema_name"],
                    "object_name": candidate["object_name"],
                    "columns": [
                        {"source_column": column["name"],
                         "target_property_id": "property_" + str(index)}
                        for index, column in enumerate(candidate["columns"])
                    ],
                },
            })
        semantic = canonical({"contract": "source-catalog-semantic-manifest-1.0.0",
                              "mappings": mappings})
        document, digest = imp.build_catalog_import_document(
            intent=intent, semantic_manifest_bytes=semantic,
            target_binding=bindings,
        )
        payload = json.loads(document)
        self.assertEqual(len(payload["objects"]), len(imp._IMPORTABLE_REFS))
        self.assertEqual(len(payload["lineage"]), 14)
        self.assertEqual(payload["target_binding"], bindings.document())
        self.assertEqual(len(digest), 64)
        manifest = json.loads(
            (ROOT / "ontology/migrations/0003_source_catalog_import.manifest.json").read_text())
        self.assertEqual(manifest["preflight"]["table_counts_status"], "UNVERIFIED")
        self.assertEqual(manifest["preflight"]["protected_byte_snapshot_status"], "UNVERIFIED")

    def test_target_and_authority_fail_before_target_connection(self):
        document = b'{"contract":"source-catalog-import-document-1.0.0"}'
        request = "12345678-1234-4234-8234-123456789abc"
        repo = FakeRepository()
        authority = FakeAuthority()
        with self.assertRaises(imp.ImporterError) as missing:
            imp.commit_catalog_import(
                request_id=request, request_hash="a" * 64, document=document,
                binding=None, repository=repo, authority=authority)
        self.assertEqual(missing.exception.code, "TARGET_BINDING_ABSENT")
        self.assertEqual(repo.verify_calls, 0)
        binding = make_binding()
        binding = imp.ExactTargetBinding(**{**binding.__dict__, "expected_head_revision": 0})
        with self.assertRaises(imp.ImporterError) as head:
            imp.commit_catalog_import(
                request_id=request, request_hash="a" * 64, document=document,
                binding=binding, repository=repo, authority=authority)
        self.assertEqual(head.exception.code, "TARGET_HEAD_UNVERIFIED")
        self.assertEqual(repo.verify_calls, 0)

        closed = FakeAuthority(qualified=False)
        binding = make_binding()
        closed_document = import_document(binding)
        closed_hash = imp.import_request_hash(
            request_id=request, document=closed_document, binding=binding)
        with self.assertRaises(imp.ImporterError) as closed_error:
            imp.commit_catalog_import(
                request_id=request, request_hash=closed_hash, document=closed_document,
                binding=binding, repository=repo, authority=closed)
        self.assertEqual(closed_error.exception.code, "AUTHORITY_ONTOLOGY_ACTIONS_CLOSED")
        self.assertEqual(repo.verify_calls, 0)

    def test_commit_readback_idempotency_and_unknown_fencing(self):
        binding = make_binding()
        captures, mapping = intent_fixture.baseline_documents()
        intent = imp.prepare_offline_evidence(captures, mapping).intent
        admitted = {item["object_ref"]: item for item in intent.document["candidate_objects"]
                    if item["admission"] == "admitted"}
        mappings = []
        for ref in sorted(imp._IMPORTABLE_REFS):
            candidate = admitted[ref]
            mappings.append({
                "object_ref": ref, "catalog_definition_id": "definition_" + str(len(mappings)),
                "description": "Synthetic admitted object", "grain": "Synthetic grain",
                "source_mapping": {
                    "source_ref": candidate["source_ref"], "schema_name": candidate["schema_name"],
                    "object_name": candidate["object_name"],
                    "columns": [{"source_column": col["name"],
                                 "target_property_id": "property_" + str(i)}
                                for i, col in enumerate(candidate["columns"])],
                },
            })
        document, _ = imp.build_catalog_import_document(
            intent=intent,
            semantic_manifest_bytes=canonical(
                {"contract": "source-catalog-semantic-manifest-1.0.0", "mappings": mappings}),
            target_binding=binding,
        )
        request = "12345678-1234-4234-8234-123456789abc"
        request_hash = imp.import_request_hash(
            request_id=request, document=document, binding=binding)

        tx = FakeTransaction()
        repo = FakeRepository(tx)
        authority = FakeAuthority()
        result = imp.commit_catalog_import(
            request_id=request, request_hash=request_hash, document=document,
            binding=binding, repository=repo, authority=authority)
        self.assertTrue(tx.calls.count("compare_and_append") == 1)
        self.assertIn("readback_exact", tx.calls)
        self.assertIn("commit", tx.calls)

        existing = make_receipt(request, request_hash, document, binding)
        idempotent_tx = FakeTransaction(receipt=existing)
        idempotent = imp.commit_catalog_import(
            request_id=request, request_hash=request_hash, document=document,
            binding=binding, repository=FakeRepository(idempotent_tx),
            authority=FakeAuthority())
        self.assertEqual(idempotent, existing)
        self.assertNotIn("compare_and_append", idempotent_tx.calls)
        self.assertIn("readback_exact", idempotent_tx.calls)

        unknown_authority = FakeAuthority(ack=False)
        unknown_tx = FakeTransaction()
        unknown_repo = FakeRepository(unknown_tx)
        with self.assertRaises(imp.ImporterError) as unknown:
            imp.commit_catalog_import(
                request_id=request, request_hash=request_hash, document=document,
                binding=binding, repository=unknown_repo, authority=unknown_authority)
        self.assertEqual(unknown.exception.code, "IMPORT_COMMIT_OUTCOME_UNKNOWN")
        self.assertEqual(unknown_authority.unknown_calls, 1)
        self.assertEqual(unknown_repo.fence_calls, 1)
        self.assertEqual(unknown_tx.calls.count("compare_and_append"), 1)

    def test_exact_migration_artifact_batches_and_malformed_sql_rejection(self):
        ims = importlib.import_module("source_catalog_import_sql")
        sql = (ROOT / "ontology/migrations/0003_source_catalog_import.sql").read_bytes()

        batches = ims._migration_batches(sql)
        self.assertEqual(len(batches), 2)
        self.assertTrue(all(batch.strip() for batch in batches))
        self.assertIn(b"CREATE SCHEMA ontology_catalog_import", batches[0])
        self.assertNotIn(b"CREATE TABLE", batches[0])
        self.assertNotIn(b"CREATE SCHEMA", batches[1])
        for table in (
            b"MetadataCatalogChange", b"MetadataCatalogRevision",
            b"ArtifactRevision", b"MetadataCatalogHead",
            b"CommitReceipt", b"UnknownImportFence",
        ):
            with self.subTest(table=table):
                self.assertIn(b"CREATE TABLE ontology_catalog_import." + table, batches[1])

        malformed = {
            "malformed_sql": sql.replace(
                b"CREATE SCHEMA ontology_catalog_import",
                b"CRETE SCHEMA ontology_catalog_import", 1),
            "extra_batch": sql + b"\nGO\nSELECT 1;\nGO\n",
            "empty_batch": sql.replace(b"\nGO\n", b"\nGO\nGO\n", 1),
        }
        for case, changed in malformed.items():
            with self.subTest(case=case):
                with self.assertRaises(imp.ImporterError):
                    ims._migration_batches(changed)

    def test_migration_checksum_gate_capability_and_ddl_dml_separation(self):
        ims = importlib.import_module("source_catalog_import_sql")
        directory = ROOT / "ontology/migrations"
        sql = (directory / "0003_source_catalog_import.sql").read_bytes()
        manifest = (directory / "0003_source_catalog_import.manifest.json").read_bytes()
        assessment = imp.check_import_migration_artifact(
            sql_bytes=sql, manifest_bytes=manifest)
        self.assertFalse(assessment.execution_permitted)
        self.assertEqual(assessment.artifact_sha256,
                         hashlib.sha256(sql).hexdigest())
        for changed in (sql + b"\n", sql.replace(b"CREATE TABLE", b"DROP TABLE", 1)):
            with self.assertRaises(imp.ImporterError):
                imp.check_import_migration_artifact(
                    sql_bytes=changed, manifest_bytes=manifest)

        statements = "\n".join(line for line in sql.decode("utf-8").splitlines()
                               if not line.lstrip().startswith("--"))
        self.assertNotRegex(statements.upper(), r"\b(?:INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|GRANT|EXECUTE)\b")
        self.assertNotIn("dbo.SourceCatalogArtifact", statements)
        self.assertNotIn("dbo.SourceCatalogImportReceipt", statements)

        target = ims.SqlTargetIdentity(
            server_name="synthetic.database.fabric.microsoft.us",
            database_name="SyntheticI2",
            target_ref="12345678-1234-4234-8234-123456789abc",
            catalog_uid="22345678-1234-4234-8234-123456789abc",
            catalog_version_uid="32345678-1234-4234-8234-123456789abc",
            actor_ref="synthetic-operator",
            namespace_uid="52345678-1234-4234-8234-123456789abc",
        )

        class NoConnectionFactory:
            def __init__(self):
                self.calls = 0

            def begin(self, **kwargs):
                self.calls += 1
                raise AssertionError("connection must not begin")

        class DeniedCapability:
            def verify(self, *, migration_id, target):
                return False

            def prepare(self, **kwargs):
                raise AssertionError("prepare must not occur")

        factory = NoConnectionFactory()
        runner = ims.SqlImportMigrationRunner(
            target=target, connection_factory=factory,
            operator_capability=DeniedCapability(),
        )
        with self.assertRaises(imp.ImporterError) as denied:
            runner.run(
                binding=make_binding(), sql_bytes=sql, manifest_bytes=manifest,
                allow_operator_migration=True,
            )
        self.assertEqual(denied.exception.code, "IMPORT_MIGRATION_DISABLED")
        self.assertEqual(factory.calls, 0)

    def test_manifest_denies_ddl_even_with_explicit_opt_in_and_capable_operator(self):
        directory = ROOT / "ontology/migrations"
        sql = (directory / "0003_source_catalog_import.sql").read_bytes()
        manifest = (directory / "0003_source_catalog_import.manifest.json").read_bytes()
        self.assertIs(json.loads(manifest)["execution_permitted"], False)
        target = MemorySqlFactory().target
        session = Mock()
        factory = Mock()
        factory.begin.return_value = session
        operator = Mock(spec=["verify", "prepare", "complete", "aborted", "unknown"])
        operator.verify.return_value = True
        runner = ims.SqlImportMigrationRunner(
            target=target, connection_factory=factory, operator_capability=operator,
        )

        with patch.object(ims, "check_import_migration_artifact",
                          wraps=ims.check_import_migration_artifact) as check:
            with self.assertRaises(imp.ImporterError) as denied:
                runner.run(binding=make_binding(), sql_bytes=sql, manifest_bytes=manifest,
                           allow_operator_migration=True)

        self.assertEqual(denied.exception.code, "IMPORT_MIGRATION_DISABLED")
        check.assert_called_once_with(sql_bytes=sql, manifest_bytes=manifest)
        self.assertEqual(operator.mock_calls, [])
        factory.begin.assert_not_called()
        session.execute.assert_not_called()
        self.assertEqual(runner.state, ims.MigrationState.READY)

    def test_migration_default_off_even_with_capable_operator(self):
        directory = ROOT / "ontology/migrations"
        sql = (directory / "0003_source_catalog_import.sql").read_bytes()
        manifest = (directory / "0003_source_catalog_import.manifest.json").read_bytes()
        factory = Mock()
        operator = Mock(spec=["verify", "prepare", "complete", "aborted", "unknown"])
        operator.verify.return_value = True
        runner = ims.SqlImportMigrationRunner(
            target=MemorySqlFactory().target, connection_factory=factory,
            operator_capability=operator,
        )
        with patch.object(ims, "check_import_migration_artifact",
                          wraps=ims.check_import_migration_artifact) as check:
            with self.assertRaises(imp.ImporterError) as denied:
                runner.run(binding=make_binding(), sql_bytes=sql, manifest_bytes=manifest)
        self.assertEqual(denied.exception.code, "IMPORT_MIGRATION_DISABLED")
        check.assert_not_called()
        self.assertEqual(operator.mock_calls, [])
        factory.begin.assert_not_called()
        self.assertEqual(runner.state, ims.MigrationState.READY)


if __name__ == "__main__":
    unittest.main()
