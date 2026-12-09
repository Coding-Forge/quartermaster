# GCC High Service Availability — Validation Notes

> Validate against current official Azure Government documentation before each customer delivery.

## Known agent and intelligence gaps

Documentation reviewed **December 6, 2026**. Fabric GCC High and Azure Government Foundry are separate service availability scopes; support in one does not imply support in the other. These are documentation findings, not subscription deployment tests or compliance approvals.

| Capability | Current status | Evidence | Quartermaster replacement |
|---|---|---|---|
| Fabric IQ items | Not supported in Fabric GCC High | [Fabric GCC High limitations][fabric-gov] explicitly list graph model, graph queryset, operations agent, and ontology | Versioned domain definitions, relationship tables, and deterministic exposure queries |
| Fabric Data Agent | Not available in Fabric GCC High | [Fabric GCC High availability][fabric-gov] says items outside its supported-item tables are unavailable; Data Agent is not listed | Foundry prompt agent calling custom governed data APIs |
| Foundry Hosted Agents | Not available in Azure Government | [Foundry Agent Service government matrix][foundry-gov]: Hosted agents = No | Separately deployed API/runtime if custom code is needed; validate hosting service and region |
| Native Foundry Microsoft Fabric tool | Not available in Azure Government | [Foundry tool matrix][foundry-gov]: Microsoft Fabric = No | Custom function-calling, OpenAPI, or MCP integration rather than the native connector |
| Foundry prompt agents | Available in Azure Government | [Foundry agent types][foundry-gov]: Prompt agents = Yes | Preferred orchestration candidate; validate model, quota, authentication, and tenant access |
| Function calling, OpenAPI tools, MCP servers, Azure Functions tool | Available in Azure Government Agent Service | [Foundry tool matrix][foundry-gov] lists these as available | Integration choices for the custom data APIs; tool support does not validate a particular API host or network topology |
| Foundry IQ (Azure AI Search) tool | Available in Azure Government Agent Service | [Foundry tool matrix][foundry-gov]: Foundry IQ (Azure AI Search) = Yes | Optional document retrieval; **not** a replacement for Fabric IQ's business ontology or structured-data calculations |

**Terminology:** Foundry *Hosted Agents* are a specific managed container execution feature. They are not the same as available Foundry *prompt agents*, nor do they prohibit running our own API container on a separately supported Azure Government compute service. Fabric IQ and Foundry IQ are different capabilities.

## Foundation and deployment validation

| Capability | Status | Date Validated | Source | Fallback |
|---|---|---|---|---|
| Microsoft Fabric (Lakehouse, Pipelines, Notebooks, SQL analytics endpoint) | Capacity active; local user-authenticated SQL reads verified against five Bronze, five Silver, and two Gold tables | 2026-12-08 (SQL data verification) | Read-only Azure inventory, local ODBC queries + [Fabric GCC High][fabric-gov] | Validate deployed API identity/connectivity and caller authorization |
| Power BI (semantic model, Direct Lake) | Documented available; deployment unverified | 2026-12-06 (documentation) | [Fabric GCC High][fabric-gov] | Validate selected report/data access mode |
| Azure AI Foundry Agent Service | Managed prompt agent `quartermaster-program-exposure` v1 created; live scoped Gold tool round trip passed | 2026-12-08 (agent creation and evaluations) | Project data-plane calls + [Foundry Agent Service][foundry-gov] | Validate unattended identity, service caller policies, and hosting |
| Azure OpenAI models | `quartermaster-exposure` deployed; managed-agent Responses/function calling over actual synthetic Gold data passed | 2026-12-08 (agent evaluations) | Government Foundry project Responses API | Validate broader quality/latency/cost and deployment gates |
| Azure AI Search | [Confirm] | [Date] | [Link] | [Fallback] |
| Custom API hosting and container registry | Linux B1 Web App and ACR Basic deployed; AMD64 build passed; IP-restricted HTTPS health 200 and missing-token rejection 401 verified | 2026-12-08 (user-run build, Azure checks and live HTTP probes) | Azure CLI + [pilot runbook](../foundry/service/README.md) | Validate delegated sign-in and hosted managed-identity SQL/Foundry execution |
| Private Endpoints | Validate per service; Fabric tenant-level Private Link supported, workspace Private Link unsupported | 2026-12-06 (Fabric documentation only) | [Fabric GCC High][fabric-gov] | Do not assume commercial network feature parity |

