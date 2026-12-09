# Project Quartermaster

**Sustainment & Supply Chain Intelligence for the Defense Industrial Base**
*Microsoft Fabric + Azure AI Foundry on Azure Government (GCC High)*

> ⚠️ **DEMONSTRATION ONLY** — This repository uses **synthetic data only**. It contains **no CUI, no ITAR/EAR-controlled technical data, and no real supplier, program, or contract information**. Do not load production or controlled data into this environment without an approved System Security Plan (SSP) and data owner authorization.

![Status](https://img.shields.io/badge/status-demo-blue) ![Cloud](https://img.shields.io/badge/cloud-Azure%20Government-0078D4) ![Data](https://img.shields.io/badge/data-synthetic-green)

---

## Table of Contents

1. [Overview](#overview)
2. [The Mission Problem](#the-mission-problem)
3. [Demo Scenarios](#demo-scenarios)
4. [Architecture](#architecture)
5. [Service Availability in GCC High](#service-availability-in-gcc-high)
6. [Repository Structure](#repository-structure)
7. [Prerequisites](#prerequisites)
8. [Deployment](#deployment)
9. [Synthetic Data Model](#synthetic-data-model)
10. [Running the Demo](#running-the-demo)
11. [Security & Compliance Considerations](#security--compliance-considerations)
12. [Roadmap](#roadmap)
13. [Contributing](#contributing)
14. [Disclaimer](#disclaimer)

---

## Overview

Quartermaster demonstrates how a Defense Industrial Base (DIB) contractor can unify fragmented sustainment, supplier, and program data in **Microsoft Fabric** and apply **Azure AI Foundry** to answer mission-relevant questions in plain language — all within the **Azure Government (GCC High)** boundary.

**Key outcomes demonstrated:**

- A single governed data foundation for suppliers, parts, maintenance, and contracts
- AI-driven supplier risk scoring and parts obsolescence (DMSMS) early warning
- A grounded AI agent that answers program exposure questions with traceable sources
- Executive and program-level readiness dashboards in Power BI

**Target audience:** Program Managers, Supply Chain / SCRM leads, Sustainment Engineering, CIO/CDO, and Compliance (CMMC) stakeholders.

**Government-cloud capability gaps (reviewed December 6, 2026):** Fabric IQ items, Fabric Data Agent, and Microsoft Foundry Hosted Agents are not currently available in the target government environment. Quartermaster must not depend on those commercial capabilities or the native Foundry Microsoft Fabric tool. The proposed replacement is a **Foundry prompt agent calling custom, governed data APIs**, backed by explicit business definitions and curated Gold-layer queries. A container image can package those APIs, but a separately deployed compute service must run it and expose the endpoints; this is not Foundry Hosted Agents.

See [service availability and sources](docs/service-availability.md) and the [government-cloud replacement architecture](docs/architecture/government-agent-replacement.md). A bounded synthetic proof is now validated: persisted Bronze/Silver/Gold data, a managed Foundry prompt agent, and a local read-only SQL function dispatcher. The [authenticated containerized App Service pilot](foundry/service/README.md) has B1/ACR resources, a successful image build, configured caller policies, and explicitly approved Foundry/SQL grants. Access is restricted to the approved test IP; live liveness (200) and missing-token rejection (401) passed. Browser sign-in and hosted managed-identity SQL/Foundry execution remain unvalidated.

---

## The Mission Problem

DIB organizations commonly face:

| Challenge | Impact |
|---|---|
| Supplier, ERP, MRO, and contract data siloed across systems | No single view of program exposure |
| Limited visibility into sub-tier (Tier 2/3) suppliers | Late discovery of single points of failure |
| Reactive handling of part obsolescence (DMSMS) | Schedule slips, costly redesigns, bridge buys |
| Manual, spreadsheet-driven risk assessments | Slow decisions, inconsistent results |
| Strict CUI/ITAR boundary requirements | Commercial AI and analytics tools often not an option |

---

## Demo Scenarios

| # | Scenario | Fabric Role | AI Foundry Role |
|---|---|---|---|
| 1 | **Supplier Risk Scoring** | Integrate supplier performance, delivery, quality, and financial signals | Model scores risk and explains top drivers |
| 2 | **DMSMS / Obsolescence Early Warning** | Track part lifecycle status against BOMs | Flag at-risk parts and suggest alternates from approved sources |
| 3 | **Program Exposure Agent** | Curated semantic model across programs, BOMs, suppliers | Agent answers: *"Which programs are exposed if Supplier X slips 60 days?"* |
| 4 | **Readiness & Sustainment Dashboard** | Gold-layer metrics in Power BI (Direct Lake) | AI-generated narrative summaries for leadership |
| 5 | **Contract & Clause Q&A** *(optional)* | Store synthetic contract documents in OneLake | RAG over documents to locate flow-down clauses (e.g., DFARS references) |

---

## Architecture

```text
┌──────────────────────── Azure Government (GCC High) ────────────────────────┐
│                                                                              │
│  Synthetic Sources          Microsoft Fabric                 AI Foundry      │
│  ─────────────────          ────────────────                 ──────────      │
│  ERP (suppliers, POs)  ──►  Lakehouse: Bronze ─► Silver ─► Gold              │
│  MRO / maintenance     ──►        │                  │                       │
│  BOM / parts lifecycle ──►        ▼                  ▼                       │
│  Contracts (docs)      ──►  Notebooks / Pipelines   Semantic Model ◄──┐      │
│                                                     │                 │      │
│                                                     ▼                 │      │
│                                               Power BI Reports   Agent / RAG │
│                                                                  + Models    │
│                                                                              │
│  Identity: Entra ID (GCC High)   Secrets: Key Vault   Monitoring: Log Analytics
│  Network: Private Endpoints / VNet integration (where supported)             │
└──────────────────────────────────────────────────────────────────────────────┘
```

> 📌 Replace with a rendered diagram: `docs/architecture/quartermaster-architecture.png`

**Data flow summary:**

1. Synthetic data generated and landed in the **Bronze** layer
2. Cleansed and conformed in **Silver** (supplier master, part master, BOM)
3. Business-ready metrics in **Gold** (risk scores, exposure, readiness KPIs)
4. **Semantic model** serves Power BI; custom data APIs ground the AI agent using curated Gold-layer data and aligned business definitions (not native Fabric Data Agent integration)
5. **AI Foundry** provides model inference and a prompt agent; separately hosted APIs supply data tools. Foundry Hosted Agents are not used

---

## Service Availability in GCC High

> ⚠️ Feature parity between commercial Azure and Azure Government changes frequently. **Validate every item below against current official documentation before customer delivery.**

| Capability | Required for | GCC High Status | Fallback / Notes |
|---|---|---|---|
| Microsoft Fabric (Lakehouse, Pipelines, Notebooks) | Scenarios 1–4 | `[Confirm]` | `[e.g., Azure Databricks / Synapse]` |
| Power BI (Direct Lake) | Scenario 4 | `[Confirm]` | `[Import mode]` |
| Azure AI Foundry (hub/project) | Scenarios 1–3, 5 | `[Confirm]` | `[Azure OpenAI + Azure ML]` |
| Fabric IQ (ontology, graph model/queryset, operations agent) | Business semantics and relationship reasoning | Not supported | Versioned domain definitions, relational relationship tables, and curated exposure queries |
| Fabric Data Agent | Natural-language questions over governed data | Not available in GCC High | Foundry prompt agent + custom read-only data tools |
| Foundry Hosted Agents | Managed execution of custom containerized agents | Not available in Azure Government | Separately hosted API/runtime; hosting service and region must be validated |
| Foundry prompt agents and custom tools | Program Exposure Agent replacement | Documented as available in Azure Government | Function calling, OpenAPI, or MCP; native Microsoft Fabric tool is unavailable |
| Azure OpenAI models (list versions) | Agent, summaries | `[Confirm models/regions]` | `[Alternate model]` |
| Azure AI Search | Scenario 5 (RAG) | `[Confirm]` | `[N/A]` |
| Private Endpoints for above | Network isolation | `[Confirm]` | `[Document exception]` |

---

## Repository Structure

```text
quartermaster-fabric-foundry-gcch/
├── README.md
├── LICENSE
├── .gitignore
├── docs/
│   ├── architecture/            # Diagrams and design decisions (ADRs)
│   ├── demo-script.md           # Step-by-step presenter guide
│   ├── talking-points.md        # Customer objections & responses
│   └── service-availability.md  # GCC High validation notes
├── infra/
│   ├── bicep/                   # IaC for Azure Gov resources
│   │   ├── main.bicep
│   │   └── modules/
│   └── parameters/
│       └── gcch.parameters.json
├── data/
│   ├── generator/               # Synthetic data generation scripts
│   └── samples/                 # Small sample CSV/Parquet files
├── fabric/
│   ├── lakehouse/               # Table definitions / schemas
│   ├── notebooks/               # Bronze → Silver → Gold transforms
│   ├── pipelines/               # Data pipeline definitions
│   └── semantic-model/          # Semantic model (TMDL/PBIP)
├── foundry/
│   ├── agents/                  # Program Exposure Agent definition
│   ├── prompts/                 # System prompts & templates
│   ├── models/                  # Supplier risk / DMSMS model code
│   ├── service/                 # Authenticated API/container pilot preparation
│   └── evaluation/              # Groundedness & quality eval sets
├── powerbi/
│   └── reports/                 # PBIP report files
└── scripts/
    ├── deploy.ps1
    └── teardown.ps1
```

---

## Prerequisites

- [ ] Azure Government (GCC High) subscription with Owner or Contributor access
- [ ] Microsoft Fabric capacity in GCC High tenant `[SKU: F__]`
- [ ] Azure AI Foundry access and approved model deployments `[models]`
- [ ] Entra ID (GCC High) security groups for role-based access
- [ ] Azure CLI configured for the Government cloud:

```bash
az cloud set --name AzureUSGovernment
az login
```

- [ ] PowerShell 7+ / Bicep CLI `[versions]`
- [ ] Python `[version]` for the synthetic data generator

### Local Bash environment

The following environment variables have been configured in the local `~/.bashrc` file for this demo. Only their names are documented here; values must not be committed to the repository.

| Variable | Purpose |
|---|---|
| `AZURE_GOV_TENANT_ID` | Azure Government Entra tenant ID |
| `AZURE_GOV_SUBSCRIPTION_ID` | Azure Government subscription ID |
| `FOUNDRY_FORGE_API_KEY` | Foundry resource `foundry-forge` API key |
| `QUARTERMASTER_CLIENT_ID` | Quartermaster application/client ID |
| `QUARTERMASTER_CLIENT_SECRET` | Quartermaster client secret |
| `QUARTERMASTER_OBJECT_ID` | Quartermaster Entra object ID; confirm the object type before using it for role assignments |

The Foundry resource is **`foundry-forge`**, and the project is **`quartermaster`**. Configuration is user-reported; values, permissions, and connectivity have not been validated. Variable names alone do not configure SDK authentication, and existing scripts are not yet documented as consuming them.

`~/.bashrc` normally applies to interactive Bash sessions, not automatically to CI or services. Variables must be exported to be available to child processes. Treat the API key and client secret as secrets: do not print them in logs or include them in screenshots. For deployed workloads, prefer managed identity where supported or an approved secret store.

---

## Deployment

### 1. Clone the repository

```bash
git clone [REPO_URL]/quartermaster-fabric-foundry-gcch.git
cd quartermaster-fabric-foundry-gcch
```

### 2. Configure parameters

Update `infra/parameters/gcch.parameters.json`:

| Parameter | Description | Example |
|---|---|---|
| `location` | Azure Gov region | `[usgovvirginia]` |
| `prefix` | Resource naming prefix | `qm` |
| `fabricCapacitySku` | Fabric capacity SKU | `[F__]` |
| `aiFoundryHubName` | AI Foundry hub name | `qm-aif-hub` |

### 3. Deploy infrastructure

```powershell
./scripts/deploy.ps1 -Environment demo -Location [region]
```

### 4. Generate and load synthetic data

Import `fabric/notebooks/load_synthetic_bronze.ipynb` into Fabric and attach the intended default Lakehouse. Follow the [notebook loading and verification guide](fabric/notebooks/README.md). The separate `data/generator/generate.py` CLI is still a placeholder.

### 5. Deploy Fabric artifacts

After the Bronze load, import `fabric/notebooks/build_silver_gold.ipynb` and attach the same default Lakehouse. Verify the target and enable its confirmation flag to create five validated Silver tables and two Gold dependency-exposure tables. Neither notebook overwrites existing tables. See the [run order, calculation contract, and SQL checks](fabric/notebooks/README.md#building-silver-and-gold). Workspace automation, Git integration, and pipeline orchestration remain unimplemented.

### 6. Deploy AI Foundry components

Follow the [managed prompt-agent setup and local dispatcher guide](foundry/agents/README.md). The verified agent is `quartermaster-program-exposure`, version `1`, using model deployment `quartermaster-exposure`. New environments must provision an approved model and scoped Foundry access before running the agent creation command.

Do not deploy Fabric Data Agent, Fabric IQ items, or Foundry Hosted Agents. Follow the [replacement architecture proposal](docs/architecture/government-agent-replacement.md) after validating the selected hosting service, data connectivity, identity, and region.

The [local read-only exposure tool](foundry/tools/README.md) queries persisted Gold evidence using the Azure CLI user identity and an explicit operator-configured program allowlist. The managed agent calls it through the local dispatcher. The [hosted pilot](foundry/service/README.md) wraps that flow with authenticated `/ask` and managed-identity execution. Its deployed liveness and missing-token rejection passed under IP restrictions; [the local browser-sign-in client](foundry/service/README.md#local-browser-authenticated-smoke-check) is prepared for the authenticated test. Government token issuance and hosted backend execution remain gates. Do not broaden ingress or permissions without approval.

### 7. Validate

Use the notebook and agent guides for SQL and unit-test commands. Live agent checks passed for the normal Supplier 001 exposure question, a request to expand scope beyond permitted Program 001, and an unknown supplier. The dispatcher verifies model-returned facts against tool evidence before rendering an answer. These checks do not establish production authorization or full scenario coverage.

---

## Synthetic Data Model

All entities are **fictitious**. Program names, suppliers, and part numbers are generated and must not resemble real programs.

| Entity | Key Fields | Notes |
|---|---|---|
| `Program` | ProgramId, Name, Platform, Phase | e.g., "Program Ironwood" (fictional) |
| `Supplier` | SupplierId, Name, Tier, CAGE (synthetic), Country, RiskScore | Includes sub-tier relationships |
| `Part` | PartNumber, Description, LifecycleStatus, SoleSource flag | LifecycleStatus: Active / NRND / EOL |
| `BOM` | ProgramId, PartNumber, Quantity, Level | Multi-level BOM |
| `PurchaseOrder` | PONumber, SupplierId, PartNumber, PromiseDate, ActualDate | Drives on-time delivery metric |
| `MaintenanceEvent` | AssetId, PartNumber, FailureCode, Date | Supports sustainment analytics |
| `Contract` *(docs)* | ContractId, Clauses (synthetic text) | Used for RAG scenario |

---

## Running the Demo

> Full presenter guide: [`docs/demo-script.md`](docs/demo-script.md)

| Step | Duration | What to Show | Key Message |
|---|---|---|---|
| 1 | 3 min | Problem framing and architecture | Siloed data = hidden program risk |
| 2 | 5 min | Fabric Lakehouse and medallion layers | One governed foundation in the boundary |
| 3 | 5 min | Supplier Risk dashboard | From reactive to predictive |
| 4 | 7 min | Program Exposure Agent Q&A | Plain-language answers with sources |
| 5 | 5 min | DMSMS early warning | Act before obsolescence becomes a schedule slip |
| 6 | 5 min | Security, identity, and compliance controls | Built for the GCC High boundary |

**Sample agent prompts:**

- "Which programs are exposed if `[Supplier X]` slips 60 days?"
- "List sole-source parts on `[Program]` with EOL status in the next 18 months."
- "Summarize the top 5 supplier risk drivers this quarter."

---

## Security & Compliance Considerations

| Area | Approach in Demo | Production Considerations |
|---|---|---|
| Data classification | Synthetic only, no CUI | Apply sensitivity labels (Microsoft Purview) |
| Identity | Entra ID (GCC High), RBAC via groups | Conditional Access, PIM for admin roles |
| Network | `[Private endpoints where supported]` | Full network isolation, no public endpoints |
| Secrets | Azure Key Vault | Managed identities, key rotation |
| Logging | Log Analytics | SIEM integration, retention per policy |
| AI safety | Content filters, groundedness evaluation | Responsible AI review, human-in-the-loop |
| Compliance frameworks | Reference only | CMMC 2.0, NIST SP 800-171, DFARS 252.204-7012 `[validate scope with customer]` |

---

## Roadmap

- [ ] v0.1 — Synthetic data generator and Bronze/Silver/Gold pipelines
- [ ] v0.2 — Semantic model and Power BI readiness dashboard
- [ ] v0.3 — Supplier risk model in AI Foundry
- [ ] v0.4 — Program Exposure Agent with evaluation set
- [ ] v0.5 — DMSMS early warning and alternate part suggestions
- [ ] v1.0 — Full demo script, talking points, and one-click deploy

The v0.4 implementation includes the bounded local data-tool proof and prepared authenticated API. Validate the selected Government host, image, live caller authorization, and managed-identity permissions before deploying the runtime.

---

## Contributing

`[Contribution guidelines, branching strategy, PR review requirements]`

---

## Disclaimer

This solution is provided **for demonstration purposes only** and is not a supported product. All data is synthetic, and any resemblance to real programs, suppliers, or contracts is coincidental. Service availability and compliance posture in Azure Government must be validated against current official documentation before any customer use.

**Maintainer:** `Brandon Campbell` · `DIBs: Data & AI` · `brcampb@microsoft.com`
