# ADR: Minimal offline Gold-only source-derived import candidate

**Date:** 2026-12-20
**Status:** Proposed for independent review; no implementation or operational
authorization
**Scope:** A versioned, offline contract for generating and validating a
source-derived Gold candidate. It is not a deployed behavior, target-state
validation, migration, or authorization to implement or operate on a live
system.

## Context

The active [`docs/plan.md`](../plan.md) proposes a substantially broader
checkpoint: source-derived business instances and relationships, Silver and
Gold investigation, Explore/Warehouse admission, persistence and history work,
management UI/API, SQL schema work, and later cleanup and target acceptance.
The plan itself says implementation and live operations require further gates.
The narrower authorized stage addressed here is **offline candidate
generation and validation from the configured, notebook-admitted Gold source
only**. This ADR does not amend the plan or authorize its other workstreams.

Repository sources establish that Fabric notebook outputs are synthetic and
versioned, and that Gold rows have different declared grains. For example,
[`fabric/notebooks/README.md`](../../fabric/notebooks/README.md) describes Gold
exposure evidence at BOM-relationship grain and program-exposure summaries at
supplier/program grain; the notebooks also define other evidence tables and
source-name lineage. Those contracts do not establish that each Gold row is a
business entity or relationship instance. Existing I2 artifacts are not a
Gold importer: `ontology/sql_contract.py` restricts I2 to a synthetic
direct-dependency group, while
`ontology/README.md` documents the SQL repository and authored physical format
as disabled/unwired and not live-qualified. Catalog Schema 1.0.0 and I2's
physical format are not changed by this decision.

### Supplied verified source evidence

The following is the complete evidence basis supplied for this decision. These
are scoped source observations, not results newly obtained by this ADR author:

| Evidence | Permitted interpretation |
|---|---|
| 27 configured Gold notebook-admitted tables; 194 rows at fixed `2026-12-01`; every row `IsSynthetic=true` | One bounded synthetic Gold source capture is proposed as the input. The counts do not represent target records. |
| All declared version tuples match; notebook keys are complete and unique | The corresponding declared source-version and key checks passed for this capture. Preserve the declared tuples and key definitions; do not infer new keys. |
| 30 declared endpoint/identity checks: 233 matches, 0 unmatched | Source-side declared checks only. They are not permission to create ontology edges or infer additional relationships. |
| Gold source-name lineage 42/42; planning source-row lineage 26/26 | Preserve the supplied direct lineage and its scope. The planning lineage result does not enable Explore/Warehouse import. |
| JSON-member lineage, allocation capacity, and summary metric reconciliation are absent | Do not decompose JSON members, assert capacity, or claim summary/detail reconciliation. |

These counts are **not proof of missing target live row state**, nor evidence
that any target rows do or do not exist. No target-state validation is in
scope.

## Options

1. **Proceed with the active plan's broad population and management scope.**
   This might eventually support complete ontology management, but requires
   unresolved Warehouse admission, semantic mapping, persistence, authenticated
   UI/API, and separately approved operations. It exceeds the present authority.
2. **Reuse I2's SQL direct-dependency importer or expand it into a generic
   importer.** I2 is a disabled synthetic contract for a fixed six-record group,
   not a verified mapping of the 27 Gold tables. Reuse would conflate its mock
   provenance and semantics with Gold, and SQL reads/writes are expressly
   excluded.
3. **Build business entities and relationship instances by joining Gold rows
   or interpreting embedded JSON.** This risks mistaking evidence grain for
   business grain and inventing mappings/relations; required lineage and
   reconciliation evidence is absent.
4. **Generate an offline, versioned, row-preserving Gold evidence candidate.**
   This permits deterministic source-only validation while preserving the
   original Gold grain and provenance. It intentionally does not create
   business entities or relationships or establish target readiness.

## Decision

Choose option 4. Define the following **candidate contract**, separate from
Catalog Schema 1.0.0, I1's proposed operational schema, and I2's
`i2-direct-dependency-1` physical format:

- **Contract identifier:** `quartermaster-gold-offline-candidate/1.0.0`.
  The contract version, per-table notebook/schema fingerprints, exact admitted
  table manifest, key-column declarations, projection allowlist, source
  version tuples, and canonicalizer version are mandatory inputs and are bound
  into the candidate digest. A change to source membership, keys, field
  projection, grain, version rules, provenance, or canonical encoding requires
  a new contract version. There is no implicit “latest” mapping.
- **Inputs:** caller-supplied, bounded, immutable source-capture bytes plus the
  versioned mapping/validation manifest. The input must describe exactly the
  27 admitted Gold objects and 194 rows in the supplied fixed capture, dated
  `2026-12-01`, with `IsSynthetic=true`. Each object must match its exact
  notebook-derived schema and allowlisted identity; no wildcard object names,
  discovery, environment lookup, path fetching, or connector is accepted.
  The source-key fields and their order must come from the corresponding
  notebook contract. Missing, null, duplicate, or malformed key parts fail
  closed. No mapping may be introduced merely to make an input pass.
- **Version and lineage validation:** preserve each row's exact notebook-
  declared version tuple and require it to match the supplied, pinned
  declaration; enforce cross-object version equality only where the notebook
  contract declares that equality. Preserve `AsOfDate`, `IsSynthetic`, source
  object name, source key, source-row digest, and direct source-column
  provenance. A projected value must map to an explicitly allowlisted source
  column. Do not trim, coerce, recalculate, or rename a source value without a
  separately versioned and evidenced transform. Embedded JSON, if present, is
  retained only as an opaque source field; its members are not interpreted or
  assigned lineage.
