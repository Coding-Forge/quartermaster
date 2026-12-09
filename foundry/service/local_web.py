"""Single-operator loopback UI forwarding to the existing authenticated pilot."""

import argparse
import os
import re
import secrets
from threading import BoundedSemaphore

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from hosted import Question, create_web_app
from assisted_questions import DEFAULT_SNAPSHOT
from pilot_client import (
    ApiError, PilotError, acquire_access_token, ask_api, canonical_guid, validate_answer,
)


COOKIE = "quartermaster_local"


def create_local_app(
    tenant_id, client_id, api_client_id, *, expected_agent_version="3", port=8766,
    acquire_token=None, send_question=None,
    assisted_questions=False, default_snapshot=DEFAULT_SNAPSHOT,
):
    tenant_id, client_id, api_client_id = map(
        canonical_guid, (tenant_id, client_id, api_client_id),
    )
    if not isinstance(expected_agent_version, str) or not re.fullmatch(r"[0-9]{1,10}", expected_agent_version):
        raise PilotError("An explicit numeric expected agent version is required.")
    if type(port) is not int or not 1024 <= port <= 65535:
        raise PilotError("Use a loopback port between 1024 and 65535.")
    if type(assisted_questions) is not bool:
        raise PilotError("Assisted questions must be explicitly enabled.")
    if not isinstance(default_snapshot, str):
        raise PilotError("Default snapshot must be YYYY-MM-DD.")
    try:
        Question(question="Validate local snapshot", snapshot_date=default_snapshot)
    except ValueError:
        raise PilotError("Default snapshot must be YYYY-MM-DD.") from None
    app = create_web_app()
    origin = f"http://127.0.0.1:{port}"
    session_key = secrets.token_urlsafe(32)
    access_token = None
    capacity = BoundedSemaphore(1)
    acquire_token = acquire_token or acquire_access_token
    send_question = send_question or ask_api

    def require_session(request):
        cookie = request.cookies.get(COOKIE, "")
        if not cookie.isascii() or not secrets.compare_digest(cookie, session_key):
            raise HTTPException(401, "Open the local application to establish a session.")

    @app.middleware("http")
    async def loopback_boundary(request, call_next):
        if request.headers.get("host") != f"127.0.0.1:{port}":
            return JSONResponse({"detail": "Unrecognized local host."}, status_code=400)
        if request.method not in ("GET", "HEAD"):
            if (
                request.headers.get("origin") != origin
                or request.headers.get("X-Quartermaster-Local") != "1"
            ):
                return JSONResponse({"detail": "Same-origin local requests are required."}, status_code=403)
        response = await call_next(request)
        if request.url.path == "/" and response.status_code == 200:
            response.set_cookie(COOKIE, session_key, httponly=True, samesite="strict", path="/")
        return response

    @app.get("/web-config")
    def web_config():
        config = {"enabled": True, "mode": "local-pilot"}
        if assisted_questions:
            config.update(assisted_questions=True, default_snapshot=default_snapshot)
        return config

    @app.get("/healthz")
    def health():
        return {"status": "up"}

    @app.get("/local-session")
    def session_status(request: Request):
        require_session(request)
        return {"authenticated": access_token is not None}

    @app.post("/local-session/login")
    def login(request: Request):
        nonlocal access_token
        require_session(request)
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "A local sign-in or question is already running.")
        try:
            access_token = None
            token = acquire_token(tenant_id, client_id, api_client_id)
            if not isinstance(token, str) or not token:
                raise PilotError("No access token returned.")
            access_token = token
            return {"authenticated": True}
        except Exception:
            raise HTTPException(401, "Government browser sign-in was not completed.") from None
        finally:
            capacity.release()

    @app.post("/local-session/logout")
    def logout(request: Request):
        nonlocal access_token
        require_session(request)
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "A local sign-in or question is already running.")
        try:
            access_token = None
            return {"authenticated": False}
        finally:
            capacity.release()

    @app.post("/ask")
    def ask(body: Question, request: Request):
        nonlocal access_token
        require_session(request)
        if not body.question.strip():
            raise HTTPException(422, "Question must not be blank.")
        if not assisted_questions and (body.snapshot_date is not None or body.clarification_context):
            raise HTTPException(422, "Assisted questions are not enabled in this local runner.")
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "A local sign-in or question is already running.")
        try:
            if access_token is None:
                raise HTTPException(401, "Sign in with Government Entra first.")
            try:
                if assisted_questions:
                    result = send_question(
                        access_token, body.question, snapshot_date=body.snapshot_date or default_snapshot,
                        clarification_context=[turn.model_dump() for turn in body.clarification_context],
                    )
                else:
                    result = send_question(access_token, body.question)
                validate_answer(result, expected_agent_version)
                guidance = result.get("status") in ("clarification", "unsupported") and result.get("tool_result", "missing") is None
                if not guidance and not isinstance(result.get("tool_result"), dict):
                    raise PilotError("Evidence is missing.")
                return result
            except ApiError as error:
                if error.status == 401:
                    access_token = None
                status = error.status if error.status in (401, 403, 422, 429, 502, 503) else 502
                correlation = re.search(
                    r"Request ID: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
                    str(error), re.IGNORECASE,
                )
                detail = f"Hosted pilot returned HTTP {status}."
                if correlation:
                    detail += f" Request ID: {correlation[1]}"
                raise HTTPException(status, detail) from None
            except Exception:
                raise HTTPException(502, "The pilot did not return a valid answer. No automatic retry was made.") from None
        finally:
            capacity.release()

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant-id", default=os.environ.get("AZURE_GOV_TENANT_ID"))
    parser.add_argument("--client-id", default=os.environ.get("QUARTERMASTER_PILOT_CLIENT_ID"))
    parser.add_argument("--api-client-id", default=os.environ.get(
        "QUARTERMASTER_API_CLIENT_ID", os.environ.get("QUARTERMASTER_CLIENT_ID"),
    ))
    parser.add_argument("--expected-agent-version", default=os.environ.get("QUARTERMASTER_AGENT_VERSION", "3"))
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--assisted-questions", action="store_true", help="Enable only when the hosted API has a compatible assisted version.")
    parser.add_argument("--default-snapshot", default=DEFAULT_SNAPSHOT)
    args = parser.parse_args(argv)
    try:
        app = create_local_app(
            args.tenant_id, args.client_id, args.api_client_id,
            expected_agent_version=args.expected_agent_version, port=args.port,
            assisted_questions=args.assisted_questions, default_snapshot=args.default_snapshot,
        )
    except PilotError as error:
        parser.error(str(error))
    import uvicorn

    print(f"Open http://127.0.0.1:{args.port} and select Sign in.", flush=True)
    print("Local single-operator app; requests use the existing hosted pilot. Synthetic data only.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
