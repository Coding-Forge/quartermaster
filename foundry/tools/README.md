# Local Program Exposure tool

`exposure.py` is the read-only exposure function used by the deployed API and local CLI over persisted Gold evidence. The tool module itself does not expose HTTP, create an agent, deploy resources, or grant permissions.

## Run

Prerequisites: Python 3.10+, Azure CLI signed into the configured Government tenant/subscription, ODBC Driver 18 for SQL Server, and `pyodbc` from `requirements.txt` installed in your chosen virtual environment.

Export `AZURE_GOV_TENANT_ID`, `AZURE_GOV_SUBSCRIPTION_ID`, `QUARTERMASTER_SQL_SERVER`, and `QUARTERMASTER_SQL_DATABASE`. Use the Lakehouse SQL hostname ending in `.high-datawarehouse.fabric.microsoft.us`. Do not put credentials in the SQL connection string. The tool acquires a Government SQL token from the local Azure CLI user session and enables encryption/certificate validation.

```bash
python foundry/tools/exposure.py \
  --supplier-id DEMO-SUP-001 \
  --delay-days 60 \
  --as-of-date 2026-12-01 \
  --allow-program DEMO-PROG-001
```

Default schema is `dbo`; use `--sql-schema` only if the Gold table is in another schema. No default program access is granted: `--allow-program` is required. The initial validation scope is Program 001 only. Program 002 must not appear even though it also depends on Supplier 001. Queries return at most 200 evidence records; exceeding that limit fails instead of producing an incomplete answer.

## Trust and access boundaries

The local operator configures `AccessPolicy`; the model-facing `TOOL_SCHEMA` contains only supplier ID, hypothetical delay, and snapshot date. `get_program_exposure` never accepts model-provided program scope or arbitrary SQL. Queries parameterize all values and apply the allowlist in SQL; returned rows are checked again before serialization.

