"""Independent §19.9 oracles. Synthetic data only; no native/live access."""

import hashlib
import importlib
import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[2]
STAMP = "2026-12-17T17:00:00.000000Z"
WORKFLOW = "10000000-0000-4000-8000-000000000001"
OID = "20000000-0000-4000-8000-000000000002"
ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
CAVEATS = [
    "synthetic-current-contents-publication-only", "one-synthetic-group-only",
    "instances-historical-proof-missing", "historical-terminal-absent",
    "historical-session-closure-unproven", "historical-import-not-certified",
    "population-write-hold-remains", "no-hosted-activation", "no-source-history",
    "not-gold-readiness", "no-schedule-impact",
]
OLD_COLUMNS = {
    "DemoExtension": (
        "extension_id", "migration_sha256", "manifest_sha256", "base_schema_sha256",
        "run_id", "installed_at_utc", "operator_reference"),
    "DemoImportReceipt": (
        "import_id", "extension_id", "checkpoint", "run_id", "manifest_bytes",
        "manifest_sha256", "payload_sha256", "catalog_sha256", "row_count",
        "recorded_at_utc", "operator_reference"),
    "DemoCatalog": (
        "catalog_id", "catalog_version", "import_id", "status", "raw_bytes", "raw_sha256",
        "canonical_bytes", "canonical_sha256", "schema_sha256", "validator_sha256"),
    "DemoRecord": (
        "catalog_id", "catalog_version", "record_id", "import_id", "record_kind",
        "definition_id", "evidence_kind", "source_id", "as_of_date", "key_bytes",
        "key_sha256", "record_bytes", "record_sha256"),
}
NEW_COLUMNS = {
    "DemoPublicationExtension": (
        "singleton", "extension_id", "workflow_id", "install_run_id", "installed_at_utc",
        "migration_sha256", "manifest_sha256", "policy_sha256", "target_evidence_sha256",
        "historical_ledger_sha256", "baseline_sha256"),
    "DemoPublicationEvent": (
        "event_sequence", "event_id", "singleton", "run_id", "event_kind",
        "candidate_sha256", "previous_event_sha256", "event_bytes", "event_sha256"),
    "DemoPublishedCatalog": (
        "catalog_id", "catalog_version", "release_id", "singleton", "candidate_sha256",
        "original_raw_sha256", "original_canonical_sha256", "record_snapshot_bytes",
        "record_snapshot_sha256", "catalog_bytes", "catalog_bytes_sha256",
        "manifest_bytes", "manifest_sha256", "validation_event_id", "review_event_id",
        "publication_event_id"),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def digest(value):
    return sha(canonical(value))


def documents():
    """Literal baseline facts; never call a production row/document generator."""
    keys = [
        [["supplier-id", "string", "DEMO-SUP-001"]],
        [["part-number", "string", "DEMO-PART-001"]],
        [["program-id", "string", "DEMO-PROG-001"]],
        [["source.supplier-id", "string", "DEMO-SUP-001"],
         ["target.part-number", "string", "DEMO-PART-001"]],
        [["source.program-id", "string", "DEMO-PROG-001"],
         ["target.part-number", "string", "DEMO-PART-001"]],
        [["object-schema", "string", "dbo"],
         ["object-name", "string", "qm_gold_exposure_evidence"],
         ["bom-id", "string", "DEMO-BOM-001"]],
    ]
    payloads = [
        {"supplier-id": "DEMO-SUP-001"},
        {"part-number": "DEMO-PART-001", "sole-source": True},
        {"program-id": "DEMO-PROG-001"}, {},
        {"bom-id": "DEMO-BOM-001", "bom-quantity": 2},
        {"supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001",
         "program-id": "DEMO-PROG-001", "sole-source": True, "bom-id": "DEMO-BOM-001",
         "bom-quantity": 2, "as-of-date": "2026-12-01",
         "dataset-version": "quartermaster-starter-v1",
         "calculation-version": "direct-dependency-v1", "is-synthetic": True,
         "schedule-impact-calculated": False, "object-schema": "dbo",
         "object-name": "qm_gold_exposure_evidence"},
    ]
    result = []
    for index, role in enumerate(ROLES):
        row = {
            "mode": "i2-draft-demo", "is_synthetic": True, "record_id": role,
            "kind": "entity" if index < 3 else "relationship" if index < 5 else "evidence",
            "definition_id": role if index < 5 else None,
            "evidence_kind": "direct-dependency" if index == 5 else None,
            "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
            "key": keys[index], "payload": payloads[index], "endpoints": [], "input_links": [],
        }
        if index in (3, 4):
            row["endpoints"] = [
                {"direction": "source", "record_id": "supplier" if index == 3 else "program"},
                {"direction": "target", "record_id": "part"},
            ]
        if index == 5:
            row["input_links"] = [{"role": r, "record_id": r} for r in ROLES[:5]]
        result.append(row)
    return result


def record_rows():
    return sorted([{
        "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0",
        "record_id": d["record_id"], "import_id": "30000000-0000-4000-8000-000000000003",
        "record_kind": d["kind"], "definition_id": d["definition_id"],
        "evidence_kind": d["evidence_kind"], "source_id": d["source_id"],
        "as_of_date": d["as_of_date"], "key_bytes": canonical(d["key"]).hex(),
        "key_sha256": digest(d["key"]), "record_bytes": canonical(d).hex(),
        "record_sha256": digest(d),
    } for d in documents()], key=lambda row: row["record_id"])


class OfflineCase(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("live access forbidden")))


