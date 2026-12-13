# Ontology S7 reconciliation and bounded implementation backlog

## Goal

Reconcile the completed documentation design with the user's December 13, 2026
decision: **Fabric SQL database is the target system of record for ontology
management and ontology-managed business entities, relationships and evidence,
with persistent, trackable history.** S1–S6 documentation is complete with the
attributed technical approvals below. The previous S7 reconciliation was
APPROVED by Architect, per the supplied disposition. This I1/I2/I6/I7 status
update awaits Architect review; Planner does not review this plan.

**I1 and its I7 documentation are merged in user-verified PR #53 at
`4904e45b2b4393b86b71de5757fde9232f47ee0f`; their technical reviews passed.**
The supplied current branch is `feat/ontology-sql-persistence`. The user's
“approved and merged, proceed” authorized **I2's bounded offline artifacts**,
now implemented and technically approved: seven Backend Dev files and four
independently authored Unit Tester files, with final **26 SQL-focused / 146 full
contract / 2 profile tests PASS**, plus validator and whitespace PASS. These are
static/mocked results, not SQL execution. I7's I2 README/roadmap reconciliation
is concurrently authored; its Architect and Unit Tester reviews are not yet
claimed. The current I2 package therefore awaits documentation/checkpoint closure.

Standing user permission allows automatic commit/push/PR at an independently
reviewed and tested checkpoint, with user notification and **no merge**. It
supersedes the old I1 commit prohibition; this plan-only assignment nevertheless
performs no commit/push/PR. **I3 requires a separate bounded assignment; no live
work is authorized.** No further broad design phase is the next task.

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

- Plan and assign the backlog; this handoff changes only `docs/plan.md`.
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
| S7: this plan | Previous reconciliation **APPROVED by Architect**, per supplied disposition; this I1/I2/I6/I7 status update awaits Architect review | No Planner self-review or automatic approval of this revision. Human scope/security/records/operations gates remain open. |

Documentation completion does not close design §12's human/qualification
questions. A later docs-only reconciliation (I7) can update stale status prose
and roadmap ordering with this attribution; I1's I7 work is merged and current
I2 documentation is separately pending review. It must not change Proposed to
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
| Isolated frontend | `ontology/web/src/`, browser suites in `ontology/web/tests/` | Preserve now; future optional I5 implements only approved inspection/history UX |
| Isolated API/backend | `ontology/api/`, `ontology/publication.py`, `ontology/local_catalog.py`, `ontology/local_tools.py`, `ontology/async_planning.py`, `ontology/planning_sdk/`, `ontology/adapters/`, `ontology/contracts/`, `ontology/sql_*.py`, `ontology/migrations/` | I1 core and I2 disabled SQL library/artifacts now exist under `ontology/`; I3/I4 remain separately scoped, with SQLite and mock routes unchanged |
| Offline preparation | `ontology/planning_evidence.py`, `ontology/prepare_planning_evidence.py`, `ontology/contracts/` | Already implemented; controlled use, not replacement |
| Hosted application | `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/`, `foundry/tools/` | Separate, unchanged; later integration needs its own scope |
| Data and infrastructure | `fabric/notebooks/`, `infra/bicep/` | No notebook writes, provisioning or deployment |
| Documentation | `docs/plan.md`; ADR, roadmap and architecture are read-only inputs here | Only plan edited now; completed design attribution and proposed implementation backlog |

No replacement `frontend/` or `backend/` tree. No hosted requirements/root
environment migration. Optional graph gestures, broader language support,
new domains, additional adapters and MCP transport are not prerequisites to
I1. I1's merged core and I2's bounded offline implementation are recorded below;
I3 and later implementation still require separate authorization. This task
performs none. I2 DDL and manifest artifacts have been authored **but never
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
| I7 I2 documentation | Docs writer concurrently authors `ontology/README.md` and `docs/ontology-roadmap.md` to reflect existing I2 artifacts and limits | Authored/in progress; Architect and Unit Tester review not yet claimed. This handoff edits neither file and does not declare the I2 package closed. |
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
| S7 | **Previous reconciliation APPROVED by Architect**, per supplied disposition; current I1/I2/I6/I7 status update awaits Architect review. | Owner: Planner (original plan author); reviewer: Architect; human scope/security authorization remains separate | S1–S6 | **Given** supplied final approvals and user authorization, **when** Architect reviews this status update, **then** merged I1/I7, implemented and technically approved offline I2/I6, pending I2 docs reviews, standing checkpoint permission and separate I3/live gates are explicit without extending prior approval to this revision. Planner does not review its own plan. |

