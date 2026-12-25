# ADR: Governed source-metadata import into `ontology_i2`

**Date:** 2026-12-21
**Status:** Proposed; independent Planner review required. Offline implementation
within this task's scope is authorized; live operations are not.

## Context

The approved checklist in [the plan](../plan.md) calls for source-derived
metadata, not business-row population. This decision narrows that plan for
this task: **no UI/API work and no Demo-table drop**. The separate
[`ontology-i2-gold-offline-import.md`](ontology-i2-gold-offline-import.md)
describes a different, sinkless Gold-row candidate and is neither edited nor
the importer chosen here. API §18 and architecture §13 are proposed surfaces,
not deployed capabilities.

`source_catalog.py` captures metadata and constructs projections, but its
store is injected and unwired, its import writer refuses, it does not generate
ontology properties, and its FK resolver currently requires a target primary
key. Its current capture format does not establish a complete unique-key
inventory. Do not equate any of these with a real importer. The I2 repository
is a disabled synthetic six-record implementation. The authored I2
`CatalogRevision` permits only published/retired state and `ChangeSet` only
`mock-import`; they cannot honestly store this authenticated draft import.
`sql_migrations.py` is an artifact check, not a migration runner. AF2's
provider has no ontology write action and its policy explicitly disables
ontology operations. Neither a mock fence nor successful SQL access fills
these gaps.

The current request refers to seven user-supplied target counts, but their
table/count pairs are not present in the supplied task or the reviewed current
checklist. Do not substitute historical shell counts, guesses, or zeros. They
are **expected preflight observations**, not verified current facts. Obtain the
exact seven qualified table names and integer counts from the user in a
controlled manifest; absence, ambiguity, unreadability, discrepancy or failure
to reconcile blocks every target write.

## Options

1. Offline capture/candidate only: safe but fails the required persistence.
2. Reuse mock-import/published I2 paths or protected capture tables as writable
   catalog storage: misstates origin and state, risks protected history, and
   bypasses the closed capabilities and independent authority.
3. Add a narrowly versioned metadata-catalog writer and durable draft
   revision, with an explicit future live gate: selected. It requires a
   separately reviewed additive physical format and governed writer, but
   preserves existing formats and makes a real import possible when qualified.

## Decision

### Closed inputs and validation

The entire import is metadata only. The SalesLT scope is exactly
`SalesLT.Address`, `SalesLT.Customer`, `SalesLT.CustomerAddress`,
`SalesLT.Product`, `SalesLT.ProductCategory`, `SalesLT.ProductDescription`,
`SalesLT.ProductModelProductDescription`, `SalesLT.SalesOrderDetail`, and
`SalesLT.SalesOrderHeader`. Gold is exactly `qm_gold_exposure_evidence`,
`qm_gold_program_exposure`, `qm_gold_obsolescence_evidence`,
`qm_gold_supplier_risk_evidence`, and `qm_gold_material_readiness_evidence`.
The only Silver candidates are `qm_silver_supplier`, `qm_silver_part`,
`qm_silver_program`, `qm_silver_bom`, `qm_silver_purchase_order`,
`qm_silver_part_lifecycle`, `qm_silver_inventory_balance`,
`qm_silver_schedule_buffer`, `qm_silver_program_demand`,
`qm_silver_inventory_allocation`, and `qm_silver_po_allocation`. Admit a
Silver object only with independently verified **direct persisted-table input**
lineage to a named Gold object; retain unresolved candidates as gaps, not
catalog objects or edges. Architecture §13.1's notebook matrix is a starting
reference, not proof of current source identity, actual deployment or mapping.

Exclude `PasswordHash` and `PasswordSalt` case-insensitively before capture
and projection; reject any residual reference. Exclude unreplicated
`SalesLT.ProductModel`, other mirror objects, system objects, utility objects,
Bronze, business rows, samples, values and source row counts. No cross-source
edges, generated business instances, inferred joins or lineage. A declared
same-source FK is source metadata, not an automatically generated ontology
relationship. A lineage link is provenance, not a business relationship.

Inputs are bounded immutable captures and an explicitly supplied, independently
verified mapping/lineage manifest, bound to exact source identities and source
schema/notebook versions. For every admitted object require verified existence,
complete allowed columns and facets needed by mappings, independently checked
PK, unique and FK declaration-set completeness including ordered columns,
constraint identity/state and verified absence where empty. Preserve supplied
PK/unique/FK metadata exactly; never infer or manufacture it. Verify every FK
endpoint against an admitted same-source object and the exact declared
referenced PK **or unique key**, including full ordered column correspondence;
reject orphan, incomplete, duplicate, contradictory or excluded endpoints.
Unresolved Silver may be excluded; a missing required SalesLT/Gold object,
required mapping, key fact, lineage proof or referenced endpoint rejects the
whole import, not a partial success.

