# Interim agent and ontology architecture for Azure Government

**Status:** proposed architecture for discussion and implementation planning.
**Date:** December 11, 2026.
**Scope:** Quartermaster on Azure Government and Fabric GCC High.

**Persistence decision update — December 13, 2026:**
[ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md) selects Fabric SQL
database as the authoritative target for ontology management **and**
ontology-managed business entities, relationships and evidence, with persistent,
trackable history. It supersedes Lakehouse/Delta persistence for this track;
current implementations remain unchanged pending a separately scoped migration.
Fabric SQL availability is operator-confirmed as of December 13, 2026, not an
unresolved general-availability blocker; no availability investigation is
needed. This does not establish agent-verified provisioning or readiness:
workspace/capacity selection, exact database endpoint, permissions/OBO,
schema/history design and rollout remain separately scoped decisions.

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
| Ontology persistence | Isolated SQLite lifecycle/assignments and synthetic fixture evidence; not hosted governance | Fabric SQL database for definitions, mappings, versions, governance, assignments and ontology-managed entities/relationships/evidence with history ([ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md)) |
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
storage. It does not authenticate approvals, implement the Fabric SQL system
of record selected by [ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md)
or add live publication enforcement to exported JSON files.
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
agent. This synchronous contract has no model client or UI/API entry point.
A separate default-off deterministic mock planning panel now supports explicit
review and fixture execution; the optional mock-verified Government SDK transport
remains unwired. See the implementation and qualification boundary in section 14.
The mock and SDK library wrappers now share one governed async orchestration core;
only the mock wrapper is configured in the local API/workspace.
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

The authoritative ontology persistence target is **Fabric SQL database**, per
[ADR 0001, December 13, 2026](../adr/0001-fabric-sql-ontology-persistence.md).
This includes definitions, mappings, versions, governance, releases/assignments
and ontology-managed business entities, relationships and evidence—not merely
catalog metadata. Persistent revisions, lineage, release/pin history, atomic
changes plus audit, and correction/deletion controls are required. SQL alone
does not guarantee immutable or tamper-proof history; physical schema,
versioning/audit mechanisms and retention remain design decisions.

This explicitly supersedes the Lakehouse/Delta entity-record and relationship-
bridge persistence proposed on page 1 of the historical
[ontology PDF](FabricGCCH_Ontology.pdf). Its Power BI semantics and page 2 native
migration direction remain historical context, not deployment commitments.
The PDF and companion HTML are preserved unchanged.

The current hosted synthetic Lakehouse Gold workflow and isolated SQLite
prototype remain unchanged. External approved sources may still be queried
in place; not every onboarded dataset must be copied into SQL. Any future
Lakehouse/Delta analytical projection is derived, not the ontology system of
record. Data movement requires a separately approved ownership, freshness,
residency, authorization, history-verification and rollback plan.

| Building block | Role | Initial requirement |
|---|---|---|
| Fabric SQL database | Target ontology management and ontology-managed business-data system of record with history | Design schema/history, qualify Government delegated access and approve migration separately; not provisioned by this decision |
| Lakehouse/Warehouse SQL | Existing hosted/external-source structured-data execution | Preserve current paths until separately scoped migration; not target ontology persistence |
| Power BI semantic model | Authoritative business measures and relationships | Add when semantic querying is required and Government delegated APIs are validated |
| Eventhouse KQL graph | Explicit multi-hop/dependency questions | Optional; validate operator support, refreshed data and separate permissions |
| API for GraphQL | Typed access to curated entities | Optional adapter, not an ontology or automatic discovery replacement |
| Activator | Event-driven rules and actions | Deferred from the initial read-only question experience |

