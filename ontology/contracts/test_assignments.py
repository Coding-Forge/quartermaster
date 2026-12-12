from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts.validate import load_catalog
from publication import CatalogVersionNotFound, LocalPublicationStore, WorkflowActor, WorkflowConflict


ROOT = Path(__file__).resolve().parents[1]


class AssignmentTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "publication.sqlite"
        self.store = LocalPublicationStore(self.path)
        self.catalog = load_catalog(ROOT / "contracts/fixtures/supply-chain.catalog.json")
        self.catalog_id = self.catalog["catalog_id"]
        self.use_case = "supply-chain-impact"
        self.editor, self.reviewer, self.publisher = [
            self.actor(f"demo-{role}", {role}) for role in ("editor", "reviewer", "publisher")
        ]

    def actor(self, name, roles, *, catalogs=None, use_cases=None):
        return WorkflowActor(
            name, frozenset(roles),
            frozenset({self.catalog_id, "synthetic-maintenance"} if catalogs is None else catalogs),
            frozenset({self.use_case, "procurement-planning"} if use_cases is None else use_cases),
        )

    def publish(self, version="0.1.0", catalog_id=None):
        document = deepcopy(self.catalog)
        document.update(catalog_id=catalog_id or self.catalog_id, catalog_version=version)
        self.store.save_draft(self.editor, document)
        for action, actor in (
            ("validate", self.editor), ("review", self.reviewer), ("publish", self.publisher),
        ):
            getattr(self.store, action)(actor, document["catalog_id"], version, expected_revision=1)
        return self.store.read_published(self.publisher, document["catalog_id"], version)

    def assign(self, version="0.1.0", *, revision=0, catalog_id=None, actor=None):
        return self.store.assign(
            actor or self.publisher, self.use_case, catalog_id or self.catalog_id, version,
            expected_revision=revision,
        )

    def test_explicit_pins_persist_share_versions_and_reassign_without_changing_releases(self):
        first = self.publish()
        self.assertEqual(self.assign(), 1)
        self.store.assign(
            self.publisher, "procurement-planning", self.catalog_id, "0.1.0", expected_revision=0,
        )
        second = self.publish("0.2.0")
        self.assertEqual(self.store.resolve_assignment(self.editor, self.use_case)["catalog"], first)
        self.assertEqual(self.assign("0.2.0", revision=1), 2)
        self.assertEqual(self.store.resolve_assignment(self.editor, self.use_case)["catalog"], second)
        self.assertEqual(
            self.store.resolve_assignment(self.editor, "procurement-planning")["catalog"], first,
        )
        other = self.publish("1.0.0", "synthetic-maintenance")
        self.assertEqual(self.assign("1.0.0", revision=2, catalog_id="synthetic-maintenance"), 3)
        self.store = LocalPublicationStore(self.path)
        self.assertEqual(self.store.resolve_assignment(self.reviewer, self.use_case), {
            "use_case_id": self.use_case, "assignment_revision": 3, "catalog": other,
        })
        self.assertEqual(self.store.read_published(self.editor, self.catalog_id, "0.1.0"), first)
        events = self.store.assignment_history(self.editor, self.use_case)
        self.assertEqual([event["revision"] for event in events], [1, 2, 3])
        self.assertEqual([event["actor_id"] for event in events], ["demo-publisher"] * 3)
        self.assertTrue(all(event["occurred_at"] for event in events))

    def test_only_active_published_targets_can_be_assigned(self):
        self.assertEqual(self.store.get_assignment(self.editor, self.use_case), {
            "use_case_id": self.use_case, "revision": 0, "catalog_id": None,
            "catalog_version": None, "state": "unassigned",
        })
        with self.assertRaises(CatalogVersionNotFound):
            self.assign()
        self.store.save_draft(self.editor, self.catalog)
        for state, next_action, actor in (
            ("draft", "validate", self.editor),
            ("validated", "review", self.reviewer),
            ("reviewed", "publish", self.publisher),
        ):
            with self.subTest(state=state), self.assertRaises(WorkflowConflict):
                self.assign()
            getattr(self.store, next_action)(actor, self.catalog_id, "0.1.0", expected_revision=1)
        self.store.retire(self.publisher, self.catalog_id, "0.1.0", expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.assign()
        self.assertEqual(self.store.get_assignment(self.editor, self.use_case)["revision"], 0)
        self.assertEqual(self.store.assignment_history(self.editor, self.use_case), [])

    def test_retirement_and_unassignment_fail_closed_without_fallback_or_revision_reset(self):
        self.publish()
        self.assign()
        self.publish("0.2.0")
        self.store.retire(self.publisher, self.catalog_id, "0.1.0", expected_revision=1)
        self.assertEqual(self.store.get_assignment(self.editor, self.use_case)["state"], "retired")
        with self.assertRaises(WorkflowConflict):
            self.store.resolve_assignment(self.editor, self.use_case)
        self.assertEqual(
            self.store.unassign(self.publisher, self.use_case, expected_revision=1), 2,
        )
        self.store = LocalPublicationStore(self.path)
        self.assertEqual(self.store.get_assignment(self.editor, self.use_case)["state"], "unassigned")
        with self.assertRaises(WorkflowConflict):
            self.store.resolve_assignment(self.editor, self.use_case)
        for revision in (0, 1, True):
            with self.subTest(revision=revision), self.assertRaises(WorkflowConflict):
                self.assign("0.2.0", revision=revision)
        with self.assertRaises(WorkflowConflict):
            self.store.unassign(self.publisher, self.use_case, expected_revision=2)
        self.assertEqual(self.assign("0.2.0", revision=2), 3)
        self.assertEqual(
            [event["action"] for event in self.store.assignment_history(self.editor, self.use_case)],
            ["assign", "unassign", "assign"],
        )

    def test_roles_both_scopes_and_current_target_access_are_required(self):
        self.publish()
        for actor in (
            self.editor, self.reviewer,
            self.actor("no-role", set()),
            self.actor("no-use-case", {"publisher"}, use_cases=set()),
            self.actor("no-catalog", {"publisher"}, catalogs={"synthetic-maintenance"}),
        ):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                self.assign(actor=actor)
        for revision in (True, "0", -1, 1):
            with self.subTest(revision=revision), self.assertRaises(WorkflowConflict):
                self.assign(revision=revision)
        self.assign()
        for actor in (
            self.actor("no-use-case", {"publisher"}, use_cases=set()),
            self.actor("no-catalog", {"publisher"}, catalogs={"synthetic-maintenance"}),
        ):
            for operation in (
                self.store.get_assignment, self.store.assignment_history, self.store.resolve_assignment,
            ):
                with self.subTest(actor=actor, operation=operation), self.assertRaises(PermissionError):
                    operation(actor, self.use_case)
            with self.assertRaises(PermissionError):
                self.store.unassign(actor, self.use_case, expected_revision=1)
            with self.assertRaises(PermissionError):
                self.assign(catalog_id="synthetic-maintenance", version="1.0.0", actor=actor, revision=1)
        for actor in (self.editor, self.reviewer):
            with self.assertRaises(PermissionError):
                self.store.unassign(actor, self.use_case, expected_revision=1)
        with self.assertRaises(WorkflowConflict):
            self.assign()
        self.store.unassign(self.publisher, self.use_case, expected_revision=1)
        restricted = self.actor("no-catalog", {"reviewer"}, catalogs={"synthetic-maintenance"})
        self.assertEqual(self.store.assignment_history(restricted, self.use_case), [])

    def test_audit_failure_rolls_back_creation_reassignment_and_unassignment(self):
        self.publish()
        self.publish("0.2.0")
        original = self.store._assignment_event

        def fail_after_event(*args):
            original(*args)
            raise RuntimeError("Simulated audit failure")

        with patch.object(self.store, "_assignment_event", side_effect=fail_after_event):
            with self.assertRaises(RuntimeError):
                self.assign()
        self.assertEqual(self.store.get_assignment(self.editor, self.use_case)["revision"], 0)
        self.assertEqual(self.store.assignment_history(self.editor, self.use_case), [])
        self.assign()
        before = self.store.get_assignment(self.editor, self.use_case)
        for operation in (
            lambda: self.assign("0.2.0", revision=1),
            lambda: self.store.unassign(self.publisher, self.use_case, expected_revision=1),
        ):
            with patch.object(self.store, "_assignment_event", side_effect=fail_after_event):
                with self.assertRaises(RuntimeError):
                    operation()
            self.assertEqual(self.store.get_assignment(self.editor, self.use_case), before)
            self.assertEqual(len(self.store.assignment_history(self.editor, self.use_case)), 1)


if __name__ == "__main__":
    unittest.main()
