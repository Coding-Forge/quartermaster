"""Request-local Government Responses transport; disabled and unwired by default."""

import asyncio
from copy import deepcopy
from dataclasses import dataclass
import inspect
import json
import re

from jsonschema import Draft202012Validator, FormatChecker

from contracts.validate import SCHEMA
from async_planning import (
    MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, MAX_PLANNER_INPUT_BYTES,
    MAX_QUESTION_CHARACTERS, PlanningLimits, PlanningResponseError, PlanningTransportError,
    _INSTRUCTIONS, _INSTRUCTIONS_VERSION, _QUESTION, _size, normalize_response, wire_schema,
)


GOVERNMENT_AUTHORITY = "login.microsoftonline.us"
GOVERNMENT_SCOPE = "https://ai.azure.us/.default"
PROJECT_API_VERSION = "v1"
RESPONSES_API_VERSION = "v1"
_PROJECT_URL = re.compile(
    r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.services\.ai\.azure\.us"
    r"/api/projects/[A-Za-z0-9_][A-Za-z0-9_-]{0,127}"
)
_DEPLOYMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_AUTH_MODES = frozenset({"government-developer", "managed-identity"})


@dataclass(frozen=True)
class PlannerSettings:
    enabled: bool = False
    project_endpoint: str | None = None
    deployment: str | None = None
    auth_mode: str | None = None
    approved_project_endpoints: frozenset[str] = frozenset()

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError("Planner enabled must be an explicit boolean.")
        if not self.enabled:
            return
        if (
            not isinstance(self.approved_project_endpoints, frozenset)
            or not isinstance(self.project_endpoint, str)
            or not _PROJECT_URL.fullmatch(self.project_endpoint)
            or self.project_endpoint not in self.approved_project_endpoints
        ):
            raise ValueError("An exact operator-allowlisted Government project endpoint is required.")
        if not isinstance(self.deployment, str) or not _DEPLOYMENT.fullmatch(self.deployment):
            raise ValueError("One explicit approved deployment name is required.")
        if not isinstance(self.auth_mode, str) or self.auth_mode not in _AUTH_MODES:
            raise ValueError("One explicit Government developer or managed-identity credential mode is required.")

    @classmethod
    def from_environment(cls, environment, *, approved_project_endpoints=frozenset()):
        enabled = environment.get("ONTOLOGY_PLANNER_ENABLED", "false")
        if enabled not in ("true", "false"):
            raise ValueError("ONTOLOGY_PLANNER_ENABLED must be exactly true or false.")
        if enabled == "false":
            return cls()
        return cls(
            enabled=True, project_endpoint=environment.get("ONTOLOGY_PLANNER_PROJECT_ENDPOINT"),
            deployment=environment.get("ONTOLOGY_PLANNER_DEPLOYMENT"),
            auth_mode=environment.get("ONTOLOGY_PLANNER_AUTH_MODE"),
            approved_project_endpoints=approved_project_endpoints,
        )


def _object(properties):
    return {
        "type": "object", "properties": deepcopy(properties), "required": list(properties),
        "additionalProperties": False,
    }


def _projected_schema(stage):
    definitions = SCHEMA["$defs"]
    entity = _object({key: definitions["entityType"]["properties"][key] for key in (
        "id", "name", "description", "key", "properties",
    )})
    relation = _object({
        **{key: definitions["relationshipType"]["properties"][key] for key in (
            "id", "name", "description", "cardinality", "properties",
        )},
        "source": _object({"entity_type_id": {"$ref": "#/$defs/id"}}),
        "target": _object({"entity_type_id": {"$ref": "#/$defs/id"}}),
    })
    source = _object({
        "source_id": {"$ref": "#/$defs/id"}, "description": {"$ref": "#/$defs/text"},
        "snapshot": {"type": "string", "format": "date"},
        "supported_operations": {
            "type": "array", "minItems": 1, "uniqueItems": True,
            "items": {"const": "supplier_dependencies"},
        },
    })
    properties = {
        "question": {"type": "string", "minLength": 1, "maxLength": MAX_QUESTION_CHARACTERS},
    }
    if stage == "select_source":
        properties["sources"] = {"type": "array", "minItems": 1, "items": source}
    else:
        properties.update({
            "selected_source_id": {"$ref": "#/$defs/id"},
            "snapshot": {"type": "string", "format": "date"},
            "entity_types": {"type": "array", "minItems": 1, "items": entity},
            "relationship_types": {"type": "array", "minItems": 1, "items": relation},
        })
    return {**_object(properties), "$defs": deepcopy(definitions)}