Native ontology graph projection currently has stricter binding requirements
than ontology context: supported Delta sources, entity keys and eligible
relationships. Semantic-model-bound entities are not currently eligible for that
projection. Keep graph readiness separate from a universal "Delta only" rule.
These projection constraints do not reverse the SQL persistence decision or
establish that SQL-to-native migration is supported without qualification.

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
| Ontology persistence target — decided 2026-12-13 | Fabric SQL database for management and ontology-managed business records/evidence, per [ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md); supersedes Lakehouse/Delta persistence, not current runtime behavior |
| SQL physical/history design — open | Schema, revision/as-of representation, lineage, immutable-release enforcement, atomic audit, correction/deletion/retention, integrity protection, recovery and migration verification remain unresolved |
| Discovery bootstrap | Validate supported delegated inventory APIs; use a clearly labeled curated registry where live discovery is not yet possible |
| MCP placement | Co-locate initially if useful; prove authentication and delegated execution before introducing another service hop |
| Semantic authority | Reference existing governed definitions and tools; avoid duplicate metric implementations |
| Agent context/history | Ephemeral, caller-scoped context initially; durable history requires retention/revocation decisions |
| Expansion gate | Start single-source and read-only; independently approve cross-source joins, graphs and actions |
| Production readiness | Customer security/compliance review, least privilege, operational ownership, load and isolation acceptance |

The next persistence design scope is the Fabric SQL schema, history/governance
and migration specification described in ADR 0001, including Government
endpoint/per-user OBO qualification with no SQL service-identity fallback.
Use one concrete question, its ontology concepts, authorized discovery response,
tool plan and evidence envelope to check that design against the existing
contracts before implementation or broader orchestration.

The existing Checkpoint A SQLite exporter remains local-only and optional for
an already existing synthetic published pin. Do not require persistent SQLite
setup or a local export before SQL design; absent prerequisites leave that
local preparation pending. This target decision authorizes documentation, not
cloud provisioning, credentials/grants, live inference, data moves or destructive
cutover. Planner must reconcile subsequent plan/roadmap scope independently;
this update does not close human acceptance or live-readiness gates.

### Planning-only live-model pilot (proposed)

