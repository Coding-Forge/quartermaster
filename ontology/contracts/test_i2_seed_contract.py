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

    def test_pure_mutation_contract_bootstrap_and_format_refuse(self):
        uninitialized = replace(baseline(), store_state_initialized=False)
        disposition = i2.prepare_i2_mutation_contract(
            baseline=uninitialized, audit_staged=True,
            receipt_staged=True, authority_fence_verified=True,
        )
        self.assertEqual(disposition.reason, "i2-bootstrap-refused")
        self.assertEqual(disposition.persistence, "blocked")
        self.assertFalse(disposition.retry_allowed)

        for format_id in (
            "i1-canonical-json-0.1.0",
            "0003_source_catalog_import",
            "ontology_catalog_import",
        ):
            with self.subTest(format_id=format_id):
                disposition = i2.prepare_i2_mutation_contract(
                    baseline=replace(baseline(), format_id=format_id),
                    audit_staged=True, receipt_staged=True,
                    authority_fence_verified=True,
                )
                self.assertEqual(disposition.reason, "i2-format-unavailable")
                self.assertEqual(disposition.persistence, "blocked")

    def test_pure_mutation_contract_revision_audit_receipt_and_fence(self):
        complete = replace(
            baseline(),
            revisions=(
                ("CatalogVersion", 1), ("CatalogRevision", 1),
                ("Release", 1), ("StoreState", 1), ("ChangeSet", 1),
                ("FormatRegistry", 1), ("AuditTarget", 1),
                ("MutationReceipt", 1),
            ),
        )
        disposition = i2.prepare_i2_mutation_contract(
            baseline=complete, audit_staged=True, receipt_staged=True,
            authority_fence_verified=True,
        )
        self.assertEqual(disposition.reason,
                         "i2-live-mutation-not-authorized")
        self.assertEqual(disposition.audit_stage, "staged")
        self.assertEqual(disposition.receipt_stage, "staged")
        self.assertEqual(disposition.authority_fence, "verified")
        self.assertEqual(disposition.persistence, "blocked")
        self.assertFalse(disposition.retry_allowed)

        disposition = i2.prepare_i2_mutation_contract(
            baseline=baseline(), audit_staged=True, receipt_staged=True,
            authority_fence_verified=True,
        )
        self.assertEqual(disposition.reason, "i2-revisions-incomplete")

        cases = (
            (False, True, True, "i2-audit-not-staged"),
            (True, False, True, "i2-receipt-not-staged"),
            (True, True, False, "i2-authority-fence-unverified"),
        )
        for audit, receipt, fence, reason in cases:
            with self.subTest(reason=reason):
                disposition = i2.prepare_i2_mutation_contract(
                    baseline=complete, audit_staged=audit,
                    receipt_staged=receipt,
                    authority_fence_verified=fence,
                )
                self.assertEqual(disposition.reason, reason)
                self.assertEqual(disposition.persistence, "blocked")
                self.assertFalse(disposition.retry_allowed)

    def test_pure_mutation_contract_rejects_malformed_inputs_and_is_frozen(self):
        for audit, receipt, fence in (
            (None, True, True),
            (True, 1, True),
            (True, True, "yes"),
        ):
            with self.subTest(audit=audit, receipt=receipt, fence=fence):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.prepare_i2_mutation_contract(
                        baseline=baseline(), audit_staged=audit,
                        receipt_staged=receipt,
                        authority_fence_verified=fence,
                    )
                self.assertEqual(caught.exception.code, "I2_MUTATION_INPUT")
        disposition = i2.prepare_i2_mutation_contract(
            baseline=baseline(), audit_staged=True,
            receipt_staged=True, authority_fence_verified=True,
        )
        with self.assertRaises(FrozenInstanceError):
            disposition.persistence = "allowed"
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
        ):
            disposition = i2.prepare_i2_mutation_contract(
                baseline=baseline(), audit_staged=True,
                receipt_staged=True, authority_fence_verified=True,
            )
        self.assertEqual(disposition.persistence, "blocked")

    def test_protected_inventory_exact_and_cleanup_refused(self):
        disposition = i2.prepare_i2_protected_inventory(
            baseline=baseline(), cleanup_requested=False,
            dependency_visibility="complete", recovery_qualified=True,
        )
        self.assertEqual(disposition.reason, "i2-cleanup-not-requested")
        self.assertEqual(disposition.inventory, "exact")
        self.assertEqual(disposition.protected_artifacts, "preserved")
        self.assertFalse(disposition.cleanup_allowed)
        self.assertEqual(disposition.persistence, "blocked")
        self.assertFalse(disposition.retry_allowed)

        disposition = i2.prepare_i2_protected_inventory(
            baseline=baseline(), cleanup_requested=True,
            dependency_visibility="complete", recovery_qualified=True,
        )
        self.assertEqual(disposition.reason, "i2-destructive-cleanup-blocked")
        self.assertFalse(disposition.cleanup_allowed)
        self.assertEqual(disposition.persistence, "blocked")

    def test_protected_inventory_unknown_dependencies_recovery_and_drift(self):
        disposition = i2.prepare_i2_protected_inventory(
            baseline=baseline(), cleanup_requested=True,
            dependency_visibility="unknown", recovery_qualified=True,
        )
        self.assertEqual(disposition.reason,
                         "i2-dependency-visibility-unknown")
        self.assertEqual(disposition.dependency_visibility, "unknown")
        self.assertFalse(disposition.cleanup_allowed)

        disposition = i2.prepare_i2_protected_inventory(
            baseline=baseline(), cleanup_requested=True,
            dependency_visibility="complete", recovery_qualified=False,
        )
        self.assertEqual(disposition.reason, "i2-recovery-unqualified")
        self.assertEqual(disposition.recovery, "unqualified")
        self.assertFalse(disposition.cleanup_allowed)

        drifted = replace(baseline(), tables=tuple(
            replace(item, row_count=1)
            if item.name == "FormatRegistry" else item
            for item in baseline().tables
        ))
        disposition = i2.prepare_i2_protected_inventory(
            baseline=drifted, cleanup_requested=True,
            dependency_visibility="complete", recovery_qualified=True,
        )
        self.assertEqual(disposition.reason, "i2-inventory-mismatch")
        self.assertEqual(disposition.inventory, "blocked")
        self.assertEqual(disposition.protected_artifacts, "unknown")
        self.assertFalse(disposition.cleanup_allowed)

    def test_protected_inventory_strict_inputs_and_no_io(self):
        for cleanup, visibility, recovery in (
            (1, "complete", True),
            (False, "unknown-other", True),
            (False, "complete", 1),
        ):
            with self.subTest(cleanup=cleanup, visibility=visibility,
                              recovery=recovery):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.prepare_i2_protected_inventory(
                        baseline=baseline(), cleanup_requested=cleanup,
                        dependency_visibility=visibility,
                        recovery_qualified=recovery,
                    )
                self.assertEqual(caught.exception.code,
                                 "I2_PROTECTED_INVENTORY_INPUT")
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
        ):
            disposition = i2.prepare_i2_protected_inventory(
                baseline=baseline(), dependency_visibility="unknown",
                recovery_qualified=False,
            )
        self.assertEqual(disposition.persistence, "blocked")
        with self.assertRaises(FrozenInstanceError):
            disposition.cleanup_allowed = True