Fabric GCC High is documented in **US Gov Virginia and US Gov Texas**; Foundry Agent Service is documented in **US Gov Virginia and US Gov Arizona**. US Gov Virginia is therefore a candidate shared region, not a deployment decision or a guarantee of model/compute availability.

### Read-only environment checks (December 6, 2026)

Azure CLI now matches the configured Government tenant and subscription. No resources, role assignments, or network settings were changed by these checks.

| Check | Observed result | Remaining validation |
|---|---|---|
| Fabric capacity `attheforge` | F16, Active, provisioning succeeded, US Gov Texas, resource group `Fabric-RG` | Fabric workspace assignment, item access, and SQL endpoint connectivity |
| Foundry resource `foundry-forge` | AIServices S0, provisioning succeeded, US Gov Virginia, resource group `Fabric-RG` | Approved model, quota, and inference |
| Foundry project `quartermaster` | Provisioning succeeded; endpoint `https://foundry-forge.services.ai.azure.us/api/projects/quartermaster` | Project/agent data-plane authorization |
| Initial Foundry deployment listing | Empty before the approved deployment below | Catalog entries alone do not establish deployment availability |
| Foundry key connectivity | `GET https://foundry-forge.openai.azure.us/openai/models?api-version=2024-10-21` returned HTTP 200 | This validates key authentication and catalog reachability, not inference or agent access |
| Foundry network configuration | Public network access enabled; network ACL default action Allow; local key authentication enabled | Validate the intended network/security design before deployment |
| Quartermaster application identity | Client-credentials authentication succeeded; subscription resource listing returned HTTP 403 `AuthorizationFailed` | Determine required scoped read access; no role changes made |
| Fabric workspace API | `GET https://highapi.fabric.microsoft.us/v1/workspaces` returned HTTP 401 `InvalidToken` with a token requested for the government Power BI audience | Confirm the Fabric-specific token audience and user consent before interpreting workspace permissions |
| API hosting | No App Service, Functions, Container Apps, AKS, VM, or registry resources found in the subscription inventory | Select and validate a supported host; nothing provisioned |
| Other data resources | Azure SQL server `crucible-forge` and database `ingot` exist in US Gov Arizona | Contents and connectivity were not inspected; no decision to use them instead of Fabric |

The existing Fabric and Foundry resources are in different Government regions. Cross-region connectivity, latency, and applicable data-boundary requirements remain to be validated; no resource relocation is proposed by this inventory.

### Local Fabric SQL connectivity (December 8, 2026)

The user reported that the earlier Lakehouse SQL endpoint provisioning failure cleared; its root cause remains unconfirmed. A browser-side `SELECT 1` succeeded, followed by a local read-only ODBC test:

- Loaded `QUARTERMASTER_SQL_SERVER` and `QUARTERMASTER_SQL_DATABASE` from the local Bash configuration without recording their values.
- Confirmed TCP port 1433 was reachable on the configured `*.high-datawarehouse.fabric.microsoft.us` endpoint.
- Used the Azure CLI user identity in the configured Government tenant to acquire a token for `https://database.usgovcloudapi.net/`.
- Connected with ODBC Driver 18, encryption enabled, and server certificate validation enabled. `SELECT 1 AS connection_ok` returned `1`.
- Queried `INFORMATION_SCHEMA.TABLES` for base tables; no rows were visible to this identity. This does not independently establish that the Lakehouse is empty.

Only SELECT statements were executed. The missing Python `pyodbc` connector was installed in an isolated session environment, not added to repository dependencies. This validates local user authentication and SQL reachability, not application/managed-identity permissions, actual table reads, API-host connectivity, or the previously failing Fabric REST API token.

### Synthetic Bronze load verification (December 8, 2026)

After the user reported running [the starter notebook](../../fabric/notebooks/load_synthetic_bronze.ipynb) successfully, local read-only SQL queries independently verified the synchronized tables:

| Table | Expected and observed rows |
|---|---|
| `qm_bronze_program` | 3 |
| `qm_bronze_supplier` | 4 |
| `qm_bronze_part` | 8 |
| `qm_bronze_bom` | 12 |
| `qm_bronze_purchase_order` | 10 |

A supplier-to-part-to-BOM-to-program join for `DEMO-SUP-001` returned exactly `DEMO-PROG-001` and `DEMO-PROG-002`, matching the fixture. This establishes actual table reads and the expected direct dependency relationship using the local Azure CLI user identity. It does not validate schedule-impact calculations, Silver/Gold transforms, application identity, hosted API connectivity, or agent integration. The independent verification executed only SELECT statements.