### Isolated implementation status and next bounded work

**I1/I7 are merged; authorized offline I2 implementation, technical reviews and
I6 validation are complete**, per the supplied evidence above. **Next bounded
work: finish I2's I7 README/roadmap reconciliation and obtain its independent
Architect/Unit Tester reviews; Architect reviews this plan, while Unit Tester
confirms commands/evidence.** Resolve only specific findings, not another broad
design phase. Once the exact checkpoint is independently reviewed and tested,
standing user permission permits automatic commit/push/PR with notification,
never merge. This Planner assignment changes only the plan and performs none
of those repository actions. I3 is not authorized by “proceed” on I2 and needs
its own bounded assignment.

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
| I2 | **Implemented, disabled offline SQL persistence/artifact slice; technical reviews APPROVED.** Seven Backend Dev files listed above deliver SQL contract/repository/history, Government profile/injected session boundary, pure synthetic reconciliation and migration/retained-reader checks, plus versioned 0001 SQL and manifest. Unsupported operations are refused. I7 I2 documentation review still pending. | Owner: Backend Dev; reviewers: Architect conformance APPROVED after three dependency fixes, Code Reviewer all 11 implementation/test files APPROVED after UUID ordering fix; Unit Tester via I6; later human SQL/security owners | Merged reviewed I1; user's explicit “approved and merged, proceed” authorizes this offline artifact scope; bounded technical proposal implementation, not blanket ADR adoption | **Given** I1's group and required catalog/release/assignment/binding/history/audit/receipt dependencies, **when** injected clients simulate success, conflict, audit failure, uncertain commit or incompatible schema/reader, **then** clocks, canonical bytes, generation/receipt and atomic-group rules remain enforced and unsupported variants fail closed. Synthetic reconciliation preserves counts/keys/hashes/gaps/mock origins without inventing legacy history. Defaults cannot connect, select/activate SQL, execute migrations or initialize SQLite. Artifacts are authored **never executed**; no DDL runner/driver/network/API/UI database use is supplied. Passing static/mocked checks is not platform proof or human policy/live approval. |
| I3 | **Not authorized; next implementation candidate only after a separate bounded assignment.** Optional disabled authenticated-boundary contracts under `ontology/api/`, not promotion of `ontology/api/app.py` or `ontology/local_api.py`. Limit any assignment to capability initialization and admitted current/history reads with explicitly injected identity/policy/OBO collaborators and mocked validation; no actual database use, driver/network/launcher activation or live sign-in. Governed mutations require further scope and qualified routines. | Owner: Backend Dev when assigned; reviewers: Code Reviewer and Architect; Frontend Dev reviews contract compatibility; Unit Tester via I6 | Reviewed I2 plus I6/I7 checkpoint closure; separate explicit I3 assignment naming files/interfaces/tests and exclusions; S4; protected authentication/policy interfaces supplied, not assumed approved | **Given** a separately assigned disabled `/ontology/v1` boundary and injected mocks, **when** mock header/app-only assertion, wrong issuer/tenant/audience/client/scope, missing current admission or unavailable audit/fence is supplied, **then** deny before SQL/data/token return. Validated tenant-local identity precedes policy lookup and request-local certificate OBO contracts; reads require user delegation, TLS and exact protected Government profile, without MI/SP/CLI/password fallback. Enforce strict bounded envelopes, version128, no-store, safe errors and generation-bound paging/tokens. Preserve loopback mock API and fixture behavior; no route/store activation or live operations follow from mock success. Activation remains blocked on L1 and separate approval. |
| I4 | **Bounded business-evidence integration**, not catalog-only persistence or a general graph executor. Connect the isolated resolver/adapter to the exact registered synthetic direct-dependency operation using `ontology/local_catalog.py`, `ontology/local_tools.py` and `ontology/adapters/delegated_sql.py` boundaries; preserve fixture routes as fixtures. No models or hosted agents. | Owner: Backend Dev; reviewers: Code Reviewer and Architect; human domain/data owner reviews oracle; Unit Tester via I6 | Reviewed I2/I3; explicit I4 authorization and domain-owned first row contract/scenario decision | **Given** explicit source selection and reviewed exact pin/binding, **when** resolving/executing through injected SQL, **then** require release hash, assignment/binding revisions, dataset/snapshot UIDs/manifests and released date/dataset/calculation declarations at resolution and final delivery. Scope SQL and recheck returned evidence, cap at 200 rows/16 columns, reject conflicting/overflow facts, distinguish denied/empty/unsupported/failure, and emit provenance/gaps. Rebind/revoke/retire/withdraw/fence invalidates context without retry/latest/default/fixture fallback. Baseline/correction known answers use the fixed 2026-12-01 scenario; no live business read is enabled. |
| I5 | **Optional isolated inspection/history UI slice** in `ontology/web/src/api.ts`, `App.tsx`, `Authoring.tsx`, `UseCaseAssignments.tsx`, `ToolWalkthrough.tsx` and sibling components as affected. Implement future-client mode deliberately, without repurposing the mock actor selector. Scope to initialization, explicit selection and read-only history/provenance before separately authorizing new governed-write UX. | Owner: Frontend Dev; reviewers: Code Reviewer, Backend Dev for contract and Architect; Unit Tester owns Playwright via I6 | Reviewed I3; I4 if evidence walkthrough included; explicit I5 authorization | **Given** bounded admitted capabilities/candidates and historical segments, **when** selection, conflict, generation/session change, cancellation or denial occurs, **then** preserve dirty inputs until confirmed discard, clear stale context/tokens/answers and never execute history, auto-bind a candidate, retry or fall back to fixtures. Render gaps/provenance and untrusted text safely; keep explicit plan review separate from execution and pending locks consistent. Existing loopback UI/default fixture mode is preserved; no hosting or live sign-in is authorized. |
| I6 | **Complete for I1 and current I2 technical validation.** Historical I1: 33 focused / 120 full contracts. I2: four independently authored test files listed above; final **26 SQL-focused / 146 full contract / 2 profile tests PASS**, validator and whitespace PASS. Code Reviewer approved all 11 I2 files; Architect conformance approved. Confirm final command/evidence attribution for documentation closure, not another design phase. | Owner: Unit Tester, independent of implementation; reviewers: Code Reviewer for tests and Architect for conformance/coverage | Authorized I2 and final dependency/UUID ordering fixes; supplied final results; I7 documentation review remains separate | **Given** the exact I2 checkpoint, **when** Unit Tester confirms command/checkout evidence, **then** retain focused/full/profile counts separately, report S6 coverage and pass/fail/blocked/not-run status accurately, and do not attribute execution to Planner. Cover stale generations/pins, history gaps, audit/fence failures, ambiguity, no fallback and unsupported operations. Static checks/mocks do not establish SQL locking/constraints/OBO/permissions/restore or execute DDL; L1/L2 remain open. No fresh API/browser/hosted run is claimed. Future UI work selects existing isolated Playwright suites, port 8772 and temporary storage/no server reuse. |
| I7 | **I1 complete and merged; current I2 README/roadmap concurrently authored, reviews not yet claimed.** Next bounded work is to reconcile existing I2 artifacts and final I6 evidence in `ontology/README.md` and `docs/ontology-roadmap.md`, resolve specific findings and obtain Architect/Unit Tester review. Only this plan is edited by Planner; its review belongs to Architect. | Owner: Docs writer for README/roadmap; Planner for this plan; reviewers: Architect and Unit Tester for docs, Architect for plan. Planner reviews only Architect-authored output, not this plan | Merged I1/I7; actual I2/I6 results and supplied technical approvals; current docs and plan reviews outstanding | **Given** existing I2 implementation and supplied validation, **when** current docs/checkpoint are independently reviewed, **then** describe implemented offline SQL artifacts honestly, separating them from absent driver/DDL runner/network/store activation/API/UI database use. Keep accepted ADR 0001 separate from technically approved Proposed ADRs 0002–0005, human policy and live gates. Do not preclaim docs approval, disclose private profile values or edit historical PDF/HTML. At an independently reviewed/tested checkpoint, standing permission permits automatic commit/push/PR with notification, never merge; this assignment performs none. I3 needs a separate bounded assignment. |
| L1 | **Later separately approved live schema and identity/SQL qualification.** Human-authorized synthetic target execution only after reviewed disabled artifacts and independently reviewed harness. Separate permits must name schema execution, reads/writes, OBO intended-user allow/deny, direct-client deny, fault injection and cleanup. | Owner: Human SQL/identity operator supported by Backend Dev; evidence owner: Unit Tester; reviewers: Architect and human security/data/operations owners | Reviewed I2/I3 and I6/I7 for selected scope; explicit private profile/target/users/permissions/window/limits; human policy decisions applicable to that scope | **Given** a valid scoped permit, **when** approved migration artifacts and harness execute on that target, **then** independently qualify actual types/collation/FKs/JSON/routines, transaction locking/atomicity/generation/receipt uncertainty, certificate OBO/TLS and current-policy allow/deny without service identity fallback. Record actual results separately from mocks; unresolved routine actor binding, audit/journal/fence or permissions blocks activation. Until authorized, database remains unconnected/unmodified by this work; no runnable live commands are invented here. |
| L2 | **Later separately approved migration/recovery rehearsal and isolated cutover**, not automatic follow-on to L1. Inventory only authorized actual inputs; reconcile hashes/history gaps, freeze and rollback, backup/artifact custody and complete independent authority journal/fence through trusted watermark. Hosted migration excluded. | Owner: Human data/operations operator supported by Backend Dev; evidence owner: Unit Tester; reviewers: Architect and human security/records/release owners | L1 accepted for exact scope; reviewed I4/I6/I7 if evidence included; explicit source/migration/restore/cutover permits; approved retention/holds, RPO/RTO, freeze/rollback and recovery owners | **Given** an authorized manifest and quarantined destination, **when** rehearsal/restore and cutover checks run, **then** IDs/revisions/releases/pins/receipts/mock provenance reconcile, missing history remains explicit and all authority changes/restrictions are replayed before reopening with a new generation. Fresh tokens cannot resurrect revoked access; unresolved tail/intent/policy keeps routes fenced. Human acceptance and separate enablement approval precede isolated routing; no silent dual-write, source deletion, Gold replacement, deployment or live inference follows. |

