# GCC High service availability and verified deployment

**Updated December 9, 2026.** Revalidate official Azure Government documentation
before each customer delivery. Fabric GCC High and Azure Government Foundry have
separate availability scopes; availability is not a compliance authorization.

## Known agent and intelligence gaps

| Capability | Documented status | Evidence | Quartermaster approach |
|---|---|---|---|
| Fabric IQ items | Not supported in Fabric GCC High | [Fabric GCC High limitations][fabric-gov] list graph model, graph queryset, operations agent and ontology | Versioned domain definitions, relational relationships and deterministic calculations |
| Fabric Data Agent | Not available in Fabric GCC High | [Supported-item tables][fabric-gov] exclude Data Agent and state unlisted items are unavailable | Foundry prompt agent with governed Python tools |
| Foundry Hosted Agents | Not available in Azure Government | [Government agent matrix][foundry-gov]: Hosted agents = No | Custom API container on App Service |
| Native Foundry Microsoft Fabric tool | Not available in Azure Government | [Government tool matrix][foundry-gov]: Microsoft Fabric = No | Application-side function dispatch and direct Fabric SQL |
| Foundry prompt agents | Available in Azure Government | [Government agent matrix][foundry-gov]: Prompt agents = Yes | Deployed and verified |
| Function calling, OpenAPI tools, MCP servers, Azure Functions tool | Available in Azure Government Agent Service | [Government tool matrix][foundry-gov] | Function calling is used; OpenAPI/MCP are not required or deployed |
| Foundry IQ (Azure AI Search) tool | Available in Azure Government Agent Service | [Government tool matrix][foundry-gov] | Optional retrieval, not implemented or required for the current structured-data demo |

Foundry *Hosted Agents* are a specific managed container feature, not the same
as Foundry *prompt agents* or our App Service-hosted API. Fabric IQ and Foundry IQ
are also different capabilities.

## Foundation and deployment validation

