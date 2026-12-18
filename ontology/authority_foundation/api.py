"""Separately constructed, default-off administrative FastAPI factory.

No launcher, environment discovery, CORS, UI, cloud probes or existing app mount.
Deployment must disable proxy-header trust and supply a qualified startup gate.
"""

import asyncio
import time
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from .config import Budget
from .contracts import (
    PREFIX, CheckBody, Failure, FoundationError, GenesisBody, PolicyBody,
    ProviderResult, ReceiptView, canonical, decode, document, parse, require,
)


async def get_provider(request: Request):
    provider = request.app.state.provider
    require(provider is not None, 503, "provider-disabled")
    return provider


async def get_session_factory(provider=Depends(get_provider)):
    """Explicit override point for request-owned delegated DB/witness sessions."""
    return provider.session_factory


async def get_assertion(request: Request):
    authorization = request.headers.get("authorization", "")
    require(authorization.startswith("Bearer ") and len(authorization) > 7,
            401, "human-assertion-invalid")
    return authorization[7:]


async def body_as(request, model):
    try:
        body = parse(model, decode(await request.body()))
    except ValidationError:
        raise Failure(422, "invalid-request") from None
    request.state.operation_id = body.request_id
    return body


class Boundary:
    """Buffer both directions; fixed errors, no partial authority disclosure."""

    def __init__(self, app, *, provider, enabled):
        self.app, self.provider, self.enabled = app, provider, enabled
        self.inflight = False

    def _ontology(self, scope):
        return (self.provider is not None
                and getattr(self.provider, "ontology_coordinator", None) is not None
                and scope.get("path") in {PREFIX + "/ontology/" + name for name in
                    ("prepare", "ack", "status", "confirmed-abort")})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            return await self.app(scope, receive, send)
        correlation = uuid4()
        operation = uuid4()
        scope.setdefault("state", {}).update(correlation_id=correlation, operation_id=operation,
                                            request_started=time.monotonic(), authority_released=False)
        acquired = False
        mutating = scope.get("path") in (PREFIX + "/genesis", PREFIX + "/policy-changes",
            PREFIX + "/ontology/prepare", PREFIX + "/ontology/ack", PREFIX + "/ontology/confirmed-abort")
        try:
            # The same request bound and admission ownership cover actual ASGI
            # delivery, not merely creation of the buffered response.
            async with asyncio.timeout(60):
                try:
                    require(not self.inflight, 429, "single-inflight")
                    self.inflight = acquired = True
                    response = await self._prepare(scope, receive)
                except BaseException as error:
                    self._quarantine_released(scope)
                    if isinstance(error, asyncio.CancelledError):
                        raise
                    if isinstance(error, Failure):
                        failure = error
                    elif isinstance(error, TimeoutError):
                        failure = Failure(504, "deadline", "unknown" if mutating else "not-applicable")
                    elif isinstance(error, (ValueError, UnicodeError)):
                        failure = Failure(400, "malformed-request")
                    else:
                        failure = Failure(503, "provider-unavailable",
                                          "unknown" if mutating else "not-applicable")
                    outcome = ("unknown" if scope["state"]["authority_released"] and mutating
                               else "not-applied" if mutating else "not-applicable")
                    model = FoundationError(
                        code=failure.code, request_id=scope["state"]["operation_id"],
                        correlation_id=correlation, outcome=failure.outcome or outcome,
                    )
                    response = JSONResponse(document(model), status_code=failure.status)
                require(len(response.body) <= (8192 if response.status_code >= 400 else
                                              2097152 if self._ontology(scope) else 131072))
                response.headers.update({
                    "Cache-Control": "no-store", "X-Correlation-ID": str(correlation),
                    "X-Ontology-Contract": "authority-foundation-v1-proposed",
                })

                async def bounded_send(message):
                    remaining = 60 - (time.monotonic() - scope["state"]["request_started"])
                    require(remaining > 0, 504, "deadline")
                    if scope["state"]["authority_released"]:
                        self._delivery_check(scope)
                    async with asyncio.timeout(min(15, remaining)):
                        await send(message)
                    if scope["state"]["authority_released"]:
                        self._delivery_check(scope)

                # Deliberately outside the response-building except block.
                # Once delivery is attempted, any failure propagates: never
                # retry a send or construct a second response after a partial
                # (or uncertain) response.start/body exchange.
                await response(scope, receive, bounded_send)
        except BaseException:
            self._quarantine_released(scope)
            raise
        finally:
            if acquired:
                self.inflight = False

    def _quarantine_released(self, scope):
        if (scope["state"]["authority_released"] or scope["state"].get("ontology_reserved")) \
                and self.provider is not None:
            # The head can already be idle. Failed delivery never clears this
            # gate, manufactures a busy head, or authorizes a retry/restart.
            self.provider.quarantined = True

    def _delivery_check(self, scope):
        Budget(self.provider.root, self.provider.clock, self.provider.gate,
               started=scope["state"]["request_started"]).check()

    async def _prepare(self, scope, receive):
        require(self.enabled and self.provider is not None, 503, "provider-disabled")
        headers = scope.get("headers", [])
        require(sum(len(k) + len(v) for k, v in headers) <= 32768,
                413, "input-capacity")
        names = [name.lower() for name, _ in headers]
        require(len(names) == len(set(names)), 400, "invalid-headers")
        values = {k.lower(): v for k, v in headers}
        require(scope.get("scheme") == "https"
                and values.get(b"host", b"").decode("ascii") == self.provider.root.api_host,
                403, "transport-denied")
        require(not any(
            key in (b"origin", b"cookie", b"x-demo-actor", b"forwarded",
                    b"remote-user", b"remote-addr")
            or key.startswith((b"x-forwarded-", b"x-ms-client-principal", b"x-actor",
                               b"x-user", b"x-identity", b"x-auth-", b"x-ms-token-",
                               b"x-tenant", b"x-oid", b"x-object-", b"x-principal",
                               b"x-role", b"x-scope", b"x-client-id", b"x-original-"))
            for key in values
        ), 403, "transport-denied")
        require(b"content-encoding" not in values, 415, "unsupported-media")
        query = scope.get("query_string", b"")
        path = scope.get("path", "")
        ontology = self._ontology(scope)
        capacity = 2097152 if ontology else 65536
        if ontology:
            require(scope["method"] == "POST", 404, "route-not-found")
        if path.startswith(PREFIX + "/operations/"):
            require(scope["method"] == "GET", 404, "route-not-found")
            require(query.startswith(b"provider_epoch=") and len(query) == 51,
                    400, "invalid-query")
            try:
                encoded = query[len(b"provider_epoch="):].decode("ascii")
                require(str(UUID(encoded)) == encoded, 422, "invalid-uuid")
            except (ValueError, UnicodeError):
                raise Failure(422, "invalid-uuid") from None
        else:
            require(not query, 400, "invalid-query")
        if scope["method"] == "POST":
            require(values.get(b"content-type", b"").lower() in
                    (b"application/json", b"application/json; charset=utf-8"),
                    415, "unsupported-media")
        if b"content-length" in values:
            try:
                length = int(values[b"content-length"])
            except ValueError:
                raise Failure(400, "invalid-content-length") from None
            require(0 <= length <= capacity, 413, "input-capacity")
        raw = bytearray()
        while True:
            message = await receive()
            require(message["type"] == "http.request", 400, "request-disconnected")
            chunk = message.get("body", b"")
            require(len(raw) + len(chunk) <= capacity, 413, "input-capacity")
            raw.extend(chunk)
            if not message.get("more_body", False):
                break
        if scope["method"] == "GET":
            require(not raw, 400, "unexpected-body")
        elif raw:
            if ontology:
                from managed_canonical import ManagedError, decode as managed_decode
                try:
                    value = managed_decode(bytes(raw), capacity)
                except ManagedError:
                    raise Failure(400, "malformed-json") from None
            else:
                value = decode(bytes(raw))
            if isinstance(value, dict):
                candidate = value.get("request_id")
                if isinstance(candidate, str):
                    try:
                        parsed = UUID(candidate)
                        if str(parsed) == candidate:
                            scope["state"]["operation_id"] = parsed
                    except ValueError:
                        pass
        delivered = False
        started = None
        chunks = bytearray()

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(raw), "more_body": False}
            return {"type": "http.disconnect"}

        async def collect(message):
            nonlocal started
            if message["type"] == "http.response.start":
                require(started is None)
                started = message
            elif message["type"] == "http.response.body":
                require(len(chunks) + len(message.get("body", b"")) <= (
                    2097152 if ontology else 131072),
                        502, "response-capacity")
                chunks.extend(message.get("body", b""))

        await self.app(scope, replay, collect)
        require(started is not None)
        if scope["state"]["authority_released"]:
            self._delivery_check(scope)
        response = JSONResponse(None)
        response.status_code = started["status"]
        response.body = bytes(chunks)
        response.init_headers()
        return response


