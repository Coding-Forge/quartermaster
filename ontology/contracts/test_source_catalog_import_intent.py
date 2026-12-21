"""Offline contract tests for the transient source-catalog import intent.

All facts passed to the implementation are caller-supplied synthetic schema
metadata. No source rows, fixtures, SQL, external services, or live adapters
are used.
"""

import copy
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_catalog as sc
import source_catalog_import_intent as intent


ROOT = Path(__file__).resolve().parents[2]
CONTRACT_SCHEMA = ROOT / "ontology" / "contracts" / (
    "source-catalog-import-intent-1.0.0.schema.json"
)
SALES = "saleslt-mirror"
LAKE = "quartermaster-lakehouse"
FIXED_TIME = "2026-12-21T12:34:56.123Z"

EXPECTED_SALES = {
    "Address", "Customer", "CustomerAddress", "Product", "ProductCategory",
    "ProductDescription", "ProductModelProductDescription", "SalesOrderDetail",
    "SalesOrderHeader",
}
EXPECTED_GOLD = {
    "qm_gold_exposure_evidence", "qm_gold_program_exposure",
    "qm_gold_obsolescence_evidence", "qm_gold_supplier_risk_evidence",
    "qm_gold_material_readiness_evidence",
}
EXPECTED_SILVER = {
    "qm_silver_supplier", "qm_silver_part", "qm_silver_program",
    "qm_silver_bom", "qm_silver_purchase_order", "qm_silver_part_lifecycle",
    "qm_silver_inventory_balance", "qm_silver_schedule_buffer",
    "qm_silver_program_demand", "qm_silver_inventory_allocation",
    "qm_silver_po_allocation",
}

# These are exactly the pinned direct-table links accepted by the implementation.
# They are supplied as caller evidence in tests; no links are inferred from names.
PINNED_NOTEBOOKS = {
    "fabric/notebooks/build_supplier_risk.ipynb": (
        "5c8199c78fe5e249b21e3724206ef829802a65075ef8d74819afa3f33e0cd07d",
        (
            ("qm_silver_part", "qm_gold_supplier_risk_evidence"),
            ("qm_silver_bom", "qm_gold_supplier_risk_evidence"),
            ("qm_silver_purchase_order", "qm_gold_supplier_risk_evidence"),
        ),
    ),
    "fabric/notebooks/build_material_readiness.ipynb": (
        "f0428ea9c27ed9e8e135b3d24db837f7e381498279f3044d8cf004eb9082fd81",
        (
            ("qm_silver_program", "qm_gold_material_readiness_evidence"),
            ("qm_silver_part", "qm_gold_material_readiness_evidence"),
            ("qm_silver_bom", "qm_gold_material_readiness_evidence"),
            ("qm_silver_purchase_order", "qm_gold_material_readiness_evidence"),
            ("qm_silver_inventory_balance", "qm_gold_material_readiness_evidence"),
            ("qm_silver_schedule_buffer", "qm_gold_material_readiness_evidence"),
            ("qm_silver_program_demand", "qm_gold_material_readiness_evidence"),
            ("qm_silver_inventory_allocation", "qm_gold_material_readiness_evidence"),
            ("qm_silver_po_allocation", "qm_gold_material_readiness_evidence"),
        ),
    ),
    "fabric/notebooks/build_obsolescence.ipynb": (
        "3f99da997533c90aa459d3c5db84f884a88c2750cba93c46b6fb94c03cba36f9",
        (
            ("qm_silver_part", "qm_gold_obsolescence_evidence"),
            ("qm_silver_bom", "qm_gold_obsolescence_evidence"),
        ),
    ),
    "fabric/notebooks/build_silver_gold.ipynb": (
        "5a85f808e410091f06f804248b932ab4e936ab4e87885f0cbd5b6bd48e5ccb90",
        (),
    ),
}


def metadata(state="known", value=None):
    return {"state": state, "value": value}


def synthetic_column(name="SyntheticColumn", ordinal=1):
    return {
        "ordinal": ordinal,
        "name": name,
        "native_type": metadata("known", "int"),
        "nullable": metadata("known", False),
        "length": metadata("known", None),
        "precision": metadata("known", 10),
        "scale": metadata("known", 0),
        "collation": metadata("known", None),
        "character_semantics": metadata("known", None),
    }


def key_fact(constraint_ref, columns, *, state="enabled"):
    return {
        "constraint_ref": metadata("known", constraint_ref),
        "columns": list(columns),
        "declaration_state": "declared",
        "constraint_state": metadata("known", state),
    }


def candidate_ref(source, name):
    schema = "SalesLT" if source == SALES else "dbo"
    return sc.object_ref(source, schema, name)


def captured_object(source, name, **overrides):
    """Make supplied schema facts only; the neutral column name has no semantics."""
    candidate = next(
        item for item in sc.candidate_inventory()
        if item.source_ref == source and item.object_name == name
    )
    value = {
        "source_ref": source,
        "object_ref": candidate.object_ref,
        "schema_name": candidate.schema_name,
        "object_name": candidate.object_name,
        "object_kind": metadata("known", "table"),
        "layer": candidate.layer,
        "admission": "admitted",
        "completeness": "complete",
        "columns": [synthetic_column()],
        # Complete + empty means the caller verified an empty declaration set.
        "primary_keys": [],
        "primary_key_capture_state": "complete",
        "unique_keys": [],
        "unique_key_capture_state": "complete",
        "foreign_keys": [],
        "foreign_key_capture_state": "complete",
        "exclusion_policy": ["credential-columns-filtered"],
        "gaps": [],
    }
    value.update(overrides)
    return value


