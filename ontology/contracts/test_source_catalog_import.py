"""Source-derived definitions and atomic two-table storage, with no live SQL."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ontology"))
sys.path.insert(0, str(ROOT / "foundry/tools"))

from source_catalog_contract import (
    SourceCatalogError, canonical_json_bytes, match_source_pin, validate_source_artifact,
)
from source_catalog_import import (
    OperatorApproval, SourceCatalogBuildConfig, build_source_artifact,
    import_source_artifact, read_source_artifact, read_source_import_receipt,
)
from local_catalog import LocalCatalog
from test_source_catalog_contract import mock_pin, source_artifact_document
from test_source_dependencies import observation


REQUEST = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
REPLAY_REQUEST = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
CAPTURE_DIRECTORY = os.environ.get("QUARTERMASTER_TEST_SOURCE_CAPTURES")


class TargetStore:
    """Two retained row sets + per-session staged copy; no expected-answer SELECTs.

    Only the new importer's exact bounded SELECT/INSERT vocabulary is modeled.
    This proves Python transaction use, NOT SQL locking/isolation or DDL validity.
    """
    def __init__(self):
        self.tables = {"SourceCatalogArtifact": [], "SourceCatalogImportReceipt": []}
        self.sessions = []
        self.fail_receipt = False
        self.commit_unknown = False
        self.persist_unknown = False

    def begin(self, *, isolation, timeout_seconds):
        assert (isolation, timeout_seconds) == ("SERIALIZABLE", 15)
        session = TargetSession(self)
        self.sessions.append(session)
        return session


class TargetSession:
    def __init__(self, store):
        self.store = store
        self.staged = deepcopy(store.tables)
        self.inserts = []
        self.commits = 0
        self.closed = False

    def fetch(self, sql, parameters, *, max_rows, max_bytes):
        assert sql.startswith("SELECT ") and "WITH (UPDLOCK,HOLDLOCK)" in sql
        assert max_rows == 2 and max_bytes in (4096, 65536)
        table = "SourceCatalogImportReceipt" if "ontology_i2.SourceCatalogImportReceipt " in sql else "SourceCatalogArtifact"
        assert f"FROM ontology_i2.{table} " in sql
        if table == "SourceCatalogArtifact":
            assert "WHERE artifact_id=? AND artifact_version=?" in sql
            rows = [row for row in self.staged[table] if row[:2] == parameters]
        elif "WHERE request_id=?" in sql:
            rows = [row for row in self.staged[table] if (row[0],) == parameters]
        else:
            assert "WHERE artifact_sha256=?" in sql
            rows = [row for row in self.staged[table] if (row[3],) == parameters]
        return tuple(rows[:max_rows])

    def execute(self, sql, parameters):
        assert sql.startswith("INSERT INTO ontology_i2.")
        table = sql.split("ontology_i2.", 1)[1].split()[0]
        assert table in self.staged
        if table == "SourceCatalogImportReceipt" and self.store.fail_receipt:
            raise RuntimeError("mock receipt transport failure")
        self.staged[table].append(tuple(parameters))
        self.inserts.append(table)
        return 1

    def commit(self):
        self.commits += 1
        if not self.store.commit_unknown or self.store.persist_unknown:
            self.store.tables = deepcopy(self.staged)
        return None if self.store.commit_unknown else True

    def rollback(self):
        self.staged = deepcopy(self.store.tables)

    def close(self):
        self.closed = True


class SourceCatalogImportTests(unittest.TestCase):
    def setUp(self):
        self.artifact = validate_source_artifact(json.dumps(source_artifact_document()).encode())
        self.approval = OperatorApproval("mock-approval-reference", self.artifact.artifact_sha256)
        self.store = TargetStore()

    def do_import(self, artifact=None, request=REQUEST):
        return import_source_artifact(
            artifact or self.artifact, request_id=request,
            operator_approval=self.approval, target_store=self.store,
        )

    @unittest.skipUnless(
        CAPTURE_DIRECTORY is not None,
        "Local capture replay requires explicit QUARTERMASTER_TEST_SOURCE_CAPTURES; "
        "portable core tests use the checked-in source-derived fixture.",
    )
    def test_exact_capture_builder_derives_definitions_and_rejects_replaced_capture_bytes(self):
        captures = observation()["captures"]
        actual = {}
        for kind, retained in captures.items():
            path = Path(CAPTURE_DIRECTORY) / retained["filename"]
            self.assertTrue(path.is_file(), f"Required supplied {kind} capture unavailable; do not generate a replacement.")
            actual[kind] = path.read_bytes()
            self.assertEqual(hashlib.sha256(actual[kind]).hexdigest(), retained["sha256"])
        config = SourceCatalogBuildConfig(
            artifact_id="mock-source-artifact", artifact_version="1.0.0",
            catalog_id="mock-source-catalog", catalog_version="1.0.0", source_id="mock-source",
            source_registry_id="mock-source-registry", source_registry_revision=1,
            owner_ref="mock-owner", metadata_policy_ref="mock-policy",
            name="Mock metadata label for source-derived definitions",
            description="Source-derived direct dependency projection.",
            source_description="Mock source description.", change_summary="Mock import configuration.",
        )
        built = build_source_artifact(
            actual["metadata"], actual["inspection"], actual["raw"], config=config,
        )
        document = built.to_dict()
        independent_bytes = json.dumps(
            document, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode()
        self.assertEqual(built.canonical_bytes, independent_bytes)
        self.assertEqual(built.artifact_sha256, hashlib.sha256(independent_bytes).hexdigest())
        self.assertEqual(document["catalog"]["governance"]["status"], "draft")
        bindings = [
            item["binding"] for item in
            document["catalog"]["entity_types"] + document["catalog"]["relationship_types"]
        ]
        observed_columns = {item["column_name"] for item in observation()["metadata"]["columns"]}
        for binding in bindings:
            self.assertEqual(binding["object_name"], observation()["metadata"]["objects"][0]["object_name"])
            self.assertLessEqual(set(binding["property_columns"].values()), observed_columns)
        for cells in observation()["raw_rows"]:
            for name in ("SupplierId", "ProgramId", "PartNumber", "BOMId"):
                self.assertNotIn(cells[name]["value"].encode(), built.canonical_bytes)
        # Same contents reserialized are not the exact hash-approved capture.
        with self.assertRaises(SourceCatalogError) as failure:
            build_source_artifact(
                actual["metadata"] + b"\n", actual["inspection"], actual["raw"], config=config,
            )
        self.assertEqual(failure.exception.code, "capture_mismatch")

    def test_artifact_canonical_hash_pin_and_required_source_mappings_are_checked(self):
        document = source_artifact_document()
        reverse = dict(reversed(list(document.items())))
        self.assertEqual(
            validate_source_artifact(json.dumps(reverse, indent=2).encode()), self.artifact,
        )
        pin = replace(mock_pin(), artifact_sha256=self.artifact.artifact_sha256)
        match_source_pin(self.artifact, pin)
        with self.assertRaises(SourceCatalogError):
            match_source_pin(self.artifact, mock_pin())
        missing = deepcopy(document)
        del missing["catalog"]["entity_types"][0]["binding"]["property_columns"]["supplier-id"]
        with self.assertRaises(SourceCatalogError):
            validate_source_artifact(json.dumps(missing).encode())
        # Source-derived operator admission must not bypass the existing published reader.
        with self.assertRaises(ValueError):
            LocalCatalog.from_published_document(self.artifact.catalog)
        missing = deepcopy(document)
        del missing["provenance"]["source_registry_revision"]
        with self.assertRaises(SourceCatalogError):
            validate_source_artifact(json.dumps(missing).encode())

    def test_atomic_exact_bytes_idempotent_request_and_content_replay_without_rewrite(self):
        original = self.do_import()
        state = deepcopy(self.store.tables)
        self.assertEqual(state["SourceCatalogArtifact"], [(
            self.artifact.artifact_id, self.artifact.artifact_version,
            self.artifact.artifact_sha256, self.artifact.canonical_bytes,
        )])
        receipt_row = state["SourceCatalogImportReceipt"][0]
        self.assertEqual(json.loads(receipt_row[6]), original.to_dict())
        self.assertEqual(receipt_row[:4], (
            REQUEST, self.artifact.artifact_id, self.artifact.artifact_version,
            self.artifact.artifact_sha256,
        ))
        self.assertEqual(self.do_import().canonical_bytes, original.canonical_bytes)
        self.assertEqual(self.do_import(request=REPLAY_REQUEST).canonical_bytes, original.canonical_bytes)
        self.assertEqual(self.store.tables, state)
        self.assertEqual([session.commits for session in self.store.sessions], [1, 0, 0])
        self.assertTrue(all(session.closed for session in self.store.sessions))
        self.assertEqual(read_source_artifact(
            artifact_id=self.artifact.artifact_id, artifact_version=self.artifact.artifact_version,
            artifact_sha256=self.artifact.artifact_sha256, target_store=self.store,
        ), self.artifact)

    def test_receipt_failure_is_atomic_and_unknown_commit_never_retries_or_claims_rollback(self):
        self.store.fail_receipt = True
        with self.assertRaises(SourceCatalogError) as failure:
            self.do_import()
        self.assertEqual(failure.exception.code, "storage_unavailable")
        self.assertEqual(self.store.tables, {"SourceCatalogArtifact": [], "SourceCatalogImportReceipt": []})
        self.assertEqual(self.store.sessions[0].inserts, ["SourceCatalogArtifact"])
        self.assertEqual(self.store.sessions[0].commits, 0)
        for persisted in (False, True):
            with self.subTest(persisted=persisted):
                self.store = TargetStore()
                self.store.commit_unknown = True
                self.store.persist_unknown = persisted
                with self.assertRaises(SourceCatalogError) as failure:
                    self.do_import()
                self.assertEqual(failure.exception.code, "commit_outcome_unknown")
                self.assertEqual(len(self.store.sessions), 1)
                self.assertEqual(self.store.sessions[0].commits, 1)
                self.assertTrue(self.store.sessions[0].closed)
                self.assertEqual(len(self.store.tables["SourceCatalogArtifact"]), int(persisted))
                self.assertEqual(len(self.store.tables["SourceCatalogImportReceipt"]), int(persisted))
                # Separate explicit read, never an automatic replacement mutation.
                receipt = read_source_import_receipt(target_store=self.store, request_id=REQUEST)
                self.assertEqual(receipt is not None, persisted)
                self.assertEqual(sum(session.commits for session in self.store.sessions), 1)

    def test_same_identity_changed_mock_metadata_conflicts_without_overwriting_retained_bytes(self):
        self.do_import()
        before = deepcopy(self.store.tables)
        document = self.artifact.to_dict()
        document["catalog"]["name"] += " changed mock label"
        changed = validate_source_artifact(json.dumps(document).encode())
        self.approval = OperatorApproval("mock-approval-reference", changed.artifact_sha256)
        for request in (REQUEST, REPLAY_REQUEST):
            with self.subTest(request=request), self.assertRaises(SourceCatalogError) as failure:
                self.do_import(changed, request=request)
            self.assertEqual(failure.exception.code, "import_conflict")
        self.assertEqual(self.store.tables, before)
        self.assertTrue(all(session.closed for session in self.store.sessions))
        self.assertEqual(sum(session.commits for session in self.store.sessions), 1)
        # A request ID binds its actual operator reference as well as artifact bytes.
        self.approval = OperatorApproval("mock-different-approval-reference", self.artifact.artifact_sha256)
        with self.assertRaises(SourceCatalogError) as failure:
            self.do_import()
        self.assertEqual(failure.exception.code, "import_conflict")
        self.assertEqual(self.store.tables, before)

    def test_additive_migration_has_only_two_new_tables_and_separate_trigger_batches(self):
        sql = (ROOT / "ontology/migrations/0005_source_catalog.sql").read_text(encoding="utf-8")
        uncommented = re.sub(r"--[^\n]*", "", sql)
        self.assertEqual(set(re.findall(
            r"CREATE\s+TABLE\s+ontology_i2\.\[?(\w+)\]?", uncommented, re.I,
        )), {"SourceCatalogArtifact", "SourceCatalogImportReceipt"})
        self.assertNotRegex(uncommented.upper(), r"\b(?:ALTER|DROP|TRUNCATE|MERGE)\b")
        batches = re.split(r"(?im)^\s*GO\s*$", uncommented)
        triggers = [batch.strip() for batch in batches if re.search(r"\bCREATE\s+TRIGGER\b", batch, re.I)]
        self.assertEqual(len(triggers), 2)
        for batch in triggers:
            self.assertRegex(batch.upper(), r"^CREATE\s+TRIGGER\b")
            self.assertEqual(len(re.findall(r"\bCREATE\s+TRIGGER\b", batch, re.I)), 1)
            self.assertIn("AFTER UPDATE, DELETE", batch.upper())


if __name__ == "__main__":
    unittest.main()
