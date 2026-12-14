# Bounded offline I4: registered synthetic dependency execution

## Goal

Record the **delivered, independently tested offline I4 checkpoint**: a default-disabled,
driver-free resolver/execution library for the one registered synthetic
Supplier→Part→Program direct-dependency operation. The user now explicitly
approves the existing proposed synthetic operational row contract and fixed
**2026-12-01, quantity 2 → corrected 3** scenario as this slice's offline oracle.
This closes that prerequisite for I4 only; it is **not production or
domain-wide policy approval**, new-domain modeling, or permission to activate SQL.

**Latest user decision (December 13, 2026):** after explicit explanation, the
user approves the narrower offline I4 outcome boundary: an unproven supplier
selection returns `evidence_unavailable` / **unable to determine**, never a
verified no-match claim. `no_matching_authorized_evidence` is **unsupported by
the current adapter**. Proving genuine absence is separately scoped future work,
not permission for wider reads, new storage or fallback. The approved baseline
2 → corrected 3 oracle remains the positive target.

**Current disposition:** all three Backend-authored implementation files have
**Architect conformance and Code Reviewer APPROVAL**; all three independently
Unit Tester-authored test files have **Code Reviewer APPROVAL**, with no supplied
remaining implementation/test blockers. Independent final-working-tree evidence
is recorded below. **This updated plan and Docs Writer's concurrent README/
roadmap remain pending Architect/evidence review**; technical approval does not
preapprove these current documents. Planner authors this plan, not its review.
This assignment changes only `docs/plan.md` and performs no code/test edits,
validation commands, commits, push, PR or merge actions.

### Authoritative status reconciliation

This current I4 section and the final HANDOFF supersede the archived checkpoint
below wherever it says I3/docs are pending, I4 lacks authorization or delivery,
implementation/testing is the next step, or its synthetic oracle still needs
approval. Historical checkout facts do not identify the final I4 working tree.

- I1/I7 merged in #53; I2 merged in #54, with their previously supplied
  independent technical/test/documentation dispositions retained.
- **I3 #55 is merged**, with supplied main merge commit
  `8db4abb55aa34abb3239a5b0a3bb22098eed5585`. Historically supplied local I3 branch HEAD was
  `0cba310`, tracked-clean, with **ten pre-existing untracked agent/design
  files**. These are user-supplied checkout facts, not fresh Planner verification;
  preserve those files and stop on any proposed-path collision.
- All **eight** I3 implementation/test files have final **Code Reviewer approval
  and Architect conformance approval**, per the supplied final disposition.
  The I3 plan, README and roadmap approvals are complete. Earlier
  Backend-only conformance, pending test-conformance or pending documentation
  wording is historical, not an outstanding gate. Do not invent another review
  actor or an unsupplied Frontend Dev approval.
- Independent Unit Tester evidence remains **85 focused / 114 API / 146
  contracts PASS**, targeted snapshot-column **1 PASS**, catalog validator and
  whitespace checks PASS; **all seven CI checks passed** for merged #55.
  These are supplied results, not Planner runs or I4 results. The independent
  runs followed the final validated history-snapshot and positive gap-provenance
  fixture corrections. Historical base HEAD
  `03d0597d36cdb9d84f15fc0cef7c92f68a24c65a` identified that earlier checkout,
  not today's HEAD or a hash of the then-uncommitted bytes.
  Two historical contract-run SQLite `ResourceWarning`s had no failures and no
  established provenance; do not relabel them as proven harmless or I3-caused.
- I3 approvals do **not** cover I4; the separately supplied I4 dispositions
  appear below. ADR 0001 remains the
  accepted target decision; ADRs 0002–0005 remain technically approved proposals,
  not blanket adopted policy. No human/live gate is closed.
- The preceding phase-corrected I4 plan was independently **APPROVED by
  Architect**, and Planner independently approved Architect's then-current
  `docs/api-contract.md` §13, as supplied in this conversation. Those dispositions
  do not preapprove this delivered-evidence plan revision. Planner subsequently
  independently **APPROVED §13.7 and the reconciled §13.6** for the narrowed
  outcome and queued corrections; that reviews Architect's contract, not this
  plan or implementation. Architect reviews this current plan separately.

### Final I4 evidence and ownership (supplied, not Planner execution)

The user reports the following final dispositions and independent Unit Tester
results against the **final working tree based on HEAD `8db4abb`**. That base
commit is not a commit/hash of the delivered working-tree bytes and establishes
no current I4 PR, merge or tracked-clean status.

| Item | Supplied final disposition / evidence |
| --- | --- |
| `ontology/dependency_resolution.py`, `ontology/dependency_execution.py`, `ontology/adapters/synthetic_dependency_sql.py` | Backend-authored; all three **Architect and Code Reviewer APPROVED**. |
| `ontology/contracts/test_dependency_resolution.py`, `ontology/contracts/test_dependency_execution.py`, `ontology/adapters/test_synthetic_dependency_sql.py` | Independently Unit Tester-authored; all three **Code Reviewer APPROVED**; no remaining supplied code/test blockers. |
| Targeted regression checks | **5 PASS**. |
| Focused I4 suites | **76 PASS**: **52 contracts + 24 SQL-adapter** tests. |
| Full isolated suites | **198 contracts / 38 adapters / 114 API PASS**. These overlap focused/targeted runs; do not sum them into a unique-test total. |
| Other reported checks | Catalog validator, diff/whitespace check and separate whitespace checks for all **three new test files PASS**. |
| Final-byte ordering | Full suites ran **after the final test-file EOF edit**; post-run hashes matched, and implementation hashes were unchanged. No later edit/run is invented here. |
| Warnings | Two SQLite `ResourceWarning`s; provenance **unverified**. Do not call them harmless, I4-caused or resolved. |
| Current documentation | This Planner-authored plan and Docs Writer-owned concurrent README/roadmap are **pending Architect/evidence review**. No current docs approval, I4 PR or merge is claimed. |

Evidence attribution: original independent Tester
`265c884d-2758-445a-97e3-b82610f83049`, turn 6, as identified by the user.
Exact commands and artifact hashes are not reproduced because they were not
supplied in this request; no guessed commands, hash values or fresh runs are
added. The supplied final-byte ordering, counts and review dispositions support
this checkpoint record, not live SQL/security qualification.

## Scope / Out of scope

**In scope:** one manually constructed, default-disabled offline library using
explicitly injected synthetic SQL and current-authority collaborators; exact
registered `supplier_dependencies` only; admitted discovery/context, preparation,
explicit local review, separate execution, bounded evidence validation and final
delivery checks. No change to existing fixture behavior or default selection.
Include the delivered bounded retained-history, pre-read identity/admission,
canonical encoding, issuance-cap reclamation and safe unsupported-mapping fixes
specified below, with the supplied independent dispositions/evidence above.
The next step is independent checkpoint-document/evidence review, not another
implementation authorization or automatic I5/live work.

Design inputs are `docs/api-contract.md` §§6.1–6.4, 9 and 13 (including §13.7),
`docs/architecture/fabric-sql-ontology-design.md` §§3–7/10, and
`docs/architecture/fabric-sql-ontology-validation.md` SC09–10/TX09–10.
Their older I3 status headers are historical; this assignment does not edit them.
I4 implements a **Python-only offline subset**, not the proposed full HTTP/token
service. Retain the existing operational schema, six-record consistency group,
source-qualified identities, exact dataset membership and calculation lineage.

**Out of scope:** live authentication, network, SQL drivers, actual OBO or
credential integration; runtime mount/launcher/flags; API routes or changes to
I3's thirteen-GET allowlist and empty registered-tools capability; UI, models,
SDK/planning integration, hosted changes, schema execution/migration, DDL runner,
new mutations or new domains. No publication/assignment/binding/seal/withdraw/
retire/revocation/recovery implementation is added: tests inject changed
authority/status or explicitly arrange existing offline I1/I2 fixtures.
No automatic binding, latest/default selection, retries or fixture fallback.
Genuine absence/no-match proof, wider supplier/program/history scans and new
absence/storage indexes or projections are not added by this narrower approval.

### Files, interfaces and reuse boundary

The delivered implementation/test boundary is **three Backend Dev files** and
**three independent Unit Tester files**, below. Existing dependency files remain read-only
dependencies, not implicit edit permission. No dependencies/lockfiles/extras,
SQL capability list, migration artifacts or schema amendments are planned.

| File | Scoped Python interface / responsibility |
| --- | --- |
| `ontology/dependency_resolution.py` | Immutable `DependencyPin`, `ResolutionProof`, `SourceContext`, `PreparedDependencyPlan` records and `verify_resolution_proof`. Pin carries the existing S4 CatalogPin/BoundDataset identity and contract/calculation fields without importing an API runtime. Distinguish metadata-only context/preparation proof from complete execution proof explicitly; verification requires a trusted phase, never a caller-selected downgrade. Metadata proof carries canonical release/declarations, exact assignment/binding/manifests, contract identities, available lineage references, stamp, current status revisions, policy epoch and independent authority watermark/fence. Execution proof additionally carries the complete selected canonical operational group payload required by `OperationalValidator`. Never accept an asserted pin/hash or partial preparation proof as execution proof. |
| `ontology/dependency_execution.py` | `DependencyExecutionSettings(enabled=False)`, explicit mock-only permit and `DependencyExecutionDependencies`; injected `DependencyAuthority.capture/recheck`, `DependencyReadAudit.attempt/complete`, clock/cancellation and `DependencyReader` ports. `DependencyExecutionService.discover_sources`, `get_semantic_context`, `prepare_dependency_plan`, `execute_query_plan` expose separate Python calls only. Context/prepared-plan records are detached, purpose/subject/policy/expiry-bound **in-process mock contracts**, not bearer credentials, production tokens or a review service. Disabled construction performs no collaborator calls. |
| `ontology/adapters/synthetic_dependency_sql.py` | `SyntheticDependencySqlReader` implements `DependencyReader.resolve_current`, `read_evidence`, `recheck_current` through request-local, explicitly injected `SyntheticSqlClient`/`SqlSession` and protected `GovernmentDatabaseProfile`/exact allowlist from `adapters/sql_profile.py`. Phase-aware resolution reads current assignment/binding and exact I2 persisted release/manifests/contracts/available lineage references only for context/preparation; it never loads operational group payloads then. Only separately reviewed execution loads complete selected canonical groups and evidence from existing I2 projections with static bounded parameterized SELECTs. Return explicitly phase-qualified proof, not an execution-authority boolean; final recheck combines full selected-payload verification with fresh authority/status checks through cleanup. No connector, SQL writes, credentials or autocommit. |
| `ontology/contracts/test_dependency_resolution.py` | Independent proof, release/declaration/membership, lineage, oracle and gap tests. |
| `ontology/contracts/test_dependency_execution.py` | Independent disabled-default, discovery/selection/preparation/review separation, admission, argument/pin integrity, final-delivery, failure-order and no-fallback tests with spies. |
| `ontology/adapters/test_synthetic_dependency_sql.py` | Independent static-query/parameter/scope/bounds/session-cleanup and I2-shaped synthetic SQL integration tests, including adversarial authority changes. |

**Reuse architecture, not incompatible adapters:**

- Reuse `ontology/operational_records.py` (`OperationalValidator`, canonical
  bytes/hashes), `operational_history.py` and `operational_example.py`
  (`synthetic_scenario`) for the registered group and offline oracle.
  Keep retained-format hashes and available gaps truthful. No mutation of
  persisted `mock-import`/inspection-only provenance into authenticated facts.
  At execution/final delivery also reuse unchanged `HistoryState` /
  `validate_history`; individual valid groups alone do not prove a valid chain.
- Reuse `ontology/local_catalog.py`'s detached
  `LocalCatalog.from_published_document` / `describe_source` only after release
  proof and current metadata admission. `CatalogAccess` is a trusted synthetic
  policy projection, never identity or a grant supplied by a caller.
- Reuse compatible pure `offline_demo.py` semantic/projection validation
  (`dependency_plan`, `checked_projection`) where it fits the registered
  single-object/single-key proof; reject unsupported mappings, do not broaden it.
  Do not call its fixture result wrapper to label I4 as fixture success.
  `local_tools.py`'s `call_tool`/`TOOL_SCHEMAS` remain fixture-only and unchanged.
- `ontology/adapters/delegated_sql.py` supplies the **architectural pattern**
  (scope predicates, 200 rows/16 columns, row recheck), not I4's connector.
  Do not import/invoke `DelegatedSqlEvidence`, credential helpers or live SQL.
  Its date-filtered Gold read lacks managed exact dataset/binding proof.
  The new separate reader targets existing I2 storage projections; logical
  `quartermaster-gold` / `dbo.qm_gold_exposure_evidence` remains the registered
  evidence provenance, not permission to query a live Gold table.
- `SqlHistoryRepository.inspect` is historical inspection, not an executable
  resolver. Do not flip its flag, adapt its result into authority, call private
  `SqlGroupTransaction` methods, expand `SUPPORTED_OPERATIONS`, or relabel I2
  `actor_ref` as authenticated. I3 `authenticated_*.py` contracts remain
  disabled/read-only with their existing injected synthetic read port.
  A future authenticated-to-SQL bridge requires separate approval.

### Phase-specific resolution and final-delivery invariants

**Metadata-only discovery, source context and preparation:** verify current
admission/fence, exact release/assignment/binding, dataset/snapshot manifests,
registered contracts and available lineage references only. Apply items 1–3
below and the metadata-relevant authority/status checks in item 5. Manifest and
reference checks establish declared selection, not the truth of record payloads.
Return an explicit **payload validation not performed** state; quantity
agreement, typed keys, effective-segment coverage and evidence input closure
remain unverified. Do not fetch, preload, cache or embed evidence rows or
canonical operational group payloads in context/prepared plans to close this gap.
Metadata admission is not program/data admission or execution approval.
Explicit local review reads no rows and grants no additional authority.

**Separately reviewed execution resolution and final delivery:** require all
items 1–5 with a complete selected-payload proof. After validating the reviewed
plan and current program/data admission, execution may load bounded selected
canonical groups. Reuse `OperationalValidator` on each complete selected
six-record canonical group, including its retained release/contracts, records,
segments, payloads, endpoints, input links, manifests and change/provenance
material; metadata/reference projections cannot substitute for its input.
Cross-check the validated group against the exact current pin and returned
evidence. Partial preparation proof is never execution proof, even with matching
hashes. Do not weaken the pure validator or preload evidence during preparation.

**Execution-only retained-history and physical closure:** load a bounded,
currently admitted retained `HistoryState`, with at most **64 groups / 8 MiB**
total and existing per-value/member limits. Run unchanged `validate_history`
at execution resolution and final delivery: baseline record revisions must
start at 1, correction/prior-revision links must match, previous hashes and
recorded/checkpoint ordering must validate. Connect the exact selected group to
that chain, current generation/checkpoint, and its complete persisted physical
closure, including canonical release/contract/record/segment/member/link/
provenance projections and change/envelope proof. A valid group with a missing,
forged or inconsistent retained chain/physical envelope is not executable proof.
Revalidate retained immutable proof bytes at final delivery and keep current
admission/status coverage through cleanup as in item 5. This is not a call to
the inspection-only repository or historical execution. If required history is
unavailable, outside bounds or not currently admitted, fail closed without
broader reads or scope elevation; no history/group payload is loaded in prep.

