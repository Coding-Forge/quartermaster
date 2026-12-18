"""Composable default-empty managed router. Never mounted by local/pilot startup.

The owning server must explicitly select this router and managed assets, provide
qualified HTTPS/same-origin transport inspection, authentication and store DI.
This module supplies neither a server nor an authentication/authority bypass.
"""

from dataclasses import dataclass
import hashlib
import re
from typing import Any, Awaitable, Callable, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import Field, TypeAdapter, ValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from managed_canonical import ManagedError, canonical, decode, require
from managed_contracts import (
    CONTRACT, MODE, CatalogRecord, CopyCatalog, Guid, Id, Kind, Page, RecordView,
    RequestStatus, RevisionSummary, SaveCatalog, Stamp, Strict, Subject, Version,
)
from managed_store import ManagedStore


PREFIX = "/ontology/v1"


class WebConfiguration(Strict):
    tenant_id: Guid
    client_id: Guid
    api_scope: str
    authority: str
    redirect_uri: str


class CatalogCapability(Strict):
    catalog_id: Id
    name: str
    can_edit: bool


class Capabilities(Strict):
    catalogs: list[CatalogCapability]
    features: list[Literal["managed-records", "catalog-drafts", "history"]]
    stamp: Stamp


class VersionItem(Strict):
    catalog_version: Version


class SchemaView(Strict):
    schema: dict[str, Any]
    schema_sha256: str


@dataclass(frozen=True)
class ManagedHttpDependencies:
    store: ManagedStore | None
    # Validate direct/protected transport, exact same-origin Host/Origin,
    # Government bearer auth/client/audience/lifetime, reject asserted identity.
    # Transport MUST deny unsupported headers/origins BEFORE authentication.
    inspect_transport: Callable[[Request], Awaitable[None]]
    authenticate: Callable[[Request], Awaitable[Subject]]
    capabilities: Callable[[Subject], Awaitable[Capabilities]]
    web_configuration: WebConfiguration
    catalog_schema_bytes: bytes
    store_factory: Callable[[Request, Subject], Awaitable[ManagedStore]] | None = None


async def managed_subject(request: Request) -> Subject:
    deps = request.scope["managed_dependencies"]
    values = request.headers.getlist("authorization")
    require(len(values) == 1 and values[0].startswith("Bearer "), "authentication-required", 401)
    require(not any(name in request.headers for name in (
        "x-demo-actor", "x-local-identity", "x-actor", "x-user-id", "x-user-oid",
        "x-roles", "x-grants", "x-ms-client-principal", "x-ms-client-principal-id",
    )), "access-denied", 403)
    result = await deps.authenticate(request)
    require(isinstance(result, Subject), "authentication-required", 401)
    return result


async def managed_store(request: Request, subject: Subject = Depends(managed_subject)) -> ManagedStore:
    """Depends override point; never constructs pilot/local/synthetic storage."""
    deps = request.scope["managed_dependencies"]
    require((deps.store is None) != (deps.store_factory is None),
            "managed-composition-incompatible", 503)
    value = (await deps.store_factory(request, subject)
             if deps.store_factory is not None else deps.store)
    require(isinstance(value, ManagedStore), "managed-store-unavailable", 503)
    return value


def _wire(request_id: str, *, data=None, error=None) -> bytes:
    result = {"mode": MODE, "contract": CONTRACT, "request_id": request_id}
    result["error" if error is not None else "data"] = error if error is not None else data
    return canonical(result)


class ManagedRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            request_id = str(uuid4())
            request.state.managed_request_id = request_id
            deps = self.managed_binding
            request.scope["managed_dependencies"] = deps
            try:
                await deps.inspect_transport(request)
                require(len(request.scope.get("query_string", b"")) <= 4096,
                        "request-invalid", 400)
                keys = [k for k, _ in request.query_params.multi_items()]
                require(len(keys) == len(set(keys)), "request-invalid", 400)
                require("content-encoding" not in request.headers, "media-type-unsupported", 415)
                raw = bytearray()
                async for chunk in request.stream():
                    require(len(raw) + len(chunk) <= 1048576, "request-too-large", 413)
                    raw.extend(chunk)
                request.state.managed_json = None
                if request.method in ("PUT", "POST"):
                    require(request.headers.get("content-type", "").split(";")[0].strip()
                            == "application/json", "media-type-unsupported", 415)
                    request.state.managed_json = decode(bytes(raw))
                else:
                    require(not raw, "request-invalid", 400)
                response = await original(request)
                require(len(response.body) <= 1048576, "response-too-large", 503)
            except (ValidationError, RequestValidationError):
                response = _failure(request_id, ManagedError("request-invalid", 422), request.method)
            except ManagedError as error:
                response = _failure(request_id, error, request.method)
            except HTTPException as error:
                response = _failure(request_id, ManagedError(
                    "resource-unavailable", error.status_code,
                ), request.method)
            except Exception:
                response = _failure(request_id, ManagedError(
                    "outcome-unknown" if request.method in ("PUT", "POST") else "store-unavailable",
                    503,
                ), request.method)
            response.headers.update({
                "Cache-Control": "no-store", "X-Ontology-Contract": CONTRACT,
                "X-Ontology-Mode": MODE, "X-Request-ID": request_id,
                "X-Content-Type-Options": "nosniff",
            })
            return response
        return handler


