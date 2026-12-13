# ADR 0003: Explicit revisions, committed checkpoints and atomic audit

**Date:** 2026-12-13
**Status:** Proposed; Planner APPROVED the preceding corrected design/ADRs.
Amended for Backend's remaining release-source date/version finding; same
Backend reviewer recheck pending. No approval of this amendment is claimed.

## Context

SQLite retains releases and lifecycle events, not complete overwritten draft
bodies or business histories. Persistent SQL history must distinguish when
facts were effective from when they were recorded and preserve exact pins.
Native temporal/ledger/CDC support is not established or required.

## Options

1. Native temporal/ledger/CDC history: potentially useful later, but unqualified
   and insufficient alone for semantic pins, corrections and source lineage.
2. Event deltas only: compact but requires replay and preserves no independently
   readable full state if event coverage is incomplete.
3. Append-only full revisions/effective timelines with explicit commit ordering:
   more storage and write serialization, but deterministic reconstruction.

## Decision

Propose option 3, with
[history and transaction semantics](../architecture/fabric-sql-ontology-design.md#4-revision-and-historical-consistency-semantics).
Every future catalog mutation, including lifecycle transition, increments its
revision; preserve the different legacy semantics through explicit mappings.
Record revisions store full non-overlapping effective timelines; corrections
append linked revisions. Sealed datasets pin exact member revisions/segments.

A transactionally updated singleton clock serializes managed writers and
defines committed cross-record checkpoints. Expected revisions, revisions,
heads, projections, release/pin changes, mutation receipt and audit commit
together under qualified SERIALIZABLE locking. No partial aggregate commits,
dirty reads, automatic retries or cross-system atomicity claim.

Release bytes and full canonical-document hash domains are immutable to
ordinary roles; retirement does not rewrite releases. Exact current assignment,
publication, hash, source snapshot and current admission are rechecked before
execution/delivery. Store-generation tokens invalidate pre-restore contexts.

Every mutation, including create/copy/first assignment/unassign and maintenance,
requires expected_store_generation checked under the clock lock before effects
or receipt interpretation. Request hashes bind authenticated actor, generation,
operation, expected revisions and exact input/target hashes. Receipt lookup
also checks expected generation; restored receipts cannot deduplicate a current
request. Only explicitly permitted empty-store bootstrap and fenced
generation-bound import/recovery procedures have the narrowly specified
administrative bootstrap/rotation path; no ordinary bypass flag exists.

Persist independent ExecutionBinding/BindingRevision history for each use-case/
source, bound to the exact assignment revision/release and Dataset/SourceSnapshot
UIDs and both manifest hashes. Same dates/labels never select a dataset.
Correction creates a new sealed manifest and explicit publisher rebind;
rebind/unbind/away-and-back changes invalidate old contexts even if the catalog
release is unchanged. Current resolution and final delivery check the full
binding and current authority fence, not just token contents.

Exact UIDs/manifests supplement, never override, the immutable released source
declarations. Resolve CatalogSource through ReleaseSource at the exact
Release.version_uid/published_revision. At Dataset sealing/activation, every
bind/rebind, execution resolution **and final delivery**, require
`SourceSnapshot.as_of_date = CatalogSource.snapshot_date`,
`Dataset.dataset_version = CatalogSource.dataset_version`, and
`Dataset.calculation_version = CatalogSource.calculation_version`, along with
the source/release/snapshot identity and manifest equality checks. Validate
released projections against canonical release bytes. Cross-table semantic
equalities require explicit trusted validation, not only the exact-binding FKs.
Seal/binding violations roll back the mutation; execution/delivery violations
fail closed without tokens/results, fallback or automatic rebind.

Same-declaration corrections may produce new snapshot/dataset manifests and
explicit binding revisions without changing the catalog release. Changing any
declared snapshot date, dataset version or calculation version instead requires
a new validated/reviewed/published release, explicit use-case assignment
revision and matching binding; rebind alone cannot change release semantics.
Import/recovery must enforce the same rule or leave the selection unavailable.

Sealed datasets select one revision per stable identity and nonoverlapping
member segments. Validate exact applicable endpoint/evidence closure before
seal, rejecting zero/multiple states instead of consulting current heads.
Authority mutations also follow §10.4's independent durable prepare/commit
journal and store-wide visibility fence. SQL audit remains atomic; ambiguous
external acknowledgement prevents success/token issuance until reconciled,
without claiming a distributed transaction.

## Consequences

Simple correctness baseline costs storage and a write-clock bottleneck.
Workload/lock/isolation behavior needs qualified integration; performance
changes cannot weaken checkpoint ordering silently. Hash chains do not defeat a
privileged administrator without independently controlled custody. Lawful
redaction/retention may make payload history unavailable and requires explicit
stubs, disclosure restrictions and policy approval; indefinite replay is not
promised. No SQL history feature or recovery objective is claimed approved.

**HANDOFF:** Same Backend reviewer for independent recheck of this amendment;
Planner's reported preceding approval is preserved, not extended by the author.
Governance/security and records owners for history integrity/
disposition decisions. No self-review or execution.
