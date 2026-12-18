# Quartermaster repository instructions

Quartermaster is a synthetic supply-chain demonstration targeting Azure
Government and Fabric GCC High, not a production-certified or commercial-Azure
application. Keep data, questions, screenshots and fixtures synthetic; do not
introduce CUI, real supplier/program information or customer credentials.

## Mandatory: source-derived ontology and delivery scope

- Do not invent data except for synthetic base tables. Everything downstream,
  including derived tables, evidence and ontology definitions, must derive from
  the existing Lakehouse/Warehouse sources, not separately invented records.
  The objective is `ontology_i2` representing verified sources and integrated
  with the intended UI; this is a target, not a claim of existing delivery.
- Before implementation, verify the existing source tables, target mappings
  and lineage, and the actual UI read path. Do not invent joins, relationships
  or business meaning. If verification requires unapproved access or operations,
  stop and request approval.
- Agree a short acceptance checklist with the user before implementation.
  Ask before any deviation, replacement fixtures or workflows, or expanded
  scope. Do not silently add exceptions, including for tests; ask if needed.
  Existing prototype and fixture documentation is not authorization to
  substitute invented operational data.
- Report separately: code authored, operations executed, rows verified and
  UI-visible behavior. Tests alone do not establish delivery.
- Preserve all synthetic-only, privacy, Government endpoint/identity and
  approval requirements below. This section does not authorize live access,
  data creation, deployment or any other operation.

## Build, test and validation

Whenever asking the user to test, provide numbered, actionable steps stating
the purpose, explicit working directory (never assume the current directory),
relevant prerequisites and required approvals, exact commands or actions,
expected results, and what output to report if a step fails.