**Pre-read protection and canonical encoding:** before returning any group or
history payload, selection must establish six distinct registered protected
roles (`supplier`, `part`, `program`, `supplies`, `requires`,
`direct-dependency`) from exact protected registration and persisted canonical
identity, with admission for every included input. Untrusted role labels cannot
skip a role's admission predicate or substitute another identity. Validate
payloads again afterward; later rejection does not cure unauthorized pre-read.
Static SQL comparisons of canonical ASCII JSON must convert parameter text
through `varchar` **before binary conversion** to match retained canonical ASCII
bytes, not UTF-16 bytes. No SQL/path interpolation or new scalar columns.

**Bounded issuance and unsupported mappings:** trusted in-process context/plan
issuance bookkeeping stays capped; reclaim expired entries before deciding
capacity is exhausted, without accepting/reviving expired records, evicting
still-valid authority to bypass limits or extending lifetimes. Expected
unsupported source/mapping shapes produce a fixed safe `unsupported` /
`contract-unsupported` result, not raw helper exceptions, repaired mappings,
fixture fallback or an accidental backend success.

1. Exact tenant/workspace, use-case UID/ID and assignment revision; exact
   catalog/version UID/ID, current publication revision/status, immutable release
   UID, canonical bytes, recomputed release hash and hash domain. Verify released
   source/mapping projections against those bytes and the protected registry.
2. Exact binding UID/revision and source UID/ID; binding's assignment revision
   and release equal the current assignment/release. Exact Dataset UID/manifest
   hash and SourceSnapshot UID/manifest hash, selected record revisions/segments
   and sealed, nonwithdrawn current dataset state. No same-label substitution.
3. `binding.release = assignment.release = Dataset.release`;
   binding/Dataset/Snapshot/released-source identities agree;
   `Dataset.snapshot_uid = SourceSnapshot.snapshot_uid`;
   both bound manifest hashes recompute/match their exact manifests.
   `SourceSnapshot.as_of_date = released CatalogSource.snapshot_date`,
   `Dataset.dataset_version = released CatalogSource.dataset_version`, and
   `Dataset.calculation_version = released CatalogSource.calculation_version`.
   Fixed declarations remain **2026-12-01 / quartermaster-starter-v1 /
   direct-dependency-v1**. Matching UIDs/hashes never excuses wrong declarations.
4. **Execution/final delivery only:** exact registered record contract UID/version/schema hash, complete typed
   keys, dataset membership, evidence input revision/segment closure, ingest and
   calculation UID/code hash/input manifests. Correct quantity must agree
   between `requires` and direct-dependency evidence; no current-head lineage.
5. Current independent metadata/source/provenance admission and, for execution
   and delivery, program/data admission;
   subject/policy epoch, generation, authority watermark and clear fence;
   expiry/deadline/cancellation and required audit completion. Re-read statuses,
   revisions, release bytes/declarations and exact bindings, not merely a
   generation or cached fingerprint. At final delivery, reverify the full
   selected canonical payload proof and its connection to the returned evidence,
   not just the prepared metadata proof. Retained immutable selected payload
   bytes may be revalidated without another evidence read, but current
   authority/status cannot come from that cache. Maintain current
   authority/status checks through audit and request-local session cleanup,
   including a final check after cleanup and before release of buffered output;
   late recheck/audit/cleanup failure suppresses the entire answer.

Revocation, unassignment, retirement, unbind, dataset withdrawal, rebind or
assignment away-and-back, changed generation/fence/policy, missing proof,
unavailable audit or stale context fails closed. Never refresh/retry the old
plan, choose latest/default/another source/dataset, or fall back to fixtures.
Read rollback/close does not establish a mutation receipt or recovery outcome.

### Narrower outcome acceptance

Only complete, currently admitted selected evidence with the required retained
history/physical proof may answer the positive dependency question. An empty
filtered read, missing candidate or otherwise unproven supplier selection cannot
establish genuine absence: return `evidence_unavailable` / unable to determine.
Do not emit `no_matching_authorized_evidence`, an empty successful answer,
“no dependencies” or any equivalent verified-absence/global-impact claim from
this adapter. Keep explicit access denial, unsupported mapping, stale pin,
invalid evidence/capacity and backend/audit/fence failures distinct; this narrower
outcome does not mask those failures or disclose hidden targets/counts.

## Tasks table

The table retains the implementation tasks and their testable acceptance
criteria for traceability, not as instructions to repeat completed work.
**Current status:** I4-B1–B5 and I4-T1–T3 are delivered with the supplied
implementation approvals, all-test-file Code Reviewer approval and independent
final results above. I4-G0's earlier plan approval is historical; current
delivered-checkpoint plan review is pending under I4-D1. No separate Frontend
Dev I4-F0 disposition is supplied or inferred; no frontend implementation was
selected. I4-D1 is this in-progress documentation/evidence handoff; Docs Writer
separately owns README/roadmap, not Planner. Acceptance language below does not
assert an additional reviewer, unreported per-case run or current docs approval.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| I4-G0 | Review this plan and the separate-adapter/file/interface boundary before implementation. Preserve supplied checkout/untracked work; stop on collisions or required scope expansion. | Architect; Planner authors only | User's offline I4/oracle approval; merged #55 | **Given** the approved synthetic-only scope and read-only design inputs, **when** Architect reviews, **then** explicit disposition covers these six proposed files and invariant without claiming live permission or Planner self-approval. A required existing-file/capability change returns for review first. |
| I4-B1 | Implement phase-distinct proof records/validation in `dependency_resolution.py`. | Backend Dev | I4-G0 | **Given** metadata-only context/preparation input, **when** verifying, **then** check current admission/fence, exact release/assignment/binding, manifests/contracts and available lineage references only, explicitly report payload validation not performed and never claim quantity/typed-key/segment/input-closure validation. **Given** separately reviewed execution or final delivery, **when** verifying, **then** require the complete selected canonical group payload and reuse `OperationalValidator` plus exact-current-pin/evidence cross-checks; independently perturbed identities, hashes, revisions, declarations, typed keys, quantities, effective segments or input closure reject. Partial metadata proof cannot satisfy that phase. Same labels never alias; missing/partial/baseline history stays explicit. |
| I4-B2 | Implement separate injected SQL reader in `adapters/synthetic_dependency_sql.py`. | Backend Dev | I4-B1 | **Given** an explicitly selected registered source and current admitted scope, **when** the synthetic client resolves/reads, **then** static bound queries constrain exact dataset membership, supplier, fixed date and programs before row delivery; missing/empty program scope is denied before evidence SQL. At most 201 evidence rows are fetched as a 200-row overflow sentinel, at most 16 evidence columns; a 201st row/17th column, projection drift or unbounded allocation fails the whole result. Metadata/group loads retain existing I1/I2 byte/member bounds. No DML/DDL, arbitrary SQL/join/object input or network occurs; sessions roll back/close on every path. |
| I4-B3 | Implement default-disabled orchestration in `dependency_execution.py`. | Backend Dev | I4-B1, I4-B2 | **Given** metadata-only discovery, **when** a caller explicitly selects a discovered source, inspects semantics and prepares exact supplier arguments/pin, **then** context/preparation verify current admission/fence, exact release/assignment/binding, dataset/snapshot manifests, contracts and available lineage references only; no evidence rows or canonical operational payloads are read/preloaded, and returned state explicitly says payload validation not performed. No source is auto-selected even if only one is offered. Preparation returns exact trusted context/plan fingerprints using S4 domains/canonicalization; review is local, reads no rows, creates no persisted authority and is not server-proven human approval. **Given** a separate execution call after explicit local review, **when** the reviewed plan/current authority and program/data scope pass, **then** load and validate complete selected payload proof at execution resolution and again at final delivery, retaining fresh authority/status checks through cleanup; matching preparation metadata alone never permits execution success. Changed arguments/source/pin require new preparation/review. Unprepared, foreign-subject, expired, wrong-purpose or tampered plans fail before evidence SQL. Default construction makes zero calls; enabled offline construction requires all explicit mocks. |
| I4-B4 | Validate deterministic evidence, provenance and narrowed outcomes in the same execution module; repeat the full final-delivery invariant. | Backend Dev | I4-B3, I4-B5 | **Given** bounded returned rows, **when** validating, **then** recheck scope/supplier, synthetic IDs/types/nulls, positive quantity, exact source/object/date/versions/membership/lineage, `IsSynthetic=true`, `ScheduleImpactCalculated=false`; collapse identical duplicates only under the registered rule and reject conflicting identities/facts. **Given** an unproven supplier selection or empty filtered read, **when** reporting, **then** return `evidence_unavailable` / unable to determine, never `no_matching_authorized_evidence`, empty success or verified absence. Distinguish answered, access denied, unsupported operation/contract, stale pin/conflict, unavailable history/evidence, invalid evidence/capacity and backend/audit/fence failure. Errors contain no rows/raw SQL/secrets. Successful output includes exact pin/stamp, record revision/segment and source/snapshot/dataset/ingest/calculation provenance, admitted gaps/completeness and scoped limitations; no hidden-program totals or global-impact/readiness/schedule claims. Quantity remains inspectable in validated evidence/proof for the oracle without silently changing S4 wire DTOs. |
| I4-B5 | Apply queued proof/selection/encoding/issuance/mapping fixes within the same three Backend files, without shared-file/storage expansion. | Backend Dev | I4-B1–B3 | **Given** separately reviewed execution, **when** resolving and finally delivering, **then** validate a bounded currently admitted retained `HistoryState` with unchanged `validate_history`, baseline revision 1, correction links, previous hashes/order and full selected physical closure/envelope proof; 64 groups/8 MiB are hard limits, not truncation targets. **Given** a payload query, **when** selecting, **then** require six distinct protected roles and exact persisted canonical identities with all included-input admissions before payload delivery; forged labels cannot bypass predicates. **Given** canonical ASCII comparisons, **when** binding SQL parameters, **then** text passes through `varchar` before binary conversion. **Given** a full issuance registry containing expired entries, **when** issuing, **then** reclaim expired entries before capacity rejection without reviving them or exceeding the cap. **Given** an expected unsupported mapping, **when** pure helpers reject it, **then** return a fixed safe unsupported outcome. No prep payload/history load, new storage, wider reads or capability changes. |
| I4-F0 | Read-only frontend boundary check; no frontend implementation. | Frontend Dev | I4-G0, I4-B3 | **Given** `ontology/web/src/`'s existing fixture walkthrough, **when** checking compatibility, **then** source selection/review/execution remain conceptually separate but no client, UI, browser test, route or default is repointed. Hosted `foundry/service/web/src/` remains separately unchanged. No I5 authorization is inferred. |
| I4-T1 | Independently author the three named test files and exercise baseline/correction with injected SQL collaborators. | Unit Tester | I4-B1–B4 | **Given** a test-only published mock release and `synthetic_scenario` with transactional checkpoints 10/25 and explicit bindings D1/S1 then D2/S2, **when** executing the fixed Dec 1 noon oracle, **then** baseline quantity 2 and corrected quantity 3 agree with exact selected records and input lineage; correction alone does not select D2. Same-declaration correction requires explicit binding revision; old prepared plan fails, newly prepared/reviewed D2 plan succeeds. Old checkpoint inspection remains 2, not executable authority. Changed released date/version requires new release/assignment/binding, never relabeling. |
| I4-T2 | Independently test adversarial ordering, bounds, outcomes and unchanged layers using existing unittest discovery roots. | Unit Tester | I4-T1 | **Given** spies/fakes, **when** context/preparation/review run, **then** observe metadata reads only, zero evidence/group-payload loads and explicit payload-validation-not-performed state; valid metadata with absent/malformed payload may not become execution proof. **Given** separately reviewed execution with matching metadata but incomplete group, bad typed key/quantity/effective segment/input closure, **when** full execution or final-delivery verification runs, **then** reject rather than reuse partial prep proof. **Given** late-stage barriers, **when** authority/status changes during resolution, read, audit, cleanup or after cleanup before delivery, **then** no buffered success escapes and there is no retry/fallback. Include rebind/assign away-and-back, revocation, retirement, withdrawal, generation/fence changes, declaration-only mismatches, forged manifests/calculation links, missing gaps, empty/hidden scopes, 200/201 rows, 16/17 columns and duplicate/conflicting evidence. Report new focused counts separately from the I3 baseline; do not predeclare PASS. |
| I4-T3 | Independently cover narrower outcomes and queued fixes in the same three test files. | Unit Tester | I4-B4–B5, I4-T1 | **Given** an unproven supplier/empty selection, **when** executing, **then** observe unavailable/unable to determine and zero verified-no-match/empty-success claims, without widening reads. **Given** isolated corruption of baseline revision, correction/prior links, previous hash/order, physical member/identity/link or change envelope, **when** execution/final proof is checked, **then** suppress output. Cover 64/65 groups, 8 MiB boundary/overflow, nonadmitted history, post-cleanup status invalidation, forged/duplicate/missing role labels and cross-identity substitutions denied before payload delivery. Assert canonical ASCII varchar-before-binary comparison behavior, cap reclamation after expiry with expired records still rejected, safe expected unsupported mappings, and zero prep history/payload reads. Preserve positive 2→3 oracle and unchanged fixtures/Gold adapter/I2 inspection/I3 routes. No test result is asserted here. |
| I4-D1 | Reconcile only the plan's I4 checkpoint after independent implementation evidence; README/roadmap or design/API edits need separately scoped docs work. | Planner; Architect reviews plan; Unit Tester supplies evidence | I4-T1–T3; Code Reviewer code/test approval; Architect implementation conformance | **Given** actual scoped results and review dispositions, **when** reporting delivery, **then** name files/checkouts/counts/limits and unresolved gates without inventing actors, test runs, policy or live capability. This plan assignment itself edits only `docs/plan.md` and authorizes no commands/commit/push/merge. |

### Validation selection and checkpoint exit gate

Independent Unit Tester owns standard-library unittest discovery through the
isolated uv-managed `ontology/` project, not the hosted root environment:
new `test_dependency_resolution.py` and `test_dependency_execution.py` under
`ontology/contracts/`, and `test_synthetic_dependency_sql.py` under
`ontology/adapters/`. Select them using the repository's discovery conventions
to retain sibling imports; guard network/credential/driver access with mocks.
Regress the full contracts and API roots, catalog validator, SQL profile and
existing network-blocked delegated-adapter suites (the latter with its existing
`delegated-sql` extra), plus whitespace checks. Important unchanged regressions:
`test_consumer.py`, `test_assigned_consumer.py`, `test_operational_records.py`,
`test_operational_history.py`, `test_sql_repository.py` and all four
`ontology/api/test_authenticated_*.py` files and `test_app.py`.
No install or validation command is run or newly issued in this assignment.

No Playwright work is selected for this no-UI slice. Existing
`ontology/web/tests/` remains the isolated browser validation root if a later
approved UI slice needs it. Hosted validation remains separately under
`foundry/service/`, `foundry/agents/`, `foundry/tools/` and
`foundry/service/web/`; data preparation `fabric/notebooks/` and infrastructure
`infra/bicep/` are untouched. Never introduce replacement frontend/backend trees.

The supplied independent Unit Tester evidence, Code Reviewer approval of
**all six implementation/test files** and Architect conformance of the three
implementation files are complete. **Checkpoint-document exit remains pending
Architect/evidence review of this updated plan and Docs Writer's concurrent
README/roadmap.** This does not invent Architect test-file conformance or a
Frontend Dev disposition. Passing mocks establish
neither real SQL correctness/locking nor real identity/OBO/security. Subsequent
live schema/identity qualification (L1), migration/recovery/cutover (L2), I5 UI,
model/hosted integration and business/domain policy remain separately gated.

