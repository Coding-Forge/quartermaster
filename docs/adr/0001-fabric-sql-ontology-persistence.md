# ADR 0001: Fabric SQL database as the ontology system of record

**Date:** 2026-12-13
**Status:** Accepted target decision by user direction; implementation and migration not authorized.
**Scope:** Ontology persistence, including ontology-managed business data, not just catalog metadata.

## Context

The user directed that the ontology track move away from Lakehouse persistence
to a Fabric SQL database because it needs persistent, trackable history.
This ADR is authoritative for that target; it does not describe deployed behavior.

**Operator clarification, 2026-12-13:** Fabric SQL database availability is
operator-confirmed and is not an unresolved general-availability blocker.
No further availability investigation or cloud calls are required for this
decision. This is not agent-verified provisioning or operational readiness:
workspace/capacity selection, the exact database endpoint, permissions/OBO,
schema/history design and rollout remain separately scoped decisions.

The reviewed historical baseline supplied for this decision is
[`FabricGCCH_Ontology.pdf`](../architecture/FabricGCCH_Ontology.pdf):
page 1 proposes Delta entity records and relationship bridges with Power BI
semantics; page 2 proposes later native ontology migration. This decision
**supersedes Lakehouse/Delta persistence for the ontology track**, including
business entity and relationship records, not merely definitions. The PDF and
companion HTML remain unchanged historical artifacts. Native migration remains
a future, separately validated option, not a reason to require Delta as the
authoritative store now.

The separately supplied UI-design draft, not included in this checkpoint,
already discusses Fabric SQL for definitions, entities and relationships.
This ADR settles the target but does not approve that draft's stored-procedure,
replication, reporting, connector or service-principal options. Those integration
behaviors still require qualification; Fabric SQL availability itself does not.

Current code remains distinct:

- `ontology/publication.py` uses local SQLite transactions for catalog workflow,
  release snapshots, revision checks, use-case assignments and audit events.
  Its history is not a complete business-record revision store or authenticated
  approval authority. Local filesystem owners can alter it.
- `ontology/api/app.py` and the isolated workspace use mock identities and
  fixture evidence. They are loopback-only prototypes, not hosted governance.
- The hosted application still reads synthetic Lakehouse Gold evidence and its
  separately configured Explore source. This ADR changes neither runtime nor
  dataset contracts.

## Options

1. **Keep Lakehouse/Delta as the ontology system of record.** Reuses the
   historical loading/reporting approach, but does not meet the chosen direction
   for transactional ontology maintenance and explicit, trackable history.
   File/table versions alone are not the required governance/audit design.
2. **Move only catalog metadata to SQL; leave ontology-managed business records
   authoritative in Delta.** Smaller migration, but splits ownership/history
   across stores and does not implement the user's full persistence decision.
3. **Use Fabric SQL database for both ontology management and ontology-managed
   business data.** Supports a unified relational/transactional design; requires
   explicit history modeling, Government qualification and a scoped migration.
4. **Promote SQLite or wait for native Fabric ontology.** SQLite remains useful
   locally, but is not the selected hosted store; waiting leaves the persistence
   decision unresolved and depends on unqualified native availability.

## Decision

Choose **option 3**. A **Fabric SQL database** is the target authoritative system
of record for:

- ontology definitions, properties, relationships, source/key mappings and
  semantic/catalog versions;
- governance, review/publication/retirement records, releases, use-case
  assignments and their histories;
- ontology-managed business entity instances, relationship instances and
  evidence, with source provenance and persistent revision history.

This is not a Warehouse or a Lakehouse SQL analytics endpoint. “Everything”
means this ontology persistence scope; it does not require relocating every
external source, hosted dataset, model trace or application subsystem. External
systems may remain authoritative for their own data with explicit mappings.
Any future Lakehouse/Delta or Power BI projection is a derived analytical
consumer, not a competing authoritative edit/history store. No replication or
reporting integration is selected or guaranteed here.

### Required history and consistency properties

These are acceptance requirements, **not claims of current platform support**:

1. **Stable identity and revisions:** identify every managed definition,
   mapping, business entity, relationship and evidence record independently of
   display names. Persist ordered revisions and enough prior content to
   reconstruct an authorized historical state. Separate schema versions,
   catalog versions, content revisions, assignment revisions and dataset/evidence
   versions; do not silently reset or reuse identifiers/revision sequences.
2. **Lineage:** bind changes and evidence to source-qualified keys, source
   snapshot/as-of/effective times, ingestion/transformation or calculation
   versions and the semantic release used. Preserve recorded-at time separately
   from business validity so late arrivals and corrections remain explainable.
3. **Releases and pins:** preserve released catalog content and its verification
   reference without overwrite. Persist exact use-case catalog/version pins and
   assignment history, including unassignment revisions. Resolve current
   assignment and publication status consistently; retirement, revocation,
   stale revisions and missing pins fail closed, never “latest” or fallback.
   Historical inspection must not grant active execution or bypass current access.