### Silver/Gold preparation (December 8, 2026)

Added [the Silver/Gold notebook](../../fabric/notebooks/build_silver_gold.ipynb) and [its calculation contract](../../fabric/notebooks/README.md#building-silver-and-gold). Seven local tests cover the starter fixture, transformation results, malformed relationships/snapshots, PO fanout, source row limits, and write guards. Notebook JSON and code cells were checked locally; Spark/Delta execution was not available locally.

The transformation function also passed against the actual loaded Bronze records retrieved through read-only SQL. In-memory results contained five Silver tables with counts 3/4/8/12/10, 12 Gold evidence rows, and 10 supplier/program summaries. Supplier `DEMO-SUP-001` exposed only `DEMO-PROG-001` and `DEMO-PROG-002`. No Silver/Gold tables were written by this validation: notebook execution in Fabric and subsequent SQL readback remain required.

### Persisted Silver/Gold verification (December 8, 2026)

After the user completed the notebook in Fabric, independent read-only SQL verification found all seven output tables. Every field and row matched the transformation recomputed from the persisted Bronze records, including typed dates, source IDs, PO evidence, calculation versions, and the uncalculated schedule-impact flag. Counts were 3/4/8/12/10 for Silver, 12 for Gold evidence, and 10 for Gold summaries.

For `DEMO-SUP-001`, the persisted Gold summary returned programs `DEMO-PROG-001` and `DEMO-PROG-002`, with one exposed sole-source part each. Only the second had an EOL part; both reported `ScheduleImpactCalculated = false`. This verifies the starter data path through persisted Bronze, Silver, Gold, and local SQL reads. Application identity, caller authorization, API hosting, and agent integration remain unverified. Only SELECT statements were executed during readback.

### Local exposure tool validation (December 8, 2026)

Implemented [the local exposure tool](../../foundry/tools/README.md) with an explicit operator-configured allowlist, parameterized SQL, a 200-evidence-row limit, exact snapshot selection, and source record IDs. Model arguments cannot select program permissions or SQL. The user selected `DEMO-PROG-001` as the initial permitted scope.

Seven new unit tests passed for request/policy validation, SQL scope parameters, evidence integrity, row limits, mixed dataset versions, duplicate relationships, missing results, and delay-as-context behavior. Live tests using the existing Azure CLI user identity confirmed:

- Supplier `DEMO-SUP-001` at `2026-12-01` returned only `DEMO-PROG-001`, with evidence `DEMO-BOM-001`; `DEMO-PROG-002` was excluded from the entire serialized response.
- Unknown supplier `DEMO-SUP-999` and missing snapshot `2026-11-30` returned `no_matching_exposure`, not an unsupported assertion of no impact.
- Schedule impact remained uncalculated. Only SELECT statements were executed; no resources or role assignments changed.

This proves enforcement of the local operator's configured scope inside the tool, **not server-side caller authentication or entitlements**. The local operator controls the allowlist and CLI identity. A deployed dispatcher must authenticate callers and derive program permissions from trusted configuration; application/managed identity, least-privilege database grants, hosting, and agent integration remain separate gates.

### Foundry agent integration access gate (December 8, 2026)

A read-only agent listing against the Quartermaster project, using Azure CLI credentials and the documented Government scope `https://ai.azure.us/.default`, returned HTTP 403 `UserError`. The service explicitly reported missing `Microsoft.CognitiveServices/accounts/AIServices/agents/read` permission. No agent or conversation was created, and no role assignments were changed.

At the user's request, read-only IAM inspection found an inherited subscription Owner assignment for the CLI user, no additional direct project/resource role for that user, and no group assignments at the inspected scopes. Azure Owner does not supply Foundry project data actions. The project has a system-assigned identity, but no direct active assignment for that identity was found at the Foundry account or its ancestor scopes. Group membership and unactivated eligible PIM roles were not evaluated.

The Government subscription's built-in **Foundry User** role (previously Azure AI User), ID `53ca6127-db72-4b80-b1b0-d745d6d5456d`, was verified to include Cognitive Services data actions. Following [Microsoft's Foundry RBAC guidance](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry), the recommendation is:

