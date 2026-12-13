"""Default-empty router and explicit outer ASGI guard for ephemeral I3 mocks.

Nothing constructs an app, mounts a router, changes a launcher or performs I/O
at import. A test harness must disable docs/OpenAPI itself and explicitly wrap
its app in this guard. This is not a production authentication integration.
"""

from dataclasses import dataclass
from datetime import timedelta
import re
from typing import Annotated, Protocol
from urllib.parse import parse_qsl
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import SecretStr, TypeAdapter, ValidationError
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from api.authenticated_boundary import (
    BoundaryDependencies, RequestContext, execute_read, require,
)
from api.authenticated_contract import (
    BoundaryFailure, ERRORS, Error, FieldIssue, Id, MAX_BYTES, MAX_INTEGER, Operation,
    OpaqueCursor, PAGE_TYPES, Page, Query, ReadIntent, SINGLE_TYPES, UUID, Version,
)
from api.authenticated_reads import encode


PREFIX = "/ontology/v1"


@dataclass(frozen=True)
class TransportFacts:
    https: bool
    peer_approved: bool


class TransportInspector(Protocol):
    """Injected trusted ASGI transport facts; never forwarded/header assertions."""

    def inspect(self, scope: Scope) -> TransportFacts: ...


# Ordered longest first; structural matching has no resource lookups.
ROUTES = (
    ("/capabilities", Operation.CAPABILITIES),
    ("/catalogs", Operation.CATALOGS),
    ("/use-cases", Operation.USE_CASES),
    ("/catalog-schema", Operation.SCHEMA),
    ("/catalogs/{id}/versions/{v}/history", Operation.CATALOG_HISTORY),
    ("/catalogs/{id}/versions/{v}", Operation.CATALOG),
    ("/catalogs/{id}/versions", Operation.VERSIONS),
    ("/use-cases/{id}/assignment", Operation.ASSIGNMENT),
    ("/use-cases/{id}/history", Operation.ASSIGNMENT_HISTORY),
    ("/use-cases/{id}/sources/{source_id}/binding/history", Operation.BINDING_HISTORY),
    ("/use-cases/{id}/sources/{source_id}/binding", Operation.BINDING),
    ("/records/{uid}/history", Operation.RECORD_HISTORY),
    ("/records/{uid}", Operation.RECORD),
)


def match_route(path: str) -> tuple[str, Operation, dict[str, str]] | None:
    for template, operation in ROUTES:
        pattern = re.sub(r"\{([a-z_]+)\}", r"(?P<\1>[^/]+)", template)
        match = re.fullmatch(PREFIX + pattern, path, re.ASCII)
        if match:
            return template, operation, match.groupdict()
    return None


def parse_int(value: str, minimum: int, maximum: int) -> int:
    if not re.fullmatch(r"0|[1-9][0-9]*", value, re.ASCII) or len(value) > 16:
        raise BoundaryFailure("selector-invalid")
    number = int(value)
    require(minimum <= number <= maximum, "selector-invalid")
    return number