The manifest supplies every entity/property/relationship definition, key,
grain, binding, semantic and source-column mapping actually projected, with
independent evidence for each; it must also supply the exact catalog identity,
governance and source fields required by `ontology/contracts/catalog.schema.json`
1.0.0. Do not guess snapshot/version fields to satisfy that schema. If these
cannot truthfully be supplied, block the import. Validate strict schema and
`contracts/validate.py` reference/key/same-source rules after projection.
Captures/lineage are separate provenance, not extra fields injected into the
strict catalog document. Add a new versioned capture contract supporting unique
keys and update the FK validation to handle declared unique keys; retain old
capture readers/bytes unchanged. A schema-valid catalog alone does not verify
physical sources, semantics or authority.

### Concrete persistence path

Implement a default-off metadata importer as a distinct, bounded I2 operation,
not an alternate SQLite store or `apply_group` invocation:

1. An explicitly configured source-metadata reader obtains only allowlisted
   catalog/schema declarations, using fixed, parameterized metadata queries
   and pinned source identities. Alternatively it consumes immutable captures
   produced by that same separately approved reader. Validate full capture
   bytes, independent source and mapping evidence, completeness, closed scope,
   lineage, and strict catalog document before opening a target write. Preserve
   `SourceCatalogArtifact` bytes and `SourceCatalogImportReceipt` rows exactly:
   reference their identity/digest where available; do not update, delete,
   reserialize, overwrite or assume their physical schemas. No protected table
   is used as the new writer's sink.
2. A separately authored, versioned **additive** target migration defines
   `ontology_i2.MetadataCatalogHead`, `MetadataCatalogRevision`, and
   `MetadataCatalogChange`. It must be reviewed against the actual target
   inventory before execution; it never replaces old I2 readers, alters their
   formats, touches protected objects or drops any table. This is a proposed
   new format, not a claim that these tables exist. The head has a catalog
   version UUID, store generation and positive head revision. Each revision has
   that UUID/revision composite key, draft catalog canonical bytes and digest,
   separate bounded canonical provenance bytes and digest, and its change ID.
   The provenance contains source-qualified admitted objects, supplied key/FK
   facts, verified lineage, capture/manifest digests and explicit unresolved
   Silver gaps, never business rows. Change has unique request UUID, generation,
   expected/new revisions, actor reference, operation hash, prior/change audit
   hash, timestamp, outcome and receipt bytes/hash. Enforce unique keys,
   references and immutability through the reviewed schema and transaction-owned
   routine; constrain all serialized bytes and retain exact format/reader
   fingerprints. The head's first creation must be atomic with revision 1;
   subsequent writes compare-and-swap the exact generation and head. A supplied
   explicit target catalog/version is required; no implicit latest or bootstrap.
3. A separately qualified governed writer owns the target transaction: lock
   the generation/head and relevant preflight inventory, recheck admission,
   expected seven counts, protected artifact invariants and all drift guards;
   allocate the revision, insert revision and audit/receipt, update head with
   CAS, read back and reconcile exact document/provenance hashes and references,
   then commit once. New and existing target objects and exact prior heads
   must match the independently approved target manifest. Do not rely on
   unenforced Fabric SQL constraints, isolation or locking: demonstrate their
   actual behavior and enforce uniqueness, serialization and atomicity in the
   routine; if unavailable, block live writes. Concurrent writers, changes
   between preflight and commit, overflow, audit failure or any mismatch abort
   the whole transaction. Restrict direct DML around the routine.
4. Before target commit, an independent durable authority must record the
   reconstructable exact intent and fence visibility under ADR 0006. Confirm
   the committed SQL outcome in that authority before returning success and
   recheck current admission. A confirmed rollback requires a witnessed abort;
   lost commit/acknowledgement or uncertain cleanup remains **unknown and
   fenced**, not a retry or success. Same request ID plus identical full intent
   can be resolved by admitted same-generation receipt inspection; a changed
   intent is conflict. Never silently retry with a new ID, rebase or overwrite.
   No distributed transaction between source, target and authority is claimed.
5. A target reader reloads the exact committed head/revision and verifies
   document, provenance and receipt hashes under current authorization and
   authority; it returns metadata only. This is a real SQL persistence/reload
   path, not an offline artifact. Nothing publishes, assigns, executes or
   exposes it through UI/API in this task.

The current AF2 administrative actions do not implement step 4 for ontology
imports. A separately reviewed, explicitly authorized authority extension,
qualified transaction-owning routine and additive migration are prerequisites,
not permissions implied by this ADR. Preserve existing journal history, root,
policy, format and independent non-rollback witness. Do not switch on an
unsupported operation via configuration.

### Exact live gates and recovery evidence

