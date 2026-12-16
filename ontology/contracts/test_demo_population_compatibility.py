"""DP3 compatibility prerequisites, not qualification of the demo operator.

These tests exercise available pure APIs only. They deliberately do not invent
the pending loader/ledger/client interface or claim SQL/readback coverage.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operational_example import synthetic_scenario
from operational_records import OperationalError, canonical_bytes
from sql_migrations import check_artifact
from validate import validate_catalog


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "contracts/fixtures/supply-chain.catalog.json"


def canonical_oracle(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


class DemoPopulationCompatibilityTests(unittest.TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.getaddrinfo",
                       "subprocess.Popen", "subprocess.run", "sqlite3.connect",
                       "ctypes.CDLL"):
            self.enterContext(patch(
                target, side_effect=AssertionError("offline demo compatibility: " + target)))
        self.raw = CATALOG.read_bytes()
        self.catalog = json.loads(self.raw)

    def test_definitions_remain_exact_original_draft_not_a_release(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(),
                         "2510282f3d44af904ca70d0de906bfc9172c2ebf42df1b80bdcce711c1073363")
        before = deepcopy(self.catalog)
        validate_catalog(self.catalog)
        encoded = canonical_bytes(self.catalog)
        self.assertEqual(encoded, canonical_oracle(before))
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         "41e3d6a4712c6e0310f9de18f93ccaa8e69623ced9a5ef26597132a7fbf6602d")
        self.assertNotEqual(encoded, self.raw)
        self.assertEqual(self.catalog, before)
        self.assertEqual(
            (self.catalog["catalog_id"], self.catalog["catalog_version"],
             self.catalog["governance"]["status"]),
            ("quartermaster-supply-chain", "0.1.0", "draft"))
        for field in ("reviewed_by", "reviewed_at", "published_at"):
            self.assertIsNone(self.catalog["governance"][field])
        self.assertEqual(len(self.catalog["sources"]), 1)
        self.assertEqual(len(self.catalog["entity_types"]), 3)
        self.assertEqual(len(self.catalog["relationship_types"]), 2)
        definitions = self.catalog["entity_types"] + self.catalog["relationship_types"]
        self.assertEqual({d["id"]: len(d["properties"]) for d in definitions},
                         {"supplier": 1, "part": 2, "program": 1,
                          "supplies": 0, "requires": 2})

    def test_demo_draft_cannot_use_release_only_scenario_constructor(self):
        validator = Mock()
        before = deepcopy(self.catalog)
        with self.assertRaises(OperationalError) as caught:
            synthetic_scenario(
                self.catalog, validator=validator,
                store_generation="00000000-0000-4000-8000-000000000001")
        self.assertEqual(caught.exception.code, "release-unavailable")
        self.assertEqual(validator.mock_calls, [])
        self.assertEqual(self.catalog, before)
        self.assertEqual(CATALOG.read_bytes(), self.raw)

    def test_authoritative_catalog_validation_rejects_broken_demo_mappings(self):
        for fault in ("missing-key-mapping", "unknown-source",
                      "unknown-endpoint", "property-mapping-mismatch"):
            with self.subTest(fault=fault):
                document = deepcopy(self.catalog)
                edge = document["relationship_types"][0]
                if fault == "missing-key-mapping":
                    edge["source"]["key_columns"].clear()
                elif fault == "unknown-source":
                    edge["binding"]["source_id"] = "unregistered-source"
                elif fault == "unknown-endpoint":
                    edge["target"]["entity_type_id"] = "unregistered-entity"
                else:
                    document["entity_types"][0]["binding"]["property_columns"].clear()
                with self.assertRaises(ValueError):
                    validate_catalog(document)
        self.assertEqual(CATALOG.read_bytes(), self.raw)

    def test_shared_canonicalizer_preserves_order_types_and_exact_text(self):
        # Links and complete-key triples are ordered arrays, not sets. This
        # checks the reusable serializer, NOT the pending demo payload validator.
        original = {"key": [["source.id", "string", "A"],
                            ["target.id", "string", "B"]],
                    "payload": {"sole-source": True, "bom-quantity": 2,
                                "label": " e\u0301 "}}
        self.assertEqual(canonical_bytes(original), canonical_oracle(original))
        reordered = deepcopy(original)
        reordered["key"].reverse()
        self.assertNotEqual(canonical_bytes(original), canonical_bytes(reordered))
        changed = deepcopy(original)
        changed["payload"]["label"] = "\u00e9"
        self.assertNotEqual(canonical_bytes(original), canonical_bytes(changed))
        for number in (2.0, float("nan"), float("inf")):
            with self.subTest(number=number):
                changed = deepcopy(original)
                changed["payload"]["bom-quantity"] = number
                with self.assertRaises(OperationalError):
                    canonical_bytes(changed)

    def test_original_migration_bytes_and_activation_refusal_stay_unchanged(self):
        expected = {
            "0001_i2_direct_dependency.sql":
                "e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3",
            "0001_i2_direct_dependency.manifest.json":
                "cb5b925b41f25c0317425bf8f50b4d6ab3a7e2c2dceb4236ae3167686334fe08",
            "i2_schema_initialization.sql":
                "bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c",
            "i2_schema_initialization.manifest.json":
                "8e863d266f2ece7f14a22555da8e6217d8f69cc4553799dedcdc4414561bceb3",
        }
        artifacts = {}
        for name, digest in expected.items():
            with self.subTest(artifact=name):
                artifacts[name] = (ROOT / "migrations" / name).read_bytes()
                self.assertEqual(hashlib.sha256(artifacts[name]).hexdigest(), digest)
        options = {
            "sql_bytes": artifacts["0001_i2_direct_dependency.sql"],
            "manifest_bytes": artifacts["0001_i2_direct_dependency.manifest.json"],
        }
        assessment = check_artifact(**options)
        self.assertIs(assessment.execution_permitted, False)
        self.assertIs(assessment.activation_permitted, False)
        manifest = json.loads(options["manifest_bytes"])
        for flag in ("execution_permitted", "store_state_seeded",
                     "authenticated_use_permitted"):
            with self.subTest(activation_claim=flag):
                forged = {**manifest, flag: True}
                with self.assertRaises(OperationalError) as caught:
                    check_artifact(**{**options, "manifest_bytes": canonical_oracle(forged)})
                self.assertEqual(caught.exception.code, "migration-artifact-invalid")
