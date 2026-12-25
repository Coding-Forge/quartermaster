# Quartermaster Status and Next Steps

## What We Accomplished

### Hosted supply-chain demonstration

- Built a working synthetic supply-chain application with question routing.
- Implemented supply-chain exposure analysis and material readiness.
- Added Explore/count workflows for recorded data.
- Preserved the fixed synthetic `2026-12-01` demonstration snapshot.
- Established per-user certificate-backed OBO for hosted Fabric reads.
- Retained the existing synthetic-only and Government endpoint boundaries.

### Ontology prototype

- Delivered a local ontology catalog with JSON Schema validation.
- Added draft, review, publication, and version lifecycle behavior.
- Added use-case pins and a React/TypeScript/Vite browsing workspace.
- Added source discovery, semantic inspection, and explicit plan-review flows.
- Added deterministic mock planning and separate fixture execution.
- Kept live model inference, live data execution, and production deployment outside the workspace.

### SQL and evidence design

- Designed Fabric SQL as the authoritative target for ontology catalog, history,
  releases, assignments, business records, relationships, and evidence.
- Reviewed the I2 and I3 persistence/read contracts.
- Implemented I1-I5, mock SQL orchestration, and isolated qualification libraries.
- Created the empty `ontology_i2` schema in the existing Fabric SQL target.
- Confirmed 29 tables and 38 DDL statements.
- Completed operator metadata preflight for connectivity, physical database-name
  matching, and bounded metadata visibility.
- Added source-catalog capture/import preparation and I2 seed safeguards.
- Added authority-foundation design and implementation behind separate blocked
  activation gates.

### Important boundary

The completed work is substantial, but it remains an offline and synthetic
prototype plus an empty SQL shell. It does not prove:

- real source identity or deployed source schemas;
- source-derived population of `ontology_i2`;
- live catalog publication or assignment;
- real authority or governed-write acceptance;
- recovery and anti-rollback behavior;
- live-model planning qualification;
- live discovery or data access;
- an agent-driven, evidence-backed vertical slice;
- production deployment or concurrent-user certification.

## Next Recommended Steps

### 1. Complete offline I2 preparation

Continue with source-derived preparation only, without live SQL operations.

- I2-P0: Lock the evidence register and admitted candidates.
- I2-P1: Prepare bounded source readers/profiles for verified source kinds.
- [x] I2-P2: Reconcile catalog key, grain, duplicate, orphan, and mapping rules.
  - [x] Offline seed evidence safeguards ([#123](https://github.com/Coding-Forge/quartermaster/pull/123)).
  - [x] Candidate metadata-gap report ([#124](https://github.com/Coding-Forge/quartermaster/pull/124)).
  - [x] Definition-gap report ([#125](https://github.com/Coding-Forge/quartermaster/pull/125)).
  - [x] Source-mapping gap report ([#126](https://github.com/Coding-Forge/quartermaster/pull/126)).
  - [x] Entity catalog-gap report ([#127](https://github.com/Coding-Forge/quartermaster/pull/127)).
  - [x] 🔄 Relationship catalog-gap report ([#128](https://github.com/Coding-Forge/quartermaster/pull/128); merged).
  - [x] 🔄 Property catalog-gap report ([#129](https://github.com/Coding-Forge/quartermaster/pull/129); merged).
  - [x] 🔄 Reconciliation-rule report ([#130](https://github.com/Coding-Forge/quartermaster/pull/130); merged).
  - [x] 🔄 Orphan reconciliation-gap report ([#131](https://github.com/Coding-Forge/quartermaster/pull/131); merged).
  - [x] 🔄 Aggregate I2-P2 reconciliation report ([#132](https://github.com/Coding-Forge/quartermaster/pull/132); merged).
- [x] I2-P3: Strengthen injected mutation contracts.
- [ ] 🔄 I2-P4: Complete protected inventory, fencing, transaction, and recovery fixtures.
- I2-P5: Run isolated ontology unit regressions.
- I2-P6: Obtain independent implementation and security review.

This work must not invent metadata, joins, keys, grains, or business meaning.
Checked checkpoint sub-items have been merged. I2-P2 is marked complete for
its offline reconciliation scope; live source, target and operational gates
remain separate. See [the detailed I2 task plan](plan.md#i2-checkpoint-progress)
for the full scope and gates.

### 2. Resolve the I2 destination format

Choose and independently approve one persisted format decision:

- Add an explicit I2 draft format with source-derived draft, published, and
  retired states and a non-mock change-set origin.
- Or keep I2 persistence blocked and retain source-derived drafts only in offline
  contracts and evidence.

The default is to keep I2 persistence blocked until this decision is reviewed.

### 3. Supply independently verified evidence

Before a seed may be considered, verify:

- exact Lakehouse/Warehouse source identity and deployment;
- ordered physical columns;
- independently observed primary, unique, and foreign-key identity;
- exact Silver and Gold physical schemas;
- physical lineage for every admitted relationship;
- catalog key and grain for every entity, property, and relationship;
- source-row reconciliation rules where data reads are later approved.

The current SalesLT capture establishes only limited metadata. Empty PK/unique/FK
sets remain unknown identity, not evidence of no constraints.

### 4. Qualify live authority and operations separately

Do not proceed to live mutation until separate gates cover:

- exact target authority and per-user certificate-backed OBO;
- live-ready general writer behavior;
- bootstrap and format initialization;
- authority fencing and stale-generation rejection;
- transaction, unknown-commit, and reconciliation behavior;
- protected inventory and destructive-operation refusal;
- backup, restore, recovery, and anti-rollback qualification;
- human approval for target mutation and data handling.

### 5. Qualify the planner and discovery separately

Before adding live inference or automatic discovery:

- A. Review and accept synthetic planning expectations.
- B. Resolve the exact Government model target and operating boundaries.
- C. Approve a live-capable qualification path.
- D. Obtain run-specific approval for a bounded live smoke test.
- E. Approve a separately isolated planner integration.
- F. Prove real caller-filtered discovery and delegated execution.
- G. Build one evidence-backed vertical slice.
- H. Approve hosting and operations only after the isolated slice is accepted.
