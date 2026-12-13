# ADR 0002: Relational integrity with authoritative ontology JSON

**Date:** 2026-12-13
**Status:** Proposed, amended after supplied independent review; same Planner
and Backend Dev re-review pending. Planner's prior proposal approval is recorded;
Backend requested changes. No approval of this amendment is claimed.

## Context

ADR 0001 selects Fabric SQL for ontology management and managed business records.
Existing catalog JSON Schema 1.0.0 describes definitions/mappings, not business
rows or permission grants. Full composite source-qualified identity and
relationships must survive semantic-version changes without a table per domain.

## Options

1. JSON-only documents: preserve contracts but leave relational identity,
   endpoint integrity and bounded evidence queries insufficiently constrained.
2. Fully normalized properties/domain tables only: stronger static typing, but
   duplicates catalog authority and makes every new domain a physical redesign.
3. Relational identity/history/constraint columns plus complete validated JSON:
   preserves contracts and generality at the cost of projection reconciliation.

## Decision

Propose option 3, specified in
[the physical design](../architecture/fabric-sql-ontology-design.md#3-physical-conventions-and-ownership).
Catalog JSON Schema remains the authority. Catalog/definition projection rows
are revision-qualified and regenerated atomically from the entire document.

Use stable UUID FKs plus unique source/definition/full composite key identity,
canonical key hashes with full-byte collision checks, explicit relationship
endpoint constraints and exact evidence revision links. Operational JSON
Schemas are separately governed, compatible with the pinned catalog; they add
row/grain/scope constraints absent from catalog schema rather than secretly
extending it. Initial key encodings are string/integer/boolean; other types
fail closed until deterministic canonicalization is qualified.

Queryable identity, scope, time and bounded evidence projections are relational;
typed property payloads remain JSON. Large evidence may use approved immutable
artifact handles/hashes, but initial synthetic implementation may stay inline.
External sources retain their ownership; imports record assertions/provenance.

Evidence RecordContracts explicitly use an evidence variant: definition_uid is
null, evidence_kind is nonnull, and the contract binds the exact release/source
via ReleaseSource. Entity/relationship variants require a matching released
definition and no evidence_kind. Conditional checks/filtered keys and trusted
revision-kind/source equality checks close the schema gap without inventing
catalog Schema 1.0.0 evidence definitions.

Bootstrap heads are physically nullable with immediate FKs; governed routines
own transactions, populate and validate all heads before commit, and deny direct
base-table DML. EndpointColumn's repeated entity UID is constrained by a
candidate-key composite FK to RelationshipEnd and a complete-key FK to EntityKey.
DatasetRecord selects exactly one revision per stable identity; sealing validates
nonoverlapping selected segments and exactly one applicable live endpoint state
per relationship direction/subinterval.

The design's §3.6 defines retained schema/validator/runtime/canonicalizer formats,
compatibility manifests, expand/backfill/reconcile/atomic activation, immutable
historical bytes and versioned projections/contracts. Incompatible semantics
require new releases/records/datasets and explicit governed binding changes.
Failed upgrades cannot activate partial state; downgrade after new-format
writes requires approved lossless reverse migration or quarantined recovery,
never dropping history or resuming an incompatible old writer.

## Consequences

Supports all ontology-managed entity/relationship/evidence types, not just
Supplier/Part/Program. Transactional validators must enforce cross-row
invariants and exact projection equality; JSON syntax checks alone are not
schema validation. Physical types/collation/index/constraint behavior and row
contracts require later qualification/domain approval. This selects no live
feature, DDL execution, artifact medium or broader query capability.

**HANDOFF:** Same Planner and Backend Dev for independent re-review of this
amendment; domain/data owner for operational contracts. No author self-review
or execution.
