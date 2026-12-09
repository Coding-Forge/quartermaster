# Managed prompt agent with application-side SQL dispatch

`program_exposure.py` connects a managed Foundry prompt agent to the
[read-only data tools](../tools/README.md). The managed agent requests a function
call; the application-side dispatcher executes the scoped SQL query and returns
evidence. The deployed [API](../service/README.md) runs this dispatcher with
managed identity; the local CLI uses the operator's Azure CLI identity.
No Foundry Hosted Agent, Fabric Data Agent, MCP server or native Fabric connector
is used.

**Current state - December 9, 2026:** deployed agent version **3** supports
supplier exposure, sole-source EOL and supplier indicators. The hosted API also
adds deterministic material readiness without another agent tool/version.
Browser sign-in and the validation app's supplier-delay/material answer are
verified; the original pilot's three tool paths have passed hosted checks.

The default Government project is `foundry-forge/quartermaster`, model deployment `quartermaster-exposure`, agent name `quartermaster-program-exposure`. The configured Azure CLI user must match the Government tenant/subscription environment variables and have project data-plane access. The project's managed identity also needs the appropriate parent resource access. No key-based or commercial endpoint fallback exists.

## Setup and usage

Use Python 3.10+ and ODBC Driver 18. In a chosen virtual environment:

```bash
python -m pip install -r foundry/agents/requirements.txt
```

Export the same four variables used by the local SQL tool: `AZURE_GOV_TENANT_ID`, `AZURE_GOV_SUBSCRIPTION_ID`, `QUARTERMASTER_SQL_SERVER`, and `QUARTERMASTER_SQL_DATABASE`. Token values must not be printed or stored in files.

The existing demo agent is already provisioned; do not recreate it. For a new
environment, create a persistent exposure-only base version once, then add the
two- and three-tool versions described below:

```bash
python foundry/agents/program_exposure.py create
```

Creation refuses to alter an existing agent. It prints the created name/version;
use actual returned versions in a new environment. The existing demonstration
uses **`quartermaster-program-exposure`, version `3`**:

```bash
python foundry/agents/program_exposure.py ask \
  --agent-version 3 \
  --allow-program DEMO-PROG-001 \
  --question "For the synthetic snapshot 2026-12-01, which programs are exposed if supplier DEMO-SUP-001 slips 60 days?"
```

The allowlist is trusted local operator configuration, never a tool argument. Changing it changes the local test's permitted scope; it is not an entitlement-management mechanism for remote callers. The managed agent alone cannot access SQL: function execution requires this local dispatcher. Do not expect the portal playground alone to query the Lakehouse through this function.

The runner uses the stable project Responses endpoint and an explicit, version-pinned agent reference. Both project operations and Responses use the Government token audience `https://ai.azure.us/.default`; the SDK's default commercial audience is explicitly overridden for Responses. No preview agent endpoint is enabled.

## Bounded answer flow

Each invocation accepts one question of at most 4,000 characters, makes at most
two model requests, and permits exactly one recognized function call with its
declared input fields. Version 3 can select exposure, obsolescence or supplier
indicators. In the updated source, a completed response with no tool produces
fixed clarification guidance instead of inventing facts or reporting an outage.
Incomplete execution, multiple calls, and invalid evidence still fail closed.
The SQL tools enforce snapshot, classification, source lineage, row limits
and program scope. Hosted material enrichment follows a validated exposure result
without another model request.

The agent's final response is structured facts, not unchecked free-form prose. The dispatcher compares those facts to the complete authorized tool result, rejecting invented programs, substituted evidence, changed snapshot/delay values, or schedule-impact claims. Human-readable text is then rendered deterministically from the trusted evidence. This demonstrates model-driven tool selection and evidence return, not unrestricted conversational reasoning.

A per-question conversation is created and deleted in `finally`, including on query/validation failure. The persistent agent remains. Conversation deletion is not a guarantee of purging all provider-side response retention or service telemetry. Only synthetic questions and evidence are appropriate; model calls incur usage charges. Request timeouts are bounded and automatic SDK retries are disabled.

## Local and hosted validation boundaries

