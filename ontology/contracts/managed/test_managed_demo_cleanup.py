"""Synthetic metadata/proof mocks only; no real approval or native SQL execution.

These tests qualify offline preparation contracts, not actual target captures,
archive restoration, consumer retirement, cloud behavior or transactional DDL.

CHECK dependency coverage boundary: the existing CK_DemoCatalog_Id definition
in migrations/0003_i2_demo_population_corrected.sql belongs to DemoCatalog,
but SQL catalog dependencies identify the CHECK child object, not its parent.
The Python observation contract exposes dependency hashes and an empty
unexpected-dependencies assertion, not a CHECK ownership/reference graph.
Consequently these unittests cannot establish that the native SQL guard admits
that constraint or rejects unresolved, external or cross-boundary dependencies.
That requires separate native SQL qualification of the actual guard; neither
source-text assertions nor a Python reimplementation would prove its behavior.
"""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_demo_cleanup import (
    DemoCleanupObservation,
    plan_demo_cleanup,
    preflight_demo_cleanup,
    render_demo_cleanup,
)


# Independently specified execution scope, not imported implementation constants.
DEMO_COUNTS = {
    "DemoRecord": 6, "DemoCatalog": 1, "DemoImportReceipt": 2,
    "DemoExtension": 1, "DemoPublishedCatalog": 0, "DemoPublicationEvent": 0,
    "DemoPublicationExtension": 1,
}
PROTECTED = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
CORE = (
    "FormatRegistry", "StoreState", "ChangeSet", "AuditTarget", "MutationReceipt",
    "SourceIdentity", "CatalogVersion", "CatalogRevision", "RecordContract",
    "SourceSnapshot", "Dataset", "DatasetState", "IngestRun", "ManagedRecord",
    "RecordRevision", "RecordSegment", "RelationshipEndpoint", "EvidenceLink",
    "DatasetRecord", "DatasetMember", "HistoryStatus", "Catalog", "DefinitionIdentity",
)
FOREIGN_KEYS = (
    ("FK_DemoCatalog_Receipt", "DemoCatalog", "DemoImportReceipt"),
    ("FK_DemoImportReceipt_Extension", "DemoImportReceipt", "DemoExtension"),
    ("FK_DemoPublicationEvent_Extension", "DemoPublicationEvent", "DemoPublicationExtension"),
    ("FK_DemoPublishedCatalog_Extension", "DemoPublishedCatalog", "DemoPublicationExtension"),
    ("FK_DemoPublishedCatalog_Publication", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoPublishedCatalog_Review", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoPublishedCatalog_Validation", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoRecord_Catalog", "DemoRecord", "DemoCatalog"),
    ("FK_DemoRecord_Receipt", "DemoRecord", "DemoImportReceipt"),
)
TRIGGERS = (
    ("TR_DemoPublicationExtension_AppendOnly", "DemoPublicationExtension"),
    ("TR_DemoPublicationEvent_AppendOnly", "DemoPublicationEvent"),
    ("TR_DemoPublishedCatalog_AppendOnly", "DemoPublishedCatalog"),
)
PURPOSES = (
    "exact-seven-removal", "recovery-restored-and-durable",
    "external-and-dynamic-consumers-retired", "exclusive-maintenance",
    "complete-metadata-and-exact-target", "protected-source-catalog-bytes",
)
ENVELOPE = b"synthetic-test-proof-not-operator-authorization"


def json_bytes(value):
    """Independent stdlib encoding for JSON-compatible structural metadata."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def model_sha(model):
    return sha(json_bytes(model.model_dump(mode="json")))


def descriptor(captured):
    # Counts, byte totals, hashes and references below are structural doubles,
    # not invented business rows, captured SQL evidence or real approval.
    counts = dict.fromkeys(PROTECTED, 1) | DEMO_COUNTS
    return {
        "format": "ontology-managed-demo-cleanup-v1",
        "schema_name": "ontology_i2",
        "sequencing": "after-0007-before-first-initialization",
        "target_identity_sha256": "1" * 64,
        "captured_at": captured,
        "valid_until": captured + timedelta(minutes=5),
        "before_schema_sha256": "2" * 64,
        "after_schema_sha256": "3" * 64,
        "before_dependency_sha256": "4" * 64,
        "after_dependency_sha256": "5" * 64,
        "retained_definition_sha256": "6" * 64,
        "preserved_tables": {
            name: {"present": True, "rows": count, "bytes": count * 17, "sha256": "a" * 64}
            for name, count in counts.items()
        },
        "recovery": {
            name: {
                "definitions_archive_sha256": "b" * 64,
                "rows_archive_sha256": "c" * 64,
                "restored_evidence_sha256": "d" * 64,
                "custody_reference": "synthetic-only-archive",
            } for name in DEMO_COUNTS
        },
        "approval_references": {
            purpose: "synthetic-only-reference" for purpose in PURPOSES
        },
    }


def observation_for(plan):
    return DemoCleanupObservation.model_validate({
        "captured_at": plan.captured_at,
        "target_identity_sha256": plan.target_identity_sha256,
        "schema_name": "ontology_i2",
        "schema_sha256": plan.before_schema_sha256,
        "dependency_sha256": plan.before_dependency_sha256,
        "retained_definition_sha256": plan.retained_definition_sha256,
        "preserved_tables": deepcopy(plan.preserved_tables),
        "tables": CORE + PROTECTED + tuple(DEMO_COUNTS),
        "foreign_keys": FOREIGN_KEYS,
        "triggers": TRIGGERS,
        "core_empty": True,
        "constraints_trusted": True,
        "complete_metadata": True,
        "maintenance_exclusive": True,
        "unexpected_demo_dependencies": (),
    })


class ManagedDemoCleanupTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("network forbidden")))
        self.captured = datetime(2026, 12, 18, 19, 0, tzinfo=timezone.utc)
        self.document = descriptor(self.captured)
        self.plan = plan_demo_cleanup(descriptor=self.document)
        self.observation = observation_for(self.plan)
        self.now = self.captured + timedelta(minutes=1)

    def arguments(self, **updates):
        return {
            "plan": self.plan, "observation": self.observation,
            "approved_plan_sha256": model_sha(self.plan), "now": self.now,
            "approval_envelope": ENVELOPE,
            **updates,
        }

    def render(self, **updates):
        # A true mock response is deliberately NOT an authentication service.
        arguments = {"verify_approval": Mock(return_value=True)} | updates
        return render_demo_cleanup(**self.arguments(**arguments))

    def test_synthetic_verified_render_binds_exact_plan_observation_and_sql_bytes(self):
        document = deepcopy(self.document)
        reference = "synthetic-only'; DROP TABLE forbidden;--"
        document["approval_references"]["exact-seven-removal"] = reference
        plan = plan_demo_cleanup(descriptor=document)
        observation = observation_for(plan)
        verifier = Mock(return_value=True)
        artifact = self.render(plan=plan, observation=observation,
                               approved_plan_sha256=model_sha(plan),
                               verify_approval=verifier)
        verifier.assert_called_once()
        binding, envelope, now = verifier.call_args.args
        template = (Path(__file__).resolve().parents[2]
                    / "migrations/0008_managed_remove_demo.sql").read_bytes()
        self.assertEqual(binding, json_bytes({
            "format": "ontology-managed-demo-cleanup-v1",
            "plan_sha256": model_sha(plan),
            "observation_sha256": model_sha(observation),
            "template_sha256": sha(template),
            "sql_sha256": sha(artifact.sql.encode("utf-8")),
            "purposes": list(PURPOSES),
            "scope": "operator-exact-seven-cleanup",
        }))
        self.assertEqual((envelope, now), (ENVELOPE, self.now))
        self.assertEqual(artifact.parameters,
                         (json_bytes(plan.model_dump(mode="json")).decode("utf-8"),))
        self.assertNotIn(reference, artifact.sql)
        self.assertEqual(artifact.sql_sha256, sha(artifact.sql.encode("utf-8")))
        self.assertEqual(artifact.preflight.plan_sha256, model_sha(plan))
        self.assertEqual(artifact.preflight.observation_sha256, model_sha(observation))
        self.assertTrue(artifact.preflight.approval_verified)
        self.assertEqual(artifact.execution_mode, "manual-operator-only")

    def test_reference_strings_missing_proof_and_non_true_verdicts_never_authorize(self):
        for updates in (
            {"verify_approval": None},
            {"approval_envelope": b""},
            {"approval_envelope": "synthetic-proof"},
        ):
            with self.subTest(updates=updates):
                with self.assertRaises(ManagedError) as caught:
                    self.render(**updates)
                self.assertEqual(caught.exception.code,
                                 "demo-cleanup-authenticated-evidence-required")
                self.assertEqual(caught.exception.status, 403)
        for verdict in (False, None, 1, "approved"):
            with self.subTest(verdict=verdict):
                with self.assertRaises(ManagedError) as caught:
                    self.render(verify_approval=Mock(return_value=verdict))
                self.assertEqual(caught.exception.code,
                                 "demo-cleanup-authenticated-evidence-denied")

    def test_previous_synthetic_proof_cannot_authorize_changed_plan_observation_or_sql(self):
        recorder = Mock(return_value=True)
        self.render(verify_approval=recorder)
        approved_binding = recorder.call_args.args[0]

        def verify_exact(binding, envelope, now):
            return (binding == approved_binding and envelope == ENVELOPE
                    and now == self.now)

        changed_plan = self.plan.model_copy(deep=True)
        changed_plan.approval_references["exclusive-maintenance"] = "different-test-reference"
        changed_observation = self.observation.model_copy(update={
            "tables": tuple(reversed(self.observation.tables)),
        })
        for updates in (
            {"plan": changed_plan, "approved_plan_sha256": model_sha(changed_plan)},
            {"observation": changed_observation},
            {"approval_envelope": b"different-synthetic-proof"},
        ):
            with self.subTest(fields=tuple(updates)):
                with self.assertRaises(ManagedError) as caught:
                    self.render(verify_approval=verify_exact, **updates)
                self.assertEqual(caught.exception.code,
                                 "demo-cleanup-authenticated-evidence-denied")
        template_path = (Path(__file__).resolve().parents[2]
                         / "migrations/0008_managed_remove_demo.sql")
        changed_template = template_path.read_text(encoding="utf-8") + "\n-- synthetic revision\n"
        with patch("managed_demo_cleanup.Path.read_text", return_value=changed_template):
            with self.assertRaises(ManagedError) as caught:
                self.render(verify_approval=verify_exact)
        self.assertEqual(caught.exception.code, "demo-cleanup-authenticated-evidence-denied")

    def test_wrong_plan_pin_and_stale_or_future_capture_deny_before_verification(self):
        verifier = Mock(side_effect=AssertionError("invalid evidence reached verifier"))
        with self.assertRaises(ManagedError) as caught:
            preflight_demo_cleanup(**self.arguments(
                approved_plan_sha256="0" * 64, verify_approval=verifier))
        self.assertEqual(caught.exception.code, "demo-cleanup-plan-approval-mismatch")
        for updates in (
            {"now": self.captured - timedelta(microseconds=1)},
            {"now": self.plan.valid_until},
            {"now": self.plan.valid_until + timedelta(seconds=1)},
            {"observation": self.observation.model_copy(update={
                "captured_at": self.captured - timedelta(seconds=1),
            })},
        ):
            with self.subTest(fields=tuple(updates)):
                with self.assertRaises(ManagedError) as caught:
                    self.render(verify_approval=verifier, **updates)
                self.assertEqual(caught.exception.code, "demo-cleanup-capture-stale")
        verifier.assert_not_called()
        result = preflight_demo_cleanup(**self.arguments(
            now=self.plan.valid_until - timedelta(microseconds=1),
            verify_approval=Mock(return_value=True)))
        self.assertTrue(result.approval_verified)

    def test_target_schema_dependency_and_retained_byte_drift_deny_before_verification(self):
        verifier = Mock(side_effect=AssertionError("drift reached verifier"))
        for field in (
            "target_identity_sha256", "schema_sha256", "dependency_sha256",
            "retained_definition_sha256",
        ):
            with self.subTest(field=field):
                observation = self.observation.model_copy(update={field: "f" * 64})
                with self.assertRaises(ManagedError) as caught:
                    self.render(observation=observation, verify_approval=verifier)
                self.assertEqual(caught.exception.code, "demo-cleanup-observation-mismatch")
        for table in PROTECTED + ("DemoRecord",):
            for field, value in (("rows", 2), ("bytes", 99), ("sha256", "f" * 64)):
                with self.subTest(table=table, field=field):
                    observation = self.observation.model_copy(deep=True)
                    baseline = observation.preserved_tables[table]
                    observation.preserved_tables[table] = baseline.model_copy(
                        update={field: value})
                    with self.assertRaises(ManagedError) as caught:
                        self.render(observation=observation, verify_approval=verifier)
                    self.assertEqual(caught.exception.code,
                                     "demo-cleanup-observation-mismatch")
        verifier.assert_not_called()

    def test_legacy_table_substitution_and_fk_or_trigger_rebinding_are_not_exact_scope(self):
        verifier = Mock(side_effect=AssertionError("unexpected scope reached verifier"))
        for updates in (
            {"tables": ("GroupHistory",) + self.observation.tables[1:]},
            {"foreign_keys": (("FK_DemoCatalog_Receipt", "DemoCatalog", "SourceCatalogArtifact"),)
             + FOREIGN_KEYS[1:]},
            {"triggers": (("TR_DemoPublicationExtension_AppendOnly", "DemoRecord"),)
             + TRIGGERS[1:]},
        ):
            with self.subTest(fields=tuple(updates)):
                with self.assertRaises(ManagedError) as caught:
                    self.render(observation=self.observation.model_copy(update=updates),
                                verify_approval=verifier)
                self.assertEqual(caught.exception.code, "demo-cleanup-unexpected-dependencies")
        verifier.assert_not_called()

    def test_mutated_observation_cannot_bypass_empty_trusted_maintenance_or_metadata_gates(self):
        verifier = Mock(side_effect=AssertionError("invalid observation reached verifier"))
        for field, value in (
            ("core_empty", False), ("constraints_trusted", False),
            ("complete_metadata", False), ("maintenance_exclusive", False),
            ("unexpected_demo_dependencies", ("synthetic-unretired-consumer",)),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    self.render(observation=self.observation.model_copy(update={field: value}),
                                verify_approval=verifier)
        verifier.assert_not_called()

    def test_recovery_restore_and_consumer_retirement_evidence_cannot_be_omitted(self):
        for field, key in (
            ("recovery", "DemoRecord"),
            ("approval_references", "recovery-restored-and-durable"),
            ("approval_references", "external-and-dynamic-consumers-retired"),
        ):
            with self.subTest(field=field, key=key):
                document = deepcopy(self.document)
                del document[field][key]
                with self.assertRaises(ManagedError) as caught:
                    plan_demo_cleanup(descriptor=document)
                self.assertEqual(caught.exception.code, "demo-cleanup-evidence-incomplete")
        document = deepcopy(self.document)
        del document["recovery"]["DemoRecord"]["restored_evidence_sha256"]
        with self.assertRaises(ValidationError):
            plan_demo_cleanup(descriptor=document)

    def test_fresh_reapproved_counts_are_not_permanent_seed_requirements(self):
        # Only metadata changes: no operational rows are constructed. A newly
        # observed, archived and explicitly reapproved count must be usable.
        document = deepcopy(self.document)
        document["preserved_tables"]["DemoRecord"].update(
            rows=7, bytes=119, sha256="e" * 64)
        document["recovery"]["DemoRecord"]["rows_archive_sha256"] = "e" * 64
        plan = plan_demo_cleanup(descriptor=document)
        artifact = self.render(plan=plan, observation=observation_for(plan),
                               approved_plan_sha256=model_sha(plan))
        self.assertEqual(json.loads(artifact.parameters[0])["preserved_tables"]
                         ["DemoRecord"]["rows"], 7)
        self.assertTrue(artifact.preflight.approval_verified)

    def test_rendered_execution_intent_is_exact_seven_with_guards_before_commit(self):
        sql = self.render().sql
        # Artifact inspection only: this is not a native SQL parser/executor.
        statements = re.sub(r"/\*.*?\*/|--[^\n]*", "", sql, flags=re.S)
        drops = re.findall(r"\bDROP TABLE\s+([\w.]+)\s*;", statements)
        self.assertCountEqual(drops, ["ontology_i2." + name for name in DEMO_COUNTS])
        self.assertCountEqual(
            re.findall(r"\bDROP TRIGGER\s+([\w.]+)\s*;", statements),
            ["ontology_i2." + name for name, _ in TRIGGERS])
        self.assertCountEqual(
            re.findall(r"\bALTER TABLE\s+ontology_i2\.(\w+)\s+DROP CONSTRAINT\s+(\w+)\s*;",
                       statements),
            [(parent, name) for name, parent, _ in FOREIGN_KEYS])
        first_drop = statements.index("ALTER TABLE ontology_i2.DemoCatalog DROP CONSTRAINT")
        last_drop = statements.index("DROP TABLE ontology_i2.DemoPublicationExtension;")
        commit = statements.index("COMMIT TRANSACTION;")
        for guard in (
            "sp_getapplock", "managed-initial-core-not-empty",
            "demo-cleanup-unexpected-foreign-key", "demo-cleanup-unexpected-trigger",
            "demo-cleanup-target-or-dependency-or-definition-drift",
            "demo-cleanup-unexpected-rows",
        ):
            self.assertLess(statements.index(guard), first_drop)
        self.assertEqual(statements.count(
            "EXEC sys.sp_executesql @empty_guard,N'@initial nvarchar(max)',@initial;"), 2)
        self.assertLess(last_drop, statements.index("demo-cleanup-postcondition-drift"))
        self.assertLess(statements.index("demo-cleanup-postcondition-drift"), commit)
        self.assertLess(statements.index("demo-cleanup-maintenance-evidence-expired"), commit)
        self.assertIn("BEGIN TRANSACTION;", statements)
        self.assertIn("IF XACT_STATE()<>0 ROLLBACK TRANSACTION;", statements)
        self.assertRegex(statements, r"END TRY\s+BEGIN CATCH")
        self.assertNotRegex(statements, r"(?i)\b(?:DELETE|TRUNCATE|UPDATE|INSERT)\s+"
                            r"(?:INTO\s+)?ontology_i2\.")
        self.assertNotRegex(statements, r"(?i)\bCASCADE\b")
        self.assertNotRegex(statements, r"__[A-Z_]+__")


if __name__ == "__main__":
    unittest.main()
