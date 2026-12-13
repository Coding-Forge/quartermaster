"""Prefix-wide I3 HTTP tests, using only an ephemeral in-process ASGI app."""

import asyncio
import builtins
from contextlib import ExitStack
from dataclasses import replace
import importlib
import importlib.abc
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch
from uuid import UUID, uuid4, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from api import authenticated_contract as c
from api import authenticated_http as http
from api import authenticated_boundary as b
from api.authenticated_reads import Candidate, Projection, ReadBatch
from test_authenticated_boundary import (
    Harness, isolated_io, wire, GENERATION, CORRELATION, OTHER, ASSERTION, OID, HASH,
)
from test_authenticated_reads import admit_read_history_actions, register_gap_provenance


PREFIX = "/ontology/v1"
# Independent allowlist oracle: do not derive expected routes from production ROUTES.
EXPECTED_ROUTES = {
    "/capabilities", "/catalogs", "/use-cases", "/catalog-schema",
    "/catalogs/{id}/versions", "/catalogs/{id}/versions/{v}",
    "/catalogs/{id}/versions/{v}/history", "/use-cases/{id}/assignment",
    "/use-cases/{id}/history", "/use-cases/{id}/sources/{source_id}/binding",
    "/use-cases/{id}/sources/{source_id}/binding/history", "/records/{uid}",
    "/records/{uid}/history",
}