**Current disposition: NO-GO for all live source and target action.** Offline
implementation authorization does not authorize metadata reads, SQL,
provisioning, deployment or testing here. Before even a separately approved
live read, a scoped action permit must bind named human/operator, purpose,
exact resource identities, query inventory, time window, permissions, limits
and evidence custodian; missing outputs are not grounds for exploratory access.
The source and target gates are separate; an approved read may produce evidence
needed for a later write gate but does not approve that write.

* **Source identity and evidence:** independently pinned Government tenant,
  workspace and exact mirror/Lakehouse resource IDs, endpoint/database and
  schema/object identities, expected source principal and token audience;
  owners' approved metadata-only query list, object allowlist, capture method,
  classifications and column exclusion. Independently reconcile current object
  existence, complete ordered PK/unique/FK definitions, mapped columns/facets,
  and the exact deployed notebook versions/direct lineage against the supplied
  evidence and reviewed mapping manifest. No source business data permissions
  or value queries are required or authorized.
* **Target identity and preflight:** pinned Government tenant, workspace,
  physical SQL host/database and `ontology_i2` schema, catalog/version UUID,
  generation, physical/format/reader versions and exact migration/routine
  digests. Independently inventory relevant objects, DDL, constraints,
  triggers, dependencies, grants, existing head/revisions/audit and protected
  artifacts. Supply and compare the seven exact expected table/count pairs
  with consistent, permission-complete observations and reconcile identity,
  counts, keys, heads, hashes and protected bytes/rows against the approved
  baseline. Counts alone never establish completeness or integrity. A mismatch,
  inaccessible table, indeterminate snapshot, missing baseline or drift blocks
  **all target writes**, including DDL, seeds and audit writes.
* **Authority and permissions:** separately approved exact operation, actor
  tenant/object ID, certificate-backed human OBO identity and audiences for
  each Fabric SQL read/write, current policy and scoped grants; no service
  identity, SQL-owner shortcut, fixture or local-actor fallback. Provide the
  independently retained authority root/genesis, exact current policy,
  journal/witness/immutable ledger/head identities and custody, complete
  frontier with no unresolved intent, qualified non-rollback guarantees,
  separated approver/operator/recovery roles, and an approved import action
  and intent format. SQL permissions or AF2 genesis alone do not grant it.
* **Transactions and recovery:** independently demonstrated target-specific
  routine permissions, isolation/locking, concurrent CAS, atomic revision,
  receipt and audit rollback/commit, serialization and readback behavior;
  bounded timeouts and unknown-outcome fencing. Obtain recovery owner approval
  for exact before-state DDL/data/constraints/triggers, protected artifact
  byte/row inventory and integrity checks, independently retained authority
  journal/frontier and a demonstrated recovery preserving subsequent managed
  writes and fencing. No whole-database rollback over later writes, automatic
  unfencing, deletion or Demo cleanup is permitted.

The necessary current identities, complete source/mapping evidence, seven
count pairs, permissions, qualified authority/import action, transaction
proof and recovery evidence are absent from current tracked/documented
evidence. Historical reports and notebook declarations do not close these
gates. A separate exact-action approval is required for each live phase.

### Security and acceptance

Use protected explicit configuration and Government endpoints; never accept
request-selected hosts, credentials, SQL, identities, grants or allowlist
expansion. Validate bounded strict inputs, reject duplicate JSON keys, use
static SQL identifiers and parameterized values. No HTTP/CORS change is
introduced; any later API requires its own approved authentication and exact
origin policy. Logs and errors contain only safe IDs, fixed codes, bounded
counts and latency, never row values, tokens, credentials, connection strings
or raw exceptions.

Independent acceptance of the future implementation must demonstrate actual
durable metadata revision creation **and reload** through the importer and
target writer, not merely compilation, fixtures, capture validation or a
sinkless return. Before live qualification, independently exercised isolated
transaction collaborators may establish the implementation contract only;
they are not evidence of physical SQL behavior. Cover exact scope, exclusions,
supplied composite PK/unique/FK checks including unique-key targets, verified
direct lineage, unresolved Silver exclusion, missing mapping/identity failure,
catalog validation, protected-byte preservation, all seven preflight
count/missing-read failures, concurrent revision conflicts, atomic audit and
receipt rollback, authority prepare/acknowledgement failure, ambiguous commit,
same-ID receipt resolution and restart/reload. All tests require their own
authorization and independent author/executor; none were run here.

## Consequences

This decision supplies a concrete source-to-durable-draft path but does not
claim the source, target, writer, schema, authority extension or deployment
already exists or is qualified. Additive migration and authority engineering
are material prerequisites; if they cannot be independently approved and
qualified, the result stays blocked rather than weakening the fence. No UI,
business-row import, publication, source mutation, Demo-table drop or cleanup
is authorized. The plan's broader cleanup option is explicitly out of scope
here.

**HANDOFF:** Planner: independently review scope and feasibility of this
Architect-authored decision. Obtain the seven exact expected target count pairs
and missing evidence; do not treat this proposal as a live-operation permit.