def _failure(request_id, error, method):
    outcome = ("unknown" if error.code == "outcome-unknown"
               else "not-applied" if method in ("PUT", "POST") else "read")
    response = Response(_wire(request_id, error={
        "code": error.code, "outcome": outcome, "issues": [], "conflict": error.conflict,
    }), status_code=error.status, media_type="application/json")
    if error.status == 401:
        response.headers["WWW-Authenticate"] = "Bearer"
    return response


def _success(request: Request, value, status=200):
    data = value.model_dump(mode="json") if isinstance(value, Strict) else value
    return Response(_wire(request.state.managed_request_id, data=data),
                    status_code=status, media_type="application/json")


def _query(request: Request, permitted: set[str]):
    require(set(request.query_params) <= permitted, "selector-invalid")


def _guid(value: str) -> str:
    return TypeAdapter(Guid).validate_python(value)


def _revision(value: str | None) -> int | None:
    if value is None:
        return None
    require(re.fullmatch(r"[1-9][0-9]{0,15}", value) is not None
            and int(value) <= 9007199254740991, "selector-invalid")
    return int(value)


def _paging(request: Request) -> dict:
    raw = request.query_params.get("limit")
    cursor = request.query_params.get("cursor")
    require(not (raw is not None and cursor is not None), "invalid-cursor", 400)
    limit = _revision(raw)
    require(limit is None or limit <= 100, "selector-invalid")
    return {"limit": limit, "cursor": cursor}


def _catalog_target(catalog_id: str, version: str) -> dict:
    return {"catalog_id": TypeAdapter(Id).validate_python(catalog_id),
            "catalog_version": TypeAdapter(Version).validate_python(version)}


def _request_uuid(request: Request) -> str:
    keys = request.headers.getlist("idempotency-key")
    require(len(keys) == 1, "idempotency-key-required", 400)
    return _guid(keys[0])


