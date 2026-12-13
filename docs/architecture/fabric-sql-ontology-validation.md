# Fabric SQL ontology validation strategy and acceptance matrix (S6)

**Date:** 2026-12-13
**Status:** Acceptance proposal independently **APPROVED by Unit Tester and
Architect**, per the supplied final handoff. No new tests run, SQL implementation
established, or live/human approval claimed. Proposal approval is not platform
qualification or human security/retention approval.

## 1. Authority, dependencies and scope

[ADR 0001](../adr/0001-fabric-sql-ontology-persistence.md) selects Fabric SQL
database as the target system of record for ontology definitions/mappings,
governance/releases/pins and managed business entities, relationships and
evidence. External sources retain ownership of their own records; analytical
copies are derived. Supplier/Part/Program is an example, not the storage scope.

This is the docs-only S6 acceptance deliverable from [the plan](../plan.md#tasks-table).
Its dependencies are **design inputs, not approval evidence**:

| Input | Acceptance dependency |
|---|---|
| [SQL design](fabric-sql-ontology-design.md), S1–S3/S5 | Independently APPROVED by Planner and Backend; acceptance target includes the released-source semantic invariant in §§3.3/5. Not implementation evidence. |
| [ADR 0002](../adr/0002-relational-json-ontology-records.md) | Proposal APPROVED by Planner and Backend: relational/JSON authority, evidence contracts, physical constraints and schema evolution. |
| [ADR 0003](../adr/0003-explicit-ontology-history-and-atomicity.md) | Proposal APPROVED by Planner and Backend: history, clock, universal mutation generation, exact execution bindings and authority fence. |
| [ADR 0004](../adr/0004-delegated-ontology-access-and-governed-writes.md) | Proposal APPROVED by Planner and Backend: current admission, mandatory read OBO and governed delegated writes; not permission grants. |
| [ADR 0005](../adr/0005-bounded-ontology-migration-and-recovery.md) | Proposal APPROVED by Planner and Backend: manifested migration, complete authority replay and recovery gates. |
| [S4 API contract](../api-contract.md) | Proposal independently APPROVED by Backend, Frontend and Planner after fixes. Compatibility, errors, paging and historical UI behavior are acceptance inputs, not implemented contracts. |
| Existing code/contracts/tests | `ontology/contracts/catalog.schema.json`, `validate.py`, `publication.py`, `api/app.py`, `local_tools.py`, `planning_sdk/`, `adapters/` and isolated browser suites establish the local baseline only. |

The [proposed API contract](../api-contract.md) distinguishes future
`/ontology/v1` behavior from the implemented local prototype. Existing catalog
JSON Schema, strict HTTP models in `ontology/api/app.py`, tool schemas in
`local_tools.py` and the [component README](../../ontology/README.md) describe
current contracts. Neither the proposal nor this matrix implements endpoints.

These final dispositions supersede earlier pending-review labels in the linked
artifacts. Next is Planner's separately updated bounded SQL schema/store
implementation backlog in [the plan](../plan.md#tasks-table), not SQLite setup
or more general availability proof.

Fabric SQL availability is operator-confirmed; it need not be re-proven.
Exact Government profile, feature behavior, permissions and operational readiness
still need qualification. All real SQL access, including reads, direct-client
deny probes, transaction tests and restore drills, requires separate explicit
approval. This document authorizes no connection, sign-in, credentials, grants,
DDL, installation, migration, infrastructure change, deployment or inference.
Existing SQLite and hosted synthetic Lakehouse/Gold behavior remain unchanged.
Optional Checkpoint A/A1/A2 export and an existing persistent SQLite pin are not
prerequisites.

**Concurrency boundary:** customer concurrent-user isolation testing is outside
this backlog. Local transaction concurrency correctness remains a design
requirement: deterministic competing-writer/read interleavings must be specified
offline and later qualified on an approved SQL target. Neither those checks nor
mock request-local client tests certify customer multi-user isolation.

## 2. Evidence levels and accountable owners

| Level | Intended evidence | Limit |
|---|---|---|
| C — contract unittest | Pure validation, canonical bytes, keys, timelines, manifest reconciliation; local SQLite regression where already present | Does not prove SQL types, constraints, transactions or platform history. |
| A — API unittest | Strict envelopes, admission/error mapping and service/repository failure injection | Mock actors/policies are not authentication or human approvals. |
| K — SDK unittest | Metadata-only planning, exact context propagation, refusal/deadline/cleanup behavior using mocked SDK/credentials | No live inference, model quality, actual usage or authority qualification. |
| D — adapter unittest | Protected-profile selection, bound query/routine parameters, synthetic token/client failures and returned evidence checks | Mock SQL/OBO/TLS clients do not prove actual SQL, identity, grants or isolation. |
| W — isolated Playwright | Loopback prototype UI regressions and, after separately scoped implementation, new contract/inspection states | Test selector is not authentication; no hosted/live acceptance. |
| Q — approved SQL integration | Actual types/constraints, routine enforcement, serializable interleavings and crash/failure behavior on a separately approved synthetic target | Requires an approved harness and target; no runnable SQL suite is asserted here. |
| S — approved security qualification | Intended Government users, OBO/TLS, direct SQL allow/deny and current policy enforcement | Not established by mocked token checks or an operator's unrelated connection. |
| R — approved migration/recovery drill | Source reconciliation, journal/fence crash windows, restore/rollback and measured recovery | Requires approved sources, mechanisms, custody and human thresholds. |
| H — human acceptance | Domain, governance, privacy/records, identity/security and operations decisions | Agent review or passing tests cannot substitute for authorization. |

Every matrix row below is **proposed coverage, not a passed result**. Existing
tests are regression anchors (§5), not evidence that these future requirements
are implemented. Owners are accountable roles, not invented named approvers:
**Test** = Unit Tester; **BE** = Backend; **FE** = Frontend; **SQL** = SQL/data
platform operator; **Sec** = identity/security; **Data** = domain/data owner;
**Ops** = operations/recovery; **Records** = privacy/records/governance.
Test owns automated evidence collection; the listed delivery owner supplies the
implementation/fixture or operational evidence. Architect independently reviews
technical coverage; the relevant human owners retain acceptance.

## 3. Fixed synthetic scenario and oracle

Use the checked-in two-row `ontology/examples/supply-chain.evidence.json` with
snapshot **2026-12-01**, source `quartermaster-gold`, dataset label
`quartermaster-starter-v1`, calculation `direct-dependency-v1`, and illustrative
catalog `quartermaster-supply-chain` / `0.1.0`. The checked-in catalog is draft;
an active published release/pin is only a synthetic test precondition created
inside a future isolated harness, not a claim about an operator store.

| Input fact | Expected authorized result |
|---|---|
| `DEMO-SUP-001`, `DEMO-PART-001`, `DEMO-PROG-001`, `DEMO-BOM-001`; quantity 2, sole source | Program-001-only caller receives this evidence and exact provenance. |
| `DEMO-SUP-001`, `DEMO-PART-002`, `DEMO-PROG-002`, `DEMO-BOM-005`; quantity 1, sole source | Hidden from Program-001-only caller, including totals/cursors/shared-property projections. Separately admitted two-program fixture caller may receive both rows; never Program 003. |
| Admitted metadata/source, empty program scope | Discovery/context may succeed; evidence execution is denied before evidence SQL, not “no dependencies.” Workflow roles/publication do not grant program scope. |
| No matching authorized evidence | Bounded no-match result with scope caveat, not proof of no global dependency. |

Use symbolic D1/H1 and S1/HS1 for exact dataset/snapshot UIDs and manifest hashes;
D2/H2 and S2/HS2 deliberately share the same date/version labels. These symbols
are fixture handles, not real identifiers. Never update the fixed snapshot to
today. A daily effective interval may be used only with an explicitly declared
synthetic manifest assumption; source date is not recorded time.

No expected result may assert schedule slip, allocation readiness, multi-tier
dependency, alternate sourcing or a composite supplier risk score. Human owners
must approve future domain expectations; existing proposed planning acceptance
corpus/mock qualification labels remain proposed/mock-only.

## 4. Requirement-to-scenario acceptance matrix

### 4.1 Schema, identity and sealed evidence (design §§3, 7; S1)

| ID / requirement | Concrete synthetic scenario | Expected result | Level | Owner |
|---|---|---|---|---|
| SC01 — authoritative JSON/projections | Save a catalog with composite entity keys, then perturb one normalized property/mapping projection. Include duplicate JSON keys, nonfinite numbers and forged approval metadata as negative inputs. | JSON Schema/reference checks remain authoritative; projections equal the complete revision document or the whole change is rejected. No operational rows/grants smuggled into metadata. | C, A, Q | Test + BE |
| SC02 — complete source-qualified identity | Reuse a logical ID across two workspaces/sources; omit/reorder a key component; inject same digest with unequal canonical key bytes. | Distinct qualified identities remain distinct; full typed ordered key required; collision quarantines/rejects, never merges. Unsupported key encodings fail closed. | C, D, Q | Test + BE; SQL |
| SC03 — evidence-kind contract variant | Register `direct-dependency` evidence with null definition UID and exact ReleaseSource; try evidence with an entity definition, missing kind, wrong source/release or wrong revision contract. | Valid evidence needs its own governed evidence contract; entity/relationship variants need matching released definitions and no evidence kind. Mismatches reject atomically; no fictitious catalog evidence definition or null-definition bypass. | C, A, Q | Test + BE; Data |
| SC04 — physical bootstrap heads | Interrupt create after inserting null-head CatalogVersion, ManagedRecord or ExecutionBinding; try direct headless INSERT; interrupt before final head validation. | Immediate FKs allow only the controlled bootstrap sequence; failure rolls back identity/revision/head/audit/receipt/clock. No null head commits or open client-owned transaction. UseCase 0 is only the never-assigned exception. | C, D, Q, S | Test + BE; SQL/Sec |
| SC05 — endpoint FK consistency | Put entity UID B in EndpointColumn while RelationshipEnd names A; omit one composite endpoint key column. | Candidate-key composite FK and complete-key validation reject the entire catalog change; no mismatched endpoint or partial projection remains. Qualify actual FK behavior, not a deferred-constraint assumption. | C, Q | Test + BE; SQL |
| SC06 — one selected revision/membership | Add two revisions of the same stable record to D1, duplicate a member, overlap selected half-open intervals or leave a required interval unknown. | DatasetRecord/member constraints and seal checks reject the whole seal; no latest/head fallback fills gaps. Nonoverlapping segments from one selected revision may succeed. | C, D, Q | Test + BE; SQL |
| SC07 — unique live endpoint closure | Split endpoint validity at noon; test exactly one covering state, zero states and overlapping states for each relationship subinterval. Supply a valid endpoint only in D2/current head. | Seal succeeds only with exactly one live selected endpoint per direction/subinterval in the declared closure. Wrong dataset/head cannot repair it. Maxima always checked; minima only for declared-complete datasets. | C, Q | Test + BE; Data/SQL |
| SC08 — exact evidence/calculation links | Evidence links to an input revision absent from D1; separately declare an immutable CalculationInput with exact manifest; introduce a lineage cycle. | Missing closure/wrong hashes/cycles reject; approved cross-dataset lineage is explicit and exact. No floating current-head input. | C, D, Q | Test + BE; Data |
| SC09 — staging and bounds | Fail a staged chunk, mix snapshots, exceed group limits or add a 201st returned evidence row/17th column. | Staged data never advances public heads; failed seal/group leaves no partial activation. Overflow/invalid evidence rejects entire result, not a truncated success. Proposed limits require qualification. | C, A, D, Q | Test + BE; SQL |
| SC10 — payload/reference facts | Change quantity type/null, IsSynthetic, calculation version, object binding or artifact digest/availability. Repeat identical versus conflicting evidence. Independently mismatch snapshot date, dataset version and calculation version against CatalogSource at the exact immutable released revision, including otherwise valid UIDs/manifests. | Reject invalid facts/provenance and conflicting duplicates; collapse identical duplicates only under declared contract. At seal/activation, bind/rebind, execution resolution and final delivery require `SourceSnapshot.as_of_date = CatalogSource.snapshot_date`, `Dataset.dataset_version = CatalogSource.dataset_version` and `Dataset.calculation_version = CatalogSource.calculation_version`; verify released projections against canonical release bytes. UIDs/manifests supplement, never override, those declarations. Failed seal/binding rolls back atomically; execution/delivery mismatch returns no answer/token or fallback. Changed declarations require a new validated/reviewed/published release, explicit new assignment revision and matching explicit binding, not rebinding alone. Opaque governed artifact reference/hash only; unavailable history explicit, no mutable-URL rehydration claim. | C, D, Q, H | Test + BE; Data/Records |

### 4.2 Revisions, transactions and execution authority (design §§4–5; S2)

| ID / requirement | Concrete synthetic scenario | Expected result | Level | Owner |
|---|---|---|---|---|
| TX01 — independent clocks | Edit/validate/review/publish/retire one version; assign/reassign/unassign; bind/rebind/unbind independently. | Future catalog mutations each increment revision; assignment/binding counters never reset. Schema/catalog/content/dataset/checkpoint clocks remain distinct. Preserve today's different SQLite lifecycle behavior as a legacy mapping, not a regression failure. | C, A, Q | Test + BE |
| TX02 — effective versus recorded history | Quantity 2 at checkpoint 10; linked late correction to 3 at 25 for Dec 1 noon. Test interval end, gaps, naive dates and future checkpoint. | Old checkpoint returns 2, new returns 3; half-open boundaries unambiguous. Gaps/unavailable baseline explicit; no carry-forward/backdated recorded time or timestamp-only concurrency token. | C, A, Q | Test + BE; Data |
| TX03 — atomic aggregate/audit | Change entity, edge and evidence together; fail audit insert, projection, receipt insert or final closure check. | All revisions/heads/content/audit/receipt/clock commit together or all roll back. No partial aggregate or success from a diagnostic log alone. | C, D, Q | Test + BE; SQL |
| TX04 — universal generation | For create/copy/first assign/unassign/bind/unbind/contract/snapshot registration/seal/withdraw/schema maintenance, submit missing or pre-restore generation with otherwise matching revisions/request ID. | Proposed HTTP missing generation is 422; well-formed stale generation is 409 under locked StoreState before receipt interpretation or authoritative effects. Request hash binds actor, generation, operation, all expected heads and exact input/target hashes. | C, A, D, Q | Test + BE; SQL |
| TX05 — receipt and ambiguous commit | Reuse request ID with same versus changed body/actor; disconnect before/after commit; look up restored receipt using old/current generation. | Only admitted same-generation same-request receipt deduplicates without reexecution. Old generation conflicts; historical receipt inspection is never current success. No blind retry/new ID; uncertain connectivity/not-found does not establish rollback. | C, A, D, Q | Test + BE; SQL |
| TX06 — local transaction concurrency correctness | Deterministically pause two writers on one expected revision, race create for unused ID, and pause writer A before checkpoint reader/writer B. | One winner per expected head/create; loser conflict without effects. Store clock serializes commit order: no lower checkpoint commits after a returned higher checkpoint; rollback restores counter; no dirty/mixed reads. Specify offline schedules, then prove actual locking in Q. | C, D, Q | Test + BE; SQL |
| TX07 — deadlines/cancellation | Inject lock timeout/deadlock/cancel before commit and connection loss after possible commit. | Bounded safe failure; resources close; no automatic retry/fallback. Precommit cancellation rolls back; postcommit cancellation cannot undo committed history. Receipt/fence reconciliation governs uncertainty. | A, D, Q | Test + BE; SQL |
| TX08 — immutable releases/editor exclusion | Edit after review; let any prior editor review/publish; retire released document; change `$schema`, governance or array order in a hash input. | Editing clears approval; cumulative editors excluded. Full canonical published document bytes/hash domain retained; retirement never overlays/rewrites release bytes. Reviewer may equal non-editor publisher unless humans require more. | C, A, Q, H | Test + BE; Records |
| TX09 — exact governed binding | D1/S1 and D2/S2 share 2026-12-01 and version labels. No binding, stale assignment, mismatched manifest, or only one candidate exists. Separately change each released-source date/version declaration while keeping otherwise valid exact UIDs/hashes. | No implicit dataset selection. Execution needs revisioned binding to exact current assignment/release, dataset/snapshot UIDs and both manifest hashes. At seal/activation, bind/rebind, execution resolution and final delivery repeat `SourceSnapshot.as_of_date = CatalogSource.snapshot_date`, `Dataset.dataset_version = CatalogSource.dataset_version` and `Dataset.calculation_version = CatalogSource.calculation_version` against the exact released CatalogSource, verified against canonical release bytes. Manifests never override declarations. Corrected sealed D2 alone changes no selection; same-declaration correction requires explicit binding revision. Changed declarations require a new validated/reviewed/published release, explicit new assignment revision and matching explicit binding; mismatch fails closed without automatic rebind/fallback. | C, A, D, Q | Test + BE; Data |
| TX10 — invalidation/final delivery | Rebind D1→D2→D1, assign away/back, unassign, retire, withdraw, revoke scope or rotate generation between planning/read/final delivery. | Prior contexts fail even if labels/release match again; recheck all binding/pin/hash/status/policy/fence predicates before delivery. No new token while fenced, latest/default substitution, source fallback or historical execution. | C, A, K, D, W, Q | Test + BE/FE |
| TX11 — fenced administrative exceptions | Attempt request-selected “ignore generation”; run import/recovery batch with wrong destination generation/manifest/permit. | Ordinary bypass rejected. Empty inaccessible-store initialization and fenced generation rotation require distinct approved manifests/permits; all head/closure/audit checks still apply. Imported generations/receipts are provenance only. | C, A, Q, R, H | Test + BE; Ops/Sec |

### 4.3 Identity, disclosure and interface regressions (design §§6–9; S3/S4)

| ID / requirement | Concrete synthetic scenario | Expected result | Level | Owner |
|---|---|---|---|---|
| SE01 — validated caller/OBO | Invalid issuer/tenant/audience/lifetime/client/scope, app-only assertion, spoofed actor; certificate/OBO/SQL denial for valid user. | Reject before unauthorized SQL; every hosted Fabric metadata/history/evidence read uses caller certificate OBO. No MI/SP, CLI, password or service SQL fallback. Mock tests prove branches only; intended-user S qualification required. | A, D, S | Test + BE; Sec |
| SE02 — exact Government profile | Supply commercial host, Warehouse profile for database, unexpected database/port, TLS failure or request-selected registry override. | Exact protected profile/physical identity and Government audience qualified; TLS validation enforced; deny mismatch. Existing Warehouse helper suffix is not proof of database support. No connection secrets in output. | C, D, S | Test + BE; SQL/Sec |
| SE03 — least privilege/actor binding | Approved synthetic reader attempts base-table/history enumeration and DML; editor calls publisher routine or forges actor/session context. | SQL independently denies excess access/direct DML; governed routines bind nonspoofable delegated actor/current scope. If enforcement cannot be qualified, route remains disabled; no compensating broad grants. | A, D, Q, S, H | Test + BE; SQL/Sec |
| SE04 — metadata versus program admission | Run §3 metadata-only, Program-001-only and two-program fixture cases; submit program grants in browser/model/catalog. | Metadata success never grants data access; metadata-only execution denied before evidence SQL. Program 002 absent from Program-001 result/counts; request grants rejected. Exact known answer and scope caveats retained. | C, A, K, D, W, S | Test + BE/FE; Data/Sec |
| SE05 — current history admission | Formerly admitted caller requests old checkpoint, assignment-history cursor or retired release after current revocation. Test shared/multi-scope records. | Current history + metadata/source/data admission required per target/input; hidden totals/actors/cursors do not leak. Retired inspection explicitly inspection-only; one allowed scope never unlocks a multi-scope payload. | C, A, D, W, S | Test + BE/FE; Sec/Records |
| SE06 — redaction/holds/integrity | Add current disclosure mask after backup; inspect earlier history; request purge under hold; tamper with local content and recompute local chain. | Current masks override old snapshots; hold blocks destruction, not grants viewing. Approved erasure leaves lawful nonrevealing stub/unavailability, never new bytes under old hash. Independent trusted manifest comparison required; local hashes alone not tamper-proof. | C, A, Q, R, H | Test + BE; Records/Sec/Ops |
| SE07 — audit/log failure | Required read-audit sink unavailable; SQL audit fails; inject token/SQL/row/exception strings into failures. | No data or mutation success without required audit; safe fixed errors/correlation IDs only in general logs. No raw credentials, endpoints, questions, rows or exception text; restricted audit has separate admission. | A, D, Q, S | Test + BE; Sec |
| UI01 — strict envelopes/errors | Boolean/string revisions, duplicate JSON keys, extra SQL/host/grant fields, oversized body, unsupported temporal selectors, stale nested generation. | Reject strictly without effects; JSON Schema remains catalog authority. Reconcile future 401/403/404/409/410/413/415/422/429/502/503/504 mapping with final S4; no denied-ID existence leak. | C, A, W | Test + BE/FE |
| UI02 — dirty/conflict and history states | Force 409 during draft create/copy/edit and assignment/binding saves; separately force lifecycle-action 409 with no editor open, including unassign/unbind confirmation. Change identity/use case while pending; inspect historical/unavailable/mock content. | Save 409 preserves all typed/staged input and selections; block re-save against refreshed revision/generation until explicit resolution, with confirmed discard/reload and no silent rebase/retry. Lifecycle 409 clears stale plans/results and refreshes admitted current state once as a read, tells the user the action was not retried, and never reposts it; dirty authoring is excluded during lifecycle actions. Clear stale contexts/plans/answers; label effective time/checkpoint/snapshot and inspection-only/mock/unavailable history. Explicit review remains separate from execution. | A, W | Test + FE/BE |
| UI03 — SDK stays bounded/metadata-only | Change binding/pin between mocked planning stages; return malformed/refused response; expire qualification or cancel client. | No evidence SQL, grants, tokens or history payload sent to planner; exact trusted execution context checked on return. Default-off mocked workspace and optional unwired SDK remain distinct; no model/live qualification inferred. | C, K, A, W | Test + BE/FE |
| UI04 — shared sibling locks | Pause each mutation/planning/discovery/execution flow; attempt sibling actions, identity/use-case/source changes and assignment/binding changes during execution. Navigate/cancel with typed or unfinished additions; deliver a late response after context changes. | One shared in-flight lock disables sibling controls, selectors and competing actions; execution cannot race sibling assignment/binding changes. Dirty editors lock navigation and warn on cancellation/unload, including unfinished additions. Distinct sibling keys prevent state reuse; subject/context/request keys discard late completions. Releasing a lock does not prove rollback. | A, W | Test + FE/BE |
| UI05 — checkpoint-stable, nonrevealing pagination | Page admitted history while new commits occur; expire the cursor (maximum five minutes), rotate generation, change policy epoch/pin or revoke admission between pages. Include hidden prior/new targets, actors and runs of hidden rows; submit cursor with new filters/limit/selectors. | All pages retain the captured generation/checkpoint and deterministic keyset order; cursor binds query/limit, subject/tenant, policy epoch and last admitted key. Recheck current admission each page; policy/pin change conflicts or denies, generation rotation invalidates active cursors, and invalid/expired cursor returns 409 `cursor-stale`. Never silently restart at a new checkpoint; historical inspection needs a fresh explicit admitted read. Reject mixed continuation selectors safely. Only currently admitted target refs/cursor state appear; no hidden-target existence, totals, hidden-item counts, global sequence-gap explanations or cursor-only empty pages. Actor refs require separate admission. If bounded nonleaking paging is impossible, fail closed. | C, A, D, W | Test + BE/FE |

### 4.4 Migration, authority recovery and schema evolution (design §§3.6, 10; S5)

| ID / requirement | Concrete synthetic scenario | Expected result | Level | Owner |
|---|---|---|---|---|
| MR01 — truthful legacy inventory | Supply catalog fixture, optional SQLite with overwritten drafts/repeated lifecycle revisions, two-row evidence and absent external history/store. | Preserve original IDs/bytes/hashes/event sequence/mock actors as legacy claims and explicit source→target mapping. Missing history/store remains absent/unavailable; no seeding/export dependency, fabricated events or authenticated approval promotion. | C, A, R, H | Test + BE; Data/Records |
| MR02 — deterministic reconciliation | Import same namespace/manifest twice; introduce count/key/hash/orphan/snapshot discrepancy; freeze source then change final manifest. | Verified no-op or conflict, no duplicated history. Reconcile identities/revisions/counts/keys/closure/hashes/order/as-of answers; unexplained delta blocks activation. Freeze high-water equals loaded manifests; no timestamps-only catch-up/dual-write. | C, D, Q, R | Test + BE; SQL/Data/Ops |
| MR03 — import execution authority | Import legacy pin with no binding or mock release; same-date candidate dataset exists. | Explicit unavailable/unbound state; no fabricated execution selection. Authenticated publication treatment needs human rule/new release; exact governed binding and current scope required. | C, A, Q, R, H | Test + BE; Data/Records |
| MR04 — durable authority journal | Inject failure before external prepare, after prepare/before SQL commit, after SQL commit/before durable acknowledgement, and lost coordinator connectivity. | Durable prepare precedes SQL commit; revisions/audit/receipt/AuthorityIntent atomic in SQL. Success/authority visibility only after verified external commit acknowledgement. Ambiguous/unresolved intent fences store-wide reads/mutations/plans/tokens; no distributed-transaction or timeout-as-abort claim. | C, D, Q, R | Test + BE; Ops/Sec |
| MR05 — complete post-backup replay | Back up active state; then retire, unassign, withdraw dataset, rebind/unbind, revoke source/policy and add mask/hold/disposition before restore. | Quarantined restore reconciles every authority event, exact hashes and outcomes to independently trusted watermark W/current policy. New-generation **fresh** plans/tokens cannot execute resurrected retired/unassigned/withdrawn/unbound selections; rejecting old tokens alone is insufficient. | C, A, Q, R, H | Test + BE; Ops/Sec/Records |
| MR06 — missing tail/targets/reopening | Remove journal tail, leave prepare unresolved, use backup-local watermark, omit exact newly bound dataset or retained validator, advance policy after W. | No reopening on unverifiable/gapped state; affected missing exact targets disabled, never rebound to older available targets. Reconcile advanced frontier under fence; owners authorize reopening only after independent evidence. | C, D, R, H | Test + BE; Ops/Sec |
| MR07 — rollback/recovery objectives | Roll back before target writes; separately roll back after accepted SQL writes; assume no prior persistent store. | Before-write routing only after reconciliation; after-write rollback preserves/reconciles new history or stays frozen/rolls forward. No silent stale SQLite/Gold fallback; no prior authority means disable capability. Measure recovery against human-approved numeric RPO/RTO/windows, never invented defaults. | C, R, H | Test + BE; Ops/Data |
| EV01 — retained immutable formats | Deploy stricter validator/canonicalizer; inspect old available release/payload with retained schema/runtime hash; remove/mark validator unsafe. | Historical bytes, identities and hashes unchanged; use exact retained trusted format artifacts, not today's reinterpretation. Unsupported/unsafe reader gives explicit unavailable/unsupported history; no executable code fetched from catalog. | C, A, R | Test + BE; Sec/Ops |
| EV02 — expand/backfill/activate | Add compatible column/projection; change units/key/grain incompatibly; fail halfway through staged backfill. | Compatibility manifest governs reader/writer versions. Reconcile staged projections against immutable bytes; no partial activation/mixed writes. Incompatible semantics require new contract/release/records/dataset and explicit assignment/binding, generation rotation when required. Real DDL atomicity must be qualified. | C, D, Q, R, H | Test + BE; SQL/Data |
| EV03 — downgrade/backup custody | Attempt old binary after new-format writes; restore without format registry/artifacts; reverse migration drops a receipt/revision. | Old writer blocked unless separately approved lossless reverse migration preserves all history/receipts/audit/contracts/pins. Otherwise freeze/roll forward or quarantined restore plus journal reconciliation. No dropping history/validators to make downgrade pass. | C, Q, R, H | Test + BE; Ops/Records |

## 5. Existing runnable local regression anchors

Commands below are copied from `.github/copilot-instructions.md`, the
[ontology README](../../ontology/README.md) and existing package scripts.
They run **current local tests only**, not the SQL matrix. This authoring task
did not run them. No future SQL test command, migration CLI or harness exists
by implication here.

1. **Prepare outside this handoff.** Working directory for every command below:
   the repository root (`quartermaster/` in your checkout). Prerequisites:
   Python 3.13/uv and the already prepared isolated locked environment; optional
   `api` + `api-test`, `planning-sdk` and `delegated-sql` dependencies for their
   respective suites; Node.js 24 and installed web dependencies/Chromium for W.
   Setup commands are in the component README; installation/system-library
   changes require their own operator coordination. No cloud credentials,
   persistent operator store or live approval should be needed for these
   fixture/mocked suites.
2. **Validate metadata and local workflow.** Expect validator success and unittest
   success, without SQL/model access:

   ```bash
   uv run --project ontology --locked python ontology/contracts/validate.py
   uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
   ```

   Anchors: `test_catalog.py` (complete endpoint keys), `test_publication.py`
   (local audit rollback/editor exclusion/release retention),
   `test_assignments.py` (exact pins/unassignment), `test_consumer.py` and
   `test_assigned_consumer.py` (scoped evidence/tools), planning tests and
   `test_planning_evidence.py` (canonical bundle/no-clobber/pin drift and
   reserved SQLite transaction). Those SQLite checks are not SQL isolation proof.
3. **Check current HTTP contracts.** Expect strict-envelope, local-only,
   role/scope and fixture-routing unittest success; not authenticated SQL:

   ```bash
   uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'
   ```

   Anchor: `ontology/api/test_app.py`. Future generation/binding/history contracts
   must be added in separately scoped implementation; current envelopes do not
   acquire them through this document.
4. **Check SDK and adapter mocks separately.** Expect unittest success with
   mocked SDK/token/certificate/SQL clients; adapter tests block network/CLI
   fallback. Existing adapter tests use the Warehouse-style synthetic profile,
   not a qualified Fabric SQL database persistence path:

   ```bash
   uv run --project ontology --locked --extra planning-sdk python -m unittest discover -s ontology/planning_sdk -p 'test_*.py'
   uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_*.py'
   ```

   Anchors include `test_planning.py`, `test_qualification_run.py` and
   `test_delegated_sql.py` (parameterization, scope/overflow rechecks,
   request-local assertions/caches and cleanup). They do not prove actual
   authentication, permission separation, concurrent-user isolation or SQL
   features.
5. **Check isolated UI regressions.** Expect TypeScript/Vite build followed by
   Playwright results for existing browser suites:

   ```bash
   npm --prefix ontology/web test
   ```

   `test` runs `npm run build && playwright test`. Configuration owns loopback
   port 8772 and temporary SQLite storage, refuses server reuse and uses one
   worker. Do not start a competing server or reuse an operator store.
   `authoring`, `definitions`, `catalogs`, `workspace`, `assignments`,
   `offline-question`, `tool-walkthrough`, `mock-planning` and `readability`
   specs protect current dirty guards, explicit review and stale-state clearing.
   They do not exercise future authenticated SQL/history UI.
6. **Report failures safely.** Record command, working directory, checkout
   revision, dependency versions, suite/test name and sanitized failure code.
   Do not claim a historical pass count as a fresh result. Stop on unexpected
   network/credential requests; do not solve a local failure with a live SQL
   connection, system install, grant, server reuse or fallback.

## 6. Future qualification runbook and acceptance record

There are **no SQL commands to run from this document**. Before Q/S/R execution:

1. Retain the independent design/S4/S6 approval dispositions above; reconcile
   later implementation or design changes against this matrix before execution.
   Record new conflicts as blockers; proposal approvals are not qualification.
2. Obtain separate explicit authorization naming synthetic SQL target, users,
   allowed reads/writes/DDL/fault injection, source manifests, isolation,
   cleanup/retention, time window and accountable SQL/Sec/Ops/Data owners.
   Restore/security operations and direct-client deny probes must be explicitly
   in scope, not inferred from permission to run local unittests.
3. Qualify protected exact Government host/database profile, OBO audience,
   certificate custody, TLS/driver/network, governed routines and current policy
   source. Do not commit generated endpoint identifiers, credentials or grants.
   Choose/qualify journal medium, independent watermark custody and backup
   mechanism. Temporal/ledger/CDC, transactional DDL and backup features are not
   assumed.
4. Implement and independently approve a bounded harness/fixtures in a later
   authorized task. It must bind matrix IDs to executable assertions, capture
   pre/post counts/heads/audit/hashes, and control interleavings/crash points.
   Publish actual commands only when manifests/scripts exist. Numeric workload,
   lock/deadline, RPO/RTO, freeze and rollback limits require named human owners.
5. Capture independent results per ID: checkout/design revision, harness version,
   evidence level, synthetic manifest/format hashes, observed versus expected,
   sanitized evidence reference, owner/reviewer, disposition and unresolved gate.
   Separate PASS, FAIL, BLOCKED, NOT RUN and NOT APPLICABLE with justification;
   a mock PASS cannot close Q/S/R/H. Do not retain tokens, raw rows or secret
   configuration in general logs/reports.
6. Human owners decide operational acceptance/reopening/cutover separately.
   Design acceptance alone authorizes neither implementation nor real SQL use.
   Customer concurrent-user isolation, hosted migration and live inference
   remain outside this acceptance backlog.

| Symptom | Required troubleshooting/disposition |
|---|---|
| Local missing optional dependency or Chromium runtime | Report exact missing dependency safely; consult existing README setup. Do not install/change shared host in this handoff. |
| Port 8772 occupied | Stop/report competing local server; never enable server reuse to bypass isolation. |
| Generation/revision/binding conflict | Preserve input; obtain admitted current context and explicitly review a new operation. No automatic retry or latest/default dataset selection. |
| Unknown commit/receipt lookup unavailable | Keep outcome uncertain; generation-checked admitted lookup and authority reconciliation only. Not-found under uncertain connectivity is not rollback proof. |
| OBO/profile/TLS/permission failure | Fail closed; Sec/SQL reconcile approved profile and least privileges. No commercial endpoint or service-identity fallback. |
| Hash/closure/format mismatch | Block activation/delivery; retain original evidence for controlled incident review. No silent repair, hash rewrite or discarded history. |
| Journal outage/unresolved prepare/missing recovery tail | Keep store fenced, including metadata/plan/token endpoints; independent gap-free reconciliation to trusted watermark/current policy required. |

**HANDOFF (next: Architect):** Independently review this minimal documentation
status reconciliation. S6 is independently APPROVED by Unit Tester and Architect;
that approval is not a test execution result. Existing matrix IDs, commands and
separate gates remain unchanged. Human owners retain domain, security, retention
and operational approval. No self-review, new tests, implemented SQL or live/human
approval claimed.