Run commands from the repository root unless noted. CI uses Python 3.13,
Node.js 24 and a root `.venv`; the Playwright server commands depend on that
virtual-environment location.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r foundry/service/requirements-test.txt
npm --prefix foundry/service/web ci
npm --prefix foundry/service/web run build
```

Python tests use standard-library `unittest`, fixtures and mocked cloud/identity
clients. Run the affected layer:

```bash
.venv/bin/python -m unittest discover -s fabric/notebooks -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/tools -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/agents -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/service -p 'test_*.py'
```

Select one file or one test method through discovery so sibling-module imports
continue to work:

```bash
.venv/bin/python -m unittest discover -s foundry/service -p 'test_question_routing.py'
.venv/bin/python -m unittest discover -s foundry/service -p 'test_question_routing.py' -k test_denial_of_either_selected_workflow_never_tries_the_other
```

Install the Playwright browser once, then run browser tests:

```bash
(cd foundry/service/web && npx playwright install chromium)
npm --prefix foundry/service/web test
npm --prefix foundry/service/web test -- tests/ui.spec.js -g "one question box automatically renders either workflow"
npm --prefix foundry/service/web run test:pages
```

`npm test` builds the UI before testing. `test:pages` tests the static showcase
under its `/quartermaster/` project prefix; build the UI first because its
configuration also starts the application fixture server. Playwright owns
loopback servers on ports 8765/8767 for application tests and 8765/8768 for Pages
tests; do not run the two suites simultaneously. Chromium needs platform runtime
libraries; coordinate system-package changes on shared machines.

Other CI checks in `.github/workflows/validate.yml`:

```bash
az bicep build --file infra/bicep/main.bicep --stdout > /dev/null
git diff --check
```

For manual UI inspection against fixtures:
`npm --prefix foundry/service/web run build`, then
`npm --prefix foundry/service/web run preview` (port 8765).
This is different from `foundry/service/local_web.py`, the single-operator
loopback client that forwards real questions to the hosted API and requires an
approved native-client identity.

The repository's `.github/mcp.json` configures Playwright MCP through `npx` with
a headless, in-memory isolated browser profile. Use it for interactive inspection
of the local fixture UI; the existing Playwright suites remain the automated
validation commands. Live-site sign-in and cloud operations still require
separate approval.

### Isolated ontology contracts

`ontology/` is a separate uv-managed project; do not migrate the hosted
application's requirements or root `.venv` when working on it. From the root:

```bash
uv sync --project ontology --locked
uv run --project ontology --locked python ontology/contracts/validate.py
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_catalog.py' -k test_composite_keys_require_all_endpoint_columns
uv run --project ontology --locked python ontology/offline_demo.py --allow-draft
uv run --project ontology --locked python ontology/publication_demo.py
```

Its JSON Schema defines the catalog format; validation also checks references
and key mappings. Fixtures contain definitions, not operational records or
permission grants. Schema/catalog versions are separate. Publication fields
are metadata, not an authenticated approval service. The standalone
`validate-ontology.yml` workflow tests this component without cloud access;
it is not included in the existing runtime image.

`publication.py` is a local-only SQLite lifecycle prototype. Its
`WorkflowActor` records are mock trusted policies, not authenticated users.
Catalog-scoped editor/reviewer/publisher roles and expected revisions gate
transitions; editing clears approval and any editor of a version cannot review
or publish it. Released versions cannot be overwritten; retirement preserves
release bytes and blocks active store reads. File exports/cached catalogs do
not acquire retirement checks. The demo uses temporary storage; persistent
local experiments belong in ignored `ontology/.local/`. Do not describe this
as the planned Fabric SQL store, an approval authority or a live API.

The optional management API reuses that store without changing the existing
hosted application. Its separate test root and dependency group are:

```bash
uv sync --project ontology --locked --extra api --group api-test
uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'
uv run --project ontology --locked --extra api python ontology/local_api.py --allow-test-identities --seed-fixture
```

`local_api.py` binds only loopback, disables proxy-header trust and requires
explicit test-identity opt-in. The application rejects non-loopback peers and
non-local Hosts/cross-origin requests too. `X-Demo-Actor` selects a configured
mock actor; it is not authentication. Never deploy or tunnel this API, accept
real bearer tokens or expose actor/role/store configuration through requests.
JSON Schema remains the catalog authority; Pydantic defines only HTTP
envelopes. The API has no OBO/live data-adapter wiring or hosted-app dependencies.

`ontology/web/` is the isolated React/TypeScript/Vite and React Flow workspace.
Use Node.js 24; `npm --prefix ontology/web ci`, `npm --prefix ontology/web run build`
and `npm --prefix ontology/web test` install, typecheck/build and run browser
tests. Install its Chromium browser first via
`(cd ontology/web && npx playwright install chromium)`; coordinate any required
system-library changes on shared hosts. Playwright owns loopback port 8772 and
temporary API storage; never reuse an existing server.
`npm --prefix ontology/web run serve` enables the built UI with `local_api.py
--web` at the same loopback origin as the API on port 8771. No CORS/proxy or
existing application changes are needed. Serve only its ignored `web/dist/`,
never source/repository directories. The diagram is read-only and shows type
definitions, not business instances. Lifecycle actions use exact revisions;
mock-identity changes clear stale content and 409s reload without retrying.
The test-identity selector is not authentication; do not deploy this workspace.

Form-based authoring copies existing catalogs to explicitly chosen unused
versions and edits descriptive/property metadata. Preserve existing IDs,
keys, mappings, relationship endpoints/cardinality, source settings and policy
handles. New entity types, properties and relationships are append-only form
additions with explicit mappings against existing catalog sources. Support
complete composite keys and same-source relationship endpoints; never infer
join columns. Add to draft stages in memory, then the existing revision-checked
save persists the full catalog and resets approval. Include unfinished additions
in dirty/cancellation guards and lock saving until they are staged or canceled.
Fetch property types, cardinalities, identifier rules and field limits from the existing
catalog schema, not a second frontend validation authority. Saves use existing
POST/PUT endpoints, reset approval and preserve inputs on failure. Unlike
lifecycle-action 409s, draft-save 409s retain local edits and require confirmed
discard/reload; never retry against a refreshed revision automatically.
Navigation/actions are locked while editing and dirty cancellation/unload warns.
The diagram supports modal expansion and temporary node dragging, but never
persists layout or allows connection creation, reconnection or deletion.
Schema validation does not verify physical
source column types, units or business meaning.

Multiple ontology creation copies an admitted source version into an unused
catalog ID approved by the launcher's repeatable `--catalog-id` option.
Do not grant roles or catalog scope from requests. Copying requires source
read admission and destination editor permission; check the source revision,
destination nonexistence, catalog validation and audit insert transactionally.
Preserve definitions, source mappings and owner/policy references; clear
approvals and start a separate version history. Copying alone is not new-domain modeling,
physical-source provisioning or automatic active-version/use-case routing.
Restart the local API for endpoint/admission changes; temporary stores reset.

Local use-case assignments pin one explicit active published catalog/version.
The launcher's repeatable `--use-case-id` admits scope but never assigns a target.
Publisher role plus server-controlled use-case/catalog scope gates changes;
current-target scope also gates reads, reassignment and unassignment. Assignment
revisions are separate from catalog revisions: unassigned starts at 0 and
unassignment retains its incremented revision. Persist changes and target-bearing
audit events atomically. Resolve the exact pin and current publication state in
one transaction; retirement/unassignment fails closed without latest/default
fallback. Filter historical targets by current catalog scope. Save conflicts
preserve input until confirmed discard/reload. This does not wire live agents,
change data permissions or modify published catalog bytes.

The offline consumer uses trusted mock policies and separate synthetic evidence
examples; it is not a live agent or authorization boundary. Draft consumption
requires explicit development opt-in and never publishes the catalog. Keep
mock program scope outside questions and recheck evidence returned by adapters.
The local workspace's `POST /use-cases/{id}/offline-dependencies` reuses this
fixed proof against server-owned fixture rows, resolving the exact current pin
before constructing a detached validated published-document reader. Never use
the browsed version, draft opt-in, latest/default selection or fixture catalog
as a fallback. Configure `fixture_access` policies independently of workflow
roles; requests may supply only a synthetic supplier ID. Retain assignment and
catalog/source provenance plus scope caveats; clear old UI answers across
requests, failures and context changes. This endpoint never calls the delegated
SQL adapter, a model or live services; the original CLI remains file-based.
`local_tools.py` adds fixture-only discovery, source-scoped semantic context and
strict structured dependency-plan execution via `/local-tools` and
`/use-cases/{id}/tools/{name}`. These are Python/HTTP contracts, not MCP or live
inventory. Resolve the current pin on every call; filter metadata before returning
it. Execution must match the complete expected assignment and registered fixture
object, with no request-supplied SQL, mappings or grants, no fallback and no retry.
Metadata admission is not program/data admission. Preserve existing evidence
bounds and checks; do not connect models or live adapters without approval.
The workspace walkthrough requires explicit discovered-source selection,
semantic inspection and plan review before execution. Review makes no data
request or publication approval. Keep the original synthetic question available;
use distinct sibling component keys. Lock both flows during tool requests,
refresh the pin afterward and hide mismatched context/plans/answers. Clear
dependent state on input/context changes and failures; never auto-select a
replacement source or retry a stale plan. Render returned metadata as text.
`local_planning.py` is an offline injectable contract, not a model client or new
UI/API path. Limit it to two planner calls and discovery/context tools only.
Validate strict outcomes, offered/inspected source identity and input/output size;
attach the expected assignment in trusted code and recheck it before returning.
Clarification/unsupported text is not evidence or an answer. Never execute plans,
send rows/identity/grants to the planner, retry failures or substitute sources.
Mocks do not establish natural-language understanding or live-model acceptance.
`mock_planning.py` adds a separately opted-in cancellable async mock boundary,
not a live client. The local API's `--allow-mock-planning` / `allow_mock_planning`
flag defaults off; `/mock-planning` reports capability and the use-case planning
POST route exists only when enabled. Use deterministic `api/mock_planner.py`
responses and placeholder token counts, never SDK/credentials or request-selected
transport settings. The workspace requires explicit local review before the
existing fixture execution tool; planning alone reads metadata, not rows.
Share pending locks and pin refresh/clearing across all three flows, and use
distinct sibling keys. Preserve loopback/test identities and independent fixture
policy; mocks are not model qualification or live-inference authorization.
`planning_sdk/` is an optional, default-off Government Responses transport library,
not a local API/launcher mode. Install `--extra planning-sdk` and run
`python -m unittest discover -s ontology/planning_sdk -p 'test_*.py'` through uv
with that extra. Mock SDK/network/token operations and the import-time platform
probe. Require exact operator-allowlisted Government settings, an explicitly
injected async credential factory and a qualified token counter; never choose a
credential chain or reuse hosted settings. Override both SDK/bearer token scopes
to `https://ai.azure.us/.default`; retain strict minimized requests, zero retries,
no redirects/history/tools and request-local async cleanup. Keep the workspace
deterministic; live inference/integration and identity/model/retention qualification
require separate approval. The library alone does not confer catalog/data access.
`async_planning.py` owns the shared projection, response classes/normalization and
governed async orchestration. Keep `mock_planning.py` as the compatibility wrapper
with its existing signature/result mode and no SDK imports. The default-off
`planning_sdk/planning.py` library uses that same core with explicit settings,
credential factory and qualified final-SDK-request token counting, retaining two
model calls, metadata-only admission and authoritative pin checks. Preserve typed
refusal/incomplete failures, deadlines and separate execution. No SDK API/UI or
launcher mode is configured; never replace the deterministic mock workspace with
SDK calls or treat library tests as live qualification.
`planning_sdk/qualification.py` adds a required local mock-compatibility record
and separately supplied trusted target declaration to that SDK wrapper. Drafts,
missing/stale records and mismatched settings/model declarations, SDK/code/prompt/
wire fingerprints or limits fail closed before further SDK work or a result.
Keep record/target snapshots out of model requests; do not auto-promote a draft,
load files/environment implicitly or treat evidence reference strings as signed
approval. Only `local-mocked-sdk-only` scope and draft/mock-verified states exist.
These records do not inspect cloud model versions, actual principals/tokenizers,
residency or retention and never authorize live inference. Keep local artifacts
in ignored `.local/`, with synthetic test records only in code.
`planning_acceptance.py` scores explicit mocked replay observations against the
proposed synthetic corpus/schema under `contracts/`. Keep it SDK/network-free:
no inference, evidence execution or automatic qualification/promotion. Require
complete unique case coverage and exact corpus fingerprints; compare structured
outcomes/arguments with independently captured pins and SDK/tool/evidence traces.
Reports expose only IDs, counts and fixed failure codes, never raw outputs.
SDK replay belongs in the guarded optional test suite with separate mock scripts,
not expected-outcome-driven responses. Qualification records bind the corpus and
evaluator bytes and require the exact content-addressed corpus review reference.
Passing mocks do not approve the proposed expectations, establish natural-language
quality or cover multiple eligible physical sources.
`planning_sdk/qualification_run.py` is a default-off mock-only library contract,
not a live runner or CLI/API/UI mode. Require a separate mock-authorized permit
binding the qualification, current pin, exact dry-run stage input hashes, fixed
smoke subset, UTC window and non-replenishing attempt cap. Mock approval handles
are not signed permission and do not prove dependencies are mocked. Preserve
optional synchronous metadata/submission hooks without changing the existing
mock wrapper/runtime. Reserve before SDK imports/credentials/clients in an
explicit-path `run_ledger.py` SQLite file separate from publication storage.
Run IDs are single-use even after cancellation, failure or process death;
never resume, reset, refund or silently replace a ledger. Stop at first mismatch,
recheck final qualification/window/pin after scoring, and require durable redacted
evidence before normal return. Persist only safe IDs/hashes/counters/fixed codes,
never raw inputs/results/errors/credentials. Reserved attempts/token bounds are
not actual deliveries, usage or monetary enforcement. No live-authorized state,
promotion, real cloud calls or customer isolation claim follows from these mocks.