class DefinitionGapReportTests(unittest.TestCase):
    """Unverified, offline declaration diagnostics for synthetic candidates."""

    def report(self, *definitions):
        return i2.report_definition_gaps(definitions=definitions)

    def identities(self, report):
        return tuple((gap.index, gap.code) for gap in report.gaps)

    def test_incomplete_entity_reports_multiple_declaration_gaps(self):
        candidate = replace(
            definition(), kind="", identifier="", source_ref="", grain="",
            key=(), property_columns=(), endpoint_columns=(),
            duplicate_rule="", orphan_rule="",
        )
        report = self.report(candidate)
        codes = {code for index, code in self.identities(report) if index == 0}
        self.assertTrue({
            "definition-identity-incomplete", "source-reference-incomplete",
            "grain-incomplete", "key-incomplete", "property-mapping-incomplete",
            "duplicate-rule-incomplete", "orphan-rule-incomplete",
        } <= codes)
        self.assertNotIn("endpoint-mapping-incomplete", codes)
        self.assertEqual(report.unresolved_candidates, (0,))

    def test_incomplete_relationship_requires_endpoint_mapping(self):
        candidate = replace(
            definition(), kind="relationship", endpoint_columns=(),
            grain="", duplicate_rule="", orphan_rule="",
        )
        report = self.report(candidate)
        self.assertEqual(set(self.identities(report)), {
            (0, "grain-incomplete"), (0, "endpoint-mapping-incomplete"),
            (0, "duplicate-rule-incomplete"), (0, "orphan-rule-incomplete"),
        })
        self.assertEqual(report.unresolved_candidates, (0,))

    def test_unknown_and_ambiguous_key_mapping_are_reported(self):
        for label, candidate in (
            ("unknown", replace(definition(), key=("missing-key",))),
            ("duplicate-property", replace(
                definition(), property_columns=(("customer-id", "CustomerID"),
                                                ("customer-id", "Name")))),
            ("property-and-endpoint", replace(
                definition(), kind="relationship",
                endpoint_columns=(definition().property_columns[0],),
                orphan_rule="")),
        ):
            with self.subTest(case=label):
                report = self.report(candidate)
                self.assertIn((0, "key-mapping-incomplete"), self.identities(report))
                self.assertEqual(report.unresolved_candidates, (0,))

    def test_composite_key_members_mapped_to_same_column_are_ambiguous(self):
        candidate = replace(
            definition(),
            key=("customer-id", "name"),
            property_columns=(("customer-id", "CustomerID"),
                              ("name", "CustomerID")),
        )
        report = self.report(candidate)
        self.assertIn((0, "key-mapping-incomplete"), self.identities(report))
        self.assertEqual(report.unresolved_candidates, (0,))

    def test_entity_requires_empty_endpoint_columns(self):
        self.assertNotIn(
            (0, "endpoint-mapping-incomplete"),
            self.identities(self.report(definition())),
        )
        for endpoints in (
            (definition().property_columns[0],),
            (("customer-id",),),
        ):
            with self.subTest(endpoints=endpoints):
                candidate = replace(definition(), endpoint_columns=endpoints)
                report = self.report(candidate)
                self.assertIn((0, "endpoint-mapping-incomplete"), self.identities(report))
                self.assertEqual(report.unresolved_candidates, (0,))

    def test_complete_candidate_is_still_unresolved_and_not_verified(self):
        # Presence of declarations must not be mistaken for assessment.
        candidate = replace(definition(), semantic_evidence=None)
        report = self.report(candidate)
        self.assertIs(type(report), i2.DefinitionGapReport)
        self.assertEqual(report.unresolved_candidates, (0,))
        self.assertEqual(report.gaps, ())
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")
        self.assertEqual(
            {field.name for field in fields(report)},
            {"unresolved_candidates", "gaps", "source_verification",
             "catalog_reconciliation", "semantic_approval", "row_checks",
             "persistence"},
        )
        for field in fields(report):
            self.assertNotIsInstance(getattr(report, field.name), bytes)
        for name in ("canonical_bytes", "document", "seed_bytes", "catalog_bytes"):
            self.assertFalse(hasattr(report, name))

    def test_nested_malformed_declarations_produce_fixed_gaps(self):
        cases = (
            ("identity kind", {"kind": 7}, "definition-identity-incomplete"),
            ("identity name", {"identifier": None}, "definition-identity-incomplete"),
            ("source", {"source_ref": []}, "source-reference-incomplete"),
            ("grain", {"grain": None}, "grain-incomplete"),
            ("key container", {"key": ["customer-id"]}, "key-incomplete"),
            ("key member", {"key": (None,)}, "key-incomplete"),
            ("property container", {"property_columns": None},
             "property-mapping-incomplete"),
            ("property pair", {"property_columns": (("customer-id",),)},
             "property-mapping-incomplete"),
            ("property member", {"property_columns": (("customer-id", None),)},
             "property-mapping-incomplete"),
            ("endpoint container", {"kind": "relationship", "endpoint_columns": None,
                                    "orphan_rule": ""},
             "endpoint-mapping-incomplete"),
            ("endpoint pair", {"kind": "relationship",
                               "endpoint_columns": (("customer-id",),),
                               "orphan_rule": ""},
             "endpoint-mapping-incomplete"),
            ("duplicate rule", {"duplicate_rule": None}, "duplicate-rule-incomplete"),
            ("orphan rule", {"orphan_rule": 42}, "orphan-rule-incomplete"),
        )
        for label, changes, code in cases:
            with self.subTest(case=label):
                report = self.report(replace(definition(), **changes))
                self.assertIn((0, code), self.identities(report))
                self.assertEqual(report.unresolved_candidates, (0,))

    def test_input_shape_and_elements_raise_fixed_error_without_echo(self):
        marker = "synthetic-private-input-marker"
        for supplied in ((), None, [definition()], (definition(), marker), (None,)):
            with self.subTest(shape=type(supplied).__name__):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_definition_gaps(definitions=supplied)
                self.assertEqual(caught.exception.code, "DEFINITION_REPORT_INPUT")
                self.assertEqual(str(caught.exception), "DEFINITION_REPORT_INPUT")
                self.assertNotIn(marker, repr(caught.exception))

    def test_top_level_and_nested_tuple_limits(self):
        self.assertEqual(len(self.report(*(definition(),) * 64).unresolved_candidates), 64)
        pairs = (definition().property_columns[1],) * 512
        within_limit = replace(definition(), property_columns=pairs)
        self.assertEqual(self.report(within_limit).unresolved_candidates, (0,))
        cases = (
            (definition(),) * 65,
            (replace(definition(), key=("customer-id",) * 513),),
            (replace(definition(), property_columns=(definition().property_columns[0],) * 513),),
            (replace(definition(), kind="relationship", orphan_rule="",
                     endpoint_columns=(definition().property_columns[0],) * 513),),
            (replace(definition(), property_columns=(("customer-id",) * 513,)),),
        )
        for supplied in cases:
            with self.subTest(case=cases.index(supplied)):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_definition_gaps(definitions=supplied)
                self.assertEqual(caught.exception.code, "DEFINITION_REPORT_LIMIT")
                self.assertEqual(str(caught.exception), "DEFINITION_REPORT_LIMIT")

    def test_order_indexes_and_redaction_are_deterministic(self):
        marker = "synthetic-private-string-marker"
        first = replace(definition(marker), identifier=marker, grain="",
                        duplicate_rule="")
        second = definition(marker)
        third = replace(definition(marker), kind="relationship", endpoint_columns=(),
                        orphan_rule="")
        report = self.report(first, second, third)
        self.assertEqual(report, self.report(first, second, third))
        self.assertEqual(report.unresolved_candidates, (0, 1, 2))
        self.assertEqual(set(self.identities(report)), {
            (0, "grain-incomplete"), (0, "duplicate-rule-incomplete"),
            (2, "endpoint-mapping-incomplete"), (2, "orphan-rule-incomplete"),
        })
        self.assertNotIn(marker, repr(report))
        for gap in report.gaps:
            self.assertIs(type(gap), i2.DefinitionGap)
            self.assertEqual({field.name for field in fields(gap)}, {"index", "code"})
        reordered = self.report(third, second, first)
        self.assertEqual(set(self.identities(reordered)), {
            (0, "endpoint-mapping-incomplete"), (0, "orphan-rule-incomplete"),
            (2, "grain-incomplete"), (2, "duplicate-rule-incomplete"),
        })
        self.assertNotIn(marker, repr(reordered))

    def test_no_io_verification_or_seed_assessment(self):
        candidate = replace(definition(), semantic_evidence=None)
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file I/O")),
            patch.object(Path, "open", side_effect=AssertionError("unexpected path I/O")),
            patch.object(socket, "socket", side_effect=AssertionError("unexpected socket")),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError("unexpected verification")),
            patch.object(i2, "assess_seed", side_effect=AssertionError("unexpected assessment")),
            patch.object(i2, "prepare_import_intent", side_effect=AssertionError),
            patch.object(source_catalog, "persist_capture", side_effect=AssertionError),
            patch.object(source_catalog, "reject_unwired_import_writer",
                         side_effect=AssertionError),
        ):
            report = self.report(candidate)
        self.assertEqual(report.unresolved_candidates, (0,))
        self.assertEqual(report.gaps, ())
        self.assertEqual(report.persistence, "blocked")