def create_app(*, enabled=False, provider=None, ontology_coordinator=None):
    """Build only. Lifespan consumes the protected single-launch latch if enabled."""
    require(not enabled or provider is not None, 422, "protected-configuration-required")
    if ontology_coordinator is not None:
        require(provider is not None and ontology_coordinator.provider is provider
                and provider.ontology is ontology_coordinator.runtime,
                422, "protected-configuration-required")
        provider.ontology_coordinator = ontology_coordinator

    @asynccontextmanager
    async def lifespan(app):
        if enabled:
            provider.start()
        try:
            yield
        finally:
            if enabled:
                provider.stop()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None,
                  redirect_slashes=False, lifespan=lifespan)
    app.state.provider = provider if enabled else None
    app.add_middleware(Boundary, provider=provider, enabled=enabled)

    @app.exception_handler(Failure)
    async def known_error(request, error):
        model = FoundationError(
            code=error.code, request_id=request.state.operation_id,
            correlation_id=request.state.correlation_id,
            outcome=error.outcome or ("unknown" if request.url.path in (
                PREFIX + "/ontology/prepare", PREFIX + "/ontology/ack",
                PREFIX + "/ontology/confirmed-abort") else "not-applied" if request.url.path in
                                    (PREFIX + "/genesis", PREFIX + "/policy-changes")
                                    else "not-applicable"),
        )
        return JSONResponse(document(model), status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return await known_error(request, Failure(422, "invalid-request"))

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return await known_error(request, Failure(404 if error.status_code in (404, 405) else 400,
                                                 "route-not-found"))

    async def invoke(request, kind, body, assertion, runtime, session_factory, epoch=None):
        def barrier_released():
            request.state.authority_released = True

        return await runtime.execute(
            kind=kind, body=body, assertion=assertion,
            correlation_id=request.state.correlation_id, epoch=epoch,
            session_factory=session_factory, started=request.state.request_started,
            on_barrier_release=barrier_released,
        )

    @app.post(PREFIX + "/genesis", status_code=201, response_model=ProviderResult)
    async def genesis(request: Request, assertion=Depends(get_assertion),
                      runtime=Depends(get_provider), sessions=Depends(get_session_factory)):
        return await invoke(request, "genesis", await body_as(request, GenesisBody),
                            assertion, runtime, sessions)

    @app.post(PREFIX + "/policy-changes", response_model=ProviderResult)
    async def policy(request: Request, assertion=Depends(get_assertion),
                     runtime=Depends(get_provider), sessions=Depends(get_session_factory)):
        return await invoke(request, "policy", await body_as(request, PolicyBody),
                            assertion, runtime, sessions)

    @app.post(PREFIX + "/checks", response_model=ProviderResult)
    async def check(request: Request, assertion=Depends(get_assertion),
                    runtime=Depends(get_provider), sessions=Depends(get_session_factory)):
        return await invoke(request, "check", await body_as(request, CheckBody),
                            assertion, runtime, sessions)

    @app.get(PREFIX + "/operations/{request_id}", response_model=ReceiptView)
    async def receipt(request_id: UUID, request: Request,
                      assertion=Depends(get_assertion), runtime=Depends(get_provider),
                      sessions=Depends(get_session_factory)):
        require(str(request_id) == request.path_params["request_id"], 422, "invalid-uuid")
        request.state.operation_id = request_id
        return await invoke(request, "receipt", request_id, assertion, runtime, sessions,
                            UUID(request.query_params["provider_epoch"]))

    if ontology_coordinator is not None:
        from .ontology_operations import CurrentCall, FinishCall, PrepareCall, PreparedCurrentCall, StatusCall
        from managed_canonical import canonical as managed_canonical, decode as managed_decode
        import base64

        async def extension_body(request, model):
            try:
                value = managed_decode(await request.body(), 2097152)
                body = model.model_validate_json(managed_canonical(value, 2097152))
                require(body.binding_reference == ontology_coordinator.runtime.installation.active_hash,
                        403, "ontology-extension-unqualified")
                return body
            except ValidationError:
                raise Failure(422, "invalid-request") from None

        @app.post(PREFIX + "/ontology/prepare")
        async def ontology_prepare(request: Request, assertion=Depends(get_assertion)):
            body = await extension_body(request, PrepareCall)
            try:
                raw = base64.b64decode(body.intent_base64, validate=True)
            except ValueError:
                raise Failure(422, "invalid-request") from None
            prepared = await ontology_coordinator.prepare(
                assertion=assertion, intent_bytes=raw, binding_reference=body.binding_reference)
            request.state.ontology_reserved = True
            return {
                "reference": prepared.reference, "intent_hash": prepared.intent_hash,
                "request_hash": prepared.request_hash, "binding_reference": prepared.binding_reference,
            }

        @app.post(PREFIX + "/ontology/status")
        async def ontology_status(request: Request, assertion=Depends(get_assertion)):
            raw = managed_decode(await request.body(), 2097152)
            if type(raw) is dict and raw.get("kind") == "prepared-current":
                body = await extension_body(request, PreparedCurrentCall)
                reference = await ontology_coordinator.prepared_current(
                    assertion=assertion, subject=body.subject, request_uuid=body.request_uuid,
                    reference=body.reference, intent_hash=body.intent_hash, request_hash=body.request_hash)
                return {"reference": reference}
            if type(raw) is dict and raw.get("kind") == "current":
                body = await extension_body(request, CurrentCall)
                reference = await ontology_coordinator.current(
                    assertion=assertion, subject=body.subject, operation=body.operation, target=body.target)
                return {"reference": reference}
            body = await extension_body(request, StatusCall)
            return await ontology_coordinator.inspect(
                assertion=assertion, subject=body.subject, request_uuid=body.request_uuid,
                expected_operation=body.expected_operation, expected_target=body.expected_target)

        async def finish_ontology(request, assertion, abort):
            body = await extension_body(request, FinishCall)
            def released():
                request.state.authority_released = True
            return await ontology_coordinator.finish(
                assertion=assertion, subject=body.subject, request_uuid=body.request_uuid,
                reference=body.reference, worker_reference=body.worker_reference,
                abort=abort, on_release=released)

        @app.post(PREFIX + "/ontology/ack")
        async def ontology_ack(request: Request, assertion=Depends(get_assertion)):
            return await finish_ontology(request, assertion, False)

        @app.post(PREFIX + "/ontology/confirmed-abort")
        async def ontology_abort(request: Request, assertion=Depends(get_assertion)):
            return await finish_ontology(request, assertion, True)

    return app
