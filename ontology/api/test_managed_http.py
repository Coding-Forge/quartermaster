"""Frozen managed HTTP wire, with in-process ASGI and injected collaborators.

These are router tests, NOT JWT/OBO, policy-engine, SQL isolation, authority
recovery or live-delivery qualification. Policy denials below are injected;
the real store's program/link/cursor enforcement needs its separate handoff.
Business payloads come only from the independently approved actual capture.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, create_autospec, patch
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.managed import Capabilities, ManagedHttpDependencies, WebConfiguration, create_managed_router
from managed_canonical import ManagedError
from managed_contracts import Page, RecordView, RevisionSummary, Subject
from managed_store import ManagedStore


ONTOLOGY = Path(__file__).resolve().parents[1]
PREFIX = "/ontology/v1"
HEAD = "/catalogs/quartermaster-supply-chain/versions/0.1.0"
GENERATION = "00000000-0000-4000-8000-000000000001"
TENANT = "00000000-0000-4000-8000-000000000002"
OID = "00000000-0000-4000-8000-000000000003"
OTHER_OID = "00000000-0000-4000-8000-000000000004"
DATASET = "00000000-0000-4000-8000-000000000005"
SOURCE = "00000000-0000-4000-8000-000000000006"
CONTRACT_UID = "00000000-0000-4000-8000-000000000007"
RECORD = "00000000-0000-4000-8000-000000000008"
DEFINITION = "00000000-0000-4000-8000-000000000009"
REQUEST = "00000000-0000-4000-8000-00000000000a"
CLIENT_ID = "00000000-0000-4000-8000-00000000000b"
HASH = "a" * 64
OTHER_HASH = "b" * 64
STAMP = {"store_generation": GENERATION, "checkpoint": 17}
HISTORY = {"status": "baseline-only", "gaps": ["Earlier source changes unavailable."]}


def wire(value):
    """Independent HTTP JSON encoding; never imports production canonicalizer."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def captured():
    fixture = json.loads((ONTOLOGY / "contracts/fixtures/managed-business/"
                          "actual-source-business-rows.json").read_text())
    return {
        obj["object"]: [
            {column[0]: deepcopy(fixture["typed_values"][index])
             for column, index in zip(obj["columns"], row, strict=True)}
            for row in obj["rows"]
        ]
        for obj in fixture["objects"]
    }


def capture_record(row, object_name, key_name):
    """Wire envelope around unchanged captured cells; UUIDs are transport handles."""
    value = row[key_name]
    return {
        "record_uid": RECORD, "revision": 1, "dataset_uid": DATASET,
        "contract_uid": CONTRACT_UID, "catalog_revision": 1,
        "identity": {
            "source_uid": SOURCE, "kind": "entity", "definition_uid": DEFINITION,
            "evidence_kind": None,
            "key": [{"name": key_name, "value": {"t": "string", "v": value["value"]}}],
        },
        "content_hash": HASH,
        "payload": {"source_object": "dbo." + object_name, "captured_cells": row},
        "endpoints": {}, "inputs": [], "history": deepcopy(HISTORY),
    }


def page(items):
    return {"stamp": deepcopy(STAMP), "items": items, "next_cursor": None,
            "history": deepcopy(HISTORY), "coverage": []}