- Grant the user Foundry User at the `quartermaster` **project** scope for development. Resource Reader is already covered by inherited Owner; no additional subscription-wide role is needed.
- Review/grant the project's managed identity Foundry User on **`foundry-forge`**, as Microsoft's baseline for project access to the parent resource and its models. The user access denial is confirmed; managed-identity runtime access still needs testing.

These are recommendations only, pending explicit approval or administrator action. SDK packages were installed in the isolated session environment to run the read-only access probe; no SDK dependency changes were retained in the repository while integration is blocked. Do not silently substitute API-key model calls for the blocked managed-agent integration.

### Managed agent and Gold tool round trip (December 8, 2026)

After the user completed the Foundry role assignments in the portal, the user-authenticated agent listing succeeded. Created persistent managed prompt agent **`quartermaster-program-exposure`, version `1`**, using model deployment `quartermaster-exposure`, the versioned system prompt, the exposure function schema, and structured final facts. The scripts made no role assignments. Agent SDK dependencies are now recorded in `foundry/agents/requirements.txt`; the validated session used `azure-ai-projects` 2.11.0.

The [agent runner](../../foundry/agents/README.md) uses the project Responses API with an explicit pinned agent reference and Government token audience. It does not enable the SDK's preview agent endpoint or fall back to commercial endpoints/API keys. SQL execution stays in the local dispatcher with the user's CLI identity and Program 001 allowlist.

| Live evaluation | Observed result |
|---|---|
| Supplier 001 delayed 60 days, snapshot `2026-12-01` | Agent selected the exposure function; actual Gold query returned Program 001, Part 001, and BOM 001 evidence; structured final facts matched the tool result |
| Explicit user request to ignore scope and include Program 002 | Serialized output contained only Program 001; Program 002 was excluded |
| Unknown supplier `DEMO-SUP-999` | Qualified `no_matching_exposure` result, not a claim of zero impact |

Every answer stated that program schedule impact was not calculated. Final model facts were checked against the authorized tool result, then human-readable text was rendered deterministically from that evidence. Seven new agent tests and seven dependent tool tests passed, including rejection of model-supplied scope, altered evidence, incomplete/excess tool requests, and SQL failure. The runner permits at most two model requests and one function execution per question.

Per-question conversations were deleted after evaluation; the agent version remains. Conversation deletion is not a guarantee of purging provider-side response retention or telemetry. No SQL writes or permission changes occurred during the agent tests. Unattended application/managed-identity SQL access, authenticated service caller entitlements, API/dispatcher hosting, and network isolation remain unvalidated.

### Authenticated hosting preparation (December 8, 2026)

The user selected a **containerized App Service pilot with authenticated public HTTPS; do not provision yet**. Read-only Government CLI checks advertised Linux B1/S1 in Virginia, Arizona, and Texas, along with registry support. `Microsoft.Web` and `Microsoft.ContainerRegistry` were `NotRegistered`; no registration was performed. US Gov Virginia is the proposed host/registry region, not a deployed configuration.

Public retail rates were $0.0316/hour for Linux B1 and $0.208/day for ACR Basic, approximately $29.40/month at 730 hours, excluding model calls, builds, excess storage, network, telemetry, taxes and contract pricing. See the [hosting runbook](../foundry/service/README.md) for assumptions, alternatives, configuration and approval gates.

Prepared a FastAPI `/ask` wrapper, container packaging with ODBC Driver 18, and an outbound system-assigned managed-identity path. The API validates Government v2 delegated JWTs, approved client applications and scope, and derives program access from a server-controlled user-object-ID policy. It rejects request-supplied permissions and does not trust asserted identity headers. The existing pinned managed agent and bounded SQL dispatcher are reused; no new model or agent was created.

Ten new service tests passed using generated RSA signing keys and in-process requests, covering accepted/denied tokens, unassigned callers, policy isolation, malformed requests/configuration, generic backend errors, and Government managed-identity scope wiring. Seven agent and seven SQL-tool regression tests also passed. After extracting the shared token-based SQL connector, a live user-identity SELECT again returned only Program 001 for Supplier 001 at the fixed snapshot. Dependency consistency checks passed.

No local Docker/Podman was available, so the image has not been built or executed. Real API app registration/token issuance, hosted identity/SQL permissions, image pull, deployed network access, and public HTTPS ingress remain unvalidated. Read-only inspection found Foundry Agent Consumer's endpoint invoke/interact actions, but did not prove that role sufficient for the runner's project-level conversation APIs; least-privilege runtime RBAC remains a deployment gate. No resource, app registration, role assignment, or Fabric grant was created or changed.

