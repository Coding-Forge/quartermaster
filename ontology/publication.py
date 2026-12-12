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

    def __post_init__(self):
        identifier = VALIDATOR.evolve(schema={"$ref": "#/$defs/id"})
        if (
            not identifier.is_valid(self.principal_id)
            or not isinstance(self.roles, frozenset)
            or not self.roles <= ROLES
            or not isinstance(self.catalog_ids, frozenset)
            or any(not identifier.is_valid(value) for value in self.catalog_ids)
        ):
            raise ValueError("Workflow actors require an ID and immutable, known role/catalog sets.")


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
