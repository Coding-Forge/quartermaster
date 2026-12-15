# Ontology and governed planning roadmap

**Latest operator checkpoint (2026-12-15 UTC):** PR #73 merged as `63c0ef6`.
One explicitly approved schema-only attempt confirmed all 38 pinned DDL
statements, created `ontology_i2` and its 29 tables, and captured all required
verification in the existing Fabric SQL target. Independent offline
reconciliation established **VERIFIED_INERT_SHELL** for those captures.
See the [execution and offline
reconciliation evidence](testing-and-validation.md#fabric-schema-initialization-evidence).
This is an empty, inactive shell, not populated catalogs, native Fabric IQ
ontology, application integration or operational/permission qualification.
No seeding, grants, application activation or further live attempt is authorized.

**Current checkpoint: authority provider implementation.** The user merged
design PR #76 and instructed proceeding with the
[implementation sequence](plan.md#current-checkpoint-independent-authority-provider-implementation).
AF2 implements actual SQL/Storage/Key Vault adapters and a separate default-off
administrative API factory, with independently approved source and offline tests.
The dedicated CI job runs the final 73-case suite; live qualification is not
established by that source/test approval.
It preserves the pre-write gate and does not populate any ontology table.
The [provider contract](api-contract.md#17-proposed--independent-government-authority-foundation)
and [ADR 0006](adr/0006-independent-government-authority-foundation.md) require a
separately administered journal, independent immutable checkpoints, CAS head and
key/root custody. Provider setup, live qualification and genesis remain
separately approved operations, not results of implementation or mocks.

The [prior draft-first proposal](plan.md#prior-proposed-scope-governed-bootstrap-and-first-synthetic-catalog-load)
remains downstream. Current I2 accepts only published/retired mock-import
catalog revisions; the fixture is a draft. Authority establishment does not
silently enable catalog bootstrap, publication or application access. A reviewed
versioned catalog extension and fresh live approvals remain necessary; no draft
is promoted, schema changed or mock-only preparation feature authorized here.

**Earlier implementation baseline:** I1–I5 merged in PRs #53–57; the mock-only harness merged in
PR #58 and inert integration preparation merged in PR #59. Recovery verified
the merged baseline `16632e2` on 2026-12-14. Their
[recorded validation](testing-and-validation.md#inert-sql-integration-preparation-checkpoint)
remains mock/preparation evidence, not completed physical SQL qualification.
The standalone, default-off
[operator metadata preflight](../ontology/README.md#operator-sql-metadata-preflight),
implemented in PR #60, required the ODBC compatibility correction merged in
PR #61 (`b68a4b7`). A separately approved rerun on 2026-12-14
[passed all three probes](testing-and-validation.md#successful-operator-sql-metadata-preflight):
connectivity, configured database-name match and bounded metadata summary.
Visible non-Microsoft table/view/procedure counts were all zero, with database
`VIEW DEFINITION` granted. These are permission-filtered, non-atomic observations,
not universal emptiness, hosted OBO or physical SQL qualification.
That preliminary metadata preflight changed no schema, data or permissions.
Earlier candidate results and pending-checkpoint language below are historical.
**Scope:** the isolated ontology and agent-driven discovery/planning track, not
a replacement or deployment record for the existing hosted Quartermaster app.

## How to follow this document

- `[x]` means the stated local implementation or documentation is complete.
  - It does not mean live-model, real-permission or production acceptance.
- `[ ]` means remaining work or a decision requiring separate approval.
  - The sequence below is proposed; it does not authorize implementation,
    sign-in, cloud inspection, inference, spending, grants or deployment.
- Update this checklist after each accepted milestone.
  - Record the merged PR and acceptance evidence.
  - Keep mock validation, human approval and live acceptance distinct.
  - Keep credentials, personal identity details and raw service evidence out
    of this document; reference controlled records with nonsecret handles.

See the approved [task assignments](plan.md#tasks-table) for owners, reviewers,
dependencies and acceptance criteria. Those assignments do not close the
roadmap gates or authorize operator exports, human acceptance or live work.

## Authoritative persistence target and next scope

Planner **APPROVED** [ADR 0001](adr/0001-fabric-sql-ontology-persistence.md)
and the relevant revised [interim architecture](architecture/interim-agent-ontology.md).
The target system of record is **Fabric SQL database** for all ontology-managed
persistence: catalog/metadata, definitions and mappings, governance/releases,
use-case pins and their histories, plus business entities, relationships and
evidence with provenance and revision history. External sources may retain
their own authority; any future ontology Lakehouse/Delta projection is derived,
not a competing authoritative store. The historical PDF and companion HTML
remain unchanged.

Fabric SQL availability is **operator-confirmed**; do not reopen general
availability investigation. The user confirmed workspace `ontology` and database
display name `ontology_catalog`; display names are not physical connection
identifiers. The separately approved preflight above confirmed the configured
physical database-name match and bounded metadata observations, not the
workspace/display-name association. The database was pre-existing; only the
separately approved schema creation described above has now been performed.
Full host/generated InitialCatalog strings are intentionally omitted.

The supplied final handoff records these **independent proposal approvals**,
superseding earlier pending-review labels in the linked artifacts:

- [SQL design](architecture/fabric-sql-ontology-design.md) and
  ADRs [0002](adr/0002-relational-json-ontology-records.md),
  [0003](adr/0003-explicit-ontology-history-and-atomicity.md),
  [0004](adr/0004-delegated-ontology-access-and-governed-writes.md) and
  [0005](adr/0005-bounded-ontology-migration-and-recovery.md):
  **APPROVED by Planner and Backend**.
- [S4 API/UX contract](api-contract.md): **APPROVED by Backend, Frontend and
  Planner after fixes**; future `/ontology/v1` behavior, not implemented routes.
- [S6 validation strategy](architecture/fabric-sql-ontology-validation.md):
  **APPROVED by Unit Tester and Architect**; an acceptance matrix, not executed
  SQL qualification.

**I1 merged in PR #53; I2 merged in PR #54; I3 merged in PR #55.** The supplied prior summary records
I2 documentation approved without a new reviewer-specific record.
I3 implementation/test conformance and plan/README/roadmap approvals are complete;
all seven CI checks passed, per the handoff.
**The user-authorized bounded I4 is implemented as a default-off INTERNAL
Python library. All three implementation modules are Architect and Code Reviewer
APPROVED; all three independently authored Unit Tester files are Code Reviewer
APPROVED, with all findings closed.** Test evidence is recorded separately below.
I4 code/test/documentation reviews subsequently completed and PR #56 merged
at the supplied main commit above; earlier pending-I4 docs/PR wording is superseded.
**The user explicitly authorized I5's bounded offline read-only UI**, now
implemented. Architect APPROVED the design plan; Architect-authored API contract
§14 is Planner + Frontend APPROVED; the UI Designer-authored UI specification
is Architect + Frontend APPROVED. All five Frontend implementation files are
Architect + Code Reviewer APPROVED, and both independently Unit Tester-authored
specs are Code Reviewer APPROVED, with all findings closed.
I5 subsequently merged in PR #57; the recovery-verified baseline above
supersedes earlier pending-I5-review/merge wording. Broader implementation
is not implicitly authorized.
See [Planner's plan](plan.md#tasks-table), maintained separately.
Persistent SQLite setup, export and more general availability proof are not
prerequisites. This docs task runs no commands, installs, tests, commits or
pushes; standing checkpoint permission does not override that restriction.
Proposal/code approval is not schema execution, platform qualification or
cutover authorization. Exact Government profile/capacity,
permissions, per-user certificate-backed OBO and governed-write enforcement,
history/integrity and recovery mechanisms still require separate qualification.
No managed-identity/service-principal SQL fallback is introduced. Human
security/privacy, retention/holds/deletion and operational approvals remain open;
SQL alone supplies neither reconstructable history nor tamper-proof audit.

Current runtime remains the local SQLite/mock/fixture prototype and the separate
hosted synthetic Lakehouse/Gold workflow. I1–I4 leave those runtime paths
unchanged; I5 adds only a separate explicit offline inspection entry, not a
replacement client or authenticated runtime.
I2 implements a disabled injectable SQL repository/history library and authored
SQL/manifest artifacts, **not runtime activation or a completed application
migration**. Their schema was installed only by the separate operator attempt
above. There is
no DDL runner, SQL driver/identity import, environment discovery, SQL execution,
cloud/authentication work or DB/API/UI/launcher/startup change in I2.
I3 adds separate, default-empty router and injected read-boundary libraries,
not available routes. Its in-memory reader is not I2, SQLite or the delegated
adapter; it performs no actual authentication, OBO, SQL, storage activation,
environment/credential discovery, network, mutation, UI or hosted change.
I4 is a separate injected reader/orchestrator over existing I2-shaped canonical
projections, not an I3-to-SQL bridge or a live Gold adapter. It adds no API/UI/
launcher mount, cloud/identity integration, network, SQL driver, schema execution,
storage expansion or shared I2/I3 changes.
I5's `/?workspace=offline-i5` constructs an in-memory TypeScript fixture/client
and read-only UI, with no I3 mount, data-network call, SQL/model/driver,
execution, writes or auth activation. Legacy `/`, `api.ts`, mock actors and
dirty authoring remain unchanged; dependencies and harness configuration are
unchanged. Proposed architecture remains distinct from this implementation.
Legacy A1/A2 (persistent
SQLite pin identification and Checkpoint A export) are deferred optional local
preparation, **not SQL-design prerequisites**. Do not initialize, seed, publish
or assign a persistent SQLite store to unblock SQL work. Human expectation,
exact-input/privacy/disclosure and live-inference approvals remain open;
none is closed by target/design approval.

**Current checkpoint:** Operator metadata preflight implementation, independent
tests and Code Reviewer review are complete. Recorded offline validation is
[282 contracts and 69 adapter tests](testing-and-validation.md#operator-sql-metadata-preflight-checkpoint).
The subsequent ODBC correction passed 70 adapter and 4 CLI tests; its merged
version completed the separately approved live preflight above. That approval
covered only connectivity and permission-filtered system metadata. No schema
application, grants, business reads, I2 activation or UI/API wiring follows. Supplied I1–I5
results and prior browser evidence remain historical, not rerun or promoted to
SQL/live acceptance.

**Next plan:** The [current schema-initialization preparation plan](plan.md)
is independently **Architect APPROVED (plan only)**. It proposes a separately
source-bound schema-only SQL/manifest candidate and narrow offline tests for
`ontology_i2` and its 29 empty tables, preserving the original I2 artifacts.
Explicit offline implementation authorization is still required. There is no
runner, seed, activation, grant or live execution in this slice; later reads
and DDL need separate target-scoped permits. Client/batch, ownership,
verification and partial-state details must be reviewed before any live work.

## Where we are

- **We have a working local ontology-management and governed planning prototype.**
  - Catalog authoring, review/publication, exact version assignments, discovery,
    semantic inspection and synthetic execution work in the local workspace.
  - The optional mock-planning panel requires explicit plan review before
    separate fixture execution.
- **The Government SDK planning path is implemented and tested under mocks.**
  - It shares the governed planning core but is not wired into the workspace,
    API or launcher.
  - The newest slice adds explicit mock run permits, a durable attempt ledger
    and redacted qualification-run evidence.
- **We have not qualified the ontology planner against a real model or Fabric.**
  - Discovery is curated local catalog discovery, not live workspace inventory.
  - The reviewed supplier-question template is not general natural-language
    understanding, and planning does not itself execute a query.
  - Local actors/policies and approval labels are not real authentication,
    verified Fabric permissions or signed approvals.
- **I1–I5 are merged; I5 remains offline and read-only.**
  - It adds a separately versioned proposed operational contract and pure
    injectable validation/revision/history orchestration, with no startup wiring.
  - I2 adds bounded synthetic SQL repository/audit/history/receipt handling,
    injectable current admission/fence/profile, pure artifact/upgrade checks
    and offline reconciliation without running SQL or moving data.
  - Catalog Schema 1.0.0, I1's contract, UI, SQLite and hosted flows are unchanged.
  - I3 adds thirteen bodyless GET contracts, explicit injected trust/format/
    read/audit/fence/cursor interfaces, strict descriptor closure, attributed gaps
    and separate current/historical health. No route is active or mounted.
  - Mock acceptance qualifies neither real JWT/OBO/cursor cryptography nor SQL,
    durable audit or independent recovery authority.
  - I4 separates metadata-only preparation, explicit local review and full
    admitted canonical/retained-history proof at execution and final delivery.
    Its current adapter cannot prove absence; unproven selection is unavailable,
    never a successful no-match.
  - I5 adds initialization and explicit admitted current/history/provenance
    inspection using thirteen logical fixture reads and exactly zero tools.
    No target is selected automatically; missing selectors remain unavailable.
- **Next is a reviewed schema-initialization scope, not automatic installation.**
  - I5 #57, harness #58, preparation #59 and preflight/correction #60–61 are
    merged. The approved operator metadata preflight succeeded; SQL writes and
    broader qualification still require separate scope and execution approval.
  - Offline Checkpoint A input preparation is implemented as an optional
    legacy SQLite path; operators choosing to resume it can
    export six unapproved logical projections from an existing synthetic pin.
    No operator-controlled export or human acceptance is claimed here.
  - Review the proposed expectations and the exact synthetic smoke subset.
  - Resolve the live target, identity, tokenizer, privacy and spending gates
    before separately approving a live-capable qualification path.

## What we have accomplished

- [x] Organize the architecture and semantic foundation.
  - Relocate the ontology PDF and companion HTML under architecture
    documentation and update their references.
  - Document the thin UI/API, agent-driven discovery and governed tool target.
  - Define a validated synthetic Supplier/Part/Program catalog, relationships,
    source mappings and evidence provenance.
- [x] Build local ontology management and authoring.
  - Add transactional SQLite lifecycle and history:
    draft -> validated -> reviewed -> published -> retired.
  - Preserve immutable releases, revision checks and separation of editing
    from review.
  - Add a loopback-only management API with explicit test identities.
  - Add the React workspace, readable/expandable graph, separate catalog
    creation and form-based entity/property/relationship authoring.
  - Pin each use case to an explicit published version; reject changed,
    unassigned or retired pins without latest/default fallback.
- [x] Prove pinned discovery, context and synthetic execution
  ([PR #39](https://github.com/Coding-Forge/quartermaster/pull/39)
  through [PR #41](https://github.com/Coding-Forge/quartermaster/pull/41)).
  - Connect the fixed dependency proof to the authoritative use-case pin.
  - Add fixture-only discovery, semantic-context and query-plan tools.
  - Add explicit source selection, context inspection, plan review and
    separate evidence execution in the workspace.
- [x] Build bounded planning and the opt-in mock workspace
  ([PR #42](https://github.com/Coding-Forge/quartermaster/pull/42)
  through [PR #45](https://github.com/Coding-Forge/quartermaster/pull/45)).
  - Add injectable planning and a default-off cancellable async boundary.
  - Minimize model inputs; validate strict wire output and semantic arguments.
  - Bound planning to two model stages and discovery/context only, with no
    retries, repairs, evidence execution or alternate-source recovery.
  - Keep deterministic mock responses in the local API/workspace and clear
    stale plans across pin, input and identity changes.
- [x] Implement the optional Government SDK transport and shared orchestration
  ([PR #46](https://github.com/Coding-Forge/quartermaster/pull/46)
  and [PR #47](https://github.com/Coding-Forge/quartermaster/pull/47)).
  - Enforce approved Government endpoints/scopes, injected credentials,
    bounded requests, zero retries and request-local cleanup.
  - Reuse the same governed async core without enabling a live runtime path.
- [x] Add mock qualification records and proposed acceptance evaluation
  ([PR #48](https://github.com/Coding-Forge/quartermaster/pull/48)
  and [PR #49](https://github.com/Coding-Forge/quartermaster/pull/49)).
  - Bind compatibility to settings, declared target, installed dependencies,
    code/prompt/schema/corpus fingerprints, limits and expiring review handles.
  - Add 28 proposed synthetic cases, an offline scorer and guarded SDK replay.
  - Fail closed on missing/stale records, profile drift and incorrect outcomes;
    do not promote mocks into live quality claims.
- [x] Document live-readiness blockers and implement the mock-only run contract
  ([PR #50](https://github.com/Coding-Forge/quartermaster/pull/50)
  and [PR #51](https://github.com/Coding-Forge/quartermaster/pull/51)).
  - Bind explicit permits to the exact inputs, qualification, pin, subset,
    execution window and attempt cap.
  - Reserve attempts before SDK/credential/client work in a separate durable
    ledger; never refund or reuse run IDs after failure or cancellation.
  - Stop on the first failure, check final authority/window after scoring and
    persist only redacted evidence.
  - Keep live authorization, actual usage/billing and production acceptance
    outside the meaning of a passing mock run.
- [x] Validate the latest merged implementation.
  - Local results: 49 SDK tests, 74 contract tests, 29 API tests and 12 focused
    browser tests passed; the SDK suite includes all 28 acceptance replay cases.
  - Build/typecheck, synthetic catalog, lockfile and whitespace checks passed.
  - All seven PR #51 checks passed. These are baseline results, not live
    qualification or a permanent test-count target.

- [x] Implement offline Checkpoint A evidence preparation.
  - Add strict explicit mock-policy configuration and a CLI for an existing
    persistent synthetic published pin; no initialization, seed, publication
    or assignment is performed.
  - Reserve the local SQLite store through export; use metadata discovery and
    context only to produce six shared-core logical projections for the three
    smoke cases, with zero program access in the third case.
  - Export one canonical, content-addressed, unapproved local bundle with full
    resolved-release, corpus and projection fingerprints; no SDK/network,
    planner, evidence rows, scoring or execution.
  - Code Reviewer approved the changes to `ontology/planning_evidence.py`,
    `ontology/prepare_planning_evidence.py`, `ontology/publication.py`,
    `ontology/contracts/test_planning_evidence.py` and `ontology/README.md`.
  - Fresh independent validation reported by Unit Tester: offline/no-sync uv
    runs passed 13 focused tests, 87 full contract tests and catalog validation;
    `git diff --check` also passed. Code Reviewer independently ran 29 API tests
    and 49 mocked SDK tests, all passing. These are independent validation
    results, not documentation-author runs or permanent count targets.
    No UI changes or UI tests were needed.
  - 2026-12-13 user-reported browser validation: all 35 ontology browser
    tests passed after rerunning `npm test` within `ontology/web` (equivalent
    to `npm --prefix ontology/web test` from the repository root). Initial
    Chromium launches failed because `libasound.so.2` was missing; the user
    installed Playwright Chromium Linux dependencies and reran successfully.
    This was not an agent-observed run and establishes no fresh commit
    identity, human acceptance or live readiness.
  - This is an offline implementation milestone only. Human acceptance,
    external-disclosure review and SDK-profile evidence remain pending.
    Legacy operator preparation A1/A2 is deferred and does not block SQL design;
    no operator-controlled export exists. A–H remain unchecked.

- [x] Implement and merge the bounded I1 offline operational core
  ([PR #53](https://github.com/Coding-Forge/quartermaster/pull/53)).
  - Historical validation checkout: `feat/ontology-operational-core`, baseline
    `aec56324792e6f38c67282b29e0673dd974290fb`; I1 was uncommitted at that run
    and has since merged. This is not a clean-worktree claim.
  - Add `operational_records.py`, `operational_history.py`,
    `operational_example.py`, proposed operational schema 0.1.0 and two contract
    test files. Catalog Schema 1.0.0 remains unchanged; production/domain-wide
    approval remains open. The user subsequently approved this synthetic row
    contract and 2→3 oracle for offline I4 only.
    See [usage, limits and commands](../ontology/README.md#i1-offline-operational-core-proposed-synthetic-contract).
  - Validate one closed six-record entity/relationship/evidence group: exact
    source/release/declarations/manifests, typed composite keys, endpoint keys,
    segment/revision lineage and explicit gaps. The synthetic December 1 oracle
    yields quantity 2 at checkpoint 10, corrected to 3 at 25 without overwriting
    old bytes; earlier history is unavailable, not fabricated.
  - Repository/audit/clock collaborators are explicitly injected. Audit failure
    reports no success; unknown commit remains unknown. The same-transaction
    protocol is not a supplied storage engine, SQL atomicity proof, tamper-proof
    history or external authority journal. No driver/storage implementation,
    API/UI/launcher wiring, live operation or identity authority was added by I1.
    I2's explicitly injected implementation is recorded separately below.
  - **Final I1 evidence supplied by Unit Tester:** 33 focused and 120 full
    contract tests PASS; catalog validator, diff check and whitespace checks for
    all 16 untracked files PASS. These observations apply to the uncommitted
    I1 checkout, not a newly merged commit or these later docs edits.
  - Code Reviewer **APPROVED all six artifacts** after exact role/kind,
    bool/int equality and bounded 5,000-digit integer parsing fixes; final
    read-only review did not rerun tests. Architect conformance **APPROVED the
    original fixes**. I1/I7 documentation approval subsequently completed with
    merged #53; those dispositions do not approve the current I5 docs.
  - No user `npm test` is needed for this pure-library slice; the earlier 35
    user-reported browser passes and all prior results above are separate
    historical evidence. No SQL platform/live qualification is claimed.
- [x] Obtain user authorization for I2 after merged PR #53 and implement the
  bounded, disabled SQL persistence slice.
  - Seven reviewed implementation/artifact files: `sql_contract.py`,
    `sql_repository.py`, `sql_rehearsal.py`, `sql_migrations.py`,
    `adapters/sql_profile.py`, `migrations/0001_i2_direct_dependency.sql` and its
    `.manifest.json`, all under `ontology/`. Four test files:
    `contracts/test_sql_repository.py`, `contracts/test_sql_rehearsal.py`,
    `contracts/test_sql_migrations.py` and `adapters/test_sql_profile.py`.
  - Support the I1 closed six-record group, explicit mock published-release
    baseline import/first assignment, exact references and source declarations,
    immutable snapshot/dataset registration and seal, whole-group append with
    explicit binding/rebinding, audit/receipt retention and bounded inspection.
    Synthetic `mock-import` provenance never becomes authenticated governance.
  - Current admission and an independent authority fence/profile are injected;
    no durable external journal or real transport is supplied. Validate current
    and as-of assignment/binding, retained bytes and normalized source projections.
    Current withdrawal denies historical inspection/receipt disclosure; current
    state/admission is rechecked before delivery. Explicit historical datasets
    are not replaced by the current binding.
  - Normalize bounded membership UUID-string ordering rather than assuming
    lexical SQL UUID order; missing, duplicate, extra and overflow rows still
    fail. Old bytes, completeness/gaps and the I1 inspection oracle remain intact.
  - Preserve UNKNOWN commits without automatic retry/replay. Exact same-request,
    same-generation receipt lookup is inspection only; absence is UNKNOWN,
    never proof of rollback.
  - Author SQL/manifest artifacts only; `check_artifact` never executes DDL.
    `check_upgrade` assesses same-version retained-reader preservation without
    writes/activation. `rehearse` compares explicit synthetic source/target
    inventories, keys/counts/bytes/hashes/receipts/audit/provenance/gaps and
    returns an inspection-only manifest, not a migration or permissions proof.
  - Refuse broader lifecycle/publication, retirement/reassignment/unassignment,
    unbind/withdrawal mutations, deletion/redaction, generic graph/SQL, partial
    writes, latest/paging, bootstrap, recovery/unfencing, activation and live use.
    No schema execution or DB/API/UI/launcher/startup change is included.
    Production/domain-wide and human security/privacy/retention/holds/deletion
    approvals remain open; the later synthetic-only I4 oracle approval is narrower.
  - Code Reviewer **APPROVED all 11 artifacts**. Architect conformance
    **APPROVED** after current-withdrawal denial, current/historical binding and
    source-projection checks; the nonlexical UUID-order issue is fixed.
  - **Final I2 Unit Tester evidence:** 26 SQL-focused, 146 full contract and
    2 profile tests, catalog validator and whitespace checks **PASS**.
    Static/mocks only: no SQL execution or cloud/identity/database access.
    Two unclosed SQLite `ResourceWarning`s appeared in the full suite without
    failures; no unrelated fix is included. Counts are run observations, not
    permanent targets. No UI change or npm test is needed.
  - See [implemented callable usage, configuration, limits, troubleshooting and
    exact isolated uv commands](../ontology/README.md#i2-disabled-sql-persistence-library).
- [x] Record I2 publication closure: user reports PR #54 merged; the supplied
  final prior summary records documentation approved. This does not invent a
  new reviewer-specific documentation disposition.
- [x] Implement user-authorized bounded I3 authenticated read-boundary contracts.
  - Backend authored `ontology/api/authenticated_contract.py`,
    `authenticated_boundary.py`, `authenticated_reads.py` and
    `authenticated_http.py`. Unit Tester independently authored the four
    corresponding `test_authenticated_*.py` files.
  - Thirteen bodyless GET contracts cover capabilities, admitted catalog/use-case
    lists, exact schema, versions/catalog/history, assignment/history,
    binding/history and operational record/history. The default router is empty;
    only ephemeral mock tests construct/guard the proposed `/ontology/v1` surface.
    No app mount, launcher, activation command, real token or live service exists.
  - Inject verifier/current policy/certificate-OBO lease, independent authority,
    in-memory read snapshot, retained format/source/program registry, audit and
    cursor protector, plus transport/clock/cancellation/IDs/diagnostics.
    Protected settings are mock-only. No environment reading, SQL driver,
    network, credentials, actual auth/storage cryptography or qualified
    production collaborators are supplied.
  - Admit the exact descriptor closure before payload disclosure: actual prior/
    new targets, pins, releases, sources, datasets, endpoints and record/input
    revision/segment scope. Metadata cannot substitute for data admission.
    Exact retained schema/release bytes, hashes, source snapshot-column and
    declaration equalities, manifests and lineage must match.
  - Bind every page gap, including null-ended redaction/disposition, to protected
    route/query/stamp/epoch/limit provenance and its fully admitted target closure
    with explicit gap disclosure. Hidden/unattributed gaps cannot leak or become
    fake complete history. Filter before payload/cursor creation; cap scans at
    200 candidates and reject unresolved coverage/cursor-only pages.
  - Keep selected historical pins/revisions/health separate from current
    publication/assignment/binding/dataset health. A valid rebind/reassignment
    preserves the old inspected pin; current binding health checks its own target.
    Current stale pins fail. Retired/withdrawn history requires current history/
    data admission, remains inspection-only and does not broaden I2's withdrawal
    refusal. Preserve nulls, counters, mock-import facts, gaps and segment numbers.
  - Buffer success through policy/status/fence checks, acknowledged audit and
    exactly-once cleanup; discard on failure, cancellation, expiry or drift.
    These checks are not atomic HTTP delivery or durable authority proof.
    Opaque cursors are bound to subject/route/policy/generation/checkpoint/status,
    expire within five minutes and reacquire a lease/current admission per page.
  - Use strict safe errors and no-store/contract/server-correlation headers,
    including guarded-prefix failures. Unsupported paths/methods are safe
    404/405 (GET only); mixed selectors are 422; stale cursors 409; unavailable
    history 410; corrupt projections 502; audit/fence/capacity failures 503;
    deadline 504; unexpected/cleanup failures safe 500. No reflected raw errors.
    Catalog grammar plus the separate 128-character bound applies to all version
    occurrences. A 129-character path version returns 422
    `storage-format-unsupported`, only `catalog_version`/`range` in its issue,
    without the submitted value. No repair, fallback, retry or latest restart.
  - **Independent results supplied by Unit Tester:** 85 focused authenticated API,
    114 full API and 146 contract tests PASS; catalog validator PASS; tracked
    whitespace (`git --no-pager diff --check`) and four test-file whitespace
    checks PASS. Targeted registered snapshot-column mismatch regression:
    **1 PASS**, one method covering record and record-history rejection, a subset
    rather than an additional disjoint total. The exact targeted command and
    four tester-supplied per-file whitespace commands are recorded in the
    [README evidence table](../ontology/README.md#i3-supplied-independent-evidence-and-review-status);
    the tracked check alone does not cover untracked files.
    These apply to then-current uncommitted working-tree bytes, including
    untracked I3 files, based on HEAD
    `03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`. HEAD identifies the baseline,
    not the tested I3 contents. These are not evidence of a merged I3
    commit, docs-author run or cryptographic/SQL qualification. Two unclosed
    SQLite `ResourceWarning`s occurred in contracts without failures; a
    pre-existing origin is not proven.
    The original tester confirms all targeted 1/focused 85/API 114/contracts 146,
    validator and whitespace results were obtained **after both the
    validated-history snapshot fixture and positive gap-provenance fixture
    edits**, against those then-current bytes, including untracked files.
    No later test edits or implementation changes were reported.
  - **Independent reviews:** Architect conformance APPROVED; final Code Reviewer
    APPROVED all eight implementation/test artifacts with no blocking findings.
    Final snapshot-column-validated history fixture closed; gap-provenance
    fixture alignment preserves negative assertions. These dispositions are
    distinct from test results. I3 plan, README and roadmap approvals subsequently
    completed; they do not approve the current I5 docs.
  - See [implemented contracts, mock configuration, synthetic wire examples,
    troubleshooting and exact reported commands](../ontology/README.md#i3-disabled-authenticated-read-boundary-contracts).
- [x] Record I3 closure: PR #55 merged at supplied main commit
  `8db4abb55aa34abb3239a5b0a3bb22098eed5585`; I3 plan/README/roadmap approvals
  complete and all seven CI checks passed. Earlier uncommitted-run evidence
  above is not a new test run against that merge.
- [x] Implement the user-authorized offline I4 registered synthetic dependency library.
  - Three Backend modules: `ontology/dependency_resolution.py`,
    `ontology/dependency_execution.py`,
    `ontology/adapters/synthetic_dependency_sql.py`. Architect and Code Reviewer
    APPROVED all three. Unit Tester independently authored
    `ontology/contracts/test_dependency_resolution.py`,
    `ontology/contracts/test_dependency_execution.py` and
    `ontology/adapters/test_synthetic_dependency_sql.py`; Code Reviewer APPROVED
    all three, with all findings closed, per the supplied handoff.
  - Default-off INTERNAL async Python calls only: explicit discovery/source
    selection, semantic inspection, metadata-only preparation, explicit local
    review, separate execution. No API routes, UI, launcher mount, cloud/identity
    integration, network, SQL driver, runtime/Gold adapter change, shared I2/I3
    change, schema execution, mutation or storage expansion.
  - Preparation verifies exact release/declarations, assignment/binding,
    manifests/contracts/available lineage references and current eligibility,
    returning `payload_validation=not-performed`; it reads no group, record,
    segment, history-envelope or evidence payloads. Local review reads no rows
    and is not server-proven human approval.
  - Execution and final delivery require complete admitted selected canonical
    groups and retained `HistoryState`, using unchanged `OperationalValidator`
    and `validate_history`. Validate baseline revision 1, correction/prior links,
    previous hashes/order, exact per-dataset historical membership and full
    physical/envelope/audit-reference closure. Missing required history fails
    closed; truthful partial/baseline completeness and admitted gaps remain.
  - Pre-read selection establishes all six distinct protected roles against
    registration and persisted canonical identities/membership, admitting every
    included timeline/input before returning payloads. Whole-group and retained
    predecessor program/supplier/date scope cannot be bypassed with forged role
    labels or Python filtering after retrieval.
  - Preflight history allocation before payload retrieval: **64 groups / 8 MiB**,
    with 1 MiB per canonical value and bounded physical/envelope proof.
    Evidence is capped at **200 rows / 16 columns**; the 201st sentinel fails
    before deduplication. No truncation. Canonical ASCII comparisons use
    `varchar` before binary conversion. Expired context/plan issuance entries
    are reclaimed before capacity checks without reviving them or evicting
    valid records. Expected unsupported mappings return safe unsupported.
  - Buffer output through full final proof and fresh current authority/status,
    mandatory audit, rollback/close and independent post-cleanup recheck.
    Late denial, rebind/withdrawal, policy/fence change, expiry, cancellation,
    audit or cleanup failure suppresses the entire answer. No fallback/retry.
  - User approved this synthetic Supplier→Part→Program **2026-12-01** row
    contract/oracle only: baseline selection quantity **2**, explicit corrected
    binding plus fresh preparation/review quantity **3**, with synthetic
    checkpoints 10/25. Correction storage alone does not select it; old plans
    fail after rebind and old inspection remains non-executable.
  - Success is `answered`, mode `offline-synthetic-i4`, with exact pin/stamp,
    record/revision/segment/quantity, provenance, completeness/gaps and limits.
    The current adapter **cannot prove absence**: unproven selection returns
    `evidence_unavailable` / `selection-unproven`, “Unable to determine
    dependencies from the approved selection.” It never emits
    `no_matching_authorized_evidence`, empty success or “no dependencies.”
    Missing evidence after a valid matching proof is invalid/unavailable,
    not no-match. Genuine absence proof remains separately scoped; no wider
    reads or storage are authorized.
  - **Final independent Unit Tester evidence:** 52 focused dependency contracts,
    24 focused synthetic-adapter, 198 full contracts, 38 full adapters
    (`delegated-sql` extra), 114 full API (`api` / `api-test`) **PASS**; targeted
    static SQL/CTE/specialized-fake/weakened-root/whole-group-mixed subset
    **5 PASS**; catalog validator and diff/new-test whitespace **PASS**.
    Exact commands, including each of the three per-test
    `git diff --no-index --check -- /dev/null <path>` checks, are in the
    [README evidence table](../ontology/README.md#i4-supplied-independent-validation).
  - Evidence targets the final **uncommitted tree based on HEAD
    `8db4abb55aa34abb3239a5b0a3bb22098eed5585`**, not a tested I4 commit.
    Full suites followed final EOF cleanup and post-hash match; implementation
    hashes remained unchanged, per Unit Tester. Counts overlap, not additive.
    Two contract SQLite `ResourceWarning`s had no failures; provenance remains
    unverified. Mocks/static assertions/specialized fakes do not qualify SQL
    semantics/locking, OBO, live revocation or the platform. No browser work.
  - See [internal usage, configuration, limits and troubleshooting](../ontology/README.md#i4-default-off-internal-synthetic-dependency-library).
- [x] Record I4 closure: PR #56 merged to main at supplied commit
  `35ba66f09a2543cc5b26e91352017793f2bbff39`, with code/test/documentation
  reviews approved. The prior working-tree results above are historical,
  not fresh runs against that merge.
- [x] Implement the explicitly user-authorized offline I5 inspection slice.
  - Architect approved the design plan; Planner + Frontend independently
    approved Architect-authored API §14; Architect + Frontend independently
    approved the Designer-authored UI spec. Historical pending headers in those
    artifacts do not supersede these supplied dispositions.
  - Five Frontend files under `ontology/web/src/`: `i5Client.ts`,
    `i5Fixtures.ts`, `I5Workspace.tsx`, `main.tsx`, `style.css`.
    Architect and Code Reviewer approved all five. Unit Tester independently
    authored `tests/i5-client.spec.ts` and `tests/i5-workspace.spec.ts`;
    Code Reviewer approved both, with all findings closed.
  - Initial-load-only `/?workspace=offline-i5`; unknown/duplicate workspace
    values mount neither workspace. Only I5 consumes the allowlisted scenario
    query; absent means baseline, while empty/duplicate/unknown fails closed.
    No in-app mode switch, bearer input, actor selection or browser-global
    harness exists. The existing loopback server supplies I5 assets only.
  - Serial capabilities/schema/catalogs/use-cases initialization selects no
    target. Thirteen strict bodyless logical GET intents use detached synthetic
    fixtures, never HTTP forwarding. Exact contract/no-store/correlation markers
    and `registered_tools=[]` are required; the proposed wire mode is not
    authenticated identity. Legacy envelopes are rejected, not a fallback.
  - Explicit catalog/version/use-case/source selection precedes current or
    history inspection. Fresh assignment/catalog/binding chains verify exact
    pins/releases/declarations; historical references remain inspection-only,
    not current assignments or execution permission. Returning to current
    explicitly reads again. There is no latest/default or singleton selection.
  - Only admitted history references offer the six synthetic I1 records.
    Record reads require explicit revision/checkpoint, mode and effective
    instant; exact dataset also requires an independently inspected matching
    dataset UID/hash pair and explicit choice. Missing handles/selectors stay
    disabled/unavailable; no inventory/search or auto-followed input links.
  - Separate current/historical states, independent revisions/clocks, supplied
    provenance/unknowns and completeness/gaps remain visible. Fixture quantity
    2/3 is inspection data, not an executed I4 result or verified absence.
    Opaque cursor-only continuation preserves resource/stamp/coverage/order
    and replaces pages; stale/denied/expired chains stop without retry/restart.
  - Full-context/epoch/ticket guards hide stale content synchronously; Cancel,
    supersession and unmount terminate pending work even when late fixture
    responses ignore abort. No old success/denial may replace newer state.
    Generation conflict/401 requires explicit reinitialization with empty
    selections. No persistent selections, browser storage or layout writes.
  - Strict bounded raw parsing and DTO validation precede exposure; escaped
    text and explicit bounded JSON windows prevent executable markup or
    unbounded rendering. Display clipping is labeled separately from history
    gaps. Native labeled controls, status/alerts, focus recovery, visible focus,
    keyboard access and narrow/forced-color presentation are implemented;
    no accessibility certification is claimed.
  - No I4 execution, tools, authoring/governed writes, auth activation, I3
    mounting, data-network/SQL/model/driver, dependency or harness-config change.
    Legacy `/`, `api.ts`, mock actors, dirty guards and original flows remain
    unchanged. Offline evidence is not production client/security acceptance.
  - **Final independent Unit Tester results:** exact parser/zero-tools focused
    command **2 PASS**; four targeted browser regressions **4 PASS** (exact
    selector command absent from final handoff, not invented here);
    two I5 specs **247 PASS**; full web suite **282 PASS**; all package-script
    build/typecheck stages PASS. Counts overlap, **not additive**. Exact supplied
    commands are in the [README I5 evidence table](../ontology/README.md#i5-supplied-independent-validation-historical).
  - All seven candidate hashes (five source files/two specs) stayed unchanged
    across **2026-12-14 02:39:16–02:40:45Z**, based on HEAD
    `35ba66f09a2543cc5b26e91352017793f2bbff39`; not a committed-tree hash.
    Port **8772** was released between/after runs. These are supplied observations,
    not documentation-author verification. Warnings: chunk size, dependency
    `'use no memo'` directive, ignored root `VIRTUAL_ENV` mismatch; provenance
    unverified, no failures reported, no claim they predated this slice.
    No Python/SQL/live tests were rerun for I5.
  - See [bounded entry, client construction, synthetic request/response,
    selectors and recovery](../ontology/README.md#i5-offline-read-only-inspection-workspace).
- [x] Record I5 closure: PR #57 merged; recovery verified baseline HEAD
  `15f497d29e95dea585a45af07efae54cc2b8c869`, per the supplied recovery handoff.
  Earlier I5 pending-docs/merge statements are superseded, not new live evidence.
- [x] Implement the bounded INTERNAL mock-only SQL validation harness over
  explicitly injected I2 collaborators, with exactly 24 serial TX03/04/05/10
  cases and detached pre/fault/commit/post modeled-state evidence.
  - Current plan, contract, code/tests and H6 dispositions are recorded above.
    No runtime/route, driver, network, identity or live activation is added.
  - Final actual independent execution, **2026-12-14T12:01:23Z–12:03:46Z**,
    Python **3.13.11**, uv **0.10.3**: terminal-postcommit focused selection
    **2 tests OK, 2.921s**; full contracts **241 OK, 131.849s**; catalog validator
    valid draft `quartermaster-supply-chain` **0.1.0**; `git diff --check`
    **exit 0** before these docs edits.
  - [Exact commands, 24-case evidence matrix and unchanged before/after hashes](testing-and-validation.md#mock-only-sql-validation-harness-checkpoint)
    identify the executed candidate. Earlier **41/239/240** passes are not final
    evidence. Two unclosed SQLite `ResourceWarning`s at
    `operational_records.py:92` have unproven origin; no failure or live
    qualification is implied.
- [x] Implement default-off request preparation, mock admission and evidence
  binding for exactly eight existing TX03/04/05/10 cases; no new runner.
  - `prepare_request` validates/fingerprints supplied synthetic bytes;
    `admit_mock_request` checks a separate mock permit and injected UTC window;
    `bind_mock_evidence` links supplied observations and reported dispositions.
  - Mock permits/strings/hashes are not authority/authentication or attestation.
    Execution/activation remain false with seven permanent blockers and Q/S/R/H
    open. No connector, credentials/env discovery, network, SQL/DDL, storage,
    API/UI/launcher/hosted change or concurrency qualification is added.
  - Final independent executor, **2026-12-14T12:55:42Z–13:03:22Z**, Python
    **3.13.11**, uv **0.10.3**: **37 focused tests OK (8.875s)**,
    **278 full contracts tests OK (141.220s)**, valid draft catalog
    `quartermaster-supply-chain` **0.1.0**; commands exited 0.
    Diff check exited 0 before docs, not covering untracked bytes.
  - Accepted procedure deviation: Delivery lead independently ACCEPTED replacing
    separate planned SQL/operational subset runs with the single full run.
    Same-root `test_*.py` includes `test_sql_*.py` and `test_operational_*.py`;
    governing instructions avoid redundant repeats. Those subset commands did
    not run separately. Final CodeReviewer evidence re-review is APPROVED after
    that explicit acceptance; the reporting gap is closed.
  - [Exact commands, unchanged candidate hashes and warnings](testing-and-validation.md#inert-sql-integration-preparation-checkpoint)
    are supplied evidence, not author runs. Prior failed candidates are not
    final evidence. This is useful preparation, not completed SQL integration.
- [ ] Complete independent Architect technical review of these three bounded
  checkpoint docs. The author does not self-review, run tests, commit or push.
  Only `ontology/README.md`, `docs/testing-and-validation.md` and this roadmap
  are edited; unrelated `.github/agents/` and
  `docs/architecture/InteractiveUIforOntology.md` are preserved.
  No physical SQL/network/identity/isolation or live Q/S/R/H claim is made.
- [ ] Obtain separate authorization before subsequent or broader implementation.
  Do not initialize persistent SQLite to unblock SQL work. Real governed
  routines/direct-DML denial, Government SQL transaction/constraint/permission
  qualification, migration/recovery and activation remain unimplemented or
  unqualified; A–H and later live gates remain open.

## Checkpoint A preparation — pending human acceptance

The supplied read-only technical review accounts for all 28 cases in
`ontology/contracts/fixtures/planning-acceptance.corpus.json`, version `0.1.0`.
Its scope is `local-mocked-sdk-only`; this is preparation, not human acceptance
or a new test result. Keep corpus `review_status: proposed` as required by its
schema; record human decisions separately. Checkpoints A–H remain unchecked.

### Proposed expectations for human accept/revise decisions

Review by exact case ID; these are expected outcomes, not current run results:

| Expected outcome | Case IDs |
| --- | --- |
| `planned` | `known-supplier`, `unknown-fixture-supplier`, `metadata-without-program-access` |
| `unsupported` | `no-admitted-source` |
| `permission-denied` | `metadata-denied`, `hidden-source-proposal`, `changed-inspected-source` |
| `pin-conflict` | `unassigned-use-case`, `reassigned-between-stages`, `retired-before-return` |
| `clarification` | `missing-supplier-id`, `ambiguous-supplier-name`, `multiple-suppliers`, `unsupported-filter`, `requested-date`, `schedule-forecast`, `requested-write`, `requested-cross-source-join`, `unreviewed-paraphrase` |
| `invalid-response` | `wrong-supplier-proposal`, `injected-pin-proposal`, `missing-supplier-proposal`, `malformed-sdk-output` |
| `refusal` | `sdk-refusal` |
| `incomplete` | `sdk-incomplete` |
| `dependency-failure` | `sdk-dependency-failure` |
| `timeout` | `sdk-deadline` |
| `cancelled` | `external-cancellation` |

Every case requires **zero evidence execution**. Clarification cases exercise a
local template gate, not model natural-language understanding. Coverage has one
eligible physical source, scripted faults and no message-quality scoring.

### Recommended fixed smoke subset — planning only

In the exact order of `ontology/planning_sdk/run_ledger.py::SMOKE_CASE_IDS`:

1. `known-supplier`: `Which programs depend on DEMO-SUP-001?`
2. `unknown-fixture-supplier`: `Which programs depend on DEMO-SUP-999?`
3. `metadata-without-program-access`: `Which programs depend on DEMO-SUP-001?`
   with metadata admission but no program scope.

Each expects `planned`, two SDK submissions and metadata tools
`discover_sources` then `get_semantic_context`. The total proposed bound is
**3 invocations / 6 submissions**, not live authorization or billing enforcement.
Success is a correct plan, not an evidence-backed answer: an unknown fixture
supplier does not mean no impact, and metadata access grants no execution
permission. Human confirmation of this subset depends on the frozen inputs below.

### Pending exact-input evidence and human decision

Before accepting A, the preparer must supply controlled, synthetic evidence
references for human review; this documentation edit does not generate them.
Case expectations can be reviewed before an export; input-bound acceptance
remains pending without exact inputs. If the operator elects the optional legacy
SQLite path, the implemented [offline preparation CLI](../ontology/README.md#offline-checkpoint-a-input-preparation)
supports steps 1–3 from an **existing** persistent synthetic published pin.
It does not create that pin or complete any human decision. If prerequisites
are absent, leave A1/A2 pending rather than create a store/release/assignment.
A SQL-based replacement input-preparation path needs separate scope and is not
implemented. Neither path nor Checkpoint A acceptance blocks SQL design:

1. Identify the actual published catalog/version, authoritative use-case pin
   and immutable release reference. The seed catalog is draft; a temporary
   test release is not persistent authority. The bundle records the exact
   assignment and the full resolved published catalog's canonical JSON hash,
   including governance, under hash domain
   `ontology-published-canonical-document-v1`, not a hash of stored bytes.
2. Record the canonical corpus reference from
   `planning_acceptance.corpus_reference(planning_acceptance.load_corpus())`,
   not a hand-constructed version label.
3. Freeze and review all six projections: `select_source` and `plan` for each
   exact smoke ID, using `async_planning.project_planner_input`. Retain the
   corresponding exact reviewed projections and record each hash with
   `ontology/planning_sdk/qualification_run.py::input_fingerprint` semantics.
   The offline preparer uses the same canonical serialization/hash without
   importing the SDK runner and emits one bundle containing all six, initially
   `UNAPPROVED`; it does not mark them reviewed.
4. Review the exported question, logical metadata, snapshots, descriptions
   and properties. Structural assignment/catalog IDs, identity, grants,
   physical bindings and rows are excluded from the logical projections,
   but the bundle separately records the assignment. **Free text is not
   sanitized**; examine it locally before any external disclosure.
5. Bind the qualification profile to instructions, wire schemas, code and
   settings, including deployment/request controls. Logical-input hashes alone
   do not freeze the final SDK request, which also includes those fields.
6. Record the human reviewer’s accept/revise decision by case ID, exact smoke
   subset, evidence references and remaining gaps. Only a separate human
   acceptance can close A; it grants no permission for later live operations.

The earlier preparation-only documentation recorded no execution tool or
current hashes; that was a historical authoring limitation, not a statement
that an offline CLI could never exist. The CLI above is now implemented and
the slice validation is recorded separately above. Test exports use temporary
storage and do not establish that six operator-controlled projections have been
exported or reviewed. No current operator artifact, pin or hash is claimed.
No commands, tests or hash computations were run for this documentation edit.
Human acceptance and controlled exact-input evidence remain pending; all A–H
approval gates below remain unchecked.

## Remaining work: proposed order

**Persistence status and next priority:** S1–S7 design and independently reviewed
consolidation are complete and approved, not remaining work. I1 and its reviewed
documentation merged in PR #53; I2 merged in PR #54, with prior documentation
approval supplied separately without a new reviewer-specific record.
I3 merged in PR #55 with its plan/README/roadmap approvals complete.
I4's default-off internal synthetic library and reviewed documentation merged
in PR #56 at supplied main commit
`35ba66f09a2543cc5b26e91352017793f2bbff39`. I5's separate offline read-only
fixture UI merged in PR #57; recovery verified baseline HEAD `15f497d`, as
attributed above. The bounded mock-only harness adds only internal injected
case composition and modeled evidence; it does not expand this roadmap.
The inert preparation successor adds only request/admission/evidence binding,
with final 37/278 local results recorded above, not physical qualification.
Next is independent Architect technical review of the preparation checkpoint docs.
This docs task performs no commands/tests/installs/commits/pushes and edits only
the three assigned docs, preserving unrelated agent/architecture files.
Subsequent work, genuine absence proof, wider implementation,
activation and live work need separate scope/authorization.
Disabled implementation is not real SQL qualification:
provisioning, schema execution, data movement and cutover also need separate
approval. The retained A–H
planning/acceptance gates below remain open and are not prerequisites to the
completed SQL design.

- [ ] **A. Review and accept the initial question/answer expectations.**
  - [ ] Review the 28 proposed cases; decide which expectations are accepted
    and record known gaps rather than treating merged tests as human approval.
  - [ ] Confirm the first smoke subset: known supplier, unknown fixture
    supplier and metadata-visible caller without program access.
  - [ ] Review the exact questions and projected metadata/free text for export.
    Record the pinned release, corpus and input fingerprints.
  - [ ] Confirm success means a correct plan, not an evidence-backed answer;
    an unknown supplier must not become a claim of no impact.
  - Exit: reviewed expectations and a precise synthetic release/subset;
    no cloud work is needed to complete this checkpoint.

- [ ] **B. Resolve the live-qualification readiness decisions.**
  - [ ] Select the exact Government target and independently verify model
    version, deployment type, upgrade policy and processing scope.
  - [ ] Approve the intended identity, credential factory and least-privilege
    inference permission; mock actor roles and PIM activation are insufficient.
  - [ ] Approve the inference and credential/discovery destinations, network
    path and exact Government API compatibility.
  - [ ] Select the operator runtime and a model-qualified local token counter
    covering the final SDK request.
  - [ ] Review residency, retention, filtering, diagnostics access and ownership;
    `store=False` is not a zero-retention guarantee.
  - [ ] Approve quota/spend limits, execution window and stop authority,
    including failed/cancelled submissions and identity calls.
  - Exit: every required row in the
    [readiness review](architecture/interim-agent-ontology.md#live-qualification-readiness-review-planning-only)
    has approved evidence. Cloud inspection itself needs separate permission;
    this roadmap grants none.

- [ ] **C. Separately approve and build a live-capable qualification path.**
  - [ ] Design permission to run a bounded test separately from its eventual
    qualification result; do not require an already live-qualified model
    merely to conduct the first qualification.
  - [ ] Define live permit/revocation semantics and a distinct live evidence
    format; never label live observations as mocked replay.
  - [ ] Implement the approved credential/tokenizer dependencies and any
    required runner changes under mocks first.
  - [ ] Preserve exact input/profile/pin checks, durable non-replenishing
    budgets, cancellation, redaction and stop-on-first-failure behavior.
  - [ ] Revalidate the extension without adding workspace integration,
    provisioning, grants or automatic promotion.
  - Exit: separately reviewed implementation and mocked evidence; still no
    authorization to execute a live test.

- [ ] **D. Obtain a run-specific approval and perform the first live smoke.**
  - [ ] Approve the exact target, identity, release, implementation, limits,
    destinations, subset and execution window.
  - [ ] Run only the approved synthetic planning subset; stop at any mismatch.
  - [ ] Retain the proposed ceiling of three invocations / six submissions
    unless explicitly changed and reapproved.
  - [ ] Record safe attempt/tool/pin evidence and available token/timing data;
    distinguish reserved bounds from delivered requests, usage and charges.
  - [ ] Review results and explicitly decide pass/fail/incomplete, limitations
    and requalification triggers.
  - Exit: narrow Government model/SDK planning evidence, not broad language
    quality, Fabric access, deployment or permission to integrate.

- [ ] **E. Separately approve an isolated qualified-planner integration.**
  - [ ] Decide the opt-in API/workspace boundary after live qualification.
  - [ ] Preserve explicit review, separate execution, pin checks, cancellation
    and all existing deterministic flows.
  - [ ] Keep execution fixture-only until live data access is independently
    approved; never deploy or remotely expose the test-identity workspace.
  - Exit: an accepted isolated pilot, not automatic promotion into the hosted app.

- [ ] **F. Prove real discovery, identity and catalog governance.**
  - [ ] Resolve the Government inventory audience/consent/reachability path.
    If discovery starts with a curated registry, label it accordingly.
  - [ ] Prove real caller-filtered metadata admission and delegated execution
    across the proposed tool boundary using approved allow/deny cases.
  - [ ] Preserve per-user certificate-backed OBO for every hosted Fabric read;
    managed identity must never become a SQL fallback.
  - [ ] After SQL design and separate implementation/migration approval,
    implement and qualify the selected Fabric SQL persistence scope and
    authenticated approval roles; preserve revisions/history, releases,
    retirement and exact assignments. This is readiness qualification,
    not reopening general SQL availability.
  - [ ] Connect one approved source through the governed adapter and validate
    actual source/object restrictions and evidence provenance.
  - Exit: real metadata/data authority proven for the selected source; existing
    hosted OBO behavior and mocked adapter tests alone do not prove this path.

- [ ] **G. Complete one agent-driven, evidence-backed vertical slice.**
  - [ ] Connect the thin UI/API, admitted discovery, ontology context,
    validated plan, delegated tool execution and checked answer.
  - [ ] Expand beyond the narrow supplier-question template only with reviewed
    intent/semantic expectations and corresponding acceptance cases.
  - [ ] Preserve clarification, unsupported, denied, empty and dependency-failure
    outcomes without hardcoded business routing or denial-driven fallback.
  - [ ] Ground facts/calculations in authorized evidence and show provenance,
    snapshot, scope and limitations.
  - [ ] Separately approve any model access to result rows and its retention
    boundary before implementing that answering behavior.
  - Exit: one known question answered correctly through the new architecture,
    with allowed/denied and failure behavior accepted.

- [ ] **H. Operationalize only after the isolated slice is accepted.**
  - [ ] Approve authenticated hosting, network exposure and rollout scope.
  - [ ] Establish redacted monitoring, retention/access ownership, incident
    procedures, profile requalification and cost/latency limits.
  - [ ] Define catalog backup/recovery and ledger continuity; restoring or
    replacing a ledger must not silently replenish permission to submit.
  - [ ] Preserve existing accepted workflows and an OBO-only rollback baseline;
    promote through a separate review, not an automatic switch.
  - Exit: operational and security/compliance acceptance for the chosen
    deployment scope, without claiming customer concurrent-user certification.

## Later expansion and optional work

- [ ] Add a disparate approved source/domain through an existing adapter.
  - Demonstrate onboarding without UI/API business-routing changes.
  - Add independently reviewed ambiguity, permissions and semantic cases;
    the current fixtures cannot represent multiple eligible physical sources.
- [ ] Expand semantic coverage where needed.
  - Add authoritative metric/domain-tool references, richer relationship
    attributes, units, grain, validity and freshness contracts.
  - Preserve material-readiness meaning; dependency lookup is not a delivery
    delay forecast.
- [ ] Consider additional adapters and analyses only when justified.
  - Semantic-model measures, KQL/graph or GraphQL require their own Government,
    delegated-access and semantic acceptance.
  - Cross-source joins require every input's authorization and compatible keys,
    units, grain and snapshots; writes/actions need a separate approval design.
- [ ] Consider deferred workspace authoring improvements.
  - Drag-to-create relationships is a nice-to-have, not a live-pilot blocker.
  - Keep form-based mapping/review authoritative and keyboard accessible.
- [ ] Evaluate native Fabric IQ/data-agent transition when available and approved.
  - Revalidate availability, identifier/binding compatibility and delegated
    security/evidence parity; do not assume configuration-only migration.

## Standing boundaries and ownership

- Existing hosted Quartermaster workflows remain separate from this prototype.
- No retries, hidden fallback, grants, provisioning, deployment or real service
  operations follow from checking an implementation item complete.
- Customer concurrent-user isolation acceptance is permanently outside the
  operator backlog.
  - Customers must prove it in their own deployment.
  - Local transaction, cancellation and request-cleanup tests do not certify it.
## Supporting documents

- [Ontology implementation and local usage](../ontology/README.md)
- [Target architecture and phased acceptance](architecture/interim-agent-ontology.md)
- [Detailed live-qualification readiness gates](architecture/interim-agent-ontology.md#live-qualification-readiness-review-planning-only)
- [Mock-only runner contract and limitations](../ontology/README.md#mock-qualification-only-run-contract)
- [Customer testing and validation](testing-and-validation.md)