## Risks

- **Accidental adapter activation:** importing the old delegated connector or
  reusing historical inspection as current execution would cross approved
  boundaries. New read-only adapter, no entry point, default off and call-order
  spies are mandatory.
- **Proof drift/TOCTOU:** equal labels or cached generation hide rebinds and
  changed policy/status. Metadata-only preparation cannot prove payload quantity
  or closure. Require explicit proof phases, complete selected-payload validation
  at execution resolution and delivery, and fresh authority/status through
  cleanup; fail closed on late failure. Mocks do not prove distributed live authorization.
- **Oracle overreach:** the user approved this synthetic row contract/scenario,
  not universal quantity policy, domain completeness or production governance.
  The approved six-record group cannot become a general graph executor.
- **Storage mismatch:** I2 supports a closed canonical group, not arbitrary Gold
  inventory. Reject unsupported cases; any required new storage capability,
  mutation, shared-module edit or API integration returns to scope review.
- **Evidence loss/disclosure:** historical gaps are not no-match evidence.
  Filter all provenance/gaps by current admission, retain mock origin and report
  unavailable history distinctly; never expose hidden rows/counts via failures.
  The current adapter cannot prove genuine absence: the user explicitly accepts
  unavailable/unable to determine for unproven selections, not verified no-match.
- **History/selection bypass:** valid single groups do not prove retained chain
  integrity or physical closure; forged role labels cannot gate admission.
  Require execution-only bounded history/envelope proof and pre-read protected
  identities; unavailable admission/closure must not trigger broader scans.
- **Encoding/bookkeeping failures:** UTF-16 binary parameter conversions can
  disagree with canonical ASCII storage; expired issuance entries can falsely
  exhaust capacity. Fix comparisons and reclamation without changing persisted
  bytes, weakening expiry or hiding expected unsupported mappings as backend errors.
- **Checkout provenance:** preserve ten unrelated untracked files. Supplied
  merge/test facts are not a fresh Planner inventory or Planner-run validation;
  final I4 results identify working-tree evidence based on `8db4abb`, not a
  committed I4 artifact.

## Open questions

1. Does the same Architect approve this delivered-evidence plan checkpoint and,
   separately, Docs Writer's concurrent README/roadmap after evidence review?
   Implementation conformance and all-six-file Code Reviewer approval are
   already supplied; they do not approve current documents.
2. Are any additional evidence clarifications required for checkpoint docs?
   Supplied final-byte ordering/counts are recorded above; the two SQLite
   warning provenances remain unverified. No new run or causal explanation is
   inferred. Future concrete projection/authority gaps still stop for review,
   without expanding storage, reads or capabilities.
3. Which separately authorized future slice will select/qualify real identity,
   OBO, audit/fence, token protection and SQL implementations? None is selected
   or authorized by these in-process mock contracts.
4. Production/domain policy, records/retention, migration/recovery custody and
   future live permits remain with the appropriate human owners. They do not
   reopen approval of this bounded offline oracle.
5. Who will separately scope any future genuine-absence proof? No wider reads,
   new storage or implementation of `no_matching_authorized_evidence` is selected
   or authorized here. Planner's independent review of Architect's amended
   §13.7/reconciled §13.6 is complete as recorded above; it is not plan self-review.

---

## Archived I3 checkpoint and retained broader backlog (historical)

Everything below, until the final current HANDOFF, is the preceding plan retained
for historical design/backlog attribution. Its pending-I3/docs, old uncommitted
checkout, missing-I4-authorization/delivery and unapproved-offline-oracle statements are
**superseded by the current section above**, not current tasks or blockers.
Likewise its “I4 next”/“I4 requires authorization” and implementation/test-pending
phrases describe earlier checkpoints: I4 is now delivered/tested/technically
approved, with current checkpoint documents awaiting independent review.
Broader A/B/C/D, I5 and L1/L2 gates remain deferred/separate; no archived standing
permission overrides this task's no-command/no-commit/no-push restriction.

## Goal

Reconcile the completed documentation design with the user's December 13, 2026
decision: **Fabric SQL database is the target system of record for ontology
management and ontology-managed business entities, relationships and evidence,
with persistent, trackable history.** S1–S6 documentation is complete with the
attributed technical approvals below. The previous S7 reconciliation was
APPROVED by Architect, per the supplied disposition. This user-authorized
I3 delivered-evidence checkpoint awaits independent Architect review; Planner is its author,
not its reviewer.

**I1 and its I7 documentation are merged in user-verified PR #53 at
`4904e45b2b4393b86b71de5757fde9232f47ee0f`; their technical reviews passed.**
The supplied current branch is `feat/ontology-sql-persistence`, HEAD
`03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`. The user's
“approved and merged, proceed” authorized **I2's bounded offline artifacts**,
now implemented and technically approved: seven Backend Dev files and four
independently authored Unit Tester files, with final **26 SQL-focused / 146 full
contract / 2 profile tests PASS**, plus validator and whitespace PASS. These are
static/mocked results, not SQL execution. **I2 PR #54 is merged**, per the user;
the final prior summary says its documentation was approved. This records that
supplied closure without inventing new reviewer-specific evidence, commands or
a fresh checkout verification.

Standing user permission allows automatic commit/push/PR at an independently
reviewed and tested checkpoint, with user notification and **no merge**. It
supersedes the old I1 commit prohibition; this plan-only assignment nevertheless
performs no commit/push/PR. **The user now explicitly authorizes bounded I3:
disabled, mock-tested authenticated-boundary contracts for capability
initialization and admitted current/history reads, with injected identity,
policy and certificate-OBO collaborators only.** The four Backend Dev contract modules are now delivered and, per supplied
final dispositions, **APPROVED by Code Reviewer and Architect**, including the
final history-gap and version128 corrections. The four independently authored
Unit Tester files are also **APPROVED by Code Reviewer**, per the user's latest
update: the final history-fixture correction closes the last test finding;
there are **no remaining Code Reviewer blockers across all eight files**.
This approval is separate from Architect conformance and executable validation.
It does not approve this revised plan or the concurrent Docs Writer documents.

Unit Tester independently reports **85 focused / 114 full API / 146 contract
tests PASS**, validator/diff and four test-file whitespace PASS, plus **1 targeted
snapshot-column test PASS**, at an **uncommitted checkout based on HEAD
`03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`**. That base HEAD does not identify
the delivered uncommitted bytes. Two unclosed-SQLite `ResourceWarning`s occurred
in the contract run with no failures; their provenance is not established.
Per the original tester's clarification, all final checks ran **after the final
validated history snapshot fixture and positive gap-provenance fixtures**,
against the then-current working-tree bytes including untracked files. There
were no later test edits or reported implementation changes. These are supplied
independent results, not Planner execution. This assignment updates only the plan; no live
work, I4 implementation or human-gate closure is authorized.

[`ADR 0001`](adr/0001-fabric-sql-ontology-persistence.md) is the **accepted target
decision by user direction**. ADRs 0002–0005 are **technically approved proposals**,
not silently accepted implementation/deployment decisions. Planner's earlier
approval of Architect's ADR 0001/interim architecture remains recorded. Fabric
SQL availability is operator-confirmed; no availability reproof is needed.
Exact private profile, delegated access, platform behavior and operational
readiness remain qualification work, not established capabilities.

The earlier conclusion that no additional offline Checkpoint A implementation
was missing remains limited to that legacy preparation scope. A1/A2 are now
**deferred optional local preparation**, not the next prerequisite or a gate for
SQL design. Do not invent another exporter or automatically establish persistent
SQLite storage. Existing SQLite and hosted synthetic Lakehouse/Gold behavior
remain unchanged pending separately scoped migration.

Prior Architect plan approvals apply to earlier revisions; this revision
requires Architect review. The roadmap
remains the broader backlog, but this user decision and ADR supersede its older
next-step ordering and ontology persistence assumptions. The roadmap is not
edited by this handoff; no human or live gate is closed.

## Scope / Out of scope

### Current scope and authority

- Plan the authorized I3 slice and retain the backlog; this handoff changes
  only `docs/plan.md`, recording delivered I3 and supplied independent evidence.
  No implementation, tests, commands, installs or commits now.
- Inspect existing source and documented evidence, not private operator stores.
- Close S1–S6 documentation using the supplied final review dispositions;
  submit this S7 checkpoint update and remaining bounded backlog to Architect.
  Legacy Checkpoint A preparation stays deferred; human expectation acceptance
  remains exclusively human and is not waived by changing storage.
- Include definitions/mappings, governance/releases/pins and managed business
  entity/relationship/evidence records. Preserve the broader discovery,
  multi-workspace/domain, calculation and future native-service objectives;
  Supplier/Part/Program is a design example, not a silent business-scope limit.
- Preserve the ontology PDF and companion HTML as historical artifacts, unchanged.
- Preserve dirty work, published releases, explicit pins, independent metadata
  and data admission, and deterministic fixture-only runtime behavior.
- Preserve all **ten existing untracked agent/design files**, as identified by
  the user. No deletion, move, staging, formatting or adoption into I3. Their
  count/status is supplied, not freshly verified here; implementation starts
  with a read-only inventory and stops on a proposed-file collision.
- Implementation authorization does not authorize sign-in, cloud inspection,
  credentials, inference, grants, consent, publication of live assets or deployment.
  Any unresolved gate below remains blocked, regardless of agent assignment.

### Design completion and decision status (S7)

The following are **user-supplied final review dispositions after corrections**,
not new review findings, test runs or approvals invented by this reconciliation.
Some input headers/handoffs still describe earlier pending re-reviews; they are
historical text, not grounds to reopen completed design. Only this plan changes.

| Artifact / stage | Final technical disposition and attribution | Limit |
| --- | --- | --- |
| S1/S2/S3/S5: [SQL design](architecture/fabric-sql-ontology-design.md) and ADRs [0002](adr/0002-relational-json-ontology-records.md), [0003](adr/0003-explicit-ontology-history-and-atomicity.md), [0004](adr/0004-delegated-ontology-access-and-governed-writes.md), [0005](adr/0005-bounded-ontology-migration-and-recovery.md) | **Completed; APPROVED by Planner and Backend Dev after corrections**, as supplied in this handoff | Architecture authored by Architect; approval is of the design/proposals, not SQL implementation, grants, records policy or live use. ADR 0001 remains accepted; 0002–0005 retain Proposed status until explicit adoption. |
| S4: [API contract](api-contract.md) | **Completed; APPROVED by Backend Dev, Frontend Dev and Planner**, as supplied; token handoff, full strict envelopes, initialization/candidates, history gaps, segment IDs and version128 storage bound addressed | Architect-authored future contract, not implemented `/ontology/v1` routes or authenticated workspace. No developer-readiness or human product sign-off inferred. |
| S6: [validation strategy](architecture/fabric-sql-ontology-validation.md) and link in [testing guide](testing-and-validation.md) | **Completed; APPROVED by Unit Tester and Architect**, as supplied | Matrix/guide review only; **no tests run for this docs design or S7**. Future coverage is not passed evidence. |
| S7: this plan | Previous reconciliation **APPROVED by Architect**, per supplied disposition; this bounded I3 revision awaits independent Architect review | No Planner self-review or automatic approval of this revision. Human scope/security/records/operations gates remain open. |

Documentation completion does not close design §12's human/qualification
questions. A later docs-only reconciliation (I7) can update stale status prose
and roadmap ordering with this attribution; I1's I7 work and I2 PR #54 are merged,
and the final prior summary reports I2 docs approved. It must not change Proposed to
Accepted without explicit adoption authority or invent retention/developer
readiness approvals. Authorization to implement a bounded technical proposal is
not blanket ADR adoption, human policy approval or permission for live use.

**Private environment boundary:** workspace `ontology` is user-reported; supplied
database display name `ontology_catalog` is confirmed by the user, not discovered
by Planner. Exact host, generated `InitialCatalog`, supplied connection and
credentials remain outside source documentation in operator-controlled private
configuration. The database was **not connected to or modified** by this work.

**Historical authoring limitation:** at original plan creation, Planner had no
command-execution tool and could not collect status, HEAD or diffs. The original
handoff created only this plan and performed no cleanup, source/test edits,
installation, tests or operator export. That limitation is historical, not a
current P0 blocker: Unit Tester subsequently independently inventoried branch
`docs/ontology-progress-roadmap` at validation-time HEAD
`8cdc1a2304ec9b8c64350e3a09df3141a53c2bc3`, preserving existing dirty work.
This revision records the supplied downstream dispositions, not a fresh Planner
execution or guarantee that the checkout has remained unchanged.

### Repository boundaries

| Track | Existing paths | This handoff |
| --- | --- | --- |
| Isolated frontend | `ontology/web/src/`, browser suites in `ontology/web/tests/` | No I3 changes; Frontend Dev reviews contract compatibility only. Future optional I5 remains separate |
| Isolated API/backend | `ontology/api/`, `ontology/publication.py`, `ontology/local_catalog.py`, `ontology/local_tools.py`, `ontology/async_planning.py`, `ontology/planning_sdk/`, `ontology/adapters/`, `ontology/contracts/`, `ontology/sql_*.py`, `ontology/migrations/` | I1/I2 merged; I3 is limited to the new API contract modules/tests named below, with no SQL, SQLite or existing route wiring |
| Offline preparation | `ontology/planning_evidence.py`, `ontology/prepare_planning_evidence.py`, `ontology/contracts/` | Already implemented; controlled use, not replacement |
| Hosted application | `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`, `foundry/tools/` | Separate, unchanged; later integration needs its own scope |
| Data and infrastructure | `fabric/notebooks/`, `infra/bicep/` | No notebook writes, provisioning or deployment |
| Documentation | `docs/plan.md`; ADR, roadmap and architecture are read-only inputs here | Only plan edited by Planner; Docs Writer concurrently owns README/roadmap. Both documentation outputs await Architect/evidence review; no approval is preclaimed |

No replacement `frontend/` or `backend/` tree. No hosted requirements/root
environment migration. Optional graph gestures, broader language support,
new domains, additional adapters and MCP transport are not prerequisites to
I1. I1's merged core and I2's bounded offline implementation are recorded below;
I3 alone is authorized and delivered within the disabled mock-only bounds below;
I4 and later implementation still require separate authorization. This task
performs no implementation. I2 DDL and
manifest artifacts have been authored **but never
executed**; no DDL runner, SQL driver, network connection, store activation or
actual database use by API/UI is delivered. DDL execution, persistent SQLite
setup, data migration, hosted changes and infrastructure/live operations remain
out of scope. I1/I2 offline preparation does not depend on A1/A2 or a live-model
permit. Live qualification, migration and cutover have distinct later gates.

### Completed versus pending evidence

“Implemented” below is supported by original source inspection and subsequent
reported independent validation. Results apply to their validation-time
checkout, not a fresh Planner run or certification of today's dirty checkout.

