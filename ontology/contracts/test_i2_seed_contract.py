"""Injected synthetic tests for the offline I2 seed evidence gate."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import i2_seed_contract as i2
import source_catalog
import source_catalog_import_intent as intent
import test_source_catalog_import_intent as synthetic
from validate import load_catalog, validate_catalog


H = "a" * 64
J = "b" * 64


class Verifier:
    def __init__(self, reject_claim=None, reject_subject=None):
        self.reject_claim = reject_claim
        self.reject_subject = reject_subject

    def verify(self, claim, subject, evidence):
        if claim == self.reject_claim:
            return False
        if subject is self.reject_subject:
            return False
        if claim == "source-metadata" and getattr(subject, "ref", "").startswith("notebook://"):
            return False
        if claim == "source-metadata" and getattr(subject, "deployment", "") == "unverified":
            return False
        if claim == "catalog-semantics" and getattr(subject, "grain", "") == "unknown":
            return False
        return True


def evidence(origin="independent-observation", reference="synthetic-evidence"):
    return i2.Evidence(origin, reference, H)


def source():
    return i2.SourceObject(
        ref="saleslt-mirror://ingots/SalesLT/Customer",
        kind="saleslt",
        workspace="synthetic-workspace",
        deployment="synthetic-deployed-object",
        database="ingots",
        schema="SalesLT",
        name="Customer",
        snapshot="2026-12-21T00:00:00Z",
        visibility="complete",
        columns=("CustomerID", "Name"),
        primary_keys=(("CustomerID",),),
        unique_keys=(("CustomerID",),),
        foreign_keys=(),
        upstream_refs=(),
        metadata_evidence=evidence(),
        identity_evidence=evidence(),
        lineage_evidence=evidence(),
    )


def definition(source_ref="saleslt-mirror://ingots/SalesLT/Customer"):
    return i2.Definition(
        kind="entity",
        identifier="synthetic-customer",
        source_ref=source_ref,
        grain="saleslt.customer row",
        key=("customer-id",),
        property_columns=(("customer-id", "CustomerID"), ("name", "Name")),
        endpoint_columns=(),
        duplicate_rule="no duplicates",
        orphan_rule="no orphans",
        semantic_evidence=evidence("approved-review"),
    )


def inventory(name):
    return i2.InventoryItem(name=name, row_count=0, schema_hash=H, rows_hash=J)


def baseline():
    return i2.Baseline(
        target="synthetic://ontology_i2",
        generation="synthetic-generation",
        physical_version="synthetic-physical-1",
        format_id="i2-metadata-catalog-1",
        format_hash=H,
        revisions=(("CatalogVersion", 1), ("CatalogRevision", 1),
                   ("Release", 1), ("StoreState", 1), ("ChangeSet", 1)),
        tables=tuple(inventory(name) for name in sorted(i2.I2_TABLES)),
        protected=tuple(inventory(name) for name in sorted(i2.PROTECTED)),
        dependencies_hash=H,
        demo_draft_hash=J,
        store_state_initialized=True,
        last_change=1,
        last_audit_hash=H,
        restore_mode="normal",
    )


def call(**changes):
    fixture = Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
    values = {
        "sources": (source(),),
        "definitions": (definition(),),
        "catalog": load_catalog(fixture),
        "validate_catalog": validate_catalog,
        "expected": baseline(),
        "observed": baseline(),
        "expected_evidence": evidence("approved-review", "synthetic-approved-baseline"),
        "observed_evidence": evidence("independent-observation", "synthetic-observed-baseline"),
        "draft_format_evidence": evidence("approved-review", "synthetic-format-approval"),
        "mapping_evidence": evidence("approved-review", "synthetic-mapping"),
        "verifier": Verifier(),
    }
    values.update(changes)
    return i2.assess_seed(**values)


class I2SeedContractTests(unittest.TestCase):
    def test_valid_complete_evidence_returns_blocked_assessment_only(self):
        result = call()
        self.assertEqual(result.metadata_checked, True)
        self.assertEqual(result.row_checks, "not-performed")
        self.assertEqual(result.persistence, "blocked")

    def test_missing_and_unknown_source_keys_fail_closed(self):
        for changed in (
            replace(source(), primary_keys=()),
            replace(source(), unique_keys=(("UnknownColumn",),)),
            replace(source(), foreign_keys=((("CustomerID",), "missing-ref",
                                             "CustomerID", ("CustomerID",)),)),
        ):
            with self.subTest(changed=changed.primary_keys if not changed.foreign_keys else changed.foreign_keys):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(sources=(changed,))
                self.assertIn(caught.exception.code,
                              {"SOURCE_KEYS_INCOMPLETE", "SOURCE_INCOMPLETE"})

    def test_candidate_names_are_limited_to_source_catalog_candidates(self):
        saleslt_names = source_catalog.SALES_OBJECT_NAMES
        silver_gold_names = (
            *source_catalog.SILVER_OBJECT_NAMES,
            *source_catalog.GOLD_OBJECT_NAMES,
        )
        cases = (
            *(
                (name, "saleslt", "SalesLT",
                 f"saleslt-mirror://ingots/SalesLT/{name}")
                for name in saleslt_names
            ),
            *(
                (name, "lakehouse", "synthetic-schema-without-physical-claim",
                 f"quartermaster-lakehouse://synthetic-workspace/"
                 f"synthetic-deployment/synthetic-database/{name}")
                for name in silver_gold_names
            ),
        )
        for name, kind, schema, ref in cases:
            with self.subTest(name=name, kind=kind, schema=schema, ref=ref):
                candidate = replace(
                    source(), ref=ref, name=name, kind=kind, schema=schema
                )
                self.assertEqual(
                    call(
                        sources=(candidate,),
                        definitions=(definition(ref),),
                    ).metadata_checked,
                    True,
                )

    def test_out_of_candidate_names_and_wrong_saleslt_schema_are_rejected(self):
        for changed in (
            replace(source(), name="ProductModel"),
            replace(source(), name="qm_bronze_part", kind="lakehouse",
                    schema="synthetic-schema"),
            replace(source(), schema="dbo"),
            replace(source(), schema="saleslt"),
            *(
                replace(
                    source(),
                    ref=f"warehouse://synthetic-source/{name}",
                    name=name,
                    kind="warehouse",
                    schema="synthetic-schema",
                )
                for name in (
                    *source_catalog.SILVER_OBJECT_NAMES,
                    *source_catalog.GOLD_OBJECT_NAMES,
                )
            ),
        ):
            with self.subTest(kind=changed.kind, schema=changed.schema,
                              name=changed.name):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(sources=(changed,))
                self.assertEqual(caught.exception.code, "SOURCE_OUTSIDE_SCOPE")

    def test_foreign_keys_cannot_cross_source_identity_fields(self):
        local = source()
        identity_changes = (
            {"kind": "lakehouse", "name": "qm_silver_part",
             "schema": "synthetic-schema"},
            {"workspace": "other-workspace"},
            {"deployment": "other-deployment"},
            {"database": "other-database"},
        )
        for change in identity_changes:
            target_ref = "synthetic://target/" + next(iter(change))
            target = replace(
                source(),
                ref=target_ref,
                foreign_keys=(),
                primary_keys=(("CustomerID",),),
                unique_keys=(("CustomerID",),),
                **change,
            )
            changed_local = replace(
                local,
                foreign_keys=((("CustomerID",), target_ref,
                               "target-customer-key", ("CustomerID",)),),
            )
            with self.subTest(changed_identity=change):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(sources=(changed_local, target))
                self.assertEqual(caught.exception.code, "SOURCE_KEYS_INCOMPLETE")

    def test_fully_declared_same_source_fk_passes_structural_gate_with_synthetic_verifier(self):
        local = source()
        target_ref = "saleslt-mirror://ingots/SalesLT/Address"
        target = replace(
            source(),
            ref=target_ref,
            name="Address",
            foreign_keys=(),
            primary_keys=(("CustomerID",),),
            unique_keys=(("CustomerID",),),
        )
        changed_local = replace(
            local,
            foreign_keys=((("CustomerID",), target_ref,
                           "address-customer-key", ("CustomerID",)),),
        )
        self.assertEqual(
            call(
                sources=(changed_local, target),
                verifier=Verifier(),
            ).metadata_checked,
            True,
        )

    def test_missing_and_unknown_grain_fail_closed(self):
        for grain in ("", "unknown"):
            with self.subTest(grain=grain):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(definitions=(replace(definition(), grain=grain),))
                self.assertIn(caught.exception.code,
                              {"MAPPING_INCOMPLETE", "EVIDENCE_UNVERIFIED"})

    def test_unverified_saleslt_identity_or_operator_key_is_rejected(self):
        subject = source()
        verifier = Verifier(reject_claim="source-constraint-identity",
                            reject_subject=subject)
        with self.assertRaises(i2.SeedContractError) as caught:
            call(sources=(subject,), verifier=verifier)
        self.assertEqual(caught.exception.code, "EVIDENCE_UNVERIFIED")

    def test_empty_primary_key_is_rejected_by_assessment(self):
        changed = replace(source(), primary_keys=())
        with self.assertRaises(i2.SeedContractError) as caught:
            call(sources=(changed,))
        self.assertEqual(caught.exception.code, "SOURCE_KEYS_INCOMPLETE")

    def test_definition_key_must_exactly_match_ordered_source_primary_key(self):
        composite_source = replace(
            source(),
            primary_keys=(("CustomerID", "Name"),),
            unique_keys=(("CustomerID", "Name"),),
        )
        cases = (
            (
                "missing composite member",
                composite_source,
                replace(definition(), key=("customer-id",)),
            ),
            (
                "extra non-key property",
                source(),
                replace(definition(), key=("customer-id", "name")),
            ),
            (
                "derived/unmapped key",
                source(),
                replace(definition(), key=("customer-id", "derived-id")),
            ),
            (
                "reordered composite mapping",
                composite_source,
                replace(definition(), key=("name", "customer-id")),
            ),
        )
        for label, changed_source, changed_definition in cases:
            with self.subTest(case=label):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(
                        sources=(changed_source,),
                        definitions=(changed_definition,),
                    )
                self.assertEqual(caught.exception.code, "MAPPING_INCOMPLETE")

    def test_real_catalog_validator_accepts_valid_catalog_and_rejects_invalid_catalog(self):
        fixture = Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        catalog = load_catalog(fixture)
        self.assertEqual(call(catalog=catalog).metadata_checked, True)

        invalid = deepcopy(catalog)
        invalid["sources"][0].pop("object_ref", None)
        invalid["entity_types"][0]["key"] = ("missing-property",)
        with self.assertRaises(i2.SeedContractError) as caught:
            call(catalog=invalid)
        self.assertEqual(caught.exception.code, "CATALOG_INVALID")

    def test_notebook_code_is_not_deployed_source_evidence(self):
        for changed in (
            replace(source(), ref="notebook://synthetic/Customer"),
            replace(source(), deployment="unverified"),
            replace(source(), metadata_evidence=evidence("approved-review")),
        ):
            with self.assertRaises(i2.SeedContractError) as caught:
                call(sources=(changed,))
            self.assertEqual(caught.exception.code,
                             "EVIDENCE_REQUIRED" if changed.metadata_evidence.origin != "independent-observation"
                             else "EVIDENCE_UNVERIFIED")

    def test_exact_29_table_inventory_and_protected_inventory_are_required(self):
        for observed in (
            replace(baseline(), tables=baseline().tables[:-1]),
            replace(baseline(), tables=tuple(
                inventory("UnexpectedTable") if item.name == "FormatRegistry" else item
                for item in baseline().tables)),
            replace(baseline(), protected=()),
            replace(baseline(), protected=tuple(
                inventory("UnexpectedProtected") if item.name == "SourceCatalogArtifact" else item
                for item in baseline().protected)),
        ):
            with self.subTest(observed=observed):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(observed=observed)
                self.assertEqual(caught.exception.code, "BLOCKED_DRIFT")

    def test_inventory_drift_even_if_names_match_is_rejected(self):
        observed = replace(baseline(), tables=tuple(
            replace(item, row_count=1) if item.name == "FormatRegistry" else item
            for item in baseline().tables))
        with self.assertRaises(i2.SeedContractError) as caught:
            call(observed=observed)
        self.assertEqual(caught.exception.code, "BLOCKED_DRIFT")

    def test_generation_format_revision_mismatch_is_rejected(self):
        generation_changed = replace(baseline(), generation="other-generation")
        with self.assertRaises(i2.SeedContractError) as caught:
            call(expected=generation_changed, observed=baseline())
        self.assertEqual(caught.exception.code, "BLOCKED_DRIFT")

        revision_changed = replace(baseline(), revisions=(
            ("CatalogVersion", 2), ("CatalogRevision", 1),
            ("Release", 1), ("StoreState", 1), ("ChangeSet", 1)))
        with self.assertRaises(i2.SeedContractError) as caught:
            call(expected=revision_changed, observed=baseline())
        self.assertEqual(caught.exception.code, "BLOCKED_DRIFT")

    def test_banned_format_is_rejected_after_matching_baselines(self):
        for format_id in (
            "i1-canonical-json-0.1.0",
            "0003_source_catalog_import",
            "ontology_catalog_import",
        ):
            changed = replace(baseline(), format_id=format_id)
            with self.subTest(format_id=format_id):
                with self.assertRaises(i2.SeedContractError) as caught:
                    call(expected=changed, observed=changed)
                self.assertEqual(caught.exception.code, "DRAFT_FORMAT_UNAVAILABLE")

    def test_format_physical_and_revision_drift_require_no_write(self):
        observed = replace(baseline(), physical_version="drifted-physical")
        with self.assertRaises(i2.SeedContractError) as caught:
            call(observed=observed)
        self.assertEqual(caught.exception.code, "BLOCKED_DRIFT")

    def test_row_checks_must_be_verified_exact_reconciliation(self):
        row = i2.RowCheck(
            source_ref=source().ref, row_count=0, duplicate_count=0,
            orphan_count=0, reconciliation="synthetic-zero-state",
            evidence=evidence("independent-observation"),
        )
        result = call(row_checks=(row,))
        self.assertEqual(result.row_checks, "verified")
        with self.assertRaises(i2.SeedContractError) as caught:
            call(row_checks=(replace(row, duplicate_count=1),))
        self.assertEqual(caught.exception.code, "ROW_CHECK_INCOMPLETE")

    def test_unknown_commit_outcome_retains_fence_and_no_retry(self):
        disposition = i2.unknown_commit_outcome()
        self.assertEqual(disposition.outcome, "UNKNOWN_COMMIT_OUTCOME")
        self.assertTrue(disposition.retain_fence)
        self.assertTrue(disposition.reconciliation_required)
        self.assertFalse(disposition.retry_or_rebase_allowed)


class CandidateMetadataGapReportTests(unittest.TestCase):
    """Project existing synthetic metadata only, without admitting any source."""

    def report(self, captures, mapping):
        return i2.report_candidate_metadata_gaps(
            capture_documents=captures,
            mapping_evidence_document=mapping,
        )

    def gap_identities(self, report):
        return tuple(
            (gap.code, gap.object_ref, gap.member_path) for gap in report.gaps
        )

    def test_missing_partial_and_excluded_candidates_remain_separate(self):
        captures, mapping = synthetic.baseline_documents()
        sales = json.loads(captures[0])
        missing = synthetic.candidate_ref(synthetic.SALES, "Customer")
        partial = synthetic.candidate_ref(synthetic.SALES, "Address")
        excluded = synthetic.candidate_ref(synthetic.SALES, "Product")
        sales["objects"] = [
            obj for obj in sales["objects"] if obj["object_ref"] != missing
        ]
        for obj in sales["objects"]:
            if obj["object_ref"] == partial:
                obj["primary_key_capture_state"] = "partial"
            if obj["object_ref"] == excluded:
                obj["admission"] = "excluded"
        supplied = (synthetic.encode(sales), captures[1])

        report = self.report(supplied, mapping)

        unresolved_silver = {
            synthetic.candidate_ref(synthetic.LAKE, name)
            for name in ("qm_silver_supplier", "qm_silver_part_lifecycle")
        }
        self.assertEqual(
            report.unresolved_candidates,
            tuple(sorted({missing, partial} | unresolved_silver)),
        )
        self.assertEqual(report.excluded_candidates, (excluded,))
        self.assertTrue(
            set(report.unresolved_candidates).isdisjoint(report.excluded_candidates)
        )
        expected_gaps = {
            ("object-not-captured", missing, "object"),
            ("primary-key-capture-incomplete", partial, "primary_keys"),
        } | {
            ("notebook-lineage-unresolved",
             synthetic.candidate_ref(synthetic.LAKE, name), "lineage")
            for name in (
                "qm_silver_supplier", "qm_silver_part_lifecycle",
                "qm_gold_exposure_evidence", "qm_gold_program_exposure",
            )
        }
        self.assertEqual(self.gap_identities(report), tuple(sorted(expected_gaps)))
        self.assertEqual(report, self.report(tuple(reversed(supplied)), mapping))
        sales["objects"].reverse()
        reordered = self.report((synthetic.encode(sales), captures[1]), mapping)
        self.assertEqual(self.gap_identities(reordered), self.gap_identities(report))
        self.assertEqual(reordered.unresolved_candidates, report.unresolved_candidates)
        self.assertEqual(reordered.excluded_candidates, report.excluded_candidates)

    def test_complete_synthetic_metadata_cannot_claim_verification_or_readiness(self):
        captures, mapping = synthetic.baseline_documents()
        # Even the lower-level prepared candidate is not an admission.
        self.assertEqual(
            intent.prepare_import_intent(captures, mapping).document["outcome"],
            "candidate-prepared",
        )
        report = self.report(captures, mapping)
        self.assertIs(type(report), i2.CandidateMetadataGapReport)
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.key_grain_checks, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")
        self.assertEqual(report.excluded_candidates, ())
        self.assertEqual(
            report.unresolved_candidates,
            tuple(sorted(
                synthetic.candidate_ref(synthetic.LAKE, name)
                for name in ("qm_silver_supplier", "qm_silver_part_lifecycle")
            )),
        )
        self.assertEqual(
            {field.name for field in fields(report)},
            {
                "unresolved_candidates", "excluded_candidates", "gaps",
                "capture_hashes", "mapping_evidence_hash",
                "source_verification", "catalog_reconciliation", "key_grain_checks",
                "row_checks", "persistence",
            },
        )
        for forbidden in (
            "canonical_bytes", "document", "to_dict", "columns", "primary_keys",
            "authority", "approval_status", "admission", "ready", "persisted",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertFalse(hasattr(report, forbidden))
        self.assertNotIn("SyntheticColumn", repr(report))
        for gap in report.gaps:
            self.assertIs(type(gap), i2.MetadataGap)
            self.assertEqual(
                {field.name for field in fields(gap)},
                {"code", "object_ref", "member_path"},
            )

    def test_projection_matches_import_intent_without_leaking_metadata(self):
        captures, mapping = synthetic.baseline_documents(mapping_links=())
        prepared = intent.prepare_import_intent(captures, mapping).document
        report = self.report(captures, mapping)
        for state, actual in (
            ("unresolved", report.unresolved_candidates),
            ("excluded", report.excluded_candidates),
        ):
            self.assertEqual(
                actual,
                tuple(sorted(
                    obj["object_ref"] for obj in prepared["candidate_objects"]
                    if obj["admission"] == state
                )),
            )
        self.assertEqual(
            self.gap_identities(report),
            tuple(
                (gap["code"], gap["object_ref"], gap["member_path"])
                for gap in prepared["gaps"]
            ),
        )
        allowed_refs = {
            candidate.object_ref for candidate in source_catalog.candidate_inventory()
        }
        self.assertTrue(set(report.unresolved_candidates) <= allowed_refs)
        self.assertTrue(set(report.excluded_candidates) <= allowed_refs)
        self.assertTrue(all(gap.object_ref in allowed_refs for gap in report.gaps))
        self.assertNotIn("SyntheticColumn", repr(report))
        self.assertNotIn("direct_table_links", repr(report))

    def test_caller_supplied_gap_member_path_is_redacted_without_losing_identity(self):
        captures, mapping = synthetic.baseline_documents()
        sales = json.loads(captures[0])
        ref = synthetic.candidate_ref(synthetic.SALES, "Customer")
        private_column = "SyntheticPrivateValue"
        private_path = f"columns.{private_column}"
        code = "column-facet-unavailable"
        customer = next(obj for obj in sales["objects"] if obj["object_ref"] == ref)
        customer["gaps"] = [{"code": code, "member_path": private_path}]
        supplied = (synthetic.encode(sales), captures[1])

        prepared = intent.prepare_import_intent(supplied, mapping).document
        self.assertIn(
            {"code": code, "object_ref": ref, "member_path": private_path},
            prepared["gaps"],
        )

        report = self.report(supplied, mapping)

        self.assertEqual(
            [identity for identity in self.gap_identities(report) if identity[1] == ref],
            [(code, ref, "capture-detail-redacted")],
        )
        self.assertNotIn(private_path, repr(report))
        self.assertNotIn(private_column, repr(report))

    def test_hash_provenance_binds_exact_bytes_not_reencoded_documents(self):
        captures, mapping = synthetic.baseline_documents()
        pretty_captures = tuple(
            synthetic.encode(json.loads(raw), pretty=True) for raw in captures
        )
        pretty_mapping = synthetic.encode(json.loads(mapping), pretty=True)
        original = self.report(captures, mapping)
        pretty = self.report(pretty_captures, pretty_mapping)
        for report, supplied, supplied_mapping in (
            (original, captures, mapping),
            (pretty, pretty_captures, pretty_mapping),
        ):
            self.assertEqual(
                report.capture_hashes,
                tuple(
                    hashlib.sha256(raw).hexdigest()
                    for raw in sorted(
                        supplied, key=lambda raw: json.loads(raw)["source_ref"]
                    )
                ),
            )
            self.assertEqual(
                report.mapping_evidence_hash,
                hashlib.sha256(supplied_mapping).hexdigest(),
            )
        self.assertNotEqual(original.capture_hashes, pretty.capture_hashes)
        self.assertNotEqual(original.mapping_evidence_hash, pretty.mapping_evidence_hash)
        self.assertEqual(original.unresolved_candidates, pretty.unresolved_candidates)
        self.assertEqual(self.gap_identities(original), self.gap_identities(pretty))

    def test_report_and_nested_gaps_are_frozen_and_tuple_backed(self):
        report = self.report(*synthetic.baseline_documents())
        for name in (
            "unresolved_candidates", "excluded_candidates", "gaps", "capture_hashes",
        ):
            self.assertIs(type(getattr(report, name)), tuple)
        self.assertTrue(report.gaps)
        for value in (report, *report.gaps):
            for field in fields(value):
                with self.subTest(type=type(value).__name__, field=field.name):
                    with self.assertRaises(FrozenInstanceError):
                        setattr(value, field.name, None)

    def test_invalid_inputs_propagate_fixed_import_intent_errors_without_data(self):
        captures, mapping = synthetic.baseline_documents()
        marker = b"synthetic-confidential-marker"
        malformed = b'{"' + marker + b'":'
        outside = json.loads(captures[0])
        outside["objects"][0]["object_name"] = "ProductModel"
        outside["objects"][0]["object_ref"] = source_catalog.object_ref(
            synthetic.SALES, "SalesLT", "ProductModel"
        )
        cases = (
            ("malformed capture", (malformed,), mapping, "invalid-json"),
            ("malformed mapping", captures, malformed, "invalid-json"),
            ("duplicate json key", (b'{"x":1,"x":2}',), mapping, "duplicate-json-key"),
            ("no captures", (), mapping, "invalid-capture-count"),
            ("wrong capture type", [captures[0]], mapping, "invalid-capture-documents"),
            ("outside allowlist", (synthetic.encode(outside),), mapping,
             "candidate-outside-allowlist"),
            ("oversized capture",
             (marker + b"x" * intent.MAX_CAPTURE_BYTES,), mapping,
             "capture-size-exceeded"),
            ("oversized mapping", captures,
             marker + b"x" * intent.MAX_MAPPING_BYTES,
             "mapping-evidence-size-exceeded"),
            ("oversized total",
             (b"x" * (intent.MAX_CAPTURE_BYTES + 1),
              b"y" * intent.MAX_CAPTURE_BYTES),
             b"z" * intent.MAX_MAPPING_BYTES, "input-size-exceeded"),
        )
        for label, supplied, supplied_mapping, code in cases:
            with self.subTest(case=label):
                with self.assertRaises(intent.ImportIntentError) as raised:
                    self.report(supplied, supplied_mapping)
                self.assertEqual(raised.exception.code, code)
                self.assertEqual(str(raised.exception), code)
                self.assertNotIn(marker.decode(), repr(raised.exception))

    def test_projection_never_reads_or_persists(self):
        captures, mapping = synthetic.baseline_documents()
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file I/O")),
            patch.object(Path, "open", side_effect=AssertionError("unexpected path I/O")),
            patch.object(socket, "socket", side_effect=AssertionError("unexpected socket")),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(source_catalog, "persist_capture", side_effect=AssertionError),
            patch.object(source_catalog, "reject_unwired_import_writer",
                         side_effect=AssertionError),
        ):
            report = self.report(captures, mapping)
        self.assertEqual(report.persistence, "blocked")
        self.assertEqual(report.row_checks, "not-performed")


if __name__ == "__main__":
    unittest.main()