**Review gates:** Code Reviewer must independently approve each implementation
and test diff; Unit Tester independently owns executable validation; Architect
reviews technical conformance; designated documentation reviewers approve docs.
L1 exclusively denotes live schema and identity/SQL qualification: I3's activation
gate, I6's live SQL qualification boundary and L2's prerequisite refer to that
task, not the optional expansion triage task EXP-TRIAGE.
None substitutes for human authorization or SQL/security/recovery qualification.
I1's package is merged. I2's offline code/test/conformance reviews have passed;
its package closure still requires current I7 docs reviews and Architect review
of this plan. Standing checkpoint commit/push/PR permission is not permission
to merge, expand to I3 or perform live work.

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
I1/I6/I7 complete and merged in PR #53 → user-authorized offline I2 implemented,
technical reviews and I6 complete → current I7 docs/checkpoint reviews pending →
independently reviewed/tested checkpoint eligible for standing automatic
commit/push/PR permission with notification, **no merge**. I3 → I4/I5
packages follow only when separately assigned and reviewed. L1 live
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
and confirmation that the documented commands match the final I2 run; no new
transcript or exact I2 validation HEAD is invented here.
This reference does not request another run or
installation. Any later authorized rerun must coordinate dependency
downloads/system-library changes with the operator; no cloud credentials or
service access are needed. All commands below run from the repository root.