def parse_intent(scope: Scope, operation: Operation, params: dict[str, str]) -> ReadIntent:
    raw = scope.get("query_string", b"")
    require(type(raw) is bytes and len(raw) <= 16384, "request-too-large")
    try:
        encoded = raw.decode("ascii")
        require(not re.search(r"%(?![0-9a-fA-F]{2})", encoded), "request-invalid")
        pairs = parse_qsl(
            encoded, keep_blank_values=True, strict_parsing=True,
            encoding="utf-8", errors="strict", max_num_fields=16, separator="&",
        )
        values = {}
        for key, value in pairs:
            require(key not in values, "selector-invalid")
            values[key] = value
        is_page = operation in PAGE_TYPES
        if "cursor" in values:
            require(is_page and len(values) == 1, "selector-invalid")
            TypeAdapter(OpaqueCursor).validate_python(values["cursor"])
            query, limit, cursor = Query(), 50, values["cursor"]
        else:
            allowed = {"store_generation", "checkpoint"}
            if is_page:
                allowed.add("limit")
            elif operation == Operation.RECORD:
                allowed |= {"effective_at", "dataset_uid", "dataset_manifest_hash"}
            elif operation == Operation.CAPABILITIES:
                allowed = set()
            elif operation == Operation.SCHEMA:
                allowed = {"schema_version"}
            require(set(values) <= allowed, "selector-invalid")
            if operation == Operation.RECORD:
                require({"store_generation", "checkpoint", "effective_at"} <= set(values),
                        "selector-invalid")
            limit = parse_int(values.pop("limit"), 1, 100) if "limit" in values else 50
            if "checkpoint" in values:
                values["checkpoint"] = parse_int(values["checkpoint"], 0, MAX_INTEGER)
            query = Query.model_validate(values, strict=True)
            cursor = None
        for name in ("id", "source_id"):
            if name in params:
                TypeAdapter(Id).validate_python(params[name], strict=True)
        if "uid" in params:
            TypeAdapter(UUID).validate_python(params["uid"], strict=True)
        if "v" in params:
            require(len(params["v"]) <= 128, "storage-format-unsupported")
            TypeAdapter(Version).validate_python(params["v"], strict=True)
        return ReadIntent(
            operation=operation, canonical_route=scope["path"],
            resource_id=params.get("id"), version=params.get("v"),
            source_id=params.get("source_id"), record_uid=params.get("uid"),
            query=query, limit=limit, cursor=cursor,
        )
    except BoundaryFailure:
        raise
    except (ValueError, UnicodeError, ValidationError):
        raise BoundaryFailure("selector-invalid") from None


async def get_boundary_dependencies(request: Request) -> BoundaryDependencies:
    """Explicit override point for independent tests; never discovers settings."""
    bundle = request.scope.get("ontology.boundary.dependencies")
    require(type(bundle) is BoundaryDependencies, "storage-unavailable")
    return bundle


async def get_boundary_context(request: Request) -> RequestContext:
    context = request.scope.get("ontology.boundary.context")
    require(type(context) is RequestContext, "storage-unavailable")
    return context


async def get_bearer_assertion(request: Request) -> SecretStr:
    assertion = request.scope.get("ontology.boundary.assertion")
    require(type(assertion) is SecretStr, "authentication-required")
    return assertion


def make_endpoint(operation: Operation, configured_dependencies: BoundaryDependencies):
    async def read(
        request: Request,
        dependencies: Annotated[BoundaryDependencies, Depends(get_boundary_dependencies)],
        context: Annotated[RequestContext, Depends(get_boundary_context)],
        assertion: Annotated[SecretStr, Depends(get_bearer_assertion)],
    ) -> Response:
        # A router without its explicit prefix-wide guard always stays closed.
        require(context.dependencies is dependencies and dependencies is configured_dependencies,
                "storage-unavailable")
        intent = request.scope.get("ontology.boundary.intent")
        require(type(intent) is ReadIntent and intent.operation == operation, "request-invalid")
        encoded = await execute_read(context, assertion, intent)
        return Response(encoded, status_code=200, media_type="application/json")
    read.__name__ = "authenticated_" + operation.value.replace("-", "_")
    return read


def create_authenticated_router(
    *, enable_mock_contracts: bool = False,
    dependencies: BoundaryDependencies | None = None,
) -> APIRouter:
    router = APIRouter()
    if enable_mock_contracts is False:
        return router
    require(enable_mock_contracts is True and type(dependencies) is BoundaryDependencies,
            "storage-unavailable")
    for path, operation in ROUTES:
        model = Page[PAGE_TYPES[operation]] if operation in PAGE_TYPES else SINGLE_TYPES[operation]
        router.add_api_route(
            path, make_endpoint(operation, dependencies), methods=["GET"], response_model=model,
            include_in_schema=False, name="authenticated_" + operation.value,
        )
    return router