The optional delegated SQL adapter lives under `ontology/adapters/`. Install
its extra and run its separate network-blocked suite with:

```bash
uv sync --project ontology --locked --extra delegated-sql
uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_*.py'
```

It reuses the existing Government OBO/certificate/SQL helpers without changing
the hosted application. Token validation and trusted object-ID policy lookup
must precede reads; catalog bindings cannot override the approved SQL source
registry. Published metadata is required. There is no live entry point or
service-identity SQL fallback. `FixtureAccess` remains an alias for the
`CatalogAccess` policy record; neither type alone authenticates a caller.

## Architecture

- **Data preparation:** Fabric notebooks create synthetic Bronze Delta tables,
  validated Silver records and versioned Gold evidence tables in the same
  default Lakehouse. Runtime supply-chain tools read persisted Gold evidence,
  not unrestricted Bronze/Silver data. Calculation contracts and notebook order
  are documented in `fabric/notebooks/README.md`.
- **Same-origin application:** `foundry/service/hosted.py` creates the FastAPI
  API and serves the vanilla JavaScript UI. `web/build.mjs` bundles ES modules
  and pinned MSAL with esbuild into ignored `web/dist/`; edit `web/src/`, not
  generated assets. Browser result rendering is split between `answer.js`,
  `material.js` and exploration modules.
