# Managed prompt agent with local SQL dispatch

`program_exposure.py` connects a managed Foundry prompt agent to the [local read-only exposure tool](../tools/README.md). The managed agent requests a function call; your local process executes the scoped SQL query and returns its evidence. No HTTP API host, Hosted Agent, Fabric Data Agent, or native Fabric connector is used.

The default Government project is `foundry-forge/quartermaster`, model deployment `quartermaster-exposure`, agent name `quartermaster-program-exposure`. The configured Azure CLI user must match the Government tenant/subscription environment variables and have project data-plane access. The project's managed identity also needs the appropriate parent resource access. No key-based or commercial endpoint fallback exists.

## Setup and usage

Use Python 3.10+ and ODBC Driver 18. In a chosen virtual environment:

```bash
python -m pip install -r foundry/agents/requirements.txt
```

Export the same four variables used by the local SQL tool: `AZURE_GOV_TENANT_ID`, `AZURE_GOV_SUBSCRIPTION_ID`, `QUARTERMASTER_SQL_SERVER`, and `QUARTERMASTER_SQL_DATABASE`. Token values must not be printed or stored in files.

Create a persistent prompt-agent version only once:

```bash
python foundry/agents/program_exposure.py create
```

Creation refuses to alter an existing agent. It prints the created name/version; supply that exact version for subsequent requests. A version already created and verified in this environment is **`quartermaster-program-exposure`, version `1`**.

```bash
python foundry/agents/program_exposure.py ask \
  --agent-version 1 \
  --allow-program DEMO-PROG-001 \
  --question "For the synthetic snapshot 2026-12-01, which programs are exposed if supplier DEMO-SUP-001 slips 60 days?"
```

The allowlist is trusted local operator configuration, never a tool argument. Changing it changes the local test's permitted scope; it is not an entitlement-management mechanism for remote callers. The managed agent alone cannot access SQL: function execution requires this local dispatcher. Do not expect the portal playground alone to query the Lakehouse through this function.

The runner uses the stable project Responses endpoint and an explicit, version-pinned agent reference. Both project operations and Responses use the Government token audience `https://ai.azure.us/.default`; the SDK's default commercial audience is explicitly overridden for Responses. No preview agent endpoint is enabled.

## Bounded answer flow

Each invocation accepts one question of at most 4,000 characters, makes at most two model requests, permits exactly one exposure function call, and executes only that recognized function with exactly its three input fields. Missing inputs or unsupported requests fail instead of inventing facts. The SQL tool enforces snapshot, classification, source lineage, row limits, and program scope.

The agent's final response is structured facts, not unchecked free-form prose. The dispatcher compares those facts to the complete authorized tool result, rejecting invented programs, substituted evidence, changed snapshot/delay values, or schedule-impact claims. Human-readable text is then rendered deterministically from the trusted evidence. This demonstrates model-driven tool selection and evidence return, not unrestricted conversational reasoning.

A per-question conversation is created and deleted in `finally`, including on query/validation failure. The persistent agent remains. Conversation deletion is not a guarantee of purging all provider-side response retention or service telemetry. Only synthetic questions and evidence are appropriate; model calls incur usage charges. Request timeouts are bounded and automatic SDK retries are disabled.

## Remaining deployment gates

Local tests use your interactive Azure CLI identity for SQL and Foundry. They do not validate unattended application/managed-identity SQL access, authenticated service caller policies, network isolation, or a separately deployed API/dispatcher. The agent is not published as a production endpoint. Role grants were performed by the user, not by these scripts.

Tests without network calls:

```bash
python -m unittest discover -s foundry/agents -p 'test_*.py'
python -m unittest discover -s foundry/tools -p 'test_*.py'
```

## Opt-in obsolescence version (prepared, not yet deployed)

The existing agent version `1`, its prompt/schema, and its supplier-exposure
workflow remain unchanged. The dispatcher now also recognizes
`get_obsolescence_exposure`. That function must be registered in a **new** managed
prompt-agent version before the hosted service can route EOL-window questions.
Code changes alone do not add a tool to an already-created agent.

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

After loading the [new lifecycle tables](../../fabric/notebooks/README.md#additive-synthetic-lifecycle-dataset-prepared-not-yet-deployed),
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
[hosted rollout sequence](../service/README.md#obsolescence-rollout-prepared-not-yet-deployed).

## Opt-in supplier risk version (prepared, not yet deployed)

The live version-2 pilot supports supplier exposure and EOL-window questions.
`create-supplier-risk-version` is an explicit opt-in for a **new three-tool
version**; it does not alter versions 1/2 or select a version for the API.
After separately approving agent-version creation:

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

Load the [new Gold table](../../fabric/notebooks/README.md#evidence-only-supplier-risk-inputs-prepared-not-yet-deployed)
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
follow the [supplier-risk rollout](../service/README.md#supplier-risk-rollout-prepared-not-yet-deployed).
