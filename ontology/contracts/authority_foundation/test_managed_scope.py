"""Witness admission regression: revision selectors also require history."""

from datetime import timedelta
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from uuid import UUID

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY / "contracts" / "managed"))

from test_af2 import OPERATOR, TENANT, c
from test_managed_operations import binding_document
from test_managed_native import NOW
from test_managed_store import GENERATION, TARGET, captured_programs
from managed_contracts import Subject
from ontology.authority_foundation.ontology_operations import Binding


class ManagedWitnessScopeTests(unittest.TestCase):
    def setUp(self):
        root = SimpleNamespace(
            epoch=UUID(GENERATION), manifest_hash="1" * 64,
            retained_genesis_checkpoint_hash="2" * 64,
            start=NOW - timedelta(hours=1), end=NOW + timedelta(hours=1))
        document = binding_document(root)
        document["scopes"][0]["history"] = False
        self.binding = c.parse(Binding, document)
        self.subject = Subject(tenant_id=str(TENANT), oid=str(OPERATOR),
                               actor_ref="test-only-actor", admission_fingerprint="a" * 64)
        self.record_target = {
            "dataset_uid": GENERATION, "record_uid": captured_programs()[0].record_uid,
        }

    def test_current_catalog_and_record_reads_remain_admitted_without_history_grant(self):
        self.binding.admit(self.subject, "ontology.read-catalog", TARGET)
        self.binding.admit(self.subject, "ontology.read-record", self.record_target)

    def test_exact_revision_selectors_cannot_bypass_history_false_via_current_read_operation_names(self):
        for operation, target in (
            ("ontology.read-catalog", TARGET | {"revision": 1}),
            ("ontology.read-record", self.record_target | {"revision": 1}),
            ("ontology.read-catalog", TARGET | {"revision": None}),
            ("ontology.read-record", self.record_target | {"revision": None}),
            ("ontology.read-catalog", TARGET | {"catalog_revision": 1}),
            ("ontology.read-record", self.record_target | {"record_revision": 1}),
            ("ontology.read-record", self.record_target | {"checkpoint": 17}),
            ("ontology.read-catalog-history", TARGET),
            ("ontology.read-record-history", self.record_target),
        ):
            with self.subTest(operation=operation, target=target):
                with self.assertRaises(c.Failure) as caught:
                    self.binding.admit(self.subject, operation, target)
                self.assertEqual((caught.exception.status, caught.exception.code),
                                 (403, "ontology-admission-denied"))

    def test_history_permission_does_not_replace_subject_admission_fingerprint(self):
        binding = self.binding.model_copy(update={
            "scopes": [self.binding.scopes[0].model_copy(update={"history": True})],
        })
        binding.admit(self.subject, "ontology.read-record", self.record_target | {"revision": 1})
        for changes in ({"oid": GENERATION}, {"admission_fingerprint": "0" * 64}):
            with self.subTest(changes=changes):
                with self.assertRaises(c.Failure) as caught:
                    binding.admit(self.subject.model_copy(update=changes), "ontology.read-record",
                                  self.record_target | {"revision": 1})
                self.assertEqual((caught.exception.status, caught.exception.code),
                                 (403, "ontology-admission-denied"))


if __name__ == "__main__":
    unittest.main()
