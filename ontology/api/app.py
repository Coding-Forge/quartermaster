"""Loopback-only ontology API with explicitly enabled, unauthenticated test identities."""

import ipaddress
import json
import sqlite3
from types import MappingProxyType
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.datastructures import MutableHeaders
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api.mock_planner import mock_token_count, mock_transport, QUESTION_TEMPLATE
from contracts.validate import SCHEMA, unique_json_keys, validate_catalog
from local_catalog import CatalogAccess
from local_tools import call_tool, tool_definitions
from mock_planning import MAX_QUESTION_CHARACTERS, PlanningTransportError, plan_question_with_mock_transport
from offline_demo import assigned_supplier_dependencies, FixtureEvidence, ROOT as OFFLINE_ROOT
from publication import CatalogVersionNotFound, WorkflowActor, WorkflowConflict


MODE = "local-test-identities"
MAX_REQUEST_BYTES = 1024 * 1024
CatalogId = Annotated[str, Path(pattern=SCHEMA["$defs"]["id"]["pattern"], max_length=128)]
CatalogVersion = Annotated[str, Path(pattern=SCHEMA["properties"]["catalog_version"]["pattern"])]
Action = Literal["validate", "review", "publish", "retire"]
Revision = Annotated[int, Field(strict=True, gt=0)]


class DraftBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    catalog: dict[str, Any]


class EditBody(DraftBody):
    expected_revision: Revision


class TransitionBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: Revision


class CopyCatalogBody(TransitionBody):
    source_catalog_id: str
    source_version: str
    catalog_version: str
    name: str
    description: str
    change_summary: str


class AssignmentBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: Annotated[int, Field(strict=True, ge=0)]
    catalog_id: Annotated[str, Field(pattern=SCHEMA["$defs"]["id"]["pattern"], max_length=128)]
    catalog_version: Annotated[str, Field(pattern=SCHEMA["properties"]["catalog_version"]["pattern"])]


class OfflineQuestionBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    supplier_id: Annotated[str, Field(pattern=r"^DEMO-SUP-[0-9]{3,8}$")]


class MockQuestionBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: Annotated[str, Field(min_length=1, max_length=MAX_QUESTION_CHARACTERS)]


def _reject_constant(value):
    raise ValueError("Non-finite JSON numbers are not supported.")


class LocalRequestsOnly:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_local(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Ontology-Mode"] = MODE
            await send(message)

        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send_local)

        request = Request(scope)
        try:
            loopback = request.client is not None and ipaddress.ip_address(request.client.host).is_loopback
        except ValueError:
            loopback = False
        if not loopback:
            await reject(403, "This prototype accepts loopback clients only.")
            return
        origin = request.headers.get("origin")
        if origin is not None and origin != str(request.base_url).rstrip("/"):
            await reject(403, "Cross-origin requests are not supported.")
            return
        if request.method in {"POST", "PUT", "PATCH"}:
            if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                await reject(415, "An application/json request is required.")
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_REQUEST_BYTES:
                await reject(413, "Request body exceeds the local API limit.")
                return
            if not message.get("more_body", False):
                break
        if body and request.method in {"POST", "PUT", "PATCH"}:
            try:
                # Framework decoding alone would silently overwrite duplicate keys.
                json.loads(body, object_pairs_hook=unique_json_keys, parse_constant=_reject_constant)
            except (ValueError, RecursionError):
                await reject(422, "Invalid JSON; duplicate keys and non-finite numbers are not allowed.")
                return

        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send_local)


