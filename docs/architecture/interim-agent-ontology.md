# Interim agent and ontology architecture for Azure Government

**Status:** proposed architecture for discussion and implementation planning.
**Date:** December 11, 2026.
**Scope:** Quartermaster on Azure Government and Fabric GCC High.

This document proposes an interim capability that stands in for the parts of
Fabric IQ and Fabric data agent needed for governed, natural-language data
questions while those capabilities are unavailable in GCC High. It is not an
attempt to replace the Fabric IQ product or reproduce its complete feature set.
The intent is to build useful capabilities now, preserve reusable semantic
assets, and transition to native services when availability, security and
functional acceptance permit.

This is a design document, not a deployment record or authorization to change
live resources, identities, consent or permissions.

## 1. Intended user experience

A user asks a question without selecting a workspace, database or business
workflow. An agent discovers relevant sources within the user's permitted
discovery scope, consults business definitions and relationships, and determines
whether it can answer. It asks for clarification when necessary, queries through
governed tools as the user, and returns evidence and limitations.

The application collects and presents questions; it does not contain a growing
list of business routing decisions. Onboarding a compatible source should be a
governed registration and semantic-mapping operation, not an application release.

Discovery does not mean unrestricted tenant-wide crawling. Sources must be
supported, approved for this application, and visible through an authorized
discovery mechanism. Discoverability and permission to read data are separate.

## 2. Existing implementation versus proposed architecture

| Area | Existing baseline | Proposed direction |
|---|---|---|
| User interface | One question box, no mode selector | Retain a thin, source-independent question interface |
| Routing | API classifies between two predefined supply-chain/Explore capabilities | Agent discovers relevant sources and plans against available capabilities and ontology context |
| Data targets | Configured Lakehouse Gold and isolated exploration Warehouse | Multiple approved workspaces and sources, introduced incrementally |
| Data identity | Mandatory signed-in-user OBO for hosted Fabric reads | Preserve delegated user access at every data execution boundary |
| Semantics | Known schemas, tool contracts and deterministic calculations | Explicit, versioned entity, relationship, metric and source-binding catalog |
| Tool execution | Application-side handlers and bounded SQL execution | Governed tool service, preferably exposed through MCP |
| Calculations | Existing checked material-readiness calculation | Preserve as a versioned domain tool, not model arithmetic |
| Native intelligence | No deployed Fabric IQ ontology, Fabric data agent or MCP server | Interim implementation with replaceable adapters to future native services |