class DefinitionSourceGapReportTests(unittest.TestCase):
    """Compare only injected synthetic declarations, never records or evidence."""

    SOURCE_CODES = frozenset({
        "source-reference-unresolved", "source-reference-ambiguous",
        "source-metadata-incomplete", "property-column-unmapped",
        "endpoint-column-unmapped", "source-key-unavailable",
        "source-key-mismatch",
    })

    def report(self, definitions=None, sources=None):
        return i2.report_definition_source_gaps(
            definitions=(definition(),) if definitions is None else definitions,
            sources=(source(),) if sources is None else sources,
        )

    def identities(self, report):
        return tuple((gap.index, gap.code) for gap in report.gaps)

    def source_codes(self, report):
        return {gap.code for gap in report.gaps if gap.code in self.SOURCE_CODES}

    def assert_unverified(self, report, count=1):
        self.assertIs(type(report), i2.DefinitionGapReport)
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_exact_matching_metadata_remains_unresolved_and_unverified(self):
        candidate = replace(definition(), semantic_evidence=None)
        supplied = replace(
            source(), metadata_evidence=None, identity_evidence=None,
            lineage_evidence=None,
        )
        report = self.report((candidate,), (supplied,))
        self.assertEqual(report.gaps, ())
        self.assert_unverified(report)
        self.assertEqual(report, self.report((candidate,), (supplied,)))
        self.assertEqual(
            {field.name for field in fields(report)},
            {"unresolved_candidates", "gaps", "source_verification",
             "catalog_reconciliation", "semantic_approval", "row_checks",
             "persistence"},
        )
        with self.assertRaises(FrozenInstanceError):
            report.persistence = "allowed"

    def test_empty_sources_are_valid_but_unresolved(self):
        report = self.report(sources=())
        self.assertEqual(self.identities(report), ((0, "source-reference-unresolved"),))
        self.assert_unverified(report)

    def test_reference_matching_never_normalizes_or_infers_identity(self):
        ref = source().ref
        for changed_ref in (
            ref.lower(), ref + "/", " " + ref, ref + " ",
            ref.replace("Customer", "CustomerID"),
        ):
            with self.subTest(ref=changed_ref):
                # All other identity fields still agree; none permit inference.
                report = self.report(sources=(replace(source(), ref=changed_ref),))
                self.assertEqual(
                    self.source_codes(report), {"source-reference-unresolved"},
                )
                self.assert_unverified(report)

    def test_duplicate_exact_refs_are_ambiguous_even_if_metadata_agrees(self):
        for supplied in (
            (source(), source()),
            (source(), replace(source(), columns=("Name",), primary_keys=(("Name",),))),
        ):
            with self.subTest(sources=supplied):
                report = self.report(sources=supplied)
                self.assertEqual(
                    self.source_codes(report), {"source-reference-ambiguous"},
                )
                self.assertEqual(report, self.report(sources=tuple(reversed(supplied))))
                self.assert_unverified(report)

    def test_property_and_endpoint_missing_columns_have_distinct_codes(self):
        relationship = replace(
            definition(), kind="relationship",
            property_columns=(definition().property_columns[0],),
            endpoint_columns=(definition().property_columns[1],),
        )
        cases = (
            (definition(), replace(source(), columns=("CustomerID",)),
             {"property-column-unmapped"}),
            (relationship, replace(source(), columns=("CustomerID",)),
             {"endpoint-column-unmapped"}),
            (relationship, replace(source(), columns=("Name",), primary_keys=(("Name",),)),
             {"property-column-unmapped"}),
        )
        for candidate, supplied, expected in cases:
            with self.subTest(expected=expected):
                report = self.report((candidate,), (supplied,))
                self.assertEqual(expected, self.source_codes(report))
                self.assert_unverified(report)

    def test_column_matching_is_case_and_whitespace_exact(self):
        for column in ("name", " Name", "Name "):
            with self.subTest(column=column):
                candidate = replace(
                    definition(), property_columns=(("customer-id", "CustomerID"),
                                                    ("name", column)),
                )
                self.assertEqual(
                    self.source_codes(self.report((candidate,))),
                    {"property-column-unmapped"},
                )
        for column in ("customerid", " CustomerID", "CustomerID "):
            with self.subTest(key_column=column):
                supplied = replace(
                    source(), columns=(column, "Name"), primary_keys=((column,),),
                )
                report = self.report(sources=(supplied,))
                self.assertIn("property-column-unmapped", self.source_codes(report))

    def test_single_supplied_primary_key_mismatch_is_not_unavailable(self):
        supplied = replace(source(), primary_keys=(("Name",),))
        report = self.report(sources=(supplied,))
        self.assertEqual(self.source_codes(report), {"source-key-mismatch"})
        self.assert_unverified(report)

    def test_composite_key_comparison_preserves_declared_order(self):
        candidate = replace(definition(), key=("customer-id", "name"))
        supplied = replace(source(), primary_keys=(("CustomerID", "Name"),))
        self.assertEqual(self.report((candidate,), (supplied,)).gaps, ())
        reversed_source = replace(supplied, primary_keys=(("Name", "CustomerID"),))
        self.assertEqual(
            self.source_codes(self.report((candidate,), (reversed_source,))),
            {"source-key-mismatch"},
        )
        reversed_definition = replace(candidate, key=("name", "customer-id"))
        self.assertEqual(
            self.source_codes(self.report((reversed_definition,), (supplied,))),
            {"source-key-mismatch"},
        )
        # Column inventory order is not primary-key order.
        reordered_columns = replace(supplied, columns=tuple(reversed(supplied.columns)))
        report = self.report((candidate,), (reordered_columns,))
        self.assertEqual(report.gaps, ())
        self.assert_unverified(report)

    def test_relationship_key_can_map_through_explicit_endpoint(self):
        candidate = replace(
            definition(), kind="relationship",
            property_columns=(definition().property_columns[1],),
            endpoint_columns=(definition().property_columns[0],),
        )
        report = self.report((candidate,))
        self.assertEqual(report.gaps, ())
        self.assert_unverified(report)

    def test_unavailable_or_malformed_columns_are_not_key_mismatches(self):
        for columns in (
            (), None, ["CustomerID", "Name"], "CustomerID",
            (None,), (7,), (b"CustomerID",), ("",), (" ",),
            ("CustomerID", "CustomerID"),
            ("CustomerID", "Name", "PasswordHash"),
            ("CustomerID", "Name", "passwordsalt"),
        ):
            with self.subTest(columns=columns):
                report = self.report(sources=(replace(source(), columns=columns),))
                codes = self.source_codes(report)
                self.assertIn("source-metadata-incomplete", codes)
                self.assertNotIn("source-key-mismatch", codes)
                self.assert_unverified(report)

    def test_missing_malformed_multiple_or_noncolumn_pk_is_unavailable(self):
        for keys in (
            (), None, ["CustomerID"], ("CustomerID",),
            (["CustomerID"],), ((),), ((None,),), ((7,),),
            ((b"CustomerID",),), (("",),), ((" ",),),
            (("CustomerID", "CustomerID"),),
            (("CustomerID",), ("Name",)),
            (("CustomerID",), ("CustomerID",)),
        ):
            with self.subTest(primary_keys=keys):
                report = self.report(sources=(replace(source(), primary_keys=keys),))
                self.assertEqual(self.source_codes(report), {"source-key-unavailable"})
                self.assert_unverified(report)
        supplied = replace(source(), columns=("Name",))
        report = self.report(sources=(supplied,))
        self.assertIn("source-key-unavailable", self.source_codes(report))
        self.assertNotIn("source-key-mismatch", self.source_codes(report))

    def test_unique_keys_do_not_substitute_for_unavailable_or_mismatched_pk(self):
        for keys, expected in (
            ((), "source-key-unavailable"),
            ((("Name",),), "source-key-mismatch"),
        ):
            with self.subTest(primary_keys=keys):
                # source() already supplies a matching unique key.
                supplied = replace(source(), primary_keys=keys)
                self.assertEqual(self.source_codes(self.report(sources=(supplied,))), {expected})

    def test_key_comparison_is_skipped_when_declaration_mapping_is_unavailable(self):
        supplied = replace(source(), primary_keys=(("Name",),))
        for candidate in (
            replace(definition(), key=None),
            replace(definition(), key=("name", "name")),
            replace(definition(), property_columns=None),
            replace(definition(), key=("name",),
                    property_columns=(("customer-id", "CustomerID"),)),
            replace(definition(), property_columns=(("customer-id", "CustomerID"),
                                                    ("customer-id", "Name"))),
            replace(definition(), key=("customer-id", "name"),
                    property_columns=(("customer-id", "CustomerID"),
                                      ("name", "CustomerID"))),
        ):
            with self.subTest(candidate=candidate):
                original = i2.report_definition_gaps(definitions=(candidate,))
                self.assertTrue(original.gaps)
                report = self.report((candidate,), (supplied,))
                self.assertTrue(set(original.gaps) <= set(report.gaps))
                self.assertNotIn("source-key-mismatch", self.source_codes(report))
                self.assert_unverified(report)
        # A well-shaped mapping to a missing column is unmapped, not a PK mismatch.
        supplied = replace(source(), columns=("Name",), primary_keys=(("Name",),))
        report = self.report(sources=(supplied,))
        self.assertEqual(self.source_codes(report), {"property-column-unmapped"})

    def test_incomplete_declarations_keep_every_original_gap(self):
        candidates = (
            replace(definition(), kind="", identifier="", source_ref="", grain="",
                    key=(), property_columns=(), duplicate_rule="", orphan_rule=""),
            replace(definition(), kind="relationship", endpoint_columns=(),
                    grain="", orphan_rule=""),
            replace(definition(), key=("name",),
                    property_columns=(("customer-id", "CustomerID"),)),
            replace(definition(), property_columns=None),
            replace(definition(), kind="relationship",
                    endpoint_columns=(("customer-id",),)),
        )
        original = i2.report_definition_gaps(definitions=candidates)
        report = self.report(candidates)
        self.assertEqual(
            tuple(pair for pair in self.identities(report) if pair[1] not in self.SOURCE_CODES),
            self.identities(original),
        )
        self.assert_unverified(report, len(candidates))

    def test_gap_grouping_follows_definition_index_not_source_order(self):
        first = replace(definition(), grain="")
        second = replace(definition(), source_ref=source().ref + "/")
        third = replace(definition(), duplicate_rule="")
        supplied = (
            replace(source(), primary_keys=(("Name",),)),
            replace(source(), ref=source().ref.lower()),
        )
        candidates = (first, second, third)
        report = self.report(candidates, supplied)
        self.assertEqual(set(self.identities(report)), {
            (0, "grain-incomplete"), (0, "source-key-mismatch"),
            (1, "source-reference-unresolved"),
            (2, "duplicate-rule-incomplete"), (2, "source-key-mismatch"),
        })
        self.assertEqual(
            tuple(gap.index for gap in report.gaps),
            tuple(sorted(gap.index for gap in report.gaps)),
        )
        self.assertEqual(report, self.report(candidates, tuple(reversed(supplied))))
        reordered = self.report((second, third, first), supplied)
        self.assertEqual(set(self.identities(reordered)), {
            (0, "source-reference-unresolved"),
            (1, "duplicate-rule-incomplete"), (1, "source-key-mismatch"),
            (2, "grain-incomplete"), (2, "source-key-mismatch"),
        })
        self.assert_unverified(report, 3)

    def test_invalid_source_container_elements_and_refs_raise_fixed_input_code(self):
        invalid = (
            None, [], [source()], source(), "CustomerID",
            (None,), (definition(),), (source(), b"CustomerID"),
            *( (replace(source(), ref=ref),)
               for ref in (None, 7, b"CustomerID", [], "", " ", "CustomerID" * 52) ),
        )
        for supplied in invalid:
            with self.subTest(shape=type(supplied).__name__):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_definition_source_gaps(
                        definitions=(definition(),), sources=supplied,
                    )
                self.assertEqual(caught.exception.code, "SOURCE_RECONCILIATION_INPUT")
                self.assertEqual(str(caught.exception), "SOURCE_RECONCILIATION_INPUT")
                self.assertNotIn("CustomerID", repr(caught.exception))

    def test_source_limits_accept_boundary_and_reject_one_over(self):
        # Repetition uses existing declarations, not invented source records.
        within = (
            (source(),) * 64,
            (replace(source(), columns=("CustomerID",) * 512),),
            (replace(source(), primary_keys=(("CustomerID",),) * 512),),
            (replace(source(), primary_keys=(("CustomerID",) * 512,)),),
        )
        for supplied in within:
            with self.subTest(boundary=supplied):
                self.assert_unverified(self.report(sources=supplied))
        oversized = (
            (source(),) * 65,
            (replace(source(), columns=("CustomerID",) * 513),),
            (replace(source(), primary_keys=(("CustomerID",),) * 513),),
            (replace(source(), primary_keys=(("CustomerID",) * 513,)),),
        )
        for supplied in oversized:
            with self.subTest(size=len(supplied)):
                with self.assertRaises(i2.SeedContractError) as caught:
                    self.report(sources=supplied)
                self.assertEqual(caught.exception.code, "SOURCE_RECONCILIATION_LIMIT")
                self.assertEqual(str(caught.exception), "SOURCE_RECONCILIATION_LIMIT")

    def test_existing_definition_input_and_limit_errors_are_preserved(self):
        for candidates, code in (
            ((), "DEFINITION_REPORT_INPUT"),
            ([definition()], "DEFINITION_REPORT_INPUT"),
            ((source(),), "DEFINITION_REPORT_INPUT"),
            ((definition(),) * 65, "DEFINITION_REPORT_LIMIT"),
            ((replace(definition(), key=("customer-id",) * 513),),
             "DEFINITION_REPORT_LIMIT"),
        ):
            with self.subTest(code=code):
                with self.assertRaises(i2.SeedContractError) as caught:
                    self.report(definitions=candidates)
                self.assertEqual(caught.exception.code, code)

    def test_fixed_code_report_redacts_names_mappings_evidence_and_bytes(self):
        candidate = replace(definition(), grain="", semantic_evidence=None)
        supplied = replace(source(), columns=("Name",), primary_keys=())
        report = self.report((candidate,), (supplied,))
        self.assertEqual(set(self.identities(report)), {
            (0, "grain-incomplete"), (0, "property-column-unmapped"),
            (0, "source-key-unavailable"),
        })
        rendered = repr(report)
        for value in (
            candidate.identifier, candidate.source_ref, source().workspace,
            source().deployment, "CustomerID", "Name", "customer-id",
            "synthetic-evidence", H,
        ):
            self.assertNotIn(value, rendered)
        self.assertIs(type(report.gaps), tuple)
        for gap in report.gaps:
            self.assertIs(type(gap), i2.DefinitionGap)
            self.assertEqual({field.name for field in fields(gap)}, {"index", "code"})
            self.assertIs(type(gap.index), int)
            self.assertIs(type(gap.code), str)
            with self.assertRaises(FrozenInstanceError):
                gap.code = "changed"
        for field in fields(report):
            self.assertNotIsInstance(getattr(report, field.name), bytes)
        for name in ("canonical_bytes", "document", "seed_bytes", "catalog_bytes"):
            self.assertFalse(hasattr(report, name))
        self.assert_unverified(report)

    def test_no_io_verifier_import_or_seed_assessment_for_any_outcome(self):
        candidate = replace(definition(), semantic_evidence=None)
        supplied = replace(
            source(), metadata_evidence=None, identity_evidence=None,
            lineage_evidence=None,
        )
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file I/O")),
            patch.object(Path, "open", side_effect=AssertionError("unexpected path I/O")),
            patch.object(socket, "socket", side_effect=AssertionError("unexpected socket")),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(Verifier, "verify", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
            patch.object(i2, "prepare_import_intent", side_effect=AssertionError),
            patch.object(source_catalog, "persist_capture", side_effect=AssertionError),
            patch.object(source_catalog, "reject_unwired_import_writer",
                         side_effect=AssertionError),
        ):
            reports = (
                self.report((candidate,), (supplied,)),
                self.report((candidate,), ()),
                self.report((candidate,), (supplied, supplied)),
                self.report((candidate,), (replace(supplied, primary_keys=()),)),
            )
        self.assertEqual(reports[0].gaps, ())
        for report in reports:
            self.assert_unverified(report)


