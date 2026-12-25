# Interactive UI for a Fabric-Based Ontology in Azure Government (GCC High)

> **Scope:** Options for building an intuitive way for users to browse, query and edit a custom ontology stored in Microsoft Fabric for US Government GCC High, without Fabric IQ or the Fabric Ontology item (neither is available in GCC High yet).
>
> **Status:** Working draft, December 2026. Check feature availability against the current Microsoft Learn GCC High page before committing to a design.

---

## 1. GCC High feature constraints

| Building block | Available in GCC High? | Relevance |
|---|---|---|
| SQL database in Fabric | ✅ Yes | Store for ontology data that users edit (OLTP) |
| API for GraphQL | ✅ Yes | Read and write API option for a custom front end |
| Lakehouse, notebooks, Spark | ✅ Yes | Bulk loading and transformation of ontology data |
| Power BI reports, semantic models, Direct Lake, paginated reports, org apps | ✅ Yes | Read and explore experience, dashboards |
| Eventhouse/KQL database, Real-Time dashboard, Activator | ✅ Yes | Graph traversal with KQL, live views, change alerts |
| Deployment pipelines, variable library | ✅ Yes | Moving work from dev to test to prod |
| **User Data Functions** | ❌ No | Rules out Power BI's built-in edit-from-report feature (translytical task flows) |
| **Workspace identity** | ❌ No | Authenticate as the signed-in user or a service principal |
| Customer-managed keys, outbound access protection, workspace private link | ❌ No | Factor these into the security design |
| Fabric IQ items (ontology, graph model, and so on) | ❌ No | Out of scope for this design |

**Key implication:** In commercial Fabric, users can edit data from inside a Power BI report because the report calls User Data Functions (Python functions hosted in Fabric). GCC High doesn't support User Data Functions, so the edit path has to come from somewhere else.

**References**
- Microsoft Fabric for US Government GCC High: https://learn.microsoft.com/en-us/fabric/enterprise/us-government-community-cloud-high
- SQL database as the source for translytical applications: https://learn.microsoft.com/en-us/fabric/database/sql/use-case-translytical-applications
- GCC High sign-in: `https://app.high.powerbigov.us` | Fabric REST API: `https://highapi.fabric.microsoft.us` | Power BI REST API: `https://api.high.powerbigov.us`

---

## 2. Option A: Fabric-native (Power BI + Power Apps)

### 2.1 Architecture

1. **Ontology store: Fabric SQL database**
   - Tables for entity types, entities, relationship types, relationships (source, target, type), property definitions and property values. Use typed tables for core classes if the schema is stable.
   - All edits go through **stored procedures** that check the rules: allowed relationship types, cardinality, required properties, plus an audit trail.
   - Fabric replicates the database to OneLake as Delta tables in near real time, so analytics see changes without ETL.

2. **Read and explore: Power BI report**
   - Semantic model on the SQL database using Direct Lake (or DirectQuery if edits must appear instantly).
   - Pages: entity browser (slicers by type), drill-through to an entity's details and related entities, a decomposition tree for hierarchy, lineage and impact views.
   - A network or graph custom visual if the tenant admin allows custom visuals.
   - Row-level security (RLS) in the model and OneLake security for compartmented parts of the ontology.

3. **Edit and submit: Power Apps canvas app embedded in the report**
   - Built in GCC High Power Apps and connected to the Fabric SQL database through the SQL Server connector with Entra ID sign-in.
   - The form calls stored procedures to add or edit entities and relationships, or to submit change proposals.
   - Embedded with the Power Apps visual, so the entity the user selected in the report passes into the form. After a submit, `PowerBIIntegration.Refresh()` updates the report.
   - ⚠️ **Check first:** confirm the Power Apps visual and the SQL connector work against Fabric SQL in the target tenant. The GCC High Fabric documentation doesn't cover cross-service connections.

4. **Optional additions**
   - **Eventhouse/KQL:** KQL graph operators (`make-graph`, `graph-match`) for multi-hop traversal, shown on a Real-Time dashboard.
   - **Activator:** alerts on ontology changes, such as a newly proposed relationship type.
   - **Org app:** packages the report and pages into one entry point for users.

### 2.2 Assessment
- **Pros:** low code; covered by Power Platform's existing government authorizations; the customer's Power Platform team can maintain it.
- **Cons:** users work across two or three tools stitched together, so the experience is clunky for editing an ontology. Graph visualization is limited, and connections, the embedded visual and permissions all have to be configured across several services.

---

## 3. Option B: React + FastAPI custom application (recommended when a custom app can be authorized)

### 3.1 Why consider it
One purpose-built interface for search, browsing, graph exploration and editing. Users learn one tool, and the UI can be shaped around how people actually think about the ontology.

### 3.2 Comparison

