# Current successor: schema-initialization preparation — PLAN ONLY

## Goal

Prepare a separately reviewable, **schema-only initialization candidate**, not
deploy the authored I2 artifact. User-supplied branch:
`docs/ontology-schema-initialization-plan`; merged baseline `1fe0cf0`, PR #62
live-preflight evidence approved/merged. These checkout facts are supplied, not
independently git-verified here. This assignment changes only this successor
section of `docs/plan.md`; it authorizes no implementation or execution.
Independent Architect review is **APPROVED (plan only)**; Planner is the author,
not the reviewer. Offline implementation still needs explicit authorization.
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

After independent plan review **and separate implementation authorization**,
propose only:

- An offline, separately identified schema-only candidate at
  `ontology/migrations/i2_schema_initialization.sql` and
  `ontology/migrations/i2_schema_initialization.manifest.json`, plus narrow
  offline tests at `ontology/contracts/test_sql_schema_initialization.py`.
  Architect must finalize the batch/transaction strategy and manifest contract
  first. These are proposed future files, not authored by this assignment.
- Bind candidate bytes to the immutable I2 source hash and explicit
  `absent -> i2-direct-dependency-1` intent; the separate filename is **not**
  an upgrade, accepted migration, or a bypass of `check_artifact`.
  Keep execution, activation, permission qualification and seeding false.
  Leave the original SQL, manifest, checksum constant, retained readers and
  existing public validators unchanged. Any necessary structural change is a
  stop/review decision, not an incidental checksum update.
- Specify bounded read-before/write/verify actions and failure dispositions in
  this section when that future candidate is reviewed; no generic executor,
  new transport, dependency, runtime wiring or extra Markdown file.

### Exact intended object inventory

The candidate is limited to schema **`ontology_i2`**, the following **29 empty
tables**, and the existing artifact's PK/UQ/CHECK/FK definitions and indexes;
no full future architecture schema is substituted:

| Group | Tables (all in `ontology_i2`) |
| --- | --- |
| Format / change | `FormatRegistry`, `StoreState`, `ChangeSet` |
| Catalog / source | `SourceIdentity`, `CatalogVersion`, `CatalogRevision`, `Release`, `ReleaseSource`, `RecordContract` |
| Selection / provenance | `UseCase`, `AssignmentRevision`, `SourceSnapshot`, `Dataset`, `DatasetState`, `IngestRun`, `CalculationRun`, `ExecutionBinding`, `BindingRevision` |
| Records / closure | `ManagedRecord`, `RecordRevision`, `RecordSegment`, `RelationshipEndpoint`, `EvidenceLink`, `DatasetRecord`, `DatasetMember` |
| History / receipts | `GroupHistory`, `HistoryStatus`, `AuditTarget`, `MutationReceipt` |

Explicit named constraints: `CK_I2_FormatBytes`, `FK_I2_CatalogHead`,
`FK_I2_BindingHead`, `FK_I2_RecordHead`. Explicit indexes:
`UX_I2_RecordDefinitionKey`, `UX_I2_RecordEvidenceKey`,
`IX_I2_RecordCheckpoint`, `IX_I2_AssignmentCheckpoint`,
`IX_I2_BindingCheckpoint`. Inline constraints and their backing indexes remain
part of the source-bound inventory; server-generated constraint names are not
stable identities. Review columns/types/collations/nullability, key order,
filtered predicates, immediate NO ACTION FKs and cyclic-head creation order
against the exact source. No additional application objects or persistent
migration ledger; database-generated internals are recorded separately.

**No data initialization:** even `FormatRegistry` and `StoreState` remain empty.
No generation allocation, seed, import, startup migration, activation, views,
procedures/functions, triggers, grants/denies, roles/users, schema transfer,
source-data objects, restore, drop/recreate, or automatic cleanup.
Schema ownership must be explicitly selected without incidental privilege
changes. This leaves an inert physical shell, not a usable I2 store.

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

1. **Offline gate:** Architect review, explicit implementation authorization,
   independent candidate/test review and actual offline results. None permits
   a connection. Do not inspect `ontology/.local/` for planning or testing.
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
appropriate. Rollback may be attempted only under the approved transaction
policy; success is not presumed across `GO`, sessions or unsupported DDL.
Later explicitly permitted reads reconcile exact residual objects. No automatic
DROP, retry or continuation; cleanup/remediation needs its own reviewed permit.
No rollback can be promised for committed DDL, collateral activity or populated
objects; no backup/restore or production-recovery claim belongs to this slice.