- **Question routing:** `/questions` uses `question_routing.py` to classify
  against only the caller's admitted capabilities. It selects supply-chain
  analysis or recorded-data Explore, or requests clarification. These use
  different datasets; never silently substitute one after denial/failure of
  the other. `/ask` remains the supply-chain endpoint.
- **Supply-chain orchestration:** `agents/program_exposure.py` runs a
  version-pinned Foundry prompt agent with application-side dispatch to
  `tools/`. The legacy flow permits at most two model requests and one recognized
  function call; final structured facts are checked against tool evidence and
  rendered deterministically. `agents/assisted_questions.py` instead validates
  a strict intent/parameter plan and executes an approved tool or asks for
  clarification. `tools/material_readiness.py` is deterministic enrichment
  after exposure, not another agent tool.
- **Explore:** `service/exploration_questions.py` plans bounded lookups/counts
  against caller-readable metadata. `service/exploration.py` owns delegated
  connections, view discovery and restricted T-SQL validation with `sqlglot`.
  Natural-language counts use backend-built SQL; the raw query endpoint has a
  separate, narrower contract. Explore is not arbitrary SQL or cross-source
  querying.
- **Deployment:** the Docker image hosts UI, API and local tool dispatch on App
  Service. Bicep provisions supporting ACR/App Service infrastructure, not
  Fabric, Foundry projects or Entra registrations. CI validates without cloud
  credentials and does not deploy.