class RelationshipCatalogGapReportTests(unittest.TestCase):
    """Unvalidated, offline relationship declaration comparisons."""

    COMPARISON_CODES = frozenset({
        "catalog-entity-unassessed", "catalog-relationship-endpoints-unassessed",
        "catalog-relationship-key-unassessed", "catalog-relationship-missing",
        "catalog-relationship-ambiguous", "definition-identity-ambiguous",
        "catalog-grain-unavailable", "catalog-grain-mismatch",
        "catalog-property-columns-unavailable", "catalog-property-columns-mismatch",
    })
    UNASSESSED = {
        "catalog-relationship-endpoints-unassessed",
        "catalog-relationship-key-unassessed",
    }

    def setUp(self):
        self.catalog = load_catalog(
            Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        )
        self.empty, self.populated = self.catalog["relationship_types"]
        self.candidate = self.from_relationship(self.populated)

    def from_relationship(self, relationship):
        return replace(
            definition(), kind="relationship", identifier=relationship["id"],
            source_ref="", grain=relationship["grain"], key=(),
            property_columns=tuple(relationship["binding"]["property_columns"].items()),
            endpoint_columns=(), semantic_evidence=None,
        )

    def report(self, definitions=None, catalog=None):
        return i2.report_relationship_catalog_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            catalog=self.catalog if catalog is None else catalog,
        )

    def codes(self, report, index=0):
        return {gap.code for gap in report.gaps
                if gap.index == index and gap.code in self.COMPARISON_CODES}

    def assert_blocked(self, report, count=1):
        self.assertIs(type(report), i2.DefinitionGapReport)
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_exact_populated_and_propertyless_relationships_preserve_declarations(self):
        candidates = tuple(map(self.from_relationship, (self.populated, self.empty)))
        self.assertEqual(candidates[1].property_columns, ())
        original = i2.report_definition_gaps(definitions=candidates)
        report = self.report(candidates)
        self.assertTrue(set(original.gaps) <= set(report.gaps))
        self.assertIn(i2.DefinitionGap(1, "property-mapping-incomplete"), report.gaps)
        for index in range(2):
            self.assertEqual(self.codes(report, index), self.UNASSESSED)
        self.assert_blocked(report, 2)
        with self.assertRaises(FrozenInstanceError):
            report.persistence = "allowed"

    def test_propertyless_and_populated_maps_compare_in_both_directions(self):
        empty = self.from_relationship(self.empty)
        cases = (
            (replace(empty, property_columns=self.candidate.property_columns),
             self.empty["id"]),
            (replace(self.candidate, property_columns=()), self.populated["id"]),
        )
        for candidate, identity in cases:
            with self.subTest(identity=identity):
                self.assertEqual(self.codes(self.report((candidate,))),
                                 self.UNASSESSED | {"catalog-property-columns-mismatch"})

    def test_exact_id_grain_and_mapping_comparison_ignores_map_order(self):
        reversed_map = replace(
            self.candidate, property_columns=tuple(reversed(self.candidate.property_columns))
        )
        self.assertEqual(self.codes(self.report((reversed_map,))), self.UNASSESSED)
        pairs = self.candidate.property_columns
        swapped = ((pairs[0][0], pairs[1][1]), (pairs[1][0], pairs[0][1]))
        for candidate, extra in (
            (replace(self.candidate, identifier=self.candidate.identifier.upper()),
             "catalog-relationship-missing"),
            (replace(self.candidate, grain=self.empty["grain"]), "catalog-grain-mismatch"),
            (replace(self.candidate, property_columns=swapped),
             "catalog-property-columns-mismatch"),
        ):
            with self.subTest(code=extra):
                self.assertEqual(self.codes(self.report((candidate,))), self.UNASSESSED | {extra})

    def test_missing_and_independent_duplicate_ambiguities(self):
        catalog = deepcopy(self.catalog)
        catalog["relationship_types"] = [deepcopy(self.populated), deepcopy(self.populated)]
        candidates = (self.candidate, self.candidate)
        for supplied in (catalog, {**catalog, "relationship_types": list(
                reversed(catalog["relationship_types"]))}):
            report = self.report(candidates, supplied)
            for index in range(2):
                self.assertEqual(self.codes(report, index), self.UNASSESSED | {
                    "definition-identity-ambiguous", "catalog-relationship-ambiguous",
                })
            self.assert_blocked(report, 2)
        catalog["relationship_types"] = [deepcopy(self.empty)]
        report = self.report(candidates, catalog)
        for index in range(2):
            self.assertEqual(self.codes(report, index), self.UNASSESSED | {
                "definition-identity-ambiguous", "catalog-relationship-missing",
            })

    def test_entity_and_relationship_unassessed_are_separate(self):
        entity = replace(self.candidate, kind="entity")
        invalid_identity = replace(self.candidate, identifier="")
        candidates = (entity, self.candidate, invalid_identity)
        report = self.report(candidates)
        self.assertEqual(self.codes(report, 0), {"catalog-entity-unassessed"})
        self.assertEqual(self.codes(report, 1), self.UNASSESSED)
        self.assertEqual(self.codes(report, 2), self.UNASSESSED)
        self.assertTrue(set(i2.report_definition_gaps(definitions=candidates).gaps)
                        <= set(report.gaps))
        self.assert_blocked(report, 3)

    def test_missing_and_malformed_fields_are_independently_unavailable(self):
        cases = (
            ("grain", None, "catalog-grain-unavailable"),
            ("grain", "", "catalog-grain-unavailable"),
            ("grain", 7, "catalog-grain-unavailable"),
            ("binding", None, "catalog-property-columns-unavailable"),
            ("binding", {}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": None}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": []}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": {"": None}},
             "catalog-property-columns-unavailable"),
        )
        for field, value, code in cases:
            with self.subTest(field=field, value=value):
                catalog = deepcopy(self.catalog)
                catalog["relationship_types"][1][field] = value
                self.assertEqual(self.codes(self.report(catalog=catalog)), self.UNASSESSED | {code})
        catalog = deepcopy(self.catalog)
        del catalog["relationship_types"][1]["grain"]
        del catalog["relationship_types"][1]["binding"]
        self.assertEqual(self.codes(self.report(catalog=catalog)), self.UNASSESSED | {
            "catalog-grain-unavailable", "catalog-property-columns-unavailable",
        })

    def test_invalid_catalog_structure_and_ids_raise_fixed_redacted_error(self):
        marker = "synthetic-private-input-marker"
        invalid = (
            None, [], marker, {}, {"relationship_types": None},
            {"relationship_types": {}}, {"relationship_types": [None]},
            {"relationship_types": [marker]}, {"relationship_types": [{}]},
            *({"relationship_types": [{"id": value}]} for value in
              (None, 7, b"private", "", " ", [], marker * 30)),
        )
        for catalog in invalid:
            with self.subTest(kind=type(catalog).__name__):
                with self.assertRaises(i2.SeedContractError) as caught:
                    self.report(catalog=catalog) if catalog is not None else (
                        i2.report_relationship_catalog_gaps(
                            definitions=(self.candidate,), catalog=None))
                self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_INPUT")
                self.assertEqual(str(caught.exception), "CATALOG_COMPARISON_INPUT")
                self.assertNotIn(marker, repr(caught.exception))

    def test_catalog_limits_and_matched_map_boundaries(self):
        catalog = deepcopy(self.catalog)
        catalog["relationship_types"] = [deepcopy(self.populated) for _ in range(64)]
        self.assert_blocked(self.report(catalog=catalog))
        catalog["relationship_types"].append(deepcopy(self.populated))
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(catalog=catalog)
        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")
        for size in (512, 513):
            catalog = deepcopy(self.catalog)
            # Invalid integer keys exercise the bound without inventing property bindings.
            catalog["relationship_types"][1]["binding"]["property_columns"] = (
                dict.fromkeys(range(size), None))
            if size == 512:
                self.assertEqual(self.codes(self.report(catalog=catalog)),
                                 self.UNASSESSED | {"catalog-property-columns-unavailable"})
            else:
                with self.assertRaises(i2.SeedContractError) as caught:
                    self.report(catalog=catalog)
                self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")

    def test_redacted_bounded_fixed_code_output_and_order(self):
        candidates = tuple(map(self.from_relationship, self.catalog["relationship_types"]))
        catalog = deepcopy(self.catalog)
        catalog["relationship_types"][0]["grain"] = self.populated["grain"]
        report = self.report(candidates, catalog)
        self.assertEqual(report, self.report(candidates, catalog))
        self.assertEqual(report, self.report(
            candidates, {**catalog, "relationship_types": list(
                reversed(catalog["relationship_types"]))}))
        self.assertEqual(tuple(gap.index for gap in report.gaps),
                         tuple(sorted(gap.index for gap in report.gaps)))
        for relationship in self.catalog["relationship_types"]:
            for value in (relationship["id"], relationship["grain"],
                          *relationship["binding"]["property_columns"],
                          *relationship["binding"]["property_columns"].values()):
                self.assertNotIn(value, repr(report))
        for gap in report.gaps:
            self.assertIs(type(gap), i2.DefinitionGap)
            self.assertEqual({field.name for field in fields(gap)}, {"index", "code"})
        self.assertTrue(all(not isinstance(getattr(report, f.name), bytes) for f in fields(report)))
        many = self.report((self.candidate,) * 64)
        self.assert_blocked(many, 64)
        self.assertLessEqual(len(many.gaps), 64 * 20)
        self.assertEqual(len(set(many.gaps)), len(many.gaps))

    def test_credential_columns_are_unavailable_and_redacted(self):
        for excluded in ("PasswordHash", "PasswordSalt", "passwordhash", "passwordsalt"):
            with self.subTest(column=excluded):
                catalog = deepcopy(self.catalog)
                mapping = catalog["relationship_types"][1]["binding"]["property_columns"]
                mapping[next(iter(mapping))] = excluded
                report = self.report(catalog=catalog)
                self.assertEqual(self.codes(report), self.UNASSESSED | {
                    "catalog-property-columns-unavailable",
                })
                self.assertNotIn(excluded, repr(report))

    def test_no_io_validation_verification_or_seed_assessment(self):
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file I/O")),
            patch.object(Path, "open", side_effect=AssertionError("unexpected path I/O")),
            patch.object(socket, "socket", side_effect=AssertionError("unexpected socket")),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch("validate.validate_catalog", side_effect=AssertionError),
            patch.object(i2, "validate_catalog", side_effect=AssertionError, create=True),
            patch.object(Verifier, "verify", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
            patch.object(i2, "prepare_import_intent", side_effect=AssertionError),
            patch.object(source_catalog, "persist_capture", side_effect=AssertionError),
        ):
            report = self.report()
            missing = self.report(catalog={**self.catalog, "relationship_types": []})
        self.assert_blocked(report)
        self.assert_blocked(missing)
        self.assertEqual(self.codes(missing), self.UNASSESSED | {"catalog-relationship-missing"})


