"""Independent I4 orchestration, oracle, admission and final-delivery tests."""

import ast
from copy import deepcopy
from dataclasses import asdict, replace
import importlib
import inspect
import json
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch

from test_dependency_resolution import (
    DependencyFixture, EVIDENCE_LABELS, OTHER_UID, PROGRAM, SUBJECT, SUPPLIER,
    canonical, is_group_payload_sql, module_tree,
)
from dependency_execution import (
    DependencyExecutionService, DependencyExecutionSettings, DependencyFailure,
    DependencyResult, PreparedDependencyPlan, SourceContext,
)
from dependency_resolution import EvidenceBatch, MetadataResolutionProof, plan_fingerprint
from operational_records import OperationalError
from operational_example import synthetic_scenario


class DependencyExecutionBoundaryTests(unittest.TestCase):
    def test_settings_are_disabled_by_default(self):
        execution = importlib.import_module("dependency_execution")
        settings = execution.DependencyExecutionSettings()
        self.assertIs(settings.enabled, False)

    def test_settings_do_not_coerce_non_boolean_enablement(self):
        execution = importlib.import_module("dependency_execution")
        from operational_records import OperationalError

        for value in (0, 1, None, "true", "false", [], {}):
            with self.subTest(value=value):
                with self.assertRaises((OperationalError, TypeError, ValueError)):
                    execution.DependencyExecutionSettings(enabled=value)

    def test_service_keeps_four_operations_separate(self):
        execution = importlib.import_module("dependency_execution")
        service = execution.DependencyExecutionService
        methods = [
            getattr(service, name)
            for name in (
                "discover_sources", "get_semantic_context",
                "prepare_dependency_plan", "execute_query_plan",
            )
        ]
        self.assertTrue(all(callable(method) for method in methods))
        self.assertEqual(len({id(method) for method in methods}), 4)

    def test_public_operations_do_not_accept_caller_authority_or_sql(self):
        execution = importlib.import_module("dependency_execution")
        forbidden = {
            "sql", "query", "mapping", "registry", "profile", "allowlist",
            "subject_binding", "policy_epoch", "program_ids", "programs",
            "proof_phase", "phase", "authority", "grants",
        }
        for name in (
            "discover_sources", "get_semantic_context",
            "prepare_dependency_plan", "execute_query_plan",
        ):
            with self.subTest(operation=name):
                signature = inspect.signature(
                    getattr(execution.DependencyExecutionService, name)
                )
                self.assertTrue(
                    forbidden.isdisjoint(signature.parameters),
                    str(signature),
                )

    def test_no_fixture_answer_or_historical_inspection_execution_bridge(self):
        for name in ("dependency_resolution", "dependency_execution",
                     "adapters.synthetic_dependency_sql"):
            with self.subTest(module=name):
                for node in ast.walk(module_tree(name)):
                    if not isinstance(node, ast.Call):
                        continue
                    called = (
                        node.func.attr if isinstance(node.func, ast.Attribute)
                        else node.func.id if isinstance(node.func, ast.Name)
                        else None
                    )
                    self.assertNotIn(
                        called,
                        {"fixture_result", "call_tool", "inspect_record",
                         "apply_group", "append_group"},
                    )


class ExecutionFixture(DependencyFixture):
    async def prepare(self, supplier=SUPPLIER):
        discovery = await self.service.discover_sources(
            call=self.call, use_case_id=self.registration.use_case_id)
        self.assertNotIsInstance(discovery, DependencyFailure, discovery)
        self.assertEqual(len(discovery.sources), 1)
        semantics = await self.service.get_semantic_context(
            call=self.call, use_case_id=self.registration.use_case_id,
            source_id="quartermaster-gold")
        self.assertNotIsInstance(semantics, DependencyFailure, semantics)
        self.assertIsInstance(semantics.context, SourceContext)
        context = semantics.context
        plan = await self.service.prepare_dependency_plan(
            call=self.call, use_case_id=self.registration.use_case_id,
            context=context, expected_pin=context.pin, operation="supplier_dependencies",
            source_id="quartermaster-gold", supplier_id=supplier)
        self.assertIsInstance(plan, PreparedDependencyPlan, plan)
        return context, plan

    async def execute(self, plan, **kwargs):
        return await self.service.execute_query_plan(
            call=kwargs.pop("call", self.call),
            use_case_id=self.registration.use_case_id, plan=plan, **kwargs)

    def failure(self, result, outcome=None, code=None):
        self.assertIsInstance(result, DependencyFailure, result)
        if outcome:
            self.assertEqual(result.outcome, outcome)
        if code:
            self.assertEqual(result.code, code)
        self.assertEqual(set(asdict(result)), {"outcome", "code", "correlation_id", "message"})
        encoded = json.dumps(asdict(result))
        for secret in ("PRIVATE", "SELECT", "DEMO-PART", "BOMQuantity", "password"):
            self.assertNotIn(secret, encoded)

    def payload_queries(self):
        return [e for e in self.sql_client.events if e[0] == "sql" and any(
            token in e[1] for token in ("GroupHistory", "record_bytes", "segment_bytes", "envelope"))]

    def reset_trace(self):
        self.assert_clean()
        self.sql_client.events.clear()
        self.sql_client.sessions.clear()


