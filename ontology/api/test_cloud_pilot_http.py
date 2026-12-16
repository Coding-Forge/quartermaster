"""Network-blocked HTTP contracts through real JWT, admission and ODBC code."""

import base64
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

from test_cloud_pilot_support import (
    API, EDITOR, REVIEWER, REQUEST, SPA, TENANT, block_external_io, configuration, wire,
)
from test_cloud_pilot_store import PacketConnection, PacketCursor, version_record
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import anyio
import httpx
from api.cloud_pilot import create_app
from pilot.settings import Settings


PREFIX = "/ontology-pilot/v1"
VERSION = "/catalogs/supply-chain/versions/0.1.0"


class PilotHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        block_external_io(self)
        self.settings = Settings.model_validate(configuration())
        self.app = create_app(self.settings)
        self.app.state.identity.keys = Mock()
        self.app.state.identity.keys.get_signing_key_from_jwt.return_value = SimpleNamespace(
            key=self.key.public_key())
        self.certificate = self.enterContext(patch("pilot.identity.vault_certificate_credential"))
        self.certificate.return_value = {"private_key": "synthetic-only"}
        self.msal = self.enterContext(patch("delegated_identity.msal.ConfidentialClientApplication"))
        self.msal.return_value.acquire_token_on_behalf_of.return_value = {
            "access_token": "synthetic-obo-sql-token", "token_type": "Bearer",
        }
        self.connect = self.enterContext(patch("pilot.store.connect"))
        self.client = TestClient(self.app, base_url="https://pilot.invalid",
                                 raise_server_exceptions=False, follow_redirects=False,
                                 client=("127.0.0.1", 50000))
        self.addCleanup(self.client.close)

    def token(self, **changes):
        now = int(datetime.now(timezone.utc).timestamp())
        return jwt.encode({
            "iss": f"https://login.microsoftonline.us/{TENANT}/v2.0", "aud": API,
            "tid": TENANT, "oid": EDITOR, "azp": SPA, "ver": "2.0",
            "scp": "access_as_user", "exp": now + 300, "nbf": now - 60, "iat": now - 60,
        } | changes, self.key, algorithm="RS256", headers={"kid": "synthetic"})

    def request(self, method="GET", path="/capabilities", **kwargs):
        headers = {"Authorization": "Bearer " + self.token()} | kwargs.pop("headers", {})
        return self.client.request(method, PREFIX + path, headers=headers, **kwargs)

    def assert_envelope(self, response, status):
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-ontology-mode"], "synthetic-cloud-pilot")
        self.assertEqual(response.headers["x-ontology-contract"], "ontology-cloud-pilot-v1")
        request_id = response.headers["x-request-id"]
        self.assertEqual(str(UUID(request_id)), request_id)
        self.assertEqual(response.json()["request_id"], request_id)
        self.assertEqual(response.json()["mode"], "synthetic-cloud-pilot")
        self.assertEqual(response.json()["contract"], "ontology-cloud-pilot-v1")
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.assertNotIn("set-cookie", response.headers)
        return response.json()

    def no_delegation(self):
        self.certificate.assert_not_called()
        self.msal.assert_not_called()
        self.connect.assert_not_called()

    def rpc_response(self, packet, oid=EDITOR):
        admission = self.settings.subject(oid)
        subject = PacketCursor(payload={
            "tenant_id": TENANT, "oid": oid, "person_ref": admission.person_ref,
            "policy_digest": self.settings.admission_sha256,
            "schema_sha256": self.settings.schema_sha256,
            "validator_sha256": self.settings.validator_sha256,
            "migration_sha256": self.settings.migration_sha256,
        })
        connection = PacketConnection(subject, packet)
        self.connect.return_value = connection
        return connection

    def test_public_health_and_authenticated_schema_capabilities_never_use_sql(self):
        health = self.client.get(PREFIX + "/health")
        self.assertEqual(self.assert_envelope(health, 200)["data"], {"status": "ok"})
        capabilities = self.assert_envelope(self.request(), 200)["data"]
        self.assertEqual(capabilities["features"],
                         ["catalog-management", "assignment-management", "history"])
        schema = self.assert_envelope(self.request(path="/catalog-schema"), 200)["data"]
        self.assertEqual(hashlib.sha256(
            (__import__("test_cloud_pilot_support").ONTOLOGY /
             "contracts/catalog.schema.json").read_bytes()).hexdigest(), schema["schema_sha256"])
        self.no_delegation()

    def test_invalid_jwt_and_unadmitted_explicit_resources_fail_before_obo_sql(self):
        for path, headers, status in (
            (VERSION, {"Authorization": ""}, 401),
            (VERSION, {"Authorization": "Bearer " + self.token(aud=SPA)}, 401),
            (VERSION, {"Authorization": "Bearer " + self.token(scp="")}, 401),
            ("/catalogs/unadmitted/versions/0.1.0", {}, 403),
            ("/use-cases/unadmitted/assignment", {}, 403),
        ):
            with self.subTest(path=path, status=status):
                self.assert_envelope(self.request(path=path, headers=headers), status)
        self.no_delegation()

    def test_identity_grant_headers_wrong_origin_and_untrusted_proxy_are_rejected(self):
        for headers in (
            {"X-Demo-Actor": "synthetic-editor"},
            {"X-Grants": "publisher"}, {"X-MS-Client-Principal": "synthetic"},
            {"Origin": "https://attacker.invalid"}, {"Host": "attacker.invalid"},
            {"X-Forwarded-Proto": "https"},
        ):
            with self.subTest(headers=headers):
                self.assert_envelope(self.request(path=VERSION, headers=headers), 403)
        self.no_delegation()

    def test_strict_json_revision_schema_and_request_bounds_reject_before_sql(self):
        good = {"expected_revision": 1, "catalog": version_record()["catalog"]}
        invalid_catalog = json.loads(wire(good))
        invalid_catalog["catalog"]["entity_types"][0]["key"] = ["missing-property"]
        cases = [
            (b'{"expected_revision":1,"expected_revision":2}', "application/json", 400),
            (b'{"expected_revision":NaN}', "application/json", 400),
            (b'{"expected_revision":"\\ud800"}', "application/json", 400),
            (b"\xff", "application/json", 400),
            (wire(good | {"expected_revision": True}), "application/json", 422),
            (wire(good | {"expected_revision": "1"}), "application/json", 422),
            (wire(good | {"expected_revision": 9007199254740992}), "application/json", 422),
            (wire(good | {"actor_oid": EDITOR}), "application/json", 422),
            (wire(good | {"roles": ["publisher"]}), "application/json", 422),
            (wire(invalid_catalog), "application/json", 422),
            (b"{}", "text/plain", 415),
            (b" " * 1048577, "application/json", 413),
            (b"[" * 34 + b"0" + b"]" * 34, "application/json", 400),
        ]
        for raw, content_type, status in cases:
            with self.subTest(status=status, prefix=raw[:64]):
                response = self.request("PUT", VERSION, content=raw,
                                        headers={"Content-Type": content_type})
                self.assert_envelope(response, status)
                self.assertLessEqual(len(response.content), 8192)
        response = self.request("PUT", VERSION, content=wire(good), headers={
            "Content-Type": "application/json", "Content-Encoding": "gzip"})
        self.assert_envelope(response, 415)
        self.no_delegation()

    def test_unknown_duplicate_query_and_nonpilot_routes_never_fall_back_to_spa(self):
        for path in (VERSION + "?actor=synthetic-editor",
                     "/catalogs/supply-chain/versions?limit=1&limit=2",
                     "/catalogs/supply-chain/versions?limit=101"):
            self.assert_envelope(self.request(path=path), 400)
        for path in ("/local-tools", "/questions", "/mock-planning", "/sql", "/openapi.json"):
            self.assert_envelope(self.request(path=path), 404)
        self.no_delegation()

    def test_save_uses_exact_revision_and_sql_conflict_does_not_reload_or_retry(self):
        # Scripted packets test HTTP/RPC fidelity, not database persistence.
        original = {"expected_revision": 1, "catalog": version_record()["catalog"]}
        conflict = PacketCursor(committed=False, code="revision-conflict")
        connection = self.rpc_response(conflict)
        response = self.request("PUT", VERSION, json=original, headers={"X-Request-ID": REQUEST})
        body = self.assert_envelope(response, 409)
        self.assertEqual(body["error"]["code"], "revision-conflict")
        self.assertEqual(body["error"]["outcome"], "not-applied")
        self.assertNotIn("data", body)
        self.assertNotEqual(body["request_id"], REQUEST)
        self.assertEqual(len(connection.opened), 2)
        sql, params = conflict.executions[0]
        self.assertEqual(json.loads(params[1])["expected_revision"], 1)
        self.assertEqual(json.loads(params[1])["catalog"], original["catalog"])
        self.assertEqual(params[2], body["request_id"])
        self.connect.assert_called_once()
        self.assertTrue(connection.closed)

    def test_release_download_preserves_exact_stored_octets_and_rejects_bad_hash(self):
        raw = b'{ "synthetic": true, "label": "release" }\n'
        packet = {
            "catalog_id": "supply-chain", "catalog_version": "0.1.0",
            "bytes": base64.b64encode(raw).decode(), "release_id": REQUEST,
            "release_sha256": hashlib.sha256(raw).hexdigest(),
            "published_revision": 4, "current_revision": 5,
        }
        self.rpc_response(PacketCursor(payload=packet))
        response = self.request(path=VERSION + "/release")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.content, raw)
        self.assertEqual(response.headers["x-ontology-inspection"], "historical")
        self.assertEqual(response.headers["x-published-revision"], "4")
        self.assertEqual(response.headers["x-current-revision"], "5")
        self.assertEqual(response.headers["x-release-sha256"], hashlib.sha256(raw).hexdigest())
        self.rpc_response(PacketCursor(payload=packet | {"release_sha256": "0" * 64}))
        self.assert_envelope(self.request(path=VERSION + "/release"), 502)

    def test_copy_save_and_fresh_sql_reload_use_exact_snapshots_and_stale_save_is_not_replayed(self):
        # Four independently scripted database responses: tests the real HTTP,
        # delegation and RPC paths, NOT persistence/isolation inside Fabric.
        copied = version_record(1)
        copied["catalog_version"] = "0.2.0"
        copied["catalog"]["catalog_version"] = "0.2.0"
        copy_packet = PacketCursor(payload=copied)
        first = self.rpc_response(copy_packet)
        response = self.request("POST", "/catalogs/supply-chain/versions", json={
            "source_catalog_id": "supply-chain", "source_version": "0.1.0",
            "expected_source_revision": 1, "catalog_version": "0.2.0",
            "name": copied["catalog"]["name"], "description": copied["catalog"]["description"],
            "change_summary": "Synthetic independent test copy",
        })
        created = self.assert_envelope(response, 201)["data"]
        self.assertEqual(created["revision"], 1)
        self.assertEqual(created["state"], "draft")
        self.assertIsNone(created["validation"])
        self.assertIsNone(created["review"])
        self.assertIsNone(created["release"])
        self.assertEqual(response.headers["location"], PREFIX + "/catalogs/supply-chain/versions/0.2.0")
        saved = json.loads(wire(copied))
        saved["revision"] = 2
        saved["catalog"]["description"] = "Synthetic saved description"
        saved["document_sha256"] = hashlib.sha256(wire(saved["catalog"])).hexdigest()
        save_packet = PacketCursor(payload=saved)
        second = self.rpc_response(save_packet)
        expected = {"expected_revision": 1, "catalog": saved["catalog"]}
        save_response = self.request("PUT", "/catalogs/supply-chain/versions/0.2.0", json=expected)
        self.assertEqual(self.assert_envelope(save_response, 200)["data"], saved)
        read_packet = PacketCursor(payload=saved)
        third = self.rpc_response(read_packet)
        reload_response = self.request(path="/catalogs/supply-chain/versions/0.2.0")
        self.assertEqual(self.assert_envelope(reload_response, 200)["data"], saved)
        conflict = PacketCursor(committed=False, code="revision-conflict")
        fourth = self.rpc_response(conflict)
        stale = self.request("PUT", "/catalogs/supply-chain/versions/0.2.0", json=expected)
        self.assertEqual(self.assert_envelope(stale, 409)["error"]["code"], "revision-conflict")
        self.assertEqual(self.connect.call_count, 4)
        for connection in (first, second, third, fourth):
            self.assertTrue(connection.closed)
            self.assertEqual(len(connection.opened), 2)
        self.assertEqual(json.loads(save_packet.executions[0][1][1])["expected_revision"], 1)
        self.assertEqual(json.loads(conflict.executions[0][1][1])["expected_revision"], 1)
        self.assertEqual(len(conflict.executions), 1)
        self.assertIn(".read_version ", read_packet.executions[0][0])

    def test_capacity_limit_rejects_before_delegation_without_queuing_mutation(self):
        slots = self.app.state.sql_slots
        self.assertTrue(slots.acquire(blocking=False))
        self.assertTrue(slots.acquire(blocking=False))
        try:
            response = self.request("PUT", VERSION, json={
                "expected_revision": 1, "catalog": version_record()["catalog"]})
        finally:
            slots.release()
            slots.release()
        error = self.assert_envelope(response, 429)["error"]
        self.assertEqual(error["code"], "capacity-exceeded")
        self.assertEqual(error["outcome"], "not-applied")
        self.assertNotIn("retry-after", response.headers)
        self.no_delegation()

    def test_full_lifecycle_revision_dtos_pins_retirement_and_unassign_through_actual_adapter(self):
        # Independently scripted native-RPC packets, NOT a SQL state machine.
        draft = version_record(2)
        validated = deepcopy(draft)
        validated.update(revision=3, state="validated", validation={
            "document_sha256": draft["document_sha256"],
            "schema_sha256": self.settings.schema_sha256})
        reviewed = deepcopy(validated)
        reviewed.update(revision=4, state="reviewed", review={
            "reviewer_ref": "synthetic-reviewer", "reviewed_at": "2026-12-15T12:00:00Z",
            "document_sha256": draft["document_sha256"]})
        published = deepcopy(reviewed)
        published.update(revision=5, state="published")
        published["catalog"]["governance"].update(
            status="published", reviewed_by="synthetic-reviewer",
            reviewed_at="2026-12-15T12:00:00Z", published_at="2026-12-15T12:01:00Z")
        release_bytes = wire(published["catalog"])
        release_hash = hashlib.sha256(release_bytes).hexdigest()
        pin = {
            "catalog_id": "supply-chain", "catalog_version": "0.1.0", "release_id": REQUEST,
            "published_revision": 5, "release_sha256": release_hash}
        published.update(document_sha256=release_hash, release=pin)
        retired = deepcopy(published)
        retired.update(revision=6, state="retired")
        for action, expected_revision, record, oid in (
            ("validate", 2, validated, EDITOR),
            ("review", 3, reviewed, REVIEWER),
            ("publish", 4, published, REVIEWER),
        ):
            packet = PacketCursor(payload=record)
            connection = self.rpc_response(packet, oid)
            response = self.request("POST", VERSION + "/" + action,
                                    headers={"Authorization": "Bearer " + self.token(oid=oid)},
                                    json={"expected_revision": expected_revision})
            data = self.assert_envelope(response, 200)["data"]
            self.assertEqual(data, record)
            sql, parameters = packet.executions[0]
            self.assertIn(f".{action}_version ", sql)
            self.assertEqual(json.loads(parameters[1]), {
                "catalog_id": "supply-chain", "version": "0.1.0",
                "expected_revision": expected_revision})
            self.assertEqual(parameters[2], response.json()["request_id"])
            self.assertTrue(connection.closed)
        assigned = {"use_case_id": "dependencies", "revision": 1,
                    "target": pin, "target_state": "published"}
        self.rpc_response(PacketCursor(payload=assigned), REVIEWER)
        response = self.request("PUT", "/use-cases/dependencies/assignment",
                                headers={"Authorization": "Bearer " + self.token(oid=REVIEWER)},
                                json={"expected_revision": 0, "target": pin})
        self.assertEqual(self.assert_envelope(response, 200)["data"], assigned)
        self.rpc_response(PacketCursor(payload=retired), REVIEWER)
        response = self.request("POST", VERSION + "/retire",
                                headers={"Authorization": "Bearer " + self.token(oid=REVIEWER)},
                                json={"expected_revision": 5})
        retired_data = self.assert_envelope(response, 200)["data"]
        self.assertEqual(retired_data, retired)
        self.assertEqual(retired_data["release"], published["release"])
        self.assertEqual(retired_data["catalog"], published["catalog"])
        self.rpc_response(PacketCursor(payload={
            "catalog_id": "supply-chain", "catalog_version": "0.1.0",
            "bytes": base64.b64encode(release_bytes).decode(), "release_id": REQUEST,
            "release_sha256": release_hash, "published_revision": 5, "current_revision": 6}))
        release = self.request(path=VERSION + "/release")
        self.assertEqual(release.status_code, 200, release.text)
        self.assertEqual(release.content, release_bytes)
        self.assertEqual(release.headers["x-current-revision"], "6")
        self.rpc_response(PacketCursor(committed=False, code="target-retired"))
        failed_resolve = self.request(path="/use-cases/dependencies/resolve")
        self.assertEqual(self.assert_envelope(failed_resolve, 409)["error"]["code"], "target-retired")
        unassigned = {"use_case_id": "dependencies", "revision": 2,
                      "target": None, "target_state": None}
        self.rpc_response(PacketCursor(payload=unassigned), REVIEWER)
        response = self.request("POST", "/use-cases/dependencies/unassign",
                                headers={"Authorization": "Bearer " + self.token(oid=REVIEWER)},
                                json={"expected_revision": 1})
        self.assertEqual(self.assert_envelope(response, 200)["data"], unassigned)
        self.rpc_response(PacketCursor(committed=False, code="assignment-unassigned"))
        response = self.request(path="/use-cases/dependencies/resolve")
        self.assertEqual(self.assert_envelope(response, 409)["error"]["code"], "assignment-unassigned")
        self.assertEqual(self.connect.call_count, 9)

    def test_lifecycle_role_denials_and_native_editor_exclusion_are_not_overridden(self):
        for action, oid in (("review", EDITOR), ("publish", EDITOR), ("validate", REVIEWER)):
            response = self.request("POST", VERSION + "/" + action,
                                    headers={"Authorization": "Bearer " + self.token(oid=oid)},
                                    json={"expected_revision": 3})
            self.assertEqual(self.assert_envelope(response, 403)["error"]["code"], "access-denied")
        response = self.request("PUT", VERSION,
                                headers={"Authorization": "Bearer " + self.token(oid=REVIEWER)},
                                json={"expected_revision": 1, "catalog": version_record()["catalog"]})
        self.assert_envelope(response, 403)
        self.no_delegation()
        # A caller with the server role can still be refused by SQL's cumulative
        # editor/person check. HTTP must not override or replay this denial.
        denied = PacketCursor(committed=False, code="access-denied")
        connection = self.rpc_response(denied, REVIEWER)
        response = self.request("POST", VERSION + "/review",
                                headers={"Authorization": "Bearer " + self.token(oid=REVIEWER)},
                                json={"expected_revision": 3})
        self.assertEqual(self.assert_envelope(response, 403)["error"]["outcome"], "not-applied")
        self.assertEqual(len(connection.opened), 2)
        self.assertEqual(len(denied.executions), 1)

    def test_audit_rollback_response_and_lost_commit_response_are_not_success_or_retried(self):
        for packet, expected_code, outcome in (
            # SQL's returned full-rollback packet, e.g. audit insert/check failure.
            (PacketCursor(committed=False, code="store-unavailable"), "store-unavailable", "not-applied"),
            (PacketCursor(execute_error=ConnectionError("synthetic-audit-or-commit-detail")),
             "outcome-unknown", "unknown"),
        ):
            with self.subTest(code=expected_code):
                connection = self.rpc_response(packet)
                response = self.request("PUT", VERSION, json={
                    "expected_revision": 1, "catalog": version_record()["catalog"]})
                error = self.assert_envelope(response, 503)["error"]
                self.assertEqual((error["code"], error["outcome"]), (expected_code, outcome))
                self.assertNotIn("synthetic-audit-or-commit-detail", response.text)
                self.assertEqual(len(connection.opened), 2)
                self.assertEqual(len(packet.executions), 1)
                self.assertTrue(connection.closed)
        self.assertEqual(self.connect.call_count, 2)

    def test_stalled_body_on_public_and_mutation_routes_obeys_entry_deadline_no_sql(self):
        original_fail_after = anyio.fail_after

        class StalledBody(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b"{"
                await asyncio.Event().wait()

        async def probe(method, path):
            transport = httpx.ASGITransport(app=self.app, client=("127.0.0.1", 50000),
                                            raise_app_exceptions=False)
            async with httpx.AsyncClient(transport=transport, base_url="https://pilot.invalid") as client:
                try:
                    return await asyncio.wait_for(client.request(
                        method, PREFIX + path, content=StalledBody(),
                        headers={"Authorization": "Bearer " + self.token(),
                                 "Content-Type": "application/json"}), timeout=0.75)
                except TimeoutError:
                    self.fail("Body reception escaped the global request-entry deadline")

        for method, path in (("GET", "/health"), ("PUT", VERSION)):
            with self.subTest(method=method), patch(
                "api.cloud_pilot.anyio.fail_after",
                side_effect=lambda *a, **k: original_fail_after(0.05),
            ):
                response = asyncio.run(probe(method, path))
                error = self.assert_envelope(response, 504)["error"]
                self.assertEqual(error["code"], "deadline-exceeded")
        self.no_delegation()

    def test_expired_request_waiting_on_subject_never_dispatches_late_mutation(self):
        original_fail_after = anyio.fail_after
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        unused_save = PacketCursor(payload=version_record(2))
        connection = self.rpc_response(unused_save)
        subject = connection.packets[0]
        original_execute = subject.execute

        def delayed_subject(sql, *args):
            entered.set()
            if not release.wait(2):
                raise AssertionError("Test did not release SQL subject gate")
            return original_execute(sql, *args)

        subject.execute = delayed_subject
        original_close = connection.close

        def close():
            original_close()
            finished.set()

        connection.close = close
        try:
            with patch("api.cloud_pilot.anyio.fail_after",
                       side_effect=lambda *a, **k: original_fail_after(0.1)):
                response = self.request("PUT", VERSION, json={
                    "expected_revision": 1, "catalog": version_record()["catalog"]})
            self.assertTrue(entered.is_set(), "The request must reach the subject-binding gate")
            error = self.assert_envelope(response, 504)["error"]
            self.assertEqual(error["code"], "deadline-exceeded")
        finally:
            release.set()
        self.assertTrue(finished.wait(2), "Abandoned worker must eventually close its connection")
        self.assertEqual(unused_save.executions, [], "Timed-out request dispatched a late mutation")
        self.assertEqual(connection.opened, [subject])
        self.connect.assert_called_once()


if __name__ == "__main__":
    unittest.main()
