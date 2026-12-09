"""Managed Foundry prompt agent with a bounded local SQL tool dispatcher."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from exposure import (
    AccessPolicy, ExposureError, TOOL_SCHEMA, connect_from_environment,
    get_program_exposure, require,
)
from obsolescence import (
    TOOL_SCHEMA as OBSOLESCENCE_TOOL_SCHEMA, get_obsolescence_exposure,
)
from supplier_risk import TOOL_SCHEMA as SUPPLIER_RISK_TOOL_SCHEMA, get_supplier_risk_drivers


PROJECT_ENDPOINT = "https://foundry-forge.services.ai.azure.us/api/projects/quartermaster"
GOVERNMENT_SCOPE = "https://ai.azure.us/.default"
AGENT_NAME = "quartermaster-program-exposure"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "program-exposure-agent.system.md"
OBSOLESCENCE_PROMPT_PATH = PROMPT_PATH.with_name("program-exposure-obsolescence-agent.system.md")
SUPPLIER_RISK_PROMPT_PATH = PROMPT_PATH.with_name("program-exposure-risk-agent.system.md")
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ok", "no_matching_exposure"]},
        "supplier_id": {"type": "string"},
        "as_of_date": {"type": "string"},
        "hypothetical_delay_days": {"type": "integer"},
        "dataset_version": {"type": ["string", "null"]},
        "program_ids": {"type": "array", "items": {"type": "string"}},
        "bom_ids": {"type": "array", "items": {"type": "string"}},
        "schedule_impact_calculated": {"type": "boolean", "enum": [False]},
    },
    "required": [
        "status", "supplier_id", "as_of_date", "hypothetical_delay_days",
        "dataset_version", "program_ids", "bom_ids", "schedule_impact_calculated",
    ],
    "additionalProperties": False,
}
OBSOLESCENCE_ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ok", "no_matching_obsolescence", "no_snapshot_data"]},
        "program_id": {"type": "string"},
        "as_of_date": {"type": "string"},
        "horizon_months": {"type": "integer"},
        "horizon_end_date": {"type": "string"},
        "dataset_version": {"type": ["string", "null"]},
        "dependency_dataset_version": {"type": ["string", "null"]},
        "parts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "part_number": {"type": "string"},
                    "bom_id": {"type": "string"},
                    "end_of_life_date": {"type": "string"},
                },
                "required": ["part_number", "bom_id", "end_of_life_date"],
                "additionalProperties": False,
            },
        },
        "unknown_eol_part_ids": {"type": "array", "items": {"type": "string"}},
        "already_eol_part_ids": {"type": "array", "items": {"type": "string"}},
        "schedule_impact_calculated": {"type": "boolean", "enum": [False]},
    },
    "required": [
        "status", "program_id", "as_of_date", "horizon_months", "horizon_end_date",
        "dataset_version", "dependency_dataset_version", "parts", "unknown_eol_part_ids",
        "already_eol_part_ids", "schedule_impact_calculated",
    ],
    "additionalProperties": False,
}
COMBINED_ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "tool_name": {
            "type": "string", "enum": ["get_program_exposure", "get_obsolescence_exposure"],
        },
        "exposure": {"anyOf": [ANSWER_SCHEMA, {"type": "null"}]},
        "obsolescence": {"anyOf": [OBSOLESCENCE_ANSWER_SCHEMA, {"type": "null"}]},
    },
    "required": ["tool_name", "exposure", "obsolescence"],
    "additionalProperties": False,
}
SUPPLIER_RISK_ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ok", "no_matching_evidence"]},
        "supplier_id": {"type": "string"},
        "as_of_date": {"type": "string"},
        "dataset_version": {"type": ["string", "null"]},
        "dependency_dataset_version": {"type": ["string", "null"]},
        "program_ids": {"type": "array", "items": {"type": "string"}},
        "part_numbers": {"type": "array", "items": {"type": "string"}},
        "bom_ids": {"type": "array", "items": {"type": "string"}},
        "part_count": {"type": "integer"},
        "sole_source_part_count": {"type": "integer"},
        "eol_part_count": {"type": "integer"},
        "open_po_count": {"type": "integer"},
        "overdue_open_po_count": {"type": "integer"},
        "open_po_ids": {"type": "array", "items": {"type": "string"}},
        "overdue_po_ids": {"type": "array", "items": {"type": "string"}},
        "risk_score_calculated": {"type": "boolean", "enum": [False]},
        "schedule_impact_calculated": {"type": "boolean", "enum": [False]},
    },
    "required": [
        "status", "supplier_id", "as_of_date", "dataset_version", "dependency_dataset_version",
        "program_ids", "part_numbers", "bom_ids", "part_count", "sole_source_part_count",
        "eol_part_count", "open_po_count", "overdue_open_po_count", "open_po_ids",
        "overdue_po_ids", "risk_score_calculated", "schedule_impact_calculated",
    ],
    "additionalProperties": False,
}
RISK_ENABLED_ANSWER_SCHEMA = {
    "type": "object",
    "properties": COMBINED_ANSWER_SCHEMA["properties"] | {
        "tool_name": {
            "type": "string",
            "enum": ["get_program_exposure", "get_obsolescence_exposure", "get_supplier_risk_drivers"],
        },
        "supplier_risk": {"anyOf": [SUPPLIER_RISK_ANSWER_SCHEMA, {"type": "null"}]},
    },
    "required": [*COMBINED_ANSWER_SCHEMA["required"], "supplier_risk"],
    "additionalProperties": False,
}


@contextmanager
def project_client(endpoint):
    from azure.ai.projects import AIProjectClient
    from azure.identity import AzureCliCredential

    require(
        re.fullmatch(r"https://[A-Za-z0-9-]+\.services\.ai\.azure\.us/api/projects/[A-Za-z0-9_-]+", endpoint),
        "Expected an Azure Government Foundry project endpoint.",
    )
    account = json.loads(subprocess.check_output(
        ["az", "account", "show", "-o", "json"], stderr=subprocess.DEVNULL, timeout=30
    ))
    require(
        account.get("environmentName") == "AzureUSGovernment"
        and bool(os.environ.get("AZURE_GOV_TENANT_ID"))
        and bool(os.environ.get("AZURE_GOV_SUBSCRIPTION_ID"))
        and account.get("tenantId", "").lower() == os.environ["AZURE_GOV_TENANT_ID"].lower()
        and account.get("id", "").lower() == os.environ["AZURE_GOV_SUBSCRIPTION_ID"].lower(),
        "Azure CLI must match the configured Government tenant and subscription.",
    )
    with AzureCliCredential(process_timeout=30) as credential, AIProjectClient(
        endpoint=endpoint, credential=credential, credential_scopes=[GOVERNMENT_SCOPE],
        retry_total=0, connection_timeout=15, read_timeout=60,
    ) as project:
        yield project, credential


def create_agent(project, name, model):
    from azure.ai.projects.models import FunctionTool, PromptAgentDefinition
    from azure.core.exceptions import ResourceNotFoundError

    try:
        project.agents.get(name)
    except ResourceNotFoundError:
        pass
    else:
        raise ExposureError("Agent already exists; refusing to create or alter versions implicitly.")
    function = TOOL_SCHEMA["function"]
    return project.agents.create_version(
        agent_name=name,
        definition=PromptAgentDefinition(
            model=model,
            instructions=PROMPT_PATH.read_text(),
            tools=[FunctionTool(**function)],
            reasoning={"effort": "none"},
            text={"format": {
                "type": "json_schema", "name": "exposure_answer",
                "schema": ANSWER_SCHEMA, "strict": True,
            }},
        ),
    )


def create_obsolescence_version(project, name, model, base_version):
    from azure.ai.projects.models import FunctionTool, PromptAgentDefinition

    project.agents.get_version(name, base_version)
    return project.agents.create_version(
        agent_name=name,
        definition=PromptAgentDefinition(
            model=model,
            instructions=OBSOLESCENCE_PROMPT_PATH.read_text(),
            tools=[
                FunctionTool(**schema["function"])
                for schema in (TOOL_SCHEMA, OBSOLESCENCE_TOOL_SCHEMA)
            ],
            reasoning={"effort": "none"},
            text={"format": {
                "type": "json_schema", "name": "quartermaster_answer",
                "schema": COMBINED_ANSWER_SCHEMA, "strict": True,
            }},
        ),
    )


def create_supplier_risk_version(project, name, model, base_version):
    from azure.ai.projects.models import FunctionTool, PromptAgentDefinition

    project.agents.get_version(name, base_version)
    return project.agents.create_version(
        agent_name=name,
        definition=PromptAgentDefinition(
            model=model,
            instructions=SUPPLIER_RISK_PROMPT_PATH.read_text(),
            tools=[
                FunctionTool(**schema["function"])
                for schema in (TOOL_SCHEMA, OBSOLESCENCE_TOOL_SCHEMA, SUPPLIER_RISK_TOOL_SCHEMA)
            ],
            reasoning={"effort": "none"},
            text={"format": {
                "type": "json_schema", "name": "quartermaster_risk_answer",
                "schema": RISK_ENABLED_ANSWER_SCHEMA, "strict": True,
            }},
        ),
    )


def dispatch_call(call, connection, policy):
    schemas = {
        "get_program_exposure": TOOL_SCHEMA,
        "get_obsolescence_exposure": OBSOLESCENCE_TOOL_SCHEMA,
        "get_supplier_risk_drivers": SUPPLIER_RISK_TOOL_SCHEMA,
    }
    require(call.name in schemas, "Unrecognized model tool request.")
    require(isinstance(call.arguments, str) and len(call.arguments) <= 4096, "Invalid tool argument size.")
    try:
        arguments = json.loads(call.arguments)
    except ValueError:
        raise ExposureError("Malformed model tool arguments.") from None
    require(
        isinstance(arguments, dict)
        and set(arguments) == set(schemas[call.name]["function"]["parameters"]["required"]),
        "Model tool arguments must not include scope, SQL, or extra fields.",
    )
    if call.name == "get_obsolescence_exposure":
        return get_obsolescence_exposure(connection, policy, **arguments)
    if call.name == "get_supplier_risk_drivers":
        return get_supplier_risk_drivers(connection, policy, **arguments)
    return get_program_exposure(connection, policy, **arguments)


def unwrap_answer(answer, tool_name, field):
    require(isinstance(answer, dict), "Agent answer must be a structured object.")
    fields = {"tool_name", "exposure", "obsolescence"}
    if "supplier_risk" in answer:
        fields.add("supplier_risk")
    require(
        set(answer) == fields and answer["tool_name"] == tool_name and field in answer
        and all(answer[key] is None for key in fields - {"tool_name", field}),
        "Agent answer selected an unexpected evidence type.",
    )
    return answer[field]


def validate_answer(text, result):
    try:
        answer = json.loads(text)
    except (TypeError, ValueError):
        raise ExposureError("Agent did not return verifiable structured evidence.") from None
    if "risk_score_calculated" in result:
        inner = unwrap_answer(answer, "get_supplier_risk_drivers", "supplier_risk")
        expected = {
            key: result[key] for key in SUPPLIER_RISK_ANSWER_SCHEMA["required"]
            if key not in ("part_numbers", "bom_ids")
        } | {
            "part_numbers": sorted(part["part_number"] for part in result["parts"]),
            "bom_ids": sorted({bom for part in result["parts"] for bom in part["bom_ids"]}),
        }
        require(
            inner == expected
            and all(type(inner[key]) is int for key in (
                "part_count", "sole_source_part_count", "eol_part_count", "open_po_count", "overdue_open_po_count",
            ))
            and inner["risk_score_calculated"] is False
            and inner["schedule_impact_calculated"] is False,
            "Agent answer differs from authorized supplier indicators; refusing to display it.",
        )
        return answer
    if "horizon_months" in result:
        inner = unwrap_answer(answer, "get_obsolescence_exposure", "obsolescence")
        expected = {
            key: result[key]
            for key in OBSOLESCENCE_ANSWER_SCHEMA["required"]
            if key != "parts"
        } | {
            "parts": [
                {key: part[key] for key in ("part_number", "bom_id", "end_of_life_date")}
                for part in result["parts"]
            ],
        }
        require(
            inner == expected
            and type(inner["horizon_months"]) is int
            and inner["schedule_impact_calculated"] is False,
            "Agent answer differs from authorized lifecycle evidence; refusing to display it.",
        )
        return answer
    expected = {
        key: result[key]
        for key in ("status", "supplier_id", "as_of_date", "dataset_version", "hypothetical_delay_days")
    } | {
        "program_ids": sorted(program["program_id"] for program in result["programs"]),
        "bom_ids": sorted({
            evidence["bom_id"]
            for program in result["programs"] for evidence in program["evidence"]
        }),
        "schedule_impact_calculated": False,
    }
    if isinstance(answer, dict) and "tool_name" in answer:
        answer = unwrap_answer(answer, "get_program_exposure", "exposure")
    require(
        answer == expected
        and type(answer.get("hypothetical_delay_days")) is int
        and answer.get("schedule_impact_calculated") is False,
        "Agent answer differs from authorized tool evidence; refusing to display it.",
    )
    return answer


def render_answer(result):
    if "risk_score_calculated" in result:
        return render_supplier_risk_answer(result)
    if "horizon_months" in result:
        return render_obsolescence_answer(result)
    scope = ", ".join(result["authorized_program_scope"])
    lines = [
        f"Synthetic snapshot {result['as_of_date']}; authorized scope: {scope}.",
    ]
    for program in result["programs"]:
        lines.append(
            f"{program['program_id']}: {program['exposed_part_count']} exposed part(s), "
            f"{program['sole_source_part_count']} sole-source, {program['eol_part_count']} EOL."
        )
        for evidence in program["evidence"]:
            lines.append(
                f"Evidence: {evidence['part_number']}; "
                f"{evidence['sources']['bom']['table']} / {evidence['bom_id']}."
            )
    if not result["programs"]:
        lines.append(
            "No matching exposure in this scope and snapshot. This may indicate missing "
            "data or no authorized dependency; it is not proof of no impact."
        )
    lines.append(
        f"The {result['hypothetical_delay_days']}-day supplier delay is hypothetical context. "
        "Program schedule impact is not calculated; inventory and schedule buffers are absent."
    )
    return "\n".join(lines)


def render_obsolescence_answer(result):
    lines = [
        f"Synthetic snapshot {result['as_of_date']}; authorized scope: "
        + ", ".join(result["authorized_program_scope"]) + ".",
        f"{result['program_id']}: {len(result['parts'])} sole-source part(s) with recorded EOL "
        f"from {result['as_of_date']} through {result['horizon_end_date']} "
        f"({result['horizon_months']} calendar months; both dates included).",
    ]
    for part in result["parts"]:
        lifecycle = part["sources"]["lifecycle"]
        bom = part["sources"]["bom"]
        lines.append(
            f"{part['part_number']}: EOL {part['end_of_life_date']}; supplier {part['supplier_id']}. "
            f"Evidence: {bom['table']} / {bom['record_id']}; "
            f"{lifecycle['table']} / {lifecycle['record_id']}."
        )
    if result["status"] == "no_snapshot_data":
        lines.append("No evidence for this program and exact snapshot; this is not a no-risk result.")
    elif not result["parts"]:
        lines.append("No recorded sole-source EOL dates match this window; this is not proof of no obsolescence risk.")
    if result["unknown_eol_part_ids"]:
        lines.append("Unknown EOL dates for sole-source parts: " + ", ".join(result["unknown_eol_part_ids"]) + ".")
    if result["already_eol_part_ids"]:
        lines.append("Sole-source parts with EOL dates before the window: " + ", ".join(result["already_eol_part_ids"]) + ".")
    lines.append(
        "Dates are invented synthetic demonstration inputs, not manufacturer notices or forecasts. "
        "Program schedule impact is not calculated; approved alternates and inventory are not modeled."
    )
    return "\n".join(lines)


def render_supplier_risk_answer(result):
    lines = [
        f"Synthetic snapshot {result['as_of_date']}; authorized scope: "
        + ", ".join(result["authorized_program_scope"]) + ".",
        f"{result['supplier_id']}: evidence-only indicators for authorized dependencies.",
    ]
    if result["status"] == "no_matching_evidence":
        lines.append("No matching supplier/snapshot evidence in this scope; this is not proof of no risk.")
    else:
        lines.extend([
            f"Sole-source parts: {result['sole_source_part_count']}/{result['part_count']} "
            f"({result['sole_source_part_share']:.1%}).",
            f"Current EOL parts: {result['eol_part_count']}/{result['part_count']} "
            f"({result['eol_part_share']:.1%}).",
        ])
        if result["open_po_count"]:
            lines.append(
                f"Overdue open POs: {result['overdue_open_po_count']}/{result['open_po_count']} "
                f"({result['overdue_open_po_share']:.1%}); promise date strictly before snapshot."
            )
        else:
            lines.append("No open POs for these dependencies; overdue share is undefined, not demonstrated on-time performance.")
    for part in result["parts"]:
        lines.append(
            f"Evidence: {part['sources']['part']['table']} / {part['part_number']}; "
            "BOMs: " + ", ".join(part["bom_ids"]) + "."
        )
        for po in part["open_purchase_orders"]:
            lines.append(
                f"{po['source']['table']} / {po['po_number']}: promised {po['promise_date']}; "
                + ("overdue." if po["overdue"] else "not overdue.")
            )
    lines.append(
        "Distinct parts and POs are counted once across authorized programs. "
        "POs are supplier/part context, not program allocations. "
        "No composite score or ranking is calculated; the illustrative RiskScore is not used or explained. "
        "Quality, financial, inventory, and schedule-impact assessments are not available."
    )
    return "\n".join(lines)


def run_question(client, connection, policy, *, agent_name, agent_version, question):
    require(isinstance(question, str) and 0 < len(question.strip()) <= 4000, "Question must be 1..4000 characters.")
    conversation = client.conversations.create()
    reference = {"type": "agent_reference", "name": agent_name, "version": agent_version}
    try:
        response = client.responses.create(
            conversation=conversation.id, input=question,
            extra_body={"agent_reference": reference}, max_output_tokens=1500,
            tool_choice="auto", parallel_tool_calls=False,
        )
        require(response.status == "completed", "Initial agent response did not complete.")
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return {
                "agent_name": agent_name, "agent_version": agent_version,
                "status": "clarification", "tool_result": None,
                "answer": (
                    "I need a little more detail. For a supplier-delay scenario, include the supplier ID, "
                    "delay in days, and snapshot date. For sole-source end-of-life dates, include the "
                    "program ID, horizon in months, and snapshot date. For supplier indicators, include "
                    "the supplier ID and snapshot date. General supply overviews require assisted mode."
                ),
            }
        require(
            len(calls) == 1,
            "Expected exactly one supported tool call. Supply a snapshot and the required supplier/delay, program/EOL horizon, or risk supplier.",
        )
        result = dispatch_call(calls[0], connection, policy)
        response = client.responses.create(
            conversation=conversation.id,
            input=[{
                "type": "function_call_output", "call_id": calls[0].call_id,
                "output": json.dumps(result),
            }],
            extra_body={"agent_reference": reference}, max_output_tokens=1500,
            tool_choice="none", parallel_tool_calls=False,
        )
        require(
            response.status == "completed"
            and not any(item.type == "function_call" for item in response.output),
            "Final agent response did not complete without additional tool requests.",
        )
        validate_answer(response.output_text, result)
        return {
            "agent_name": agent_name, "agent_version": agent_version,
            "answer": render_answer(result), "tool_result": result,
        }
    finally:
        client.conversations.delete(conversation_id=conversation.id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-endpoint", default=PROJECT_ENDPOINT)
    parser.add_argument("--agent-name", default=AGENT_NAME)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Create one persistent managed prompt-agent version.")
    create.add_argument("--model", default="quartermaster-exposure")
    extend = commands.add_parser(
        "create-obsolescence-version",
        help="Explicitly create a new two-tool version; existing versions are not altered.",
    )
    extend.add_argument("--base-version", required=True)
    extend.add_argument("--model", default="quartermaster-exposure")
    risk = commands.add_parser(
        "create-supplier-risk-version",
        help="Explicitly create a new three-tool version with evidence-only risk indicators.",
    )
    risk.add_argument("--base-version", required=True)
    risk.add_argument("--model", default="quartermaster-exposure")
    assisted = commands.add_parser(
        "create-assisted-version",
        help="Create a separately pinned question-planning version; existing versions are unchanged.",
    )
    assisted.add_argument("--base-version", required=True)
    assisted.add_argument("--model", default="quartermaster-exposure")
    ask = commands.add_parser("ask", help="Ask one bounded question using an existing pinned version.")
    ask.add_argument("--agent-version", required=True)
    ask.add_argument("--allow-program", action="append", required=True)
    ask.add_argument("--sql-schema", default="dbo")
    ask.add_argument("--question", required=True)
    ask.add_argument("--assisted", action="store_true", help="Use a compatible question-planning version.")
    ask.add_argument("--snapshot-date", default="2026-12-01", help="Visible selected snapshot for assisted mode.")
    args = parser.parse_args()
    try:
        with project_client(args.project_endpoint) as (project, credential):
            if args.command == "create":
                agent = create_agent(project, args.agent_name, args.model)
                print(json.dumps({"agent_name": agent.name, "agent_version": agent.version}))
            elif args.command == "create-obsolescence-version":
                agent = create_obsolescence_version(
                    project, args.agent_name, args.model, args.base_version,
                )
                print(json.dumps({"agent_name": agent.name, "agent_version": agent.version}))
            elif args.command == "create-supplier-risk-version":
                agent = create_supplier_risk_version(
                    project, args.agent_name, args.model, args.base_version,
                )
                print(json.dumps({"agent_name": agent.name, "agent_version": agent.version}))
            elif args.command == "create-assisted-version":
                from assisted_questions import create_assisted_version

                agent = create_assisted_version(
                    project, args.agent_name, args.model, args.base_version,
                )
                print(json.dumps({"agent_name": agent.name, "agent_version": agent.version}))
            else:
                from azure.identity import get_bearer_token_provider

                policy = AccessPolicy(tuple(args.allow_program), args.sql_schema)
                project.agents.get_version(args.agent_name, args.agent_version)
                connection = None

                def sql_connection():
                    nonlocal connection
                    if connection is None:
                        connection = connect_from_environment()
                    return connection

                try:
                    with project.get_openai_client(
                        api_key=get_bearer_token_provider(credential, GOVERNMENT_SCOPE),
                        timeout=60, max_retries=0,
                    ) as client:
                        if args.assisted:
                            from assisted_questions import run_assisted_question

                            result = run_assisted_question(
                                client, sql_connection, policy, agent_name=args.agent_name,
                                agent_version=args.agent_version, question=args.question,
                                snapshot_date=args.snapshot_date,
                            )
                        else:
                            result = run_question(
                                client, sql_connection(), policy, agent_name=args.agent_name,
                                agent_version=args.agent_version, question=args.question,
                            )
                        print(json.dumps(result, indent=2))
                finally:
                    if connection is not None:
                        connection.close()
    except ExposureError as error:
        parser.exit(1, str(error) + "\n")
    except Exception as error:
        status = getattr(error, "status_code", None)
        parser.exit(
            1, f"Agent operation failed ({type(error).__name__}, HTTP {status}). "
            "Check project access, SDK dependencies, model and SQL connectivity; credentials are not logged.\n",
        )


if __name__ == "__main__":
    main()