## Tasks table

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| SI1 | Independently review this plan against I2 and schema/validation contracts. | Architect | Supplied PR #62 closure | **Given** authored-only I2 and bounded preflight evidence, **when** reviewed, **then** return APPROVED or numbered CHANGES REQUESTED; confirm the new value is a schema-only preparation package, not deployment authority. |
| SI2 | Finalize source-to-candidate manifest, object/constraint map, batch/transaction/error policy and bounded verification contract in this existing section. | Architect | SI1; explicit offline implementation authorization | **Given** the exact source inventory, **when** specifying the candidate, **then** retain inert flags and all 29 empty tables, resolve `GO`, schema ownership and partial-state policy, and distinguish unqualified target assumptions from offline facts. Structural incompatibility stops for a new decision. |
| SI3 | Independently review Architect's SI2 contract, then author only the proposed SQL/manifest candidate after approval. | Backend reviewer/author; Planner reviews Architect output only | SI2 approvals | **Given** an approved offline contract, **when** preparing bytes, **then** preserve original I2 files/checker, add no runner or seed, and expose every allowed DDL statement and required later permit without claiming executability on Fabric. |
| SI4 | Author narrow offline inventory/manifest/negative tests; independently execute affected and existing regressions. | Unit Tester; Test Executor independent of SI3 author | SI3 candidate | **Given** final candidate bytes, **when** statically checking hash linkage, exact inventory, inert flags, prohibited statements and unchanged I2 behavior, **then** detect drift and forbidden data/grant/routine/activation additions without credentials, SQL clients or network. Static tests are not SQL parser or transaction qualification. Record actual commands/results, not historical counts. |
| SI5 | Review candidate/tests and retain safe preparation checkpoint in this section only. | Code Reviewer; Docs Writer; independent Architect technical reviewer | SI3–SI4 | **Given** exact hashes/results, **when** reviewing, **then** confirm no runtime/frontend/hosted changes, no accidental deployment approval, and identify all remaining read/DDL decisions. No live task starts automatically. |
| SI6 | Future operator applicability read, then separately approved schema creation/verification; blocked, not assigned for execution now. | SQL operator + security/operations owners; independent evidence reviewer | SI5; separate read permit, then DDL permit | **Given** explicit scoped permits and a final reviewed procedure, **when** the operator acts, **then** refuse existing/partial state, reconcile bounded metadata and all 29 zero-row checks against the candidate, record exact observed outcomes, and leave activation/permissions/Q/S/R/H unqualified. Failure follows the stop/unknown policy, never automatic repair. |
| SI-FE | Preserve frontend/API and hosted boundaries; no implementation task. | Frontend / Backend reviewers | SI3–SI5 | **Given** the schema-only slice, **when** checking scope, **then** leave `ontology/web/src/`, `ontology/api/`, `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and `foundry/tools/` unchanged. Also exclude `fabric/notebooks/` and `infra/bicep/`; no replacement frontend/backend trees. |

### Future offline validation commands (not executed here)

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
  state. Absence observations and a successful rollback call are bounded
  evidence, not guarantees of emptiness or recovery.
- Verification must have fixed query/result/deadline limits before a permit.
  Proposed ceilings for owner review: 512 metadata records/query, 64 KiB safe
  evidence summary, 10 seconds/statement and 120 seconds/run; overflow/timeout
  stops without truncated PASS. No unrestricted object exports/business reads.
- Retain only revision/hashes, permit reference, UTC boundaries, fixed object
  IDs/counts, expected/observed constraint signatures, completion/cleanup status
  and sanitized evidence references; no private host/catalog/principal/token,
  connection string or raw driver output. Failed/unknown outcomes remain visible.

## Open questions

1. Architect/SQL owner: which batch client and transaction/failure policy can
   preserve this exact schema without assuming transactional DDL? Is an approved
   disposable-target check needed? No target qualification is asserted.
2. Operator/security: schema owner, minimal existing administrative authority,
   exact future read/DDL permits, lock/deadline bounds and change-window owner?
   No grants, sign-in or permission expansion is authorized to answer this.
3. SQL/operations/evidence owners: approve verification ceilings, metadata
   visibility requirements, zero-row checks, evidence custody/retention and
   residual-state reconciliation/cleanup authority before any live attempt.
4. Human scope owner: authorize offline implementation only after independent
   plan review. Routines, seeds, activation, governed permissions, hosted OBO,
   import/recovery and Q/S/R/H acceptance remain separate later decisions;
   customer concurrent-user/load certification is not a prerequisite here.

**Independent review record:** Architect **APPROVED this plan only** after
checking the source inventory, preparation value, Government/operator boundary,
separate permits, partial-state policy and validation criteria. Batch/client,
manifest and verification details remain SI2 technical proposals for separate
review, not additional user prerequisites to approve this plan. Numeric limits
remain proposed defaults, not platform guarantees.

**HANDOFF — human scope approval, then SI2:** Explicitly authorize offline
preparation before contract/candidate implementation; live reads and DDL remain
separately blocked. Planner authored and Architect independently reviewed the
plan. Neither ran tests, SQL, live access or installs, changed code, or created
extra Markdown files. Private configuration and the unrelated `.github/agents/`
and `docs/architecture/InteractiveUIforOntology.md` were not inspected.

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
