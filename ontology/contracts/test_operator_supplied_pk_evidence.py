"""Synthetic-only tests for the separate operator PK-evidence contract."""

import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operator_supplied_pk_evidence as evidence
import source_catalog as sc


PROVENANCE = {
    "source": "operator-supplied-ssms",
    "asserted_origin": "actual-azure-sql-database",
    "schema_name": "SalesLT",
    "received_date": "2026-12-22",
    "identity_verification": "not-independently-verified",
}


def synthetic_document():
    """Return a valid payload using only generic synthetic PK identifiers."""
    return {
        "contract_version": evidence.CONTRACT_VERSION,
        "provenance": copy.deepcopy(PROVENANCE),
        "tables": [
            {
                "table_name": table_name,
                "constraint_name": "SyntheticConstraint",
                "members": [{"ordinal": 1, "column_name": "SyntheticColumn"}],
            }
            for table_name in sc.SALES_OBJECT_NAMES
        ],
    }


def encoded(document):
    return json.dumps(
        document, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


class OperatorSuppliedPkEvidenceTests(unittest.TestCase):
    def assert_rejected(self, payload, expected_code=None):
        with self.assertRaises(evidence.PkEvidenceError) as raised:
            evidence.validate_pk_evidence(payload)
        if expected_code is not None:
            self.assertEqual(raised.exception.code, expected_code)

    def test_valid_document_has_exact_nine_object_inventory(self):
        document = synthetic_document()
        result = evidence.validate_pk_evidence(encoded(document))
        self.assertEqual(
            {table["table_name"] for table in json.loads(result)["tables"]},
            set(sc.SALES_OBJECT_NAMES),
        )
        self.assertEqual(len(json.loads(result)["tables"]), 9)

    def test_duplicate_missing_and_extra_objects_are_rejected(self):
        duplicate = synthetic_document()
        duplicate["tables"][-1]["table_name"] = duplicate["tables"][0]["table_name"]

        missing = synthetic_document()
        missing["tables"].pop()

        extra = synthetic_document()
        extra["tables"].append({
            "table_name": "SyntheticExtraObject",
            "constraint_name": "SyntheticConstraint",
            "members": [{"ordinal": 1, "column_name": "SyntheticColumn"}],
        })

        for label, document in (
            ("duplicate", duplicate),
            ("missing", missing),
            ("extra", extra),
        ):
            with self.subTest(inventory_error=label):
                self.assert_rejected(encoded(document))

    def test_provenance_is_separate_and_not_independently_verified(self):
        result = evidence.validate_pk_evidence(encoded(synthetic_document()))
        provenance = json.loads(result)["provenance"]
        self.assertEqual(provenance, PROVENANCE)

        mirror_source = synthetic_document()
        mirror_source["provenance"]["source"] = "saleslt-mirror"
        mirror_claim = synthetic_document()
        mirror_claim["provenance"]["mirror_capture_id"] = (
            "12345678-1234-4234-8234-123456789abc"
        )
        for document in (mirror_source, mirror_claim):
            with self.subTest(provenance=document["provenance"]):
                self.assert_rejected(encoded(document))

    def test_received_date_must_be_real_zero_padded_calendar_date(self):
        for invalid_date in (
            "2026-2-03",
            "2026-02-30",
            "2026-12-22T00:00:00Z",
        ):
            document = synthetic_document()
            document["provenance"]["received_date"] = invalid_date
            with self.subTest(received_date=invalid_date):
                self.assert_rejected(encoded(document))

    def test_composite_member_ordinals_are_ordered_and_preserved(self):
        document = synthetic_document()
        document["tables"][0]["members"] = [
            {"ordinal": 1, "column_name": "SyntheticFirstColumn"},
            {"ordinal": 2, "column_name": "SyntheticSecondColumn"},
        ]
        result = evidence.validate_pk_evidence(encoded(document))
        self.assertEqual(
            json.loads(result)["tables"][0]["members"],
            document["tables"][0]["members"],
        )

        for ordinals in ((2, 1), (1, 3), (1, 1)):
            invalid = copy.deepcopy(document)
            invalid["tables"][0]["members"][0]["ordinal"] = ordinals[0]
            invalid["tables"][0]["members"][1]["ordinal"] = ordinals[1]
            with self.subTest(ordinals=ordinals):
                self.assert_rejected(encoded(invalid))

    def test_duplicate_missing_extra_and_empty_members_are_rejected(self):
        duplicate_columns = synthetic_document()
        duplicate_columns["tables"][0]["members"] = [
            {"ordinal": 1, "column_name": "SyntheticColumn"},
            {"ordinal": 2, "column_name": "syntheticcolumn"},
        ]
        missing_field = synthetic_document()
        missing_field["tables"][0]["members"][0].pop("column_name")
        extra_field = synthetic_document()
        extra_field["tables"][0]["members"][0]["synthetic_note"] = "test-only"
        empty_members = synthetic_document()
        empty_members["tables"][0]["members"] = []

        for label, document in (
            ("duplicate column", duplicate_columns),
            ("missing field", missing_field),
            ("extra field", extra_field),
            ("empty member list", empty_members),
        ):
            with self.subTest(member_error=label):
                self.assert_rejected(encoded(document))

    def test_sensitive_column_names_are_rejected_case_insensitively(self):
        for sensitive_name in ("PaSsWoRdHash", "ACCESSKEY", "SecretToken"):
            document = synthetic_document()
            document["tables"][0]["members"][0]["column_name"] = sensitive_name
            with self.subTest(column_name=sensitive_name):
                self.assert_rejected(
                    encoded(document), expected_code="invalid-sql-identifier"
                )

    def test_duplicate_json_keys_are_rejected_at_multiple_nesting_levels(self):
        payload = encoded(synthetic_document())
        duplicate_top_key = payload.replace(
            b'"contract_version":"operator-supplied-pk-evidence-1.0.0"',
            b'"contract_version":"operator-supplied-pk-evidence-1.0.0",'
            b'"contract_version":"operator-supplied-pk-evidence-1.0.0"',
            1,
        )
        duplicate_member_key = payload.replace(
            b'"column_name":"SyntheticColumn"',
            b'"column_name":"SyntheticColumn","column_name":"OtherSyntheticColumn"',
            1,
        )
        for duplicate_json in (duplicate_top_key, duplicate_member_key):
            with self.subTest(payload=duplicate_json[:80]):
                self.assert_rejected(
                    duplicate_json, expected_code="invalid-evidence-json"
                )

    def test_input_size_accepts_limit_and_rejects_one_byte_over(self):
        payload = encoded(synthetic_document())
        at_limit = payload + b" " * (sc.MAX_CAPTURE_BYTES - len(payload))
        self.assertEqual(len(at_limit), sc.MAX_CAPTURE_BYTES)
        self.assertTrue(evidence.validate_pk_evidence(at_limit))
        self.assert_rejected(
            at_limit + b" ",
            expected_code="invalid-evidence-json",
        )

    def test_validation_does_not_mutate_or_merge_mirror_capture(self):
        candidate = next(
            item for item in sc.candidate_inventory()
            if item.source_ref == sc.SALES_SOURCE
        )
        mirror_capture = sc.SourceCapture(
            capture_id="12345678-1234-4234-8234-123456789abc",
            source_ref=sc.SALES_SOURCE,
            source_scope=sc.SALES_SOURCE,
            captured_at="2026-12-22T10:00:00Z",
            capture_contract=sc.CAPTURE_CONTRACT,
            capture_method="offline-metadata-capture",
            capture_tool_version=sc.TOOL_VERSION,
            completeness="partial",
            objects=(
                sc.CapturedObject(
                    source_ref=candidate.source_ref,
                    object_ref=candidate.object_ref,
                    schema_name=candidate.schema_name,
                    object_name=candidate.object_name,
                    object_kind=sc.MetadataValue("known", "table"),
                    layer=candidate.layer,
                    admission="admitted",
                    completeness="partial",
                    columns=(),
                    primary_keys=(),
                    primary_key_capture_state="not-captured",
                    foreign_keys=(),
                    foreign_key_capture_state="not-captured",
                    exclusion_policy=("credential-columns-filtered",),
                    gaps=(),
                ),
            ),
        )
        artifact = sc.SourceCaptureArtifact.build(mirror_capture)
        original_capture_bytes = artifact.canonical_bytes

        supplied_payload = encoded(synthetic_document())
        validated_supplied_payload = evidence.validate_pk_evidence(supplied_payload)

        artifact.verify()
        self.assertEqual(artifact.canonical_bytes, original_capture_bytes)
        supplied_document = json.loads(validated_supplied_payload)
        self.assertEqual(set(supplied_document), {
            "contract_version", "provenance", "tables",
        })
        self.assertNotIn("capture_id", supplied_document)
        self.assertNotIn("source_ref", supplied_document)
        self.assertEqual(
            json.loads(original_capture_bytes)["objects"][0]["object_name"],
            candidate.object_name,
        )


if __name__ == "__main__":
    unittest.main()
