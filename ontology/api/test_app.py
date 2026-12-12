from copy import deepcopy
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient

from api.app import create_app, MAX_REQUEST_BYTES, MODE
from contracts.validate import load_catalog, SCHEMA
from local_api import main
from local_catalog import CatalogAccess
from publication import LocalPublicationStore, WorkflowActor


ROOT = Path(__file__).resolve().parents[1]


class ManagementApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("CLI is forbidden")))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "publication.sqlite"
        self.store = LocalPublicationStore(self.path)
        self.catalog = load_catalog(ROOT / "contracts/fixtures/supply-chain.catalog.json")
        self.catalog_id, self.version = self.catalog["catalog_id"], self.catalog["catalog_version"]
        self.actors = {
            f"demo-{role}": WorkflowActor(
                f"demo-{role}", frozenset({role}), frozenset({self.catalog_id}),
                frozenset({"supply-chain-impact"}),
            )
            for role in ("editor", "reviewer", "publisher")
        }
        self.actors["demo-other"] = WorkflowActor(
            "demo-other", frozenset({"editor", "reviewer", "publisher"}), frozenset({"other-catalog"}),
        )
        self.app = create_app(self.store, test_actors=self.actors, allow_test_identities=True)
        self.client = self.enterContext(self.client_for(self.app))
        self.collection = f"/catalogs/{self.catalog_id}/versions"
        self.item = f"{self.collection}/{self.version}"

    def client_for(self, app, *, peer="127.0.0.1"):
        return TestClient(app, base_url="http://127.0.0.1", client=(peer, 50000))

    def headers(self, role="editor"):
        return {"X-Demo-Actor": f"demo-{role}"}

    def create(self):
        response = self.client.post(
            self.collection, json={"catalog": self.catalog}, headers=self.headers(),
        )
        self.assertEqual(response.status_code, 201, response.text)

    def transition(self, action, role, revision=1):
        return self.client.post(
            f"{self.item}/{action}", json={"expected_revision": revision}, headers=self.headers(role),
        )

    def publish(self):
        self.create()
        for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
            response = self.transition(action, role)
            self.assertEqual(response.status_code, 204, response.text)

    def test_http_lifecycle_preserves_release_and_blocks_retired_reads(self):
        self.publish()
        response = self.client.get(f"{self.item}/published", headers=self.headers("reviewer"))
        self.assertEqual(response.status_code, 200, response.text)
        published = response.json()
        self.assertEqual(published["governance"]["status"], "published")
        self.assertEqual(published["governance"]["reviewed_by"], "demo-reviewer")
        self.assertEqual(self.transition("retire", "publisher").status_code, 204)
        self.assertEqual(
            self.client.get(f"{self.item}/published", headers=self.headers()).status_code, 409,
        )
        record = self.client.get(self.item, headers=self.headers()).json()
        self.assertEqual(record["catalog"]["governance"]["status"], "retired")
        self.assertEqual(record["catalog"]["governance"]["published_at"], published["governance"]["published_at"])
        events = self.client.get(f"{self.item}/history", headers=self.headers()).json()["events"]
        self.assertEqual(
            [event["action"] for event in events],
            ["save-draft", "validate", "review", "publish", "retire"],
        )
        restart = create_app(
            LocalPublicationStore(self.path), test_actors=self.actors, allow_test_identities=True,
        )
        with self.client_for(restart) as client:
            self.assertEqual(client.get(self.item, headers=self.headers()).json()["state"], "retired")

    def test_edit_invalidates_review_and_requires_new_revision(self):
        self.create()
        self.assertEqual(self.transition("validate", "editor").status_code, 204)
        self.assertEqual(self.transition("review", "reviewer").status_code, 204)
        self.catalog["description"] = "Updated synthetic API example."
        edit = {"catalog": self.catalog, "expected_revision": 1}
        response = self.client.put(self.item, json=edit, headers=self.headers())
        self.assertEqual(response.json(), {"state": "draft", "revision": 2})
        self.assertEqual(self.client.put(self.item, json=edit, headers=self.headers()).status_code, 409)
        self.assertEqual(self.transition("publish", "publisher").status_code, 409)
        self.assertEqual(self.transition("publish", "publisher", 2).status_code, 409)
        self.assertEqual(self.transition("review", "reviewer", 2).status_code, 409)
        for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
            self.assertEqual(self.transition(action, role, 2).status_code, 204)
        edit["expected_revision"] = 2
        self.assertEqual(self.client.put(self.item, json=edit, headers=self.headers()).status_code, 409)

    def test_missing_unknown_and_real_token_identities_are_rejected(self):
        self.create()
        for headers in (
            {}, {"X-Demo-Actor": "not-configured"},
            {"Authorization": "Bearer synthetic-not-an-entra-token"},
            {**self.headers(), "Authorization": "Bearer synthetic-not-an-entra-token"},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.get(self.item, headers=headers).status_code, 401)
                self.assertEqual(self.client.get("/identity", headers=headers).status_code, 401)
        identity = self.client.get("/identity", headers=self.headers()).json()
        self.assertEqual(identity["roles"], ["editor"])
        self.assertEqual(identity["catalog_ids"], [self.catalog_id])
        self.assertEqual(identity["mode"], MODE)

    def test_role_scope_and_self_approval_checks_survive_http_boundary(self):
        self.create()
        for suffix in ("", "/published", "/history"):
            self.assertEqual(
                self.client.get(f"{self.item}{suffix}", headers=self.headers("other")).status_code, 403,
            )
        self.assertEqual(
            self.client.get(self.collection, headers=self.headers("other")).status_code, 403,
        )
        self.assertEqual(
            self.client.post(
                self.collection, json={"catalog": self.catalog}, headers=self.headers("other"),
            ).status_code, 403,
        )
        self.assertEqual(self.transition("validate", "reviewer").status_code, 403)
        self.assertEqual(self.transition("validate", "editor").status_code, 204)
        self.assertEqual(self.transition("review", "editor").status_code, 403)
        broad_editor = WorkflowActor(
            "demo-editor", frozenset({"editor", "reviewer", "publisher"}), frozenset({self.catalog_id}),
        )
        app = create_app(self.store, test_actors={"demo-editor": broad_editor}, allow_test_identities=True)
        with self.client_for(app) as client:
            response = client.post(
                f"{self.item}/review", json={"expected_revision": 1}, headers=self.headers(),
            )
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.transition("review", "reviewer").status_code, 204)
        self.assertEqual(
            self.client.post(
                f"{self.item}/publish", json={"expected_revision": 1},
                headers={**self.headers(), "X-Demo-Roles": "publisher"},
            ).status_code, 403,
        )
        self.assertEqual(self.transition("publish", "publisher").status_code, 204)

    def test_catalog_schema_is_authoritative_and_versions_are_scoped(self):
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("/catalogs/{catalog_id}/versions", response.json()["paths"])
        self.assertEqual(
            self.client.get("/catalog-schema", headers=self.headers()).json(), SCHEMA,
        )
        self.assertEqual(self.client.get(self.collection, headers=self.headers()).json(), {"versions": []})
        self.create()
        self.assertEqual(
            self.client.get(self.collection, headers=self.headers()).json()["versions"],
            [{"catalog_id": self.catalog_id, "catalog_version": self.version, "revision": 1, "state": "draft"}],
        )
        self.assertEqual(
            self.client.get("/catalogs/other-catalog/versions", headers=self.headers("other")).json(),
            {"versions": []},
        )
        self.assertEqual(
            self.client.get(f"{self.collection}/99.0.0", headers=self.headers()).status_code, 404,
        )
        self.assertEqual(
            self.client.get(
                "/catalogs/other-catalog/versions/99.0.0", headers=self.headers(),
            ).status_code, 403,
        )

    def test_bad_catalogs_path_mismatches_and_forged_approvals_are_rejected(self):
        for mutate in (
            lambda c: c.pop("schema_version"),
            lambda c: c.update(catalog_id="other-catalog"),
            lambda c: c.update(is_synthetic=False),
            lambda c: c["governance"].update(
                reviewed_by="forged-reviewer", reviewed_at="2026-12-12T14:00:00Z",
            ),
            lambda c: c["relationship_types"][0]["source"].update(entity_type_id="missing"),
        ):
            catalog = deepcopy(self.catalog)
            mutate(catalog)
            with self.subTest(catalog=catalog):
                response = self.client.post(
                    self.collection, json={"catalog": catalog}, headers=self.headers(),
                )
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get(self.collection, headers=self.headers()).json(), {"versions": []})
        self.create()
        response = self.client.put(
            f"{self.collection}/0.2.0", json={"catalog": self.catalog, "expected_revision": 1},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 422)

    def test_revision_and_outer_request_fields_are_strict(self):
        self.create()
        for body in (
            {}, {"expected_revision": True}, {"expected_revision": "1"},
            {"expected_revision": 0}, {"expected_revision": 1, "roles": ["publisher"]},
            {"expected_revision": 1, "actor": "demo-publisher"},
        ):
            with self.subTest(body=body):
                response = self.client.post(
                    f"{self.item}/validate", json=body, headers=self.headers(),
                )
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get(self.item, headers=self.headers()).json()["state"], "draft")
        self.assertEqual(
            self.client.post(f"{self.item}/delete", json={"expected_revision": 1}, headers=self.headers()).status_code,
            422,
        )

    def test_raw_json_rejects_duplicate_keys_nonfinite_numbers_and_oversized_requests(self):
        for body in (
            '{"catalog":{},"catalog":{}}',
            '{"catalog":{"schema_version":"1.0.0","schema_version":"2.0.0"}}',
            '{"catalog":{"is_synthetic":NaN}}', '{"catalog":{"is_synthetic":Infinity}}', '{"catalog":',
        ):
            with self.subTest(body=body):
                response = self.client.post(
                    self.collection, content=body,
                    headers={**self.headers(), "Content-Type": "application/json"},
                )
                self.assertEqual(response.status_code, 422, response.text)
        response = self.client.post(
            self.collection, content=iter([b" " * (MAX_REQUEST_BYTES + 1)]),
            headers={**self.headers(), "Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            self.client.post(self.collection, content="{}", headers=self.headers()).status_code, 415,
        )
        self.assertEqual(self.client.get(self.collection, headers=self.headers()).json(), {"versions": []})

    def test_remote_peers_hosts_and_cross_origin_requests_are_rejected(self):
        with self.client_for(self.app, peer="192.0.2.10") as client:
            response = client.get("/health", headers={"X-Forwarded-For": "127.0.0.1"})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.client.get("/health", headers={"Host": "untrusted.example"}).status_code, 400,
        )
        self.assertEqual(
            self.client.get("/health", headers={"Origin": "https://untrusted.example"}).status_code, 403,
        )
        response = self.client.get("/health", headers={"Origin": "http://127.0.0.1"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["fabric_connected"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-ontology-mode"], MODE)
        self.assertEqual(self.client.get("/docs").status_code, 404)

    def test_storage_errors_are_sanitized_and_policy_configuration_is_snapshotted(self):
        with patch.object(self.store, "list_versions", side_effect=sqlite3.OperationalError("private-path secret")):
            response = self.client.get(self.collection, headers=self.headers())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private-path", response.text)
        self.assertNotIn("secret", response.text)
        self.actors["new-actor"] = WorkflowActor(
            "new-actor", frozenset({"publisher"}), frozenset({self.catalog_id}),
        )
        self.assertEqual(
            self.client.get("/identity", headers={"X-Demo-Actor": "new-actor"}).status_code, 401,
        )
        with self.assertRaises(ValueError):
            create_app(self.store, test_actors=self.actors)

    def test_launcher_requires_opt_in_and_seeding_never_overwrites_existing_versions(self):
        with patch("sys.argv", ["local_api.py"]), patch("sys.stderr"):
            with self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
        self.publish()
        with patch("sys.argv", [
            "local_api.py", "--allow-test-identities", "--seed-fixture", "--store", str(self.path),
        ]), patch("uvicorn.run") as run:
            main()
        self.assertEqual(run.call_args.kwargs["host"], "127.0.0.1")
        self.assertFalse(run.call_args.kwargs["proxy_headers"])
        self.assertEqual(
            self.client.get(self.item, headers=self.headers()).json()["state"], "published",
        )

    def copy_body(self, **changes):
        return {
            "source_catalog_id": self.catalog_id, "source_version": self.version,
            "expected_revision": 1, "catalog_version": "1.0.0",
            "name": "Separate synthetic ontology", "description": "Copied definitions for local development.",
            "change_summary": "Copy a reviewed template into a separate catalog.", **changes,
        }

    def copy_client(self):
        actors = {
            key: WorkflowActor(actor.principal_id, actor.roles, frozenset({self.catalog_id, "other-catalog"}))
            for key, actor in self.actors.items()
        }
        return self.client_for(create_app(self.store, test_actors=actors, allow_test_identities=True))

    def test_copy_creates_independent_draft_and_release_history_without_changing_source(self):
        self.publish()
        before = self.client.get(self.item, headers=self.headers()).json()
        history_before = self.client.get(f"{self.item}/history", headers=self.headers()).json()
        with self.copy_client() as client:
            response = client.post("/catalogs/other-catalog", json=self.copy_body(), headers=self.headers())
            self.assertEqual(response.status_code, 201, response.text)
            item = "/catalogs/other-catalog/versions/1.0.0"
            copy = client.get(item, headers=self.headers()).json()
            self.assertEqual((copy["state"], copy["revision"]), ("draft", 1))
            self.assertEqual(copy["catalog"]["catalog_id"], "other-catalog")
            for field in ("entity_types", "relationship_types", "sources"):
                self.assertEqual(copy["catalog"][field], before["catalog"][field])
            self.assertEqual(copy["catalog"]["governance"], {
                **before["catalog"]["governance"], "status": "draft",
                "change_summary": self.copy_body()["change_summary"],
                "reviewed_by": None, "reviewed_at": None, "published_at": None,
            })
            for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
                response = client.post(
                    f"{item}/{action}", json={"expected_revision": 1}, headers=self.headers(role),
                )
                self.assertEqual(response.status_code, 204, response.text)
            self.assertEqual(client.get(f"{item}/published", headers=self.headers()).status_code, 200)
            self.assertEqual(
                [event["action"] for event in client.get(f"{item}/history", headers=self.headers()).json()["events"]],
                ["copy-catalog", "validate", "review", "publish"],
            )
            self.assertEqual(client.get(self.item, headers=self.headers()).json(), before)
            self.assertEqual(client.get(f"{self.item}/history", headers=self.headers()).json(), history_before)

    def test_copy_requires_source_and_destination_scope_editor_role_and_strict_body(self):
        self.create()
        for role, destination, changes in (
            ("editor", "other-catalog", {}),
            ("other", "other-catalog", {}),
            ("other", "other-catalog", {"source_catalog_id": "missing-catalog"}),
        ):
            response = self.client.post(
                f"/catalogs/{destination}", json=self.copy_body(**changes), headers=self.headers(role),
            )
            self.assertEqual(response.status_code, 403, response.text)
        with self.copy_client() as client:
            for role in ("reviewer", "publisher"):
                self.assertEqual(
                    client.post("/catalogs/other-catalog", json=self.copy_body(), headers=self.headers(role)).status_code,
                    403,
                )
            for changes in (
                {"roles": ["publisher"]}, {"catalog_ids": ["new-catalog"]},
                {"catalog": self.catalog}, {"name": " "}, {"catalog_version": "01.0.0"},
                {"expected_revision": True},
            ):
                response = client.post("/catalogs/other-catalog", json=self.copy_body(**changes), headers=self.headers())
                self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(client.get("/catalogs/other-catalog/versions", headers=self.headers()).json(), {"versions": []})

    def test_copy_rejects_stale_sources_and_existing_catalogs_atomically(self):
        self.create()
        self.catalog["description"] = "Source changed after the form loaded."
        self.assertEqual(self.client.put(
            self.item, json={"catalog": self.catalog, "expected_revision": 1}, headers=self.headers(),
        ).status_code, 200)
        with self.copy_client() as client:
            response = client.post("/catalogs/other-catalog", json=self.copy_body(), headers=self.headers())
            self.assertEqual(response.status_code, 409)
            self.assertEqual(client.get("/catalogs/other-catalog/versions", headers=self.headers()).json(), {"versions": []})
            self.assertEqual(client.post(
                "/catalogs/other-catalog", json=self.copy_body(expected_revision=2), headers=self.headers(),
            ).status_code, 201)
            before = client.get("/catalogs/other-catalog/versions/1.0.0/history", headers=self.headers()).json()
            response = client.post(
                "/catalogs/other-catalog", json=self.copy_body(expected_revision=2, catalog_version="2.0.0"),
                headers=self.headers(),
            )
            self.assertEqual(response.status_code, 409)
            versions = client.get("/catalogs/other-catalog/versions", headers=self.headers()).json()["versions"]
            self.assertEqual([item["catalog_version"] for item in versions], ["1.0.0"])
            self.assertEqual(client.get("/catalogs/other-catalog/versions/1.0.0/history", headers=self.headers()).json(), before)

    def test_launcher_configures_additional_ids_without_seeding_them_or_accepting_invalid_ids(self):
        for identifier in ("../outside", "Uppercase", "x" * 129):
            with patch("sys.argv", [
                "local_api.py", "--allow-test-identities", "--catalog-id", identifier,
            ]), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
        with patch("sys.argv", [
            "local_api.py", "--allow-test-identities", "--seed-fixture", "--store", str(self.path),
            "--catalog-id", "other-catalog", "--catalog-id", "third-catalog",
        ]), patch("uvicorn.run") as run:
            main()
        with self.client_for(run.call_args.args[0]) as client:
            self.assertEqual(client.get("/identity", headers=self.headers()).json()["catalog_ids"],
                             ["other-catalog", self.catalog_id, "third-catalog"])
            self.assertEqual(client.get("/catalogs/other-catalog/versions", headers=self.headers()).json(), {"versions": []})

    def test_web_opt_in_requires_build_and_serves_only_dist_without_hiding_api(self):
        root = self.path.parent
        arguments = [
            "local_api.py", "--allow-test-identities", "--seed-fixture", "--web",
            "--store", str(self.path),
        ]
        with patch("local_api.__file__", str(root / "local_api.py")), patch("sys.argv", arguments):
            with patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
            web = root / "web/dist"
            web.mkdir(parents=True)
            (web / "index.html").write_text("<h1>Local ontology workspace</h1>")
            (root / "outside.txt").write_text("Must not be served")
            with patch("local_api.load_catalog", return_value=self.catalog), patch("uvicorn.run") as run:
                main()
        with self.client_for(run.call_args.args[0]) as client:
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Local ontology workspace", response.text)
            self.assertEqual(response.headers["x-ontology-mode"], MODE)
            self.assertEqual(client.get("/outside.txt").status_code, 404)
            self.assertEqual(client.get(self.item, headers=self.headers()).status_code, 200)

    def test_assignment_http_lifecycle_resolution_conflicts_and_retirement(self):
        path = "/use-cases/supply-chain-impact"
        body = {"expected_revision": 0, "catalog_id": self.catalog_id, "catalog_version": self.version}
        self.assertEqual(
            self.client.get(f"{path}/assignment", headers=self.headers()).json()["state"], "unassigned",
        )
        self.assertEqual(self.client.get(f"{path}/published", headers=self.headers()).status_code, 409)
        self.create()
        self.assertEqual(self.client.put(
            f"{path}/assignment", json=body, headers=self.headers("publisher"),
        ).status_code, 409)
        for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher")):
            self.assertEqual(self.transition(action, role).status_code, 204)
        response = self.client.put(f"{path}/assignment", json=body, headers=self.headers("publisher"))
        self.assertEqual(response.json(), {"revision": 1})
        resolved = self.client.get(f"{path}/published", headers=self.headers("reviewer")).json()
        self.assertEqual(resolved["assignment_revision"], 1)
        self.assertEqual(resolved["catalog"]["catalog_version"], self.version)
        self.assertEqual(self.client.put(
            f"{path}/assignment", json=body, headers=self.headers("publisher"),
        ).status_code, 409)
        self.assertEqual(self.transition("retire", "publisher").status_code, 204)
        self.assertEqual(self.client.get(f"{path}/published", headers=self.headers()).status_code, 409)
        self.assertEqual(
            self.client.get(f"{path}/assignment", headers=self.headers()).json()["state"], "retired",
        )
        response = self.client.post(
            f"{path}/unassign", json={"expected_revision": 1}, headers=self.headers("publisher"),
        )
        self.assertEqual(response.json(), {"revision": 2})
        self.assertEqual(self.client.put(
            f"{path}/assignment", json=body, headers=self.headers("publisher"),
        ).status_code, 409)
        restart = create_app(
            LocalPublicationStore(self.path), test_actors=self.actors, allow_test_identities=True,
        )
        with self.client_for(restart) as client:
            self.assertEqual(client.get(f"{path}/assignment", headers=self.headers()).json()["revision"], 2)
            events = client.get(f"{path}/history", headers=self.headers()).json()["events"]
            self.assertEqual([event["action"] for event in events], ["assign", "unassign"])

    def test_assignment_permissions_and_request_envelopes_cannot_grant_scope(self):
        self.publish()
        path = "/use-cases/supply-chain-impact"
        body = {"expected_revision": 0, "catalog_id": self.catalog_id, "catalog_version": self.version}
        for role in ("editor", "reviewer", "other"):
            self.assertEqual(self.client.put(
                f"{path}/assignment", json=body,
                headers={**self.headers(role), "X-Demo-Roles": "publisher"},
            ).status_code, 403)
        for changes in (
            {"expected_revision": True}, {"expected_revision": "0"}, {"expected_revision": -1},
            {"use_case_ids": ["new-use-case"]}, {"catalog_ids": ["other-catalog"]},
            {"roles": ["publisher"]}, {"catalog_version": "latest"},
            {"catalog_id": "../outside"},
        ):
            response = self.client.put(
                f"{path}/assignment", json={**body, **changes}, headers=self.headers("publisher"),
            )
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.put(
            "/use-cases/not-admitted/assignment", json=body, headers=self.headers("publisher"),
        ).status_code, 403)
        self.assertEqual(self.client.put(
            f"{path}/assignment", json={**body, "catalog_id": "other-catalog"},
            headers=self.headers("publisher"),
        ).status_code, 403)
        for suffix in ("assignment", "published", "history"):
            self.assertEqual(self.client.get(
                f"{path}/{suffix}", headers=self.headers("other"),
            ).status_code, 403)
        self.assertEqual(self.client.post(
            f"{path}/unassign", json={"expected_revision": 1}, headers=self.headers("editor"),
        ).status_code, 403)
        self.assertEqual(self.client.get(f"{path}/history", headers=self.headers()).json(), {"events": []})

    def test_launcher_admits_use_cases_without_assigning_or_accepting_invalid_ids(self):
        for identifier in ("../outside", "Uppercase", "x" * 129):
            with patch("sys.argv", [
                "local_api.py", "--allow-test-identities", "--use-case-id", identifier,
            ]), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
        with patch("sys.argv", [
            "local_api.py", "--allow-test-identities", "--seed-fixture", "--store", str(self.path),
            "--use-case-id", "supply-chain-impact", "--use-case-id", "procurement-planning",
        ]), patch("uvicorn.run") as run:
            main()
        with self.client_for(run.call_args.args[0]) as client:
            self.assertEqual(client.get("/identity", headers=self.headers()).json()["use_case_ids"],
                             ["procurement-planning", "supply-chain-impact"])
            self.assertEqual(client.get(
                "/use-cases/supply-chain-impact/assignment", headers=self.headers(),
            ).json()["revision"], 0)

    def fixture_client(self, access=None):
        access = access if access is not None else CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        return self.client_for(create_app(
            self.store, test_actors=self.actors, allow_test_identities=True,
            fixture_access={key: access for key in self.actors},
        ))

    def test_local_tool_http_roundtrip_and_strict_argument_contracts(self):
        self.publish()
        self.store.assign(
            self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
            expected_revision=0,
        )
        path = "/use-cases/supply-chain-impact/tools"
        with self.fixture_client() as client:
            definitions = client.get("/local-tools", headers=self.headers())
            self.assertEqual(definitions.status_code, 200)
            self.assertEqual(len(definitions.json()["tools"]), 3)
            discovered = client.post(f"{path}/discover_sources", headers=self.headers(), json={})
            self.assertEqual(discovered.status_code, 200, discovered.text)
            context = client.post(
                f"{path}/get_semantic_context", headers=self.headers(),
                json={"source_id": discovered.json()["sources"][0]["source_id"]},
            )
            self.assertEqual(context.status_code, 200, context.text)
            plan = {
                "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
                "supplier_id": "DEMO-SUP-001", "expected_assignment": context.json()["assignment"],
            }
            answer = client.post(f"{path}/execute_query_plan", headers=self.headers("reviewer"), json=plan)
            self.assertEqual(answer.status_code, 200, answer.text)
            self.assertEqual(answer.json()["evidence"][0]["bom_id"], "DEMO-BOM-001")
            self.assertNotIn("DEMO-PROG-002", answer.text)
            for name, arguments in (
                ("discover_sources", {"roles": ["publisher"]}),
                ("get_semantic_context", {"source_id": "quartermaster-gold", "connection": "elsewhere"}),
                ("execute_query_plan", {**plan, "sql": "SELECT 1"}),
                ("execute_query_plan", {**plan, "expected_assignment": {**plan["expected_assignment"], "revision": 0}}),
                ("not-a-tool", {}),
            ):
                response = client.post(f"{path}/{name}", headers=self.headers(), json=arguments)
                self.assertEqual(response.status_code, 422, response.text)
            self.store.unassign(self.actors["demo-publisher"], "supply-chain-impact", expected_revision=1)
            self.store.assign(
                self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
                expected_revision=2,
            )
            self.assertEqual(client.post(
                f"{path}/execute_query_plan", headers=self.headers(), json=plan,
            ).status_code, 409)

    def test_local_tools_require_identity_and_independent_fixture_policy(self):
        self.assertEqual(self.client.get("/local-tools").status_code, 401)
        path = "/use-cases/supply-chain-impact/tools/discover_sources"
        self.assertEqual(self.client.post(path, headers=self.headers(), json={}).status_code, 403)
        with self.fixture_client() as client:
            self.assertEqual(client.post(path, json={}).status_code, 401)
            self.assertEqual(client.post(
                "/use-cases/not-admitted/tools/discover_sources", headers=self.headers(), json={},
            ).status_code, 403)
            self.assertEqual(client.post(path, headers=self.headers(), json={}).status_code, 409)

    def test_assigned_fixture_question_returns_only_authorized_evidence_and_pin_provenance(self):
        self.publish()
        self.store.assign(
            self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
            expected_revision=0,
        )
        history_before = self.store.assignment_history(self.actors["demo-editor"], "supply-chain-impact")
        path = "/use-cases/supply-chain-impact/offline-dependencies"
        with self.fixture_client() as client:
            result = client.post(path, headers=self.headers("reviewer"), json={"supplier_id": "DEMO-SUP-001"})
            self.assertEqual(result.status_code, 200, result.text)
            body = result.json()
            self.assertEqual(body["assignment"], {
                "use_case_id": "supply-chain-impact", "revision": 1,
                "catalog_id": self.catalog_id, "catalog_version": self.version,
            })
            self.assertEqual(body["catalog"]["catalog_version"], self.version)
            self.assertEqual(body["evidence"][0]["bom_id"], "DEMO-BOM-001")
            self.assertEqual(body["source"]["snapshot"]["value"], "2026-12-01")
            self.assertNotIn("DEMO-PROG-002", result.text)
            self.assertFalse(body["catalog"]["development_draft"])
            empty = client.post(path, headers=self.headers(), json={"supplier_id": "DEMO-SUP-999"}).json()
            self.assertEqual(empty["status"], "no_matching_authorized_evidence")
            self.assertIn("not proof of no global impact", empty["answer"])
        self.assertEqual(
            self.store.assignment_history(self.actors["demo-editor"], "supply-chain-impact"), history_before,
        )

    def test_fixture_endpoint_rechecks_publication_and_both_scopes_before_reading_evidence(self):
        path = "/use-cases/supply-chain-impact/offline-dependencies"
        with self.fixture_client() as client, patch(
            "api.app.FixtureEvidence.read", side_effect=AssertionError("Evidence must not be read"),
        ):
            self.assertEqual(client.post(
                path, headers=self.headers(), json={"supplier_id": "DEMO-SUP-001"},
            ).status_code, 409)
            self.publish()
            self.store.assign(
                self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
                expected_revision=0,
            )
            for endpoint, role in (
                (path, "other"),
                ("/use-cases/not-admitted/offline-dependencies", "reviewer"),
            ):
                self.assertEqual(client.post(
                    endpoint, headers=self.headers(role), json={"supplier_id": "DEMO-SUP-001"},
                ).status_code, 403)
            self.assertEqual(self.transition("retire", "publisher").status_code, 204)
            self.assertEqual(client.post(
                path, headers=self.headers(), json={"supplier_id": "DEMO-SUP-001"},
            ).status_code, 409)

    def test_fixture_endpoint_cannot_accept_request_grants_and_requires_configured_data_policy(self):
        self.publish()
        self.store.assign(
            self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
            expected_revision=0,
        )
        path = "/use-cases/supply-chain-impact/offline-dependencies"
        self.assertEqual(self.client.post(
            path, headers=self.headers(), json={"supplier_id": "DEMO-SUP-001"},
        ).status_code, 403)
        with self.fixture_client() as client:
            for body in (
                {"supplier_id": "real-supplier"}, {"supplier_id": 1}, {},
                {"supplier_id": "DEMO-SUP-001", "program_ids": ["DEMO-PROG-002"]},
                {"supplier_id": "DEMO-SUP-001", "source_id": "other-source"},
                {"supplier_id": "DEMO-SUP-001", "catalog_version": "latest"},
                {"supplier_id": "DEMO-SUP-001", "evidence_path": "private.json"},
                {"supplier_id": "DEMO-SUP-001", "allow_draft": True},
            ):
                response = client.post(path, headers=self.headers(), json=body)
                self.assertEqual(response.status_code, 422, response.text)
        denied = CatalogAccess(frozenset(), frozenset({"quartermaster-gold"}), frozenset({"DEMO-PROG-001"}))
        with self.fixture_client(denied) as client, patch(
            "api.app.FixtureEvidence.read", side_effect=AssertionError("Evidence must not be read"),
        ):
            self.assertEqual(client.post(
                path, headers=self.headers(), json={"supplier_id": "DEMO-SUP-001"},
            ).status_code, 403)

    def test_fixture_policy_configuration_is_snapshotted_independently_of_workflow_roles(self):
        self.publish()
        self.store.assign(
            self.actors["demo-publisher"], "supply-chain-impact", self.catalog_id, self.version,
            expected_revision=0,
        )
        access = CatalogAccess(
            frozenset({"demo-catalog-readers"}), frozenset({"quartermaster-gold"}),
            frozenset({"DEMO-PROG-001"}),
        )
        policies = {"demo-reviewer": access}
        app = create_app(self.store, test_actors=self.actors, allow_test_identities=True, fixture_access=policies)
        policies["demo-reviewer"] = CatalogAccess(
            access.metadata_policy_refs, access.source_ids, frozenset({"DEMO-PROG-001", "DEMO-PROG-002"}),
        )
        policies["demo-editor"] = access
        path = "/use-cases/supply-chain-impact/offline-dependencies"
        with self.client_for(app) as client:
            response = client.post(path, headers=self.headers("reviewer"), json={"supplier_id": "DEMO-SUP-001"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertNotIn("DEMO-PROG-002", response.text)
            self.assertEqual(client.post(
                path, headers=self.headers("editor"), json={"supplier_id": "DEMO-SUP-001"},
            ).status_code, 403)
        for invalid in ({"not-configured": access}, {"demo-reviewer": {"program_ids": ["DEMO-PROG-001"]}}):
            with self.assertRaises(ValueError):
                create_app(
                    self.store, test_actors=self.actors, allow_test_identities=True, fixture_access=invalid,
                )


if __name__ == "__main__":
    unittest.main()
