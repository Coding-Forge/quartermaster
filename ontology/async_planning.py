"""Default-off governed async planning core; no SDK, evidence execution or runtime entry point."""

import asyncio
from copy import deepcopy
from dataclasses import dataclass
import inspect
import json
import math
import re

from jsonschema import Draft202012Validator

from local_planning import (
    MAX_PLANNER_INPUT_BYTES, MAX_PLANNER_OUTPUT_BYTES, MAX_QUESTION_CHARACTERS,
    _INSTRUCTIONS, _PLAN_SCHEMA, _PLAN_VALIDATOR, _SELECT_SCHEMA, _size,
)
from local_tools import call_tool
from publication import WorkflowConflict


MAX_INPUT_TOKENS = 8192
MAX_OUTPUT_TOKENS = 1024
_QUESTION = re.compile(r"Which programs depend on (DEMO-SUP-[0-9]{3,8})\?")
_INSTRUCTIONS_VERSION = "mock-planning-v1"
_PROPERTY_FIELDS = ("id", "name", "description", "data_type", "nullable", "unit", "null_semantics")


class PlanningResponseError(ValueError):
    pass


class PlanningRefusal(PlanningResponseError):
    pass


class PlanningIncomplete(PlanningResponseError):
    pass


class PlanningTransportError(RuntimeError):
    pass


@dataclass(frozen=True)
class PlanningLimits:
    connect_seconds: float = 5
    read_seconds: float = 20
    overall_seconds: float = 45

    def __post_init__(self):
        for value, maximum in (
            (self.connect_seconds, 5), (self.read_seconds, 20), (self.overall_seconds, 45),
        ):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= maximum:
                raise ValueError("Planning deadlines must be positive finite values within the prototype bounds.")


def wire_schema(stage):
    if stage not in ("select_source", "plan"):
        raise ValueError("Unknown planning stage.")
    properties = {
        "outcome": {"type": "string", "enum": [
            "select_source" if stage == "select_source" else "plan", "clarification", "unsupported",
        ]},
        "source_id": {"type": ["string", "null"]},
        "message": {"type": ["string", "null"]},
    }
    if stage == "plan":
        properties.update({
            "operation": {"type": ["string", "null"], "enum": ["supplier_dependencies", None]},
            "supplier_id": {"type": ["string", "null"]},
        })
    return {
        "type": "object", "properties": properties,
        "required": list(properties), "additionalProperties": False,
    }


def _fields(value, names):
    return {name: deepcopy(value[name]) for name in names}


def project_planner_input(stage, data):
    """Allowlist structural fields, not arbitrary free-text content; no export approval is implied."""
    try:
        result = {"question": data["question"]}
        if stage == "select_source":
            result["sources"] = [
                {
                    **_fields(source, ("source_id", "description", "supported_operations")),
                    "snapshot": source["snapshot"]["value"],
                } for source in data["sources"]
            ]
            if not result["sources"]:
                raise ValueError("Missing relevant planning context.")
        elif stage == "plan":
            context = data["semantic_context"]
            result.update({
                "selected_source_id": data["selected_source_id"],
                "snapshot": context["source"]["snapshot"]["value"],
                "entity_types": [
                    {
                        **_fields(entity, ("id", "name", "description", "key")),
                        "properties": [_fields(prop, _PROPERTY_FIELDS) for prop in entity["properties"]],
                    } for entity in context["entity_types"]
                ],
                "relationship_types": [
                    {
                        **_fields(relation, ("id", "name", "description", "cardinality")),
                        "source": _fields(relation["source"], ("entity_type_id",)),
                        "target": _fields(relation["target"], ("entity_type_id",)),
                        "properties": [_fields(prop, _PROPERTY_FIELDS) for prop in relation["properties"]],
                    } for relation in context["relationship_types"]
                ],
            })
            if context["source"]["id"] != result["selected_source_id"]:
                raise ValueError("The context does not match the selected source.")
            if not result["entity_types"] or not result["relationship_types"]:
                raise ValueError("Missing relevant planning context.")
        else:
            raise ValueError("Unknown planning stage.")
        _size(result, MAX_PLANNER_INPUT_BYTES, "projected input")
        return deepcopy(result)
    except (KeyError, TypeError):
        raise ValueError("Missing or invalid relevant planning context.") from None


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanningResponseError("Duplicate keys in planner output.")
        result[key] = value
    return result