def _sdk_arguments(settings, payload):
    _size(payload, MAX_PLANNER_INPUT_BYTES, "SDK input")
    if not isinstance(payload, dict) or set(payload) != {
        "instructions", "input", "text", "store", "tool_choice", "max_output_tokens",
    }:
        raise ValueError("Only the minimized planning request contract is accepted.")
    if (
        payload["instructions"] != _INSTRUCTIONS or payload["store"] is not False
        or payload["tool_choice"] != "none" or type(payload["max_output_tokens"]) is not int
        or payload["max_output_tokens"] != MAX_OUTPUT_TOKENS
    ):
        raise ValueError("Planning instructions and stateless request controls cannot be overridden.")
    stage = next((stage for stage in ("select_source", "plan") if json.dumps(
        payload["text"], sort_keys=True, allow_nan=False,
    ) == json.dumps({"format": {
        "type": "json_schema", "name": f"{_INSTRUCTIONS_VERSION}-{stage}",
        "strict": True, "schema": wire_schema(stage),
    }}, sort_keys=True, allow_nan=False)), None)
    if stage is None:
        raise ValueError("A fixed stage-specific planning wire schema is required.")
    data = payload["input"]
    if not Draft202012Validator(_projected_schema(stage), format_checker=FormatChecker()).is_valid(data):
        raise ValueError("Only the allowlisted logical planning projection is accepted.")
    if _QUESTION.fullmatch(data["question"]) is None:
        raise ValueError("Only the reviewed synthetic question shape is accepted by this unqualified adapter.")
    arguments = {**deepcopy(payload), "model": settings.deployment}
    arguments["input"] = json.dumps(data, allow_nan=False)
    _size(arguments, MAX_PLANNER_INPUT_BYTES, "serialized SDK input")
    return stage, arguments


class _ScopedCredential:
    def __init__(self, credential):
        self.credential = credential

    async def get_token(self, *scopes, **kwargs):
        if scopes != (GOVERNMENT_SCOPE,):
            raise PlanningTransportError("A non-Government token scope was rejected.")
        return await self.credential.get_token(*scopes, **kwargs)