class PublicationArtifactTests(OfflineCase):
    def test_reader_v2_manifest_preserves_every_non_source_member_and_exact_source_delta(self):
        original_path = "ontology/migrations/0004_i2_demo_publication.manifest.json"
        reader_path = "ontology/migrations/0004_i2_demo_publication_reader_v2.manifest.json"
        original_raw = (ROOT / original_path).read_bytes()
        original = json.loads(original_raw)
        reader = json.loads((ROOT / reader_path).read_bytes())
        self.assertEqual(
            sha(original_raw),
            "c52a42241a8a026e8e7f98e6f864edc5bbe76be4b799c89f6753b158669f7eec",
        )
        self.assertEqual(set(reader), set(original))
        self.assertEqual(
            {key: value for key, value in reader.items() if key != "source_hashes"},
            {key: value for key, value in original.items() if key != "source_hashes"},
        )
        self.assertEqual(set(reader["source_hashes"]), set(original["source_hashes"]))
        changed = {
            path for path in original["source_hashes"]
            if original["source_hashes"][path] != reader["source_hashes"][path]
        }
        self.assertIn("ontology/adapters/demo_publication_odbc.py", changed)
        self.assertLessEqual(changed, {
            "ontology/demo_publication.py", "ontology/demo_publication_custody.py",
            "ontology/operator_demo_publication.py", "ontology/adapters/demo_publication_odbc.py",
        })
        self.assertEqual(
            {path: sha((ROOT / path).read_bytes()) for path in reader["source_hashes"]},
            reader["source_hashes"],
        )
        self.assertEqual(
            sha((ROOT / "ontology/migrations/0004_i2_demo_publication.sql").read_bytes()),
            "5f122d754da297760aea75586714cfea4f4a0046bde101ba986abc2cc303863c",
        )
        self.assertEqual(
            digest(reader["registry"]),
            "84f54c3236c7cecacf7a929df83b61130e8051f1a6d6bf9bc3e17e19fcdeb02a",
        )

    def test_seven_slices_cover_raw_sql_and_exact_append_only_objects(self):
        sql_path = ROOT / "ontology/migrations/0004_i2_demo_publication.sql"
        manifest_path = sql_path.with_suffix(".manifest.json")
        raw = sql_path.read_bytes()
        manifest = json.loads(manifest_path.read_bytes())
        self.assertEqual(manifest["sql_sha256"], sha(raw))
        end = 0
        tables = ("DemoPublicationExtension", "DemoPublicationEvent", "DemoPublishedCatalog")
        statements = manifest["submissions"]
        self.assertEqual(len(statements), 7)
        for ordinal, item in enumerate(statements, 1):
            with self.subTest(ordinal=ordinal):
                self.assertEqual(item["ordinal"], ordinal)
                self.assertEqual(item["byte_offset"], end)
                chunk = raw[end:end + item["byte_length"]]
                self.assertTrue(chunk)
                self.assertEqual(sha(chunk), item["sha256"])
                end += len(chunk)
                text = chunk.decode("ascii").strip()
                if ordinal < 4:
                    self.assertRegex(text, rf"^CREATE TABLE ontology_i2\.\[?{tables[ordinal - 1]}\]?\s*\(")
                elif ordinal < 7:
                    table = tables[ordinal - 4]
                    expected = (
                        f"CREATE TRIGGER ontology_i2.TR_{table}_AppendOnly "
                        f"ON ontology_i2.{table} AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; "
                        "THROW 51019, 'demo-publication-append-only', 1; END;"
                    )
                    self.assertEqual(" ".join(text.split()), expected)
                else:
                    columns = NEW_COLUMNS["DemoPublicationExtension"]
                    self.assertEqual(text, (
                        "INSERT INTO ontology_i2.[DemoPublicationExtension] ("
                        + ",".join("[" + name + "]" for name in columns)
                        + ") VALUES (" + ",".join("?" for _ in columns) + ")"))
        self.assertEqual(end, len(raw))
        self.assertNotRegex(raw.decode().upper(),
                            r"\b(?:GO|ALTER|DROP|TRUNCATE|MERGE|GRANT|EXEC)\b")
        created = re.findall(r"CREATE TABLE ontology_i2\.\[?(\w+)", raw.decode())
        self.assertEqual(created, list(tables))
        self.assertNotIn(b"INSERT INTO ontology_i2.[DemoRecord]", raw)

    def test_ddl_columns_hash_checks_foreign_keys_and_byte_bounds(self):
        raw = (ROOT / "ontology/migrations/0004_i2_demo_publication.sql").read_text()
        starts = list(re.finditer(
            r"CREATE TABLE ontology_i2\.\[?(\w+)\]?\s*\(", raw))
        tables = {}
        for index, match in enumerate(starts):
            end = starts[index + 1].start() if index + 1 < len(starts) else raw.index(
                "CREATE TRIGGER", match.end())
            tables[match[1]] = raw[match.end():end]
        self.assertEqual(set(tables), set(NEW_COLUMNS))
        hashes = {
            "DemoPublicationExtension": (
                "migration_sha256", "manifest_sha256", "policy_sha256",
                "target_evidence_sha256", "historical_ledger_sha256", "baseline_sha256"),
            "DemoPublicationEvent": (
                "candidate_sha256", "previous_event_sha256", "event_sha256"),
            "DemoPublishedCatalog": (
                "candidate_sha256", "original_raw_sha256", "original_canonical_sha256",
                "record_snapshot_sha256", "catalog_bytes_sha256", "manifest_sha256"),
        }
        for table, columns in NEW_COLUMNS.items():
            with self.subTest(table=table):
                body = tables[table]
                declared = re.findall(
                    r"(?:^|,)\s*\[?(\w+)\]?\s+"
                    r"(?:tinyint|uniqueidentifier|varchar|nvarchar|char|varbinary)\b",
                    body, re.IGNORECASE)
                self.assertEqual(declared, list(columns))
                normalized = re.sub(
                    r"\s+", " ", re.sub(r"\[([A-Za-z_]\w*)\]", r"\1", body))
                for column in hashes[table]:
                    self.assertRegex(normalized, (
                        rf"\b{column} char\(64\) COLLATE Latin1_General_100_BIN2 "
                        + ("NULL" if column == "previous_event_sha256" else "NOT NULL")))
                    self.assertIn(f"CK_{table}_{column}_Hash", normalized)
                    self.assertRegex(normalized, rf"DATALENGTH\({column}\)\s*=\s*64")
                    self.assertIn(f"{column} NOT LIKE '%[^0-9a-f]%'", normalized)
                self.assertNotRegex(normalized.upper(), r"\b(?:DEFAULT|IDENTITY|CASCADE)\b")
        for name in (
            "PK_DemoPublicationExtension", "UQ_DemoPublicationExtension_Workflow",
            "UQ_DemoPublicationExtension_Run", "CK_DemoPublicationExtension_Id",
            "PK_DemoPublicationEvent", "UQ_DemoPublicationEvent_Id",
            "UQ_DemoPublicationEvent_RunKind", "FK_DemoPublicationEvent_Extension",
            "CK_DemoPublicationEvent_Kind", "CK_DemoPublicationEvent_Bytes",
            "PK_DemoPublishedCatalog", "UQ_DemoPublishedCatalog_Id",
            "FK_DemoPublishedCatalog_Extension", "FK_DemoPublishedCatalog_Validation",
            "FK_DemoPublishedCatalog_Review", "FK_DemoPublishedCatalog_Publication",
            "CK_DemoPublishedCatalog_Id", "CK_DemoPublishedCatalog_Bytes",
        ):
            self.assertEqual(len(re.findall(rf"\b{re.escape(name)}\b", raw)), 1, name)
        flat = re.sub(r"\s+", " ", re.sub(r"\[([A-Za-z_]\w*)\]", r"\1", raw))
        for column, bound in (
            ("event_bytes", 32768), ("record_snapshot_bytes", 8192),
            ("catalog_bytes", 65536), ("manifest_bytes", 32768),
        ):
            self.assertRegex(flat, rf"DATALENGTH\({column}\) BETWEEN 1 AND {bound}\b")
        targets = re.findall(r"REFERENCES\s+(?:ontology_i2\.)?(\w+)", flat)
        self.assertCountEqual(targets, (
            "DemoPublicationExtension", "DemoPublicationExtension",
            "DemoPublicationEvent", "DemoPublicationEvent", "DemoPublicationEvent"))

    def test_default_off_never_reads_inputs_or_invokes_collaborators(self):
        publication = importlib.import_module("demo_publication")
        forbidden = Mock(side_effect=AssertionError("disabled must not perform I/O"))
        with patch("builtins.open", forbidden), patch.object(Path, "read_bytes", forbidden):
            result = publication.run(
                config_path="/not/a/real/config", permit_path="/not/a/real/permit",
                cli_runner=forbidden, session_factory=forbidden)
        self.assertEqual(result.code, "disabled")
        forbidden.assert_not_called()

    def test_publication_modules_reload_without_file_identity_or_native_io(self):
        names = (
            "demo_publication", "demo_publication_custody",
            "adapters.demo_publication_odbc",
        )
        modules = [importlib.import_module(name) for name in names]
        forbidden = Mock(side_effect=AssertionError("import performed I/O"))
        with patch("builtins.open", forbidden), patch("os.open", forbidden), patch.object(
                Path, "read_bytes", forbidden):
            for module in modules:
                with self.subTest(module=module.__name__):
                    importlib.reload(module)
        forbidden.assert_not_called()

    def test_invalid_mode_rejected_before_credentials_or_driver(self):
        publication = importlib.import_module("demo_publication")
        forbidden = Mock(side_effect=AssertionError("invalid mode reached identity"))
        for mode in (None, "", "validate", "migrate", "recover-migration", "PUBLISH",
                     "publish;DROP TABLE x", [], True):
            with self.subTest(mode=mode):
                result = publication.run(
                    enabled=True, mode=mode, config_path="/absent/config",
                    permit_path="/absent/permit", cli_runner=forbidden,
                    session_factory=forbidden)
                self.assertEqual(result.code, "request-invalid")
        forbidden.assert_not_called()


if __name__ == "__main__":
    unittest.main()