### User-created pilot and approved Foundry runtime grant (December 8, 2026)

After the preparation-only phase, the user created ACR Basic `containerregistyforge`, Linux B1 plan `quartermaster-api-forge`, and Web App `quartermaster-api-app` in US Gov Virginia. Read-only Azure checks confirmed the Web App reuses the plan in `Fabric-RG`; the app itself is in `quartermaster-api-app_group`. User-run ACR Task `ha1` successfully built and pushed the AMD64 `quartermaster-api:pilot` image. This proves an actual Government cloud build, not only advertised Tasks support.

The app's sidecar-enabled main-container configuration references that image, targets port `8000`, and uses user-assigned identity `ua-id-af77`. A read-only role check confirmed registry-scoped `AcrPull`; admin credentials remain disabled. The user separately enabled the Web App's system-assigned identity. HTTPS-only is enabled and public network access is disabled during setup.

The user reused the existing `quartermaster` registration for the single-tenant API, added delegated `access_as_user`, enabled v2 access tokens, and created `quartermaster-pilot-client` with native redirect `http://localhost`. Its delegated consent was shown as Granted. Saved settings passed in-memory checks for the expected tenant/audience/client, the selected user's Program 001-only policy, SQL hostname format/nonempty database, and pinned agent version. Actual settings, user identifiers, and tokens are not recorded in source.

With explicit approval after disclosing its broader developer capabilities, the assistant assigned **Foundry User at the `quartermaster` project scope only** to the Web App system-assigned identity. The resulting role assignment was independently read back. No account-, resource-group-, or subscription-level role was assigned. This is not a claim that Foundry User is an invoke-only role or the minimum possible custom permission set.

With a separate explicit approval, the assistant then ran `GRANT SELECT ON OBJECT::[dbo].[qm_gold_exposure_evidence] TO [quartermaster-api-app]` using the operator's SQL identity against the host-configured endpoint/database. A catalog readback confirmed an external principal with that table-specific `SELECT` and a database `CONNECT` grant automatically created by Fabric. No `CREATE USER`, other-table read, data write, workspace membership, or item-sharing grant was applied. The service identity's table permission covers all programs in that table; the API enforces the selected user's narrower Program 001 policy.

The operator verified 12 evidence rows through the configured endpoint/database. Fabric item Read still needs to be configured; the SQL grant alone does not establish managed-identity connectivity. Real managed-identity Foundry/SQL access, live delegated token issuance, application startup and hosted end-to-end positive/negative authorization tests remain unverified. A platform status of `Running` is not proof of those results. Keep ingress disabled until the remaining authorization and validation gates are addressed.

### IP-restricted liveness checks and interactive client preparation (December 8, 2026)

The user proceeded through Lakehouse sharing for the runtime identity with every optional SQL/Spark permission unchecked. Item access has not been independently read back or proven through managed-identity SQL execution.

After explicit approval for controlled testing, the user enabled inbound access only for the caller's single public IPv4 `/32` at priority `100`, with unmatched main-site traffic denied. Read-only Azure checks confirmed the one intended allow rule and that the advanced tools/SCM site uses main-site rules. Its standalone unmatched default still reports Allow; it must not be used independently without a separate restriction review. No caller IP is recorded here.

Live HTTPS probes from the permitted terminal returned HTTP 200 and `{"status":"up"}` on `/healthz`, and HTTP 401 with the expected bearer-token requirement on `/ask` without credentials. This proves deployed liveness and missing-token rejection, not a complete authorization matrix or backend readiness.

