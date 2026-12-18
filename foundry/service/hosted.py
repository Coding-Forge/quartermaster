"""Authenticated synthetic pilot API. No local CLI/key fallback in hosted execution."""

from dataclasses import dataclass
from datetime import date
import json
import logging
import os
from pathlib import Path
import re
import sys
from threading import BoundedSemaphore
from types import MappingProxyType
from uuid import UUID, uuid4
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
import jwt
import pyodbc
from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from program_exposure import (
    AccessPolicy, AGENT_NAME, GOVERNMENT_SCOPE, PROJECT_ENDPOINT, run_question,
)
from exposure import ExposureError, connect_with_token, require
from material_readiness import get_material_readiness
from assisted_questions import DEFAULT_SNAPSHOT, QuestionAccessError, run_assisted_question
from delegated_chat import HostedChatSettings, settings_from_environment as chat_settings_from_environment
from delegated_identity import (
    Caller,
    CallerNotApproved, CredentialUnavailable, DelegationUnavailable, InvalidAssertion,
    ProbeError, ReauthenticationRequired,
    exchange_token, sql_error_codes, validate_assertion,
)
from delegated_probe import (
    HostedProbeSettings, run_hosted_probe, settings_from_environment,
    vault_certificate_credential,
)
from exploration import (
    MAX_SQL_LENGTH, ExplorationSettings, UnsupportedQuery, explore,
    settings_from_environment as exploration_settings_from_environment,
)
from exploration_questions import ExplorationPlanError, explore_question
from question_routing import GUIDANCE, RoutingPlanError, available_capabilities, route_question


LOGGER = logging.getLogger("quartermaster")


def backend_diagnostics(error):
    if not isinstance(error, pyodbc.Error):
        return "sqlstate=unknown native_codes=none indicators=none"
    state = error.args[0] if error.args else None
    state = state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"
    message = " ".join(value[:16000] for value in error.args[1:] if isinstance(value, str))
    codes = sorted(set(re.findall(r"\((-?[0-9]{1,10})\)", message)))[:10]
    indicators = [
        label for text, label in (
            ("login failed", "login_failed"),
            ("token is expired", "token_expired"),
            ("cannot open database", "database_unavailable"),
            ("permission was denied", "permission_denied"),
            ("not authorized", "not_authorized"),
            ("timeout", "timeout"),
            ("certificate verify failed", "certificate_validation_failed"),
            ("server is not found", "server_not_found"),
            ("can't open lib", "driver_unavailable"),
        ) if text in message.lower()
    ]
    return (
        f"sqlstate={state} native_codes={','.join(codes) or 'none'} "
        f"indicators={','.join(indicators) or 'none'}"
    )


def guid(value):
    if not isinstance(value, str):
        raise ValueError("Expected a GUID.")
    parsed = str(UUID(value))
    if parsed != value.lower():
        raise ValueError("Expected a canonical GUID.")
    return parsed


