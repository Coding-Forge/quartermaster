"""Offline capture contracts, exercised only with synthetic schema metadata."""

import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_catalog as sc


ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "ontology" / "migrations"
SALES = "saleslt-mirror"
LAKE = "quartermaster-lakehouse"
SALES_NAMES = {
    "Address", "Customer", "CustomerAddress", "Product", "ProductCategory",
    "ProductDescription", "ProductModelProductDescription", "SalesOrderDetail",
    "SalesOrderHeader",
}
GOLD_NAMES = {
    "qm_gold_exposure_evidence", "qm_gold_program_exposure",
    "qm_gold_obsolescence_evidence", "qm_gold_supplier_risk_evidence",
    "qm_gold_material_readiness_evidence",
}
SILVER_NAMES = {
    "qm_silver_supplier", "qm_silver_part", "qm_silver_program",
    "qm_silver_bom", "qm_silver_purchase_order", "qm_silver_part_lifecycle",
    "qm_silver_inventory_balance", "qm_silver_schedule_buffer",
    "qm_silver_program_demand", "qm_silver_inventory_allocation",
    "qm_silver_po_allocation",
}


def value(state, item=None):
    return {"state": state, "value": item}


def column(name="SyntheticId", ordinal=1):
    return {
        "ordinal": ordinal, "name": name, "native_type": value("known", "int"),
        "nullable": value("known", False), "length": value("known"),
        "precision": value("known", 10), "scale": value("known", 0),
        "collation": value("known"), "character_semantics": value("known"),
    }


def captured(name="Customer", source=SALES, schema="SalesLT", layer="saleslt-mirror"):
    return {
        "source_ref": source, "object_ref": sc.object_ref(source, schema, name),
        "schema_name": schema, "object_name": name, "object_kind": value("known", "table"),
        "layer": layer, "admission": "admitted", "completeness": "complete",
        "columns": [column()], "primary_keys": [], "primary_key_capture_state": "complete",
        "foreign_keys": [], "foreign_key_capture_state": "complete",
        "exclusion_policy": ["credential-columns-filtered"], "gaps": [],
    }


def capture(obj=None, source=SALES):
    return {
        "capture_id": "12345678-1234-4234-8234-123456789abc",
        "source_ref": source, "source_scope": source,
        "captured_at": "2026-12-21T12:00:00Z",
        "capture_contract": "source-capture-1.0.0",
        "capture_method": "supplied-metadata-import",
        "capture_tool_version": "ontology-source-catalog/1.0.0",
        "completeness": "complete", "objects": [obj or captured()],
    }


def parse(data):
    return sc.parse_source_capture(json.dumps(data).encode())


