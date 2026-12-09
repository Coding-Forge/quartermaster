# Government-Cloud Agent Replacement Proposal

**Status:** Target design with a bounded proof implemented, updated December 8, 2026. Persisted Bronze/Silver/Gold tables, a managed prompt agent, and a local function dispatcher have been validated against synthetic data. The hosted pilot has explicitly approved Foundry/SQL grants and single-IP-restricted ingress; live liveness and missing-token rejection passed. Browser caller authentication and hosted backend execution remain unvalidated. See [availability evidence and deployment gates](../service-availability.md).

## Design intent

Replace the specific commercial capabilities Quartermaster needs, not the entire Fabric IQ or Data Agent product. Keep Fabric's supported data engineering and Power BI capabilities, use an available Foundry prompt agent for orchestration, and implement a small governed data-tool service.

```text
User / demo application
          |
          v
Foundry prompt agent + approved government model
          |
          | Custom tools: function calling, OpenAPI, or MCP
          v
Quartermaster data API (separately hosted in Azure Government)
          |
          +-- Caller authorization and program access checks
          +-- Versioned business definitions and tool schemas
          +-- Read-only, parameterized queries and bounded results
          |
          v
Fabric Gold data through a validated SQL/data interface
          |
          +-- Supplier, part, BOM, and program relationships
          +-- Risk, exposure, and readiness calculations

Power BI semantic model / reports also consume Gold data.
Optional contract retrieval uses an independently validated search service.
```

The custom API is the replacement for the data-access/tool layer, not a native Fabric Data Agent. Its domain definitions and relationship queries replace the subset of Fabric IQ semantics needed for this demo. Native Foundry-to-Fabric integration is not assumed.

The [current proof](../../foundry/agents/README.md) uses application-side function calling instead of a deployed API: the managed agent requests `get_program_exposure`, and the local dispatcher queries Gold through the user's Azure CLI identity. Only trusted local operator configuration controls program scope. This validates the data/tool/agent round trip, not unattended identity or authenticated multiuser service authorization. Structured agent facts must match tool evidence; human-readable output is rendered from that verified evidence.

## What we must build

| Missing capability | Proposed substitute | Responsibilities we own |
|---|---|---|
| Fabric Data Agent | Prompt agent + explicit data tools | Tool routing instructions, query contracts, authorization, evidence formatting, errors, and evaluations |
| Fabric IQ ontology and graph reasoning | Versioned domain definitions + relational relationship tables/views | Entity identifiers, supplier tiers, BOM traversal, approved measures, lifecycle rules, and exposure logic |
| Foundry Hosted Agents | Separately hosted custom API; custom agent orchestration only if needed | Image/runtime deployment, identity, networking, scaling, health checks, logging, and release management |
| Native Foundry Microsoft Fabric tool | Custom connector to an approved Fabric data interface | Government endpoints, credentials, connectivity, query limits, and access enforcement |

Maintain common business definitions for the API and Power BI. Gold-layer calculations should be reused where practical; semantic-model-only measures need an explicitly validated query path or an equivalent governed implementation with parity tests. Do not assume SQL queries automatically inherit Power BI row-level security or DAX semantics.

## Start with bounded tools

These are proposed tool contracts, not existing endpoints:

| Tool | Inputs | Expected evidence |
|---|---|---|
| `get_program_exposure` | Supplier ID, delay days, as-of date | Affected programs, dependency paths, impacted parts/POs, and documented schedule assumptions |
| `get_obsolescence_exposure` | Program ID, horizon months, as-of date | Sole-source/EOL parts, lifecycle dates, and BOM relationships |
| `get_supplier_risk_drivers` | Supplier ID or authorized program scope, reporting period | Risk score, component metrics, source records, and scoring version |

Use deterministic, parameterized read-only queries and explicit calculation rules. For example, a supplier delay does not imply an equal program schedule slip: exposure calculations need assumptions about inventory, open orders, lead times, and buffers. When synthetic data lacks those inputs, return dependency exposure and the limitation rather than inventing a schedule impact.

Do not begin with unrestricted model-generated SQL. The model selects a tool and explains its returned results; the API validates arguments and computes the answer. Return entity IDs, source table/view and record identifiers, data timestamps, calculation versions, and applied filters so answers can be traced. Provide resolvable source links only where the user is authorized to open them.

