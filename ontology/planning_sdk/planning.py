"""Default-off governed SDK planning library; no API, UI or live qualification entry point."""

import asyncio
from copy import deepcopy

from async_planning import PlanningLimits, plan_question_async
from planning_sdk.adapter import GovernmentPlanningTransport, PlannerSettings
from planning_sdk.qualification import validate_qualification


async def plan_question_with_sdk(
    store, actor, access, *, use_case_id, question, settings=None,
    credential_factory=None, count_tokens=None, limits=None, qualification=None, qualification_target=None,
    before_submit=None, observe_metadata=None,
):
    settings = PlannerSettings() if settings is None else settings
    if not isinstance(settings, PlannerSettings) or not settings.enabled:
        raise ValueError("Governed Government SDK planning is disabled; explicit settings are required.")
    if not callable(credential_factory) or not callable(count_tokens):
        raise ValueError("Explicit approved async credential factory and qualified token counter are required.")
    limits = PlanningLimits() if limits is None else limits
    if not isinstance(limits, PlanningLimits):
        raise ValueError("Explicit bounded planning limits are required.")
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limits.overall_seconds

    def check_qualification():
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        validate_qualification(qualification, settings, qualification_target, limits=limits)
        if loop.time() >= deadline:
            raise TimeoutError("The governed SDK planning deadline expired.")

    check_qualification()
    qualification, qualification_target = deepcopy(qualification), deepcopy(qualification_target)

    def qualified_tokens(arguments):
        check_qualification()
        tokens = count_tokens(arguments)
        check_qualification()
        return tokens

    transport = GovernmentPlanningTransport(
        settings, credential_factory=credential_factory, count_tokens=qualified_tokens, before_submit=before_submit,
    )

    async def qualified_transport(payload, **timeouts):
        check_qualification()
        response = await transport(payload, **timeouts)
        check_qualification()
        return response

    async with asyncio.timeout_at(deadline) as timeout:
        result = await plan_question_async(
            store, actor, access, use_case_id=use_case_id, question=question,
            transport=qualified_transport, count_tokens=transport.count_input_tokens, enabled=True, limits=limits,
            observe_metadata=observe_metadata,
        )
        check_qualification()
    if timeout.expired() or loop.time() >= deadline:
        raise TimeoutError("The governed SDK planning deadline expired.")
    result["mode"] = "government-sdk-planning-prototype"
    return result
