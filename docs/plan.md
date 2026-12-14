# Resume bounded slice: mock-only SQL validation harness

## Goal

Compose the existing disabled I2 repository with explicitly injected synthetic
transactions, authority and fault controls, and independently observe modeled
state before and after failure/rollback/stale-generation scenarios. This is the
user-approved **“scope and build mock-only harness next”** slice, now resumed
with existing contract and implementation/test candidates. This corrected plan
returns to Architect for independent re-review; Planner does not approve or
review this plan.

The source is
[S6 validation strategy §6, step 4](architecture/fabric-sql-ontology-validation.md#6-future-qualification-runbook-and-acceptance-record)
(especially lines 267–271) and the existing matrix rows **TX03, TX04, TX05,
TX10**. These are the only acceptance-matrix IDs selected here. Only their
bounded I2-supported mock portions are covered; no whole-row qualification is
claimed.

### Baseline and evidence attribution

- **Actual resume baseline:** `.git/HEAD` and its branch ref identify
  **`feat/ontology-mock-sql-validation`**, HEAD
  **`15f497d29e95dea585a45af07efae54cc2b8c869`** (`15f497d`).
  This is not a clean I5 checkout at `7b07fad`. The existing
  `docs/api-contract.md` **§15** and both candidate paths are present.
- **Supplied working-tree disposition:** the existing untracked candidate bytes
  are `ontology/sql_validation_harness.py` and
  `ontology/contracts/test_sql_validation_harness.py`. Preserve and resume these
  files in place; do not overwrite, delete or recreate them. Record their
  fingerprints with each review/run because HEAD alone does not identify them.
  Their presence was read here; tracked/untracked inventory was supplied, not
  independently established through a new git status.
- **Supplied current evidence (2026-12-14):** an independent executor passed
  **41 focused tests**, **239 full contracts tests**, the catalog validator and
  `git diff --check`. A subsequent reviewer identified a terminal cancellation
  gap. Backend has since fixed the code, **not retested**. Those passes apply
  only to the earlier candidate, not the current fixed bytes; current validation
  and review closure remain pending.
- Historical I5 merge/PR #57, `7b07fad`, 282 web tests, seven CI checks and prior
  plan/contract/code approval statements are **supplied, unverified history**.
  Embedded approval labels do not establish current approval or override the
  latest CHANGES REQUESTED. Do not infer new SQL evidence or current readiness.
- Preserve unrelated untracked work **separately** from the two candidates:
  nine files under `.github/agents/` and
  `docs/architecture/InteractiveUIforOntology.md`. No cleanup, staging,
  normalization, overwrite/recreation, private.local reads or external-repo
  access. Stop on any unrelated path collision.
- This assignment edits **only `docs/plan.md`**. Architect separately fixes
  §15's late-cancellation contract; Planner must not edit that contract.
  The prior sync agent cannot receive followups without a new task; use a new
  task for any necessary handoff, not an assumed continuing session.
- For this correction Planner read repository instructions, this plan, relevant
  existing §15 sections, branch refs and the candidate module header. No tests,
  installs, commits or pushes were performed; no independent execution or
  historical approval verification is claimed.

### Existing coverage and the narrow composition gap

Do **not** implement another transaction fake, receipt oracle, migration
preflight, reconciliation exporter or generic validation framework.

| Existing anchor | Already implemented/tested in source; not a new result |
| --- | --- |
| `ontology/contracts/test_sql_repository.py` | `TableClient` / `TableSession` read actual staged rows, reject unsupported statements, and model commit/rollback. Existing tests cover audit/receipt insertion rollback, initial stale-generation ordering, ambiguous commit with/without persistence, lost authority acknowledgement, final admission/fence checks, exact bindings/history and no fallback. |
| `ontology/contracts/test_sql_rehearsal.py` | Independent source inventory versus modeled committed rows, full counts/keys/audit/receipt/hash reconciliation and mismatch rejection. This is already a reconciliation facility, not the next deliverable to duplicate. |
| `ontology/contracts/test_sql_migrations.py` | Artifact/upgrade refusal, retained readers, default-off import checks and closed operation/refusal lists. No new migration milestone is needed. |
| `ontology/operational_history.py`, `operational_records.py` | Existing six-record validation, canonical bytes, revision/CAS/history orchestration and safe failure contracts. Do not fork them into a harness authority. |

**Remaining gap:** those separate unit checks do not expose one bounded library
composition that associates these four matrix IDs with reached serial fault
boundaries and captures a uniform, detached **pre/post table counts, heads,
clock, audit and byte-hash observation** for each attempted operation, including
projection/closure failures and postcommit uncertainty. Rehearsal compares
inventories after successful population; it is not a failure-run observer.
The new value is that composition and independently tested observation boundary,
not rediscovery of the existing unit results. Normal runs must exercise the
real `append_group` / `SqlHistoryRepository` methods against modeled rows.
If Architect/Backend establishes this exact composition already exists, stop
and report its path/evidence instead of inventing replacement scope.

## Scope / Out of scope

### In scope

- A small, driver-free, **default-off library**, with no entry-point wiring.
  Construction requires explicit synthetic-only opt-in and all collaborators;
  no default factory, environment lookup or import-time work.
- One existing synthetic direct-dependency group, six stable records, at most
  two retained groups: baseline quantity **2 at checkpoint 10**, linked
  correction **3 at 25**, effective **2026-12-01T12:00:00Z**. The source date
  remains 2026-12-01, never today's date. This is not a Program-002/new-domain
  expansion.
- Fixed serial fault cases only, sufficient for failure handling, simulated
  rollback, stale generation and first/final authority checks. No threads,
  competing writers, async scheduler, performance timer or workload generator.
- In-memory safe observations returned to the caller, with Unit Tester owning
  expected-outcome assertions and actual validation execution.

### Explicit exclusions and paths

No Fabric connection, credentials, authentication/OBO, SQL driver, network,
live-capable mode, CLI, API, UI, launcher, storage, schema/DDL execution,
migration, deployment, recovery/unfencing, new domain, new exporter or package
installation. No SQL string supplied by the harness caller. No changes to
existing runtime contracts, capability lists, formats, schema, migrations,
repository implementation or application behavior to make tests pass.

Implementation is limited to the existing candidate `ontology/sql_validation_harness.py`;
independent tests/support to the existing candidate
`ontology/contracts/test_sql_validation_harness.py`. Existing runtime modules
are read-only references. No new dependencies, configuration or CI workflow
changes are planned.

Frontend tasks are explicitly **no-change**: isolated `ontology/web/src/` and
`ontology/web/tests/`; backend API `ontology/api/` and all launchers stay
unmounted/unchanged. Hosted `foundry/service/web/src/`, `foundry/service/`,
`foundry/agents/`, `foundry/tools/` are separately scoped and untouched.
Data preparation `fabric/notebooks/` and infrastructure `infra/bicep/` remain
untouched. Never create replacement `frontend/` or `backend/` trees.

No customer concurrent-user/load/isolation certification, nor a new offline
concurrency backlog. **TX06 is not selected.** A modeled rollback is not real
SQL atomicity; mock observations cannot close **Q/S/R/H**.

### Existing contract and interfaces for reconciliation

`docs/api-contract.md` §15 already defines the INTERNAL library contract,
including the exact case registry and DTOs. Resume that artifact, not a new
contract/ADR or a change to I2's capabilities. The table below describes required
responsibilities, not authority to replace §15's concrete signatures/DTOs.
Architect alone reconciles the late-cancellation wording; Planner reviews only
that Architect-authored output and Backend separately reviews implementability.

| Interface / path | Required responsibility |
| --- | --- |
| `ontology/sql_validation_harness.py`: `HarnessInput` | Explicit `synthetic_only=True`, existing `SyntheticScenario`, baseline/correction `Selection`, retained format/validator, and one closed `CaseId`. No expected state, expected SQL responses, expected receipt, arbitrary commands/SQL, paths, URLs or credentials. Bind input fingerprints to actual supplied canonical bytes; reject other domains and more than two groups. |
| `SyntheticCaseFactory.create(input)` → `SyntheticCase` | Required injected collaborator; creates fresh in-memory modeled state and `SqlDependencies`, observer and fault controller for one case. Model starts with only synthetic StoreState/FormatRegistry preconditions as in existing tests. Setup baseline/correction is applied through existing repository methods, never by preloading successful receipts/heads. Production library must not import tests or provide a live/default connector. |
| `SyntheticCase` | Carries explicitly supplied `SqlDependencies`, `ModelObserver`, `SerialFaultController`. Same state identity must back dependencies and observer. No fallback collaborator, hidden global store or discovery. A synthetic marker is an assertion, not a sandbox/security guarantee. |
| `ModelObserver.capture()` → `ModelSnapshot` | Detached immutable image of actual committed modeled table rows plus separately identified active staged rows, if any, and bounded lifecycle/authority events. No expected totals/heads/hashes or repository return-value reconstruction. Library derives summaries from these rows, not from intended proposal effects. |
| `SerialFaultController.arm(fault)` / reached-boundary events | Inject exactly one allowlisted fault at the named operation/table/occurrence or authority phase. Controls act on the synthetic session/model, admission or fence; no hooks in existing runtime modules. Event-only witnesses distinguish armed, reached and fired; an unreached fault is not coverage. Controller receives no expected verdict or response script. |
| `run_case` / returned observation (§15 exact signatures/DTOs) | Explicit single-case call. Performs bounded setup and fixed steps with existing `append_group`, `SqlHistoryRepository.inspect` / `lookup_receipt`; captures detached pre/fault-boundary/post-commit-call/post evidence as specified below, including exceptions and cleanup. No automatic retries, request-ID replacement, generation refresh, authority reopening or implicit receipt lookup after failure. A lookup is a separately declared case step only. |
| `HarnessObservation` | Immutable synthetic-only data: case/matrix IDs, input/retained-format fingerprints, per-step observed safe outcome/code, observation availability, pre/post summaries, reached-fault and lifecycle counters. Distinguish operation outcome from modeled persistence. No built-in expected-results table or PASS assertion. Independent tests compare observations to their own oracle. |
| `ontology/contracts/test_sql_validation_harness.py` | Unit Tester-authored tests and injected adapters. Reuse existing `TableClient` / `TableSession` / fixture construction where appropriate through test-only composition, with narrow adversarial wrappers for fault controls/observer capture. Do not copy their SQL interpreter or export test helpers into production. |

**Bounds for the design:** closed registry of at most **24 named cases**, one
case per call, at most **six repository operations** including setup and explicit
reconciliation/inspection steps. At most two groups and six stable identities,
I1's existing 1 MiB per canonical document and integer/depth limits unchanged.
Observer accepts only the existing I2 modeled table vocabulary (including
StoreState/FormatRegistry), at most 2,048 rows total, 1 MiB per binary cell,
32 MiB total snapshot input; reject overflow/unknown tables without truncation.
At most 512 sanitized lifecycle events and 256 KiB returned observation.
These are harness safety caps, not qualified SQL workload limits.

Retain §15's exact immutable row/event DTO and phase mapping; do not recreate
them. Derive counts for **every** allowlisted table, including zero;
record catalog/use-case/binding/managed-record heads, StoreState generation and
checkpoint, audit-chain head/count, receipt count/hash, and deterministic
per-table/state hashes from actual row values. Include identity/revision/content/
dataset/snapshot/audit/receipt byte coverage. Binary cells are length + SHA-256
in the observation hash domain; raw canonical bytes stay internal. Preserve
duplicates and exact scalar types; do not normalize corrupt state into success.
Observation hashing is a harness-local encoding, not a new I1 hash format.
Do not use `sql_rehearsal`'s expected source inventory as observed target state.

Raw rows/proposals, SQL text/parameters, actor/policy data, exception text,
profiles/host/database, tickets and arbitrary collaborator strings must not
escape. Output only bounded synthetic IDs, counts, typed heads, hashes, phase
labels and fixed safe codes. Unknown errors map to a fixed harness-local code.
Snapshot/cleanup failure must yield explicit unavailable/uncertain evidence,
never equality/PASS from missing snapshots. Do not swallow process termination.

**Required detached boundary evidence (§15.3/§15.6):** pre/post alone is
insufficient. Capture the observer's actual state synchronously at each fired
fault: before a failing delegate, after actual staged-member removal/before
readback, at the selected authority denial, and at §15's genuine generation
gate. Also capture after **every actual commit return or raise**, including
no-fault setup/control commits, before releasing that disposition to repository
code. A coincident fault/commit image has both labels, not duplicate captures;
retain §15's maximum two boundary images per operation. Snapshots must detach
committed and staged state from later mutations/cleanup. Events, intended
effects and end-state equality cannot substitute for these images. Observer
failures latch evidence failure without replacing the underlying operation
return/exception. Independent tests must verify capture timing, labels,
alias resistance and persisted bytes even after cleanup.

**Pending terminal cancellation reconciliation:** Architect separately defines
the late-result-release contract consistent with unchanged I2 semantics.
Backend's reported fix is a candidate, not validated closure. Independently
exercise cancellation/control failure first observed at the final release
boundary, after normal operation completion/captures and during final cleanup
where applicable. Require completion/evidence and withheld-result behavior to
match revised §15 while preserving actual operation/commit disposition and
modeled persistence. Do not relabel an already observed result/commit, claim
cancellation rolled back publication, skip cleanup or add a new case/matrix ID.

### Bounded fault/observation matrix

Each variant below gets a distinct closed case ID in Architect's contract.
Baseline-target cases start empty; correction-target cases first commit the
baseline. Read/lookup authority cases use normally committed setup as required.
Setup observations remain separate from target-attempt observations.

| Existing matrix ID | Fixed case / injection boundary | Required observation and independent oracle |
| --- | --- | --- |
| **TX03** | Success controls: baseline, then correction through actual repository calls; explicit checkpoint-10/25 inspection in the correction control. | Actual tables show six identities, 6→12 revisions, one→two groups/datasets/snapshots/receipts/audit changes; record heads 1→2, binding 1→2, catalog/assignment remain 1, checkpoint 10→25. Independently inspect quantity 2 then 3 without rewriting old bytes. |
| **TX03** | Fail `ChangeSet` audit insert, first `RecordSegment` projection insert, `MutationReceipt` insert, or final membership/closure readback; each on baseline and correction. For closure, remove one staged `DatasetMember` immediately before its verification read, rather than inventing a canned SELECT response. | Fault actually fires after the relevant staged work. Known precommit errors are respectively `audit-unavailable`, `storage-unavailable`, `storage-unavailable`, `integrity-mismatch`. Committed counts/heads/audit/receipt/clock/all-table hashes equal pre-attempt state; staged state discarded and session closed. Correction rollback preserves baseline bytes. No SQL commit attempted or success receipt returned. |
| **TX04** | Explicit well-formed old generation on append, inspection and exact receipt lookup, with otherwise valid selectors/heads and an existing receipt for the lookup case. | `store-generation-conflict`; first storage read is StoreState; no receipt interpretation, admission, clock allocation, writes, commit or retry. Actual pre/post state is equal. Missing/malformed HTTP generation/422 is outside this library. |
| **TX05** | Commit returns unknown, separately without and with publishing staged modeled state; confirmed modeled commit followed by lost fence acknowledgement. | All return `commit-outcome-unknown`, no success result. Observe baseline or fully advanced state respectively, **without** converting the unknown operational outcome into rollback/success. One commit attempt; no replay, abort assertion after attempted commit or replacement ID. Lost acknowledgement cannot undo committed heads/clock/audit/receipt. |
| **TX05** | Explicit exact same-generation receipt inspection after unknown, under explicitly supplied currently admitted/reconciled synthetic authority. The persisted-unknown commit case above includes its own separate present-receipt step. One additional case exercises missing receipt followed by unavailable lookup after a nonpersisted unknown commit. | Present receipt is inspection evidence only, not a new append success; missing/unavailable lookup remains unknown, never rollback proof. Do not reopen an unresolved fence automatically; lost-ack authority remains unresolved. Historical receipt from stale generation is already refused by TX04. No new mutation request is sent. |
| **TX10** | First authority fence failure and final authority failure for append, inspection and receipt lookup. For append distinguish final **precommit** fence denial from postcommit final fence denial. | First/precommit denial is `authority-unavailable` with no target commit; final inspection/lookup denial returns no payload/receipt. Postcommit append denial is `commit-outcome-unknown` with modeled committed state retained. Safe outcomes and actual state must agree without claiming physical SQL enforcement. |

There are **24 cases** above: 2 controls, 8 rollback faults, 3 stale,
3 commit/ack uncertainty, 1 additional receipt-uncertainty case, and
7 authority cases (append first/precommit/postcommit; inspection first/final;
receipt lookup first/final). Receipt reads explicitly included in commit cases
are separate observed steps, not retries or extra cases. Architect must bind
these to exact names without expanding the registry. No new matrix IDs or
concurrency cases.
For every denial, verify zero fallback/latest selection, zero automatic retry
and no returned execution token/authority.

**Important distinction:** final authority is not a newly invented unlocked
StoreState generation comparison. TX04 tests the contract's first locked
generation gate. TX10 injects the independent generation-sensitive fence at
its existing first/final phases. Existing methods dictate safe codes: after
possible commit, final admission/fence/ack failure is unknown, not simulated
rollback. The harness must never require runtime contract changes to achieve
different semantics.

## Tasks table

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| H1 | Re-review this corrected resume plan; separately amend existing §15's late-cancellation contract without recreating the artifact. | Architect | Existing resume baseline | **Given** HEAD `15f497d`, existing candidates, latest findings and unverified history, **when** reviewing this plan, **then** return an independent numbered disposition and preserve exactly 24 serial TX03/TX04/TX05/TX10 cases. Contract amendments remain Architect-authored, not Architect-approved; no new contract/ADR, runtime or live scope. |
| H2 | Independently review amended Architect-authored §15 and any Architect-authored ADR/design amendment, separately for scope/evidence and implementability. | Planner + Backend (separate dispositions; Architect excluded) | H1 contract amendment | **Given** exact amended contract bytes and cancellation finding, **when** each reviewer checks unchanged I2 semantics, **then** both issue current dispositions covering terminal cancellation, result withholding, operation/persistence separation and detached fault/commit boundaries. Historical approvals do not close this gate; Planner does not review this plan and Architect does not review its own contract/ADR. |
| H3 | Resume only the existing `ontology/sql_validation_harness.py` candidate; reconcile the reported terminal-cancellation fix with reviewed §15. No author-owned tests/validation. | Backend | H1 plan disposition; H2 approvals | **Given** preserved candidate bytes and a fix not yet retested, **when** reconciling implementation, **then** keep an identifiable delta/fingerprint, capture detached pre/fault/commit/post evidence, preserve actual results/persistence through cancellation and cleanup, and make no runtime/capability changes. No overwrite/recreation or Backend self-validation claim. |
| H4 | Resume independent tests/adapters in existing `ontology/contracts/test_sql_validation_harness.py`; independently rerun validation of final fixed bytes. | Unit Tester / independent executor | H2; final H3 candidate | **Given** the earlier 41/239 passes predate the fix, **when** testing current bytes, **then** cover all 24 cases plus within-case terminal-cancellation/control regressions; assert exact fault/commit capture timing, detached committed/staged state, cleanup, safe codes and withheld results against a direct-row oracle. Detect aliases, omissions, overflows, secret-bearing failures, unsupported SQL and no-op/wrong-site faults. Rerun focused/regression/full contracts, validator and diff check; record actual counts, not a required 41/239. |
| H5 | Independently review current implementation and tests for code quality and §15 conformance; close the terminal cancellation finding. | Code Reviewer (not code/test author) | H3, H4 | **Given** final candidate fingerprints, amended independently reviewed contract and post-fix results, **when** reviewing code/tests, **then** issue an explicit disposition including terminal release, boundary snapshots and persistence/cleanup behavior. Architect is not an approval gate for its own contract/ADR; contract changes return to H2 and later code changes invalidate affected results/reviews. |
| H6 | Confirm isolated frontend/API and hosted scope remain no-change; no browser qualification. | Code Reviewer (scope); Unit Tester (evidence) | H3, H4 | **Given** final changed/untracked-path inventory distinguishing candidates from unrelated work, **when** checking imports/entry points, **then** `ontology/web/src/`, `ontology/web/tests/`, `ontology/api/`, launchers, hosted paths, notebooks and infrastructure remain unchanged and unmounted. Unrelated agent/architecture files retain their bytes. Playwright is not SQL evidence. |
| H7 | Prepare bounded usage and matrix-to-test evidence corrections for existing docs, subject to a separate docs-owner task; no expansion of this plan-only edit. | Docs Writer; Architect authors only necessary §15 amendments | H5, H6 | **Given** current post-fix results and exact candidate identity, **when** updating authorized existing documentation, **then** distinguish PASS/FAIL/BLOCKED/NOT RUN/N/A, retain Q/S/R/H gates, attribute earlier 41/239 passes to pre-fix bytes and historical approvals as unverified, and avoid declaring current readiness from history. No new artifact or README/runtime edit is authorized by this assignment. |
| H8 | Independent final docs/evidence publication gate; no automatic commit/push/live progression. | Planner (Architect-authored contract/ADR only); Code Reviewer (code/technical docs not authored by reviewer); Unit Tester (execution evidence) | H2, H5–H7 | **Given** owner-authored artifacts and current independent transcript, **when** publication is considered, **then** record separate author-independent dispositions, preserve candidate/unrelated bytes and claim only bounded mock C/D evidence. Neither Architect nor Planner self-approves authored artifacts; missing current retest or unresolved cancellation finding blocks closure. Live SQL still requires separate authorization. |

### Independent validation selection (post-fix executor only)

Use the isolated uv-managed project's existing **standard-library unittest
discovery**, not the hosted root virtual environment or a new framework.
The focused selection is contracts discovery with pattern
`test_sql_validation_harness.py`; regression selection is `test_sql_*.py`
(repository, rehearsal, migrations, new harness), followed by affected
`test_operational_*.py` and the existing full `ontology/contracts` discovery
and catalog validator. Run no SQL artifact. No SDK/API/delegated-sql extra is
required by this slice.

Unit Tester must independently validate no import-time activation/IO, preserving
the approach in `test_i2_imports_and_default_entrypoints_have_no_sql_activation`,
and fail on any unexpected driver/network/auth/filesystem/storage activation.
Adversarial observer tests need a separate direct row/count/hash oracle, not the
implementation summary/hash helper. Include commit-ack-loss and unknown-commit
models that continue to show committed rows after cleanup rollback calls.
The observer must not infer persistence from those cleanup calls.

Planner executes no tests and reports no new results. Required post-fix
validation procedure for the independent executor:

1. **Purpose: identify preserved current bytes.** Working directory:
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
   Prerequisites: H2 approvals, final H3 candidate, existing isolated uv
   environment/dependencies; no live credentials or installation approval is
   implied. Run `git branch --show-current`, `git rev-parse HEAD`,
   `git status --short`, and
   `sha256sum ontology/sql_validation_harness.py ontology/contracts/test_sql_validation_harness.py docs/api-contract.md`.
   Expect the resume branch/HEAD above and separate candidate/unrelated
   inventory; report unexpected drift as BLOCKED without cleanup.
2. **Purpose: retest the fixed candidate.** Same working directory and
   prerequisites; run serially:
   - `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_sql_validation_harness.py'`
   - `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_sql_*.py'`
   - `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_operational_*.py'`
   - `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`
   - `uv run --project ontology --locked python ontology/contracts/validate.py`
   Expect successful exits, all 24 named schedules covered and independent
   terminal-cancellation/boundary assertions passing. Existing dependencies
   must suffice; if missing, stop as BLOCKED rather than install/sync. Record
   environment versions, actual test names/counts, exits and sanitized failures;
   never copy raw sensitive diagnostics. Earlier 41/239 passes are not retests.
3. **Purpose: check final patch hygiene and identity.** Same working directory;
   run `git diff --check` and repeat step 1's fingerprints/inventory.
   Expect no whitespace errors or unaccounted candidate drift. Diff check does
   not cover untracked code content; H4/H5 must inspect those exact bytes.
   Report sanitized failing paths/codes and preserve failures as blockers.

Existing isolated Playwright validation lives in `ontology/web/`; none is
selected for this Python-only no-UI slice. I5's supplied 282 web PASS remains
historical, not a new browser run or a prerequisite preparation milestone.

## Risks

- **Duplicate scope:** core unit rollback/generation/receipt coverage already
  exists. H1/H2 must confirm the common state-observation composition gap;
  do not authorize a new SQL emulator, expected-driven harness or exporter.
- **Tautological evidence:** receipts, intended proposals and return values
  cannot supply observed effects. Independent actual-state snapshots and
  adversarial omissions/aliases are mandatory; a lying collaborator cannot be
  made trustworthy by a synthetic marker.
- **Uncertainty laundering:** committed modeled rows do not turn an unknown
  operation into success; absent rows/receipt do not prove rollback under
  uncertainty. Fence reconciliation/durability remains unqualified.
- **Fault placement/count drift:** initial, precommit and postcommit phases
  differ. The exact registry/count and phase mapping must be closed in H1/H2;
  no arbitrary fault scripting, TX06 expansion or implementation bypass.
- **Leaking diagnostics:** table snapshots contain payloads/SQL-related data.
  Capture only explicit synthetic state internally; never serialize raw rows,
  exception strings, profile values or tickets into reports.
- **Evidence attribution/stale docs:** user-supplied merge/CI facts are not
  locally verified results. The 41/239 execution predates Backend's fix;
  passing history cannot close the terminal-cancellation finding. Later edits
  require new candidate fingerprints, affected retesting and review.
- **Self-review/late contract drift:** Architect's authored §15/ADR amendments
  require Planner + Backend review, never Architect approval. Code Reviewer
  owns independent code/test review; unresolved contract wording blocks closure.
- **Workspace collision:** preserve the two existing untracked candidates
  separately from all ten unrelated files. No recreation/overwrite or cleanup.
  Unexpected path/dependency/runtime changes stop work for revised review.

## Open questions

1. What exact late-cancellation wording will Architect supply in existing §15,
   and what current Planner + Backend dispositions identify that revision?
   Keep the existing 24-case registry and append first/precommit/postcommit
   distinction; no added matrix IDs or new cancellation case registry.
2. Do post-fix independent tests and Code Reviewer findings establish terminal
   result withholding, preserved operation/persistence disposition and detached
   fault/commit snapshots at §15 timing? This remains unverified until rerun;
   report unreachable phases as blockers, not runtime-contract workarounds.
3. There is deliberately **no** target/credential/schema-execution question
   blocking these mocks. SQL transactions, durable authority, Government
   identity/security, recovery and human operational acceptance remain separate
   future authorizations, not deliverables of this slice.

**HANDOFF (next: Architect re-review):** Return an independent disposition on
this corrected plan; separately fix existing §15's late-cancellation contract.
Obtain Planner + Backend contract reviews (no Architect self-review), then
independently retest Backend's preserved fixed candidate and obtain Code
Reviewer closure. Use a new task if a prior sync-agent handoff is needed.
Only `docs/plan.md` changed here; no contract/code/test edits, test execution,
installs, commits, pushes or live qualification. Current approval and post-fix
validation remain pending; Planner does not self-approve.