| Backlog slice | Existing evidence | Disposition |
| --- | --- | --- |
| Catalog validation, local lifecycle, authoring, assignments | `ontology/contracts/validate.py`; `ontology/publication.py` exposes draft/copy/review/publish/retire/assign/resolve operations; `ontology/api/app.py` exposes local lifecycle and pin routes; `ontology/web/src/Authoring.tsx`, `DefinitionCreation.tsx`, `Diagram.tsx`, `UseCaseAssignments.tsx`; existing contract/API/browser suites | Implemented locally; not authenticated governance or production storage |
| Pinned discovery, context, fixture execution and review UI | `ontology/local_tools.py`; API tool routes; inspected `ToolWalkthrough.tsx` and `MockPlanning.tsx` separate review from execution and gate displayed state by pin | Implemented; curated fixtures, not Fabric inventory or evidence-backed model answers |
| Shared bounded planning and Government SDK library | `ontology/async_planning.py`, `mock_planning.py`, `planning_sdk/adapter.py`, `planning.py`, `qualification.py`; roadmap PRs #42–#49 | Implemented under mocks; no qualified live path or SDK workspace mode |
| Proposed acceptance corpus, mock permit, durable ledger | `ontology/contracts/fixtures/planning-acceptance.corpus.json` retains `review_status: proposed` and `scope: local-mocked-sdk-only`; inspected `qualification_run.py` accepts only draft/mock-authorized permits; `run_ledger.py`; SDK test suites | Implemented mock-only; human expectations, live permits and real usage evidence pending |
| Offline Checkpoint A preparation | Inspected `planning_evidence.py` and CLI: explicit existing store, `mode=rw`, reserved transaction, exact published synthetic pin checks, discovery/context-only projections, six canonical inputs, full release/corpus fingerprints, no-clobber export, sanitized receipt and errors. `contracts/test_planning_evidence.py` contains 13 focused tests including CLI/network guards, drift, durability and unchanged-store checks | Implemented; no operator export, current hash, existing persistent pin or human review established |
| Historical validation | Roadmap PR #51 baseline reports 49 SDK, 74 contract, 29 API and 12 focused browser passes plus seven PR checks. The earlier preparation handoff reported 13 focused / 87 contract / 29 API passes, with API then predating a diagnostic-only change and no SDK rerun at that stage | Historical baselines only; superseded for P0/T1 disposition by the independent validation below |
| P0/T1 independent validation | Unit Tester independently inventoried the branch/HEAD above and preserved dirty work; 13 focused and 87 full contract tests, catalog validator and diff check PASS. Independent Code Reviewer APPROVED preparation implementation/tests/README and reported 29 API and 49 mocked SDK tests PASS | P0 and T1 completed at validation time; not human acceptance or a guarantee of unchanged checkout |
| F1 browser validation | User reports “35 tests passed” after `npm --prefix ontology/web test`; Chromium system dependencies were initially missing and the user installed them | User-reported browser validation, not agent-observed; no human acceptance or fresh checkout guarantee |
| I1 implementation and historical I6 validation | Historical branch `feat/ontology-operational-core`, PR #52 baseline `aec56324792e6f38c67282b29e0673dd974290fb`. Backend Dev authored `ontology/contracts/operational-direct-dependency.schema.json`, `ontology/operational_records.py`, `ontology/operational_history.py`, `ontology/operational_example.py`; Unit Tester authored `ontology/contracts/test_operational_records.py` and `ontology/contracts/test_operational_history.py`. Unit Tester independently observed final **33 focused / 120 full contract tests PASS**, catalog validator PASS, diff check PASS and whitespace checks for 16 untracked files PASS. Code Reviewer **APPROVED all six files** after exact roles/type and oversized-integer fixes; Architect **APPROVED I1 design conformance**. I1 subsequently merged in user-verified PR #53 at `4904e45b2b4393b86b71de5757fde9232f47ee0f` | Historical I1 results, not I2 counts or fresh Planner execution. Code Reviewer did not execute I1 validation. Proposed row contract remains synthetic, not approved business policy. I1 delivered no SQL connection or SQL artifacts. |
| I7 I1 documentation | I1 README/roadmap reconciliation merged with I1 in user-verified PR #53; supplied technical reviews already passed | Complete for I1; old pending-I1-docs-review and commit prohibitions are superseded. No review of current I2 docs is inferred. |
| I2 implementation | Current branch `feat/ontology-sql-persistence`, per user. Backend Dev authored seven files: `ontology/sql_contract.py`, `ontology/sql_repository.py`, `ontology/sql_rehearsal.py`, `ontology/sql_migrations.py`, `ontology/adapters/sql_profile.py`, `ontology/migrations/0001_i2_direct_dependency.sql` and `ontology/migrations/0001_i2_direct_dependency.manifest.json`. Architect conformance **APPROVED after three dependency fixes**; Code Reviewer **APPROVED all 11 implementation/test files after the UUID ordering fix** | Implemented disabled library and artifact slice, not future-only design. Injected synthetic SQL collaborators, pure reconciliation and artifact/retained-reader checks; no driver/DDL runner/network/store activation or API/UI database use. Migration artifacts authored **never executed**. Technical approval does not adopt all ADR proposals or approve policy/live use. |
| I6 I2 validation | Unit Tester independently authored `ontology/contracts/test_sql_repository.py`, `ontology/contracts/test_sql_migrations.py`, `ontology/contracts/test_sql_rehearsal.py` and `ontology/adapters/test_sql_profile.py`. Supplied final results: **26 SQL-focused / 146 full contract / 2 profile tests PASS**, catalog validator PASS and whitespace PASS | Independent static/mocked evidence, not actual SQL constraints, locking, permissions, OBO, migration execution or recovery proof. Planner ran no commands; Unit Tester owns exact command/checkout evidence. |
| I7 I2 documentation / checkpoint | User reports I2 PR #54 merged; final prior summary says docs approved; existing independent I2 code/conformance approvals above retained | Prior I2 closure is supplied, not newly reviewed here. No new reviewer-specific docs disposition is inferred. This handoff edits neither README nor roadmap. |
| I3 Backend delivery / conformance | Backend Dev authored `ontology/api/authenticated_contract.py`, `authenticated_boundary.py`, `authenticated_reads.py`, `authenticated_http.py`. User supplies final **Code Reviewer APPROVED** and **Architect APPROVED**, including final gaps/version128 corrections | Delivered disabled thirteen-GET contracts and injected collaborators only; no runtime mount, activation, real authentication, SQL integration, network, mutation, UI or hosted change. These approvals do not approve this plan or concurrent docs. |
| I3 independent tests / final code review | Unit Tester authored `ontology/api/test_authenticated_contract.py`, `test_authenticated_boundary.py`, `test_authenticated_reads.py`, `test_authenticated_http.py`. Latest user update: **Code Reviewer APPROVED all eight implementation/test files**, final history fixture closes last finding, **no remaining blockers** | Supersedes the earlier pending reads-fixture static delta review. Separate from Architect's Backend conformance approval and the validation results below; no invented Architect test/docs approval. |
| I3-T1 independent execution | At an uncommitted checkout based on HEAD `03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`, Unit Tester reports **85 focused / 114 full API / 146 full contract PASS**, catalog validator/diff and four test-file whitespace PASS; targeted snapshot-column **1 PASS** | Overlapping suites, not additive totals. Two contract unclosed-SQLite `ResourceWarning`s, no failures; no proven warning provenance. Base HEAD is not an immutable delivered-tree fingerprint. No Planner execution, fresh profile/browser/hosted run or live qualification is claimed. |
| I3 documentation checkpoint | Planner updates only this file; Docs Writer concurrently owns README/roadmap | **Awaiting Architect/evidence review**, not self-approved, merged or fully closed. No I4, activation or live/human gate authorization follows. |
| Roadmap A–H | Roadmap checkboxes remain unchecked; architecture readiness table records all live decision rows pending | Pending human/readiness/integration/operational work, not permission to execute |

## Tasks table

Assignments name accountable role-agents, not running subagents or invented
people. Architect is the independent technical reviewer; Planner does not review
this plan. Human roles must be filled by the user before their gates can close.
Every row names both an owner and reviewer; agent review never substitutes for
human authorization.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| S1 | **Completed documentation:** component/physical schema, authoritative JSON and normalized projections, source-qualified identities, managed entities/relationships/evidence and schema evolution in the SQL design and proposed ADR 0002. | Owner: Architect; reviewers: Planner and Backend Dev, APPROVED per supplied final disposition | ADR 0001 | **Given** the full managed-record scope, **when** the corrected design was reviewed, **then** representations, keys/constraints, external authority and evidence flow were documented without code/DDL or restricting scope to Supplier/Part/Program. Human domain approval remains separate. |
| S2 | **Completed documentation:** explicit revisions, effective/recorded time, immutable releases/pins, atomic audit/receipts, generation and recovery fence; proposed ADR 0003. | Owner: Architect; reviewers: Planner and Backend Dev, APPROVED per supplied final disposition | S1 | **Given** the schema/history requirements, **when** reviewed, **then** clocks, transaction boundaries, as-of/gap semantics, stale-context rejection and tampering limits were specified without claiming qualified SQL features or approved retention policy. |
| S3 | **Completed documentation:** Government identity, current admission, mandatory read OBO and proposed delegated governed writes; proposed ADR 0004. | Owner: Architect; reviewers: Planner and Backend Dev, APPROVED per supplied final disposition | S1, S2 | **Given** confirmed SQL availability, **when** reviewed, **then** exact private-profile qualification and separate metadata/data admission were specified, mock actors gained no authority and no MI/SP SQL fallback or approved grants were inferred. |
| S4 | **Completed documentation:** `docs/api-contract.md`, future `/ontology/v1` strict envelopes, initialization/candidates, token handoff, history gaps/segments, version128 bound and workspace compatibility. | Owner: Architect; reviewers: Backend Dev, Frontend Dev and Planner, APPROVED per supplied final disposition | S1–S3 | **Given** the corrected contract, **when** independently reviewed, **then** exact context handoff, explicit review/separate execution, current-admission history and dirty/conflict handling were specified without implementation, prototype promotion or human product sign-off. |
| S5 | **Completed documentation:** bounded migration/reconciliation, explicit missing history, freeze/cutover/rollback and independent authority recovery; proposed ADR 0005. | Owner: Architect; reviewers: Planner and Backend Dev, APPROVED per supplied final disposition | S1–S3 | **Given** known legacy boundaries, **when** reviewed, **then** IDs/revisions/hashes/mock provenance and recovery gates were preserved, unavailable history was not invented and no data move or hosted Gold/SQLite change occurred. |
| S6 | **Completed documentation:** SQL validation strategy/matrix and testing-guide link; mocked C/A/K/D/W versus separately approved Q/S/R/H evidence. | Owner: S6 document author (not reassigned here); reviewers: Unit Tester and Architect, APPROVED per supplied final disposition | S1–S5 | **Given** the corrected design/API inputs, **when** the matrix and guide link were reviewed, **then** future coverage/owners/commands and separate real-SQL gates were recorded; no test execution or human acceptance was claimed. |
| S7 | **Previous reconciliation APPROVED by Architect**, per supplied disposition; this delivered-I3 documentation/evidence revision returns for the same Architect re-review after requested corrections. | Owner: Planner (original plan author); reviewer: Architect; Unit Tester owns supplied execution evidence; human scope/security authorization remains separate | S1–S6; merged I1/I2; explicitly authorized delivered I3 and supplied independent dispositions | **Given** merged I1/I7 and I2 PR #54 with supplied docs closure, explicit subsequent I3 authorization, approved I3 Backend conformance/all-eight-file Code Reviewer disposition and final Unit Tester evidence, **when** Architect re-reviews this update, **then** delivered disabled I3 and the current pending plan/concurrent README/roadmap documentation review are explicit. Validation follows the final fixture corrections; no I4, activation or human/live gate authority follows. Prior approval is not extended to this revision; Planner does not review its own plan. |

### Isolated implementation status and next bounded work

**I1/I7 and I2 PR #54 are merged; I2 implementation, technical reviews,
I6 validation and supplied I7 documentation closure are complete.** I2's
authorization alone did not authorize I3; the user's **subsequent explicit
bounded I3 authorization did**. That disabled mock-only I3 is now delivered:
four Backend modules have Code Reviewer/Architect approval, all eight
implementation/test files have final Code Reviewer approval with no blockers,
and Unit Tester's final results follow the final validated history snapshot
and positive gap-provenance fixtures.

**Next bounded work: the same Architect independently re-reviews this corrected
delivered-I3 plan/evidence checkpoint; concurrent Docs Writer README/roadmap
await Architect/evidence review.** Resolve specific documentation/evidence
findings, not another implementation assignment or broad design phase.
No current documentation approval is preclaimed. Standing checkpoint permission
remains subject to independent review/testing and permits commit/push/PR with
notification, never merge; this task-specific plan-only assignment performs
none of those actions. I4 and all activation/human/live gates remain
separately unauthorized.

