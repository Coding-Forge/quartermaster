"""SOURCE-DERIVED portable projections, never reconstructed private captures.

This deterministic test-fixture recipe consumes only the two approved portable
fixtures. It keeps all 123 original typed rows and their safe metadata. New raw
byte hashes identify THESE projections; original hashes are provenance only.
The executor supplies their independently computed pins for separate review.
No native/physical-item qualification or real import permission is manufactured.
"""

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_import import SourceMapping


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/managed-business"
SOURCE_BINDING = "66a5a5d72a1471ed79bb31d4588a7eee08b600e66aba8f9b8fb6020d9d5062fd"
SOURCE_UID = "00000000-0000-4000-8000-000000000101"
PROJECTION_NOTE = (
    "SOURCE-DERIVED PORTABLE TEST PROJECTION, not the original private raw "
    "envelope, a fresh SQL capture, physical Fabric item qualification, "
    "hosted authorization or target-import approval."
)


def uid(n):
    return f"00000000-0000-4000-8000-{n:012x}"


def encode(value):
    """Independent fixture encoding, not the application canonicalizer."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class PortableProjection:
    raw_manifest: bytes
    captures: dict[str, bytes]
    raw_fidelity: bytes


def projected_inputs():
    original = json.loads((FIXTURES / "actual-source-business-rows.json").read_text())
    fidelity = json.loads((FIXTURES / "actual-float64-provenance.json").read_text())
    captures, declared, logical_keys = {}, [], {}
    documents = {}
    for obj in original["objects"]:
        names = [c[0] for c in obj["columns"]]
        rows = [[deepcopy(original["typed_values"][index]) for index in row] for row in obj["rows"]]
        named = [dict(zip(names, row, strict=True)) for row in rows]
        # A capture-wide dataset/snapshot value must be evidenced by every row,
        # never replaced by "latest" or a separately invented default.
        versions = {row["DatasetVersion"]["value"] for row in named}
        snapshots = {row["AsOfDate"]["value"] for row in named}
        if len(versions) != 1 or snapshots != {original["snapshot"]}:
            raise AssertionError("Portable fixture has no single evidenced context for this object")
        document = {
            "format": "managed-source-derived-portable-capture-v1",
            "projection_note": PROJECTION_NOTE,
            "provenance": {
                "original_capture_sha256": obj["capture_sha256"],
                "original_manifest_sha256": original["capture_manifest_sha256"],
            },
            "schema": obj["schema"], "object": obj["object"],
            "source_binding_sha256": SOURCE_BINDING,
            "dataset_version": next(iter(versions)), "snapshot": original["snapshot"],
            "synthetic_only": original["synthetic_only"],
            "observed_at_utc": obj["observed_at_utc"], "row_count": obj["row_count"],
            "columns": [dict(zip(original["column_fields"], c, strict=True)) for c in obj["columns"]],
            "rows": rows,
        }
        documents[obj["object"]] = document
        raw = encode(document)
        captures[obj["object"]] = raw
        declared.append({"object": obj["object"], "bytes": len(raw), "sha256": sha(raw),
                         "rows": obj["row_count"]})
        logical_keys[obj["object"]] = deepcopy(obj["logical_keys"])
    manifest = {
        "format": "managed-source-derived-portable-manifest-v1",
        "projection_note": PROJECTION_NOTE,
        "original_manifest_sha256": original["capture_manifest_sha256"],
        "source_binding_sha256": SOURCE_BINDING,
        # These safe observations come from the supplied accepted source
        # manifest, not from assumptions about a UI caller or current SQL state.
        "all_null_duplicate_orphan_conflict_checks_zero": True,
        "source_database_matched": True,
        "physical_item_type_verified": False,
        "fabric_item_kind": "UNKNOWN",
        "atomic_snapshot_claimed": False, "explore_included": False, "gold_recalculated": False,
        "started_at_utc": "2026-12-18T17:20:16.199664+00:00",
        "completed_at_utc": "2026-12-18T17:20:46.173478+00:00",
        "actual_source_capture_files": declared,
        "logical_keys_within_source_object_dataset_snapshot": logical_keys,
    }
    raw_manifest = encode(manifest)
    supplier = documents["qm_silver_supplier"]
    supplier_names = [c["column_name"] for c in supplier["columns"]]
    supplier_rows = [dict(zip(supplier_names, row, strict=True)) for row in supplier["rows"]]
    descriptor = next(c for c in supplier["columns"] if c["column_name"] == "RiskScore")
    proofs = []
    for expected in fidelity["values"]:
        row = next(r for r in supplier_rows if r["SupplierId"]["value"] == expected["SupplierId"])
        if row["RiskScore"] != {"type": "float", "value": expected["captured_hex"]}:
            raise AssertionError("Accepted proof does not identify this exact actual captured value")
        proofs.append({
            "column": "RiskScore", "supplier_key": deepcopy(row["SupplierId"]),
            "dataset_version": deepcopy(row["DatasetVersion"]), "snapshot": deepcopy(row["AsOfDate"]),
            "binary64_network_order_hex": expected["bits"],
            # Retained results of the independently accepted original proof,
            # NOT inferred from this recipe or a float parser under test.
            "integer_derivation_matches_struct_pack": True,
            "unpack_to_float_hex_matches_original": True,
        })
    proof = {
        "format": "managed-source-derived-portable-fidelity-v1",
        "projection_note": PROJECTION_NOTE,
        "original_fidelity_proof_sha256": fidelity["proof_sha256"],
        "original_source_capture_sha256": fidelity["capture_sha256"],
        "original_source_manifest_sha256": fidelity["capture_manifest_sha256"],
        "source_capture_sha256": sha(captures["qm_silver_supplier"]),
        "source_manifest_sha256": sha(raw_manifest),
        "source_binding_sha256": SOURCE_BINDING,
        "source_object": "qm_silver_supplier", "source_schema": "dbo",
        "retained_actual_sql_descriptor": descriptor,
        "match_count": 4, "proofs": proofs,
        "original_captures_modified": False, "atomic_snapshot_claimed": False,
        "source_writes": 0, "fresh_sql_reads": 0, "azure_calls": 0,
    }
    return PortableProjection(raw_manifest=raw_manifest, captures=captures, raw_fidelity=encode(proof))


def source_mapping(*, manifest_pin, fidelity_pin):
    """Test composition supplies pins separately; never read admission from input."""
    original = json.loads((FIXTURES / "actual-source-business-rows.json").read_text())
    evidence_kinds = {
        "qm_gold_exposure_evidence": "exposure-evidence",
        "qm_gold_material_readiness_evidence": "material-readiness-evidence",
        "qm_gold_obsolescence_evidence": "obsolescence-evidence",
        "qm_gold_program_exposure": "program-exposure-evidence",
        "qm_gold_supplier_risk_evidence": "supplier-risk-evidence",
    }

    def direct(role, obj, key, local=None):
        return {"role": role, "object_name": obj, "key_columns": [(key, local or key)],
                "json_column": None, "array_path": []}

    def nested(role, obj, key, local, column):
        return {"role": role, "object_name": obj, "key_columns": [(key, local)],
                "json_column": column, "array_path": []}

    inputs = {
        "qm_gold_exposure_evidence": [
            direct("supplier", "qm_silver_supplier", "SupplierId"),
            direct("part", "qm_silver_part", "PartNumber"),
            direct("program", "qm_silver_program", "ProgramId"),
            direct("bom", "qm_silver_bom", "BOMId"),
        ],
        "qm_gold_material_readiness_evidence": [
            direct("demand", "qm_silver_program_demand", "DemandId"),
            direct("schedule-buffer", "qm_silver_schedule_buffer", "MilestoneId"),
            direct("part", "qm_silver_part", "PartNumber"),
            direct("bom", "qm_silver_bom", "BOMId"),
            nested("nested-inventory-balance", "qm_silver_inventory_balance", "InventoryId",
                   "inventory_id", "InventoryEvidence"),
            nested("nested-inventory-allocation", "qm_silver_inventory_allocation",
                   "InventoryAllocationId", "allocation_id", "InventoryEvidence"),
            nested("nested-purchase-order", "qm_silver_purchase_order", "PONumber",
                   "po_number", "PurchaseOrderEvidence"),
            nested("nested-po-allocation", "qm_silver_po_allocation", "SupplyAllocationId",
                   "allocation_id", "PurchaseOrderEvidence"),
        ],
        "qm_gold_obsolescence_evidence": [
            direct("part", "qm_silver_part", "PartNumber"),
            direct("bom", "qm_silver_bom", "BOMId"),
            direct("lifecycle", "qm_silver_part_lifecycle", "LifecycleRecordId"),
        ],
        "qm_gold_program_exposure": [
            direct("supplier", "qm_silver_supplier", "SupplierId"),
            direct("program", "qm_silver_program", "ProgramId"),
        ],
        "qm_gold_supplier_risk_evidence": [
            direct("part", "qm_silver_part", "PartNumber"),
            direct("bom", "qm_silver_bom", "BOMId"),
            nested("nested-risk-po", "qm_silver_purchase_order", "PONumber",
                   "po_number", "OpenPOEvidence"),
        ],
    }
    objects = []
    for index, obj in enumerate(original["objects"]):
        name = obj["object"]
        evidence = name in evidence_kinds
        relationship = name == "qm_silver_bom"
        objects.append({
            "object_schema": obj["schema"], "object_name": name,
            "disposition": "included", "reason": "Actual typed rows in this portable test projection.",
            "kind": "evidence" if evidence else "relationship" if relationship else "entity",
            "definition_uid": None if evidence else uid(300 + index),
            "definition_id": None if evidence else name.replace("_", "-"),
            "evidence_kind": evidence_kinds.get(name),
            "key_columns": deepcopy(obj["logical_keys"][0]),
            "property_columns": {c[0]: c[0] for c in obj["columns"]},
            "endpoints": [
                {"direction": "source", "object_name": "qm_silver_program",
                 "key_columns": [("ProgramId", "ProgramId")]},
                {"direction": "target", "object_name": "qm_silver_part",
                 "key_columns": [("PartNumber", "PartNumber")]},
            ] if relationship else [],
            "inputs": inputs.get(name, []),
            "visibility_rule_reference": "test-only-unqualified-visibility-reference-not-a-data-grant",
        })
    return SourceMapping.model_validate({
        "source_uid": SOURCE_UID, "tenant_uid": uid(102), "workspace_uid": uid(103),
        "source_id": "portable-source", "registry_id": "test-only-pinned-sql-objects",
        "registry_revision": 1,
        "physical_item_evidence_reference": "SQL objects evidenced; Fabric item kind UNKNOWN",
        "classification_evidence_reference": "actual-capture-synthetic-only",
        "mapping_approval_reference": "test-only-reviewed-projection-not-live-import-approval",
        "source_binding_sha256": SOURCE_BINDING,
        "capture_manifest_sha256": manifest_pin,
        "version_uid": uid(104), "catalog_revision": 1, "contract_uid": uid(105),
        "snapshot_uid": uid(106), "dataset_uid": uid(107), "ingest_uid": uid(108),
        "float64_admission_references": {"qm_silver_supplier": {
            "RiskScore": "source-float-fidelity-sha256:" + fidelity_pin,
        }},
        "objects": objects,
        "other_coverage": [
            {"source_uid": None, "disposition": "blocked", "reference": "Explore/Warehouse",
             "reason": "Unadmitted; no PartId-PartNumber mapping or both-source completeness claim."},
            {"source_uid": SOURCE_UID, "disposition": "blocked", "reference": "Fabric item kind",
             "reason": "UNKNOWN; kind-dependent mappings and authorization are not qualified."},
            {"source_uid": SOURCE_UID, "disposition": "blocked",
             "reference": "qm_gold_exposure_evidence.OpenPOEvidenceIds",
             "reason": "Eight actual scalar-array references retained verbatim; managed-link representation pending."},
        ],
    })
