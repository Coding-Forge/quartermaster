"""Plan questions without evidence access, then execute one authorized data tool."""

from datetime import date
import json
from pathlib import Path
import re
from types import SimpleNamespace

from program_exposure import AccessPolicy, ExposureError, dispatch_call, render_answer, require
from supply_overview import get_supply_overview, render_overview
from supplier_risk import parse_date


DEFAULT_SNAPSHOT = "2026-12-01"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "assisted-questions.system.md"
INTENTS = ("overview", "exposure", "obsolescence", "supplier_indicators", "clarify", "unsupported")
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(INTENTS)},
        "supplier_id": {"type": ["string", "null"]},
        "program_id": {"type": ["string", "null"]},
        "delay_days": {"type": ["integer", "null"]},
        "horizon_months": {"type": ["integer", "null"]},
        "as_of_date": {"type": ["string", "null"]},
    },
    "required": ["intent", "supplier_id", "program_id", "delay_days", "horizon_months", "as_of_date"],
    "additionalProperties": False,
}
HELP = (
    "I can summarize supply dependencies, examine a supplier-delay scenario, find recorded "
    "sole-source end-of-life dates, or show supplier indicators. I cannot query arbitrary "
    "data, predict deliveries, or calculate a composite risk score."
)
MISSING = {
    "supplier_id": "Which supplier should I examine? Enter its ID, such as DEMO-SUP-001.",
    "program_id": "Which program should I examine? Enter its ID, such as DEMO-PROG-001.",
    "delay_days": "How many calendar days of supplier delay should I model?",
    "horizon_months": "How many calendar months ahead should I check for recorded end-of-life dates?",
}


class QuestionAccessError(ValueError):
    pass


def parse_plan(text):
    require(isinstance(text, str) and len(text) <= 4096, "Invalid question plan size.")
    try:
        plan = json.loads(text)
    except ValueError:
        raise ExposureError("Malformed question plan.") from None
    require(
        isinstance(plan, dict) and set(plan) == set(PLAN_SCHEMA["required"])
        and plan["intent"] in INTENTS,
        "Unexpected question plan fields.",
    )
    for field, prefix in (("supplier_id", "DEMO-SUP-"), ("program_id", "DEMO-PROG-")):
        require(
            plan[field] is None or (
                isinstance(plan[field], str) and re.fullmatch(prefix + r"[0-9]{3,8}", plan[field])
            ),
            "Invalid question plan identifier.",
        )
    for field, minimum, maximum in (("delay_days", 0, 365), ("horizon_months", 1, 60)):
        require(
            plan[field] is None or type(plan[field]) is int and minimum <= plan[field] <= maximum,
            "Invalid question plan duration.",
        )
    if plan["as_of_date"] is not None:
        try:
            require(date.fromisoformat(plan["as_of_date"]).isoformat() == plan["as_of_date"], "Invalid plan snapshot.")
        except (ValueError, TypeError):
            raise ExposureError("Invalid plan snapshot.") from None
    return plan


def create_assisted_version(project, name, model, base_version):
    from azure.ai.projects.models import PromptAgentDefinition

    project.agents.get_version(name, base_version)
    return project.agents.create_version(
        agent_name=name,
        definition=PromptAgentDefinition(
            model=model, instructions=PROMPT_PATH.read_text(), tools=[],
            reasoning={"effort": "none"},
            text={"format": {
                "type": "json_schema", "name": "quartermaster_question_plan",
                "schema": PLAN_SCHEMA, "strict": True,
            }},
        ),
    )


