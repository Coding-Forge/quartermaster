# Current checkpoint — 2026-12-17: offline-only instances postcommit assessment

## Goal

Plan the user-approved, isolated offline assessment of the instances postcommit
evidence gap, preserving all originals and **WRITE HOLD**. Return only a
deterministic, redacted, allowlisted assessment in memory; even favorable
current-state evidence must leave the outcome **HOLD unresolved and
non-authoritative**. This is not clearance, operational disposition, admission
or historical write/session-closure proof.

Worktree:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/instances-offline-disposition-20261217`;
supplied base **33c2f30**, supplied fresh/clean worktree. These are supplied
facts, not Planner-executed Git verification. Architect has resolved that
**PR #99 is not a dependency or merge prerequisite**.
Architect **APPROVED** the original assessment plan. Architect authored
§19.10 and ADR 0012; Planner independently **APPROVED** that output with the
ten-config-key and author-time-inspection clarifications. Architect's subsequent
§19.10 actual-format amendment is also supplied as Planner **APPROVED**:
whole-inventory Q12b, retained identity comparisons, 183-entry trace,
all four counts followed by all four rowsets, and exact error precedence.
These are supplied
handoff statuses, not a new review or self-approval. This current status
amendment is ready for independent Architect review, which remains pending.
Planner's current edit is only this top checkpoint.
All previous checkpoints below remain unchanged as history.

### Current implementation and validation status

The following are supplied final results, not Planner-executed checks:

- Backend's new `ontology/demo_instances_assessment.py`: Code Reviewer
  **FINAL APPROVED by the same Code Reviewer after actual-format fixes**.
  Supplied source SHA-256:
  `d08a3f5970919635460c537897b5ec7ac61f10e682aee977ed69e7b6cca32dd5`.
- Unit Tester's new `ontology/contracts/test_demo_instances_assessment.py`:
  **FINAL APPROVED by the same Code Reviewer after actual-format fixes**.
  Supplied test SHA-256:
  `c155186f557dfc66530507df831975d33a33f1de08b05dd09d129dc3abaa1700`.
- Actual final focused unittest result: **19 tests PASS (3.779s)**.
  Scoped **Ruff PASS; diff check PASS**. The meaningful cases include actual
  retained-format fixtures and combined-invalid cases checking error precedence.
  No result here is a Planner rerun.
- The implementation remains a separate standalone stdlib-only library with
  **eight explicit inputs**, no PR #99 dependency, and unchanged pinned helpers.
  No HOLD clearance, live writes or persistence is introduced.
- The **same independent operator's actual offline acceptance rerun against
  the exact same eight retained synthetic artifacts succeeded**, with outcome
  **`current-state-corroborated-hold-unresolved`**, code **`hold-unresolved`**
  and **no findings**, per the supplied operator handoff. Exact references,
  hashes, independent expectations and the final source/test hashes above
  matched. Originals' before/after hashes and custody were unchanged; the
  assessment performed **no writes or operational calls**. This is attributed
  actual offline acceptance, not a Planner rerun or an inference from tests.
  It is **not HOLD clearance, publication or live authority**.
  Docs Writer is updating README/testing with the latest checks.
  Final Architect documentation/status review and one implementation PR
  remain **pending**; no publication is performed by this Planner task.

Historical validation states retained, not superseded into success:

- The initial source SHA-256 was
  `cc4b606521444c4ac2225a73bcb974ef4adc83b8b23c630f4144a7860722383f`;
  initial test SHA-256 was
  `de5ea8072c95a82875598f5d61ef03d9b787d026c78c95a6d1bf18b5148fe20f`.
  Their earlier final-review approval and **14 tests PASS (1.802s)**, scoped
  Ruff/diff PASS were reported, but those fixtures were insufficient to
  establish actual-format compatibility. Earlier provisional classification
  failures remain history as well.
- The first actual retained-evidence acceptance returned
  **`reconciliation-invalid`**. Preserve that failure and private artifacts;
  do not call that first attempt successful, erase it or repair originals.
  The contract amendment, implementation fixes, expanded 19-case validation,
  renewed same-reviewer approvals and successful actual rerun are the current
  checkpoint, not retroactive success of the first acceptance attempt.

Retain the distinction between historical and current observations:

- The instances commit acknowledgement at ledger sequence **55** remains.
  Historical proof is **zero-byte**, terminal is **absent**, and historical
  session closure is **unproven**. Do not repair, reconstruct or append evidence.
- The successful actual offline rerun corroborated current synthetic
  **1 DemoExtension / 2 DemoImportReceipt /
  1 draft DemoCatalog / 6 DemoRecord**, quantity **2**, snapshot **2026-12-01**,
  with **cleanup confirmed and worker exit 0**. None proves historical closure
  or normal instances workflow success; WRITE HOLD remains unresolved.
- Corrected read evidence must use **`i2-demo-read-evidence-v1`**, correlated
  with pinned provenance **305e701** as metadata only. Never import or execute
  that revision or protected source. The short revision is not a substitute
  for independently supplied full expected file hashes.

## Scope / Out of scope

- Backend: one new stdlib-only module,
  `ontology/demo_instances_assessment.py`. Imports of SDK, application,
  reader, custody, recovery, disposition or protected-source modules are
  forbidden, as are network and subprocess facilities. Do not invoke any
  operational replay or existing ledger state machine.
- Inputs are explicit protected references plus full, independently supplied
  expected hashes. Permit only bounded, stable, read-only regular files;
  enforce no symlinks, single-link, owner and mode checks, strict JSON,
  duplicate-key rejection, exact types and finite limits. Structurally inspect
  the historical ledger without operational replay. Do not follow embedded
  paths or discover inputs through directories, latest/default selection,
  environment or implicit traversal. Approved §19.10 fixes precise rules and bounds.
- Small read-only safety helpers are intentionally duplicated inside the new
  module because operational custody imports are forbidden. The approved
  contract documents that boundary; no shared-helper extraction or changes.
- Unit Tester: one new
  `ontology/contracts/test_demo_instances_assessment.py`, using only synthetic
  artifacts, network-blocked and assessment-write-blocked execution. Existing
  sources/tests and pinned inputs remain unchanged.
- Architect: minimal amendment to existing `docs/api-contract.md` §19 and
  `docs/adr/0012-isolated-i2-demo-population.md`, independently reviewed by
  Planner. Docs Writer: align existing `ontology/README.md` and the runbook/
  validation notes in `docs/testing-and-validation.md`, reviewed by Architect.
  Planner alone owns this plan; Architect independently reviews it.
- No durable assessment output, optional persistence, CLI, HTTP API, UI,
  launcher, locks, custody mutation, admission or automatic HOLD clearance.
  No writes to protected inputs or historical sources, replay/import execution,
  native loading, live access, SQL, provisioning, retries or broader I2 work.
  No changes to existing helper/reader/pinned files, schema, dependencies,
  manifests or hosted packaging; the new module is not a hosted runtime module.
- Frontend and API tasks: **none** in `ontology/web/src/` or `ontology/api/`.
  Hosted `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and
  `foundry/tools/` are excluded, as are `fabric/notebooks/` and `infra/bicep/`.
  No replacement frontend/backend tree, Playwright run or full contract-suite
  run without a concrete affected-scope reason.
- This checkpoint performs no tests, specification/code/test/other-file edits,
  commit, push, publication or self-review. Downstream implementation and
  documentation tasks are handoff work, not Planner actions.

## Tasks

IA1–IA6 and IA9 are complete per the supplied handoff. IA7 is in progress;
IA8 and IA10 remain pending.
Recorded approvals apply to their reviewed artifacts, not to this status edit.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| IA1 | Independently review the original top checkpoint and isolated boundary — **APPROVED**. | Architect | Original checkpoint authored | **Given** the approved offline-only request and existing §19/ADR 0012, **when** reviewing this plan, **then** issue APPROVED or numbered CHANGES REQUESTED, confirm PR #99 is not a prerequisite, intentional local safety-helper duplication and no operational imports, and retain unresolved HOLD without expanding scope. |
| IA2 | Author the minimal exact assessment contract amendment — **complete: §19.10 and ADR 0012**. | Architect | IA1 approved | **Given** the approved scope and historical/current evidence distinction, **when** authoring the amendment, **then** define the exact library API, eight explicit reference/hash inputs, ledger structural checks without replay, provenance correlation, file safety/stability rules, JSON/type/size limits, deterministic allowlisted in-memory outputs and fixed redacted errors; resolve local helper duplication and retain non-authoritative unresolved HOLD on every favorable assessment. Include no persistence, discovery, import execution or live authority. |
| IA3 | Independently review Architect's contract output only — **APPROVED with ten-config-key/author-time-inspection clarifications; amended actual formats APPROVED**. | Planner | IA2 authored | **Given** Architect's actual §19.10/ADR amendment, **when** reviewing, **then** confirm the exact ten retained config keys and author-time inspection boundary, full independent hashes and metadata-only 305e701 correlation, whole-inventory Q12b equality without Q5-parent filtering, retained identity comparisons, exact 183-entry trace, four counts before four rowsets and unchanged first-failure precedence. Do not review or approve this Planner-authored plan. |
| IA4 | Implement only the isolated assessment module — **complete; FINAL Code Reviewer APPROVED**. | Backend; no test authorship | IA1 approved; IA3 approved | **Given** explicit protected references/full expected hashes and the approved contract, **when** assessing, **then** perform only bounded stable read-only validation and structural correlation, return deterministic redacted allowlisted data in memory, preserve sequence 55/zero-byte proof/absent terminal/unproven closure and unresolved non-authoritative HOLD, and neither import operational modules nor traverse embedded references, write, lock, mutate, replay or perform external work. Only the new module changes. |
| IA5 | Independently author synthetic adversarial tests and execute focused validation — **complete after actual-format fixes; 19 PASS (3.779s), scoped Ruff/diff check PASS**. | Unit Tester exclusively owns the new test file | IA3 approved; IA4 available for final execution | **Given** independently constructed synthetic actual-format fixtures and blocked network/write operations, **when** exercising favorable, hostile and combined-invalid inputs, **then** verify exact amended contract/error precedence, whole Q12b inventory, identity comparisons, 183-entry trace and four-counts-then-four-rowsets ordering, independent hash/provenance correlation, immutable originals, file safety/stability checks, duplicate keys/type/limit rejection, no embedded-path following/import replay/side effects, deterministic redaction and persistent unresolved HOLD. Favorable current counts/quantity/snapshot/cleanup cannot manufacture historical proof or closure. Preserve the insufficient initial 14-test result and first actual acceptance failure; report actual final results without weakened assertions. |
| IA6 | Independently review final source/tests and validation — **same Code Reviewer FINAL APPROVED both new files after actual-format fixes**. | Code Reviewer, separate from Backend and Unit Tester | IA4–IA5 complete and validation passes | **Given** final module/test bytes identified by the current hashes above, amended approved contract and actual 19-test results, **when** reviewing, **then** approve or enumerate findings, explicitly check actual-format/error-precedence coverage, import/side-effect isolation, local helper safety, historical/current separation and no PR #99 dependency or durable output. Require affected revalidation/re-review after fixes; do not broaden existing source changes. |
| IA7 | Align existing README and runbook/validation notes. | Docs Writer | IA6 approved; IA3 approved | **Given** approved final behavior and actual test results, **when** updating the two existing documents, **then** describe a library-only in-memory assessment, explicit inputs/independent hashes and fixed redacted failures, distinguish current accepted state from missing historical proof/closure, retain originals and WRITE HOLD, and add no executable CLI, persistence, live instructions or clearance claim. |
| IA8 | Independently review documentation and final scoped handoff — **pending**, including this status amendment. | Architect | IA7 authored; IA9 result available for final disposition | **Given** final documentation, this status amendment, approved source/test results and actual acceptance outcome, **when** reviewing, **then** issue APPROVED or numbered CHANGES REQUESTED, verify consistency with §19.10/ADR and unresolved non-authoritative HOLD, and report readiness without commit, publish, merge or live action. The current status amendment may be reviewed now, but final documentation/acceptance disposition must not be presumed. |
| IA9 | Complete independent actual offline acceptance of retained synthetic evidence — **complete: same independent operator's exact-eight-artifact rerun succeeded; `current-state-corroborated-hold-unresolved`, code `hold-unresolved`, no findings**. | Independent acceptance validator | IA6 approved; explicit reviewed inputs available | **Given** the same eight explicit retained synthetic inputs and independently supplied expectations, **when** performing authorized read-only offline acceptance after actual-format fixes, **then** report the actual redacted outcome, exact reference/hash/expectation/source/test matches, unchanged before/after original hashes and custody, no writes or operational calls, and corroborated counts 1/2/1/6, draft status, quantity 2, snapshot 2026-12-01, confirmed cleanup and worker exit 0. Retain the first `reconciliation-invalid` result as history and sequence 55 acknowledgement/zero-byte proof/absent terminal/unproven historical closure. Preserve originals/private artifacts and unresolved non-authoritative HOLD; success is offline acceptance only, not clearance, publication or live authority. Do not infer success from the 19 unit tests or persist an assessment. |
| IA10 | Prepare one scoped implementation PR — **pending; not authorized for execution by this status-only task**. | Repository delivery owner | IA8 approved; IA9 outcome reviewed | **Given** independent final review and the actual acceptance disposition, **when** separately handing off repository delivery, **then** identify one scoped implementation PR without private artifacts, secrets, unrelated changes, merge or live authority. Planner performs no Git publication. |

### Focused offline validation handoff — not executed by Planner

1. Purpose: validate only the new library and its affected boundaries.
   Working directory for all commands:
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/instances-offline-disposition-20261217`.
   Prerequisites: IA3 approval, final module/test available, Python 3.13 and the
   existing locked ontology environment at
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv`.
   Unit Tester must use synthetic fixtures; fixture creation occurs outside
   the assessment-write-blocked interval. Block network and all assessment
   writes, suppress bytecode, and verify protected bytes/metadata are unchanged.
   No live approval is implied. If prerequisites are absent, stop and report;
   no install, sync or dependency changes are authorized.
2. Run the new unittest through repository discovery:
   `UV_PROJECT_ENVIRONMENT=/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_demo_instances_assessment.py'`.
   Expected: all tests pass, including import/side-effect isolation and
   favorable-current-state/unresolved-historical-HOLD cases.
3. Select only directly affected existing regressions, with written impact
   justification and exact file/method selectors. If reader compatibility is
   directly implicated, use the same command prefix with
   `-p 'test_demo_read.py' -k <affected_method>` instead of the new-test selector.
   No operational workflow execution or full contract suite by default;
   do not edit existing tests or import operational modules into the new library.
4. With already available Ruff, run
   `ruff check ontology/demo_instances_assessment.py ontology/contracts/test_demo_instances_assessment.py`,
   then `git diff --check`. Expected: scoped lint/diff checks pass; no unrelated
   changes. Do not install tooling if unavailable.
5. Report exact commands/selectors, counts, failures, blocked-side-effect
   coverage and any justified omitted/added regression checks to Code Reviewer.
   On failure report fixed codes and synthetic assertion details only, never
   protected paths, raw evidence, credentials or private diagnostics.
   The final supplied results are recorded above; Planner has not rerun them.
   No UI/Playwright validation is needed. Retained-evidence acceptance is
   separate; the same independent operator's exact-eight-artifact actual rerun
   succeeded with `current-state-corroborated-hold-unresolved`, code
   `hold-unresolved`, no findings and unchanged originals/custody, per the
   supplied handoff. The initial `reconciliation-invalid` result remains
   history. Neither success clears HOLD nor establishes historical closure.

## Risks

- A structural ledger check is not operational replay, authenticated approval,
  or proof of historical closure. A successful current read must never upgrade
  the incomplete instances write or clear HOLD.
- Hash agreement alone does not establish independent expected-hash provenance.
  Missing, mismatched or self-derived expected hashes must not become admission.
- Read-only filesystem operations still face substitution/race, symlink,
  hard-link, ownership and permission hazards. Precise stable-read checks and
  finite bounds are fixed by approved §19.10; do not fix inputs.
- Operational helper reuse would cross forbidden imports and can create
  custody mutations. Intentional small local duplication needs independent
  safety review, reported complete for the final source, not a shared-helper refactor.
- Existing docs retain earlier supplied observations; corrected read evidence
  at pinned metadata 305e701 must be explicitly supplied and validated, not
  inferred from an old README, branch state, PR #99 or directory discovery.
- The initial 14 passing tests missed actual-format incompatibilities. Expanded
  19-case coverage and final review do not replace independent acceptance of
  the same eight artifacts or erase the first `reconciliation-invalid` result.

## Open questions

- The actual independent retained-synthetic-evidence acceptance outcome is
  resolved: the same operator's exact-eight-artifact rerun succeeded with
  `current-state-corroborated-hold-unresolved`, code `hold-unresolved`, no
  findings. The first attempt's `reconciliation-invalid` failure remains
  recorded; no historical closure or clearance is inferred.
- Are Docs Writer's README/testing updates complete and consistent with
  §19.10/ADR 0012 and the final reported results? Architect review is pending.
- Will Architect approve this current status amendment and final documentation/
  acceptance handoff? Original plan approval does not approve later edits.
- Who will own the one implementation PR after final review? No Git publication
  occurs in this task.
- Contract questions about exact inputs, ten config keys, author-time inspection,
  safety bounds and duplicated helpers are resolved by the approved contract
  and clarifications; no new specification is invented here.
- No open question about PR #99 dependency, persistence or HOLD authority:
  PR #99 is not required, persistence is excluded, and HOLD stays unresolved.

**HANDOFF — Architect:** current status amendment ready for independent review.
Original plan APPROVED; Architect-authored §19.10/ADR 0012 Planner APPROVED with
clarifications and amended exact actual formats Planner APPROVED; the same
Code Reviewer FINAL APPROVED corrected source/tests at the current hashes
above; **19 tests PASS (3.779s), scoped Ruff/diff check PASS**. Initial 14-test
success was insufficient; first actual acceptance was `reconciliation-invalid`.
The same independent operator's **exact-eight-artifact actual offline rerun
succeeded**: **`current-state-corroborated-hold-unresolved`**, code
**`hold-unresolved`**, **no findings**; exact references/hashes/expectations and
source/tests matched, originals' before/after hashes and custody unchanged,
no assessment writes or operational calls. Current counts **1/2/1/6**, draft
status, quantity **2**, snapshot **2026-12-01**, confirmed cleanup and worker
exit **0** are corroborated. Historical acknowledgement **55**, zero-byte proof,
absent terminal and unproven closure remain unchanged. This is attributed actual
offline acceptance, **not HOLD clearance, publication or live authority**.
README/testing updates remain Docs Writer's handoff work. Final Architect
documentation/status review and one implementation PR remain **pending**.
Preserve history/private artifacts and unresolved WRITE HOLD. Planner changed
only this top checkpoint; no tests, other-file edits, private-artifact access,
operational/live calls, Git changes or self-review performed.

---

# Current checkpoint — 2026-12-17: bounded synthetic Fabric publication (NEW approval)

## Goal

Implement and, after independent review/testing and exact-operation gates,
deploy a **default-off Fabric-backed synthetic publication** of
`quartermaster-supply-chain@0.1.0`. This is a fresh decision about verified
current contents, with an explicit unresolved-history caveat; it does not
certify the old import, prove historical session closure or clear HOLD.
**Plan Architect APPROVED; §19.9 / ADR 0012 Planner APPROVED, including
the `original_publish_permit` and `OwnerApproval.validation_completion`
fixes. Backend's six source artifacts and three test files are CodeReviewer
APPROVED with no source findings; final re-review of the expanded custody
test matrix is running. Final whole-gate approval is NOT yet granted.** Earlier checkpoints
below remain unchanged as dated history; their no-new-feature language is not
this new authorization. The statuses below are supplied handoff results, not
Planner-executed validation or review of this Planner-authored plan.

### Supplied progress checkpoint — 2026-12-17

- Independent combined offline validation: **71 tests PASS in 374.863s**.
  UnitTester subsequently added **8 test-only cases**, bringing exceptional
  inspection coverage to **43 cases** and closing the requested coverage gap.
  The focused custody run reports **58 tests PASS in 461.427s**; the other
  **21 previously passing tests** have unchanged source. This is **79 distinct
  tests, not a combined 79-test run**. Scoped **Ruff / diff / artifact-hash
  checks PASS**; these results do not establish live acceptance.
- CodeReviewer approved **all 6 source and 3 test files**; final re-review of
  the remaining expanded custody test matrix is running, with no source
  findings. Coverage completion does not substitute for that review or the
  final whole gate.
- The approved `original_publish_permit` fix explicitly binds exceptional
  read-only inspection to the original consumed publish permit and attempt;
  it supplies no replay authority. The approved
  `OwnerApproval.validation_completion` fix requires the supervising human's
  post-return attestation of successful validate-current completion; durable
  validation evidence alone cannot authorize publication.
- Reviewed fingerprints remain unchanged:
  - Source: `f3e824f032916e95d9b9bd586ee42dcfdef822f1fbf010ae2849cce677b01565`
  - Manifest: `c52a42241a8a026e8e7f98e6f864edc5bbe76be4b799c89f6753b158669f7eec`
  - Query: `84f54c3236c7cecacf7a929df83b61130e8051f1a6d6bf9bc3e17e19fcdeb02a`
- Actual-original-artifact offline `validate-artifacts` reports **PASS**,
  code **NULL**, with **0 SQL/native/credential/network/reservation guard
  calls**, **33 originals unchanged** and **27 staged reviewed artifacts
  matching exactly**. Independent packet-byte/custody review is running;
  offline PASS is not acceptance of that packet or permission for live work.
- DocsWriter is updating `ontology/README.md`,
  `docs/customer-deployment.md` and `docs/testing-and-validation.md`.
  Documentation completion, independent final Architect review and the PR
  remain pending. The handoff is ready for final Architect review with these
  outstanding gates explicit. **No live DDL or publication has occurred.**
- After the gates, the existing user authorization covers **this scope only**:
  DDL install/inspection, then live `validate-current`, then the human's actual
  post-return completion attestation plus technical review/owner acceptance,
  then publication/readback. Never fabricate a human receipt or infer one
  from durable validation evidence.
- This update changes only the new top checkpoint of `docs/plan.md`; it
  authorizes no source/test/private-artifact edits, live actions or Git
  publication. Preserve HOLD, the distinct new-release boundary and the
  existing bounded user deployment approval with its exact-operation gates.

## Scope / Out of scope

- Work only in this independent worktree:
  `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/fabric-demo-publication-20261217`,
  supplied base `33c2f30`. Backend implementation belongs in supporting
  `ontology/` modules, fixed SQL artifacts in `ontology/migrations/`, and
  native adapters in `ontology/adapters/`; Architect selects exact paths.
  Prefer a core library and explicit operator workflow, not a new service.
- Add append-only validation/review/publication events and an immutable
  published catalog release bound to exact catalog bytes and the hashes of
  the six existing record snapshots. Do not copy/reimport those six records.
  New publication state must remain distinct from the held original draft.
- Preserve the original extension/receipts/catalog/records **1/2/1/6**:
  one extension, two receipts, one DRAFT, six records; BOM quantity **2**,
  snapshot **2026-12-01**, original 29 tables empty/inactive, original bytes
  and hashes, historical ledger, evidence, missing-history findings and HOLD.
  No update to any held table/status and no historical permit reuse.
- User's explicit YES and bounded deployment permission authorize this feature
  and its reviewed deployment, not merely a docs-only proposal. Exact new
  objects/DDL and the later publication transaction require separate internal
  review/execution gates under that authorization, **not repeated user consent
  for each internal step**. Bind the existing Government physical target and
  operator from protected prior config before any live operation; no target,
  principal or full hash is invented in this plan. Planner performs no live work.
- PRs **#99/#100 are supplied OPEN/unmerged**: available protected, reviewed
  source/evidence, not runtime dependencies or merge prerequisites. Start from
  the independent base; any essential reuse/stacking requires an explicit
  Architect decision and review of the exact selected bytes. The accepted read
  reference starts `4129f52b…`; its corrected evidence reference ends in
  `1316697b…/evidence.json`. Resolve full references from protected handoff,
  never from these abbreviations. #100's independent offline assessment
  `current-state-corroborated-hold-unresolved` is corroboration, not authority.
- Frontend task disposition: **none** in `ontology/web/src/`; no new UI unless
  Architect demonstrates necessity within scope. No new HTTP route is assumed
  in `ontology/api/`; specify the library/operator API instead. Preserve the
  loopback mock workspace; never deploy it or treat actor strings as approval.
- Hosted scope is excluded: `foundry/service/web/src/`, `foundry/service/`,
  `foundry/agents/`, `foundry/tools/`. Also exclude `fabric/notebooks/` loader
  reruns, ordinary I2 table population, use-case assignments, hosted consumers,
  native Fabric IQ, broad I2, Witness/authority setup, identity/grant/consent
  setup, other cloud targets, merges and unrelated cleanup. No replacement
  `frontend/` or `backend/` tree.
- Documentation uses this existing plan, `docs/api-contract.md` and
  `docs/adr/0012-isolated-i2-demo-population.md` for minimal specification
  amendments, plus existing README/runbook files; no new plan/API/UI docs files.
  Any actual Azure resource configuration, if found necessary, must use reviewed
  `infra/bicep/` IaC and fit the authorization; this plan grants no new resources.

## Tasks

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| FP1 | Independently review this new scope/plan. | Architect | New checkpoint authored | **Given** the new authorization, independent base and retained history, **when** reviewing, **then** issue APPROVED or numbered CHANGES REQUESTED without treating old HOLD as clearance or inventing a new blanket deployment grant. Planner does not review this plan. |
| FP2 | Specify exact additive storage, API and operational contract in existing API contract/ADR 0012. | Architect; Planner reviews Architect output only | FP1 | **Given** existing schema, operator custody and protected evidence, **when** designing, **then** enumerate exact new object names/DDL, columns/keys/constraints, byte encoding/hash domains, six-record identities/hash ordering, immutable release identity, event linkage and append-only enforcement, role separation and verified operator/reviewer identity custody. Specify exact library/operator calls, default-off guards, transaction/isolation/concurrency rules, safe errors, finite limits, one-shot attempts and crash/uncertain-commit handling; unauthenticated review strings cannot authorize publication. Explicitly document bounded synthetic review trust, not production authority. Define exact Government target/operator binding and staged live sequence, including conflicts, partial DDL, independent readback and separate publication gate. Resolve any #99/#100 reuse explicitly. |
| FP3 | Implement the isolated publication library, operator boundary, adapter and fixed additive migration. | Backend — source only | FP2 independently approved | **Given** the approved exact contract, **when** implementing, **then** only allowlisted new objects/events and the immutable catalog release can be written; existing catalog/record hashes are revalidated and bound without six-record copying or old status changes. Release plus publication audit events commit atomically; validation/review events bind the exact candidate and become stale on drift. Identity/roles/target/permit/revision checks precede writes, default is disabled, no MI/credential-chain fallback, arbitrary SQL, upsert, automatic replay or hosted wiring exists. Preserve all original guards and fingerprints; new inventories do not weaken historical readers to accept arbitrary schemas. |
| FP4 | Independently author and run standalone success/failure tests. | UnitTester — tests, separate from Backend | FP2; FP3 for final run | **Given** independently authored synthetic SQL/identity/custody mocks, **when** testing the new feature directly from the independent base, **then** cover disabled mode, wrong target/cloud/principal/role, forged review text, same-author review restrictions, stale/tampered catalog or any record hash, missing caveat/history, duplicate/conflicting objects/releases, races, limits, partial DDL, precommit failure, atomic rollback, uncertain commit/process death, consumed attempts, evidence/readback failure and no fallback. Assert no original table/status/ledger/evidence mutation and no record duplication; report actual commands/counts/results, not historical PASS counts. |
| FP5 | Review final source, fixed SQL, independently authored tests and validation evidence. | CodeReviewer — separate from Backend and UnitTester | FP3–FP4 pass | **Given** exact final bytes, **when** independently reviewing, **then** approve or enumerate findings, verify transactional release/audit integrity and preservation invariants, review all live DDL/transaction statements and target guards, and require affected retesting/re-review after changes. |
| FP6 | Update existing README and operational runbook; independently review documentation. | DocsWriter authors; Architect reviews | FP2, FP5 | **Given** reviewed implementation and actual offline results, **when** documenting in existing `ontology/README.md`, `docs/customer-deployment.md` and `docs/testing-and-validation.md` as needed, **then** provide exact working directories, prerequisites, commands, expected results, failure reporting, bounded authorization, two live gates and stop/reconciliation instructions. Distinguish current-state review from historical proof, mock tests from live acceptance, and publication from consumer activation; obtain independent Architect approval. |
| FP7 | Deliver a scoped implementation PR checkpoint before live deployment. | Backend / authorized repository delivery owner | FP5–FP6 approved | **Given** independently reviewed/tested source, tests and docs, **when** committing/pushing/opening the feature PR, **then** include implementation rather than a docs-only PR, preserve unrelated work, notify user for progress review, record actual CI and exact deployment artifact hashes, and neither merge nor depend silently on #99/#100. Subsequent execution must use the reviewed bytes. |
| FP8 | Gate and execute exact additive DDL; independently verify installed objects. | Authorized operator executes; CodeReviewer reviews exact operations; UnitTester independently verifies | FP7; protected target/operator/artifact binding complete | **Given** the existing operator-anchor config and authorized exact new-object list, **when** fresh read-only inspection matches the expected original state and absent new objects, **then** execute only the separately reviewed fixed DDL, capture every submission and independently read back exact schema plus unchanged originals. Refuse existing/conflicting objects, no adoption/drop/retry; partial/uncertain DDL stops publication and retains evidence. No grants, sign-in or resource setup is substituted. |
| FP9 | Make the fresh current-content decision and execute the separately gated publication transaction. | Verified independent reviewer and authorized publisher/operator, per FP2 role contract | FP8 independently verified; fresh content validation/review bound to exact bytes | **Given** current catalog/six-record hashes, unresolved-history caveat and verified review custody, **when** rechecking target/roles/content inside the reviewed publication protocol, **then** insert only the immutable release and linked new events, with release/publication audit writes atomic. Preserve HOLD and all original bytes/status/history; reject stale review, conflict or drift. Unknown outcome stops further writes and triggers read-only reconciliation, never blind retry or retrospective session certification. |
| FP10 | Verify the actual end-to-end live result and record bounded completion. | UnitTester independently verifies; DocsWriter records; Architect reviews final docs | FP9 outcome captured | **Given** a fresh independent connection and reviewed library/operator read path, **when** reading the exact new release and linked events, **then** verify exact published catalog bytes/hash, all six snapshot hashes against unchanged originals, event/reviewer linkage and caveat, original 1/2/1/6 with DRAFT and 29 empty tables, and unchanged protected ledger/evidence hashes/HOLD. Report “published” only after actual end-to-end verification and durable evidence; otherwise report the precise failed/uncertain stage. Confirm no assignment/hosted activation; deliver scoped evidence/docs follow-up without merging. |

### Current gate follow-up

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| FP4a | Complete final re-review of the expanded exceptional-inspection custody matrix. | UnitTester authors; CodeReviewer independently reviews | Reported 8 added test-only cases; focused 58 PASS | **Given** 43 exceptional-inspection cases and 79 distinct tests across the reported runs, **when** reviewing final custody test bytes, **then** record the independent decision and any required affected retesting; preserve the distinction between the earlier combined 71 PASS and later focused 58 PASS, never claim a combined 79-test run. |
| FP4b | Finish independent actual-input packet-byte/custody review. | Independent packet/custody reviewer | Actual-original-artifact offline validation PASS | **Given** code NULL, zero guarded calls, 33 unchanged originals and 27 exact staged reviewed artifacts, **when** independently checking packet bytes and custody, **then** record the actual acceptance decision without exposing private contents; do not treat the reported offline PASS as packet acceptance or live permission. |
| FP6a | Finish documentation and submit complete final gate to Architect. | DocsWriter authors; Architect independently reviews | FP4a, FP4b; existing source approval; final docs | **Given** completed results, independently approved final tests/source and accurate README/deployment/testing docs, **when** Architect reviews the complete handoff, **then** record an explicit final decision before advancing any downstream gate; preserve HOLD and the bounded user authorization, and claim no live install/publication. |

### Offline validation handoff (not Planner execution)

1. **Purpose/prerequisites:** UnitTester validates FP3/FP4 using synthetic
   mocks with network/token/native operations blocked. Working directory for
   every command below is the worktree root printed under Scope. Use Python
   3.13 and the isolated ontology environment, not the hosted root `.venv`.
   After FP2 approval, prepare it with
   `uv sync --project ontology --locked --extra sql-preflight`.
2. **Commands:** run
   `uv run --project ontology --locked python ontology/contracts/validate.py`,
   `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`
   and
   `uv run --project ontology --locked --extra sql-preflight python -m unittest discover -s ontology/adapters -p 'test_*.py'`.
   FP2 must assign any additional standalone test root/pattern and its exact
   discovery command; the new failure suite must not require #99/#100.
   Run `git diff --check`. No Playwright is needed without UI changes.
3. **Expected/reporting:** all selected checks pass with zero live access.
   Report exact commands, counts and sanitized failures to CodeReviewer;
   stop on missing prerequisites or failures. These commands do not execute
   DDL, approve identities, qualify live behavior or establish publication.
   Architect/DocsWriter must specify the exact live commands and expected
   outputs after defining the reviewed objects/operations, not guess them here.

## Risks

- Passing offline runs, approval of all source artifacts and three test files,
  or exact staged-artifact matches can be mistaken for whole-gate approval.
  Final custody-test re-review, independent packet-byte/custody review and
  documentation/Architect review remain blocking; changed bytes require
  affected retesting and review. Distinct test totals are not a combined run.
- Matching current contents cannot recover missing historical import/session
  evidence. The new release must carry that limitation durably, not only in a
  console message; no “session-proof” or production-authority claim follows.
- Existing inventories/readers pin 33 tables and DRAFT semantics. New-object
  compatibility must be explicit and narrowly allowlisted, not relaxed globally.
- Additive DDL may be partially applied; DML commit acknowledgement may be lost.
  Treat these as distinct failure states, retain custody and refuse automatic
  adoption, cleanup or replay. Preserve historical ledger latches; any new
  publication custody must not reset or bypass them.
- Hash-binding and role labels alone do not authenticate review. Exact verified
  identity, protected policy/custody and independent decision are required;
  this remains a bounded synthetic demonstration, not production authority.
- Unmerged evidence/code and abbreviated references can cause false authority
  or dependency claims. Bind full protected references and reviewed deployment
  artifacts without copying private target values or credentials into the PR.

## Open questions

- What is the final independent re-review decision for the expanded custody
  test matrix? Its reported focused results are complete, not its approval.
- What is the independent packet-byte/custody review decision for the actual
  inputs? Offline validation PASS and the confirmed artifact counts above
  do not establish that acceptance.
- When documentation and remaining results are complete, what is Architect's
  final whole-gate decision? The plan and §19.9/ADR approvals already reported
  above do not answer that separate question.
- Resolve full accepted-read/evidence hashes and the existing physical-target/
  operator binding from protected handoff at the operational gate. Private
  values remain private; no unavailable value or new identity is fabricated.
- Determine whether any #99/#100 source is essential; default is independent
  implementation using available evidence only, not stacking or merging.

**HANDOFF:** Ready for final Architect review with pending gates explicit:
CodeReviewer finishes custody-matrix re-review; independent packet-byte/custody
review finishes; DocsWriter completes the runbook. Final Architect approval and
PR remain pending. After gates, follow only the authorized sequence: DDL
install/inspect → live `validate-current` → actual human post-return completion
attestation and technical review/owner acceptance → publication/readback.
No fabricated human receipt, live DDL/publication, tests or Git actions by this
update. Preserve HOLD and the separate immutable new release. Planner records
supplied statuses only and does not review its own plan.

---

# Historical checkpoint — 2026-12-17: offline read preparation complete

## Goal

Record completed offline preparation at supplied base **33c2f30**, following
**#97**, without new behavior or live authority. **Parent RP1 Architect
APPROVED was independently evidenced before this amendment was authored.**
The supplied completion handoff also records RP4 PASS, RP5 APPROVED and RP6
APPROVED; these are reported independent results, not Planner-executed checks.
They do not approve this new Planner amendment.

**Publication is PENDING now. Independent Architect review of this amendment
is PENDING; reviews will be recorded in the PR. WRITE HOLD persists.**
The corrected **SQL_VARBINARY (-3)** reader has no observed live read.
Synthetic **1/2/1/6**, snapshot **2026-12-01**, quantity **2** remain expected
state only, not newly observed data.

## Scope / Out of scope

- Planner changes only the current top checkpoint of existing `docs/plan.md` in
  `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-read-prep-20261217`,
  supplied base `33c2f30`. Preserve every older checkpoint and private artifact.
- Completed artifacts reside in the **enclosing** `ontology/.local/`, outside
  this nested worktree: source and prep roots share suffix
  `20261217T132137Z-3f5118b79acc9051` (`demo-read-source-…` and
  `demo-read-prep-…`). Supplied verification records **45 committed source
  files** at `33c2f30`, all **17 runtime** entries and full **137-edge closure**;
  prep contains **14 files** and its bound evidence directory is **empty**.
  Directories are **0700**, files **0600**, with owner/single-link/no-symlink
  custody verified. Original ledger and historical custody remain unchanged.
- RP2–RP3 were authored by a **general-purpose artifact author**. The Backend
  custom role could not access private artifacts and created none. The earlier
  limited permission for fresh offline extraction/preparation was exercised;
  it is not renewed permission to create or alter artifacts.
- The packet's **approval-PENDING snapshot is author-time immutable**, not
  fresh authority. Do not edit the packet to reflect later reviews or invent
  admission fields, identities, signatures or windows.
- No application/test/spec changes. Frontend/API work in `ontology/web/src/`
  and `ontology/api/` is **none**; supporting `ontology/` modules remain
  unchanged. Hosted `foundry/service/web/src/`, `foundry/service/`,
  `foundry/agents/`, `foundry/tools/`, data preparation `fabric/notebooks/`
  and infrastructure `infra/bicep/` are out of scope.
- No source/packet/private-file changes, tests, runtime/consumer invocation,
  credentials, drivers, SQL/cloud/network calls, dependency operations,
  admission creation/reservation, Git staging, commit, push or publication.

Recorded SHA-256 values from the supplied completion handoff (not new
Planner verification):

| Artifact / fingerprint | SHA-256 |
|---|---|
| Packet | `bc0f6251439ae0c729a6a9af6b628927d99591b8287e66aecf88a6848e0852a6` |
| Reader | `e2f9d439f79eb47c3faa5d6c4d838049bb873bc0e9ebf82a604d987d1ada537f` |
| Config | `1b029484fc2e671ccd78a71dfe9c1371ef68d0f17a6ad5eb8e41c4d6c09d29d1` |
| Baseline | `e714ac0d3928fce8c7fcf8e544fde024fda3ac997defa28ccddcb12475dbb249` |
| Query | `2d547a633d429d38778cfc69118bfdef0e2447b557c3fc40239abda41204ad41` |

## Tasks

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| RP1 | Review parent plan and limited offline supersession. | Architect | Parent plan | **Given** the parent offline scope, **when** independently reviewed before this amendment, **then** extraction, closure, candidate-only binding and limits were approved. **APPROVED, independently evidenced**; not approval of this amendment. |
| RP2 | Extract source and provenance inventory. | General-purpose artifact author; not Backend custom role | RP1 APPROVED | **Given** reviewed `33c2f30`, **when** extracted offline, **then** 45 committed files cover all 17 runtime entries and the 137-edge closure without source-byte edits. **COMPLETE** per supplied handoff. |
| RP3 | Create private candidate packet and empty evidence directory. | General-purpose artifact author; not Backend custom role | RP2 | **Given** existing exact private bindings, **when** preparing candidates offline, **then** 14 prep files bind config/baseline, source/query provenance, original ledger and empty evidence directory with protected custody, unchanged originals and an approval-PENDING index, without admission creation. **COMPLETE** per supplied handoff; snapshot immutable. |
| RP4 | Independently verify artifacts, hashes and custody. | Unit Tester; no artifact authorship | RP2–RP3 | **Given** final artifacts and originals, **when** statically verifying inventory/closure, bytes, schemas/bindings, fingerprints, ledger identity, permissions and evidence emptiness, **then** checks pass without runtime execution or mutation. **PASS** per supplied independent report. |
| RP5 | Review final packet and validation. | Architect | RP4 PASS | **Given** stable final packet and verification, **when** independently reviewed, **then** offline completeness and candidate-only limits are approved without live authority. **APPROVED** per supplied report. |
| RP6 | Review all artifacts and validation scope. | Code Reviewer | RP5 APPROVED | **Given** all artifacts and independent validation/reviews, **when** reviewing scope and custody, **then** no outstanding findings remain. **APPROVED, no findings**, covering all artifacts and validation scope per supplied report. |
| RP7 | Record completion in current checkpoint only. | Planner | RP1–RP6 recorded | **Given** the supplied completed chain, **when** amending this checkpoint, **then** preserve history/private artifacts, correct authorship, retain immutable snapshot and pending publication/review, and confer no new behavior or authority. |
| RP8 | Independently review this amendment. | Architect | RP7 | **Given** this Planner-authored amendment, **when** independently reviewed, **then** record APPROVED or numbered CHANGES REQUESTED in the PR without altering the packet. **PENDING**; no Planner self-review. |

Validation selection: completed **static artifact/hash/custody verification
only**; no runtime tests were run for preparation and none are requested here.
Existing `unittest` validation
in `ontology/contracts/test_demo_read.py` and
`ontology/adapters/test_demo_read_odbc.py` is prior implementation evidence,
not new packet verification. No Playwright/UI validation applies. No frontend,
backend or test implementation task is introduced.

## Risks

- Offline approvals, merge/CI and immutable pending snapshots do not establish
  current target/operator/configuration authority or a successful live read.
- Runtime 17-file fingerprints and full extraction/closure are distinct.
  Later byte, binding or custody drift blocks use pending affected independent
  re-verification/review; never repair or refresh this immutable packet here.
- Any future admission preparation and any one live read each require separate
  explicit authorization: exact target/operator, current config/source hashes,
  an exclusive operator and independent reviewer, and a fresh UTC window
  **at most 30 minutes with more than 180 seconds remaining** at admission.
  Existing single-use admission, evidence, transaction and cleanup gates still
  apply. No identity, window or admission is supplied or invented here.
- Preserve historical write-evidence/session-closure limitations, original
  ledger and custody; never disclose raw private bindings. **WRITE HOLD**
  is not lifted by read preparation or later read-only approval.

## Open questions

- Independent Architect review of this amendment and publication remain
  **PENDING**; review dispositions will be recorded in the PR.
- Future separately authorized admission preparation and one live read remain
  unresolved. Exact current bindings, operator/reviewer and fresh UTC window
  must be supplied and independently checked then, not inferred now.

**HANDOFF — Architect:** independently review this amendment; review is
**PENDING**, not inherited from parent RP1 or RP5/RP6. Record reviews in the PR.
Publication remains pending. Preserve the immutable private packet, older
history and WRITE HOLD; no runtime, staging, commit or cloud action is authorized.

---

# Historical checkpoint — 2026-12-17: offline readiness reconciliation

## Goal

Record the approved, narrowly scoped offline binary SQL descriptor correction.
**Plan and contract approved; Backend correction, independent final offline
validation and final source/test review reported complete.** The documentation
updates and BD8 repository delivery occurred. **Planner readiness review of
the current Architect handoff: APPROVED** for offline closure and inventory/
hash/approval preparation only, consistent with current BD7 documentation.
This is not approval of this Planner-authored amendment: **current Architect
review of this plan remains pending. WRITE HOLD persists.**
No new feature, specification or live authority is authorized.
Planner edits only this current checkpoint in the existing plan; performs no
tests, source/other-file edits, live retry, publication or self-review.
Earlier checkpoints below remain unchanged.

Supplied repository facts: base **39018236**, PR **#96** merged
**2026-12-17 02:42:24 UTC**, current head **713dcca**. Both **#95/#96**
had **9 successful checks**, cancelled `authority-foundation` and no GitHub
reviews. The #96 body reports prior independent approvals; prior Architect
documentation approval is **not independently established**. Merge and CI
do not establish that approval or live readiness.

All implementation, validation and review statuses here are supplied handoff
results, not Planner-executed checks or independent requalification:

- Backend aligned the registry and `_cell` in
  `ontology/adapters/demo_read_odbc.py` and directly dependent
  `ontology/demo_read.py::_typed_capture` to exact **SQL_VARBINARY (-3)**.
  SQL, state, production cleanup and caps are unchanged.
- Independent final validation: **22 adapter tests PASS (0.510s)** and
  **33 contract tests PASS (15.216s)**.
- The two cleanup test methods repeated five times each:
  **10 PASS (14.849s)**. **Ruff on four scoped Python files and diff check PASS**.
- Same Code Reviewer **193e3a57** issued **FINAL APPROVED** for all four
  source/test artifacts, with **no outstanding findings**. The actual source
  diff is exactly the three binary **-4 → -3** discriminator alignments;
  test-only asynchronous cleanup instrumentation is correct. The previously
  pending contract-test follow-up is complete.

Retained intermediate corrected issues: the earlier independent run had
**22 adapter tests PASS**, but **32 contract tests with 10 failures and
2 errors**. The missing dependent `_typed_capture` discriminator alignment
caused valid -3 binary projections to enter the integer path; Backend corrected
only that dependency **-4 → -3**. Unit Tester corrected new-test lint and an
empty baseline fixture. The prior asynchronous cleanup-completion assertion
was made deterministic using **test-only cancel requests and controlled
callback timings**; production cleanup is unchanged. These corrected
intermediate results remain history, not the current final validation outcome.

Supplied live result from correctly staged **bd9b5377**: BEGIN and active-state
checks passed; acquisition failed `payload-invalid` inside
`rows:DemoImportReceipt`; ROLLBACK, idle confirmation, close and worker exit
**0** passed. This is not a successful payload read or live qualification.
The exact failing column/type is **unknown**; descriptors were not retained.
This result supersedes earlier “precapture not run live” wording only for the
current checkpoint; historical statements remain dated history.

**PRE-CORRECTION INSPECTION HISTORY:** Offline inspection found binary registry
metadata and `_cell` discrimination both pinned to `SQL_LONGVARBINARY (-4)` in
`ontology/adapters/demo_read_odbc.py`; `docs/api-contract.md` §19.8 pinned the
same. Microsoft's [Data Type Usage](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-results/data-type-usage)
maps `varbinary(max)` to `SQL_VARBINARY`; its
[SQLDescribeCol documentation](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-api/sqldescribecol)
also specifies that large-value descriptor mapping. These are **legacy SQL
Server Native Client documents**, not observed Driver 18 metadata or proof of
this live failure's cause. Plan/contract approval does not establish either.

## Scope / Out of scope

- Current edit scope is only existing `docs/plan.md`'s top checkpoint in
  `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/ontology-readiness-20261217`.
  The correction scope below and retained validation commands describe the
  earlier `fix/demo-read-binary-descriptors` worktree, supplied base `ea1d5ee5`
  including #95; they are not new execution instructions. Repository facts
  above are supplied context, not Planner command verification.
- Backend source **only** `ontology/adapters/demo_read_odbc.py` and the directly
  dependent `ontology/demo_read.py::_typed_capture`: approved exact
  change is binary registry metadata **and** `_cell` discriminator from
  `SQL_LONGVARBINARY (-4)` to **`SQL_VARBINARY (-3)`**. Preserve raw binary
  projections and **`SQL_C_BINARY (-2)`** retrieval. Align only the
  `_typed_capture` binary discriminator from -4 to -3, preserving its bounded
  canonical binary string/projection validations and all other behavior.
  Do not accept both SQL
  types, cast payloads, truncate data or weaken exact name/type equality.
- Preserve all five binary caps: `raw_bytes=65536`,
  `canonical_bytes=65536`, `manifest_bytes=131072`, `record_bytes=8192`,
  `key_bytes=2048`; one bounded GetData call, SQL_SUCCESS-only, known
  nonnegative indicator ≤cap, required-field NULL rejection, exact bytes and
  downstream nonempty/hash/JSON checks. Keep UUID normalization/validation,
  integer/text bounds, row/column order/count, extra-result rejection and all
  transaction, cleanup, two-pass, admission, custody and privacy gates unchanged.
- Unit Tester exclusively owns changes in existing
  `ontology/adapters/test_demo_read_odbc.py` and, where relevant,
  `ontology/contracts/test_demo_read.py`. Architect owns the precise §19.8
  amendment in existing `docs/api-contract.md`; Planner independently reviews
  **Architect output only**, never this plan. Docs Writer later aligns existing
  `ontology/README.md` and `docs/testing-and-validation.md`; Planner alone
  records subsequent status in this plan with independent Architect review.
- Frontend/API tasks: **none** in `ontology/web/src/` or `ontology/api/`.
  Hosted `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`,
  `foundry/tools/`, plus `fabric/notebooks/` and `infra/bicep/` are excluded.
  No dependency, UI, schema, storage, diagnostics/raw-capture or privacy
  expansion; no helper/population changes, new docs/ADR, historical rewrite,
  permit refresh, HOLD clearance, cloud action, live retry or merge.
  This reconciliation also authorizes no token acquisition, SQL, staging,
  admission mutation, commit or push.

## Tasks

Current task status: **BD1–BD2 approved; BD3 correction and BD4–BD5 independent
validation reported complete; BD6 FINAL APPROVED** by Code Reviewer 193e3a57
for all four source/test artifacts, with no outstanding findings.
**BD7 documentation delivered**: current README/testing notes satisfy the
documentation-content acceptance on this review of the Architect readiness
handoff. Prior Architect documentation approval is not independently
established, and current Architect review of this plan remains pending;
BD7 is not unconditionally closed. **BD8 repository delivery occurred** via
merged #96, not ontology publication or live authority; this does not prove
the historical BD7 prerequisite or authorize further delivery. The retained task
contracts below are unchanged; their
earlier interim-failure references are historical, superseded for current
validation and review by the final results and explicit approval above.
This amendment authorizes only the plan status edit: no source/test/other-document
edits, test execution or live actions by Planner. Publication below is a retained
downstream gate, not an action requested by this amendment; it means repository
PR publication only, not ontology publication or live authority.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| BD1 | Independently review this scope amendment and source/docs applicability of the exact descriptor correction. | Architect | This amendment authored | **Given** current source, §19.8, supplied interim failures and the legacy references, **when** reviewing, **then** issue APPROVED or numbered CHANGES REQUESTED, assess the narrowly added `_typed_capture` dependency and whether the existing contract already dictates its type alignment, distinguish inferred mapping from unobserved Driver 18 metadata, and claim no proven live failing column/cause or expanded feature. |
| BD2 | Resolve the exact descriptor contract requirement without unnecessary amendment. | Architect authors any necessary contract output; Planner independently reviews Architect output only | BD1 approved | **Given** accepted applicability and current §19.8, **when** checking the dependent type alignment, **then** explicitly determine whether the existing contract already requires `_typed_capture` to follow -3; if so record that determination without another contract change. Only if required, author a precise amendment for independent Planner approval. Retain SQL_VARBINARY (-3) for exactly the five BINARY_CAPS columns, SQL_C_BINARY (-2) retrieval, unchanged caps/guards and exact metadata equality; reject alternate types. Stop if unresolved. |
| BD3 | Apply only the approved registry, `_cell` and directly dependent `_typed_capture` descriptor alignment. | Backend; no test authorship | BD1 scope approved; BD2 contract resolved and any amendment independently approved | **Given** the resolved exact contract and supplied failing contract tests, **when** correcting the two allowed source files, **then** registry metadata, `_cell` and `_typed_capture` agree on binary type -3, with only -4 → -3 in `_typed_capture`'s discriminator; valid bounded canonical binary strings/projections retain their existing validation rather than entering the integer path. GetData still requests -2; all caps, malformed/oversize/noncanonical rejection, SQL projections and every nonbinary/state/cleanup/security behavior remain unchanged. No dual-type compatibility, casts, truncation or broader refactor. |
| BD4 | Independently author native descriptor and payload regressions. | Unit Tester exclusively authors tests; Backend owns source fixes | BD2 approved; BD3 available for final execution | **Given** literal scripted SQLDescribeColW names/types independently authored rather than derived from QUERIES/BINARY_CAPS, **when** dispatching rowsets, **then** -3 succeeds for all five binary columns and -4, SQL_BINARY (-2), wrong names/types, column-count and extra-result mismatches fail closed. **Given** embedded zero bytes, zero/exact-cap lengths, NULL, SQL_NO_TOTAL, over-cap indicators and truncation/warnings, **when** retrieving each binary field, **then** preserve exact indicated bytes on permitted input and reject invalid input with one SQL_C_BINARY call, preserving downstream empty-payload rejection. **Given** a scripted DemoImportReceipt rowset, **when** decoded, **then** manifest bytes, uppercase UUID normalization/canonical validation, row_count integer and bounded text succeed correctly; malformed UUID, required NULL and invalid integer/text cases still fail. |
| BD5 | Execute focused network-blocked unittest validation and check exact current-byte fingerprints. | Unit Tester; Backend corrects source only | BD3–BD4 | **Given** the resolved contract, final source/tests and the existing contract tests exposing `_typed_capture`'s stale discriminator, **when** rerunning the focused suites below after correction, **then** report actual commands/counts/failures and final source/query fingerprints, demonstrate the existing failure is resolved without weakening assertions or canonical binary bounds, and retain state precapture/strict transaction/cleanup regressions. Preserve the interim 22 adapter PASS and 32 contract tests with 10 failures/2 errors as interim history; claim final PASS only from actual final execution. Existing registry-derived descriptor fixtures are not independent proof; do not reuse historical PASS counts or permits. |
| BD6 | Independently review final source/tests and validation. | Code Reviewer, separate from Backend and Unit Tester | BD5 passes | **Given** final bytes and actual offline results, **when** reviewing, **then** approve or enumerate findings against §19.8 and this scope, confirm independent scripted descriptors and unchanged safety gates; later edits require affected revalidation/re-review. |
| BD7 | Align existing README/testing notes; independently review final documentation and plan status. | Docs Writer authors notes after code approval; Planner owns plan status; Architect reviews independently | BD6 approved; BD2 contract approved | **Given** actual offline results and the supplied failed live attempt, **when** documenting, **then** distinguish supplied observation, legacy-document mapping and offline evidence, preserve history and WRITE HOLD, claim no Driver 18 descriptor capture or successful live read, and obtain Architect approval of final documentation and any plan status update. |
| BD8 | Publish the scoped branch as a PR; notify user, no merge. | Authorized publication owner | BD6 and BD7 approved; stable reviewed bytes | **Given** independently reviewed source/tests/docs and offline validation, **when** committing/pushing/opening the scoped PR, **then** preserve unrelated work, report actual CI and offline-only disposition, request user review, and perform no merge, live retry or historical evidence/permit rewrite. Planner does not publish. |

### Offline validation handoff — retained commands, completed results above; not Planner execution

1. Purpose: validate native descriptors and reader contracts without live
   identity/driver/network activity. Working directory for both commands:
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/demo-read-binary-descriptors`.
   Prerequisites: BD2 approval, BD3/BD4 ready, network-blocked synthetic mocks
   and existing shared environment
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv`
   with the required locked `sql-preflight` dependencies. No install/sync or
   dependency change; report missing prerequisites and stop.
2. Run focused adapters:
   `UV_PROJECT_ENVIRONMENT=/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv uv run --offline --project ontology --locked --no-sync --extra sql-preflight python -B -m unittest discover -s ontology/adapters -p 'test_demo_read_odbc.py'`.
3. Run focused contracts:
   `UV_PROJECT_ENVIRONMENT=/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_demo_read.py'`.
4. Expected: both pass with BD4/BD5 coverage and no real native loading, network
   or credentials. Report exact commands, counts, fixed failure codes and
   assertion failures to Code Reviewer; retain corrections and reruns honestly,
   never raw/private diagnostics. Additional affected offline checks belong to
   Unit Tester within scope. No UI/Playwright validation is warranted.

## Risks

- Current offline approval is not live qualification: the exact -3 correction
  has not run live. Repository delivery cannot substitute for missing review
  evidence, fresh approval or target/operator binding.
- Adapter-only success does not establish reader contract consistency:
  `_typed_capture` must use the exact same binary discriminator while retaining
  bounded canonical binary string/projection validation. The dependent correction
  and passing contract rerun are supplied above; final contract-test review
  is now reported complete. Offline approval does not establish live behavior.
- Legacy Native Client documentation supports the proposed mapping but does not
  establish actual Driver 18 behavior. Unknown failing column/type means the
  correction may not resolve the live failure; stop rather than broaden acceptance.
- Existing native fixtures derive descriptors from the registry and can hide a
  mistaken expectation. Independent literal descriptors are a required gate.
- Confusing SQL_VARBINARY (-3), SQL_LONGVARBINARY (-4), SQL_BINARY (-2) and the
  retrieval target SQL_C_BINARY (-2) could break decoding or weaken rejection.
- Source/query fingerprints change even if SQL text does not. Historical
  admissions, consumed permits and approvals remain immutable and nonreusable.
  Offline success cannot clear WRITE HOLD or qualify a live read.

## Open questions

- Scope/contract applicability is approved for the exact -3 correction; no new
  contract question or dual-type acceptance is opened by this status update.
- Code Reviewer 193e3a57's previously pending contract-test follow-up is
  resolved: FINAL APPROVED for all four source/test artifacts, no outstanding
  findings.
- Current Architect review of this Planner-authored status amendment remains
  pending. Prior Architect documentation approval is not independently
  established; current readiness approval does not retroactively establish it.
- The exact reviewed archive, source/query/config/baseline hashes, operator,
  physical target, protected evidence destination and fresh read approval
  remain to be independently bound; none is invented or issued here.
- Which live column/type caused `payload-invalid` remains unknown and is not a
  prerequisite to an honestly qualified offline correction. No new diagnostic
  capture or live investigation is authorized by this checkpoint.

### Fresh next live-read approval gate — not execution authority

Next safe work is offline inventory/hash/approval preparation only: no tokens,
SQL, staging or admission mutation. A subsequent separately approved,
single-use bounded current-state read requires an exact reviewed direct archive
under the enclosing `ontology/.local/` (not this nested worktree), independently
checked source/query/config/baseline hashes, named operator and physical target,
and protected evidence. Require fresh admission with a positive **≤30-minute**
window and **>180 seconds remaining**, two matching passes in one
**SERIALIZABLE** read transaction, then ROLLBACK, idle confirmation and cleanup.
Expected current state remains **1/2/1/6**, snapshot **2026-12-01**, quantity **2**.
Failure consumes the admission with no retry; success neither clears
**WRITE HOLD** nor publishes anything. These are retained approval gates,
not a new specification, permit, target selection or instruction to execute.

**HANDOFF — Architect:** independently review this Planner-authored current
checkpoint; it is explicitly pending your review and has not been self-reviewed.
Planner **APPROVED the supplied Architect readiness handoff** for offline
closure/preparation only, assessing current BD7 documentation content without
claiming prior Architect approval. BD8 repository delivery occurred; preserve
the distinction from review acceptance and live authority. Supplied offline
results remain 22 adapter/33 contract/10 cleanup PASS, not new execution.
Preserve all history and **WRITE HOLD**. Only this plan's top checkpoint changed;
no code/tests, cloud calls, tokens, SQL, staging, admissions, commit or push.

---

# Historical checkpoint — 2026-12-16: narrow demo-reader state precapture fix

## Goal

Record the user-approved typed-variable precapture correction to the demo
reader's state probe as **authored, independently tested and code-reviewed
offline**, without relaxing transaction checks. The original plan is
**Architect APPROVED**; the Architect-authored contract amendment is
**Planner APPROVED**. This status amendment and Docs Writer output await
independent Architect review; final publication remains pending.

All completion and validation results below are supplied handoff results, not
Planner execution or independent requalification. This session changes only
this current checkpoint in existing `docs/plan.md`; Planner performs no
implementation, tests, commands, live actions, commit, push, PR or merge.

Supplied independently reviewed finding: direct `@@TRANCOUNT` / `XACT_STATE()`
evaluation inside the DMV SELECT yields a retained row digest matching
**count=0/state=1**; strict idle **0/0** correctly refuses before BEGIN.
Self-observing SQL timing is a **hypothesis, not a proven engine cause**.
The supplied offline fake-native reproduction (**14 PASS**) supports the
comparator/native decoding, not live qualification or acceptance of a fix.
Existing initializer/population helpers' precapture pattern is supplied context;
their pinned source is not to be changed.

## Scope / Out of scope

- Work only in `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/demo-read-state-precapture`,
  branch `fix/demo-read-state-precapture`, supplied base
  `79f0026e0f9d0b15cfa64d3535259775b0f53c7a`. Paths below are relative to
  that worktree. Planner edits only existing `docs/plan.md`, retaining history.
- Backend source: **only `ontology/adapters/demo_read_odbc.py`**. Precapture
  transaction count into an `int` variable and transaction state into a
  `smallint` variable before the DMV SELECT; select those variables using the
  existing aliases. Architect pinned the exact fixed batch in `docs/api-contract.md`
  §19.8; Planner independently **APPROVED** that Architect-authored amendment.
  Backend has authored only the `STATE_SQL` correction under this scope.
- Preserve the five columns/order/ODBC types:
  `transaction_count` INTEGER (4), `transaction_state` SMALLINT (5),
  `lock_timeout_ms` INTEGER (4), `implicit_transactions` INTEGER (4),
  `isolation_level` SMALLINT (5). Keep strict idle **0/0**, active **1/1**,
  postrollback **0/0**, timeout **15000**, implicit **0**, isolation **4**,
  autocommit **ON**, BEGIN/ROLLBACK/cleanup and every fail-closed gate unchanged.
- Tests belong exclusively to Unit Tester in existing
  `ontology/adapters/test_demo_read_odbc.py` and, as needed,
  `ontology/contracts/test_demo_read.py`. Documentation is limited to existing
  `docs/api-contract.md`, `docs/plan.md`, and relevant notes only in
  `ontology/README.md` / `docs/testing-and-validation.md`.
- Frontend/API tasks: **none**; no changes to `ontology/web/src/` or
  `ontology/api/`. Hosted `foundry/service/web/src/`, `foundry/service/`,
  `foundry/agents/`, `foundry/tools/`, plus `fabric/notebooks/` and
  `infra/bicep/` are out of scope. No migrations, dependencies, new docs/ADR/UI
  specifications, live retry, historical evidence/permit rewriting or HOLD clearance.
  Prior approvals do not approve changed bytes or authorize live execution.

## Tasks

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| SP1 | Complete: original precapture plan independently **APPROVED**. This status amendment awaits independent review. | Architect | Original plan authored | **Given** the supplied original-plan approval, **when** recording status, **then** retain it without extending it to this subsequent status amendment or live execution. |
| SP2 | Complete: exact state-batch contract amendment authored and independently **Planner APPROVED**. | Architect authors; Planner reviews Architect output only | SP1 approved | **Given** the amended §19.8, **when** recording acceptance, **then** retain exact typed-variable precapture before the DMV SELECT, the same five-column contract and strict gates, and independent Planner approval; no new ADR. |
| SP3 | Complete offline: only the approved `STATE_SQL` typed-precapture correction authored in `ontology/adapters/demo_read_odbc.py`. | Backend | SP2 independently approved | **Given** the approved exact batch, **when** updating `STATE_SQL`, **then** only observation timing changes; registry shape, sequence, autocommit, isolation, state comparisons, BEGIN/ROLLBACK/cleanup and admission/custody bounds remain unchanged. |
| SP4 | Complete offline: regressions authored in both existing reader test files; final independent execution passed after assertion corrections. | Unit Tester exclusively authors tests; independent executor runs final validation; Backend owns source corrections | SP3 | **Given** a fake-native five-column state rowset, **when** count=0/state=1 is returned, **then** it is rejected before any BEGIN dispatch; idle 0/0 control proceeds, active 1/1 and postrollback 0/0 retain their checks. **Given** malformed rows, wrong types or extra results, **when** decoded, **then** existing fail-closed rejection remains. **Given** the fixed batch, **when** testing the registry, **then** an independent exact-batch expectation replaces the state query's SELECT-only assumption without permitting arbitrary batches, and source/query fingerprint expectations are recomputed from current bytes. |
| SP5 | Complete: final code/tests **Code Reviewer APPROVED, no findings**. | Code Reviewer, separate from authors/test executor | SP3–SP4 complete | **Given** final source/test bytes and supplied independent execution results, **when** recording approval, **then** preserve that final-byte review binding; later edits require affected revalidation/re-review, and historical permits/approvals are not rewritten to match new hashes. |
| SP6 | In progress: Docs Writer README/testing alignment in parallel; independent Architect review of that output and this status amendment pending. | Docs Writer authors notes; Planner owns this status amendment; Architect independently reviews both | SP5 approved | **Given** actual offline results, **when** updating the allowed README/validation notes, **then** distinguish retained observation, timing hypothesis and offline fix evidence; record no new live qualification, retain history and WRITE HOLD, and obtain Architect approval without author self-review. Final publication remains pending. |

### Supplied offline validation and correction record

- Unit Tester authored changes in the two existing test files:
  `ontology/adapters/test_demo_read_odbc.py` and
  `ontology/contracts/test_demo_read.py`; Backend owns source, not test authorship.
- The initial contract run failed **three postrollback subcase assertions**.
  The test author corrected those assertions to the unchanged rollback, state,
  cancel and close semantics; no production cleanup/state semantics were relaxed.
- Final independent executor results: adapters **16 PASS in 0.468s**;
  contracts **30 PASS in 13.819s**; Ruff **3 files PASS**; diff check **PASS**.
  These are supplied final results, not Planner-run checks or full-suite claims.
- Code Reviewer subsequently **APPROVED final code/tests with no findings**.
  No digest literals or independently computed fingerprints are asserted here.
- This is offline evidence only: no new live execution or live qualification,
  HOLD clearance, commit, push, PR, merge or final publication is claimed.

### Retained offline execution handoff — historical instructions, not a new run request

The original Unit Tester handoff is retained below. Final execution was by the
independent executor as recorded above; no rerun is requested by this amendment.

1. Working directory:
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/demo-read-state-precapture`.
   Prerequisites: SP2 approved, source available, network-blocked mocks and the
   existing shared environment
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv`.
   Use `UV_PROJECT_ENVIRONMENT=/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv`
   as an environment prefix on each command below. No installs/sync; stop and
   report a missing-dependency failure before any separately authorized remedy.
2. Run focused native/registry regressions:
   `uv run --offline --project ontology --locked --no-sync --extra sql-preflight python -B -m unittest discover -s ontology/adapters -p 'test_demo_read_odbc.py'`.
3. Run reader contract/transaction checks:
   `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_demo_read.py'`.
4. Expected: both focused suites pass, including the SP4 matrix, with no network
   calls or real identity/native-driver activity. Report exact commands, counts,
   failures and final source/query fingerprints to Code Reviewer; any additional
   affected offline validation is Unit Tester's responsibility. Do not report the
   historical 14 PASS as a new run. No UI/Playwright validation is in scope.

## Risks

- A plausible observation-timing explanation is not proof of engine behavior;
  passing mocks cannot qualify a live target or authorize a retry.
- DECLARE/assignment must preserve native result metadata and introduce no
  tolerated extra results. If the exact batch cannot meet existing decoding
  guards, stop for Architect resolution rather than weakening them.
- Changed source/query fingerprints invalidate reuse of old byte-bound
  permissions. Recompute current expectations; preserve historical artifacts.
  WRITE HOLD and unresolved historical proof/session closure remain unchanged.

## Open questions

- Exact batch text and §19.8 alignment are settled by the Architect-authored,
  independently Planner-approved amendment. Remaining checkpoint gates are
  Docs Writer alignment, independent Architect review of that output and this
  status amendment, then final publication by the authorized owner.
- Any real-server qualification remains separately approved future work.
  This checkpoint grants no live retry, permit refresh or HOLD clearance.

**HANDOFF — Architect:** independently review this Planner-authored status
amendment together with Docs Writer's README/testing alignment. Original plan
and contract approvals, Backend source ownership, Unit Tester test authorship,
independent executor results and final Code Reviewer approval remain distinct.
Final publication is pending; no live qualification or HOLD clearance follows.
Planner stops after this plan edit: no implementation, tests, commands, live
actions, self-review, commit, push, PR or merge.

---

# Historical checkpoint — 2026-12-16: read-only consumer offline complete; documentation review/publication pending

Retained verbatim below apart from this heading. Its next-action and completion
statements describe the earlier checkpoint, not approval of the precapture fix.

## Goal

Finalize the bounded default-off Fabric demo consumer checkpoint as
**implemented, independently tested and code-reviewed offline; live SQL read
not run or qualified**. The next actions are completion of Docs Writer's
existing-document updates and independent Architect review of those updates
**and this plan alignment**, followed by scoped publication by the authorized
coordinator. This Planner-authored alignment has not been independently
approved. It does not reopen implementation or authorize live execution.

Architect **73954cfd** independently approved the original plan without
blockers. Planner independently **APPROVED Architect-authored §19.8 and ADR
0012's current-state read-consumer amendment**, resolving the original three
contract decisions. Neither disposition is approval of its author's own work
or a live-read permit. PR #93 diagram/closeout remains complete per the supplied
handoff; Witness remains explicitly deferred.

**Accepted current-state baseline remains 1 DemoExtension / 2 DemoImportReceipt /
1 draft DemoCatalog / 6 DemoRecord**, 33 reviewed schemas, original 29 tables
unchanged/empty/inactive, snapshot **2026-12-01**, quantity **2**, four endpoint
links and five evidence input links. This is the earlier accepted reconciliation,
not a consumer live-read result. Instances' historical write-proof file remains
**zero-byte**, terminal **absent**, cause **unknown**, historical session closure
**unproven**. **WRITE HOLD persists.** Ordinary instances verification has not
become successful; no history repair, unlock, publication or activation follows.

## Scope / Out of scope

- Same approved repository checkout (local filesystem location omitted):
  branch `feat/i2-demo-readonly-consumer`, supplied original clean base
  `008e6841af40225982dd2c256ac29db74cad7473`. That clean-base statement is
  historical, not a claim that the now-implemented working tree is clean.
- Backend delivered the three isolated files `ontology/demo_read.py`,
  `ontology/adapters/demo_read_odbc.py` and `ontology/operator_demo_read.py`.
  Unit Tester independently authored two test files. No new implementation
  work is queued by this status update.
- This session changes **only existing `docs/plan.md`**. All implementation,
  test and Code Reviewer results below are supplied handoff results, not
  Planner-executed tests, source inspection or independent requalification.
  Planner edits no source, contracts, tests or other documentation and performs
  no installs, live calls, self-review, commits or pushes.
- Isolation and §19.8 remain controlling: existing ontology uv/extras and
  explicit Government human-operator/native ODBC helpers; no fallback to
  fixtures/latest/governed evidence, no hosted dependency changes.
  `ontology/web/src/`, `ontology/api/`, `foundry/service/web/src/`,
  `foundry/service/`, `foundry/agents/`, `foundry/tools/`, `fabric/notebooks/`
  and `infra/bicep/` receive no newly authorized work.
- No HTTP/UI/model integration, monitoring expansion, imports, SQL writes/DDL,
  grants, publication/pins/releases, historical custody repair, Witness,
  infrastructure or governed activation. Repository documentation/PR
  publication is distinct from ontology publication. Any live SQL read still
  requires separate exact approval after independent source/test/docs reviews.

## Tasks

The original task definitions and detailed acceptance matrix are retained in
the historical planning checkpoint below. This table supersedes their former
all-pending status only, using the supplied actual outcomes.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| RO1 | Complete: original bounded plan independently approved without blockers. This new alignment awaits independent review. | Architect 73954cfd | Original plan | **Given** Architect's supplied original-plan approval, **when** reporting status, **then** retain that approval without extending it to this subsequent plan edit, authored contracts or live execution. |
| RO2 | Complete: §19.8/ADR amendment authored by Architect and independently Planner APPROVED. | Architect; independent Planner review | RO1 | **Given** the approved separate current-state admission/read/evidence contract, **when** describing the consumer, **then** retain its exact SQL/config/result/cleanup bounds and unchanged ordinary verify/governed refusals; no unresolved consumer-admission design blocker remains. |
| RO3–RO4 | Complete offline: three isolated implementation files delivered. | Backend | RO2 approved | **Given** the supplied implementation and independent source/test approval, **when** stating completion, **then** describe a default-off read-only library/operator CLI over SQL-returned demo rows, not a demonstrated live read, hosted integration or historical verification. |
| RO5 | Complete offline: independent tests and supplied corrections/rechecks passed. | Unit Tester; Backend owns source fixes | RO3–RO4 | **Given** the supplied network-blocked results below, **when** recording acceptance, **then** preserve actual suite groups and correction history without inventing full-suite coverage, summed unique counts, live qualification or Planner execution. |
| RO6 | Complete: Code Reviewer **41cacfaf APPROVED source and tests, no findings**, bound to final hashes in the supplied review. | Independent Code Reviewer | RO3–RO5 | **Given** that hash-bound final approval, **when** proceeding, **then** use the reviewed bytes and actual results; any later source/test change needs affected revalidation and independent re-review rather than inheriting approval. No digest literals are invented here. |
| RO7 | In progress: Docs Writer authors existing README/runbook/validation guidance; independent Architect review and review of this plan alignment remain pending. | Docs Writer; Planner owns this plan edit; same Architect 73954cfd independently reviews | RO6 complete | **Given** actual offline acceptance and no live read, **when** documentation is finalized, **then** keep README, roadmap, validation guidance and current plan consistent, preserve dated history and provide exact gated operator instructions; Architect must independently approve the final documentation and this stable alignment before publication. No author self-approval. |
| RO8 | **Not run; not qualified; separately gated.** Optional exact live SQL read and independent evidence check. | Authorized operator; independent verifier | RO2/RO6 complete; RO7 approved; separate exact approval | **Given** independently reviewed source/tests/docs and separate approval of actual private config/baseline/admission/code/query hashes, physical target/operator/principal, query scope, window/exclusion and evidence destination, **when** a reviewed invocation is explicitly authorized, **then** perform only that read and independently check its evidence. Until then record “live SQL read not run”; never infer success from offline tests. Even success leaves WRITE HOLD and historical verification failure unchanged. |
| RO9 | Pending: scoped repository publication and user notification, without merge. | Authorized coordinator/publication agent | RO6 complete; RO7 and this plan alignment independently approved; explicit RO8 live-pending disposition retained | **Given** stable reviewed source/tests/docs, **when** publishing, **then** commit/push/open the scoped PR, report actual CI and offline-complete/live-pending status, preserve unrelated work and request user review. No live read is required merely to publish this offline checkpoint, and publication grants no live authority. Planner does not commit/push. |

### Supplied offline validation and correction record

- Unit Tester authored **two independent test files**: **27 contracts + 11
  adapters PASS**; coupled checks **10 + 5 PASS**. Earlier reported groups were
  **71 + 21 + 20 + 32 PASS**. These are separately supplied run groups, not a
  deduplicated total or a claim that full contract/adapter discovery was rerun.
- Unit Tester found a **collation-placeholder mapping defect**; original
  Backend corrected it with strict mapping. Subsequent import/exception lint
  corrections passed. Source and tests **Ruff PASS**, schema validation
  **valid**, whitespace check **PASS**, per the handoff.
- The last import-only edit received **3 smoke checks PASS**. Code Reviewer
  subsequently **APPROVED final source and tests with no findings**, bound to
  final hashes. Preserve those external review bindings; this plan does not
  assert independently computed hashes.
- These results qualify offline behavior only. **No live SQL read was executed
  or qualified**, and no live identity, native-driver/target compatibility,
  current physical SQL contents or cleanup result is newly established here.
  Earlier population/reconciliation and diagram results remain separate.

## Risks

- Documentation is still being authored and independently reviewed; neither
  this alignment nor pending Docs Writer output may be described as approved.
  Later source/test edits invalidate reliance on unchanged final-byte bindings.
- Offline mocked SQL/identity/native tests do not establish live read success,
  target permissions, isolation behavior or server-side session closure.
  Missing precise live prerequisites/approval must stop, not trigger setup,
  fallback, retry or scope expansion.
- Reader success, if separately observed later, cannot reconstruct the missing
  instances write proof or terminal, explain the unknown failure cause, clear
  WRITE HOLD or qualify ordinary historical verification/governed activation.

## Open questions

- No original consumer-contract decision remains unresolved after independent
  §19.8/ADR approval. Remaining checkpoint gates are final documentation,
  same-Architect review of this alignment and documentation, then publication.
- Exact live private bindings and approval remain downstream, not supplied or
  authorized here. This checkpoint's publication disposition is
  **offline complete / live SQL read not run**.
- Historical instances proof/closure remains unresolved under WRITE HOLD;
  addressing it is not part of this checkpoint.

**HANDOFF — Same Architect 73954cfd:** independently review this stable
Planner-authored status alignment, separately from your prior original-plan
approval, and review Docs Writer's final existing-document updates when ready.
Implementation, independent offline tests and Code Reviewer 41cacfaf's
hash-bound source/test approval are complete per the supplied handoff;
documentation review and publication are still pending. After those gates the
authorized coordinator owns scoped publication with live SQL explicitly
not run. No self-review, live read, historical repair, HOLD clearance, Witness
or activation is authorized.

---

# Historical planning checkpoint — 2026-12-16: bounded read-only SQL demo consumer

Retained below as the original plan and acceptance matrix. Its all-pending,
contract-decision and next-action statements describe the earlier planning
stage, not current work. The current status above supersedes those statements
without rewriting their history.

## Goal

Deliver the smallest isolated, **default-off read-only Python library and
operator CLI** that demonstrably consume the already populated Fabric SQL
`ontology_catalog.ontology_i2` demo extension: the stored draft catalog and six
stored synthetic records, not an offline reconstruction. A bounded deterministic
Supplier→Part→Program demonstration must derive its result from those returned
rows and their explicit links, retaining provenance and evidence limitations.
Architect must approve the precise result/read/admission contract first.

**Current next action: independent Architect review of this plan, followed by
Architect-authored resolution of the §19 consumer/admission conflicts below.**
PR #93 completed the diagram/documentation closeout per the supplied handoff;
DP8 closeout is no longer the next action. Witness remains explicitly deferred,
not a demo prerequisite. This heading supersedes earlier next-action statements,
not their dated history or approvals.

**Accepted baseline — CURRENT-STATE RECONCILIATION ONLY; HISTORICAL WRITE
EVIDENCE INCOMPLETE.** Supplied independent reconciliation accepted
**1 DemoExtension / 2 DemoImportReceipt / 1 draft DemoCatalog / 6 DemoRecord**,
33 matching schemas, original 29 tables unchanged/empty/inactive, fixed snapshot
**2026-12-01**, quantity **2**, complete keys, four endpoint links and five
evidence links. Definitions' ordinary independent verification was accepted.
The instances historical write-proof file is **zero-byte**, its terminal record
is **absent**, the cause remains **unknown**, and historical session closure is
**unproven**. **WRITE HOLD persists.** Reader success must never become ordinary
instances `verify` success, evidence repair, an unlock or governed activation.
These are supplied facts, not fresh Planner SQL observations.

## Scope / Out of scope

- Working checkout: the approved repository root (local filesystem location omitted);
  branch `feat/i2-demo-readonly-consumer`; supplied verified-clean base
  `008e6841af40225982dd2c256ac29db74cad7473`. Planner has not independently run
  Git checks. This task edits **only this existing `docs/plan.md`**; no code,
  tests, new documentation, installs, live calls, self-review, commit or push.
- Implementation belongs in supporting `ontology/` modules and
  `ontology/adapters/`, with independent standard-library unittest coverage in
  `ontology/contracts/` and `ontology/adapters/`. Architect selects the minimum
  module/CLI names; do not extend the population CLI into a generic reader or
  change its historical `inspect`/`verify` meanings.
- Reuse reviewed pure schema/canonicalization helpers and applicable explicit
  Government profile, existing Azure CLI human-operator identity and Driver 18
  connection helpers. Existing `sql-preflight` extra suffices unless Architect
  identifies a concrete blocker; use only the isolated ontology uv project and
  existing extras. Preserve pinned population/recovery artifacts and source
  bytes; do not modify them merely to share a helper. No hosted dependencies,
  root virtual-environment migration or new dependency framework.
- A separate demo-only reader may validate the stored draft without publication.
  It must read exact catalog/version, extension and snapshot selections and
  validate returned catalog/record bytes, hashes, keys, joins and limits.
  Reviewed local artifacts may be validation expectations, **never returned
  data or fallback evidence**. No fixture/latest/default/governed-table fallback.
- **Frontend/API tasks: intentionally none.** Leave `ontology/web/src/` and
  `ontology/api/` unchanged. Hosted `foundry/service/web/src/`,
  `foundry/service/`, `foundry/agents/` and `foundry/tools/` remain unchanged.
  `fabric/notebooks/` is reference-only, with no loader rerun; `infra/bicep/`
  is unchanged. No replacement `frontend/` or `backend/` tree.
- Out of scope: hosted/HTTP/UI/model integration, general discovery/query/graph
  engine, publication/review-state transitions, pins/releases, imports, SQL
  writes or DDL, grants, repairs/retries/unlocks, Witness/authority deployment,
  infrastructure and new cloud setup. Documentation/PR publication below is
  **not** ontology publication. No live execution during planning or offline
  implementation/testing; any later live SQL read needs its own exact approval.

### Blocking contract decisions for Architect

1. **Consumer compatibility:** §19.1 forbids exposing demo rows to old readers,
   ADR 0012 keeps original readers unchanged, and §19.4 says postcommit
   reversal is “stop/use no consumer.” Explicitly define whether/how this new
   demo-only read contract may consume accepted current contents despite that
   wording and the held instances history. Do not silently interpret population
   authorization as consumer admission or weaken any governed reader.
2. **Admission/evidence distinction:** §19.4's closed mode matrix has no consumer
   mode; §19.5/ordinary `verify` require completed historical write evidence and
   dynamic provenance validation that the instances history cannot satisfy.
   Define a separate, narrowly admitted **current-state demo read**, its trusted
   private bindings and accepted reconciliation reference, and its honest
   validation limits. If no such explicit exception is approved, stop before
   implementation/live use rather than bypassing `validate_dynamic`,
   `Ledger.completed_write`, published-only constructors or existing refusals.
   No manufactured completed write, terminal, timestamp proof or release.
3. **Precise SQL/config/custody:** specify the allowlisted SELECTs and projections,
   parameter bindings, catalog/version/source/snapshot, Government physical
   target/operator/principal/visibility checks, finite windows, byte/row/time
   budgets, stable-view strategy, drift detection and cleanup/error behavior.
   Decide whether schema/base emptiness checks use only bounded metadata/counts;
   never consume governed operational rows as an alternate evidence source.
   Define how existing target-ledger exclusion and immutable held history are
   respected, whether any local read-attempt records are necessary, and durable
   redacted evidence destination/protection. Local evidence must not amend,
   replace or clear the historical write proof/latch. No arbitrary SQL,
   request-selected targets, implicit credentials or new permissions.

## Tasks

All tasks are pending at this checkpoint; dependencies are gates, not claimed
approvals. Backend writes implementation; Unit Tester independently authors
tests; neither Planner nor an artifact's author approves their own work.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| RO1 | Independently review this bounded checkpoint. | Architect | Supplied PR #93 closeout and accepted current-state baseline | **Given** this Planner-authored plan, **when** reviewed, **then** issue an explicit independent disposition and retain WRITE HOLD, Witness deferral and all exclusions; do not treat review as a live-read permit. |
| RO2 | Author the minimal demo-consumer contract amendment in existing `docs/api-contract.md` §19 and ADR 0012, identifying the isolated module boundaries and resolving all three blocking decisions above. | Architect; independent Planner review of Architect output | RO1 approved | **Given** the missing instances historical proof and existing consumer/verify restrictions, **when** the contract is independently reviewed, **then** it explicitly admits only the bounded current-state read, fixes query/config/result/evidence/error/bounds rules, leaves ordinary verify and governed readers fail-closed, and identifies a separate live-read gate. Unresolved admission blocks RO3. |
| RO3 | Implement minimal read-only SQL acquisition and validation under `ontology/` / `ontology/adapters/`, preferring existing identity/ODBC helpers without mutating pinned history. | Backend | RO2 independently approved | **Given** disabled or invalid input, **when** invoked, **then** no file/credential/driver/network side effects occur before the contract's admission gates. **Given** approved explicit settings and injected rows, **when** reading, **then** only fixed bounded read queries execute, exact draft/extension/receipt/record joins and hashes are validated, drift/overflow/missing evidence fails closed, and no insert/update/delete/DDL/grant/commit-for-write or fallback path exists. Connection consistency, deadlines and cleanup follow the approved contract. |
| RO4 | Add the default-off library demonstration and explicit operator CLI over RO3's returned SQL rows. | Backend | RO3 | **Given** validated stored catalog and six records, **when** the explicit synthetic demonstration runs, **then** its bounded dependency result follows stored supplier/part/program records, four endpoints and five evidence input links, reports quantity 2 at 2026-12-01, retains draft status and approved receipt/catalog/source/hash provenance, and labels one synthetic group, no schedule impact and no source history. **Given** missing/changed SQL rows or failed admission, **when** requested, **then** no fixture-generated success, stale result or automatic retry is returned. CLI output/errors are redacted; full private evidence follows RO2. |
| RO5 | Independently author and run network-blocked unittest coverage for library, adapter and CLI; test actual acquisition-to-result data flow, not only a fixed expected answer. | Unit Tester | RO2; RO3–RO4 implementation available | **Given** independently constructed synthetic SQL responses and mocked identity/ODBC, **when** the validation sequence below runs, **then** cover disabled/import/CLI side effects, strict arguments/config, wrong cloud/tenant/operator/principal/target, stale approval, incomplete visibility, missing/extra/tampered rows, raw/canonical/manifest/schema hash mismatch, wrong draft status/catalog/snapshot/quantity, duplicate or incomplete keys, broken endpoint/input/receipt joins, overflow, drift, timeout/cancellation/cleanup/evidence failure and no retries. Prove approved row changes affect or invalidate the result rather than being ignored; fixture/document generators cannot supply missing runtime rows. Spy on every SQL dispatch to prove read-only allowlisting and assert historical hold/evidence and original governed refusals remain unchanged. Report actual results, not the baseline's old counts. |
| RO6 | Independent source-and-test gate, including preservation of governed reader and ordinary verify behavior. | Code Reviewer | RO3–RO5 complete | **Given** the exact source/test diff and actual offline results, **when** reviewed, **then** independently approve both or return numbered findings; verify no path promotes draft, resolves live source provenance names, bypasses history checks, mutates held custody, imports hosted runtime dependencies or leaks sensitive diagnostics. All blocking findings require correction and independent recheck before live-read preparation or publication. |
| RO7 | Update existing demo README, roadmap, validation record and current plan status with precise offline results and gated operator instructions; preserve dated history. | Docs Writer; Architect independently reviews documentation | RO6 approved | **Given** the implemented CLI and actual reviews/tests, **when** docs are updated, **then** README demo guidance, `docs/ontology-roadmap.md`, `docs/testing-and-validation.md` and this plan consistently distinguish implemented/offline-tested, live-read-pending or actually observed read results from historical write verification. Instructions give numbered actions, exact checkout/commands, preprovisioned prerequisites/private files/approvals, expected results and redacted failure reporting. Existing obsolete current-next-action text becomes dated history; no invented live command flags, approval or results. |
| RO8 | Optional separately approved exact live SQL read and independent result check; not authorized by this plan or offline review. | Authorized operator; independent Unit Tester/verifier | RO2 precise read/config approved; RO6 and RO7 approved; separate exact-target/operator/query/config/window/evidence approval | **Given** that separate live-read approval and already available identity/rights, **when** only the reviewed consumer invocation runs, **then** capture bounded fresh SQL-derived output/provenance and independent validation against the approved current-state contract, with no writes, fallback or history repair. Stop on mismatch or inability to retain required evidence; report no live success until actually observed. Success remains current-state demo consumption only; WRITE HOLD, absent terminal and ordinary verify failure remain. If approval is not supplied, record “live SQL read not run” and do not call SQL. |
| RO9 | Publish the coherent independently reviewed checkpoint through scoped commit/push/PR and notify the user, without merge. | Parent/coordinator or authorized publication agent; Architect final documentation gate | RO6–RO7 approved; actual RO8 result or explicit live-pending disposition recorded | **Given** stable reviewed source, independently authored tests and Architect-reviewed docs, **when** publishing, **then** include only scoped changes, report actual CI and live-read status, preserve unrelated work and historical evidence, and request user review. Publication does not grant live-read/write authority or assert all-green CI without evidence. Planner does not commit/push or self-review. |

### Offline validation sequence for downstream Unit Tester

These are planned downstream checks, **not commands run or a request for the
user to run them now**. For every step use the approved repository root as the
working directory (local filesystem location omitted).
Prerequisites: Python 3.13, uv, the existing locked ontology dependencies and
`sql-preflight` extra preprovisioned; no cloud credentials/live approval needed
or usable in these network-blocked tests. Any dependency provisioning is a
separate preparation action, not permission to change hosted dependencies.

1. Validate unchanged catalog contracts:
   `uv run --project ontology --locked --no-sync python ontology/contracts/validate.py`.
   Expect successful schema/reference validation; report command, exit status
   and safe validation failure identifiers if unsuccessful.
2. Run contracts and independent consumer/library/CLI regressions:
   `uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_*.py'`.
   Expect all tests passing with SQL/network/identity mocked or blocked,
   including existing ordinary-verification refusals; report actual counts and
   failing test IDs with redacted diagnostics.
3. Run adapter/identity/ODBC regressions using existing extras:
   `uv run --project ontology --locked --no-sync --extra sql-preflight --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_*.py'`.
   Both existing extras must be preprovisioned for the full adapter suite.
   Expect passing tests, no live token/SQL calls and no weakened delegated
   published-only behavior; report actual counts and safe failing test IDs.
4. Check scoped whitespace with `git diff --check`; expect no findings.
   Report affected paths/line numbers on failure, never private file contents.
   UI/Playwright checks are not selected because no UI/API behavior changes;
   any proposed UI/API change stops for rescoping rather than adding that work.

## Risks

- A fresh matching read cannot recover the zero-byte historical proof or prove
  old transaction/session closure. “Verified consumer” wording must not obscure
  this distinction; §19 admission must be resolved explicitly before coding.
- Existing population dynamic validation deliberately depends on completed
  history, while published-only I2/I4/delegated readers reject drafts. Reusing
  either by relaxing checks would violate isolation; extracting a helper must
  not change pinned artifacts or broaden production admission.
- Separate SELECTs may observe inconsistent/drifting state despite WRITE HOLD,
  which is a local operational restriction, not a SQL security boundary.
  Architect must choose bounded consistency/recheck semantics without new
  writes, grants, infrastructure or an unsupported isolation assumption.
- Metadata visibility and existing SQL rights may be insufficient; fail closed,
  do not provision/escalate. Operator Azure CLI identity does not establish
  hosted-user OBO authorization or production qualification.
- Provenance text naming Gold objects is not permission or instruction to query
  them. The six demo documents support one bounded synthetic dependency only,
  not full Gold completeness, schedule impact, source history or generalized
  model/ontology integration.

## Open questions

1. What exact §19/ADR amendment admits this separate consumer under the held
   historical state, and which accepted reconciliation evidence can it cite
   without claiming missing dispatch/time/session proof? Architect must resolve.
2. What is the smallest approved typed result and CLI output that demonstrates
   stored-data dependency consumption while retaining complete private
   provenance and redacted public diagnostics?
3. Which exact SELECTs, stable-view/recheck strategy, finite budgets, protected
   config/read authorization and local evidence/exclusion rules are approved?
   Reuse helpers where compatible; do not reuse consumed population permits.
4. Who supplies and independently checks the separate precise live-read
   approval, and will this checkpoint publish offline-tested/live-pending or
   include a separately authorized observed SQL read? No answer is inferred.

**HANDOFF — Architect:** independently review this bounded plan (no Planner
self-review), then author the explicit §19/ADR consumer/admission resolution
for independent review before Backend implementation. Unit Tester independently
authors tests; Code Reviewer gates source/tests; Docs Writer updates existing
guidance with Architect review; the authorized coordinator owns publication.
No live SQL read is authorized yet. Preserve current-state-only acceptance,
unknown historical failure cause, absent terminal, WRITE HOLD and deferred
Witness throughout.

---

# Historical checkpoint — 2026-12-16: current-state reconciliation accepted; WRITE HOLD remains

Retained below without rewriting its dated body. Its remaining-DP8-review,
branch and “no new implementation phase” statements describe the prior
checkpoint, not the user-approved read-only consumer scope above. PR #93
closeout is supplied as complete; no historical write acceptance is expanded.

## Goal

Record the delivered bounded Fabric `ontology_catalog.ontology_i2` demo and
completed DP8 visual validation; only independent final plan review/closeout
remains. **CURRENT-STATE
RECONCILIATION ONLY — HISTORICAL WRITE EVIDENCE INCOMPLETE.** This section
supersedes historical next-action/status statements below; it does not rewrite
their approvals or failed outcomes.

Supplied independent UnitTester durable reconciliation and CodeReviewer
**APPROVED current-state reconciliation only**: all 33 reviewed schemas match,
the original 29 tables remain unchanged/empty/inactive, and the demo extension
contains **1 DemoExtension / 2 DemoImportReceipt / 1 DemoCatalog / 6 DemoRecord**.
The unchanged draft `0.1.0` and all six synthetic documents match, including
complete keys/provenance, four endpoint links, five evidence links, snapshot
`2026-12-01` and quantity 2. Definitions' ordinary independent verification
was accepted.

Instances received a COMMIT acknowledgement, but historical write evidence is
a zero-byte file and the terminal record is absent. Ordinary instances verify
failed closed. The cause remains unknown and historical session closure is
**UNPROVEN**. Current matching contents do not establish full normal-workflow
success, repair history or clear the **WRITE HOLD**.

**Supplied publication status:** user merged PR #92's 14 files into main at
`f55d23d4a1ec649099a682368b88bdfad13abf37`. Final CI: **9 passed, 1 cancelled**
(`authority-foundation`), not a proven assertion failure or an all-green run.
This supersedes earlier intermediate CI counts for this checkpoint only.
These are supplied results, not Git/cloud/test checks performed by Planner.

## Scope / Out of scope

This alignment edits only this existing `docs/plan.md` in
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/catalog-demo-population-publication`,
branch `docs/i2-demo-checkpoint-alignment`, supplied base `f55d23d4a1ec649099a682368b88bdfad13abf37`.
Planner is the original plan author; the same independent Architect
`be0f266a...` reviews this alignment. No self-approval is asserted.

The editable two-page `docs/architecture/catalog-demo.drawio` and four
accompanying runbooks were Architect-approved and XML/geometry/link-checked.
**Supplied final DP8 visual verdict — 2026-12-16: the same independent
UnitTester APPROVED both revision-1 pages.** Page 1 initially required correction
of the “governed path only” Witness connector label overlapping the Future
Governed Authority body. The documentation-only correction resolved the overlap;
the recheck found legible edges/legend, no clipping and clear Witness deferral.
Page 2's PNG was byte-identical to its previously accepted rendering.
Official draw.io **26.0.16** produced actual SVG output, with Chromium PNG
rendering locally; no cloud/SQL was used. Rendering left source bytes unchanged.
Final publication diagram SHA-256:
`f0854935644aaf422105b46ecad6c8017487f1e081d82d4e69709286ad910f7d`.
These are the parent's supplied independent results, not Planner-executed
rendering or visual self-review.

No new implementation phase is authorized. Preserve all original artifact,
failed-run, composite-recovery and custody history, including missing evidence
and the absent terminal. No retry/replay, unlock/reset, SQL/cloud operations,
Witness deployment, governed activation, catalog publication, assignment,
grants or hosted changes follow. Documentation publication is not ontology
publication. `ontology/web/src/`, `ontology/api/`, supporting executable
`ontology/` modules, `foundry/service/web/src/`, `foundry/service/`,
`foundry/agents/`, `foundry/tools/`, `fabric/notebooks/` and `infra/bicep/`
are unchanged by this task. No code/tests, installs, commits or pushes.
Future consumer/UI/cloud or other feature work needs a separate bounded
checkpoint; it is not DP8 closeout.

## Tasks

Statuses below summarize supplied results; original task definitions and
historical review statements remain preserved below.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| DP1–DP3; DP5 | Contract, implementation and independent source/test review delivered; not a new implementation queue. | Architect; Backend; UnitTester; CodeReviewer | Existing reviewed contracts | **Given** the supplied delivered source/test checkpoint, **when** reporting status, **then** retain its scoped approvals without inferring successful instances history or broader runtime qualification. |
| RC1–RC4; DP4 | Historical migration recovery/verification and definition population completed; definitions normally verified. | Architect; Backend; UnitTester; CodeReviewer; operator/verifier | Historical exact-state gates | **Given** completed recovery and accepted definitions, **when** summarizing them, **then** preserve original failures, composite provenance and fixed custody dispositions; do not queue another migration/recovery/import. |
| DP6 | Current six-record contents independently reconciled; historical instances write proof incomplete. | UnitTester; CodeReviewer | Delivered instances write and durable reconciliation | **Given** accepted current 1/2/1/6 and missing historical proof, **when** stating completion, **then** use the current-state-only label, retain unknown cause/unproven closure and WRITE HOLD, and never call ordinary instances verification successful. |
| DP7 | Two-page editable diagram and four runbooks delivered and Architect-approved. | Docs/diagram author; Architect | Qualified DP6 status | **Given** the delivered artifacts, **when** reporting validation, **then** distinguish XML/geometry/link checks from visual qualification and retain all history/authority caveats. |
| DP8-V | Complete: both revision-1 pages independently visually APPROVED after the single page-1 label correction. | Independent render agent `4dc115b3...`; same UnitTester; parent supplied actual result | DP7 | **Given** the final diagram hash above, **when** locally rendered and independently inspected, **then** both pages are legible/nonclipping, the overlap is resolved, Witness deferral is clear and page 2 remains unchanged; source bytes remain unchanged by rendering. Supplied result meets this bounded visual check only. |
| DP8-C | Actual visual result recorded; same Architect independently reviews this stable plan alignment for documentation closeout. | Planner authors status; same Architect `be0f266a...` reviews; parent coordinates closeout | DP8-V complete | **Given** the actual visual approval and scoped prior approvals, **when** closing this documentation checkpoint, **then** use the independent Architect's actual review disposition, not Planner self-approval; retain the data audit gap and WRITE HOLD and authorize no new implementation or live operation. |

## Risks

Current-state acceptance cannot replace missing historical evidence or prove
session closure. Cancellation is not proof of an assertion failure. The completed
local visual check qualifies only these diagram pages, not data-write history
or runtime behavior. None warrants invented history, automatic remediation or
expanded scope.

## Open questions

- No visual findings remain open in the supplied final verdict. Independent
  final plan review/closeout is the remaining DP8 gate, not a feature phase.
- Historical instances proof/closure remains unresolved, not a newly authorized
  recovery task. Any future disposition requires a separate bounded review.

**HANDOFF — Same Architect `be0f266a...`:** independently review this stable
plan alignment for final DP8 documentation closeout. Visual validation is
complete per the supplied independent verdict; current-state-only acceptance,
historical audit gap and WRITE HOLD remain unchanged. No new implementation
phase or live operation is authorized.

---

# Historical checkpoint — 2026-12-16, before recovery execution: bounded migration completion

The following is retained verbatim apart from its historical heading.
Its implementation/review-pending and next-action statements describe that
earlier checkpoint, not current work or renewed execution authority.

## Goal

**2026-12-16.** Planner independently **APPROVED** Architect-authored
`docs/api-contract.md` §19.7 and ADR 0012's exact-state recovery amendment:
no blocking contract findings. This is approval of Architect output, not this
Planner-authored checkpoint, source/tests, a recovery permit or live execution.
**Architect review of this checkpoint remains pending.**

Failed run `28e5b742-1af1-47be-a5ef-b7eb6cd35309` acknowledged only DDL slice 1;
the confirmed source defect is unquoted reserved `checkpoint`. Original evidence
and ledger remain preserved/latched; no definitions or instances were imported.
Supplied independent UnitTester reconciliation reports only exact-schema empty
DemoExtension added, the other three demo tables absent, and the original 29
unchanged/empty. The private reconciliation summary SHA-256 is
`ef6650d800ef25b0c62da4a2f216236933b606893a36ae97ce3bb7c4ab288f53`.
Full raw observations were not retained; Planner did not inspect the target or
independently verify these private files. Fresh complete durable recovery
before-state capture is mandatory.

## Scope / Out of scope

§19.7 controls this checkpoint and supersedes conflicting next-action wording
below. Preserve original commit `588d1e5`, original SQL/manifest bytes/hashes and
all failed evidence/ledger records. Backend's new reviewed correction must quote
every executable `[checkpoint]` reference without changing logical semantics.
Recovery dispatch is only three corrected CREATEs plus the singleton INSERT,
never the retained first CREATE, under a new exact permit in the same ledger.
Only durable recovery evidence plus independent verification permits the
append-only completion event resolving the specified failed/recovery runs.
Definitions then instances retain their own corrected manifests, permits and
verified composite predecessor; the demo is not populated yet.

No drop/reset/retry, generic unlock, authority detour or renewed general
population authorization. Witness remains deferred. Frontend/API and hosted
paths remain unchanged: `ontology/web/src/`, `ontology/api/`,
`foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`, `foundry/tools/`.
No notebook reruns or infrastructure changes. This Planner session edits only
this existing plan; no code/tests, installation, cloud access or live writes.

## Tasks

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| RC1 | Review this checkpoint, separately from Planner's contract approval. | Architect | §19.7/ADR contract APPROVED | **Given** this Planner-authored status, **when** independently reviewed, **then** approve it or identify exact discrepancies; no Planner self-review. |
| RC2 | Implement the minimal correction/recovery and new versioned artifact/registry pins in supporting `ontology/` modules, `ontology/adapters/` and `ontology/migrations/`. | Backend | RC1 | **Given** the retained failed history, **when** recovery is selected, **then** enforce §19.7's exact four-slice envelope, same-ledger custody, durable state checks, honest composite provenance and failure-specific completion; retain all other refusals. |
| RC3 | Independently test and review source/tests. | UnitTester; CodeReviewer | RC2 | **Given** injected clients with network blocked, **when** existing ontology unittest discovery runs, **then** cover §19.7's failure, custody, provenance and predecessor cases and retain production refusals; report actual results. Use the existing contract/adapter suites, no new framework or Playwright for unchanged UI. |
| RC4 | Prepare exact operator instructions/permit, then perform bounded recovery and independent verification. | Authorized operator; independent verifier; documentation author | RC3 approved; protected exact operator/window/artifact permit | **Given** fresh durable exact partial-state evidence, **when** four remaining slices and independent verification succeed, **then** retain durable evidence and append/fsync only the specified completion event before later-stage writes; otherwise retain partial state/latch and stop. Instructions must give checkout, prerequisites, exact implemented actions, expected results and redacted failure reporting. |

## Risks

Missing raw prior observations cannot establish current state. Drift, unsupported
syntax/driver behavior, partial dispatch or evidence/cleanup/persistence failure
must stop safely under §19.7; offline approval establishes no live success.

## Open questions

No blocking recovery-contract questions remain. Corrected artifact pins,
implementation/test results and protected current target/window bindings remain
downstream deliverables, not facts established by this checkpoint.

**HANDOFF — Architect:** independently review this minimal plan checkpoint.
Backend/UnitTester/CodeReviewer then own implementation and independent
validation; operator/verifier own separately permitted recovery. No self-review
or live execution is claimed.

---

# Prior amendment: actual Fabric I2 demo population, then draw.io artifact/roles page

## Goal

**2026-12-16; author: Planner; reviewer: Architect; review pending.**
Populate the actual Fabric database `ontology_catalog`, schema `ontology_i2`,
with bounded synthetic demo definitions and then actual synthetic business
instances, followed by a draw.io artifact/roles page. Witness is explicitly
deferred by the user: it is **not a demo precondition**, but remains required
where specified for future governed production activation. No production
authority refusal is relaxed.

This amendment supersedes conflicting next-work sequencing below, including
the pilot deployment sequence and the prior governed-bootstrap proposal's
Witness/genesis prerequisites **for this isolated demo import only**. Historical
results are retained, not new approvals or current target observations.
Working checkout:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/catalog-demo-population`;
branch `feat/i2-demo-population`, supplied base
`ed44183673995b3b3530b60705160bb2c0d2fbf6` (coordinates not git-verified here).
All paths/commands below are relative to that checkout root. Root-checkout
dirty work is unrelated and must remain untouched. This task changes this plan
only; no code, tests, diagram, private-input inspection or live operation occurs.

## Scope / Out of scope

- **Checkpoint 1 — actual definition population:** implement and independently
  test/review a default-off executable operator loader and minimum versioned
  draft-compatible I2 extension; after separate exact-target approval, apply
  it and import the unchanged
  `ontology/contracts/fixtures/supply-chain.catalog.json`
  (`quartermaster-supply-chain`, draft `0.1.0`). Reconcile committed readback.
  Metadata-only success is **not full demo data**.
- **Checkpoint 2 — actual instance population:** separately bounded executable
  import/readback of synthetic supplier, part and program instances, `supplies`
  and `requires` relationships, and direct-dependency evidence, using existing
  definitions/examples and the fixed `2026-12-01` snapshot. This is a second
  checkpoint because current operational records require a release; do not
  manufacture one. Implement a minimal draft-linked demo instance representation
  in the same `ontology_i2` extension if needed, not a production lifecycle.
  Reuse applicable example values/keys/links, not its mock publication wrapper.
  A blocker must identify the exact unsupported mapping/representation and the
  remaining bounded import; it must not redirect work into Witness or pilot.
- Existing I2 SQL admits only published/retired catalog revisions and constrains
  operational rows through Release. The fixture is a draft and there is no live
  loader. Architect must specify the smallest additive, separately identified
  demo draft/instance storage and import-receipt contract under `ontology_i2`,
  leaving pinned existing formats, published/retired constraints and readers
  unchanged. Do not populate production FormatRegistry/StoreState to imply
  activation, clear fences, or route demo content through published readers.
- Backend work belongs in supporting `ontology/` modules and new reviewed
  migrations/manifests under `ontology/migrations/`; reuse applicable
  `ontology/sql_*` profile/preflight/initialization patterns without injecting
  live clients into synthetic-only `SqlDependencies`. JSON Schema/reference
  validation remains authoritative. `ontology/operational_example.py` requires
  an already published document: do not call it with a relabelled draft.
- **Frontend:** no UI changes to `ontology/web/src/` or `ontology/api/`.
  Hosted `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and
  `foundry/tools/` remain unchanged. `fabric/notebooks/` is reference-only for
  existing synthetic source definitions/examples; never rerun its existing-demo
  loaders. No infrastructure work in `infra/bicep/` is planned; any newly needed
  Azure resource/configuration is a separately reviewed IaC scope.
- Out of scope: cloud pilot, SQLite substitute, invented lifecycle/review/
  publication/grants, assignment/binding/sealed-dataset fabrication, authority
  bootstrap/qualification, Witness deployment, hosted activation, models,
  live source discovery and customer/non-synthetic data. Operator identity
  does not demonstrate hosted-user authorization; hosted OBO stays mandatory.

## Tasks

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| DP1 | Review this amendment; define minimum additive draft/instance physical contract and finite import manifests in existing design docs. | Architect | — | Given the inert-shell history, draft fixture and release-dependent operational tables, when the contract is reviewed independently, then exact objects/rows, hashes, limits, identity, transaction boundaries and old-reader exclusion are fixed without publication, grants or Witness prerequisites. |
| DP2 | Implement checkpoint-1 migration and executable draft-definition loader/readback in `ontology/`. | Backend | DP1 approved | Given validated unchanged draft bytes and an approved private target configuration, when explicit apply is selected, then only enumerated demo-extension rows are written, canonical content and provenance are preserved and a fresh connection reads back exact content/hash/counts; default invocation performs no writes. No mock-only milestone or arbitrary SQL runner substitutes for execution. |
| DP3 | Independently author/run negative and positive tests; independently review migration, loader and test coverage. | UnitTester; independent Code Reviewer; Architect reviews test changes | DP2 | Given injected SQL/identity clients with network blocked, when validation runs, then wrong target/identity/schema/input, duplicate/conflicting/partial state, tampering, bounds, transaction failure and ambiguous commit fail safely; success checks exact rows and readback, and all production refusal regressions pass. Implementation authors do not approve their own work/tests. |
| DP4 | Perform approved private preflight, migration, definition import and independent reconciliation. | Authorized operator; independent evidence reviewer | DP3 approved; fresh named-target approval | Given exact reviewed artifacts and private bindings, when checkpoint 1 executes once within approved limits, then actual `ontology_catalog.ontology_i2` draft definitions match input and receipt, unintended production rows remain unchanged, and the result is labelled definitions-only, not full demo population. |
| DP5 | Implement and independently test/review checkpoint-2 bounded draft-linked business-instance import and readback. | Backend; UnitTester; independent Code Reviewer | DP1; DP2 | Given existing synthetic examples and the admitted draft, when the explicit finite manifest is validated, then counts by kind, complete keys, endpoint links, evidence inputs, snapshot and provenance are fixed; executable import preserves them without a release, pin, sealed dataset or changed published semantics. Unsupported fields stop explicitly rather than being invented. |
| DP6 | Execute real instance import and independently reconcile full bounded demo population. | Authorized operator; independent evidence reviewer | DP4; DP5 approved; separate exact-write approval | Given checkpoint-1 readback and approved checkpoint-2 manifest, when actual instance writes/readback complete, then exact entity/relationship/evidence counts, hashes, keys, links and provenance match, and zero unauthorized production changes are evidenced. Only now may this bounded dataset be called populated; omissions and scope remain explicit. |
| DP7 | Deliver editable `docs/architecture/catalog-demo.drawio` with an artifact/roles page; align existing deployment/validation docs. | Docs/diagram author | DP6, or explicitly labelled partial status if DP6 blocked | Given reconciled results, when the diagram/docs are produced, then they distinguish definitions from instances, actual from proposed artifacts, operator/importer/tester/reviewer roles from permission grants, unchanged production authority and deferred Witness. Include exact runnable commands, private prerequisites, expected outputs and stop/recovery guidance; no secrets or unexecuted success claims. |
| DP8 | Independently review diagram/docs and checkpoint evidence; hand off scoped delivery. | Architect; independent documentation reviewer | DP7 | Given the editable diagram and evidence, when independently opened and compared, then the artifact/roles page is readable, valid draw.io, accurately reflects checkpoint completion and deferral boundaries, and discrepancies are resolved before delivery. No self-review or live authority inference. |

### Execution and validation gates

1. **Private target checks before any write:** a separately authorized operator
   verifies protected local configuration, exact Government tenant/operator,
   host/database membership, `ontology_catalog`, `ontology_i2`, existing schema
   fingerprint and current contents/permissions. Record safe hashes/counts,
   not credentials, principal details or private endpoints in tracked docs.
   Old empty-shell evidence/expired permits are not reusable authorization.
   Missing rights stop; no grant creation or identity fallback.
2. **Safe executable writes:** fix allowlisted objects, finite rows/bytes/time/
   attempts and raw-input/canonical/artifact hashes before execution. Use
   parameterized values and explicit transaction ownership. Migration and each
   import have separate approvals/receipts; partial DDL is not atomic success.
   Refuse existing/conflicting or unexplained partial targets; no upsert,
   overwrite, adoption, automatic retry/resume or cleanup. Confirm rollback
   where known; ambiguous commit means stop/unknown and separately approved
   inspection, never claimed rollback or a second write attempt.
3. **Independent offline validation:** UnitTester works from the checkout root
   above with Python 3.13/uv and locked ontology dependencies. Run
   `uv sync --project ontology --locked`, then
   `uv run --project ontology --locked python ontology/contracts/validate.py`
   and `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`.
   New loader tests belong in that existing unittest discovery root; isolate/
   mock driver, credential and network operations. Expected result: validation
   and affected/regression suites pass with no live connections. Report failed
   test IDs/fixed error codes and redacted counts, not private SQL/errors.
   No Playwright needed without UI changes; any later approved isolated UI
   change uses existing `npm --prefix ontology/web run build` and
   `npm --prefix ontology/web test`, not a replacement frontend/test framework.
4. **Live proof, not mock inference:** operator instructions must supply exact
   implemented commands, explicit working directory, prerequisites/approvals,
   expected rows and failure-report fields before execution. Independently
   reconcile fresh-connection readback and before/after production invariants.
   Source/test approval is not live permission. Planner runs none of these.

## Risks

- Fabric DDL/transaction/driver behavior and effective permissions need private
  target checks; mocks cannot prove them. Stop on incompatibility, not fallback.
- Existing operational examples are release-dependent. Draft demo storage must
  not masquerade as governed records; bounded second-checkpoint work is the
  remedy, not fabricated publication or expanded authority work.
- Partial/unknown writes require explicit reconciliation; destructive rollback
  or rerunning notebook loaders over the existing demo is not authorized.

## Open questions

- Architect: exact smallest additive draft and draft-instance objects, physical
  extension identifier and count/byte limits? Resolve once in DP1, preserving
  all published semantics and production activation refusals.
- Private operator: current target bindings/state, existing least privileges,
  approval window and exact permitted migration/import manifests? Keep private;
  no target inspection is part of this planning amendment.

**HANDOFF — Architect:** review this amendment in this exact checkout's
`docs/plan.md`; Planner is its author, not its reviewer. This is the only file
changed by this task. No implementation, testing, diagram or live result claimed.

---

# Historical checkpoint: functional synthetic ontology cloud pilot — code/tests APPROVED; documentation review and deployment pending

## Goal

**2026-12-15; user-approved scope supplied at 20:26.** Deliver an actual,
separately labelled **synthetic cloud pilot**: Government Entra sign-in,
server-scoped catalog/use-case roles, certificate-backed per-user OBO for
**every Fabric SQL read and mutation**, and durable SQL catalog management.
Required functionality is browse, copy/new draft, edit/save, JSON Schema and
reference validation, independent-person review, publish, exact published
version assignment, retire, unassign and revision/history inspection.
This is not a read-only demonstration or another authority/witness checkpoint.

Worktree:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/ontology-cloud-pilot-0cff1c05`;
branch `feat/ontology-cloud-pilot-0cff1c05`; supplied baseline
`e399c3cf6a4b3b3e33a10e9bf54d63773bafb37e`.
Coordinates/baseline are user-supplied, not independently git-verified here.
All relative paths and downstream commands in this section refer to this
worktree root, not its parent. Do not inspect nested `.local/` artifacts,
credentials or custody paths. No actual SQL target is needed to implement:
use synthetic placeholders in tracked configuration.

**Current authorization/status:** offline implementation and independent
source/test reviews are complete per the supplied handoff below; documentation
is being authored/reviewed. This Planner update changes only this plan and
performs no tests, builds, lint, installs, commits or cloud operations.
Reported results are supplied independent outcomes, not Planner executions or
implementation review. Architect `9de90db7` reviews this update next; Planner
does not review this plan. Historical checkpoints below remain separately scoped.

### Completed offline outcomes — supplied 21:32 handoff

- Architect `9de90db7` **APPROVED** the original pilot plan without edits.
  Architect-authored ADRs 0009–0011 and API contract §18
  (`/ontology-pilot/v1`) received this Planner's independent **APPROVED**
  disposition. The same Architect's narrow ADR 0011 RG/ACR bootstrap
  amendment also received this Planner's independent **APPROVED**
  disposition. These are design approvals, not live permissions.
- **All pilot code and independent tests are APPROVED** by the same
  independent reviewers: Backend `761`, UI `162`, Infra `77`, including
  the new subscription-scope RG + dedicated-ACR-only bootstrap.
  Reported permission, cancellation, deadline, numeric, CSP and four UI
  findings were fixed and closed. No remaining source-review finding is
  asserted by this handoff.
- Final offline results: **32 pilot API**, **26 pilot contracts**,
  **18 IaC**, **34 pilot browser**, plus **4 actual-bundle MSAL/CSP**
  checks, **all PASS with zero skips**. The four bundle checks exercise
  the actual built browser bundle under the tested policy; they are not
  live Entra sign-in or hosted Government ingress qualification.
- Earlier regression runs reported **146 API**, **291 catalog** and
  **282 local** checks passing. These are earlier, separate regression
  results, not additional final pilot cases or a claim that every suite
  was rerun together.
- **Seven Bicep sources compile/lint clean.** The actual emitted Backend
  settings passed the settings-loader check with sockets blocked.
  This establishes offline configuration compatibility, not connection,
  permission, SKU/API availability or deployment success.
- **No Docker or Podman was available: no image build or container start
  occurred.** Container/context sources are approved, but image/native
  driver execution remains unverified. No native SQL/OBO qualification,
  cloud writes or deployment occurred; **no pilot PR exists yet**.

**Documentation in progress:** DocsWriter `3f` is authoring the four existing
runtime/overview/deployment/validation documents after code approval.
The original infrastructure author's delivered guide,
`infra/bicep/ontology-pilot/README.md`, is separately **Architect APPROVED**.
The four runtime/overview/deployment/validation documents remain pending
DocsWriter completion and Architect review; this plan update also awaits review.
No documentation publication, commit,
push, PR or merge outcome is claimed.

### Exact remaining gates and first cloud sequence

1. Finish documentation and obtain Architect `9de90db7`'s review of this
   plan update and the respective documentation deliverables. Delivery owner
   then publishes only the scoped reviewed checkpoint under applicable
   publication authority; no commit/PR action belongs to this Planner task.
2. Obtain initial owner approval for available concrete bindings and
   bootstrap/build authority: exact subscription/RG/registry, Government
   location/API choices, reviewed bootstrap/build artifacts, and build/
   deployment identities and permissions. The image digest does not exist
   yet and is not a bootstrap prerequisite. Later stages require their complete
   approved bindings: hosting SKU/network, known Fabric host/database and
   pilot-only namespace, reviewed migration/grant digests, protected server/SQL
   admission manifest and principal/person mappings, SPA/API registrations/
   scope/redirect/consent, and version-pinned certificate custody/access.
   Verify least privileges and real target behavior separately; placeholder
   values and offline approvals are not substitutes.
3. Under separate named-resource preview/apply approval, use the reviewed
   `infra/bicep/ontology-pilot/bootstrap.bicep` and
   `modules/registry-bootstrap.bicep` to create only the new RG and dedicated
   ACR. `synthetic.bootstrap.parameters.json` is an example, not authorization.
   No app, MI, grants, SQL or scripts belong to bootstrap. Verify existing
   authorized build access; missing access stops, with no admin fallback.
4. Separately approve the allowlisted artifact build/publication in that ACR,
   capturing its **actual immutable digest**. Obtain owner approval of that
   actual artifact/digest before stopped-app deployment. This is the pending
   route when local Docker/Podman is unavailable, not a completed image build.
   Deploy reviewed `main.bicep` referencing the existing approved ACR with that
   digest, complete real settings, `enabled=false`, `startApp=false` and both
   support-grant switches false. No fake digest/settings or duplicate ACR owner.
5. After the stopped site's actual system-assigned principal exists, separately
   approve/apply its narrowly scoped support grants, or verify existing exact
   assignments. Separately approve/run database migrations, identity mappings/
   least-privilege SQL grants, consent, target-qualification checks and bounded
   draft-only seeding. Apply qualified configuration while stopped, then obtain
   startup approval using existing support-assignment references and grant
   creation disabled. All Azure resource/configuration changes remain reviewed
   Bicep/Terraform; SQL application migration is a distinct reviewed stage.
6. **First cloud proof uses one editor participant:** authenticated Fabric
   draft persistence, save, new-request reload and stale-revision rejection
   (409, no extra revision/audit). Use real Government sign-in and per-user
   certificate OBO; record actual redacted observations. Exercising only the
   editor in this first smoke neither proves independent review nor changes
   the approved admission/startup contract. No mock approvals/releases/pins
   are seeded and no automatic uncertain-write retry is permitted.
7. Later, with the distinct admitted reviewer/publisher person, complete
   validate/review/publish/exact assignment/retire/unassign/history cloud
   acceptance. **Real concurrency/isolation remains customer acceptance**:
   offline race models and serialized mocks do not qualify Fabric locking,
   atomicity or effective permissions. Execute only the separately approved
   bounded cases; do not introduce a witness/authority qualification detour.

These are pending gates, not instructions or permission to perform live
operations now. Full lifecycle implementation/source review is complete;
image execution and actual-target acceptance remain open.

## Scope / Out of scope

### Actual repository starting point

Inspected `.github/copilot-instructions.md`, `ontology/README.md`,
`ontology/api/{app,authenticated_http}.py`, `ontology/publication.py`,
`ontology/{sql_contract,sql_repository}.py`, adapter/profile/authentication
helpers, current web client/components/configuration and SQL/API designs,
plus existing Docker/build-context/Bicep/deployment patterns.

| Existing path / fact | Implementation consequence |
|---|---|
| `ontology/api/app.py`, `ontology/local_api.py`: loopback/test identities, `X-Demo-Actor`, bearer rejection, SQLite | Leave intact. Build a new pilot ASGI factory and launcher, not a production flag for this API. |
| `ontology/api/authenticated_http.py`: I3 `/ontology/v1` mock boundary, explicit injected collaborators / mock enabling | Do not host or relax it. Pilot gets its own prefix, contract marker and real authentication/storage wiring. |
| `ontology/sql_repository.py`, `sql_contract.py`, `adapters/sql_profile.py`: disabled synthetic collaborators; management mutations explicitly refused | New pilot transaction-owning store and real ODBC adapter/routines; no activation, widening or wrapping of I2 as a live management store. |
| `ontology/migrations/`: I2 artifacts; `ontology_i2` reported inert shell | New pilot-only schema/migration directory. No I2 DDL, grants, imports, activation or claimed readiness. |
| `ontology/contracts/catalog.schema.json`, `validate.py` | Reuse unchanged as schema/reference authority. SQL JSON checks and HTTP envelopes do not replace them. |
| `ontology/publication.py`: useful local behavior, mock actors, lifecycle revisions do not advance | Reuse pure rules where separable, not SQLite/mock actor authorization or its revision semantics. Pilot advances revisions on every successful mutation. |
| `ontology/web/src/{App,Authoring,UseCaseAssignments}.tsx`, `api.ts`: local actor/transport coupling | Deliberate new pilot client/shell; extract/inject reusable presentation/form logic without changing local behavior. Never just replace the mock header. |
| `foundry/service/{delegated_identity,delegated_probe}.py`, `foundry/tools/exposure.py` | Reuse Government JWT/OBO/certificate/TLS primitives through isolated pilot adapters, preserving existing helper/settings contracts. Warehouse-only settings cannot be used unchanged for a Database host. |
| `foundry/service/Dockerfile`, `build_image.py`, `infra/bicep/main.bicep` | Patterns only: existing image/context/template do not package ontology. New pilot container, explicit build allowlist and separate Bicep graph are required. |

### Bounded implementation paths and ownership

- **Backend:** new `ontology/cloud_pilot.py` launcher;
  `ontology/api/cloud_pilot/` HTTP factory/contracts/routes;
  `ontology/pilot/` strict configuration, auth/delegation adapter, SQL
  connection/session, lifecycle/store, migration/seed/smoke/build utilities;
  `ontology/migrations/cloud_pilot/` versioned SQL and manifests;
  `ontology/pilot/Dockerfile` and explicit runtime-context allowlist.
  Update only isolated `ontology/pyproject.toml` / `uv.lock` for a proposed
  `cloud-pilot` extra. No root dependency migration or new framework.
- **Frontend:** `ontology/web/src/` pilot shell, MSAL auth and API adapter,
  shared pure components/types as necessary; pilot HTML/Vite/package/lock
  configuration under `ontology/web/`. Separate pilot build output, proposed
  `web/dist-pilot/`; preserve default local `build`, `serve`, `test` behavior
  and `web/dist/`. Existing React/TypeScript/Vite/React Flow remain the stack.
- **Infrastructure author:** new `infra/bicep/ontology-pilot/` entry/modules
  and synthetic parameter examples; proposed
  `.github/workflows/validate-ontology-cloud-pilot.yml` offline CI and a
  separate manually approved deployment workflow if repository policy permits.
  No change to authority or legacy hosted resource graphs.
- **Independent UnitTester:** ontology Python tests under
  `ontology/contracts/cloud_pilot/` and `ontology/api/test_cloud_pilot*.py`;
  browser tests/configuration under `ontology/web/`, using existing Playwright.
  Test-only paths are reserved to the tester, not implementation authors.
- **Independent general-purpose infrastructure tester:** new
  `infra/tests/test_ontology_pilot_bicep.py` and pipeline/IaC assertions.
  Restricted custom developers/testers do not own `infra/`.
- **Later documentation:** existing `ontology/README.md`, `infra/README.md`,
  `docs/{api-contract,customer-deployment,testing-and-validation,ontology-roadmap}.md`
  and this plan, narrowly updated by the appropriate documentation author.
  Architect owns the minimum pilot API/design clarification in the existing
  contract; Planner authors no additional ADR/API/spec file.

The path/task descriptions below retain the original implementation plan;
completed source/test outcomes and remaining execution limits are recorded
above. Finite design decisions were resolved in the approved ADRs/API, not
left as repeated prerequisites to restart implementation.
The Frontend author owns shared UI refactoring; Backend does not edit web files;
infra author does not edit Backend's container/context/dependencies. Testers
coordinate shared package/config edits through the owning author, retaining
independent authorship of test assertions.

### Pilot safety and functional contract

1. Use a configured existing Fabric SQL **database**, with a new fixed
   pilot-only namespace, proposed `ontology_pilot_synthetic`. Exact approved
   host/database membership is required as well as Government suffix checking;
   never derive a target from requests, catalogs, CLI login or discovery.
   `*.high-database.fabric.microsoft.us` is the candidate Database suffix,
   distinct from existing Warehouse helpers; actual host/audience/driver
   compatibility remains an external exact-target check.
2. Authenticate signature, Government tenant/issuer, strict audience, lifetime,
   delegated scope, approved client and tenant-local `oid`; resolve immutable
   server-controlled role/catalog/use-case admission **before SQL or OBO SQL
   connections**. Reject demo/identity/grant headers and request-supplied
   actor/grants/profile settings. Recheck current admission for each operation.
3. Use request-local certificate OBO and caller-bound SQL connections for all
   metadata, history, catalog and assignment reads and every mutation.
   Version-pinned approved certificate retrieval may use narrowly scoped MI;
   SQL never uses MI, client-credentials, Azure CLI or a default credential
   chain. Missing config/certificate/OBO/admission fails closed; no local,
   cached-release or service-identity fallback. Preserve TLS hostname checks.
4. Store complete immutable revision snapshots, cumulative editor identities,
   current heads, immutable published canonical bytes/release ID/hash,
   assignment revisions and authoritative change/audit rows. Fresh draft
   begins revision 1; each successful save/validate/review/publish/retire
   advances its catalog version revision, even when document bytes do not
   change. Assignment starts unassigned at 0; assign/reassign/unassign each
   advances its independent revision, retaining the unassigned revision.
5. One transaction owns expected-revision checks, source/destination checks,
   validation-linked state, revision insertion, head update and audit insertion.
   No runtime DDL/seed or migration-on-startup. Parameterized values only,
   bounded history/catalog payloads and fixed routine/object identifiers.
   Rollback is not proof of rollback after an ambiguous commit. Expose a safe
   uncertain-outcome result; never blindly retry writes, including token refresh.
6. Copy checks source read/revision plus destination editor admission and
   nonexistence atomically; copied/seeded catalogs start as fresh **drafts**,
   with approvals/release fields cleared. Never import local mock approvals,
   published state or assignments. Save resets validation/review and retains
   cumulative editors. Every editor of a version is barred from reviewing
   or publishing it, even after role changes. Reviewer must be a different
   person from all editors; reviewer/publisher may share one non-editor
   identity unless Architect identifies an approved stricter requirement.
7. Assignment names one exact active published release, not latest/default.
   Check publisher plus use-case and both current/proposed target admission.
   Assignment and retirement serialize on the relevant release/current heads:
   no assignment to a retired target and no successful active resolution after
   retirement commits. Retain historical pin/release bytes; current resolution
   fails closed on retirement/unassignment, missing state or lost admission.
   Historical inspection is distinct, admitted and labelled, never active use.
8. SQL identity and least privilege are real design requirements: bind the
   authenticated subject to the actual delegated database principal using a
   qualified database identity mechanism/protected mapping. Routines cannot
   trust an `actor_oid`, role list or session context set by an untrusted caller.
   Runtime users receive only the scoped read/routine rights required, not
   table/head/audit UPDATE/DDL or schema ownership. Define how both SQL
   principal rights and server admission constrain operations. If Fabric cannot
   support the selected boundary, stop for architecture/owner resolution;
   do not substitute broad table grants or application-identity SQL.
9. Same-origin hosted static UI uses Government MSAL authorization-code/PKCE,
   memory-only token cache and bearer headers. Serve only built pilot assets;
   no CORS, source-tree serving, persistent token storage or mock identity
   selector. Strict Host/Origin/proxy policy and CSP, including the redirect
   bridge's appropriate separate framing/CSP, must work on App Service.
   Render catalog/history/errors as text; suppress token/certificate/connection
   strings, SQL, raw exception and sensitive identity data from diagnostics.
10. Persistent badge and API marker say synthetic cloud pilot and **not
    qualified governed authority**. No metadata fixture execution, local tools,
    questions, model/planning or operational business-row loaders are enabled;
    capabilities omit them by default and routes are absent. Optional future
    inclusion needs explicit scope, not feature creep in this pilot.

**Out of scope:** independent authority qualification, anti-rollback,
administrative exclusion/fencing guarantees, witness/ledger/genesis work,
production certification, business-record ingestion or live model/tool
execution. “Independent-person review” is an application workflow constraint,
not independent administrative authority/exclusion. SQL audit is transactional
history, not proof against privileged DBA rewrite or restore rollback.
Preserve `ontology_i2`, `/ontology/v1`, local mock API/UI, existing authority
libraries, `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`,
`foundry/tools/` contracts and `fabric/notebooks/` behavior. Existing shared
auth helpers may be imported but are not broadened or broken. No replacement
`frontend/` or `backend/` tree.

### Minimum design decisions — resolve once, then implement

Architect records a compact pilot-specific clarification in the existing
`docs/api-contract.md`, explicitly not amendment/activation of `/ontology/v1`:

- Final pilot prefix (proposed `/ontology-pilot/v1`), mode/contract marker,
  endpoints, strict success/error envelopes, revision and conflict semantics,
  safe uncertain-outcome handling, bounded browse/history and exact release
  assignment/read resolution. Do not inherit governed stamps/fences/receipts
  that the pilot does not implement, or local 204/revision assumptions.
- JWT discovery/JWKS trust and rotation failure behavior; exact SPA/API
  client/audience/scope contract; admission-before-SQL ordering; caller-bound
  OBO/connection lifetime; protected certificate reference and no fallback.
- Transaction owner (proposed fixed stored routines owning the transaction,
  called by a real ODBC adapter), identity-binding mechanism and least
  privileges, revision/history schema, lock ordering/isolation for conflicting
  save/review/publish/assign/retire operations, and ambiguous commit behavior.
  Include authz rechecks and atomic audit, not a store interface without SQL.
- Frontend transport injection/pure component reuse, separate pilot entry/build,
  static/auth redirect/header policy; maintain existing local clients verbatim
  or behavior-compatible, without runtime downgrade between modes.
- Linux App Service container is the default proposal: this pilot has no
  direct-TLS witness contract. Specify a small resource graph, pinned image,
  versioned certificate reference, network restrictions and start-disabled
  posture. Names/regions/SKUs/API pins are proposals until compatibility/cost
  and owner approval; do not treat old main's B1/API pins as proven suitable.

Backend and Frontend review the Architect-authored contract; Planner may review
only that Architect output, not this plan. No new ADR series, witness design
or broad additional specification is a prerequisite. UI Designer then supplies
the smallest actionable UI specification in the existing UI documentation
location, reviewed by Architect **and Frontend** before affected UI work.

## Tasks

**Current disposition:** CP-01–05, CP-08 and CP-11–12 source/design work and
CP-10/14 independent source/test reviews are complete per the supplied
handoff. CP-06/09/13 offline test/build evidence is complete to the extent
reported above; CP-07 container/context/operator sources are approved, but
actual image build/start/native execution remains pending, not passed.
CP-15 documentation is in progress with independent review pending; CP-16
publication has not occurred. CP-17 owner/deployment/admission approvals and
CP-18/19 actual-target execution/acceptance remain pending. The table retains
the original task definitions and Given/When/Then criteria; it is not a request
to repeat completed work or a claim that runtime criteria passed offline.

Owners are distinct responsibilities, not subagents invoked in this Planner
session. Implementation authors write application sources only; independent
testers author/run Python/Playwright tests and perform builds/lint/validation.
No developer self-tests/build/lint. CodeReviewer independently reviews **all**
changed application, SQL, container, infrastructure, pipeline and test sources.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| CP-01 | Review this plan and resolve the finite pilot contract/design questions above in the existing API contract. | Architect; Backend + Frontend review Architect output; Planner only if requested for Architect output | User scope | **Given** the existing mock/I2/governed boundaries, **when** reviewed and clarified, **then** Architect approves this plan or returns exact fixes, reviewers approve the pilot contract, and endpoint/envelope/auth/identity/transaction/hosting decisions are unambiguous without new authority prerequisites. |
| CP-02 | Specify sign-in, synthetic badge, browse/form/copy, conflict, lifecycle, assignment and history interactions; reuse existing form/diagram accessibility patterns. | UI Designer; Architect + Frontend reviewers | CP-01 contract | **Given** approved API semantics, **when** the UI spec is reviewed, **then** both reviewers approve; save-409 retains edits with explicit discard/reload, lifecycle conflict never retries, sign-out/session changes clear data, and no mock selector/read-only substitution appears. |
| CP-03 | Implement strict pilot settings, new factory/launcher and auth/admission/OBO connection path in `ontology/api/cloud_pilot/`, `ontology/pilot/`, `ontology/cloud_pilot.py`; isolated extra/lock only. | Backend Dev | CP-01; CP-02 before parallel implementation wave | **Given** valid or invalid synthetic configurations/assertions, **when** startup/requests occur, **then** only the explicit pilot starts, malformed/unknown settings reject, JWT and server admission precede SQL, valid requests get per-user certificate OBO, and missing/denied delegation never falls back. Existing local/I3/hosted entry points are unchanged. |
| CP-04 | Implement actual pilot SQL migrations/routines and ODBC store for create/copy draft, exact read, save, revision history and audit; add explicit version/checksum migration runner. | Backend Dev | CP-03; SQL design CP-01 | **Given** a fresh admitted draft or existing expected revision, **when** persisted/saved, **then** complete bytes, revision/head and audit commit together; reload uses SQL, stale save is 409 with no partial effects, and SQL principal binding/least privileges are enforced. Runner refuses wrong target/schema/version/checksum and runtime never executes DDL. |
| CP-05 | Implement pilot MSAL/client/shell plus browse/copy/edit-save/schema display using existing web components and a deliberately isolated transport/build. | Frontend Dev | CP-01, CP-02; may proceed alongside CP-03/04/07 against approved contract | **Given** a signed-in admitted user, **when** browsing/copying/saving/reloading, **then** UI uses pilot bearer endpoints and server schema only, shows saved revision, keeps unsaved inputs on failure/409, clears stale state on session changes, and never invokes the local API/fixtures. Default local UI remains functional. |
| CP-06 | Author focused first-slice Python + Playwright cases and execute offline application validation, native/container checks through CP-07 when available. | UnitTester, independent of developers | CP-01 for cases; CP-03/04/05/07 for execution | **Given** network-blocked injected JWT/OBO/SQL collaborators and browser responses, **when** run, **then** fresh save/reload/stale-409 and caller-deny/no-SQL-before-auth+admission/OBO-missing/no-fallback cases pass; current local regressions pass; actual commands/counts/skips and limitations are reported, not called Fabric integration. |
| CP-07 | Create ontology-specific multi-stage container, locked Python/Node build and explicit allowlisted context; draft-only seed and explicit smoke runner; strict synthetic examples. | Backend Dev | CP-01; parallel with CP-03/04/05/08 | **Given** a clean checkout and installed prerequisites, **when** tester builds the explicit context, **then** it contains launcher/schema/validator/pilot modules and approved shared auth dependencies plus only pilot static assets; excludes `.local`, keys, test fixtures/tools/planning and repository tree. Image has native ODBC/TLS dependencies, nonroot runtime, health endpoint with no SQL, and immutable-digest handoff. No actual cloud build/push is performed now. |
| CP-08 | Author maintainable separate Bicep graph/config and synthetic parameter examples under `infra/bicep/ontology-pilot/`; offline CI/deployment-stage sources. | General-purpose infrastructure author | CP-01/02; parallel with Backend + Frontend disjoint paths | **Given** synthetic parameters, **when** compiled/reviewed, **then** graph explicitly supports pilot Linux hosting, registry/image pull, strict settings, protected certificate access reference, HTTPS/network restrictions and default-disabled startup; required Azure configuration is reviewed IaC, no deploymentScripts/ad-hoc resource commands, no legacy/authority resource changes. Document existing prerequisite references rather than inventing resources/consent. |
| CP-09 | Independently author/run finite infrastructure, configuration, pipeline and build-context validation; inspect exact graph and negative inputs. | Independent general-purpose infrastructure tester; UnitTester handles ontology context/container tests | CP-07/08 | **Given** compiled templates and synthetic configuration, **when** tested, **then** forbidden resources/imperative scripts/fallbacks/secrets and unexpected graph changes fail; emitted constraints, stage separation, context exclusions and default-off behavior are checked. Actual compile/lint and runtime-container outcomes are reported separately from modeled assertions. |
| CP-10 | Review the runnable draft vertical slice, independent tests and IaC/container sources. | CodeReviewer; Architect for design conformance | CP-06, CP-09 | **Given** first-slice code and tester evidence, **when** independently reviewed, **then** all changed code/tests receive explicit approval or fixes; checkpoint runs end-to-end with injected offline collaborators and includes deployable real adapters, migrations, UI and container/IaC sources, not documentation-only stubs. No mock result is promoted to runtime qualification. |
| CP-11 | Complete SQL/HTTP lifecycle: validate/review/publish/retire, assignment/reassignment/unassign/exact active resolver and bounded snapshot/history reads. | Backend Dev | CP-10 | **Given** server-scoped editors/reviewer/publisher, **when** lifecycle mutations run, **then** all revisions advance atomically with audit, editors cannot review/publish, saves clear approval, published bytes never change, exact assignments reject retired targets and current retired/unassigned resolution fails closed. SQL lock ordering covers concurrent transitions. |
| CP-12 | Complete lifecycle/assignment/history UI against pilot contract, reusing reviewed UI patterns without fixture execution. | Frontend Dev | CP-10; CP-11 contract fixed already by CP-01 | **Given** admitted roles and current revision, **when** reviewing/publishing/assigning/retiring/unassigning, **then** confirmations show exact version/release, server decisions remain authoritative, outcomes refresh without write retry, retained history is inspectable, and stale/unauthorized data disappears. No latest/default execution target is selected. |
| CP-13 | Independently author/run focused lifecycle, atomicity and race-model tests; full affected Python/browser regressions and repeatable build checks. | UnitTester; infrastructure tester for changed IaC/pipeline cases | CP-11/12; CP-01 for test design | **Given** independent editor and non-editor callers plus conflicting commands and injected SQL failures, **when** suites run, **then** cumulative-editor separation, immutable release bytes, every-mutation revisions, exact pins, retire/assign conflicts, rollback/audit atomicity and uncertain-commit no-retry cases pass. Tests are bounded unittest/Playwright additions, explicitly not live SQL concurrency proof. |
| CP-14 | Review complete pilot code/tests and actual validation report; close implementation findings. | CodeReviewer; Architect design-conformance reviewer | CP-13 | **Given** the full lifecycle diff, **when** reviewed, **then** all application/SQL/UI/container/IaC/pipeline/test sources are explicitly approved, preservation boundaries hold, and no disabled/untested lifecycle is presented as complete. |
| CP-15 | After each checkpoint's code approval, update existing docs with exact config/build/migration/seed/deploy/smoke steps, results/limits, stage approvals and safe failure reporting. | DocsWriter for docs/ontology guide; general-purpose author for infra README; Architect reviews documentation | CP-10 for slice docs; CP-14 for complete docs | **Given** approved code and tester evidence, **when** docs are updated, **then** commands match implemented tooling, synthetic placeholders contain no real bindings, local/pilot/governed paths stay distinct, first-slice versus full-lifecycle status is explicit, and Architect approves before publication. |
| CP-16 | Package coherent reviewed/tested PR checkpoints and notify user; preserve unrelated work. | Delivery/publication owner, not Planner | Respective CP-10 or CP-14 + CP-15 approval | **Given** an approved scoped checkpoint, **when** task-specific publication authority is confirmed, **then** only its files are committed/pushed and PR opened, no force push/merge/cloud operation occurs, and user sees application progress and honest remaining gates. No commit is authorized in this Planner assignment. |
| CP-17 | Resolve exact-target prerequisites and obtain one concrete, bounded owner approval package for first cloud proof; prepare reviewed previews only under approval. | Deployment owner + identity/SQL owners; Architect checks compatibility | CP-10 + slice CP-15; may wait while CP-11–14 continue | **Given** deployable sources, **when** target/identities/permissions/costs are resolved, **then** exact named resources, image/migration digests, schema/grants, certificate reference, client/consent and synthetic write budget are approved explicitly. Missing inputs block live execution only, not remaining offline implementation. No live grants/consent/DDL/resources/data writes occur at code checkpoint. |
| CP-18 | Execute approved declarative infrastructure/config stage, separate reviewed SQL migration/least-privilege stage, then draft-only seed and authenticated first cloud smoke. | Authorized deployment/SQL owners; independent tester observes/runs smoke under approval | CP-17; exact reviewed artifact/previews and execution approval | **Given** owner-approved target/users and installed pilot schema, **when** a real signed-in user creates/edits a draft, reloads through a new request/session and submits its old revision, **then** SQL-persisted content/revision reloads, stale request returns 409 with no extra revision/audit, OBO identity and denial checks match approved users, and redacted actual evidence is recorded. Any incompatibility stops; no fake integration/fallback. |
| CP-19 | Deploy full approved lifecycle checkpoint and run bounded real-user/real-SQL lifecycle and concurrency smoke; document actual status. | Authorized deployment owner + independent UnitTester; SQL owner verifies evidence; Architect reviews final docs | CP-14/15, CP-18; separate approval if target/change/write scope changes | **Given** at least two distinct approved humans and exact named synthetic objects, **when** editor save/validate, independent review/publish, exact assign, history, retire and unassign plus bounded conflicting writes execute, **then** observed revisions/audit/immutable release bytes and current fail-closed behavior match contract on the real target. Only checked features are labelled cloud-verified; remaining failures stay open. |

### Delivery milestones and review gates

**Status overlay:** full-lifecycle sources and independent code/test review
have now completed before the first live draft proof. No pilot PR has yet
been opened. Retain coherent scoped publication rather than inventing earlier
PRs or calling the unbuilt container runnable/qualified. The milestone
definitions below preserve the original sequence/acceptance intent; the
remaining real execution order is the bootstrap-to-first-proof sequence above.

- **PR/checkpoint 1 — runnable draft vertical slice:** CP-01–10, then the
  corresponding CP-15/16. Include real auth/OBO SQL code, actual draft SQL
  migrations/routines, browser browse/copy/save/reload, runnable container,
  seed/smoke tools and deployable Bicep. It is an offline-tested deliverable
  until CP-18, not a pile of interfaces/specs or a cloud-readiness assertion.
  If review size warrants splitting, separate coherent Backend/migration,
  UI and infra commits/PRs with explicit dependencies; keep this integrated
  executable checkpoint as the milestone. Do not omit the application.
- **First cloud proof:** CP-17/18 is authenticated draft persistence, reload
  and stale-409 on the configured Fabric SQL target. It is deliberately
  earlier than full cloud lifecycle acceptance, not a new approval to execute
  now. While waiting for owners, complete the full lifecycle code.
- **PR/checkpoint 2 — full lifecycle:** CP-11–16. It remains mandatory even
  if cloud identity/DDL approval is delayed; do not quietly reduce to reads.
- **Full cloud pilot acceptance:** CP-19 after actual first proof and complete
  reviewed code. No independent authority/witness qualification gate is
  introduced. Real compatibility failures require targeted fixes and renewed
  affected review/tests, not disabling mutations or broadening credentials.

### Retained validation procedure and pending operator execution

The original procedure below is retained for reproducibility, **not commands
executed by Planner, a request to repeat approved tests or a request for the
user to test now**. Actual reported counts/limits above take precedence over
these originally proposed commands; final runtime/validation docs must provide
the implemented exact commands. Image build/start remains pending because
Docker/Podman was unavailable; do not convert it into a pass or install tools
to clear it under this task. For every step use the worktree root above.
Prerequisites: approved plan/contract, independent implementation ready,
Python 3.13, Node.js 24, uv, existing approved Bicep/container tooling and the
required dependencies/Chromium. Only testers perform validation/build/lint;
missing tooling is a reported blocker, not permission for installation here.

1. **Existing-contract regressions:** run
   `uv run --project ontology --locked python ontology/contracts/validate.py`,
   `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'`
   and
   `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'`.
   Test author must preserve discovery/import compatibility if new pilot
   tests need an extra: execute the API discovery with the approved pilot
   extra as well, or isolate pilot tests so the existing command stays valid.
   Expected: schema/local/I3 regressions pass with no live network.
2. **Pilot Python checks:** after CP-03 defines the isolated extra, proposed
   exact commands are
   `uv run --project ontology --locked --extra cloud-pilot --group api-test python -m unittest discover -s ontology/contracts/cloud_pilot -p 'test_*.py'`
   and
   `uv run --project ontology --locked --extra cloud-pilot --group api-test python -m unittest discover -s ontology/api -p 'test_cloud_pilot*.py'`.
   UnitTester finalizes these against actual test roots and supplies explicit
   request-order/transaction-adapter observations, not precomputed expected
   “integration” outputs. Expected: affected tests pass, zero skipped affected
   assertions; no token, network or real SQL access.
3. **Browser/build checks:** run `npm --prefix ontology/web run build` and
   `npm --prefix ontology/web test` for unchanged local behavior, then proposed
   `npm --prefix ontology/web run build:pilot` and
   `npm --prefix ontology/web run test:pilot`, which authors must implement
   and document. Reuse existing Playwright, a dedicated loopback test server
   and network-blocked injected pilot collaborators; never an existing server
   or local demo-token fallback in production. Expected: local and pilot UI
   cases pass; pilot assets contain no local fixture/actor execution path.
   Schedule suites serially unless tester proves port/storage isolation.
4. **Infrastructure/container checks:** infrastructure tester runs
   `.venv/bin/python -m unittest discover -s infra/tests -p 'test_ontology_pilot_bicep.py'`
   using existing root test tooling, compiling all new entry/modules with
   `bicep build --no-restore --stdout` captured by the harness. Run
   `bicep lint --no-restore <each-new-template>` and unchanged hosted/authority
   regressions as affected; record actual template inventory. UnitTester runs
   CP-07's offline context creation and local container build/start/health and
   static-header checks with external auth/SQL mocked, no live ACR push/build.
   Expected: complete allowlisted artifact builds, all graph/assertion checks
   pass; report native-driver/tool errors without installing or weakening TLS.
5. **Scope/evidence:** independent tester runs `git diff --check` and records
   exact commands, exits, test counts/skips, versions and redacted failures;
   CodeReviewer inspects the full scoped diff and untracked-file inventory.
   Expected: preservation boundaries and required source/test reviews hold.
   Report mocks/model tests, container execution and actual cloud observations
   separately; do not infer Fabric transaction/isolation/concurrency support.
6. **Later cloud only:** CP-15 supplies numbered exact commands/actions for
   implemented build-context, migration, seed and smoke runners, working
   directory, explicit identity/target approval prerequisites, expected
   observations and sanitized failure output. Infrastructure deployment/config
   is reviewed **Bicep/Terraform only**, CLI limited to reads/builds, separately
   approved previews and invocation of exact reviewed IaC. SQL DDL/grants
   belong to a distinct reviewed database migration stage, never an ARM
   `deploymentScripts` or arbitrary resource/configuration workaround. Runtime
   smoke writes use real signed-in users/OBO, never a migration/CLI SQL identity.
   No deployment, sign-in, grant/consent, SQL DDL/data write or cloud load is
   authorized by any offline test result.

## Risks

- **Identity binding/routine support:** exact Fabric Government SQL principal
  functions, routine permissions, transaction/isolation and ODBC semantics
  must support the proposed enforcement. Mock adapters test application intent,
  not those platform facts; qualify with the later bounded target checks.
- **Sovereign endpoint/settings mismatch:** existing probe settings accept
  Warehouse, while Database profile checking is offline. Add pilot-specific
  strict settings/adapters without relaxing existing contracts. Verify actual
  Government endpoints, audiences, Linux ODBC and proposed hosting APIs/SKU
  externally before apply; never switch clouds or disable TLS to pass.
- **Privilege/custody prerequisite:** owner must supply approved certificate
  custody/reference, registered public certificate, delegated consent and
  least-privilege users. This pilot does not require the separate witness
  custody ceremony or authorize any credential generation/retrieval now.
- **Declarative coverage:** existing Bicep does not create Fabric/Entra.
  Reuse explicitly approved existing prerequisites, or author supported
  reviewed Bicep/Terraform additions for necessary Azure configuration.
  If no approved declarative mechanism exists, report the gap for owner
  resolution; no portal, imperative Graph/CLI or deploymentScripts exception
  is assumed. SQL migrations are not Azure resource provisioning.
- **Uncertain writes/concurrency:** driver affected-row and commit uncertainty,
  validation-to-save races and assign/retire lock ordering can corrupt apparent
  success. Explicit routines/transactions plus independent failure tests are
  required; cloud race smoke is evidence for its cases, not a universal proof.
- **Scope confusion:** pilot audit/roles/history are not governed integrity,
  anti-rollback or administrative exclusion. Distinct markers/assets/schema
  and truthful docs prevent the pilot being adopted as `/ontology/v1`.
- **Review size/UI coupling:** existing forms import the local transport.
  Use the approved injection/pure extraction boundary and two executable
  milestones; avoid one enormous unreviewed PR or a second framework.
- **Delayed live approval:** does not block implementing/test-reviewing the
  complete lifecycle. Keep live qualification pending rather than fabricating
  evidence, silently disabling writes or reopening authority work.

## Open questions

**Architect resolves technical choices in CP-01, not repeated owner prompts:**
final prefix/envelopes, strict auth client contract, transaction/routine and
database identity-binding implementation, lock ordering, UI transport reuse
and bounded App Service graph. Proposed paths above are sufficient to start
after that review; no additional ADR project is required.

**Genuine owner inputs needed only before concrete live execution:**

1. Approval of the exact existing Fabric target and new pilot namespace,
   migration/grant manifest and synthetic seed/smoke objects/write budget.
   Target is known to the owner; do not ask them to paste it or inspect local
   profiles to write code/this plan.
2. Approved pilot SPA/API registrations/client scope/redirect and OBO consent;
   protected certificate reference/custodian and retrieval authorization;
   at least two distinct participating human users with explicit catalog/
   use-case roles and qualified SQL principal mappings/least privileges.
   Use approved existing prerequisites or separately reviewed declarative
   configuration; no keys/secrets enter tracked examples.
3. Named hosting/registry/network/certificate-access resources, Government
   region/SKU/API compatibility/cost acceptance, deployment identity and exact
   preview/apply authority. No resource names/SKUs are represented as approved
   by this plan.
4. Explicit approval of the staged IaC invocation, separate database
   migration/grant execution, draft seeding and first authenticated smoke.
   Bundle resolved scope once rather than repeated abstract approvals;
   later changed scope requires its own approval. Preserve existing resources.

**HANDOFF:** Same Architect `9de90db7` reviews this Planner-authored status
update next; return approval or numbered actionable fixes. Documentation
authors finish their separately reviewed deliverables, then Delivery prepares
the scoped pilot PR. Preserve completed Backend/UI/Infra source/test approvals;
do not restart architecture or claim image/native/cloud qualification.
Resolve named deployment/admission approvals, then perform the first real
single-editor draft/save/reload/stale-409 proof before later distinct-person
full lifecycle and customer concurrency/isolation acceptance. No Planner
self-review, application/test edits, validation, installs, keys, commits or
cloud operations were performed or authorized in this update.

---

# Historical checkpoint: candidate witness-image Bicep codification — implementation/tests APPROVED; documentation review/publication separate

## Goal

**2026-12-15.** Completed offline implementation and independent testing of
the bounded Government candidate-image resource graph using existing Bicep
conventions: resource group → source-native,
unattached managed OS disk → private Azure Compute Gallery → image definition
→ exact gallery version `0.1.0`. This is an offline source/test checkpoint,
not deployment, adoption or runtime qualification approval. Planner authors
only this checkpoint in `docs/plan.md`; all prior plan/history below is retained.

**Independent design/plan approvals:** Architect
`6d1892a2-e22f-4c3d-b6c2-858d6235ff5e` APPROVED this implementation plan
with no fixes and authored the targeted ADR 0008 §6.4 candidate-image amendment.
Planner independently reviewed that Architect-authored amendment and returned
APPROVED with no findings, design/interface only. This records distinct
author/reviewer responsibilities, not Planner self-review.

**Completed outcome — supplied independent results:** all four image Bicep
sources and corrected `infra/tests/test_authority_bicep.py`, Git blob
`e2fe6e2287bb3768f671666a8ec1cdbacee78ca4`, received CodeReviewer
`c6e1d0f8…` **APPROVED**. Independent validation reports **22 PASS, 0 SKIP,
64.119s**, comprising **15 legacy plus seven image tests**, not 22 new tests
or a result additive to previous infrastructure runs. **13 compilation inputs**
were checked: **12 authority templates plus unchanged hosted main**.
All four new image Bicep files passed `lint --no-restore` without diagnostics;
`git diff --check` was clean. Reported tools: Python **3.13.11**, Bicep
**0.46.1 (545b338e2c)**. These are supplied results, not tests, builds, lint,
diff checks or implementation review performed by Planner in this session.

**Model qualification limit:** the image-only `ImageArmModel` models ARM's
case-insensitive string equality and derives subscription context from actual
modeled scope. Image guards use case-sensitive array membership for exact
bindings. A second **synthetic** subscription regression exercises source IDs,
output IDs and subscription/RG contexts for wrapped and direct-module paths;
“actual subscription” here means the model's evaluation scope, not a live
subscription lookup or hard-coded first fixture. The unchanged legacy VM
evaluator models `equals` case-sensitively, unlike ARM string equality.
Consequently, 15 legacy passes do **not** prove case-sensitive VM rejection.
Correcting/qualifying that historical model/source contract is outside this
image approval. Both evaluators remain bounded offline subsets, not the ARM
engine, live parameter validation or a proof for every input.

Documentation author `bd970fa5` completed the four guide/policy files
`infra/README.md`, `docs/authority-runtime.md`,
`docs/testing-and-validation.md` and `.github/copilot-instructions.md`.
Architect is reviewing that separate documentation deliverable. This Planner
status update also goes to the same Architect before publication; no
documentation approval or publication outcome is claimed here.

Prepared worktree:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/witness-image-iac-0cff1c05`;
branch `iac/witness-candidate-image-0cff1c05`; supplied baseline
`6004e33a9e5051c0152460bab89e9037c1435154`.
These are user-supplied workspace coordinates, not ancestry verified here.
All downstream work and commands below target this worktree, not its parent.

The user reports a successfully published, Full/Completed Government candidate
and a native 30-GB source OS disk. Those observations are context only, not
independently verified here or an instruction to reapply. Actual subscription,
tenant, resource names/IDs and bindings must not enter tracked fixtures,
examples or this plan. No live reads, writes, validation or what-if occur now.

## Scope / Out of scope

### Bounded downstream paths and contract

The implemented boundary is the small subscription-scoped entry point
`infra/bicep/authority/witness-image.bicep` and resource-group-scoped
`infra/bicep/authority/modules/witness-image.bicep`. Keep this separate from
the current VM shell: do not wire its outputs into the VM or change the VM's
image pin. The two Architect-admitted resource-free helpers were implemented
as `infra/bicep/authority/modules/witness-image-subscription-require-valid.bicep`
and `infra/bicep/authority/modules/witness-image-require-valid.bicep`, at
subscription and RG scope respectively. Both are included in the independent
compiled inventory; existing guards remain unchanged.
Do not introduce a general image factory, generic resource passthrough,
deployment script, registry module, orchestrator or Terraform replacement.

Implemented finite nonsecret interface, finalized in the approved ADR amendment:
explicit subscription scope reference, resource-group name, Government
location, staging-disk name, gallery name, image-definition name, exact
`sourceImageVersion`, and sealed gallery-definition identifier metadata
(`publisher`, `offer`, `sku`). The identifier is descriptive gallery metadata,
not a second platform-source selector. Required placement/names/metadata have
no actual-target defaults. Source publisher/offer/SKU and all safety properties
below are fixed; the required version accepts only `24.04.202612110` for this
checkpoint, never a family of caller-selected images. Gallery version is fixed
at `0.1.0`, not another choice. Do not add plan-null, metadata-verified,
approved, ready or caller-controlled validity booleans. No identity,
administrator, key, credential, arbitrary tags/options or runtime inputs.

Apply existing bounded strings, allowed values, sealed types and computed
resource-free guard patterns as appropriate. Reject malformed, missing,
unknown or unsupported inputs rather than normalize them. Entry point checks
actual `AzureUSGovernment` environment and declared subscription scope before
resource-group creation; the direct RG module must independently check actual
Government environment and its declared full RG scope. Entry point derives
that RG binding from the subscription/name, not an unrelated caller ID.
Every creation must wait on applicable computed checks; caller-supplied
assertions and a guarded wrapper over an unguarded module are insufficient.
The approved API pins are resource groups `2022-09-01`, disks `2023-10-02`,
and all three gallery resource types `2023-07-03`. Concrete lexical bounds
and rationale are in the approved ADR amendment; independent source/test
review is complete. These schema selections and compilation establish no
Government support.

Required graph and immutable posture:

- Exactly one resource group and, within it, one
  `Microsoft.Compute/disks`, one `Microsoft.Compute/galleries`, one
  `Microsoft.Compute/galleries/images` and one
  `Microsoft.Compute/galleries/images/versions`, plus only necessary nested
  deployments/resource-free guards. No existing authority/hosted graph changes.
- Disk: `creationData.createOption='FromImage'`, exact Government platform
  source `Canonical:ubuntu-24_04-lts:server:24.04.202612110`. Build its native
  platform-image resource ID from the selected subscription and same location,
  through `Microsoft.Compute/locations/publishers/artifacttypes/offers/skus/versions`;
  do not use a commercial endpoint, gallery, managed image, URI or snapshot as
  disk source. Fix `Standard_LRS`, `networkAccessPolicy='DenyAll'` and
  `publicNetworkAccess='Disabled'`. Omit `diskSizeGB`/resize and preserve source
  native size; no capacity parameter, attachment, SAS/export or access grant.
- Gallery: private by default, with **no explicit `sharingProfile`**, public/
  community/direct sharing, permission resource or sharing operation.
- Definition: `osType='Linux'`, `osState='Generalized'`,
  `architecture='x64'`, `hyperVGeneration='V2'` and feature
  `SecurityType=TrustedLaunchSupported`, matching the externally observed
  source metadata. No purchase plan or data-disk customization.
- Version: exactly `0.1.0`; its
  `properties.storageProfile.osDiskImage.source.id` is the declared staging
  disk ID. No managed-image intermediate and no top-level version `source`
  substitute. No data disks. `publishingProfile.replicationMode='Full'`,
  `excludeFromLatest=true`, and exactly one target region equal to all other
  resource locations, `regionalReplicaCount=1`,
  `storageAccountType='Standard_LRS'`; no additional/global replication.
- Outputs: structural declared resource IDs and fixed candidate/unqualified
  status only. No observed Succeeded/Completed, plan-null, effective privacy,
  source-attestation or runtime-ready claim. Staging disk remains retained and
  billed; no cleanup/deletion automation or implication that publication frees it.

Source plan-null, active status, Linux/x64/V2/TrustedLaunchSupported metadata,
native size and exact-source Government availability remain **external
preflight checks**, not facts attested by IaC. No purchase-plan terms acceptance,
provider registration, image inspection by boot/mount, or preflight service is
added. A metadata mismatch stops for review, not a weaker definition/alternate
source. Declaring Generalized does not sanitize an image or qualify native
dependencies, CA trust, provisioning behavior or authority runtime.

### Preservation and application separation

Preserve every deployed resource. Source changes are not permission to
reconcile/adopt, replace, resize, attach, delete or redeploy anything. Later
actual Government what-if and named-resource owner review are mandatory
before any reapplication/adoption; unexpected changes stop, never trigger
cleanup, recreation or an imperative workaround. No live what-if now.
All future Azure deployment/configuration must be Bicep or Terraform, using
existing Bicep here; CLI is limited to compilation/read/what-if and separately
approved execution of reviewed IaC, never imperative configuration.

Keep all existing witness VM, ledger/head, shared guards, historical parameter
examples, hosted `infra/bicep/main.bicep` and hosted examples unchanged.
Independent test inventory/classification and image-only expression/scope
model additions accommodate the new graph; existing regression assertions,
legacy evaluator semantics and compile timeouts were retained.
Use synthetic inline fixtures; no new tracked actual-target parameter file is
needed. Do not reset, clean or stage unrelated/pre-existing work.

Frontend and application-backend tasks are explicitly **no-op**:
`ontology/web/src/`, `ontology/api/` and supporting executable `ontology/`
modules remain unchanged, independently of hosted
`foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and
`foundry/tools/`. Data preparation in `fabric/notebooks/` is unchanged.
No replacement frontend/backend tree, UI, API, runtime, application build or
Playwright work is required.

**Excluded:** VM creation/boot, disk mount/format/attach, bootstrap, extensions,
packages, cloud-init, authority installation/start, identity/grants, key
generation/retrieval, terms acceptance, provider registration, deletion,
Image Builder, imperative deployment scripts, cloud operations now and merge.
Existing trust/custody/native/hosting gates and AF3 remain unchanged.

## Tasks

**Status:** WIC-P, WIC-A, WIC-I, WIC-T and WIC-R are complete with the
independent approvals/results recorded above. WIC-D authoring is complete;
its independent documentation review is in progress. WIC-N final handoff and
WIC-PUB publication follow the required documentation/updated-plan reviews.
No commit, push, PR number or merge outcome is asserted. The table retains
the approved task definitions and acceptance criteria; completed tasks are
not requests to repeat implementation or tests.

Owners below are separate responsibilities, not agents invoked by Planner.
Use infrastructure-capable general-purpose source/test authors: custom
Backend Dev/UnitTester path restrictions do not fit `infra/`. Infra README
also requires a general-purpose author, not the restricted custom DocsWriter.
No implementation author writes production tests or approves their own work.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| WIC-P | Independently review this plan, finite interface and ADR boundary. | Architect, independent of Planner | User request | **Given** this plan and ADR 0008 §6.4, **when** reviewed, **then** Architect approves or returns exact fixes before code/tests; decides whether a narrowly targeted ADR amendment is genuinely needed, without inventing a new specification/API deliverable. |
| WIC-A | Only if WIC-P identifies a real normative gap, amend the relevant existing ADR 0008 passage. | Architect author; independent Planner reviews Architect output only | WIC-P decision | **Given** a named gap, **when** amended and independently reviewed, **then** only candidate-image codification is admitted, dated history and runtime gates survive, and approval precedes affected implementation; otherwise record not needed and make no ADR change. |
| WIC-I | Implement the finite subscription entry point, RG module and any specifically approved image-only guards at the paths above. | General-purpose infrastructure author | WIC-P APPROVED; WIC-A resolved if needed | **Given** synthetic approved inputs, **when** either entry/direct module is compiled and modeled, **then** actual cloud/scope and exact-pin constraints guard all applicable creations, and the graph implements every fixed source/disk/private-gallery/definition/version property above without extra resources or touching existing templates. |
| WIC-T | Independently author focused infrastructure unittest coverage in `infra/tests/test_authority_bicep.py`; execute offline validations. | Separate general-purpose infrastructure tester, not implementation author or restricted UnitTester | WIC-P; execution after WIC-I | **Given** compiled ARM and independent synthetic fixtures, **when** the suite runs, **then** entry/direct-module graphs, source bindings, exact pins, Government scope/region, one Full LRS replica, default privacy, retained native disk, forbidden resources/properties and outputs are asserted; invalid latest/malformed/missing/unknown/wrong-cloud/scope inputs reject through emitted constraints; existing authority and hosted regressions remain intact. |
| WIC-R | Review source, independent tests and actual validation report. | CodeReviewer, separate from both authors | WIC-I, WIC-T | **Given** the scoped diff and actual results, **when** independently reviewed, **then** reviewer explicitly approves or returns fixes, including disk-to-version nested source binding, guard ordering, no export/VM/grants and unchanged existing sources; offline results are not described as live no-change/capacity proof. |
| WIC-D | After code approval, narrowly document the image-only entry point/interface, retained billing and external preflight/adoption gates in `infra/README.md`; add one scoped policy paragraph to `.github/copilot-instructions.md`; align current checkpoint/limits in the existing `docs/authority-runtime.md` and `docs/testing-and-validation.md` guides. | General-purpose infrastructure/documentation author `bd970fa5`; Architect and CodeReviewer independently review | WIC-R APPROVED | **Given** approved code/tests, **when** these docs are aligned, **then** synthetic-only examples and actual offline results are accurate; candidate is not runtime-qualified; instruction paragraph makes Bicep/Terraform-only future Azure deployment/configuration, CLI limits, independent reviewers and separate live approval mandatory; historical entry-point tables are not incorrectly generalized to this new subscription entry point. |
| WIC-N | Confirm frontend/backend/data no-op scope and prepare redacted completion handoff. | Infrastructure author/tester; CodeReviewer verifies | WIC-R; WIC-D reviews | **Given** completed scoped work, **when** handed off, **then** only approved paths changed, report lists commands/counts/tool versions/blockers/reviews, with no actual-target bindings or claims of live unchanged resources, available capacity, runtime readiness or permission to apply. |
| WIC-PUB | Commit/push the scoped checkpoint and open a PR through the prepared workspace. | Prepared-workspace agent, separate publication responsibility | WIC-N; all mandatory code/test/docs reviews APPROVED | **Given** a tested independently reviewed checkpoint, **when** publishing, **then** only its scoped diff is committed/pushed on the supplied branch, PR is opened and user notified, unrelated work is preserved, no force push/merge/cloud operation occurs; report any workspace mismatch instead of repairing it destructively. |

### Retained offline validation procedure (not executed by Planner)

The completed validation outcome is recorded above. The procedure below is
retained for reproducibility, not a request for a new run during this update.

For **every** step, working directory is
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/witness-image-iac-0cff1c05`.
Prerequisites: Architect plan approval, implementation ready for execution,
existing local Python 3.13-compatible root `.venv` and installed Bicep.
No login, subscription selection, installation, download, restore or cloud
credentials. Missing tools block; do not silently skip to pass.

1. **Compile and test the emitted contract:** run
   `.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`.
   Extend the existing explicit inventory and path-specific graph
   classification for the new image entry/module/approved guards, without
   relaxing old allowlists or excluding the new graph from inspection.
   The existing harness resolves PATH `bicep` or `$HOME/.azure/bin/bicep`
   and uses `build --no-restore --stdout`, captured in memory, for authority
   templates and unchanged hosted main. Retain the 120-second per-compile
   timeout. Expected: all tests pass, zero skipped affected checks, both new
   sources and all existing templates compile. Extend the fail-closed ARM
   expression model only as necessary for subscription/RG scope and emitted
   syntax; it remains a subset model, not the ARM engine.
2. **Lint all four new sources** with the existing executable:
   `bicep lint --no-restore infra/bicep/authority/witness-image.bicep`
   and
   `bicep lint --no-restore infra/bicep/authority/modules/witness-image.bicep`.
   Also run
   `bicep lint --no-restore infra/bicep/authority/modules/witness-image-subscription-require-valid.bicep`
   and
   `bicep lint --no-restore infra/bicep/authority/modules/witness-image-require-valid.bicep`.
   If only the existing `$HOME/.azure/bin/bicep` executable is available,
   substitute that exact executable for `bicep` in all four commands.
   Expected: exit 0 with no unresolved diagnostics; unsupported lint blocks
   the lint result, not a claimed pass. This uses the existing local equivalent
   of CI's hosted Bicep build without CLI auto-install or generated ARM files.
3. **Check whitespace and scope:** run `git diff --check`, then
   `git diff --name-only` and inspect the scoped diff against the supplied
   baseline using `git diff 6004e33a9e5051c0152460bab89e9037c1435154 -- infra .github/copilot-instructions.md docs/plan.md docs/adr/0008-authority-witness-runtime.md`.
   Expected: clean whitespace for this checkpoint, only approved changes and
   unchanged existing resource templates/examples. Distinguish pre-existing
   dirty work; do not fix unrelated files or assume untracked files appear
   in `git diff` (publication agent verifies its explicit file inventory).

Tester reports exact commands, exit codes, test counts/skips, actual
Python/Bicep versions and sanitized relative-path/diagnostic-code failures.
No raw live resource bindings, key material or live exception payloads.
No application unittest/Playwright suite is needed for this infrastructure-only
change. Builds/lint/model tests/diff review establish neither unchanged live
resources nor Government API support, capacity or successful adoption.

The seven image tests report coverage of the following retained acceptance
requirements, including valid lexical boundaries, both invocation paths,
helper false rejection and the second synthetic-subscription regression:

- Exact subscription/location-qualified platform source ID on disk; strict
  publisher/offer/SKU/version binding and rejection of `latest`, case/whitespace
  substitutions, partial pins and caller alternatives. No disk size override,
  no attach/import/copy/export path; DenyAll/public Disabled and LRS fixed.
- Definition parentage/Linux/Generalized/x64/V2 and exact feature; no
  `sharingProfile`, purchase plan, extra version/data disks or managed image.
  Version OS-disk source equals this disk's ID, not top-level source.
- Exactly one same-Government-region Full/one-replica Standard_LRS target,
  version `0.1.0`, excluded from latest; no public/community sharing.
- Subscription entry RG creation dependency and direct-module cloud/scope
  guards, computed constraints without caller bypass, finite input/output
  surface, and recursively exact allowed resource graph (including deployments).
  No VM/NIC/runtime payload, identities, RBAC/access grants, disk access/export,
  Image Builder, deployment script or cleanup/delete mechanism.
- Existing VM/ledger/head/hosted assertions and immutable baseline checks stay
  effective; inventory expansion does not turn image templates into an
  unchecked exception to forbidden-resource checks.

## Risks

- Disk-native platform source and gallery disk-source schemas/API versions can
  compile without Government acceptance. No speculative cloud check or
  imperative fallback; exact-target support remains an external gate.
- Subscription-scoped RG creation differs from existing RG entry points.
  Guard ordering and direct-module validation have separate offline coverage
  and scope-specific resource-free guards; this is not live ARM validation.
- Existing tests classify templates partly by name and assert a finite
  inventory. Narrow explicit classification is necessary; broadening
  allowlists globally would hide regressions.
- Reapplying against an already published version can fail or propose changes;
  source equivalence is not safe adoption. Preserve the deployed disk/version
  and require actual Government what-if plus owner review later.
- Private-by-default sharing and retained disk billing must remain clear;
  default privacy is not independent effective-rights/custody qualification,
  and retained staging storage continues to cost money.
- Public exact source metadata/plan-null and the supplied successful outcome
  are not IaC attestations or runtime/native qualification.
- The legacy evaluator's string-equality mismatch remains unchanged and is
  not qualified by image-only ARM-semantic corrections or passing legacy tests.

## Open questions

1. **Resolved:** Architect authored the targeted ADR 0008 §6.4 amendment;
   independent Planner review APPROVED it. No new architecture/API
   specification was introduced.
2. **Resolved for this offline checkpoint:** the finite interface, API pins,
   lexical bounds and two scope-specific guards are implemented, independently
   tested and CodeReviewer-approved. Government acceptance and all-input/live
   behavior are not inferred.
3. Future named-resource owner: separately authorize actual Government
   preflight/what-if and review before any adoption/reapplication. No live
   operation or new real binding is requested now.

**HANDOFF:** Planner updated only this checkpoint in `docs/plan.md`; unrelated
history below is preserved. Plan and targeted ADR design are independently
APPROVED; implementation and corrected test blob have separate CodeReviewer
APPROVAL, with supplied 22 PASS/0 SKIP, 64.119s, 13 compilation inputs and
four clean image-source lints. Documentation authoring is complete and its
review is separate. Return this status update to the same Architect
`6d1892a2-e22f-4c3d-b6c2-858d6235ff5e` for independent review before the
prepared-workspace agent publishes; no Planner self-review occurred.
No source/tests/other docs, commands, cloud/key operations or Git mutations
were performed in this Planner update. No live unchanged-resource, capacity,
Government acceptance, deployment/adoption or runtime-qualification claim
follows. No PR number is claimed; no merge or apply is authorized.

---

# Current checkpoint: offline Government Linux VM shell IaC — implementation/tests APPROVED; guide alignment/publication are separate reviewed delivery steps

## Goal

**2026-12-15.** Completed offline implementation and independent testing of the
dedicated Linux VM declarative shell specified in ADR 0008 §6.4, including the
explicit initial username/one SSH public-key exception. The user reports PR #86
merged and the completed results below; merge ancestry, tool execution and
resource state have not been independently verified in this Planner session.
Linux and Government-only placement remain mandatory; no actual target is chosen.

**Independent architecture review: APPROVED.** Planner independently reviewed
Architect `9ded3737`'s §6.4 initial-administrator amendment and status statement.
The generalized-image/mandatory OS-profile contract, exact account/hostname/key
constraints, deterministic authorized-keys path and external administration
handoff are sufficient for this bounded offline implementation. This approves
the Architect output, not this Planner-authored implementation plan, any actual
administrator/key/image or permission to provision. The user reports Architect
`9ded3737` independently APPROVED this implementation plan with no findings.
That is supplied independent approval, not Planner self-review. Scope and
acceptance criteria are unchanged.

**Completed outcome — supplied independent results:** implementation author
`vm-iac-author` (`bba8b77e`) completed the three witness IaC sources; independent
test author/executor `vm-iac-tests91371c5d` reported **15 PASS in 49.164s,
0 skips**, compiling **8 authority templates plus unchanged hosted main**
offline. The three changed IaC sources linted clean with **Bicep 0.46.1**;
Python was **3.13.11**. Separate Code Reviewer `ea35` gave final **APPROVED,
no findings**, covering all three IaC sources and tests. These are supplied
results, not checks executed or code reviewed by Planner here. Guide alignment
and publication are separate reviewed delivery steps and confer no operations
authority; no provisioning or qualification follows.

The decoded-key requirement is implementable without a new dependency or
validation artifact: for this fixed algorithm/exponent/two-modulus-size subset,
ARM string operations can validate the canonical Base64 representation of the
entire fixed RFC 4253 wire layout, including length headers, sign byte, modulus
high bit, padding and pad bits. That is a structural equivalence check, not
merely a textual key prefix/alphabet/length check. Independently authored Python
standard-library decoding tests must verify that equivalence against actual
decoded fields. The guard consumes the exact `adminSshPublicKey` used by the VM;
no separate “validated” flag, digest, manifest, trusted preflight result or
operator assertion is introduced. If implementation cannot enforce this full
equivalence in emitted ARM, stop for the exact unresolved interface decision;
do not replace enforcement with a test-only decoder or invent an artifact.

This session edits only this plan. No commands, tests, builds, installations,
cloud/protected reads, evidence files or Git mutations are performed.

## Scope / Out of scope

### Exact source, test and documentation boundaries (retained approved scope)

The table below retains the approved task specification, not a request for
another implementation pass. Source/test completion is recorded above;
guide alignment and publication are separate reviewed delivery steps and
confer no operations authority.

| Path | Authorized downstream treatment |
|---|---|
| `infra/bicep/authority/witness.bicep` | Replace the historical witness entry-point interface with the finite VM-shell interface; forward every selection and guard; return structural IDs and fixed blocked status only. |
| `infra/bicep/authority/modules/witness.bicep` | Replace the historical App Service composition with one Linux VM, NIC, NSG, OS-disk profile and prospective state attachment. Direct module invocation must enforce the same constraints as the entry point. |
| `infra/bicep/authority/modules/witness-network.bicep` | ADR-proposed optional decomposition, limited to dedicated/reference topology, private NIC and denial policy; no additional network services. |
| `infra/bicep/authority/modules/witness-storage.bicep` | ADR-proposed optional decomposition, limited to new blank state disk versus existing state-disk reference and attachment metadata. |
| `infra/bicep/authority/modules/witness-require-valid.bicep` | Justified witness-only supporting guard, confined to the ADR's permitted authority-module boundary: computed booleans constrained to true, empty of real resources. Keeps the existing ledger/head guard interface unchanged. |
| `infra/tests/test_authority_bicep.py` | Infra-capable test author/executor `vm-iac-tests91371c5d` updates existing compilation/compiled-ARM model checks and witness cases, adds independent decoded-key oracle and synthetic cases, preserves ledger/head and hosted regression coverage. No new test framework or dependency. |
| `docs/authority-runtime.md`, `docs/testing-and-validation.md` | Only after code/test approval, DocsWriter may narrowly align current shell/gate descriptions and report actual offline results; Architect reviews guide alignment. Preserve dated history; no deployment runbook or new specification. These are future documentation tasks, not edits in this session. |

These are source replacements at the exact approved existing witness paths,
not resource migration, adoption, rename, stop, deletion or redeployment.
Preserve historical App Service witness records and existing
`infra/parameters/authority.witness.example.json` and
`infra/parameters/authority.witness-key-reference.example.json` unchanged.
They remain historical App Service inputs, not VM examples or test inputs for
the new VM signature. Do not silently reinterpret them. No new committed VM
parameter example is needed; test selections belong in synthetic test fixtures.

Keep `infra/bicep/authority/{ledger,head}.bicep`, their resource modules,
`infra/bicep/authority/modules/require-valid.bicep`, ledger/head examples,
`infra/bicep/main.bicep` and hosted examples unchanged. Supporting witness
modules must not turn into independently invocable unguarded creation paths.
Do not reset, clean, stage or overwrite unrelated/pre-existing dirty work.

### Finite contract to implement

Use the exact field inventory in ADR 0008 §6.4, not a generic resource object:

- Placement: `deploymentScopeRef`, `custodyReviewRef`, `location`.
- Compute: `vmName`, `nicName`, `nsgName`, `osDiskName`,
  `linuxImageVersionRef`, `imageOsState`, `nativeProfileReviewRef`,
  `vmSize`, `osDiskProfile`.
- Initial administration: `adminUsername`, `adminSshPublicKey`, `computerName`,
  `administrationReviewRef`.
- Network: `networkMode`, `networkRef`, `subnetRef`, `networkName`,
  `subnetName`, `addressSpace`, `subnetPrefix`, `privateAddressMode`,
  `privateAddress`, `denialPolicyReviewRef`, `managementPathReviewRef`,
  `egressDependencyReviewRef`.
- State: `stateAttachmentMode`, `stateDiskRef`, `stateDiskName`,
  `stateDiskProfile`, `stateLun`.
- External seams: `protectedMountHandoffRef`, `dnsTlsApprovalRef`,
  `externalDependencyReviewRef`.

Required selections have no region, SKU, image, address, name, principal or
feature defaults. Mode-inapplicable fields must be absent, with sealed finite
types/conditional guards rejecting wrong-mode data, unknown fields and missing
selections. Disk profile objects are sealed and limited to capacity/class,
caching and lifecycle fields identified by the ADR; no arbitrary passthrough.
Infra implementation author `vm-iac-author` (`bba8b77e`) must make the concrete resource-specific syntax/bounds, finite
API-defined enum surfaces and pinned API versions explicit in the implementation
for independent review. Those schema choices select no real SKU/image/target
and establish no Government availability. No new trust/infrastructure choice
may be hidden as an API default or convenience feature.

The fixed safety posture is not operator-selectable:

- One `Microsoft.Compute/virtualMachines`, Linux x86-64, exact immutable image
  reference with `imageOsState='Generalized'`, OS disk `FromImage`, mandatory
  nonempty `osProfile`; no specialized image, OS-disk adoption, ephemeral OS,
  `latest`, replica, scale set or failover.
- Exactly the ADR's username and computer-name grammar/reserved-name rejection;
  one canonical `ssh-rsa` public key with exponent 65537 and positive minimal
  3072/4096-bit modulus. Map the exact strings without normalization. Fix
  password authentication disabled and derive
  `/home/<adminUsername>/.ssh/authorized_keys`. Do not output/log the username,
  key or destination.
- No `adminPassword`, OS-profile secrets, customData/userData, key generation,
  secret retrieval, extension, deployment script, run-command, package,
  cloud-init payload, runtime/startup installation or runtime managed identity.
  The deliberate public administration exception grants initial OS access
  semantics only; it is not witness/data/approval authority.
- `Microsoft.Network/networkInterfaces` with private attachment and dedicated
  `Microsoft.Network/networkSecurityGroups`; optional dedicated
  `Microsoft.Network/virtualNetworks`/subnet or existing network/subnet references,
  never both. Explicit inbound and outbound deny-all rules precede platform
  default allow rules, including intra-VNet/default load-balancer access.
  No allow-rule input, SSH/probe exception, public IP, NAT, gateway, Bastion,
  peering, load balancer, DNS resource or management mechanism.
- Explicit dynamic/static private allocation selection, address only for static
  mode. Validate structural CIDR/address/scope consistency offline; actual
  availability, conflicts, inherited routing/custody and platform-channel
  effectiveness remain external gates. Deny rules do not claim to block
  non-filterable platform traffic or implement the independent runtime fence.
  Any need for a platform exception returns for a precise decision.
- State is either an existing `Microsoft.Compute/disks` reference or one new
  blank managed disk, never both, attached at the explicit LUN with explicit
  profile. State is preserved on VM deletion; no automatic replacement,
  formatting, mount, directory/permission change, backup/restore or state reset.
  OS and state are separate. Disk persistence is not non-rewind/exclusion.
- Enforce `AzureUSGovernment` and exact declared deployment scope at template
  evaluation, not by CLI context or resource-ID syntax alone. Consistent explicit
  placement and syntactically matching reference scopes are required. No cloud
  lookup can establish support or owner approval in this checkpoint.
- Outputs identify declared VM/NIC/NSG/disk resources and fixed blockers only:
  no old site/plan/endpoint/key-selection outputs, credentials, protected pins,
  `ready=true`, launch permission, observed isolation or provisioning-success
  claim. Reviews and handoff references remain opaque, not authenticated grants.

All required external administration approval must bind the scope, exact
image/state, account, computer name, canonical key and derived destination as
specified by the ADR. IaC must not claim to authenticate that opaque reference.
Real approval, sanitized image/native profile, exact-target Government support
and every U-S/R/O/H/T/N owner mechanism remain later gates. No actual reference
or protected evidence is requested to implement/test this synthetic shell.

**Application separation:** frontend and application backend tasks are no-ops.
Do not change `ontology/web/src/`, `ontology/api/`, supporting executable
`ontology/` modules, `foundry/service/web/src/`, `foundry/service/`,
`foundry/agents/`, `foundry/tools/` or `fabric/notebooks/`. No replacement
frontend/backend tree, UI/API expansion or Playwright run is warranted.

**Excluded:** provisioning, resource reads/changes, deployment validation/
what-if, GitHub/CI mutation or timeout fix, installs/downloads/cloud restores,
protected inputs, actual administrator/key/image/region/SKU/DNS selection,
owner-mechanism selection, principal/grant/consent/certificate/key operations,
runtime bootstrap/start/listeners, root/genesis/writer integration/population,
live qualification, evidence artifacts and commits. Direct ASGI TLS/exact Host,
human bearer/OBO and all authority lifecycle/custody gates remain unchanged.

## Tasks

**Status:** VMS-P, VMS-B1–B3, VMS-T and VMS-R are complete per the supplied
independent approvals/results above. VMS-D guide alignment/publication and
VMS-N documentation handoff are separate reviewed delivery steps and confer
no operations authority; VMS-N's offline source/test outcome is recorded above.
The table retains original task
definitions, dependencies and acceptance criteria without modification.

Owners are separate responsibilities. The user reports
the custom Backend Dev and Unit Tester declined infrastructure paths because
of their role-only edit restrictions and neither touched files; this was not
an organizational content-policy denial. The assigned replacements are distinct
infra-capable general-purpose agents: implementation author `vm-iac-author`
(`bba8b77e`) and independent test author/executor `vm-iac-tests91371c5d`.
Code Reviewer remains separate from both. No scope or acceptance criterion
changes accompany this ownership correction.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| VMS-P | Independently review this implementation plan. | Architect, independent of Planner author | User authorization; architecture review above | **Given** the approved ADR and explicit administration exception, **when** reviewed, **then** Architect approves this bounded plan or names exact issues before code/test authoring; architecture approval is not plan self-approval. |
| VMS-B1 | Implement finite entry-point/module types and witness-only prerequisite guard at the exact paths above. | Infra-capable general-purpose `vm-iac-author` (`bba8b77e`), implementation author | VMS-P APPROVED | **Given** synthetic declarations, **when** either witness entry point or resource module is evaluated, **then** unknown/wrong-mode/missing/malformed/scope/cloud inputs reject before any resource changes; every resource has a dependency path to computed guards; no caller-supplied validity switch bypasses validation. |
| VMS-B2 | Implement generalized-image VM, exact initial administration mapping and full RSA wire-format enforcement. | Infra-capable general-purpose `vm-iac-author` (`bba8b77e`), implementation author | VMS-B1 | **Given** the fixed ADR grammar and binary layout, **when** the exact key parameter is checked, **then** emitted ARM guards enforce all decoded constraints through equivalent canonical encoding checks, not prefix-only checks; VM consumes that same parameter, has mandatory mapped OS profile, one derived-path key, password authentication disabled and all forbidden payloads absent. |
| VMS-B3 | Implement only private network denial and state/OS storage boundaries. | Infra-capable general-purpose `vm-iac-author` (`bba8b77e`), implementation author | VMS-B1, VMS-B2 | **Given** either permitted network mode and either state mode, **when** compiled/evaluated, **then** the graph contains only the finite declared resource types, explicit deny-all policy, private NIC and preserved distinct state attachment, without management/runtime services, hidden allowances or output readiness claims; untouched ledger/head/hosted sources and historical examples remain unchanged. |
| VMS-T | Author and execute focused infrastructure regressions and independent decoded-key oracle. | Infra-capable general-purpose `vm-iac-tests91371c5d`, independent test author/executor; not implementation author | VMS-P; execution after VMS-B1–B3 | **Given** compiled ARM and independent synthetic fixtures, **when** the focused suite runs, **then** both entry/direct-module paths and all mode combinations are covered; malformed keys/inputs reject through emitted guards and valid structural fixtures agree with the separate standard-library decoder; ledger/head/hosted regressions remain intact. Missing tools fail/block rather than install, fetch, skip-to-pass or change timeouts. |
| VMS-R | Independently review implementation, test source and actual validation report. | Code Reviewer, separate from implementation and test authors | VMS-B1–B3, VMS-T | **Given** the scoped diff and Unit Tester results, **when** independently reviewed, **then** reviewer explicitly approves or requests changes, including guard dependency ordering, full key equivalence, forbidden-resource/payload absence, unchanged historical artifacts and offline-only limits; no author self-approval. |
| VMS-D | Align existing guide/current-status statements only if needed. | DocsWriter author; Architect independent guide reviewer | VMS-R APPROVED | **Given** approved code/tests, **when** guides are aligned, **then** current VM shell is distinguished from historical App Service examples/results and unqualified operational gates, with actual results only; no new deployment procedure/parameter example/evidence artifact is introduced. |
| VMS-N | Preserve frontend/backend/data and live-operation no-op boundaries; deliver redacted handoff. | `vm-iac-author` (`bba8b77e`) and `vm-iac-tests91371c5d`; separate Code Reviewer verifies | VMS-R; VMS-D if needed | **Given** completed offline work, **when** handed off, **then** report names changed paths, actual checks/blockers and independent reviews, without claiming resource existence, reachable administration, authority launch or target qualification. |

### Retained offline validation procedure (independent infra test author/executor)

The reported execution outcome is recorded above. The original procedure below
is retained for reproducibility, not a request to execute checks in this session.

Working directory for every step:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites: independent plan approval, scoped implementation ready, existing
root `.venv` Python and existing local Bicep executable. No dependency setup,
Azure login, subscription selection, package restore or cloud credentials.

1. **Tool gate / safe harness.** `vm-iac-tests91371c5d` updates the existing subprocess
   harness to resolve only an already installed local `bicep` executable from
   PATH or the existing `$HOME/.azure/bin/bicep` file. No `az bicep` command that
   can auto-install, remote schema restore, module registry or template-link
   retrieval. Keep compilation in captured stdout/in-memory JSON with
   `build --no-restore --stdout`; unavailable executable or metadata blocks the
   affected checks with a fixed reason. Do not increase existing timeouts.
   The test model remains a fail-closed subset, not the ARM engine; extend only
   emitted syntax needed by this implementation.
2. **Focused compiled-ARM unittest**, using the existing standard-library suite:
   `.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`.
   The suite compiles the explicit updated authority inventory plus unchanged
   hosted main once; no separate duplicate build command is needed. It must
   retain existing ledger/head behavior and hosted-baseline assertions while
   replacing current-witness App Service assumptions with VM assertions.
   Missing `.venv`/Bicep blocks execution; do not create/install replacements.
3. **Lint, only if supported by that already installed executable.** For the
   existing Azure-CLI-managed binary location, the exact command per changed
   Bicep file is
   `"$HOME/.azure/bin/bicep" lint --no-restore <changed-Bicep-path>`.
   If the binary was resolved from PATH instead, use `bicep` in that command.
   Substitute only the changed witness paths listed above; report unsupported
   lint or missing tooling as blocked, not passed. No tool upgrades.
4. **Whitespace check:** `git diff --check -- docs/plan.md infra/bicep/authority/witness.bicep infra/bicep/authority/modules/witness.bicep infra/bicep/authority/modules/witness-network.bicep infra/bicep/authority/modules/witness-storage.bicep infra/bicep/authority/modules/witness-require-valid.bicep infra/tests/test_authority_bicep.py`.
   Distinguish pre-existing dirty changes from this checkpoint; never clean
   unrelated files to make a check pass.

Expected results: focused tests pass with each changed template compiled and
guards exercised, lint has no unresolved diagnostics, whitespace check is
clean for this work. Report command, return status, test count, actual tool
versions and only redacted fixed diagnostic codes/relative paths on failure;
no raw keys/usernames/derived login paths or exception payloads. These are
retained validation instructions, not an additional execution report or an
evidence-file requirement.

The independent test oracle uses only `base64`/`binascii`, length-prefix parsing
(`struct` or equivalent), `int.from_bytes`, `bit_length` and re-encoding equality.
Use fixed synthetic public-only byte fixtures, never generate a keypair or
read an operator key. Cover both modulus sizes, bad length fields/algorithm/
exponent, negative/nonminimal/zero mpints, missing sign/high bit, trailing bytes,
bad padding/pad bits/alphabet, whitespace/comments/options/multiple keys and
bounds. Check compiled guard rejection, not just Python rejection. Add username,
computer-name, review-reference, mode/scope, image-state, disk/LUN, denial-policy,
output and forbidden-payload mutations; model guard failures before resources.

## Risks

- Canonical Base64 layout checks can be subtly wrong at byte boundaries.
  Independent decoded fixtures/mutations and Code Reviewer inspection are
  mandatory; a test-only validator or opaque approval reference is not a guard.
- Bicep compilation and the small expression model are not ARM deployment
  validation. API/enum/schema choices do not establish Government availability,
  image sanitization, x86-64 compatibility or effective approval/custody.
- Default NSG rules/platform traffic and image provisioning requirements can
  conflict with total denial. Do not silently add an exception or claim full
  effective isolation; exact-target policy compatibility remains blocked.
- VM power-on is not authority launch; preserved managed disks are not durable
  independent exclusion or authenticated anti-rollback/genesis retention.
- Existing witness source paths change signature; historical App Service inputs
  must not be used as current VM inputs or treated as a migration procedure.
- Existing dirty artifacts and test inventory assumptions require narrowly
  scoped adaptation, not unrelated cleanup, weakened checks or a CI-timeout fix.

## Open questions

1. No additional normative decision is currently required for this offline
   checkpoint, provided full key enforcement remains in the emitted guard.
   Any demonstrated inability returns only the exact missing decision to
   Architect; no speculative validator/artifact/interface substitution.
2. The independent executor reported Bicep 0.46.1 and Python 3.13.11 for the
   completed validation; Planner did not recheck tooling here. No installation
   or cloud restore is authorized.
3. Real scope/region/SKU/image, administrator/public key and approved handoff,
   network/storage targets, DNS/TLS and every U-S/R/O/H/T/N prerequisite remain
   intentionally unanswered owner/qualification gates for future work.

**HANDOFF:** Architect `9ded3737`'s initial-administrator amendment is
independently **APPROVED** for the bounded design contract above; same-reviewer
confirmation found the final ADR exception heading and closing status consistent
with completed DESIGN/INTERFACE ONLY approval. The user reports Architect
`9ded3737` independently **APPROVED** this Planner-authored implementation plan
with no findings; no Planner self-review occurred. Infra-capable general-purpose
`vm-iac-author` (`bba8b77e`) completed implementation; distinct infra-capable
general-purpose `vm-iac-tests91371c5d` completed independent test authorship/
execution: 15 PASS, 49.164s, 0 skips; 8 authority templates plus hosted main
compiled offline, three changed IaC sources linted clean (Bicep 0.46.1,
Python 3.13.11). Separate Code Reviewer `ea35` gave final APPROVED with no
findings for all three IaC sources and tests. Guide alignment and publication
are separate reviewed delivery steps and confer no operations authority.
Scope and acceptance criteria are unchanged; all live,
owner and qualification gates remain open. No implementation or checks were
performed in this Planner status-update session; no provisioning/operation
follows.

---

# Completed checkpoint: witness-only Government Linux VM infrastructure design — independently APPROVED, DESIGN DOCUMENTATION ONLY

## Goal

**2026-12-15.** Deliver a bounded infrastructure **design**, not resources or
authority-runtime implementation, for the dedicated, separately administered
Azure Government Linux VM witness. The user expressly authorizes this
design-only continuation under “proceed”; no additional owner input is required
to describe the infrastructure boundaries and their unresolved dependencies.
Linux is selected and remains the default. Windows requires demonstrated need
and a separate reviewed decision.

The supplied baseline reports PR #85 merged, hostname eligibility implemented
in `Root.check()`, 11 focused tests PASS and independent code/test approval.
These are supplied results, not independently verified merge ancestry or
execution in this session. The completed hostname checkpoint and earlier
history are retained below; their pending-at-authorship wording is historical.
Hostname syntax eligibility does not qualify DNS, TLS, hosting or authority.

Planner authored this plan; Architect `2ed99982` independently **APPROVED**
the plan before architecture authoring. Planner `f3526ed9` independently
**APPROVED** the Architect-authored ADR 0008 infrastructure design with no
findings, **DESIGN DOCUMENTATION ONLY**, and confirmed its final approval
status wording. Neither approval is author self-review or operational approval.
Guide alignment was assessed as unnecessary; no guide edit is required.

## Scope / Out of scope

### Exact architecture deliverable and gate

Architect extended **`docs/adr/0008-authority-witness-runtime.md` §6.4**
with one clearly bounded infrastructure-design subsection. The authorized scope
was to narrowly update
§6.1/§6.5 references only where needed. Preserve dated approvals and distinguish
this new design from the previously approved topology/DNS direction. Do not
create a new ADR, competing specification, deployment runbook or UI/API spec.
The existing API §17 and ADR 0008 §§1–6 remain the governing contracts.

ADR 0008 §6.5 proceed/stop gate 2 admits appropriately authorized design
refinement. Gate 3 and §4 still block production adapter implementation and
registration pending selected, reviewed independent mechanisms and enforceable
timing/failure semantics. API §17.8(5)–(6) retains writer/genesis and hosting
qualification gates. This design does not select or supply those mechanisms.

### Required design boundaries

- **VM and administration:** describe the dedicated witness compute boundary,
  separate administration/custody and Linux architecture/profile constraints.
  Distinguish ordinary host management from authority admission. No real image,
  region, SKU, subscription, resource, principal or administrator is selected.
  Infrastructure availability, capacity one, a VM reboot or a shell's existence
  must never imply an authorized launch or authority-serving restart.
- **Network and transport:** describe the proposed network/NIC, ingress
  controls, management boundary and outbound dependency boundaries. Ingress is
  deny-by-default; no public management or witness-open default is admitted.
  Actual TLS >=1.2 must terminate at the ASGI server with actual HTTPS scheme
  and the exact approved bare protected Host. Account for all hops and injected
  headers without assuming an inventory or qualified path. No TLS-terminating
  proxy substitute, Host/scheme/header rewrite, forwarded/platform identity
  trust, header stripping or new health/readiness bypass is allowed. Independent
  fencing is an external unresolved requirement, not a property claimed for
  static network rules or process health.
- **Storage:** distinguish OS/image storage from prospective protected input,
  TLS/client credential mounts and durable latch/audit state. Document required
  protected parents, exclusive/durable filesystem and non-rewind semantics
  without choosing a mount technology or claiming that a managed/persistent
  disk satisfies them. Existing independent ledger/head accounts and journal
  boundaries remain unchanged; no new retention or state authority is invented.
- **Identity:** describe deployment, host administration, credential/TLS
  custody and runtime responsibilities separately; custody exclusions are
  requirements, not verified owner appointments. No implicit runtime managed
  identity, credential chain, service-identity SQL fallback or request-provided
  identity/configuration. Human bearer validation and certificate-backed human
  OBO remain unchanged. No roles, grants, consent or registrations are created.
- **External dependencies:** keep all U-S/R/O/H/T/N entries open. Custodian
  supplied mounts/current-key evidence, qualified SYSTEM UTC uncertainty <=1s,
  enforceable <=1s synchronous local calls, durable cross-host/clone/restore/
  death single-use exclusion, independent idle/death/uncertain-cleanup fencing
  and authenticated durable genesis retention outside both SQL restore domains
  remain missing. No socket service, signer, permit issuer, time appliance,
  retention service or control plane may be invented to fill a gap.
- **Government placement:** compute and every supporting resource/service must
  be Government. Generic documentation or endpoint syntax is not support or
  exact-target qualification. Unsupported choices stop and return for a precise
  decision; commercial fallback is prohibited.

### Proposed parameter and artifact-boundary deliverables

Within ADR 0008, provide a finite proposed parameter/interface table with each
field's purpose, validation constraint, supplying role, non-secret/reference-only
status and unresolved selection/qualification gate. Do not define a new
protected runtime configuration schema or invent actual parameter values.

| Parameter group | Design must make explicit; no real values selected |
|---|---|
| Placement and compute | Explicit Government deployment/custody scope, region, VM name, Linux image/version reference, x86-64 compatibility, SKU and OS-disk characteristics; no inferred defaults or claim of qualified runtime/native closure. |
| Network | Proposed network/subnet/NIC attachment, explicit ingress-denial policy, management-path boundary and separately approved future ingress/egress selections. Distinguish existing references from proposed resources; no implicit public IP, open management CIDR, proxy or reachability grant. |
| State and mounts | Proposed structural disk/state references and attachment responsibilities, separated from external protected input/credential/TLS mount contracts; no secret bytes, fabricated durable-exclusion guarantee or automatic formatting/population. |
| Administration and identity | Non-secret custody/deployment-scope and administrator references where needed for the proposed interface; distinguish externally supplied authorization from a resource declaration. No credentials, role assignment or implicit runtime identity. |
| DNS/TLS and external seams | Record independently approved exact DNS/TLS identity and custodian handoff as later external prerequisites, not requests to issue certificates, populate protected roots or create trust services. Explicitly identify which facts are not IaC inputs. |

Map the proposed future witness IaC change to existing
`infra/bicep/authority/witness.bicep` and
`infra/bicep/authority/modules/witness.bicep`, with any justified future
supporting modules confined to `infra/bicep/authority/`. Architect confirmed
existing entry-point paths in the approved design; no files
there were edited for this checkpoint. Describe replacement versus reuse of the historical
App Service shell without implying migration or resource existence.
Existing ledger/head contracts are not redesigned. Hosted
`infra/bicep/main.bicep` remains untouched. Later parameter examples, Bicep
implementation, focused infrastructure unittest/compilation and deployment
each require their own scoped handoff; none is authorized here.

**Excluded now:** Bicep/application/runtime/test changes; runtime install,
startup command, bootstrap/cloud-init/extensions, package/image rollout or
automatic authority-serving restart/failover; provisioning, cloud queries,
what-if, live operations, protected reads, grants, certificate/key generation,
root/signature generation, SQL/DDL/DeploymentPin writes, launch, genesis,
recovery, writer integration, ontology population and I2 activation. No tests,
builds, installs, evidence files, CI-timeout fix, commits or Git mutations.
Preserve unrelated work.

**Frontend/backend separation:** no changes in `ontology/web/src/`,
`ontology/api/`, supporting executable `ontology/` modules,
`foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`,
`foundry/tools/` or `fabric/notebooks/`. No replacement frontend/backend trees
and no UI/API specification expansion where API behavior is unchanged.

## Tasks

The design-only tasks below are complete; the guide assessment required no edit.
Owner agents denote independent responsibilities, not new invocations.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| VMI-P | Completed: independent plan review. | Architect `2ed99982`, independent of Planner author | User's explicit infrastructure-design authorization | **Given** this plan and existing approved contracts, **when** independently reviewed before architecture authoring, **then** Architect APPROVED the plan; no implementation or qualification approval is inferred. |
| VMI-A | Completed: bounded infrastructure design in ADR 0008 §6.4. | Architect | VMI-P APPROVED | **Given** the approved plan, **when** authored, **then** the existing ADR contains a concrete VM/network/storage/identity boundary description, finite proposed parameter table and future existing-path IaC mapping; all real selections and U dependencies remain explicit, with no fabricated mechanisms, resources, runnable startup or API changes. |
| VMI-R | Completed: independent architecture review and final architecture-status confirmation. | Planner `f3526ed9`, independent of architecture author | VMI-A | **Given** the Architect output, **when** independently reviewed, **then** Planner APPROVED with no findings, including actual direct TLS/exact Host/header constraints, deny-by-default ingress, administrative separation, non-reopening lifecycle, explicit parameter ownership and separation of declarative infrastructure from missing authority guarantees. Approval covers design documentation only. |
| VMI-D | Completed: guide alignment assessed as unnecessary; guide unchanged. | Planner assessed; no DocsWriter edit or Architect guide review needed | VMI-R APPROVED | **Given** approved architecture, **when** guide impact was assessed, **then** the existing `docs/authority-runtime.md` remained accurate, preserving historical results, unavailable adapter and launch/population blockers without a new schema or deployment procedure. |
| VMI-FB | Preserve frontend, backend, hosted and data-preparation no-op boundaries. | Architect author; Planner checks Architect output | VMI-A, VMI-R | **Given** unchanged API/application behavior, **when** architecture is delivered, **then** no UI/API spec, application implementation, hosted `main.bicep` change or data-preparation work is introduced or authorized. |
| VMI-V | State the documentation-only validation and deferred implementation boundary at handoff. | Architect author; Planner verifies architecture scope | VMI-R; VMI-D if needed | **Given** only design documentation, **when** handed off, **then** tests/builds are explicitly not needed or executed for this checkpoint; later infrastructure unittest/compilation is deferred, no results/evidence are fabricated, and future IaC work requires a separately reviewed implementation checkpoint. |

## Risks

- An apparently concrete VM shell may be mistaken for an authority service.
  Infrastructure declaration, support references, owner attestation, target
  qualification and permission to operate are distinct.
- Network/storage/administration choices may depend on unresolved independent
  fencing, custody and time mechanisms. Mark those interfaces unresolved;
  do not silently select a service to make the diagram complete.
- Maintenance/reboot/backup defaults can conflict with non-reopening authority.
  A no-start shell or deny rule does not establish cross-host exclusion.
- Government feature applicability is unqualified. Do not copy commercial
  defaults, claim availability or use design review as target evidence.
- The historical App Service Bicep approval does not approve VM replacement;
  ledger/head and hosted application boundaries must not expand incidentally.

## Open questions

1. Any later choice requiring a missing mechanism or changed trust contract must
   return for a specific decision, not be implemented or invented.
2. Actual region/SKU/image, network/resource/principal references, exact DNS/TLS
   identity and all U-S/R/O/H/T/N mechanisms remain later owner selections and
   qualification blockers. This checkpoint does not request protected inputs
   or claim those selections are necessary to begin the bounded design.

**HANDOFF:** Architect `2ed99982` independently APPROVED this Planner-authored
plan. Planner `f3526ed9` independently APPROVED the Architect-authored
`docs/adr/0008-authority-witness-runtime.md` §6.4 infrastructure design with
no findings and confirmed its final status wording: **DESIGN DOCUMENTATION
ONLY**. Guide alignment is unnecessary. This design checkpoint is complete;
all U-S/R/O/H/T/N owner gaps, production adapter, target/AF3 qualification,
genesis, writer integration, population and operations remain blocked.
Future implementation requires a separately reviewed, authorized checkpoint.
No code/Bicep/resources, tests/builds, protected reads, cloud operations,
evidence files, CI fixes or commits are authorized here.

---

# Completed checkpoint: offline protected-root hostname eligibility — supplied merged/tested/reviewed result; original authorship record retained

## Goal

**2026-12-15.** Implement only the design-approved hostname eligibility contract
at `ontology/authority_foundation/config.py:Root.check()`, replacing its
App-Service-only syntax restriction while retaining exact protected pinning.
The user reports PR #84 merged and authorizes this narrowly bounded offline
continuation; merge ancestry and deployed state are not independently verified.

Planner independently reviewed Architect `fa4d103a`'s hostname grammar
clarification in `docs/api-contract.md` §17.2 and returns **APPROVED** for that
Architect-authored documentation: all previously missing syntax choices and
legacy-compatibility effects are explicit, with no expanded trust, egress or
suffix-based residency inference. That review is distinct from this plan's
authorship; **this plan is not self-reviewed or approved**. Architect must
independently review this plan before implementation/test authoring.

This session changes only `docs/plan.md`. No runtime or protected inputs are
read in this session; earlier read-only source inspection supplies the source
trace below. No code/tests/new specification files are authored.

## Scope / Out of scope

### Exact contract and minimum source boundary

- **Normative authority:** existing API §17.2 hostname clarification, together
  with ADR 0006's dated Linux VM/DNS amendment and ADR 0008 §6.4.
- **Backend implementation:** only
  `ontology/authority_foundation/config.py:Root.check()`'s `api_host` syntax
  eligibility check, using existing validation patterns and no dependency.
  Keep `422 invalid-protected-configuration` for syntax failure.
- **Grammar, without transformation:** lowercase ASCII letters/digits/hyphens/
  dots only; 3–253 total characters; at least two labels of 1–63 characters;
  each label fully matches `[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?`;
  final label starts with a letter; no label starts with `xn--`.
  Single-character labels and repeated interior hyphens are allowed; numeric
  labels are allowed only before the final label.
- **No interpretation:** reject Unicode/IDNA, IP literal spellings, empty
  labels, trailing dots, uppercase, whitespace, underscores, wildcards, URLs,
  userinfo, paths, queries, fragments, escapes, brackets and ports. No trimming,
  case folding, URL parsing, resolver, discovery, defaults or normalization.
- **Pinning remains exact:** preserve root digest checks and the exhaustive,
  unmodified `manifest["api_host"] == root.api_host` comparison. Syntactic
  eligibility does not establish approval, DNS control, TLS qualification or
  Government placement.
- **Deliberate compatibility:** conforming lowercase non-IDNA
  `<label>.azurewebsites.us` hosts remain eligible; conforming non-App-Service
  names become eligible. Previously accepted leading/trailing-hyphen,
  overlength and `xn--` labels are intentionally rejected. No grandfathering,
  root rewriting or compatibility fallback.
- **Read-only dependency traces, not change targets:**
  `ontology/authority_runtime/config.py:_load()` reads the protected manifest,
  constructs `Root` and calls `root.check()`; `RootPins.api_host` remains `str`.
  `ontology/authority_runtime/assembly.py` rechecks Root.
  `ontology/authority_runtime/launcher.py` retains exact DNS SAN membership,
  certificate pinning/key separation and direct TLS >=1.2.
  `ontology/authority_foundation/api.py:Boundary._prepare()` retains raw ASCII
  exact Host equality, duplicate/header bounds and forbidden-header rejection.
- **Tests:** Unit Tester authors only targeted synthetic regressions in existing
  `ontology/contracts/authority_foundation/test_af2.py` and
  `ontology/contracts/authority_foundation/test_runtime.py`. Use existing
  synthetic fixture/temporary-file patterns and network guards. Runtime tests
  must not invoke artifact builders, listeners, native probes or live adapters.
- **Docs:** after independent Code Reviewer approval, narrowly reconcile current
  executable-gap statements in existing `docs/api-contract.md` §17.2,
  `docs/adr/0006-independent-government-authority-foundation.md`,
  `docs/adr/0008-authority-witness-runtime.md` and `docs/authority-runtime.md`.
  Preserve dated history; distinguish offline eligibility from qualification.
  These are downstream tasks, not authorization to edit them in this session.

**Unchanged security/control constraints:** actual direct ASGI TLS >=1.2,
exact bare Host (no `:443`), no aliases or forwarded/proxy/platform-identity
trust, human bearer validation/certificate-backed human OBO, all Government
endpoint/audience/scope pins including shared Storage audience; independent
root/current-key custody, qualified SYSTEM UTC uncertainty <=1s/bounded calls,
consume-before-latch/post-claim/pre-listener gates, cross-host/clone/restore/death
single-use exclusion, independent idle/death/uncertain-cleanup ingress quarantine,
durable genesis retention outside both SQL restore domains, and no
authority-serving restart/failover/retry/refund/latch reset/idle-head recovery.
Every U-S/R/O/H/T/N owner gap remains open; `platform-custody-v1` is unavailable.
All compute and supporting resources/services must be Government; Linux is the
default and Windows needs demonstrated necessity and a separate decision.

**Excluded:** trust-adapter implementation/registration, schema/root format/
binding/loader/launcher/transport/auth changes, endpoint defaults, live hosting,
target selection/qualification, provisioning, identities/grants/consent,
protected input/key/certificate/evidence reads, cloud/SQL/native operations,
builds, installs, evidence files, commits/pushes and CI-timeout changes.
Do not reset, clean, stage or otherwise disturb unrelated dirty work.
No actual protected roots are read, regenerated or migrated.

**Frontend/hosted separation:** no work in `ontology/web/src/`, `ontology/api/`
or other isolated UI/API workflows; no work in `foundry/service/web/src/`,
`foundry/service/`, `foundry/agents/` or `foundry/tools/`. No replacement
`frontend/` or `backend/` tree. `fabric/notebooks/` and `infra/bicep/` are
unchanged. Neither ontology nor hosted Playwright suites are applicable.

## Tasks

Owner agents are assignments, not invocations or approval claims.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| HN-P | Independently review this implementation plan against approved API §17.2. | Architect, independent of plan author | Architect grammar independently Planner APPROVED | **Given** this plan and the clarified grammar, **when** reviewed, **then** return APPROVED or numbered CHANGES REQUESTED; confirm exact source boundary, intentional compatibility tightening, offline limits and retained control gates. |
| HN-T | Author targeted hostname regressions in the two existing authority test files; do not execute until implementation handoff. | Unit Tester, separate from Backend Dev | HN-P approved | **Given** independently constructed synthetic manifests/roots and temporary deployment inputs, **when** cases are authored, **then** cover the acceptance matrix below with real Root validation, loader and Boundary rather than mocking the new validator; no network, actual protected inputs, builds or live listener is needed. Use `hostname` in every new test method name for bounded discovery. |
| HN-B | Replace only the `api_host` syntax predicate in `Root.check()`. | Backend Dev | HN-P approved, HN-T authored | **Given** API §17.2 and the independent tests, **when** implemented, **then** the exact grammar is enforced with existing `require`/validation patterns, no new dependencies/settings/defaults, no normalization or I/O, unchanged syntax failure and exact pin/hash checks; no other authority control or module changes. |
| HN-V | Execute only targeted offline unittest validation and report results/blockers. | Unit Tester | HN-B implementation-ready handoff | **Given** the existing prepared environment and network guards, **when** the numbered validation steps run, **then** all selected tests pass, legacy guards remain intact, results distinguish mocks from qualification, and missing dependencies/failures are reported without installs, retries that weaken guards or fabricated evidence. |
| HN-R | Independently review implementation, independently authored tests and actual validation report. | Code Reviewer, separate from authors | HN-B, HN-V | **Given** the scoped diff and results, **when** reviewed, **then** return APPROVED or numbered CHANGES REQUESTED; verify all grammar edges, manifest mismatch failures, raw Host equality, no alternate authority/egress path and unchanged security/custody/lifecycle behavior. Missing execution is a blocker, not a pass. |
| HN-D | Narrowly align existing current-status documentation after code approval. | Documentation author; independent Architect reviewer | HN-R APPROVED | **Given** reviewed implementation and actual results, **when** current executable-gap wording is reconciled in the existing paths above, **then** eligibility is described accurately without erasing dated history, claiming live support/approval, closing owner gaps or creating new specs/evidence. |
| HN-F | Confirm frontend/hosted/infrastructure no-op scope at handoff. | Backend Dev; Code Reviewer verifies | HN-R | **Given** an isolated hostname-only change, **when** the scoped diff is inspected, **then** UI, hosted application, data preparation, infrastructure and CI timeout remain untouched; no Playwright/build work is added. |

### Required acceptance matrix

- **Eligible syntax:** Given independently repinned synthetic roots, when checked,
  then `witness.example`, `witness-1.azurewebsites.us`, `a.b`, `1.a` and `a--b.c`
  pass hostname eligibility; 63-character labels and a correctly constructed
  253-character multi-label name pass. No name is thereby an authorized target.
- **Bounds/characters:** Given independently repinned synthetic roots, when a
  label has 64 characters, total length is 254, label count is one, a label is
  empty, label edges are hyphens, final label starts with a digit, or any label
  starts `xn--`, then Root rejects with `422 invalid-protected-configuration`.
  Cover uppercase, Unicode, whitespace, newline, underscore and terminal dot;
  no input is repaired. Exercise minimum lengths and single-character labels.
- **Non-host forms:** Given independently repinned synthetic roots, when supplied
  wildcard, scheme/URL, credentials, path/query/fragment, percent escape,
  `:443`/other port, bracketed/zone IPv6, dotted IPv4, integer/short/octal/hex
  IPv4 spelling, then syntax fails with the same fixed code.
- **Pin integrity:** Given an otherwise valid root, when only `root.api_host`
  changes to another eligible host without its manifest pin, then existing
  `503 root-custody-unavailable` remains; when manifest bytes change without
  the retained digest changing, the root likewise fails. Only an independently
  consistent synthetic manifest/hash can reach successful validation.
- **Real loader integration:** Given temporary synthetic deployment files, when
  `_load()` encounters eligible non-App-Service and legacy hosts, then it
  reaches the existing subsequent checks without an alternative validator or
  actual production adapter; malformed names fail before any launch/listener.
  Keep tests loader-only, not build/serve/qualification scenarios.
- **Request boundary:** Given a valid synthetic non-App-Service root, when an
  ASGI request presents its exact Host and HTTPS scheme, then it passes the
  transport check and reaches existing auth; eligible alternate hosts, aliases,
  case changes, trailing dots, ports, missing/duplicate Host, HTTP and forbidden
  forwarded/platform assertions reject before authentication/external calls.
  Use raw ASGI headers where an HTTP client might normalize input; do not infer
  direct TLS qualification from a synthetic HTTPS scope.

### Minimal future validation — Unit Tester only; not run by Planner

1. **Purpose/prerequisites:** from explicit working directory
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, after HN-P
   approval and HN-B handoff, use an already prepared CPython 3.13 Linux
   isolated ontology environment with locked `authority-foundation` and
   `authority-runtime` extras, including existing import dependencies.
   Do not use/migrate the hosted root `.venv`. No install, sync, native probe,
   network access or protected inputs are authorized. Missing prerequisites
   mean stop and report the environment blocker.
2. **Purpose: new Root/Boundary cases.** In that working directory run:
   `uv run --offline --no-sync --project ontology --locked --extra authority-foundation --extra authority-runtime python -m unittest discover -s ontology/contracts/authority_foundation -p 'test_af2.py' -k hostname`
   Expect every newly authored hostname test to execute and pass, not zero
   tests. Report selected count, exit result and failing test/fixed code.
3. **Purpose: protected-loader integration with synthetic inputs only.** In the
   same explicit working directory run:
   `uv run --offline --no-sync --project ontology --locked --extra authority-foundation --extra authority-runtime python -m unittest discover -s ontology/contracts/authority_foundation -p 'test_runtime.py' -k hostname`
   Expect the new loader-only hostname tests to execute and pass under existing
   network guards; no build/serve tests are selected. Report count/failures.
4. **Purpose: existing transport denial regression.** In the same explicit
   working directory run:
   `uv run --offline --no-sync --project ontology --locked --extra authority-foundation --extra authority-runtime python -m unittest discover -s ontology/contracts/authority_foundation -p 'test_af2.py' -k test_http_strict_guards_reject_before_authentication_or_external_calls`
   Expect that existing test to pass without external calls. On any failure,
   report test name and safe fixed error/environment details, never credentials
   or protected contents. Do not expand to builds/full suites or alter guards.

These are future execution instructions, not new results. No Playwright,
installation, build, cloud or full runtime/artifact suite is required by this
checkpoint; known five-minute CI timeout stays unchanged.

## Risks

- Existing regex-accepted but now invalid legacy names will fail intentionally;
  no real target compatibility is known and no protected root may be inspected.
- HTTP clients can normalize authority strings and conceal regressions; use raw
  ASGI cases and independently repinned roots, not only convenience clients.
- A syntax pass or mocked loader/TLS scope is not DNS control, certificate
  qualification, approved custody, Government residency or permission to launch.
- Broad runtime discovery includes unrelated artifact/build scenarios; keep
  this checkpoint's execution restricted to the named filters.
- All WR-I operational gaps remain; this change cannot make the production
  adapter available or qualify the Linux VM/supporting-service path.

## Open questions

1. No hostname grammar decision remains open after the independent review of
   Architect `fa4d103a`'s API §17.2 clarification. Does the independent Architect
   approve this separately authored implementation plan?
2. Can Unit Tester use the already prepared locked Linux environment without
   installation or network? If not, report the prerequisite blocker.
3. Later accountable owners and proof for DNS/TLS/Government support,
   custody/time/lifecycle and exact-target qualification remain unresolved and
   outside this offline checkpoint; none needs invention to implement syntax.

**HANDOFF:** Architect-authored API §17.2 hostname clarification: **APPROVED**.
Planner authored only this checkpoint in `docs/plan.md`; independent Architect
plan review is next, then Backend Dev implementation, separate Unit Tester
authorship/execution and independent Code Reviewer gate. No self-review of this
plan. No code/tests, runtime/protected reads in this session, tests/builds,
cloud operations, installs, evidence files or commits; unrelated dirty work
and known CI timeout preserved. Previous plan history follows unchanged except
its heading is marked historical.

---

# Historical checkpoint: Government Linux VM witness topology/DNS amendment — plan pending independent Architect review at authorship

## Goal

**2026-12-15.** Plan the minimum amendment to existing design documents for a
dedicated, separately administered **Azure Government Linux VM witness** and
**one independently approved exact bare DNS identity**, rather than the old
App Service topology/hostname restriction. The user explicitly chose Linux:
“go with linux. unless there is a need for a windows vm, always go with linux”.
Linux is the chosen design direction, not an unresolved OS choice. Windows
requires a documented requirement and a returned design decision; none is
established here.

This session authors **only `docs/plan.md`**. This plan and the proposed
normative amendment are not independently approved yet. No self-review,
implementation, provisioning, executable compatibility, readiness or live-use
approval is claimed. The user reports merged **PR #83** retained WR-I's owner
gaps; merge ancestry and deployed state are not independently verified here.
Previous approvals below retain their historical scope, not approval of this
new topology/DNS delta.

## Scope / Out of scope

**Current authorization:** plan authoring only; preserve all prior plan history
below and unrelated work. Following independent Architect plan review, the
planned authoring deliverable is a narrowly scoped amendment **within existing
files only**:

| Existing authoring path | Minimum intended design delta |
|---|---|
| `docs/adr/0006-independent-government-authority-foundation.md` | Add a dated amendment to the accepted option-3 witness hosting choice, Decision and affected Consequences: Government Linux VM replaces Government App Service for the witness only. Preserve the accepted decision/approval history and all other provider components and trust assumptions. |
| `docs/api-contract.md` | Amend §17.2 witness topology and witness DNS constraint; align §17.3's App Service-specific deployment-custodian wording without changing role exclusions; add explicit DNS/TLS/Government-compute qualification gates in §17.8. In §17.7 make only the necessary transport cross-reference/clarification for the changed witness identity, not routes, methods, schemas, statuses or errors. §2 concerns the separate ontology API boundary and is not automatically rewritten. |
| `docs/adr/0008-authority-witness-runtime.md` | Add a dated topology/DNS amendment centered on §6.4; narrowly reconcile §5's App Service decision, §6's no-amendment-selected status, affected §6.1/§6.5 entries and §2's `Root.check()` trace. Distinguish original WR-I approval from the new proposal; retain §§1–4's artifact, custody and lifecycle requirements. |
| `docs/authority-runtime.md` | After independent architecture review, align current hosting/blocker summaries and links only. Preserve historical validation/approval records and the unavailable production adapter; do not turn the guide into a schema or runnable VM deployment procedure. |

No new plan/spec/report files. The four paths above are **planned downstream
authoring paths**, not files edited in this Planner session. Do not edit
ADR 0007, infrastructure/provisioning records or earlier approvals to imply that
existing empty App Service shells are VMs or that VM resources exist.

### Required design boundary and trace

1. **Old topology versus trust invariant.** Accepted
   [ADR 0006](adr/0006-independent-government-authority-foundation.md) option 3
   and [API §17.2](api-contract.md#172-concrete-topology-and-independent-trust)
   select App Service. Read-only inspection confirms
   `ontology/authority_foundation/config.py:Root.check()` requires
   `[a-z0-9-]+\.azurewebsites\.us` for `api_host`. That suffix is an executable
   restriction inherited from the old hosting selection, not an intrinsic
   non-rollback, authentication or exact-Host trust requirement.
2. **Why the amendment is needed.** Microsoft's public
   [custom-container documentation, “Detect HTTPS session”](https://learn.microsoft.com/en-us/azure/app-service/configure-custom-container#detect-https-session)
   states that App Service terminates TLS at front ends and TLS requests do
   not reach the app. That documented front-end-termination path is incompatible
   with the unchanged requirement for actual direct ASGI TLS. Merely choosing
   Linux on App Service or binding a custom domain does not fix that mismatch.
   This public reference is a topology rationale, **not** proof of Government
   feature availability, an exhaustive platform impossibility claim or
   qualification of a particular VM/network path.
3. **Proposed DNS contract, not an allowlist expansion.** Describe one exact
   bare DNS hostname independently approved and pinned in the protected root
   for this provider on Government Linux compute. Require demonstrated DNS
   control, independently approved matching TLS certificate identity and
   separate protected TLS-key custody. A DNS suffix alone proves neither
   Government hosting nor control. No actual name, region, SKU, principals,
   DNS/certificate issuance/control mechanism or supporting-service feature
   availability is selected or invented. No wildcard admission, aliases,
   discovery, request-selected host, port suffix or host-rewrite workaround.
   Government placement of compute **and every supporting resource/service**
   must be established separately; commercial-Azure fallback is forbidden.
4. **Unchanged transport and authority.** Actual TLS ≥1.2 terminates at the
   ASGI server with actual HTTPS scheme and exact bare Host equality.
   `ontology/authority_foundation/api.py:Boundary._prepare` remains the source
   trace for exact Host, duplicate/header bounds and forbidden headers.
   No forwarded/proxy/platform-identity trust, scheme rewriting, opportunistic
   header stripping, proxy TLS termination substitute, browser/CORS or auth
   bypass is proposed. Human bearer validation and certificate-backed human
   OBO remain mandatory; Government endpoint/audience/scope pins, including the
   existing shared Storage OAuth audience, are otherwise unchanged.
5. **Unchanged independent obligations.** Preserve every U-S/R/O/H/T/N owner
   gap and WR-I seam/binding: independently authenticated custody/current keys;
   qualified SYSTEM UTC uncertainty ≤1s and bounded synchronous calls;
   consume-before-latch, post-claim checks and pre-listener refusal;
   cross-host/clone/restore/process-death single-use exclusion; independent
   idle/death/uncertain-cleanup ingress quarantine; independently authenticated
   durable genesis retention outside both SQL restore domains; and one active
   launch with **no authority-serving restart/failover**, retry/refund/latch reset
   or inference of recovery from an idle head. A VM, local latch, ordinary Blob
   acknowledgement or capacity-one setting establishes none of these.
6. **Explicit executable gap.** The proposed DNS contract would permit an
   independently approved non-App-Service identity; **unchanged `Root.check()`
   still rejects a nonmatching hostname**. Documentation cannot enable it.
   Record a separately authorized future validation/implementation dependency,
   not permission to change the regex, root/config/schema, binding format,
   loader, launcher or tests now. `platform-custody-v1` remains unavailable.

**Excluded:** application/runtime/adapter/config/schema/code/test changes;
installation, builds, test or validation execution; known CI-timeout work;
protected configuration/evidence/credential/certificate/key reads; cloud
queries or operations; VM/DNS/TLS resource provisioning or configuration;
grants, consent, SQL/DDL/DeploymentPin writes, roots/signatures, deployment,
launch, genesis, recovery and ontology/I2 activation. No
`validation-results.json` writes, replacement evidence writes or access
workarounds. No synchronization, reset, cleanup, staging, commits or pushes.
Public documentation reads do not authorize any commands shown in those pages.

## Tasks

Owner agents below are responsibility assignments, not invocations or approvals.
All review/acceptance here is document inspection only; no scenarios run.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| LVM-P | Independently review this plan and its exact authorization boundary. | Architect, independent of plan author | User's Linux/design-only direction | **Given** this plan and retained history, **when** Architect reviews, **then** return APPROVED or numbered CHANGES REQUESTED, checking Linux is selected, all resources/services remain Government, only existing authoring paths are named, and no implementation/live permission or self-review is inferred. |
| LVM-A | Author the dated topology/DNS decision in existing ADR 0006. | Architect | LVM-P approved | **Given** the accepted App Service decision, **when** the amendment is authored, **then** it selects the dedicated Government Linux VM design direction and one independently approved bare DNS identity, states Windows requires a documented need, preserves original approval history and all non-hosting provider components, and selects no real target or invented mechanism/support claim. |
| LVM-C | Trace the precise normative delta through API §17.2 and related custody/transport/gates. | Architect | LVM-A | **Given** the proposed topology/DNS rule, **when** §17.2, affected §17.3/§17.7/§17.8 wording is aligned, **then** DNS control and approved matching TLS identity are explicit later gates; exact Host/direct ASGI TLS, auth/OBO, role exclusions and Government pins remain intact; no API/schema expansion or unrelated §2 rewrite appears. |
| LVM-W | Reconcile ADR 0008 §6.4 and only its affected hosting/status/source traces. | Architect | LVM-A, LVM-C | **Given** merged WR-I design retains owner gaps, **when** the matrix/register/scenarios and affected §§2/5/6 text are amended, **then** App Service front-end termination is distinguished from the selected Linux VM direction, the public reference is not Government support proof, every U-S/R/O/H/T/N gap survives, and unchanged `Root.check()` rejection is explicitly a future executable gap rather than a relaxed invariant already implemented. |
| LVM-B | Bound backend work to documentation and identify future dependency only. | Architect; future backend implementer unassigned | LVM-C, LVM-W | **Given** `ontology/authority_foundation/` and `ontology/authority_runtime/` are reference-only, **when** the design traces Root and Boundary, **then** it describes exact identity pinning without editing either module, config/schema/loader/launcher or bindings; separate reviewed authorization remains necessary before any implementation/production registration. Hosted `foundry/service/`, `foundry/agents/` and `foundry/tools/` remain unchanged. |
| LVM-F | Preserve isolated and hosted frontend/API separation. | Architect; no frontend implementer assigned | LVM-P | **Given** no UI or hosted-app requirement exists, **when** scope is recorded, **then** `ontology/web/src/`, `ontology/api/` and supporting ontology/I2 modules and `foundry/service/web/src/` remain unchanged; no replacement `frontend/` or `backend/` tree or hosted-app migration is planned. `fabric/notebooks/` and `infra/bicep/` are also unchanged. |
| LVM-T | Specify later pass/refuse cases in existing ADR text only. | Architect | LVM-C, LVM-W | **Given** no test execution or test authoring is authorized, **when** future acceptance is described, **then** missing/unapproved DNS control, TLS-name mismatch, wrong/duplicate/ported Host, HTTP/forwarded assertions, unknown Government support, clock/custody loss, concurrent/clone/restart launch, lost consumption/retention acknowledgement and uncertain cleanup all refuse or quarantine without reopening. Identify existing `ontology/contracts/authority_foundation/` network-blocked `unittest` validation only for separately authorized implementation; it cannot prove real hosting/control. Repository Playwright suites for `ontology/web/` and `foundry/service/web/` are not applicable to this docs-only change and do not run. |
| LVM-R | Independently review Architect-authored amendment, not this Planner's plan. | Independent Planner reviewing Architect output only | LVM-A, LVM-C, LVM-W, LVM-B, LVM-F, LVM-T | **Given** the bounded existing-doc delta, **when** independent architecture review occurs, **then** return APPROVED or numbered CHANGES REQUESTED covering cross-document traceability, DNS/TLS approval, unchanged trust/failure obligations, history, executable-gap honesty and Government-support gaps. Approval is design-only; no readiness/target-qualification claim or closed owner gap follows. |
| LVM-D | Align existing runtime-guide current status after architecture review. | Documentation author; independent Architect reviewer | LVM-R approved | **Given** the reviewed amendment, **when** the guide is narrowly aligned, **then** it links to the dated decision, distinguishes proposed Linux VM/DNS contract from unchanged executable validation, retains unavailable-adapter and all operational blockers, and preserves historical results without a new pass/readiness claim. |
| LVM-H | Return blockers and bounded deliverables for independent handoff. | Planner now; Architect/Docs author at their checkpoints | LVM-P pending now; later LVM-R/LVM-D as applicable | **Given** a checkpoint handoff, **when** its status is reported, **then** it identifies only actual authored paths and independent reviews received, preserves unrelated work/history, and states no tests/install/cloud/protected reads/evidence writes/commits or CI-timeout change occurred; implementation, qualification, provisioning, launch and genesis remain separately blocked. |

## Risks

- **Executable incompatibility remains:** design approval cannot make an
  approved non-App-Service DNS name pass current `Root.check()`. Any later
  validator change needs its own scope, review and network-blocked tests.
- **Linux VM is necessary direction, not sufficient trust:** host maintenance,
  reboot, backup/clone/restore, filesystem durability and ingress behavior
  might violate exclusion/quarantine/no-authority-serving-restart requirements.
  No supervisor, platform feature or external enforcement mechanism is assumed.
- **DNS/certificate independence is unestablished:** DNS control and matching
  TLS identity must compose with deployment/key custody and current approval,
  not merely name syntax or a valid certificate.
- **All Government support and owner gaps remain blockers:** no actual
  compute/network/DNS/certificate/time/storage/custody mechanism is qualified.
  Generic public docs and previous resource shells close none of AF3.
- **Documentation drift:** earlier “no amendment selected” and App Service
  statements need narrowly dated reconciliation, not erasure of history or
  retroactive extension of PR #83/WR-I approvals.

## Open questions

1. Which accountable Government platform, Security and DNS/TLS custodians will
   later supply safe descriptions/references establishing DNS control,
   approval, matching certificate identity, role exclusions and Government
   placement of every supporting service? Do not retrieve protected records.
2. What existing independent mechanisms meet U-S/R/O/T and the VM-specific U-H
   obligations, including maintenance/death fencing and non-reopening restart?
   Missing mechanisms remain blockers, not implementation choices in this task.
3. Which applicable Government support references and later exact-target proof
   will establish the unchanged ASGI TLS/Host/header path, native/CA profile,
   durable exclusive state and qualified system time? No region/SKU selection
   or feature availability is inferred.
4. After design approval, who will seek separate authorization for the
   `Root.check()`/runtime validation gap and later qualification? Neither that
   work nor provisioning/launch/genesis is authorized by this amendment.

**HANDOFF:** Planner authored only this current checkpoint in `docs/plan.md`;
the prior checkpoint and all following history are retained below. Return to
an **independent Architect** for APPROVED / numbered CHANGES REQUESTED on this
plan before downstream existing-doc authoring. No self-review performed.
Linux VM is selected as design direction only; DNS/TLS approvals, all WR-I
owner gaps, executable compatibility and operational gates remain unresolved.
No tests, installs, protected reads, cloud operations, evidence writes,
commits or CI-timeout changes were performed.

---

# Historical checkpoint: WR-I trusted-integration / hosting — plan and architecture independently approved; operationally blocked

## Goal

**2026-12-15.** Plan the user-approved next **trusted-integration/hosting
DESIGN-ONLY** checkpoint under WR-I. Architect `wri-architect` independently
approved this plan before architecture authoring, as relayed by the delivery
lead. Planner `a59b5137` independently APPROVED Architect-authored ADR 0008 §6
with no material findings, then confirmed the original Architect's final
approval/status wording. These approvals cover design documentation only.
This status-only plan reconciliation awaits the **same Architect's independent
review**; Planner does not approve their own plan changes.
This is a new bounded authorization,
not a continuation of the historical implementation permission below.
Planner authors this plan; no self-review or approval of this plan is claimed.

User-supplied baseline: **PR #82 merged the offline runtime**; **PR #81
provisioned empty resource shells, not launch**. Git ancestry and deployed
state are not independently verified here. The CI timeout is intentionally
untouched. The inspected [runtime guide](authority-runtime.md) describes the
production adapter as unavailable and retained construction/testing as
synthetic/offline, not package-complete or target-qualified. No new test result,
TLS handshake, native-runtime reconciliation or operational approval is claimed.

The trusted boundary remains [ADR 0008 §§4–5](adr/0008-authority-witness-runtime.md),
[ADR 0006](adr/0006-independent-government-authority-foundation.md) and
[API contract §17](api-contract.md#17-proposed--independent-government-authority-foundation).
Architecture review cannot manufacture missing independently controlled
mechanisms or establish direct-TLS compatibility with Government App Service.

## Scope / Out of scope

**This authoring session:** edit only `docs/plan.md`, preserving all existing
history and unrelated dirty work. Read only repository instructions, the
existing plan/runtime guide and directly referenced architecture. Do not fetch
protected configuration, local evidence, credentials, certificates or keys.
Do not synchronize, reset, clean, stage, commit or push.

**Approved design deliverable — authored and independently reviewed:** one
narrow WR-I integration/hosting addendum **in existing
`docs/adr/0008-authority-witness-runtime.md`, §6**, with only necessary
alignment of §§4–5. Its approved scope remains:

1. A verified-fact / owner-attested-but-unqualified / proposed-option / unresolved
   decision register, identifying owner, non-sensitive source reference,
   applicability and remaining qualification for every claimed capability.
   No actual protected bindings or evidence contents belong in public docs.
2. A responsibility and trust-boundary map for existing external mechanisms,
   mapped to `LaunchBinding` and each existing `TrustedRuntime` seam. Define
   authenticated provenance, binding completeness, freshness/revocation/replay
   rules, timing bounds, failure/uncertainty behavior, resource ownership and
   shutdown semantics. This is a contract description, not adapter code or a
   newly invented authority service/protocol.
3. Startup/continuing-custody/idle-loss/shutdown and process-death sequences,
   including ambiguous launch consumption, latch failure, stale keys/time,
   retention acknowledgement loss and uncertain native cleanup. Preserve
   consume-before-latch, post-claim checks, pre-listener refusal and quarantine;
   never refund, retry, reset a latch or infer recovery from an idle head.
4. A hosting decision matrix tracing real TLS termination, ASGI scheme, exact
   bare Host, all injected/forbidden headers, ingress fencing, durable state,
   lifecycle/restarts/clones/restores and runtime/native/CA prerequisites.
   Distinguish documented platform support from later exact-target proof.
   Supported direct TLS on the selected App Service is an **unresolved
   candidate**, not an assertion. A transport/hosting amendment is a separate
   proposed option requiring explicit review, not permission to move hosting,
   trust proxy headers, rewrite scheme or weaken `Boundary`.
5. A blocker/owner/dependency register and proposed later qualification
   scenarios, required approvals and pass/refuse outcomes, without executing
   qualification or producing evidence artifacts.

**Conditional documentation only:** if a proposed option changes a normative
topology, trust or interface rule, Architect identifies exact proposed edits to
`docs/adr/0006-independent-government-authority-foundation.md` and
`docs/api-contract.md` (§17.2 topology, §17.3 custody, §17.8 gates; §17.7 only
if an actual HTTP contract change is proposed). The approved addendum selects
no normative API/topology change; `docs/api-contract.md` remains unchanged.
Unchanged rules are referenced, not duplicated. Independent design review is
complete; narrowly aligning the blocker/status summary in `docs/authority-runtime.md`
and independent Architect review of that guide remain pending confirmation;
it remains an operator guide, not another schema. No other specs/notes are
planned, and none of these other documents are edited in this reconciliation.

**Excluded throughout this checkpoint:** runtime/adapter implementation,
packaging/builds, test code or execution, installs, CI/timeout changes,
protected-input access, identity/grants/consent/key changes, cloud queries,
provisioning/deployment/start/stop, live qualification, SQL/DDL/DeploymentPin
writes, root/approval/signature generation, genesis, recovery and ontology/I2
activation. Do not create `validation-results.json` **or any replacement
evidence file/report**. Owner facts are requested as non-sensitive descriptions
and references, not permission to retrieve their underlying protected records.

## Tasks

Acceptance criteria below retain their approved wording. Current status:

- **WR-I-P complete:** Architect independently approved the original plan.
  This status-only reconciliation still requires that Architect's review.
- **WR-I-A/V complete for design documentation:** Architect authored ADR 0008
  §6 with explicit missing-fact entries and proposed later acceptance scenarios;
  no scenarios were executed.
- **WR-I-AR complete:** independent Planner APPROVED the architecture with no
  material findings and confirmed the Architect-authored approval/status update.
- **WR-I-S/RC/O/H pending:** no owner facts or mechanisms are established by
  those approvals; all ADR §6 U-S/R/O/H/T/N blockers remain open.
- **WR-I-D pending confirmation:** bounded guide alignment may proceed, but
  neither its completion nor independent Architect approval is claimed here.
- **WR-I-BOUND ongoing:** documentation-only scope and preservation requirements
  remain in force. Implementation, target qualification/AF3, deployment, launch
  and genesis are not completed or authorized by design approval.

Owner agents remain responsibility assignments; this reconciliation invokes none.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| WR-I-P | Independently review this plan before any architecture authoring. | Architect | User design-only authorization | **Given** this plan and the existing boundary, **when** Architect reviews, **then** APPROVED or numbered CHANGES REQUESTED is returned, with design-only limits and deliverable paths checked; plan authorship is not self-approval. |
| WR-I-S | Obtain Security/signing-custodian facts, without protected-input retrieval. | Security owners; Architect records gaps | WR-I-P approval | **Given** no selected production mechanism, **when** facts are supplied, **then** they name existing independent control and authenticated local interface, approval/role separation, exact build/profile/envelope/root/epoch/process/state/TLS bindings, complete current human JWT set and exact-version checkpoint/approval-key acceptability; freshness, revocation, rollback/replay protection and bounded unavailable behavior are specified or each absence remains a named blocker. Two client credentials and separate TLS custody/noncircular mounts are described without exposing material or changing identity. |
| WR-I-RC | Obtain independent-retention and records-custody facts. | Records/Recovery and immutable-record owners | WR-I-P approval | **Given** `retain_genesis` and the existing non-rollback boundary, **when** Records responds, **then** the existing mechanism, independence outside both SQL restore domains, canonical checkpoint/root binding, authenticated durable acknowledgement, retention/operating interval, holds/residency and custody exclusions are stated or blocked. Timeout, lost acknowledgement or unverifiable retention stays uncertain/fenced; FileAudit, a local file or ordinary Blob-write acknowledgement is not promoted to independent retention. Full current immutable inventory remains an AF3 obligation. |
| WR-I-O | Obtain Operations launch-exclusion and quarantine facts. | Operations owners with platform owners | WR-I-P approval | **Given** local latch exclusion is insufficient, **when** the design is assessed, **then** owners identify existing durable single-use authorization and one-active-launch enforcement across hosts/clones/restores/process death, lost-ack consumption, persistent latch/audit parent protection, independent ingress closure during idle trust loss or uncertain cleanup, and non-reopening shutdown behavior. No authority-serving restart/failover, retry/refund/reset or workload-identity SQL polling is introduced; unenforceable guarantees remain blockers. |
| WR-I-H | Obtain platform/time/hosting facts and classify options without claiming compatibility. | Government platform/time owners; Architect | WR-I-P approval; Security/Operations coordination | **Given** ADR 0008 requires direct ASGI TLS and exact bare protected Host, **when** hosting is assessed, **then** owners provide applicable support references for the actual TLS/scheme/Host/header path, ingress/lifecycle controls, durable exclusive filesystem and protected mounts, plus CPython 3.13 Linux x86-64/native Driver 18/CA prerequisites. Qualified system UTC uncertainty ≤1s must cover JWT/token/Blob/certificate/TLS/Budget uses, detect steps/staleness and meet ≤1s synchronous custody/time call bounds. Missing facts or later target proof are explicit blockers; no generic platform reference or capacity-one setting attests compatibility. |
| WR-I-A | Author the five-part ADR 0008 §6 addendum and only necessary normative deltas. | Architect | WR-I-P approval; WR-I-S/RC/O/H responses or explicit missing-fact entries | **Given** owner responses and unresolved choices, **when** the addendum is authored, **then** each existing trusted seam and launch/idle/failure path is mapped to a named existing mechanism or a blocking gap, with fact/option/qualification status explicit. Unsupported App Service paths trigger an unapproved amendment option or blocked decision, not a guessed mechanism. Conditional ADR 0006/API edits identify precise changed rules and preserve all other provider/currentness/identity gates. A blocked design may be delivered without selecting or fabricating a mechanism. |
| WR-I-V | Specify acceptance scenarios by document inspection only; no test/evidence authoring or execution. | Architect; independent Planner checks Architect output | WR-I-A | **Given** the proposed design, **when** review traces adverse cases, **then** missing/stale/replayed custody, key/time loss, clone/restart, lost launch/retention acknowledgement, latch/audit failure, idle ingress loss, TLS/Host/header mismatch and uncertain cleanup each have an owner, fail-closed outcome and later qualification gate. Existing ontology authority-foundation `unittest` validation is identified for any separately authorized implementation; it cannot prove hosting/trust. No unittest, Playwright, build, Bicep or live check runs now. |
| WR-I-AR | Independently review Architect-authored addendum and conditional contract deltas. | Planner reviews Architect output only | WR-I-A/V | **Given** the authored architecture, **when** Planner reviews, **then** APPROVED or numbered CHANGES REQUESTED addresses traceability, trust independence, finite seams/time bounds, failure/quarantine and unverified hosting claims. APPROVED with explicit blockers approves design documentation only; unavailable production registration and launch gates remain closed. This is neither review of Planner's own plan nor operational acceptance. |
| WR-I-D | Align existing runtime-guide status only after design review. | Documentation author; Architect independently reviews guide changes | WR-I-AR approval | **Given** reviewed decisions and remaining blockers, **when** the guide is aligned, **then** it links to the normative addendum, distinguishes merged offline runtime from target-qualified/authorized operation and preserves historical results without claiming a new pass, package completeness or launch. No validation/evidence file or replacement report is created. |
| WR-I-BOUND | Preserve frontend/backend/test/infrastructure boundaries and unrelated work. | Architect and documentation author; independent reviewer | All WR-I tasks | **Given** this documentation-only checkpoint, **when** the scoped change inventory is reviewed, **then** no application/test edits exist: `ontology/authority_runtime/` and `ontology/authority_foundation/` are reference-only; `ontology/web/src/`, `ontology/api/` and supporting ontology/I2 modules, `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`, `foundry/tools/`, `fabric/notebooks/` and `infra/bicep/` are unchanged by this work. Existing dirty files are preserved, no replacement frontend/backend tree is planned, and CI timeout remains untouched. |

## Risks

- Owners may have no existing authenticated local mechanism meeting the finite
  seams, timing and independence requirements. The correct deliverable is a
  blocked design with precise missing facts, not a fabricated trust source.
- App Service may not support the required direct-TLS/Host/header and
  persistent exclusion/no-authority-serving-restart model. A different option
  needs separately reviewed normative amendments and later authorization.
- Security, Records, Operations and platform controls must compose across
  launch and continuing custody. Independent-looking labels, hash equality,
  configured clock error or old signatures do not establish that composition.
- Public support references and owner descriptions do not qualify an exact
  protected deployment. Synthetic tests, PR #82 and #81 cannot close AF3,
  native/CA, immutable-inventory, identity or final-genesis obligations.
- Historical implementation permission and instructions below could be
  mistaken for current authority. They are retained history only; this
  design-only checkpoint governs current work.

## Open questions

1. Which named owners can supply the non-sensitive WR-I-S/RC/O/H facts, and
   which facts are unknown versus owner-attested but still unqualified?
2. Does an existing independent authenticated local custody/exclusion channel
   meet all bindings, revocation/freshness and ≤1s call bounds without discovery
   inside Budget? If not, what narrow design decision must return to the user?
3. Can system-clock qualification cover every actual time consumer? If not,
   is a separately reviewed internal time-injection amendment necessary?
4. Can the selected Government App Service preserve actual TLS, exact Host,
   forbidden-header rejection, idle ingress fencing and persistent exclusion?
   If not, which transport/hosting amendment should be proposed for review,
   without treating its proposal as authorization?
5. Who independently authenticates durable genesis retention and launch
   consumption after lost acknowledgement, and who keeps ingress fenced after
   process death/uncertain native closure? Missing answers block registration
   and launch despite the addendum's completed design review.

**HANDOFF:** Only the current WR-I checkpoint's status metadata in `docs/plan.md`
is reconciled; approved normative scope, criteria and all following history
are preserved. Original plan approval by Architect and independent Planner
approval/final status confirmation of Architect-authored ADR §6 are complete.
Return these status-only plan changes to the **same Architect** for independent
APPROVED / CHANGES REQUESTED; no Planner self-review is claimed. Bounded guide
alignment and its independent Architect review remain pending confirmation.
Owner facts, production integration, implementation and AF3 remain unresolved.
No code/tests/builds,
protected-input access, installs, cloud/identity/deployment/live qualification,
evidence files, commits, pushes or self-review performed or authorized here.
All production adapter registration, launch and genesis remain blocked.

---

# Historical checkpoint: real witness runtime package and fail-closed launcher — offline implementation authorized; launch blocked

## Goal

**2026-12-15.** Deliver an actual separately deployable authority witness package
and executable launcher, using the existing real provider/transports, not another
mock-only preparation library. The user authorizes **offline implementation,
build and network-blocked tests only**. This Planner follow-up corrects only
this current checkpoint in `docs/plan.md`; all historical sections remain intact.
Planner independently reviewed Architect-authored
[ADR 0008](adr/0008-authority-witness-runtime.md): **APPROVED** for offline
implementation/build/test design, not launch or operational completeness.
Architect must independently review these plan corrections; no self-review
or implementation approval is claimed.

Baseline: user reports **PR #81 merged at `3461229`**. The current infrastructure
guide and [provisioning record](testing-and-validation.md#empty-authority-resource-provisioning--2026-12-15)
record successful empty-shell creation and independent management-state
verification, **not** provider deployment or AF3 qualification. This session
does not independently verify Git ancestry or read restricted provisioning
evidence. Source/worktree may be stale or dirty: preserve all existing work;
do not synchronize, reset, clean, stage or commit it.

[Contract §17](api-contract.md#17-proposed--independent-government-authority-foundation),
[ADR 0006](adr/0006-independent-government-authority-foundation.md),
[ADR 0007](adr/0007-authority-provisioning-only-bicep.md) and the historical AF3
checkpoint remain the gates. Buildability, deployment approval, authorized
launch, fixture qualification and final genesis are **different milestones**.

## Scope / Out of scope

**In scope for subsequent implementers:** a minimal separate
`ontology/authority_runtime/` distribution/launcher, explicit finite file
configuration, real assembly, trusted custody interfaces, offline packaging,
independently authored tests and narrowly necessary design/operational docs.
Keep `ontology/pyproject.toml` uv-managed and `package=false`; do not turn the
whole ontology workspace into a hosted service. Reuse its dependency/lock
patterns. The `authority-foundation` extra contains FastAPI/Pydantic, HTTPX,
cryptography, PyJWT and pyodbc; **uvicorn is currently in the separate `api`
extra**, not the authority extra. Native ODBC Driver 18 and Linux filesystem
semantics are runtime prerequisites, not Python dependency guarantees.

**Selected artifact (ADR 0008 §1):** `authority-witness.pyz`, an allowlisted
Python ZIP application with exactly the specified launcher/runtime/foundation
module inventory, plus hash-locked `requirements-runtime.txt`, safe
`build-manifest.json`, synthetic path-only `deployment.example.json` and blocked-
launch/prerequisite documentation. No repository-wide upload/context. The ZIP
must work outside the checkout without `sys.path` edits or imports of `ontology`,
using separately preprovisioned **CPython 3.13 / Linux x86-64** with recorded
patch level, Python dependency closure, unixODBC, Microsoft ODBC Driver 18,
native shared-library closure and approved CA bundle versions/hashes.
This is not a self-contained OS/native image. **No container work is in scope.**
Add only a bounded `authority-runtime` uvicorn extra, preserving existing extras
and virtual project settings; derive the selected authority-foundation plus
uvicorn closure from the reviewed lock (currently uvicorn 0.56.0), not the
whole multi-extra environment. No index access, startup install or native build.

The ADR is the self-contained **normative configuration and runtime design**.
`docs/authority-runtime.md` is a later operator guide, not a second schema or a
WR-0 prerequisite. Missing production integration does not prevent offline
archive construction or synthetic testing. A release supported by actual
build/profile evidence is **package-complete/launch-blocked**, never operationally
complete while the reviewed integration/hosting decisions remain absent.

**Excluded:** frontend work, cloud/credential/private-key reads, actual API
operation, deployment/start/stop/network changes, identity/grants/consent,
retention/key operations, journal DDL/DeploymentPin writes, root/approval/
signature generation, genesis requests, recovery/reopening tools and all
ontology operations/I2 changes. No installs except declared manifests or
genuinely missing tools in the later offline build environment; missing cached
dependencies/base tooling are blockers, not permission for network access.
No commands, builds, tests, self-review, cloud calls, commits or delegation in
this Planner session.

### Real assembly and new contract decisions

- `api.create_app(*, enabled=False, provider=None)` is a factory, **not** a
  runnable deployment. Enabled lifespan calls `Provider.start()`/`stop()`;
  `start()` checks `Root`, requires an established genesis pin and consumes
  `StartupGate.claim()`. Construction alone does not check the clock or all
  continuing custody facts. Launcher must validate those before any listener
  can serve; lifespan failures must exit nonzero without ready output.
- Assemble `Root`/`PublicKey`/two `CertificateClient` objects,
  `StartupGate(latch, authorize_launch, custody_current, retain_genesis)`,
  qualified `clock() -> (UTC datetime, maximum error seconds)`, `FileAudit(path)`
  and `Provider(root=..., clock=..., startup_gate=..., audit=..., mode=...)`.
  Production assembly retains real `Session(root, budget, human)` and
  `authenticate`; test injection must not become a config-selectable bypass.
  Session creates request-owned HTTP/token/Blob/Key Vault clients and delegated
  SQL connections, so “offline build” must never open a session or probe services.
- Implement ADR 0008 §2's versioned, bounded, extra-forbid JSON **deployment
  envelope**, not a new HTTP API: `authority-witness.pyz --config ABSOLUTE_FILE`;
  explicit genesis/established selection
  with no serving default; root manifest plus independently retained expected
  hash, exact public verification pins/human JWT key set and fingerprints;
  separate certificate and private-key **FILE references** for the two clients;
  latch/audit paths; finite direct-TLS settings and the reserved
  `platform-custody-v1` identifier. This identifier has **no registered production
  adapter**; the default CLI rejects it as `trusted-integration-unavailable`
  before listener creation. No inline credentials, secrets in arguments/logs, implicit env,
  default identity chains, discovery, URL-fetched config, arbitrary import/
  Python plugin loading, request-selected settings or fallback. Validate file
  bounds, duplicate keys, path traversal/symlinks, file type/ownership/mode and
  stable reads; never bundle actual private material. Root hash consistency is
  not independent root approval.
- Preserve exhaustive `Root.check()` pins, five distinct cryptographic
  identities, external genesis retention, full currentness/protocol/bounds,
  `Budget`, audit durability and request/release/delivery quarantine checks.
  Established mode requires independently retained genesis; genesis mode only
  exposes the existing approved ceremony route, never seeds or invokes it.
  No API route/response change is planned. ADR 0008 supplies the complete
  deployment-envelope design; amend §17 only if an actual new normative
  interface is identified, without redefining currentness or approval rules.
- Startup validates runtime/files/Root and authenticated current build/root/
  approval/key bindings, including complete current human JWT keys and exact-
  version checkpoint/approval key acceptability. Qualified time must cover the
  **system clock** used by PyJWT, token assertions, Blob dates, certificates and
  TLS, not just an injected Budget clock. Perform a durable append/fsync
  FileAudit preflight and TLS validation, then enter the enabled lifespan once.
  External launch authorization is consumed before the local latch; after
  claim, recheck continuing custody and Budget/operating window before listener
  creation. Idle trust-loss monitoring closes admission/quarantines as well.
  An outer `finally` covers partial lifespan startup and shutdown, invokes
  `Provider.stop()` and disposes trusted integration resources even on startup
  failure; never invent `FileAudit.close()`, refund launch or clear the latch.
  Failed gates/startup/TLS/bind suppress ready output and return nonzero with
  fixed redacted codes, even if the server would otherwise return normally.
- Launcher fixes one worker, no reload/process manager/retry/automatic restart,
  no proxy-header trust, no access/unsafe exception logging, and bounded server
  settings per ADR 0008 §3. The real path uses **direct TLS at ASGI** and exact
  bare protected Host. App Service TLS termination, injected headers and
  persistent no-restart/exclusion compatibility remain an explicit reviewed
  integration decision, not an implementation assumption. Do not
  trust forwarded identity/scheme headers or relax `Boundary` to make it run.
  Any TLS credential is a separately approved file reference, never generated.
  Stop/quarantine and failed startup cannot clear the persistent latch.
- ADR 0008 §4 defines finite non-CLI trusted seams, not an implemented trust
  source. Security/Records/Operations/platform owners must select existing
  independently controlled integration, current-key evidence, qualified system
  time, external launch exclusion/ingress enforcement and independent genesis
  retention in a reviewed addendum before any production adapter registration.
  Stubs raise unavailable. Independent tests may inject typed trusted doubles
  only through non-CLI seams; no mock service, true callbacks, signed local
  permit, arbitrary plugin or new cloud service fills these missing facts.

## Tasks

All criteria are proposed exit conditions, not completed results. Owner names
assign future responsibility only; no agents are invoked by this plan.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| WR-0 | Independently review Architect ADR 0008 and obtain Architect review of these plan corrections; use the ADR alone for normative configuration. | Planner reviews Architect ADR only; Architect reviews plan | User authorization; inspected real interfaces | **Given** §17 and real interfaces, **when** ADR review is reported, **then** the decision is APPROVED (reported here) for offline design only; ZIP/native profile, fail-closed absence of trust, startup ordering and unresolved integration/hosting are explicit. **Given** the corrected plan, **when** Architect reviews it, **then** approval or concrete changes requested precedes implementation; no Planner self-review or operator-guide prerequisite. |
| WR-I | Obtain narrow trusted-integration and App Service compatibility addendum; no adapter implementation guessed in its absence. | Security/Records/Operations/platform owners; Architect authors and Planner independently reviews design | WR-0; externally supplied mechanism/hosting decisions | **Given** no current production mechanism, **when** offline work ships, **then** registered adapters remain absent and CLI fails before listener. **Given** a later proposed integration, **when** reviewed, **then** current keys, system-clock qualification, cross-host durable launch exclusion, idle ingress quarantine, independent genesis retention and actual TLS/Host/header/persistent-no-restart compatibility are specified and evidenced before registration; otherwise launch remains blocked. This is not a prerequisite for synthetic tests or archive construction. |
| WR-B1 | Implement bounded configuration/file readers and real assembly in `ontology/authority_runtime/{config,assembly,custody}.py` per ADR §§2–4. | Backend implementer | WR-0 plan approval | **Given** synthetic protected files and non-CLI injected trusted doubles, **when** parsed/assembled, **then** complete pins, credential separation and mode are validated without Session/network/native connection. **Given** ordinary CLI configuration, **when** no production adapter exists, **then** it refuses with fixed redacted unavailable status; hashes/old signatures/clock callbacks never establish current key or system-clock trust. Real provider/authentication/Session remain the defaults without production dependency overrides. |
| WR-B2 | Implement `ontology/authority_runtime/{__main__,launcher}.py` and only narrowly necessary lifecycle integration; preserve provider wire contracts. | Backend implementer | WR-B1; WR-0 | **Given** missing/stale custody/current keys/system-clock qualification, audit durability, window or launch authority, **when** startup runs, **then** no listener or ready output occurs and exit is nonzero. **Given** synthetic trusted doubles through non-CLI seams, **when** real enabled lifespan runs, **then** audit append/fsync and TLS preflight precede external authorization/local latch, post-claim custody/Budget checks precede bind, and outer-finally cleanup covers partial start/bind/cancellation/shutdown without refund or latch deletion. Idle quarantine closes admission; real direct-TLS server settings match ADR §3. No genesis/API request is submitted. |
| WR-P | Add allowlisted `ontology/authority_runtime/build.py`, release siblings and necessary ontology manifest/lock edits only. | Backend/build implementer | WR-0; WR-B1/B2 | **Given** explicit recorded native-profile input and reviewed source/lock, **when** the standard-library-only offline builder runs, **then** exact ADR ZIP inventory and selected hash-locked closure are emitted, profile/source/recipe/archive/dependency hashes bind actual bytes, and missing/extra/symlinked inputs fail. **Given** synthetic profiles in isolated tests, **when** an archive is constructed, **then** results are marked synthetic, not actual host/runtime validation. No dependency imports/install, live trust qualification or service launch is needed to construct the archive; missing actual cached/native facts block release validation/completeness claims, not synthetic construction. |
| WR-T | Independently author `ontology/contracts/authority_foundation/test_runtime.py` and focused archive/config/startup failure tests. | UnitTester (not implementation author) | WR-0; WR-B1/B2/P interfaces | **Given** synthetic keys/files/profile/trust doubles and globally blocked sockets/network/token/native connections, **when** real loader/assembly/lifespan/direct-TLS setup is exercised outside checkout, **then** tests cover malformed/unknown/oversized config, path attacks/pins, unavailable CLI integration, stale/current-key and system-clock loss, audit write/fsync failures, post-claim custody/window failures, partial-start/bind/TLS failure cleanup/nonzero, idle quarantine, persistent latches and uncertain retention/release. Mock server/socket/external boundaries, not assembly/gates. Assert SSL-context/server configuration but do not claim a TLS handshake, actual ODBC/CA/host support or production trust from doubles; existing AF2 regressions pass. |
| WR-R | Independently review implementation, packaging, selected lock closure and independently authored tests. | CodeReviewer | WR-B1/B2/P/T | **Given** scoped inventory and offline evidence, **when** reviewed, **then** package isolation, real assembly/direct-TLS setup, no pre-gate listener, cleanup, Government audiences, current-key/system-clock obligations and absence of mock/plugin/default-chain bypass are approved or concrete changes requested. Missing actual profile/cache/native evidence stays a blocker; synthetic success never approves hosting or trusted integration. |
| WR-D | Write later `docs/authority-runtime.md` operator guide and update observed build/test status in validation documentation; no infrastructure implementation. | Documentation author; Architect independently reviews docs | WR-T/R; actual offline evidence | **Given** observed results only, **when** documented, **then** exact build/profile prerequisites, actual versus synthetic evidence and missing cached/native facts are recorded, ADR remains normative, and package-complete/launch-blocked is distinct from operational/deployed/qualified/authorized/genesis. Preserve historical provisioning/AF3 evidence and do not invent commands executed, counts or approvals. |
| WR-FE | No frontend/local API/hosted/data/I2 work; verify scope only. | Backend implementer; CodeReviewer boundary check | All tasks | **Given** the isolated artifact scope, **when** changes are inventoried, **then** `ontology/web/src/`, `ontology/api/`, I2 modules, `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`, `foundry/tools/`, `fabric/notebooks/` and `infra/bicep/` remain unchanged; no replacement frontend/backend tree or Playwright expansion is introduced. |

### Smallest offline validation handoff — proposed, not executed

All steps use `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites: Architect approval of this corrected plan. These are future
executor instructions, **not commands executed or tests requested now**.
Archive construction needs an already available CPython 3.13 standard library,
the allowlisted source, `ontology/pyproject.toml`, `ontology/uv.lock`, builder
recipe and explicit profile JSON. The builder uses standard-library ZIP/hash/
JSON/TOML facilities only: no uv export, pip, packaging framework, dependency
import, native probe or cached wheel is needed merely to construct ZIP bytes.
Python tests additionally need existing uv and an already synchronized locked
ontology environment with `authority-foundation` and `authority-runtime` extras.
Do not sync/install by default; absent prerequisites are recorded, never fetched.

1. **Existing affected-layer tests:** future executor runs
   `uv run --offline --project ontology --locked --no-sync --extra authority-foundation --extra authority-runtime python -B -m unittest discover -s ontology/contracts/authority_foundation -p 'test_*.py'`.
   Expect nonzero discovery count including independent runtime cases and all
   AF2 tests passing under enforced network blocking.
2. **Artifact build:** no authority builder exists yet. The future builder's
   exact planned interface, from the repository root, is:
   `python3.13 -B ontology/authority_runtime/build.py --runtime-profile /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/authority-runtime-input/runtime-profile.json --output ontology/.local/authority-runtime`.
   The named input is a **pre-existing non-secret build inventory**, not
   deployment config or evidence this session has read/created. It records
   target Linux x86-64, exact CPython 3.13 patch, selected wheel/artifact hashes,
   unixODBC/Driver 18 versions/hashes, native shared-library closure and CA
   bundle identity/hash. Missing entries fail; no fabricated default satisfies
   them. The safe manifest embeds normalized profile facts and its hash, never
   the input's absolute path. Real release validation separately reconciles
   those facts with actually available approved cached artifacts and a
   preprovisioned runtime; absent observations stay explicitly unverified.
   No live clock/custody/App Service qualification is needed to build an archive.
   Independent builder tests supply their own complete **synthetic** profile
   at a temporary absolute path; these prove deterministic allowlisting/hash
   behavior, not native facts or a package-complete release.
   Expect only ADR §1's archive/release siblings. UnitTester exercises ZIP or
   extracted imports and real assembly/lifespan/direct-TLS setup from outside
   checkout with synthetic files and a mocked server/socket boundary, never a
   listener. Report missing profile/environment/cache/native evidence as
   blockers rather than claiming the command or package validation passed.
3. **Scope/whitespace:** future executor runs `git diff --check` and records
   scoped file inventory without discarding unrelated edits. Report command,
   exit status, discovered/passed counts and fixed failure codes only; redact
   paths/identity/key contents and raw exceptions. No new pass is claimed here.

No hosted/local API, browser, Bicep or data-preparation suite is selected because
those layers must not change. If a necessary shared change is proposed, stop
for scope review and select its existing unittest/Playwright validation first.

## Risks

- A package may be buildable while **all live launches correctly refuse**.
  Shipping placeholder-true custody callbacks, a configured clock error of
  zero or a signed-file presence check would defeat the task, not complete it.
- App Service restarts, ephemeral/shared mounts, scale-out and TLS termination
  may not support the required exclusive durable latch and transport model.
  Capacity one and a local `O_EXCL` file alone are insufficient.
- Exact inherited locked protection, create-only effective rights, exact-version
  key rights, complete current primary inventory and independent administrators
  remain AF3 proof obligations; empty ARM resources do not establish them.
- Native ODBC/Python platform compatibility and offline dependency availability
  may block release validation even when synthetic archive tests pass. Neither
  profile declarations nor dependency-lock hashes establish actual cache/native
  inventory. No commercial fallback, invented hash or ad-hoc install.
- Partial startup can consume external permission/local latch before failing.
  The outer cleanup must quarantine and exit nonzero without listener/readiness;
  cleanup is not authorization to retry. Audit preflight alone does not ensure
  continuing protected parent custody or independent retention.
- Dirty/stale source can invalidate build identity. Retain the actual selected
  source hashes; do not describe the artifact as merged PR #81 bytes without
  separate evidence, and never overwrite unrelated work to reconcile it.

## Open questions

The ZIP/profile/config/launcher design is settled by ADR 0008. These are
specific **reviewed integration/hosting dependencies**, not permission for an
implementer to invent callback success or an extra cloud service:

1. Who independently authenticates the retained root/build/approval/public-key
   bindings and **current** human JWT key set, prevents rollback/substitution and
   supplies freshness/revocation evidence? A manifest hash cannot self-authorize.
2. What protected durable storage and external launch authority enforce
   single-use launch, one active instance, no authority-serving restart/failover,
   continuing custody checks and ingress quarantine after process death or
   uncertain release? How is replay excluded across hosts/restores? No latch
   deletion/reset/recovery flag is permitted.
3. What independent mechanism implements async `retain_genesis(bytes) -> bool`
   with verified durable retention outside both SQL restore domains before
   acknowledgement? What authenticates that acknowledgement? Local FileAudit
   or a writable “retained=true” file is not that mechanism.
4. What qualified system-clock mechanism supplies defensible UTC error ≤1s,
   detects stale/lost synchronization and steps, and covers PyJWT, token
   assertions, Blob dates, certificate/TLS validity and `Budget` throughout use?
   An unrelated injected clock or declared zero error does not qualify it.
5. Which fixed, reviewed adapter implementations and authenticated local custody
   channel can supply these facts without arbitrary plugins or network-config
   loading? Until selected/enforceable, ship explicit unavailable adapters that
   block serving, never a demo-start fallback; test-only doubles stay in tests.
6. Which supported dedicated Government App Service TLS/Host/header path and
   persistent exclusion/no-authority-serving-restart arrangement preserves the
   selected direct-TLS contract without trusting forwarded headers? Otherwise,
   what narrowly reviewed hosting/transport amendment is necessary? Where are
   both credential pairs securely mounted without circular bootstrap? These
   are architecture decisions and later operational approvals, not permission
   to inspect current credentials or change the provisioned shell.

**HANDOFF:** ADR 0008 independently Planner **APPROVED** for offline design.
Only the current checkpoint in `docs/plan.md` changed; all history is preserved.
Return these corrections to the original Architect for independent review,
then implementers/independent UnitTester/CodeReviewer proceed within scope.
Any future ADR fixes return to its original Architect author; Planner does not
edit that ADR. Security/Records/Operations/platform owners retain WR-I decisions.
No commands, builds, tests, code, self-review, cloud/credential reads, commits or
delegation performed. Package-complete/launch-blocked is not operationally
complete, authorized launch, qualification, genesis or ontology authority.

---

# Historical checkpoint: scoped authority infrastructure Bicep — implementation/test parser and documentation results approved; offline validation passed; plan correction re-review and final delivery pending

## Goal

**2026-12-15.** Following the user's “let’s continue with bicep for now,”
plan usable, modular **resource provisioning artifacts**, not a running authority
provider. This authorization supersedes the earlier infrastructure exclusion
only for this bounded implementation scope. This Planner session authors
`docs/plan.md` only. Architect approved the plan and authored
[ADR 0007](adr/0007-authority-provisioning-only-bicep.md); Planner independently
approved that ADR after the disabled/offline versus actually-stopped clarification.
The plan is independently Architect **APPROVED**; ADR 0007 is independently
Planner **APPROVED**, including the disabled-not-stopped clarification.
Implementation, modules, examples and CI are independently Code Reviewer
**APPROVED**, including the `any()` guard fix. The independent persistent tester
reports the final offline suite passed: **9 tests in 24.052s**, compiling all
**7 authority templates plus hosted `main.bicep`** via Azure CLI/Bicep **0.46.1**;
`git diff --check` also passed. Initial compiler findings were fixed; they are
not additional tests. The same Code Reviewer **APPROVED** the final
`infra/tests/test_authority_bicep.py` parser changes with no findings.
Documentation results updates are Architect **APPROVED**; this plan correction
awaits same-Architect re-review, and final delivery remains pending.
These are reported offline results, not live qualification or provisioning.
[Contract §17](api-contract.md#17-proposed--independent-government-authority-foundation),
[ADR 0006](adr/0006-independent-government-authority-foundation.md) and the
preserved AF3 checkpoint below remain authoritative qualification boundaries.

Local `infra/README.md` contains the resource guide. An independent delivery
read-only check verified **PR #79 merged at 2026-12-15T12:53:18Z**, with
merge/main **`648b188` (short observed SHA)**. This is delivery metadata, not
live-cloud evidence; no command repeat is needed. No Git/PR commands or tests
were executed in this Planner follow-up.
Preserve unrelated changes; do not checkout, synchronize, commit or change
branches under this task.

## Scope / Out of scope

**Implemented scope:** separate authority Bicep entry points/modules under
`infra/bicep/`; a dedicated, disabled/offline Government App Service shell and dedicated
plan; **two different** Storage accounts and their empty ledger/head containers;
optional reference to an **existing** approved Government Key Vault and exact
checkpoint key version; synthetic parameter examples, offline validation and
clear blocked-prerequisite outputs. Keep hosted `main.bicep` behavior unchanged.
Use separately invocable custody-boundary modules, not a single deployer assumed
to administer ledger, head and key. Artifact paths below identify this slice.

**Not included:** any actual provisioning, cloud query/what-if/deployment,
private-input read, credential handling, grants/consent, retention locks/holds,
key creation/import/rotation/signing, runtime package/image deployment, launch
entry point or qualification harness. No Fabric/Entra automation, journal DDL,
DeploymentPin/head/ledger-object writes, genesis or ontology operations.
No SDK/API/UI changes, including `ontology/authority_foundation/`,
`ontology/api/`, `ontology/web/src/`, supporting `ontology/` modules,
`foundry/service/`, `foundry/service/web/src/`, `foundry/agents/`,
`foundry/tools/` or `fabric/notebooks/`. No replacement frontend/backend trees.
No operational-readiness claim.

### Practical resource and gate decisions

- **Witness shell:** reuse hosting *hardening patterns*, not the hosted runtime
  template wholesale. Dedicated explicit approved SKU/region, capacity one,
  HTTPS/TLS, disabled basic publishing/FTP and deny-by-default site/SCM ingress.
  Keep the site disabled with no start switch, runtime image, startup command,
  slot, autoscale, ACR, runtime managed identity or identity/credential settings.
  `enabled=false` requests disabled/offline behavior, not a guarantee that the
  site is actually stopped. The API's read-only `state` is not a declarative
  workaround: do not emit `state: 'Stopped'`. If actual stopped status is needed,
  a later, separately approved operational procedure must stop the named site
  and verify its observed stopped status; no scripts or live operations are
  implemented or authorized here. A disabled/offline shell is useful
  provisioning, not a selected provider package.
  Platform restarts and capacity one cannot enforce single-active authority,
  durable exclusive startup latch or no automatic authority-serving failover.
- **Storage:** separate account names/IDs, scopes and custody for ledger versus
  head; explicit approved Government region/redundancy, TLS, no anonymous Blob
  access or shared-key runtime authorization, deny-by-default network rules and
  no automatic failover/lifecycle deletion. Do not expose keys/connection strings
  or add private endpoints/network dependencies implicitly. Network reachability
  remains blocked until separately designed and approved.
- **Ledger protection:** Architect must select ARM settings/API versions that
  match the existing transport's versioning-enabled inventory and inherited
  **locked-at-object-creation** checks, not just ordinary container WORM.
  Provision structural versioning/immutability capability at creation where
  required; initial entry points create **no objects and no retention lock**.
  An empty unprotected container is explicitly unusable. A separately reviewed,
  named-resource Records/Security procedure must establish and verify inherited
  locked protection *before the first object*. If the exact supported API cannot
  express a step safely, document an external blocked prerequisite; never invent
  an ARM resource or silently weaken protection. No arbitrary retention days,
  automatic hold, append-write exception, purge or lock toggle in normal examples.
- **Key Vault reuse:** reference only, with no modification, secret retrieval,
  access policy or role assignment. Require an exact Government vault/key/version
  reference plus independently retained public verification material; never
  “latest.” Checkpoint signing is RSA **exactly 3072-bit**, PS256; runtime may
  sign/verify only, not manage keys. Effective version restriction must be
  qualified, not inferred from a versioned URI or key-scoped RBAC. Existing-vault
  reuse is acceptable only with §17.3 custody/effective-rights exclusions.
  No new vault/key ceremony is needed in this first slice. Keep both confidential
  client certificates and both approval keys separate; approval private keys
  never enter runtime. No managed-identity/default-chain fallback.
- **Approval gates:** initial templates contain no retention/hold, key-management,
  role-definition or role-assignment resources. Document these as distinct future
  named-resource procedures requiring independent approval; a parameter boolean
  or successful compile is not an approval mechanism. Broader Storage data roles
  are not substitutes for enforceable ledger create-only/head-CAS/exact-key rights.
- **Outputs:** only safe structural IDs/primary endpoint references for restricted
  handoff, and explicit static “provisioning-only / not qualified” blocker labels.
  Never output credentials, a ready/live flag, a generated root/genesis or a
  runnable provider command. Resource IDs are not approval or a signed runtime
  configuration. Blank optional key selection remains an explicit prerequisite.

Bicep can declare separation, capability settings and a disabled hardened host.
It cannot establish complete current primary inventory, non-rollback namespace
custody, actual no-overwrite/no-delete enforcement, independent administrators,
retention sufficiency, protected root/genesis, OBO identity, qualified time or
durable launch/latch controls. The AF3 evidence and failure/restore gates remain
open even if every template builds. Fabric journal and Entra registration,
delegation and permission surfaces remain external, unsupported/unverified
automation prerequisites; do not substitute Azure SQL or guessed Graph resources.

## Tasks

The acceptance criteria below retain the agreed exit conditions. BIC-0 design
reviews and BIC-1/BIC-2 implementation review are approved; the BIC-3 offline
run passed, and the same Code Reviewer **APPROVED** the final test parser
changes with no findings. BIC-4 documentation results updates are Architect
**APPROVED**; this plan correction awaits same-Architect re-review, and final
delivery remains pending.
The reported offline results do not close any live qualification gate.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| BIC-0 | Record completed design review and delivery baseline; preserve unrelated-work inventory. Architect approved the plan and authored ADR 0007; Planner independently approved the clarified ADR. | Architect; delivery agent for metadata | User authorization; reviewed plan and ADR 0007 | **Given** the approved design and independently verified PR #79 merge metadata above, **when** implementation continues, **then** that delivery baseline is retained without repeating the metadata check, unrelated work is preserved, Government support uncertainties stay explicit, and no API contract change occurs unless an actual contract change is identified and separately reviewed. Design approval does not close implementation/testing gates. |
| BIC-1 | Implement separately invocable witness shell/plan and ledger/head Storage modules with thin authority entry points and synthetic parameter examples. | Infrastructure implementation agent | BIC-0 approval | **Given** explicit names, regions, SKU/redundancy, scopes and network selections, **when** artifacts compile, **then** their resource graph has one disabled dedicated site/plan and two distinct account/container roles, enforces separation at the supported validation boundary, emits no provider objects, credentials or grants, and leaves hosted `main.bicep` unchanged. One deployer is not required across incompatible custody scopes. |
| BIC-2 | Add optional existing-vault/key reference handoff and explicit retention/key/RBAC/launch blocker outputs; no gated mutations hidden in normal deployment. | Infrastructure implementation agent; Security/Records design input | BIC-0; BIC-1 interface design | **Given** absent or exact-version synthetic Government key references, **when** examples are validated, **then** missing prerequisites stay blocked, malformed/commercial/versionless references are rejected by declared offline validation, no vault/key is modified, and no output claims effective permissions, retention, custody, single-instance safety or readiness. |
| BIC-3 | Independently add focused offline infrastructure validation and wire it into existing credential-free CI. | Test agent (independent of implementation author) | BIC-1, BIC-2 | **Given** compiled templates and synthetic valid/invalid inputs, **when** builds and focused unittest checks run, **then** tests detect same-account reuse, unsafe start/identity/ingress defaults, wrong ledger capability settings, invalid key pins, secret outputs, forbidden grant/lock/key resources and accidental hosted changes; every authority entry point/module is compiled, without cloud authentication or what-if. Tests state which assertions are static rather than live guarantees. |
| BIC-4 | Update resource guide and validation record, preserving AF3 and PR #79 work; document separate custody invocation and approval holds without live commands. | Documentation agent; Architect review | BIC-1–BIC-3 | **Given** reviewed artifacts and actual offline results, **when** docs are updated, **then** each resource is distinguished as authored/provisionable versus externally blocked, examples remain synthetic, retained protection/key/RBAC/launch decisions are explicit, and no runtime deployment, qualification or genesis is claimed. |
| BIC-FE/BE | Preserve frontend, provider and hosted backend boundaries; implement no application changes. | Frontend/Backend agents (boundary only) | BIC-0–BIC-4 | **Given** the excluded paths above, **when** the final change inventory is checked, **then** no SDK/API/UI/ontology/data-preparation source or tests changed; application unittest/Playwright expansion is unnecessary for this infrastructure-only slice. |

### Implementation artifact paths

- Added: `infra/bicep/authority/` thin independently invocable entry points;
  `infra/bicep/authority/modules/{witness,ledger,head}.bicep`;
  `infra/parameters/authority.*.example.json` with placeholders only.
  Existing-vault selection belongs in reference inputs/outputs, not a mutating module.
- Added: `infra/tests/test_authority_bicep.py` for standard-library unittest
  validation of compiled graphs and synthetic parameter cases. No provider
  dependency or cloud client is needed.
- Update scope: `.github/workflows/validate.yml`, `infra/README.md`,
  `docs/testing-and-validation.md`, and this checkpoint. CI is independently
  approved; documentation results updates are Architect **APPROVED**.
  Same-Architect re-review of this plan correction and final delivery remain pending.
- Architect-authored, independently Planner-approved:
  `docs/adr/0007-authority-provisioning-only-bicep.md`.
  Prefer no `docs/api-contract.md` change.
- Do not refactor hosted `infra/bicep/main.bicep` or
  `infra/parameters/customer.example.json` as part of this slice.

### Independent offline validation record — passed; test parser and documentation results approved

The independent persistent tester reports the following final offline results
from `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`:

- `python3 -m unittest discover -s infra/tests -p 'test_*.py'`:
  **PASSED — 9 tests in 24.052s**.
- The suite compiled all **7 authority templates plus hosted `main.bicep`**
  via Azure CLI/Bicep **0.46.1**. This compilation coverage is part of the
  reported suite, not an additional test count.
- `git diff --check`: **passed**.

Initial compiler findings were corrected, including the independently reviewed
`any()` guard fix. Implementation/modules/examples/CI have independent Code
Reviewer approval. The same Code Reviewer **APPROVED** the final
`infra/tests/test_authority_bicep.py` parser changes with no findings.
Documentation results updates are Architect **APPROVED**. Same-Architect
re-review of this plan correction and final delivery remain pending.

This Planner follow-up records supplied independent evidence only; it reruns
no commands or tests and performs no self-review. Existing hosted and isolated
ontology unittest/Playwright results are not added to this infrastructure count.
Compilation and static checks do not prove Government API availability,
effective rights, inherited retention protection, actual stopped state, live
qualification, provisioning or authority readiness. No cloud query, validate,
what-if, deployment, private-input access or operational approval follows.

## Risks

- Government regional/API support and exact ARM immutability representations are
  unverified. Build success cannot qualify transport compatibility or non-rollback
  inventory; unsupported properties remain blockers, not commercial fallbacks.
- Retention locks can be irreversible and custody/RBAC cannot be inferred from
  resource-group separation. Empty provisioning is intentionally not writable
  provider readiness; later approved protection and effective-rights proof are mandatory.
- App Service may restart despite capacity one. Missing durable latch, quarantine,
  package and qualified launch controls keep authority serving blocked.
- PR #79's verified delivery baseline does not resolve unrelated working-tree
  changes; reconcile guide edits additively, never overwrite unrelated work.

## Open questions

1. Can Architect map the transport's exact inherited versioning/locked protection
   expectations to supported Government ARM APIs without runtime changes?
2. Which approved Government region, explicit plan SKU/storage redundancy,
   separate custody scopes and network design should later restricted parameters use?
3. Can the selected platform enforce ledger create-only and exact-version signing
   rights under effective inherited/break-glass permissions? If not, stop for design review.
4. Who owns the separate Records retention ceremony, existing-vault custody review,
   external Fabric/Entra setup, durable latch/launch control and AF3 qualification?
PR #79's delivery-baseline question is resolved by the independent metadata
record above; it is not evidence about live resources.

**HANDOFF:** Same-Architect re-review requested for this
`docs/plan.md`-only status correction; final delivery remains pending.
Documentation results updates are Architect **APPROVED**.
Plan and clarified ADR design approvals are
recorded, as are independent implementation/modules/examples/CI approval and
the tester-reported 9-test offline pass (24.052s), compilation of all 7 authority
templates plus hosted main with Bicep 0.46.1, and passing `git diff --check`.
The same Code Reviewer **APPROVED** the final
`infra/tests/test_authority_bicep.py` parser changes with no findings.
No live qualification or provisioning
is claimed. Historical checkpoints are preserved verbatim.
No self-review, delegation, code/test edits, commands,
validation runs, scripts, live/private operations, commits or branch changes
were performed in this Planner follow-up.

---

<a id="current-checkpoint-offline-af3-qualification-plan--not-qualified"></a>

# Historical checkpoint: offline AF3 qualification plan — NOT qualified

## Goal

**2026-12-15. PR #77 (AF2) is merged, as reported in the user-approved task.**
The user authorized this **offline plan only after that merge**. This checkpoint
plans how to establish, or reject, the live properties required by
[contract §17](api-contract.md#17-proposed--independent-government-authority-foundation)
and [ADR 0006](adr/0006-independent-government-authority-foundation.md).
It records no completed qualification, live authorization or provider genesis.
Architect must independently review this authored checkpoint.

### Baseline and delivery situation

The available local metadata identifies branch
`feat/ontology-authority-provider`, local tip
`ff4fe19cc6d89ff6a01f27dd52529e3c34c5c1bd`, and cached `origin/main`
`16278975ebef3638714652b248f365ca46d698fa` (PR #76). That cache is not proof
that PR #77 is unmerged. Conversely, the task's merge report is not an
independently observed merge SHA, current remote head or ancestry check.

This authoring session has file-reading/patch tools but no command-execution
tool: read-only `git`/`gh` verification, initial/final working-tree status and
`git diff --check` cannot be executed here. The exact merged baseline, clean
delivery scope and Git whitespace check remain **unverified delivery gates**.
No checkout, fetch, pull, reset, stash, cleanup, commit or push is authorized
by this checkpoint. Only `docs/plan.md` is edited; do not remove or incorporate
unrelated tracked changes or untracked files. Historical checkpoints below are
retained, not reinterpreted as current live observations.

## Scope / Out of scope

**Now:** this documentation checkpoint, bounded qualification stages, evidence
requirements, prerequisites and separate approval gates. Use the existing
[AF2 validation record](testing-and-validation.md#independent-authority-foundation-implementation-af2)
for historical offline results; do not relabel or add overlapping test counts.

**Later, only with new explicit approvals:** named-resource/principal selection,
restricted evidence custody, qualification-runbook/harness review, Government
platform qualification, fault/restore exercises, and a distinct final genesis
ceremony. Planning a stage neither authorizes nor completes it.

**Excluded now:** private-input reads; credentials/tokens; cloud, SQL or native
driver operations; setup/deployment; consent, grants or role changes; retention
locks/holds; journal DDL or DeploymentPin writes; any genesis, policy/data write,
migration, schema/loader implementation or tests. No application or test code
is authored or run. No resource/customer/secret values belong in this document.
Even future provider qualification leaves ontology bootstrap/import, publication,
assignments/bindings/evidence and activation disabled. Old schema permits cannot
be reused.

### Implemented mechanisms versus properties still requiring proof

| Existing AF2 mechanism | Missing live proof / deliverable |
|---|---|
| [Closed provider](../ontology/authority_foundation/provider.py), [verification](../ontology/authority_foundation/verification.py), and default-off [API factory](../ontology/authority_foundation/api.py) | Approved dedicated deployment and operator entry point; no current hosted/local mount, live qualification CLI or fault runner is established. Routes in §17.7 are not a deployment/runbook. |
| [Journal SQL](../ontology/authority_foundation/journal.sql) and fixed-routine [transport](../ontology/authority_foundation/transports.py) | Artifact remains unexecuted in this record. Qualify exact Fabric Government SQL DDL, transaction/locking, canonical bytes/result sets, delegated individual SID correspondence and confirmed closure. Separate DeploymentPin installation is deployment custody, not automatic genesis. |
| Complete bounded Blob inventory, create-only slots, head ETag CAS and exact-version Key Vault signing | Qualify the exact Government API versions, configuration, response headers/listing representation, enforceable permissions and complete non-rollback primary inventory; SDK/REST checks and signatures do not establish these properties. |
| Protected root pins, five distinct key identities, [StartupGate and Budget](../ontology/authority_foundation/config.py), restricted [FileAudit](../ontology/authority_foundation/custody.py) | Independently operated root/genesis/key custody, trusted identity-key currentness, qualified clock, stable exclusive latch storage, durable single-instance/no-failover launch control and retained audit evidence. Callback names and a local latch do not prove these services or controls exist. |
| [Synthetic AF2 unittest suite](../ontology/contracts/authority_foundation/test_af2.py), optional CI job and bounded failure handling | Mocks prove neither actual permissions/durability nor fault/restore recovery. No executable recovery/reopening tool is supplied; do not invent commands, repair flags or endpoints. |

## Tasks

All acceptance criteria below are **future exit conditions**, not results.
Only AF3-DOC is authorized now. Owner agents are accountable author/reviewer
roles; actual qualified human operators and custodians must be separately named.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
|---|---|---|---|---|
| AF3-DOC | Draft this checkpoint and obtain independent review; preserve earlier checkpoints. | Planner (author); Architect (review) | User's offline-plan approval after PR #77 | **Given** AF2 source/contract/validation docs, **when** the plan is drafted, **then** only `docs/plan.md` changes, live work is explicitly pending, and Architect's review plus baseline/diff evidence are required before delivery. |
| AF3-0 | Establish merged baseline and local change inventory, without branch/history changes. | Delivery agent | AF3-DOC | **Given** repository/GitHub read access, **when** the numbered offline delivery checks below run, **then** PR #77 state/merge SHA/base, local HEAD and ancestry are recorded, unrelated status entries are preserved, and mismatches block delivery rather than trigger checkout/pull. |
| AF3-1 | Prepare a restricted named-resource/principal and approval dossier; no provisioning. | Architect + Security/Records owners | AF3-0; fresh approval to select/read protected inputs | **Given** §17.2–17.4, **when** independent owners approve the exact dossier described below, **then** each resource, role exclusion, key, credential surface, build, window and evidence custodian is bound to an approval reference; no generic role label or old permit counts as authorization. |
| AF3-2 | Specify and independently review the missing qualification harness and operator runbooks, including evidence capture and recovery/reopening. | Backend/Operations agents; Test agent; Architect review | AF3-1; separate runbook/harness design approval | **Given** only the existing closed factory/transports/SQL, **when** procedures are reviewed, **then** each case has an exact entry point/action, directory, operator, prerequisites/approval, bounded budget, expected evidence, stop condition and safe failure report; absent tools/operators block execution. Implementation/testing would require a further scoped approval. |
| AF3-3 | Qualify exact Government platform, storage/currentness, identity and custody controls in approved qualification resources. | Platform/Identity/Security agents; independent human custodians | AF3-2; separate setup, grants, journal DDL/pin and live qualification approvals | **Given** approved exact resources/principals, **when** authorized positive/negative probes run, **then** the evidence matrix below is independently accepted or the deployment is rejected; no commercial defaults, SQL identity fallback or weaker inventory proof is allowed. |
| AF3-4 | Exercise bounded faults, restore and recovery/quarantine before final genesis. | Test/Operations agents; Security + Records/Recovery approvers | AF3-3; separately approved destructive qualification fixtures, fixture genesis/writes, fault and restore windows | **Given** the reviewed fault matrix and retained independent root/history, **when** each boundary is interrupted/restored, **then** required refusal/fencing, closure and reconciliation evidence is retained; no false success, tail adoption, latch deletion or automatic reopening occurs. Untestable cases remain blockers. |
| AF3-5 | Independently accept qualification and authorize one exact final provider genesis ceremony. | Security Authority + Records/Recovery approvers; distinct Journal Operator | AF3-3, AF3-4; all findings closed; fresh final-resource readiness and genesis approvals | **Given** signed exact root/policy/build/window bytes and fresh absence evidence, **when** the authorized ceremony completes, **then** §17.5 full SQL/immutable/head equality, independently retained genesis, final admission/cleanup and safe disclosure are evidenced; provider alone is established and ontology remains uninitialized-and-fenced. Partial/uncertain genesis blocks reopening. |
| AF3-6 | Record qualified scope, expiry, residual limits and explicit AF4 boundary in existing docs. | Documentation agent; Architect review | AF3-5, or a documented stop/rejection | **Given** independently accepted restricted evidence references, **when** a later docs checkpoint is approved, **then** it separates observed results from unresolved gates, states stop/recovery obligations and grants no ontology write/activation authority. |
| AF3-FE | Preserve isolated and hosted frontend boundaries; no UI implementation. | Frontend agent (future boundary check only) | Any later implementation proposal | **Given** `ontology/web/src/` and `ontology/api/` remain isolated, **when** future scope is reviewed, **then** no provider UI/mount or changes to `foundry/service/web/src/` are introduced implicitly. Existing unittest/Playwright checks are selected only if those layers change. |
| AF3-BE | Preserve all non-provider backend/data/infrastructure boundaries. | Backend agent (future boundary check only) | Any later implementation proposal | **Given** provider work belongs to `ontology/authority_foundation/` and supporting `ontology/` modules, **when** future changes are scoped, **then** `foundry/service/`, `foundry/agents/`, `foundry/tools/`, `fabric/notebooks/` and `infra/bicep/` remain excluded absent separate approval; no replacement `frontend/` or `backend/` tree is planned. |

### Named-resource prerequisites and separate approvals

The protected dossier must name, without copying values here: tenant/region,
separate journal database/workspace and restore administrators; dedicated witness
App Service/origin/build and deployment/head custodian; **two distinct** Blob
accounts with pinned ledger container/epoch namespace and head object; exact
Key Vault signing-key version/public bytes; two independent approval-key
versions/public bytes; the OBO and witness-only client registrations and
certificate custody; API audience/scope/approved clients and human verification
key-refresh custody; each human operator/approver/admin and effective direct,
group, inherited and break-glass rights. Pin one prospective target by approved
identity/hash without inspecting or writing it under this task.

Keep qualification fixtures and final ceremony resources explicitly distinguished.
Any fixture genesis, policy changes, malicious-object injection or restore is a
real live write/destructive action needing its own named-resource authorization.
Plan event/operation budgets per approved history in advance; fixtures are not
permission for automatic new epochs, namespace reuse, deletion or counter reset.
Final genesis cannot adopt a previously exercised fixture history.

Required approvals are distinct, even if coordinated in one reviewed packet:

- **Protected-input access and selection:** permission for exact dossier reads;
  none is granted by this offline plan.
- **Security/identity:** §17.3 actual role exclusions, effective permissions,
  certificate provisioning/rotation, delegation/consent and break-glass custody.
  Initiator, Security Authority Approver and Records/Recovery Approver are
  distinct; runtime/deployment/storage/SQL/key administrators cannot silently
  assume approval roles. Five cryptographic identities remain distinct:
  OBO credential, witness credential, checkpoint key and two approval keys.
- **Platform/setup:** exact creation/deployment/network controls, separate journal
  DDL and DeploymentPin installation, each grant and its operator/window.
  Resource selection is not approval to perform any of these actions.
- **Records/custody:** locked inherited protection effective at creation, holds,
  retention duration, residency, independently retained root/genesis/full evidence
  and public verification material, and numerical durability/RPO/RTO targets.
  Records and Security approve a finite operating interval and stop lead time;
  protection and verification evidence must cover that interval and required
  recovery custody. No purge/hold release or automatic window extension.
- **Qualification execution:** exact read/token/probe and write scopes, approved
  synthetic fixtures, bounded cases/attempts and budget, evidence recipients,
  no-competing-writer window, stop/escalation owner. Inspection, grants, DDL,
  fixture writes, process death and restore are not interchangeable approvals.
- **Recovery/reopening and final genesis:** separate two-approver manifests and
  operator windows for each repair/relaunch and for the final ceremony. Passing
  qualification or merging its tools never signs the final root/genesis intent.

### Qualification acceptance evidence

The future runbook must bind each observation to approved resource/build/key
pins, case/attempt, UTC window, operator/approval references and independent
review disposition in restricted custody. General reports contain only safe
case/correlation IDs, fixed codes, counts and evidence references, not tokens,
principal/resource values, raw policies/intents/signatures or exception text.
Use §17.8 and the validation record as the source of requirements, not a second
contract.

| Stage / proof obligation | Required evidence and stop condition |
|---|---|
| AF3-3 Government compatibility | Actual selected-region/API support for authored SQL/routines, serializable locks and atomic policy/event/receipt transitions; ODBC closure and result/canonical-byte compatibility; Blob inheritance/list/CAS representations and pinned Key Vault PS256/3072-bit version. Public endpoint/WORM documentation is supporting context only. Unsupported semantics stop the attempt and return to Architect. |
| AF3-3 full currentness / immutable inventory | Complete current primary-endpoint inventory, including version/snapshot/deleted/uncommitted representations used by the adapter, create-only deterministic slots, no overwrite/delete/version removal or namespace rollback throughout the window, and enforcement against actual permitted administrators. Prove complete SQL/head/immutable equality and externally pinned root/genesis; test missing/extra/tail/fork/stale-prefix rejection within §17.4 bounds. A locked header or successful signature alone is insufficient; unprovable non-rollback inventory rejects deployment. |
| AF3-3 OBO versus witness credential | Actual authenticated Government human assertion, exact delegated individual SQL SID/tenant correspondence, app-only/group/impersonated/session-context substitution denial, no direct table/helper execution grants, and OBO on reconciliation/read/receipt paths. Separately prove witness-only Storage read/list/create, head read/CAS and exact-key sign/verify; deny SQL, delete/overwrite/retention/key-management/approval powers. No CLI/default-chain/managed-identity SQL fallback. |
| AF3-3 window and custody | Independently evidenced root/key/build/role custody and qualification of UTC error <=1 second. Demonstrate full 60-second pre-reservation runway, checks before reads/effects/disclosure, expiry/uncertain-clock refusal and no successful out-of-window receipt. Verify retained approval/evidence/key material and stop before protection can lapse; finite window is not frontier currentness. |
| AF3-4 fault boundaries | Interrupt before/after head reservation, each SQL commit/closure, checkpoint sign/create/readback, busy-head advance, audit/cleanup, final release and ASGI delivery. Include late native connection disposal, lost replies, deadline/cancellation and process death. Evidence distinguishes not-applied, witnessed committed/aborted and unknown; uncertain release may leave idle head but must quarantine. No partial-response retry or authority-serving restart/failover. |
| AF3-4 policy/bounds | Pre-reservation revoked-caller denial causes no durable fence/effects; stale ETag conflicts never retry. Self-revocation suppresses initiator disclosure without undoing policy; receipt inspection requires current action/scope and initiating subject. Confirmed abort requires independent closure evidence and atomic event/receipt/frontier with unchanged effective policy. Demonstrate consumed uncertain/aborted mutation accounting, whole-history capacity limits and no refunds/resets. |
| AF3-4 restore/reopening | Restore SQL/head only into quarantine; retain original copies and independent current inventory/root. Exercise old signed prefix, orphan/pending/missing-tail and head-only rollback; no auto-adoption/truncation/longest-chain choice. Independently authorize exact reconciliation, preserve history and append required recovery evidence before reopening. Absent executable reviewed recovery tooling, uncertain outcomes or immutable/root/key/protection loss means remain closed, not invent a repair route. |
| AF3-5 final genesis | Independently approve no prior epoch and exact resource identities; prove absence of provider history/head/slots, not absence of approved deployment pins/schema. Two signatures bind full root/initial deny-all ontology policy, initiating operator, retained build/keys, interval and retention reference. Verify full terminal equality, external genesis retention, policy admission and cleanup/release; independently approve established-mode deployment/launch custody rather than treating an idle head as restart permission. |

Single active witness, stable exclusive startup-latch custody, ingress stop,
no automatic authority-serving restart/failover, safe diagnostics and qualified
launch/recovery authorization must be demonstrated as deployed controls. No
operator may delete a consumed latch to make a demonstration pass. Numerical
durability/restore targets and customer-owned concurrent-user isolation
acceptance remain separate decisions; protocol mocks do not satisfy them.

### Numbered delivery validation — offline plan only

These are **unexecuted handoff instructions**, not reported results. Every step
uses directory
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites: authorized repository access, installed `git`/`gh`, and existing
GitHub read authentication for step 2 only. Do not log in, install dependencies
or change configuration under this task. Commands read repository/GitHub
metadata only; do not send file contents to external services.

1. **Establish local baseline and preserve scope.** In the directory above run
   `git status --short --untracked-files=normal`,
   `git branch --show-current`, `git rev-parse HEAD`, and
   `git diff --name-status`; also run `git diff --cached --name-status`.
   Expected: explicit branch/SHA and separate staged/unstaged/untracked inventory;
   this plan does not assume a clean tree. Record unrelated entries without
   opening, staging or removing them. If Git fails or unexpected staged plan
   edits exist, report the command/exit status and safe summary; stop delivery.
   The initial pre-edit status was not captured in this session, so do not claim
   all observed differences were authored here.
2. **Verify merge without synchronizing.** In the same directory, with approved
   GitHub metadata read access, run
   `gh pr view 77 --repo Coding-Forge/quartermaster --json number,state,mergedAt,mergeCommit,baseRefName,headRefName`.
   Expected: PR 77, `MERGED`, non-null merge time/SHA and intended base.
   Then run `git log -1 --format='%H %s' HEAD` and
   `git log -1 --format='%H %s' refs/remotes/origin/main`.
   Using the returned merge SHA as the literal argument, run
   `git merge-base --is-ancestor <merge-SHA-from-PR77> HEAD`.
   Expected exit 0 only if the local branch contains that merged commit; exit 1
   means it does not, and a missing object/error is not merge evidence.
   Report merge/base/local differences and stop for a separately approved
   delivery strategy. Do not checkout/pull/fetch/rebase to fix them here.
3. **Validate the scoped patch and whitespace.** In the same directory run
   `git diff -- docs/plan.md`, `git diff --cached -- docs/plan.md`,
   `git diff --check -- docs/plan.md`, and
   `git diff --cached --check -- docs/plan.md`; repeat
   `git status --short --untracked-files=normal`.
   Expected: this author's additions confined to the new checkpoint and
   historical heading adjustment, preserved history/unrelated files, and both
   whitespace checks silent with exit 0. Report failing command/exit status and
   safe path/line diagnostics; do not auto-fix unrelated changes. Deliver the
   diff/evidence to Architect for independent review, with no commit/push yet.

Authoring validation: a repository text scan of `docs/plan.md` found no trailing
spaces/tabs or merge-conflict markers; required checkpoint headings are present.
This is not a substitute for the pending Git diff/whitespace checks above.

No runtime suite is required or run for this docs-only checkpoint. If separately
authorized later, the existing affected-layer validation is the AF2 unittest
command in the linked validation record and
[repository instructions](../.github/copilot-instructions.md), not a newly
invented live test command. Hosted or ontology API/Playwright suites become
relevant only if their respective layers change under new scope. Dependency
setup, test execution and cloud qualification are not requested here.

## Risks

- Merged-PR/local-branch divergence and unknown pre-existing work can obscure
  delivery attribution; AF3-0 blocks delivery until read-only evidence resolves it.
- The selected Government storage/principal semantics may be unavailable or
  unenforceable. Reject the deployment rather than weaken §17 currentness/OBO.
- A file latch, callbacks, signatures and safe logs do not establish independent
  custody, durable anti-restart controls or complete non-rollback inventory.
- Qualification consumes immutable storage and finite mutation/window budgets;
  destructive cases cannot run against the final genesis namespace or be reset.
- Missing harness, recovery tooling and named qualified operators are real
  dependencies, not implied AF2 capabilities. Mandatory human OBO, whole-history
  proof and quarantine deliberately reduce availability.

## Open questions

1. What are PR #77's independently verified merge SHA/base and the approved
   later delivery path from the existing feature branch, preserving other work?
2. Who will be the distinct human operators, approvers and custodians, and where
   will their restricted named-resource/effective-permission dossier be retained?
3. Who will design/review/operate the missing qualification and recovery
   harness/runbooks, under what separate implementation and execution approvals?
4. Can the exact Government deployment prove non-rollback complete inventory,
   delegated individual SQL identity and durable no-restart/no-failover custody?
5. What finite operating/retention intervals, stop margin, residency, legal holds,
   RPO/RTO/durability targets and bounded destructive-fixture budgets will the
   independent owners approve? How will final clean resources be distinguished?

**HANDOFF:** Planner-authored offline AF3 plan only; Architect independent review
pending. PR #77 is reported merged, not independently verified here. Git baseline,
scope and diff-whitespace validation remain pending command-capable handoff;
no qualification/genesis, private reads, cloud/setup/grants/migrations/data writes,
application/test changes, commit or push occurred.

---

# Historical checkpoint: independent authority provider implementation (AF2)

The user merged design PR #76 as `16278975ebef3638714652b248f365ca46d698fa`
and instructed proceeding. AF2 now implements the approved closed provider:
real journal SQL and Government Storage/Key Vault adapters, its own default-off
administrative API factory, and focused offline tests. This is implementation,
not another design-only or mock-only preparation checkpoint.

The provider is isolated under `ontology/authority_foundation/` with the
`authority-foundation` dependency extra and its own CI test job. Independent
tests live in `ontology/contracts/authority_foundation/`, outside base-contract
discovery so optional provider dependencies remain optional. Existing
I2/initializer artifacts, hosted app, local API/UI and fixture behavior remain
unchanged. Authored provider SQL is for a **separate journal database**, not a
migration applied to the existing `ontology_i2` schema.

Source and tests are independently Code Reviewer approved. The dedicated CI
job runs the final 73-case provider suite; the validation record distinguishes
the independent full initial run from subsequent overlapping narrow runs.
This checkpoint does
not provision the separate database/witness, grant access, qualify Government
platform behavior or run provider genesis. No private inputs or live resources
are accessed. The 29 ontology tables remain empty.

After implementation review, the remaining population path is:

1. Separately approve and perform the named-resource setup, identity/custody,
   immutable-storage/currentness and failure/restore qualification, then the
   independent provider genesis.
2. Complete the separately reviewed draft-compatible catalog schema and
   transaction-owning bootstrap/import implementation.
3. Obtain fresh approval for the exact live migration/catalog load and verify
   its committed rows and independently durable outcome.

Neither merging this implementation nor passing mocks closes those gates or
authorizes table population.

---

<a id="current-proposed-checkpoint-independent-authority-foundation-design"></a>

# Reviewed checkpoint: independent authority foundation design

**Merged in PR #76.** The following records the design checkpoint and its
boundaries; AF2 implementation is tracked above.

## User decisions and authority boundary

PR #75 merged as `bc68a0e`. The user authorized contract/implementation work
with **no live migrations or data writes**, then explicitly chose to preserve
the independent pre-write authority gate rather than allow pre-authority draft
staging. The next selected task is to **design a new separate Government SQL
journal and independent witness**. Bootstrap and catalog loading remain blocked.

The concrete candidate is [Architect-authored contract section 17](api-contract.md#17-proposed--independent-government-authority-foundation)
and [proposed ADR 0006](adr/0006-independent-government-authority-foundation.md).
These documents select a reviewable topology; they do not establish qualified
services, actual role separation, permission grants or live authority.

## Proposed provider, not an installed service

| Component | Proposed responsibility |
|---|---|
| Separate Fabric Government SQL database | Full reconstructable intents, ordered outcomes, policy projections and receipts; separate administration/recovery from `ontology_catalog`. |
| Dedicated Government App Service witness/coordinator | Authenticated human admission, OBO journal access, closed provider protocol and currentness verification. Not mounted in the current app or local prototype. |
| Independently administered immutable Government Blob ledger | Signed complete event checkpoints under qualified locked retention and complete non-rollback inventory. Hashes or a stored signature alone are insufficient. |
| Separate Blob head account | Conditional-write serialization and pending/busy state; a recoverable projection, never proof of currentness by itself. |
| Government Key Vault and independent root/approval custody | Pinned runtime signing key, distinct approval keys and externally retained root/genesis; no "latest" key, implicit trust or SQL-admin-only approval. |

Journal SQL reads/writes require authenticated human certificate-backed OBO.
The witness has a separate explicitly configured certificate-backed credential
for its Storage/Key Vault operations only; no SQL service-identity fallback,
default credential chain or change to existing hosted identity behavior.
Roles and their exclusions are design requirements, not provisioned principals.

The initial provider supports only its own genesis, bounded administrative
policy changes and admitted checks/receipt inspection. All ontology operations
remain disabled. This is not a generic event/SQL API, automatic bootstrap,
publication service, evidence loader or app activation.

## Delivery sequence and real remaining gates

| Step | Scope and exit condition |
|---|---|
| AF1 — completed design checkpoint | Independently reviewed section 17, ADR 0006 and this sequence; user merged PR #76. No implementation or live actions occurred in that checkpoint. |
| AF2 — current implementation | Implement the actual closed SQL/witness provider and focused offline tests against the reviewed contract, not another mock-only preparation library. Keep existing I2 dependencies/refusals and pinned SQL/initializer registries unchanged. |
| AF3 — separately approved qualification/genesis | Select protected exact resources/principals, verify custody/permissions and Government storage/transaction/identity behavior, approve finite retention/operating interval and qualify failure/restore behavior before establishing live provider genesis. Implementation or mock tests do not close this gate. |
| AF4 — subsequent draft-first work | Resume the separately versioned catalog contract/migration, exact bootstrap/import transaction and authority adapter only with the established provider and their own reviewed scope. No reuse of old permits or schema-creation authority. |

The current native initializer verifies autocommit-on and binds only its
database-name probe. It is not a binary-DML/transaction writer. Provider byte,
proof and deadline bounds are separate; no promise that old helpers can serve
the new provider unchanged.

## Currentness and failure acceptance

The trust model requires a complete current immutable namespace, externally
pinned genesis/root and verified independent custody. Compare the entire
bounded SQL/immutable histories and head; do not accept a latest-only prefix,
cached policy, timestamp, nonce or valid old signature as current authority.
SQL/head rollback, missing or orphan records, fork, pending intent and unknown
outcome fence rather than trigger tail adoption or automatic recovery.

Qualification must establish the exact proposed Government features, immutable
protection at creation, inventory/currentness assumptions and enforceable
credential surfaces. Public endpoint tables and generic WORM/CAS documentation
are design references, not proof of those properties. If the assumptions cannot
be established, stop and revisit the provider design; do not weaken the gate.
Concurrent-user isolation acceptance remains customer-owned; protocol
correctness/failure tests do not reopen that operator acceptance backlog.

Independent Planner review approved this design checkpoint with no blockers;
it is not user acceptance or platform/security/operational qualification.
Only design documentation is authored here. No code, SQL artifacts, private
inputs, tenant/principal identifiers, target inspection, credentials, data,
permissions, infrastructure or running service changes. The documentation-backed
query-registry test and whitespace checks pass; no provider test or qualification
result is claimed.

---

<a id="proposed-next-scope-governed-bootstrap-and-first-synthetic-catalog-load"></a>

# Prior proposed scope: governed bootstrap and first synthetic catalog load

**Authorization: proposal only. No implementation, schema alteration, data
write, grant, publication, activation or new live inspection is authorized.**
PR #74 merged as `c09bd75`. The completed shell checkpoint below remains valid
for its captured attempt; it is not proof of current target state.

**Independent review:** Planner APPROVED the proposal's source accuracy, scope
and sequencing with no blockers. This is not implementation or live approval.
The documentation-backed query-registry test (one test) and whitespace checks
passed; no runtime suite, private-input inspection or live operation was run
for this proposal.

## Desired first useful result

Recommend loading exactly the checked-in synthetic
[`quartermaster-supply-chain` `0.1.0` draft](../ontology/contracts/fixtures/supply-chain.catalog.json)
as a draft, with preserved definitions, mappings, governance bytes and source
provenance. No fabricated approval, release, use-case assignment, binding,
business-instance data or hosted/UI cutover. Keep the `ontology_i2` name;
this proposal neither renames it nor recreates the installed shell.

This is the desired result of a future separately approved implementation and
live attempt, not a capability supplied by this proposal.

## Verified implementation gaps

- [`sql_contract.py`](../ontology/sql_contract.py#L1-L14) explicitly refuses
  StoreState bootstrap, authenticated use, draft authoring/publication and
  activation. Existing refusals remain unchanged.
- [`SqlDependencies`](../ontology/sql_repository.py#L114-L145) accepts synthetic
  collaborators only. Replacing them with live clients is not deployment.
- The [pinned physical format](../ontology/migrations/0001_i2_direct_dependency.sql#L28-L75)
  permits only `published`/`retired` catalog revisions and constrains ChangeSet
  origin and release approval origin to `mock-import`. The fixture is a draft
  with no reviewer/publication timestamps. It cannot honestly be loaded as-is
  under the current contract.
- [Existing baseline import](../ontology/sql_repository.py#L629-L675) is not
  catalog-only: it imports a mock-published release and first assignment as
  part of the operational-group workflow, which also writes evidence/binding
  state. Do not invoke that workflow to manufacture a catalog import.

Consequently, a two-row seed alone would not enable catalog loading. Do not
make another mock-only bootstrap-preparation library the next deliverable.

## Decisions required before implementation

| Decision | Recommendation / unresolved approval |
|---|---|
| Initial lifecycle | Draft-first, with no release or approval claims. Approve an explicit draft-persistence contract rather than manufacturing a published fixture. |
| Physical compatibility | Design the minimum separately versioned extension for draft state, authenticated administrative provenance and its audit/genesis records. Preserve the existing pinned SQL/manifests; any deployed change needs a new reviewed migration and compatibility decision. |
| Write entry point | A bounded, default-off operator-only bootstrap/import path with a reviewed transaction-owning write boundary. No UI/API mount, arbitrary SQL runner, startup seed or live substitution into synthetic I2 dependencies. |
| Identity and authority | Specify the trusted human identity, current target/catalog scope, authorized administrative action and independent authority/genesis provider. DDL approval, mock roles, unsigned token-claim inspection and private permit files are not publication or durable-authority services. |

The identity, authority and transaction mechanism is an actual blocking design
decision, not an already implemented component. Reconcile it with
[ADR 0004](adr/0004-delegated-ontology-access-and-governed-writes.md),
[ADR 0005](adr/0005-bounded-ontology-migration-and-recovery.md) and the existing
[authority/fence contract](../ontology/sql_contract.py#L83-L125).
Do not silently relax the independent journal/frontier requirement or invent
an approved journal service. If the proposed bounded operation cannot satisfy
it, return for an explicit architecture decision before implementation.

## Proposed implementation sequence, only after separate authorization

1. **Approve the exact persistence contract and migration design.**
   Specify draft representation, new physical-version/retained-reader
   compatibility, administrative origin/audit semantics, generation genesis,
   expected revisions, request identity, finite limits and transaction
   ownership. Existing format IDs/readers must not be redefined. Keep JSON
   Schema 1.0.0 authoritative for catalog content; physical/store versions
   remain separate. This does not authorize applying a migration.
2. **Implement one bounded bootstrap/import operation, not a new framework.**
   Reuse applicable Government profile validation, canonicalization, protected
   configuration, deadline/custody and strict argument patterns. The schema-only
   initializer remains unchanged and must still refuse an existing namespace.
   The new operation requires its own reviewed contract, fixed parameterized
   writes and fresh authorization; no generic SQL or grant management.
3. **Define bootstrap and import as explicit transaction boundaries.**
   Bootstrap concerns FormatRegistry plus StoreState only: exact retained
   format bytes/hash, supplied fresh generation and a zero initial checkpoint.
   First catalog import concerns one version/revision plus the required
   administrative change/audit/receipt records, with a non-null valid head at
   commit. Enumerate the exact row set and checkpoints in the approved contract.
   A separate or combined transaction must be chosen and justified there;
   never leave a partially initialized state and call it usable.
4. **Preserve authority and refusal behavior.**
   [`restore_mode`](../ontology/sql_repository.py#L285-L313) must not be cleared
   to bypass `_control`. A fenced bootstrap is not an active store. Define
   genesis, independently durable intent/outcome acknowledgement and the
   permitted visibility boundary before writing anything. Missing authority or
   uncertain outcome remains fenced; activation is a separate scope.
5. **Load exact synthetic definitions, not operational evidence.**
   Validate the unchanged draft; distinguish raw-input SHA-256 from canonical
   document digest. Preserve array order, IDs, key mappings, source declarations,
   original governance and `2026-12-01` snapshot metadata. Keep logical
   connection/policy handles as metadata, not resolved connections or grants.
   Record trusted import provenance without claiming physical source validation.
   Do not insert Release, assignment/binding, dataset or business-record rows.
6. **Test and independently review the selected operation.**
   Use focused existing unittest suites with injected clients: exact expected
   rows/canonical bytes, default-off behavior, wrong target/format/generation,
   draft retained as draft, unauthorized scope, existing/partial state,
   revision/request conflicts, rollback and unknown commit/acknowledgement.
   No separate harness or modelled-only feature milestone. Mocked tests do not
   qualify live transactions or permissions. Concurrent-user isolation
   acceptance remains customer-owned, not a reopened operator backlog item.

## Failure policy and separate live gates

Reject existing/conflicting control/catalog rows; no upsert, overwrite, adoption,
generation reset, automatic retry or resume. Validate current target state under
fresh approval, not the old empty-shell captures. A confirmed rollback must leave
no partial rows. Unknown commit, lost authority acknowledgement or unconfirmed
closure means unknown/fenced, not rollback success. Separately approved receipt
inspection is not permission to re-execute, repair or clean up.

Before any live change: approve the completed contract, exact migration and
implementation; qualify the selected Government identity/write boundary,
authority/genesis and transaction failure behavior; review exact synthetic
input/output expectations and finite budgets; then obtain fresh target-specific
migration/read/write permits and a coordinated window. Migration, bootstrap,
draft load, publication, activation and hosted integration are not interchangeable
approvals. All prior permits remain consumed or expired.

After an explicitly approved future load, require independent reconciliation
of exact rows, canonical content, revisions, source/governance provenance and
audit/authority receipts, plus zero unintended releases, assignments, bindings
or evidence rows. Hosted reads still require certificate-backed per-user OBO;
no service-identity SQL fallback. Existing fixture UI/API and hosted app remain
unchanged. Current authorization ends at this proposal's review checkpoint.

---

# Completed checkpoint: Fabric schema created — VERIFIED_INERT_SHELL

PR #73 merged as `63c0ef65b997a374b7c6c030efdb49506cb8786d`. The user then
explicitly approved one live schema-only attempt with active PIM and a
coordinated 60-minute no-competing-schema-writers window. Local installed
manager/driver-registration checks passed in **0.014 s**, without a connection.

Fresh read/DDL permits bound the unchanged private Government target/operator,
current artifact hashes and revised query fingerprint to
**`2026-12-15T03:49:43Z`–`04:49:43Z`**. Preparation separately reconciled the
historical identity binding against its old query fingerprint, consumed
authorizations and custody; it did not reuse old authorization, silently change
its fingerprint or perform another Graph lookup.

The **single** initialization ran **`04:02:06Z`–`04:02:23Z`**, attempt
`0f55e6f4-1dd3-4c4a-9ef1-e9f0528a0648`. It returned exit `0`,
`CREATED_UNVERIFIED`, `code: null`, **38 confirmed DDL statements**, complete
capture, confirmed client closure and no in-flight statement. The target now
contains the authored `ontology_i2` schema and 29 empty tables; no row was seeded,
no permission granted and no application/store activated.

Offline custody reconciliation independently of metadata semantics matched
**105 ordered intents, 58 query captures, nine session-control completions and
38 DDL completions**. All **212 exact attempt files** and both consumed-permit
records are canonical, privately protected and reconciled; total written bytes
were **77,580**, within the existing 8 MiB limit. Artifact/config/query/statement
map/permit hashes, authorization projections, timestamps and final receipt
match. No unexpected diagnostic context or missing completion.

Independent Code Reviewer completed the source/metadata comparison with no
unresolved mismatch or missing evidence, approving the artifacts, captures and
new documentation summaries. Combined with the separate custody reconciliation,
the captured attempt now establishes **VERIFIED_INERT_SHELL**. The tool's
original `CREATED_UNVERIFIED` receipt is unchanged.

The review reconciled all **155 authored objects** (29 tables and 126
constraints), **160 ordered columns**, **41 indexes / 79 key entries**,
**37 CHECK expressions**, **53 FKs / 81 endpoint pairs**, exact dbo/inherited
ownership, zero extra user objects/triggers/explicit permissions, unchanged
51 engine-internal rows and **29/29 integer-zero emptiness results**.
All three Q1/Q14 probes passed. CHECK syntax-tree comparison preserved literals,
precedence and NULL semantics; reviewed server renderings were not accepted by
whitespace-stripped hashes. The named FormatRegistry CHECK's column attachment
is semantically equivalent to its source table-level declaration; no constraint
or source bytes were changed.

This is the inert shell observed by this attempt, not ongoing change detection,
populated ontology data, hosted OBO, runtime activation, general platform/
permission qualification, concurrency/recovery/history or production acceptance.
This evidence-only checkpoint changes no runtime, SQL artifacts, permissions,
budgets or application wiring.
No further SQL connection/read/write, retry, repair, seed, grant or activation
follows; consumed permits and all prior/unused evidence remain preserved.

---

# Historical checkpoint: Q14 batch-entry snapshot — offline-reviewed candidate

## Evidence and limited interpretation

After the retained operator result below, the user supplied two session-only
Fabric SQL editor comparisons (reported 2026-12-15 UTC). The full original
controls/Q14 batch returned **`0, 1, 5000, 0, 1, 1, 1, 1, 1, 1, 0`**.
A simpler batch setting implicit transactions off, declaring typed local
variables for transaction count/state, then selecting both saved and live
indicators returned **`0, 0, 0, 0`**.

These are user-supplied observations in separate batches, not agent-reproduced
qualification of the revised full Q14 over ODBC. They establish that the simple
batch had no active transaction and that the full projection's result is not
isolated to the native operator. They do not prove why the observations differ,
that PIM caused the original failure, or that accepting an active transaction
would be safe.

The user's earlier explicit permission to apply needed patches covers preparing
this narrowly scoped offline candidate; it does not authorize another live
initialization, reuse of consumed permits or changing the required zero values.

## Revised fixed Q14 contract

The exact SI2.5 definition below now captures @@TRANCOUNT into an int local
variable, then XACT_STATE() into a smallint local variable, before the full
SELECT projects them under the same transaction_count/transaction_state aliases.
This intentionally samples the **entry to the probe batch**, rather than
evaluating transaction indicators inside the larger projection. It still
requires exact integer **0/0** and every existing lock/implicit/ANSI/arithmetic
value; active/uncommittable/null/invalid transaction results must still stop.

Use the same fixed declarations as the successful simpler manual comparison.
The rest of the full SELECT, all eleven aliases/types, scalar bound, single
result-set requirement, the three Q14 positions, nine controls, 38 pinned DDL
statements, independent worker/controller gates, autocommit verification and
closure/custody rules remain unchanged. No table access, transaction-control
statement, dynamic SQL, added result set, guard bypass or COMMIT/ROLLBACK.
The complete revised batch has not yet been executed against the target; extra
driver results or a nonzero entry snapshot must fail closed, not be drained or
normalized into success.

Only Q14 executable text changes. The query-set hash changes from
`803d18abba449100efb768992bfa24b5411fb10da323f951927ef9aab5c4ef26` to
`53a5c5c2eec01e496356d340a75b0d3f789e759c926006ba978b63f97c4f59e5`.
New read/DDL approvals and permits must bind the revised registry; old permits
remain invalid/consumed. Source/candidate SQL, manifests and statement-map
hashes are unchanged. Deadlines, reservations, buffers, frame/envelope/custody
limits, tool flags, public results and no-retry behavior are unchanged.

The 92-test operator subset and full 162-test adapter suite pass, including
strict zero-entry rejection, stale-query-permit rejection, native
single-batch/projection/type checks and unexpected-result-set rejection;
`git diff --check` passes. Mocked transport does not execute T-SQL or establish
target behavior. Independent Architect review approved this offline candidate
with no blocking defect, after tracing the contract, native transport and both
admission gates. Entry sampling is not a guarantee of transaction state
throughout/after the probe. Fresh explicit live approval remains separate.

---

# Historical checkpoint: Q14 transaction-state mismatch identified — before DDL

PR #72 merged as `bbca00c`, with all seven checks successful. Following the
user's reported PIM activation and explicit instruction to try again, one fresh
schema-only attempt used new read/DDL permits bound to
`2026-12-14T22:50:50Z`–`23:50:50Z`. The attempt ran from `22:51:04Z` to
`22:51:12Z`: exit `1`, `BLOCKED_BEFORE_DDL`, `code=eligibility-denied`,
confirmed client closure, incomplete capture, zero confirmed DDL and no
in-flight DDL ordinal.

The complete worker/controller/custody path now retained the rejected Q14:
**16 intents, seven query captures, nine session-control completions and zero
DDL intents**. Offline inspection reconciled both consumed-permit linkages,
artifact/query/configuration bindings, the six preliminary captures, control
completions, the private final receipt and the rejected result.

The only Q14 mismatch was **`XACT_STATE() = 1` instead of `0`**;
`@@TRANCOUNT = 0`, lock timeout, implicit-transaction setting and all required
ANSI/arithmetic options matched. The preliminary database identity/permission/
absence checks passed. Do not describe this as an observed permission denial,
attribute prior failures to PIM or infer that the transaction is safe. The
earlier missing results remain missing.

[Microsoft's XACT_STATE contract](https://learn.microsoft.com/en-us/sql/t-sql/functions/xact-state-transact-sql?view=sql-server-ver17)
defines `1` as an active committable user transaction, not no transaction.
General documentation does not qualify this observed combination as a benign
ODBC/Fabric exception. There is no evidenced safe code patch yet: retain the
exact gate; do not accept `1`, issue COMMIT/ROLLBACK or retry DDL to discover
whether it works. The next investigation should distinguish engine/request
context from client behavior with separately scoped session-only evidence,
not another unmodified initialization attempt.

An initial local preparation helper stopped while fsyncing the parent directory
after writing one unused owner-only read permit: it mistakenly applied a
private-file permission requirement to the trusted, readable `.local/` directory.
The session-only helper was corrected without changing permissions or production
guards; a differently named fresh permit pair was then prepared. This failure
preceded SQL connection/token acquisition. Preserve the unused partial permit
as well as all consumed permits and custody; the temporary helper was removed.

No schema or tables were created. Both actual-attempt permits are consumed;
the previous window is not reusable authority. No further SQL request, driver
connection, repair, rollback, cleanup, guard relaxation, seed, grant or activation
followed. No runtime, query, schema artifact or operational-budget patch is
included in this evidence checkpoint.

---

# Reviewed baseline: complete worker rejected-capture custody — offline correction

## Latest attempt and incomplete prior correction

PR #71 merged as `1bc3884`, with all seven checks successful. Following a fresh
explicit approval, new read/DDL permits bound the coordinated window
`2026-12-14T22:06:12Z`–`23:06:12Z`. The single initialization attempt ran from
`22:09:38Z` to `22:09:45Z` and again returned `BLOCKED_BEFORE_DDL`,
`code=eligibility-denied`, confirmed client closure, incomplete capture, zero
confirmed DDL and no in-flight DDL ordinal.

Private custody again has 16 intents, six preliminary query captures and nine
control completions, ending at first Q14; there are zero DDL intents. Q14 is
still absent. **The previous fix was incomplete:** it moved controller admission
after custody but missed the worker's independent admission before forwarding.
Neither that fix's controller-only tests nor its review established the complete
worker/controller/custody path. The exact session mismatch remains unknown.
Do not claim that a rejected worker capture was retained or infer its values.

Complete the already-approved evidence-retention objective across both gates,
offline only. Both new permits are consumed; preserve all permits/custody and
do not reuse either coordinated window. No further live request, retry, DDL,
guard relaxation, rollback, repair, cleanup, seed, grant or activation follows.

## Closed rejected-query handoff

Keep the worker's canonical-envelope validation and independent semantic
admission. On semantic rejection of a canonical bounded query result, latch the
worker's stopping state **before forwarding** the result. The existing
`completed` frame may then have exactly one optional `admission_error` string:
`result-invalid`, `eligibility-denied` or `verification-failed`. This extension
is valid only for the expected registered query/index and `capture=true`,
never a control/DDL, null value, arbitrary code or extra field. Preserve the
legacy happy frame unchanged. Follow the frame with the same bounded raw capture;
do not queue an additional error frame that could interfere with close.

The worker must reject any subsequent execute command without native dispatch,
even if the controller's checks would disagree; close/cancel remains available.
The controller validates the closed frame, obtains and durably saves the existing
capture, then runs its unchanged independent semantic check and also honors any
worker rejection even if its own check passes. Neither capture/ACK nor
`completed` with a rejection means admission or verification. Malformed envelopes
still use the existing error-only path without forwarding their payload.

This narrowly extends the private completion frame; it adds no file or ACK and
does not change public results, error text, queries, controls, permits, data
scope, buffer/frame/custody caps, deadlines/reservations, combined one-second
controller validation accounting, closure/prefix/UNKNOWN precedence or retry
policy. Old missing captures remain unrecoverable.

Regression coverage must run the **actual worker, controller and custody writer
together**, using real anonymous pipes and owner-only temporary files but mocked
native/identity/filesystem-classification boundaries, for both pre-DDL Q14 and
post-DDL emptiness rejection. Also cover worker refusal of a follow-up execute,
malformed-envelope nonforwarding, strict rejection-frame validation and a worker
rejection that the controller alone would accept. Independent review and
publication are separate from live authority. All 159 adapter tests passed,
including the new worker/controller/custody integration. Independent Code
Reviewer approved both stop gates, the handoff, tests and documentation without
substantive findings, and separately passed 47 affected tests (a subset).
Published in PR #72, merged as `bbca00c`, with all seven checks successful.
The separately authorized attempt above establishes live rejected-capture
retention, not successful initialization or general platform qualification.

---

# Historical successor: preserve rejected private captures — incomplete worker coverage

## Initialization result and boundary

PR #70 merged as `4d8ad48`, with both checks successful. The user separately
approved one schema-only initialization and a coordinated 60-minute window.
Fresh read/DDL permits bound `2026-12-14T21:54:08Z`–`22:54:08Z`.
The single attempt ran from `21:54:16Z` to `21:54:23Z`: exit `1`,
`BLOCKED_BEFORE_DDL`, `code=eligibility-denied`, confirmed client closure,
incomplete capture, zero confirmed DDL and no in-flight DDL ordinal.

Offline custody reconciliation confirmed six preliminary query captures and
nine session-control completions, then an intent for the first Q14 session-state
check. There were **zero DDL intents**. The first Q14 failed semantic admission;
the implementation checked its values before durable custody, so those rejected
values were not saved. Do not infer the mismatching option, lost result values
or a permission fault. Rechecking a different session cannot recover that result.
No schema or tables were created by this attempt.

Both permits are consumed and remain preserved with all earlier custody.
No retry, new live read, transaction repair, rollback, adoption, cleanup,
installation, seeding, grant or activation follows. The user explicitly approved
only the following offline evidence-retention correction. Any further live
attempt needs fresh approval and new permits; the prior window is not reusable
authority.

## Evidence before semantic admission

For each fixed query, retain existing canonical, bounded, closed-envelope
validation before sending its existing private capture to custody. Custody
must durably write/fsync the same `NNN-capture.json` and acknowledge completion
**before** the controller applies exact projection/type/literal/eligibility
checks through `AdmissionState`. A malformed/noncanonical envelope or nonempty
diagnostic list still fails before capture submission.

Preserve the same semantic checks: a rejected capture must stop before any next
intent or SQL dispatch and keep `capture_complete=false`. A saved capture or
completion ACK proves custody of a returned result, **not admission, successful
verification or permission to continue**. Failed captures remain private;
public result/error/CLI fields and legacy files are unchanged. Existing failed
receipts cannot recover missing captures retroactively.

Split parsing/canonical validation and semantic admission around the existing
custody ACK, but charge their combined elapsed time to the **same one-second**
local-validation allowance. Keep the existing two-second ACK deadline and
15-second per-operation reservation, global/permit deadlines, cleanup/final
budgets, frame/envelope/custody caps, protocol, operation order, confirmed-DDL/
UNKNOWN precedence and no-retry behavior. No new file, flag, query, control,
grant, default or live entry point.

All 155 adapter tests pass, including five new regressions and the 85-test
operator subset. Independent Code Reviewer approved implementation, tests,
contract and README without substantive findings. Published in PR #71, merged
as `1bc3884`; the later live attempt exposed incomplete worker-side coverage as
recorded above.

---

# Historical checkpoint: preliminary Fabric reads passed — DDL pending

PR #69 merged as `9584a19`, with all seven checks successful. Following separate
explicit approval, one fresh metadata-only attempt ran on 2026-12-14 from
`21:48:45Z` to `21:48:52Z`. It returned **`READ_CHECKS_PASSED`**, exit `0`,
complete capture and confirmed client closure. No DDL was dispatched.

Offline reconciliation of private custody validated all six ordered
Q1–Q5/Q12b intents/captures, exact projections/types, artifact/query/config/
permit hashes, consumed-permit linkage and the final receipt. Observations:
exact configured database binding; database `VIEW DEFINITION`, `CONTROL` and
`SELECT`; positive `dbo` principal ID; absent `ontology_i2`; zero visible
non-Microsoft non-internal objects and database-level DDL triggers. Q12b
separately captured **51 engine-internal rows**, not user objects. These are
visibility-filtered, non-atomic preliminary observations, not proof of general
emptiness, concurrency exclusion, schema compatibility or hosted OBO access.

The new permit is consumed; preserve all permits and custody. No retry, DDL,
seeding, grants, installation or activation is authorized by this success.
The next step is a **separate explicit DDL approval** for the already reviewed,
pinned schema-only candidate: 38 ordered statements (one schema owned by `dbo`,
29 tables, three head foreign keys and five indexes), with the nine fixed session
controls, repeated pre-DDL admission, Q14 session checks and fixed post-DDL
metadata/zero-row verification. Create fresh read and DDL permits under a
coordinated schema-change window; do not reuse this standalone read permit.

The approved candidate's failure policy remains non-atomic: stop on the first
error/uncertainty without retry, rollback, adoption, repair or cleanup; a committed
prefix may remain. Refuse any existing `ontology_i2` schema. Full confirmed
creation still yields `CREATED_UNVERIFIED` until independent offline semantic
reconciliation; no permission grants, data loading or store activation follows.
Detailed DDL authorization and custody requirements below remain unchanged.

---

# Reviewed baseline: bounded connection-context notices — offline correction

## Evidence and authorized scope

PR #68 merged as `ae3e1da`. The separately approved single read attempt on
2026-12-14, `21:37:07Z`–`21:37:14Z`, stopped during connection negotiation with
`BLOCKED_BEFORE_DDL`, `code=diagnostic`, confirmed client closure and zero
metadata-query intents/completions. A complete private diagnostic identifies a
SQL Server informational database/language-context notice. This is not a
database-name, visibility or permission check and does not establish readiness.
The fresh read permit is consumed; preserve both attempts' permits and custody.

The user explicitly approved an **offline-only correction** for known connection
notices after this result. No further live attempt, token/Graph/SQL request,
installation, login/account change, DDL, seeding or grant follows from it.
The correction and nine mocked regressions pass all 150 adapter tests, including
the 80-test operator subset. Independent Code Reviewer approved implementation,
tests and contract without substantive findings. Published in PR #69, merged as
`9584a19`, with all seven checks successful.

## Narrow exception to unexpected-diagnostic rejection

Only a DBC-handle (`2`) `SQLDriverConnectW` returning `SQL_SUCCESS_WITH_INFO`
(`1`), with no attribute, may admit these exact complete diagnostic records:
SQLSTATE `01000`, native code `5701` or `5703`. These are informational database/
language-context notices, not evidence that the desired context was selected.
Do not match message text or accept other SQLSTATEs, native codes, calls,
handle kinds or triggering return codes.

Accept only after **one to eight** such records and a terminal `SQL_NO_DATA`.
Record nine is a terminal probe only: any other result fails, without retaining
partial context. All records retain the existing complete length/encoding/
native-written-terminator validation. Share the existing **1,024 UTF-8-byte**
diagnostic-text cap and remaining envelope allowance across the entire chain,
not per record. Guard cancellation/deadline/permit admission before subsequent
retrievals, including the terminal probe. Existing independent watchdogs apply;
do not increase buffers, envelopes, custody limits, timeouts or reservations.

Stop at the first unexpected record, retaining its private validated provenance
if complete; never search later records for an acceptable replacement.
Previously admitted notices are not failures and do not supply private failure
context. Malformed/truncated records or exhausted chain/text bounds fail without
partial context. `SQL_SUCCESS_WITH_INFO` with no records still fails. Every
other unexpected diagnostic remains fatal, including these same notices outside
the exact exception. Keep connection closure tracking before inspection and all
postconnection autocommit/driver checks and metadata target/admission checks.
Do not persist raw notice messages or add a bypass, retry, flag or live mode.

Microsoft references:
[SQLDriverConnect diagnostics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldriverconnect-function?view=sql-server-ver17),
[ODBC diagnostic handling](https://learn.microsoft.com/en-us/sql/connect/odbc/diagnostics?view=sql-server-ver17)
and [Database Engine messages 5701/5703](https://learn.microsoft.com/en-us/sql/relational-databases/errors-events/database-engine-events-and-errors-5000-to-5999?view=sql-server-ver17).
These general contracts do not qualify the actual Government target.

---

# Reviewed baseline: bounded private diagnostic context — offline scope

## Goal and boundary

Following merged PR #67 (`3c22cc7`), add enough **private, bounded** diagnostic
context to distinguish a future native failure without retaining raw messages.
The recorded connection/setup failure is not diagnosed by this change.
Work is offline only: no token acquisition, Graph lookup, native driver loading,
connection, SQL, installation, permit generation/reuse or retry is authorized.
The reviewed baseline below remains normative except for these narrowly
specified error-frame/private-finalization extensions.

Architect approved this contract after all six required clarifications were
incorporated. Implementation, independent mocked tests and independent Code
Reviewer approval are complete. All 141 adapter tests and 291 contract tests
passed; catalog validation and whitespace checks passed. Published in PR #68,
merged as `ae3e1da`, with all seven checks successful. Preserve all unrelated/
private work and consumed evidence.

## Closed private context

One first validated native diagnostic may reach the existing private `final.json`.
It never enters `OperatorResult`, exception text/repr, public CLI JSON or shared
summaries. The complete closed object has exactly six fields:

| Field | Exact admission |
| --- | --- |
| `phase` | `connect`, `execute` or `close`, bound to the task at launch. |
| `call` | Triggering ODBC function from the matrix below, never the diagnostic retrieval function. |
| `attribute` | Exact integer from that call's matrix entry, excluding booleans; otherwise JSON `null`. |
| `sqlstate` | Five native SQLWCHAR units individually in ASCII `A-Z`/`0-9`, followed by a native-written NUL. |
| `native_code` | Signed 32-bit integer, excluding booleans. |
| `return_code` | Triggering call's actual signed 16-bit SQLRETURN, excluding booleans; not diagnostic retrieval's result. |

| Admitted triggering call | Allowed `attribute` |
| --- | --- |
| `SQLSetEnvAttr` | `200` |
| `SQLSetConnectAttrW` | `102`, `103`, `1256` |
| `SQLGetConnectAttrW` | `102` |
| `SQLSetStmtAttr`, `SQLGetStmtAttr` | `0`, `27` |
| `SQLAllocHandle`, `SQLFreeHandle`, `SQLDriverConnectW`, `SQLDisconnect`, `SQLExecDirectW`, `SQLBindParameter`, `SQLNumResultCols`, `SQLDescribeColW`, `SQLFetch`, `SQLGetData`, `SQLMoreResults`, `SQLGetInfoW` | `null` |

`SQLGetInfoW`'s fixed information type `7` is not an attribute and is not retained.
Do not capture parameter ordinals, handle types/values, pointers, SQL, connection
strings, row values or arbitrary function/attribute names. `SQLCancelHandle`
and `SQLGetDiagRecW` are not admitted triggering-call labels.

## Native validation and phase provenance

Preserve the existing one-record bounded diagnostic inspection and fatal stop
on **every** unexpected record, including warnings. Only `SQL_NO_DATA` means no
record. Retain codes only after the complete first record passes
`SQLGetDiagRecW == SQL_SUCCESS`, existing message-length/UTF-16/UTF-8/aggregate
bounds and message termination. Initialize the SQLSTATE terminator nonzero so
an unwritten terminator cannot pass. Truncation, invalid lengths/encoding/state
or missing terminators fail without partial context; never inspect a later
record for a replacement. The deliberate environment ABI probe remains outside
this unexpected-diagnostic mechanism.

Pass the triggering call, actual return code and permitted attribute explicitly
through `checked`, `allocate` and `free`, including parent-handle inspection
after allocation failure. Never inspect a successfully freed handle.
An internal exception may carry a validated five-field native record before
phase binding; only a complete six-field context crosses a process boundary.
Its exception string/repr remains the existing closed error code.

Bind phase immutably when launching each serialized native task. `_thread_call`
copies validated primitive metadata with that captured phase **before** its
completion event. Execute finishing after a close request remains `execute`;
statement freeing inside execute is also execute. Only the separate teardown
task is `close`. No shared mutable current-phase/current-call attribution.
Cancellation remains raw and diagnostic-free; an observation during overlapping
cancellation does not establish causation.

## IPC, custody and failure precedence

Admit exactly legacy `{"error": code}` or error-plus-complete-context frames.
The latter requires the existing `diagnostic` error code and the exact validated
context. Reject null/partial/extra/malformed context. Apply the same optional,
non-null context rule to the existing finalization request, with independent
validation at the controller and custody writer. When absent, preserve legacy
receipt shape. The existing final acknowledgment remains `{"ack":"final"}`.

Keep the first validated diagnostic independently of the primary public error.
Later teardown cannot overwrite earlier context or alter existing primary-code,
closure, confirmed-prefix or UNKNOWN precedence. If the primary error has no
diagnostic and close supplies the first one, retain it as `phase=close`: this
describes teardown, not the original cause. Close-task errors must preserve
context through the role boundary and controller cleanup catch. Neither context
nor a closed acknowledgment replaces actual closure/death confirmation.

No new acknowledgment, file, flag, query, permit, retry or fallback; no increase
in frame/envelope/custody limits, deadlines or reservations. Optional context is
charged to existing encoding/IPC/final-receipt caps. Old summaries/receipts remain
readable. Tests must cover provenance, complete-record rejection, typed enums,
IPC/custody rejection, first-context/cleanup precedence and public redaction,
using mocked native/token/network operations only. Any subsequent live attempt
still requires fresh explicit approval and fresh, non-reused permits.

---

# Reviewed baseline: bounded operator initialization tool — offline implementation

## Goal

Design and implement a **default-off, operator-only initialization tool** restricted
to the pinned schema-shell candidate and SI2's fixed queries/controls. User-expanded
authorization covers design and offline implementation, not execution against SQL.
Supplied branch: `feat/ontology-operator-initialization-tool`; supplied baseline:
`d817885` (not independently reverified during this planning update).

Review basis: Architect original contract, ABI addendum and focused Turn 3
amendment; Planner independently **APPROVED** that contract. Backend reported all
Turn 3 concerns resolved subject to the exact CLI dumpability narrowing below,
which Planner independently **APPROVED**. Architect **APPROVED** the final
wording in Turn 4 and independently **APPROVED** this consolidation (lines
1–382 at review) in Turn 5, with no substantive gaps. Architect Turn 7
**APPROVED** all four implementation fixes, including the deadline claim.
Offline implementation, independent tests and implementation review are
complete: final Code Reviewer **APPROVED** all four production files, all four
test files and the current plan (lines 1–390 at review). Documentation review's
sole wording correction was applied before publication. PR #65 merged as
`600cc40281c948989ccf185dd8351ad85cc16cae`; all seven checks passed.
These offline approvals do not qualify or authorize live work. Subsequent
limited approvals and the blocked local prerequisite are recorded below;
no credentials were requested and no SQL was attempted in that phase.

## Scope / Out of scope

This successor supersedes the historical schema-preparation plan's manual-client,
no-runner/no-new-transport restriction **only for this authorized offline tool**.
SI2's pinned transformation, object inventory, absence/ownership rules, fixed SQL,
capture semantics, non-atomic failure policy and separate live gates remain
normative. Earlier completed schema-preparation work is preserved below as
historical, not an executable backlog. Do not duplicate or alter SI2 SQL.

Planned paths:

- `ontology/operator_initialize.py`: thin redacting CLI.
- `ontology/adapters/operator_initialization.py`: admission, process supervision,
  permits, budgets, custody-writer role and safe results.
- `ontology/adapters/operator_initialization_queries.py`: immutable SI2 text,
  phase sequences and projection/type specifications.
- `ontology/adapters/operator_initialization_odbc.py`: snapshot-only startup,
  verified native bindings and real bounded ODBC worker.
- Focused `ontology/adapters/test_operator_initialization*.py` offline tests;
  documentation stays in this existing `docs/plan.md`.

No arbitrary SQL, SQL/ordinal/artifact-path/connection-string CLI arguments,
generic splitter, whole-file execution, seeds, grants, transactions, rollback,
adoption, repair, cleanup, retries, reconnects, resume, activation or runtime
wiring. Candidate flags remain inert; original artifacts/checksums/checkers and
standalone preflight behavior remain unchanged. No new dependency or qualification
record layer. No inspection of private `ontology/.local/` during implementation
review/testing; use synthetic temporary fixtures.

No frontend/API work: leave `ontology/web/src/`, `ontology/api/` and hosted
`foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`,
`foundry/tools/` unchanged. Also exclude data preparation in `fabric/notebooks/`
and infrastructure in `infra/bicep/`; no replacement frontend/backend trees.

### OI contract — closed admission and executable bytes

Library surface: `run_initialization(*, enabled=False, mode, config_path,
read_permit_path, ddl_permit_path=None, custody_directory)`. Mode is exactly
`read` or `initialize`; CLI mirrors these inputs and requires
`--allow-operator-initialization`. Missing opt-in returns `disabled` before
configuration access, optional imports, subprocesses or identity work. After
successful admission select the **real** transport by default; injection seams
exist for offline tests, not as the only implementation.

All JSON objects are closed; reject duplicates, unknown/missing fields, coercions,
nonfinite values and malformed types. Permits are owner-only, securely opened
without symlink traversal, nonempty and at most **16 KiB** each. Types:

- `Hash`: lowercase `[0-9a-f]{64}`; `ID`: canonical lowercase UUIDv4.
- `Reference`: `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`, opaque, not a path/URL.
- `UTC`: valid `YYYY-MM-DDTHH:MM:SSZ`, no fractions/offsets/leap seconds.
- `expected_user_oid`: canonical lowercase nonzero UUID, not necessarily v4.
- `version`: string `"1"`; `limits_id`: `"operator-init-linux-v1"`.
- Integers exclude booleans. Require `not_before_utc < expires_utc`, duration
  at most **3,600 seconds**, and enough remaining time for the planned attempt.

Both permit variants contain exactly `version`, `permit_id`, `mode`,
`approval_reference`, `operator_reference`, `config_sha256`, `expected_user_oid`,
`not_before_utc`, `expires_utc`, `query_set_sha256`, `limits_id`,
`custody_reference`. Mode is `read` in the read permit, `initialize` in the DDL
permit. IDs, hashes, timestamps and reference fields use the types above.
DDL additionally requires `read_permit_sha256`, `source_sql_sha256`,
`source_manifest_sha256`, `candidate_sql_sha256`, `candidate_manifest_sha256`,
`statement_map_sha256`, `owner` exactly `"dbo"`,
`schema_change_window_reference`, and these four literal-true fields:
`accept_existing_database_control`, `accept_non_atomic_committed_prefix`,
`allow_session_controls`, `allow_verification_reads`.

Initialization requires both permits; read permission never admits controls or
DDL. Bind the read permit's raw snapshot hash and require agreeing configuration,
operator, user, custody and query-set bindings. Each read permit is usable once,
either standalone or within initialization; a consumed standalone permit cannot
be reused. Reserve IDs under one custody-wide exclusive lock with durable
exclusive-create consumption records. A crash/failure after either reservation
permanently consumes that reservation; no refund or partial-attempt continuation.
No credentials before all required reservations are acknowledged durable.
Permits are local assertions, not signed authority or SQL grants; replay
protection is local to the selected custody directory, not global/tamper-proof.

The supervised ODBC worker starts in a **snapshot-only role**, before credentials,
native driver loading or connection. It securely reads configuration, permits
and all four artifact files once within **20 seconds aggregate**, using bounded,
no-follow, owner/traversal and before/after-stat checks appropriate to each file.
Initialization-only `load_initialization_config_snapshot(path)` hashes and
strictly parses the **same raw bytes**, retaining immutable `OperatorConfig`;
configuration is at most **16 KiB**. Reuse `GovernmentDatabaseProfile.validate`
and the existing config schema/identity policy, not `load_config`'s reread or
preflight's synchronous connection/cleanup enforcement. Do not alter preflight.

Validate retained snapshots against:

- SI2 source SQL hash
  `e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3`,
  source manifest raw hash
  `cb5b925b41f25c0317425bf8f50b4d6ab3a7e2c2dceb4236ae3167686334fe08`
  and original `check_artifact` assessment.
- Candidate SQL hash
  `bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c`,
  exact SI2 transformation, canonical closed candidate manifest, its permit-bound
  raw hash, inventory and all **38** ordered offsets/lengths/slice hashes.
- Existing SI2 limits: each SQL at most **1 MiB**, candidate manifest at most
  **65,536 bytes**; preserve existing source-manifest bounds.

Report bounded validated config/permit data and hashes/map identity to the
supervisor for agreement checks before releasing credentials. Execute only
slices of worker-retained validated candidate bytes; never reopen artifacts for
execution or accept SQL payloads. Hash a deterministic representation of the
exact SI2 Q1–Q14 definitions (including Q11/Q12 variants), **29 literal Q13
expansions**, nine controls and immutable phase sequences. Permits bind that
query-set hash and statement-map hash. Only Q1 receives its bound private
catalog parameter; all other operations resolve fixed worker-owned identities.

### OI contract — ABI, identity and native capture

Support only little-endian Linux **aarch64 or x86-64**, CPython **3.13**, glibc,
unixODBC **2.3.12 non-legacy LP64**, two-byte `SQLWCHAR`, Microsoft Driver **18**.
The reported actual host (aarch64, glibc 2.39) is in the intended envelope, not
qualified. Verify every used prototype against matching official 2.3.12 headers
without installation; declare every `ctypes.CDLL` argument/return type.
Native sizes in bytes: CHAR 1; SMALLINT/RETURN/USMALLINT/WCHAR 2;
INTEGER/UINTEGER 4; LEN/ULEN/SETPOSIROW/BIGINT/UBIGINT and pointers/handles 8.
Use signed/unsigned native types correctly, unsigned-16 UTF-16LE WCHAR buffers,
never Linux `c_wchar`; lengths have API-specific byte/character units.

Before credentials/connections, check architecture, byte order, sizes/alignment,
library ELF architecture and trusted same-build provenance of resolved manager
library and `odbcinst`. Bounded `odbcinst -j` must report LEN/ULEN/SETPOSIROW
eight bytes. An isolated environment-handle-only expected manager diagnostic,
with aligned sentinel/guard buffers, must corroborate two-byte WCHAR SQLSTATE,
lengths and intact guards without driver loading/network. Reject ambiguous
resolution/provenance, legacy/WCHART builds, unknown versions or inconclusive
probes as `abi-unverified`. Upstream definitions/version strings alone do not
establish installed build flags or native-library safety.

Require existing AzureUSGovernment **CLI user** identity, exact configured
tenant/subscription and permit-bound user OID. Defensively validate token claim
shape, identity, audience and expiry; unsigned inspection is not authentication;
SQL validates the bearer token. No login, account/cloud switching, Graph,
credential chain, service identity or commercial/Warehouse fallback.
Preserve Government authority/resource/scope and exact allowlisted host plus
generated physical Initial Catalog. Use Driver 18, encryption,
`TrustServerCertificate=no`, hostname validation, pooling off, autocommit on,
`ConnectRetryCount=0` and finite explicit login/query timeouts. Reuse existing
token packing semantics, not preflight's connector. No credentials in argv,
logs, evidence or deliberate token files. This is not hosted OBO authorization.

Capture uses row-array size one, bounded metadata and explicit `SQLGetData`
buffers of at most **16,385 two-byte units per text cell**, with length/encoding/
UTF-8 checks before retaining strings. Reject unknown lengths, truncation,
unsupported types/returns and repeated overflow concatenation. Preserve SI2's
exact compact sorted-key ASCII-escaped envelope and scalar types; incrementally
charge punctuation, escaping, names and values before append. Limits:

| Capture item | Maximum / rule |
| --- | --- |
| Accepted metadata rows | 512; observing row 513 fails |
| Scalar result | Exactly one row |
| Text cell or column-name value | 16,384 UTF-8 bytes |
| Encoded SELECT envelope plus transient diagnostics | 65,536 bytes |
| Diagnostic text | 1,024 UTF-8 bytes each; 4,096 aggregate per submission |
| Private attempt files | 8 MiB aggregate |
| Sanitized shared summary | 65,536 bytes |

Use bounded `SQLGetDiagRecW`, never drain an arbitrary chain; unexpected,
truncated or unknown-length diagnostics stop. Raw diagnostics stay transient
in the worker; only fixed error codes cross IPC. SELECT permits exactly one
fixed-projection tabular result; controls/DDL none. Check `SQLMoreResults`
within the submission deadline; unexpected results stop without draining.
No fetch-all, implicit stringify, clipping-to-PASS or unbounded serialization.
Private captures are non-overwriting and durable before advance. Missing,
oversize or incomplete captures block verification.

These are logical capture and separately bounded scratch/construction limits,
**not a 64-KiB driver-allocation ceiling**. Driver internals may allocate more;
process limits are containment, not per-query allocation/RSS proof. A stronger
native-memory requirement would require a separately reviewed decision.

### OI contract — supervisor, custody and finite budgets

Fresh subprocesses, not inherited forked driver state; private inherited
anonymous pipes, no shell/pickle/sockets. Parent I/O is nonblocking. Reject
oversized headers before allocation, malformed schemas, unsolicited frames and
sequence mismatches. Network-order four-byte framing permits exactly
**65,536 payload bytes** for an envelope, with separate identity/status control
frames capped at **4,096 bytes**; no wrapper reduces the envelope limit.
Bootstrap uses separately typed bounded control frames; artifact SQL never
crosses IPC. Worker receives no custody descriptors or output-path authority.

The custody-writer role alone performs custody traversal, directory checks,
locks, exclusive consumption records, captures and fsync, with fixed
parent-generated filenames and no-follow directory-relative operations.
Require trusted local storage, not network/FUSE. Watchdog performs no filesystem
reads/traversal/writes/fsync, native calls or blocking child waits; snapshot work
is supervised. Poll child status with bounds; never synchronously flush/join a
stalled writer. Process creation/scheduling are ordinary OS assumptions, not
guarantees against kernel failure or uninterruptible tasks.

Exactly budget custody acknowledgements: startup attempt-open/pins plus read
consumption and, for initialization, DDL consumption (**at most three**);
for **every SQL submission**, durable intent **before dispatch**, then durable
completion/capture **before advance**; termination has one final receipt.
Each acknowledgement, including lock/write/fsync, has a **two-second** maximum.
No unbudgeted custody operations. Missing acknowledgement stops dispatch;
partial files are not complete; outstanding submitted outcomes remain uncertain
where applicable.

Supervisor dependencies, imports and protections are established in **untimed,
precredential setup**. Only after that setup completes does the **1,860-second
supervised-attempt clock** start: at most 60 seconds bootstrap plus 1,800 seconds
connected capture. This is **not a total CLI wall-clock guarantee**; untimed
setup does not authorize credential acquisition, authentication, connection or
SQL. Architect Turn 7 approved this timing clarification and all four fixes;
final Code Reviewer approval completes the offline implementation review.

| Fixed limit (`operator-init-linux-v1`) | Maximum |
| --- | ---: |
| Supervised attempt, after untimed precredential setup | 1,860 s |
| Supervised bootstrap | 60 s |
| Connected capture, starting before connect, including teardown/finalization | 1,800 s |
| Connect/login | 15 s, plus 1 s local reservation |
| Submission execution/fetch/results/diagnostics | 10 s |
| Aggregate local validation/encoding/IPC per submission | 1 s |
| Custody acknowledgements per submission | 2 × 2 s |
| Cancellation / disconnect-free / kill-reap observation | 1 / 2 / 1 s |
| Final receipt plus local finalization reservation | 3 s |
| SQL lock timeout | 5,000 ms |

Supervised bootstrap allocates snapshot reads **20 s**, ABI checks **10 s**, two CLI
invocations **20 s**, startup acknowledgements **6 s**, local processing **4 s**.
Unused bootstrap time does not extend connected capture. For `N` mandatory
remaining SQL submissions, reserve **R = 15*N + 4 + 3 seconds**; before connect
add **16 seconds**. Before DDL 1 include all 38 DDL and complete verification.
Recompute before every intent and dispatch, charging elapsed acknowledgement
time, not resetting budgets. Require fit within supervised-attempt/connected monotonic
bounds and every applicable permit window (both for initialization). Convert
UTC expiry at admission into nonextendable monotonic bounds and also recheck
UTC before dispatch; clock rollback never extends authorization.
These are offline design bounds, not qualified effective live timings.

Worker executes only one parent-authorized operation at a time; durable intent
records the in-flight boundary first. Error, expiry or cancellation stops
dispatch immediately. Attempt `SQLCancelHandle` without blocking the watchdog;
hung connect/cancel/diagnostics/disconnect/free triggers bounded process-group
termination and reap observation. Never wait indefinitely. Failure to confirm
death/closure is UNKNOWN; client death proves neither server cancellation nor
rollback.

Before native loading, worker limits: `RLIMIT_AS` **1 GiB** soft/hard,
`RLIMIT_STACK` **8 MiB**, `RLIMIT_NOFILE` **64**, CPU soft/hard **120/125 s**,
`RLIMIT_FSIZE=0`, `RLIMIT_CORE=0`, dumpability disabled; empty stdin,
discarded stdout/stderr and designated IPC descriptors only. Custody writer:
core disabled, address space **256 MiB**, per-file limit **8 MiB**, separately
enforced **8-MiB aggregate**. Limit-setting failure blocks startup.

Each of the **two fixed Azure CLI commands** has a private process group,
no shell, `/dev/null` stdin, discarded stderr and nonblocking stdout capped at
**65,536 bytes before append**. Execution/capture: **8 s**; termination:
**0.5 s SIGTERM**, then **1.5 s SIGKILL/reap observation**, total **10 s**.
No retry, indefinite reap or descendant-pipe draining; unconfirmed group
termination stops the attempt. A minimal launcher applies pre-exec limits
without `preexec_fn`: address space **1 GiB**, CPU soft/hard **8/9 s**,
descriptors **64**, core zero. Do not apply worker zero-file-size limits to CLI.

**Approved dumpability narrowing:** Supervisor and ODBC worker disable
dumpability before handling tokens. The CLI launcher disables dumpability
before exec and applies inherited `RLIMIT_CORE=0`; post-exec Azure CLI
nondumpability is not guaranteed. Neither setting guarantees exclusion from
privileged crash collectors, privileged inspection, swap or other external
persistence. Failure of required limit/dumpability setup blocks identity work.
The tool neither deliberately persists nor logs tokens; Azure CLI maintains its
own cache. Python copies, complete erasure and host-wide nonpersistence are not
guaranteed. These roles are containment, not a sandbox against malicious native
code.

### OI contract — sequencing, outcomes and separate live gates

Read mode executes only SI2 preliminary Q1–Q5/Q12b: no session mutation,
table-content reads or DDL. Initialize mode re-admits context, establishes
the nine controls, checks Q14, repeats preliminary admission, checks Q14
immediately before DDL 1, submits the **38** slices individually, then Q14
and all SI2 Q1–Q12b/29 Q13 verification captures in the fixed sequence.
Existing `ontology_i2` even empty/matching, outside user objects, unknown
visibility, missing CONTROL/SELECT or owner mismatch block. `dbo` and
non-atomic committed-prefix acceptance are explicit; the change window is
administrative coordination, not atomic exclusion.

Return bounded safe fields: version, attempt ID, mode, disposition, closed
code, confirmed prefix, in-flight ordinal, closure/capture flags, artifact
hashes, custody reference and caveats. Keep SI2's evidence requirements in
private captures/safe summaries; no private targets/principals, unexpected
names, raw CLI/driver diagnostics or tokens in shared output.
Use SI2 dispositions plus tool-only **READ_CHECKS_PASSED** for complete
preliminary capture with confirmed closure. It is an observation, not an
initialization permit, reusable applicability certificate or emptiness proof.
Read failure is BLOCKED_BEFORE_DDL; uncertain closure is UNKNOWN.
Preserve CONFIRMED_DDL_PREFIX without erasing uncertainty. All 38 confirmed
completions initially mean CREATED_UNVERIFIED, including incomplete/failed
capture. Only subsequent independent offline reconciliation may establish
VERIFIED_INERT_SHELL; this tool does not confer operational activation.

Any post-submission failure stops without replay/resume/cleanup; preserve
UNKNOWN for uncertain outcomes/closure. Residual-state reads, remediation or
another attempt need their own reviewed authority, never implicit continuation.
All 29 tables, including FormatRegistry/StoreState, remain empty; activation,
authenticated store use, hosted OBO and permission qualification remain false.

Offline implementation approval does not permit live access. Later explicit
read/DDL permits and operations/security/evidence acceptance must separately qualify ABI/driver,
TLS/private routing, identity, SQL syntax/types/index compatibility, metadata
projections, effective timeouts, capture budgets, ownership, cancellation and
server uncertainty. Mocks establish none of these. No installation, login,
connection or SQL follows automatically from offline implementation approval.

## Tasks table

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| OI1 | Complete: Architect Turn 4 final-wording concurrence and Turn 5 independent consolidation approval; Backend contract concerns resolved. | Architect; Backend for native/enforcement contract | Reviewed original, ABI and Turn 3; final narrowing above | **Given** expanded offline authorization, **when** reviewing this consolidation and final correction, **then** confirm fixed-artifact scope, practical real transport and qualified claims; return approval or precise blockers without live activity. Planner does not review its own plan. |
| OI2 | Complete: thin default-off CLI, permits/snapshots and fixed query identities in planned ontology paths. | Backend | OI1 | **Given** missing opt-in or invalid/mutated permits/artifacts, **when** invoked offline through mocks, **then** perform no identity/SQL work; admit only single validated snapshots and exact fixed sequences, with preflight/original artifacts unchanged. |
| OI3 | Complete: bounded native worker and ABI checks, reviewed for offline conformance. | Backend | OI1–OI2 | **Given** verified supported ABI and admitted identifiers, **when** exercising mocked native boundaries, **then** select the real transport path, retain pinned execution bytes and enforce exact projections/rows/bytes/diagnostics/results without arbitrary SQL or driver-allocation overclaims. |
| OI4 | Complete: watchdog, custody writer, launcher and finite lifecycle accounting; Architect Turn 7 approved all four fixes. | Backend | OI2–OI3 | **Given** hangs, expiry, custody failure or cancellation during any supervised phase after untimed precredential setup, **when** supervising, **then** meet the declared mock-clock bounds without claiming total CLI wall-clock enforcement, stop dispatch, preserve consumption/prefix/UNKNOWN and never block the watchdog on filesystem/native I/O or resume/retry. |
| OI5 | Complete: independent offline unittest validation; results below. | Unit Tester; independent Test Executor | OI2–OI4 | **Given** synthetic fixtures and mocked native/token/network boundaries, **when** testing default-off, malformed permits/ABI/IPC, mutation, exact dispatch, byte/row/diagnostic edges, both clocks, hangs at every phase, custody durability failures, consumption/replay, redaction and real-path selection, **then** demonstrate closed failure behavior and unchanged preflight/schema contracts; record actual results without live/qualification claims. |
| OI6 | Complete: implementation/evidence and documentation reviews completed; sole wording correction applied. PR #65 merged; all seven checks passed. | Code Reviewer; Architect; Docs Writer | OI5 | **Given** exact implementation and offline results, **when** reviewing, **then** confirm scope, enforcement and qualified claims; preserve separate live gates and historical SI2, with no new Markdown or automatic live task. |
| OI-FE | Preserve isolated frontend/API and hosted boundaries; no implementation. | Frontend / Backend reviewers | OI2–OI6 | **Given** this operator-only slice, **when** checking changed paths, **then** leave all frontend/API/hosted/data/infra paths listed above unchanged and add no replacement trees. |

### Offline evidence — supplied execution results

- Independent focused suite: **53 passed in 14.086 s**.
- Parent full adapter suite: **123 passed in 16.357 s**.
- Parent contracts suite: **291 passed in 142.946 s**.
- **414 total regression tests** (123 + 291); the 53 focused tests are included
  in 123, not additional. Catalog validation and diff check passed.
- Reported warnings: two existing SQLite `ResourceWarning`s and a
  `VIRTUAL_ENV` warning. These results are supplied evidence, not tests rerun
  by Planner.
- Architect Turn 7 approved all four fixes: terminal diagnostic inspection,
  custody authorization/time bindings,   CLI cleanup's own two-second maximum,
  and the qualified supervised-deadline boundary. Final Code Reviewer approved
  four production files, four test files and plan lines 1–390 at review.
- Documentation/review/publication completed in merged PR #65. This remains
  offline evidence, not live qualification.

### Post-merge local prerequisite — initial blocked attempt

On 2026-12-14, the user separately approved local native checks followed, only
on success, by one metadata-only read. Installed manager provenance passed;
driver-registration validation stopped with `snapshot-invalid`. No ABI-width
probe, identity/token request, permit preparation, connection or SQL followed.

Separately approved local diagnostics identified four root:root Microsoft ODBC
installation paths at mode `0775`, rejected by the existing group-write guard.
The user explicitly approved coordinated, nonrecursive group-write removal and
one fresh gated attempt. The noninteractive permission command failed; all four
paths remained `0775`. The fresh native check/read was therefore not attempted.
No guard was weakened, package installed or permission changed. See the
[execution record and host-admin prerequisite](testing-and-validation.md#post-merge-local-native-gate---stopped-before-sql).

### Fresh read attempt — stopped before the first metadata query

The operator subsequently corrected all four paths to `0755`; local verification
confirmed root:root ownership. With renewed explicit approval, process protection,
installed-manager provenance, Driver 18 registration and the environment-only
ABI-width probe passed in **0.019 s**. This resolved the earlier filesystem
blocker, not overall native/live qualification.

Two private-preparation failures were traced to the session-only wrapper's
deadline arithmetic, not slow CLI startup: it passed exactly ten seconds to a
helper requiring ten seconds remaining after entry, rejecting before spawn.
An explicitly approved account-context diagnostic succeeded in **1.251 s**.
The wrapper defect was reproduced and corrected offline; production limits
remained unchanged. A renewed approved preparation then validated private
configuration and the existing Government CLI user, resolved only the user ID
through separately approved Government Graph access, and created private read
inputs with a 900-second permit window.

The single approved read-mode invocation ran against merged `32cde31` from
**2026-12-14T18:56:27Z to 18:56:33Z**. It returned
`BLOCKED_BEFORE_DDL`, `code=diagnostic`, `closure_confirmed=true`,
`capture_complete=false`, zero confirmed DDL and no in-flight DDL ordinal.
Private custody contains a final receipt but **zero metadata-query intents or
completions**: it stopped during connection/setup before Q1 dispatch.
`READ_CHECKS_PASSED` was not obtained. The diagnostic's call, SQLSTATE and native
code were not retained, so its cause and whether connection succeeded before
the diagnostic are not established. The permit remains consumed; no retry,
guard relaxation, package installation, business-row query or DDL followed.
See the [read-attempt execution record](testing-and-validation.md#fresh-operator-read-attempt---blocked-during-connection-setup).

Offline validation procedure retained for repeat checks:

1. **Purpose/prerequisites:** use an already-provisioned locked ontology Python
   3.13 environment; no install/sync or cloud permission is implied. Working
   directory: `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
2. **Actions:** run `uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/adapters -p 'test_*.py'`
   and `uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_*.py'`;
   use focused `test_operator_initialization*.py` discovery during development.
   Run `git diff --check -- docs/plan.md ontology/operator_initialize.py ontology/adapters/`.
   No Playwright/API/hosted suites are needed absent changes to those layers.
3. **Expected/reporting:** all selected unittests and whitespace checks pass
   without authentication/network/SQL. Report exact commands, exit status and
   sanitized failing test IDs/tracebacks; redact fixture-independent private
   values and never paste tokens, config or raw native diagnostics. Stop if the
   existing environment is unavailable; do not install automatically.

## Risks

- Matching ABI declarations and offline probes do not qualify installed Driver
  18 behavior; missing trusted provenance must fail closed, not bypass checks.
- OS scheduling, uninterruptible I/O and external crash infrastructure constrain
  guarantees. Bounded watchdog observation is not proof of server cancellation.
- Single-use records are local custody protection; writable/copied custody roots
  are not global authorization. Disk exhaustion, failed fsync or missing final
  receipts can leave consumed permits and incomplete evidence.
- Fixed budgets must still be measured/approved for later live use. Metadata
  rendering/size or target SQL incompatibility blocks, not permits widening.
- Non-atomic DDL can leave a committed prefix; no rollback, recovery or
  customer-concurrency certification is supplied.

## Open questions

- Offline implementation, independent tests, reviews and publication are
  complete in merged PR #65; the initial host blocker was recorded in merged
  PR #66. Host permissions and the local ABI gate are now resolved, but the
  single renewed read attempt stopped during connection/setup with an
  unexpected diagnostic before any metadata query.
- Trusted installed manager/driver provenance and effective native/live behavior
  remain qualification dependencies, not reasons to inspect private files now.
- Later operations/security/evidence owners must approve actual target permits,
  custody storage, change window, numeric live settings and `dbo`/CONTROL policy.
  No live task is assigned or approved by this successor.

**HANDOFF:** Preserve consumed inputs and private custody; do not retry or
reuse/move/reset them. The next scope must review a bounded way to distinguish
the connection/setup call and safe diagnostic codes without retaining raw
messages or weakening the stop policy. No further live session is authorized;
DDL, seeding, grants and activation remain unauthorized.

---

# Historical successor: schema-initialization preparation — offline scope

## Goal

Prepare a separately reviewable, **schema-only initialization candidate**, not
deploy the authored I2 artifact. Implementation branch:
`feat/ontology-schema-initialization-preparation`; merged baseline `ab6c47d`.
The user approved/merged PR #63 and authorized offline preparation by
“approved and merged. Proceed please.” Delivery independently verified the
merged baseline and branch.
Architect independently **APPROVED the plan**; Planner is its author, not its
reviewer. The SI2 contract below is **Architect-authored, Planner APPROVED and
Backend APPROVED** (exact original plus amendment, per supplied final review).
Backend prepared the two SI3 SQL/manifest files; Unit Tester independently
authored the SI4 static tests. Independent execution passed the focused and
required regression checks recorded below. Code Reviewer **APPROVED** the SI5
candidate, tests and consolidated contract. Final evidence/status is
**Code Reviewer APPROVED** and independently **Architect APPROVED**.
No live work or platform qualification is claimed.
All prior plans below are preserved as historical, not executable backlogs.

The 2026-12-14 preflight (evidence timestamp 15:45:48Z) matched the configured
physical database and reported visible user tables/views/procedures **0/0/0**
and database `VIEW DEFINITION=true`. This was visibility-filtered, non-atomic
operator evidence, **not guaranteed emptiness, transactional-DDL qualification,
hosted OBO, or permission to write**.

## Scope / Out of scope

### Real gap and smallest next slice

`ontology/migrations/0001_i2_direct_dependency.sql` and its manifest are
**authored-only**, SHA-256
`e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3`.
`ontology/sql_migrations.py::check_artifact` checks these exact bytes, not SQL
syntax, applicability or deployment; `check_upgrade` admits only same-version
retained-reader preservation. Both keep execution/activation false. The SQL has
a `GO` batch boundary, no deployment transaction/error policy, and no
target-specific collision/partial-state or verification procedure. Those are
substantive preparation gaps; a second preflight, mock harness, migration
framework or qualification runner is not needed.

Within the now-authorized offline scope, after SI2 contract approvals, prepare
only:

- An offline, separately identified schema-only candidate at
  `ontology/migrations/i2_schema_initialization.sql` and
  `ontology/migrations/i2_schema_initialization.manifest.json`, plus narrow
  offline tests at `ontology/contracts/test_sql_schema_initialization.py`.
  SI2 below defines the batch/transaction strategy and manifest contract.
  These files are now prepared as offline candidates; none has been executed
  against the target or admitted as an original I2 artifact replacement.
- Bind candidate bytes to the immutable I2 source hash and explicit
  `absent -> i2-direct-dependency-1` intent; the separate filename is **not**
  an upgrade, accepted migration, or a bypass of `check_artifact`.
  Keep execution, activation, permission qualification and seeding false.
  Leave the original SQL, manifest, checksum constant, retained readers and
  existing public validators unchanged. Any necessary structural change is a
  stop/review decision, not an incidental checksum update.
- Specify bounded read-before/write/verify actions and failure dispositions in
  this section; no generic executor,
  new transport, dependency, runtime wiring or extra Markdown file.

### Exact intended object inventory

The candidate is limited to schema **`ontology_i2`**, the **29 empty tables**
and exact constraint/index inventory in SI2.3 below. No full future architecture
schema, additional application objects or persistent migration ledger is
substituted; database-generated internals are recorded separately.

**No data initialization:** even `FormatRegistry` and `StoreState` remain empty.
No generation allocation, seed, import, startup migration, activation, views,
procedures/functions, triggers, grants/denies, roles/users, schema transfer,
source-data objects, restore, drop/recreate, or automatic cleanup.
SI2 proposes explicit `dbo` schema ownership without a grant or transfer;
later security/operator acceptance remains mandatory. This leaves an inert
physical shell, not a usable I2 store.

### Operator boundary and separate live gates

Preserve `GovernmentDatabaseProfile` and the existing standalone operator
preflight unchanged: exact privately allowlisted
`*.high-database.fabric.microsoft.us` FQDN **and generated physical Initial
Catalog**, authority `https://login.microsoftonline.us`, scope
`https://database.usgovcloudapi.net/.default` (CLI resource
`https://database.usgovcloudapi.net/`), existing **AzureUSGovernment user**
session checked against explicit tenant/subscription. Use ODBC Driver 18,
`Encrypt=yes;TrustServerCertificate=no`, hostname/certificate validation,
bounded deadlines and no retry. No sign-in, cloud/account switching, default
credential chain, password, service identity or commercial/Warehouse fallback.
Display names are insufficient; identifiers/configuration stay private.
This human administrative boundary is not hosted authorization: all future
hosted Fabric reads still require per-user certificate-backed OBO.

1. **Offline gate:** plan review, user authorization and both SI2 independent
   contract approvals are complete. Candidate/test review and actual offline
   results follow implementation. None permits a connection. Do not inspect
   `ontology/.local/` for planning or testing.
2. **Read permit (later, explicit):** name exact target/context, human operator,
   UTC window, fixed metadata/permission/schema-collision queries, bounds and
   evidence custody. The three-probe preflight cannot inventory schema,
   constraints, indexes, synonyms or other name collisions; do not extend it
   implicitly or present its old results as a fresh applicability check.
   Missing visibility, unknown metadata or collisions block progression.
3. **DDL permit (later, explicit):** bind exact reviewed candidate hash, object
   list, schema owner, target/operator, allowed CREATE/ALTER statements,
   transaction/batch policy, time/lock limits, stop authority and verification.
   Include required post-DDL metadata and zero-row checks explicitly; a read
   permit never implies writes and a DDL permit never implies general DML.
   Transactional-DDL feasibility needs approved target-specific evidence or a
   reviewed non-atomic failure policy, not assumptions from SQL syntax/mocks.
   No permission grants or routine/activation scope follows from this permit.

Refuse **any pre-existing `ontology_i2` schema**, even empty or apparently
matching, or colliding intended object; no IF-NOT-EXISTS adoption, resume,
repair, overwrite or destructive reset. Unexpected target state outside the
namespace requires scope reconciliation, not database cleanup. Recheck target,
visibility and absence immediately before DDL under an operator-coordinated
schema-change window; earlier reads are not atomic exclusion. A race/error
stops. This is bounded administrative coordination, **not customer concurrency
certification**.

On timeout, cancellation, disconnect, uncertain commit or partial creation:
stop without replay; record last confirmed boundary and outcome UNKNOWN where
appropriate. The SI2 non-atomic policy promises and attempts **no rollback**.
Later explicitly permitted reads reconcile exact residual objects. No automatic
DROP, retry or continuation; cleanup/remediation needs its own reviewed permit.
No rollback can be promised for committed DDL, collateral activity or populated
objects; no backup/restore or production-recovery claim belongs to this slice.

## SI2 — Bounded schema-initialization preparation contract

Architect authored the original contract and review-reconciliation amendment;
this is their consolidated, nonconflicting text. Planner and Backend independently
**APPROVED the exact original plus amendment**; Backend's final re-review
confirmed all four findings resolved and the 38-statement/29-table/
126-constraint/41-index inventory. No live procedure is approved.

### SI2.1 — Closed deliverable and source-to-candidate transformation

SI3 may author only the two SQL/manifest paths listed above; SI4 owns the
planned narrow test file. No runner, additional validator API, migration
framework, harness, dependency, runtime integration or extra Markdown
deliverable is introduced.

Normative source: `ontology/migrations/0001_i2_direct_dependency.sql` and its
existing companion manifest. Require source SQL SHA-256
`e84e5c70bfb3174275ff2fd0d38ab623864249649c6ff24d0e3bc2c4158493d3`
and the original `check_artifact` assessment before accepting candidate bytes.

**Exact transformation, with no other changes:**

1. Read the immutable source as bytes and verify it as above.
2. Require exactly one occurrence of the following, using source LF endings:
   ```sql
   CREATE SCHEMA ontology_i2;
   GO
   ```
3. Replace that occurrence with:
   ```sql
   CREATE SCHEMA ontology_i2 AUTHORIZATION dbo;
   ```
   Preserve the following blank line and all other source bytes.
4. Save as the separately named candidate. Do not prepend, append, reformat,
   reorder or otherwise normalize SQL.
5. The candidate contains **no `GO`** and exactly **38 DDL statements**.
   The first statement must be submitted as its own batch; absence of `GO`
   does **not** make whole-file submission permissible.

All source comments, including authored-only and activation-refusal warnings,
remain intact. Client/session setup, queries, error handling and permissions
are not inserted into the SQL candidate. The only intended semantic difference
is explicit schema ownership by `dbo`; all 29 table definitions, inline
constraints, three subsequent head-FK statements, five explicit indexes,
source order and SQL expressions otherwise remain byte-preserved.

Source mismatch or a necessary change to types, collation, keys, predicates,
FKs, statement order or checker means **STOP for independent review**. Do not
regenerate the original artifact, update its checksum or broaden the transform.

**Attributed source-bound review evidence:** Backend review reference
`f86f1ce0` reported an in-memory-only candidate of **16,932 bytes**, SHA-256
`bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c`,
and original manifest raw-file SHA-256
`cb5b925b41f25c0317425bf8f50b4d6ab3a7e2c2dceb4236ae3167686334fe08`.
It confirmed 38 statements and the inventory below, plus **160 columns,
81 FK column pairs, 155 table/constraint objects and 79 explicitly declared
index-key columns**, before engine-implied index-column representation.
These are attributed static results, not Planner/Architect execution or
Fabric qualification. SI3/SI4 must reproduce them; mismatch stops preparation,
not substitution of new expected hashes.

### SI2.2 — Closed manifest, hashes and statement map

The candidate manifest is not accepted input to `check_artifact`, an upgrade
assessment, an execution permit or a persistent migration ledger.
Use exactly these top-level fields:

| Field | Required value/type |
| --- | --- |
| `manifest_version` | `"1"` |
| `artifact` | `"i2_schema_initialization.sql"` |
| `artifact_sha256` | Lowercase 64-character hexadecimal SHA-256 of exact candidate SQL bytes |
| `source_artifact` | `"0001_i2_direct_dependency.sql"` |
| `source_artifact_sha256` | Recorded immutable source SQL hash in SI2.1 |
| `source_manifest` | `"0001_i2_direct_dependency.manifest.json"` |
| `source_manifest_sha256` | SHA-256 of exact original manifest file bytes, reproduced during SI3 |
| `transform` | `"i2-schema-shell-explicit-dbo-no-go-v1"` |
| `from_version` | `"absent"` |
| `to_version` | `"i2-direct-dependency-1"` |
| `format_id` | `"i1-canonical-json-0.1.0"` |
| `catalog_schema_version` | `"1.0.0"` |
| `operational_schema_version` | `"0.1.0"` |
| `canonicalizer` | `"i1-sorted-ascii-json-preserve-arrays-v1"` |
| `schema` | `"ontology_i2"` |
| `schema_owner` | `"dbo"` |
| `supported_transition` | `"offline-schema-initialization-preparation-only"` |
| `execution_permitted` | `false` |
| `activation_permitted` | `false` |
| `store_state_seeded` | `false` |
| `authenticated_use_permitted` | `false` |
| `permissions_qualified` | `false` |
| `target_syntax_qualified` | `false` |
| `transactional_ddl_qualified` | `false` |
| `old_bytes_rewritten` | `false` |
| `routine_deployment` | `"not-supplied-real-activation-refused"` |
| `submission_policy` | `"ordered-38-single-statement-batches-autocommit-stop-v1"` |
| `verification_contract` | `"si2-fixed-metadata-and-29-empty-checks-v1"` |
| `inventory` | Exact closed object below |
| `statements` | Exact ordered 38-entry statement map below |

`inventory` has exactly:

- `table_count: 29`
- `primary_key_count: 29`
- `unique_constraint_count: 7`
- `check_constraint_count: 37`
- `foreign_key_count: 53`
- `explicit_index_count: 5`
- `constraint_backed_index_count: 36`
- `tables`: 29 entries in source creation order; each contains exactly `name`
  (unqualified table-name string), `primary_keys`, `unique_constraints`,
  `checks`, `foreign_keys` (nonnegative integers matching SI2.3).
- `named_constraints`: the exact ordered array below.
- `explicit_indexes`: the exact ordered entries specified below.

`inventory.named_constraints` is exactly:

```json
[
  {
    "schema": "ontology_i2",
    "table": "FormatRegistry",
    "name": "CK_I2_FormatBytes",
    "kind": "CHECK",
    "columns": ["format_bytes"],
    "expression": "DATALENGTH(format_bytes) <= 1048576"
  },
  {
    "schema": "ontology_i2",
    "table": "CatalogVersion",
    "name": "FK_I2_CatalogHead",
    "kind": "FOREIGN KEY",
    "columns": ["version_uid", "head_revision"],
    "referenced_schema": "ontology_i2",
    "referenced_table": "CatalogRevision",
    "referenced_columns": ["version_uid", "revision"],
    "on_update": "NO ACTION",
    "on_delete": "NO ACTION"
  },
  {
    "schema": "ontology_i2",
    "table": "ExecutionBinding",
    "name": "FK_I2_BindingHead",
    "kind": "FOREIGN KEY",
    "columns": ["binding_uid", "head_revision"],
    "referenced_schema": "ontology_i2",
    "referenced_table": "BindingRevision",
    "referenced_columns": ["binding_uid", "revision"],
    "on_update": "NO ACTION",
    "on_delete": "NO ACTION"
  },
  {
    "schema": "ontology_i2",
    "table": "ManagedRecord",
    "name": "FK_I2_RecordHead",
    "kind": "FOREIGN KEY",
    "columns": ["record_uid", "head_revision"],
    "referenced_schema": "ontology_i2",
    "referenced_table": "RecordRevision",
    "referenced_columns": ["record_uid", "revision"],
    "on_update": "NO ACTION",
    "on_delete": "NO ACTION"
  }
]
```

These are two closed entry variants distinguished by `kind`; fields from the
other variant are not optional additions.

Each `inventory.explicit_indexes` entry contains exactly `schema` (literal
`"ontology_i2"`), `table` and `name` (unqualified strings), `columns` (nonempty
ordered array of unique column-name strings), `unique` (boolean), and `filter`
(string or JSON `null`). Exact entries in source order:

| Table | Name | Ordered `columns` | `unique` | `filter` |
| --- | --- | --- | --- | --- |
| `ManagedRecord` | `UX_I2_RecordDefinitionKey` | `["source_uid","definition_uid","key_hash"]` | `true` | `"definition_uid IS NOT NULL"` |
| `ManagedRecord` | `UX_I2_RecordEvidenceKey` | `["source_uid","evidence_kind","key_hash"]` | `true` | `"evidence_kind IS NOT NULL"` |
| `RecordRevision` | `IX_I2_RecordCheckpoint` | `["record_uid","change_seq"]` | `false` | `null` |
| `AssignmentRevision` | `IX_I2_AssignmentCheckpoint` | `["use_case_uid","change_seq"]` | `false` | `null` |
| `BindingRevision` | `IX_I2_BindingCheckpoint` | `["binding_uid","change_seq"]` | `false` | `null` |

Index identity is **`(schema, table, name)`**, not schema-qualified name alone.
All five have ascending declared keys and no explicitly included columns, as
established by byte-preserved SQL.

Each `statements` entry contains exactly:

- `ordinal`: integer 1 through 38.
- `kind`: `"create-schema"`, `"create-table"`, `"add-head-foreign-key"` or
  `"create-index"`.
- `object`: string identity `ontology_i2` for schema,
  `ontology_i2.<table>` for table,
  `ontology_i2.<table>.<constraint>` for head constraint, or
  `ontology_i2.<table>.<index>` for index. These are manifest identities,
  **not executable SQL identifier syntax**.
- `byte_offset`: zero-based integer offset into candidate SQL bytes.
- `byte_length`: positive integer length through the terminating semicolon.
- `sha256`: lowercase 64-character hexadecimal hash of precisely that slice.

Slices start at `CREATE`/`ALTER` and end immediately after the terminating
semicolon, excluding surrounding comments/whitespace. Offsets are ordered,
non-overlapping and cover all non-comment executable SQL. This is a fixed map
of this artifact, not permission to implement a general SQL splitter.

**Encoding and strictness:**

- All objects are closed; missing/extra fields fail. Strings are case-sensitive.
  Integers must be JSON integers, not booleans, floats or numeric strings;
  boolean fields require JSON booleans.
- SQL hashes cover raw bytes, without newline conversion, BOM insertion,
  trimming or decoding/re-encoding. Candidate SQL is UTF-8 without BOM and
  retains source LF endings. Source and candidate files are nonempty and
  at most 1 MiB each.
- Manifest bytes use existing bounded canonical JSON: sorted object keys,
  compact separators, ASCII escaping, UTF-8, preserved array order, no floats,
  duplicate keys, extra fields or trailing newline. The candidate manifest is
  nonempty and at most **65,536 bytes**.
- No self-hash field is stored in either manifest. Review evidence records
  candidate manifest raw-file SHA-256 externally. Do not confuse raw-file
  fingerprints with the original checker's `manifest_hash`, which hashes the
  decoded original manifest using its existing canonicalizer.
- No target/principal identifiers, connection strings, approval tokens,
  deployment-authorizing timestamps or live results in the candidate manifest.
  A later permit references hashes; it never flips these inert flags.

### SI2.3 — Exact physical inventory and preservation obligations

All tables are in `ontology_i2`. Counts include unnamed inline constraints
and the three subsequent head FKs.

| Table, in source creation order | PK | UQ | CHECK | FK |
| --- | ---: | ---: | ---: | ---: |
| `FormatRegistry` | 1 | 0 | 1 | 0 |
| `StoreState` | 1 | 0 | 2 | 1 |
| `ChangeSet` | 1 | 1 | 3 | 0 |
| `SourceIdentity` | 1 | 1 | 0 | 0 |
| `CatalogVersion` | 1 | 0 | 1 | 1 |
| `CatalogRevision` | 1 | 0 | 3 | 2 |
| `Release` | 1 | 1 | 2 | 2 |
| `ReleaseSource` | 1 | 0 | 0 | 2 |
| `RecordContract` | 1 | 0 | 0 | 1 |
| `UseCase` | 1 | 0 | 1 | 0 |
| `AssignmentRevision` | 1 | 0 | 4 | 3 |
| `SourceSnapshot` | 1 | 1 | 0 | 1 |
| `Dataset` | 1 | 1 | 1 | 2 |
| `DatasetState` | 1 | 0 | 2 | 2 |
| `IngestRun` | 1 | 0 | 1 | 1 |
| `CalculationRun` | 1 | 0 | 0 | 2 |
| `ExecutionBinding` | 1 | 1 | 1 | 3 |
| `BindingRevision` | 1 | 0 | 4 | 6 |
| `ManagedRecord` | 1 | 0 | 3 | 2 |
| `RecordRevision` | 1 | 0 | 1 | 6 |
| `RecordSegment` | 1 | 0 | 1 | 4 |
| `RelationshipEndpoint` | 1 | 0 | 1 | 2 |
| `EvidenceLink` | 1 | 0 | 1 | 2 |
| `DatasetRecord` | 1 | 1 | 0 | 2 |
| `DatasetMember` | 1 | 0 | 0 | 2 |
| `GroupHistory` | 1 | 0 | 1 | 2 |
| `HistoryStatus` | 1 | 0 | 1 | 0 |
| `AuditTarget` | 1 | 0 | 1 | 1 |
| `MutationReceipt` | 1 | 0 | 1 | 1 |
| **Total** | **29** | **7** | **37** | **53** |

The four explicitly named constraints and five explicit indexes are bound
exactly as in SI2.2. The seven UQs preserve these ordered keys:

- `ChangeSet(request_id)`
- `SourceIdentity(tenant_uid,workspace_uid,source_id)`
- `Release(version_uid)`
- `SourceSnapshot(snapshot_uid,source_uid,manifest_hash)`
- `Dataset(dataset_uid,source_uid,release_uid,snapshot_uid,manifest_hash)`
- `ExecutionBinding(use_case_uid,source_uid)`
- `DatasetRecord(dataset_uid,record_uid,selected_revision)`

Full inventory: **29 tables, 126 constraints and 41 declared/constraint-backed
indexes**. The 36 backing indexes are not additional independently authored
indexes. Generated constraint/backing-index names are not stable identities;
compare their semantics, not invented names.

Statement order is source order, including:

- `FK_I2_CatalogHead` immediately after `CatalogRevision`;
- `FK_I2_BindingHead` immediately after `BindingRevision`;
- both filtered indexes immediately after `ManagedRecord`;
- `FK_I2_RecordHead` immediately after `RecordRevision`;
- the three checkpoint indexes at the end.

Exact byte preservation is authoritative for every column, declaration order,
length, collation, nullability, PK/UQ key order, CHECK expression, FK endpoint/
column order and predicate. All 53 FKs retain immediate `NO ACTION` update/
delete behavior; no cascade/deferred constraints. Nullable cyclic heads remain
authored. Do not substitute the larger architecture schema or claim the empty
shell enforces routine-level invariants. All 29 tables, **including
`FormatRegistry` and `StoreState`**, remain empty: no generation, format
registration, activation or operational initialization.

### SI2.4 — Owner, client, session and non-atomic policy

**Owner decision:** implicit operator ownership would make deployment identity
an accidental schema decision. Alternatives considered were implicit ownership,
an existing custom owner, and `dbo`. Bind the candidate literally to
`AUTHORIZATION dbo`; no custom-owner substitution, principal creation, transfer
or grant. `dbo` avoids another principal artifact but participates in database
ownership-chain behavior; it is not runtime least-privilege qualification.
Security/operator owners must independently accept it. A different owner
requires revised contract/candidate/hash/review, not a runtime parameter.

Require the operator to **already possess database `CONTROL`**, with usable
metadata and SELECT access. This conservative administrative proposal is
broader than application access; it permits no privilege expansion and does
not design a new minimal-role permission system.

**Client proposal, not an approved live procedure:** Python 3.13 interactive
console, existing approved `pyodbc` and Microsoft ODBC Driver 18, one dedicated
connection, manually submitting the 38 reviewed slices individually in order.
Whole-file execution and a new runner were rejected. No automatic file
execution, generic splitting, loop-driven continuation, reconnect or retry.
Later permits bind exact installed versions/actions; missing prerequisites
block, not authorize installation. This does not use or extend preflight,
I2 synthetic clients or the delegated adapter.

**Explicitly non-atomic:** `autocommit=True`, one statement per batch, no
enclosing transaction. Target transactional-DDL behavior is unqualified.
Earlier successful statements may remain committed after failure; explicit
later acceptance of partial creation is mandatory. No rollback is promised
or attempted. No `BEGIN`/`COMMIT`/`ROLLBACK`, `TRY/CATCH`, dynamic SQL,
`XACT_ABORT` recovery wrapper or cleanup appears in the candidate.

Under a later DDL permit only, allow these **nine exact session statements**,
submitted individually in order, outside the candidate's 38-statement map:

```sql
SET IMPLICIT_TRANSACTIONS OFF;
SET LOCK_TIMEOUT 5000;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
```

No other session mutation is implied. Their success does not qualify filtered
indexes. Q14 verifies SQL session state after setup, immediately before first
DDL, and again after last DDL before metadata capture.

Client-only controls, **not proved by Q14**:

- Dedicated connection, `autocommit=True`, confirmed through the client.
- ODBC `Encrypt=yes;TrustServerCertificate=no;ConnectRetryCount=0`.
- Exact allowlisted Government target and approved identity boundary unchanged.
- Explicit finite connection/login timeout supplied when connecting.
- Explicit finite query timeout set on the connection before statements.
- No application retry, reconnect, fallback or automatic continuation.
- Independent monotonic connected-window deadline and bounded cancellation/
  close behavior.

The later procedure records package/driver versions and demonstrates effective
timeout behavior; assigning a property does not prove enforcement. Do not rely
on defaults. At each statement advance only after confirmed completion and
inspection of all diagnostics/results. Any error, unexpected warning/result,
timeout, cancellation, lost session or uncertain completion ends the attempt;
never submit the next statement to discover whether an error was harmless.

### SI2.5 — Fixed read-before/write/verify queries

These are future permit definitions, **not commands authorized to execute
now**. Fixed text only, except Q1's bound private database name and Q13's
enumerated 29 literal expansions. No request/model/catalog-selected SQL,
identifiers, filters or broad exports. A read permit allows no session mutation
or DDL. Capture/deadline enforcement remains blocked on SI2.6.

Scalar queries return exactly one row. Metadata queries use `TOP (513)`:
row 513 is overflow/failure, leaving at most 512 accepted rows. Do not paginate,
truncate to PASS or widen queries. SQL/client incompatibility blocks use
pending review.

**Q1 — exact database binding and required visibility/authority**

```sql
SELECT
    CAST(CASE WHEN
        DB_NAME() COLLATE Latin1_General_100_BIN2 =
        CAST(? AS nvarchar(128)) COLLATE Latin1_General_100_BIN2
        THEN 1 ELSE 0 END AS int) AS database_matches,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS view_definition,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONTROL') AS database_control,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SELECT') AS database_select,
    DATABASE_PRINCIPAL_ID(N'dbo') AS proposed_owner_id;
```

The private generated Initial Catalog is the sole parameter. Require all four
flags exactly 1 and owner ID nonnull; keep that ID private and verify schema
ownership against it. This does not replace host/identity/TLS admission.

**Q2 — namespace absence/owner**

```sql
SELECT TOP (513)
    schema_id, principal_id,
    CAST(CASE WHEN name COLLATE Latin1_General_100_BIN2 =
        N'ontology_i2' COLLATE Latin1_General_100_BIN2
        THEN 1 ELSE 0 END AS int) AS exact_name
FROM sys.schemas
WHERE name = N'ontology_i2'
ORDER BY schema_id;
```

Require zero rows before DDL; database-collation-equivalent spelling is also
a collision, not adoptable/renameable. Afterward require exactly one exact-name
row owned by Q1's `dbo` principal.

**Q3 — visible database object boundary**

```sql
SELECT TOP (513)
    object_id, schema_id, parent_object_id, type, is_ms_shipped
FROM sys.objects
WHERE is_ms_shipped = 0 AND type <> 'IT'
ORDER BY schema_id, object_id;
```

Before DDL require zero rows for this absent-store proposal. Outside user
objects require scope reconciliation, not cleanup or a baseline exception.
Afterward every returned user object must map to the 29 tables and 126
constraints; any other user object blocks success.

**Q4 — database-level DDL triggers**

```sql
SELECT TOP (513)
    object_id, parent_class, is_disabled
FROM sys.triggers
WHERE parent_class = 0 AND is_ms_shipped = 0
ORDER BY object_id;
```

Require zero rows before/after. Do not disable/alter a trigger to proceed.

**Q5 — namespace object identities**

```sql
SELECT TOP (513)
    object_id, parent_object_id, name, type, principal_id
FROM sys.objects
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
  AND is_ms_shipped = 0 AND type <> 'IT'
ORDER BY type, name, object_id;
```

Before DDL require zero rows. Afterward compare table names, parent
relationships, constraint kinds and four explicit names against SI2.3.
Match generated names through structural signatures.

**Q6 — columns and unsupported additions**

```sql
SELECT TOP (513)
    c.object_id, c.column_id, c.name,
    SCHEMA_NAME(t.schema_id) AS type_schema, t.name AS type_name,
    c.system_type_id, c.user_type_id, c.max_length,
    c.precision, c.scale, c.collation_name, c.is_nullable,
    c.is_identity, c.is_computed, c.is_rowguidcol, c.is_sparse,
    c.default_object_id, c.rule_object_id, c.generated_always_type
FROM sys.columns AS c
JOIN sys.tables AS b ON b.object_id = c.object_id
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY c.object_id, c.column_id;
```

Compare every declaration, accounting for catalog representations such as
`nvarchar` byte lengths and `max_length=-1`. No additional columns, aliases,
defaults, identities, computed/generated/sparse columns or legacy rules.

**Q7 — PK/UQ identities**

```sql
SELECT TOP (513)
    parent_object_id, object_id, name, type,
    unique_index_id, is_system_named
FROM sys.key_constraints
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, type, object_id;
```

Require 29 PKs/seven UQs; resolve ordered columns through Q11, not counts alone.

**Q8 — CHECK definitions and enforcement state**

```sql
SELECT TOP (513)
    parent_object_id, object_id, name, parent_column_id,
    definition, is_disabled, is_not_trusted, is_not_for_replication,
    uses_database_collation, is_system_named
FROM sys.check_constraints
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, object_id;
```

Require all 37 source CHECKs, enabled/trusted, no replication exceptions.
Server-added parentheses/whitespace are not missing constraints; whitespace-
stripped hashes are not semantic proof. Ambiguous rendering requires
independent SQL review, not automatic acceptance.

**Q9 — FK endpoints and enforcement state**

```sql
SELECT TOP (513)
    object_id, name, parent_object_id, referenced_object_id,
    key_index_id, delete_referential_action, update_referential_action,
    is_disabled, is_not_trusted, is_not_for_replication, is_system_named
FROM sys.foreign_keys
WHERE schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY parent_object_id, object_id;
```

Require exactly 53 source FKs, enabled/trusted, both actions 0 (`NO ACTION`),
no replication exception. Validate referenced candidate keys using the key/
index metadata and ordered FK columns below.

**Q10 — ordered FK columns**

```sql
SELECT TOP (513)
    x.constraint_object_id, x.constraint_column_id,
    x.parent_object_id, x.parent_column_id,
    x.referenced_object_id, x.referenced_column_id
FROM sys.foreign_key_columns AS x
JOIN sys.foreign_keys AS f ON f.object_id = x.constraint_object_id
WHERE f.schema_id = SCHEMA_ID(N'ontology_i2')
ORDER BY x.constraint_object_id, x.constraint_column_id;
```

Compare every ordered local/referenced pair, including composite dataset,
snapshot, revision and cyclic-head relationships.

**Q11a — index definitions**

```sql
SELECT TOP (513)
    i.object_id, i.index_id, i.name, i.type,
    i.is_unique, i.is_primary_key, i.is_unique_constraint,
    i.has_filter, i.filter_definition, i.is_disabled,
    i.is_hypothetical, i.ignore_dup_key
FROM sys.indexes AS i
JOIN sys.tables AS b ON b.object_id = i.object_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY i.object_id, i.index_id;
```

**Q11b — ordered index columns**

```sql
SELECT TOP (513)
    x.object_id, x.index_id, x.index_column_id, x.column_id,
    x.key_ordinal, x.is_descending_key, x.is_included_column
FROM sys.index_columns AS x
JOIN sys.tables AS b ON b.object_id = x.object_id
WHERE b.schema_id = SCHEMA_ID(N'ontology_i2')
  AND b.is_ms_shipped = 0
ORDER BY x.object_id, x.index_id, x.index_column_id;
```

Require 36 PK/UQ backing indexes and five explicit indexes with correct key
order, uniqueness and filters; no disabled/hypothetical indexes or
`IGNORE_DUP_KEY`. Source-default clustering/index behavior remains part of
target qualification; do not silently accept a changed physical design.
Separate engine-implied physical columns from declared keys/includes.

**Q12a — explicit permissions on the new namespace**

```sql
SELECT COUNT_BIG(*) AS explicit_permission_count
FROM sys.database_permissions AS p
WHERE (p.class = 3 AND p.major_id = SCHEMA_ID(N'ontology_i2'))
   OR (p.class = 1 AND p.major_id IN
       (SELECT object_id FROM sys.objects
        WHERE schema_id = SCHEMA_ID(N'ontology_i2')));
```

Require zero. This checks only new namespace/object permissions, not inherited
database security or hosted direct-DML denial.

**Q12b — separately recorded engine internals**

```sql
SELECT TOP (513)
    object_id, parent_id, internal_type
FROM sys.internal_tables
WHERE is_ms_shipped = 0
ORDER BY parent_id, internal_type, object_id;
```

Record before/after separately, not as authored tables or silently suppressed.
A new internal object without an understood relationship to approved objects
blocks verification pending independent review. No content inspection.

**Q13 — 29 fixed emptiness checks**

For each table in SI2.3, in that exact order, expand only its literal reviewed
name in this template:

```sql
SELECT CAST(CASE WHEN EXISTS
    (SELECT 1 FROM ontology_i2.<table>)
    THEN 1 ELSE 0 END AS int) AS has_rows;
```

These are exactly 29 fixed SELECT statements, not dynamic SQL, a general
table selector or caller-provided identifiers. Each returns one integer
exactly 0. `EXISTS` returns no business values and avoids full counting of an
unexpectedly populated table. Null/missing/denied/1 fails verification.

**Q14 — DDL-session state, only under the later DDL permit**

The entry-snapshot revision below captures transaction indicators in typed local
variables before the full SELECT projection. Its required transaction values
remain exactly **0, 0**; this does not accept an active or uncommittable entry
transaction. The fixed batch has no table access, transaction-control statement
or extra result set, and still fits one existing Q14 submission/reservation.
Other projected values, controls and operation order are unchanged. This query
revision changes the query-set fingerprint and requires newly approved permits.

```sql
DECLARE @entry_count int = @@TRANCOUNT;
DECLARE @entry_state smallint = XACT_STATE();

SELECT
    @entry_count AS transaction_count,
    @entry_state AS transaction_state,
    @@LOCK_TIMEOUT AS lock_timeout_ms,
    CAST(CASE WHEN (@@OPTIONS & 2) = 2
        THEN 1 ELSE 0 END AS int) AS implicit_transactions,
    CAST(CASE WHEN (@@OPTIONS & 32) = 32
        THEN 1 ELSE 0 END AS int) AS ansi_nulls,
    CAST(CASE WHEN (@@OPTIONS & 16) = 16
        THEN 1 ELSE 0 END AS int) AS ansi_padding,
    CAST(CASE WHEN (@@OPTIONS & 8) = 8
        THEN 1 ELSE 0 END AS int) AS ansi_warnings,
    CAST(CASE WHEN (@@OPTIONS & 64) = 64
        THEN 1 ELSE 0 END AS int) AS arithabort,
    CAST(CASE WHEN (@@OPTIONS & 4096) = 4096
        THEN 1 ELSE 0 END AS int) AS concat_null_yields_null,
    CAST(CASE WHEN (@@OPTIONS & 256) = 256
        THEN 1 ELSE 0 END AS int) AS quoted_identifier,
    CAST(CASE WHEN (@@OPTIONS & 8192) = 8192
        THEN 1 ELSE 0 END AS int) AS numeric_roundabort;
```

Require projection-order values **`0, 0, 5000, 0, 1, 1, 1, 1, 1, 1, 0`**.
Unexpected values stop; never repair unexpected transaction state with
COMMIT/ROLLBACK. Client-only controls remain separately verified.

**Required sequence, only after SI2.6's blocking gates are resolved:**

1. Later explicit read permit: Q1–Q5/Q12b, requiring absent-store conditions.
   No table reads, session mutation or DDL.
2. Before a later DDL attempt: re-admit exact target/operator/Government
   context; validate artifact hashes/slices locally and establish the
   operator-coordinated schema-change window.
3. DDL permit: establish only approved controls, Q14 after setup, repeat
   Q1–Q5/Q12b, and Q14 immediately before statement 1. Schema/collision/outside
   object, missing visibility or changed context stops.
4. Submit 38 fixed statements individually under SI2.4; no reconnect/replay.
5. After all 38 confirmed completions, Q14, then Q1–Q12b and all 29 Q13
   checks. The DDL permit must include these verification reads.
6. Confirmed DDL and complete capture initially yield CREATED_UNVERIFIED.
   Only subsequent complete independent offline reconciliation may yield
   VERIFIED_INERT_SHELL: exact ownership, source semantics, objects/indexes,
   all 29 empty results and no unresolved diagnostics. Closing a connection
   or counting 38 submissions is not success.

The change window is administrative coordination, not atomic exclusion;
a race/unexpected object fails, never permits adoption.

### SI2.6 — Blocking live timing, capture and cancellation gates

**No executable 120-second/manual-enforcement proposal remains.** Prior
120-second overall and 10-second client-timeout proposals are withdrawn as
finalized live settings. Human submission/inspection of at least 88 submissions
plus controls/additional checks is not a qualified 120-second procedure.

Separate connected capture (admission, setup, reads, DDL, diagnostics/result
inspection and bounded verification capture) from detailed **offline
reconciliation**, which needs no connection. Interrupted/inconclusive
reconciliation remains CREATED_UNVERIFIED and never permits another
initialization attempt.

Before a live permit, operator/operations/evidence owners must approve explicit
finite numeric values for:

- Connection/login timeout and each statement's maximum duration.
- Overall connected-capture duration.
- Cancellation grace and connection-close grace.
- Bounded human inspection/submission allowance.
- Remaining verification-capture reserve.

Retain proposed **5,000 ms lock timeout** unless independently amended; it is
not an overall statement deadline. A realistic operator walkthrough/
measurement must support the budget, not merely a larger number. Before each
submission, remaining monotonic time must cover its maximum duration,
inspection, cancellation/close and all mandatory remaining capture work.
Before statement 1 reserve the entire remaining DDL sequence and required
capture. Insufficient budget means do not submit the next statement.

At the overall deadline submit nothing further; initiate approved bounded
cancellation/close. Never wait indefinitely, reconnect, replay or continue.
Preserve UNKNOWN for uncertain submitted statements or cleanup and record
known committed prefix. If all DDL outcomes/closure are confirmed but capture/
reconciliation is incomplete, retain CREATED_UNVERIFIED.

**Blocking later-procedure gate:** manual Python/`pyodbc` is only a client
proposal, not established unattended deadline, bounded capture, diagnostic
handling or cancellation enforcement. A later independently reviewed operator
procedure must demonstrate these properties using existing approved
facilities; a human watching a clock is insufficient. No new runner/harness
is authorized. If existing facilities cannot meet the requirements, live work
stays blocked pending a separate decision. Offline SI3/SI4 may proceed after
contract approvals while these gates remain explicitly blocking.

**Exact logical capture envelope for each fixed SELECT:**

```text
{
  "columns": [ordered column-name strings],
  "rows": [ordered arrays of returned scalar values],
  "diagnostics": []
}
```

Account bytes using compact, sorted-key, ASCII-escaped UTF-8 JSON with no
trailing newline. SQL integers become exact JSON integers; bits become
booleans; strings remain unchanged; NULL becomes JSON null. Unexpected binary,
floating, decimal or other uncontracted types fail, not stringify silently.

Required limits:

- **512 accepted metadata rows** maximum; observing row 513 fails.
- **16,384 UTF-8 bytes** per textual cell or column-name value, without
  trimming/truncation.
- **65,536 encoded bytes** per complete query envelope, including column
  names, punctuation, escaping and all rows.
- **4,096 aggregate UTF-8 bytes** of raw diagnostic text per submission,
  no individual diagnostic over **1,024 bytes**. Raw diagnostics are transient
  inspection material, not shared evidence.
- **65,536 bytes** for the final sanitized shared evidence summary, separate
  from individual captures/separately approved private custody.

For submission accounting charge encoded envelope **plus** transient raw
diagnostic bytes against 65,536 bytes. Any unexpected diagnostic stops even
within limits.

Each SELECT permits exactly one tabular result set with its fixed projection.
Controls/DDL permit no tabular sets. Unexpected sets, projections, diagnostics
or data-bearing results fail: stop/cancel/close under approved policy, not
drain an unbounded stream to find success. No cast, driver length setting,
substring, truncated diagnostic or clipping may turn oversize data into PASS.
Oversize, unknown length, invalid encoding or inability to detect truncation
fails closed.

`TOP (513)` bounds rows only, not cell size, driver allocation, diagnostics,
extra result sets, server work or elapsed time. **Enforcement gate:** ordinary
`fetchone`, `fetchall`, Python JSON serialization and `pyodbc` diagnostics do
not establish these ceilings. The later procedure must demonstrate bounded
retrieval/materialization and diagnostic/result-set handling first; post-fetch
counting is not bounded-allocation proof. If existing facilities cannot do so
without new implementation, stop for a separate decision, not a SI3 runner.

Complete raw captures needed for offline reconciliation remain only in
separately approved private evidence custody. Shared summaries contain safe
counts/signatures and custody references, not private principals, unexpected
object names, connection details or raw diagnostics. Missing captures block
verification. Source cardinalities support the 512-row proposal, not byte
bounds, engine cardinalities or runtime feasibility.

### SI2.7 — Stop states, evidence and implementation handoff

Bounded operator dispositions, not new HTTP/application statuses:

- **BLOCKED_BEFORE_DDL:** eligibility, visibility, owner, authority, bounds,
  client or collision prerequisite failed; no DDL submitted.
- **CONFIRMED_DDL_PREFIX:** through ordinal N confirmed; processing stopped.
  Preserve prefix without assuming no other residual effects.
- **UNKNOWN:** a submitted outcome, cleanup or overall completion is uncertain.
- **CREATED_UNVERIFIED:** all 38 completed but capture/reconciliation is
  incomplete, failed, interrupted or over bounds; also the initial state after
  complete capture pending independent offline reconciliation.
- **VERIFIED_INERT_SHELL:** required capture and independent reconciliation
  complete within their permits; no operational store/activation/permission
  qualification.

After any failure following DDL submission: stop immediately, no next DDL,
retry, reconnect to continue, ordinal resume, adoption or file rerun. No DROP,
rename, repair, seed, grant, ownership transfer or automatic rollback. Later
successful reads do not erase original uncertainty. Residual-state reads need
explicit permission; cleanup/remediation needs its own reviewed proposal/
permit. Every fresh attempt still refuses any existing `ontology_i2` schema,
including empty, complete-looking or partial.

Evidence: supplied revision/branch, source/candidate/manifest hashes, permit
reference, UTC boundaries, query/statement IDs, confirmed prefix, bounded
counts, expected/observed safe signatures, disposition and sanitized custody
references. No private host/catalog/principal values, tokens, connection
strings, business rows or raw driver/CLI diagnostics in shared evidence.

Offline checks establish exact transform/hash linkage, inventory, inert flags,
prohibited additions, complete statement map and unchanged checker behavior.
Demonstrate the original checker accepts only its original artifact, not this
candidate as a replacement; retain existing reader behavior.

They cannot establish Fabric parsing/applicability, supported types/collation/
key widths/filtered indexes, actual FK/CHECK enforcement, metadata-view
compatibility, ownership behavior, session-control support, lock/deadline
effectiveness, durability or transactional DDL. Non-atomic policy avoids a
cross-statement rollback assumption, not individual-statement qualification
or ambiguity. Structural incompatibility stops use; no weakening schema,
changing originals/checkers or adding compatibility routines/frameworks.

**SI3/SI4:** after both independent contract approvals, reproduce actual
hashes/offsets and author only proposed candidate/manifest/tests; no execution,
runner, dependency or parser framework. Cover strict byte derivation, all
38 slices, complete inventory/fields, inert flags, mutation negatives and
original checker/reader behavior. Existing offline commands below apply.
SI5 reviews exact candidate/test hashes/results and retains a safe checkpoint.
Before SI6, a reviewed feasible procedure and separate human read/DDL permits
must bind private target/context, operator, UTC window, hashes, `dbo` binding,
versions, fixed queries/DDL/controls, realistic numeric bounds, change-window/
stop owner and custody. No installation, new runner or live qualification is
authorized by offline preparation.

## Tasks table

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| SI1 | Independently review this plan against I2 and schema/validation contracts. | Architect | Supplied PR #62 closure | **Given** authored-only I2 and bounded preflight evidence, **when** reviewed, **then** return APPROVED or numbered CHANGES REQUESTED; confirm the new value is a schema-only preparation package, not deployment authority. |
| SI2 | Finalize source-to-candidate manifest, object/constraint map, batch/transaction/error policy and bounded verification contract in this existing section. Architect-authored contract plus amendment: Planner and Backend APPROVED. | Architect | SI1; user offline authorization after PR #63 | **Given** the exact source inventory, **when** specifying the candidate, **then** retain inert flags and all 29 empty tables, resolve `GO`, schema ownership and partial-state policy, and distinguish unqualified target assumptions from offline facts. Structural incompatibility stops for a new decision. |
| SI3 | SQL/manifest candidate prepared by Backend and independently Code Reviewer APPROVED for offline conformance only. | Backend author; independent Code Reviewer | SI2 Planner + Backend approvals, complete | **Given** an approved offline contract, **when** preparing bytes, **then** preserve original I2 files/checker, add no runner or seed, and expose every allowed DDL statement and required later permit without claiming executability on Fabric. |
| SI4 | Author narrow offline inventory/manifest/negative tests; independently execute affected and existing regressions. | Unit Tester; Test Executor independent of SI3 author | SI3 candidate | **Given** final candidate bytes, **when** statically checking hash linkage, exact inventory, inert flags, prohibited statements and unchanged I2 behavior, **then** detect drift and forbidden data/grant/routine/activation additions without credentials, SQL clients or network. Static tests are not SQL parser or transaction qualification. Record actual commands/results, not historical counts. |
| SI5 | Review candidate/tests and retain safe preparation checkpoint in this section only. | Code Reviewer; Docs Writer; independent Architect technical reviewer | SI3–SI4 | **Given** exact hashes/results, **when** reviewing, **then** confirm no runtime/frontend/hosted changes, no accidental deployment approval, and identify all remaining read/DDL decisions. No live task starts automatically. |
| SI6 | Future operator applicability read, then separately approved schema creation/verification; blocked, not assigned for execution now. | SQL operator + security/operations owners; independent evidence reviewer | SI5; separate read permit, then DDL permit | **Given** explicit scoped permits and a final reviewed procedure, **when** the operator acts, **then** refuse existing/partial state, reconcile bounded metadata and all 29 zero-row checks against the candidate, record exact observed outcomes, and leave activation/permissions/Q/S/R/H unqualified. Failure follows the stop/unknown policy, never automatic repair. |
| SI-FE | Preserve frontend/API and hosted boundaries; no implementation task. | Frontend / Backend reviewers | SI3–SI5 | **Given** the schema-only slice, **when** checking scope, **then** leave `ontology/web/src/`, `ontology/api/`, `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and `foundry/tools/` unchanged. Also exclude `fabric/notebooks/` and `infra/bicep/`; no replacement frontend/backend trees. |

### Offline validation procedure (actual execution recorded below)

1. **Prerequisites/purpose:** after authorized candidate implementation, use the
   existing locked Python 3.13+ ontology uv environment; no install/sync or cloud
   approval is implied. From the explicit repository root:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   git diff --check -- docs/plan.md
   ```
   Expect exit 0. For a future implementation checkpoint also run
   `git diff --check -- ontology/migrations/ ontology/contracts/test_sql_schema_initialization.py`.
2. **Offline checks/regression**, same working directory/environment:
   ```bash
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_schema_initialization.py'
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_migrations.py'
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
   uv run --offline --project ontology --locked --no-sync python -B ontology/contracts/validate.py
   ```
   The first command is defensible **only after SI4 creates that test file**;
   require actual selected tests, not a zero-test success. Expect unittest `OK`
   and a valid catalog. Report revision, artifact/test hashes, UTC times, command,
   exit, actual counts and sanitized failing test/code. Missing environment or
   any unexpected credential/network request means BLOCKED; do not install or
   solve it with live access. `--offline` constrains uv, not application IO.
   No API/Playwright suite is needed for unchanged UI/API surfaces.
3. **Live validation has no command yet.** Publish exact invocation/query IDs
   only after a real reviewed artifact/tool choice and explicit permits exist;
   do not invent an installer command or rerun the old preflight now.

## Risks

- I2 types, collation, key widths, filtered indexes and FK behavior remain
  unqualified on this Fabric target; a source hash or offline PASS proves none
  of these. Incompatibility blocks candidate use, not permission to weaken it.
- Metadata races/visibility and unsupported transactional DDL can leave partial
  state. Absence observations do not guarantee emptiness; the selected
  non-atomic policy promises no rollback/recovery.
- SI2 defines capture limits, but feasible enforcement and realistic finite
  timing budgets remain blocking live-procedure decisions. The former
  120-second/manual-execution and 10-second client-timeout proposals are not
  operative. Overflow/timeout stops without truncated PASS; no unrestricted
  object exports/business reads.
- Retain only revision/hashes, permit reference, UTC boundaries, fixed object
  IDs/counts, expected/observed constraint signatures, completion/cleanup status
  and sanitized evidence references; no private host/catalog/principal/token,
  connection string or raw driver output. Failed/unknown outcomes remain visible.

## Open questions

1. SQL/operations owners: can existing approved facilities demonstrate SI2's
   bounded capture, independent deadlines/cancellation and a realistic operator
   budget without a new runner? Live work remains blocked otherwise. Is a
   separately approved disposable-target check needed?
2. Operator/security: independently accept literal `dbo`, already-held database
   `CONTROL`/read authority and non-atomic partial-state policy; bind exact
   read/DDL permits, finite time limits and change-window/stop owner. No grant,
   sign-in or permission expansion is authorized.
3. SQL/operations/evidence owners: approve capture custody/retention and
   enforcement, metadata visibility, offline reconciliation and residual-state/
   cleanup authority before live work. No target qualification is asserted.
4. Routines, seeds, activation, governed permissions, hosted OBO,
   import/recovery and Q/S/R/H acceptance remain separate later decisions;
   customer concurrent-user/load certification is not a prerequisite here.

**Independent review record:** Architect **APPROVED this plan only** after
checking the source inventory, preparation value, Government/operator boundary,
separate permits, partial-state policy and validation criteria. The user then
approved/merged PR #63 and authorized offline preparation. Architect authored
SI2 and its amendment; Planner and Backend independently **APPROVED that exact
contract plus amendment**. Planner consolidated those texts here without
self-review of the plan. These are preparation approvals, not candidate
conformance reviews, target qualification, or read/DDL permits.

## SI3–SI5 offline preparation checkpoint

**2026-12-14.** The Backend author prepared only the two SQL/manifest artifacts;
Unit Tester independently authored `test_sql_schema_initialization.py`.
Delivery executed the checks below independently of both authors. This is
static artifact acceptance, not Fabric syntax, permission, transaction or
deployment qualification.

The candidate applies only the approved explicit `dbo` schema owner and removal
of the source's one `GO` separator. The remaining source bytes are preserved.
The canonical manifest binds the immutable source/manifest, all 38 ordered
statement slices and the complete 29-table inventory (126 constraints,
41 explicit/constraint-backed indexes). It remains preparation-only with all
execution, activation, seeding and qualification flags false. The original SQL,
manifest and `sql_migrations.py` have no diff against baseline `ab6c47d`;
their actual source hashes reproduce SI2's recorded values.

| Candidate under `ontology/` | Bytes / SHA-256 |
| --- | --- |
| `migrations/i2_schema_initialization.sql` | 16,932 / `bdc0320aa30f64b885e42cc7c9a47d7532151643c7ce8e90eeb2e40f0771326c` |
| `migrations/i2_schema_initialization.manifest.json` | 13,469 / `8e863d266f2ece7f14a22555da8e6217d8f69cc4553799dedcdc4414561bceb3` |
| `contracts/test_sql_schema_initialization.py` | SHA-256 `dbb364b620c90b5e3cf1908e1b07f0d67badd4f218e9f2d2cd779dd819f38e08` |

Working directory:
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Existing isolated Python 3.13.11 / uv 0.10.3 environment; no installation or
dependency changes. Regression window:
**2026-12-14T16:21:20Z–16:23:42Z**; the focused nine-test run preceded that window.
All commands below exited 0:

| Command | Actual outcome |
| --- | --- |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_schema_initialization.py' -v` | 9 tests passed. |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_migrations.py'` | 4 tests passed. |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'` | 291 tests passed, including the nine new tests; 138.227 seconds. |
| `uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'` | 70 mocked tests passed. |
| `uv run --offline --project ontology --locked --no-sync python -B ontology/contracts/validate.py` | Valid synthetic draft catalog. |
| `git diff --check` | Passed. |

The new tests cover exact byte derivation, canonical/type-strict closed
manifest, complete mapped statement hashes/identities/coverage, full inventory,
mutation rejection and original-only checker behavior. Static checks do not
parse or execute SQL on Fabric. The full contract run emitted two SQLite
`ResourceWarning`s, as earlier checkpoints did. uv warned about the inherited
root `VIRTUAL_ENV` and used the isolated ontology environment.

Code Reviewer independently reproduced the five test/validator commands above
with the same successful counts, verified the three candidate/test hashes and
baseline preservation, and **APPROVED the artifacts/tests and consolidated
contract** with no actionable findings. Code Reviewer approved the final
evidence/status after its sole stale SI3 status finding was corrected; Architect
independently approved Delivery's technical evidence after verifying the same
correction. Neither approval nor these results closes a live gate.

No live target access, authentication, deployment, SQL execution, permission
changes, seed or activation occurred in this preparation checkpoint. The three
new artifact/test paths and this current plan section are the only scoped
changes. Private configuration and unrelated `.github/agents/` and
`docs/architecture/InteractiveUIforOntology.md` remained unread and unchanged.

**HANDOFF — human review of the offline checkpoint:** SI3–SI5 preparation,
independent testing and review are complete. SI2's owner/authority acceptance,
feasible client procedure, bounded retrieval/diagnostics, independent
deadlines/cancellation, custody and separate target-scoped read/DDL permits
remain blocking. No live task starts automatically.

---

# Historical prior plan: default-off SQL integration/qualification preparation tooling

## Goal

Deliver the smallest useful **inert library boundary** for preparing a future
synthetic SQL qualification request and attaching bounded, explicitly labeled
mock evidence. The user approved **“scope and implement default-off
integration/qualification tooling, with no live SQL execution.”** This is not
permission to access a target, execute SQL or qualify the platform.

This current section supersedes the executable backlog in the historical plan
below. It is a proposal for **Architect plan review**, not Planner approval.
This assignment authors only `docs/plan.md`; implementation, tests and their
execution belong to subsequent owner tasks after the proposal gates.

### Baseline and completed history

- User-supplied current checkout: `feat/ontology-sql-integration-tooling`,
  HEAD `d3bc276`, PR #58 merged. These facts were supplied, not independently
  verified by a git command during this plan-only task.
- I1–I5 / PRs #53–57 are completed prior checkpoints. The mock harness from
  PR #58 is also a completed predecessor, **not an untracked implementation
  candidate to resume**. Existing roadmap/README next-review wording predates
  the supplied PR #58 closure; do not reopen that checkpoint from stale prose.
- Repository checkpoint evidence records final independent execution on
  2026-12-14T12:01:23Z–12:03:46Z: two terminal-postcommit focused regressions OK,
  **241 contracts tests OK**, catalog validator valid, diff check exit 0.
  Python 3.13.11 / uv 0.10.3 and candidate fingerprints are recorded in
  `docs/testing-and-validation.md` under “Mock-only SQL validation harness
  checkpoint.” These are historical executor results, not Planner runs or
  validation of this successor. Earlier 41/239/240 passes are superseded
  candidate evidence, not additional final tests. Two SQLite ResourceWarnings
  have unproven origin.
- Preserve the old plan below as historical context, including its then-pending
  cancellation/review gates; those statements are **not current blockers**.
  Supplied closure does not establish physical SQL or Q/S/R/H qualification.
- The only unrelated untracked work supplied for this checkout is
  `.github/agents/` and `docs/architecture/InteractiveUIforOntology.md`.
  Preserve it unread and unchanged. Do not stage, clean up or normalize it.
  No new inventory or historical review verification is claimed here.

## Scope / Out of scope

### Concrete gap and dependency map

| Existing path / anchor | Already available; do not duplicate | Remaining responsibility / gate |
| --- | --- | --- |
| `ontology/sql_contract.py` | Closed operation list, explicit `Selection`, retained format, `CurrentAdmission` and `AuthorityFence` protocols. | Protocols are not authenticated policy, durable fencing or permission grants. Preserve the supported/refused list. |
| `ontology/sql_repository.py` | Injected synthetic append/history/receipt handling; locked first StoreState generation check; final admission/fence checks; static parameterized statements and unknown-commit normalization. | Real SQL routines, transport normalization/bounds/deadlines, target enforcement and independent authority are absent/unqualified. Never substitute a live client into `SqlDependencies`. |
| `ontology/adapters/sql_profile.py` | Exact Government profile/allowlist validation, `SqlSession`, synthetic-only begin at SERIALIZABLE / 15 seconds. | Configuration checks do not prove DNS/TLS/driver/OBO or actual isolation. The I2 `*.high-database.fabric.microsoft.us` profile is not the hosted warehouse profile; do not generalize either endpoint. |
| `ontology/sql_migrations.py`, `ontology/migrations/0001_i2_direct_dependency.sql` and its existing manifest | Pure byte-checksum / retained-reader preflight; authored physical tables, immediate FKs and indexes. | No routines, grants or StoreState seed. Artifact assessment keeps execution/activation false. No executable schema application is a deliverable here. |
| `ontology/sql_rehearsal.py` | Explicit independent source/target inventory reconciliation with exact counts, keys, canonical bytes, audit and receipt hashes. | Not a mover, observer, activation permit or historical recovery mechanism. Do not build another reconciler. |
| `ontology/sql_validation_harness.py`, `ontology/contracts/test_sql_validation_harness.py` | Completed 24 serial cases, real repository composition over injected modeled rows, detached pre/fault/commit/post images, bounded safe observations and cancellation handling. | Already closes the mock composition gap. Do not implement another emulator, fault runner, state observer or 24-case oracle. It cannot observe physical SQL. |
| Design `fabric-sql-ontology-design.md` §§11–12; validation `fabric-sql-ontology-validation.md` §6 | Separate preparation, authorization, Q/S/R execution and human acceptance stages. | Missing **inert request/admission/evidence binding boundary**: exact proposed subset, artifact/input identity, explicit mock-only permission, deterministic blockers and redacted evidence linkage before any future target work. This is the selected new value. |

### Selected deliverables

Future implementation is bounded to **one new standard-library-only module**
`ontology/sql_integration_tooling.py`, **one independent test file**
`ontology/contracts/test_sql_integration_tooling.py`, and checkpoint/evidence
updates in **this existing `docs/plan.md` only**. The Architect-authored contract
lives in `docs/api-contract.md` §16, not in this plan. Existing repository,
harness, contracts, SQL artifacts, dependency files and CI remain read-only
references for implementation.
If these new paths already exist, or existing public interfaces cannot support
the boundary below, stop for Architect reconciliation rather than overwrite,
copy private helpers or expand the scope.

The module is a preparation/evidence library, **not a runner**. It never calls
`run_case`, a client, credential, observer, clock service or storage sink.
Existing injection already suffices for mock execution in the test layer;
no dependency, extra, CLI, environment configuration or new transport is needed.
Public names below identify responsibilities finalized by Architect in
`docs/api-contract.md` §16, requiring independent contract review before implementation:

1. **`prepare_request` → immutable `PreparedRequest`.** Requires strict
   `enabled=True` (default false) and explicit synthetic fixture/selection
   bytes, retained-format fingerprints, artifact/manifest bytes, code/design
   revision fingerprints and the exact fixed case tuple below. Validate the
   existing canonical synthetic scenario and selection/format limits using
   existing validators; call `check_artifact` on supplied bytes. No file loading.
   Bind actual supplied bytes with domain-separated SHA-256 fingerprints;
   never treat caller-supplied digest strings as verified file contents.
   Caller-supplied code/design fingerprints remain labeled declarations.
   Reject unknown fields, modes, case IDs, duplicates, reordered/partial
   subsets, incompatible formats/artifacts and non-synthetic input.
2. **`admit_mock_request` → immutable `AdmissionAssessment`.** Require the same
   explicit opt-in, prepared-request digest, explicitly supplied UTC `now`,
   and a separate `MockPreparationPermit`. Its only scope is
   `mock-preparation-only`; bind request digest, exact subset and half-open
   UTC window `[not_before, expires_at)`. Missing/malformed/mismatched/expired
   permits fail closed. No signed approval, authenticated issuer, anti-replay
   guarantee, single-use ledger or live-authorized state is invented. Admission
   means local evidence preparation only, **not permission to execute even
   synthetic target SQL**; no executable token/client is returned.
3. **`bind_mock_evidence` → immutable `EvidenceBundle`.** Require an admitted
   matching request/permit, explicitly supplied current UTC time and exactly
   one existing `HarnessObservation` per selected case, plus executor-supplied
   request-to-observation references and per-case dispositions. Recheck the
   permit window/digest. Validate exact case/matrix coverage, mode
   `mock-sql-only`, retained-format identity, strict safe shapes and evidence
   availability; reject foreign/duplicate/extra observations. Bind observation
   fingerprints to their actual supplied safe content. Carry the harness's
   `input_hash` and executor reference as **reported provenance**, not proof
   that a declared checkout/input actually executed. Do not copy the harness's
   private input-hash algorithm or reinterpret its input hash as this request's
   digest. Linkage is auditable local metadata, not attestation.

   Retain PASS / FAIL / BLOCKED / NOT RUN / N/A with fixed reason codes,
   separately from observed operation code, completion, cleanup and evidence
   availability. Caller dispositions are **executor-reported assertions**,
   not an evaluator verdict. PASS is inadmissible for incomplete/capacity/
   unavailable/stopped/cancelled evidence, uncertain cleanup or an unreached
   required fault; complete observations alone do not automatically earn PASS.
   Unknown commit is an expected observable outcome in selected cases, never
   append success. No missing receipt, cleanup rollback or persisted rows may
   be labeled proof of rollback/success. No automatic replay, lookup or scoring.
   Missing observations block a complete bundle rather than fabricate NOT RUN;
   an admission/readiness assessment can still show the missing evidence.

All three calls are inert when disabled and fail before examining collaborators
or processing payloads. No logger or serialization sink. Return safe IDs,
digests, closed codes, counts and bounded projections/references only; no raw
fixture/row bytes, SQL/parameters, arbitrary text, exception messages,
actor/policy/ticket data, hosts/databases or credentials. Constructors/repr must
not expose sensitive input bytes. Hashing is local evidence encoding, not a
change to I1 canonical hashes. Architect specifies exact field names and
encoding in `docs/api-contract.md` §16, retaining these bounds: one six-identity/two-group
scenario, existing 1 MiB canonical document limits, eight observations at the
existing 256 KiB each, at most 2 MiB aggregate observation input, 64 KiB returned
bundle and 64 fixed blocker codes. Overflow rejects, never truncates to PASS.
Evidence references are bounded local IDs/hashes, not fetched paths or URLs.

### Fixed eight-case subset (no new harness cases)

| Matrix | Existing case IDs | Evidence retained / deliberately unsupported remainder |
| --- | --- | --- |
| TX03 | `tx03-baseline-control`, `tx03-correction-control`, `tx03-correction-audit`, `tx03-correction-receipt` | Existing 2 at checkpoint 10 → 3 at 25 control and correction rollback evidence; retain all-table counts/heads/audit/receipt/clock/hashes and detached boundaries. Projection/closure variants already exist in the predecessor but are not selected here; no physical atomicity claim. |
| TX04 | `tx04-append-old-generation` | Locked first-generation refusal before receipt/admission/clock/writes. No HTTP 422/409 coverage, other mutation surface, restore execution or full universal-generation claim. |
| TX05 | `tx05-unknown-published` | Existing ambiguous modeled commit plus separately declared same-generation receipt-inspection step; uncertainty stays distinct from observed persistence. No real disconnect, durable journal, retry or unfencing qualification. |
| TX10 | `tx10-append-precommit-fence`, `tx10-append-postcommit-fence` | Distinguish no target commit from unknown outcome after modeled publication. No real policy revocation, rebind/assignment ABA, other read/delivery flows or full invalidation qualification. |

The order above is the closed request tuple. All existing 24 cases remain
regression coverage, not new implementation work. Fixture identity stays six
stable records, source date `2026-12-01`, effective
`2026-12-01T12:00:00Z`, quantities 2/3 and checkpoints 10/25. Mock clock values
are not qualified SQL clock behavior. No generic case/plugin registry or
customer concurrency backlog; **TX06 is excluded**.

### Explicit exclusions and future qualification prerequisites

- No live SQL **including reads**, SQL driver/connector, SQL execution callback,
  executable DDL/routines, StoreState seed, grants/consent, direct-client probe,
  real credentials, default credential chain, environment/default client,
  implicit network/filesystem/SQLite, discovery, retry, cleanup runner or ledger.
- No `ontology/api/`, launchers or `ontology/web/src/` / browser-test changes.
  No hosted changes in `foundry/service/web/src/`, `foundry/service/`,
  `foundry/agents/` or `foundry/tools/`. No notebook work in `fabric/notebooks/`
  or infrastructure in `infra/bicep/`; no replacement frontend/backend trees.
- No real SQL target settings are needed, requested or read for this slice.
  Opaque future-target references are proposal metadata only, never connectable
  configuration. No target permit can enable an execution path in this module.
- A readiness result must **always** keep real execution/activation false and
  Q/S/R/H open. Enumerate fixed blockers with accountable owners: separate
  target/users/operations/fault/time-window/isolation/cleanup permit (SQL/Sec/
  Ops/Data); protected exact profile, OBO/certificate/TLS/driver/network (Q1);
  routine encapsulation, direct-DML denial, constraints/types/locking/deadlines/
  error behavior (Q2–Q3); independently durable policy/fence/journal/watermark
  and recovery authority (Q6); retained formats, synthetic manifest and accepted
  domain/history gaps (Q4/Q7); retention/evidence custody and human operational
  acceptance (Q5/Q7). References or asserted “complete” flags cannot close them.
  API/UX decisions Q8 are not preparation prerequisites or permission to wire.
- Later work needs a separately reviewed plan and explicit target/access/
  execution permit under validation §6. Routines/schema application, permission
  qualification and recovery/restore are separate scopes. Customer concurrent-
  user/load/isolation certification remains excluded, not implicitly deferred
  as a required work package of this plan. No production-readiness claim.

## Tasks table

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| T1 | Independently review this successor plan and the eight-case choice. | Architect (not Planner) | Supplied PR #58 checkpoint | **Given** completed harness and explicit no-live authorization, **when** reviewing this plan, **then** issue APPROVED or numbered CHANGES REQUESTED, confirming pure preparation adds value without another runner, client or mock suite. Stop if the gap already exists. |
| T2 | Finalize field/encoding/error contracts for the three library calls, admission scope, provenance distinction and fixed readiness blockers **in existing `docs/api-contract.md` §16**. | Architect (contract author) | T1 | **Given** T1 scope, **when** specifying exact DTOs/signatures and hash domains, **then** define disabled behavior, bounded inputs/outputs and eight-case coverage without execution hooks or new approval authority. Do not amend §15, duplicate §16 in this plan or author another planning/contract file. |
| T3 | Independently review Architect-authored T2 contracts in `docs/api-contract.md` §16 for scope and implementability. | Planner (Architect output only) + Backend (separate dispositions) | T2 | **Given** exact §16 bytes, **when** reviewing them, **then** both identify current dispositions; no Architect self-approval or Planner review of this plan. Unresolved hash/provenance/capacity or authority ambiguity blocks implementation. |
| T4 | Implement only `ontology/sql_integration_tooling.py`. | Backend author | T1 approval; T3 approvals | **Given** reviewed contracts and existing public validators/observation DTOs, **when** implementing, **then** deliver only preparation/admission/evidence binding, immutable safe outputs, permanent real-execution blockers and no dependencies, runner, private helper copies or runtime changes. Report an interface gap rather than modify the predecessor. |
| T5 | Author narrow boundary tests in `ontology/contracts/test_sql_integration_tooling.py`. | Unit Tester (not Backend author) | T3; T4 candidate | **Given** final module, **when** testing, **then** exercise opt-out before work; exact byte/hash binding; permit missing/mismatch/window edges; strict eight-case coverage; malformed/foreign/capacity/cancelled/cleanup/fault evidence; reported PASS restrictions; provenance labeling; redaction/overflow; inert imports and no activation. Use existing test-only factory for one end-to-end harness-observation binding test; do not copy SQL interpretation or reassert all 24 scenarios. |
| T6 | Execute focused/regression/full validation and record exact candidate identity independently. | Test Executor (not T4 author; may be T5 tester) | Final T4/T5 bytes | **Given** existing isolated environment and reviewed scope, **when** running the numbered procedure below, **then** record actual test names/counts/exits, hashes and safe diagnostics; unexpected drift, missing dependency or attempted external IO blocks closure. Historical 241 is not a target count or successor result. |
| T7 | Review implementation/tests and unchanged frontend/API/hosted boundary. | Code Reviewer (neither code nor test author) | T4–T6 | **Given** exact candidate hashes and independent results, **when** reviewing, **then** confirm contract conformance, no duplicate harness/oracle, no network/storage/execution capability, no false qualification and no unrelated path changes. Later edits invalidate affected tests/review. |
| T8 | Record bounded checkpoint/evidence in this current section; obtain independent technical review. | Docs Writer; Architect reviewer of Docs Writer output (not T2 self-review) | T6–T7 | **Given** actual results and separate author/reviewer dispositions, **when** updating this plan, **then** preserve completed history, state mock-only evidence and open real gates, list only scoped paths and leave all other docs unchanged. No commit/push/merge or automatic progression is authorized by this task. |

### Independent validation procedure (future executor; not run by Planner)

All steps use working directory
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
Prerequisites: T1/T3 approvals, final T4/T5 candidate, existing Python 3.13+
isolated uv environment and locked base dependencies. No extra, credential,
network permission, install/sync, SQL approval or browser is needed. If the
environment is missing, report BLOCKED; do not prepare it by installation.

1. **Identify scope and bytes.** Run `git branch --show-current`,
   `git rev-parse HEAD`, `git status --short`, then
   `sha256sum ontology/sql_integration_tooling.py ontology/contracts/test_sql_integration_tooling.py ontology/sql_validation_harness.py docs/plan.md`.
   Expect the supplied branch/HEAD unless a separately documented successor
   exists, two new scoped source/test paths and this plan, with unrelated
   untracked paths preserved. Inventory names only; do not open unrelated
   content. Report drift/collisions safely and stop without cleanup.
2. **Run narrow tooling tests, then existing regressions, serially:**
   - `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_integration_tooling.py'`
   - `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_sql_*.py'`
   - `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_operational_*.py'`
   - `uv run --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'`
   - `uv run --project ontology --locked --no-sync python -B ontology/contracts/validate.py`
   Expect successful exits, existing catalog validation and explicit
   adversarial boundary assertions; no network, SQL or new storage.
   Network/auth/filesystem activation attempts in the new module must fail
   tests, not be permitted to reach a service. Test-only IO needed by existing
   regressions does not authorize module IO. Report exact commands, versions,
   actual counts, sanitized failures/warnings and whether a probe was blocked.
3. **Confirm final identity and patch hygiene.** Run `git diff --check` and
   repeat step 1 inventory/hashes. Expect no whitespace errors or unaccounted
   changes. Diff check does not inspect untracked source bytes; T7 reviews
   those exact files. Record failures as blockers, not clean results.

No Playwright selection: there is no UI change. Existing isolated browser
validation remains `npm --prefix ontology/web test`; hosted Playwright/API
and delegated-SQL suites are not evidence for this inert Python slice and
are not selected. No executable SQL or live test command is published here.

## Risks

- **Trivial wrapper/duplicate work:** only request identity, admission boundary
  and evidence linkage are new. If an equivalent facility exists, report it;
  do not justify another harness or broaden into transport implementation.
- **Provenance overclaim:** unkeyed hashes and executor references bind supplied
  bytes, not actual execution, approval or collaborator honesty. Keep reported
  evidence and permanent target qualification blockers explicit.
- **Permission laundering:** mock permits must have no live state or executable
  token. A passed local admission check cannot promote a target or close Q/S/R/H.
- **Hash/contract drift:** harness input hashes and this request digest are
  different domains. No private helper copying or changes to I1/I2/§15 to make
  linkage convenient; unresolved provenance design returns to T2/T3.
- **Leakage/size creep:** synthetic bytes can still contain policy/profile
  fields. Use strict safe projections, no exception text, fixed codes and
  rejection at bounds, never arbitrary evidence references.
- **Stale history and ownership:** the archived pending resume plan predates
  PR #58. Independent authors/reviewers/executor must identify exact current
  bytes rather than reusing old approvals/results.

## Open questions

1. Architect: confirm the **pure preparation/evidence** boundary is the smallest
   useful successor and approve the fixed eight-case subset. Any desire for a
   connector, actual runner, new observation/evaluator or target settings needs
   a revised proposal, not implementation discretion.
2. Architect + Backend: finalize exact safe DTO encoding and reported-provenance
   fields in T2 (`docs/api-contract.md` §16), particularly the request-to-observation reference without
   pretending it proves invocation identity or copying private harness hashes.
3. Are separately named Backend, Unit Tester/Test Executor, Code Reviewer and
   Docs Writer owners available? Missing independent ownership blocks closure;
   Architect must not approve its own T2 contract.
4. No real target/credential/permission decision blocks these inert tools.
   Any later target execution requires its own permit and prerequisite evidence;
   this plan does not request or imply one.

**HANDOFF (next: Architect plan review):** Review only this current successor
section; return an independent disposition and open-decision resolutions.
After plan approval use Architect-authored T2 in `docs/api-contract.md` §16 and
obtain separate Planner + Backend contract reviews before implementation.
This task changed only `docs/plan.md`;
no code/tests/other docs, installs, test execution, git mutation or live SQL.

---

# Historical plan — completed predecessor; retained without rewriting

The following is the prior resume plan as written before the supplied PR #58
closure. Its candidate, branch, pending-review and pending-retest language is
historical only; the current successor section above governs new work.

## Resume bounded slice: mock-only SQL validation harness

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
