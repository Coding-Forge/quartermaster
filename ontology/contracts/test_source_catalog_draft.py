"""Offline fragment tests using the existing synthetic capture definitions."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_catalog as sc
import source_catalog_draft as draft
import source_catalog_import_intent as intent
from test_lakehouse_metadata_reader import metadata as lakehouse_metadata
from test_source_catalog import capture, captured, column, parse, value
from test_source_catalog_import_intent import (
    capture_document, captured_object, metadata, synthetic_column,
)


class PropertyFragmentTests(unittest.TestCase):
    def setUp(self):
        self.data = capture()
        self.ref = self.data["objects"][0]["object_ref"]

    def fragment(self, data=None, ref=None):
        return draft.property_fragment(parse(self.data if data is None else data),
                                       self.ref if ref is None else ref)

    def assert_draft_error(self, code, data=None, ref=None):
        with self.assertRaises(draft.SourceCatalogDraftError) as caught:
            self.fragment(data, ref)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_fragment_preserves_columns_order_types_and_schema_shape(self):
        self.data["objects"][0]["columns"] = [
            column("SyntheticA", 1), column("SyntheticColumn", 2),
            column("SyntheticId", 3),
        ]
        cols = self.data["objects"][0]["columns"]
        cols[1]["native_type"] = value("known", "decimal(18, 2)")
        cols[1]["nullable"] = value("known", True)
        cols[2]["native_type"] = value("known", "NVARCHAR(max)")
        original = copy.deepcopy(self.data)
        fragment = self.fragment()
        self.assertEqual(self.data, original)
        self.assertEqual(set(fragment), {"properties", "property_columns"})
        properties = fragment["properties"]
        self.assertEqual([p["name"] for p in properties],
                         [c["name"] for c in cols])
        self.assertEqual([p["data_type"] for p in properties],
                         ["integer", "number", "string"])
        self.assertEqual([p["nullable"] for p in properties], [False, True, False])
        expected_ids = ["source-column-" + hashlib.sha256(
            c["name"].encode("ascii")).hexdigest()[:24] for c in cols]
        self.assertEqual([p["id"] for p in properties], expected_ids)
        self.assertEqual(fragment["property_columns"],
                         dict(zip(expected_ids, (c["name"] for c in cols))))
        self.assertEqual(fragment, self.fragment())
        schema = json.loads((Path(__file__).parent / "catalog.schema.json").read_text())
        for definition, items in (("property", properties),
                                  ("columnMap", [fragment["property_columns"]])):
            validator = Draft202012Validator(
                {"$defs": schema["$defs"], "$ref": "#/$defs/" + definition})
            for item in items:
                self.assertEqual(list(validator.iter_errors(item)), [])

    def test_all_supported_native_type_families_and_unsupported_types(self):
        supported = {
            "integer": ("bigint", "int", "smallint", "tinyint"),
            "number": ("decimal(18,2)", "numeric", "money", "smallmoney", "float", "real"),
            "boolean": ("bit",),
            "date": ("date",),
            "date-time": ("datetime", "datetime2(7)", "smalldatetime", "datetimeoffset"),
            "string": ("char(1)", "varchar(max)", "nchar", "nvarchar(50)", "text",
                       "ntext", "sysname", "uniqueidentifier"),
        }
        col = self.data["objects"][0]["columns"][0]
        for catalog_type, natives in supported.items():
            for native in natives:
                with self.subTest(native=native):
                    col["native_type"] = value("known", native)
                    self.assertEqual(self.fragment()["properties"][0]["data_type"],
                                     catalog_type)
        for native in ("time", "binary", "varbinary", "image", "xml",
                       "sql_variant", "timestamp", "rowversion", "int(10)",
                       "varchar(50,2)", "decimal(max)", "date(10)", "char(max)",
                       "numeric(4,5)", "float(54)", "datetime2(8)"):
            with self.subTest(native=native):
                col["native_type"] = value("known", native)
                self.assert_draft_error("unsupported-native-type")
        col["native_type"] = value("known", "not a type")
        with self.assertRaises(sc.SourceCatalogError):
            parse(self.data)

    def test_capture_object_kind_and_columns_must_be_available_and_complete(self):
        for key, state, code in (
            ("capture", "partial", "capture-incomplete"),
            ("capture", "unavailable", "capture-incomplete"),
            ("object", "partial", "object-incomplete"),
            ("object", "unavailable", "object-incomplete"),
        ):
            with self.subTest(key=key, state=state):
                data = copy.deepcopy(self.data)
                (data if key == "capture" else data["objects"][0])["completeness"] = state
                self.assert_draft_error(code, data)
        for kind in (value("unknown"), value("not-captured"), value("known", "view")):
            with self.subTest(kind=kind):
                data = copy.deepcopy(self.data)
                data["objects"][0]["object_kind"] = kind
                self.assert_draft_error("object-kind-unavailable", data)
        data = copy.deepcopy(self.data)
        data["objects"][0]["columns"] = []
        self.assert_draft_error("columns-unavailable", data)

    def test_unavailable_type_or_nullability_never_guessed(self):
        for field, code in (("native_type", "native-type-unavailable"),
                            ("nullable", "nullability-unavailable")):
            for state in ("unknown", "not-captured", "excluded", "unavailable"):
                with self.subTest(field=field, state=state):
                    data = copy.deepcopy(self.data)
                    data["objects"][0]["columns"][0][field] = value(state)
                    self.assert_draft_error(code, data)
            for invalid in (None, 1 if field == "nullable" else 123):
                with self.subTest(field=field, invalid=invalid):
                    data = copy.deepcopy(self.data)
                    data["objects"][0]["columns"][0][field] = value("known", invalid)
                    with self.assertRaises(sc.SourceCatalogError):
                        parse(data)

    def test_identity_validation_and_absent_object_fail_closed(self):
        with self.assertRaises(draft.SourceCatalogDraftError) as caught:
            draft.property_fragment(self.data, self.ref)
        self.assertEqual(caught.exception.code, "validated-capture-required")
        for invalid_ref in ([], {}):
            with self.subTest(invalid_ref=invalid_ref):
                self.assert_draft_error("candidate-outside-allowlist", ref=invalid_ref)
        self.assert_draft_error("candidate-outside-allowlist", ref="outside-allowlist")
        absent_ref = captured("Address")["object_ref"]
        self.assert_draft_error("object-not-captured", ref=absent_ref)
        for field, invalid in (("object_name", "customer"), ("schema_name", "saleslt"),
                               ("layer", "gold"), ("source_ref", sc.LAKEHOUSE_SOURCE)):
            with self.subTest(field=field):
                data = copy.deepcopy(self.data)
                data["objects"][0][field] = invalid
                with self.assertRaises(sc.SourceCatalogError):
                    parse(data)
        data = copy.deepcopy(self.data)
        data["objects"][0]["columns"][0]["name"] = "invalid identifier"
        with self.assertRaises(sc.SourceCatalogError):
            parse(data)

    def test_duplicate_names_and_property_hash_collisions_fail_closed(self):
        data = copy.deepcopy(self.data)
        data["objects"][0]["columns"].append(column("syntheticid", 2))
        self.assert_draft_error("duplicate-column-name", data)
        data["objects"][0]["columns"][1] = column("SyntheticA", 2)
        with patch.object(draft, "sha256", return_value=Mock(hexdigest=lambda: "0" * 64)):
            self.assert_draft_error("property-id-collision", data)

    def test_v2_parsed_capture_is_not_a_v1_sourcecapture(self):
        obj = captured_object("quartermaster-lakehouse", "qm_silver_part")
        document = capture_document("quartermaster-lakehouse", [obj])
        parsed = intent._parse_capture(json.dumps(document).encode())
        with self.assertRaises(draft.SourceCatalogDraftError) as caught:
            draft.property_fragment(parsed, obj["object_ref"])
        self.assertEqual(caught.exception.code, "validated-capture-required")


class CaptureDocumentFragmentTests(unittest.TestCase):
    def setUp(self):
        self.obj = captured_object("quartermaster-lakehouse", "qm_silver_part")
        self.document = capture_document("quartermaster-lakehouse", [self.obj])
        self.ref = self.obj["object_ref"]

    def fragment(self):
        return draft.captured_document_property_fragment(
            json.dumps(self.document).encode(), self.ref,
        )

    def test_v2_capture_yields_schema_properties_without_keys_or_identity_claims(self):
        self.obj["columns"] = [
            synthetic_column("SyntheticA", 1), synthetic_column("SyntheticColumn", 2),
        ]
        self.obj["columns"][1]["native_type"] = metadata("known", "decimal(18,2)")
        self.obj["columns"][1]["nullable"] = metadata("known", True)
        original = copy.deepcopy(self.document)
        result = self.fragment()
        self.assertEqual(self.document, original)
        self.assertEqual(set(result), {"properties", "property_columns"})
        self.assertEqual([item["name"] for item in result["properties"]],
                         ["SyntheticA", "SyntheticColumn"])
        self.assertEqual([item["data_type"] for item in result["properties"]],
                         ["integer", "number"])
        self.assertEqual([item["nullable"] for item in result["properties"]],
                         [False, True])
        self.assertEqual(result, self.fragment())
        schema = json.loads((Path(__file__).parent / "catalog.schema.json").read_text())
        validator = Draft202012Validator(
            {"$defs": schema["$defs"], "$ref": "#/$defs/property"})
        self.assertTrue(all(not list(validator.iter_errors(item))
                            for item in result["properties"]))

    def test_incomplete_or_unadmitted_objects_are_rejected(self):
        for field, value, code in (
            ("completeness", "partial", "object-incomplete"),
            ("admission", "unresolved", "object-not-admitted"),
            ("object_kind", metadata("known", "view"), "object-kind-unavailable"),
        ):
            with self.subTest(field=field):
                original = self.obj[field]
                self.obj[field] = value
                with self.assertRaises(draft.SourceCatalogDraftError) as caught:
                    self.fragment()
                self.assertEqual(caught.exception.code, code)
                self.obj[field] = original
        self.document["completeness"] = "partial"
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^capture-incomplete$"):
            self.fragment()

    def test_v1_capture_matches_existing_fragment_projection(self):
        data = capture()
        ref = data["objects"][0]["object_ref"]
        result = draft.captured_document_property_fragment(json.dumps(data).encode(), ref)
        self.assertEqual(result, draft.property_fragment(parse(data), ref))

    def test_missing_facets_and_invalid_capture_are_rejected(self):
        for facet, code in (("native_type", "native-type-unavailable"),
                            ("nullable", "nullability-unavailable")):
            with self.subTest(facet=facet):
                original = self.obj["columns"][0][facet]
                self.obj["columns"][0][facet] = metadata("unknown")
                with self.assertRaisesRegex(draft.SourceCatalogDraftError, f"^{code}$"):
                    self.fragment()
                self.obj["columns"][0][facet] = original
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^invalid-json$"):
            draft.captured_document_property_fragment(b"{", self.ref)
        invalid_v1 = capture()
        invalid_v1["objects"] = None
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^invalid-capture-objects$"):
            draft.captured_document_property_fragment(json.dumps(invalid_v1).encode(), self.ref)
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^object-not-captured$"):
            draft.captured_document_property_fragment(
                json.dumps(self.document).encode(),
                sc.object_ref("quartermaster-lakehouse", "dbo", "qm_silver_bom"),
            )

    def test_explicit_capture_gaps_are_rejected_in_both_formats(self):
        gap = {"code": "source-metadata-not-captured", "member_path": "columns"}
        self.obj["gaps"] = [gap]
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^capture-gap-unresolved$"):
            self.fragment()
        data = capture()
        data["objects"][0]["gaps"] = [gap]
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "^capture-gap-unresolved$"):
            draft.captured_document_property_fragment(
                json.dumps(data).encode(), data["objects"][0]["object_ref"],
            )

    def test_credential_columns_are_excluded(self):
        self.obj["columns"].append(synthetic_column("PasswordHash", 2))
        result = self.fragment()
        self.assertEqual([item["name"] for item in result["properties"]],
                         ["SyntheticColumn"])


class RecaptureFragmentTests(unittest.TestCase):
    def setUp(self):
        source = lakehouse_metadata()
        results = {name: [list(row) for row in source[name]]
                   for name in ("inventory", "columns")}
        self.document = {
            "format": "ask-metadata-recapture-v1",
            "binding": {"schema": "dbo", "database_match": True},
            "query_scope": {
                "queries": {name: draft.lakehouse._SQL[name]
                            for name in ("inventory", "columns")},
                "results": results,
                "timings": {name: {"row_count": len(rows)}
                            for name, rows in results.items()},
            },
        }
        self.object_name = draft.lakehouse.OBJECTS[0]

    def fragment(self, expected_sha256=None):
        encoded = json.dumps(self.document).encode()
        return draft.recapture_property_fragment(
            encoded, expected_sha256=expected_sha256 or hashlib.sha256(encoded).hexdigest(),
            object_name=self.object_name,
        )

    def test_retained_query_shape_produces_only_schema_properties(self):
        fragment = self.fragment()
        self.assertEqual(set(fragment), {"properties", "property_columns"})
        self.assertEqual(len(fragment["properties"]), 1)
        prop = fragment["properties"][0]
        self.assertEqual((prop["name"], prop["data_type"], prop["nullable"]),
                         ("SyntheticA", "integer", False))
        self.assertEqual(fragment["property_columns"], {prop["id"]: "SyntheticA"})
        schema = json.loads((Path(__file__).parent / "catalog.schema.json").read_text())
        validator = Draft202012Validator(
            {"$defs": schema["$defs"], "$ref": "#/$defs/property"})
        self.assertEqual(list(validator.iter_errors(prop)), [])

    def test_digest_and_query_mismatch_are_rejected(self):
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-digest-mismatch"):
            self.fragment("0" * 64)
        self.document["query_scope"]["queries"]["columns"] = "different query"
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-query-mismatch"):
            self.fragment()

    def test_invalid_json_and_duplicate_keys_have_fixed_diagnostic(self):
        for encoded in (b"{", b"\xff", b'{"a":1,"a":2}'):
            with self.subTest(encoded=encoded):
                with self.assertRaisesRegex(draft.SourceCatalogDraftError, "invalid-recapture"):
                    draft.recapture_property_fragment(
                        encoded, expected_sha256=hashlib.sha256(encoded).hexdigest(),
                        object_name=self.object_name,
                    )

    def test_missing_inventory_and_inconsistent_row_count_are_rejected(self):
        scope = self.document["query_scope"]
        scope["results"]["inventory"].pop()
        scope["timings"]["inventory"]["row_count"] -= 1
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-inventory-invalid"):
            self.fragment()
        scope["timings"]["inventory"]["row_count"] += 1
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-query-mismatch"):
            self.fragment()
        scope["results"]["inventory"].append(list(lakehouse_metadata()["inventory"][-1]))
        scope["timings"]["inventory"]["row_count"] = float(len(scope["results"]["inventory"]))
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-query-mismatch"):
            self.fragment()

    def test_bad_column_order_and_unsupported_column_are_rejected(self):
        row = self.document["query_scope"]["results"]["columns"][0]
        row[1] = 2
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-columns-invalid"):
            self.fragment()
        row[1] = 1
        row[11] = True
        with self.assertRaisesRegex(draft.SourceCatalogDraftError, "recapture-column-unsupported"):
            self.fragment()


if __name__ == "__main__":
    unittest.main()
