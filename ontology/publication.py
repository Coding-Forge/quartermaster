"""Local-only publication prototype; supplied actors are not authenticated."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from contracts.validate import VALIDATOR, validate_catalog


ROLES = frozenset({"editor", "reviewer", "publisher"})


@dataclass(frozen=True)
class WorkflowActor:
    principal_id: str
    roles: frozenset
    catalog_ids: frozenset
    use_case_ids: frozenset = frozenset()

    def __post_init__(self):
        identifier = VALIDATOR.evolve(schema={"$ref": "#/$defs/id"})
        if (
            not identifier.is_valid(self.principal_id)
            or not isinstance(self.roles, frozenset)
            or not self.roles <= ROLES
            or not isinstance(self.catalog_ids, frozenset)
            or any(not identifier.is_valid(value) for value in self.catalog_ids)
            or not isinstance(self.use_case_ids, frozenset)
            or any(not identifier.is_valid(value) for value in self.use_case_ids)
        ):
            raise ValueError("Workflow actors require an ID and immutable, known role/catalog/use-case sets.")


class WorkflowConflict(ValueError):
    """The version, revision or lifecycle state no longer permits an action."""


class CatalogVersionNotFound(WorkflowConflict):
    """An admitted catalog version does not exist."""


def _encode(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)


class LocalPublicationStore:
    def __init__(self, path):
        if str(path) == ":memory:":
            raise ValueError("Use a local file, not a connection-local in-memory database.")
        self.path = Path(path)
        with self._transaction() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS versions (
                    catalog_id TEXT NOT NULL,
                    catalog_version TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    document TEXT NOT NULL,
                    editors TEXT NOT NULL,
                    reviewed_by TEXT,
                    reviewed_at TEXT,
                    release TEXT,
                    PRIMARY KEY (catalog_id, catalog_version)
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY,
                    catalog_id TEXT NOT NULL,
                    catalog_version TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS assignments (
                    use_case_id TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL,
                    catalog_id TEXT,
                    catalog_version TEXT,
                    CHECK ((catalog_id IS NULL) = (catalog_version IS NULL))
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS assignment_events (
                    sequence INTEGER PRIMARY KEY,
                    use_case_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    catalog_id TEXT NOT NULL,
                    catalog_version TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                )
            """)

    @contextmanager
    def _transaction(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _require(actor, catalog_id, roles=ROLES):
        if (
            not isinstance(actor, WorkflowActor)
            or catalog_id not in actor.catalog_ids
            or not actor.roles.intersection(roles)
        ):
            raise PermissionError("Workflow action or catalog is not admitted for this actor.")

    @staticmethod
    def _find(connection, catalog_id, version):
        row = connection.execute(
            "SELECT * FROM versions WHERE catalog_id = ? AND catalog_version = ?",
            (catalog_id, version),
        ).fetchone()
        if row is None:
            raise CatalogVersionNotFound("Catalog version does not exist.")
        return row

    @staticmethod
    def _check_revision(row, expected_revision):
        if type(expected_revision) is not int or expected_revision != row["revision"]:
            raise WorkflowConflict("The expected revision does not match the stored revision.")

    @staticmethod
    def _event(connection, catalog_id, version, revision, action, actor):
        timestamp = datetime.now(timezone.utc).isoformat()
        connection.execute(
            "INSERT INTO events "
            "(catalog_id, catalog_version, revision, action, actor_id, occurred_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (catalog_id, version, revision, action, actor.principal_id, timestamp),
        )
        return timestamp

    def save_draft(self, actor, catalog, *, expected_revision=None):
        document = deepcopy(catalog)
        catalog_id, version = document["catalog_id"], document["catalog_version"]
        self._require(actor, catalog_id, {"editor"})
        validate_catalog(document)
        governance = document["governance"]
        if (
            governance["status"] != "draft"
            or any(governance[key] is not None for key in ("reviewed_by", "reviewed_at", "published_at"))
        ):
            raise ValueError("Draft input cannot supply review or publication metadata.")
        encoded = _encode(document)
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM versions WHERE catalog_id = ? AND catalog_version = ?",
                (catalog_id, version),
            ).fetchone()
            if row is None:
                if expected_revision is not None:
                    raise WorkflowConflict("Catalog version does not exist.")
                revision, editors = 1, {actor.principal_id}
                connection.execute(
                    "INSERT INTO versions "
                    "(catalog_id, catalog_version, revision, state, document, editors) "
                    "VALUES (?, ?, ?, 'draft', ?, ?)",
                    (catalog_id, version, revision, encoded, _encode(sorted(editors))),
                )
            else:
                self._check_revision(row, expected_revision)
                if row["state"] in {"published", "retired"}:
                    raise WorkflowConflict("Released versions are immutable; create a new catalog version.")
                revision = row["revision"] + 1
                editors = set(json.loads(row["editors"])) | {actor.principal_id}
                connection.execute(
                    "UPDATE versions SET revision = ?, state = 'draft', document = ?, editors = ?, "
                    "reviewed_by = NULL, reviewed_at = NULL "
                    "WHERE catalog_id = ? AND catalog_version = ?",
                    (revision, encoded, _encode(sorted(editors)), catalog_id, version),
                )
            self._event(connection, catalog_id, version, revision, "save-draft", actor)
        return revision

    def copy_catalog(
        self, actor, source_catalog_id, source_version, catalog_id, version, *,
        expected_revision, name, description, change_summary,
    ):
        self._require(actor, source_catalog_id)
        self._require(actor, catalog_id, {"editor"})
        with self._transaction() as connection:
            source = self._find(connection, source_catalog_id, source_version)
            self._check_revision(source, expected_revision)
            if connection.execute(
                "SELECT 1 FROM versions WHERE catalog_id = ? LIMIT 1", (catalog_id,),
            ).fetchone() is not None:
                raise WorkflowConflict("Catalog already exists; choose an unused approved catalog ID.")
            document = json.loads(source["release"] or source["document"])
            document.update(catalog_id=catalog_id, catalog_version=version, name=name, description=description)
            document["governance"].update(
                status="draft", change_summary=change_summary,
                reviewed_by=None, reviewed_at=None, published_at=None,
            )
            validate_catalog(document)
            connection.execute(
                "INSERT INTO versions "
                "(catalog_id, catalog_version, revision, state, document, editors) "
                "VALUES (?, ?, 1, 'draft', ?, ?)",
                (catalog_id, version, _encode(document), _encode([actor.principal_id])),
            )
            self._event(connection, catalog_id, version, 1, "copy-catalog", actor)
        return 1

    def _transition(self, actor, catalog_id, version, expected_revision, action):
        role, required_state, next_state = {
            "validate": ("editor", "draft", "validated"),
            "review": ("reviewer", "validated", "reviewed"),
            "publish": ("publisher", "reviewed", "published"),
            "retire": ("publisher", "published", "retired"),
        }[action]
        self._require(actor, catalog_id, {role})
        with self._transaction() as connection:
            row = self._find(connection, catalog_id, version)
            self._check_revision(row, expected_revision)
            if row["state"] != required_state:
                raise WorkflowConflict(f"{action} requires the {required_state} state.")
            if action in {"review", "publish"} and actor.principal_id in json.loads(row["editors"]):
                raise PermissionError("An editor of this version cannot review or publish it.")
            document = json.loads(row["document"])
            validate_catalog(document)
            timestamp = self._event(
                connection, catalog_id, version, row["revision"], action, actor,
            )
            if action == "review":
                connection.execute(
                    "UPDATE versions SET reviewed_by = ?, reviewed_at = ? "
                    "WHERE catalog_id = ? AND catalog_version = ?",
                    (actor.principal_id, timestamp, catalog_id, version),
                )
            if action == "publish":
                document["governance"].update(
                    status="published", reviewed_by=row["reviewed_by"],
                    reviewed_at=row["reviewed_at"], published_at=timestamp,
                )
                validate_catalog(document)
                connection.execute(
                    "UPDATE versions SET release = ? WHERE catalog_id = ? AND catalog_version = ?",
                    (_encode(document), catalog_id, version),
                )
            connection.execute(
                "UPDATE versions SET state = ? WHERE catalog_id = ? AND catalog_version = ?",
                (next_state, catalog_id, version),
            )

    def validate(self, actor, catalog_id, version, *, expected_revision):
        self._transition(actor, catalog_id, version, expected_revision, "validate")

    def review(self, actor, catalog_id, version, *, expected_revision):
        self._transition(actor, catalog_id, version, expected_revision, "review")

    def publish(self, actor, catalog_id, version, *, expected_revision):
        self._transition(actor, catalog_id, version, expected_revision, "publish")

    def retire(self, actor, catalog_id, version, *, expected_revision):
        self._transition(actor, catalog_id, version, expected_revision, "retire")

    def get_version(self, actor, catalog_id, version):
        self._require(actor, catalog_id)
        with self._transaction() as connection:
            row = self._find(connection, catalog_id, version)
            document = json.loads(row["release"] or row["document"])
            if row["state"] == "retired":
                document["governance"]["status"] = "retired"
            elif row["state"] == "reviewed":
                document["governance"].update(
                    reviewed_by=row["reviewed_by"], reviewed_at=row["reviewed_at"],
                )
            return {"state": row["state"], "revision": row["revision"], "catalog": document}

    def read_published(self, actor, catalog_id, version):
        record = self.get_version(actor, catalog_id, version)
        if record["state"] != "published":
            raise WorkflowConflict("An active published version is required.")
        return record["catalog"]

    def history(self, actor, catalog_id, version):
        self._require(actor, catalog_id)
        with self._transaction() as connection:
            self._find(connection, catalog_id, version)
            return [
                dict(row) for row in connection.execute(
                    "SELECT sequence, revision, action, actor_id, occurred_at FROM events "
                    "WHERE catalog_id = ? AND catalog_version = ? ORDER BY sequence",
                    (catalog_id, version),
                )
            ]

    def list_versions(self, actor, catalog_id):
        self._require(actor, catalog_id)
        with self._transaction() as connection:
            return [
                dict(row) for row in connection.execute(
                    "SELECT catalog_id, catalog_version, revision, state FROM versions "
                    "WHERE catalog_id = ? ORDER BY catalog_version",
                    (catalog_id,),
                )
            ]

    @staticmethod
    def _require_use_case(actor, use_case_id, roles=ROLES):
        if (
            not isinstance(actor, WorkflowActor)
            or use_case_id not in actor.use_case_ids
            or not actor.roles.intersection(roles)
        ):
            raise PermissionError("Workflow action or use case is not admitted for this actor.")

    @staticmethod
    def _assignment(connection, actor, use_case_id):
        row = connection.execute(
            "SELECT * FROM assignments WHERE use_case_id = ?", (use_case_id,),
        ).fetchone()
        record = dict(row) if row else {
            "use_case_id": use_case_id, "revision": 0, "catalog_id": None, "catalog_version": None,
        }
        record["state"] = "unassigned"
        if record["catalog_id"] is not None:
            LocalPublicationStore._require(actor, record["catalog_id"])
            target = LocalPublicationStore._find(connection, record["catalog_id"], record["catalog_version"])
            record["state"] = target["state"]
        return record

    @staticmethod
    def _assignment_event(connection, use_case_id, revision, action, actor, catalog_id, version):
        connection.execute(
            "INSERT INTO assignment_events "
            "(use_case_id, revision, action, catalog_id, catalog_version, actor_id, occurred_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (use_case_id, revision, action, catalog_id, version, actor.principal_id,
             datetime.now(timezone.utc).isoformat()),
        )

    def get_assignment(self, actor, use_case_id):
        self._require_use_case(actor, use_case_id)
        with self._transaction() as connection:
            return self._assignment(connection, actor, use_case_id)

    def assign(self, actor, use_case_id, catalog_id, version, *, expected_revision):
        self._require_use_case(actor, use_case_id, {"publisher"})
        self._require(actor, catalog_id, {"publisher"})
        with self._transaction() as connection:
            current = self._assignment(connection, actor, use_case_id)
            self._check_revision(current, expected_revision)
            target = self._find(connection, catalog_id, version)
            if target["state"] != "published":
                raise WorkflowConflict("An active published version is required for assignment.")
            revision = current["revision"] + 1
            connection.execute(
                "INSERT INTO assignments (use_case_id, revision, catalog_id, catalog_version) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(use_case_id) DO UPDATE SET "
                "revision = excluded.revision, catalog_id = excluded.catalog_id, "
                "catalog_version = excluded.catalog_version",
                (use_case_id, revision, catalog_id, version),
            )
            self._assignment_event(
                connection, use_case_id, revision, "assign", actor, catalog_id, version,
            )
        return revision

    def unassign(self, actor, use_case_id, *, expected_revision):
        self._require_use_case(actor, use_case_id, {"publisher"})
        with self._transaction() as connection:
            current = self._assignment(connection, actor, use_case_id)
            self._check_revision(current, expected_revision)
            if current["catalog_id"] is None:
                raise WorkflowConflict("The use case is already unassigned.")
            revision = current["revision"] + 1
            connection.execute(
                "UPDATE assignments SET revision = ?, catalog_id = NULL, catalog_version = NULL "
                "WHERE use_case_id = ?", (revision, use_case_id),
            )
            self._assignment_event(
                connection, use_case_id, revision, "unassign", actor,
                current["catalog_id"], current["catalog_version"],
            )
        return revision

    def assignment_history(self, actor, use_case_id):
        self._require_use_case(actor, use_case_id)
        with self._transaction() as connection:
            self._assignment(connection, actor, use_case_id)
            return [
                dict(row) for row in connection.execute(
                    "SELECT sequence, revision, action, catalog_id, catalog_version, actor_id, "
                    "occurred_at FROM assignment_events WHERE use_case_id = ? ORDER BY sequence",
                    (use_case_id,),
                ) if row["catalog_id"] in actor.catalog_ids
            ]

    def resolve_assignment(self, actor, use_case_id):
        self._require_use_case(actor, use_case_id)
        with self._transaction() as connection:
            return resolve_assignment_on_connection(connection, actor, use_case_id)


def resolve_assignment_on_connection(connection, actor, use_case_id):
    """Resolve the active pin on a caller-owned Row connection/transaction; never write or close it."""
    LocalPublicationStore._require_use_case(actor, use_case_id)
    assignment = LocalPublicationStore._assignment(connection, actor, use_case_id)
    if assignment["state"] != "published":
        raise WorkflowConflict("The use case requires an assigned, active published version.")
    target = LocalPublicationStore._find(
        connection, assignment["catalog_id"], assignment["catalog_version"],
    )
    return {
        "use_case_id": use_case_id, "assignment_revision": assignment["revision"],
        "catalog": json.loads(target["release"]),
    }