class PropertyCatalogGapReportTests(unittest.TestCase):
    """Offline property-ID comparisons against decoded catalog declarations."""

    COMPARISON_CODES = frozenset({
        "catalog-property-record-missing",
        "catalog-property-record-ambiguous",
        "catalog-property-definitions-unavailable",
        "catalog-property-definitions-ambiguous",
        "catalog-property-declaration-mismatch",
        "definition-identity-ambiguous",
    })

    def setUp(self):
        self.catalog = load_catalog(
            Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        )
        self.entity = self.catalog["entity_types"][1]
        self.candidate = replace(
            definition(), identifier=self.entity["id"], source_ref="",
            grain=self.entity["grain"], key=tuple(self.entity["key"]),
            property_columns=tuple(self.entity["binding"]["property_columns"].items()),
            semantic_evidence=None,
        )

    def report(self, definitions=None, catalog=None):
        return i2.report_property_catalog_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            catalog=self.catalog if catalog is None else catalog,
        )

    def codes(self, report, index=0):
        return {gap.code for gap in report.gaps
                if gap.index == index and gap.code in self.COMPARISON_CODES}

    def assert_unverified(self, report, count=1):
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_exact_property_ids_match_and_map_order_is_irrelevant(self):
        reversed_map = replace(
            self.candidate,
            property_columns=tuple(reversed(self.candidate.property_columns)),
        )
        self.assertEqual(self.codes(self.report()), set())
        self.assertEqual(self.codes(self.report((reversed_map,))), set())
        self.assert_unverified(self.report((reversed_map,)))

    def test_missing_extra_duplicate_and_malformed_property_ids_are_fixed(self):
        candidate = replace(
            self.candidate,
            property_columns=tuple(self.candidate.property_columns[:-1]),
        )
        self.assertEqual(self.codes(self.report((candidate,))),
                         {"catalog-property-declaration-mismatch"})
        catalog = deepcopy(self.catalog)
        catalog["entity_types"][1]["properties"].append(
            deepcopy(catalog["entity_types"][1]["properties"][0])
        )
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {"catalog-property-definitions-ambiguous"},
        )
        catalog = deepcopy(self.catalog)
        catalog["entity_types"][1]["properties"] = [{"id": None}]
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {"catalog-property-definitions-unavailable"},
        )
        catalog = deepcopy(self.catalog)
        catalog["entity_types"][1]["properties"] = []
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {"catalog-property-declaration-mismatch"},
        )

    def test_missing_duplicate_and_relationship_records_are_independent(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"].remove(catalog["entity_types"][1])
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {"catalog-property-record-missing"},
        )
        catalog = deepcopy(self.catalog)
        catalog["entity_types"].append(deepcopy(catalog["entity_types"][1]))
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {"catalog-property-record-ambiguous"},
        )
        relationship = replace(
            self.candidate, kind="relationship", identifier="requires",
            property_columns=(("bom-id", "BOMId"), ("bom-quantity", "BOMQuantity")),
        )
        self.assertEqual(self.codes(self.report((relationship,))), set())

    def test_duplicate_definitions_and_invalid_kind_are_separate(self):
        report = self.report((self.candidate, self.candidate))
        self.assertEqual(self.codes(report, 0), {"definition-identity-ambiguous"})
        self.assertEqual(self.codes(report, 1), {"definition-identity-ambiguous"})
        self.assert_unverified(report, 2)

        relationship = replace(
            self.candidate, kind="relationship", identifier="requires",
            property_columns=(("bom-id", "BOMId"), ("bom-quantity", "BOMQuantity")),
        )
        report = self.report((relationship, relationship))
        self.assertEqual(self.codes(report, 0), {"definition-identity-ambiguous"})
        self.assertEqual(self.codes(report, 1), {"definition-identity-ambiguous"})
        self.assert_unverified(report, 2)

        invalid_kind = replace(self.candidate, kind="unknown", identifier="requires")
        report = self.report((invalid_kind,))
        self.assertEqual(self.codes(report), set())
        self.assert_unverified(report)

    def test_bounds_redaction_and_no_io(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"][1]["properties"] = [
            {"id": f"synthetic-{index}", "value": "private"} for index in range(512)
        ]
        self.assertEqual(self.codes(self.report(catalog=catalog)),
                         {"catalog-property-declaration-mismatch"})
        catalog["entity_types"][1]["properties"].append(
            {"id": "synthetic-512", "value": "private"}
        )
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(catalog=catalog)
        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
        ):
            report = self.report()
        self.assert_unverified(report)
        self.assertNotIn("SupplierId", repr(report))


