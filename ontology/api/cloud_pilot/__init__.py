"""Separate Government-authenticated pilot ASGI factory."""

import base64
import hashlib
import ipaddress
import re
import threading
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.parse import unquote_to_bytes
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import anyio
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter, ValidationError
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, Response

from pilot.contracts import (
    Assign, CopyDraft, Guid, Id, PilotError, Revision, SCHEMA, SCHEMA_HASH,
    SaveDraft, Transition, Unassign, Version, decode_json, json_bytes,
)
from pilot.identity import Identity
from pilot.settings import Settings
from pilot.store import Store

PREFIX = "/ontology-pilot/v1"
MODE = "synthetic-cloud-pilot"
CONTRACT = "ontology-cloud-pilot-v1"
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
    "connect-src 'self' https://login.microsoftonline.us; "
    "frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; "
    "font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'"
)


def envelope(request, data=None, error=None):
    value = {"mode": MODE, "contract": CONTRACT, "request_id": request.state.request_id}
    value["error" if error else "data"] = error if error else data
    return value


def failure(request, error):
    outcome = error.outcome
    if outcome == "not-applicable" and request.method in ("POST", "PUT"):
        outcome = "not-applied"
    response = Response(json_bytes(envelope(request, error={
        "code": error.code, "message": error.code.replace("-", " ").capitalize() + ".",
        "outcome": outcome, "issues": [],
    })), status_code=error.status, media_type="application/json")
    if error.status == 401:
        response.headers["WWW-Authenticate"] = "Bearer"
    return response


async def authenticated(request: Request):
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        raise PilotError(401, "authentication-required")
    return await anyio.to_thread.run_sync(
        request.app.state.identity.authenticate, values[0], abandon_on_cancel=True,
    )


def get_store(request: Request):
    """Explicit override point for independent tests; production always constructs Store."""
    return request.app.state.store