def create_managed_router(dependencies: ManagedHttpDependencies | None = None) -> APIRouter:
    """Empty without explicit server composition. No request enables this router.

    No current application includes this router; supplying collaborators here
    is explicit server composition, not a browser-selectable deployment mode.
    """
    if dependencies is None:
        return APIRouter(prefix=PREFIX)
    class BoundManagedRoute(ManagedRoute):
        managed_binding = dependencies

    router = APIRouter(prefix=PREFIX, route_class=BoundManagedRoute)
    config = dependencies.web_configuration
    require(config.authority == f"https://login.microsoftonline.us/{config.tenant_id}",
            "protected-configuration-invalid")
    require(config.api_scope.startswith("api://") and config.api_scope.endswith("/access_as_user")
            and config.redirect_uri.startswith("https://")
            and config.redirect_uri.endswith("/auth/redirect"), "protected-configuration-invalid")
    schema = decode(dependencies.catalog_schema_bytes)
    schema_hash = hashlib.sha256(dependencies.catalog_schema_bytes).hexdigest()

    @router.get("/web-config")
    async def web_config(request: Request):
        _query(request, set())
        return _success(request, config)

    @router.get("/capabilities")
    async def capabilities(request: Request, subject=Depends(managed_subject)):
        _query(request, set())
        result = await dependencies.capabilities(subject)
        return _success(request, Capabilities.model_validate(result))

    @router.get("/catalog-schema")
    async def catalog_schema(request: Request, subject=Depends(managed_subject)):
        _query(request, set())
        # Current metadata authority still gates disclosure of the schema.
        await dependencies.capabilities(subject)
        return _success(request, {"schema": schema, "schema_sha256": schema_hash})

    @router.get("/catalogs/{catalog_id}/versions")
    async def versions(catalog_id: str, request: Request, subject=Depends(managed_subject),
                       store=Depends(managed_store)):
        _query(request, {"limit", "cursor"})
        target = {"catalog_id": TypeAdapter(Id).validate_python(catalog_id)}
        result = await store.page(subject, target, operation="ontology.read-versions", **_paging(request))
        return _success(request, Page[VersionItem].model_validate(result.model_dump(mode="json")))

    @router.get("/catalogs/{catalog_id}/versions/{version}")
    async def catalog(catalog_id: str, version: str, request: Request,
                      subject=Depends(managed_subject), store=Depends(managed_store)):
        _query(request, {"revision"})
        target = _catalog_target(catalog_id, version)
        if "revision" in request.query_params:
            target["revision"] = _revision(request.query_params["revision"])
        return _success(request, CatalogRecord.model_validate(await store.read_catalog(subject, target)))

    @router.get("/catalogs/{catalog_id}/versions/{version}/records")
    async def records(catalog_id: str, version: str, request: Request,
                      subject=Depends(managed_subject), store=Depends(managed_store)):
        _query(request, {"dataset_id", "kind", "definition_id", "limit", "cursor"})
        target = _catalog_target(catalog_id, version)
        require("dataset_id" in request.query_params, "dataset-selection-required")
        target["dataset_uid"] = _guid(request.query_params["dataset_id"])
        if "kind" in request.query_params:
            target["kind"] = TypeAdapter(Kind).validate_python(request.query_params["kind"])
        if "definition_id" in request.query_params:
            target["definition_id"] = TypeAdapter(Id).validate_python(request.query_params["definition_id"])
        result = await store.page(subject, target, operation="ontology.read-records", **_paging(request))
        return _success(request, Page[RecordView].model_validate(result.model_dump(mode="json")))

    @router.get("/records/{record_uid}")
    async def record(record_uid: str, request: Request, subject=Depends(managed_subject),
                     store=Depends(managed_store)):
        _query(request, {"dataset_id", "revision"})
        require("dataset_id" in request.query_params, "dataset-selection-required")
        target = {"record_uid": _guid(record_uid),
                  "dataset_uid": _guid(request.query_params["dataset_id"])}
        if "revision" in request.query_params:
            target["revision"] = _revision(request.query_params["revision"])
        return _success(request, RecordView.model_validate(await store.read_record(subject, target)))

    @router.get("/catalogs/{catalog_id}/versions/{version}/history")
    async def catalog_history(catalog_id: str, version: str, request: Request,
                              subject=Depends(managed_subject), store=Depends(managed_store)):
        _query(request, {"limit", "cursor"})
        result = await store.page(subject, _catalog_target(catalog_id, version),
                                  operation="ontology.read-catalog-history", **_paging(request))
        return _success(request, Page[RevisionSummary].model_validate(result.model_dump(mode="json")))

    @router.get("/records/{record_uid}/history")
    async def record_history(record_uid: str, request: Request, subject=Depends(managed_subject),
                             store=Depends(managed_store)):
        _query(request, {"dataset_id", "limit", "cursor"})
        require("dataset_id" in request.query_params, "dataset-selection-required")
        target = {"record_uid": _guid(record_uid),
                  "dataset_uid": _guid(request.query_params["dataset_id"])}
        result = await store.page(subject, target, operation="ontology.read-record-history", **_paging(request))
        return _success(request, Page[RevisionSummary].model_validate(result.model_dump(mode="json")))

    @router.put("/catalogs/{catalog_id}/versions/{version}")
    async def save(catalog_id: str, version: str, request: Request,
                   subject=Depends(managed_subject), store=Depends(managed_store)):
        _query(request, set())
        _catalog_target(catalog_id, version)
        result = await store.write_catalog(
            subject, catalog_id=catalog_id, version=version, request_uuid=_request_uuid(request),
            body=SaveCatalog.model_validate(request.state.managed_json),
        )
        return _success(request, CatalogRecord.model_validate(result))

    @router.post("/catalogs/{catalog_id}/versions")
    async def copy(catalog_id: str, request: Request, subject=Depends(managed_subject),
                   store=Depends(managed_store)):
        _query(request, set())
        TypeAdapter(Id).validate_python(catalog_id)
        result = await store.write_catalog(
            subject, catalog_id=catalog_id, version=None, request_uuid=_request_uuid(request),
            body=CopyCatalog.model_validate(request.state.managed_json),
        )
        return _success(request, CatalogRecord.model_validate(result), 201)

    @router.get("/requests/{request_uuid}")
    async def status(request_uuid: str, request: Request, subject=Depends(managed_subject),
                     store=Depends(managed_store)):
        _query(request, set())
        result = await store.request_status(subject, _guid(request_uuid))
        return _success(request, RequestStatus.model_validate(result))

    return router