class ReconciliationRuleCatalogGapReportTests(unittest.TestCase):
    """Offline duplicate/orphan reconciliation-rule comparisons."""

    COMPARISON_CODES = frozenset({
        "catalog-orphan-rule-unassessed",
        "catalog-reconciliation-record-missing",
        "catalog-reconciliation-record-ambiguous",
        "catalog-duplicate-policy-unavailable",
        "catalog-duplicate-policy-mismatch",
        "definition-identity-ambiguous",
    })

    def setUp(self):
        self.catalog = load_catalog(
            Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        )
        self.entity = self.catalog["entity_types"][1]
        policy = self.entity["binding"]["duplicate_policy"]
        self.candidate = replace(
            definition(), identifier=self.entity["id"], source_ref="",
            grain=self.entity["grain"], key=tuple(self.entity["key"]),
            property_columns=tuple(self.entity["binding"]["property_columns"].items()),
            duplicate_rule=policy, orphan_rule="no orphans",
            semantic_evidence=None,
        )

    def report(self, definitions=None, catalog=None):
        return i2.report_reconciliation_rule_catalog_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            catalog=self.catalog if catalog is None else catalog,
        )

    def codes(self, report, index=0):
        return {gap.code for gap in report.gaps
                if gap.index == index and gap.code in self.COMPARISON_CODES}

    def assert_unverified(self, report, count=1):
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_exact_duplicate_policy_and_orphan_unassessed(self):
        report = self.report()
        self.assertEqual(
            self.codes(report),
            {"catalog-orphan-rule-unassessed"},
        )
        self.assert_unverified(report)

        mismatch = replace(
            self.candidate, duplicate_rule="collapse-all",
        )
        report = self.report((mismatch,))
        self.assertEqual(
            self.codes(report),
            {"catalog-orphan-rule-unassessed", "catalog-duplicate-policy-mismatch"},
        )

    def test_missing_duplicate_and_malformed_record_fields_are_independent(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"].remove(catalog["entity_types"][1])
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {
                "catalog-orphan-rule-unassessed",
                "catalog-reconciliation-record-missing",
            },
        )

        catalog = deepcopy(self.catalog)
        catalog["entity_types"].append(deepcopy(catalog["entity_types"][1]))
        self.assertEqual(
            self.codes(self.report(catalog=catalog)),
            {
                "catalog-orphan-rule-unassessed",
                "catalog-reconciliation-record-ambiguous",
            },
        )

        for binding in (None, {}, {"duplicate_policy": None},
                        {"duplicate_policy": ""}, {"duplicate_policy": 7}):
            with self.subTest(binding=binding):
                catalog = deepcopy(self.catalog)
                catalog["entity_types"][1]["binding"] = binding
                self.assertEqual(
                    self.codes(self.report(catalog=catalog)),
                    {
                        "catalog-orphan-rule-unassessed",
                        "catalog-duplicate-policy-unavailable",
                    },
                )

    def test_duplicate_definitions_relationship_and_invalid_kind_are_separate(self):
        report = self.report((self.candidate, self.candidate))
        self.assertEqual(
            self.codes(report, 0),
            {"catalog-orphan-rule-unassessed", "definition-identity-ambiguous"},
        )
        self.assertEqual(
            self.codes(report, 1),
            {"catalog-orphan-rule-unassessed", "definition-identity-ambiguous"},
        )
        self.assert_unverified(report, 2)

        relationship = replace(
            self.candidate, kind="relationship", identifier="requires",
            property_columns=(("bom-id", "BOMId"), ("bom-quantity", "BOMQuantity")),
        )
        relationship = replace(
            relationship,
            duplicate_rule=self.catalog["relationship_types"][1]["binding"]["duplicate_policy"],
        )
        self.assertEqual(
            self.codes(self.report((relationship,))),
            {"catalog-orphan-rule-unassessed"},
        )

        invalid_kind = replace(self.candidate, kind="unknown")
        self.assertEqual(self.codes(self.report((invalid_kind,))), set())

    def test_catalog_limits_redaction_and_no_io(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"] = [
            deepcopy(self.entity) for _ in range(64)
        ]
        self.assert_unverified(self.report(catalog=catalog))
        catalog["entity_types"].append(deepcopy(self.entity))
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(catalog=catalog)
        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")

        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
            patch.object(i2, "prepare_import_intent", side_effect=AssertionError),
        ):
            report = self.report()
        self.assert_unverified(report)
        self.assertNotIn("collapse-identical-reject-conflicting", repr(report))


class OrphanReconciliationGapReportTests(unittest.TestCase):
    """Offline orphan count declarations, never independent row verification."""

    COMPARISON_CODES = frozenset({
        "orphan-rule-incomplete",
        "orphan-source-reference-incomplete",
        "orphan-row-check-not-performed",
        "orphan-row-check-ambiguous",
        "orphan-reconciliation-unavailable",
        "orphan-count-mismatch",
        "orphan-row-evidence-unverified",
    })

    def setUp(self):
        self.source_ref = "synthetic://saleslt/source"
        self.candidate = replace(
            definition(), source_ref=self.source_ref,
            orphan_rule="reject orphans",
            semantic_evidence=None,
        )
        self.check = i2.RowCheck(
            source_ref=self.source_ref,
            row_count=10,
            duplicate_count=0,
            orphan_count=0,
            reconciliation="synthetic-zero-state",
            evidence=evidence("independent-observation", "synthetic-row-observation"),
        )

    def report(self, definitions=None, row_checks=()):
        return i2.report_orphan_reconciliation_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            row_checks=row_checks,
        )

    def codes(self, report, index=0):
        return {gap.code for gap in report.gaps
                if gap.index == index and gap.code in self.COMPARISON_CODES}

    def assert_unverified(self, report, count=1):
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_zero_orphan_check_is_reported_but_never_verified(self):
        report = self.report(row_checks=(self.check,))
        self.assertEqual(
            self.codes(report),
            {"orphan-row-evidence-unverified"},
        )
        self.assert_unverified(report)

    def test_missing_and_malformed_definitions_fail_fixed(self):
        report = self.report(row_checks=(self.check,))
        self.assert_unverified(report)

        missing_rule = replace(self.candidate, orphan_rule="")
        report = self.report((missing_rule,), (self.check,))
        self.assertIn(i2.DefinitionGap(0, "orphan-rule-incomplete"),
                      report.gaps)
        self.assert_unverified(report)

        missing_source = replace(self.candidate, source_ref="")
        report = self.report((missing_source,), ())
        self.assertIn(i2.DefinitionGap(0, "orphan-source-reference-incomplete"),
                      report.gaps)
        self.assert_unverified(report)

    def test_nonzero_ambiguous_and_malformed_checks_are_independent(self):
        nonzero = replace(self.check, orphan_count=2)
        report = self.report(row_checks=(nonzero,))
        self.assertEqual(
            self.codes(report),
            {"orphan-count-mismatch", "orphan-row-evidence-unverified"},
        )

        missing_reconciliation = replace(self.check, reconciliation="")
        report = self.report(row_checks=(missing_reconciliation,))
        self.assertEqual(
            self.codes(report),
            {
                "orphan-reconciliation-unavailable",
                "orphan-row-evidence-unverified",
            },
        )

        report = self.report(row_checks=(self.check, self.check))
        self.assertEqual(
            self.codes(report),
            {"orphan-row-check-ambiguous"},
        )

        report = self.report(row_checks=())
        self.assertEqual(
            self.codes(report),
            {"orphan-row-check-not-performed"},
        )

    def test_invalid_inputs_limits_redaction_and_no_io(self):
        for invalid in (None, [], [self.check], "row-checks"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_orphan_reconciliation_gaps(
                        definitions=(self.candidate,), row_checks=invalid,
                    )
                self.assertEqual(caught.exception.code,
                                 "ORPHAN_RECONCILIATION_INPUT")

        malformed = (
            replace(self.check, source_ref=""),
            replace(self.check, source_ref=7),
            replace(self.check, row_count=-1),
            replace(self.check, duplicate_count=-1),
            replace(self.check, orphan_count=-1),
        )
        for check in malformed:
            with self.subTest(check=check):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_orphan_reconciliation_gaps(
                        definitions=(self.candidate,), row_checks=(check,),
                    )
                self.assertEqual(caught.exception.code,
                                 "ORPHAN_RECONCILIATION_INPUT")

        checks = tuple(replace(
            self.check, source_ref=f"synthetic://source/{index}"
        ) for index in range(64))
        report = self.report((self.candidate,) * 64, checks)
        self.assert_unverified(report, 64)

        over = checks + (replace(checks[-1], source_ref="synthetic://extra"),)
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(row_checks=over)
        self.assertEqual(caught.exception.code,
                         "ORPHAN_RECONCILIATION_LIMIT")

        marker = "synthetic-private-row-marker"
        private_check = replace(
            self.check, reconciliation=marker,
        )
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
        ):
            report = self.report(row_checks=(private_check,))
        self.assertNotIn(marker, repr(report))
        self.assert_unverified(report)