No A1/A2 export, persistent SQLite setup, live SQL/model permit or additional
architecture document was an I2 prerequisite. Existing SQL repository/test and
migration artifacts must not be described as unimplemented; equally, they do
not establish a runnable SQL store, migration runner or authenticated route.
Later additions stay under `ontology/`, HTTP under `ontology/api/`, contracts
under `ontology/contracts/` and transport under `ontology/adapters/`. Do not
implement SQL inside the legacy SQLite prototype.
Each implementation package requires I6 and I7 before being declared complete;
dependency arrows below refer to reviewed outputs, not untested developer claims.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| I1 | **Merged and technically approved**, with I7 I1 docs, in user-verified PR #53 at `4904e45b2b4393b86b71de5757fde9232f47ee0f`. Code Reviewer approved all six files after fixes; Architect conformance approved. Offline managed-record core covers one synthetic direct-dependency consistency group only. | Owner: Backend Dev; reviewers: Code Reviewer and Architect, APPROVED per supplied dispositions; Unit Tester via I6; human domain owner retains business approval | Prior approved S7 and bounded I1 assignment; I6 and I7 complete for I1 | **Given** synthetic baseline quantity 2 at checkpoint 10 and linked correction to 3 at 25, **when** the pure core is exercised through injected collaborators, **then** old/new as-of selections differ correctly, composite keys/released-source declarations are required and stale generation/revision, gaps and audit failures fail closed. Schema 1.0.0 and SQLite/fixture defaults remain unchanged. Historical I6 evidence and merged I7 close this bounded offline slice only, not business policy or SQL readiness. |
| I2 | **Merged PR #54 per user; implemented disabled offline SQL persistence/artifact slice.** Seven Backend Dev and four independent Unit Tester files listed above; prior summary reports docs approved. Unsupported operations are refused. | Owner: Backend Dev; retained reviewers: Architect conformance APPROVED after three dependency fixes, Code Reviewer all 11 files APPROVED after UUID ordering fix; Unit Tester via I6 | Merged reviewed I1 and user's bounded offline I2 authorization | **Given** required group/catalog/release/assignment/binding/history/audit/receipt dependencies, **when** injected clients simulate success/conflict/failure, **then** canonical clocks/hashes, generation, atomicity and closed operations remain enforced. Reconciliation preserves keys/counts/gaps/mock origins. Artifacts authored **never executed**; no DDL runner/driver/network/API/UI database use or persistent SQLite setup. Mocks and merge do not establish platform behavior, ADR adoption or live approval. |
| I3 | **Delivered user-authorized disabled, mock-only authenticated-boundary contracts.** Four Backend modules and four independent Unit Tester files; no runtime mount, actual authentication integration or SQL adapter. Documentation checkpoint remains pending. | Owner: Backend Dev; Code Reviewer all eight files APPROVED; Architect Backend conformance APPROVED; Unit Tester owns validation; Frontend Dev compatibility disposition not supplied | Merged I2 PR #54; S4; bounded I3 authorization and supplied independent dispositions | **Given** explicit mock-only construction and admitted selectors, **when** initialization/current/history reads or injected failures run, **then** the thirteen-read allowlist, ordered identity/current-policy/certificate-OBO/fence/audit checks and bounded safe responses hold under mocks. Report 85/114/146 and targeted 1 PASS as Unit Tester evidence only; no credentials, network, SQL, mutations or existing runtime changes. Plan/concurrent docs await review; activation requires separate human authority and L1/L2 as applicable. |
| I4 | **Bounded business-evidence integration**, not catalog-only persistence or a general graph executor. Connect the isolated resolver/adapter to the exact registered synthetic direct-dependency operation using `ontology/local_catalog.py`, `ontology/local_tools.py` and `ontology/adapters/delegated_sql.py` boundaries; preserve fixture routes as fixtures. No models or hosted agents. | Owner: Backend Dev; reviewers: Code Reviewer and Architect; human domain/data owner reviews oracle; Unit Tester via I6 | Reviewed I2/I3; explicit I4 authorization and domain-owned first row contract/scenario decision | **Given** explicit source selection and reviewed exact pin/binding, **when** resolving/executing through injected SQL, **then** require release hash, assignment/binding revisions, dataset/snapshot UIDs/manifests and released date/dataset/calculation declarations at resolution and final delivery. Scope SQL and recheck returned evidence, cap at 200 rows/16 columns, reject conflicting/overflow facts, distinguish denied/empty/unsupported/failure, and emit provenance/gaps. Rebind/revoke/retire/withdraw/fence invalidates context without retry/latest/default/fixture fallback. Baseline/correction known answers use the fixed 2026-12-01 scenario; no live business read is enabled. |
| I5 | **Optional isolated inspection/history UI slice** in `ontology/web/src/api.ts`, `App.tsx`, `Authoring.tsx`, `UseCaseAssignments.tsx`, `ToolWalkthrough.tsx` and sibling components as affected. Implement future-client mode deliberately, without repurposing the mock actor selector. Scope to initialization, explicit selection and read-only history/provenance before separately authorizing new governed-write UX. | Owner: Frontend Dev; reviewers: Code Reviewer, Backend Dev for contract and Architect; Unit Tester owns Playwright via I6 | Reviewed I3; I4 if evidence walkthrough included; explicit I5 authorization | **Given** bounded admitted capabilities/candidates and historical segments, **when** selection, conflict, generation/session change, cancellation or denial occurs, **then** preserve dirty inputs until confirmed discard, clear stale context/tokens/answers and never execute history, auto-bind a candidate, retry or fall back to fixtures. Render gaps/provenance and untrusted text safely; keep explicit plan review separate from execution and pending locks consistent. Existing loopback UI/default fixture mode is preserved; no hosting or live sign-in is authorized. |
| I6 | **Completed I1/I2 technical validation, retained as historical evidence.** I1: 33 focused / 120 full contracts. I2: **26 SQL-focused / 146 full contract / 2 profile tests PASS**, validator/whitespace PASS. Delivered I3's separate 85/114/146 and targeted 1 PASS evidence is in I3-T1. | Owner: Unit Tester; reviewers: Code Reviewer and Architect | Supplied independent results and final fixes | **Given** validation-time evidence, **when** reporting status, **then** retain separate checkout/count attribution and the two I3 contract warnings without proven provenance; never attribute execution to Planner. Mocks establish no real SQL/OBO/permissions/restore behavior; L1/L2 remain open. No fresh profile/browser/hosted run is claimed. |
| I7 | **I1 and I2 checkpoint documentation closed per supplied history.** I2 PR #54 merged; final prior summary says docs approved. I3-D1 plan and concurrent Docs Writer README/roadmap await Architect/evidence review. | Owner: Docs Writer for concurrent README/roadmap; Planner for this file; Architect independently reviews docs/plan | Supplied prior closure and retained I3 code/conformance/test evidence | **Given** the supplied closure and delivered I3, **when** recording status, **then** preserve attribution without inventing current docs approval, merge, fresh validation or live capability. Accepted ADR 0001, Proposed ADRs 0002–0005 and human/live gates remain distinct. |
| L1 | **Later separately approved live schema and identity/SQL qualification.** Human-authorized synthetic target execution only after reviewed disabled artifacts and independently reviewed harness. Separate permits must name schema execution, reads/writes, OBO intended-user allow/deny, direct-client deny, fault injection and cleanup. | Owner: Human SQL/identity operator supported by Backend Dev; evidence owner: Unit Tester; reviewers: Architect and human security/data/operations owners | Reviewed I2/I3 and I6/I7 for selected scope; explicit private profile/target/users/permissions/window/limits; human policy decisions applicable to that scope | **Given** a valid scoped permit, **when** approved migration artifacts and harness execute on that target, **then** independently qualify actual types/collation/FKs/JSON/routines, transaction locking/atomicity/generation/receipt uncertainty, certificate OBO/TLS and current-policy allow/deny without service identity fallback. Record actual results separately from mocks; unresolved routine actor binding, audit/journal/fence or permissions blocks activation. Until authorized, database remains unconnected/unmodified by this work; no runnable live commands are invented here. |
| L2 | **Later separately approved migration/recovery rehearsal and isolated cutover**, not automatic follow-on to L1. Inventory only authorized actual inputs; reconcile hashes/history gaps, freeze and rollback, backup/artifact custody and complete independent authority journal/fence through trusted watermark. Hosted migration excluded. | Owner: Human data/operations operator supported by Backend Dev; evidence owner: Unit Tester; reviewers: Architect and human security/records/release owners | L1 accepted for exact scope; reviewed I4/I6/I7 if evidence included; explicit source/migration/restore/cutover permits; approved retention/holds, RPO/RTO, freeze/rollback and recovery owners | **Given** an authorized manifest and quarantined destination, **when** rehearsal/restore and cutover checks run, **then** IDs/revisions/releases/pins/receipts/mock provenance reconcile, missing history remains explicit and all authority changes/restrictions are replayed before reopening with a new generation. Fresh tokens cannot resurrect revoked access; unresolved tail/intent/policy keeps routes fenced. Human acceptance and separate enablement approval precede isolated routing; no silent dual-write, source deletion, Gold replacement, deployment or live inference follows. |

**Review gates:** Code Reviewer must independently approve each implementation
and test diff; Unit Tester independently owns executable validation; Architect
reviews technical conformance; designated documentation reviewers approve docs.
L1 exclusively denotes live schema and identity/SQL qualification: I3's activation
gate, I6's live SQL qualification boundary and L2's prerequisite refer to that
task, not the optional expansion triage task EXP-TRIAGE.
None substitutes for human authorization or SQL/security/recovery qualification.
I1 and I2 PR #54 are merged per supplied history. Prior code/conformance
approvals and reported I2 docs approval do not approve this revised plan or
concurrent I3 documentation. Delivered I3 Backend conformance and all-eight-file
Code Reviewer approvals are recorded separately above. Standing checkpoint
commit/push/PR permission is not permission
to merge, expand beyond bounded I3 or perform live work. This assignment makes
no commit, push or PR and runs no tests.

### Delivered I3 boundary (checkpoint submitted for independent Architect review)

This section records the delivered bounded contracts, not production
authentication or security-owner approval. Backend implementation has the
supplied Code Reviewer and Architect approvals; all eight code/test files have
final Code Reviewer approval. This evidence/status revision awaits Architect
review independently. Material expansion of the file/interface/route allowlist
still returns for scope review.

#### File allowlist and tasks

All eight delivered implementation/test files are additions under the existing
isolated API tree, not future uncreated destinations. They use sibling
imports/test discovery conventions already in the repository.
No dependency/lockfile changes or new extras are needed. Do not edit
`ontology/api/app.py`, `ontology/api/test_app.py`, `ontology/api/mock_planner.py`,
`ontology/local_api.py`, `ontology/sql_*.py`, profile/adapter code, migrations,
publication storage, web, hosted, notebooks or infrastructure. In particular,
I2's `CurrentAdmission`, `AuthorityFence`, `SqlDependencies` and
`SqlHistoryRepository` remain unchanged; synthetic `actor_ref` is not an
authenticated principal and cannot be relabeled as one.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| I3-B1 | **Delivered** `ontology/api/authenticated_contract.py`: strict read/error envelopes, selectors and immutable contract records; retained JSON Schema authority. | Backend Dev; Code Reviewer and Architect APPROVED, including final version128 corrections | Authorized I3; S4 | **Given** synthetic descriptors/selectors/responses, **when** validated, **then** required/nullable members, safe integers, canonical UUID/hash/time and version128 bounds hold; invalid/coerced/mixed inputs fail safely. No mutation, execution-context or grant envelope is introduced. |
| I3-B2 | **Delivered** `ontology/api/authenticated_boundary.py`: injected identity/current-policy/certificate-OBO/fence/audit/cursor orchestration and dependency records. | Backend Dev; Code Reviewer and Architect APPROVED | I3-B1 | **Given** injected spies/fakes, **when** identity, admission, delegation, audit, cleanup or fence fails/changes, **then** buffered success is suppressed, no forbidden later calls occur and request-local resources close. No real token verifier, certificate retrieval, credential chain or hosted helper wiring is delivered. |
| I3-B3 | **Delivered** `ontology/api/authenticated_reads.py`: admitted synthetic snapshots, bounded pages, current/historical projections and target-attributed gaps. | Backend Dev; Code Reviewer and Architect APPROVED, including final gap corrections | I3-B1, I3-B2 | **Given** one selected stamp and separately current status, **when** reading/continuing, **then** admit complete target/linked-input and gap closures, validate exact hashes/lineage and registered source snapshot column, preserve truthful gaps/segment numbers and reject overflow/drift without fallback. No I2/SQLite/live reader is invoked. |
| I3-B4 | **Delivered** `ontology/api/authenticated_http.py`: default-empty `create_authenticated_router`, explicit `AuthenticatedHttpGuard` and injected `TransportInspector`. | Backend Dev; Code Reviewer and Architect APPROVED | I3-B1–B3 | **Given** default construction, **when** inspected, **then** no routes/mount/side effects exist. **Given** an explicitly enabled ephemeral test app with outer guard, **when** thirteen GETs or hostile/unsupported operations arrive, **then** strict transport/selector checks and bounded S4 headers/errors apply, including 404/405; mutations/tools/context routes and existing-runtime changes remain absent. |
| I3-T1 | **Delivered independent tests** in `ontology/api/test_authenticated_contract.py`, `test_authenticated_boundary.py`, `test_authenticated_reads.py`, `test_authenticated_http.py`; independent execution reported below. | Unit Tester, independent of Backend Dev; final Code Reviewer APPROVED all four tests, no remaining blockers; Architect test/evidence disposition not preclaimed | I3-B1–B4; supplied final test-fixture correction/review | **Given** the uncommitted validation checkout based on HEAD `03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`, **when** reporting Unit Tester results, **then** retain 85 focused / 114 full API / 146 contracts PASS, validator/diff/four test whitespace PASS and targeted snapshot-column 1 PASS, separately from approvals. Note two contract SQLite ResourceWarnings with no failures or proven provenance; no Planner rerun or live guarantee. Final history-fixture review is approved, not pending. |
| I3-F0 | Read-only frontend compatibility review; no changes to `ontology/web/src/` or browser suites. | Frontend Dev; reviewer: Architect | I3-B1, I3-B4 | **Given** the S4 subset and disabled factory, **when** reviewed, **then** initialization, selectors, nullable history/error fields and contract marker are usable by a future deliberate client; the current mock client is not repointed and no UI/Playwright implementation scope is inferred. |
| I3-D1 | **Checkpoint authored, awaiting review:** update only I3 status/evidence in `docs/plan.md`; Docs Writer concurrently owns README/roadmap. | Planner for plan; Docs Writer for concurrent docs; reviewers: Architect and Unit Tester for evidence | I3-T1; supplied Backend/all-eight Code Reviewer and Architect Backend dispositions; I3-F0 disposition remains unsupplied | **Given** supplied implementation/review/test results, **when** reconciling this checkpoint, **then** keep validation, code approval and Architect conformance separate, record limits/warnings and pending documentation review without self-approval. Preserve unrelated work and state no mount/activation/live auth/SQL/network/UI/mutation/hosted changes, I4 authorization or human/live gate closure. |

#### Closed read surface

Paths are relative to `/ontology/v1` **only inside the test-mounted router**.
No production/local launcher mounts it. These thirteen GET patterns are the
complete allowlist, not permission to implement all of S4:

| GET path | S4 response / selectors admitted by this slice |
| --- | --- |
| `/capabilities` | Capabilities; no query/body; exact proposal marker/mode; `registered_tools=[]`. |
| `/catalogs` | Page[CatalogCapability]; currently admitted handles only; actions limited to `read`/`history`. |
| `/use-cases` | Page[UseCaseCapability]; currently admitted handles only; actions limited to `read`/`history`. |
| `/catalog-schema` | SchemaView; configured/registered retained schema version only, no environment/schema discovery. |
| `/catalogs/{id}/versions` | Page[VersionSummary]; current or paired generation/checkpoint, stable string/UID order. |
| `/catalogs/{id}/versions/{v}` | CatalogView; current or paired historical selector, exact version, no latest/default. |
| `/catalogs/{id}/versions/{v}/history` | Page[HistoryEvent]; current history admission, real synthetic SQL-event-shaped fixtures only. |
| `/use-cases/{id}/assignment` | AssignmentView; current or paired historical selector, explicit null/retained revision semantics. |
| `/use-cases/{id}/history` | Page[HistoryEvent]; admit each prior/new target separately now. |
| `/use-cases/{id}/sources/{source_id}/binding` | BindingView; current or paired historical selector; inspection reference, never execution context. |
| `/use-cases/{id}/sources/{source_id}/binding/history` | Page[HistoryEvent]; target/source/history admission, no execution token. |
| `/records/{uid}` | RecordView; explicit timeline or sealed-dataset selector from S4 §8.1; no selectorless current/latest record. |
| `/records/{uid}/history` | Page[RecordRevisionSummary]; registered I1 direct-dependency synthetic records only. |

Current aggregate reads capture one committed stamp. Historical selectors are
paired `store_generation`/`checkpoint`; record selectors also require
`effective_at`, with dataset UID/hash both present or both absent. History reads
are inspection-only. Current nonhistory page completeness is complete/[] only
when truthful for the admitted query. Apply S4's inspection flags to each DTO;
no boolean can confer execution permission. Cross-generation history is not
implemented: an admitted unavailable old-generation mapping yields safe 410,
never reinterpretation under the current generation.

Excluded even in the test mount: `/identity`, published-document convenience
routes, binding candidates, receipt lookup, all writes/lifecycle/admin/import/
recovery routes, tools/planning/query/execute endpoints and execution-context
tokens. Unsupported registered-format/operation cases fail explicitly; do not
invent synthetic success for an unimplemented S4 branch. Fixtures can include
catalogs and null assignments/bindings without seeding a store. Operational
fixtures stay limited to I1's registered group; no generic graph expansion.

#### Protected collaborator/interface design

The following are delivered **internal interfaces**, not real authentication
implementations or approved production security integrations. Their Backend
implementation has the supplied technical approvals; this table is a contract
summary, not application code or a new approval.
All dependencies are explicitly constructor-injected, immutable where possible,
with no environment/file discovery or defaults to a real client.