def _invalid_number(value):
    raise PlanningResponseError("Nonfinite planner output.")


def normalize_response(stage, response):
    _size(response, MAX_PLANNER_OUTPUT_BYTES, "planner output")
    if not isinstance(response, dict):
        raise PlanningResponseError("Invalid planner response envelope.")
    if response.get("status") == "incomplete":
        raise PlanningIncomplete("The planner response was incomplete; no retry.")
    if response.get("status") != "completed":
        raise PlanningResponseError("The planner response did not complete; no retry.")
    output = response.get("output")
    if not isinstance(output, list) or len(output) != 1:
        raise PlanningResponseError("Exactly one planner message is required.")
    message = output[0]
    if not isinstance(message, dict) or (
        message.get("type"), message.get("role"), message.get("status")
    ) != ("message", "assistant", "completed"):
        raise PlanningResponseError("Unexpected planner output item.")
    content = message.get("content")
    if not isinstance(content, list) or len(content) != 1 or not isinstance(content[0], dict):
        raise PlanningResponseError("Exactly one planner text item is required.")
    if content[0].get("type") == "refusal":
        raise PlanningRefusal("The planner refused the request; no retry.")
    if content[0].get("type") != "output_text" or not isinstance(content[0].get("text"), str):
        raise PlanningResponseError("Unexpected planner content.")
    try:
        wire = json.loads(
            content[0]["text"], object_pairs_hook=_unique_object, parse_constant=_invalid_number,
        )
    except (ValueError, RecursionError):
        raise PlanningResponseError("A single finite JSON object is required.") from None
    schema = wire_schema(stage)
    if not Draft202012Validator(schema).is_valid(wire):
        raise PlanningResponseError("Invalid planner wire outcome.")
    active = "select_source" if stage == "select_source" else "plan"
    if wire["outcome"] == active:
        if wire["message"] is not None:
            raise PlanningResponseError("A proposal cannot contain a terminal message.")
        normalized = {key: value for key, value in wire.items() if key != "message"}
    else:
        if any(value is not None for key, value in wire.items() if key not in ("outcome", "message")):
            raise PlanningResponseError("A terminal outcome cannot contain plan arguments.")
        normalized = _fields(wire, ("outcome", "message"))
    local_schema = _SELECT_SCHEMA if stage == "select_source" else _PLAN_SCHEMA
    if not Draft202012Validator(local_schema).is_valid(normalized):
        raise PlanningResponseError("The planner outcome violates the local contract.")
    return normalized