- **Output grain and meaning:** emit at most one candidate evidence record per
  admitted source row, retaining that row's source table and declared grain.
  The record kind is `source-row-evidence`; its properties are direct,
  allowlisted source-column projections with field-level source provenance.
  The candidate does not assert that a row is an entity, relationship,
  allocation, or business fact at another grain. No joins, edges, aggregation,
  or generated business identifiers are permitted. Endpoint/identity check
  matches remain check evidence, not generated relationships.
- **Determinism and idempotency:** use a strict, versioned typed canonical
  encoding: object fields are in the pinned notebook-schema order; duplicate
  JSON keys, floats, implicit type coercion, unsupported nested values, and
  malformed date encodings are rejected; strings are preserved exactly, and
  booleans remain distinct from integers. Domain-separated SHA-256 digests
  bind the complete source bundle, mapping manifest, source-qualified row
  identity, projected candidate content, and result envelope. Candidate
  identity is derived from contract version, source object identity, complete
  typed source key, and the fixed source snapshot. When an identity is seen
  again, compare its full canonical identity and content bytes: identical
  content is an idempotent no-op; different content is a hard conflict, never
  an overwrite or silent correction. Duplicate source keys within a capture
  are always invalid. A changed snapshot or source version is not history
  repair: it requires a separately versioned input and must remain a distinct,
  honestly dated observation.
- **Atomic candidate/audit result:** validate and stage the entire bounded
  candidate set before producing one immutable result envelope. The envelope
  contains either all candidate records plus their manifest and a deterministic
  audit summary, or no candidate records plus a rejected/blocked audit
  summary. Partial candidate success is forbidden. The audit summary binds the
  input, mapping and candidate digests, contract version, fixed outcome code,
  and counts; its identifier is deterministic, not clock-generated. This is
  atomicity of the **offline returned value only**: it is not a durable audit
  log, storage transaction, or tamper-proof record. No file/database sink is
  provided by this contract.
- **Bounds and safe failure:** accept no more than the pinned 27 objects/194
  rows; reject extra rows, columns, versions, or objects. Use fixed failure
  codes and bounded counts/digests only. Never truncate and report success.
  Do not include raw rows, projected values, exception text, credentials, or
  connection details in diagnostics or logs. A data-bearing candidate artifact
  is local offline output and is not to be presented through a UI/API or
  disclosed as raw source rows.
- **Result label:** successful validation means only
  `OFFLINE_CANDIDATE_VALIDATED`. It must explicitly report
  `target_state_checked=false`, `sql_accessed=false`, and
  `production_ready=false`. It is not an import receipt, target reconciliation,
  or permission to persist, publish, deploy, or serve these records.

The exact per-table allowlist and column/key projection must be mechanically
derived from the checked-in notebook schemas and declarations before any
implementation. If a column's direct mapping or key is not established there,
that column is omitted and the relevant candidate is blocked; do not invent a
replacement mapping. The 30 declared endpoint/identity checks (233 matched,
zero unmatched) and lineage counts above are recorded as source-evidence
references. They do not prove target completeness and do not authorize a new
join or a target comparison.

### Explicit exclusions and unresolved evidence

This decision excludes:

- Any Explore/Warehouse coverage. The Explore/Warehouse profile is disabled
  or unset for this stage; it is not selected as an input and no coverage claim
  is made.
- UI or API changes, CORS or hosted composition, authentication integration,
  SQL reads or writes, target inspection, schema migration, grants, deletes,
  deployment, or live-system operation.
- Raw-row disclosure; business-entity or relationship construction; inferred
  joins; JSON-member interpretation; allocation-capacity claims; or summary
  metric reconciliation.
- Any assertion that the target is empty, populated, reconciled, ready, or
  production-qualified. The evidence above is scoped to the supplied source
  capture, not the target's live row state.

History is limited to the exact source snapshot and its declared as-of date.
There is no inferred effective interval, prior state, correction timeline, or
absence claim. Missing prior history remains unknown. Warehouse identity,
admission, grain, lineage, and mapping remain unresolved. JSON-member lineage,
allocation capacity, and summary metric reconciliation also remain unresolved;
those gaps cannot be closed by passing the offline candidate checks.

## Consequences

The authorized stage becomes implementable and independently testable without
requiring SQL, target access, or a new runtime/API. It yields only a deterministic
candidate and an offline validation/audit envelope; the data-bearing candidate
is not an application-facing response. The stage cannot satisfy the broad
population, management UI/API, SQL persistence, target validation, or cleanup
deliverables in `docs/plan.md`. Those remain separate proposals and require
their own authorization and evidence.

Acceptance of a future implementation must demonstrate: exact 27-object and
194-row input closure; fixed date and synthetic-only enforcement; exact
notebook key completeness/uniqueness and declared version matching; direct
allowlisted field provenance; stable identical-input digests and idempotent
replay; hard conflict on changed content under the same identity; no partial
candidate on any validation/audit-envelope failure; safe diagnostics without
row values; and the explicit false target/SQL/readiness flags. These checks
establish only offline contract behavior, not source-system access, target
state, semantic correctness beyond the declared source mapping, or production
readiness.

**HANDOFF:** Planner: independently review this Architect-authored ADR; do not
treat authorship or offline candidate validation as approval to implement or
operate. The broader plan remains unedited. Only a separate, explicit
authorization can expand scope beyond this Gold-only offline candidate stage.