The local CLI alone is **not a service authorization boundary**: its operator
controls the CLI identity and allowlist and may hold broader database access.
The deployed [API](../service/README.md) validates Government Entra tokens,
derives an immutable per-user program policy, and passes that trusted policy
to these tools. Hosted managed-identity SQL access and scoped answers are
verified. Production authorization, monitoring and independent security
assessment remain in the [runbook backlog](../../docs/customer-deployment.md#production-backlog-not-mvp-claims).

## Response semantics

The tool reads `qm_gold_exposure_evidence` using the [shared `direct-dependency-v1` contract](../../fabric/notebooks/README.md#calculation-contract-direct-dependency-v1) and derives per-program counts from those evidence rows. It does not query unrestricted source data or generate SQL from prompts. Source IDs/table names and PO record IDs are returned for traceability, not fabricated clickable citations.

Only the exact requested snapshot is queried; no implicit latest-date fallback exists. Mixed dataset versions or unsupported calculation/classification fields fail closed. No matches is deliberately ambiguous between missing supplier, missing snapshot, and no authorized dependency; it must not be interpreted as no global impact. The snapshot date is not a last-refresh timestamp, and the fixed starter fixture is not current operational data.

Delay is validated in the range 0..365 and echoed as hypothetical context in the dependency result. It does not alter dependency membership, the original PO dates, or program schedules. The separate material-readiness enrichment uses it to adjust allocated receipt availability. `schedule_impact_calculated` is false. Dependency PO quantities are supplier/part context and not program allocations; summing repeated quantities across programs is invalid.

Local tests (no database required):

```bash
python -m unittest discover -s foundry/tools -p 'test_*.py'
```

## Supply dependency overview (validation deployment, assisted mode)

`supply_overview.py` summarizes `qm_gold_exposure_evidence` using the same
trusted `AccessPolicy` and exact snapshot contract. Program scope is applied
in parameterized SQL and rechecked on every returned row. An optional supplier
filter narrows that read; it never replaces the program policy.

The overview counts suppliers, distinct parts, program/part dependencies,
sole-source/current-EOL parts, and distinct contextual open PO IDs. Shared parts
and POs are deduplicated across authorized programs. Conflicting facts or PO
ownership, unexpected lineage/classification, mixed dataset versions, and row/PO
limits fail closed rather than returning partial counts.

No quantities are summed, and no stock coverage, material readiness, future
EOL window, or program schedule is inferred. No matching evidence may mean
a missing snapshot or no matching authorized dependencies, not healthy supplies.
The [assisted question flow](../agents/README.md#assisted-question-planner-validation-deployment)
can use this module without new tables or grants.

## Sole-source obsolescence tool (deployed)

`obsolescence.py` adds `get_obsolescence_exposure` over the new
`qm_gold_obsolescence_evidence` table. Create its synthetic data using the
[additive lifecycle notebook](../../fabric/notebooks/README.md#additive-synthetic-lifecycle-dataset-loaded-and-verified)
for a new environment; it is already loaded in the demo. The tool reuses the same Government SQL connection and trusted
`AccessPolicy`; a requested program must already be in that policy, and is never
an entitlement grant.

```bash
python foundry/tools/obsolescence.py \
  --program-id DEMO-PROG-001 \
  --horizon-months 18 \
  --as-of-date 2026-12-01 \
  --allow-program DEMO-PROG-001
```

The exact-date, parameterized read returns bounded program evidence, then applies
the inclusive 1..60 calendar-month EOL window to sole-source parts. Row overflow,
invalid lineage/classification/status/dates, duplicate relationships, mixed
versions, and returned out-of-scope evidence fail closed. Requests for programs
outside the trusted policy fail before opening a SQL cursor. Dates are serialized
as ISO strings with lifecycle and BOM record IDs; no SQL is model-generated.

The initial 18-month fixture result is `DEMO-PART-001`, EOL `2027-06-01`.
At 24 months, `DEMO-PART-005`, EOL `2028-07-01`, also qualifies.
These dates are explicitly invented demo records, not inferred dates or forecasts.
Past EOL parts and unknown EOL dates are reported separately; missing snapshot
evidence is distinct from no matches. Neither means no global risk.
The [calculation contract](../../fabric/notebooks/README.md#calculation-contract-sole-source-eol-window-v1)
defines month-end handling and limitations.

This code creates no data, permissions, agent versions, or cloud deployments.
The existing hosted identities have the required table-only SELECT grant.
New runtime identities need their own approved item Read and table-only grants.

## Evidence-only supplier risk indicators (deployed)

`supplier_risk.py` adds `get_supplier_risk_drivers`, requiring a supplier ID and
exact snapshot (no delay or scoring weights). It queries only the new
`qm_gold_supplier_risk_evidence` table with the trusted `AccessPolicy` applied in
SQL and checked on returned rows. Load the
[additive Gold notebook](../../fabric/notebooks/README.md#evidence-only-supplier-risk-inputs-loaded-and-verified)
for a new environment; it is already loaded in the demo and uses existing
Silver data without inventing new records.

```bash
python foundry/tools/supplier_risk.py \
  --supplier-id DEMO-SUP-001 \
  --as-of-date 2026-12-01 \
  --allow-program DEMO-PROG-001
```

Under Program 001 scope, expect one distinct part, one sole-source part (100%),
no current EOL parts (0%), and zero overdue POs out of one open PO (0%).
The supporting PO is `DEMO-PO-009`, promised `2026-12-29`.
For `DEMO-SUP-002` in that scope there are no open POs, so overdue share is null,
not proof of on-time performance.

All three indicators include counts, denominators, and record-level evidence.
Distinct shared parts/POs are deduplicated across authorized programs; conflicting
facts, duplicate relationships, invalid lineage/classification/dates, mixed
versions, and row/PO overflow fail closed. Only open POs promised strictly before
the snapshot are overdue. No evidence is not proof of no risk.
See the [calculation contract](../../fabric/notebooks/README.md#calculation-contract-supplier-risk-indicators-v1).

This tool does not read or explain the illustrative `RiskScore`, compute a
composite score, rank suppliers, or add financial/quality signals. It changes no
permissions or cloud resources. The existing hosted identities have SELECT on
this Gold table. For a new runtime identity, approve that table-only grant
without broadening caller program access or granting source Silver reads.

## Allocated material readiness (deployed)

`material_readiness.py` enriches a validated supplier-exposure result using
`qm_gold_material_readiness_evidence`, the same SQL connection and the same
trusted caller policy. It is deterministic API logic, not a fourth agent tool.
It reports reserved stock, allocated PO supply, baseline/delayed material
readiness and days beyond the milestone material buffer. Missing planning
dependencies and insufficient allocations are explicit; no program delivery
slip is inferred. See the [calculation contract](../../fabric/notebooks/README.md#calculation-contract-allocated-material-readiness-v1).
