"""Offline 1.1 proposal shape regressions using the existing synthetic catalog."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from catalog_proposal import CatalogProposalError, check_proposal_shape
from validate import load_catalog, validate_catalog


FIXTURE = Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
LIMIT = 1_048_576


def encode(proposal):
    return json.dumps(proposal).encode("utf-8")


class CatalogProposalTests(unittest.TestCase):
    def setUp(self):
        self.legacy = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.proposal = deepcopy(self.legacy)
        self.proposal["schema_version"] = "1.1.0"
        self.proposal["proposal_kind"] = "offline-catalog-shape-only"
        self.proposal["sources"][0]["calculation_mode"] = "calculated"

    def assert_rejected(self, encoded):
        with self.assertRaisesRegex(CatalogProposalError, "^invalid-proposal$"):
            check_proposal_shape(encoded)

    def test_proposal_kind_is_required_and_exact(self):
        self.assertIsNone(check_proposal_shape(encode(self.proposal)))
        for value in ("catalog", "offline-catalog-shape-only ", "", None, 1):
            with self.subTest(value=value):
                proposal = deepcopy(self.proposal)
                proposal["proposal_kind"] = value
                self.assert_rejected(encode(proposal))
        del self.proposal["proposal_kind"]
        self.assert_rejected(encode(self.proposal))

    def test_calculated_requires_valid_version(self):
        self.assertIsNone(check_proposal_shape(encode(self.proposal)))
        for value in (None, "", "Invalid Version", 1, False, [], {}):
            with self.subTest(value=value):
                proposal = deepcopy(self.proposal)
                proposal["sources"][0]["calculation_version"] = value
                self.assert_rejected(encode(proposal))
        del self.proposal["sources"][0]["calculation_version"]
        self.assert_rejected(encode(self.proposal))

    def test_other_modes_require_explicit_null_and_mode_is_required(self):
        for mode in ("non-calculated", "unknown"):
            with self.subTest(mode=mode):
                proposal = deepcopy(self.proposal)
                source = proposal["sources"][0]
                source.update(calculation_mode=mode, calculation_version=None)
                self.assertIsNone(check_proposal_shape(encode(proposal)))
                for value in ("direct-dependency-v1", "", 0, False):
                    source["calculation_version"] = value
                    self.assert_rejected(encode(proposal))
                del source["calculation_version"]
                self.assert_rejected(encode(proposal))
        for mode in (None, "", "CALCULATED", "other", 0, False):
            with self.subTest(mode=mode):
                proposal = deepcopy(self.proposal)
                proposal["sources"][0]["calculation_mode"] = mode
                self.assert_rejected(encode(proposal))
        del self.proposal["sources"][0]["calculation_mode"]
        self.assert_rejected(encode(self.proposal))

    def test_every_source_must_satisfy_its_own_mode(self):
        other = deepcopy(self.proposal["sources"][0])
        other.update(id="other-source", calculation_mode="unknown", calculation_version=None)
        self.proposal["sources"].append(other)
        self.assertIsNone(check_proposal_shape(encode(self.proposal)))
        other["calculation_version"] = "some-version"
        self.assert_rejected(encode(self.proposal))

    def test_all_legacy_source_fields_remain_required_and_constrained(self):
        source_fields = (
            "id", "description", "connection_ref", "adapter", "authentication",
            "read_only", "snapshot", "dataset_version", "calculation_version",
        )
        for field in source_fields:
            with self.subTest(missing=field):
                proposal = deepcopy(self.proposal)
                del proposal["sources"][0][field]
                self.assert_rejected(encode(proposal))
        changes = (
            ("id", "Invalid ID"),
            ("description", " "),
            ("connection_ref", "invalid id"),
            ("adapter", "other"),
            ("authentication", "service-principal"),
            ("read_only", False),
            ("snapshot", {"column": "AsOfDate", "value": "2026-02-30"}),
            ("snapshot", {"column": "bad.column", "value": "2026-12-01"}),
            ("snapshot", {"column": "AsOfDate"}),
            ("dataset_version", "Invalid Version"),
        )
        for field, value in changes:
            with self.subTest(field=field, value=value):
                proposal = deepcopy(self.proposal)
                proposal["sources"][0][field] = value
                self.assert_rejected(encode(proposal))
        self.proposal["sources"][0]["connection_string"] = "not-allowed"
        self.assert_rejected(encode(self.proposal))

    def test_governance_is_draft_only_without_review_or_publication_values(self):
        self.assertIsNone(check_proposal_shape(encode(self.proposal)))
        for status in ("published", "retired", "other", None):
            with self.subTest(status=status):
                proposal = deepcopy(self.proposal)
                proposal["governance"]["status"] = status
                self.assert_rejected(encode(proposal))
        for field, value in (
            ("reviewed_by", "demo-reviewers"),
            ("reviewed_at", "2026-12-12T14:00:00Z"),
            ("published_at", "2026-12-12T14:01:00Z"),
        ):
            with self.subTest(field=field):
                proposal = deepcopy(self.proposal)
                proposal["governance"][field] = value
                self.assert_rejected(encode(proposal))
                del proposal["governance"][field]
                self.assert_rejected(encode(proposal))

    def test_local_schema_references_and_nested_constraints_without_network(self):
        schema_path = Path(__file__).parent / "catalog-proposal-1.1.schema.json"
        Draft202012Validator.check_schema(json.loads(schema_path.read_text(encoding="utf-8")))
        with patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("network forbidden")):
            self.assertIsNone(check_proposal_shape(encode(self.proposal)))
            for change in (
                lambda p: p.update(catalog_id="Invalid ID"),
                lambda p: p["governance"].update(owner_ref="Invalid ID"),
                lambda p: p["entity_types"][0]["binding"].update(object_name="bad.name"),
                lambda p: p["relationship_types"][0]["source"].update(entity_type_id="Invalid ID"),
            ):
                proposal = deepcopy(self.proposal)
                change(proposal)
                self.assert_rejected(encode(proposal))

    def test_shape_check_does_not_assert_catalog_cross_reference_semantics(self):
        self.proposal["entity_types"][0]["binding"]["source_id"] = "unresolved-source"
        self.assertIsNone(check_proposal_shape(encode(self.proposal)))

    def test_malformed_duplicate_and_nonfinite_json_are_rejected(self):
        valid = encode(self.proposal)
        source_id = json.dumps(self.proposal["sources"][0]["id"]).encode()
        cases = {
            "empty": b"",
            "truncated": valid[:-1],
            "trailing": valid + b"{}",
            "invalid utf8": b'{"name":"\xff"}',
            "duplicate root": valid.replace(
                b'"schema_version": "1.1.0"',
                b'"schema_version": "1.1.0", "schema_version": "1.1.0"', 1,
            ),
            "duplicate nested": valid.replace(
                b'"id": ' + source_id,
                b'"id": ' + source_id + b', "id": ' + source_id, 1,
            ),
            "NaN": valid.replace(b'"calculation_version": "direct-dependency-v1"', b'"calculation_version": NaN', 1),
            "Infinity": valid.replace(b'"calculation_version": "direct-dependency-v1"', b'"calculation_version": Infinity', 1),
            "negative Infinity": valid.replace(b'"calculation_version": "direct-dependency-v1"', b'"calculation_version": -Infinity', 1),
        }
        for label, payload in cases.items():
            with self.subTest(label=label):
                if label.startswith("duplicate") or "nfinity" in label or label == "NaN":
                    self.assertNotEqual(payload, valid)
                self.assert_rejected(payload)
        for value in (None, "{}", bytearray(valid)):
            with self.subTest(input_type=type(value).__name__):
                self.assert_rejected(value)

    def test_encoded_size_limit_includes_boundary(self):
        valid = encode(self.proposal)
        self.assertLess(len(valid), LIMIT)
        at_limit = valid + b" " * (LIMIT - len(valid))
        self.assertIsNone(check_proposal_shape(at_limit))
        self.assert_rejected(at_limit + b" ")

    def test_legacy_validator_accepts_fixture_but_rejects_all_proposal_modes(self):
        self.assertEqual(load_catalog(FIXTURE), self.legacy)
        for mode in ("calculated", "non-calculated", "unknown"):
            with self.subTest(mode=mode):
                proposal = deepcopy(self.proposal)
                proposal["sources"][0]["calculation_mode"] = mode
                if mode != "calculated":
                    proposal["sources"][0]["calculation_version"] = None
                self.assertIsNone(check_proposal_shape(encode(proposal)))
                with self.assertRaises(ValueError):
                    validate_catalog(proposal)


if __name__ == "__main__":
    unittest.main()