class I2P2AggregateReconciliationGapReportTests(unittest.TestCase):
    """Aggregate offline I2-P2 gaps without I2 admission or draft bytes."""

    def setUp(self):
        self.catalog = load_catalog(
            Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        )
        entity = self.catalog["entity_types"][1]
        self.candidate = replace(
            definition(), identifier=entity["id"], source_ref="",
            grain=entity["grain"], key=tuple(entity["key"]),
            property_columns=tuple(entity["binding"]["property_columns"].items()),
            duplicate_rule=entity["binding"]["duplicate_policy"],
            orphan_rule="no orphans", semantic_evidence=None,
        )

    def report(self, definitions=None, catalog=None, row_checks=(), draft_format=""):
        return i2.report_i2_p2_reconciliation_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            catalog=self.catalog if catalog is None else catalog,
            row_checks=row_checks,
            draft_format=draft_format,
        )

    def test_missing_and_forbidden_draft_formats_are_distinct(self):
        report = self.report()
        self.assertIn(i2.DefinitionGap(-1, "i2-draft-format-unavailable"),
                      report.gaps)
        self.assertEqual(report.unresolved_candidates, (0,))
        self.assertEqual(report.persistence, "blocked")

        for draft_format in (
            "i1-canonical-json-0.1.0",
            "0003_source_catalog_import",
            "ontology_catalog_import",
        ):
            with self.subTest(draft_format=draft_format):
                report = self.report(draft_format=draft_format)
                self.assertIn(i2.DefinitionGap(-1, "i2-draft-format-not-i2"),
                              report.gaps)
                self.assertNotIn(draft_format, repr(report))

    def test_aggregate_preserves_fixed_gap_order_and_deduplicates(self):
        report = self.report()
        same = self.report()
        self.assertEqual(report, same)
        self.assertEqual(len(report.gaps), len(set(report.gaps)))
        self.assertTrue(all(gap.index >= -1 for gap in report.gaps))

    def test_unresolved_candidates_and_blocked_status(self):
        report = self.report((self.candidate, self.candidate),
                             draft_format="0003_source_catalog_import")
        self.assertEqual(report.unresolved_candidates, (0, 1))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_definition_and_catalog_limits_and_no_io(self):
        definitions = (self.candidate,) * 64
        report = self.report(definitions)
        self.assertEqual(report.unresolved_candidates, tuple(range(64)))
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report((self.candidate,) * 65)
        self.assertEqual(caught.exception.code, "DEFINITION_REPORT_LIMIT")

        catalog = deepcopy(self.catalog)
        catalog["entity_types"] = [
            deepcopy(catalog["entity_types"][1]) for _ in range(64)
        ]
        self.report(catalog=catalog)
        catalog["entity_types"].append(deepcopy(catalog["entity_types"][1]))
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(catalog=catalog)
        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")

        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
            patch.object(socket, "socket", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "validate_catalog", side_effect=AssertionError, create=True),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
        ):
            report = self.report(draft_format="unverified-synthetic-format")
        self.assert_unverified = True
        self.assertEqual(report.persistence, "blocked")


