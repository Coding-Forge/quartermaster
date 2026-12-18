"""Public preparation admission gates, without private raw-file dependencies.

Positive preparation/fidelity-artifact construction is deliberately NOT faked:
the public portable rows are a curated projection, not the exact SHA-pinned raw
manifest/captures/proof required by these constructors. No hash check is patched
and no private envelope is reconstructed to manufacture a successful import.
"""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_import import CapturedFloat64Fidelity, SourceMapping, prepare_dataset


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/managed-business"


def uid(n):
    return f"00000000-0000-4000-8000-{n:012x}"


def mapping_document(fixture):
    # Explicit non-admission for captured objects. These test-only mapping
    # references confer neither source/program access nor import approval.
    return {
        "source_uid": uid(1), "tenant_uid": uid(2), "workspace_uid": uid(3),
        "source_id": "test-source", "registry_id": "test-only-registry", "registry_revision": 1,
        "physical_item_evidence_reference": "test-only-not-physical-qualification",
        "classification_evidence_reference": "test-only-synthetic-classification",
        "mapping_approval_reference": "test-only-not-an-approval",
        "source_binding_sha256": "a" * 64,
        "capture_manifest_sha256": fixture["capture_manifest_sha256"],
        "version_uid": uid(4), "catalog_revision": 1, "contract_uid": uid(5),
        "snapshot_uid": uid(6), "dataset_uid": uid(7), "ingest_uid": uid(8),
        "float64_admission_references": {},
        "objects": [{
            "object_schema": obj["schema"], "object_name": obj["object"],
            "disposition": "excluded", "reason": "Not admitted by this structural test mapping.",
            "kind": None, "definition_uid": None, "definition_id": None, "evidence_kind": None,
            "key_columns": [], "property_columns": {}, "endpoints": [], "inputs": [],
            "visibility_rule_reference": "",
        } for obj in fixture["objects"]],
        "other_coverage": [{
            "source_uid": None, "disposition": "blocked", "reference": "Explore/Warehouse",
            "reason": "Unadmitted; no invented key or cross-source PartId mapping.",
        }],
    }


class ManagedImportAdmissionTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.raw_fixture = (FIXTURES / "actual-source-business-rows.json").read_bytes()
        self.fixture = json.loads(self.raw_fixture)
        self.document = mapping_document(self.fixture)
        self.mapping = SourceMapping.model_validate(self.document)

    def test_portable_rows_are_not_mistaken_for_the_exact_qualified_raw_source_manifest(self):
        verifier = Mock()
        with self.assertRaises(ManagedError) as caught:
            prepare_dataset(raw_manifest=self.raw_fixture, captures={},
                            mapping=self.mapping, float64_verifier=verifier)
        self.assertEqual(caught.exception.code, "capture-manifest-mismatch")
        verifier.verified_bits.assert_not_called()

    def test_changed_manifest_hash_reference_cannot_admit_replacement_envelopes(self):
        for raw in (b"{}", self.raw_fixture + b"\n", self.raw_fixture[:-1]):
            with self.subTest(length=len(raw)):
                with self.assertRaises(ManagedError) as caught:
                    prepare_dataset(raw_manifest=raw, captures={}, mapping=self.mapping)
                self.assertEqual(caught.exception.code, "capture-manifest-mismatch")

    def test_preparation_revalidates_unmapped_visibility_before_touching_capture_or_fidelity(self):
        document = deepcopy(self.document)
        obj = next(o for o in document["objects"] if o["object_name"] == "qm_silver_program")
        obj.update(disposition="included", kind="entity", definition_uid=uid(20),
                   definition_id="program", key_columns=["ProgramId"],
                   property_columns={"program-id": "ProgramId"})
        # model_construct simulates a caller bypassing constructor validation;
        # prepare_dataset must revalidate instead of trusting an instance flag.
        invalid = self.mapping.model_copy(update={"objects": [
            type(self.mapping.objects[0]).model_construct(**o) for o in document["objects"]
        ]})
        verifier = Mock()
        with self.assertRaises(ManagedError) as caught:
            prepare_dataset(raw_manifest=self.raw_fixture, captures={}, mapping=invalid,
                            float64_verifier=verifier)
        self.assertEqual(caught.exception.code, "data-scope-unmapped")
        self.assertEqual(caught.exception.status, 403)
        verifier.verified_bits.assert_not_called()

    def test_captured_float_parser_or_reference_is_not_a_qualified_fidelity_artifact(self):
        safe_proof = (FIXTURES / "actual-float64-provenance.json").read_bytes()
        for proof in (safe_proof, b"{}", safe_proof + b"\n"):
            with self.subTest(length=len(proof)):
                with self.assertRaises(ManagedError) as caught:
                    CapturedFloat64Fidelity(
                        raw_fidelity_evidence=proof, raw_source_capture=self.raw_fixture)
                self.assertEqual(caught.exception.code, "float64-fidelity-unqualified")

    def test_declared_relationship_cannot_omit_an_endpoint_or_replace_it_with_unmapped_scope(self):
        document = deepcopy(self.document)
        obj = next(o for o in document["objects"] if o["object_name"] == "qm_silver_bom")
        obj.update(
            disposition="included", kind="relationship", definition_uid=uid(21),
            definition_id="requires", key_columns=["BOMId"],
            visibility_rule_reference="test-only-not-a-grant",
            endpoints=[{
                "direction": "source", "object_name": "qm_silver_program",
                "key_columns": [("ProgramId", "ProgramId")],
            }],
        )
        with self.assertRaises(ManagedError) as caught:
            SourceMapping.model_validate(document)
        self.assertEqual(caught.exception.code, "mapping-invalid")


if __name__ == "__main__":
    unittest.main()