| Interface / record | Delivered mock-only contract |
| --- | --- |
| `BoundarySettings` | One explicit tenant/workspace, Government issuer/authority, API audience, approved client IDs, delegated `access_as_user` scope, HTTPS origin/Host allowlists, existing `GovernmentDatabaseProfile` plus exact protected host/database allowlist, version-pinned certificate reference, schema/format registry, time/size limits. Validate authority/scope/TLS via the existing pure profile validator; never expose protected settings or accept request overrides. No real private values in fixtures. |
| `ApiTokenVerifier.verify` | Inputs: secret bearer assertion, protected identity requirements, injected current UTC time/deadline. Result: `VerifiedCaller` containing canonical tenant-local `tenant_id`, `oid`, approved client, delegated scopes and assertion expiry only after mocked signature/key/issuer/audience/time/delegated checks. Invalid/app-only/missing oid or mismatches raise fixed auth failures. Do not parse a browser-supplied principal into a trusted record or implement real cryptographic verification here. |
| `CurrentPolicy.load` / `admit` / `recheck` | `load(VerifiedCaller, workspace)` returns an immutable current `PolicySnapshot` with opaque policy epoch/subject binding, or denies. `admit(snapshot, ReadIntent, TargetDescriptor)` returns admitted safe projection/actor-disclosure decision or denies; require independent metadata/history/source/all-required-program scopes as applicable, including linked inputs. `recheck(caller, snapshot, admitted-target-set)` confirms the same current epoch and permissions before delivery. No role/program lists in wire responses; no catalog or model grants. |
| `ReadIntent` / `TargetDescriptor` | Closed operation enum for the thirteen GET patterns plus validated resource IDs/selectors/page state. Server registry supplies tenant/workspace, source/release/contract and target scope descriptors; path IDs are lookup keys, never grants, profiles or SQL. Descriptor lookup occurs inside the admitted synthetic snapshot and is existence-hidden on denial. Unsupported contract variants deny before payload disclosure. |
| `CertificateObo.acquire` / `DelegationLease` | Inputs: verified caller, same request's secret assertion, current policy snapshot, protected profile, version-pinned certificate reference and deadline. Result: async-context-managed synthetic lease bound to subject/tenant, exact Government SQL scope/profile and certificate version, with expiry. Reauth/denial/unavailability are distinct fixed failures; no service/MI/SP/password/CLI fallback. Secret material is repr-hidden, never serialized or passed to policy/cursor/audit. Cleanup on all paths; no certificate retrieval, MSAL/SDK client or token acquisition implementation. |
| `ReadAuthority.check` | Inputs: admitted caller/policy epoch and optional expected generation. Result: immutable `AuthoritySnapshot` with current generation, independent trusted watermark/fence revision and clear status only if no unresolved recovery/journal tail or intent. Verify again against the captured authority before response; missing/stale/fenced authority denies all initialization/reads. An injected mock is not proof of durable independent authority. No prepare/acknowledge or recovery mutations. |
| `SyntheticReadFactory.open` / `ReadSnapshot` | Inputs: explicit mock-only permit, caller subject binding, policy snapshot, authority snapshot, delegation lease, validated read intent and deadline. Return context-managed read-only immutable snapshot exposing stamp, protected descriptors and bounded typed projections for the closed operations. The snapshot pins all selected catalog/record/assignment/binding states at one checkpoint and supplies separate current status for final checks. It is an injected in-memory fake only; no SQL strings/client/session, file store, I2 adapter or production implementation. Close on all paths; no writes/commit API. |
| `ReadSnapshot` / `Candidate` / `Projection` / `ReadBatch` | Async `root`, `describe`, `candidates`, `project`, `status_at`, `recheck`; committed `stamp` and separately current `current_status`. Descriptor-only candidates precede admitted payload/proof bytes. Selected historical status is distinct from current publication/assignment/binding/dataset state. Batches contain bounded ordered candidates, completeness, gaps and protected gap attribution; projections contain canonical payload and retained release/group/change artifacts, not arbitrary trusted metadata. |
| `GapProvenance` | Binds each page gap to its protected target, operation, canonical route, normalized query, stamp, policy epoch and limit. Independently admit that target's linked closure and gap disclosure, including null-ended redaction/disposition gaps and targets outside the scanned page. Missing/hidden/mismatched attribution suppresses the result, never hidden-gap leakage or fabricated completeness. This is synthetic attribution validation, not proven real-world provenance. |
| `FormatRegistry` | Pure injected `schema_versions`, `schema`, `validate_catalog`, `validate_operational_group`, `source`, `record_scope`; retained exact schemas/releases, I1 validation and protected source/program registration only. No environment/file/URL discovery or dynamic loading. Exact released snapshot column/date, dataset/calculation versions and record scope must match. |
| `ReadAudit.attempt` / `complete` | `attempt` takes correlation UUID, opaque server subject reference, closed operation and fixed safe status; returns a request-local handle before reading. `complete` takes handle, admitted response digest, stamp, policy epoch and fixed result code; returns required acknowledgement before success. On failure/cancellation, best-effort fixed-code completion cannot rescue data delivery. Required audit unavailability always suppresses success. No raw bearer/oid/SQL/rows/certificate/profile/reason/error strings; mocks prove neither durability nor approved retention. |
| `CursorProtector.issue` / `resolve` | Injected mock-only authenticated opaque-state protector. `issue` takes immutable `PageState`; `resolve` requires cursor plus verified subject/tenant/workspace/route and returns state only on authentic binding/current expiry. State binds normalized query/limit, subject/tenant/workspace, generation/checkpoint, policy epoch, relevant assignment/binding/status fingerprint, last admitted stable key and expiry at most five minutes. No embedded secret/profile/grants, unsigned client JSON, persistent cursor store or real key management. No production cryptographic guarantee is claimed; mock tamper/replay/expiry behavior is tested. |
| `create_authenticated_router` | Keyword inputs: `enable_mock_contracts=False`, optional explicit dependency bundle. Disabled returns an empty APIRouter without resolving dependencies; enabled requires the complete bundle and explicit mock-only permit. No `app`, router singleton, CLI switch, launcher import/mount, Uvicorn entry point or deployment flag. Tests alone construct an ephemeral FastAPI app and include the enabled router at `/ontology/v1`; suppress automatic docs/OpenAPI routes in that harness. |
| `AuthenticatedHttpGuard` / `TransportInspector` | Explicit ASGI wrapper around the ephemeral test app, with dependency bundle, injected transport inspector and fixed `/ontology/v1` prefix. `inspect(scope)` returns trusted `TransportFacts(https, peer_approved)`, not forwarded/header assertions. Guard owns prefix-wide transport checks, buffering and safe errors/headers including 404/405; router alone cannot enforce these. No app construction/mount at import, host/launcher integration or guard installed in existing API. |

Clock, correlation UUID source, deadline/cancellation signal and bounded
diagnostic sink are injected too; no global identity/token/cache state.
Mock-only permits/markers are guardrails, not a way to prove a dependency has
no network behavior or an authorization credential. Tests must independently
block network/process/credential activity; real adapters remain out of scope.

**Delivered request ordering contract:** validate Host/Origin/transport and bounded syntax
without disclosing resource state → verify bearer → load current policy and
admit operation → check independent authority → acknowledge audit attempt →
acquire request-local certificate-OBO lease → open admitted immutable synthetic
snapshot → resolve descriptors and admit every returned target/linked input →
validate exact bytes/hashes/schema/lineage, selectors and bounded wire result →
recheck current policy, relevant current publication/assignment/binding/dataset
status and authority → acknowledge audit completion → final freshness/expiry/
deadline recheck → close resources → recheck policy/authority/freshness after
cleanup → release the fully buffered response.
Any failure, cancellation, close failure or authority drift discards success;
no streaming, retries, automatic fresh page or fallback. No read factory call
before successful authentication/admission/OBO; no token returned to a caller.
Even capabilities/schema/list initialization follows the delegated read
contract; no unauthenticated configuration probe or cached admission shortcut.
Final status changes need not all deny historical inspection: S4 permits
retired/withdrawn historical payloads only with explicit current disclosure
admission and truthful separate status; no execution permission follows.

#### Strictness, paging and non-disclosure acceptance matrix

- **Authentication/transport:** fake verifier acceptance/rejection and
  boundary validation cover signature/key failure, Government issuer/tenant/
  audience/client/scope/lifetime mismatch, app-only/missing oid, absent/multiple
  bearer assertions, mock/identity/grant headers, query/cookie tokens,
  unsupported body/media type, duplicate query keys, spoofed Host/Origin/
  forwarded headers. HTTP input cannot select identity, policy, profile,
  certificate, source mapping or credentials. Policy lookup sees only a
  successfully verified tenant-local subject. Malformed input can fail earlier
  without resource lookup; auth/denial errors disclose no hidden target.
- **Admission/OBO/lifecycle:** spy on order and no-call boundaries; deny before
  evidence access on empty program scope, metadata-only admission, missing
  history/source scope, one of multiple required programs missing, hidden
  linked inputs or OBO denial. Test expiry, unavailable audit/fence, missing
  independent watermark, policy epoch rotation and generation change, including
  changes during audit acknowledgement and cleanup. No fallback or leak.
- **Current/history:** test explicit pins and independent counters; paired
  selectors, future checkpoints, unknown formats, exact dataset UID/hash and
  effective segment identity; baseline/correction fixtures retain mock-import
  origin and actual recorded event times. Preserve stored segment numbers,
  truthful completeness/gaps, current versus historical state and null
  content_revision when genuinely unavailable. No legacy event promotion,
  fabricated checkpoint/timestamp, effective carry-forward or history-as-execution.
  Tombstone stub may be 200; admitted unavailable/redacted/disposed history uses
  lawful bounded 410 detail; hidden target is ordinary existence-hidden 404.
- **Paging:** first-page limit 1..100/default 50, subsequent cursor-only
  (maximum 4 KiB), authenticated mock protector state as above, five-minute
  maximum life, fixed checkpoint and admitted keyset ordering. Revalidate each
  page. Modified/expired/foreign-subject/route/filter/policy/generation/status
  cursor yields fixed safe rejection (409 cursor-stale or admission denial),
  never a new page. Scan at most 200 candidate descriptors per request in this
  mock slice; if a safe complete admitted page/continuation cannot be established
  within budget, fail capacity-unavailable, not truncation, totals, hidden-row
  counts, sequence-gap explanations or empty cursor-only pages.
- **Bounds/wire:** strict extra-forbid DTOs and selectors, no bool/string-to-int
  coercion, safe integer ceiling 9007199254740991, existing schema identifier/
  version grammar plus separate version128 storage bound, canonical UUID/hash/
  UTC formats. Validate input and injected reader output, including corrupt
  hashes/lineage/pins/scopes and overlong nested versions. Maximum buffered
  request/response 1 MiB, error 8 KiB, fixed message 256 characters, 20 issues,
  known safe issue paths only; overflow fails, never slices evidence. Use the
  S4 60-second total mock deadline and 15-second read-budget ceiling with an
  injected clock, not sleeps or measured SQL capacity claims.
- **Headers/errors/secrets:** every enabled-boundary response, including
  validation/HTTP/unexpected errors and unsupported methods/routes under the
  prefix, has `Cache-Control: no-store`, fresh canonical server correlation ID
  and `X-Ontology-Contract: ontology-v1-proposed`. Capabilities mode is exactly
  `authenticated-synthetic-proposal`. Use S4 Error with required nullable
  detail, read outcome not-applicable, retryable=false and generated request ID;
  no reflected input correlation string, traceback, raw exception/validator
  value, hidden target digest, oid, token, certificate, physical profile or row
  in diagnostics. DTO fields containing admitted synthetic payload/prose remain
  plain data; no HTML/SQL/Markdown execution. No new UI renderer.
- **Isolation:** assert default router has zero routes; enabled harness
  registers only thirteen GET patterns, no mutation/tools/context endpoints;
  existing `api.app` and `local_api` imports never import/activate the new
  modules. Guard sockets, subprocess/CLI and credential/network entry points;
  do not install/import optional delegated-sql or planning SDK dependencies.
  No SQLite/persistent setup, filesystem writes, DDL, SQL driver import or live
  use. Regression tests for existing local routes retain their own temporary
  test stores; that existing test behavior is not new persistent setup.

This scope validates the **application-side contracts under injected mocks**.
It does not validate real JWT signatures, actual policy authority, certificate
OBO, authenticated cursor cryptography, SQL permissions/constraints, durable
audit/recovery fencing or secure hosted concurrency. Those require separately
designed/authorized integrations and independent human/live gates.

