"""Preparation of reviewed portable projections, not original private captures.

The separately reviewed portable-projection-pins.json is trusted composition;
no expected pin is obtained from a request, manifest field or verifier result.
Neither success here nor a reference string grants a UI caller program access.
"""

import base64
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_import import CaptureAdmission, CapturedFloat64Fidelity, prepare_dataset
from test_managed_portable_support import (
    FIXTURES, SOURCE_BINDING, PortableProjection, encode, projected_inputs, sha, source_mapping, uid,
)


EXPECTED_COUNTS = {
    "qm_silver_program": 3, "qm_silver_supplier": 4, "qm_silver_part": 8,
    "qm_silver_bom": 12, "qm_silver_purchase_order": 10, "qm_silver_part_lifecycle": 8,
    "qm_silver_inventory_balance": 5, "qm_silver_schedule_buffer": 5,
    "qm_silver_program_demand": 6, "qm_silver_inventory_allocation": 5,
    "qm_silver_po_allocation": 5, "qm_gold_exposure_evidence": 12,
    "qm_gold_material_readiness_evidence": 6, "qm_gold_obsolescence_evidence": 12,
    "qm_gold_program_exposure": 10, "qm_gold_supplier_risk_evidence": 12,
}


def oracle_digest(domain, value):
    return sha(("ontology." + domain + ".v1").encode("utf-8") + b"\x00" + encode(value))


class ManagedPreparationTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        pins = json.loads((FIXTURES / "portable-projection-pins.json").read_text())
        self.admission = CaptureAdmission(
            manifest_sha256=pins["manifest_sha256"],
            float64_fidelity_sha256=pins["float64_fidelity_sha256"],
        )
        self.portable = projected_inputs()
        self.assertEqual(sha(self.portable.raw_manifest), self.admission.manifest_sha256)
        self.assertEqual(sha(self.portable.raw_fidelity), self.admission.float64_fidelity_sha256)
        self.mapping = source_mapping(
            manifest_pin=self.admission.manifest_sha256,
            fidelity_pin=self.admission.float64_fidelity_sha256,
        )
        self.verifier = CapturedFloat64Fidelity(
            raw_fidelity_evidence=self.portable.raw_fidelity,
            raw_source_capture=self.portable.captures["qm_silver_supplier"],
            admission=self.admission,
        )

    def prepare(self, *, portable=None, mapping=None, admission=None, verifier="actual"):
        portable = portable or self.portable
        return prepare_dataset(
            raw_manifest=portable.raw_manifest, captures=portable.captures,
            mapping=mapping or self.mapping,
            admission=admission or self.admission,
            float64_verifier=self.verifier if verifier == "actual" else verifier,
        )

    def rejects(self, code, **kwargs):
        with self.assertRaises(ManagedError) as caught:
            self.prepare(**kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def reseal_negative(self, *, capture_change=None, manifest_change=None):
        """Trusted structural negative composition, never production admission.

        Explicitly pin altered envelope bytes so tests reach the semantic check
        beyond SHA validation. Business rows may ONLY be removed/duplicated;
        this helper does not fabricate replacement source facts or float proofs.
        """
        captures = dict(self.portable.captures)
        if capture_change:
            name, mutate = capture_change
            document = json.loads(captures[name])
            mutate(document)
            captures[name] = encode(document)
        manifest = json.loads(self.portable.raw_manifest)
        for entry in manifest["actual_source_capture_files"]:
            raw = captures[entry["object"]]
            entry["bytes"], entry["sha256"] = len(raw), sha(raw)
            entry["rows"] = json.loads(raw)["row_count"]
        if manifest_change:
            manifest_change(manifest)
        raw_manifest = encode(manifest)
        admission = CaptureAdmission(
            manifest_sha256=sha(raw_manifest),
            float64_fidelity_sha256=self.admission.float64_fidelity_sha256,
        )
        mapping = self.mapping.model_copy(update={"capture_manifest_sha256": admission.manifest_sha256})
        return {
            "portable": PortableProjection(raw_manifest=raw_manifest, captures=captures,
                                           raw_fidelity=self.portable.raw_fidelity),
            "mapping": mapping, "admission": admission,
        }

    def test_all_actual_rows_complete_keys_properties_and_hashes_reconcile_without_recalculation(self):
        prepared = self.prepare()
        self.assertEqual(len(prepared.records), 123)
        by_object = Counter(record.content["source_record"]["context"]["object"]
                            for record in prepared.records)
        self.assertEqual(dict(by_object), EXPECTED_COUNTS)
        self.assertEqual(Counter(record.identity["kind"] for record in prepared.records),
                         {"entity": 59, "relationship": 12, "evidence": 52})
        mapping_by_object = {obj.object_name: obj for obj in self.mapping.objects}
        expected_float = json.loads((FIXTURES / "actual-float64-provenance.json").read_text())
        bits = {value["SupplierId"]: value["bits"] for value in expected_float["values"]}
        actual_index = {
            (record.content["source_record"]["context"]["object"],
             tuple((key["name"], encode(key["value"])) for key in record.identity["key"])): record
            for record in prepared.records
        }
        for name, raw in self.portable.captures.items():
            captured = json.loads(raw)
            columns = [c["column_name"] for c in captured["columns"]]
            for cells in captured["rows"]:
                row = dict(zip(columns, cells, strict=True))
                properties = {}
                for column, cell in row.items():
                    if cell["type"] == "float":
                        value = {"t": "float64", "bits": bits[row["SupplierId"]["value"]]}
                    elif cell["type"] == "null":
                        value = {"t": "null"}
                    else:
                        tag = {"str": "string", "int": "integer", "bool": "boolean",
                               "date": "date"}[cell["type"]]
                        value = {"t": tag, "v": cell["value"]}
                    properties[column] = value
                key = [(column, properties[column]) for column in mapping_by_object[name].key_columns]
                record = actual_index[(name, tuple((column, encode(value)) for column, value in key))]
                self.assertEqual(record.content["properties"], properties)
                self.assertEqual(record.identity["key"],
                                 [{"name": column, "value": value} for column, value in key])
                self.assertEqual(record.identity_hash, oracle_digest("identity", record.identity))
                self.assertEqual(record.content_hash, oracle_digest("record-content", record.content))
                self.assertEqual(record.content["source_record"]["raw_capture_sha256"], sha(raw))
                self.assertEqual(record.content["validity"], {"known": False})
                self.assertEqual(record.content["calculation_run"]["availability"], "unavailable-not-evidenced")
        self.assertEqual(prepared.history_status, "baseline-only")
        self.assertTrue(prepared.history_gaps)

    def test_unknown_item_kind_sequential_capture_and_unadmitted_explore_caveats_survive(self):
        prepared = self.prepare()
        retained = json.loads(base64.b64decode(prepared.raw_manifest_base64))
        self.assertIs(retained["physical_item_type_verified"], False)
        self.assertEqual(retained["fabric_item_kind"], "UNKNOWN")
        self.assertIs(prepared.source_manifest["capture_atomic"], False)
        self.assertIs(prepared.source_manifest["hosted_obo_proven"], False)
        self.assertIs(prepared.source_manifest["gold_recalculated"], False)
        blocked = {coverage.reference: coverage for coverage in prepared.coverage
                   if coverage.disposition == "blocked"}
        self.assertIn("Explore/Warehouse", blocked)
        self.assertIn("UNKNOWN", blocked["Fabric item kind"].reason)
        self.assertIn("both-source", blocked["Explore/Warehouse"].reason)
        self.assertEqual(base64.b64decode(prepared.raw_manifest_base64), self.portable.raw_manifest)
        self.assertEqual({name: base64.b64decode(value)
                          for name, value in prepared.raw_captures_base64.items()}, self.portable.captures)

    def test_all_twelve_actual_bom_relationships_resolve_both_complete_typed_endpoints(self):
        prepared = self.prepare()
        targets = {
            (record.content["source_record"]["context"]["object"],
             record.identity["key"][0]["value"]["v"]): record.identity_hash
            for record in prepared.records
            if record.content["source_record"]["context"]["object"] in ("qm_silver_program", "qm_silver_part")
        }
        relationships = [record for record in prepared.records if record.identity["kind"] == "relationship"]
        self.assertEqual(len(relationships), 12)
        for record in relationships:
            props = record.content["properties"]
            self.assertEqual(record.endpoint_identities, {
                "source": targets[("qm_silver_program", props["ProgramId"]["v"])],
                "target": targets[("qm_silver_part", props["PartNumber"]["v"])],
            })

    def test_nested_object_references_resolve_and_scalar_array_references_are_not_fabricated(self):
        prepared = self.prepare()
        by_key = {
            (record.content["source_record"]["context"]["object"],
             record.identity["key"][0]["value"]["v"]): record
            for record in prepared.records
        }
        expected_nested = Counter()
        scalar_references = 0
        for record in prepared.records:
            name = record.content["source_record"]["context"]["object"]
            properties = record.content["properties"]
            expected = []
            if name == "qm_gold_material_readiness_evidence":
                for row in json.loads(properties["InventoryEvidence"]["v"]):
                    expected.extend([
                        ("nested-inventory-balance", by_key[("qm_silver_inventory_balance", row["inventory_id"])].identity_hash),
                        ("nested-inventory-allocation", by_key[("qm_silver_inventory_allocation", row["allocation_id"])].identity_hash),
                    ])
                for row in json.loads(properties["PurchaseOrderEvidence"]["v"]):
                    expected.extend([
                        ("nested-purchase-order", by_key[("qm_silver_purchase_order", row["po_number"])].identity_hash),
                        ("nested-po-allocation", by_key[("qm_silver_po_allocation", row["allocation_id"])].identity_hash),
                    ])
            elif name == "qm_gold_supplier_risk_evidence":
                expected.extend(
                    ("nested-risk-po", by_key[("qm_silver_purchase_order", row["po_number"])].identity_hash)
                    for row in json.loads(properties["OpenPOEvidence"]["v"])
                )
            elif name == "qm_gold_exposure_evidence":
                scalar_references += len(json.loads(properties["OpenPOEvidenceIds"]["v"]))
            actual = [(role, identity) for role, identity in record.input_identities if role.startswith("nested-")]
            self.assertEqual(Counter(actual), Counter(expected))
            expected_nested.update(role for role, _ in expected)
        self.assertEqual(expected_nested, {
            "nested-inventory-balance": 5, "nested-inventory-allocation": 5,
            "nested-purchase-order": 5, "nested-po-allocation": 5, "nested-risk-po": 8,
        })
        self.assertEqual(scalar_references, 8)
        self.assertTrue(any("OpenPOEvidenceIds" in row.reference and row.disposition == "blocked"
                            for row in prepared.coverage))

    def test_observation_handles_do_not_reidentify_records_or_change_mapping_meaning(self):
        baseline = self.prepare()
        changed = self.prepare(mapping=self.mapping.model_copy(update={
            "snapshot_uid": uid(900), "dataset_uid": uid(901), "ingest_uid": uid(902),
        }))
        self.assertEqual(baseline.mapping_hash, changed.mapping_hash)
        self.assertEqual([r.identity_hash for r in baseline.records], [r.identity_hash for r in changed.records])
        self.assertTrue(all(left.content_hash != right.content_hash
                            for left, right in zip(baseline.records, changed.records, strict=True)))

    def test_default_private_pins_do_not_implicitly_admit_portable_projections(self):
        with self.assertRaises(ManagedError) as caught:
            prepare_dataset(raw_manifest=self.portable.raw_manifest, captures=self.portable.captures,
                            mapping=self.mapping, float64_verifier=self.verifier)
        self.assertEqual(caught.exception.code, "capture-manifest-mismatch")
        wrong = CaptureAdmission(manifest_sha256="0" * 64,
                                 float64_fidelity_sha256=self.admission.float64_fidelity_sha256)
        self.rejects("capture-manifest-mismatch", admission=wrong)

    def test_fidelity_positive_cases_require_exact_column_capture_ordinal_repr_and_reference(self):
        capture = json.loads(self.portable.captures["qm_silver_supplier"])
        names = [c["column_name"] for c in capture["columns"]]
        descriptor = next(c for c in capture["columns"] if c["column_name"] == "RiskScore")
        expected = json.loads((FIXTURES / "actual-float64-provenance.json").read_text())["values"]
        for index, row in enumerate(capture["rows"]):
            named = dict(zip(names, row, strict=True))
            args = {
                "admission_reference": self.admission.float64_admission_reference,
                "source_binding_sha256": SOURCE_BINDING, "object_name": "qm_silver_supplier",
                "column": descriptor, "capture_sha256": sha(self.portable.captures["qm_silver_supplier"]),
                "row_ordinal": index, "retained_repr": named["RiskScore"]["value"],
            }
            self.assertEqual(self.verifier.verified_bits(**args), expected[index]["bits"])
            for changes in (
                {"admission_reference": "unqualified-reference"},
                {"capture_sha256": "0" * 64}, {"source_binding_sha256": "0" * 64},
                {"object_name": "qm_silver_part"}, {"row_ordinal": True},
                {"column": descriptor | {"precision": 24}},
                {"retained_repr": expected[(index + 1) % 4]["captured_hex"]},
            ):
                with self.subTest(index=index, changes=changes):
                    with self.assertRaises(ManagedError) as caught:
                        self.verifier.verified_bits(**(args | changes))
                    self.assertEqual(caught.exception.code, "float64-fidelity-unqualified")

    def test_float_attributes_require_fidelity_verifier_explicit_mapping_and_admission_reference(self):
        self.rejects("float64-fidelity-unqualified", verifier=None)
        reference_missing = self.mapping.model_copy(update={"float64_admission_references": {}})
        self.rejects("float64-fidelity-unqualified", mapping=reference_missing)
        objects = []
        for obj in self.mapping.objects:
            if obj.object_name == "qm_silver_supplier":
                properties = dict(obj.property_columns)
                del properties["RiskScore"]
                obj = obj.model_copy(update={"property_columns": properties})
            objects.append(obj)
        self.rejects("float64-fidelity-unqualified", mapping=self.mapping.model_copy(update={"objects": objects}))

    def test_changed_identity_synthetic_and_integrity_envelopes_fail_despite_explicit_negative_pins(self):
        cases = [
            ("capture-mismatch", self.reseal_negative(capture_change=(
                "qm_silver_program", lambda d: d.update(object="qm_silver_part")))),
            ("capture-mismatch", self.reseal_negative(capture_change=(
                "qm_silver_program", lambda d: d.update(synthetic_only=False)))),
            ("source-declaration-mismatch", self.reseal_negative(manifest_change=lambda d:
                d.update(all_null_duplicate_orphan_conflict_checks_zero=False))),
        ]
        for code, args in cases:
            with self.subTest(code=code):
                self.rejects(code, **args)

    def test_duplicate_actual_key_and_removed_endpoint_rows_are_rejected_without_new_business_facts(self):
        def duplicate(document):
            document["rows"].append(deepcopy(document["rows"][0]))
            document["row_count"] += 1

        self.rejects("source-key-conflict", **self.reseal_negative(
            capture_change=("qm_silver_program", duplicate)))

        def remove(document):
            document["rows"].pop(0)
            document["row_count"] -= 1

        self.rejects("source-orphan", **self.reseal_negative(capture_change=("qm_silver_part", remove)))
        objects = [obj.model_copy(update={"key_columns": ["RiskScore"]})
                   if obj.object_name == "qm_silver_supplier" else obj for obj in self.mapping.objects]
        self.rejects("source-key-unqualified", mapping=self.mapping.model_copy(update={"objects": objects}))

    def test_cross_object_identical_managed_identity_is_rejected_without_a_merge_policy(self):
        part = next(obj for obj in self.mapping.objects if obj.object_name == "qm_silver_part")
        objects = []
        for obj in self.mapping.objects:
            updates = {}
            if obj.object_name == "qm_silver_part_lifecycle":
                updates.update(
                    definition_uid=part.definition_uid, definition_id=part.definition_id,
                    # Actual declared alternate key, not an invented PartId.
                    key_columns=["PartNumber"],
                )
            # Keep every dependent reference consistent with that alternate
            # key. In particular, actual obsolescence rows contain PartNumber;
            # leaving their old LifecycleRecordId mapping would allow an
            # unrelated endpoint-key-invalid rejection to mask this regression.
            updates["inputs"] = [
                rule.model_copy(update={"key_columns": [("PartNumber", "PartNumber")]})
                if rule.object_name == "qm_silver_part_lifecycle" else rule
                for rule in obj.inputs
            ]
            objects.append(obj.model_copy(update=updates))
        with self.assertRaises(ManagedError) as caught:
            self.prepare(mapping=self.mapping.model_copy(update={"objects": objects}))
        self.assertEqual(caught.exception.status, 422)
        self.assertEqual(caught.exception.code, "duplicate-managed-identity")

    def test_different_canonical_identities_with_forced_digest_collision_still_reject(self):
        # Identity-hash fault injection only: raw admission SHA checks and
        # source values remain untouched. This is not a hash-gate bypass.
        import managed_import
        original_digest = managed_import.digest

        def collided(domain, value):
            return "e" * 64 if domain == "identity" else original_digest(domain, value)

        with patch("managed_import.digest", side_effect=collided):
            self.rejects("identity-hash-conflict")


if __name__ == "__main__":
    unittest.main()
