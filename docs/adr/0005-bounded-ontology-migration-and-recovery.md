# ADR 0005: Manifested baseline migration and explicit recovery gates

**Date:** 2026-12-13
**Status:** Proposed, amended after supplied independent review; same Planner
and Backend Dev re-review pending. Planner's prior proposal approval is recorded;
Backend requested changes. Migration/cutover not authorized.

## Context

Inputs may include catalog files, optional existing operator SQLite, synthetic
fixtures and authorized Delta datasets with incomplete historical coverage.
No operator SQLite store or persistent pin is established by this task.
Current hosted Gold and local mock workflow must remain unchanged.

## Options

1. Automatic dual-write/catch-up: reduces freeze time but introduces unqualified
   cross-store consistency, replay and identity problems.
2. Rebuild only current rows and treat imported approvals as real: simple but
   destroys provenance/history distinctions and fabricates authority.
3. Manifested baseline with explicit gaps, bounded staging/reconciliation and
   approved write freeze: operational pause, but clear ownership and cutover.

## Decision

Propose option 3, as specified in
[the migration design](../architecture/fabric-sql-ontology-design.md#10-bounded-migration-and-operational-acceptance-s5).
Inventory actual approved inputs, preserve source-qualified IDs, revisions,
event order, hashes, releases/pins and mock labels through explicit namespaces/
mappings. Report missing overwritten bodies and unavailable source history;
never invent events or backdate SQL recorded checkpoints. No absent SQLite
creation, A1/A2 exporter or new mock publication is a prerequisite.

Stage immutable manifests, reconcile full consistency groups, freeze in-scope
writes, verify final source manifests and explicitly activate one authority.
No silent dual-write or request-time fallback. Hosted migration stays separately
scoped. Current sources remain intact/read-only under an approved records policy.

Restore into quarantine, reconcile independent hashes and reapply current
admission/disclosure restrictions/holds **and complete authority state** before
reopening with a new generation. The independent durable journal includes
publication/retirement, assignment/reassignment/unassignment, exact source
binding/rebinding/unbinding, dataset seal/withdrawal, source/policy revocation,
disposition and generation/schema activation. Exact manifests that cannot be
restored leave selections disabled, never rebound to an older available target.

The design's §10.4 requires durable external prepare before SQL commit and
verified commit acknowledgement before success or authority visibility, without
claiming a distributed transaction. Unresolved intents or journal outage fence
current reads/plans/token issuance. Restore reconciles gap-free outcomes through
an independently trusted reopening watermark/current policy, not only the
backup's local frontier. Missing tail or unresolved outcomes block reopening.
Fresh tokens must also be denied for resurrected retired/unassigned/withdrawn
targets; rejecting old-generation tokens alone is insufficient.

Ordinary mutations/receipts require exact expected generation under the clock
lock. Privileged import/recovery batches name the destination generation,
manifest and permit; rotation happens only while the application is fenced.
Imported source generations/receipts remain provenance, not current authority.
Retained validator/format registry and migration manifests accompany backups;
failed upgrades and post-write downgrades follow the explicit no-history-loss
protocol, not an automatic return to an incompatible old writer.

Rollback after target writes must preserve/reconcile those writes; never route
silently to stale legacy data. If no old persistent authority exists, disable
the capability rather than manufacture one.

## Consequences

Requires named operators and independent reconciliation/security/restore
evidence. Source freezes, legacy approval treatment, retention, backup medium,
numeric RPO/RTO and rollback windows remain human-owned open decisions. SQL
availability is confirmed; native backup/CDC/temporal mechanisms and production
readiness are not assumed. No data move, destructive operation or live
integration follows from this ADR.

**HANDOFF:** Same Planner and Backend Dev for independent re-review of this
amendment; data/operations/security/records owners for acceptance and recovery
policy. No self-review or execution.