def capture_document(source, objects, *, capture_id=None, captured_at=FIXED_TIME):
    return {
        "capture_id": capture_id or (
            "12345678-1234-4234-8234-123456789abc"
            if source == SALES else "22345678-1234-4234-8234-123456789abc"
        ),
        "source_ref": source,
        "source_scope": source,
        "captured_at": captured_at,
        "capture_contract": "source-capture-2.0.0",
        "capture_method": "caller-supplied-synthetic-metadata",
        "capture_tool_version": "synthetic-test/2.7",
        "completeness": "complete",
        "objects": objects,
    }


def encode(document, *, pretty=False):
    separators = (", ", ": ") if pretty else (",", ":")
    return json.dumps(
        document, sort_keys=not pretty, separators=separators,
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def all_candidate_objects():
    by_source = {SALES: [], LAKE: []}
    for candidate in sc.candidate_inventory():
        by_source[candidate.source_ref].append(
            captured_object(candidate.source_ref, candidate.object_name)
        )
    return by_source


def baseline_documents(*, mapping_links=None, captured_at=FIXED_TIME):
    objects = all_candidate_objects()
    captures = (
        encode(capture_document(SALES, objects[SALES], captured_at=captured_at)),
        encode(capture_document(LAKE, objects[LAKE], captured_at=captured_at)),
    )
    evidence = mapping_document(mapping_links)
    return captures, encode(evidence)


def expected_pinned_links():
    return {
        (candidate_ref(LAKE, source_name), candidate_ref(LAKE, output_name),
         notebook_ref, digest)
        for notebook_ref, (digest, links) in PINNED_NOTEBOOKS.items()
        for source_name, output_name in links
    }


def mapping_document(links=None):
    """Encode the explicitly supplied subset of the pinned evidence."""
    supplied = expected_pinned_links() if links is None else set(links)
    notebooks = []
    for notebook_ref, (digest, _links) in PINNED_NOTEBOOKS.items():
        selected = sorted(
            (source_ref, output_ref)
            for source_ref, output_ref, ref, _digest in expected_pinned_links()
            if ref == notebook_ref
            and (source_ref, output_ref, ref, digest) in supplied
        )
        if selected or notebook_ref == "fabric/notebooks/build_silver_gold.ipynb":
            notebooks.append({
                "notebook_ref": notebook_ref,
                "notebook_sha256": digest,
                "direct_table_links": [
                    {"input_object_ref": source_ref, "output_object_ref": output_ref}
                    for source_ref, output_ref in selected
                ],
            })
    return {
        "mapping_contract": "source-catalog-lineage-evidence-1.0.0",
        "notebooks": notebooks,
    }


def object_from(document, source, name):
    ref = candidate_ref(source, name)
    return next(
        item for item in document["candidate_objects"]
        if item["object_ref"] == ref
    )


def prepare(captures=None, mapping=None):
    if captures is None and mapping is None:
        captures, mapping = baseline_documents()
    return intent.prepare_import_intent(captures, mapping)


class SourceCatalogImportIntentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(CONTRACT_SCHEMA.read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )

    def assert_error_code(self, expected, captures, mapping):
        with self.assertRaises(intent.ImportIntentError) as raised:
            prepare(captures, mapping)
        self.assertEqual(raised.exception.code, expected)

    def test_exact_candidate_allowlists_and_pinned_direct_lineage(self):
        inventory = sc.candidate_inventory()
        actual = {
            (item.source_ref, item.schema_name, item.object_name, item.layer)
            for item in inventory
        }
        expected = (
            {(SALES, "SalesLT", name, "saleslt-mirror") for name in EXPECTED_SALES}
            | {(LAKE, "dbo", name, "gold") for name in EXPECTED_GOLD}
            | {(LAKE, "dbo", name, "silver") for name in EXPECTED_SILVER}
        )
        self.assertEqual(actual, expected)
        result = prepare()
        document = result.document
        self.assertEqual(len(document["candidate_objects"]), 25)
        self.assertEqual(
            {item["object_ref"] for item in document["candidate_objects"]},
            {candidate.object_ref for candidate in inventory},
        )
        actual_links = {
            (
                link["source_object_ref"], link["output_object_ref"],
                link["evidence"]["notebook_ref"],
                link["evidence"]["notebook_sha256"],
            )
            for link in document["lineage"]
        }
        self.assertEqual(actual_links, expected_pinned_links())
        self.assertEqual(len(actual_links), 14)
        self.assertTrue(all(
            link["relation_kind"] == "notebook-derived-from"
            and link["completeness"] == "complete"
            for link in document["lineage"]
        ))
        self.assertEqual(
            object_from(document, LAKE, "qm_silver_supplier")["admission"],
            "unresolved",
        )
        self.assertEqual(
            object_from(document, LAKE, "qm_silver_part_lifecycle")["admission"],
            "unresolved",
        )
        self.assertEqual(self.validator.is_valid(document), True)
        self.assertEqual(
            self.validator.is_valid(json.loads(baseline_documents()[0][0])),
            True,
        )
        self.assertEqual(
            self.validator.is_valid(json.loads(baseline_documents()[0][1])),
            True,
        )

    def test_candidate_and_lineage_allowlists_reject_unapproved_inputs(self):
        forbidden = captured_object(SALES, "Customer")
        forbidden.update({
            "object_ref": sc.object_ref(SALES, "SalesLT", "ProductModel"),
            "object_name": "ProductModel",
        })
        capture = capture_document(SALES, [forbidden])
        with self.assertRaises(intent.ImportIntentError) as outside_scope:
            prepare(
                (encode(capture),),
                encode(mapping_document()),
            )
        self.assertEqual(outside_scope.exception.code, "candidate-outside-allowlist")

        illegal_link = (
            candidate_ref(LAKE, "qm_silver_supplier"),
            candidate_ref(LAKE, "qm_gold_supplier_risk_evidence"),
            "fabric/not-pinned.ipynb",
            "0" * 64,
        )
        mapping = {
            "mapping_contract": "source-catalog-lineage-evidence-1.0.0",
            "notebooks": [{
                "notebook_ref": illegal_link[2],
                "notebook_sha256": illegal_link[3],
                "direct_table_links": [{
                    "input_object_ref": illegal_link[0],
                    "output_object_ref": illegal_link[1],
                }],
            }],
        }
        captures, _ = baseline_documents()
        with self.assertRaises(intent.ImportIntentError) as unpinned:
            prepare(captures, encode(mapping))
        self.assertEqual(unpinned.exception.code, "notebook-outside-pinned-set")

    def test_v1_capture_compatibility_preserves_exact_supplied_bytes(self):
        # This is an independently authored synthetic v1 document, not a
        # historical capture or a read of any checked-in capture bytes.
        legacy = {
            "capture_id": "32345678-1234-4234-8234-123456789abc",
            "source_ref": SALES,
            "source_scope": SALES,
            "captured_at": FIXED_TIME,
            "capture_contract": "source-capture-1.0.0",
            "capture_method": "supplied-metadata-import",
            "capture_tool_version": "ontology-source-catalog/1.0.0",
            "completeness": "complete",
            "objects": [{
                "source_ref": SALES,
                "object_ref": candidate_ref(SALES, "Customer"),
                "schema_name": "SalesLT",
                "object_name": "Customer",
                "object_kind": metadata("known", "table"),
                "layer": "saleslt-mirror",
                "admission": "admitted",
                "completeness": "complete",
                "columns": [synthetic_column()],
                "primary_keys": [],
                "primary_key_capture_state": "complete",
                "foreign_keys": [],
                "foreign_key_capture_state": "complete",
                "exclusion_policy": ["credential-columns-filtered"],
                "gaps": [],
            }] + [
                {
                    key: value
                    for key, value in captured_object(SALES, name).items()
                    if key not in {"unique_keys", "unique_key_capture_state"}
                }
                for name in sorted(EXPECTED_SALES - {"Customer"})
            ],
        }
        original_bytes = encode(legacy, pretty=True)
        snapshot = bytes(original_bytes)
        captures, mapping = baseline_documents()
        documents = (original_bytes, captures[1])
        parsed = prepare(documents, mapping).document
        supplied = next(
            item for item in parsed["provenance"]["captures"]
            if item["source_ref"] == SALES
        )
        self.assertEqual(supplied["capture_contract"], "source-capture-1.0.0")
        self.assertEqual(supplied["capture_id"], legacy["capture_id"])
        self.assertEqual(supplied["captured_at"], FIXED_TIME)
        self.assertEqual(
            supplied["input_sha256"], hashlib.sha256(original_bytes).hexdigest()
        )
        self.assertEqual(original_bytes, snapshot)
        self.assertTrue(self.validator.is_valid(parsed))
        self.assertEqual(parsed["outcome"], "blocked")
        sales_objects = [
            item for item in parsed["candidate_objects"]
            if item["source_ref"] == SALES
        ]
        self.assertEqual(
            {item["object_name"] for item in sales_objects}, EXPECTED_SALES
        )
        self.assertTrue(all(
            item["admission"] == "unresolved"
            and item["unique_key_capture_state"] == "not-captured"
            for item in sales_objects
        ))
        sales_refs = {item["object_ref"] for item in sales_objects}
        self.assertTrue(all(
            any(
                gap["code"] == "unique-key-capture-incomplete"
                and gap["object_ref"] == ref
                and gap["member_path"] == "unique_keys"
                for gap in parsed["gaps"]
            )
            for ref in sales_refs
        ))
        customer = object_from(parsed, SALES, "Customer")
        self.assertEqual(customer["primary_key_capture_state"], "complete")
        self.assertEqual(customer["unique_key_capture_state"], "not-captured")
        self.assertEqual(customer["foreign_key_capture_state"], "complete")
        self.assertEqual(customer["completeness"], "partial")

    def test_v2_composite_pk_unique_key_and_fk_identity_are_ordered_and_resolved(self):
        target = captured_object(
            SALES,
            "Address",
            columns=[
                synthetic_column("SyntheticA", 1),
                synthetic_column("SyntheticB", 2),
            ],
            primary_keys=[
                key_fact("pk.synthetic.address", ("SyntheticA", "SyntheticB"))
            ],
            unique_keys=[
                key_fact("uq.synthetic.address", ("SyntheticB", "SyntheticA"))
            ],
        )
        source = captured_object(
            SALES,
            "CustomerAddress",
            columns=[
                synthetic_column("SyntheticLeft", 1),
                synthetic_column("SyntheticRight", 2),
            ],
            foreign_keys=[{
                "constraint_ref": metadata("known", "fk.synthetic.address"),
                "source_object_ref": candidate_ref(SALES, "CustomerAddress"),
                "source_columns": ["SyntheticLeft", "SyntheticRight"],
                "target_object_ref": candidate_ref(SALES, "Address"),
                "target_columns": ["SyntheticB", "SyntheticA"],
                "target_constraint_ref": metadata("known", "uq.synthetic.address"),
                "declaration_state": "declared",
                "constraint_state": metadata("known", "enabled"),
            }],
        )
        objects = all_candidate_objects()
        objects[SALES] = [
            source if item["object_name"] == "CustomerAddress"
            else target if item["object_name"] == "Address" else item
            for item in objects[SALES]
        ]
        docs = (
            encode(capture_document(SALES, objects[SALES])),
            encode(capture_document(LAKE, objects[LAKE])),
        )
        document = prepare(docs, encode(mapping_document())).document
        target_result = object_from(document, SALES, "Address")
        self.assertEqual(
            target_result["primary_keys"][0]["columns"],
            ["SyntheticA", "SyntheticB"],
        )
        self.assertEqual(
            target_result["unique_keys"][0]["columns"],
            ["SyntheticB", "SyntheticA"],
        )
        foreign = object_from(document, SALES, "CustomerAddress")
        self.assertEqual(len(foreign["foreign_keys"]), 1)
        self.assertEqual(
            foreign["foreign_keys"][0]["target_constraint_ref"],
            metadata("known", "uq.synthetic.address"),
        )
        self.assertEqual(foreign["foreign_key_eligibility"][0]["eligibility"],
                         "eligible")
        self.assertEqual(
            foreign["foreign_key_eligibility"][0]["target_columns"],
            ["SyntheticB", "SyntheticA"],
        )

    def test_fk_identity_order_target_and_complete_endpoint_checks(self):
        cases = (
            ("wrong constraint identity", "pk.synthetic.address",
             ["SyntheticA", "SyntheticB"], "complete", True, "unresolved"),
            ("wrong target order", "uq.synthetic.address",
             ["SyntheticA", "SyntheticB"], "complete", True, "unresolved"),
            ("partial endpoint", "uq.synthetic.address",
             ["SyntheticB", "SyntheticA"], "partial", True, "unresolved"),
            ("missing endpoint", "uq.synthetic.address",
             ["SyntheticB", "SyntheticA"], "complete", False, "unresolved"),
        )
        for (label, target_identity, target_columns, target_state,
             include_target, expected) in cases:
            with self.subTest(case=label):
                target = captured_object(
                    SALES, "Address",
                    completeness=target_state,
                    columns=[
                        synthetic_column("SyntheticA", 1),
                        synthetic_column("SyntheticB", 2),
                    ],
                    unique_keys=[
                        key_fact("uq.synthetic.address",
                                 ("SyntheticB", "SyntheticA"))
                    ],
                    unique_key_capture_state=(
                        "partial" if target_state == "partial" else "complete"
                    ),
                )
                source = captured_object(
                    SALES, "CustomerAddress",
                    columns=[
                        synthetic_column("SyntheticLeft", 1),
                        synthetic_column("SyntheticRight", 2),
                    ],
                    foreign_keys=[{
                        "constraint_ref": metadata("known", "fk.synthetic.address"),
                        "source_object_ref": candidate_ref(SALES, "CustomerAddress"),
                        "source_columns": ["SyntheticLeft", "SyntheticRight"],
                        "target_object_ref": candidate_ref(SALES, "Address"),
                        "target_columns": target_columns,
                        "target_constraint_ref": metadata("known", target_identity),
                        "declaration_state": "declared",
                        "constraint_state": metadata("known", "enabled"),
                    }],
                )
                objects = all_candidate_objects()
                objects[SALES] = [
                    source if item["object_name"] == "CustomerAddress"
                    else target if item["object_name"] == "Address" and include_target
                    else item for item in objects[SALES]
                    if include_target or item["object_name"] != "Address"
                ]
                docs = (
                    encode(capture_document(SALES, objects[SALES])),
                    encode(capture_document(LAKE, objects[LAKE])),
                )
                document = prepare(docs, encode(mapping_document())).document
                resolution = object_from(
                    document, SALES, "CustomerAddress"
                )["foreign_key_eligibility"][0]
                self.assertEqual(resolution["eligibility"], expected)
                self.assertTrue(any(
                    gap["code"] == "foreign-key-target-unresolved"
                    and gap["object_ref"] == candidate_ref(SALES, "CustomerAddress")
                    for gap in document["gaps"]
                ))

    def test_complete_empty_partial_and_missing_are_distinct(self):
        captures, mapping = baseline_documents()
        complete_empty = prepare(captures, mapping).document
        customer = object_from(complete_empty, SALES, "Customer")
        self.assertEqual(customer["primary_keys"], [])
        self.assertEqual(customer["primary_key_capture_state"], "complete")
        self.assertEqual(customer["completeness"], "complete")

        partial_objects = all_candidate_objects()
        partial_objects[SALES] = [
            captured_object(
                SALES, "Customer",
                primary_key_capture_state="partial",
                completeness="partial",
            ) if item["object_name"] == "Customer" else item
            for item in partial_objects[SALES]
        ]
        partial_captures = (
            encode(capture_document(SALES, partial_objects[SALES])),
            captures[1],
        )
        partial = prepare(partial_captures, mapping).document
        self.assertEqual(object_from(partial, SALES, "Customer")["completeness"],
                         "partial")
        self.assertTrue(any(
            gap["code"] == "primary-key-capture-incomplete"
            and gap["object_ref"] == candidate_ref(SALES, "Customer")
            for gap in partial["gaps"]
        ))

        missing_objects = all_candidate_objects()
        missing_objects[SALES] = [
            item for item in missing_objects[SALES]
            if item["object_name"] != "Customer"
        ]
        missing_captures = (
            encode(capture_document(SALES, missing_objects[SALES])),
            captures[1],
        )
        missing = prepare(missing_captures, mapping).document
        self.assertEqual(object_from(missing, SALES, "Customer")["completeness"],
                         "unavailable")
        self.assertTrue(any(
            gap["code"] == "object-not-captured"
            and gap["object_ref"] == candidate_ref(SALES, "Customer")
            for gap in missing["gaps"]
        ))

    def test_missing_required_saleslt_and_gold_objects_block_whole_preparation(self):
        cases = (
            (SALES, "Customer"),
            (LAKE, "qm_gold_supplier_risk_evidence"),
        )
        for source, name in cases:
            with self.subTest(source=source, object=name):
                captures, mapping = baseline_documents()
                documents = [json.loads(raw) for raw in captures]
                capture_index = 0 if source == SALES else 1
                documents[capture_index]["objects"] = [
                    obj for obj in documents[capture_index]["objects"]
                    if obj["object_name"] != name
                ]
                supplied = list(captures)
                supplied[capture_index] = encode(documents[capture_index])

                document = prepare(tuple(supplied), mapping).document
                ref = candidate_ref(source, name)
                self.assertEqual(
                    [
                        gap for gap in document["gaps"]
                        if gap["object_ref"] == ref
                    ],
                    [{
                        "code": "object-not-captured",
                        "object_ref": ref,
                        "member_path": "object",
                    }],
                )
                self.assertEqual(document["outcome"], "blocked")
                self.assertEqual(
                    object_from(document, source, name)["admission"],
                    "unresolved",
                )

    def test_missing_required_supplied_primary_key_fact_blocks_preparation(self):
        objects = all_candidate_objects()
        objects[SALES] = [
            captured_object(
                SALES,
                "Customer",
                primary_key_capture_state="partial",
            ) if obj["object_name"] == "Customer" else obj
            for obj in objects[SALES]
        ]
        captures = (
            encode(capture_document(SALES, objects[SALES])),
            encode(capture_document(LAKE, objects[LAKE])),
        )
        ref = candidate_ref(SALES, "Customer")

        document = prepare(captures, encode(mapping_document())).document

        self.assertEqual(
            [
                gap for gap in document["gaps"]
                if gap["object_ref"] == ref
            ],
            [{
                "code": "primary-key-capture-incomplete",
                "object_ref": ref,
                "member_path": "primary_keys",
            }],
        )
        self.assertEqual(document["outcome"], "blocked")
        self.assertEqual(
            object_from(document, SALES, "Customer")["admission"],
            "unresolved",
        )

    def test_unresolved_required_foreign_key_endpoint_blocks_preparation(self):
        target = captured_object(
            SALES,
            "Address",
            columns=[synthetic_column("SyntheticTarget", 1)],
            # The endpoint exists, but its supplied key inventory does not
            # establish the key identity declared by the foreign key.
            unique_keys=[],
        )
        source = captured_object(
            SALES,
            "CustomerAddress",
            columns=[synthetic_column("SyntheticSource", 1)],
            foreign_keys=[{
                "constraint_ref": metadata("known", "fk.synthetic.address"),
                "source_object_ref": candidate_ref(SALES, "CustomerAddress"),
                "source_columns": ["SyntheticSource"],
                "target_object_ref": candidate_ref(SALES, "Address"),
                "target_columns": ["SyntheticTarget"],
                "target_constraint_ref": metadata(
                    "known", "uq.synthetic.address"
                ),
                "declaration_state": "declared",
                "constraint_state": metadata("known", "enabled"),
            }],
        )
        objects = all_candidate_objects()
        objects[SALES] = [
            source if obj["object_name"] == "CustomerAddress"
            else target if obj["object_name"] == "Address"
            else obj
            for obj in objects[SALES]
        ]
        captures = (
            encode(capture_document(SALES, objects[SALES])),
            encode(capture_document(LAKE, objects[LAKE])),
        )
        ref = candidate_ref(SALES, "CustomerAddress")

        document = prepare(captures, encode(mapping_document())).document

        self.assertEqual(
            [
                gap for gap in document["gaps"]
                if gap["object_ref"] == ref
            ],
            [{
                "code": "foreign-key-target-unresolved",
                "object_ref": ref,
                "member_path": "foreign_keys",
            }],
        )
        self.assertEqual(document["outcome"], "blocked")
        self.assertEqual(
            object_from(document, SALES, "CustomerAddress")[
                "foreign_key_eligibility"
            ][0]["eligibility"],
            "unresolved",
        )

    def test_column_ordinals_must_be_unique_and_contiguous_from_one(self):
        malformed_ordinals = (
            ("duplicate", (1, 1), "duplicate-column-ordinal"),
            ("gapped", (1, 3), "columns-not-contiguous"),
            ("descending", (2, 1), "columns-not-contiguous"),
        )
        for label, ordinals, expected_error_code in malformed_ordinals:
            with self.subTest(ordinals=label):
                obj = captured_object(
                    SALES,
                    "Customer",
                    columns=[
                        synthetic_column(f"SyntheticColumn{index}", ordinal)
                        for index, ordinal in enumerate(ordinals, start=1)
                    ],
                )
                with self.assertRaises(intent.ImportIntentError) as raised:
                    prepare(
                        (
                            encode(capture_document(SALES, [obj])),
                            encode(capture_document(LAKE, [])),
                        ),
                        encode(mapping_document()),
                    )
                self.assertEqual(raised.exception.code, expected_error_code)

    def test_credential_fields_are_filtered_before_model_and_whole_facts_unresolved(self):
        credential_column = synthetic_column("PasswordHash", 2)
        # Deliberately malformed facets on the excluded field prove that the
        # field is discarded before normal column validation.
        credential_column["native_type"] = metadata("known", "not-a-sql-type")
        obj = captured_object(
            SALES, "Customer",
            columns=[synthetic_column("SyntheticColumn", 1), credential_column],
            primary_keys=[
                key_fact("pk.synthetic.filtered",
                         ("SyntheticColumn", "PasswordHash"))
            ],
            foreign_keys=[{
                "constraint_ref": metadata("known", "fk.synthetic.filtered"),
                "source_object_ref": candidate_ref(SALES, "Customer"),
                "source_columns": ["PasswordHash"],
                "target_object_ref": candidate_ref(SALES, "Address"),
                "target_columns": ["SyntheticColumn"],
                "target_constraint_ref": metadata("known", "uq.synthetic.address"),
                "declaration_state": "declared",
                "constraint_state": metadata("known", "enabled"),
            }],
        )
        objects = all_candidate_objects()
        objects[SALES] = [
            obj if item["object_name"] == "Customer" else item
            for item in objects[SALES]
        ]
        captures = (
            encode(capture_document(SALES, objects[SALES])),
            encode(capture_document(LAKE, objects[LAKE])),
        )
        prepared = prepare(captures, encode(mapping_document()))
        document = prepared.document
        customer = object_from(document, SALES, "Customer")
        self.assertEqual([col["name"] for col in customer["columns"]],
                         ["SyntheticColumn"])
        self.assertEqual(customer["primary_keys"], [])
        self.assertEqual(customer["foreign_keys"], [])
        self.assertEqual(customer["primary_key_capture_state"], "partial")
        self.assertEqual(customer["foreign_key_capture_state"], "partial")
        self.assertIn("credential-metadata-filtered", {
            gap["code"] for gap in document["gaps"]
        })
        self.assertNotIn(b"PasswordHash", prepared.canonical_bytes)
        self.assertNotIn(b"PasswordSalt", prepared.canonical_bytes)

    def test_credential_filter_only_downgrades_referencing_key_inventories(self):
        cases = (
            ("no key references", False, False),
            ("primary key only", True, False),
            ("foreign key only", False, True),
            ("both inventories", True, True),
        )
        for label, credential_in_pk, credential_in_fk in cases:
            with self.subTest(case=label):
                address = captured_object(
                    SALES,
                    "Address",
                    columns=[synthetic_column("TargetColumn", 1)],
                    primary_keys=[
                        key_fact("pk.synthetic.address", ("TargetColumn",))
                    ],
                )
                primary_columns = (
                    ("SyntheticColumn", "PasswordHash")
                    if credential_in_pk else ("SyntheticColumn",)
                )
                customer = captured_object(
                    SALES,
                    "Customer",
                    columns=[
                        synthetic_column("SyntheticColumn", 1),
                        synthetic_column("PasswordHash", 2),
                        synthetic_column("PasswordSalt", 3),
                    ],
                    primary_keys=[
                        key_fact("pk.synthetic.customer", primary_columns)
                    ],
                    foreign_keys=[{
                        "constraint_ref": metadata(
                            "known", "fk.synthetic.customer-address"
                        ),
                        "source_object_ref": candidate_ref(SALES, "Customer"),
                        "source_columns": [
                            "PasswordSalt" if credential_in_fk else "SyntheticColumn"
                        ],
                        "target_object_ref": candidate_ref(SALES, "Address"),
                        "target_columns": ["TargetColumn"],
                        "target_constraint_ref": metadata(
                            "known", "pk.synthetic.address"
                        ),
                        "declaration_state": "declared",
                        "constraint_state": metadata("known", "enabled"),
                    }],
                )
                objects = all_candidate_objects()
                objects[SALES] = [
                    address if item["object_name"] == "Address"
                    else customer if item["object_name"] == "Customer"
                    else item
                    for item in objects[SALES]
                ]
                prepared = prepare((
                    encode(capture_document(SALES, objects[SALES])),
                    encode(capture_document(LAKE, objects[LAKE])),
                ), encode(mapping_document()))
                document = prepared.document
                result = object_from(document, SALES, "Customer")

                expected_pk_state = "partial" if credential_in_pk else "complete"
                expected_fk_state = "partial" if credential_in_fk else "complete"
                self.assertEqual(
                    result["primary_key_capture_state"], expected_pk_state
                )
                self.assertEqual(
                    result["foreign_key_capture_state"], expected_fk_state
                )
                self.assertEqual(result["unique_key_capture_state"], "complete")
                self.assertEqual(
                    result["primary_keys"],
                    [] if credential_in_pk else [{
                        **key_fact(
                            "pk.synthetic.customer", ("SyntheticColumn",)
                        ),
                        "constraint_state": metadata("known", "enabled"),
                    }],
                )
                self.assertEqual(
                    result["foreign_keys"],
                    [] if credential_in_fk else [{
                        "constraint_ref": metadata(
                            "known", "fk.synthetic.customer-address"
                        ),
                        "source_object_ref": candidate_ref(SALES, "Customer"),
                        "source_columns": ["SyntheticColumn"],
                        "target_object_ref": candidate_ref(SALES, "Address"),
                        "target_columns": ["TargetColumn"],
                        "target_constraint_ref": metadata(
                            "known", "pk.synthetic.address"
                        ),
                        "declaration_state": "declared",
                        "constraint_state": metadata("known", "enabled"),
                    }],
                )
                self.assertEqual(
                    result["foreign_key_eligibility"],
                    [] if credential_in_fk else [{
                        "constraint_ref": metadata(
                            "known", "fk.synthetic.customer-address"
                        ),
                        "target_object_ref": candidate_ref(SALES, "Address"),
                        "target_constraint_ref": metadata(
                            "known", "pk.synthetic.address"
                        ),
                        "source_columns": ["SyntheticColumn"],
                        "target_columns": ["TargetColumn"],
                        "eligibility": "unresolved",
                    }],
                )
                self.assertEqual(result["completeness"], "partial")
                self.assertEqual(result["admission"], "unresolved")
                target = object_from(document, SALES, "Address")
                self.assertEqual(target["completeness"], "complete")
                self.assertEqual(target["admission"], "admitted")
                rendered = json.dumps(document, sort_keys=True)
                self.assertNotIn("PasswordHash", rendered)
                self.assertNotIn("PasswordSalt", rendered)
                self.assertNotIn(b"PasswordHash", prepared.canonical_bytes)
                self.assertNotIn(b"PasswordSalt", prepared.canonical_bytes)

    def test_missing_and_partial_lineage_remain_gaps_without_inferred_edges(self):
        expected = expected_pinned_links()
        omitted = next(iter(expected))
        supplied = expected - {omitted}
        captures, _ = baseline_documents()
        mapping = encode(mapping_document(supplied))
        document = prepare(captures, mapping).document
        output_refs = {
            (link["source_object_ref"], link["output_object_ref"])
            for link in document["lineage"]
        }
        self.assertEqual(
            output_refs,
            {(source_ref, output_ref) for source_ref, output_ref, _, _ in supplied},
        )
        self.assertEqual(document["provenance"]["pinned_direct_lineage_count"], 13)
        self.assertTrue(any(
            gap["code"] == "notebook-lineage-not-captured"
            and gap["object_ref"] == omitted[0]
            and gap["member_path"] == omitted[1]
            for gap in document["gaps"]
        ))
        unverified_ref = candidate_ref(LAKE, "qm_silver_supplier")
        self.assertFalse(any(
            link["source_object_ref"] == unverified_ref
            for link in document["lineage"]
        ))
        self.assertTrue(any(
            gap["code"] == "notebook-lineage-unresolved"
            and gap["object_ref"] == unverified_ref
            for gap in document["gaps"]
        ))
        self.assertEqual(
            object_from(document, LAKE, "qm_silver_supplier")["admission"],
            "unresolved",
        )
        self.assertEqual(document["outcome"], "candidate-prepared")

    def test_deterministic_order_digest_provenance_and_no_generated_identity_or_time(self):
        captures, mapping = baseline_documents(captured_at="2025-01-02T03:04:05Z")
        first = prepare(captures, mapping)
        second = prepare(tuple(reversed(captures)), mapping)
        self.assertEqual(first.canonical_bytes, second.canonical_bytes)
        document = first.document
        provenance_sources = [
            item["source_ref"] for item in document["provenance"]["captures"]
        ]
        self.assertEqual(provenance_sources, sorted((SALES, LAKE)))
        by_source = {SALES: captures[0], LAKE: captures[1]}
        for provenance in document["provenance"]["captures"]:
            raw = by_source[provenance["source_ref"]]
            supplied = json.loads(raw)
            self.assertEqual(provenance["capture_id"], supplied["capture_id"])
            self.assertEqual(provenance["captured_at"], supplied["captured_at"])
            self.assertEqual(provenance["capture_contract"], supplied["capture_contract"])
            self.assertEqual(provenance["capture_method"], supplied["capture_method"])
            self.assertEqual(
                provenance["capture_tool_version"], supplied["capture_tool_version"]
            )
            self.assertEqual(provenance["input_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(
            document["provenance"]["mapping_evidence"]["input_sha256"],
            hashlib.sha256(mapping).hexdigest(),
        )
        self.assertEqual(document["provenance"]["pinned_direct_lineage_count"], 14)
        self.assertEqual(document["contract"], intent.INTENT_CONTRACT)
        self.assertEqual(
            set(document),
            {
                "contract", "outcome", "completeness", "candidate_objects",
                "lineage", "provenance", "gaps", "approval_status",
                "source_operations", "target_operations", "ui_status",
                "expected_target_counts",
            },
        )

    def test_expected_target_counts_are_exact_and_unverified(self):
        counts = prepare().document["expected_target_counts"]
        self.assertEqual(counts["status"], "UNVERIFIED")
        self.assertEqual(counts["all_other_listed_tables"], 0)
        self.assertEqual(counts["table_counts"], [
            {"table": "DemoCatalog", "count": 1},
            {"table": "DemoExtension", "count": 1},
            {"table": "DemoImportReceipt", "count": 2},
            {"table": "DemoPublicationExtension", "count": 1},
            {"table": "DemoRecord", "count": 6},
            {"table": "DemoPublishedCatalog", "count": 0},
            {"table": "DemoPublicationEvent", "count": 0},
            {"table": "SourceCatalogArtifact", "count": 1},
            {"table": "SourceCatalogImportReceipt", "count": 1},
        ])

    def test_protected_source_catalog_and_live_collaborators_are_not_called(self):
        captures, mapping = baseline_documents()
        with (
            patch.object(sc, "persist_capture", side_effect=AssertionError),
            patch.object(sc, "reject_unwired_import_writer", side_effect=AssertionError),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
        ):
            result = prepare(captures, mapping)
        operations = result.document
        self.assertEqual(
            operations["source_operations"],
            {"reader_wired": False, "attempted": False},
        )
        self.assertEqual(operations["target_operations"], {
            "writer_wired": False,
            "attempted": False,
            "persisted": False,
            "import_receipt_created": False,
            "catalog_revision_advanced": False,
            "reload_supported": False,
        })
        self.assertEqual(operations["ui_status"], "unchanged")
        with self.assertRaises(intent.ImportIntentError) as raised:
            intent.reject_live_import_attempt()
        self.assertEqual(raised.exception.code, "live-import-unavailable")

    def test_input_limits_and_invalid_shapes_fail_closed(self):
        captures, mapping = baseline_documents()
        with self.assertRaises(intent.ImportIntentError) as too_large:
            intent.prepare_import_intent(
                (b"x" * (intent.MAX_CAPTURE_BYTES + 1),), mapping
            )
        self.assertEqual(too_large.exception.code, "capture-size-exceeded")

        over_total = (
            b"x" * (intent.MAX_CAPTURE_BYTES + 1),
            b"y" * intent.MAX_CAPTURE_BYTES,
        )
        with self.assertRaises(intent.ImportIntentError) as total:
            intent.prepare_import_intent(
                over_total, b"z" * intent.MAX_MAPPING_BYTES
            )
        self.assertEqual(total.exception.code, "input-size-exceeded")

        with self.assertRaises(intent.ImportIntentError) as mapping_limit:
            intent.prepare_import_intent(captures, b"x" * (intent.MAX_MAPPING_BYTES + 1))
        self.assertEqual(mapping_limit.exception.code, "mapping-evidence-size-exceeded")

        source_objects = all_candidate_objects()[SALES]
        too_many = capture_document(
            SALES, [copy.deepcopy(source_objects[0]) for _ in range(26)]
        )
        with self.assertRaises(intent.ImportIntentError) as object_limit:
            intent.prepare_import_intent(
                (encode(too_many),), encode(mapping_document())
            )
        self.assertEqual(object_limit.exception.code, "invalid-capture-objects")

        too_many_columns = captured_object(
            SALES, "Customer",
            columns=[
                synthetic_column(f"SyntheticColumn{index}", index)
                for index in range(1, intent.MAX_COLUMNS_PER_OBJECT + 2)
            ],
        )
        with self.assertRaises(intent.ImportIntentError) as column_limit:
            intent.prepare_import_intent(
                (encode(capture_document(SALES, [too_many_columns])),),
                encode(mapping_document()),
            )
        self.assertEqual(column_limit.exception.code, "invalid-columns")

        too_many_keys = captured_object(
            SALES, "Customer",
            primary_keys=[
                key_fact(f"pk.synthetic.key{index}", ("SyntheticColumn",))
                for index in range(intent.MAX_KEYS_PER_OBJECT + 1)
            ],
        )
        with self.assertRaises(intent.ImportIntentError) as key_limit:
            intent.prepare_import_intent(
                (encode(capture_document(SALES, [too_many_keys])),),
                encode(mapping_document()),
            )
        self.assertEqual(key_limit.exception.code, "invalid-primary-keys")

        too_many_foreign_keys = captured_object(
            SALES, "Customer",
            foreign_keys=[{} for _ in range(intent.MAX_FOREIGN_KEYS_PER_OBJECT + 1)],
        )
        with self.assertRaises(intent.ImportIntentError) as fk_limit:
            intent.prepare_import_intent(
                (encode(capture_document(SALES, [too_many_foreign_keys])),),
                encode(mapping_document()),
            )
        self.assertEqual(fk_limit.exception.code, "invalid-foreign-keys")

        with self.assertRaises(intent.ImportIntentError) as capture_count:
            intent.prepare_import_intent((captures[0], captures[1], captures[0]), mapping)
        self.assertEqual(capture_count.exception.code, "invalid-capture-count")

        with self.assertRaises(intent.ImportIntentError) as live:
            intent.prepare_import_intent((), mapping)
        self.assertEqual(live.exception.code, "invalid-capture-count")

    def test_v2_schema_and_import_intent_schema_reject_unexpected_fields(self):
        captures, mapping = baseline_documents()
        for raw in captures:
            self.assertEqual(self.validator.is_valid(json.loads(raw)), True)
        self.assertEqual(self.validator.is_valid(json.loads(mapping)), True)
        document = prepare(captures, mapping).document
        self.assertEqual(self.validator.is_valid(document), True)
        invalid = copy.deepcopy(document)
        invalid["target_operations"]["persisted"] = True
        self.assertFalse(self.validator.is_valid(invalid))
        invalid = copy.deepcopy(document)
        invalid["unexpected"] = "not allowed"
        self.assertFalse(self.validator.is_valid(invalid))


if __name__ == "__main__":
    unittest.main()