class ManagedHttpTests(unittest.TestCase):
    def setUp(self):
        # TestClient's ASGI transport is in-process; any outbound socket is a bug.
        for name in ("socket.create_connection", "socket.socket.connect",
                     "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.rows = captured()
        self.document = json.loads(
            (ONTOLOGY / "contracts/fixtures/supply-chain.catalog.json").read_text())
        self.catalog = {
            "catalog_id": self.document["catalog_id"],
            "catalog_version": self.document["catalog_version"],
            "revision": 1, "state": "draft",
            "document_hash": hashlib.sha256(wire(self.document)).hexdigest(),
            "source_manifest_hash": HASH, "mapping_hash": OTHER_HASH,
            "catalog": self.document, "datasets": [], "coverage": [],
            "stamp": deepcopy(STAMP),
        }
        self.subject = Subject(tenant_id=TENANT, oid=OID, actor_ref="test-subject",
                               admission_fingerprint=HASH)
        self.inspect = AsyncMock()
        self.authenticate = AsyncMock(return_value=self.subject)
        self.capabilities = AsyncMock(return_value=Capabilities(
            catalogs=[{"catalog_id": self.catalog["catalog_id"],
                       "name": self.document["name"], "can_edit": True}],
            features=["managed-records", "catalog-drafts", "history"], stamp=STAMP,
        ))
        self.store = create_autospec(ManagedStore, instance=True, spec_set=True)
        self.store.read_catalog.return_value = deepcopy(self.catalog)
        self.store.write_catalog.return_value = deepcopy(self.catalog)
        self.record = capture_record(self.rows["qm_silver_program_demand"][0],
                                     "qm_silver_program_demand", "DemandId")
        self.store.read_record.return_value = deepcopy(self.record)
        self.store.page.return_value = Page[RecordView].model_validate(page([self.record]))
        deps = ManagedHttpDependencies(
            store=self.store, inspect_transport=self.inspect, authenticate=self.authenticate,
            capabilities=self.capabilities,
            web_configuration=WebConfiguration(
                tenant_id=TENANT, client_id=CLIENT_ID,
                api_scope=f"api://{CLIENT_ID}/access_as_user",
                authority=f"https://login.microsoftonline.us/{TENANT}",
                redirect_uri="https://managed.invalid/auth/redirect",
            ),
            catalog_schema_bytes=(ONTOLOGY / "contracts/catalog.schema.json").read_bytes(),
        )
        self.app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None,
                           redirect_slashes=False)
        self.app.include_router(create_managed_router(deps))
        self.client = TestClient(self.app, base_url="https://managed.invalid",
                                 raise_server_exceptions=False, follow_redirects=False)
        self.addCleanup(self.client.close)

    def request(self, method="GET", path=HEAD, **kwargs):
        headers = kwargs.pop("headers", {"Authorization": "Bearer synthetic-test-assertion"})
        return self.client.request(method, PREFIX + path, headers=headers, **kwargs)

    def save(self, body=None, headers=None):
        return self.request("PUT", json=body if body is not None else self.save_body(),
                            headers=headers if headers is not None else {
                                "Authorization": "Bearer synthetic-test-assertion",
                                "Idempotency-Key": REQUEST,
                            })

    def save_body(self):
        return {"expected_revision": 1, "expected_source_manifest_hash": HASH,
                "catalog": deepcopy(self.document)}

    def envelope(self, response, status):
        self.assertEqual(response.status_code, status, response.text)
        body = response.json()
        self.assertEqual(body["mode"], "source-backed-managed")
        self.assertEqual(body["contract"], "ontology-managed-records-v1")
        request_id = response.headers["x-request-id"]
        self.assertEqual(str(UUID(request_id)), request_id)
        self.assertEqual(body["request_id"], request_id)
        self.assertEqual(response.headers["x-ontology-mode"], "source-backed-managed")
        self.assertEqual(response.headers["x-ontology-contract"], "ontology-managed-records-v1")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(set(body), {"mode", "contract", "request_id",
                                     "error" if status >= 400 else "data"})
        return body

    def error(self, response, status, code, outcome="read"):
        error = self.envelope(response, status)["error"]
        self.assertEqual(error["code"], code)
        self.assertEqual(error["outcome"], outcome)
        self.assertEqual(error["issues"], [])
        return error

    def assert_no_store(self):
        for name in ("read_catalog", "read_record", "page", "write_catalog", "request_status"):
            getattr(self.store, name).assert_not_awaited()

    def test_router_is_empty_without_explicit_server_composition(self):
        self.assertEqual(create_managed_router().routes, [])

    def test_missing_authentication_cannot_disclose_any_protected_shape(self):
        for path in ("/capabilities", "/catalog-schema", HEAD,
                     HEAD + "/versions", HEAD + "/records?dataset_id=" + DATASET,
                     f"/records/{RECORD}?dataset_id={DATASET}",
                     HEAD + "/history", f"/records/{RECORD}/history?dataset_id={DATASET}",
                     "/requests/" + REQUEST):
            with self.subTest(path=path):
                # Only known managed routes are used below (not a discovery fallback).
                if path == HEAD + "/versions":
                    path = "/catalogs/quartermaster-supply-chain/versions"
                response = self.request(path=path, headers={})
                self.error(response, 401, "authentication-required")
                self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.authenticate.assert_not_awaited()
        self.assert_no_store()

    def test_asserted_identity_and_grants_never_reach_authenticator_or_store(self):
        for name in ("X-Demo-Actor", "X-Local-Identity", "X-Actor", "X-User-Id",
                     "X-User-Oid", "X-Roles", "X-Grants", "X-MS-Client-Principal",
                     "X-MS-Client-Principal-Id"):
            with self.subTest(header=name):
                self.error(self.request(headers={
                    "Authorization": "Bearer synthetic-test-assertion", name: "editor-all-programs",
                }), 403, "access-denied")
        self.authenticate.assert_not_awaited()
        self.assert_no_store()

    def test_transport_denial_precedes_authentication_and_hides_internal_detail(self):
        self.inspect.side_effect = ManagedError("access-denied", 403)
        self.error(self.request(headers={"Origin": "https://other.invalid"}), 403, "access-denied")
        self.authenticate.assert_not_awaited()
        self.assert_no_store()

    def test_duplicate_authorization_rejected_without_selecting_either_identity(self):
        self.error(self.request(headers=[
            ("Authorization", "Bearer first"), ("Authorization", "Bearer second"),
        ]), 401, "authentication-required")
        self.authenticate.assert_not_awaited()
        self.assert_no_store()

    def test_collection_forwards_exact_authenticated_subject_dataset_and_filters(self):
        response = self.request(path=HEAD + "/records", params={
            "dataset_id": DATASET, "kind": "entity", "definition_id": "program-demand", "limit": 2,
        })
        data = self.envelope(response, 200)["data"]
        self.assertEqual(data["items"], [self.record])
        self.store.page.assert_awaited_once_with(
            self.subject, {"catalog_id": "quartermaster-supply-chain",
                           "catalog_version": "0.1.0", "dataset_uid": DATASET,
                           "kind": "entity", "definition_id": "program-demand"},
            operation="ontology.read-records", limit=2, cursor=None,
        )

    def test_explicit_dataset_required_for_collection_detail_and_record_history(self):
        for path in (HEAD + "/records", f"/records/{RECORD}", f"/records/{RECORD}/history"):
            with self.subTest(path=path):
                self.error(self.request(path=path), 422, "dataset-selection-required")
        self.assert_no_store()

    def test_unknown_and_duplicate_selectors_never_fall_back_to_current_or_latest(self):
        cases = [
            (HEAD + "?revision=1&revision=2", 400, "request-invalid"),
            (HEAD + "?revision=0", 422, "selector-invalid"),
            (HEAD + "?revision=01", 422, "selector-invalid"),
            (HEAD + "?revision=9007199254740992", 422, "selector-invalid"),
            (HEAD + "?latest=true", 422, "selector-invalid"),
            (HEAD + "/records?dataset_id=" + DATASET + "&program_ids=all", 422, "selector-invalid"),
            (HEAD + "/records?dataset_id=not-a-uuid", 422, "request-invalid"),
            (HEAD + "/records?dataset_id=" + DATASET + "&kind=stock", 422, "request-invalid"),
        ]
        for path, status, code in cases:
            with self.subTest(path=path):
                self.error(self.request(path=path), status, code)
        self.assert_no_store()

    def test_exact_historical_selectors_are_not_replaced_by_head(self):
        self.envelope(self.request(path=HEAD + "?revision=3"), 200)
        self.store.read_catalog.assert_awaited_once_with(self.subject, {
            "catalog_id": "quartermaster-supply-chain", "catalog_version": "0.1.0", "revision": 3,
        })
        self.envelope(self.request(path=f"/records/{RECORD}?dataset_id={DATASET}&revision=2"), 200)
        self.store.read_record.assert_awaited_once_with(
            self.subject, {"record_uid": RECORD, "dataset_uid": DATASET, "revision": 2})

    def test_paging_preserves_opaque_cursor_and_does_not_send_an_implicit_limit(self):
        cursor = "opaque.test-cursor_-"
        self.envelope(self.request(path=HEAD + "/records", params={
            "dataset_id": DATASET, "kind": "entity", "cursor": cursor,
        }), 200)
        args = self.store.page.await_args
        self.assertEqual(args.args[0], self.subject)
        self.assertEqual(args.args[1]["dataset_uid"], DATASET)
        self.assertEqual(args.kwargs, {
            "operation": "ontology.read-records", "limit": None, "cursor": cursor,
        })

    def test_invalid_page_size_or_cursor_plus_limit_rejected_before_store(self):
        for query, status, code in (
            ("limit=0", 422, "selector-invalid"),
            ("limit=101", 422, "selector-invalid"),
            ("limit=true", 422, "selector-invalid"),
            ("limit=1&cursor=opaque", 400, "invalid-cursor"),
        ):
            with self.subTest(query=query):
                self.error(self.request(path=HEAD + "/records?dataset_id=" + DATASET + "&" + query),
                           status, code)
        self.assert_no_store()

    def test_store_cursor_denial_and_selection_stale_are_not_retried(self):
        for code, status in (("invalid-cursor", 400), ("selection-stale", 409),
                             ("access-denied", 403)):
            with self.subTest(code=code):
                self.store.page.reset_mock()
                self.store.page.side_effect = ManagedError(code, status)
                self.error(self.request(path=HEAD + "/records", params={
                    "dataset_id": DATASET, "cursor": "previous-subject-or-checkpoint",
                }), status, code)
                self.store.page.assert_awaited_once()
        self.store.read_catalog.assert_not_awaited()

    def test_editor_catalog_and_source_admission_do_not_override_injected_data_denial(self):
        # can_edit=True is metadata only. Real policy enforcement belongs to the store.
        self.envelope(self.request(path="/capabilities"), 200)
        self.store.page.side_effect = ManagedError("access-denied", 403)
        self.store.read_record.side_effect = ManagedError("access-denied", 403)
        self.store.request_status.side_effect = ManagedError("resource-unavailable", 404)
        for path in (HEAD + "/records?dataset_id=" + DATASET,
                     f"/records/{RECORD}?dataset_id={DATASET}",
                     f"/records/{RECORD}?dataset_id={DATASET}&revision=1",
                     f"/records/{RECORD}/history?dataset_id={DATASET}"):
            with self.subTest(path=path):
                error = self.error(self.request(path=path), 403, "access-denied")
                self.assertIsNone(error["conflict"])
        self.error(self.request(path="/requests/" + REQUEST), 404, "resource-unavailable")

    def test_current_subject_is_forwarded_after_session_or_policy_change(self):
        for subject in (
            self.subject,
            Subject(tenant_id=TENANT, oid=OTHER_OID, actor_ref="other-test-subject",
                    admission_fingerprint=OTHER_HASH),
            Subject(tenant_id=TENANT, oid=OID, actor_ref="test-subject",
                    admission_fingerprint=OTHER_HASH),
        ):
            with self.subTest(subject=subject.oid, fingerprint=subject.admission_fingerprint):
                self.authenticate.return_value = subject
                self.envelope(self.request(path=HEAD + "/records?dataset_id=" + DATASET), 200)
                self.assertEqual(self.store.page.await_args.args[0], subject)
        self.assertEqual(self.authenticate.await_count, 3)

    def test_scoped_actual_subset_response_does_not_expand_shared_stock_or_allocations(self):
        # Inventory 004 and PO 007 are shared by actual program 002/003 allocations.
        # The router must not enrich a store-admitted subset from global fixture rows.
        actual = self.rows["qm_silver_program_demand"]
        selected_program = actual[3]["ProgramId"]["value"]
        allowed = [r for r in actual if r["ProgramId"]["value"] == selected_program]
        forbidden = [r for r in actual if r["ProgramId"]["value"] != selected_program]
        admitted = [capture_record(r, "qm_silver_program_demand", "DemandId") for r in allowed]
        # Distinct internal handles are protocol metadata, never new source facts.
        for n, record in enumerate(admitted, 32):
            record["record_uid"] = f"00000000-0000-4000-8000-{n:012x}"
        self.store.page.return_value = Page[RecordView].model_validate(page(admitted))
        response = self.request(path=HEAD + "/records?dataset_id=" + DATASET)
        self.assertEqual(self.envelope(response, 200)["data"]["items"], admitted)
        for row in forbidden:
            self.assertNotIn(row["DemandId"]["value"], response.text)
        self.assertNotIn("qm_silver_inventory_allocation", response.text)
        self.assertNotIn("qm_silver_po_allocation", response.text)
        self.store.read_record.assert_not_awaited()

    def test_endpoint_and_evidence_target_denials_do_not_trigger_alternate_reads(self):
        # The store owns link visibility. A denied target is not a request for a
        # same-key record in another dataset or an independently readable catalog.
        for revision in ("", "&revision=1"):
            with self.subTest(revision=revision):
                self.store.read_record.reset_mock()
                self.store.read_record.side_effect = ManagedError("resource-unavailable", 404)
                self.error(self.request(path=f"/records/{RECORD}?dataset_id={DATASET}{revision}"),
                           404, "resource-unavailable")
                self.store.read_record.assert_awaited_once()
        self.store.page.assert_not_awaited()
        self.store.read_catalog.assert_not_awaited()

    def test_save_carries_idempotency_uuid_and_exact_complete_document_without_actor_fields(self):
        response = self.save()
        self.assertEqual(self.envelope(response, 200)["data"], self.catalog)
        self.assertNotEqual(response.headers["x-request-id"], REQUEST)
        args = self.store.write_catalog.await_args
        self.assertEqual(args.args, (self.subject,))
        self.assertEqual({k: v for k, v in args.kwargs.items() if k != "body"}, {
            "catalog_id": "quartermaster-supply-chain", "version": "0.1.0",
            "request_uuid": REQUEST,
        })
        self.assertEqual(args.kwargs["body"].model_dump(mode="json"), self.save_body())
        self.store.write_catalog.assert_awaited_once()

    def test_copy_carries_exact_source_revision_manifest_and_returns_201(self):
        body = {
            "source_catalog_id": "quartermaster-supply-chain", "source_version": "0.1.0",
            "expected_source_revision": 1, "expected_source_manifest_hash": HASH,
            "catalog_version": "0.2.0", "name": self.document["name"],
            "description": self.document["description"],
            "change_summary": "Copy captured-source definitions for draft review.",
        }
        result = deepcopy(self.catalog)
        result["catalog_version"] = "0.2.0"
        result["catalog"]["catalog_version"] = "0.2.0"
        self.store.write_catalog.return_value = result
        self.assertEqual(self.envelope(self.request(
            "POST", "/catalogs/quartermaster-supply-chain/versions", json=body, headers={
                "Authorization": "Bearer synthetic-test-assertion", "Idempotency-Key": REQUEST,
            }), 201)["data"], result)
        args = self.store.write_catalog.await_args
        self.assertEqual(args.args, (self.subject,))
        self.assertIsNone(args.kwargs["version"])
        self.assertEqual(args.kwargs["request_uuid"], REQUEST)
        self.assertEqual(args.kwargs["body"].model_dump(mode="json"), body)

    def test_missing_duplicate_or_malformed_idempotency_key_rejected_before_effects(self):
        for headers, status, code in (
            ({"Authorization": "Bearer synthetic"}, 400, "idempotency-key-required"),
            ({"Authorization": "Bearer synthetic", "Idempotency-Key": "not-a-uuid"},
             422, "request-invalid"),
            ([("Authorization", "Bearer synthetic"), ("Idempotency-Key", REQUEST),
              ("Idempotency-Key", REQUEST)], 400, "idempotency-key-required"),
        ):
            with self.subTest(headers=headers):
                self.error(self.save(headers=headers), status, code, "not-applied")
        self.assert_no_store()

    def test_strict_mutation_envelope_rejects_grants_coercion_and_missing_manifest(self):
        cases = [
            (self.save_body() | {"program_ids": ["all"]}, "request-invalid"),
            (self.save_body() | {"actor_oid": OID}, "request-invalid"),
            (self.save_body() | {"roles": ["editor"]}, "request-invalid"),
            (self.save_body() | {"expected_revision": True}, "request-invalid"),
            (self.save_body() | {"expected_revision": "1"}, "request-invalid"),
            # The frozen bounded JSON decoder rejects unsafe metadata integers
            # before Pydantic envelope validation, preserving its specific code.
            (self.save_body() | {"expected_revision": 9007199254740992}, "numeric-value-invalid"),
            ({k: v for k, v in self.save_body().items() if k != "expected_source_manifest_hash"},
             "request-invalid"),
        ]
        for body, code in cases:
            with self.subTest(keys=list(body), expected_code=code):
                self.error(self.save(body), 422, code, "not-applied")
        self.assert_no_store()

    def test_duplicate_json_names_and_unsupported_media_rejected_before_effects(self):
        headers = {"Authorization": "Bearer synthetic", "Idempotency-Key": REQUEST,
                   "Content-Type": "application/json"}
        self.error(self.request("PUT", content=b'{"expected_revision":1,"expected_revision":2}',
                                headers=headers), 400, "duplicate-json-name", "not-applied")
        self.error(self.request("PUT", content=wire(self.save_body()),
                                headers=headers | {"Content-Type": "text/plain"}),
                   415, "media-type-unsupported", "not-applied")
        self.assert_no_store()

    def test_conflict_returns_exact_reconciliation_fields_without_refresh_or_retry(self):
        conflict = {
            "code": "revision-conflict", "outcome": "not-applied", "request_uuid": REQUEST,
            "expected_revision": 1, "current_revision": 2,
            "expected_source_manifest_hash": HASH, "current_source_manifest_hash": OTHER_HASH,
        }
        self.store.write_catalog.side_effect = ManagedError(
            "revision-conflict", 409, conflict=conflict)
        error = self.error(self.save(), 409, "revision-conflict", "not-applied")
        self.assertEqual(error["conflict"], conflict)
        self.store.write_catalog.assert_awaited_once()
        self.store.read_catalog.assert_not_awaited()
        self.store.request_status.assert_not_awaited()

    def test_request_id_conflict_and_unknown_outcome_never_dispatch_a_second_write(self):
        for code, status, outcome in (("request-id-conflict", 409, "not-applied"),
                                      ("outcome-unknown", 503, "unknown")):
            with self.subTest(code=code):
                self.store.write_catalog.reset_mock()
                self.store.write_catalog.side_effect = ManagedError(code, status)
                self.error(self.save(), status, code, outcome)
                self.store.write_catalog.assert_awaited_once()
        self.store.read_catalog.assert_not_awaited()
        self.store.request_status.assert_not_awaited()

    def test_unexpected_dispatched_write_exception_is_redacted_and_unknown(self):
        self.store.write_catalog.side_effect = RuntimeError(
            "DO-NOT-EXPOSE endpoint credentials or target receipt")
        response = self.save()
        self.error(response, 503, "outcome-unknown", "unknown")
        self.assertNotIn("DO-NOT-EXPOSE", response.text)
        self.store.write_catalog.assert_awaited_once()

    def test_reconciliation_status_is_current_subject_scoped_and_never_mutates(self):
        for status in ("pending", "unknown", "committed", "aborted"):
            with self.subTest(status=status):
                result = {
                    "request_uuid": REQUEST, "status": status, "operation": "ontology.save-catalog",
                    "result": {"catalog_id": self.catalog["catalog_id"]} if status == "committed" else None,
                    "authority_reference": "test-outcome-reference" if status in ("committed", "aborted") else None,
                }
                self.store.request_status.return_value = result
                self.assertEqual(self.envelope(
                    self.request(path="/requests/" + REQUEST), 200)["data"], result)
                self.assertEqual(self.store.request_status.await_args.args, (self.subject, REQUEST))
        self.store.write_catalog.assert_not_awaited()
        self.store.read_catalog.assert_not_awaited()
        self.store.page.assert_not_awaited()

    def test_reconciliation_404_does_not_become_aborted_or_clear_a_fence(self):
        self.store.request_status.side_effect = ManagedError("resource-unavailable", 404)
        self.error(self.request(path="/requests/" + REQUEST), 404, "resource-unavailable")
        self.store.request_status.assert_awaited_once_with(self.subject, REQUEST)
        self.store.write_catalog.assert_not_awaited()

    def test_history_is_bounded_and_preserves_baseline_gaps_without_inventing_events(self):
        history = page([{
            "revision": 1, "recorded_at": "2026-12-18T17:20:45.071683Z",
            "content_hash": HASH, "action": "baseline-import", "actor_ref": None,
        }])
        self.store.page.return_value = Page[RevisionSummary].model_validate(history)
        self.assertEqual(self.envelope(self.request(
            path=f"/records/{RECORD}/history?dataset_id={DATASET}&limit=1"), 200)["data"], history)
        self.store.page.assert_awaited_once_with(
            self.subject, {"record_uid": RECORD, "dataset_uid": DATASET},
            operation="ontology.read-record-history", limit=1, cursor=None,
        )


if __name__ == "__main__":
    unittest.main()