4. **Atomic change and audit:** commit each managed change, its revision and
   audit record together or roll them all back. Apply expected-revision
   concurrency checks. Record authenticated actor, action, UTC time, reason,
   request/change correlation, affected identities and prior/new revision
   references with reconstructable change content. Define consistency
   boundaries for related entity/relationship/evidence updates and release/pin
   operations; do not assume cross-system transactions.
5. **Correction, deletion and retention:** corrections normally create linked
   superseding revisions, not rewritten history. Define retirement, logical
   deletion/tombstones, exceptional physical deletion/redaction, retention,
   legal holds, backup expiry and recovery with accountable approval and
   residual audit evidence. Do not promise either indefinite retention or
   unrestricted deletion. Policy must cover derived copies and exports.
6. **History integrity:** restrict ordinary mutation of history and releases,
   separate administrative privileges, and verify recovery/integrity. SQL
   persistence alone does **not** make history immutable or tamper-proof.
   Required threat model and tamper evidence/protection, including privileged
   administrator actions, must be designed and qualified. This ADR assumes no
   temporal-table, ledger, CDC, immutable storage or retention feature support.

### Security and operational boundaries

All hosted Fabric reads, including SQL catalog/history and business evidence
reads, retain authenticated per-user certificate-backed OBO and current
metadata/data scope checks. No managed-identity or service-principal SQL
fallback is allowed. Preserve explicit Government authority/audiences
(`login.microsoftonline.us`, `https://ai.azure.us/.default`) and approved
Government SQL configuration; the existing
`*.high-datawarehouse.fabric.microsoft.us` path is not proof of the new database
endpoint or token flow. Qualify the exact Fabric SQL Government endpoint and
delegated path before use; never substitute commercial defaults.

Write identity, least privilege and authenticated approval enforcement remain
design work; local mock actors confer no authority. Keep endpoint/policy
configuration server-controlled, credentials outside documents/requests/logs,
and validate catalog content against the existing JSON Schema plus relational
and business constraints. Future HTTP envelopes, status/error contracts and
same-origin/CORS policy require a separately scoped design; do not expose the
local API or accept arbitrary SQL/connection settings. Diagnostic logging must
be redacted and separate from authoritative audit; use safe correlation IDs,
bounded errors and fail closed on storage/audit failure without silent fallback.

### Migration boundary and verification

The user decision authorizes this target and documentation only. It authorizes
no provisioning, sign-in, credentials, consent/grants, live inference, data
movement, publication, destructive cutover or infrastructure/runtime changes.
Existing isolated SQLite and hosted synthetic Lakehouse/Gold behavior remain
unchanged until separately approved migration scopes.

A future migration plan must inventory authoritative inputs and available
history, preserve stable IDs/mappings, releases, revisions, pins, evidence
lineage and authorization boundaries, and explicitly report missing history
rather than inventing it. Reconcile record counts, keys, relationship integrity,
canonical release hashes, event/revision ordering and representative as-of
queries/known answers. Verify allow/deny and retirement behavior, transactional
conflicts, backup/restore and rollback before separately approved cutover.
Define the consistency/freeze or catch-up strategy; do not silently dual-write
or delete old stores. Mock approvals/history must retain their mock provenance,
not become authenticated approvals through import.

The Checkpoint A SQLite exporter remains an optional **local-only** tool for an
already existing synthetic published pin. It neither migrates nor targets SQL.
Do not create persistent SQLite storage, seed/publish/assign a pin, or require a
local export as a prerequisite to Fabric SQL design. If prerequisites are absent,
leave that local preparation pending; human acceptance and live gates stay open.

## Consequences

The target and its breadth are settled; the physical schema and history
mechanisms are not. Relational consistency offers a suitable design direction,
at the cost of schema evolution, history storage, indexing, recovery and
operational ownership work.

**Next design scope:** define Fabric SQL components/data flow and the logical
and physical schema for both management and business records; revision/as-of,
release/pin and transactional audit contracts; correction/deletion/retention
and integrity controls; Government endpoint/OBO and write authorization;
REST/Pydantic-style envelopes and errors reconciled with existing catalog/API
contracts; and a bounded migration, verification, rollback and operational
acceptance plan. Decide tables versus document payloads, history representation,
transaction/isolation boundaries, evidence payload/reference handling and
backup/recovery objectives there, not by implication in this ADR.

Planner must independently review this ADR and reconcile subsequent plan/roadmap
priorities with the SQL design scope. This authoring task changes neither those
documents nor their human-approval gates and includes no implementation.

**HANDOFF:** Planner for independent review and next-scope planning; no self-review
or implementation/live authorization is claimed.