### Retained historical evidence and human/live roadmap gates

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| P0 | **Completed at validation time.** Unit Tester independently inventoried branch `docs/ontology-progress-roadmap`, HEAD `8cdc1a2304ec9b8c64350e3a09df3141a53c2bc3`, preserving existing dirty work. Architect APPROVED the plan after B/C/D correction. | Owner: Implementation agent; reviewer: Architect | None | **Given** the validation-time checkout, **when** independent inventory and plan review were reported, **then** P0 closed without a clean-worktree claim; later checkout changes are not certified by that inventory. |
| T1 | **Completed at validation time.** Unit Tester: 13 focused + 87 full contract tests, catalog validator and diff check PASS. Independent Code Reviewer APPROVED preparation implementation/tests/README; 29 API + 49 mocked SDK tests PASS. | Owner: Test agent; reviewer: Architect | P0 | **Given** the inventoried checkout, **when** independent offline validation/review results were reported, **then** existing preparation validation closed without rebuilding it, granting live authority or implying human acceptance; results do not certify later changes. |
| F1 | **User-reported browser validation.** User reports 35 tests passed after `npm --prefix ontology/web test`, following user installation of initially missing Chromium system dependencies. Preserve default-off mock planning, explicit review, separate fixture execution and stale-pin clearing; no new UI scope. | Owner: Frontend agent; reviewer: Test agent | P0 | **Given** the user's browser-test report, **when** recording F1 evidence, **then** label it user-reported, not agent-observed or human acceptance, and do not infer an unchanged checkout or invent further UI work. |
| A1 | **Deferred legacy local preparation; not a SQL gate.** Only if the operator chooses this optional path, identify an already existing persistent synthetic published release and exact use-case assignment, explicit mock actor/access policy configuration and controlled output directory. No export or setup now. | Owner: Human operator; technical support: Backend agent; reviewer: Human catalog owner | P0; explicit operator choice to resume legacy preparation | **Given** operator-controlled existing local records, **when** prerequisites are confirmed, **then** actual catalog/version, assignment revision, source and fixed snapshot are supplied without fixture defaults. If no qualifying pin/store exists, leave A1/A2 pending; do not initialize persistent SQLite, seed, publish, assign or manufacture authority. Absence does not block S1–S7. |
| A2 | **Deferred legacy SQLite export; not a SQL migration or SQL-design prerequisite.** If resumed, prepare the Checkpoint A input bundle with the existing CLI and inspect locally before sharing. | Owner: Backend agent assisting Human operator; reviewer: Test agent | T1, A1; explicit operator authorization to export | **Given** explicit paths/config and an admitted already existing synthetic pin, **when** the documented exporter runs, **then** one content-addressed `UNAPPROVED` bundle contains three ordered smoke cases and six shared-core projections, exact assignment, full canonical-release hash domain, corpus reference and projection hashes. The third case has zero program scope. There are no model/SDK calls, rows, scoring, execution, store writes or ledger reservations. Retain the safe receipt locally; failures do not trigger retries or fallback. |
| A3 | **Human gate remains open.** Accept/revise all 28 proposed case expectations and exact three-case smoke subset; review exact questions/free text and controlled evidence references. A SQL-based replacement input-preparation path, if needed, requires separate scope; it is not implemented here. | Owner: Human domain/product reviewer; technical support: Planner; reviewer: Independent human data/export reviewer | Exact controlled input references; A2 only if the legacy SQLite bundle is used | **Given** the proposed corpus and, for input-bound acceptance, the exact reviewed bundle, **when** humans review each case ID, subset, release/corpus/projection references and gaps, **then** explicit accept/revise decisions are recorded separately from corpus `review_status: proposed`. Case expectations can be reviewed before an export, but input-bound acceptance stays pending without exact inputs. Unknown supplier is not “no impact”; success is a correct plan, never an executed answer. Local acceptance grants neither external disclosure nor live authority; SQL design needs neither A2 nor A3. |
| B1 | Resolve prerequisite decisions only: target/model/deployment facts, identity and least privilege, Government network/API path, intended operator runtime, qualified final-request tokenizer requirements, privacy/retention, quota/spend ceilings, proposed window and stop authority. | Owner: Human cloud/security operator; technical support: Backend agent; reviewer: Human security/privacy and budget approvers | A3; separate permission for any service inspection | **Given** independently verified controlled evidence and scoped inspection authorization, **when** these prerequisite decisions are explicitly approved, **then** their values, expiry/owners and nonsecret handles are recorded. B1 does not require C's runner/evidence implementation, D's implementation-bound permit or post-run decision. No sign-in, credential access, role inspection, inference or spending occurs merely to fill the table; an unknown prerequisite blocks C1 and live execution. |
| C1 | Design the genuinely missing live-capable qualification-only runner and evidence extension, without implementing it in this handoff. Separate bounded-test permission from successful qualification; define permit/revocation semantics, distinct live evidence and human decision procedure, credential/tokenizer injection, final runtime/profile binding and durable limits. | Owner: Architect; reviewer: Human security approver plus independent Backend reviewer | A3, B1; explicit design approval for roadmap C | **Given** approved prerequisite decisions and separate design authorization, **when** the extension design is reviewed, **then** it specifies safe independent attempt/tool/pin/token/timing capture and incomplete handling, avoids circular prequalification, never relabels live evidence as mock replay, and preserves exact pin/input/profile checks, zero retries, deadlines, cancellation, redaction and no automatic promotion. Defining permit/evidence contracts neither issues a permit nor supplies live observations or human acceptance. API/workspace/launcher wiring remains excluded. |
| C2 | Implement only the separately approved C1 runner/evidence scope in existing `ontology/planning_sdk/` and supporting isolated modules; add affected tests under a future implementation task. | Owner: Backend agent; reviewer: Architect | C1; explicit implementation approval | **Given** an approved exact design, **when** implementation and mocked validation complete, **then** missing/expired/revoked permits, drift, exhausted/single-use budgets, cancellation and evidence failures fail closed before unauthorized SDK work. The exact code/runtime/dependency/profile fingerprints and final-request tokenizer coverage evidence are available for D1 review. No live call occurs; credentials/tokenizer are injected approved dependencies, not implicit chains. Mock evidence is labeled mock, not live qualification. This row is blocked, not an instruction to code now. |
| T2 | Independently validate the eventual C extension under mocks and preserve current isolated behavior. | Owner: Test agent; reviewer: Architect | C2 | **Given** the bounded extension, **when** affected unittest suites and regression checks run with mocked network/token/SDK operations, **then** exact authority/reservation ordering, non-refunded attempts, first-failure stop, final checks and redacted durable evidence are demonstrated. Passing mocks still do not close D. |
| D1 | Roadmap D pre-run gate: obtain an implementation-bound, run-specific live permit after rechecking all pre-execution readiness evidence. | Owner: Human authorized operator; reviewer: Human qualification/security, privacy and budget approvers | A3, B1, T2; distinct run-specific execution approval | **Given** the reviewed implementation and mocked validation, **when** authorized humans recheck prerequisite freshness, exact target/principal, final implementation/runtime/profile/tokenizer, release/corpus/all six input hashes, subset, destinations, retention, ledger continuity, window and ceilings, **then** they explicitly approve a bounded permit with revocation/stop handling or execution remains blocked. The live evidence format/capture and human decision procedure must be reviewed before running; actual observations and the human result are not prerequisites to this permit. No approval is inferred from this plan, mock tests or a completed checklist. |
| D2 | Perform only the explicitly permitted synthetic planning smoke and persist redacted live observations. | Owner: Human authorized operator; reviewer: Human qualification/security approver | D1; valid unexpired/unrevoked permit and all pre-run gates rechecked at execution | **Given** the exact approved target/principal/profile/release/subset/destinations/window and ceilings, **when** the operator runs, **then** at most the approved three invocations / six submissions occur unless explicitly changed/reapproved; authority and durable reservations precede credential/SDK work, no rows or evidence execution occurs, and any mismatch stops. Safe actual observations use C's distinct live evidence format and remain separate from reservations, billing and mock reports; missing evidence is incomplete, not success. No automatic retry/integration follows. |
| D3 | Record the explicit post-run human pass/fail/incomplete decision, limitations and requalification triggers. | Owner: Human qualification reviewer; reviewer: Human security approver | D2 | **Given** the actual redacted live observations and any missing evidence or stopped attempts, **when** humans review the exact permitted run, **then** an explicit pass/fail/incomplete disposition is recorded with controlled references and narrow limitations. No execution, test pass or agent report implies human acceptance; fail/incomplete or absent decision blocks E1 and requires separate approval for another run. |
| E1 | Roadmap E: separately scope opt-in qualified-planner integration in `ontology/api/` and `ontology/web/src/` after live qualification. | Owner: Backend and Frontend agents; reviewer: Architect and Human pilot owner | D3 explicit human pass; separate integration approval | **Given** accepted narrow qualification and a reviewed boundary, **when** an isolated pilot is implemented/validated, **then** explicit review, separate fixture execution, cancellation, exact pins and deterministic flows remain; no tunneling, public hosting or live data execution is introduced. |
| F2 | Roadmap F: separately prove real Government discovery/identity, authenticated Fabric SQL governance/storage and one approved adapter source. This future proof is not an availability investigation or permission to implement S1–S7. | Owner: Backend agent with Human identity/data operator; reviewer: Architect and Human data/security owners | B1; S7 and separate SQL implementation/migration approval for storage work; specific discovery, source-access and governance approvals; coordinate with E1 before G1 | **Given** authorized allow/deny cases, **when** the selected path is proven, **then** curated versus live discovery is explicit, metadata/data admission remain separate, authenticated approvals and exact releases are enforced, every hosted Fabric read is per-user certificate-backed OBO, and no managed-identity/service-principal SQL fallback exists. Existing mocked adapter/OBO tests alone cannot close F. |
| G1 | Roadmap G: design and deliver one approved evidence-backed agent vertical slice, with separately scoped hosted changes only if authorized. | Owner: Backend and Frontend agents; reviewer: Architect and Human domain/data owners | E1, F2; separate integration and any model-row-access approval | **Given** admitted discovery/context and delegated tools, **when** one reviewed question is answered, **then** trusted plan validation, authorized checked facts/calculations, provenance/snapshot/scope and distinct clarify/unsupported/denied/empty/failure outcomes are accepted without denial-driven fallback or new hardcoded business routing. |
| H1 | Roadmap H: operational readiness and separately approved rollout, rollback and ledger continuity. | Owner: Human operations/security owner with Infrastructure agent; reviewer: Architect and Human release authority | G1 accepted; separate hosting/deployment approval | **Given** an accepted isolated slice, **when** operational review completes, **then** authenticated hosting, network exposure, diagnostic retention, incident/cost/latency ownership, backup/recovery, non-replenishing ledger continuity, requalification triggers and OBO-only rollback are approved before deployment. No customer concurrent-user certification is claimed. |
| EXP-TRIAGE | Triage later expansion rather than inserting it before A: disparate source/domain; richer semantics/domain tools; additional adapters/joins/actions; optional drag-to-create; native IQ/data-agent transition. | Owner: Planner; reviewer: Architect and Human product/data owner | Explicit prioritization; relevant E–H authority for chosen item | **Given** a concrete later use case, **when** one expansion is prioritized, **then** it receives a separate dependency/permission/semantic acceptance scope. Form authoring stays authoritative and accessible; no optional feature is invented as a current blocker. |
| DOC1 | Record accepted milestone evidence in a future separately scoped docs update; do not close human gates from agent test results. | Owner: Documentation agent; reviewer: Architect; Human owner confirms acceptance claims | Relevant task results and explicit decisions | **Given** actual commands, controlled evidence handles and human dispositions, **when** roadmap/status docs are updated later, **then** local implementation, reported/fresh tests, human acceptance and live qualification remain distinct, pending gates stay open and no credentials/raw service artifacts are committed. This handoff does not edit those documents. |

### Readiness ownership and execution ordering

The roadmap B exit phrase “every required row” spans multiple stages of the
architecture readiness table. For this plan it is a **pre-live-run completeness
gate**, not a requirement that B1 produce C's implementation, D1's permit or
D3's future human result. The read-only inputs are unchanged.

| Architecture readiness decision | Prerequisite decision | Later completion / gate |
| --- | --- | --- |
| Government target; identity and permission; network path and API; processing and retention; quota and spend | B1 approves independently verified facts, boundaries and owners under separate inspection authority | D1 rechecks current evidence and binds exact values/window/ceilings to the implementation-specific permit; D2 enforces them |
| Runner/runtime; tokenization and limits | B1 approves intended runtime, qualified tokenizer dependency/coverage requirements and limits | C1/C2 implement and fingerprint the exact runner/profile and demonstrate final-request coverage under mocks; T2 validates; D1 requires explicit approval of the actual runtime/tokenizer evidence, not placeholders |
| Synthetic export release; expected outcomes | A3 records human case/subset and local input review decisions | D1 requires separate explicit external-disclosure approval for the exact release/free text/all six inputs and confirms unchanged accepted references; local A acceptance alone is insufficient |
| Qualification run permit | B1 identifies budget/window/stop authorities, not a permit | C defines/implements/tests permit and revocation enforcement; D1 obtains explicit approval binding the final implementation and run; D2 rechecks validity |
| Evidence and decision | No future live result is required to exit B1 | C designs/implements/mock-tests the distinct live format, independent capture and human decision procedure; D1 approves those pre-run controls; D2 obtains actual observations; D3 records the explicit post-run human decision |

**SQL ordering reconciled:** S1/S2/S3/S5, S4 and S6 documentation is completed
with the attributed approvals above → prior S7 Architect approval → bounded
I1/I6/I7 complete and merged in PR #53 → offline I2 and retained independent
code/conformance/I6 results, prior summary reports docs approved, PR #54 merged →
user explicitly authorizes bounded I3 → delivered I3-B1–B4 with supplied
Architect conformance and Code Reviewer approval → independent I3-T1 execution
and final Code Reviewer approval of all eight files → current plan and concurrent
Docs Writer documentation **await Architect/evidence review**. I3-F0's separate
Frontend Dev disposition is not supplied and is not inferred.
At this archived checkpoint I4/I5 required separate authorization, assignment
and review. **Current reconciliation:** I4 was subsequently authorized and
delivered with the independent dispositions/results in the current section;
only its current checkpoint docs/evidence review remains. I5 is still separately
gated and not authorized. Standing checkpoint permission
permits commit/push/PR with notification, **no merge**, but this plan-only
assignment performs none. L1 live
schema/OBO/SQL qualification and L2 migration/recovery/cutover require distinct
human permits; mock completion does not close either.
Offline preparation is independent of legacy A1/A2, human model-expectation
acceptance and live-model qualification. This independence neither bypasses
security/privacy/domain gates for use nor authorizes data access or inference.

The retained planning-only qualification dependency order is
A3 → B1 → C1 → C2 → T2 → D1 → D2 → D3;
E1 additionally requires D3's explicit human pass and separate integration
approval. No C task depends on a D permit or result, and B1 depends on neither
C nor D. All applicable pre-execution gates must be explicitly satisfied before
D2, and remain enforceable during the run. Only the observations and human
result necessarily follow execution. Missing, stale or revoked authority blocks
the run; completion of an earlier stage never implies approval of a later one.

### Validation command reference and evidence ownership

Use the isolated uv project, Python 3.13 and Node.js 24 as specified in
`.github/copilot-instructions.md`. The original plan listed these commands
prospectively; P0/T1 completion and F1's user report are now recorded above.
Planner did not run them. Unit Tester owns executed command/checkout evidence
and exact execution transcripts. No new transcript or exact I2 validation HEAD
is invented here. I3's supplied base HEAD and uncommitted-checkout limitation
are recorded separately; that HEAD is not retroactively assigned to I2 runs.
This reference does not request another run or
installation. Any later authorized rerun must coordinate dependency
downloads/system-library changes with the operator; no cloud credentials or
service access are needed. All commands below run from the repository root.

#### Delivered I3 validation: independent results and command reference

**No execution or rerun requested here. Planner ran no commands or tests.**
Unit Tester owns the independent final results at the uncommitted checkout
based on HEAD `03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`.
The original tester clarifies that targeted 1 / focused 85 / API 114 /
contracts 146, validator and whitespace checks all ran **after the final
validated history snapshot fixture and positive gap-provenance fixtures**.
They covered the then-current working-tree bytes, including untracked files;
there were no later test edits or reported implementation changes. Do not
retain an unsupported suggestion that final corrections lacked reruns.
The following repository-compatible command references identify the reported
checks; execution remains attributed to Unit Tester, not Planner. The baseline
HEAD is not a content hash of that uncommitted working tree.
Working directory for these references:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites were the isolated Python 3.13/uv environment with `api` extra and
`api-test` group for API discovery. No installation is performed/requested.

| Check | Exact command reference | Supplied Unit Tester result / limit |
| --- | --- | --- |
| Focused I3 | `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_authenticated_*.py'` | **85 PASS**, mocked/in-process only |
| Full isolated API | `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'` | **114 PASS**, includes focused tests; existing local tests may use their own temporary SQLite stores, not new persistence |
| Full contracts | `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'` | **146 PASS**; two unclosed-SQLite `ResourceWarning`s, no failures. Warning provenance not proven |
| Catalog validator | `uv run --project ontology --locked python ontology/contracts/validate.py` | **PASS**, not SQL execution |
| Tracked diff whitespace | `git diff --check` | **PASS**; does not cover untracked files by itself |
| Targeted snapshot-column regression | `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_authenticated_reads.py' -k test_record_and_record_history_reject_registered_snapshot_column_mismatch` | **1 PASS**, one test method covering both record and record-history registered-column mismatch rejection; not an additional disjoint suite total |
| Contract test-file whitespace | `git diff --no-index --check /dev/null ontology/api/test_authenticated_contract.py` | **PASS**, separate explicit no-index check confirmed by original tester |
| Boundary test-file whitespace | `git diff --no-index --check /dev/null ontology/api/test_authenticated_boundary.py` | **PASS**, separate explicit no-index check confirmed by original tester |
| Reads test-file whitespace | `git diff --no-index --check /dev/null ontology/api/test_authenticated_reads.py` | **PASS**, separate explicit no-index check confirmed by original tester |
| HTTP test-file whitespace | `git diff --no-index --check /dev/null ontology/api/test_authenticated_http.py` | **PASS**, separate explicit no-index check confirmed by original tester |