def run_assisted_question(
    client, connection_factory, policy, *, agent_name, agent_version, question,
    snapshot_date=DEFAULT_SNAPSHOT, clarification_context=(),
):
    require(isinstance(question, str) and 0 < len(question.strip()) <= 4000, "Invalid assisted question.")
    require(
        isinstance(clarification_context, (list, tuple)) and len(clarification_context) <= 6
        and all(
            isinstance(turn, dict) and set(turn) == {"role", "content"}
            and turn["role"] in ("user", "assistant")
            and isinstance(turn["content"], str) and 0 < len(turn["content"]) <= 4000
            for turn in clarification_context
        ),
        "Invalid clarification context.",
    )
    turns = [*clarification_context, {"role": "user", "content": question}]
    user_turns = [turn["content"].upper() for turn in turns if turn["role"] == "user"]
    requested_program_ids = set()
    for text in reversed(user_turns):
        requested_program_ids = set(re.findall(r"\bDEMO-PROG-[0-9]{3,8}\b", text))
        requested_program_ids.update(
            "DEMO-PROG-" + number.zfill(3)
            for number in re.findall(r"\bPROGRAM\s+([0-9]{1,8})\b", text)
        )
        if requested_program_ids:
            break
    if requested_program_ids.difference(policy.allowed_program_ids):
        raise QuestionAccessError("Requested program is outside the authorized scope.")
    if requested_program_ids:
        policy = AccessPolicy(tuple(sorted(requested_program_ids)), policy.sql_schema)
    selected_date = parse_date(snapshot_date).isoformat()
    conversation = client.conversations.create()
    try:
        response = client.responses.create(
            conversation=conversation.id,
            input=json.dumps({"selected_snapshot": selected_date, "clarification_turns": turns}),
            extra_body={"agent_reference": {
                "type": "agent_reference", "name": agent_name, "version": agent_version,
            }},
            max_output_tokens=800, tool_choice="none", parallel_tool_calls=False,
        )
        require(
            response.status == "completed"
            and not any(item.type == "function_call" for item in response.output),
            "Question planner did not complete without tool calls.",
        )
        plan = parse_plan(response.output_text)
    finally:
        client.conversations.delete(conversation_id=conversation.id)
    snapshot = plan["as_of_date"] or selected_date
    explicit_dates = re.findall(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b", "\n".join(
        turn["content"] for turn in turns if turn["role"] == "user"
    ))
    require(snapshot == selected_date or snapshot in explicit_dates, "Planner invented a snapshot date.")
    user_text = "\n".join(user_turns)
    require(
        plan["supplier_id"] is None
        or re.search(r"\b" + re.escape(plan["supplier_id"]) + r"\b", user_text),
        "Planner invented an identifier.",
    )
    require(
        plan["program_id"] is None or plan["program_id"] in requested_program_ids,
        "Planner invented an identifier.",
    )
    if plan["program_id"] is None and len(requested_program_ids) == 1:
        plan["program_id"] = next(iter(requested_program_ids))
    result = {
        "agent_name": agent_name, "agent_version": agent_version,
        "snapshot_date": snapshot, "tool_result": None,
    }
    if plan["intent"] in ("clarify", "unsupported"):
        return result | {
            "status": "clarification" if plan["intent"] == "clarify" else "unsupported",
            "answer": (
                "Would you like a supply overview, a supplier-delay scenario, "
                "sole-source end-of-life dates, or supplier indicators?"
            ) if plan["intent"] == "clarify" else HELP,
        }
    unused = {
        "overview": ("delay_days", "horizon_months"),
        "exposure": ("horizon_months",),
        "obsolescence": ("supplier_id", "delay_days"),
        "supplier_indicators": ("delay_days", "horizon_months"),
    }[plan["intent"]]
    if any(plan[field] is not None for field in unused):
        return result | {"status": "unsupported", "answer": HELP}
    required = {
        "overview": (), "exposure": ("supplier_id", "delay_days"),
        "obsolescence": ("program_id", "horizon_months"),
        "supplier_indicators": ("supplier_id",),
    }[plan["intent"]]
    for field in required:
        if plan[field] is None:
            return result | {"status": "clarification", "answer": MISSING[field]}
    if plan["program_id"] is not None:
        if plan["program_id"] not in policy.allowed_program_ids:
            raise QuestionAccessError("Requested program is outside the authorized scope.")
        policy = AccessPolicy((plan["program_id"],), policy.sql_schema)
    if plan["intent"] == "overview":
        evidence = get_supply_overview(
            connection_factory(), policy, as_of_date=snapshot, supplier_id=plan["supplier_id"],
        )
        answer = render_overview(evidence)
    else:
        name, arguments = {
            "exposure": ("get_program_exposure", {"supplier_id": plan["supplier_id"], "delay_days": plan["delay_days"]}),
            "obsolescence": ("get_obsolescence_exposure", {"program_id": plan["program_id"], "horizon_months": plan["horizon_months"]}),
            "supplier_indicators": ("get_supplier_risk_drivers", {"supplier_id": plan["supplier_id"]}),
        }[plan["intent"]]
        evidence = dispatch_call(
            SimpleNamespace(name=name, arguments=json.dumps(arguments | {"as_of_date": snapshot})),
            connection_factory(), policy,
        )
        answer = render_answer(evidence)
    return result | {"status": "answered", "answer": answer, "tool_result": evidence}
