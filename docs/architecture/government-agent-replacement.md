# Government-cloud agent replacement architecture

**Status - December 9, 2026:** implemented synthetic MVP, not a proposal awaiting
its first tool or host. The deployed browser/API, Foundry prompt agent, three
data tools and deterministic material-readiness enrichment work. The separate
validation app's browser supplier-delay answer is verified. See the
[availability evidence](../service-availability.md) and
[remaining acceptance work](../customer-deployment.md#remaining-mvp-validation-and-documentation-work).

## Design intent

Replace the specific unavailable commercial capabilities Quartermaster needs,
not the entire Fabric IQ or Data Agent product. Fabric supplies persisted,
curated data; a Foundry prompt agent selects bounded tools; the API enforces
user access and executes read-only queries.

```text
Government Entra browser sign-in
          |
          v
Quartermaster browser -> authenticated App Service POST /ask
          |
          +-- Validated delegated token and server-controlled user/program policy
          |
          v
Foundry prompt agent + approved Government model
          |
          | Exactly one recognized function call per question
          v
Application-side dispatcher inside the API
          |
          +-- Managed-identity, parameterized Fabric Gold SQL reads
          +-- Checked structured model facts and source evidence
          +-- Deterministic material enrichment for supplier-delay questions
          |
          v
Readable answer, evidence, limitations and request ID
```

The custom API replaces the data-access/tool layer; it is not a native Fabric
Data Agent. No MCP/OpenAPI tool server, Fabric IQ, Foundry Hosted Agent or native
Foundry Fabric connector is deployed. Those protocols are not required for the
current application-side function-calling design.

## Implemented replacement capabilities

| Unavailable capability | Implemented substitute | Boundary |
|---|---|---|
| Fabric Data Agent | Foundry prompt agent with three explicit data tools | Supported question types only, not arbitrary SQL or general questions over all Fabric data |
| Fabric IQ ontology/graph reasoning | Versioned relational dependency data and deterministic calculation contracts | Direct supplier/part/BOM/program relationships, not supplier-tier graphs or multi-level scheduling |
| Foundry Hosted Agents | App Service Linux container with Government ACR image pull | Operated as a separate API, not managed Foundry container execution |
| Native Foundry Microsoft Fabric tool | Managed-identity connection to the Fabric SQL analytics endpoint | Item Read plus four table-specific Gold SELECT grants; caller scope enforced by the API |

Power BI models/reports and contract retrieval are **not implemented**.
If added, reuse governed business definitions and verify semantic-measure parity.
Direct SQL does not automatically inherit Power BI row-level security or DAX
semantics.

## Deployed tools and calculations

| Component | Inputs | Returned evidence |
|---|---|---|
| `get_program_exposure` | Supplier ID, hypothetical delay days, exact snapshot | Authorized direct dependencies, parts/BOMs and contextual POs |
| `get_obsolescence_exposure` | Authorized program ID, horizon months, exact snapshot | Known sole-source EOL dates, already-EOL/unknown-date records and lineage |
| `get_supplier_risk_drivers` | Supplier ID, exact snapshot | Scoped sole-source, current-EOL and overdue-open-PO counts/shares; no composite score |
| Material-readiness enrichment | Validated exposure result and trusted user policy | Reserved stock, allocated receipts, baseline/delayed readiness and days beyond the milestone material buffer |

Material readiness is API logic, not a fourth agent tool. A 60-day supplier delay
does not imply a 60-day program slip. The system reports material timing while
keeping program schedule impact uncalculated.

The model cannot supply SQL, user identity or program entitlements. Tools
validate their exact argument schemas, apply the trusted policy to SQL and
check returned rows. The dispatcher verifies structured model facts against
tool evidence before rendering conclusions. Source IDs, snapshot and calculation
versions remain visible.

## Packaging, hosting and identity

The original pilot uses App Service Linux B1 and ACR Basic in US Gov Virginia.
The separately provisioned Bicep validation app uses B1 compute in US Gov Arizona
and a Basic registry in Virginia after regional capacity failures.
Images are pinned by digest. See the
[runbook](../customer-deployment.md) for actual releases and costs.

The API's system-assigned identity accesses Foundry and Fabric. The original
pilot uses a separate user-assigned identity for registry pull; validation uses
its system-assigned identity. Browser users authenticate through Government
Entra, and their immutable server-side policies determine allowed programs.
The model and browser cannot expand those permissions.

Both websites have operator-approved public HTTPS access; SCM retains separate
approved-IP/default-deny restrictions. Public sign-in-page access does not
authorize API answers. No private-network deployment is claimed.

## Security and operational boundaries

The implemented service validates Government JWT signatures, tenant, audience,
issuer, lifetime, approved client and delegated scope. App-only callers and
users without a configured program policy are rejected. SQL/Foundry use managed
identity, with no operator CLI/key fallback in hosted execution.

Queries are read-only and bounded; each question permits two model requests and
one function call. Correlation IDs and redacted errors support investigation.
The connection-only startup diagnostic is opt-in and disabled after use.
Production monitoring, entitlement lifecycle, private connectivity and distributed
rate protection are still open, not supplied by those MVP controls.

Synthetic data remains mandatory. Custom implementation does not establish
CMMC, FedRAMP or production authorization.

## Remaining work

Keep the open
[MVP validation and wording items](../customer-deployment.md#remaining-mvp-validation-and-documentation-work)
separate from the [production backlog](../customer-deployment.md#production-backlog-not-mvp-claims).
The notebooks, exposure/EOL/indicator tools, hosted API, SPA sign-in and material
calculation are implemented; they are not outstanding build gates.
