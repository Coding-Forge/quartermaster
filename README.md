# Project Quartermaster

**Evidence-based supply-chain questions on Microsoft Fabric and Microsoft
Foundry in Azure Government.**

> **Synthetic customer-demo MVP, not a production-certified product.** No CUI,
> real supplier/program information, ITAR/EAR-controlled technical data, or
> customer credentials belong in this demonstration. Production use requires
> the customer's data-owner, security, compliance, and operational approvals.

## Solution showcase

The [GitHub Pages site source](docs/index.html) presents the current capabilities,
Government-cloud architecture choices, proposed roadmap, and a Playwright-recorded
synthetic UI walkthrough. See [publishing and recording instructions](docs/README.md)
before enabling Pages; creating the site does not publish it.

## Separate ontology cloud-pilot checkpoint

**Separate managed-record implementation — 2026-12-18:** the default-off
`source-backed-managed` API/UI now has a supported startup/dependency-composition
entry and dedicated image/context implementation, approved by Code Reviewer
`c7`. Focused offline runtime/infra checks passed; **actual Docker image execution
and live acceptance remain pending**. Earlier six-job ontology CI success does
not cover the new image job. Preparation covers 123 existing synthetic source
rows, not an executed business import. No managed migration, deployment or
connected live UI is claimed; local, pilot and hosted paths do not automatically
select it. Chat/MCP remain future work. See the [implemented boundary](ontology/README.md#source-backed-managed-records--default-off),
[operational gates](docs/customer-deployment.md#managed-business-records--operational-hold)
and [validation limits](docs/testing-and-validation.md#managed-business-records--supplied-validation).

The functional synthetic catalog-management **backend and independent tests are
APPROVED by reviewer `761ec48b`**, with exact source hash verified per the supplied
handoff. UI/shared-component/browser-test gates are **APPROVED by `162`**;
bootstrap/main/test/offline-workflow gates are **APPROVED by `77`**.
This is approved offline implementation, not a deployed or independently witnessed
authority. It uses `/ontology-pilot/v1` and `ontology_pilot_synthetic`; it does
not activate governed `/ontology/v1`, change `ontology_i2`, deploy the local
test-identity workspace, or replace the legacy websites described below.
All pilot SQL, including operator stages, requires per-user certificate-backed
Government OBO, with no managed-identity or CLI SQL fallback. Initial imports
are synthetic fixture **drafts only**, never approvals, releases or pins.

Supplied backend evidence: **32 pilot API passes**, final **26 pilot-contract
passes, zero skips**, and earlier **146 API / 291 catalog regression passes**.
Fresh UI evidence is 34 browser passes, four real-dist/MSAL/CSP passes and a
passing pilot build/typecheck. Fresh bootstrap evidence is 18 passes, seven
clean compilations and seven clean lints plus a socket-blocked backend-settings
check. The pilot Infra guide is also Architect-approved; final CI wiring of
both passing browser suites remains with its original author/tester/reviewer.
Docker/Podman were unavailable: no image build/start or native Fabric/OBO proof.
Real bindings, permission approvals and live-stage approvals remain outstanding.

See the [implemented backend/runtime boundary](ontology/README.md#separate-synthetic-cloud-pilot-backend),
[staged operational approvals and open facts](docs/customer-deployment.md#separate-ontology-cloud-pilot--operational-hold),
and [evidence limits](docs/testing-and-validation.md#synthetic-cloud-pilot--supplied-offline-evidence).

## What works

The legacy supply-chain pilot and separate validation deployment serve a browser application and authenticated
FastAPI API from the same App Service. Government Entra sign-in is single
tenant. The server controls supply-chain program access; in the separate
Explore mode, Fabric SQL permissions govern the signed-in user's data access.

| Capability | Implemented behavior |
|---|---|
| Supplier exposure | Direct supplier/part/BOM dependencies within caller-authorized programs |
| Inventory and material buffers | Reserved stock plus allocated incoming POs; baseline/delayed material readiness, missing supply, and days beyond milestone buffer |
| Sole-source EOL | Known synthetic EOL dates within an inclusive calendar-month window; unknown dates remain explicit |
| Supplier indicators | Scoped sole-source, current-EOL, and overdue-open-PO shares, not a composite risk score |
| Readable answers | Plain-language conclusions, material cards, calculation limits, expandable source evidence and request IDs |
| Bounded warehouse exploration | Authorized schema discovery, recorded-field lookups, row/distinct counts, one text grouping field and one optional text equality filter |
| Authorization | Validated Government delegated tokens and approved clients; server-controlled supply-chain policies and user-delegated Fabric permissions for Explore |

Completed questions are independent, not conversational memory. Calculations use the
fixed **2026-12-01** synthetic snapshot, not current operational data.
Material readiness is **not a program delivery-slip forecast**: there is no
critical path, working calendar, approved-alternate selection or downstream
schedule model. Underallocated demand means unknown completion, not zero delay.

### Assisted supply-chain questions

An opt-in assisted mode adds broad supply-dependency overviews, a visible
snapshot selector defaulting to **2026-12-01**, and bounded clarification replies.
It preserves Government Entra authentication and server-controlled program
policies; it does not add arbitrary SQL or delegated user-to-Fabric access.
The overview counts distinct suppliers, parts, dependencies, and contextual
open POs, not inventory balances or material coverage.

This mode is enabled on the original and validation websites using assisted
planner version **4**, alongside the preserved version-3 base agent.
Earlier validation checks covered live planner/SQL, signed-out access, signed-in
broad questions, clarification follow-ups and the original examples. The
December 11 original-site rollout rechecked the supplier-delay/material answer.

The API also returns helpful guidance when the legacy agent selects no
tool, rather than reporting an outage. Evidence-verification failures remain
fail-closed and distinct from genuine backend outages.

See [assisted-mode activation and acceptance](foundry/service/README.md#assisted-questions-validation-deployment-opt-in)
before creating/selecting a new planner version or deploying an updated image.

### Explore warehouse

The updated browser has **one question box with automatic routing**, not a mode
selector. When Explore and its model deployment are configured, `/questions`
chooses from the caller's admitted supply-chain and recorded-data capabilities.
Ambiguous dataset scope triggers a clarification rather than silently querying
the wrong data. Responses disclose the selected workflow and source scope;
completed questions do not carry context into the next question.

**Deployed December 11:** both sites now run the selector-free routing release.
Image/configuration, authentication boundaries, assets and layout are verified;
a new signed-in routed data answer remains a separate acceptance checkpoint. See
[routing, extension and acceptance](foundry/service/README.md#automatic-question-routing).

The original app and separate validation app now enable bounded, read-only
Explore against the isolated synthetic test warehouse. Government Entra OBO
exchanges the caller's API token for a user-delegated Fabric SQL token.
Fabric view permissions, not the supply-chain service identity, determine
accessible metadata and results; there is no service-identity SQL fallback.
Server-side admission, view allowlists, query validation and result limits
remain enforced.

The original-site rollout passed scoped operator browser checks for a regular
account's grouped count and a restricted account's permitted date and
unsupported supplier/part request. This is not arbitrary SQL chat, joins,
cross-workspace discovery or production/concurrent-isolation acceptance.
The UI's "validation warehouse" label refers to the test data source, including
when using the original website. See [promotion and acceptance](docs/fabric-permission-aware-chat.md#original-app-promotion-acceptance).

**Not implemented:** predictive supplier scoring, multi-tier supplier graphs,
multi-level BOM scheduling, Power BI dashboards/semantic models, maintenance
analytics, contract RAG, automatic production ingestion, or a one-click
end-to-end deployment.

## Demo

For users with an approved Government account and server-side program entitlement:

**https://quartermaster-api-app.azurewebsites.us/**

The separate deployment-validation app is
**https://quartermaster-validation-c1cf2c.azurewebsites.us/**. Its browser
sign-in and supplier-delay/material-readiness answer are also verified.

Select **Sign in**, then **Supplier delay**, then **Ask question**. For
Program 001 / Part 001, the 60-day scenario uses **20 EA reserved stock plus
60 EA allocated PO supply**. Material readiness changes from 2026-12-31 to
**2027-03-01**, 45 calendar days after need-by and **30 days beyond a 15-day
material buffer**. This does not predict a 30-day program slip.

The [presenter guide](docs/demo-script.md) covers all three question types.
The [MVP deployment and operations guide](docs/customer-deployment.md) explains
customer setup, acceptance checks, rollback, access onboarding and production
gaps. Customer access and ingress changes require approval; do not share credentials.

## Architecture

```text
Government Entra browser sign-in (authorization code / PKCE)
    -> same-origin browser UI and bearer-authenticated /questions
    -> admitted capability catalog -> bounded Foundry routing plan
    -> selected supply-chain or recorded-data workflow
    -> workflow-specific program policy / admission / allowed views
    -> bounded planner and local tool/query execution
    -> Government Entra OBO -> signed-in user's Fabric SQL permissions
    -> parameterized reads from the selected Gold or exploration dataset
    -> checked structured evidence + deterministic material calculations
    -> readable answer with source evidence and limitations
```

Both supply-chain analysis and Explore retrieve Fabric data using the signed-in
user's certificate-backed OBO identity. Supply-chain tools retain their program
filters; Explore retains its admission/view allowlists and bounded queries.
Managed identity accesses Foundry, Key Vault and the registry, never Fabric SQL.
Missing configuration, delegation failure or denied SQL access fails closed.

Approved supply-chain users need Fabric item access and SELECT on the required
Gold tables, not Bronze/Silver SELECT, broad database roles or workspace
administration. Browser input cannot expand scope. Global reservation-capacity validation happens in the
Gold notebook before consumers receive scoped evidence.

No Fabric Data Agent, Fabric IQ, native Foundry Fabric tool, or Foundry Hosted
Agents dependency is used. See [Government availability and references](docs/service-availability.md).
Both websites use operator-approved public HTTPS access; API authentication and
program permissions remain enforced. SCM/deployment endpoints retain independent
approved-IP restrictions. This is **not private networking**.
Service availability and compliance status must be revalidated for each customer.

## Customer deployment foundation

This repository targets **Azure Government / Fabric GCC High**. It is not a
tested commercial-Azure or multitenant SaaS deployment.

- [Infrastructure inventory](infra/README.md): hosted prerequisites, separate
  authority-provider resources, configuration handoff and approval holds.
- [Deployment/runbook](docs/customer-deployment.md): required existing Fabric,
  model/project, Entra registrations and approvals; ordered setup and rollback.
- [Testing and validation record](docs/testing-and-validation.md): automated and
  live test results, evidence limits and a reusable customer acceptance plan.
- [Bicep reference](infra/bicep/main.bicep): new Basic ACR, Linux B1 App Service,
  managed-identity image pull, restricted-by-default ingress and parameterized runtime.
  Bootstrap is disabled by default. It does not provision Fabric, Foundry or Entra.
- [Example parameters](infra/parameters/customer.example.json): fake values only;
  copy to an ignored `customer.local.json` and replace them privately.
- [Runtime-only image builder](foundry/service/build_image.py): verifies the
  Government account/registry and uploads only explicit runtime sources.
- [CI checks](.github/workflows/validate.yml): data/tool/agent/API/browser tests
  and Bicep compilation, without cloud credentials or automatic deployment.
- [Notebook guide](fabric/notebooks/README.md): synthetic fixtures, contracts,
  non-overwrite guards and SQL verification.
- [API details](foundry/service/README.md): authentication, configuration,
  local runner and supported tools.

The Bicep reference has provisioned a **separate validation app, plan and
registry in the existing Government tenant**, reusing the synthetic Fabric and
Foundry backends. Its browser sign-in, delegated-user SQL connection and
authenticated supplier-delay/material-readiness answer pass. Its remaining
live acceptance cases are listed in the [runbook](docs/customer-deployment.md#remaining-mvp-validation-and-documentation-work).
Hosted CI is active and has passed data/tool/agent/API/browser/showcase tests
and Bicep compilation, including the readiness checks in
[#21](https://github.com/Coding-Forge/quartermaster/pull/21).
Neither this validation deployment nor the existing pilot proves a fresh
customer installation.

## Local development and validation

Use Python 3.13, Node.js 24 and a virtual environment. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r foundry/service/requirements-test.txt
npm --prefix foundry/service/web ci
npm --prefix foundry/service/web run build
.venv/bin/python -m unittest discover -s fabric/notebooks -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/tools -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/agents -p 'test_*.py'
.venv/bin/python -m unittest discover -s foundry/service -p 'test_*.py'
cd foundry/service/web
npx playwright install chromium
npm test
```

Chromium needs its platform runtime libraries. On shared machines, coordinate
dependency installation with the environment owner rather than changing system
packages without approval. Local automated tests use fixtures/mocked identity
and cloud clients; they are not a live tenant or production security assessment.

For the actual [single-operator local application](foundry/service/README.md#real-local-application-using-the-existing-pilot),
use the existing approved native client:

```bash
.venv/bin/python foundry/service/local_web.py \
  --client-id "<approved-native-client-id>" \
  --expected-agent-version 3
```

Open `http://127.0.0.1:8766`. This mode forwards real questions to the existing
hosted API; tokens remain in the local Python process. Do not expose it through
a proxy/tunnel or use it as customer-facing multiuser hosting.

### Isolated ontology development

The [ontology component](ontology/README.md) contains a versioned JSON Schema,
synthetic Supplier/Part/Program catalog, local validation tests and an offline
dependency proof with mocked permissions. It uses its own uv-managed environment
and does not change the hosted application or provision Fabric resources.
An optional read-only SQL adapter reuses certificate-backed Government OBO;
it is verified with mocked identity/SQL only and has no live entry point.
A separate, default-off [operator metadata preflight](ontology/README.md#operator-sql-metadata-preflight)
has a standalone live-capable CLI; it requires separate execution approval and
does not activate that adapter or the ontology application.
A separately approved [schema-only initialization](docs/testing-and-validation.md#fabric-schema-initialization-evidence)
on December 15, 2026 UTC created `ontology_i2` and its 29 tables in the existing
Fabric SQL target. All 38 DDL statements were confirmed; independent offline
reconciliation established **VERIFIED_INERT_SHELL**. This is an empty, inactive
schema, not populated ontology content,
application cutover, native Fabric IQ ontology or permission qualification.
The separate [authority foundation](ontology/README.md#independent-authority-foundation)
implements the approved journal/witness prerequisite behind its own default-off
API factory. Its adapters and mocked tests do not establish a live authority
service or authorize catalog loading; provisioning, qualification and provider
genesis remain separate gates.
The component also includes a local publication lifecycle prototype with mock
roles, revision checks, immutable releases and audit history. Its temporary/local
SQLite store does not replace the planned Fabric SQL catalog or authenticate
publication approvals.
An optional, loopback-only FastAPI management API exposes the workflow with
explicit test identities. An optional React/TypeScript/Vite workspace adds
catalog browsing, an expandable relationship map with temporary node positioning,
form-based draft creation/editing (including new entity types, mapped properties
and relationships), copying into separate server-approved
ontologies, and lifecycle actions. There is no production authentication, live
data connection or deployment integration.

## Verified original-app state - December 11, 2026

The initial accepted grouped-count release was imported by digest into the original
registry and promoted using the existing main sitecontainer. Only its image
and seven reviewed Explore/credential settings changed. Existing supply-chain
policies, managed-identity SQL access, agent pins, image-pull identity, port,
startup and ingress were preserved; validation remained unchanged. That was
the Explore promotion checkpoint, not completion of the all-path OBO migration.

Health, exact release assets, browser configuration and missing/malformed-token
rejections passed. Operator-supplied screenshots completed the original-site
supplier-delay, regular Explore count and restricted Explore permission-boundary
checkpoints. These are scoped browser observations, not independent SQL tracing
or production certification. Earlier pilot checks also covered EOL, supplier
indicators, unknown suppliers and Program 002 exclusion; they were not all
repeated during this rollout.

The original image/settings rollback is retained but was not exercised during
that promotion. The subsequent mandatory-OBO correction removes the
managed-identity SQL path and requires delegation for supply-chain tools and
material enrichment as well as Explore. See the
[migration and sharing gate](docs/customer-deployment.md#mandatory-user-delegation-correction---december-11-2026)
for current deployment and signed-in acceptance status. Never restore an unset
or false delegation switch when rolling back an older image.

The dedicated OBO demo certificate expires **January 10, 2027**;
renewal and a verified version-pin update require operational ownership before
expiry. See the [deployment record](docs/customer-deployment.md#original-app-promotion-and-acceptance---december-11-2026)
for the release and remaining limitations.

## Before production or customer distribution

Review the production gaps in the runbook: customer-specific authorization and
revocation, ingress/private connectivity, capacity/timeouts, monitoring and
retention, dependency/image scanning, recovery, data governance, and independent
security/compliance approval. No CMMC, FedRAMP or other certification is conferred
by this sample. Review files **and Git history** before any public release;
no repository publication or customer onboarding is implied by this MVP.