def protected_bytes(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


class SourceCatalogTests(unittest.TestCase):
    def assert_rejected(self, data, code=None):
        with self.assertRaises(sc.SourceCatalogError) as error:
            parse(data)
        if code:
            self.assertEqual(error.exception.code, code)

    def test_exact_allowlists_and_qualified_identity(self):
        inventory = sc.candidate_inventory()
        actual = {(c.source_ref, c.schema_name, c.object_name, c.layer) for c in inventory}
        expected = ({(SALES, "SalesLT", n, "saleslt-mirror") for n in SALES_NAMES}
                    | {(LAKE, "dbo", n, "gold") for n in GOLD_NAMES}
                    | {(LAKE, "dbo", n, "silver") for n in SILVER_NAMES})
        self.assertEqual(actual, expected)
        self.assertEqual(len(inventory), 25)
        self.assertEqual(len({c.object_ref for c in inventory}), 25)
        self.assertNotEqual(sc.object_ref(SALES, "SalesLT", "Customer"),
                            sc.object_ref(LAKE, "SalesLT", "Customer"))
        for change in (
            {"object_name": "customer"}, {"schema_name": "saleslt"},
            {"source_ref": LAKE}, {"layer": "gold"},
        ):
            data = capture()
            data["objects"][0].update(change)
            with self.subTest(change=change):
                self.assert_rejected(data, "source-qualified-identity-mismatch")
        for name, schema, source in (
            ("ProductModel", "SalesLT", SALES), ("Customer", "dbo", SALES),
            ("qm_bronze_part", "dbo", LAKE), ("qm_silver_part", "dbo", SALES),
        ):
            with self.subTest(name=name, source=source):
                data = capture(captured(name, source, schema, "silver"), source)
                self.assert_rejected(data, "candidate-outside-allowlist")
        refs = sc.candidate_refs_for_scope(SALES)
        sc.validate_candidate_refs(SALES, refs[:2])
        for invalid in ((), (refs[0], refs[0]), (sc.object_ref(LAKE, "dbo", "qm_silver_part"),)):
            with self.subTest(refs=invalid), self.assertRaises(sc.SourceCatalogError):
                sc.validate_candidate_refs(SALES, invalid)

    def test_provenance_round_trip_and_version_validation(self):
        data = capture()
        restored = parse(data)
        self.assertEqual(restored.to_dict(), data)
        for key, invalid in (
            ("source_scope", LAKE), ("capture_contract", "source-capture-2.0.0"),
            ("capture_tool_version", "other/1.0"), ("capture_method", "live-sql"),
            ("captured_at", "2026-02-30T12:00:00Z"),
        ):
            with self.subTest(key=key):
                bad = copy.deepcopy(data)
                bad[key] = invalid
                self.assert_rejected(bad)

    def test_column_and_constraint_states_preserved_without_inference(self):
        data = capture()
        obj = data["objects"][0]
        obj["columns"][0].update({
            "length": value("unknown"), "precision": value("not-captured"),
            "collation": value("unavailable"), "character_semantics": value("excluded"),
        })
        obj["primary_keys"] = [{"constraint_ref": value("unknown"), "columns": [],
                                "declaration_state": "unknown"}]
        obj["primary_key_capture_state"] = "partial"
        obj["foreign_key_capture_state"] = "not-captured"
        obj["completeness"] = "partial"
        data["completeness"] = "partial"
        parsed = parse(data)
        self.assertEqual(parsed.to_dict(), data)
        artifact = sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=protected_bytes(data))
        mapped = next(x for x in sc.build_catalog_mapping((artifact,))
                      if x.object_ref == obj["object_ref"])
        self.assertEqual(mapped.admission, "unresolved")
        self.assertEqual(mapped.to_dict()["ontology_properties"], [])
        self.assertEqual(mapped.source_keys[0].declaration_state, "unknown")
        for state in ("unknown", "not-captured", "excluded", "unavailable"):
            bad = copy.deepcopy(data)
            bad["objects"][0]["columns"][0]["length"] = value(state, 17)
            with self.subTest(state=state):
                self.assert_rejected(bad, "metadata-value-state-conflict")
        # A checked empty constraint set is not the same as an unknown one.
        empty = parse(capture()).to_dict()["objects"][0]
        self.assertEqual(empty["primary_keys"], [])
        self.assertEqual(empty["primary_key_capture_state"], "complete")
        self.assertEqual(obj["foreign_key_capture_state"], "not-captured")

    def test_declared_primary_key_requires_columns_in_parser_and_schema(self):
        data = capture()
        data["objects"][0]["primary_keys"] = [
            {"constraint_ref": value("known", "pk_synthetic"), "columns": [],
             "declaration_state": "declared"}]
        schema = json.loads((MIGRATIONS / "0002_source_catalog_capture.schema.json").read_text())
        self.assertFalse(Draft202012Validator(schema).is_valid(data))
        self.assert_rejected(data)

    def test_declared_same_source_fk_preserved_and_cross_source_rejected(self):
        data = capture()
        obj = data["objects"][0]
        obj["primary_keys"] = [{
            "constraint_ref": value("known", "pk_synthetic"),
            "columns": ["SyntheticId"], "declaration_state": "declared",
        }]
        fk = {
            "constraint_ref": value("known", "fk_synthetic"),
            "source_object_ref": obj["object_ref"], "source_columns": ["SyntheticId"],
            "target_object_ref": sc.object_ref(SALES, "SalesLT", "Address"),
            "target_columns": ["SyntheticId"], "declaration_state": "declared",
        }
        obj["foreign_keys"] = [fk]
        parsed = parse(data)
        self.assertEqual(parsed.to_dict(), data)
        mapped = next(x for x in sc.build_catalog_mapping((
            sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=protected_bytes(data)),))
                      if x.object_ref == obj["object_ref"])
        self.assertEqual(mapped.to_dict()["source_keys"], obj["primary_keys"])
        self.assertEqual(mapped.to_dict()["source_foreign_keys"], [fk])
        self.assertEqual(mapped.to_dict()["ontology_properties"], [])
        fk["target_object_ref"] = sc.object_ref(LAKE, "dbo", "qm_silver_part")
        self.assert_rejected(data, "cross-source-foreign-key")
        fk["target_object_ref"] = sc.object_ref(SALES, "SalesLT", "ProductModel")
        self.assert_rejected(data, "foreign-key-endpoint-outside-allowlist")

    def test_credential_fields_filtered_and_constraint_references_rejected(self):
        safe = sc.CapturedColumn(
            1, "SyntheticId", sc.MetadataValue("known", "int"), sc.MetadataValue("known", False),
            *(sc.MetadataValue("known", None) for _ in range(5)))
        for name in ("PasswordHash", "passwordsalt", "PASSWORDHASH"):
            # Simulate an untrusted pre-validation column while separately
            # checking that ordinary capture construction rejects it.
            secret = object.__new__(sc.CapturedColumn)
            for field in ("ordinal", "name", "native_type", "nullable", "length",
                          "precision", "scale", "collation", "character_semantics"):
                item = 2 if field == "ordinal" else name if field == "name" else getattr(safe, field)
                object.__setattr__(secret, field, item)
            filtered, changed = sc.filter_credential_columns((safe, secret))
            self.assertTrue(changed)
            self.assertEqual(filtered, (safe,))
            bad = capture()
            bad["objects"][0]["columns"].append(column(name, 2))
            self.assert_rejected(bad)
            bad = capture()
            bad["objects"][0]["primary_keys"] = [
                {"constraint_ref": value("unknown"), "columns": [name],
                 "declaration_state": "declared"}]
            self.assert_rejected(bad)

    def test_row_samples_counts_and_connection_fields_have_no_capture_shape(self):
        for target, key, item in (
            ("capture", "rows", []), ("capture", "connection_string", "synthetic"),
            ("object", "row_count", 1), ("object", "samples", []),
            ("column", "values", []),
        ):
            data = capture()
            container = {"capture": data, "object": data["objects"][0],
                         "column": data["objects"][0]["columns"][0]}[target]
            container[key] = item
            with self.subTest(target=target, key=key):
                self.assert_rejected(data, "invalid-capture-shape")

    def test_protected_capture_rejects_rows_credentials_and_connections_even_when_rehashed(self):
        data = capture()
        parsed = parse(data)
        safe = sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=protected_bytes(data))
        store = Mock()
        sc.persist_capture(safe, store)
        self.assertEqual(store.append_source_capture.call_args.kwargs["protected_source_bytes"],
                         protected_bytes(data))
        invalid = []
        for location, key, contents in (
            ("capture", "rows", "synthetic-row-marker"),
            ("object", "samples", "synthetic-sample-marker"),
            ("object", "credentials", "synthetic-only"),
            ("capture", "connection_string", "synthetic-only"),
            ("column", "values", "synthetic-value-marker"),
        ):
            payload = copy.deepcopy(data)
            container = {"capture": payload, "object": payload["objects"][0],
                         "column": payload["objects"][0]["columns"][0]}[location]
            container[key] = contents
            invalid.append((key, protected_bytes(payload)))
        credential_column = copy.deepcopy(data)
        credential_column["objects"][0]["columns"].append(column("PasswordHash", 2))
        invalid.append(("credential-column", protected_bytes(credential_column)))
        other_capture = copy.deepcopy(data)
        other_capture["capture_id"] = "12345678-1234-4234-8234-123456789abd"
        invalid.extend((("different-capture", protected_bytes(other_capture)),
                        ("opaque-bytes", b"synthetic-only")))

        for label, blob in invalid:
            with self.subTest(label=label):
                with self.assertRaises(sc.SourceCatalogError):
                    sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=blob)
                with self.assertRaises(sc.SourceCatalogError):
                    sc.restore_capture_artifact(safe.canonical_bytes, protected_source_bytes=blob)
                blob_hash = hashlib.sha256(blob).hexdigest()
                envelope = json.dumps({
                    "capture_sha256": hashlib.sha256(safe.canonical_bytes).hexdigest(),
                    "protected_source_sha256": blob_hash,
                }, sort_keys=True, separators=(",", ":")).encode()
                # Construct a bypassed instance to exercise persistence's own
                # revalidation even if the public constructor rejects it first.
                forged = object.__new__(sc.SourceCaptureArtifact)
                for field, item in (
                    ("capture", safe.capture), ("canonical_bytes", safe.canonical_bytes),
                    ("protected_source_bytes", blob), ("protected_source_hash", blob_hash),
                    ("artifact_hash", hashlib.sha256(envelope).hexdigest()),
                ):
                    object.__setattr__(forged, field, item)
                denied_store = Mock()
                with self.assertRaises(sc.SourceCatalogError):
                    sc.persist_capture(forged, denied_store)
                denied_store.append_source_capture.assert_not_called()

    def test_protected_capture_requires_exact_canonical_serialization(self):
        data = capture()
        parsed = parse(data)
        canonical = protected_bytes(data)
        artifact = sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=canonical)
        self.assertEqual(artifact.canonical_bytes, canonical)
        self.assertEqual(artifact.protected_source_bytes, canonical)
        store = Mock()
        sc.persist_capture(artifact, store)
        self.assertEqual(store.append_source_capture.call_args.kwargs["protected_source_bytes"],
                         canonical)
        reordered = dict(reversed(list(data.items())))
        alternatives = (
            json.dumps(data, indent=2).encode(),
            json.dumps(reordered, separators=(",", ":")).encode(),
            canonical + b"\n",
        )
        for blob in alternatives:
            with self.subTest(blob=blob[:60]):
                self.assertEqual(json.loads(blob), data)
                self.assertNotEqual(blob, canonical)
                with self.assertRaises(sc.SourceCatalogError):
                    sc.SourceCaptureArtifact.build(parsed, protected_source_bytes=blob)
                with self.assertRaises(sc.SourceCatalogError):
                    sc.restore_capture_artifact(canonical, protected_source_bytes=blob)
                protected_hash = hashlib.sha256(blob).hexdigest()
                envelope = json.dumps({
                    "capture_sha256": hashlib.sha256(canonical).hexdigest(),
                    "protected_source_sha256": protected_hash,
                }, sort_keys=True, separators=(",", ":")).encode()
                forged = object.__new__(sc.SourceCaptureArtifact)
                for field, item in (
                    ("capture", parsed), ("canonical_bytes", canonical),
                    ("protected_source_bytes", blob), ("protected_source_hash", protected_hash),
                    ("artifact_hash", hashlib.sha256(envelope).hexdigest()),
                ):
                    object.__setattr__(forged, field, item)
                denied_store = Mock()
                with self.assertRaises(sc.SourceCatalogError):
                    sc.persist_capture(forged, denied_store)
                denied_store.append_source_capture.assert_not_called()

    def test_schema_enforces_foreign_key_column_pair_cardinality(self):
        schema = json.loads((MIGRATIONS / "0002_source_catalog_capture.schema.json").read_text())
        validator = Draft202012Validator(schema)
        data = capture()
        obj = data["objects"][0]
        foreign_key = {
            "constraint_ref": value("known", "fk_synthetic"),
            "source_object_ref": obj["object_ref"],
            "source_columns": [],
            "target_object_ref": sc.object_ref(SALES, "SalesLT", "Address"),
            "target_columns": [],
            "declaration_state": "declared",
        }
        obj["foreign_keys"] = [foreign_key]
        for left, right in ((1, 1), (2, 2), (64, 64),
                            (1, 2), (2, 1), (63, 64), (64, 63)):
            with self.subTest(source_count=left, target_count=right):
                foreign_key["source_columns"] = [f"Src{i}" for i in range(left)]
                foreign_key["target_columns"] = [f"Dst{i}" for i in range(right)]
                self.assertEqual(validator.is_valid(data), left == right)
                if left == right:
                    self.assertEqual(parse(data).to_dict(), data)
                else:
                    self.assert_rejected(data)

    def test_metadata_string_syntax_and_bounds_match_schema_and_parser(self):
        schema = json.loads((MIGRATIONS / "0002_source_catalog_capture.schema.json").read_text())
        validator = Draft202012Validator(schema)
        base = capture()
        obj = base["objects"][0]
        obj["columns"][0].update({
            "native_type": value("known", "nvarchar(50)"),
            "collation": value("known", "Latin1_General_100_CI_AS"),
            "character_semantics": value("known", "characters"),
        })
        obj["primary_keys"] = [{"constraint_ref": value("known", "k" * 128),
                                "columns": ["SyntheticId"], "declaration_state": "declared"}]
        validator.validate(base)
        self.assertEqual(parse(base).to_dict(), base)
        for field, invalid in (
            ("object_kind", "x" * 129), ("object_kind", "table;SELECT"),
            ("native_type", "x" * 129), ("native_type", "int;SELECT"),
            ("collation", "x" * 129), ("collation", "not a collation"),
            ("character_semantics", "x" * 129), ("character_semantics", "not semantics"),
            ("constraint_ref", "k" * 129), ("constraint_ref", "not an identifier"),
        ):
            with self.subTest(field=field, invalid=invalid):
                data = copy.deepcopy(base)
                target = data["objects"][0]
                if field == "object_kind":
                    target[field] = value("known", invalid)
                elif field == "constraint_ref":
                    target["primary_keys"][0][field] = value("known", invalid)
                else:
                    target["columns"][0][field] = value("known", invalid)
                self.assertFalse(validator.is_valid(data), field)
                self.assert_rejected(data)

    def test_schema_and_parser_reject_identifiers_with_trailing_line_terminators(self):
        schema = json.loads((MIGRATIONS / "0002_source_catalog_capture.schema.json").read_text())
        validator = Draft202012Validator(schema)
        base = capture()
        base["objects"][0]["primary_keys"] = [{
            "constraint_ref": value("known", "pk_synthetic"),
            "columns": ["SyntheticId"], "declaration_state": "declared",
        }]
        validator.validate(base)
        self.assertEqual(parse(base).to_dict(), base)
        for field in ("capture_id", "object_ref", "column_name", "constraint_ref"):
            for terminator in ("\n", "\r", "\r\n", "\u2028", "\u2029"):
                with self.subTest(field=field, terminator=repr(terminator)):
                    data = copy.deepcopy(base)
                    obj = data["objects"][0]
                    if field == "capture_id":
                        data["capture_id"] += terminator
                    elif field == "object_ref":
                        obj["object_ref"] += terminator
                    elif field == "column_name":
                        obj["columns"][0]["name"] += terminator
                    else:
                        obj["primary_keys"][0]["constraint_ref"]["value"] += terminator
                    self.assertFalse(validator.is_valid(data))
                    self.assert_rejected(data)

    def test_foreign_key_target_must_be_effectively_admitted(self):
        def lake_object(name, layer):
            return captured(name, LAKE, "dbo", layer)

        def add_pk(item):
            item["primary_keys"] = [{
                "constraint_ref": value("known", "pk_synthetic"),
                "columns": ["SyntheticId"], "declaration_state": "declared",
            }]

        def add_fk(source, target):
            source["foreign_keys"] = [{
                "constraint_ref": value("known", "fk_synthetic"),
                "source_object_ref": source["object_ref"],
                "source_columns": ["SyntheticId"],
                "target_object_ref": target["object_ref"],
                "target_columns": ["SyntheticId"], "declaration_state": "declared",
            }]

        def mappings(items):
            data = capture(items[0], LAKE)
            data["objects"] = items
            artifact = sc.SourceCaptureArtifact.build(
                parse(data), protected_source_bytes=protected_bytes(data))
            return {item.object_ref: item for item in sc.build_catalog_mapping((artifact,))}

        for name, layer, admission, incomplete, expected in (
            ("qm_silver_part", "silver", "admitted", False, "admitted"),
            ("qm_silver_supplier", "silver", "admitted", False, "unresolved"),
            ("qm_silver_part_lifecycle", "silver", "admitted", False, "unresolved"),
            ("qm_gold_supplier_risk_evidence", "gold", "excluded", False, "unresolved"),
            ("qm_gold_supplier_risk_evidence", "gold", "unresolved", False, "unresolved"),
            ("qm_gold_supplier_risk_evidence", "gold", "admitted", True, "unresolved"),
        ):
            with self.subTest(target=name, admission=admission, incomplete=incomplete):
                source = lake_object("qm_gold_material_readiness_evidence", "gold")
                target = lake_object(name, layer)
                target["admission"] = admission
                if incomplete:
                    target["columns"][0]["nullable"] = value("unknown")
                add_pk(target)
                add_fk(source, target)
                result = mappings([source, target])
                target_expected = "excluded" if admission == "excluded" else expected
                self.assertEqual(result[target["object_ref"]].admission, target_expected)
                self.assertEqual(result[source["object_ref"]].admission, expected)

        # A target that itself depends on an unresolved target is not effective.
        source = lake_object("qm_gold_material_readiness_evidence", "gold")
        intermediate = lake_object("qm_gold_supplier_risk_evidence", "gold")
        unresolved = lake_object("qm_silver_supplier", "silver")
        add_pk(intermediate)
        add_pk(unresolved)
        add_fk(source, intermediate)
        add_fk(intermediate, unresolved)
        result = mappings([source, intermediate, unresolved])
        for item in (source, intermediate, unresolved):
            self.assertEqual(result[item["object_ref"]].admission, "unresolved")

    def test_digest_determinism_integrity_and_protected_bytes(self):
        data = capture()
        protected = protected_bytes(data)
        first = sc.SourceCaptureArtifact.build(parse(data), protected_source_bytes=protected)
        reordered = dict(reversed(list(data.items())))
        second = sc.SourceCaptureArtifact.build(parse(reordered), protected_source_bytes=protected)
        self.assertEqual(first.canonical_bytes, second.canonical_bytes)
        self.assertEqual(first.artifact_hash, second.artifact_hash)
        self.assertEqual(first.protected_source_hash, hashlib.sha256(protected).hexdigest())
        envelope = json.dumps({
            "capture_sha256": hashlib.sha256(first.canonical_bytes).hexdigest(),
            "protected_source_sha256": hashlib.sha256(protected).hexdigest(),
        }, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(first.artifact_hash, hashlib.sha256(envelope).hexdigest())
        changed = copy.deepcopy(data)
        changed["captured_at"] = "2026-12-21T12:01:00Z"
        self.assertNotEqual(first.artifact_hash, sc.SourceCaptureArtifact.build(
            parse(changed), protected_source_bytes=protected_bytes(changed)).artifact_hash)
        self.assertEqual(sc.restore_capture_artifact(first.canonical_bytes,
                         protected_source_bytes=protected), first)
        from dataclasses import replace
        with self.assertRaises(sc.SourceCatalogError):
            replace(first, protected_source_bytes=protected_bytes(changed)).verify()
        with self.assertRaises(sc.SourceCatalogError):
            replace(first, artifact_hash="0" * 64).verify()

    def test_unresolved_silver_lineage_is_not_verified_or_admitted(self):
        for name in ("qm_silver_supplier", "qm_silver_part_lifecycle"):
            with self.subTest(name=name):
                obj = captured(name, LAKE, "dbo", "silver")
                data = capture(obj, LAKE)
                artifact = sc.SourceCaptureArtifact.build(parse(data),
                                                          protected_source_bytes=protected_bytes(data))
                mapping = next(x for x in sc.build_catalog_mapping((artifact,))
                               if x.object_ref == obj["object_ref"])
                self.assertEqual(mapping.admission, "unresolved")
                self.assertIsNone(mapping.catalog_definition_id)
                self.assertTrue(mapping.lineage)
                self.assertTrue(all(x.evidence.evidence_state == "unresolved"
                                    and x.completeness == "partial" for x in mapping.lineage))
        for evidence in sc.verified_notebook_lineage():
            self.assertTrue(evidence.input_object_refs[0].startswith(LAKE + "."))
            self.assertTrue(evidence.output_object_ref.startswith(LAKE + "."))
            self.assertEqual(evidence.notebook_digest,
                             hashlib.sha256((ROOT / evidence.notebook_ref).read_bytes()).hexdigest())

    def test_exact_verified_silver_gold_direct_input_matrix(self):
        # Co-produced Silver outputs are not persisted-table reads.
        inputs_by_output = {
            ("qm_gold_obsolescence_evidence", "fabric/notebooks/build_obsolescence.ipynb"): (
                "qm_silver_part", "qm_silver_bom",
            ),
            ("qm_gold_supplier_risk_evidence", "fabric/notebooks/build_supplier_risk.ipynb"): (
                "qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order",
            ),
            ("qm_gold_material_readiness_evidence",
             "fabric/notebooks/build_material_readiness.ipynb"): (
                "qm_silver_part", "qm_silver_program", "qm_silver_bom",
                "qm_silver_purchase_order", "qm_silver_inventory_balance",
                "qm_silver_schedule_buffer", "qm_silver_program_demand",
                "qm_silver_inventory_allocation", "qm_silver_po_allocation",
            ),
        }
        ref = lambda name: sc.object_ref(LAKE, "dbo", name)
        expected = Counter(
            (ref(silver), ref(gold), notebook)
            for (gold, notebook), names in inputs_by_output.items()
            for silver in names
        )
        actual = Counter()
        for evidence in sc.verified_notebook_lineage():
            self.assertIn(evidence.evidence_state, ("verified", "unresolved"))
            if evidence.evidence_state == "verified":
                self.assertEqual(len(evidence.input_object_refs), 1)
                actual[(evidence.input_object_refs[0], evidence.output_object_ref,
                        evidence.notebook_ref)] += 1
        self.assertEqual(actual, expected)

        # Check the consumer projection as well as the raw evidence registry.
        projected = Counter()
        for mapping in sc.build_catalog_mapping(()):
            if mapping.layer != "silver":
                continue
            for lineage in mapping.lineage:
                if lineage.evidence.evidence_state == "verified":
                    self.assertEqual(lineage.source_object_ref, mapping.object_ref)
                    self.assertEqual(lineage.relation_kind, "notebook-derived-from")
                    self.assertEqual(lineage.completeness, "complete")
                    projected[(lineage.source_object_ref, lineage.output_object_ref,
                               lineage.evidence.notebook_ref)] += 1
        self.assertEqual(projected, expected)

    def test_schema_manifest_consistency_and_offline_flags(self):
        manifest = json.loads((MIGRATIONS / "0002_source_catalog_capture.manifest.json").read_text())
        schema = json.loads((MIGRATIONS / manifest["schema_artifact"]).read_text())
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(capture())
        self.assertEqual(manifest["capture_contract"], "source-capture-1.0.0")
        self.assertEqual(manifest["mapping_contract"], "source-catalog-mapping-1.0.0")
        self.assertEqual(manifest["tool_version"], "ontology-source-catalog/1.0.0")
        scope = manifest["capture_scope"]
        self.assertEqual(set(scope["saleslt_candidates"]), SALES_NAMES)
        self.assertEqual(set(scope["gold_candidates"]), GOLD_NAMES)
        self.assertEqual(set(scope["silver_candidates"]), SILVER_NAMES)
        for flag in ("physical_schema_changed", "sql_artifact_included", "executable",
                     "execution_permitted", "source_capture_enabled", "source_adapter_wired",
                     "target_writer_enabled", "protected_artifacts_rewritten",
                     "destructive_cleanup_included"):
            self.assertIs(manifest[flag], False, flag)


if __name__ == "__main__":
    unittest.main()