class DependencyExecutionTests(ExecutionFixture, unittest.IsolatedAsyncioTestCase):
    async def test_disabled_default_and_disabled_bundle_touch_no_collaborators(self):
        exploding = Mock(side_effect=AssertionError("disabled collaborator touched"))
        with patch.object(self.dependencies.profile.__class__, "validate", exploding):
            for bundle in (None, self.bundle):
                service = DependencyExecutionService(dependencies=bundle)
                for name, args in (
                    ("discover_sources", {}),
                    ("get_semantic_context", {"source_id": "quartermaster-gold"}),
                    ("prepare_dependency_plan", {
                        "context": None, "expected_pin": None, "operation": "supplier_dependencies",
                        "source_id": "quartermaster-gold", "supplier_id": SUPPLIER}),
                    ("execute_query_plan", {"plan": None}),
                ):
                    result = await getattr(service, name)(
                        call=self.call, use_case_id=self.registration.use_case_id, **args)
                    self.failure(result, "unsupported", "operation-unavailable")
            exploding.assert_not_called()
        self.assertEqual(self.sql_client.events, [])

    async def test_enabled_requires_every_explicit_mock_dependency_and_exact_permit(self):
        with self.assertRaises(OperationalError):
            DependencyExecutionService(settings=DependencyExecutionSettings(enabled=True))
        for field in ("reader", "authority", "audit", "validator", "retained_format",
                      "clock", "cancellation", "permit"):
            with self.subTest(field=field), self.assertRaises(OperationalError):
                DependencyExecutionService(settings=DependencyExecutionSettings(enabled=True),
                                           dependencies=replace(self.bundle, **{field: None}))
        self.assertEqual(self.sql_client.events, [])

    async def test_explicit_discovery_context_preparation_and_local_review_read_no_payload(self):
        # Even with no retained group payload, metadata calls must not fetch it.
        saved = self.sql_client.tables.pop("GroupHistory")
        context, plan = await self.prepare()
        self.assertEqual(self.payload_queries(), [])
        self.assertEqual(context.payload_validation, "not-performed")
        self.assertEqual(plan.payload_validation, "not-performed")
        before = list(self.sql_client.events)
        displayed_for_local_review = plan.document()
        self.assertEqual(displayed_for_local_review["supplier_id"], SUPPLIER)
        self.assertEqual(before, self.sql_client.events)
        self.sql_client.tables["GroupHistory"] = saved
        self.assert_clean()

    async def test_sole_offer_is_not_automatically_selected_and_foreign_discovery_does_not_count(self):
        result = await self.service.get_semantic_context(
            call=self.call, use_case_id=self.registration.use_case_id,
            source_id="quartermaster-gold")
        self.failure(result, "access_denied")
        self.assertEqual(self.sql_client.events, [])
        await self.service.discover_sources(call=self.call, use_case_id=self.registration.use_case_id)
        foreign = replace(self.call, subject_binding=OTHER_UID)
        result = await self.service.get_semantic_context(
            call=foreign, use_case_id=self.registration.use_case_id, source_id="quartermaster-gold")
        self.failure(result, "access_denied")
        self.assertEqual(self.payload_queries(), [])

    async def test_baseline2_correction_not_selected_without_rebind_then_fresh_plan3(self):
        context, baseline_plan = await self.prepare()
        baseline = await self.execute(baseline_plan)
        self.assertIsInstance(baseline, DependencyResult, baseline)
        self.assertEqual(baseline.document()["evidence"][0]["quantity"], 2)
        old_dataset = context.pin.document()["bound_dataset"]
        self.apply_correction(rebind=False)
        self.failure(await self.execute(baseline_plan), "stale_conflict")
        _, still_baseline = await self.prepare()
        result = await self.execute(still_baseline)
        self.assertIsInstance(result, DependencyResult, result)
        self.assertEqual(result.document()["evidence"][0]["quantity"], 2)
        self.assertEqual(result.pin.document()["bound_dataset"], old_dataset)
        # Explicitly install the existing I2 correction binding, not a head or
        # latest-dataset inference by the service.
        for table in ("ExecutionBinding", "BindingRevision"):
            self.sql_client.tables[table] = deepcopy(self.client.tables[table])
        self.failure(await self.execute(still_baseline), "stale_conflict")
        _, correction_plan = await self.prepare()
        corrected = await self.execute(correction_plan)
        self.assertIsInstance(corrected, DependencyResult, corrected)
        doc = corrected.document()
        self.assertEqual(doc["evidence"][0]["quantity"], 3)
        self.assertEqual(doc["evidence"][0]["record_revision"], 2)
        self.assertNotEqual(doc["pin"]["bound_dataset"]["dataset_uid"], old_dataset["dataset_uid"])
        self.assertNotEqual(doc["pin"]["bound_dataset"]["snapshot_uid"], old_dataset["snapshot_uid"])
        self.assertEqual(doc["pin"]["bound_dataset"]["binding_revision"], 2)
        # Retained checkpoint-10 bytes remain 2; they are not current execution.
        old = next(json.loads(r["group_bytes"]) for r in self.sql_client.tables["GroupHistory"]
                   if r["change_seq"] == 10)
        self.assertEqual(next(r for r in old["records"] if r["evidence_kind"]
                              )["segments"][0]["payload"]["bom-quantity"], 2)
        self.assert_clean()

    async def test_success_reports_exact_pin_stored_lineage_gaps_and_scoped_limitations(self):
        _, plan = await self.prepare()
        result = await self.execute(plan)
        self.assertIsInstance(result, DependencyResult, result)
        doc = result.document()
        group = self.selected_group()
        evidence = doc["evidence"][0]
        self.assertEqual(doc["mode"], "offline-synthetic-i4")
        self.assertEqual(doc["status"], "answered")
        self.assertEqual(doc["pin"], plan.expected_pin.document())
        self.assertEqual(doc["stamp"]["recorded_checkpoint"], 10)
        self.assertEqual(doc["programs"], [{"program_id": PROGRAM, "part_ids": ["DEMO-PART-001"]}])
        for field in ("snapshot_uid", "snapshot_manifest_hash", "dataset_uid",
                      "dataset_manifest_hash"):
            owner, key = ("snapshot", field.removeprefix("snapshot_")) if field.startswith(
                "snapshot_") else ("dataset", field.removeprefix("dataset_"))
            expected = group[owner][field if key == "uid" else "manifest_hash"]
            self.assertEqual(doc["provenance"][field], expected)
        self.assertEqual(evidence["ingest_uid"], group["provenance"]["ingest_uid"])
        self.assertEqual(evidence["calculation_uid"], group["provenance"]["calculation_uid"])
        self.assertEqual(doc["provenance"]["calculation"], group["provenance"])
        self.assertEqual(doc["provenance"]["origin"], "mock-import")
        self.assertIs(doc["provenance"]["retained_inspection_only"], True)
        self.assertIs(doc["schedule_impact_calculated"], False)
        self.assertEqual(doc["history_completeness"], "baseline-only")
        self.assertTrue(doc["gaps"])
        self.assertTrue(doc["limitations"])
        self.assertNotIn("subject_binding", json.dumps(doc))
        self.assert_clean()
        self.assertEqual(self.sql_client.events[-1], ("authority", "recheck"))
        audit = [e for e in self.sql_client.events if e[:2] == ("audit", "complete")][-1][2]
        self.assertEqual(audit["outcome"], "answered")
        self.assertEqual(set(audit), {"correlation_id", "operation", "registration_fingerprint",
                                     "outcome", "code"})

    async def test_fabricated_tampered_foreign_expired_and_unprepared_plans_fail_before_payload(self):
        _, plan = await self.prepare()
        self.reset_trace()
        forged_supplier = replace(plan, supplier_id="DEMO-SUP-002",
                                  plan_fingerprint=plan_fingerprint(plan.expected_pin, "DEMO-SUP-002"))
        foreign_claims = replace(plan, claims=replace(plan.claims, subject_binding=OTHER_UID))
        wrong_purpose = deepcopy(plan)
        object.__setattr__(wrong_purpose.claims, "purpose", "source-context")
        bad_fingerprint = deepcopy(plan)
        object.__setattr__(bad_fingerprint, "plan_fingerprint", "0" * 64)
        for candidate in (None, {}, forged_supplier, foreign_claims, wrong_purpose, bad_fingerprint):
            with self.subTest(candidate=type(candidate).__name__):
                self.failure(await self.execute(candidate))
                self.assertEqual(self.payload_queries(), [])
        separate_service = DependencyExecutionService(
            settings=DependencyExecutionSettings(enabled=True), dependencies=self.bundle)
        self.failure(await separate_service.execute_query_plan(
            call=self.call, use_case_id=self.registration.use_case_id, plan=plan), "access_denied")
        self.failure(await self.execute(plan, call=replace(self.call, subject_binding=OTHER_UID)),
                     "access_denied")
        self.time.wall = "2026-12-13T23:05:00Z"
        self.failure(await self.execute(plan))
        self.assertEqual(self.payload_queries(), [])

    async def test_bad_arguments_are_not_normalized_and_unknown_sources_never_fallback(self):
        context, _ = await self.prepare()
        self.reset_trace()
        for supplier in (" DEMO-SUP-001", "demo-sup-001", "DEMO-SUP-001 ", True, 1, None,
                         "DEMO-SUP-001';DROP", "ＤＥＭＯ-SUP-001"):
            with self.subTest(supplier=supplier):
                result = await self.service.prepare_dependency_plan(
                    call=self.call, use_case_id=self.registration.use_case_id, context=context,
                    expected_pin=context.pin, operation="supplier_dependencies",
                    source_id="quartermaster-gold", supplier_id=supplier)
                self.failure(result, "invalid_request")
        for source in ("other", "", None):
            result = await self.service.get_semantic_context(
                call=self.call, use_case_id=self.registration.use_case_id, source_id=source)
            self.failure(result, "unsupported")
        self.assertEqual(self.sql_client.events, [])

    async def test_metadata_only_admission_never_becomes_data_permission(self):
        for field, value in (("data_admitted", False), ("program_ids", frozenset())):
            with self.subTest(field=field):
                self.authority.overrides = {field: value}
                discovery = await self.service.discover_sources(
                    call=self.call, use_case_id=self.registration.use_case_id)
                self.assertEqual(discovery.sources[0].evidence_admission, "metadata-only")
                semantics = await self.service.get_semantic_context(
                    call=self.call, use_case_id=self.registration.use_case_id,
                    source_id="quartermaster-gold")
                self.assertIsNone(semantics.context)
                self.assertEqual(self.payload_queries(), [])
        self.assert_clean()

    async def test_unbound_selection_and_hidden_source_discovery_grant_no_executable_context(self):
        self.sql_client.tables["ExecutionBinding"] = []
        self.sql_client.tables["BindingRevision"] = []
        discovery = await self.service.discover_sources(
            call=self.call, use_case_id=self.registration.use_case_id)
        self.assertNotIsInstance(discovery, DependencyFailure, discovery)
        self.assertEqual(discovery.sources[0].binding_state, "unbound")
        semantics = await self.service.get_semantic_context(
            call=self.call, use_case_id=self.registration.use_case_id,
            source_id="quartermaster-gold")
        self.assertNotIsInstance(semantics, DependencyFailure, semantics)
        self.assertIsNone(semantics.context)
        self.authority.overrides["source_admitted"] = False
        hidden = await self.service.discover_sources(
            call=self.call, use_case_id=self.registration.use_case_id)
        self.assertNotIsInstance(hidden, DependencyFailure, hidden)
        self.assertEqual(hidden.sources, ())
        self.assertEqual(self.payload_queries(), [])
        self.assert_clean()

    async def test_empty_or_revoked_program_admission_denies_even_previously_reviewed_plan(self):
        _, plan = await self.prepare()
        self.reset_trace()
        for overrides in ({"program_ids": frozenset()}, {"data_admitted": False},
                          {"source_admitted": False}, {"metadata_admitted": False},
                          {"provenance_admitted": False}, {"fence_clear": False}):
            with self.subTest(overrides=overrides):
                self.authority.overrides = overrides
                self.failure(await self.execute(plan))
                self.assertEqual(self.payload_queries(), [])
        self.assertEqual(self.sql_client.sessions, [])

    async def test_stale_status_binding_assignment_generation_policy_and_watermark_never_retry(self):
        _, plan = await self.prepare()
        original = deepcopy(self.sql_client.tables)
        cases = (
            ("retirement", lambda t: t["CatalogRevision"][0].update(state="retired")),
            ("withdrawal", lambda t: t["Dataset"][0].update(status="withdrawn")),
            ("dataset-state", lambda t: t["DatasetState"][0].update(revision=2, status="withdrawn")),
            ("unassign", lambda t: t["AssignmentRevision"][0].update(action="unassign")),
            ("unbind", lambda t: t["BindingRevision"][0].update(action="unbind")),
            ("away-back", lambda t: (
                t["UseCase"][0].update(head_revision=3),
                t["AssignmentRevision"].append(dict(t["AssignmentRevision"][0], revision=3)))),
            ("rebind-away-back", lambda t: (
                t["ExecutionBinding"][0].update(head_revision=3),
                t["BindingRevision"].append(dict(t["BindingRevision"][0], revision=3)))),
            ("dataset", lambda t: t["BindingRevision"][0].update(dataset_uid=OTHER_UID)),
        )
        for name, mutate in cases:
            with self.subTest(change=name):
                self.sql_client.tables = deepcopy(original)
                mutate(self.sql_client.tables)
                result = await self.execute(plan)
                self.failure(result)
                self.assertEqual(self.payload_queries(), [])
                self.assert_clean()
        self.sql_client.tables = original
        for overrides in ({"policy_epoch": 2}, {"authority_watermark": 2},
                          {"store_generation": OTHER_UID}):
            with self.subTest(overrides=overrides):
                self.authority.overrides = overrides
                self.failure(await self.execute(plan), "stale_conflict")
                self.assertEqual(self.payload_queries(), [])

    async def test_late_revocation_during_resolution_evidence_audit_cleanup_and_after_close_suppresses(self):
        _, plan = await self.prepare()
        for barrier in ("group", "evidence", "audit", "rollback", "close", "after-close"):
            with self.subTest(barrier=barrier):
                self.authority.overrides = {}
                self.sql_client.after_fetch = None
                self.sql_client.cleanup_hook = None
                self.read_audit.hook = None
                self.authority.hook = None
                self.reset_trace()

                def revoke():
                    self.authority.overrides["data_admitted"] = False

                def fetched(sql, parameters, rows):
                    if (barrier == "group" and is_group_payload_sql(sql)) or (
                        barrier == "evidence" and " AS SupplierId" in sql
                    ):
                        revoke()
                    return rows

                self.sql_client.after_fetch = fetched
                self.read_audit.hook = lambda stage: revoke() if (
                    barrier == "audit" and stage == "complete") else None
                self.sql_client.cleanup_hook = lambda stage: revoke() if stage == barrier else None
                self.authority.hook = lambda stage: revoke() if (
                    barrier == "after-close" and stage == "recheck"
                    and self.sql_client.sessions
                    and all(s.closed for s in self.sql_client.sessions)) else None
                self.failure(await self.execute(plan), "access_denied")
                self.assertLessEqual(sum(" AS SupplierId" in e[1] for e in self.sql_client.events
                                         if e[0] == "sql"), 1)
                self.assert_clean()

    async def test_audit_and_cleanup_failures_suppress_buffered_output_and_never_leak_details(self):
        _, plan = await self.prepare()
        for fault in ("attempt", "complete", "rollback", "close"):
            with self.subTest(fault=fault):
                self.read_audit.fail = fault if fault in {"attempt", "complete"} else None
                self.sql_client.fail_cleanup = fault if fault in {"rollback", "close"} else None
                result = await self.execute(plan)
                self.failure(result, "backend_failure")
                self.assert_clean()
        self.read_audit.fail = self.sql_client.fail_cleanup = None

    async def test_cancellation_and_deadlines_at_read_and_cleanup_do_not_release_rows(self):
        _, plan = await self.prepare()
        for fault in ("cancel-read", "read-16s", "total-61s", "expiry-close"):
            with self.subTest(fault=fault):
                self.time.elapsed, self.time.wall, self.cancel.value = 0.0, "2026-12-13T23:00:00Z", False

                def fetched(sql, parameters, rows):
                    if " AS SupplierId" in sql:
                        if fault == "cancel-read":
                            self.cancel.value = True
                        elif fault == "read-16s":
                            self.time.elapsed = 16.0
                        elif fault == "total-61s":
                            self.time.elapsed = 61.0
                    return rows

                self.sql_client.after_fetch = fetched
                def cleanup(stage):
                    if fault == "expiry-close" and stage == "close":
                        self.time.wall = "2026-12-13T23:05:00Z"
                self.sql_client.cleanup_hook = cleanup
                result = await self.execute(plan)
                self.failure(result, "cancelled" if fault == "cancel-read" else
                             "access_denied" if fault == "expiry-close" else "deadline_exceeded")
                if fault == "expiry-close":
                    self.assertEqual(result.code, "scope-denied")
                self.assert_clean()

    async def test_metadata_label_cannot_substitute_for_execution_payload_proof(self):
        _, plan = await self.prepare()
        original = self.sql_reader.resolve_current

        def metadata_only(scope, *, phase="metadata", supplier_id=None):
            return original(scope, phase="metadata")

        with patch.object(self.sql_reader, "resolve_current", side_effect=metadata_only):
            self.failure(await self.execute(plan), "evidence_unavailable")
        self.assertFalse(any(" AS SupplierId" in e[1] for e in self.sql_client.events if e[0] == "sql"))
        self.assert_clean()

    async def test_returned_evidence_facts_and_lineage_are_rechecked_not_trusted(self):
        _, plan = await self.prepare()
        for column, value in (
            (0, "DEMO-SUP-002"), (1, "DEMO-PART-999"), (2, "DEMO-PROG-999"),
            (3, "DEMO-BOM-999"), (4, True), (4, 0), (4, 3), (4, "2"), (4, None),
            (5, None), (6, "2026-12-02"), (7, "other-v1"), (8, "other-v1"),
            (9, False), (10, True), (11, "other"), (12, "other"), (13, OTHER_UID),
            (14, 2), (15, 2),
        ):
            with self.subTest(column=column, value=value):
                def corrupt(sql, parameters, rows):
                    if " AS SupplierId" in sql:
                        row = list(rows[0])
                        row[column] = value
                        return (tuple(row),)
                    return rows
                self.sql_client.after_fetch = corrupt
                self.failure(await self.execute(plan), "invalid_evidence")
        self.assert_clean()

    async def test_200_identical_rows_collapse_201_overflows_before_dedup_and_17_columns_fail(self):
        _, plan = await self.prepare()
        for count, width in ((200, 16), (201, 16), (1, 17)):
            with self.subTest(count=count, width=width):
                def duplicate(sql, parameters, rows):
                    if " AS SupplierId" not in sql:
                        return rows
                    row = rows[0] + (("extra",) if width == 17 else ())
                    return (row,) * count
                self.sql_client.after_fetch = duplicate
                result = await self.execute(plan)
                if count == 200 and width == 16:
                    self.assertIsInstance(result, DependencyResult, result)
                    self.assertEqual(len(result.document()["evidence"]), 1)
                else:
                    self.failure(result, "capacity_exceeded")
        self.assert_clean()

    async def test_conflicting_duplicates_invalidate_whole_answer(self):
        _, plan = await self.prepare()
        def conflict(sql, parameters, rows):
            if " AS SupplierId" in sql:
                row = list(rows[0])
                row[4] = 3
                return (rows[0], tuple(row))
            return rows
        self.sql_client.after_fetch = conflict
        self.failure(await self.execute(plan), "invalid_evidence")
        self.assert_clean()

    async def test_actual_adapter_unproven_selection_is_unavailable_never_verified_no_match(self):
        _, plan = await self.prepare("DEMO-SUP-002")
        self.reset_trace()
        delivered = []
        def watch(sql, parameters, rows):
            if is_group_payload_sql(sql):
                delivered.extend(rows)
            return rows
        self.sql_client.after_fetch = watch
        result = await self.execute(plan)
        self.failure(result, "evidence_unavailable", "selection-unproven")
        self.assertEqual(
            result.message, "Unable to determine dependencies from the approved selection.")
        self.assertEqual(len(delivered), 0, "another supplier's payload was fetched")
        self.assertFalse(any(" AS SupplierId" in e[1] for e in self.sql_client.events if e[0] == "sql"))
        self.assertEqual(sum(is_group_payload_sql(e[1]) for e in self.sql_client.events
                             if e[0] == "sql"), 1, "unproven selection retried or broadened")
        self.assertNotIn("no_matching_authorized_evidence", json.dumps(asdict(result)))
        self.assert_clean()

        # A valid matching proof followed by missing rows is a different admitted
        # evidence failure, never an empty success or verified absence.
        self.sql_client.after_fetch = None
        _, matching = await self.prepare(SUPPLIER)
        def empty_evidence(sql, parameters, rows):
            return () if " AS SupplierId" in sql else rows
        self.sql_client.after_fetch = empty_evidence
        result = await self.execute(matching)
        self.failure(result, "invalid_evidence", "evidence-invalid")
        self.assert_clean()

    async def test_missing_selected_group_is_unavailable_not_no_match_or_fixture_success(self):
        _, plan = await self.prepare()
        self.sql_client.tables["GroupHistory"] = []
        self.failure(await self.execute(plan), "evidence_unavailable")
        self.assert_clean()

    async def test_final_delivery_revalidates_full_payload_not_only_prepared_metadata(self):
        _, plan = await self.prepare()
        import dependency_execution
        # Track the trusted phase, so the extra execution-only history validator
        # calls cannot accidentally masquerade as final-delivery validation.
        phase = []
        verify = dependency_execution.verify_resolution_proof
        original = self.validator.validate
        calls = []
        def verify_phase(proof, **kwargs):
            phase.append(kwargs["phase"])
            return verify(proof, **kwargs)
        def validate(encoded):
            calls.append((phase[-1], encoded))
            if phase[-1] == "final-delivery":
                raise OperationalError("integrity-mismatch")
            return original(encoded)
        with patch.object(dependency_execution, "verify_resolution_proof", side_effect=verify_phase), \
                patch.object(self.validator, "validate", side_effect=validate):
            self.failure(await self.execute(plan), "invalid_evidence")
        self.assertIn("execution", [p for p, _ in calls])
        self.assertIn("final-delivery", [p for p, _ in calls])
        self.assert_clean()

    async def test_current_data_scope_is_not_historical_dataset_snapshot_or_input_admission(self):
        self.apply_correction()
        _, plan = await self.prepare()
        admitted = self.authority.current()
        self.reset_trace()
        for overrides in (
            {"history_admitted": False},
            {"history_targets": (admitted.history_targets[-1],)},
            {"history_targets": (replace(admitted.history_targets[0], snapshot_uid=OTHER_UID),
                                 admitted.history_targets[-1])},
        ):
            with self.subTest(overrides=overrides):
                self.authority.overrides = overrides
                self.failure(await self.execute(plan))
                self.assertFalse(any(is_group_payload_sql(e[1]) for e in self.sql_client.events
                                     if e[0] == "sql"), "unadmitted historical payload fetched")
                self.assert_clean()
        self.authority.overrides = {}

    async def test_historical_withdrawal_or_late_input_admission_change_suppresses_current_answer(self):
        self.apply_correction()
        _, plan = await self.prepare()
        old_dataset = self.sql_client.tables["Dataset"][0]
        old_dataset["status"] = "withdrawn"
        self.failure(await self.execute(plan))
        old_dataset["status"] = "sealed"
        for barrier in ("audit", "close"):
            self.read_audit.hook = None
            self.sql_client.cleanup_hook = None
            self.authority.overrides = {}
            def revoke():
                self.authority.overrides["history_admitted"] = False
            if barrier == "audit":
                self.read_audit.hook = lambda stage: revoke() if stage == "complete" else None
            else:
                self.sql_client.cleanup_hook = lambda stage: revoke() if stage == "close" else None
            with self.subTest(barrier=barrier):
                self.failure(await self.execute(plan), "access_denied")
                self.assert_clean()

    async def test_external_global_audit_predecessor_is_unavailable_without_broader_sql_reads(self):
        from test_dependency_resolution import sha

        _, plan = await self.prepare()
        change = self.sql_client.tables["ChangeSet"][0]
        envelope = json.loads(change["envelope"])
        envelope["previous_audit_hash"] = "9" * 64
        change.update(previous_audit_hash="9" * 64, audit_hash=sha(envelope),
                      envelope=canonical(envelope))
        self.reset_trace()
        self.failure(await self.execute(plan), "evidence_unavailable", "history-unavailable")
        changes = [e for e in self.sql_client.events
                   if e[0] == "sql" and "FROM ontology_i2.ChangeSet WHERE" in e[1]]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][2][0], 10)
        self.assertEqual(sum(is_group_payload_sql(e[1]) for e in self.sql_client.events
                             if e[0] == "sql"), 1)
        self.assertFalse(any(" AS SupplierId" in e[1] for e in self.sql_client.events if e[0] == "sql"))
        self.assert_clean()

    async def test_late_publication_dataset_binding_and_policy_changes_suppress_buffered_result(self):
        _, plan = await self.prepare()
        original = deepcopy(self.sql_client.tables)
        changes = (
            ("retire", lambda: self.sql_client.tables["CatalogRevision"][0].update(state="retired")),
            ("withdraw", lambda: self.sql_client.tables["Dataset"][0].update(status="withdrawn")),
            ("rebind", lambda: self.sql_client.tables["BindingRevision"][0].update(revision=2)),
            ("unassign", lambda: self.sql_client.tables["AssignmentRevision"][0].update(action="unassign")),
            ("policy", lambda: self.authority.overrides.update(policy_epoch=2)),
            ("generation", lambda: self.authority.overrides.update(store_generation=OTHER_UID)),
            ("fence", lambda: self.authority.overrides.update(fence_clear=False)),
        )
        for barrier in ("evidence", "audit", "close"):
            for name, mutate in changes:
                with self.subTest(barrier=barrier, change=name):
                    self.sql_client.tables = deepcopy(original)
                    self.authority.overrides = {}
                    self.sql_client.after_fetch = None
                    self.read_audit.hook = None
                    self.sql_client.cleanup_hook = None
                    if barrier == "evidence":
                        def fetched(sql, parameters, rows):
                            if " AS SupplierId" in sql:
                                mutate()
                            return rows
                        self.sql_client.after_fetch = fetched
                    elif barrier == "audit":
                        self.read_audit.hook = lambda stage: mutate() if stage == "complete" else None
                    else:
                        self.sql_client.cleanup_hook = lambda stage: mutate() if stage == "close" else None
                    self.failure(await self.execute(plan))
                    self.assert_clean()

    async def test_expired_issuances_are_reclaimed_before_64_capacity_without_losing_active_provenance(self):
        self.authority.overrides["valid_until"] = "2026-12-13T23:20:00Z"
        await self.service.discover_sources(call=self.call, use_case_id=self.registration.use_case_id)
        base = datetime(2026, 12, 13, 23, 0, tzinfo=timezone.utc)
        plans = []
        for second in range(64):
            self.time.wall = (base + timedelta(seconds=second)).isoformat().replace("+00:00", "Z")
            semantics = await self.service.get_semantic_context(
                call=self.call, use_case_id=self.registration.use_case_id,
                source_id="quartermaster-gold")
            self.assertNotIsInstance(semantics, DependencyFailure, semantics)
            plan = await self.service.prepare_dependency_plan(
                call=self.call, use_case_id=self.registration.use_case_id,
                context=semantics.context, expected_pin=semantics.context.pin,
                operation="supplier_dependencies", source_id="quartermaster-gold",
                supplier_id=SUPPLIER)
            self.assertIsInstance(plan, PreparedDependencyPlan, plan)
            plans.append(plan)
        # Older entries expire by 23:06; the final plan remains live until
        # 23:06:03. A new context/plan must reclaim expired entries, NOT clear all.
        self.time.wall = "2026-12-13T23:06:00Z"
        semantics = await self.service.get_semantic_context(
            call=self.call, use_case_id=self.registration.use_case_id,
            source_id="quartermaster-gold")
        self.assertNotIsInstance(semantics, DependencyFailure, semantics)
        new_plan = await self.service.prepare_dependency_plan(
            call=self.call, use_case_id=self.registration.use_case_id, context=semantics.context,
            expected_pin=semantics.context.pin, operation="supplier_dependencies",
            source_id="quartermaster-gold", supplier_id=SUPPLIER)
        self.assertIsInstance(new_plan, PreparedDependencyPlan, new_plan)
        self.assertIsInstance(await self.execute(plans[-1]), DependencyResult)
        self.failure(await self.execute(plans[0]), "access_denied")
        self.assert_clean()


class CompositeDependencyExecutionTests(ExecutionFixture, unittest.IsolatedAsyncioTestCase):
    def configure_scenario(self):
        supplier = next(e for e in self.catalog["entity_types"] if e["id"] == "supplier")
        extra = deepcopy(supplier["properties"][0])
        extra.update(id="supplier-site", name="Synthetic supplier site")
        supplier["properties"].append(extra)
        supplier["key"].append("supplier-site")
        supplier["binding"]["property_columns"]["supplier-site"] = "SupplierSite"
        supplies = next(e for e in self.catalog["relationship_types"] if e["id"] == "supplies")
        supplies["source"]["key_columns"]["supplier-site"] = "SupplierSite"
        self.scenario = synthetic_scenario(
            self.catalog, validator=self.validator, store_generation=self.scenario.baseline.expected_store_generation)

    async def test_valid_but_unsupported_composite_mapping_is_contract_unsupported_not_backend_failure(self):
        result = await self.service.discover_sources(
            call=self.call, use_case_id=self.registration.use_case_id)
        self.failure(result, "unsupported", "contract-unsupported")
        self.assertEqual(self.payload_queries(), [])
        self.assert_clean()