async def plan_question_async(
    store, actor, access, *, use_case_id, question, transport=None, count_tokens=None,
    enabled=False, limits=None, observe_metadata=None,
):
    if type(enabled) is not bool or not enabled:
        raise ValueError("Async planning is disabled; explicit opt-in is required.")
    if not callable(transport) or not callable(count_tokens):
        raise ValueError("Explicit async transport and token counter are required.")
    if observe_metadata is not None and not callable(observe_metadata):
        raise ValueError("A synchronous metadata observer is required.")
    if not isinstance(question, str) or not question.strip() or len(question) > MAX_QUESTION_CHARACTERS:
        raise ValueError("A nonempty question of at most 2000 characters is required.")
    limits = PlanningLimits() if limits is None else limits
    if not isinstance(limits, PlanningLimits):
        raise ValueError("Explicit bounded planning limits are required.")
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limits.overall_seconds
    planner_calls, metadata_tool_calls = 0, 0

    def remaining():
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        seconds = deadline - loop.time()
        if seconds <= 0:
            raise TimeoutError("The overall planning deadline expired.")
        return seconds

    def observe(name):
        if observe_metadata is not None:
            result = observe_metadata(name)
            if result is not None:
                if inspect.iscoroutine(result):
                    result.close()
                raise PlanningTransportError("The metadata observer must return synchronously without a value.")
        remaining()

    def finish(outcome, *, plan=None):
        remaining()
        current = store.resolve_assignment(actor, use_case_id)
        document = current["catalog"]
        if assignment != {
            "use_case_id": current["use_case_id"], "revision": current["assignment_revision"],
            "catalog_id": document["catalog_id"], "catalog_version": document["catalog_version"],
        }:
            raise WorkflowConflict("The ontology pin changed during planning; no plan was accepted or retried.")
        remaining()
        return {
            "mode": "async-planning-prototype", "question": question,
            "status": "planned" if plan is not None else outcome["outcome"],
            "assignment": deepcopy(assignment),
            **({"plan": plan} if plan is not None else {"planner_message": outcome["message"]}),
            "planner_calls": planner_calls, "metadata_tool_calls": metadata_tool_calls,
            "evidence_executed": False,
        }

    async def request(stage, data):
        nonlocal planner_calls
        payload = {
            "instructions": _INSTRUCTIONS,
            "input": project_planner_input(stage, data),
            "text": {"format": {
                "type": "json_schema", "name": f"{_INSTRUCTIONS_VERSION}-{stage}",
                "strict": True, "schema": wire_schema(stage),
            }},
            "store": False, "tool_choice": "none", "max_output_tokens": MAX_OUTPUT_TOKENS,
        }
        _size(payload, MAX_PLANNER_INPUT_BYTES, "planner input")
        try:
            tokens = count_tokens(deepcopy(payload))
        except Exception:
            raise PlanningTransportError("The planning token-count dependency failed; no retry.") from None
        if type(tokens) is not int or not 0 <= tokens <= MAX_INPUT_TOKENS:
            raise ValueError("A model-qualified input token count within 8192 tokens is required.")
        seconds = remaining()
        connect = min(limits.connect_seconds, seconds)
        read = min(limits.read_seconds, seconds)
        planner_calls += 1
        try:
            async with asyncio.timeout(min(read, remaining())) as timeout:
                pending = transport(deepcopy(payload), connect_timeout=connect, read_timeout=read)
                if not inspect.isawaitable(pending):
                    raise PlanningTransportError("A cancellable async transport is required.")
                response = await pending
        except (TimeoutError, asyncio.CancelledError, PlanningTransportError, PlanningResponseError):
            raise
        except Exception:
            raise PlanningTransportError("The planning dependency failed; no retry.") from None
        if timeout.expired():
            raise TimeoutError("The transport exceeded its planning call deadline.")
        remaining()
        return normalize_response(stage, response)

    async with asyncio.timeout_at(deadline):
        observe("discover_sources")
        discovery = call_tool(
            store, actor, None, access, use_case_id=use_case_id, name="discover_sources", arguments={},
        )
        metadata_tool_calls += 1
        assignment = discovery["assignment"]
        candidates = [
            source for source in discovery["sources"]
            if "supplier_dependencies" in source["supported_operations"]
        ]
        if not candidates:
            return finish({"outcome": "unsupported", "message": "No admitted source supports the local dependency operation."})
        reviewed = _QUESTION.fullmatch(question)
        if reviewed is None:
            return finish({
                "outcome": "clarification",
                "message": "Use the reviewed synthetic question: Which programs depend on DEMO-SUP-001?",
            })
        selected = await request("select_source", {"question": question, "sources": candidates})
        if selected["outcome"] != "select_source":
            return finish(selected)
        if selected["source_id"] not in {source["source_id"] for source in candidates}:
            raise PermissionError("The planner selected a source not offered for the local operation.")
        remaining()
        observe("get_semantic_context")
        context = call_tool(
            store, actor, None, access, use_case_id=use_case_id, name="get_semantic_context",
            arguments={"source_id": selected["source_id"]},
        )
        metadata_tool_calls += 1
        if context["assignment"] != assignment:
            raise WorkflowConflict("The ontology pin changed during planning; no plan was accepted or retried.")
        proposed = await request("plan", {
            "question": question, "selected_source_id": selected["source_id"],
            "semantic_context": context["context"],
        })
        if proposed["outcome"] != "plan":
            return finish(proposed)
        if proposed["source_id"] != selected["source_id"]:
            raise PermissionError("The planner changed the inspected source; no plan was accepted.")
        if proposed["supplier_id"] != reviewed.group(1):
            raise PlanningResponseError("The proposed supplier is not the explicit reviewed question identifier.")
        plan = {key: value for key, value in proposed.items() if key != "outcome"}
        plan["expected_assignment"] = deepcopy(assignment)
        if not _PLAN_VALIDATOR.is_valid(plan):
            raise PlanningResponseError("The proposed plan violates the governed execution contract.")
        return finish(proposed, plan=plan)
