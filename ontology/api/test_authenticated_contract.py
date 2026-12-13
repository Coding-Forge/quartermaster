"""Independent I3 wire-contract tests; no store, identity client or server."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import TypeAdapter, ValidationError
from api import authenticated_contract as c


GENERATION = "00000000-0000-4000-8000-000000000001"
CORRELATION = "00000000-0000-4000-8000-000000000002"
STAMP = {"store_generation": GENERATION, "recorded_checkpoint": 25}


class AuthenticatedContractTests(unittest.TestCase):
    def assert_invalid(self, model, value):
        with self.assertRaises((ValidationError, ValueError)):
            TypeAdapter(model).validate_python(value, strict=True)

    def test_exact_capabilities_no_execution_or_grant_extensions(self):
        value = {
            "contract": "ontology-v1-proposed",
            "mode": "authenticated-synthetic-proposal",
            "stamp": STAMP, "correlation_id": CORRELATION,
            "catalog_schema_versions": ["1.0.0"], "registered_tools": [],
        }
        dto = c.Capabilities.model_validate(value)
        self.assertEqual(dto.model_dump(), value)
        with self.assertRaises(ValidationError):
            dto.mode = "other"
        for field in value:
            missing = dict(value)
            del missing[field]
            self.assert_invalid(c.Capabilities, missing)
        for change in (
            {"registered_tools": ["execute"]}, {"grants": []},
            {"mode": "local-test-identities"}, {"catalog_schema_versions": ["1", "1"]},
            {"contract": "ontology-v1"},
        ):
            self.assert_invalid(c.Capabilities, {**value, **change})

    def test_safe_counters_never_coerce_boolean_string_or_float(self):
        for kind, lower in ((c.Checkpoint, 0), (c.Revision, 1)):
            for value in (lower, 9007199254740991):
                self.assertEqual(TypeAdapter(kind).validate_python(value, strict=True), value)
            for value in (True, False, "1", 1.0, -1, 9007199254740992, None):
                with self.subTest(kind=kind, value=value):
                    self.assert_invalid(kind, value)
        self.assert_invalid(c.Revision, 0)

    def test_uuid_hash_utc_identifier_and_cursor_are_exact_not_repaired(self):
        cases = (
            (c.UUID, GENERATION, [GENERATION.upper(), GENERATION.replace("-", ""), " "+GENERATION]),
            (c.Hash, "a"*64, ["A"*64, "a"*63, "a"*65, "g"*64]),
            (c.UtcInstant, "2026-12-01T12:00:00.1234567Z", [
                "2026-12-01T12:00:00+00:00", "2026-12-01t12:00:00z",
                "2026-02-30T12:00:00Z", "2026-12-01T12:00:00.12345678Z",
            ]),
            (c.Id, "supply-chain.v1", ["Supply", " supplier", "supplier/", "a"*129]),
            (c.OpaqueCursor, "é"*2048, ["", "é"*2049]),
        )
        # Include alphabetic hex in the canonical-UUID case.
        cases = ((c.UUID, "abcdefab-0000-4000-8000-000000000001", [
            "ABCDEFAB-0000-4000-8000-000000000001", GENERATION.replace("-", ""),
            " "+GENERATION,
        ]),) + cases[1:]
        for kind, valid, invalid in cases:
            self.assertEqual(TypeAdapter(kind).validate_python(valid, strict=True), valid)
            for value in invalid:
                with self.subTest(kind=kind, value=value):
                    self.assert_invalid(kind, value)

    def test_version128_applies_to_top_level_and_nested_pin(self):
        v128 = "1"*124 + ".0.0"
        pin = {
            "store_generation": GENERATION, "use_case_uid": GENERATION,
            "use_case_id": "impact", "assignment_revision": 2,
            "catalog_uid": GENERATION, "catalog_id": "supply-chain",
            "catalog_version": v128, "release_uid": GENERATION,
            "release_hash": "a"*64,
            "hash_domain": "ontology-published-canonical-document-v1",
        }
        self.assertEqual(len(v128), 128)
        self.assertEqual(c.CatalogPin.model_validate(pin).catalog_version, v128)
        for version in ("1"*125+".0.0", "01.0.0", "1.0", "1.0.0-preview", " 1.0.0"):
            self.assert_invalid(c.Version, version)
            self.assert_invalid(c.CatalogPin, {**pin, "catalog_version": version})
        assignment = {
            "use_case_uid": GENERATION, "use_case_id": "impact",
            "assignment_revision": 2, "target": pin, "state": "published",
            "current_state": "published", "stamp": STAMP, "inspection_only": False,
            "correlation_id": CORRELATION, "history_completeness": "complete",
        }
        c.AssignmentView.model_validate(assignment)
        invalid = deepcopy(assignment)
        invalid["target"]["catalog_version"] = "1"*125+".0.0"
        self.assert_invalid(c.AssignmentView, invalid)

    def test_nullable_assignment_and_binding_members_are_required_and_counters_independent(self):
        assignment = {
            "use_case_uid": GENERATION, "use_case_id": "impact",
            "assignment_revision": 7, "target": None, "state": "unassigned",
            "current_state": "unassigned", "stamp": STAMP, "inspection_only": False,
            "correlation_id": CORRELATION, "history_completeness": "complete",
        }
        self.assertEqual(c.AssignmentView.model_validate(assignment).assignment_revision, 7)
        del assignment["target"]
        self.assert_invalid(c.AssignmentView, assignment)
        binding = {
            "use_case_uid": GENERATION, "source_uid": CORRELATION, "source_id": "source",
            "binding_uid": None, "binding_revision": 0, "state": "unbound",
            "current_state": "unbound", "target": None, "stamp": STAMP,
            "inspection_only": True, "correlation_id": CORRELATION,
            "history_completeness": "complete",
        }
        c.BindingView.model_validate(binding)
        for change in ({"inspection_only": False}, {"binding_revision": 1},
                       {"binding_uid": GENERATION}, {"execution_token": "forbidden"}):
            self.assert_invalid(c.BindingView, {**binding, **change})

    def test_page_requires_truthful_shape_and_never_cursor_only_or_hidden_counts(self):
        page = {
            "items": [], "next_cursor": None, "stamp": STAMP,
            "inspection_only": False, "correlation_id": CORRELATION,
            "history_completeness": "complete", "gaps": [],
        }
        model = c.Page[c.CatalogCapability]
        self.assertEqual(model.model_validate(page).model_dump(), page)
        for field in page:
            missing = dict(page)
            del missing[field]
            self.assert_invalid(model, missing)
        for change in (
            {"next_cursor": "opaque"}, {"total": 0}, {"hidden_count": 1},
            {"items": [{"catalog_id": "a", "name": "A", "actions": ["publish"]}]},
            {"items": [{"catalog_id": "a", "name": "A", "actions": ["read", "read"]}]},
            {"items": [{"catalog_id": "a", "name": "A", "actions": ["read"]}]*101},
        ):
            self.assert_invalid(model, {**page, **change})

    def test_history_preserves_import_facts_and_stored_segment_identity(self):
        event = {
            "change_ref": GENERATION, "change_seq": 25,
            "recorded_at": "2026-12-01T13:00:00Z", "action": "baseline-import",
            "revision": 8, "content_revision": None, "actor_ref": None,
            "origin": "mock-import", "prior_target": None,
            "new_target": {"kind": "record", "record_uid": CORRELATION,
                           "record_revision": 2, "segment_no": 9},
            "inspection_only": True, "availability": "available",
            "history_completeness": "baseline-only",
        }
        self.assertEqual(c.HistoryEvent.model_validate(event).model_dump(), event)
        for change in ({"legacy_claim": {}}, {"inspection_only": False}, {"origin": "legacy"}):
            self.assert_invalid(c.HistoryEvent, {**event, **change})
        self.assert_invalid(c.HistoryGap, {
            "code": "baseline-only", "from_revision": 5, "to_revision": 4,
        })

    def test_fixed_error_required_null_detail_bounded_issues_and_no_reflected_message(self):
        error = {
            "code": "scope-denied", "message": "Operation denied.",
            "request_id": GENERATION, "correlation_id": CORRELATION,
            "retryable": False, "outcome": "not-applicable",
            "issues": [], "issues_truncated": False, "detail": None,
        }
        self.assertEqual(c.Error.model_validate(error).model_dump(), error)
        for change in (
            {"message": "secret from exception"}, {"retryable": True}, {"outcome": "unknown"},
            {"code": "arbitrary"}, {"oid": GENERATION},
            {"issues": [{"path": ["attacker-secret"], "code": "format"}]},
            {"issues": [{"path": ["$unknown"], "code": "format"}]*21},
            {"detail": {"kind": "history-availability", "history_completeness": "unavailable",
                        "gaps": [], "stub": None}},
        ):
            self.assert_invalid(c.Error, {**error, **change})
        del error["detail"]
        self.assert_invalid(c.Error, error)

    def test_selector_pairs_and_page_state_forbid_coercion_and_secret_extensions(self):
        for value in (
            {"checkpoint": 1}, {"store_generation": GENERATION},
            {"dataset_uid": GENERATION}, {"dataset_manifest_hash": "a"*64},
            {"checkpoint": True, "store_generation": GENERATION}, {"offset": 1},
        ):
            self.assert_invalid(c.Query, value)
        state = {
            "operation": c.Operation.CATALOGS, "canonical_route": "/ontology/v1/catalogs",
            "normalized_query": c.Query(), "limit": 1, "subject_binding": "subject",
            "tenant_id": GENERATION, "workspace_id": CORRELATION, "policy_epoch": "epoch",
            "store_generation": GENERATION, "recorded_checkpoint": 25,
            "relevant_assignment_binding_status_fingerprint": "a"*64,
            "last_admitted_stable_key": ("a",), "issued_at": "2026-12-01T12:00:00Z",
            "expires_at": "2026-12-01T12:05:00Z",
        }
        dto = c.PageState.model_validate(state)
        with self.assertRaises(ValidationError):
            dto.limit = 2
        for change in ({"limit": True}, {"limit": 101}, {"bearer": "secret"},
                       {"last_admitted_stable_key": ()}, {"profile": "secret"}):
            self.assert_invalid(c.PageState, {**state, **change})