## Packaging and hosting

An endpoint is exposed by a running service; it is not something saved in a container. Package the API code and dependencies as an image, store that image in a validated registry, and deploy it to supported compute with an HTTPS endpoint.

Compare Azure Government hosting options before selecting one: Azure Functions or App Service for a small HTTP API, a supported container service for image-based deployment, or AKS/VM hosting when required. **Do not assume Azure Container Apps, a particular SKU, or its commercial networking features are available in the selected region.** A non-container API is also acceptable if it meets the requirements.

Choose one integration initially: function calling with an application-side tool dispatcher, or an agent-connected OpenAPI/MCP service after validating authentication and network reachability. Do not implement all three protocols for the first demo. Tool availability alone does not prove that a private endpoint can be reached by the managed agent.

Foundry prompt agents already provide an available managed orchestration option. Only build a fully custom agent runtime if concrete requirements cannot be met by prompt agents; the absence of Hosted Agents alone does not require rebuilding all agent functionality.

### Selected pilot preparation

The user initially selected **App Service Linux B1 + ACR Basic in US Gov Virginia, public authenticated HTTPS, preparation only**, then manually provisioned the pilot resources and ran a successful AMD64 ACR build. An estimated retail baseline is approximately $29.40/month before model usage and other charges. See the [pilot runbook](../../foundry/service/README.md) for current deployment state, rate assumptions and remaining approval gates.

The initial hosted interface is `POST /ask`: a delegated Government Entra token maps to server-controlled user/program permissions, then the service runs the existing pinned managed prompt agent and function dispatcher. SQL and Foundry use the host's system-assigned identity, with no CLI/key fallback. This retains application-side function calling; it does not register a new OpenAPI/MCP endpoint with Foundry.

Program 001 remains the initial permitted scope for the selected user. Local signed-token tests and saved-setting validation cover policy logic/configuration, not actual Entra issuance or Fabric service-identity access. The user-assigned identity handles registry pull; the system-assigned identity handles the runtime. The user explicitly approved project-scoped Foundry User despite its broader agent-development permissions, plus single-table Gold SELECT. For testing, ingress permits only the approved caller's `/32` and denies unmatched traffic; the advanced tools site inherits main-site rules. Live `/healthz` returned 200 and unauthenticated `/ask` returned 401. The local browser client is prepared for the remaining authenticated test. Private networking, production authorization, distributed rate protection, and deployment automation are outside this pilot setup.

## Security and operational responsibilities

- Authenticate callers with the appropriate government Entra configuration and authorize every tool request. Never trust a model-supplied program scope or user ID as proof of access.
- Validate the supported downstream identity flow. A service identity must not silently broaden user access; enforce caller-specific restrictions in the API and data layer where needed.
- Keep data access read-only and scoped; bound timeouts, row counts, traversal depth, and allowed parameters. Treat retrieved text as data, not tool instructions.
- Keep models, compute, storage, registry, telemetry, and any retrieval index within the approved government boundary. Do not use commercial endpoints as a fallback.
- Use managed identity where the selected services support it; otherwise use an approved secret-management approach. Fabric workspace identity is currently unsupported in GCC High.
- Own query auditing, correlation IDs, data freshness checks, retries, rate limits, health checks, and rollback. Avoid unnecessary prompt/response data in logs.

Synthetic data remains mandatory for this demo. Custom implementation does not establish CMMC, FedRAMP, or production authorization.

## Implementation gates

1. Validate the host, model, region, identity, data interface, and private connectivity using the service-availability checklist.
2. Define domain relationships and approved calculations; implement one exposure tool against synthetic Gold data.
3. Connect a prompt agent and verify correct tool selection, traceable answers, denied unauthorized requests, bounded queries, and missing/stale-data behavior.
4. Add obsolescence and supplier-risk tools, parity checks with dashboard metrics, and groundedness evaluations.
5. Automate deployment, monitoring, and teardown for the selected services.

This provides a focused substitute for Quartermaster's demo scenarios, not feature parity with Fabric IQ, Fabric Data Agent, or Foundry Hosted Agents.