**Design reviewed against public documentation December 12, 2026. Live pilot
not integrated, invoked or approved for live processing.** The offline
[`plan_question` contract](../../ontology/README.md#offline-bounded-planning-contract)
has mocked-response tests; those tests do not prove natural-language quality,
Government model compatibility, credential access or retention behavior.
This design adds no resource, role assignment, model client, endpoint or UI.

**Local implementation status:** the separately approved
[`mock_planning.py` boundary](../../ontology/README.md#default-off-async-mock-transport)
now tests minimized structural projection, wire-to-local normalization and
cancellable async orchestration using injected mock transport/token counting.
It is default-off and admits only a conservative synthetic question template;
it does not qualify tokenization, natural-language quality, live inference or
retention. A separately approved, optional
[Government SDK transport](../../ontology/README.md#government-planning-sdk-transport-mock-verified-only)
now implements strict settings, minimized request validation, Government scope
overrides, exact request/redirect guards and request-local async cleanup, tested
with mocked SDK/network/token access only. It requires an injected credential
factory and qualified token counter; there is no automatic sign-in or runtime
integration. Deployment and live acceptance requirements remain pending.
The separately approved
[governed SDK planning library](../../ontology/README.md#governed-sdk-planning-library-mock-verified-only)
now connects that transport to the shared async core under mocked SDK/network/
token tests. It preserves discovery/context admission, at most two model calls,
trusted assignment attachment, final publication/pin checks and the overall
deadline. The existing deterministic mock wrapper retains its contract; no SDK
API/UI/launcher mode is configured.
The [local qualification record](../../ontology/README.md#local-planning-qualification-record-mock-only)
now gates that SDK wrapper using exact settings/declared target, installed
dependency versions, prompt/wire/implementation fingerprints, limits and
time-bounded mock-evidence references. Only drafts and mock-verified records are
recognized; no live-qualified status or authenticating approval service exists.
The [proposed synthetic acceptance corpus](../../ontology/README.md#proposed-synthetic-planning-acceptance-corpus)
now supplies 28 explicit expectations and a local scorer. Mocked SDK replay uses
fresh published fixtures and independently captured calls/pins; qualification
records bind the exact corpus and evaluator fingerprints. A passing replay does
not approve the proposed expectations or qualify natural-language/model quality.
Async cancellation assumes cooperative transport; synchronous metadata/token
work is not made preemptible. The separately approved
[opt-in mock planning workspace](../../ontology/README.md#opt-in-mock-planning-workspace)
now adds a default-off local API/panel with deterministic responses, explicit
review and separate fixture execution. Existing proof/walkthrough paths remain
available. Its fixed mock token count is not model qualification; browser aborts
do not establish server-disconnect cancellation. No live-model integration or
cloud action is authorized by this local workflow.

#### Scope and deployment approach

The next implementation proposal is an isolated, default-off model adapter that
produces a dependency plan, clarification or unsupported outcome. Keep
orchestration in trusted application code and use stateless **Responses API**
requests to an explicitly approved Government deployment. Do not create a
Foundry Hosted Agent, persistent prompt-agent version or conversation for this
pilot, or modify the existing deployed question router and agents.

Microsoft documents [Responses API availability in Azure Government][pilot-gov].
The existing `foundry/service/question_routing.py` and
`exploration_questions.py` demonstrate project-client inference with Government
credentials, `store=False`, no tools and no SDK retries. They are reference
patterns, not authorization to reuse their deployment or identities. The
conversation-creating path in `foundry/agents/assisted_questions.py` is **not**
the storage pattern for this pilot.

The selected model/version must independently pass strict-output and identity
qualification. General API availability does not establish a particular
deployment's schema support, quota, latency or compliance. Do not fall back to
Chat Completions, another model, another region or the existing hosted workflows
after failure. A changed API choice requires a separately reviewed adapter.

#### Concrete request and model boundary

Start with the operator-reviewed synthetic question:
**"Which programs depend on DEMO-SUP-001?"** and the explicit
`supply-chain-impact` pin. The published catalog contains Supplier, Part and
Program, with Supplier supplies Part and Program requires Part.

```text
Approved synthetic question + trusted caller/use-case policy
    -> resolve published pin and discover admitted catalog sources
    -> minimized source candidates -> model source-selection request
    -> validate offered source, retrieve source-scoped semantic context
    -> minimized semantic concepts -> model planning request
    -> validate proposal, attach expected assignment, recheck active pin
    -> display plan / clarification / unsupported; stop

Separate operator action, not a model capability:
    review plan -> existing fixture execution tool -> checked evidence
```

Discovery remains **curated catalog discovery**, not live Fabric inventory.
The first live-model pilot must still use local synthetic catalogs and fixture
tools. It neither reads Fabric nor demonstrates production metadata admission.
Do not expose the test-identity API remotely or describe its mock actors as
authenticated human approvals.

Apply an explicit outbound allowlist rather than serializing the offline
callable's entire payload:

| Model input | Allowed content | Excluded content |
|---|---|---|
| Both stages | Approved synthetic question, fixed versioned instructions and stage-specific wire schema | Bearer tokens, caller identity/roles/program grants, credentials, arbitrary endpoints, history, evidence |
| Source selection | Admitted logical source handles, reviewed descriptions, supported operation and fixed snapshot | Connection/authentication references, workspace/item resource identifiers, physical objects/columns, catalog audit |
| Planning | Selected source handle; relevant logical entity/property IDs, names, meanings, types, units and keys; relationship IDs/endpoints/cardinality; fixed snapshot | Physical bindings/join columns, connection settings, unrestricted catalog document, rows or calculated facts |

Keep the catalog ID/version, assignment revision and source-to-physical registry
in trusted request-local state; the model does not choose the pin. The backend
already determines which sources support `supplier_dependencies`, so physical
SQL mappings are not needed for model interpretation. A dedicated projection
must strip excluded fields before the SDK sees a request and fail on missing or
oversized relevant context rather than silently broadening or truncating it.

Descriptions are untrusted data, not instructions. A catalog's synthetic flag
or a synthetic-looking supplier ID does not prove that its free text is safe
to export. Initial live requests and release metadata require operator review;
real customer text, CUI and other sensitive content remain outside this pilot.
An unrestricted question box requires its own data-boundary approval.

#### Strict wire schema and local semantic validation

Do **not** pass the offline contract's root `oneOf`, `const` and
length/pattern constraints directly to the provider. Microsoft documents a
[structured-output JSON Schema subset][pilot-schema], including a root object,
required fields and `additionalProperties: false`; several local validation
keywords are unsupported.

Use fixed, all-required wire records with nullable inactive fields:

| Stage | Required wire fields | Allowed outcomes |
|---|---|---|
| Select source | `outcome`, `source_id`, `message` | `select_source`, `clarification`, `unsupported` |
| Propose plan | `outcome`, `operation`, `source_id`, `supplier_id`, `message` | `plan`, `clarification`, `unsupported` |

For a plan, the operation is `supplier_dependencies`, the source must be the
inspected source, the supplier must satisfy the existing synthetic-ID contract,
and `message` must be null. For terminal outcomes, all selection/plan fields must
be null and `message` must be nonempty and within the local text limit. Source
selection requires an offered handle and a null message. Mixed outcomes,
populated inactive fields and unknown fields are errors, not repairable responses.

For example, the second wire response may be:

```json
{
  "outcome": "plan",
  "operation": "supplier_dependencies",
  "source_id": "quartermaster-gold",
  "supplier_id": "DEMO-SUP-001",
  "message": null
}
```

The adapter validates and normalizes that record to the existing local
proposal, then local validators check all constraints omitted from the provider
schema. Decode one finite JSON object with duplicate-key rejection; reject code
fences, unsolicited text, tool calls, unknown output items, refusals and
incomplete responses without retry. Refusal/filter/dependency failures remain
distinct from a valid `unsupported` planning outcome. Do not log reasoning text.

The accepted reviewed plan adds the **server-resolved** `expected_assignment`.
For this fixture example, the target is `quartermaster-supply-chain / 0.1.0`;
the revision comes from the actual request, never a fixed `1` or model output.
Validate the final plan against the existing governed tool schema and recheck
publication and assignment before returning it. Later execution resolves again.

Schema validity is not proof that a plan answers the question. Before returning
a live proposal, require the supplier identifier to be explicitly present in
the approved question; ambiguous names, multiple suppliers, unsupported filters,
requested dates/scenarios and missing identifiers must clarify or decline rather
than be invented or silently dropped. This is a narrow parameter/coverage check,
not a new hardcoded business router. Representative natural-language acceptance
still needs human-reviewed expected outcomes.

#### Configuration and identity proposal

Settings belong to the isolated ontology library, not existing hosted settings.
The SDK's manual `PlannerSettings.from_environment` parser now implements the
four names below against an explicitly provided trusted mapping and endpoint
allowlist. No launcher, API or hosted runtime reads them automatically. The
local mock-qualification manifest is implemented; live credential/deployment
acceptance remains proposed:

| Setting | Proposed rule |
|---|---|
| `ONTOLOGY_PLANNER_ENABLED` | Defaults false; no client creation or token acquisition while disabled |
| `ONTOLOGY_PLANNER_PROJECT_ENDPOINT` | Explicit approved Government project URL; HTTPS, exact host/path allowlist, no userinfo/query/fragment |
| `ONTOLOGY_PLANNER_DEPLOYMENT` | One operator-approved deployment name; no model-selected name or fallback |
| `ONTOLOGY_PLANNER_AUTH_MODE` | `government-developer` or `managed-identity`; requires an explicitly injected async credential factory matching separately approved identity/cloud/tenant. A mode string does not verify a principal; no automatic chain or API-key fallback |
| Pilot qualification manifest | Local mock-only record now binds model/version, deployment type/region, upgrade policy and credential/tokenizer-profile declarations, exact SDK/code/prompt/wire/projection fingerprints, limits and expiring evidence references. The SDK wrapper rejects missing/stale/incompatible records. This does not inspect remote facts or authenticate approval; live qualification is still pending |

The documented project URL shape is
`https://{resource-name}.services.ai.azure.us/api/projects/{project-name}`.
Preserve Government authority `login.microsoftonline.us` and the existing
Foundry scope `https://ai.azure.us/.default`; do not copy the commercial URLs
or token scopes from generic SDK examples. Resolve all configuration outside
browser/model arguments. Reject redirects to unapproved hosts.

The operator must verify the selected principal's actual inference permission
and least-privilege role before live use; subscription ownership alone is not
data-plane authority. No grants or PIM activation are requested by this design.
Managed identity may invoke Foundry; it must **never** become a Fabric SQL
fallback. Any future hosted Fabric read still requires authenticated per-user,
certificate-backed OBO and separately approved source access.

A deployment alias or local manifest does not make a remote model immutable.
Confirm its actual version and upgrade policy at qualification; stop and
requalify after a change rather than silently accepting an upgraded model.
Do not modify the existing accepted deployment to obtain a pin.

#### Request controls, storage and observability

Use `store=False`, no conversation/previous-response ID, no tool definitions,
`tool_choice="none"` and disabled SDK retries. No Files, vector stores, memory,
batch jobs, prompt-agent persistence or provider-side tool execution is needed.
Application context is request-local with no reusable cross-caller cache.

| Control | Existing offline bound / proposed live requirement |
|---|---|
| Planning calls | At most two; no repair, continuation, retry or alternate-source search |
| Metadata tools | At most discovery and one semantic-context read; no evidence tool |
| Byte/character limits | Preserve 2,000 question characters, 128 KiB input and 16 KiB output per planner call |
| Token limits | Proposed 8,192 input tokens and 1,024 output tokens per call, including instructions/schema and model reasoning where applicable; validate against the selected model |
| Time limits | Proposed 5-second connect, 20-second per-call read and 45-second overall deadline; clamp each stage to remaining time and stop before another call |
| Cancellation | A cancellable async transport/orchestration boundary must close pending local work; abandoning a request cannot revoke submitted cloud processing or guarantee no charge |
| Result | Plan or clarification/unsupported only; no model-generated factual answer or automatic execution |

These time/token defaults need approval and qualification, not claims about
the existing synchronous `plan_question` callable. A thread wrapper around that
callable is not a cancellation guarantee. A later implementation must introduce
a tested cancellable boundary while preserving the offline contract and
publication checks. Failures must never leave a stale plan executable.

`store=False` is **not a zero-retention or compliance guarantee**. Review the
[data-processing documentation][pilot-privacy], Government-specific terms,
content filtering, resource logging, abuse-monitoring behavior and actual
deployment settings before any live request. Microsoft notes
[Government-specific abuse-monitoring differences][pilot-deployments].
Do not infer Government behavior solely from commercial defaults.

The chosen deployment type determines processing location:
Government DataZone is not a single-region guarantee. Record and approve the
[Government deployment type and residency scope][pilot-deployments].
No SKU, model or region is selected or provisioned here.

Keep raw questions, metadata, model output, reasoning, bearer tokens and
credentials out of application logs. No durable traces/history are enabled by
this pilot design. Approved diagnostics may contain only random request IDs,
stage/outcome codes, call counts, timing/token usage and qualified version
identifiers. Retention/access controls for even those diagnostics need an owner.
Run known-answer evaluation locally; do not assume Foundry hosted evaluation
services are available in Government.

#### Approval and acceptance gates

| Gate | Required evidence / scope |
|---|---|
| Design only (this slice) | Proposed boundary, wire normalization, credential/configuration rules and acceptance scenarios; no cloud actions |
| Local adapter implementation | Local mock boundary, optional Government SDK transport and shared governed SDK library orchestration implemented after separate approvals, with SDK/network/token operations mocked; tests cover configuration, projection/normalization, authority/pin checks, scope/destination controls, failures and cleanup. No actual token acquisition, inference or SDK API/UI/runtime integration |
| Local qualification record | Separately approved mock-only manifest/validation implemented; drafts, unknown live claims, expired reviews and profile drift fail closed, including between SDK stages and before returning. Evidence handles and target declarations are not verified cloud facts, signed approval or permission for live inference |
| Synthetic acceptance proposal | Local corpus/scorer and network-blocked mocked SDK replay implemented. Exact outcomes, trusted pins, call/tool bounds and no evidence execution are checked; proposed expectations, single-source fixtures and scripted responses are not human/live acceptance |
| Live inference qualification | Explicitly approve resource/principal/model, processing/retention boundary, synthetic request corpus, quotas and spend; test the exact Government endpoint/API/model without provisioning or grants unless separately authorized |
| Isolated integration | Separately approved default-off deterministic mock API/workspace implemented with explicit review and separate fixture execution; preserve existing flows/test-identity isolation. Live-model integration still requires separate approval and qualification; no public deployment |
| Live source expansion | New approval and real metadata/Entra/OBO acceptance; no inference from fixture tests and no automatic promotion to Fabric reads |

Live qualification must include known-source plans, missing/ambiguous supplier
clarification, unsupported schedule forecasts/writes/joins, multiple-source
ambiguity, no admitted source, metadata-visible but execution-denied scope,
hidden-source/injected-argument rejection, wrong/missing identifiers, changed or
retired pins, malformed/refused/incomplete output and bounded dependency failure.
Model quality is measured against reviewed expected outcomes, not JSON shape
alone. Rejected model plans never trigger an alternate source or model.
The bundled local corpus exercises these boundaries with mocks except
simultaneously eligible-source ambiguity, which the fixed single-source
registry cannot represent. Its forecasts/writes/joins/paraphrases clarify at
the current pre-model template gate; this is explicitly not model-understanding
evidence. The offline scorer checks structured outcomes and independent traces,
not the semantic adequacy of free-form terminal messages.

If the operator later explicitly executes the accepted fixture plan, expected
evidence remains `DEMO-PROG-001`, `DEMO-PART-001`, `DEMO-BOM-001` and snapshot
`2026-12-01`, with the current assignment/catalog provenance and authorized-empty
caveats. That separate action is not permission to send evidence to a model or
connect live Fabric. Customer-owned concurrent-user acceptance remains outside
the operator backlog.

#### Live-qualification readiness review (planning only)

**Disposition: not ready for live execution.** This is an unapproved decision
checklist, not a run permit, credential configuration or qualification result.
No actual resource, principal, deployment, model/version, tokenizer or monetary
budget has been selected or inspected for this pilot. No service call, sign-in,
resource change or inference is authorized by completing or merging this text.

The recorded pre-runner baseline is merge `a38e693909382f1a2e67b5e6aff313fbfcb58e01`
([PR #49](https://github.com/Coding-Forge/quartermaster/pull/49)): 74 contract,
29 API and 33 SDK tests passed, including all 28 proposed mocked acceptance cases;
all seven PR checks passed. This proves local contract/replay behavior only.
The existing workspace remains deterministic and mock-only.

Two tooling gaps are deliberate blockers, not switches to enable:

- The qualification record recognizes only `draft` / `mock-verified` with
  `local-mocked-sdk-only` scope. It cannot authorize or certify a live test.
  The low-level transport can make requests when explicitly called; its
  availability is not approval to bypass the governed wrapper or its checks.
- The scorer accepts `mode: mocked-sdk-replay` and always reports live-model
  quality unverified. It must not be used to relabel live observations as mocks,
  or to promote passing scripted results into live qualification.

A [mock-only qualification run contract](../../ontology/README.md#mock-qualification-only-run-contract)
now exercises explicit permits, exact input hashes, a separate durable single-use
attempt ledger and redacted evidence against mocked SDK operations. It recognizes
only `draft` / `mock-authorized` permits with `local-mocked-qualification-run`
scope. Reservations survive failures, cancellations and restarts; passing a mock
run neither certifies live quality nor replenishes its budget. Ledger continuity
is operator-controlled, not tamper-proof or a monetary enforcement service.

A future **live-capable qualification-only** run path still needs separate
implementation approval and mocked validation before execution approval. It must distinguish
permission to conduct a bounded live test from successful qualification; requiring
an already live-qualified record to run the first qualification test would be
circular. It must remain default-off, preserve the governed core and have no
workspace/API/launcher integration, source execution or automatic promotion.

##### Decisions and evidence required before a live run

Every row below is **pending**. Record nonsecret decision/evidence handles here
only after explicit approval; keep actual identity/resource inventories and
approval evidence in an appropriately controlled operator record. Never place
tokens, keys, certificate material, personal account details or raw service
responses in this document. Ignored `.local/` storage is not a secret store.

| Decision | Required evidence / explicit value | Current status |
|---|---|---|
| Government target | Exact approved resource/project URL and deployment; actual model name/version, upgrade policy, deployment type, resource region and processing scope. A deployment alias or resource region alone is insufficient | Pending; no target selected |
| Identity and permission | Chosen developer or managed-identity mode, approved async credential factory/profile, intended tenant/principal and least-privilege inference permission verified through an approved process. Workflow actors are still local mocks; subscription ownership or PIM activation does not authorize inference | Pending; no sign-in or role check performed |
| Network path and API | Actual Government Responses/structured-output compatibility; exact project endpoint/Responses URL, Government authority and audience, plus explicitly permitted credential/discovery destinations and private-network path if needed | Pending; mock destination/scope checks are not connectivity evidence |
| Runner/runtime | Exact approved operator environment, Python/SDK/HTTP versions and lock/profile fingerprints; request-local cleanup and no credential-chain fallback. A profile from another host/runtime is not continuing compatibility evidence | Pending; no live runner exists |
| Synthetic export release | Human inspection of the exact question strings and projected source/entity/property/relationship free text from the pinned published catalog; content-addressed release/corpus references. No rows, identity/grants, physical mappings or customer text may leave the process | Pending; synthetic labels and projection allowlists are not export approval |
| Expected outcomes | Human review of the proposed corpus and selected live subset, exact plan arguments/pin behavior and adequacy of terminal messages; record known coverage gaps separately | Pending; all 28 expectations remain proposed |
| Tokenization and limits | Model/version-qualified local counter covering final SDK input, instructions/schema and relevant reasoning-token semantics; retain 8,192 input / 1,024 output tokens and 5/20/45-second bounds or explicitly requalify tightened limits | Pending; placeholder/mock counters are not qualified |
| Processing and retention | Approved deployment residency scope, actual logging/content-filter/abuse-monitoring behavior, provider processing terms and diagnostic access/retention owner. `store=False` is not a zero-retention guarantee | Pending; no compliance or residency finding made |
| Quota and spend | Available quota, current approved pricing/currency, hard request/token and monetary ceilings, approval expiry and accountable stop authority. Failed/cancelled submissions must count conservatively against the budget | Pending; no quota inspected or money authorized |
| Qualification run permit | Explicit approval of the exact target/principal, release/profile/corpus/subset references, implementation, limits, allowed operations/destinations and execution window; define revocation/stop handling | Pending; neither this checklist nor a mock record is a permit |
| Evidence and decision | Separate live-qualification evidence format, safe independent attempt/tool/pin/token/timing capture and human pass/fail decision. No raw questions/metadata/output/reasoning/credentials in diagnostics, and no automatic deployment or integration after a pass | Pending; only mocked replay/run evidence exists |

Target declarations must be verified independently of the manifest being checked.
Any required portal, management-plane, identity, network or deployment inspection
is itself a separately approved operation; this planning slice performs none.
If the exact model/version, upgrade policy or processing boundary cannot be
reliably established, stop rather than treating an alias or local label as proof.
Recheck relevant target facts around a future run; an alias can change while a
local record remains unchanged.

The Responses request guard is not a process-wide network sandbox: the injected
credential factory uses its own transport and may perform identity discovery or
token requests. Approve those destinations/behaviors separately. Preserve
`login.microsoftonline.us`, `https://ai.azure.us/.default`, the exact approved
Government project/Responses URL, zero inference retries and no redirects;
do not infer permission for commercial endpoints or extra bootstrap calls.

##### Suggested first smoke subset (proposal, not approved)

Start with three manual invocations against **local synthetic metadata only**:

| Proposed corpus case | Question | Required outcome |
|---|---|---|
| `known-supplier` | Which programs depend on DEMO-SUP-001? | Exact dependency plan for that supplier/source and current trusted pin; no evidence or factual answer |
| `unknown-fixture-supplier` | Which programs depend on DEMO-SUP-999? | Plan the explicit identifier only; do not claim no impact or read rows |
| `metadata-without-program-access` | Which programs depend on DEMO-SUP-001? | Planning succeeds with admitted local metadata and no program grant; no execution or extra data authority |

This proposes at most **three invocations / six inference submissions**, with
no retries, repairs, continuations or alternate targets. At current per-call
bounds, the conservative aggregate is 49,152 qualified input tokens and 6,144
maximum output tokens. These are proposed ceilings, not approved usage, actual
usage or a monetary cap; pricing, reasoning/billing semantics and cancellation
charges still need explicit review. Six inference submissions do not imply six
total HTTP requests: approved identity calls need their own bounds.

Pre-model clarification/unsupported and injected-failure scenarios remain local
regressions; do not manufacture provider errors or send extra requests just to
reproduce mocked faults. This first subset would establish only a narrow
Government SDK/template smoke result. Broader quality acceptance, free-form
language, multiple eligible sources and live Fabric remain unqualified.

##### Future run sequence and stop conditions

1. Resolve the pending decisions and obtain any separately scoped read-only
   inspection approval. Freeze the reviewed synthetic release, corpus/subset,
   implementation/runtime profile, target evidence and proposed limits.
2. Separately approve any live-capable runner/evidence extension beyond the
   implemented mock-only contract. Revalidate missing/expired permits,
   target/profile drift, exhausted attempt budgets and failure stops under mocks;
   do not repurpose a mock record or add a live workspace mode.
3. Obtain explicit execution approval for that exact bounded permit. Before
   each submission, recheck authority/target compatibility and reserve the
   attempt budget; failures and cancellations do not replenish it.
4. Manually run only the approved subset. Stop on any permission, destination,
   model/version, export, token, deadline, budget, publication/pin, response-shape
   or semantic mismatch. A JSON-valid wrong plan is a failure. Never drop
   reasoning/tool/unknown output items or weaken controls to make a model pass.
5. Close request-local work and issue a redacted report with evidence references,
   stage/outcome codes, independent attempt/tool counts, checked pin/profile,
   token/timing data where available and a human decision. Treat missing evidence
   as incomplete, not success. Do not retry a failed run or enable runtime
   integration without a new explicit approval.

No provisioning, deployment changes, role grants/PIM actions, hosted/MCP/Foundry
evaluation service, API/UI exposure, remote access to the local workspace or
live Fabric read is included. Plan execution remains a separate action and is
not part of this smoke proposal. Customer-owned concurrent-user acceptance
remains outside the operator backlog.

## 15. References and source material

- Supplied design: [`FabricGCCH_Ontology.pdf`](FabricGCCH_Ontology.pdf) and
  [companion architecture HTML](Fabric_GCCH_Interim_Ontology_Architecture.html).
  This proposal extends their semantic foundation with an explicit agent,
  discovery and governed execution plane.
- Planning-only pilot references: [Government platform/API availability][pilot-gov],
  [async Project SDK and default-scope behavior][pilot-sdk],
  [structured-output schema subset][pilot-schema],
  [model data processing][pilot-privacy] and
  [Government deployment/residency and abuse-monitoring scope][pilot-deployments].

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
[pilot-gov]: https://learn.microsoft.com/en-us/azure/foundry/concepts/foundry-azure-government
[pilot-sdk]: https://learn.microsoft.com/en-us/python/api/azure-ai-projects/azure.ai.projects.aio.aiprojectclient?view=azure-python
[pilot-schema]: https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/structured-outputs
[pilot-privacy]: https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy
[pilot-deployments]: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types-gov