The existing two-capability router is transitional. The target in
`docs/architecture/interim-agent-ontology.md` is a thin UI/API with agent-driven,
permission-aware source discovery and a versioned semantic/ontology catalog.
Keep that proposed design distinct from implemented behavior; do not describe
MCP, native Fabric IQ ontology or broad workspace discovery as deployed features.

## Identity, evidence and extension conventions

- **All hosted Fabric reads require per-user certificate-backed OBO**, including
  supply-chain tools, material enrichment and Explore. `delegated_identity.py`,
  `delegated_chat.py` and `delegated_probe.py` implement the shared identity and
  certificate mechanisms. Managed identity is for Foundry, Key Vault and image
  pull only, never a Fabric SQL fallback. Missing configuration or denied
  delegation fails closed. Local operator CLIs use Azure CLI identity and do
  not prove hosted-user authorization.
- Preserve Government endpoints/audiences: Entra
  `login.microsoftonline.us`, Foundry `https://ai.azure.us/.default`, Fabric SQL
  `*.high-datawarehouse.fabric.microsoft.us`, Key Vault
  `*.vault.usgovcloudapi.net` and ACR `*.azurecr.us`. SDK commercial defaults
  must not replace explicit Government configuration.
- Authenticate delegated API tokens before admission or data access. Program
  policies are server-controlled mappings keyed by validated tenant-local
  `oid`; `AccessPolicy` is immutable. Model/browser arguments cannot provide
  identity, grants, program allowlists or connection settings. Apply program
  scope in parameterized SQL and recheck returned evidence. Explore additionally
  requires its admission list, configured views and the user's SQL permissions.