| Factor | Fabric-native (Power BI + Power Apps) | React + FastAPI |
|---|---|---|
| **User experience** | Two tools stitched together. Fine for analysts, clunky for editing an ontology | One app built for the job: graph view, type-ahead search, guided forms |
| **Ontology fit** | Forms and tables. Graph views are limited | Strong. React graph libraries (Cytoscape.js, React Flow); Python for validation and graph logic (Pydantic, NetworkX, rdflib) |
| **Rollout effort** | Low code, but configuration spans 3 services | One container plus an infrastructure-as-code template the customer can redeploy repeatably |
| **Authorization to operate (ATO) / compliance** | Covered by Power Platform's existing government authorizations | **Biggest cost.** A custom app enters the customer's system boundary: scans, patching, an ATO package or update |
| **Who maintains it** | Customer's Power Platform team | Someone has to own the code. Plan this before handoff |
| **Analytics and reporting** | Built in | Keep Power BI for reporting; the app handles exploring and editing |

### 3.3 Recommended hybrid
- **React/FastAPI app:** every interaction users have with the ontology (search, browse, graph exploration, add/edit/approve).
- **Fabric SQL database:** remains the system of record. The automatic copy to OneLake keeps analytics current.
- **Power BI:** dashboards and metrics only. Optional at launch.

That's three pieces instead of five, and only one interface for users to learn.

### 3.4 Deployable Gov setup

| Area | Approach |
|---|---|
| **Hosting** | Azure Container Apps or App Service in US Gov Virginia. One container: FastAPI serves the API and the built React files |
| **Sign-in** | Entra app registration in the Gov cloud (`login.microsoftonline.us`); MSAL in React |
| **Data access** | FastAPI connects to the Fabric SQL database with an Entra token (see the options below) |
| **Write rules** | FastAPI calls stored procedures; the rules live in the database, so any future front end inherits them |
| **Packaging** | Bicep template, container image and a short runbook, so the customer can deploy and own it |
| **Reporting** | Power BI semantic model on the SQL database's OneLake copy (Direct Lake) |

**Data access options**
- **On-behalf-of the user (preferred):** Fabric permissions and audit records stay tied to the person.
- **Service principal:** simpler, but the app must enforce access rules and write its own audit trail. Requires the Fabric admin to enable service principal access in tenant settings.
- Workspace identity isn't available in GCC High.

### 3.5 Logical architecture

```
[ User browser ]
      │  Entra ID sign-in (MSAL, login.microsoftonline.us)
      ▼
[ React SPA ]  ── graph view (Cytoscape.js / React Flow), search, guided forms
      │  HTTPS + bearer token
      ▼
[ FastAPI ]  (Azure Container Apps / App Service, US Gov Virginia)
      │  On-behalf-of token or service principal
      ▼
[ Fabric SQL database ]  ── stored procedures (validation, audit, change proposals)
      │  automatic near-real-time copy
      ▼
[ OneLake (Delta) ] ──► [ Power BI semantic model (Direct Lake) ] ──► dashboards
                    └─► [ Optional: Eventhouse/KQL graph queries, Activator alerts ]
```

### 3.6 Alternative to FastAPI
Fabric **API for GraphQL** (available in GCC High) can expose the SQL database directly, with mutations for writes. The React app calls it with an Entra token. That removes the custom API layer, at the cost of less control over validation logic and orchestration.

---

## 4. When to stay Fabric-native
- The customer won't take on a new ATO or has no developers to maintain code.
- Users mostly read the ontology, with only occasional edits.
- The timeline is weeks, not a sustained build.

---

## 5. Customer talking points

| Likely question | Response |
|---|---|
| "Why not just edit in Power BI?" | The edit-from-report feature depends on User Data Functions, which GCC High doesn't support yet. Power BI is also built for reporting, not for maintaining an ontology. |
| "Why a custom app?" | A purpose-built interface is what gets people to actually use the ontology. It's one small containerized app with a minimal footprint. |
| "Is this throwaway once Fabric IQ arrives?" | Mostly not. The data stays in Fabric SQL as a clean entity and relationship schema, which can load into Fabric IQ later. The app is a front end, not a separate copy of the data. |
| "What about the ATO?" | Confirm early whether the app can go under an existing system's ATO. Its footprint is small: one container, Entra sign-in, a private data path to Fabric. |
| "How is governance handled?" | Writes only through stored procedures, an audit table recording who changed what and when, RLS and sensitivity labels on reports, and OneLake security for compartmented data. |

---

## 6. Suggested next steps
- [ ] Confirm the GCC High feature list against the current Microsoft Learn page.
- [ ] Decide between Option A and Option B with the customer, weighing ATO and maintenance ownership.
- [ ] Draft the SQL schema: entity types, entities, relationship types, relationships, properties, audit and change proposals.
- [ ] Write stored procedures for validated writes.
- [ ] Option B: scaffold the FastAPI project (entities, relationships, search, change proposal endpoints) and the React shell with a graph view.
- [ ] Option B: Bicep template for Container Apps/App Service, the Entra app registration and networking.
- [ ] Build the Power BI semantic model and reporting pages on the OneLake copy.
- [ ] Pilot with a small user group; iterate on the UX before wider rollout.