class EntityCatalogGapReportTests(unittest.TestCase):
    """Offline comparisons against decoded, deliberately unvalidated declarations."""

    COMPARISON_CODES = frozenset({
        "catalog-entity-missing", "catalog-entity-ambiguous",
        "definition-identity-ambiguous", "catalog-grain-unavailable",
        "catalog-key-unavailable", "catalog-property-columns-unavailable",
        "catalog-grain-mismatch", "catalog-key-mismatch",
        "catalog-property-columns-mismatch", "catalog-relationship-unassessed",
    })

    def setUp(self):
        self.catalog = load_catalog(
            Path(__file__).parent / "fixtures" / "supply-chain.catalog.json"
        )
        self.entity = self.catalog["entity_types"][1]
        self.candidate = self.from_entity(self.entity)

    def from_entity(self, entity):
        return replace(
            definition(), identifier=entity["id"], source_ref="",
            grain=entity["grain"], key=tuple(entity["key"]),
            property_columns=tuple(entity["binding"]["property_columns"].items()),
            semantic_evidence=None,
        )

    def report(self, definitions=None, catalog=None):
        return i2.report_entity_catalog_gaps(
            definitions=(self.candidate,) if definitions is None else definitions,
            catalog=self.catalog if catalog is None else catalog,
        )

    def codes(self, report, index=0):
        return {gap.code for gap in report.gaps
                if gap.index == index and gap.code in self.COMPARISON_CODES}

    def assert_unverified(self, report, count=1):
        self.assertIs(type(report), i2.DefinitionGapReport)
        self.assertEqual(report.unresolved_candidates, tuple(range(count)))
        self.assertEqual(report.source_verification, "not-assessed")
        self.assertEqual(report.catalog_reconciliation, "not-assessed")
        self.assertEqual(report.semantic_approval, "not-assessed")
        self.assertEqual(report.row_checks, "not-performed")
        self.assertEqual(report.persistence, "blocked")

    def test_exact_fixture_entity_preserves_declaration_gap_and_blocked_status(self):
        report = self.report()
        self.assertEqual(report.gaps, (i2.DefinitionGap(0, "source-reference-incomplete"),))
        self.assertEqual(self.codes(report), set())
        self.assert_unverified(report)
        with self.assertRaises(FrozenInstanceError):
            report.persistence = "allowed"

    def test_each_field_mismatch_and_property_map_order(self):
        other = self.catalog["entity_types"][0]
        changes = (
            ({"grain": other["grain"]}, "catalog-grain-mismatch"),
            ({"key": (self.candidate.property_columns[1][0],)}, "catalog-key-mismatch"),
            ({"property_columns": (
                (self.candidate.property_columns[0][0],
                 other["binding"]["property_columns"][other["key"][0]]),
                self.candidate.property_columns[1],
            )}, "catalog-property-columns-mismatch"),
        )
        for change, code in changes:
            with self.subTest(code=code):
                report = self.report((replace(self.candidate, **change),))
                self.assertEqual(self.codes(report), {code})
                self.assert_unverified(report)
        reversed_map = replace(
            self.candidate, property_columns=tuple(reversed(self.candidate.property_columns))
        )
        self.assertEqual(self.codes(self.report((reversed_map,))), set())

    def test_composite_key_order_uses_existing_fixture_properties(self):
        catalog = deepcopy(self.catalog)
        entity = catalog["entity_types"][1]
        entity["key"] = list(entity["binding"]["property_columns"])
        candidate = self.from_entity(entity)
        self.assertEqual(len(candidate.key), 2)
        self.assertEqual(self.codes(self.report((candidate,), catalog)), set())
        self.assertEqual(
            self.codes(self.report((replace(candidate, key=tuple(reversed(candidate.key))),),
                                   catalog)),
            {"catalog-key-mismatch"},
        )
        entity["key"].reverse()
        self.assertEqual(self.codes(self.report((candidate,), catalog)),
                         {"catalog-key-mismatch"})

    def test_missing_and_duplicate_entity_ids_and_duplicate_definitions(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"].remove(catalog["entity_types"][1])
        self.assertEqual(self.codes(self.report(catalog=catalog)), {"catalog-entity-missing"})
        catalog = deepcopy(self.catalog)
        catalog["entity_types"].append(deepcopy(catalog["entity_types"][1]))
        for supplied in (catalog, {**catalog, "entity_types": list(reversed(catalog["entity_types"]))}):
            self.assertEqual(self.codes(self.report(catalog=supplied)),
                             {"catalog-entity-ambiguous"})
        report = self.report((self.candidate, self.candidate))
        for index in (0, 1):
            self.assertEqual(self.codes(report, index), {"definition-identity-ambiguous"})
        self.assert_unverified(report, 2)

    def test_definition_and_catalog_ambiguity_are_independent(self):
        definitions = (self.candidate, self.candidate)
        catalog = deepcopy(self.catalog)
        duplicate = deepcopy(catalog["entity_types"][1])
        duplicate["grain"] = catalog["entity_types"][0]["grain"]
        catalog["entity_types"].append(duplicate)
        report = self.report(definitions, catalog)
        for index in (0, 1):
            self.assertEqual(self.codes(report, index), {
                "definition-identity-ambiguous", "catalog-entity-ambiguous",
            })
        self.assert_unverified(report, 2)
        catalog["entity_types"] = [
            entity for entity in catalog["entity_types"]
            if entity["id"] != self.candidate.identifier
        ]
        report = self.report(definitions, catalog)
        for index in (0, 1):
            self.assertEqual(self.codes(report, index), {
                "definition-identity-ambiguous", "catalog-entity-missing",
            })
        self.assert_unverified(report, 2)

    def test_relationship_is_never_compared_even_with_matching_id(self):
        relationship = replace(self.candidate, kind="relationship", endpoint_columns=())
        declarations = i2.report_definition_gaps(definitions=(relationship,))
        report = self.report((relationship,))
        self.assertTrue(set(declarations.gaps) <= set(report.gaps))
        self.assertEqual(self.codes(report), {"catalog-relationship-unassessed"})
        self.assert_unverified(report)

    def test_missing_and_malformed_fields_are_independently_unavailable(self):
        cases = (
            ("grain", None, "catalog-grain-unavailable"),
            ("grain", "", "catalog-grain-unavailable"),
            ("grain", 7, "catalog-grain-unavailable"),
            ("key", None, "catalog-key-unavailable"),
            ("key", [], "catalog-key-unavailable"),
            ("key", [None], "catalog-key-unavailable"),
            ("binding", None, "catalog-property-columns-unavailable"),
            ("binding", {}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": None}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": []}, "catalog-property-columns-unavailable"),
            ("binding", {"property_columns": {"": None}},
             "catalog-property-columns-unavailable"),
        )
        for field, value, code in cases:
            with self.subTest(field=field, value=value):
                catalog = deepcopy(self.catalog)
                catalog["entity_types"][1][field] = value
                report = self.report(catalog=catalog)
                self.assertEqual(self.codes(report), {code})
                self.assert_unverified(report)
        for field, code in (("grain", "catalog-grain-unavailable"),
                            ("key", "catalog-key-unavailable"),
                            ("binding", "catalog-property-columns-unavailable")):
            with self.subTest(missing=field):
                catalog = deepcopy(self.catalog)
                del catalog["entity_types"][1][field]
                self.assertEqual(self.codes(self.report(catalog=catalog)), {code})

    def test_valid_fields_compare_independently_of_incomplete_declaration(self):
        other = self.catalog["entity_types"][0]
        candidate = replace(self.candidate, grain=None)
        catalog = deepcopy(self.catalog)
        entity = catalog["entity_types"][1]
        entity["grain"] = other["grain"]
        entity["key"] = [self.candidate.property_columns[1][0]]
        entity["binding"]["property_columns"][self.candidate.key[0]] = (
            other["binding"]["property_columns"][other["key"][0]]
        )
        report = self.report((candidate,), catalog)
        self.assertIn(i2.DefinitionGap(0, "grain-incomplete"), report.gaps)
        self.assertEqual(self.codes(report), {
            "catalog-key-mismatch", "catalog-property-columns-mismatch",
        })
        self.assert_unverified(report)

    def test_password_columns_are_unavailable_and_redacted(self):
        for excluded in ("PasswordHash", "PasswordSalt", "passwordhash", "passwordsalt"):
            with self.subTest(excluded=excluded):
                catalog = deepcopy(self.catalog)
                mapping = catalog["entity_types"][1]["binding"]["property_columns"]
                mapping[next(iter(mapping))] = excluded
                report = self.report(catalog=catalog)
                self.assertEqual(self.codes(report), {"catalog-property-columns-unavailable"})
                self.assertNotIn(excluded, repr(report))
                self.assert_unverified(report)

    def test_invalid_catalog_structure_and_ids_raise_fixed_redacted_error(self):
        marker = "synthetic-private-input-marker"
        invalid = (
            None, [], marker, {}, {"entity_types": None}, {"entity_types": {}},
            {"entity_types": [None]}, {"entity_types": [marker]},
            *({"entity_types": [{"id": value}]} for value in
              (None, 7, b"private", "", " ", [], marker * 30)),
            {"entity_types": [{}]},
        )
        for catalog in invalid:
            with self.subTest(kind=type(catalog).__name__):
                with self.assertRaises(i2.SeedContractError) as caught:
                    i2.report_entity_catalog_gaps(
                        definitions=(self.candidate,), catalog=catalog,
                    )
                self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_INPUT")
                self.assertEqual(str(caught.exception), "CATALOG_COMPARISON_INPUT")
                self.assertNotIn(marker, repr(caught.exception))

    def test_catalog_limits_boundary_and_one_over(self):
        catalog = deepcopy(self.catalog)
        catalog["entity_types"] = [deepcopy(self.entity) for _ in range(64)]
        self.assert_unverified(self.report(catalog=catalog))
        catalog["entity_types"].append(deepcopy(self.entity))
        with self.assertRaises(i2.SeedContractError) as caught:
            self.report(catalog=catalog)
        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")
        for member in ("key", "property_columns"):
            with self.subTest(member=member):
                for size in (512, 513):
                    catalog = deepcopy(self.catalog)
                    entity = catalog["entity_types"][1]
                    if member == "key":
                        entity["key"] = [self.candidate.key[0]] * size
                    else:
                        # Integer keys deliberately make this an invalid decoded map,
                        # not invented catalog or operational property declarations.
                        entity["binding"]["property_columns"] = dict.fromkeys(range(size), None)
                    if size == 512:
                        self.assert_unverified(self.report(catalog=catalog))
                    else:
                        with self.assertRaises(i2.SeedContractError) as caught:
                            self.report(catalog=catalog)
                        self.assertEqual(caught.exception.code, "CATALOG_COMPARISON_LIMIT")

    def test_order_bounded_output_and_redaction(self):
        candidates = tuple(self.from_entity(entity) for entity in self.catalog["entity_types"])
        catalog = deepcopy(self.catalog)
        catalog["entity_types"][0]["grain"] = self.entity["grain"]
        report = self.report(candidates, catalog)
        self.assertEqual(report, self.report(candidates, catalog))
        self.assertEqual(report, self.report(
            candidates, {**catalog, "entity_types": list(reversed(catalog["entity_types"]))}
        ))
        self.assertEqual(tuple(gap.index for gap in report.gaps),
                         tuple(sorted(gap.index for gap in report.gaps)))
        self.assertEqual(self.codes(report, 0), {"catalog-grain-mismatch"})
        self.assert_unverified(report, len(candidates))
        for entity in self.catalog["entity_types"]:
            for value in (entity["id"], entity["grain"], *entity["key"],
                          *entity["binding"]["property_columns"],
                          *entity["binding"]["property_columns"].values()):
                self.assertNotIn(value, repr(report))
        for candidate in candidates:
            for name, column in candidate.property_columns:
                self.assertNotIn(name, repr(report))
                self.assertNotIn(column, repr(report))
        for gap in report.gaps:
            self.assertIs(type(gap), i2.DefinitionGap)
            self.assertEqual({field.name for field in fields(gap)}, {"index", "code"})
        self.assertTrue(all(not isinstance(getattr(report, f.name), bytes) for f in fields(report)))
        many = self.report((self.candidate,) * 64)
        self.assert_unverified(many, 64)
        self.assertLessEqual(len(many.gaps), 64 * 20)
        self.assertEqual(len(set(many.gaps)), len(many.gaps))

    def test_no_io_schema_validation_verification_or_seed_assessment(self):
        empty_catalog = {**self.catalog, "entity_types": []}
        with (
            patch("builtins.open", side_effect=AssertionError("unexpected file I/O")),
            patch.object(Path, "open", side_effect=AssertionError("unexpected path I/O")),
            patch.object(socket, "socket", side_effect=AssertionError("unexpected socket")),
            patch.object(socket, "create_connection", side_effect=AssertionError),
            patch.object(sqlite3, "connect", side_effect=AssertionError),
            patch("validate.validate_catalog", side_effect=AssertionError("unexpected schema validation")),
            patch.object(i2, "validate_catalog", side_effect=AssertionError("unexpected schema validation"),
                         create=True),
            patch.object(Verifier, "verify", side_effect=AssertionError),
            patch.object(i2, "_verify", side_effect=AssertionError),
            patch.object(i2, "assess_seed", side_effect=AssertionError),
            patch.object(i2, "prepare_import_intent", side_effect=AssertionError),
        ):
            reports = (self.report(), self.report(catalog=empty_catalog))
        self.assertEqual(self.codes(reports[0]), set())
        self.assertEqual(self.codes(reports[1]), {"catalog-entity-missing"})
        for report in reports:
            self.assert_unverified(report)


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
