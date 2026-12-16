"""Finite manifests/payload oracle; no registry rewrites or live SQL."""

import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_population as dp
import demo_population_operator as operator


def canonical(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def expected_documents():
    roles = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
    values = [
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
    records = []
    for index, role in enumerate(roles):
        record = {
            "mode": "i2-draft-demo", "is_synthetic": True, "record_id": role,
            "kind": "entity" if index < 3 else "relationship" if index < 5 else "evidence",
            "definition_id": role if index < 5 else None,
            "evidence_kind": "direct-dependency" if index == 5 else None,
            "source_id": "quartermaster-gold", "as_of_date": "2026-12-01",
            "key": keys[index], "payload": values[index], "endpoints": [], "input_links": [],
        }
        if role in ("supplies", "requires"):
            record["endpoints"] = [
                {"direction": "source", "record_id": "supplier" if role == "supplies" else "program"},
                {"direction": "target", "record_id": "part"},
            ]
        if role == "direct-dependency":
            record["input_links"] = [{"role": r, "record_id": r} for r in roles[:5]]
        records.append(record)
    return records


class DemoArtifactTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                       "subprocess.run", "ctypes.CDLL"):
            self.enterContext(patch(target, side_effect=AssertionError("offline artifact test")))
        self.bundles = {s: dp.load_bundle(str(dp.ROOT / path))
                        for s, path in dp.MANIFESTS.items()}

    def test_all_manifests_validate_offline_and_pin_independently_derived_hashes(self):
        with patch.object(operator, "load_inputs", side_effect=AssertionError("private inputs")), \
             patch.object(operator, "_identity", side_effect=AssertionError("identity")), \
             patch.object(operator, "Odbc", side_effect=AssertionError("driver")):
            for stage, bundle in self.bundles.items():
                with self.subTest(stage=stage):
                    response = operator.run(enabled=True, mode="validate",
                                            manifest_path=str(dp.ROOT / dp.MANIFESTS[stage]))
                    self.assertEqual((response["code"], response["outcome"]), (None, "validated"))
                    self.assertEqual(response["manifest_sha256"],
                                     hashlib.sha256(bundle["raw"][stage]).hexdigest())
                    for item in bundle["manifest"]["artifacts"]:
                        self.assertEqual(item["raw_sha256"],
                                         hashlib.sha256((dp.ROOT / item["path"]).read_bytes()).hexdigest())
        bundle = self.bundles["instances"]
        expected = expected_documents()
        self.assertEqual(bundle["manifest"]["records"], expected)
        self.assertEqual(bundle["manifest"]["payload_sha256"],
                         hashlib.sha256(canonical(expected)).hexdigest())
        self.assertEqual(dp.documents(), expected)
        self.assertEqual(self.bundles["definitions"]["manifest"]["payload_sha256"],
                         hashlib.sha256(canonical(json.loads(
                             bundle["artifacts"][dp.CATALOG]))).hexdigest())

    def test_strict_json_rejects_duplicate_nested_float_depth_and_size(self):
        cases = [
            b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"q":2.0}',
            b'{"q":NaN}', b'{"q":Infinity}', b'\xff', b'',
            b"[" * 18 + b"0" + b"]" * 18, b" " * 131073,
        ]
        for raw in cases:
            with self.subTest(raw=raw[:60]), self.assertRaises(dp.DemoError):
                dp.decode(raw)

    def test_manifest_and_payload_tampering_refused_without_learning_new_hashes(self):
        bundle = self.bundles["instances"]
        base = bundle["manifest"]
        changes = []
        extra = deepcopy(base)
        extra["extra"] = "not-allowed"
        changes.append(extra)
        for fault in ("key", "endpoint", "input-link", "quantity", "snapshot", "extra-record"):
            altered = deepcopy(base)
            records = altered["records"]
            if fault == "key":
                records[4]["key"].pop()
            elif fault == "endpoint":
                records[3]["endpoints"][0]["record_id"] = "program"
            elif fault == "input-link":
                records[5]["input_links"].pop()
            elif fault == "quantity":
                records[4]["payload"]["bom-quantity"] = 3
            elif fault == "snapshot":
                records[0]["as_of_date"] = "2026-12-02"
            else:
                records.append(deepcopy(records[0]))
            # Even internally self-consistent rehashing cannot change approval.
            altered["payload_sha256"] = hashlib.sha256(canonical(records)).hexdigest()
            changes.append(altered)
        original_read = dp.read_artifact
        for altered in changes:
            def read(path, cache):
                if path == dp.MANIFESTS["instances"]:
                    return canonical(altered)
                return original_read(path, cache)
            with self.subTest(altered=altered != base), patch.object(dp, "read_artifact", read):
                with self.assertRaises(dp.DemoError) as caught:
                    dp.load_bundle(str(dp.ROOT / dp.MANIFESTS["instances"]))
                self.assertEqual(caught.exception.code, "artifact-mismatch")

    def test_catalog_or_sql_tampering_and_unapproved_paths_fail_closed(self):
        original = dp.read_artifact
        for artifact in (dp.CATALOG, dp.SQL, dp.SCHEMA, dp.VALIDATOR):
            def read(path, cache):
                raw = original(path, cache)
                return raw + b"\n" if path == artifact else raw
            with self.subTest(artifact=artifact), patch.object(dp, "read_artifact", read):
                with self.assertRaises(dp.DemoError) as caught:
                    dp.load_bundle(str(dp.ROOT / dp.MANIFESTS["instances"]))
                self.assertEqual(caught.exception.code, "artifact-mismatch")
        for path in ("relative.json", "/tmp/unapproved.json", "https://example.invalid/payload"):
            with self.subTest(path=path), self.assertRaises(dp.DemoError):
                dp.load_bundle(path)
        for path in ("../secrets", "/tmp/arbitrary.sql", dp.ROOT.name):
            with self.subTest(path=path), self.assertRaises(dp.DemoError):
                dp.read_artifact(path, {})

    def test_migration_slices_cover_exact_sql_and_seven_bound_singleton_values(self):
        bundle = self.bundles["migration"]
        raw = bundle["artifacts"][dp.SQL]
        statements = bundle["manifest"]["statements"]
        end = 0
        for ordinal, item in enumerate(statements, 1):
            self.assertEqual(item["ordinal"], ordinal)
            self.assertEqual(item["byte_offset"], end)
            chunk = raw[end:end + item["byte_length"]]
            self.assertEqual(hashlib.sha256(chunk).hexdigest(), item["sha256"])
            end += len(chunk)
            if ordinal < 5:
                self.assertRegex(chunk.decode(), r"^CREATE TABLE ontology_i2\.")
                self.assertNotRegex(chunk.decode().upper(), r"\b(?:INSERT|GRANT|EXEC|MERGE)\b")
            else:
                self.assertEqual(chunk.count(b"?"), 7)
                self.assertRegex(chunk.decode(), r"^INSERT INTO ontology_i2\.DemoExtension")
        self.assertEqual(len(statements), 5)
        self.assertEqual(end, len(raw))
        for changed in (raw + b"SELECT 1;\n", raw + b"-- unapproved\n"):
            with self.subTest(change=changed[-40:]), self.assertRaises(dp.DemoError):
                dp.statement_slices(changed)
        original_read = dp.read_artifact
        def inject_go(path, cache):
            admitted = original_read(path, cache)
            return admitted.replace(b";\n", b";\nGO\n", 1) if path == dp.SQL else admitted
        with patch.object(dp, "read_artifact", inject_go), self.assertRaises(dp.DemoError):
            dp.load_bundle(str(dp.ROOT / dp.MANIFESTS["migration"]))

    def test_demo_modules_do_not_import_authority_witness_or_hosted_runtime(self):
        names = [
            "operator_demo_population.py", "demo_population.py", "demo_population_operator.py",
            "demo_population_schema.py", "demo_population_custody.py",
            "demo_population_registry.py", "adapters/demo_population_odbc.py",
        ]
        prohibited = ("authority_foundation", "authority_runtime", "publication",
                      "operational_example", "sql_repository", "azure", "msal",
                      "foundry", "api", "pilot")
        for name in names:
            tree = ast.parse((dp.ROOT / "ontology" / name).read_text())
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imports.append(node.module or "")
            for imported in imports:
                self.assertFalse(any(imported == p or imported.startswith(p + ".")
                                     for p in prohibited), (name, imported))