The deployed two-capability router is a transitional implementation, not the
target discovery architecture. The current
[service README](../../foundry/service/README.md#automatic-question-routing) and
[testing guide](../testing-and-validation.md) describe its actual behavior and
acceptance limits. Existing tests do not establish this proposal's behavior.

## 3. Government-cloud constraints

As reviewed on the date above:

- Fabric GCC High lists Fabric IQ ontology and related IQ items as unsupported;
  Fabric data agent is not among the supported items.
- Foundry prompt agents, function calling and MCP tools are documented for Azure
  Government. Foundry Hosted Agents and the native Microsoft Fabric tool are not.
- The existing App Service application can host custom orchestration and tool
  execution. This is not Foundry Hosted Agents.
- Lakehouse, Warehouse, Power BI semantic models, Eventhouse/KQL, Activator and
  API for GraphQL are documented GCC High building blocks, but their use here
  still requires feature-specific identity, networking and behavior validation.

In particular, the repository records an unresolved Government Fabric REST
inventory audience/consent path. Working SQL access or Power BI workspace
listing is not proof of complete Fabric discovery. Validate the required
metadata APIs before promising automatic discovery across ten workspaces.
An approved, curated catalog is a bootstrap option; it must not be presented as
live discovery or used to reveal metadata outside the caller's permitted scope.

See [service availability](../service-availability.md) and the official
[Fabric GCC High][fabric-gov] and [Foundry Government][foundry-gov] matrices.
Availability is not a compliance authorization or a guaranteed delivery date.

## 4. Logical architecture

```text
Signed-in user
      |
      v
Thin chat UI -> authenticated API
                       |
                       v
              Agent orchestration
              - interpret question
              - discover relevant sources
              - consult semantic context
              - clarify and plan
              - explain checked results
                       |
                       v
              Governed MCP tool boundary
              - authorize discovery and metadata
              - validate plans and tool arguments
              - enforce budgets and source restrictions
              - execute with delegated user identity
                |                 |                 |
                v                 v                 v
       Semantic/source      Source adapters     Domain tools
       catalog              SQL / semantic /   e.g. material
                            other approved     readiness
                            query interfaces
                                  |
                                  v
                         Approved Fabric sources
```

These are logical responsibilities, not a requirement for a microservice per
box. Initially, the authenticated API, agent runtime and tool service may share
an App Service deployment, with explicit internal interfaces. Business planning
belongs to the agent; authorization and execution belong to trusted code.
Co-location must not become a reason to retain domain routing in API handlers.

The starting preference is application-owned orchestration using the approved
Government model/prompt-agent capabilities and a controlled MCP client. Direct
Foundry-to-MCP execution is an option only after delegated-user propagation,
approval controls and Government reachability are proven.

### Component responsibilities

| Component | Owns | Does not own |
|---|---|---|
| UI/API | Sign-in, validated caller context, request lifecycle, clarification display, cancellation and evidence presentation | Business-domain dispatch or source-specific SQL |
| Agent | Question interpretation, candidate selection, clarification, bounded tool planning and answer composition | Permissions, credentials, arbitrary endpoints or invented business facts |
| Semantic catalog | Governed definitions, synonyms, relationships, metrics, provenance and source bindings | Permission grants or proof that a data query will succeed |
| Discovery provider | Supported item inventory and caller-visible metadata, filtered by application approval | Automatic access to every workspace or every schema |
| MCP tool service | Tool schemas, trusted caller context, authorization, plan validation, execution limits and audit events | Treating model arguments as identity or authorization |
| Source adapters | Approved connections, native query semantics, delegated execution and normalized evidence | Silent credential fallback or automatic security-policy translation |
| Domain tools | Tested calculations with explicit input, unit and version contracts | Model-generated arithmetic or unapproved business actions |

MCP is the tool protocol, not the ontology, discovery engine or permission
system. MCP tool listing alone does not discover Fabric datasets.

## 5. End-to-end question lifecycle

1. Authenticate the caller and enforce application admission. Create a request ID
   and a trusted, request-local security context.
2. Let the agent request relevant source candidates using question intent and
   business concepts, not caller-supplied identity or connection strings.
3. Filter candidates through approved-source policy and the supported discovery
   permission mechanism. Return only permitted metadata and supported operations.
4. Retrieve relevant ontology definitions, source bindings, metric meanings,
   relationship paths and freshness information.
5. Assess answerability. Clarify conflicting scope, terminology or time periods.
   If no suitable permitted source exists, say so without inventing an answer or
   disclosing inaccessible source names.
6. Propose a structured query or domain-tool plan using registered source and
   concept identifiers. Validate it in trusted code before execution.
7. Recheck authorization and execute under the user with per-request credentials,
   bounded rows, time, tool calls and resource consumption.
8. Validate evidence and calculations. Compose an answer that identifies source
   scope, relevant filters, observation time, assumptions and limitations.

Valid outcomes include an evidence-backed answer, a clarification, insufficient
data, unsupported analysis, access rejection or a dependency failure. These must
remain distinguishable without leaking restricted metadata.

An access denial must not trigger an automatic search of alternate sources to
obtain equivalent restricted information. Legitimate alternative-source use
requires an independently approved plan and authorization, not denial recovery.

## 6. Interim ontology

The interim ontology is a governed semantic model of the business domain plus
explicit mappings to physical data. It need not initially be an RDF/OWL platform,
an inference engine or a materialized graph.

Keep semantic definitions separate from source location and transport. A business
concept should retain its identity when its source moves or a connector changes.

The first [local JSON contract and synthetic catalog](../../ontology/README.md)
models Supplier, Part and Program definitions with source mappings and
validation. An offline consumer proves one dependency question using synthetic
rows and mocked permissions. These are isolated development artifacts, not a
deployed catalog, live agent, data-access service or ontology editor.
A separate local publication prototype now exercises validation, review,
immutable release and retirement using mock roles and transactional SQLite
storage. It does not authenticate approvals, change the planned Fabric SQL
catalog store or add live publication enforcement to exported JSON files.
A separate local-only FastAPI wrapper exposes the lifecycle for future UI
development, using explicitly enabled test identities and loopback requests.
It rechecks publication state for its active-release endpoint, but is not
authenticated, deployed or connected to the delegated data adapter.
The optional local React/TypeScript/Vite workspace now browses these catalog
definitions through a read-only React Flow diagram and exposes test-identity
lifecycle controls. It also supports copying an existing catalog into a new
draft version and form-based edits to existing definition/property metadata.
Existing versions can also be copied into separate, server-approved catalog IDs
with independent versions, workflow and history. This preserves the source's
definitions and mappings; it does not create a new domain model.
Local use-case assignments now pin one explicitly selected active published
catalog/version per server-admitted use case. Publisher-only changes use separate
assignment revisions and transactional history, with both use-case and catalog
scope checks. A local resolver rechecks the exact pin and publication state;
unassignment or retirement blocks resolution without selecting a latest/default
or fallback version. Several use cases can share a release. This is local mock
configuration, not live agent routing, source permissions or a global active
ontology pointer; the hosted question workflow and delegated adapter are unchanged.
The local workspace can also run the existing fixed supplier-dependency proof
against synthetic fixture evidence using that exact pin. Each request rechecks
assignment/publication state and the independent mock metadata/source/program
policy; answers retain the assignment revision, catalog/source versions,
snapshot and BOM evidence. Unsupported models, inaccessible/unassigned/retired
targets and invalid evidence fail without fallback. This is a deterministic
local proof, not natural-language interpretation, live data access or agent
orchestration.
An additional fixture-only Python/HTTP tool boundary now exposes pinned source
discovery, source-scoped semantic context and validated dependency-plan execution.
Discovery lists admitted catalog sources, not live Fabric inventory. Execution
requires the exact assignment reviewed by the planner, rechecks publication and
independent mock policies, and uses only the registered fixture evidence object.
These contracts prepare the tool boundary; they are not MCP transport, model
integration or a replacement for the existing hosted workflow.
The local workspace also provides a separate walkthrough for explicit source
selection, semantic inspection and structured dependency-plan review before
execution. It refreshes the pin after tool calls, hides mismatched context/results
and clears dependent state on source/supplier or workspace-context changes.
Reviewing the plan is local and does not query data or approve publication.
The original fixed synthetic-question action remains available unchanged.
An offline injectable planning contract now exercises up to two mocked planner
responses over those discovery/context tools. It accepts source selection,
clarification/unsupported outcomes or a strict dependency proposal, attaches the
pin in trusted code and rechecks publication before returning a plan. It never
executes evidence or sends rows/identity/grants to the planner. This is a bounded
contract/test harness, not proof of natural-language understanding or a live
agent. No model client or new UI/API entry point is wired.
The map can expand to a near-full-window view; node boxes can be rearranged
temporarily without saving layout or changing definitions.
Draft forms can append entity types, mapped properties and relationships,
including composite keys and complete same-source endpoint mappings, using
the existing revision-checked save and review reset. Existing IDs, keys and
mappings remain protected; graph-driven creation, deletion and source
provisioning are not implemented. This is not a drag-and-drop authoring tool
or a production UI.

**Deferred nice-to-have:** drag between entity handles to open the relationship
form with endpoints preselected. Configuration remains authoritative: require
meaning, cardinalities and complete object/key mappings before staging, then use
the normal draft save and review workflow. Keep form-only creation available for
keyboard access; existing edges must not be accidentally reconnected.

### Minimum catalog contracts

| Record | Required meaning |
|---|---|
| Entity type | Stable concept ID, business name, description, owner, synonyms, key definition and grain |
| Property | Meaning, source mapping, type, unit/currency, null semantics and sensitivity |
| Relationship type | Stable ID, source/target entity types, direction, cardinality, join/key mapping and business meaning |
| Entity identity mapping | Source-qualified keys and approved cross-source mappings; no matching by display name alone |
| Metric/calculation | Definition, authoritative execution engine/tool, inputs, filters, units, version and validation examples |
| Source binding | Logical source ID, workspace/item reference in protected configuration, supported adapter, approved objects and semantic mappings |
| Provenance/freshness | Source owner, lineage, effective/as-of time, refresh expectations and quality limitations |
| Governance | Approval state, version, reviewer, metadata visibility policy and change/deprecation history |

Relationships may require attributes such as quantity, unit, validity interval,
snapshot and provenance. A source-key/target-key pair alone is not always enough.
Existing foreign keys or governed views can express relationships; bridge tables
are useful where appropriate, not mandatory for every relationship.

Catalog policy references support discovery filtering but are not a duplicate,
permanently cached copy of Fabric permissions. The underlying source remains an
authorization authority during execution.

### Initial Quartermaster domain

| Concept or relationship | Interpretation to preserve |
|---|---|
| Supplier supplies Part | Source-qualified supplier/part identities and validity |
| Program requires Part | Requirement quantity, unit, need-by date and snapshot |
| BOM links Program and Part | BOM/version context and applicability |
| Purchase Order Line supplies Part | Supplier, quantity, expected receipt, status and allocation |
| Stock Allocation satisfies Requirement | Reserved quantity and explicit requirement/program scope |
| Material readiness | Versioned calculation using authorized requirements, stock and allocated receipts |

For example, "Which programs are affected if this supplier is late?" requires
more than finding a table containing `SupplierId`. The agent needs to distinguish
recorded dependencies from a delay scenario, resolve the supplier identity,
select compatible snapshots, and invoke approved calculations where needed.
Material readiness still does not establish a program delivery-slip forecast.

### Where definitions live

Use the entity catalog for stable concept IDs, bindings, ownership and discovery
metadata. Where a governed Power BI semantic model owns a business metric, the
catalog references that metric and its version; query it through an approved
semantic adapter rather than silently reproducing its DAX in SQL.

For operational calculations not represented there, reference a tested domain
tool. Do not maintain conflicting definitions in prompts, SQL, semantic models
and application code. Expose relevant definitions through the semantic tool
interface; their presence in a semantic model does not automatically make them
available to the agent.

## 7. Proposed MCP contracts

The following are logical operations for discussion, not implemented tools or
standard MCP-defined Fabric APIs.

| Operation | Agent-supplied input | Controlled result or execution |
|---|---|---|
| `discover_sources` | Intent, concept hints and bounded search criteria | Relevant approved, caller-visible source handles, descriptions and capabilities |
| `get_semantic_context` | Candidate handles and business concepts | Authorized definitions, relationship paths, metric references and bindings |
| `describe_source` | Registered source handle | Caller-visible schema, supported operations and freshness |
| `execute_query_plan` | Source handle and structured read plan | Validated, bounded delegated execution and evidence envelope |
| `run_domain_analysis` | Registered analysis ID and validated parameters | Authorized calculation inputs, deterministic result and version |

Tool requests never accept a model-selected user identity, entitlement list,
credential, arbitrary server URL or unregistered connection. Runtime caller
context is attached by trusted infrastructure outside the model's arguments.

Start with structured plans and backend-generated read queries. Arbitrary SQL,
DAX or KQL execution is not an initial capability. Each additional query
language, operator, join or analysis requires adapter validation and acceptance.

Results should include request/tool IDs, source and semantic versions, scope,
filters, as-of time, row/truncation indicators and calculation provenance.
Return only the minimum authorized evidence needed for the answer. Unlike the
current classification-only router, a future answering agent may receive
authorized result rows; explicitly approve that data/model boundary and its
retention policy before implementation.

## 8. Identity, permissions and isolation

- Preserve Government Entra authentication and existing admission/program/view
  restrictions until an explicitly approved replacement passes equivalent tests.
- Use delegated user identity for all Fabric reads. Managed identity may invoke
  Foundry or access approved supporting services, never provide SQL fallback.
- Validate each protected service's token audience and authorization. A browser
  token for the API must not be forwarded indiscriminately to MCP or Fabric.
  Prove the required Government token-exchange/consent chain for each adapter.
- If an MCP hop cannot preserve authorized delegated execution, fail closed or
  retain that connector inside the trusted runtime pending a supported design;
  do not replace the user with a service identity.
- Discovery, semantic metadata, source rows and relationship traversal all need
  appropriate protection. Exposing hidden entity names or graph edges can leak
  information even when the final answer omits restricted rows.
- SQL, semantic-model, GraphQL and KQL security are not interchangeable. Power BI
  RLS does not automatically protect SQL or copied Eventhouse data.
- Scope caches and conversations by caller and authorization context. Revalidate
  permission-sensitive operations; revocation must not leave reusable result
  caches or connections available to another user. Keep credentials request-local.
- Treat retrieved descriptions, schemas and data as untrusted content, not
  instructions. They cannot change tools, credentials, policies or execution limits.

Start read-only. Activator actions, writes and operational automation require a
separate authorization, approval and audit design.

## 9. Onboarding ten disparate workspaces

Onboarding remains deliberate, but should not require application routing code.

1. Validate the workspace's Government discovery path and supported source types.
2. Register approved sources, owners, connectors and permitted discovery metadata.
3. Bind entities, properties and metrics to their physical representations.
4. Resolve cross-source identifiers, units, grain, time periods and authoritative
   sources. Keep unrelated domains separate rather than inventing relationships.
5. Configure required delegated access and approvals without granting broader
   rights merely to make discovery convenient.
6. Validate representative allowed/denied questions and publish a catalog version.

| Addition | Expected maintenance |
|---|---|
| More rows in an existing source | Data-quality/freshness validation; no application routing change |
| Compatible source in another workspace | Source registration, semantic bindings, permissions and acceptance |
| New business domain using supported adapters | Definitions, relationships, metric/tool registration and evaluation cases |
| New source technology or unsupported operation | Connector/tool implementation and delegated-access validation |

Initially answer from one suitable source per plan. Multi-source answers are a
later capability: authorize every input and validate join keys, scope, units,
grain and time compatibility. Shared names or common workspace ownership are not
sufficient grounds for joining data. Never silently mix the current Gold
four-supplier scope with the isolated Warehouse one-supplier scope.

## 10. Physical data and optional services

Reuse curated Lakehouse Gold where suitable; do not require copying every
onboarded dataset into a central Lakehouse. Data movement needs its own ownership,
freshness, residency and authorization design.

| Building block | Role | Initial requirement |
|---|---|---|
| Lakehouse/Warehouse SQL | Governed structured-data execution | Reuse existing supported paths |
| Power BI semantic model | Authoritative business measures and relationships | Add when semantic querying is required and Government delegated APIs are validated |
| Eventhouse KQL graph | Explicit multi-hop/dependency questions | Optional; validate operator support, refreshed data and separate permissions |
| API for GraphQL | Typed access to curated entities | Optional adapter, not an ontology or automatic discovery replacement |
| Activator | Event-driven rules and actions | Deferred from the initial read-only question experience |

Native ontology graph projection currently has stricter binding requirements
than ontology context: supported Delta sources, entity keys and eligible
relationships. Semantic-model-bound entities are not currently eligible for that
projection. Keep graph readiness separate from a universal "Delta only" rule.

## 11. Execution controls and evidence

Use a bounded agent loop, not unrestricted autonomous exploration. Agree explicit
limits for discovery candidates, metadata size, model/tool calls, query cost,
rows, duration, context size and cancellation before enabling the new path.
Retain existing limits until their replacements are measured and approved.

Record sanitized request IDs, source/tool choices, catalog/model/prompt versions,
authorization outcomes, timing, truncation and calculation versions. Do not log
credentials, bearer tokens or unrestricted question/result content. Decide
retention and access controls before enabling durable history or richer traces.

The answer contract should distinguish recorded facts, deterministic calculations
and explanatory text. Validate numerical/source claims against tool evidence;
surface missing data, stale snapshots and incompatible scope rather than
fabricating a unified answer.

## 12. Phased build and acceptance

| Phase | Deliverable | Exit evidence |
|---|---|---|
| 0. Agree the contracts | Component boundaries, ontology vocabulary, source ownership, tool/answer contracts and initial question set | Reviewed decisions; no production changes implied |
| 1. Prove discovery and identity | One approved source-discovery path and delegated tool execution through the proposed boundaries | Government audience/consent/reachability proof; metadata and row-access allow/deny checks with approved users |
| 2. Build the semantic foundation | Versioned supplier/part/program catalog and bindings to existing data | Definitions, identity mappings, units, snapshots and known-answer examples reviewed |
| 3. Prove one agent-driven vertical slice | Thin UI/API -> agent -> discovery/semantic tools -> bounded execution -> cited answer | Source selected without hardcoded business routing; clarification, unsupported and denied cases pass |
| 4. Add a disparate source | Another workspace/domain through an existing adapter | Onboarding without UI/API routing changes; source ambiguity and permission isolation verified |
| 5. Expand deliberately | Additional domains, approved analyses and optional cross-source/graph queries | Versioned quality/cost/latency evaluation and source-specific acceptance |
| 6. Transition to native services | Native Fabric IQ/data-agent adapters when available and approved | Functional, identity, security, evidence and operational parity before retiring interim components |

Keep the existing accepted workflows available during an isolated, feature-gated
pilot. Their preservation is not permission to fall back to them after a denied
agent request. Promote separately after acceptance, retain a compatible OBO-only
rollback baseline, and do not silently change existing explicit API contracts.

### Acceptance scenarios

- Find a suitable authorized source and return a known, source-cited answer.
- Onboard another compatible source without changing application routing code.
- Clarify a bare supplier count rather than choosing an incompatible dataset.
- Distinguish discoverable-but-unreadable sources and hidden metadata without leaks.
- Reject model/user attempts to supply identities, credentials, endpoints or scope.
- Reject invalid plans, unsupported operations and prompt injection from metadata.
- Recheck revoked access and prevent cross-user reuse of tokens, caches or context.
- Preserve metric semantics, units, snapshot/grain and deterministic calculation parity.
- Bound tool loops, timeouts, dependency failures, cancellation and query budgets.
- For later multi-source/graph paths, prove every input's authorization and relationship compatibility.

Reuse the [customer testing guide](../testing-and-validation.md) and add focused
tests for each new behavior. Do not relabel fixture tests as live OBO acceptance.
Concurrent-user isolation remains customer-owned acceptance for the customer's
deployment, not a completed operator check or an automatic benefit of MCP.

## 13. Transition to native Fabric IQ

Design for reuse, not a promised configuration-only cutover.

| Interim asset | Intended future treatment |
|---|---|
| Entity/property definitions, synonyms and stable IDs | Map into native ontology constructs; preserve identifier crosswalks |
| Source and relationship bindings | Reuse where compatible; verify native eligibility and permissions |
| Governed semantic models/measures | Reuse and evaluate native ontology generation; inspect resulting metrics |
| Deterministic analysis tools | Retain unless a native capability demonstrably provides equivalent results |
| Discovery/query adapters | Replace behind stable logical contracts after native delegated behavior is proven |
| KQL graphs/custom projections | Compare with native graph behavior; retire only when acceptance passes |
| MCP and presentation contracts | Keep where useful; do not assume native APIs expose identical interfaces |

Microsoft documents manual review/completion of generated ontology keys,
relationships and bindings. Rule migration, calculated-column behavior, graph
eligibility and security equivalence must be evaluated rather than assumed.
There is no committed GCC High arrival date in this plan.

## 14. Decisions to resolve before implementation

| Decision | Starting proposal / unresolved gate |
|---|---|
| First vertical slice | One known Quartermaster question plus an explicitly scoped recorded-data lookup; retain source-ambiguity tests |
| Catalog storage | Versioned structured records with reviewed publication; select the physical store after agreeing the contracts |
| Discovery bootstrap | Validate supported delegated inventory APIs; use a clearly labeled curated registry where live discovery is not yet possible |
| MCP placement | Co-locate initially if useful; prove authentication and delegated execution before introducing another service hop |
| Semantic authority | Reference existing governed definitions and tools; avoid duplicate metric implementations |
| Agent context/history | Ephemeral, caller-scoped context initially; durable history requires retention/revocation decisions |
| Expansion gate | Start single-source and read-only; independently approve cross-source joins, graphs and actions |
| Production readiness | Customer security/compliance review, least privilege, operational ownership, load and isolation acceptance |

The next design artifact should be a concrete example: one question, the
ontology concepts it uses, the authorized discovery response, the proposed tool
plan and the final evidence envelope. Agree that example before implementing
the orchestration or expanding across workspaces.

## 15. References and source material

- Supplied design: [`FabricGCCH_Ontology.pdf`](FabricGCCH_Ontology.pdf) and
  [companion architecture HTML](Fabric_GCCH_Interim_Ontology_Architecture.html).
  This proposal extends their semantic foundation with an explicit agent,
  discovery and governed execution plane.
- [Current permission-aware chat plan](../fabric-permission-aware-chat.md).
- [Deployment and acceptance record](../customer-deployment.md).
- [Fabric GCC High availability][fabric-gov].
- [Foundry Agent Service in Azure Government][foundry-gov].
- [Use ontology as context in Fabric data agent][ontology-context].
- [Generate ontology from semantic models][ontology-generation].
- [Materialize an ontology graph][ontology-graph].

The native ontology references describe commercial/preview capabilities, not
features already available or approved in this Government deployment.

[fabric-gov]: https://learn.microsoft.com/en-us/fabric/enterprise/us-government-community-cloud-high
[foundry-gov]: https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/azure-government
[ontology-context]: https://learn.microsoft.com/en-us/fabric/data-science/data-agent-ontology-sources
[ontology-generation]: https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-generate-from-semantic-models
[ontology-graph]: https://learn.microsoft.com/en-us/fabric/iq/ontology/how-to-use-ontology-graph