def allowed(admission, catalog_id=None, role=None, use_case_id=None):
    if catalog_id is not None:
        roles = admission.catalogs.get(catalog_id, [])
        if not roles or (role is not None and role not in roles):
            raise PilotError(403, "access-denied")
    if use_case_id is not None and use_case_id not in admission.use_case_ids:
        raise PilotError(403, "access-denied")


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if settings is None or not settings.enabled:
        raise ValueError("pilot-disabled")
    # Snapshot through JSON to detach all nested mutable input containers.
    settings = Settings.model_validate_json(settings.model_dump_json())
    app.state.settings = settings
    app.state.identity = Identity(settings)
    app.state.store = Store(settings, app.state.identity)
    app.state.sql_slots = threading.BoundedSemaphore(2)
    assets = Path(__file__).resolve().parents[2] / "web/dist-pilot"

    @app.middleware("http")
    async def transport(request: Request, call_next):
        deadline = time.monotonic() + 60
        request.state.request_id = str(uuid4())
        request.state.mutation_sent = False
        request.state.cancelled = False
        request.state.effect_guard = threading.Lock()
        request.state.deadline = deadline
        try:
            # One budget starts at entry; slow uploads do not receive a fresh
            # processing budget. The SQL worker uses this same absolute deadline.
            with anyio.fail_after(max(0, deadline - time.monotonic())):
                peer = request.client.host if request.client else ""
                try:
                    address = ipaddress.ip_address(peer)
                except ValueError:
                    raise PilotError(403, "origin-denied") from None
                direct_trusted = any(address in ipaddress.ip_network(cidr) for cidr in settings.trusted_proxy_cidrs)
                scheme = request.url.scheme
                if direct_trusted:
                    forwarded = request.headers.getlist("x-forwarded-proto")
                    if len(forwarded) != 1 or forwarded[0] != "https":
                        raise PilotError(403, "origin-denied")
                    scheme = "https"
                elif any(k in request.headers for k in ("forwarded", "x-forwarded-proto", "x-forwarded-host")):
                    raise PilotError(403, "origin-denied")
                hosts = request.headers.getlist("host")
                origins = request.headers.getlist("origin")
                if (scheme != "https" or hosts != [urlsplit(settings.public_origin).netloc]
                        or (origins and origins != [settings.public_origin])):
                    raise PilotError(403, "origin-denied")
                forbidden = {
                    "x-demo-actor", "x-local-identity", "x-actor", "x-user-id", "x-user-oid",
                    "x-roles", "x-grants", "x-ms-client-principal", "x-ms-client-principal-id",
                    "x-asserted-user", "x-asserted-role", "x-asserted-grants",
                }
                if any(k in request.headers for k in forbidden):
                    raise PilotError(403, "access-denied")
                query_bytes = request.scope.get("query_string", b"")
                if len(query_bytes) > 2048 or len(request.scope.get("raw_path", b"")) > 2048:
                    raise PilotError(400, "request-invalid")
                try:
                    for encoded in (query_bytes, request.scope.get("raw_path", b"")):
                        if re.search(rb"%(?![0-9A-Fa-f]{2})", encoded):
                            raise ValueError()
                        unquote_to_bytes(encoded).decode("utf-8", errors="strict")
                except (ValueError, UnicodeError):
                    raise PilotError(400, "request-invalid") from None
                if sum(len(k) + len(v) for k, v in request.scope["headers"]) > 32768:
                    raise PilotError(400, "request-invalid")
                if "content-encoding" in request.headers:
                    raise PilotError(415, "media-type-unsupported")
                data = bytearray()
                async for chunk in request.stream():
                    data.extend(chunk)
                    if len(data) > 1048576:
                        raise PilotError(413, "request-too-large")
                request.state.json = None
                if data:
                    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
                        raise PilotError(415, "media-type-unsupported")
                    request.state.json = decode_json(bytes(data))
                request.state.has_body = bool(data)
                response = await call_next(request)
        except TimeoutError:
            with request.state.effect_guard:
                request.state.cancelled = True
            response = failure(request, PilotError(
                503 if request.state.mutation_sent else 504,
                "outcome-unknown" if request.state.mutation_sent else "deadline-exceeded",
                "unknown" if request.state.mutation_sent else "not-applicable",
            ))
        except PilotError as error:
            response = failure(request, error)
        except anyio.get_cancelled_exc_class():
            with request.state.effect_guard:
                request.state.cancelled = True
            raise
        except Exception:
            with request.state.effect_guard:
                request.state.cancelled = True
            response = failure(request, PilotError(
                503 if request.state.mutation_sent else 500,
                "outcome-unknown" if request.state.mutation_sent else "internal-error",
                "unknown" if request.state.mutation_sent else "not-applicable",
            ))
        response.headers.update({
            "Cache-Control": "no-store", "X-Ontology-Mode": MODE, "X-Ontology-Contract": CONTRACT,
            "X-Request-ID": request.state.request_id, "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "Strict-Transport-Security": "max-age=31536000",
            "Content-Security-Policy": CSP, "X-Frame-Options": "DENY",
        })
        if request.url.path == "/auth/redirect":
            response.headers["Content-Security-Policy"] = CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'")
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
        return response

    @app.exception_handler(PilotError)
    async def pilot_error(request, error):
        return failure(request, error)

    @app.exception_handler(HTTPException)
    async def routing_error(request, error):
        response = failure(request, PilotError(
            error.status_code, "method-not-allowed" if error.status_code == 405 else "not-found",
        ))
        if error.headers and "Allow" in error.headers:
            response.headers["Allow"] = error.headers["Allow"]
        return response

    def request_input(request, model=None, paging=None):
        try:
            query = list(request.query_params.multi_items())
            keys = [k for k, _ in query]
            permitted = {"limit", paging} if paging else set()
            if len(keys) != len(set(keys)) or any(k not in permitted for k in keys):
                raise PilotError(400, "request-invalid")
            body = {}
            for name, value in request.path_params.items():
                body[name] = TypeAdapter(Version if name == "version" else Revision if name == "revision" else Id).validate_python(
                    int(value) if name == "revision" and re.fullmatch(r"[1-9][0-9]{0,15}", value) else value, strict=True,
                )
            if paging:
                value = request.query_params.get("limit", "50")
                if not re.fullmatch(r"[1-9][0-9]{0,2}", value) or not 1 <= int(value) <= 100:
                    raise PilotError(400, "request-invalid")
                body["limit"] = int(value)
                after = request.query_params.get(paging)
                body[paging] = None
                if after is not None:
                    body[paging] = TypeAdapter(Version if paging == "after_version" else Revision).validate_python(
                        int(after) if paging != "after_version" and re.fullmatch(r"[1-9][0-9]{0,15}", after) else after,
                        strict=True,
                    )
            if model is not None:
                if not request.state.has_body:
                    raise PilotError(400, "request-invalid")
                body.update(model.model_validate(request.state.json).model_dump())
            elif request.state.has_body:
                raise PilotError(400, "request-invalid")
            return body
        except ValidationError:
            raise PilotError(422, "validation-failed") from None

    def success(request, data, status=200, location=None):
        if hasattr(data, "model_dump"):
            data = data.model_dump(mode="json")
        elif isinstance(data, list):
            data = [v.model_dump(mode="json") if hasattr(v, "model_dump") else v for v in data]
        encoded = json_bytes(envelope(request, data))
        if len(encoded) > 1048576:
            raise PilotError(502, "store-result-invalid")
        return Response(encoded, status_code=status, media_type="application/json",
                        headers={"Location": location} if location else None)

    @app.get(PREFIX + "/health")
    async def health(request: Request):
        request_input(request)
        return success(request, {"status": "ok"})

    @app.get(PREFIX + "/web-config")
    async def web_config(request: Request):
        request_input(request)
        return success(request, {
            "tenant_id": settings.tenant_id, "client_id": settings.web_client_id,
            "api_scope": f"api://{settings.api_client_id}/access_as_user",
            "authority": f"https://login.microsoftonline.us/{settings.tenant_id}",
            "redirect_uri": settings.public_origin + "/auth/redirect",
        })

    @app.get(PREFIX + "/capabilities")
    async def capabilities(request: Request, auth=Depends(authenticated)):
        request_input(request)
        _, admission = auth
        return success(request, {
            "catalogs": [{"catalog_id": c, "roles": admission.catalogs[c]} for c in sorted(admission.catalogs)],
            "use_case_ids": sorted(admission.use_case_ids),
            "features": ["catalog-management", "assignment-management", "history"],
        })

    @app.get(PREFIX + "/catalog-schema")
    async def schema(request: Request, auth=Depends(authenticated)):
        request_input(request)
        return success(request, {"schema": SCHEMA, "schema_sha256": SCHEMA_HASH})

    @app.get(PREFIX + "/use-cases")
    async def use_cases(request: Request, auth=Depends(authenticated)):
        request_input(request)
        return success(request, [{"use_case_id": u} for u in sorted(auth[1].use_case_ids)])

    def register(method, path, operation, model=None, role=None, paging=None):
        async def endpoint(request: Request, auth=Depends(authenticated), store=Depends(get_store)):
            body = request_input(request, model, paging)
            caller, admission = auth
            allowed(admission, body.get("catalog_id"), role, body.get("use_case_id"))
            if operation == "copy_draft":
                allowed(admission, body["source_catalog_id"])
            if operation == "assign_release":
                allowed(admission, body["target"]["catalog_id"], "publisher")
            if operation == "save_draft" and (
                body["catalog"]["catalog_id"] != body["catalog_id"]
                or body["catalog"]["catalog_version"] != body["version"]
            ):
                raise PilotError(422, "validation-failed")
            mutation = method in ("POST", "PUT")

            def execute():
                if not app.state.sql_slots.acquire(blocking=False):
                    raise PilotError(429, "capacity-exceeded")
                try:
                    with store.session(caller, admission) as session:
                        with request.state.effect_guard:
                            if request.state.cancelled or time.monotonic() >= request.state.deadline:
                                raise PilotError(504, "deadline-exceeded")
                            if mutation:
                                request.state.mutation_sent = True
                        return session.call(operation, body, request.state.request_id if mutation else None)
                finally:
                    app.state.sql_slots.release()

            result = await anyio.to_thread.run_sync(execute, abandon_on_cancel=True)
            if operation == "read_release":
                try:
                    if set(result) != {"bytes", "catalog_id", "catalog_version", "release_id", "release_sha256", "published_revision", "current_revision"}:
                        raise ValueError()
                    if result["catalog_id"] != body["catalog_id"] or result["catalog_version"] != body["version"]:
                        raise ValueError()
                    raw = base64.b64decode(result["bytes"], validate=True)
                    TypeAdapter(Guid).validate_python(result["release_id"])
                    for field in ("published_revision", "current_revision"):
                        TypeAdapter(Revision).validate_python(result[field], strict=True)
                    if result["published_revision"] > result["current_revision"]:
                        raise ValueError()
                    if (len(raw) > 786432 or hashlib.sha256(raw).hexdigest() != result["release_sha256"]):
                        raise ValueError()
                    decode_json(raw, 786432)
                    return Response(raw, media_type="application/json", headers={
                        "X-Release-ID": result["release_id"], "X-Release-SHA256": result["release_sha256"],
                        "X-Published-Revision": str(result["published_revision"]),
                        "X-Current-Revision": str(result["current_revision"]), "X-Ontology-Inspection": "historical",
                    })
                except Exception:
                    raise PilotError(502, "store-result-invalid") from None
            location = (f"{PREFIX}/catalogs/{body['catalog_id']}/versions/{body['catalog_version']}"
                        if operation == "copy_draft" else None)
            return success(request, result, 201 if operation == "copy_draft" else 200, location)

        app.add_api_route(PREFIX + path, endpoint, methods=[method], name=operation)

    register("GET", "/catalogs", "list_catalogs")
    cv = "/catalogs/{catalog_id}/versions"
    exact = cv + "/{version}"
    register("GET", cv, "list_versions", paging="after_version")
    register("POST", cv, "copy_draft", CopyDraft, "editor")
    register("GET", exact, "read_version")
    register("PUT", exact, "save_draft", SaveDraft, "editor")
    for action, role in (("validate", "editor"), ("review", "reviewer"), ("publish", "publisher"), ("retire", "publisher")):
        register("POST", exact + "/" + action, action + "_version", Transition, role)
    register("GET", exact + "/history", "list_version_history", paging="after_revision")
    register("GET", exact + "/revisions/{revision}", "read_version_revision")
    register("GET", exact + "/release", "read_release")
    uc = "/use-cases/{use_case_id}"
    register("GET", uc + "/assignment", "read_assignment")
    register("PUT", uc + "/assignment", "assign_release", Assign)
    register("POST", uc + "/unassign", "unassign", Unassign)
    register("GET", uc + "/history", "list_assignment_history", paging="after_revision")
    register("GET", uc + "/resolve", "resolve_assignment")

    async def static(request: Request):
        if request.query_params or request.state.has_body:
            raise PilotError(400, "request-invalid")
        relative = request.path_params.get("asset")
        if relative is None:
            relative = "auth/redirect.html" if request.url.path == "/auth/redirect" else "index.html"
        else:
            relative = "assets/" + relative
        target = assets / relative
        if (not target.is_file() or target.is_symlink() or assets.resolve() not in target.resolve().parents
                or any(p.is_symlink() for p in target.parents if p != assets.parent)):
            raise PilotError(404, "not-found")
        return FileResponse(target)

    app.add_api_route("/", static, methods=["GET"])
    app.add_api_route("/auth/redirect", static, methods=["GET"])
    app.add_api_route("/assets/{asset:path}", static, methods=["GET"])
    return app
