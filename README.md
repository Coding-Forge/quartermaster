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

## What works

The pilot and separate validation deployment serve a browser application and authenticated
FastAPI API from the same App Service. Government Entra sign-in is single
tenant. The server, not the browser or model, controls program access.

| Capability | Implemented behavior |
|---|---|
| Supplier exposure | Direct supplier/part/BOM dependencies within caller-authorized programs |
| Inventory and material buffers | Reserved stock plus allocated incoming POs; baseline/delayed material readiness, missing supply, and days beyond milestone buffer |
| Sole-source EOL | Known synthetic EOL dates within an inclusive calendar-month window; unknown dates remain explicit |
| Supplier indicators | Scoped sole-source, current-EOL, and overdue-open-PO shares, not a composite risk score |
| Readable answers | Plain-language conclusions, material cards, calculation limits, expandable source evidence and request IDs |
| Authorization | Validated Government delegated tokens, approved clients and immutable server-controlled user/program policies |

Completed questions are independent, not conversational memory. Calculations use the
fixed **2026-12-01** synthetic snapshot, not current operational data.
Material readiness is **not a program delivery-slip forecast**: there is no
critical path, working calendar, approved-alternate selection or downstream
schedule model. Underallocated demand means unknown completion, not zero delay.

### Assisted questions (validation deployment)

An opt-in assisted mode adds broad supply-dependency overviews, a visible
snapshot selector defaulting to **2026-12-01**, and bounded clarification replies.
It preserves Government Entra authentication and server-controlled program
policies; it does not add arbitrary SQL or delegated user-to-Fabric access.
The overview counts distinct suppliers, parts, dependencies, and contextual
open POs, not inventory balances or material coverage.

This mode is enabled on the separate validation website using planner version
**4**. The original pilot remains on its unchanged version-3 deployment.
Live planner/SQL and signed-out browser checks passed. The operator also
confirmed signed-in broad questions, clarification follow-ups, and the original
supplier-delay, EOL, and supplier-indicator examples on this validation release.

The new source also returns helpful guidance when the legacy agent selects no
tool, rather than reporting an outage. Evidence-verification failures remain
fail-closed and distinct from genuine backend outages. Existing deployed images
do not receive these changes automatically.

See [assisted-mode activation and acceptance](foundry/service/README.md#assisted-questions-validation-deployment-opt-in)
before creating/selecting a new planner version or deploying an updated image.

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
    -> same-origin browser UI and bearer-authenticated /ask
    -> server-controlled caller program policy
    -> App Service managed identity
    -> Foundry prompt agent + bounded local tool dispatcher
    -> parameterized, authorized Fabric Gold SQL reads
    -> checked structured evidence + deterministic material calculations
    -> readable answer with source evidence and limitations
```

The API identity reads only the required Gold tables. It does not get
Bronze/Silver SELECT, broad database roles, workspace administration, or
browser-selected scope. Global reservation-capacity validation happens in the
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

- [Deployment/runbook](docs/customer-deployment.md): required existing Fabric,
  model/project, Entra registrations and approvals; ordered setup and rollback.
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
Foundry backends. Its browser sign-in, managed-identity SQL connection and
authenticated supplier-delay/material-readiness answer pass. Its remaining
live acceptance cases are listed in the [runbook](docs/customer-deployment.md#remaining-mvp-validation-and-documentation-work).
CI is prepared in source; it runs after the workflow is pushed/enabled.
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

## Verified pilot state - December 9, 2026

Agent version 3 remains unchanged. The new Gold table has six verified rows,
the existing API identity has table-only SELECT, and material enrichment is
enabled. The hosted SPA has its exact HTTPS redirect and only the existing
delegated `access_as_user` permission. Real hosted browser sign-in and the
inventory answer were confirmed by the operator.

Authenticated API checks passed for material readiness, EOL, supplier
indicators, unknown suppliers and Program 002 exclusion. Missing/invalid bearer
tokens return 401. Original user/program policies, image-pull identity, port,
startup configuration were preserved. The later browser-ingress repair made both
websites reachable without the unstable single-IP filter while keeping SCM
restricted and API authorization unchanged.
See the deployment guide for the immutable image and rollback reference.

## Before production or customer distribution

Review the production gaps in the runbook: customer-specific authorization and
revocation, ingress/private connectivity, capacity/timeouts, monitoring and
retention, dependency/image scanning, recovery, data governance, and independent
security/compliance approval. No CMMC, FedRAMP or other certification is conferred
by this sample. Review files **and Git history** before any public release;
no repository publication or customer onboarding is implied by this MVP.