@dataclass(frozen=True)
class Settings:
    tenant_id: str
    audience: str
    allowed_client_ids: tuple
    program_policies: object
    sql_schema: str = "dbo"
    project_endpoint: str = PROJECT_ENDPOINT
    agent_name: str = AGENT_NAME
    agent_version: str = "1"
    web_client_id: str | None = None
    material_readiness_enabled: bool = False
    assisted_agent_version: str | None = None
    default_snapshot: str = DEFAULT_SNAPSHOT
    delegated_probe: HostedProbeSettings | None = None
    delegated_chat: HostedChatSettings | None = None
    exploration: ExplorationSettings | None = None
    exploration_check_enabled: bool = False
    exploration_model_deployment: str | None = None
    source_catalog_enabled: bool = False

    def __post_init__(self):
        if type(self.source_catalog_enabled) is not bool:
            raise ValueError("Source catalog must be explicitly enabled or disabled.")
        if type(self.material_readiness_enabled) is not bool:
            raise ValueError("Material readiness must be explicitly enabled or disabled.")
        if type(self.exploration_check_enabled) is not bool:
            raise ValueError("The exploration check must be explicitly enabled or disabled.")
        if self.exploration_model_deployment is not None and (
            not isinstance(self.exploration_model_deployment, str)
            or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", self.exploration_model_deployment)
        ):
            raise ValueError("Set an explicit exploration model deployment name.")
        object.__setattr__(self, "tenant_id", guid(self.tenant_id))
        object.__setattr__(self, "audience", guid(self.audience))
        if not isinstance(self.allowed_client_ids, tuple) or not self.allowed_client_ids:
            raise ValueError("At least one trusted caller client ID is required.")
        clients = tuple(guid(value) for value in self.allowed_client_ids)
        object.__setattr__(self, "allowed_client_ids", clients)
        if self.web_client_id is not None:
            object.__setattr__(self, "web_client_id", guid(self.web_client_id))
            if self.web_client_id not in clients:
                raise ValueError("The browser client must be an approved API caller.")
        if not isinstance(self.program_policies, dict) or not self.program_policies:
            raise ValueError("Server-controlled per-user program policies are required.")
        policies = {}
        for subject, programs in self.program_policies.items():
            if not isinstance(programs, (list, tuple)):
                raise ValueError("Each user policy must be a program list.")
            policy = AccessPolicy(tuple(programs), self.sql_schema)
            policies[guid(subject)] = policy
        object.__setattr__(self, "program_policies", MappingProxyType(policies))
        if not re.fullmatch(r"https://[A-Za-z0-9-]+\.services\.ai\.azure\.us/api/projects/[A-Za-z0-9_-]+", self.project_endpoint):
            raise ValueError("Government Foundry project endpoint required.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.agent_name) or not re.fullmatch(r"[0-9]{1,10}", self.agent_version):
            raise ValueError("An explicit agent name and numeric version are required.")
        if self.assisted_agent_version is not None and (
            not re.fullmatch(r"[0-9]{1,10}", self.assisted_agent_version)
            or self.assisted_agent_version == self.agent_version
        ):
            raise ValueError("Pin a separate numeric assisted agent version.")
        if date.fromisoformat(self.default_snapshot).isoformat() != self.default_snapshot:
            raise ValueError("Default snapshot must be YYYY-MM-DD.")
        if self.delegated_probe is not None and (
            not isinstance(self.delegated_probe, HostedProbeSettings)
            or self.delegated_probe.tenant_id != self.tenant_id
            or self.delegated_probe.api_client_id == self.audience
        ):
            raise ValueError("The delegated probe must use a separate API audience in the same tenant.")
        if self.delegated_chat is not None and (
            not isinstance(self.delegated_chat, HostedChatSettings)
            or self.delegated_chat.tenant_id != self.tenant_id
            or self.delegated_chat.api_client_id != self.audience
        ):
            raise ValueError("Delegated chat must use this hosted API audience in the same tenant.")
        if self.exploration is not None and (
            not isinstance(self.exploration, ExplorationSettings)
            or self.exploration.tenant_id != self.tenant_id
            or self.exploration.api_client_id != self.audience
        ):
            raise ValueError("Exploration must use this hosted API audience in the same tenant.")

    @classmethod
    def from_environment(cls):
        clients = json.loads(os.environ["QUARTERMASTER_ALLOWED_CLIENT_IDS"])
        if not isinstance(clients, list):
            raise ValueError("Allowed client IDs must be a JSON list.")
        material_enabled = os.environ.get("QUARTERMASTER_MATERIAL_READINESS_ENABLED", "false")
        if material_enabled not in ("true", "false"):
            raise ValueError("QUARTERMASTER_MATERIAL_READINESS_ENABLED must be true or false.")
        exploration_check_enabled = os.environ.get("QUARTERMASTER_EXPLORATION_CHECK_ENABLED", "false")
        if exploration_check_enabled not in ("true", "false"):
            raise ValueError("QUARTERMASTER_EXPLORATION_CHECK_ENABLED must be true or false.")
        source_catalog_enabled = os.environ.get("QUARTERMASTER_SOURCE_CATALOG_ENABLED", "false")
        if source_catalog_enabled not in ("true", "false"):
            raise ValueError("QUARTERMASTER_SOURCE_CATALOG_ENABLED must be true or false.")
        return cls(
            tenant_id=os.environ["AZURE_GOV_TENANT_ID"],
            audience=os.environ["QUARTERMASTER_API_CLIENT_ID"],
            allowed_client_ids=tuple(clients),
            program_policies=json.loads(os.environ["QUARTERMASTER_PROGRAM_POLICIES"]),
            sql_schema=os.environ.get("QUARTERMASTER_SQL_SCHEMA", "dbo"),
            project_endpoint=os.environ.get("QUARTERMASTER_PROJECT_ENDPOINT", PROJECT_ENDPOINT),
            agent_name=os.environ.get("QUARTERMASTER_AGENT_NAME", AGENT_NAME),
            agent_version=os.environ["QUARTERMASTER_AGENT_VERSION"],
            web_client_id=os.environ.get("QUARTERMASTER_WEB_CLIENT_ID"),
            material_readiness_enabled=material_enabled == "true",
            assisted_agent_version=os.environ.get("QUARTERMASTER_ASSISTED_AGENT_VERSION"),
            default_snapshot=os.environ.get("QUARTERMASTER_DEFAULT_SNAPSHOT", DEFAULT_SNAPSHOT),
            delegated_probe=settings_from_environment(os.environ["AZURE_GOV_TENANT_ID"]),
            delegated_chat=chat_settings_from_environment(
                os.environ["AZURE_GOV_TENANT_ID"], os.environ["QUARTERMASTER_API_CLIENT_ID"],
            ),
            exploration=exploration_settings_from_environment(
                os.environ["AZURE_GOV_TENANT_ID"], os.environ["QUARTERMASTER_API_CLIENT_ID"],
            ),
            exploration_check_enabled=exploration_check_enabled == "true",
            exploration_model_deployment=os.environ.get("QUARTERMASTER_EXPLORATION_MODEL_DEPLOYMENT"),
            source_catalog_enabled=source_catalog_enabled == "true",
        )


class ClarificationTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: Annotated[StrictStr, Field(min_length=1, max_length=4000)]


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: StrictStr = Field(min_length=1, max_length=4000)
    snapshot_date: StrictStr | None = None
    clarification_context: list[ClarificationTurn] = Field(default_factory=list, max_length=6)

    @field_validator("snapshot_date")
    @classmethod
    def valid_snapshot(cls, value):
        if value is not None and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Snapshot must be YYYY-MM-DD.")
        return value


class DelegatedProbeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["evidence", "restricted_view"] = "evidence"


class ExplorationQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sql: StrictStr = Field(min_length=1, max_length=MAX_SQL_LENGTH)


class ExplorationQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: StrictStr = Field(min_length=1, max_length=1000)


def authenticate(authorization, settings, signing_keys):
    if not isinstance(authorization, str) or len(authorization) > 16384:
        raise HTTPException(401, "A Government Entra bearer token is required.")
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(401, "A Government Entra bearer token is required.")
    try:
        key = signing_keys.get_signing_key_from_jwt(parts[1]).key
        claims = jwt.decode(
            parts[1], key, algorithms=["RS256"], audience=settings.audience,
            issuer=f"https://login.microsoftonline.us/{settings.tenant_id}/v2.0",
            leeway=30,
            options={"require": ["exp", "nbf", "iat", "aud", "iss", "tid", "oid", "azp", "scp", "ver"]},
        )
        if (
            claims["ver"] != "2.0"
            or guid(claims["tid"]) != settings.tenant_id
            or guid(claims["azp"]) not in settings.allowed_client_ids
            or not isinstance(claims["scp"], str)
            or "access_as_user" not in claims["scp"].split()
        ):
            raise ValueError("Invalid delegated token.")
        subject = guid(claims["oid"])
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise HTTPException(401, "Bearer token validation failed.") from None
    return Caller(subject, parts[1])


def authorize(authorization, settings, signing_keys, *, include_caller=False):
    caller = authenticate(authorization, settings, signing_keys)
    policy = settings.program_policies.get(caller.object_id)
    if policy is None:
        raise HTTPException(403, "No program access is configured for this caller.")
    return (policy, caller) if include_caller else policy


def managed_answer(settings, policy, question, *, caller=None, snapshot_date=None, clarification_context=()):
    if settings.delegated_chat is None:
        raise ValueError("Fabric SQL requires delegated chat configuration.")
    if not isinstance(caller, Caller):
        raise ValueError("Delegated chat requires the validated caller assertion.")
    from azure.ai.projects import AIProjectClient
    from azure.identity import ManagedIdentityCredential, get_bearer_token_provider

    with ManagedIdentityCredential() as credential, AIProjectClient(
        endpoint=settings.project_endpoint, credential=credential,
        credential_scopes=[GOVERNMENT_SCOPE], retry_total=0,
        connection_timeout=15, read_timeout=60,
    ) as project:
        connection = None

        def sql_connection():
            nonlocal connection
            if connection is None:
                chat = settings.delegated_chat
                secret = vault_certificate_credential(chat)
                token = exchange_token(caller, chat, secret)
                connection = connect_with_token(
                    token, server=chat.sql_server, database=chat.sql_database,
                )
            return connection

        try:
            with project.get_openai_client(
                api_key=get_bearer_token_provider(credential, GOVERNMENT_SCOPE),
                timeout=60, max_retries=0,
            ) as client:
                if settings.assisted_agent_version is not None:
                    result = run_assisted_question(
                        client, sql_connection, policy, agent_name=settings.agent_name,
                        agent_version=settings.assisted_agent_version, question=question,
                        snapshot_date=snapshot_date or settings.default_snapshot,
                        clarification_context=clarification_context,
                    )
                else:
                    result = run_question(
                        client, sql_connection(), policy, agent_name=settings.agent_name,
                        agent_version=settings.agent_version, question=question,
                    )
                evidence = result.get("tool_result")
                if settings.material_readiness_enabled and isinstance(evidence, dict) and "programs" in evidence:
                    evidence_policy = policy
                    if settings.assisted_agent_version is not None:
                        scope = evidence["authorized_program_scope"]
                        require(set(scope) <= set(policy.allowed_program_ids), "Enrichment scope exceeds caller policy.")
                        evidence_policy = AccessPolicy(tuple(scope), policy.sql_schema)
                    result = {**result, "material_readiness": get_material_readiness(
                        sql_connection(), evidence_policy, exposure=evidence,
                    )}
                if len(json.dumps(result).encode("utf-8")) > 120000:
                    raise ValueError("Response exceeds the pilot response limit.")
                return result
        finally:
            if connection is not None:
                connection.close()


def create_web_app():
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    web_root = Path(__file__).parent / "web" / "dist"
    app.mount("/assets", StaticFiles(directory=web_root / "assets", check_dir=False), name="assets")

    @app.middleware("http")
    async def response_headers(request, call_next):
        response = await call_next(request)
        is_bridge = request.url.path == "/auth/redirect"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "SAMEORIGIN" if is_bridge else "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self' https://login.microsoftonline.us; "
            "frame-src 'self' https://login.microsoftonline.us; "
            "img-src 'self' data:; base-uri 'none'; form-action 'none'; "
            + ("frame-ancestors 'self'" if is_bridge else "frame-ancestors 'none'")
        )
        return response

    def web_file(relative_path):
        path = web_root / relative_path
        if not path.is_file():
            raise HTTPException(404, "Web UI assets have not been built.")
        return FileResponse(path)

    @app.get("/")
    def web():
        return web_file("index.html")

    @app.get("/auth/redirect")
    def auth_redirect():
        return web_file("auth/redirect/index.html")

    return app