Final Code Reviewer **APPROVED all eight implementation/test files**, with no
remaining blockers after the final history-fixture correction. Architect
**APPROVED the four Backend modules' conformance**, including final gaps/version128
corrections. Those are review dispositions, not execution by either reviewer
or approval of this plan/concurrent docs. The last reads-fixture static review
is no longer pending. The final history fixture supplies explicit prior/new
target closure; do not relabel synthetic SQL-event-shaped data as live history
or proven external provenance.

No separate new profile-only, browser, SDK, hosted, notebook, infrastructure or
live qualification result was supplied for this I3 checkpoint. Historical I2
profile **2 PASS** remains historical. Planner does not freshly inventory
the checkout or resolve the warning source; the original tester's working-tree
coverage and no-subsequent-change report are attributed above. Preserve
all unrelated work, including the ten previously identified untracked
agent/design files; no cleanup/staging/commit is authorized by this assignment.

There is no I3 UI change, so Playwright/build and hosted/
notebook/Bicep suites are **not selected**. Future I5 uses the existing
`ontology/web/` Playwright commands/port 8772 from repository instructions,
not new test infrastructure.

#### Historical I2: concrete offline commands

Prerequisites: use repository root
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, Python 3.13,
uv and the locked isolated environment (`uv sync --project ontology --locked`
only if setup is needed and dependency downloads are approved). No SQL driver,
private profile, credentials, database connection or DDL execution is required.
Unit Tester confirms evidence against these commands; reported final results
remain supplied observations, not Planner reruns.

1. SQL-focused contracts:
   `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_sql_*.py'`
   — expected/reported **26 PASS** across repository, migrations and rehearsal.
2. Full contracts:
   `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`
   — expected/reported **146 PASS**; includes I1 and the SQL-focused tests, not
   an additional disjoint total.
3. Profile-only adapter checks:
   `uv run --project ontology --locked python -m unittest discover -s ontology/adapters -p 'test_sql_profile.py'`
   — expected/reported **2 PASS**, static/mocked; no delegated-SQL extra needed
   for this profile-only suite.
4. Catalog validator:
   `uv run --project ontology --locked python ontology/contracts/validate.py`
   — expected/reported PASS without changing catalog schema or artifacts.
5. Tracked diff whitespace:
   `git diff --check`
   — expected no diagnostics. Unit Tester confirms supplied whitespace PASS
   and separately records coverage of any untracked files; this command alone
   does not certify untracked content.

If a later authorized rerun fails, report command, validation-time branch/HEAD,
exit status and sanitized failing test IDs/diagnostics to Unit Tester; do not
retry against live SQL or include private connection values. These commands do
not execute the migration artifact or qualify SQL transactions/permissions.

#### Historical I1 and preparation evidence; other suites only as affected

- Historical base/focused and full contracts (not current I2 counts):
  - `uv sync --project ontology --locked`
  - Historical I1 focused command for the reported final **33** tests: `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_operational*.py'`
  - Historical preparation-focused command (existing preparation remains implemented): `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_planning_evidence.py'`
  - Historical I1 full-contract command (**120** then, **146** at I2): `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`
  - `uv run --project ontology --locked python ontology/contracts/validate.py`
- API regression:
  - `uv sync --project ontology --locked --extra api --group api-test`
  - `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'`
- SDK/permit/ledger mock regression:
  - `uv sync --project ontology --locked --extra planning-sdk`
  - `uv run --project ontology --locked --extra planning-sdk python -m unittest discover -s ontology/planning_sdk -p 'test_*.py'`
- Frontend only when needed by F1 or a later approved UI/API slice:
  - `npm --prefix ontology/web ci`
  - Install Chromium using the repository instructions if unavailable.
  - `npm --prefix ontology/web run build`
  - `npm --prefix ontology/web test` (builds again; uses its own loopback port
    8772 and temporary store; never reuse an existing server).
- Run `git diff --check` and inspect status/diffs before handoff.
- Only if approved changes affect the delegated adapter, add the existing network-blocked
  `ontology/adapters/` unittest suite with `--extra delegated-sql`. No hosted,
  notebook or Bicep validation is necessary for this plan-only change; later
  hosted slices must select their existing unittest/Playwright suites from the
  repository instructions, not substitute ontology tests.

## Risks

- **Mock authenticated-boundary overclaim:** delivered verifier, policy,
  certificate-OBO, cursor, read, audit and fence protocols have supplied Backend
  conformance approval, not approval/selection of production implementations.
  Passing fakes cannot establish authentication, durable authority, real
  provenance or SQL security. Keep the modules unmounted and default-disabled.
- **Evidence/checkpoint limits:** 85/114/146 and targeted 1 PASS, validator and
  whitespace checks are independent Unit Tester results after the final history
  snapshot and positive gap-provenance fixture corrections, covering then-current
  bytes including untracked files; no later test edits or implementation changes
  were reported. They are not Planner runs. The checkout is uncommitted; its base
  HEAD alone does not capture delivered bytes. Two contract SQLite ResourceWarnings had no failures and no
  proven provenance; neither attribute them to I3 nor call them established
  pre-existing/harmless. All-eight-file Code Reviewer approval is separate from
  execution and Architect Backend conformance; plan/concurrent docs await review.
- **S4 versus I2 capability mismatch:** I2 has no admitted inventory/full
  catalog-history HTTP backend and explicitly refuses authenticated use.
  I3 therefore has a separate injected synthetic read port, not an implicit
  adapter that changes I2 authority or fabricates missing history. Real
  integration and any further I2 capabilities need a separate reviewed scope.
- **Late changes and partial delivery:** policy, fence, expiry or current
  statuses can change during audit/cleanup. Buffer and validate the complete
  response, perform final checks and fail closed; no streaming/retry. Mock
  ordering is not proof of atomic distributed authorization in a live system.
- **Existing work collision:** ten pre-existing untracked agent/design files
  must survive unchanged. The supplied HEAD/status is context, not a fresh
  inventory. Stop on name collisions rather than overwrite/adopt unrelated work.
- **SQL availability versus readiness:** operator confirmation settles
  availability, not exact Government endpoint/OBO behavior, history features,
  write identity or recovery. Use the approved qualification criteria without
  reopening availability or inferring cloud-operation authority. A private
  user connection is not application authentication or approval to connect.
- **History and migration gaps:** the SQLite prototype and source snapshots are
  not a complete business revision history. Preserve available evidence and
  explicitly report gaps, mock provenance and privileged-tampering limits;
  never promise tamper-proof SQL or fabricate prior revisions.
- **Persistence scope drift:** SQL must cover managed entity/relationship/evidence
  records as well as catalogs. External-source authority and derived analytics
  need explicit boundaries; neither copying every dataset nor silently retaining
  Delta as authoritative ontology storage meets the decision.
- **Roadmap lag:** read-only backlog text may still present legacy Checkpoint A
  preparation as next. This plan/ADR supersede that ordering; subsequent
  reconciliation must preserve human and live gates rather than delete them.
- **Stale artifact status:** design/API/matrix headers still describe earlier
  re-review states. Use the supplied final attributions in this reconciliation;
  I7 may align those headers later. Technical approval of ADR proposals does not
  silently accept them, qualify platform behavior or approve records policy.
- **Incomplete-slice activation:** merged I1 and implemented I2's disabled
  repository/artifact package are deliberately bounded, not activated SQL
  persistence delivery. Unsupported
  operations must fail closed; no API/data activation may bypass the required
  authority journal/fence, authentication or independently qualified routines.
- **Checkout drift:** the original authoring inventory limitation was resolved
  by Unit Tester's validation-time inventory, not by a clean-worktree claim.
  Existing dirty work was preserved; subsequent changes remain possible and
  must not be overwritten or credited as this plan's implementation.
- **Evidence versus authority:** mock roles, review labels, local hash handles,
  passing tests and merged PRs are not human approvals or verified cloud facts.
- **Readiness sequencing:** treating every readiness-table deliverable as a B1
  exit would make B depend on C/D. Use the staged ownership above without
  waiving any pre-execution gate or predeclaring a post-run human result.
- **No established operator pin:** tests and temporary demos do not establish an
  existing persistent published release. Missing prerequisites leave optional
  A1/A2 deferred, not SQL design blocked; they do not justify automatic persistent
  SQLite setup, publication or assignment.
- **Disclosure:** logical projection allowlists exclude structural identity,
  grants, physical mappings and rows, but descriptive free text is unsanitized.
  The bundle separately contains assignment identifiers. Review locally and
  retain controlled artifacts outside tracked docs.
- **Snapshot and revocation:** exported bundles cannot track later retirement or
  reassignment. Recheck exact authority/profile/input references before any
  later operation; never select latest/default or retry a stale plan.
- **Live transport bypass:** an optional low-level SDK transport exists, but
  invoking it directly would bypass the unimplemented live qualification gate.
  Do not repurpose mock permits/scoring as a live route.
- **Budget/runtime limits:** ledger reservations are not actual delivery,
  monetary enforcement or tamper-proof storage; placeholder token counts and
  `store=False` establish neither qualified tokenization nor zero retention.
- **Scope growth:** general language, multiple sources, production governance,
  MCP and hosted integration remain separate work. Customer concurrent-user
  isolation acceptance remains customer-owned and outside this operator backlog.

## Open questions

1. Has the checkout changed since the recorded independent inventory? P0 is
   complete at validation time; its evidence does not certify subsequent edits.
2. Who fills the named human operator, catalog/domain reviewer, independent
   export reviewer, cloud/security, budget and release-authority roles?
3. If the operator later elects optional legacy A1/A2, does an actual persistent
   synthetic active published pin already exist and which controlled paths
   apply? No setup is requested or assumed; this question does not block SQL
   design.
4. Have any operator-controlled six-projection bundles or human case decisions
   been recorded outside this checkout? None was established during inspection;
   supply nonsecret controlled references rather than raw contents.
5. After A, which exact Government target, independently verified model/version,
   credential factory, qualified final-request tokenizer, runtime, retention
   boundary and spending/stop authorities will B approve? No defaults are assumed.
6. When A/B prerequisites are resolved, will the user separately authorize C's
   live-capable qualification design and implementation? Who will explicitly
   approve D1's implementation-bound permit and make D3's post-run decision?
   General “implement the ontology plan” does not resolve these prerequisites.
7. Does Architect accept this delivered-evidence plan update and the concurrent
   Docs Writer README/roadmap after independent evidence review? Backend
   conformance is already APPROVED per supplied disposition and final Code
   Reviewer approval covers all eight files; neither preapproves documentation.
   Is a separate Frontend Dev compatibility disposition available? None is
   supplied here, and no UI change or reauthorization of bounded I3 is requested.
   Who holds explicit adoption authority for Proposed ADRs 0002–0005 and owns
   selecting/qualifying real policy, token-verification, certificate-OBO,
   cursor-key, audit and independent-fence implementations for a future
   integration? Those choices remain open without blocking mock-only contracts;
   blanket ADR adoption or live permission is not inferred.
8. Which named domain/data owner will approve the first operational row contract,
   identity grain, completeness boundary and synthetic effective-time assumption
   before business use? Agent design review does not supply that approval.
9. Which privately held exact Government database profile, intended-user OBO
   configuration, current-policy authority and governed-write permissions will
   L1 qualify? Workspace is user-reported and database display name supplied;
   the physical host/generated catalog remain private. Availability is confirmed;
   no sign-in, connection or cloud inspection is requested here.
10. Which human owners will approve retention/redaction/holds, privileged-history
    integrity, independent recovery journal/fence custody, evidence artifacts/
    exports and numeric recovery/performance/volume limits? No retention policy,
    delegated write grants or operational readiness approval is established.
11. Which actual authorized legacy inputs/history exist, and what freeze,
    reconciliation, restore/rollback and cutover permits will L2 use? Hosted
    migration and replacement of SQLite-bound planning preparation remain
    separately scoped, not prerequisites to I1.

---

**HANDOFF:** The **same Architect** must independently review this **final I4
checkpoint plan/evidence**; Planner authored and did not self-review. Delivered Backend
files/interfaces: `ontology/dependency_resolution.py` (exact proof/pin records),
`ontology/dependency_execution.py` (disabled, separate discovery/context/
preparation/execution with injected authority/audit), and
`ontology/adapters/synthetic_dependency_sql.py` (driver-free injected reader).
Unit Tester independently authored the three precisely named test files.
Acceptance requires the approved fixed Dec 1 quantity 2→3 oracle;
metadata-only admission/fence, exact release/assignment/binding,
dataset/snapshot manifests, contracts and available lineage references for
context/preparation, explicitly marked **payload validation not performed**
with no evidence/group-payload preloading. Separately reviewed execution
resolution **and final delivery** require complete selected canonical payload
proof, including typed keys, effective segments, input closure and quantity
agreement via the existing pure validator, plus current authority/status through
cleanup. Partial prep proof never substitutes. Require scope/query/row rechecks,
execution-only admitted retained `HistoryState` / `validate_history` proof
(baseline 1, correction links, previous hashes/order, full physical closure and
change envelopes; 64 groups/8 MiB), pre-read six distinct protected canonical
role identities, canonical ASCII varchar-before-binary comparisons, expired
issuance-cap reclamation and safe unsupported mappings. Unproven supplier
selection must return `evidence_unavailable` / unable to determine;
`no_matching_authorized_evidence` is unsupported by this adapter and genuine
absence work remains separately scoped, with no wider reads/new storage.
Require 200-row/16-column bounds, truthful
provenance/gaps and distinct outcomes, and no retry/latest/default/fixture
fallback on invalidation. Merged #55/all-eight Code Reviewer and Architect
conformance/plan-README-roadmap approvals and supplied 85/114/146 + targeted
1 PASS/validator/whitespace/seven-CI evidence are historical I3 closure, not I4
approval. **Current I4:** all three Backend implementation files have Architect
and Code Reviewer APPROVAL; all three Unit Tester-authored test files have Code
Reviewer APPROVAL; no supplied code/test blockers remain. Final working-tree
evidence based on `8db4abb`: targeted **5 PASS**, focused **76 (52 contracts +
24 SQL-adapter) PASS**, full **198 contracts / 38 adapters / 114 API PASS**,
validator/diff/three-test-file whitespace PASS. Full suites followed the final
test EOF edit and post-run hashes matched; implementation hashes were unchanged.
Two SQLite `ResourceWarning`s retain unverified provenance. These are supplied
independent results, not Planner runs or a committed I4 hash.
**Next:** Architect/evidence review of this plan and Docs Writer's separately
owned concurrent README/roadmap; those current docs are not preapproved.
Planner already independently approved Architect's §13.7/§13.6 amendment, not
this plan. No I4 PR/merge is claimed; I5 and live work are not authorized.
The delivered library stays default off, without routes/runtime activation,
SQL drivers/OBO integration, UI/models/hosted changes or schema expansion.
Live, migration and production-policy gates remain closed.
**Only `docs/plan.md` edited; no code,
tests, commands, installs, commits, push or PR actions. Preserve all ten
pre-existing untracked files.**