class AuthenticatedHttpGuard:
    """Prefix-wide buffered transport/errors, including unmatched 404 and 405.

    TransportInspector must be explicitly supplied by the ephemeral test harness.
    No forwarded-header trust, CORS, cookies, redirect aliases or secret logging.
    Success is released only after the endpoint's cleanup and final checks.
    """

    def __init__(
        self, app: ASGIApp, *, dependencies: BoundaryDependencies,
        transport: TransportInspector, prefix: str = PREFIX,
    ):
        require(type(dependencies) is BoundaryDependencies and transport is not None
                and prefix == PREFIX, "storage-unavailable")
        self.app, self.dependencies, self.transport = app, dependencies, transport
        self.prefix = prefix

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        protected = path == self.prefix or path.startswith(self.prefix + "/")
        if scope["type"] not in ("http", "websocket") or not protected:
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        deps = self.dependencies
        # Primary ID failures are request failures, never an escape from the
        # prefix-wide guard. No caller-supplied value is an ID fallback.
        correlation_id = None
        request_id = None
        failure_code = None
        status, body, allow = 500, b"", False
        operation = None
        try:
            try:
                correlation_id = TypeAdapter(UUID).validate_python(deps.correlation_ids())
                request_id = TypeAdapter(UUID).validate_python(deps.correlation_ids())
            except Exception:
                raise BoundaryFailure("internal-error") from None
            now = deps.clock.now()
            context = RequestContext(
                dependencies=deps, correlation_id=correlation_id, started_at=now,
                deadline=now + timedelta(seconds=deps.settings.total_seconds),
            )
            context.fresh()
            facts = self.transport.inspect(scope)
            require(type(facts) is TransportFacts and facts.https is True
                    and facts.peer_approved is True, "origin-denied")
            headers: dict[bytes, list[bytes]] = {}
            for key, value in scope.get("headers", []):
                key = key.lower()
                require(len(key) <= 256 and len(value) <= 16384, "request-invalid")
                headers.setdefault(key, []).append(value)
                require(not any(byte in value for byte in (b"\r", b"\n", b"\0")), "request-invalid")
            require(sum(len(key) + sum(map(len, values)) for key, values in headers.items())
                    <= 32768, "request-too-large")
            for key in headers:
                if (key in {b"cookie", b"forwarded", b"x-demo-actor", b"x-ms-client-principal",
                            b"x-ms-token-aad-access-token", b"proxy-authorization",
                            b"x-client-principal"}
                        or key.startswith((b"x-forwarded-", b"x-identity", b"x-grant",
                                           b"x-mock", b"x-demo-", b"x-ms-client-principal-",
                                           b"x-program", b"x-role", b"x-actor", b"x-user",
                                           b"x-tenant", b"x-workspace", b"x-scope", b"x-auth-"))):
                    raise BoundaryFailure("request-invalid")
            require(len(headers.get(b"host", [])) == 1, "origin-denied")
            host = headers[b"host"][0].decode("ascii")
            require(host in deps.settings.hosts, "origin-denied")
            if b"origin" in headers:
                require(len(headers[b"origin"]) == 1
                        and headers[b"origin"][0].decode("ascii") in deps.settings.origins,
                        "origin-denied")
            raw_path = scope.get("raw_path", path.encode("ascii"))
            require(raw_path.decode("ascii") == path and "%" not in path
                    and "\\" not in path and "//" not in path, "request-invalid")
            matched = match_route(path)
            if matched is None:
                raise BoundaryFailure("operation-unavailable")
            _, operation, params = matched
            if scope.get("method") != "GET":
                allow = True
                raise BoundaryFailure("operation-unavailable")
            intent = parse_intent(scope, operation, params)
            require(b"transfer-encoding" not in headers, "request-invalid")
            for header in (b"content-length", b"content-type", b"content-encoding"):
                require(len(headers.get(header, [])) <= 1, "request-invalid")
            if b"content-encoding" in headers:
                require(headers[b"content-encoding"][0] == b"identity", "media-type-unsupported")
            if b"content-type" in headers:
                require(headers[b"content-type"][0].lower() in (
                    b"application/json", b"application/json; charset=utf-8",
                    b"application/json;charset=utf-8",
                ), "media-type-unsupported")
            declared = None
            if b"content-length" in headers:
                raw_length = headers[b"content-length"][0].decode("ascii")
                require(re.fullmatch(r"0|[1-9][0-9]*", raw_length) is not None
                        and len(raw_length) <= 16, "request-invalid")
                declared = int(raw_length)
                require(declared <= MAX_BYTES, "request-too-large")
            length = 0
            while True:
                context.fresh()
                message = await receive()
                if message["type"] == "http.disconnect":
                    raise BoundaryFailure("deadline-exceeded")
                require(message["type"] == "http.request", "request-invalid")
                length += len(message.get("body", b""))
                require(length <= MAX_BYTES, "request-too-large")
                if not message.get("more_body", False):
                    break
            require(declared is None or length == declared, "request-invalid")
            require(length == 0, "request-invalid")
            values = headers.get(b"authorization", [])
            require(len(values) == 1, "authentication-required")
            bearer = values[0]
            require(re.fullmatch(rb"Bearer [A-Za-z0-9._~+/\-]+=*", bearer) is not None
                    and len(bearer) <= 16384, "authentication-required")
            scope["ontology.boundary.dependencies"] = deps
            scope["ontology.boundary.context"] = context
            scope["ontology.boundary.intent"] = intent
            scope["ontology.boundary.assertion"] = SecretStr(bearer[7:].decode("ascii"))
            chunks = []
            total = 0
            started = False
            finished = False

            async def buffered_send(message):
                nonlocal status, total, started, finished
                require(not finished, "internal-error")
                if message["type"] == "http.response.start":
                    require(not started, "internal-error")
                    started = True
                    status = message["status"]
                elif message["type"] == "http.response.body":
                    require(started, "internal-error")
                    chunk = message.get("body", b"")
                    total += len(chunk)
                    require(total <= MAX_BYTES, "capacity-unavailable")
                    chunks.append(chunk)
                    finished = not message.get("more_body", False)
                else:
                    raise BoundaryFailure("internal-error")

            async def empty_receive():
                return {"type": "http.request", "body": b"", "more_body": False}

            await self.app(scope, empty_receive, buffered_send)
            require(started and finished, "internal-error")
            if status != 200:
                if status in (404, 405):
                    allow = status == 405
                    raise BoundaryFailure("operation-unavailable")
                if status == 422:
                    raise BoundaryFailure("selector-invalid")
                raise BoundaryFailure("internal-error")
            body = b"".join(chunks)
            # The outer guard does not trust an unrelated handler's response.
            model = Page[PAGE_TYPES[operation]] if operation in PAGE_TYPES else SINGLE_TYPES[operation]
            validated = model.model_validate_json(body, strict=True)
            require(encode(validated) == body, "integrity-mismatch")
            require(context.caller is not None and context.authority is not None
                    and context.status is not None, "internal-error")
            await context.recheck()
        except BoundaryFailure as failure:
            failure_code = failure.code
        except Exception:
            failure_code = "internal-error"
        finally:
            scope.pop("ontology.boundary.assertion", None)
        if failure_code is not None:
            # Emergency standard-library UUIDs identify ONLY a failed HTTP
            # attempt when the injected source is broken. They grant no identity,
            # cursor or read authority, and never permit processing to resume.
            if correlation_id is None:
                correlation_id = str(uuid4())
            if request_id is None:
                request_id = str(uuid4())
            status, body = self.error(failure_code, request_id, correlation_id)
            if allow and failure_code == "operation-unavailable":
                status = 405
        response_headers = [
            (b"content-type", b"application/json"),
            (b"cache-control", b"no-store"),
            (b"x-correlation-id", correlation_id.encode("ascii")),
            (b"x-ontology-contract", b"ontology-v1-proposed"),
            (b"content-length", str(len(body)).encode("ascii")),
        ]
        if status == 405:
            response_headers.append((b"allow", b"GET"))
        if status == 401:
            response_headers.append((b"www-authenticate", b"Bearer"))
        # Never pass framework headers, cookies, redirects or CORS through.
        await send({"type": "http.response.start", "status": status, "headers": response_headers})
        await send({"type": "http.response.body", "body": body, "more_body": False})

    @staticmethod
    def error(code: str, request_id: str, correlation_id: str) -> tuple[int, bytes]:
        if code not in ERRORS:
            code = "internal-error"
        status, message = ERRORS[code]
        issues = (
            [FieldIssue(path=["catalog_version"], code="range")]
            if code == "storage-format-unsupported" else []
        )
        error = Error(
            code=code, message=message, request_id=request_id, correlation_id=correlation_id,
            retryable=False, outcome="not-applicable", issues=issues, issues_truncated=False,
            detail=None,
        )
        body = encode(error)
        require(len(body) <= 8192, "internal-error")
        return status, body
