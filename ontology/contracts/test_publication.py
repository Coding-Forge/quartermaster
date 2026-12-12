from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts.validate import load_catalog, validate_catalog
from local_catalog import CatalogAccess, LocalCatalog
from publication import LocalPublicationStore, WorkflowActor, WorkflowConflict


ROOT = Path(__file__).resolve().parents[1]


class PublicationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "publication.sqlite"
        self.store = LocalPublicationStore(self.path)
        self.catalog = load_catalog(ROOT / "contracts/fixtures/supply-chain.catalog.json")
        self.catalog_id = self.catalog["catalog_id"]
        self.version = self.catalog["catalog_version"]
        self.editor = self.actor("demo-editor", {"editor"})
        self.reviewer = self.actor("demo-reviewer", {"reviewer"})
        self.publisher = self.actor("demo-publisher", {"publisher"})

    def actor(self, principal_id, roles, catalog_ids=None):
        return WorkflowActor(
            principal_id, frozenset(roles),
            frozenset({self.catalog_id} if catalog_ids is None else catalog_ids),
        )

    def transition(self, action, actor, *, revision=1):
        return getattr(self.store, action)(
            actor, self.catalog_id, self.version, expected_revision=revision,
        )

    def publish(self):
        self.store.save_draft(self.editor, self.catalog)
        self.transition("validate", self.editor)
        self.transition("review", self.reviewer)
        self.transition("publish", self.publisher)
        return self.store.read_published(self.publisher, self.catalog_id, self.version)

    def test_lifecycle_persists_and_published_json_works_with_existing_consumer(self):
        release = self.publish()
        validate_catalog(release)
        self.assertEqual(release["governance"]["reviewed_by"], self.reviewer.principal_id)
        self.assertEqual(self.catalog["governance"]["status"], "draft")
        self.store = LocalPublicationStore(self.path)
        self.assertEqual(
            self.store.read_published(self.publisher, self.catalog_id, self.version), release,
        )
        exported = self.path.with_suffix(".json")
        exported.write_text(json.dumps(release))
        access = CatalogAccess(
            frozenset({release["governance"]["metadata_policy_ref"]}),
            frozenset({"quartermaster-gold"}), frozenset({"DEMO-PROG-001"}),
        )
        context = LocalCatalog(exported).describe_source(access, "quartermaster-gold")
        self.assertEqual(context["status"], "published")
        self.assertFalse(context["development_draft"])
        events = self.store.history(self.reviewer, self.catalog_id, self.version)
        self.assertEqual(
            [event["action"] for event in events],
            ["save-draft", "validate", "review", "publish"],
        )
        self.assertEqual(
            [event["actor_id"] for event in events],
            ["demo-editor", "demo-editor", "demo-reviewer", "demo-publisher"],
        )

    def test_edit_invalidates_review_and_stale_revisions_cannot_be_approved(self):
        self.store.save_draft(self.editor, self.catalog)
        self.transition("validate", self.editor)
        self.transition("review", self.reviewer)
        self.catalog["description"] = "Updated synthetic definition."
        self.assertEqual(
            self.store.save_draft(self.editor, self.catalog, expected_revision=1), 2,
        )
        with self.assertRaises(WorkflowConflict):
            self.transition("publish", self.publisher)
        with self.assertRaises(WorkflowConflict):
            self.store.save_draft(self.editor, self.catalog, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.transition("publish", self.publisher, revision=2)
        with self.assertRaises(WorkflowConflict):
            self.transition("review", self.reviewer, revision=2)
        record = self.store.get_version(self.reviewer, self.catalog_id, self.version)
        self.assertIsNone(record["catalog"]["governance"]["reviewed_by"])
        self.transition("validate", self.editor, revision=2)
        self.transition("review", self.reviewer, revision=2)
        self.transition("publish", self.publisher, revision=2)
        self.assertEqual(
            self.store.read_published(self.publisher, self.catalog_id, self.version)["description"],
            self.catalog["description"],
        )

    def test_roles_and_catalog_scope_are_required_before_reads_or_writes(self):
        self.store.save_draft(self.editor, self.catalog)
        for actor in (
            self.actor("demo-denied", set()),
            self.actor("demo-denied", {"editor", "reviewer", "publisher"}, {"other-catalog"}),
            {"principal_id": "untrusted", "roles": ["publisher"]},
        ):
            for operation in (
                lambda: self.store.save_draft(actor, self.catalog, expected_revision=1),
                lambda: self.transition("validate", actor),
                lambda: self.transition("review", actor),
                lambda: self.transition("publish", actor),
                lambda: self.transition("retire", actor),
                lambda: self.store.get_version(actor, self.catalog_id, self.version),
                lambda: self.store.read_published(actor, self.catalog_id, self.version),
                lambda: self.store.history(actor, self.catalog_id, self.version),
            ):
                with self.subTest(actor=actor, operation=operation), self.assertRaises(PermissionError):
                    operation()
        for action, actor in (
            ("validate", self.reviewer), ("review", self.publisher),
            ("publish", self.editor), ("retire", self.reviewer),
        ):
            with self.subTest(action=action), self.assertRaises(PermissionError):
                self.transition(action, actor)
        self.assertEqual(len(self.store.history(self.editor, self.catalog_id, self.version)), 1)

    def test_all_editors_are_excluded_from_review_and_publication_even_with_extra_roles(self):
        first = self.actor("first-editor", {"editor", "reviewer", "publisher"})
        second = self.actor("second-editor", {"editor", "reviewer", "publisher"})
        self.store.save_draft(first, self.catalog)
        self.store.save_draft(second, self.catalog, expected_revision=1)
        self.transition("validate", second, revision=2)
        for actor in (first, second):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                self.transition("review", actor, revision=2)
        self.transition("review", self.reviewer, revision=2)
        for actor in (first, second):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                self.transition("publish", actor, revision=2)
        self.transition("publish", self.publisher, revision=2)

    def test_state_transitions_cannot_be_skipped_or_replayed(self):
        self.store.save_draft(self.editor, self.catalog)
        for action, actor in (
            ("review", self.reviewer), ("publish", self.publisher), ("retire", self.publisher),
        ):
            with self.subTest(action=action), self.assertRaises(WorkflowConflict):
                self.transition(action, actor)
        with self.assertRaises(WorkflowConflict):
            self.store.read_published(self.editor, self.catalog_id, self.version)
        self.transition("validate", self.editor)
        with self.assertRaises(WorkflowConflict):
            self.transition("validate", self.editor)
        self.transition("review", self.reviewer)
        with self.assertRaises(WorkflowConflict):
            self.transition("review", self.reviewer)
        self.transition("publish", self.publisher)
        with self.assertRaises(WorkflowConflict):
            self.transition("publish", self.publisher)
        with self.assertRaises(WorkflowConflict):
            self.transition("retire", self.publisher, revision=True)
        self.transition("retire", self.publisher)
        with self.assertRaises(WorkflowConflict):
            self.transition("retire", self.publisher)

    def test_releases_are_immutable_and_retirement_preserves_original_snapshot(self):
        release = self.publish()
        with sqlite3.connect(self.path) as connection:
            original = connection.execute("SELECT release FROM versions").fetchone()[0]
        for state in ("published", "retired"):
            if state == "retired":
                self.transition("retire", self.publisher)
            for revision in (None, 1):
                with self.subTest(state=state, revision=revision), self.assertRaises(WorkflowConflict):
                    self.store.save_draft(self.editor, self.catalog, expected_revision=revision)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT release FROM versions").fetchone()[0], original)
        self.store = LocalPublicationStore(self.path)
        record = self.store.get_version(self.reviewer, self.catalog_id, self.version)
        self.assertEqual(record["state"], "retired")
        self.assertEqual(record["catalog"], {
            **release, "governance": {**release["governance"], "status": "retired"},
        })
        validate_catalog(record["catalog"])
        with self.assertRaises(WorkflowConflict):
            self.store.read_published(self.publisher, self.catalog_id, self.version)
        self.assertEqual(
            self.store.history(self.publisher, self.catalog_id, self.version)[-1]["action"], "retire",
        )

    def test_new_version_is_independent_and_returned_documents_do_not_mutate_storage(self):
        release = self.publish()
        self.catalog["catalog_version"] = "0.2.0"
        self.store.save_draft(self.editor, self.catalog)
        returned = self.store.read_published(self.reviewer, self.catalog_id, self.version)
        returned["entity_types"].clear()
        self.assertEqual(
            self.store.read_published(self.reviewer, self.catalog_id, self.version), release,
        )
        self.assertEqual(
            self.store.get_version(self.editor, self.catalog_id, "0.2.0")["state"], "draft",
        )
        with self.assertRaises(WorkflowConflict):
            self.store.save_draft(self.editor, self.catalog)

    def test_invalid_or_preapproved_input_never_creates_a_version(self):
        for change in (
            lambda c: c.update(is_synthetic=False),
            lambda c: c["governance"].update(reviewed_by="forged-reviewer", reviewed_at="2026-12-12T14:00:00Z"),
            lambda c: c["governance"].update(
                status="published", reviewed_by="forged-reviewer",
                reviewed_at="2026-12-12T14:00:00Z", published_at="2026-12-12T14:01:00Z",
            ),
        ):
            catalog = deepcopy(self.catalog)
            change(catalog)
            with self.subTest(catalog=catalog), self.assertRaises(ValueError):
                self.store.save_draft(self.editor, catalog)
            with self.assertRaises(WorkflowConflict):
                self.store.get_version(self.editor, self.catalog_id, self.version)
        with self.assertRaises(WorkflowConflict):
            self.store.save_draft(self.editor, self.catalog, expected_revision=1)

    def test_audit_failure_rolls_back_both_edit_and_transition(self):
        self.store.save_draft(self.editor, self.catalog)
        original_event = self.store._event

        def fail_after_event(*args):
            original_event(*args)
            raise RuntimeError("Simulated local storage failure")

        with patch.object(self.store, "_event", side_effect=fail_after_event):
            with self.assertRaises(RuntimeError):
                self.store.save_draft(self.editor, self.catalog, expected_revision=1)
            with self.assertRaises(RuntimeError):
                self.transition("validate", self.editor)
        record = self.store.get_version(self.editor, self.catalog_id, self.version)
        self.assertEqual((record["revision"], record["state"]), (1, "draft"))
        self.assertEqual(len(self.store.history(self.editor, self.catalog_id, self.version)), 1)


if __name__ == "__main__":
    unittest.main()