def build_harness(h):
    """No lifespan context, sockets, Uvicorn, runtime launcher, or store."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.include_router(http.create_authenticated_router(
        enable_mock_contracts=True, dependencies=h.dependencies), prefix=PREFIX)
    facts = SimpleNamespace(inspect=lambda scope: http.TransportFacts(
        https=scope["scheme"] == "https", peer_approved=True))
    guard = http.AuthenticatedHttpGuard(app, dependencies=h.dependencies, transport=facts)
    return app, guard


class AuthenticatedHttpTests(unittest.TestCase):
    def setUp(self):
        isolated_io(self)
        self.h = Harness()
        self.ids = []

        def ids():
            value = str(uuid4())
            self.ids.append(value)
            if len(self.ids) % 2:
                self.h.http_correlation = value
            return value

        self.h.dependencies = replace(self.h.dependencies, correlation_ids=ids)

        def payload():
            value = json.loads(self.h.payloads["capabilities"].payload)
            value["correlation_id"] = self.h.http_correlation
            self.h.payloads["capabilities"] = replace(
                self.h.payloads["capabilities"], payload=wire(value))

        self.h.hooks["project:capabilities"] = payload
        self.app, self.guard = build_harness(self.h)
        self.client = TestClient(self.guard, base_url="https://i3.invalid",
                                 raise_server_exceptions=False, follow_redirects=False)
        self.addCleanup(self.client.close)

    def request(self, method="GET", path="/capabilities", headers=None, **kwargs):
        if headers is None:
            headers = {"Authorization": "Bearer "+ASSERTION}
        return self.client.request(method, PREFIX+path, headers=headers, **kwargs)

    def safe_headers(self, response):
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-ontology-contract"], "ontology-v1-proposed")
        correlation = response.headers["x-correlation-id"]
        self.assertEqual(str(UUID(correlation)), correlation)
        self.assertEqual(response.headers["content-type"], "application/json")
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.assertNotIn("set-cookie", response.headers)
        self.assertNotIn("location", response.headers)
        return correlation

    def safe_error(self, response, status, code):
        self.assertEqual(response.status_code, status, response.text)
        correlation = self.safe_headers(response)
        body = response.json()
        self.assertEqual(set(body), {
            "code", "message", "request_id", "correlation_id", "retryable",
            "outcome", "issues", "issues_truncated", "detail",
        })
        self.assertEqual(body["code"], code)
        self.assertEqual(body["message"], c.ERRORS[code][1])
        self.assertEqual(body["correlation_id"], correlation)
        self.assertEqual(str(UUID(body["request_id"])), body["request_id"])
        self.assertNotEqual(body["request_id"], correlation)
        self.assertFalse(body["retryable"])
        self.assertEqual(body["outcome"], "not-applicable")
        self.assertIsNone(body["detail"])
        self.assertLessEqual(len(response.content), 8192)
        self.assertLessEqual(len(body["message"]), 256)
        self.assertLessEqual(len(body["issues"]), 20)
        for secret in (
            ASSERTION, OID, self.h.settings.profile.host, self.h.settings.profile.database,
            self.h.settings.certificate_version, "sensitive-private-error",
            "Traceback", "ValidationError",
        ):
            self.assertNotIn(secret, response.text)
            self.assertNotIn(secret, repr(self.h.diagnostics))

    def test_default_factory_is_empty_enabled_router_exactly_thirteen_gets(self):
        self.assertEqual(http.create_authenticated_router().routes, [])
        self.assertEqual(http.create_authenticated_router(dependencies=object()).routes, [])
        router = http.create_authenticated_router(enable_mock_contracts=True, dependencies=self.h.dependencies)
        self.assertEqual(len(router.routes), 13)
        self.assertEqual({route.path for route in router.routes}, EXPECTED_ROUTES)
        self.assertTrue(all(route.methods == {"GET"} for route in router.routes))
        # FastAPI may retain an include node instead of flattening its routes.
        def leaf_routes(routes):
            for route in routes:
                included = getattr(route, "original_router", None)
                if included is None:
                    yield route
                else:
                    yield from leaf_routes(included.routes)

        mounted = list(leaf_routes(self.app.routes))
        self.assertEqual(len(mounted), 13)
        self.assertTrue(all(route.methods == {"GET"} for route in mounted))
        with self.assertRaises(c.BoundaryFailure):
            http.create_authenticated_router(enable_mock_contracts=True)
        with self.assertRaises(c.BoundaryFailure):
            http.AuthenticatedHttpGuard(self.app, dependencies=self.h.dependencies, transport=None)

    def test_all_thirteen_get_patterns_reach_admitted_snapshot_with_valid_selectors(self):
        self.h.hooks["root"] = c.BoundaryFailure("resource-unavailable")
        for template in sorted(EXPECTED_ROUTES):
            path = template.replace("{id}", "supply-chain").replace("{v}", "1.0.0")
            path = path.replace("{source_id}", "gold").replace("{uid}", OTHER)
            if template == "/records/{uid}":
                path += f"?store_generation={GENERATION}&checkpoint=10&effective_at=2026-12-01T12%3A00%3A00Z"
            self.h.calls.clear()
            with self.subTest(path=path):
                self.safe_error(self.request(path=path), 404, "resource-unavailable")
                self.assertIn("root", self.h.calls)
                self.assertEqual(self.h.calls.count("reader.open"), 1)

    def test_capabilities_success_has_exact_proposal_flags_and_fresh_server_ids(self):
        correlations = []
        for _ in range(2):
            response = self.request(headers={
                "Authorization": "Bearer "+ASSERTION, "X-Correlation-ID": "attacker-correlation",
            })
            self.assertEqual(response.status_code, 200, response.text)
            correlations.append(self.safe_headers(response))
            self.assertEqual(response.json(), {
                "contract": "ontology-v1-proposed", "mode": "authenticated-synthetic-proposal",
                "stamp": self.h.stamp.model_dump(), "correlation_id": correlations[-1],
                "catalog_schema_versions": ["1.0.0"], "registered_tools": [],
            })
            self.assertNotIn("attacker-correlation", response.text)
        self.assertNotEqual(*correlations)
        self.assertEqual(len(self.h.obo_managers), 2)

    def assert_exact_page(self, path, items, *, inspection_only, completeness, gaps):
        response = self.request(path=path)
        self.assertEqual(response.status_code, 200, response.text)
        correlation = self.safe_headers(response)
        self.assertEqual(response.json(), {
            "items": items, "next_cursor": None, "stamp": self.h.stamp.model_dump(),
            "inspection_only": inspection_only, "correlation_id": correlation,
            "history_completeness": completeness, "gaps": gaps,
        })
        self.assertEqual(self.h.calls.count("reader.open"), 1)
        self.assertIn("audit.success", self.h.calls)
        self.assertTrue(all(manager.closed == 1 for manager in
                            self.h.obo_managers+self.h.read_managers))

    def test_use_case_listing_success_is_exact_sorted_current_admitted_page(self):
        h = self.h
        admit_read_history_actions(h)
        # Refresh the guard to use the explicitly action-admitting bundle.
        _, self.guard = build_harness(h)
        self.client = TestClient(self.guard, base_url="https://i3.invalid",
                                 raise_server_exceptions=False)
        self.addCleanup(self.client.close)
        items = []
        candidates = []
        for use_case_id in ("impact", "logistics"):
            uid = str(uuid5(UUID(OTHER), use_case_id))
            h.descriptors[use_case_id] = h.descriptor(
                use_case_id, kind="use-case", resource_uid=uid, use_case_id=use_case_id,
                requires_history=True)
            item = {"use_case_id": use_case_id, "name": "Synthetic "+use_case_id,
                    "actions": ["read", "history"]}
            items.append(item)
            candidates.append(Candidate(use_case_id, (use_case_id,)))
            h.payloads[use_case_id] = Projection(wire(item))
        h.batch = ReadBatch(tuple(candidates), True, "complete", ())
        self.assert_exact_page("/use-cases", items, inspection_only=False,
                               completeness="complete", gaps=[])
        self.assertEqual(h.projected, ["impact", "logistics"])

    def test_version_listing_success_uses_version_string_uid_order_not_semver_latest(self):
        h = self.h
        items, candidates, statuses = [], [], []
        for version, revision, state in (("1.10.0", 8, "draft"), ("1.2.0", 5, "reviewed")):
            uid = str(uuid5(UUID(OTHER), version))
            ref = "version-"+version.replace(".", "-")
            h.descriptors[ref] = h.descriptor(
                ref, kind="catalog", resource_uid=uid, catalog_id="supply-chain",
                catalog_version=version)
            item = {
                "catalog_id": "supply-chain", "catalog_version": version, "revision": revision,
                "content_revision": None, "state": state, "current_state": state, "release": None,
            }
            items.append(item)
            candidates.append(Candidate(ref, (version, uid), version_uid=uid))
            statuses.append(b.CurrentObjectStatus(
                kind="catalog-version", resource_uid=uid, source_uid=None, state=state,
                revision=revision))
            h.payloads[ref] = Projection(wire(item))
        h.set_status(statuses)
        h.batch = ReadBatch(tuple(candidates), True, "complete", ())
        self.assert_exact_page("/catalogs/supply-chain/versions", items,
                               inspection_only=False, completeness="complete", gaps=[])
        self.assertEqual([item["catalog_version"] for item in items], ["1.10.0", "1.2.0"])

    def configure_history_page(self, *, binding=False):
        h = self.h
        items, candidates = [], []
        for seq, action, revision in ((10, "baseline-import", 3), (25, "change-binding" if binding else "save-draft", 4)):
            uid = str(uuid5(UUID(OTHER), ("binding" if binding else "catalog")+str(seq)))
            ref = "event-"+str(seq)
            h.descriptors[ref] = h.descriptor(
                ref, kind="event", resource_uid=uid, requires_history=True,
                catalog_id=None if binding else "supply-chain",
                catalog_version=None if binding else "1.0.0",
                use_case_id="impact" if binding else None, source_id="gold" if binding else None)
            event = {
                "change_ref": uid, "change_seq": seq,
                "recorded_at": "2026-12-01T11:00:00Z" if seq == 10 else "2026-12-01T11:30:00Z",
                "action": action, "revision": revision, "content_revision": None,
                "actor_ref": None, "origin": "mock-import", "prior_target": None, "new_target": None,
                "inspection_only": True, "availability": "available",
                "history_completeness": "baseline-only",
            }
            items.append(event)
            candidates.append(Candidate(ref, (seq, uid)))
            h.payloads[ref] = Projection(wire(event), change_fact=wire(event))
        gap = c.HistoryGap(code="legacy-events-not-exposed", from_revision=None, to_revision=None)
        h.batch = ReadBatch(tuple(candidates), True, "baseline-only", (gap,))
        path = ("/use-cases/impact/sources/gold/binding/history" if binding
                else "/catalogs/supply-chain/versions/1.0.0/history")
        intent = c.ReadIntent(
            operation=c.Operation.BINDING_HISTORY if binding else c.Operation.CATALOG_HISTORY,
            canonical_route=PREFIX+path, resource_id="impact" if binding else "supply-chain",
            version=None if binding else "1.0.0", source_id="gold" if binding else None,
            query=c.Query())
        descriptor = h.descriptor(
            "public-import-coverage", kind="source" if binding else "catalog", resource_uid=OTHER,
            use_case_id="impact" if binding else None, source_id="gold" if binding else None,
            source_uid=OTHER if binding else None, catalog_id=None if binding else "supply-chain",
            catalog_version=None if binding else "1.0.0", requires_history=True)
        register_gap_provenance(h, intent, descriptor)
        return items, [gap.model_dump()]

    def test_catalog_history_success_preserves_order_import_facts_and_truthful_gaps(self):
        items, gaps = self.configure_history_page()
        self.assert_exact_page("/catalogs/supply-chain/versions/1.0.0/history", items,
                               inspection_only=True, completeness="baseline-only", gaps=gaps)
        self.assertEqual(self.h.projected, ["event-10", "event-25"])

    def test_binding_history_success_preserves_order_inspection_and_legacy_gap_not_execution(self):
        items, gaps = self.configure_history_page(binding=True)
        self.assert_exact_page("/use-cases/impact/sources/gold/binding/history", items,
                               inspection_only=True, completeness="baseline-only", gaps=gaps)
        self.assertEqual(self.h.projected, ["event-10", "event-25"])

    def test_prefix_wide_unknown_paths_are_safe_404_and_never_redirect_or_read(self):
        for path in (
            "", "/", "/unknown-sensitive-private-error", "/identity", "/openapi.json", "/docs",
            "/catalogs/supply-chain/versions/1.0.0/published",
            "/use-cases/impact/sources/gold/binding/candidates",
            "/operation-receipts/"+OTHER, "/tools", "/planning", "/query", "/execute",
            "/context", "/admin", "/import", "/recovery", "/capabilities/",
        ):
            self.h.calls.clear()
            with self.subTest(path=path):
                self.safe_error(self.request(path=path), 404, "operation-unavailable")
                self.assertEqual(self.h.calls, [])

    def test_non_get_head_and_preflight_are_405_only_get_allowed_no_cors(self):
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"):
            with self.subTest(method=method):
                response = self.request(method=method)
                self.assertEqual(response.status_code, 405)
                self.safe_headers(response)
                self.assertEqual(response.headers["allow"], "GET")
                if method != "HEAD":
                    self.safe_error(response, 405, "operation-unavailable")
                self.assertEqual(self.h.calls, [])

    def test_missing_multiple_malformed_and_mock_assertions_never_reach_policy(self):
        for headers in (
            {}, {"Authorization": "Basic "+ASSERTION},
            {"Authorization": "Bearer"}, {"Authorization": "Bearer  "+ASSERTION},
            {"Authorization": "bearer "+ASSERTION},
            [("Authorization", "Bearer "+ASSERTION), ("Authorization", "Bearer "+ASSERTION)],
        ):
            with self.subTest(headers=headers):
                self.safe_error(self.request(headers=headers), 401, "authentication-required")
                self.assertEqual(self.h.calls, [])
        for header in (
            "X-Demo-Actor", "X-Mock-User", "X-Identity-Oid", "X-Grant-Program", "X-Program-Scope",
            "X-Roles", "X-Actor", "X-MS-CLIENT-PRINCIPAL", "X-Forwarded-Host", "Forwarded", "Cookie",
        ):
            with self.subTest(header=header):
                response = self.request(headers={"Authorization": "Bearer "+ASSERTION, header: "synthetic"})
                self.safe_error(response, 400, "request-invalid")
                self.assertEqual(self.h.calls, [])

    def test_https_host_origin_and_trusted_transport_facts_cannot_be_spoofed(self):
        for header, value in (("Host", "evil.invalid"), ("Origin", "https://evil.invalid"),
                              ("Origin", "null")):
            with self.subTest(header=header, value=value):
                self.safe_error(self.request(headers={
                    "Authorization": "Bearer "+ASSERTION, header: value,
                }), 403, "origin-denied")
                self.assertEqual(self.h.calls, [])
        client = TestClient(self.guard, base_url="http://i3.invalid", raise_server_exceptions=False)
        self.addCleanup(client.close)
        response = client.get(PREFIX+"/capabilities", headers={"Authorization": "Bearer "+ASSERTION})
        self.safe_error(response, 403, "origin-denied")
        response = self.request(headers={
            "Authorization": "Bearer "+ASSERTION, "Origin": "https://i3.invalid",
        })
        self.assertEqual(response.status_code, 200, response.text)

    def test_unknown_duplicate_paired_and_mixed_selectors_rejected_before_verifier(self):
        invalid = (
            ("/capabilities", "access_token="+ASSERTION),
            ("/capabilities", "tenant_id="+OTHER),
            ("/capabilities", "schema_version=1.0.0"),
            ("/catalogs", "limit=1&limit=2"), ("/catalogs", "checkpoint=10"),
            ("/catalogs", "store_generation="+GENERATION),
            ("/catalogs", "cursor=x&limit=1"), ("/catalogs", "cursor=x&checkpoint=10"),
            ("/catalogs", "cursor="), ("/catalogs", "offset=0"),
            ("/catalogs", "limit=01"), ("/catalogs", "limit=%2B1"), ("/catalogs", "limit=-1"),
            ("/catalogs", "limit=1.0"), ("/catalogs", "limit=true"), ("/catalogs", "limit=0"),
            ("/catalogs", "limit=101"), ("/catalogs", "limit=%201"),
            ("/catalogs", f"store_generation={GENERATION}&checkpoint=9007199254740992"),
            ("/catalogs", f"store_generation={GENERATION}&checkpoint=00"),
            ("/records/"+OTHER, ""), ("/records/"+OTHER, f"store_generation={GENERATION}&checkpoint=1"),
            ("/records/"+OTHER, f"store_generation={GENERATION}&checkpoint=1&effective_at=2026-12-01T12:00:00Z&dataset_uid={OTHER}"),
            ("/catalog-schema", "store_generation="+GENERATION+"&checkpoint=1"),
        )
        for path, query in invalid:
            self.h.calls.clear()
            with self.subTest(path=path, query=query):
                self.safe_error(self.request(path=path+"?"+query), 422, "selector-invalid")
                self.assertEqual(self.h.calls, [])

    def test_canonical_integer_limits_defaults_and_record_dataset_pair_arrive_typed(self):
        self.h.hooks["root"] = c.BoundaryFailure("resource-unavailable")
        seen = []
        original_open = self.h.open

        def capture(*args):
            seen.append(args[-2])
            return original_open(*args)

        self.h.dependencies = replace(self.h.dependencies, reader=SimpleNamespace(open=capture))
        _, guard = build_harness(self.h)
        client = TestClient(guard, base_url="https://i3.invalid", raise_server_exceptions=False)
        self.addCleanup(client.close)
        cases = (
            ("/catalogs", 50, None),
            ("/catalogs?limit=1", 1, None),
            ("/catalogs?limit=100", 100, None),
            (f"/catalogs?store_generation={GENERATION}&checkpoint=9007199254740991", 50, 9007199254740991),
            (f"/records/{OTHER}?store_generation={GENERATION}&checkpoint=0&effective_at=2026-12-01T12:00:00Z&dataset_uid={OTHER}&dataset_manifest_hash={HASH}", 50, 0),
        )
        for path, limit, checkpoint in cases:
            response = client.get(PREFIX+path, headers={"Authorization": "Bearer "+ASSERTION})
            self.safe_error(response, 404, "resource-unavailable")
            self.assertEqual(seen[-1].limit, limit)
            self.assertIs(type(seen[-1].limit), int)
            self.assertEqual(seen[-1].query.checkpoint, checkpoint)
            if checkpoint is not None:
                self.assertIs(type(seen[-1].query.checkpoint), int)

    def test_version_storage_bound_and_ambiguous_path_never_repair_or_use_latest(self):
        self.h.hooks["root"] = c.BoundaryFailure("resource-unavailable")
        valid = "1"*124+".0.0"
        self.safe_error(self.request(path="/catalogs/a/versions/"+valid), 404, "resource-unavailable")
        self.h.calls.clear()
        self.safe_error(self.request(path="/catalogs/a/versions/"+"1"*125+".0.0"),
                        422, "storage-format-unsupported")
        self.assertEqual(self.h.calls, [])
        for path in ("/catalogs/A/versions/1.0.0", "/catalogs/a/versions/01.0.0",
                     "/catalogs/a/versions/latest", "/records/"+OTHER.upper()):
            with self.subTest(path=path):
                self.safe_error(self.request(path=path), 422, "selector-invalid")
                self.assertEqual(self.h.calls, [])
        for path in ("/catalogs//versions", "/catalogs/%61/versions",
                     "/catalogs/a%2Fb/versions", "/catalogs/a\\b/versions"):
            with self.subTest(path=path):
                self.safe_error(self.request(path=path), 400, "request-invalid")
                self.assertEqual(self.h.calls, [])

    def test_version129_error_has_exact_closed_range_issue_without_submitted_value_or_private_name(self):
        overlong = "1"*125+".0.0"
        response = self.request(path="/catalogs/a/versions/"+overlong)
        self.safe_error(response, 422, "storage-format-unsupported")
        self.assertEqual(response.json()["issues"], [
            {"path": ["catalog_version"], "code": "range"},
        ])
        self.assertFalse(response.json()["issues_truncated"])
        self.assertNotIn(overlong, response.text)
        self.assertEqual(self.h.calls, [])
        private_name = "private-selector-"+ASSERTION
        response = self.request(path="/catalogs?"+private_name+"=private-value-"+ASSERTION)
        self.safe_error(response, 422, "selector-invalid")
        self.assertNotIn(private_name, response.text)
        self.assertNotIn("private-value-"+ASSERTION, response.text)
        for issue in response.json()["issues"]:
            self.assertTrue(all(isinstance(part, int) or part in {"$unknown", "catalog_version"}
                                for part in issue["path"]))
        self.assertEqual(self.h.calls, [])

    def test_get_body_media_encoding_and_request_size_fail_before_identity(self):
        for kwargs, status, code in (
            ({"content": b'{"a":1}'}, 400, "request-invalid"),
            ({"content": b"{"}, 400, "request-invalid"),
            ({"content": b"x"*(1024*1024+1)}, 413, "request-too-large"),
            ({"headers": {"Authorization": "Bearer "+ASSERTION, "Content-Type": "text/plain"}}, 415, "media-type-unsupported"),
            ({"headers": {"Authorization": "Bearer "+ASSERTION, "Content-Encoding": "gzip"}}, 415, "media-type-unsupported"),
        ):
            with self.subTest(status=status, code=code):
                self.safe_error(self.request(**kwargs), status, code)
                self.assertEqual(self.h.calls, [])

    def test_fixed_collaborator_errors_and_unexpected_failures_do_not_leak_or_fallback(self):
        cases = (
            ("verify", "authentication-required", 401),
            ("admit:operation", "scope-denied", 403),
            ("authority", "authority-fenced", 503),
            ("audit.attempt", "audit-unavailable", 503),
            ("obo.enter", "delegation-denied", 403),
            ("obo.enter", "delegation-unavailable", 503),
            ("root", "history-unavailable", 410),
            ("project:capabilities", "integrity-mismatch", 502),
            ("reader.close", "internal-error", 500),
        )
        for stage, code, status in cases:
            self.h.hooks[stage] = c.BoundaryFailure(code)
            try:
                with self.subTest(stage=stage):
                    self.safe_error(self.request(), status, code)
            finally:
                del self.h.hooks[stage]
        self.h.hooks["project:capabilities"] = RuntimeError(
            "sensitive-private-error "+ASSERTION+" "+OID)
        self.safe_error(self.request(), 502, "integrity-mismatch")
        self.h.hooks["reader.close"] = RuntimeError("sensitive-private-error "+ASSERTION)
        # Clear the earlier failure so the cleanup failure is the only fault.
        del self.h.hooks["project:capabilities"]
        self.safe_error(self.request(), 500, "internal-error")

    def test_first_or_second_uuid_source_raise_or_invalid_value_still_has_safe_500_envelope(self):
        for failure_at in (1, 2):
            for failure in ("raise", "invalid"):
                calls = []

                def ids():
                    calls.append(None)
                    if len(calls) == failure_at:
                        if failure == "raise":
                            raise RuntimeError("sensitive-private-error "+ASSERTION)
                        return "sensitive-private-error"
                    return str(uuid4())

                deps = replace(self.h.dependencies, correlation_ids=ids)
                guard = http.AuthenticatedHttpGuard(
                    self.app, dependencies=deps,
                    transport=SimpleNamespace(inspect=lambda scope: http.TransportFacts(True, True)))
                client = TestClient(guard, base_url="https://i3.invalid",
                                    raise_server_exceptions=False)
                self.addCleanup(client.close)
                with self.subTest(failure_at=failure_at, failure=failure):
                    response = client.get(PREFIX+"/capabilities",
                                          headers={"Authorization": "Bearer "+ASSERTION})
                    self.safe_error(response, 500, "internal-error")
                    self.assertEqual(self.h.calls, [])

    def test_default_construction_and_imports_never_initialize_store_or_runtime_mount(self):
        names = (
            "api.authenticated_contract", "api.authenticated_boundary",
            "api.authenticated_reads", "api.authenticated_http",
        )
        forbidden = (
            "azure", "msal", "pyodbc", "pymssql", "sqlite3", "sql_repository", "sql_migrations",
            "publication", "adapters.delegated_sql", "planning_sdk", "uvicorn",
            "api.app", "local_api", "foundry",
        )
        original_import = builtins.__import__
        api_package = importlib.import_module("api")
        missing = object()
        saved = {name: sys.modules.get(name, missing) for name in names}
        cached_modules = set(sys.modules)
        attributes = {name: getattr(api_package, name.rsplit(".", 1)[1], missing) for name in names}
        attempts = []

        def reject_forbidden(name):
            attempts.append(name)
            if any(name == prefix or name.startswith(prefix+".") for prefix in forbidden):
                raise AssertionError("Forbidden import: "+name)

        def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
            reject_forbidden(name)
            return original_import(name, globals, locals, fromlist, level)

        class NoForbiddenFinder(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                reject_forbidden(fullname)
                return None

        def guarded_open(original):
            def open_read_only(file, mode="r", *args, **kwargs):
                if any(flag in mode for flag in "wax+"):
                    raise AssertionError("Import-time filesystem write")
                return original(file, mode, *args, **kwargs)
            return open_read_only

        # Restore both the module cache and the parent package's module attrs;
        # otherwise later tests could mix old and freshly imported model types.
        try:
            with patch.dict(sys.modules), ExitStack() as guards:
                for name in names:
                    sys.modules.pop(name, None)
                    attr = name.rsplit(".", 1)[1]
                    if hasattr(api_package, attr):
                        delattr(api_package, attr)
                guards.enter_context(patch.object(sys, "dont_write_bytecode", True))
                guards.enter_context(patch.object(sys, "meta_path", [NoForbiddenFinder(), *sys.meta_path]))
                guards.enter_context(patch("builtins.__import__", side_effect=guarded_import))
                guards.enter_context(patch("builtins.open", side_effect=guarded_open(builtins.open)))
                guards.enter_context(patch("io.open", side_effect=guarded_open(io.open)))
                guards.enter_context(patch("socket.getaddrinfo", side_effect=AssertionError("No discovery")))
                # Disable framework plugin discovery, not ontology behavior.
                # All ontology environment access still hits the guards below.
                guards.enter_context(patch("pydantic.plugin._loader.get_plugins", return_value=()))
                guards.enter_context(patch("os.getenv", side_effect=AssertionError("No environment discovery")))
                guards.enter_context(patch.object(type(os.environ), "__getitem__",
                                                 side_effect=AssertionError("No environment loading")))
                with patch.object(FastAPI, "__init__", side_effect=AssertionError("No import-time app")), \
                     patch.object(http.APIRouter, "__init__", side_effect=AssertionError("No import-time router")):
                    fresh = {name: importlib.import_module(name) for name in names}
                for name, module in fresh.items():
                    self.assertIsNot(module, saved[name])
                    self.assertFalse(hasattr(module, "app"))
                    self.assertFalse(hasattr(module, "router"))
                self.assertEqual(fresh["api.authenticated_http"].create_authenticated_router().routes, [])
                self.assertTrue(set(names) <= set(attempts))
                self.assertFalse(any(
                    module == prefix or module.startswith(prefix+".")
                    for module in set(sys.modules)-cached_modules
                    for prefix in forbidden
                ))
        finally:
            for name, value in attributes.items():
                attr = name.rsplit(".", 1)[1]
                if value is missing:
                    if hasattr(api_package, attr):
                        delattr(api_package, attr)
                else:
                    setattr(api_package, attr, value)
        for name, module in saved.items():
            self.assertIs(sys.modules.get(name, missing), module)
        for name, value in attributes.items():
            self.assertIs(getattr(api_package, name.rsplit(".", 1)[1], missing), value)
        # Inspect entrypoint imports syntactically; never start either launcher.
        import ast
        for relative in ("api/app.py", "local_api.py"):
            tree = ast.parse((Path(__file__).resolve().parents[1] / relative).read_text())
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imported.append(node.module or "")
            self.assertFalse(any("authenticated_" in name for name in imported), imported)


class AuthenticatedOuterGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        isolated_io(self)
        self.h = Harness()

    async def invoke(self, inner, *, transport=None, body=b"", disconnect=False):
        guard = http.AuthenticatedHttpGuard(
            inner, dependencies=self.h.dependencies,
            transport=transport or SimpleNamespace(inspect=lambda scope: http.TransportFacts(True, True)))
        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": PREFIX+"/capabilities",
            "raw_path": (PREFIX+"/capabilities").encode(), "query_string": b"",
            "root_path": "", "headers": [
                (b"host", b"i3.invalid"), (b"authorization", ("Bearer "+ASSERTION).encode()),
            ], "client": ("127.0.0.1", 1), "server": ("i3.invalid", 443),
        }
        messages = []

        async def receive():
            if disconnect:
                return {"type": "http.disconnect"}
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            messages.append(message)

        await guard(scope, receive, send)
        self.assertEqual(len(messages), 2)
        self.assertNotIn("ontology.boundary.assertion", scope)
        headers = dict(messages[0]["headers"])
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertEqual(headers[b"x-ontology-contract"], b"ontology-v1-proposed")
        return messages[0]["status"], json.loads(messages[1]["body"]), headers

    async def test_unmatched_framework_validation_and_raw_exception_responses_are_safe(self):
        for status, code in ((404, "operation-unavailable"), (405, "operation-unavailable"),
                             (422, "selector-invalid"), (500, "internal-error")):
            async def inner(scope, receive, send):
                await send({"type": "http.response.start", "status": status, "headers": [
                    (b"set-cookie", b"secret=1"), (b"location", b"https://evil.invalid"),
                    (b"access-control-allow-origin", b"*")]})
                await send({"type": "http.response.body", "body": b'{"detail":"sensitive-private-error"}'})
            with self.subTest(status=status):
                actual, error, headers = await self.invoke(inner)
                self.assertEqual(actual, status)
                self.assertEqual(error["code"], code)
                self.assertIsNone(error["detail"])
                self.assertNotIn("sensitive-private-error", repr(error))
                self.assertNotIn(b"set-cookie", headers)
                self.assertNotIn(b"location", headers)
                self.assertNotIn(b"access-control-allow-origin", headers)
                if status == 405:
                    self.assertEqual(headers[b"allow"], b"GET")

        async def crashing(scope, receive, send):
            raise RuntimeError("sensitive-private-error "+ASSERTION)

        status, error, _ = await self.invoke(crashing)
        self.assertEqual((status, error["code"]), (500, "internal-error"))
        self.assertNotIn(ASSERTION, repr(error))

    async def test_buffered_response_overflow_never_streams_partial_success(self):
        async def inner(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"x"*1024, "more_body": True})
            await send({"type": "http.response.body", "body": b"x"*(1024*1024), "more_body": False})

        status, error, _ = await self.invoke(inner)
        self.assertEqual((status, error["code"]), (503, "capacity-unavailable"))

    async def test_unapproved_transport_or_disconnect_never_invokes_inner_handler(self):
        async def inner(scope, receive, send):
            self.fail("A failed outer guard must not dispatch")

        status, error, _ = await self.invoke(
            inner, transport=SimpleNamespace(inspect=lambda scope: http.TransportFacts(True, False)))
        self.assertEqual((status, error["code"]), (403, "origin-denied"))
        status, error, _ = await self.invoke(inner, disconnect=True)
        self.assertEqual((status, error["code"]), (504, "deadline-exceeded"))
