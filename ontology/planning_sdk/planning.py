"""Default-off governed SDK planning library; no API, UI or live qualification entry point."""

from async_planning import plan_question_async
from planning_sdk.adapter import GovernmentPlanningTransport, PlannerSettings


async def plan_question_with_sdk(
    store, actor, access, *, use_case_id, question, settings=None,
    credential_factory=None, count_tokens=None, limits=None,
):
    settings = PlannerSettings() if settings is None else settings
    if not isinstance(settings, PlannerSettings) or not settings.enabled:
        raise ValueError("Governed Government SDK planning is disabled; explicit settings are required.")
    if not callable(credential_factory) or not callable(count_tokens):
        raise ValueError("Explicit approved async credential factory and qualified token counter are required.")
    transport = GovernmentPlanningTransport(
        settings, credential_factory=credential_factory, count_tokens=count_tokens,
    )
    result = await plan_question_async(
        store, actor, access, use_case_id=use_case_id, question=question,
        transport=transport, count_tokens=transport.count_input_tokens, enabled=True, limits=limits,
    )
    result["mode"] = "government-sdk-planning-prototype"
    return result