#### Current I2: concrete offline commands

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
7. After current I2 I7/checkpoint reviews, what exact bounded I3 assignment, if
   any, will the user authorize (files/interfaces, initialization/read scope,
   mocked tests and exclusions)? Standing automatic commit/push/PR permission
   already exists for independently reviewed/tested checkpoints with notification
   and no merge; it does not authorize I3 or live work. Who holds explicit
   adoption authority for Proposed ADRs 0002–0005 beyond the already authorized
   bounded technical implementation? Blanket adoption is not inferred or made
   a retroactive prerequisite for completed I2 offline work.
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

**HANDOFF:** To **Architect for independent review of this I1/I2/I6/I7 checkpoint
plan**, and **Unit Tester for command/evidence confirmation and I2 docs review**.
Planner has not reviewed its own plan or run tests. I1/I7 are merged in
user-verified PR #53 (`4904e45b2b4393b86b71de5757fde9232f47ee0f`); current branch
is supplied as `feat/ontology-sql-persistence`. Authorized offline I2 has seven
Backend Dev files and four independent Unit Tester files; Architect conformance
APPROVED after three dependency fixes and Code Reviewer all 11 APPROVED after
the UUID ordering fix. Supplied final validation: **26 SQL-focused / 146 full
contracts / 2 profile tests, validator and whitespace PASS**, static/mocked only.
**Next bounded work: finish I2 I7 README/roadmap reconciliation and obtain its
Architect/Unit Tester reviews; neither is claimed passed here.** Migration
artifacts exist but were **never executed**; no DDL runner/driver/network/store
activation/API/UI database use is delivered. Technical approval is not blanket
ADR adoption, human policy or live approval. At an independently reviewed/tested
checkpoint, standing permission permits automatic commit/push/PR with user
notification, **no merge**. I3 requires a separate bounded assignment, not more
broad design or an implied live authorization. This handoff edits only
`docs/plan.md`; no code/tests/other docs edits, commit, push or PR actions.