| Capability | Verified state | Remaining boundary |
|---|---|---|
| Fabric Lakehouse and SQL analytics endpoint | Synthetic dependency, lifecycle, supplier-risk, planning and material-readiness tables loaded and SQL-verified; all hosted reads now require user OBO | Original-site delegated supply-chain sharing gate in the [runbook](customer-deployment.md#mandatory-user-delegation-correction---december-11-2026), production ingestion, larger datasets and customer-specific permissions |
| Foundry Agent Service | `quartermaster-program-exposure`, current version `3`; exposure, EOL and supplier-indicator tool paths passed hosted pilot checks | Broader repeatable answer-quality, latency and cost evaluation |
| Azure OpenAI model | `quartermaster-exposure` deployment; actual agent Responses/function-calling round trips passed | Capacity and behavior must be revalidated for each customer |
| App Service and ACR | Linux B1/Basic pilot and separate Bicep validation deployment; AMD64 cloud builds and managed-identity image pull verified | Fresh-customer installation, production load and recovery |
| Browser and API authentication | Government Entra SPA sign-in, server-controlled user/program policies and missing/invalid-token rejection verified | Complete live negative-access matrix for the validation app and new customers |
| Validation-app backend | User-delegated SQL and authenticated supplier-delay/material-readiness path verified; mandatory-OBO image deployed | Remaining validation-app examples, exclusions and rollback acceptance |
| Power BI semantic model/reports | Documented available in GCC High; not implemented in Quartermaster | Governed model/report implementation and API/semantic measure parity if added |
| Private connectivity | Fabric tenant-level Private Link is documented; workspace Private Link is unsupported | A private deployment design is not implemented or tested |

Fabric GCC High is documented in **US Gov Virginia and US Gov Texas**.
Foundry Agent Service is documented in **US Gov Virginia and US Gov Arizona**.
The existing Fabric capacity is in Texas, the pilot/Foundry in Virginia and
validation app compute in Arizona. Actual hosted queries work across this
configuration; production latency, residency and cost still require review.

## Verified data and agent behavior

The [notebook guide](../fabric/notebooks/README.md) contains the deployed
datasets, row counts, lineage, calculation contracts and read-only verification
queries. All data uses the synthetic snapshot **2026-12-01**.

- Persisted dependency Silver/Gold matched the transformation recomputed from
  Bronze, including all fields, source IDs, typed dates and versions.
- The exposure tool returns only authorized programs, rejects altered evidence
  and scope, and qualifies unknown supplier/snapshot results.
- Sole-source EOL uses known synthetic dates and inclusive calendar-month
  windows. Supplier indicators expose counts and denominators, not a score.
- The material Gold table has six verified rows. Program 001 / Part 001 needs
  80 EA: 20 reserved stock plus 60 allocated PO supply. A 60-day scenario changes
  material readiness from 2026-12-31 to 2027-03-01, 30 days beyond the milestone
  buffer. This is not a program delivery-slip forecast.
- The dispatcher bounds each question to two model requests and one recognized
  function call. Structured model facts must match the complete authorized tool
  result; displayed conclusions are rendered from validated evidence.

The [original pilot](customer-deployment.md#current-pilot-release-and-verified-results)
passed authenticated material, EOL, indicator, unknown-supplier and Program 002
exclusion checks. The operator also confirmed actual browser sign-in and
material cards. The separate
[validation deployment](customer-deployment.md#isolated-deployment-validation---december-9-2026)
now has its own verified browser supplier-delay/material answer. These results
do not establish full test coverage or fresh-customer acceptance.

## Resolved access blockers

Foundry project data-plane role assignments resolved the initial development
access denial; runtime Foundry access is also verified. Azure Owner alone does
not grant Foundry data actions. The pilot uses **Foundry User at project scope**,
which is broader than invocation-only and still needs production least-privilege
review.

The browser's changing outbound IP caused platform 403s before sign-in.
With approval, both websites now allow public HTTPS while preserving Entra
authentication and caller policies. SCM uses a separate approved-IP/default-deny
policy. This is not private networking.

The validation runtime then received SQLSTATE `28000` / native error `18456`
despite its SQL grants. The operator granted the managed identity basic
Lakehouse **Read**, leaving additional SQL/Spark permissions unchecked.
A fresh managed-identity connection probe and subsequent browser answer passed.
The temporary startup probe is disabled.

Each runtime identity has CONNECT and SELECT on only the four required Gold
evidence tables. Fabric item access and SQL grants are distinct; neither
automatically enforces the app user's narrower program policy.

## Deployed model and processing boundary

The approved `quartermaster-exposure` deployment uses **`gpt-5.6-sol`,
version `2026-07-09`, DataZoneStandard, capacity 10**. Its initial provisioning
and bounded synthetic inference/tool tests passed, followed by actual managed
prompt-agent and Fabric SQL round trips. The current dispatcher uses Responses,
not the earlier standalone Chat Completions smoke-test path.

DataZoneStandard processes within the US Government data zone, not necessarily
only US Gov Virginia. Model usage is billed. The deployment's default upgrade
policy is `OnceNewDefaultVersionAvailable`; model changes require behavior
revalidation. Historical pre-deployment quota is not a current capacity guarantee.
See [Government model capabilities][gov-models] and
[deployment types][gov-deployments].

## Remaining verification and production work

The authoritative open items are the
[remaining MVP checks](customer-deployment.md#remaining-mvp-validation-and-documentation-work)
and [production backlog](customer-deployment.md#production-backlog-not-mvp-claims).
Do not reopen completed notebook, tool, SPA, managed-identity or hosting rollout
steps as if they were unimplemented.

Fabric REST automation still needs a validated GCC High token audience/consent
path. Earlier Fabric REST inventory calls failed; Government Power BI workspace
listing works. The current question runtime uses direct SQL and does not depend
on that REST path. Private OpenAPI/MCP reachability has not been tested because
neither integration is deployed.

Service-specific compliance status and preview restrictions must be reviewed
for each customer. The [Fabric source][fabric-gov] describes GCC High FedRAMP
High authorization as undergoing assessment; this demonstration confers no
certification.

[fabric-gov]: https://learn.microsoft.com/en-us/fabric/enterprise/us-government-community-cloud-high
[foundry-gov]: https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/azure-government
[gov-models]: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-gov
[gov-deployments]: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types-gov