The local CLI uses your interactive Azure CLI identity for SQL and Foundry.
Those local checks alone do not prove hosted identity or caller authorization.
The deployed API's managed-identity path and scoped answers have now been
verified separately. Private networking, fresh-customer deployment and
production acceptance remain outside that result; see the
[runbook](../../docs/customer-deployment.md#remaining-mvp-validation-and-documentation-work).
These scripts do not grant roles or publish a production-certified endpoint.

## Assisted question planner (validation deployment)

`assisted_questions.py` adds an opt-in alternative orchestration path. It makes
one bounded model request for a strict intent/parameter plan, with no registered
model tools. The application validates that plan, asks fixed clarification
questions for missing details, or executes one approved data tool. Overview and
existing tool answers are rendered deterministically from checked evidence;
the planner never supplies answer facts.

The planner supports the three existing intents plus a general dependency
overview. Supplied program IDs can only narrow the caller's policy. IDs must
appear in user text, not just assistant examples; dates must come from the
visible selected snapshot or explicit user dates. Invalid plans and evidence
remain failures, not clarification. Context cannot grant access.

Planner version **4** is created and selected only by the separate validation
website. A live operator-identity overview passed against Government Foundry
and scoped Fabric SQL. The original pilot remains pinned to version **3**.
The operator confirmed signed-in broad questions, clarification follow-ups,
and the three original examples on the new validation image. Negative/failure
and rollback acceptance remain separate.

The following procedure is for a future approved rollout, not a request to
recreate the existing planner. After separate approval, create one new version
using the existing Government-authenticated SDK helper:

```bash
python foundry/agents/program_exposure.py create-assisted-version \
  --base-version 3
```

Use the actual base and returned versions for the target environment. This
creates a new version of the same prompt agent with `assisted-questions.system.md`
and a strict planning schema. It does not alter the legacy versions or configure
the hosted application. Do not select this version for the legacy runner.

For an approved live check against that new version:

```bash
python foundry/agents/program_exposure.py ask \
  --agent-version "<returned-planner-version>" \
  --assisted \
  --snapshot-date 2026-12-01 \
  --allow-program DEMO-PROG-001 \
  --question "What can you tell me about our supplies?"
```

The CLI uses the read-authorized operator's identity and prints the selected
snapshot in its result. Hosted access still uses managed identity and
server-controlled caller policies. Follow
[activation and rollback](../service/README.md#activation-and-rollback)
before enabling the browser/API path. Government schema compatibility, live
counts, and full access/error behavior still require acceptance checks.

Tests without network calls:

```bash
python -m unittest discover -s foundry/agents -p 'test_*.py'
python -m unittest discover -s foundry/tools -p 'test_*.py'
```

## Obsolescence agent version (deployed)

Version `2` introduced `get_obsolescence_exposure`; the current version `3`
retains it. Versions `1` and `2` remain available for compatible rollback.
The procedure below is for building a new environment's two-tool version,
not an outstanding rollout on the existing demo. Code changes alone do not add
a tool to an already-created agent.

After separately approving agent-version creation, run:

```bash
python foundry/agents/program_exposure.py create-obsolescence-version \
  --base-version 1
```

This verifies the base version exists and creates a new version of the same
agent with both tool contracts, the additional
`program-exposure-obsolescence-agent.system.md` prompt, and a strict combined
answer schema. It does not update/delete the base version or select a new version
for the hosted API. Use the **actual returned version**, not an assumed `2`.
The original `create` command still refuses to alter an existing agent.

After loading the [lifecycle tables](../../fabric/notebooks/README.md#additive-synthetic-lifecycle-dataset-loaded-and-verified) in that environment,
test the new version locally using the same read-authorized Government operator:

```bash
python foundry/agents/program_exposure.py ask \
  --agent-version "<returned-version>" \
  --allow-program DEMO-PROG-001 \
  --question "Which sole-source parts on DEMO-PROG-001 reach end of life within 18 months of 2026-12-01?"
```

Each question still uses at most two model requests and exactly one supported
tool call, with server/operator-controlled program access. Supplier questions need
supplier ID, delay days, and snapshot; EOL questions need program ID, horizon months,
and snapshot. Compound/missing-input questions, risk scoring, and schedule-impact
calculations are not added. The model's structured answer must exactly match
the authorized tool evidence, including lifecycle dates, horizon, missing-date
and already-EOL lists. Human-readable answers are rendered deterministically,
not taken from unchecked model prose.

The new version can answer both supported question types. The existing version-1
structured exposure format remains accepted for rollback. The container image
must include `obsolescence.py` before the host is pinned to the new agent version;
the old deployed image cannot dispatch the new function. See the
[new-environment rollout guidance](../service/README.md#agent-tools-and-new-environment-rollout).

## Supplier-risk agent version (deployed)

The deployed version `3` supports all three tools, including
`get_supplier_risk_drivers`. For a new environment,
`create-supplier-risk-version` creates a **new three-tool version**; it does not
alter earlier versions or select a version for the API.
After separately approving that environment's agent-version creation:

```bash
python foundry/agents/program_exposure.py create-supplier-risk-version \
  --base-version 2
```

Use the actual returned numeric version, not an assumed `3`. This registers
`get_supplier_risk_drivers` alongside both existing functions, with
`program-exposure-risk-agent.system.md` and a strict four-field envelope:
`tool_name`, `exposure`, `obsolescence`, and `supplier_risk`. Only the chosen tool's
answer may be populated; both others must be null. The existing one-/two-tool
answer formats remain supported for rollback.

Load the [Gold table](../../fabric/notebooks/README.md#evidence-only-supplier-risk-inputs-loaded-and-verified)
and, using a read-authorized Government operator, test:

```bash
python foundry/agents/program_exposure.py ask \
  --agent-version "<returned-version>" \
  --allow-program DEMO-PROG-001 \
  --question "What drives DEMO-SUP-001's risk as of 2026-12-01?"
```

The answer reports evidence-only indicators, not a causal explanation of the
illustrative supplier score: one sole-source part, zero current EOL parts, and zero
overdue POs out of one open PO for this authorized scope. Supplier-risk questions
require only supplier ID and snapshot; weights, caller scope, arbitrary SQL,
composite scores, rankings, and missing-parameter guesses are not accepted.
Counts, part/BOM/PO IDs, snapshot and dataset versions must match the tool
exactly; percentages and wording are rendered deterministically by the dispatcher.
The existing two-request/one-tool bound and conversation cleanup remain unchanged.

Before the host selects that new version, deploy an image containing
`supplier_risk.py`. Recheck both existing tool paths with the new version, then
follow the [new-environment rollout guidance](../service/README.md#agent-tools-and-new-environment-rollout).
