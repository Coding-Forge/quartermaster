from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator

from validate import load_catalog, SCHEMA, validate_catalog


FIXTURE = Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(FIXTURE.read_text())

    def test_fixture_describes_dependency_path_without_instance_records(self):
        Draft202012Validator.check_schema(SCHEMA)
        catalog = load_catalog(FIXTURE)
        relationships = {item["id"]: item for item in catalog["relationship_types"]}
        self.assertEqual(relationships["supplies"]["target"]["entity_type_id"], "part")
        self.assertEqual(relationships["requires"]["target"]["entity_type_id"], "part")
        self.assertEqual(relationships["requires"]["binding"]["property_columns"]["bom-id"], "BOMId")
        self.assertEqual(catalog["governance"]["status"], "draft")

    def test_structural_errors_and_executable_configuration_are_rejected(self):
        cases = [
            ("unknown schema version", lambda c: c.update(schema_version="2.0.0")),
            ("extra field", lambda c: c.update(entities=[])),
            ("non-synthetic", lambda c: c.update(is_synthetic=False)),
            ("credentials", lambda c: c["sources"][0].update(connection_string="not-permitted")),
            ("identity fallback", lambda c: c["sources"][0].update(authentication="service-principal")),
            ("SQL", lambda c: c["entity_types"][0]["binding"].update(sql="SELECT * FROM anything")),
            ("invalid identifier", lambda c: c["entity_types"][0]["binding"].update(object_name="dbo.table")),
            ("invalid date", lambda c: c["sources"][0]["snapshot"].update(value="2026-02-30")),
            ("unreviewed publication", lambda c: c["governance"].update(status="published")),
            ("invalid review time", lambda c: c["governance"].update(reviewed_at="not-a-timestamp")),
            ("review time without timezone", lambda c: c["governance"].update(reviewed_at="2026-12-12T14:00:00")),
        ]
        for label, change in cases:
            with self.subTest(label=label):
                catalog = deepcopy(self.catalog)
                change(catalog)
                with self.assertRaises(ValueError):
                    validate_catalog(catalog)

    def test_duplicate_ids_are_rejected_in_each_namespace(self):
        for collection in ("sources", "entity_types", "relationship_types"):
            with self.subTest(collection=collection):
                catalog = deepcopy(self.catalog)
                catalog[collection].append(deepcopy(catalog[collection][0]))
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    validate_catalog(catalog)
        self.catalog["entity_types"][0]["properties"].append(
            deepcopy(self.catalog["entity_types"][0]["properties"][0])
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_catalog(self.catalog)

    def test_broken_bindings_keys_and_relationships_are_rejected(self):
        cases = [
            ("unknown source", lambda c: c["entity_types"][0]["binding"].update(source_id="missing")),
            ("missing mapping", lambda c: c["entity_types"][0]["binding"].update(property_columns={})),
            ("extra mapping", lambda c: c["entity_types"][0]["binding"]["property_columns"].update(extra="Extra")),
            ("unknown key", lambda c: c["entity_types"][0].update(key=["missing"])),
            ("nullable key", lambda c: c["entity_types"][0]["properties"][0].update(nullable=True)),
            ("unknown endpoint", lambda c: c["relationship_types"][0]["target"].update(entity_type_id="missing")),
            ("incomplete endpoint", lambda c: c["relationship_types"][0]["source"].update(key_columns={})),
        ]
        for label, change in cases:
            with self.subTest(label=label):
                catalog = deepcopy(self.catalog)
                change(catalog)
                with self.assertRaises(ValueError):
                    validate_catalog(catalog)

    def test_composite_keys_require_all_endpoint_columns(self):
        entity = self.catalog["entity_types"][0]
        entity["properties"].append({
            **deepcopy(entity["properties"][0]), "id": "supplier-region", "name": "Supplier region",
        })
        entity["key"].append("supplier-region")
        entity["binding"]["property_columns"]["supplier-region"] = "SupplierRegion"
        with self.assertRaisesRegex(ValueError, "complete entity key"):
            validate_catalog(self.catalog)
        self.catalog["relationship_types"][0]["source"]["key_columns"]["supplier-region"] = "SupplierRegion"
        validate_catalog(self.catalog)

    def test_cross_source_edges_require_a_future_explicit_mapping_contract(self):
        source = deepcopy(self.catalog["sources"][0])
        source["id"] = "another-gold-source"
        self.catalog["sources"].append(source)
        self.catalog["entity_types"][0]["binding"]["source_id"] = source["id"]
        with self.assertRaisesRegex(ValueError, "cross-source"):
            validate_catalog(self.catalog)

    def test_publication_requires_review_metadata_and_ordered_timestamps(self):
        self.catalog["governance"].update(
            status="published", reviewed_by="demo-reviewers",
            reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z",
        )
        validate_catalog(self.catalog)
        self.catalog["governance"]["published_at"] = "2026-12-12T13:59:00Z"
        with self.assertRaisesRegex(ValueError, "precede review"):
            validate_catalog(self.catalog)

    def test_partial_review_and_draft_publication_are_rejected(self):
        self.catalog["governance"]["reviewed_by"] = "demo-reviewers"
        with self.assertRaisesRegex(ValueError, "supplied together"):
            validate_catalog(self.catalog)
        self.catalog["governance"]["reviewed_at"] = "2026-12-12T14:00:00Z"
        validate_catalog(self.catalog)
        self.catalog["governance"]["published_at"] = "2026-12-12T14:01:00Z"
        with self.assertRaisesRegex(ValueError, "draft"):
            validate_catalog(self.catalog)

    def test_duplicate_json_keys_are_not_silently_overwritten(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"schema_version":"1.0.0","schema_version":"2.0.0"}')
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                load_catalog(path)


if __name__ == "__main__":
    unittest.main()