- Tool contracts pair strict schemas with runtime validation. Validate exact
  snapshots, synthetic classification, calculation/dataset versions, lineage,
  identifiers and row bounds. Overflow, inconsistent evidence and invented
  model facts are failures, not partial answers. Distinguish clarification,
  unsupported requests, missing evidence, access denial and backend failure.
- Preserve the fixed `2026-12-01` fixture snapshot unless explicitly changing
  the dataset contract; never silently select the latest date. Material
  readiness is not program delivery slip; insufficient allocation means unknown
  completion. Contextual PO quantities repeat across programs and cannot be
  summed as allocations. EOL windows use inclusive calendar-month arithmetic.
  Supplier indicators are scoped evidence, not a composite risk score.
- Questions are independent after completion; only bounded clarification turns
  carry context. MSAL tokens remain in memory and go to same-origin APIs via
  bearer headers. Preserve the MSAL redirect bridge's distinct CSP/framing
  headers and clear stale evidence/schema on errors or session changes.
- Notebooks separate inspection, pure definitions and guarded writes. Tests
  execute definition cells directly without Spark, so preserve that separation
  and the cell positions consumed by tests. Writes require `CONFIRM_TARGET`,
  refuse existing targets and use `errorifexists`; multi-table writes are not
  transactional. Do not rerun loaders over the existing demo.
- Python modules are script-oriented with sibling imports and explicit
  `sys.path` setup, not an installed package. Follow the existing import and
  dependency-injection patterns (`create_app` accepts test clients/handlers).
- When adding runtime Python modules or prompts, update both Dockerfile `COPY`
  entries and the explicit `FILES` upload allowlist in
  `foundry/service/build_image.py`. Web source files are included recursively.
  The approved image builder uploads only this runtime context.
- Prompt/schema changes do not mutate a persistent Foundry agent. Creating a
  version and selecting its explicit numeric pin are separate approved steps;
  retain compatible legacy contracts. Do not recreate the existing demo agent
  or assume a newly returned version number.

## Documentation and operational authority

All future Azure deployment/configuration must use reviewed Bicep or Terraform;
existing Bicep is this repository's default. Limit CLI use to reads, offline
compilation/validation, separately approved previews and separately approved
invocation of the exact reviewed IaC. No ad-hoc CLI resource creation/configuration
or portal changes without an explicit, rare, scoped exception; never conceal
imperative creation in `deploymentScripts`. Require independent source, test
and documentation review plus separate named-resource live approval before
execution; offline approval is not permission to reconcile or adopt resources.

At each coherent, independently reviewed and tested checkpoint of authorized
work, commit only the scoped changes, push the branch and open a pull request,
then notify the user to review progress. This standing permission requires no
repeated authorization; preserve unrelated work and never force-push. It does
not authorize merging, additional implementation scope (including I2), live
setup or cloud operations, and an explicit task-specific prohibition takes
precedence.

Use the root README for the current overview,
`foundry/service/README.md` for runtime configuration/contracts,
`docs/customer-deployment.md` for deployment approvals, acceptance and rollback,
and `docs/testing-and-validation.md` for what checks actually establish.
Older deployment notes retain historical identity/feature descriptions; the
current mandatory-OBO contract takes precedence.

Live cloud changes, grants, consent, agent creation and publishing require
separate approval. Keep customer-specific parameters in ignored `*.local.json`
files. `docs/` is also the plain HTML/CSS GitHub Pages publishing source; review
the whole folder before publishing. Changes to recorded demonstration scenes
must keep the transcript and calculation contracts consistent.
