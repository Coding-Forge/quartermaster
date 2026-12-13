"""Compatibility wrapper for deterministic/injected mock planning; no SDK imports."""

from async_planning import (
    MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, MAX_PLANNER_INPUT_BYTES, MAX_PLANNER_OUTPUT_BYTES,
    MAX_QUESTION_CHARACTERS, PlanningIncomplete, PlanningLimits, PlanningRefusal,
    PlanningResponseError, PlanningTransportError, _INSTRUCTIONS, _INSTRUCTIONS_VERSION,
    _QUESTION, _size, normalize_response, plan_question_async, project_planner_input, wire_schema,
)


async def plan_question_with_mock_transport(
    store, actor, access, *, use_case_id, question, transport=None, count_tokens=None,
    enabled=False, limits=None,
):
    if type(enabled) is not bool or not enabled:
        raise ValueError("The mock planning prototype is disabled; explicit opt-in is required.")
    result = await plan_question_async(
        store, actor, access, use_case_id=use_case_id, question=question,
        transport=transport, count_tokens=count_tokens, enabled=True, limits=limits,
    )
    result["mode"] = "mock-transport-planning-prototype"
    return result