def create_app(
    store, *, test_actors, allow_test_identities=False, fixture_access=None, allow_mock_planning=False,
):
    if allow_test_identities is not True:
        raise ValueError("Explicit local test-identity opt-in is required.")
    if type(allow_mock_planning) is not bool:
        raise ValueError("Mock planning must be explicitly enabled or disabled.")
    actors = MappingProxyType(dict(test_actors))
    if not actors or any(
        not isinstance(actor, WorkflowActor) or key != actor.principal_id
        for key, actor in actors.items()
    ):
        raise ValueError("Configure named WorkflowActor test policies before creating the API.")
    evidence_policies = MappingProxyType(dict(fixture_access or {}))
    if any(key not in actors or not isinstance(access, CatalogAccess) for key, access in evidence_policies.items()):
        raise ValueError("Fixture access must map configured test actors to immutable CatalogAccess policies.")
    evidence = FixtureEvidence(OFFLINE_ROOT / "examples/supply-chain.evidence.json") if evidence_policies else None
    app = FastAPI(
        title="Quartermaster ontology - local test prototype",
        description="Unauthenticated test identities only; not a deployable publication service.",
        docs_url=None, redoc_url=None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])
    app.add_middleware(LocalRequestsOnly)

    def test_actor(
        request: Request,
        principal_id: Annotated[str | None, Header(alias="X-Demo-Actor")] = None,
    ):
        actor = actors.get(principal_id)
        if actor is None or request.headers.get("authorization") is not None:
            raise HTTPException(401, "Select a configured local X-Demo-Actor; real tokens are not accepted.")
        return actor

    Actor = Annotated[WorkflowActor, Depends(test_actor)]

    @app.exception_handler(CatalogVersionNotFound)
    async def missing_version(request, error):
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(WorkflowConflict)
    async def conflict(request, error):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(PermissionError)
    async def denied(request, error):
        return JSONResponse({"detail": str(error)}, status_code=403)

    @app.exception_handler(ValueError)
    async def invalid_catalog(request, error):
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        return JSONResponse({"detail": [
            {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
            for item in error.errors()
        ]}, status_code=422)

    @app.exception_handler(sqlite3.Error)
    async def storage_unavailable(request, error):
        return JSONResponse({"detail": "Local catalog storage is unavailable."}, status_code=503)

    @app.exception_handler(PlanningTransportError)
    async def mock_dependency_unavailable(request, error):
        return JSONResponse({"detail": "Mock planning is unavailable; no plan was accepted or retried."}, status_code=503)

    @app.exception_handler(TimeoutError)
    async def mock_planning_timeout(request, error):
        return JSONResponse({"detail": "Mock planning timed out; no plan was accepted or retried."}, status_code=503)

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": MODE, "fabric_connected": False}

    @app.get("/identity")
    def identity(actor: Actor):
        return {
            "mode": MODE, "principal_id": actor.principal_id,
            "roles": sorted(actor.roles), "catalog_ids": sorted(actor.catalog_ids),
            "use_case_ids": sorted(actor.use_case_ids),
        }

    @app.get("/use-cases/{use_case_id}/assignment")
    def get_assignment(use_case_id: CatalogId, actor: Actor):
        return store.get_assignment(actor, use_case_id)

    @app.put("/use-cases/{use_case_id}/assignment")
    def assign(use_case_id: CatalogId, body: AssignmentBody, actor: Actor):
        revision = store.assign(
            actor, use_case_id, body.catalog_id, body.catalog_version,
            expected_revision=body.expected_revision,
        )
        return {"revision": revision}

    @app.post("/use-cases/{use_case_id}/unassign")
    def unassign(use_case_id: CatalogId, body: TransitionBody, actor: Actor):
        return {"revision": store.unassign(actor, use_case_id, expected_revision=body.expected_revision)}

    @app.get("/use-cases/{use_case_id}/history")
    def assignment_history(use_case_id: CatalogId, actor: Actor):
        return {"events": store.assignment_history(actor, use_case_id)}

    @app.get("/use-cases/{use_case_id}/published")
    def resolve_assignment(use_case_id: CatalogId, actor: Actor):
        return store.resolve_assignment(actor, use_case_id)

    @app.post("/use-cases/{use_case_id}/offline-dependencies")
    def offline_dependencies(use_case_id: CatalogId, body: OfflineQuestionBody, actor: Actor):
        access = evidence_policies.get(actor.principal_id)
        if access is None:
            raise PermissionError("No offline evidence access is configured for this test actor.")
        return assigned_supplier_dependencies(
            store, actor, evidence, access, use_case_id=use_case_id, supplier_id=body.supplier_id,
        )

    @app.get("/local-tools")
    def local_tool_definitions(actor: Actor):
        return tool_definitions()

    @app.get("/mock-planning")
    def mock_planning_settings(actor: Actor):
        return {
            "enabled": allow_mock_planning, "mode": "deterministic-mock-planning",
            "question_template": QUESTION_TEMPLATE, "max_question_characters": MAX_QUESTION_CHARACTERS,
        }

    if allow_mock_planning:
        @app.post("/use-cases/{use_case_id}/mock-planning")
        async def mock_planning(use_case_id: CatalogId, body: MockQuestionBody, actor: Actor):
            access = evidence_policies.get(actor.principal_id)
            if access is None:
                raise PermissionError("No fixture metadata access is configured for this test actor.")
            return await plan_question_with_mock_transport(
                store, actor, access, use_case_id=use_case_id, question=body.question,
                transport=mock_transport, count_tokens=mock_token_count, enabled=True,
            )

    @app.post("/use-cases/{use_case_id}/tools/{tool_name}")
    def local_tool(use_case_id: CatalogId, tool_name: str, body: dict[str, Any], actor: Actor):
        return call_tool(
            store, actor, evidence, evidence_policies.get(actor.principal_id),
            use_case_id=use_case_id, name=tool_name, arguments=body,
        )

    @app.get("/catalog-schema")
    def catalog_schema(actor: Actor):
        return SCHEMA

    @app.post("/catalogs/{catalog_id}", status_code=201)
    def copy_catalog(catalog_id: CatalogId, body: CopyCatalogBody, actor: Actor):
        revision = store.copy_catalog(
            actor, body.source_catalog_id, body.source_version, catalog_id, body.catalog_version,
            expected_revision=body.expected_revision, name=body.name,
            description=body.description, change_summary=body.change_summary,
        )
        return {"state": "draft", "revision": revision}

    @app.get("/catalogs/{catalog_id}/versions")
    def list_versions(catalog_id: CatalogId, actor: Actor):
        return {"versions": store.list_versions(actor, catalog_id)}

    @app.post("/catalogs/{catalog_id}/versions", status_code=201)
    def create_version(catalog_id: CatalogId, body: DraftBody, actor: Actor):
        validate_catalog(body.catalog)
        if body.catalog["catalog_id"] != catalog_id:
            raise ValueError("The catalog ID must match the request path.")
        revision = store.save_draft(actor, body.catalog)
        return {"state": "draft", "revision": revision}

    @app.get("/catalogs/{catalog_id}/versions/{version}")
    def get_version(catalog_id: CatalogId, version: CatalogVersion, actor: Actor):
        return store.get_version(actor, catalog_id, version)

    @app.put("/catalogs/{catalog_id}/versions/{version}")
    def edit_version(catalog_id: CatalogId, version: CatalogVersion, body: EditBody, actor: Actor):
        validate_catalog(body.catalog)
        if (body.catalog["catalog_id"], body.catalog["catalog_version"]) != (catalog_id, version):
            raise ValueError("Catalog ID and version must match the request path.")
        revision = store.save_draft(actor, body.catalog, expected_revision=body.expected_revision)
        return {"state": "draft", "revision": revision}

    @app.get("/catalogs/{catalog_id}/versions/{version}/published")
    def published(catalog_id: CatalogId, version: CatalogVersion, actor: Actor):
        return store.read_published(actor, catalog_id, version)

    @app.get("/catalogs/{catalog_id}/versions/{version}/history")
    def history(catalog_id: CatalogId, version: CatalogVersion, actor: Actor):
        return {"events": store.history(actor, catalog_id, version)}

    actions = {
        "validate": store.validate, "review": store.review,
        "publish": store.publish, "retire": store.retire,
    }

    @app.post("/catalogs/{catalog_id}/versions/{version}/{action}", status_code=204)
    def transition(
        catalog_id: CatalogId, version: CatalogVersion, action: Action,
        body: TransitionBody, actor: Actor,
    ):
        actions[action](actor, catalog_id, version, expected_revision=body.expected_revision)
        return Response(status_code=204)

    return app