class GovernmentPlanningTransport:
    """Caller owns approval and token qualification; factories must be explicit and asynchronous."""

    def __init__(
        self, settings, *, credential_factory=None, count_tokens=None,
        project_factory=None, token_provider_factory=None, http_client_factory=None, before_submit=None,
    ):
        if not isinstance(settings, PlannerSettings):
            raise ValueError("Explicit planner settings are required.")
        self.settings = settings
        self.credential_factory = credential_factory
        self.count_tokens = count_tokens
        self.project_factory = project_factory
        self.token_provider_factory = token_provider_factory
        self.http_client_factory = http_client_factory
        if before_submit is not None and not callable(before_submit):
            raise ValueError("An explicit synchronous submission gate is required.")
        self.before_submit = before_submit

    def _count_input_tokens(self, arguments):
        if not callable(self.count_tokens):
            raise ValueError("An explicitly qualified token counter is required.")
        try:
            tokens = self.count_tokens(deepcopy(arguments))
        except Exception:
            raise PlanningTransportError("The SDK token-count dependency failed; no retry.") from None
        if type(tokens) is not int or not 0 <= tokens <= MAX_INPUT_TOKENS:
            raise ValueError("The full SDK request requires a qualified count within 8192 input tokens.")
        return tokens

    def count_input_tokens(self, payload):
        if not self.settings.enabled:
            raise ValueError("The Government planning SDK adapter is disabled.")
        _, arguments = _sdk_arguments(self.settings, payload)
        return self._count_input_tokens(arguments)

    async def __call__(self, payload, *, connect_timeout, read_timeout):
        if not self.settings.enabled:
            raise ValueError("The Government planning SDK adapter is disabled.")
        if not callable(self.credential_factory) or not callable(self.count_tokens):
            raise ValueError("Explicit approved async credential factory and qualified token counter are required.")
        limits = PlanningLimits(connect_seconds=connect_timeout, read_seconds=read_timeout)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + limits.read_seconds
        stage, arguments = _sdk_arguments(self.settings, payload)
        self._count_input_tokens(arguments)
        if self.before_submit is not None:
            admitted = self.before_submit(stage, deepcopy(arguments))
            if admitted is not None:
                if inspect.iscoroutine(admitted):
                    admitted.close()
                raise PlanningTransportError("The submission gate must return synchronously without a value.")
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        if loop.time() >= deadline:
            raise TimeoutError("The Government planning SDK call deadline expired.")
        endpoint = self.settings.project_endpoint
        base_url = f"{endpoint}/openai/{RESPONSES_API_VERSION}"
        response_url = f"{base_url}/responses"

        async def approve_request(request):
            if request.method != "POST" or str(request.url) != response_url:
                raise PlanningTransportError("An unapproved SDK request destination was rejected.")

        async def reject_redirect(response):
            if 300 <= response.status_code < 400:
                raise PlanningTransportError("SDK redirects are not approved.")

        try:
            async with asyncio.timeout_at(deadline) as timeout:
                import httpx
                from azure.ai.projects.aio import AIProjectClient
                from azure.identity.aio import get_bearer_token_provider

                project_factory = self.project_factory or AIProjectClient
                token_provider_factory = self.token_provider_factory or get_bearer_token_provider
                http_factory = self.http_client_factory or httpx.AsyncClient
                client_timeout = httpx.Timeout(
                    limits.read_seconds, connect=limits.connect_seconds,
                    pool=limits.connect_seconds, write=limits.read_seconds,
                )
                async with self.credential_factory(
                    auth_mode=self.settings.auth_mode, authority=GOVERNMENT_AUTHORITY,
                ) as credential:
                    if not inspect.iscoroutinefunction(getattr(credential, "get_token", None)):
                        raise PlanningTransportError("An explicit async token credential is required; no API keys.")
                    scoped = _ScopedCredential(credential)
                    provider = token_provider_factory(scoped, GOVERNMENT_SCOPE)
                    if not inspect.iscoroutinefunction(provider):
                        raise PlanningTransportError("An async Government bearer provider is required; no API keys.")
                    async with project_factory(
                        endpoint=endpoint, credential=scoped, credential_scopes=[GOVERNMENT_SCOPE],
                        api_version=PROJECT_API_VERSION, allow_preview=False, retry_total=0, logging_enable=False,
                        connection_timeout=limits.connect_seconds, read_timeout=limits.read_seconds,
                    ) as project, http_factory(
                        timeout=client_timeout, follow_redirects=False, trust_env=False,
                        event_hooks={"request": [approve_request], "response": [reject_redirect]},
                    ) as http_client, project.get_openai_client(
                        base_url=base_url, api_key=provider,
                        timeout=client_timeout, max_retries=0, http_client=http_client,
                    ) as client:
                        response = await client.responses.create(**arguments)
                        envelope = response.model_dump(mode="json")
        except TimeoutError:
            raise TimeoutError("The Government planning SDK call deadline expired.") from None
        except (asyncio.CancelledError, PlanningTransportError):
            raise
        except Exception:
            raise PlanningTransportError("The Government planning SDK dependency failed; no retry.") from None
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        if timeout.expired() or loop.time() >= deadline:
            raise TimeoutError("The Government planning SDK call deadline expired.")
        try:
            normalize_response(stage, envelope)
        except PlanningResponseError:
            raise
        except ValueError as error:
            raise PlanningResponseError(str(error)) from None
        return envelope