def create_app(
    settings, *, signing_keys=None, answer_question=None, delegated_runner=None,
    source_catalog_factory=None, source_model=None, question_router=None,
):
    if settings.source_catalog_enabled and source_catalog_factory is None:
        from source_catalog import configuration_from_environment, create_source_catalog_session
        configuration_from_environment()
        if settings.delegated_chat is None or settings.exploration_model_deployment is None:
            raise ValueError("Source catalog requires existing delegated identity and an explicit model deployment.")
        source_catalog_factory = create_source_catalog_session
    app = create_web_app()

    @app.get("/web-config")
    def web_config():
        if settings.web_client_id is None:
            return {"enabled": False}
        config = {
            "enabled": True,
            "tenant_id": settings.tenant_id,
            "client_id": settings.web_client_id,
            "api_scope": f"api://{settings.audience}/access_as_user",
        }
        if settings.assisted_agent_version is not None:
            config.update(assisted_questions=True, default_snapshot=settings.default_snapshot)
        if settings.exploration is not None and settings.exploration_check_enabled:
            config["exploration_check"] = True
        if settings.exploration is not None and settings.exploration_model_deployment is not None:
            config["exploration_questions"] = True
            config["question_routing"] = True
        if settings.source_catalog_enabled:
            config["question_routing"] = True
        return config

    if signing_keys is None:
        signing_keys = jwt.PyJWKClient(
            f"https://login.microsoftonline.us/{settings.tenant_id}/discovery/v2.0/keys",
            cache_jwk_set=True, lifespan=300, timeout=10,
        )
    answer_question = answer_question or managed_answer
    capacity = BoundedSemaphore(2)
    pyodbc.pooling = False

    if settings.delegated_probe is not None:
        delegated_runner = delegated_runner or run_hosted_probe

        @app.post("/delegated-probe")
        def delegated_probe(body: DelegatedProbeRequest, authorization: str | None = Header(default=None)):
            if not isinstance(authorization, str) or len(authorization) > 16384:
                raise HTTPException(401, "A Government Entra bearer token is required.")
            parts = authorization.split()
            if len(parts) != 2 or parts[0].lower() != "bearer":
                raise HTTPException(401, "A Government Entra bearer token is required.")
            try:
                caller = validate_assertion(parts[1], settings.delegated_probe, signing_keys)
            except InvalidAssertion:
                raise HTTPException(401, "Bearer token validation failed.") from None
            except CallerNotApproved:
                raise HTTPException(403, "This account is not approved for the delegated probe.") from None
            if not capacity.acquire(blocking=False):
                raise HTTPException(429, "Pilot concurrency limit reached.")
            request_id = str(uuid4())
            try:
                result = delegated_runner(
                    settings.delegated_probe, caller, restricted_view=body.mode == "restricted_view",
                )
                return {"request_id": request_id, **result}
            except ReauthenticationRequired:
                raise HTTPException(401, f"Delegation requires consent or reauthentication. Request ID: {request_id}") from None
            except (CredentialUnavailable, DelegationUnavailable):
                raise HTTPException(503, f"Delegated identity service unavailable. Request ID: {request_id}") from None
            except pyodbc.Error as error:
                state, codes = sql_error_codes(error)
                LOGGER.warning("Delegated request %s failed: %s.", request_id, backend_diagnostics(error))
                if (state == "28000" and "18456" in codes) or (state == "42000" and {"229", "373"}.intersection(codes)):
                    raise HTTPException(403, f"Fabric SQL rejected this delegated request. Request ID: {request_id}") from None
                raise HTTPException(503, f"Delegated SQL service unavailable. Request ID: {request_id}") from None
            except ProbeError:
                raise HTTPException(502, f"The delegated probe could not verify a result. Request ID: {request_id}") from None
            except Exception:
                LOGGER.warning("Delegated request %s failed.", request_id)
                raise HTTPException(503, f"Delegated identity service unavailable. Request ID: {request_id}") from None
            finally:
                capacity.release()

    if settings.exploration is not None:
        exploration_capacity = BoundedSemaphore(2)

        def run_exploration(authorization, sql=None, *, question=None):
            caller = authenticate(authorization, settings, signing_keys)
            if caller.object_id not in settings.exploration.allowed_user_ids:
                raise HTTPException(403, "This account is not approved for exploration.")
            if question is not None and not question.strip():
                raise HTTPException(422, "Exploration question must not be blank.")
            if not exploration_capacity.acquire(blocking=False):
                raise HTTPException(429, "Exploration concurrency limit reached.")
            request_id = str(uuid4())
            try:
                result = (
                    explore(settings.exploration, caller, sql) if question is None
                    else explore_question(settings, caller, question)
                )
                return {"request_id": request_id, **result}
            except UnsupportedQuery:
                raise HTTPException(422, "Query is outside the supported exploration contract.") from None
            except ExplorationPlanError:
                LOGGER.warning("Exploration request %s did not produce a verified result.", request_id)
                raise HTTPException(502, f"The exploration service could not verify an answer. Request ID: {request_id}") from None
            except ReauthenticationRequired:
                raise HTTPException(401, f"Delegation requires consent or reauthentication. Request ID: {request_id}") from None
            except pyodbc.Error as error:
                state, codes = sql_error_codes(error)
                LOGGER.warning("Exploration request %s failed: %s.", request_id, backend_diagnostics(error))
                if (state == "28000" and "18456" in codes) or (state == "42000" and {"229", "373"}.intersection(codes)):
                    raise HTTPException(403, f"Fabric SQL rejected this delegated request. Request ID: {request_id}") from None
                raise HTTPException(503, f"Exploration service unavailable. Request ID: {request_id}") from None
            except Exception:
                LOGGER.warning("Exploration request %s failed.", request_id)
                raise HTTPException(503, f"Exploration service unavailable. Request ID: {request_id}") from None
            finally:
                exploration_capacity.release()

        @app.get("/exploration/schema")
        def exploration_schema(authorization: str | None = Header(default=None)):
            return run_exploration(authorization)

        @app.post("/exploration/query")
        def exploration_query(body: ExplorationQuery, authorization: str | None = Header(default=None)):
            return run_exploration(authorization, body.sql)

        if settings.exploration_model_deployment is not None:
            @app.post("/exploration/ask")
            def exploration_ask(body: ExplorationQuestion, authorization: str | None = Header(default=None)):
                return run_exploration(authorization, question=body.question)

    @app.get("/healthz")
    def health():
        return {"status": "up"}

    @app.post("/ask")
    def ask(body: Question, authorization: str | None = Header(default=None)):
        policy, caller = authorize(authorization, settings, signing_keys, include_caller=True)
        if not body.question.strip():
            raise HTTPException(422, "Question must not be blank.")
        if settings.assisted_agent_version is None and (body.snapshot_date is not None or body.clarification_context):
            raise HTTPException(422, "Assisted questions are not enabled on this deployment.")
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "Pilot concurrency limit reached.")
        request_id = str(uuid4())
        try:
            answer_kwargs = {"caller": caller}
            if settings.assisted_agent_version is not None:
                result = answer_question(
                    settings, policy, body.question,
                    snapshot_date=body.snapshot_date or settings.default_snapshot,
                    clarification_context=[turn.model_dump() for turn in body.clarification_context],
                    **answer_kwargs,
                )
            else:
                result = answer_question(settings, policy, body.question, **answer_kwargs)
            return {"request_id": request_id, **result}
        except QuestionAccessError:
            raise HTTPException(403, f"The requested program is not authorized for your account. Request ID: {request_id}") from None
        except ReauthenticationRequired:
            raise HTTPException(401, f"Delegation requires consent or reauthentication. Request ID: {request_id}") from None
        except (CredentialUnavailable, DelegationUnavailable):
            raise HTTPException(503, f"Delegated identity service unavailable. Request ID: {request_id}") from None
        except pyodbc.Error as error:
            state, codes = sql_error_codes(error)
            LOGGER.warning(
                "Request %s failed (%s): %s.",
                request_id, type(error).__name__, backend_diagnostics(error),
            )
            if (
                (state == "28000" and "18456" in codes)
                or (state == "42000" and {"229", "373"}.intersection(codes))
            ):
                raise HTTPException(403, f"Fabric SQL rejected this delegated request. Request ID: {request_id}") from None
            raise HTTPException(503, f"Evidence service unavailable. Request ID: {request_id}") from None
        except Exception as error:
            LOGGER.warning(
                "Request %s failed (%s): %s.",
                request_id, type(error).__name__, backend_diagnostics(error),
            )
            if isinstance(error, ExposureError):
                raise HTTPException(
                    502, f"The service could not verify an answer. No unverified data was returned. Request ID: {request_id}",
                ) from None
            raise HTTPException(503, f"Evidence service unavailable. Request ID: {request_id}") from None
        finally:
            capacity.release()

    if settings.source_catalog_enabled:
        from source_catalog import SourceCatalogQuestionResponse, SourceRequestError, run_catalog_question
        from source_dependencies import SourceAdmissionError, SourceStaleError

        source_capacity = BoundedSemaphore(2)

        def source_detail(code, request_id):
            return {"code": code, "request_id": request_id}

        async def source_caller(request: Request, authorization: str | None = Header(default=None)):
            request.state.source_request_id = str(uuid4())
            try:
                return await run_in_threadpool(authenticate, authorization, settings, signing_keys)
            except HTTPException as error:
                raise HTTPException(
                    error.status_code, source_detail("authentication_required", request.state.source_request_id),
                ) from None

        app.state.source_catalog_caller_dependency = source_caller

        @app.exception_handler(RequestValidationError)
        async def source_validation_error(request: Request, error: RequestValidationError):
            if request.url.path == "/questions":
                return JSONResponse(status_code=422, content={"detail": source_detail(
                    "invalid_request", getattr(request.state, "source_request_id", str(uuid4())),
                )})
            from fastapi.exception_handlers import request_validation_exception_handler
            return await request_validation_exception_handler(request, error)

        @app.post("/questions")
        async def catalog_question(
            body: Question, request: Request, caller: Caller = Depends(source_caller),
        ):
            request_id = getattr(request.state, "source_request_id", str(uuid4()))
            if not body.question.strip():
                raise HTTPException(422, source_detail("invalid_request", request_id))
            if not source_capacity.acquire(blocking=False):
                raise HTTPException(429, source_detail("source_catalog_busy", request_id))
            try:
                authorization = "Bearer " + caller.assertion
                context = [turn.model_dump() for turn in body.clarification_context]
                user_question = "\n".join(
                    [turn["content"] for turn in context if turn["role"] == "user"] + [body.question],
                )

                def supply_chain():
                    supply_body = body
                    if settings.assisted_agent_version is None:
                        if len(user_question) > 4000:
                            raise HTTPException(422, source_detail("invalid_request", request_id))
                        supply_body = body.model_copy(update={
                            "question": user_question, "clarification_context": [],
                        })
                    return ask(supply_body, authorization)

                def exploration():
                    if len(user_question) > 1000:
                        raise HTTPException(422, source_detail("invalid_request", request_id))
                    return {
                        **run_exploration(authorization, question=user_question),
                        "tool_result": None,
                    }

                result = await run_in_threadpool(
                    run_catalog_question, settings, caller, body,
                    session_factory=source_catalog_factory, model_call=source_model,
                    router=question_router, supply_chain=supply_chain,
                    exploration=exploration,
                )
                result = {**result, "request_id": request_id}
                if (
                    result.get("routing", {}).get("workflow") == "source_catalog"
                    and result.get("status") in ("answered", "no_matching_authorized_evidence")
                ):
                    return SourceCatalogQuestionResponse.model_validate(result).model_dump(mode="json")
                return result
            except SourceStaleError:
                raise HTTPException(409, source_detail("source_catalog_stale", request_id)) from None
            except SourceAdmissionError:
                raise HTTPException(403, source_detail("source_not_admitted", request_id)) from None
            except SourceRequestError:
                raise HTTPException(422, source_detail("invalid_request", request_id)) from None
            except ReauthenticationRequired:
                raise HTTPException(401, source_detail("reauthentication_required", request_id)) from None
            except pyodbc.Error as error:
                state, codes = sql_error_codes(error)
                denied = (
                    (state == "28000" and "18456" in codes)
                    or (state == "42000" and bool({"229", "373"}.intersection(codes)))
                )
                raise HTTPException(
                    403 if denied else 503,
                    source_detail("source_access_denied" if denied else "source_backend_unavailable", request_id),
                ) from None
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(503, source_detail("source_backend_unavailable", request_id)) from None
            finally:
                source_capacity.release()

    elif settings.exploration is not None and settings.exploration_model_deployment is not None:
        routing_capacity = BoundedSemaphore(2)

        @app.post("/questions")
        def routed_question(body: Question, authorization: str | None = Header(default=None)):
            caller = authenticate(authorization, settings, signing_keys)
            capabilities = available_capabilities(settings, caller.object_id)
            if not capabilities:
                raise HTTPException(403, "No question capabilities are configured for this caller.")
            if not body.question.strip():
                raise HTTPException(422, "Question must not be blank.")
            if not routing_capacity.acquire(blocking=False):
                raise HTTPException(429, "Question routing is busy.")
            request_id = str(uuid4())
            context = [turn.model_dump() for turn in body.clarification_context]
            try:
                route = route_question(settings, body.question, context, capabilities)
                permitted = {capability.route: capability for capability in capabilities}
                if route not in permitted and route not in GUIDANCE:
                    raise RoutingPlanError()
                if route == "clarify_source" and len(permitted) < 2:
                    raise RoutingPlanError()
            except RoutingPlanError:
                LOGGER.warning("Routing request %s did not produce a verified route.", request_id)
                raise HTTPException(502, f"The service could not verify a route. Request ID: {request_id}") from None
            except Exception:
                LOGGER.warning("Routing request %s failed.", request_id)
                raise HTTPException(503, f"Question routing is unavailable. Request ID: {request_id}") from None
            finally:
                routing_capacity.release()
            if route in GUIDANCE:
                answer = GUIDANCE[route]
                if route == "unsupported":
                    answer += ", ".join(capability.title for capability in capabilities) + "."
                return {
                    "request_id": request_id, "tool_result": None,
                    "status": "unsupported" if route == "unsupported" else "clarification",
                    "answer": answer,
                    "routing": {"workflow": route, "source_scope": None},
                }
            capability = permitted[route]
            routing = {"workflow": route, "source_scope": capability.source_scope}
            user_question = "\n".join(
                turn["content"] for turn in context if turn["role"] == "user"
            )
            user_question = "\n".join(filter(None, (user_question, body.question)))
            if route == "exploration":
                if len(user_question) > 1000:
                    return {
                        "request_id": request_id, "status": "unsupported", "tool_result": None,
                        "answer": "Please start a new question with the complete recorded-data request in at most 1,000 characters.",
                        "evidence": None, "routing": routing,
                    }
                result = run_exploration(authorization, question=user_question)
                return {**result, "tool_result": None, "routing": routing}
            if settings.assisted_agent_version is None:
                if len(user_question) > 4000:
                    raise HTTPException(422, "Please start a new question in at most 4,000 characters.")
                body = body.model_copy(update={"question": user_question, "clarification_context": []})
            return {**ask(body, authorization), "routing": routing}

    return app


def create_app_from_environment():
    settings = Settings.from_environment()
    return create_app(settings)
