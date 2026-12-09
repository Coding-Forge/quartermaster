"""Authenticated synthetic pilot API. No local CLI/key fallback in hosted execution."""

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import re
import sys
from threading import BoundedSemaphore
from types import MappingProxyType
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException
import jwt
from pydantic import BaseModel, ConfigDict, Field, StrictStr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from program_exposure import (
    AccessPolicy, AGENT_NAME, GOVERNMENT_SCOPE, PROJECT_ENDPOINT, run_question,
)
from exposure import connect_with_token


LOGGER = logging.getLogger("quartermaster")
SQL_SCOPE = "https://database.usgovcloudapi.net/.default"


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

    def __post_init__(self):
        object.__setattr__(self, "tenant_id", guid(self.tenant_id))
        object.__setattr__(self, "audience", guid(self.audience))
        if not isinstance(self.allowed_client_ids, tuple) or not self.allowed_client_ids:
            raise ValueError("At least one trusted caller client ID is required.")
        clients = tuple(guid(value) for value in self.allowed_client_ids)
        object.__setattr__(self, "allowed_client_ids", clients)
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

    @classmethod
    def from_environment(cls):
        clients = json.loads(os.environ["QUARTERMASTER_ALLOWED_CLIENT_IDS"])
        if not isinstance(clients, list):
            raise ValueError("Allowed client IDs must be a JSON list.")
        return cls(
            tenant_id=os.environ["AZURE_GOV_TENANT_ID"],
            audience=os.environ["QUARTERMASTER_API_CLIENT_ID"],
            allowed_client_ids=tuple(clients),
            program_policies=json.loads(os.environ["QUARTERMASTER_PROGRAM_POLICIES"]),
            sql_schema=os.environ.get("QUARTERMASTER_SQL_SCHEMA", "dbo"),
            project_endpoint=os.environ.get("QUARTERMASTER_PROJECT_ENDPOINT", PROJECT_ENDPOINT),
            agent_name=os.environ.get("QUARTERMASTER_AGENT_NAME", AGENT_NAME),
            agent_version=os.environ["QUARTERMASTER_AGENT_VERSION"],
        )


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: StrictStr = Field(min_length=1, max_length=4000)


def authorize(authorization, settings, signing_keys):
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
    policy = settings.program_policies.get(subject)
    if policy is None:
        raise HTTPException(403, "No program access is configured for this caller.")
    return policy


def managed_answer(settings, policy, question):
    from azure.ai.projects import AIProjectClient
    from azure.identity import ManagedIdentityCredential, get_bearer_token_provider

    with ManagedIdentityCredential() as credential, AIProjectClient(
        endpoint=settings.project_endpoint, credential=credential,
        credential_scopes=[GOVERNMENT_SCOPE], retry_total=0,
        connection_timeout=15, read_timeout=60,
    ) as project:
        connection = connect_with_token(credential.get_token(SQL_SCOPE).token)
        try:
            with project.get_openai_client(
                api_key=get_bearer_token_provider(credential, GOVERNMENT_SCOPE),
                timeout=60, max_retries=0,
            ) as client:
                return run_question(
                    client, connection, policy, agent_name=settings.agent_name,
                    agent_version=settings.agent_version, question=question,
                )
        finally:
            connection.close()


def create_app(settings, *, signing_keys=None, answer_question=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if signing_keys is None:
        signing_keys = jwt.PyJWKClient(
            f"https://login.microsoftonline.us/{settings.tenant_id}/discovery/v2.0/keys",
            cache_jwk_set=True, lifespan=300, timeout=10,
        )
    answer_question = answer_question or managed_answer
    capacity = BoundedSemaphore(2)

    @app.get("/healthz")
    def health():
        return {"status": "up"}

    @app.post("/ask")
    def ask(body: Question, authorization: str | None = Header(default=None)):
        policy = authorize(authorization, settings, signing_keys)
        if not body.question.strip():
            raise HTTPException(422, "Question must not be blank.")
        if not capacity.acquire(blocking=False):
            raise HTTPException(429, "Pilot concurrency limit reached.")
        request_id = str(uuid4())
        try:
            result = answer_question(settings, policy, body.question)
            return {"request_id": request_id, **result}
        except Exception as error:
            LOGGER.warning("Request %s failed (%s).", request_id, type(error).__name__)
            raise HTTPException(503, f"Exposure service unavailable. Request ID: {request_id}") from None
        finally:
            capacity.release()

    return app


def create_app_from_environment():
    return create_app(Settings.from_environment())