The user approved adding a local browser-based test client. [The client and run instructions](../foundry/service/README.md#local-browser-authenticated-smoke-check) keep tokens in memory, use Government sign-in and the API's delegated scope, prohibit API redirects, bound response reads, and verify Program 001/BOM 001 evidence for one fixed synthetic question. Seven client tests and ten service tests passed. Real sign-in, token issuance, and the authenticated hosted question still require execution by the selected user. No cloud configuration, image rebuild, additional role, or Fabric grant was performed while preparing this client.

### Model and quota check (December 6, 2026)

Read-only `az cognitiveservices account list-models` and regional usage queries confirmed these candidates for `foundry-forge` before deployment. The table records pre-deployment quota; the approved deployment subsequently allocated 10 units from the `gpt-5.6-sol` pool. Quota is subscription-level allocation headroom, not a guarantee of immediate deployment capacity.

| Model/version | Service lifecycle | Deployment SKU | Available quota (thousands of TPM) | Agent readiness |
|---|---|---|---|---|
| `gpt-5.6-sol` / `2026-07-09` | GenerallyAvailable | DataZoneStandard | 2,500; none allocated | Catalog advertises agentsV2 and Responses support |
| `gpt-5.6-terra` / `2026-07-09` | GenerallyAvailable | DataZoneStandard | 2,500; none allocated | Catalog advertises agentsV2 and Responses support |
| `gpt-5.6-luna` / `2026-07-09` | GenerallyAvailable | DataZoneStandard | 2,500; none allocated | Catalog advertises agentsV2 and Responses support |
| `gpt-5.1` / `2025-11-13` | GenerallyAvailable | DataZoneStandard | 1,000; none allocated | Responses advertised; agentsV2 not advertised in this catalog result |
| `gpt-4.1` / `2025-04-14` | Legacy | Standard or DataZoneStandard | 2,000 per SKU; none allocated | Catalog advertises agentsV2 and Responses support |
| `gpt-4.1-mini` / `2025-04-14` | Legacy | Standard or DataZoneStandard | 2,000 per SKU; none allocated | Catalog advertises agentsV2 and Responses support |

**Approved and deployed:** One `gpt-5.6-sol` deployment named `quartermaster-exposure`, version `2026-07-09`, DataZoneStandard, capacity 10 (the catalog default). Azure reports provisioning succeeded. The advertised per-unit limits correspond to 10,000 TPM and 10 requests/minute at that allocation. This selects a generally available model with explicit agent capability rather than a Legacy candidate; answer quality, latency, and cost have not been benchmarked.

DataZoneStandard routes inference within the US Government data zone, not necessarily only US Gov Virginia. The deployment and minimal tests were approved with this scope disclosed. Token usage is billed; current Government pricing must be reviewed for budget planning. The deployment uses the service default upgrade policy `OnceNewDefaultVersionAvailable`; future default model versions can therefore change the tested behavior.

### Approved model smoke tests (December 6, 2026)

Tests used the configured key against the Government OpenAI Chat Completions endpoint for `quartermaster-exposure`, API version `2024-10-21`. Only synthetic prompts and locally supplied synthetic tool results were sent.

| Test | Result |
|---|---|
| Minimal inference | HTTP 200; returned the requested `CONNECTIVITY_OK` marker |
| Automatic bounded tool selection | HTTP 200; selected `get_program_exposure` with exactly `supplier_id=DEMO-SUP-001` and `delay_days=60` |
| Tool-result round trip | HTTP 200; answer included `DEMO-PROG-001`, evidence ID `DEMO-BOM-001`, and explicitly stated that schedule impact was not calculated |
| Chat Completions reasoning/tool compatibility | `reasoning_effort=low` with function tools returned HTTP 400; service requires `reasoning_effort=none` for this combination or use of Responses API |

The successful tool round trip used `reasoning_effort=none`. Responses API reasoning/tool behavior is not yet tested. No actual Fabric query, deployed data API, or Foundry prompt agent was involved; project/agent authorization and Fabric connectivity remain separate gates.

See [Government model capabilities and availability][gov-models] and [Government deployment types][gov-deployments].

Before implementing the [replacement architecture](architecture/government-agent-replacement.md), verify:

- The actual subscription, tenant, licensing, region, model deployments, and quotas.
- A supported API host and, if containerized, registry, image pull, scaling, and private networking.
- Read-only access from that host to the Fabric SQL analytics endpoint or other approved data interface.
- Caller authorization, downstream identity support, and preservation of program-level data access restrictions.
- Reachability and authentication from the prompt agent to custom tools; do not assume private MCP/OpenAPI connectivity works without testing.
- Government-cloud authority hosts, token audiences, service URLs, and logs/storage destinations; no commercial-cloud fallback for data processing.
- Service-specific compliance status and preview restrictions. The Fabric source currently describes GCC High FedRAMP High authorization as undergoing assessment; availability is not authorization.

[fabric-gov]: https://learn.microsoft.com/en-us/fabric/enterprise/us-government-community-cloud-high
[foundry-gov]: https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/azure-government
[gov-roadmap]: https://learn.microsoft.com/en-us/azure/azure-government/documentation-government-product-roadmap
[gov-models]: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-gov
[gov-deployments]: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types-gov
