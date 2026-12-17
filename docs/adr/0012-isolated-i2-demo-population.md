# ADR 0012: Additive draft-linked I2 demo population

**Date:** 2026-12-16
**Status:** Proposed; revised for Planner findings 1–4; same independent Planner
recheck pending. Architect APPROVED the Planner's current demo-population
amendment, not this ADR. The user approved demo Fabric population; this revision
does not reopen that decision. No implementation, tests, new target observations
or execution of an exact write is asserted.

## Context

The user directs actual bounded synthetic population of Fabric
`ontology_catalog.ontology_i2`, definitions then instances, followed by an
editable draw.io artifact/roles page. Witness is explicitly deferred for this
demo. It must not be made an import prerequisite.

The existing schema was reported installed as an inert 29-table shell; current
state must be privately reverified. The unchanged supply-chain fixture is draft
`0.1.0`. Existing CatalogRevision allows only published/retired; operational
records require a Release. `operational_example.synthetic_scenario()` explicitly
requires published input and includes mock publication/dataset/assignment-era
identities inappropriate to this import. Neither relabelling draft bytes nor
inventing governed state is acceptable.

Existing initialization is schema-only and refuses existing targets; synthetic
I2 dependencies are not live SQL clients. The separate operator tools establish
Government profile, Azure CLI identity, private-custody and fixed-artifact
patterns, but their consumed permits do not authorize another invocation.
The recorded 2026-12-15 initialization completed 38 individually submitted
autocommit DDL statements through native Driver 18 and independently reconciled
29 empty tables. It establishes a practical fixed-DDL pattern, not transactional
DDL or current target state. Hosted-user OBO remains a different boundary.

## Options

1. **Populate existing release-based tables:** fewer new objects, but requires
   fabricated publication/release/sealed dataset state or relaxing existing
   constraints and readers. Rejected.
2. **Finish Witness/authority or deploy the separate cloud pilot first:** useful
   for their own scopes, but contradicts the demo deferral and changes the
   target/sequence. Rejected as a demo prerequisite.
3. **SQLite/JSON-only population or a new demo schema/UI:** convenient but does
   not deliver actual instances in the requested Fabric schema; unnecessary
   alternate stack. Rejected.
4. **Four additive demo-only tables in the existing schema, with a default-off
   operator loader:** selected. Use evidenced sequential autocommit for the
   bounded migration and transaction-owning atomic DML for each import. Store
   one exact draft document and six draft-linked inline records without runtime
   activation.
5. **Normalize a new general entity/edge/evidence/history subsystem:** stronger
   relational graph constraints but disproportionate duplication for one finite
   six-record example. Deferred; embedded links receive full transactional and
   independent readback validation instead.
6. **Require a new transactional-DDL qualification experiment:** rejected.
   The existing initializer does not expose transaction completion and its
   observed DDL was autocommit. Atomic DDL adds an unnecessary target prerequisite
   for four additive objects. Accept explicit stopped partial migration instead;
   never describe that outcome as a usable extension or retry it.
7. **Hash full future rows/evidence or bind attempts to any chosen directory:**
   rejected. Runtime UUIDs/times/engine IDs cannot be preapproved, and another
   evidence directory cannot reset an attempt. Select deterministic projected
   state plus full dynamic validation, and one existing-private-owner-controlled
   target ledger. This is local custody, not another authority service.

## Decision

Adopt API/operator contract [§19](../api-contract.md#19-proposed--bounded-i2-draftdemo-operator-population).
It is the normative table/envelope/payload/error/bounds/acceptance specification.
Add extension `i2-draft-demo-1`, with a separately reviewed versioned migration
and finite definitions/instances manifests. Exactly four new tables:
DemoExtension, DemoImportReceipt, DemoCatalog and DemoRecord.

Three exact bounded mutations under the user's demo authorization: migration
(four table creations plus singleton receipt), definitions (one receipt plus one
catalog), instances (one receipt plus six records), each with its own protected
operator/window/artifact binding. Migration owns five individually captured
autocommit submissions, not an atomic transaction. Stop on the first failure;
retain confirmed partial DDL, latch uncertainty/partial state, and never retry,
adopt or clean it up automatically. Only definitions and instances own atomic
DML transactions. Each stage refuses existing/partial/conflicting targets and
requires private before/after evidence plus independent fresh-connection
readback. No upsert, overwrite, grant or automatic cleanup.

Keep the original 29 tables empty/unchanged and all original I2 readers,
formats, constraints, refusal behavior and authority requirements unchanged.
An old reader may refuse the added schema; do not enable it or teach it to
consume demo rows. No production FormatRegistry/StoreState seed. No new HTTP,
UI, hosted wiring, authority bootstrap or model/source-discovery work.

Preserve unchanged draft fixture bytes and canonical content. Import only the
existing baseline example facts: one supplier, part, program, supplies,
requires and direct-dependency evidence; BOM quantity 2, snapshot 2026-12-01.
Retain four endpoints, five evidence input links and explicit synthetic/example
provenance, without its mock release wrapper, corrections or invented history.
Complete data and exact count/byte limits are fixed in §19; implementation must
pin actual independently checked artifact/input/hash literals before approval.
Source object names are provenance text, never live references to resolve.

Use the existing approved Azure CLI **human operator** identity, verified
against private exact Government tenant/subscription/operator/SQL-principal
and physical-target bindings. No sign-in, fallback, grants or provisioning is
performed. This is appropriate for the separate demo operator, not proof of
hosted-user authorization. Protected single-use permits record human approvals;
they are not a new authority service. Witness/OBO/MI are not demo prerequisites.
Hosted Fabric access retains mandatory per-user certificate OBO.

The mode/manifest/config matrix and exact five-slice migration envelope in §19.4
are closed. Validate is offline; inspect checks exact cumulative pre-state;
verify checks exact cumulative committed state for its explicit stage, never
accepts a later stage or performs recovery. Read permits carry only the known
observed-state projection expectation, not payload or future before/after/
evidence hashes. Imports pin independently verified predecessor evidence.

Preapproved state uses `i2-draft-demo-state-v1`: canonical sorted schema and
PK-ordered complete rows, bytes encoded as lowercase hex, canonical ASCII JSON
and SHA-256. Exclude only runtime run IDs/timestamps and engine physical IDs;
replace import/FK UUIDs with validated checkpoint roles. Preserve all original
tables, counts, payload/provenance bytes and deterministic columns. Exact
encoding/order and schema normalization are normative in §19.5. Validate every
excluded value against permit/reservation, write timing/window and retained
predecessor evidence; omission from a digest is not omission from validation.
Full observed evidence retains all IDs/times/bytes and gets its own hash only
after capture. No future full-evidence hash or self-hashing manifest is required.

One pre-established protected ledger UUID/genesis/path is anchored in
owner-approved private target evidence and matched by config/permits; evidence
directories are not ledger identities. Durably consume permit/run IDs under
one target lock before identity access. Never silently create/replace a missing
or corrupt ledger. Unknown dispatch or partial migration blocks all new writes
even with new IDs/directories; fresh read-only reconciliation cannot itself
clear that latch. Trust remains the existing private human-owner boundary,
not resistance to that owner rewriting all protected inputs. No authority
service, cloud resource, Witness or signature bureaucracy is introduced.

On confirmed DML precommit failure, roll back and verify prior state. Migration
has no rollback claim: confirmed previous slices remain, and partial completion
is explicitly non-success. On uncertain dispatch/commit/rollback or process
death, retain evidence, stop writes and reconcile read-only. Committed content
is retained; no destructive reversal is shipped. Recovery/removal requires its
own narrowly reviewed exact-state decision, not a replay of population.

### Exact-state recovery amendment — 2026-12-16 (Planner review pending)

**Context.** Actual run `28e5b742-1af1-47be-a5ef-b7eb6cd35309` stopped
`partial-ddl` / `partial-applied` after one acknowledgement. File-backed
diagnosis confirms unquoted reserved `checkpoint` references; exact server
diagnostics were not retained. The independently reported fresh reconciliation,
persisted with explicit limitations, finds only empty DemoExtension added;
original 29 tables unchanged/empty and the other three demo tables absent.
Raw full observations were not retained. §19.7 pins the private diagnosis,
failed evidence and reconciliation hashes; fresh durable state capture remains
mandatory. This is not a claim that the author observed the target.

**Options.** (1) Replay/reset/drop or relabel the old run successful: rejected,
destroys provenance or risks collisions. (2) Require Witness/new resources or
restart general population authorization: rejected, unrelated to this bounded
bugfix. (3) Retain the first empty table and explicitly review completion of
only three corrected CREATEs plus singleton INSERT: selected.

**Decision.** Adopt proposed [§19.7](../api-contract.md#197-proposed-amendment--exact-state-completion-of-the-failed-migration)
as the narrow exception to the preceding no-resume/latch rules. New single-use
recovery IDs/permit bind the exact failed history, corrected artifacts and
observed partial state under the same ledger/target lock. Preserve commit
`588d1e5`, original artifact bytes/hashes and failed records; new versioned
artifacts and explicit composite provenance identify what actually executed.
The singleton identifies the corrected completion target and recovery run,
not a successful replay of the full migration. A narrowly bounded native
parse-only check may catch lexical defects without executing SQL or creating
a qualification program; unsupported coverage is explicit, never execution
fallback. No additional general user recovery authorization is required by
this decision beyond the user's direction to proceed; independent review and
protected exact operator/window/artifact approval remain required.

**Consequences.** Recovery is still sequential autocommit and may fail partially.
No automatic retry, cleanup, ledger replacement/reset or generic unlock.
Only durable completion evidence plus independent recovery verification permits
an append-only completion event resolving the specific failed/recovery runs;
all other latches and consumed IDs remain. Later ordinary stages require that
verified composite predecessor. Backend implements, UnitTester tests and
CodeReviewer reviews only after Planner's independent contract review. This
amendment asserts no implementation, tests, live recovery or author approval.

### Historical anchor/current permit amendment — 2026-12-16 (Planner review pending)

**Context.** The original private target-anchor window expired during review;
recovery-inspect preparation reports no SQL or reservation. A fresh permit
cannot override the expired anchor, and unconditional current-anchor equality
in ledger replay would reject historical records after changing that anchor.

**Options.** Overwrite controls, reset the ledger or ignore old hash bindings:
rejected. New config/anchor lineage would preserve history but adds unnecessary
protocol. Renew general population authorization for review delay alone:
unnecessary. Select unchanged historical anchor plus current finite mode permits.

**Decision.** Adopt §19.7's scoped current-permit rule for this exact recovery
and remaining two imports/readbacks only. Preserve original config/anchor
bytes/hashes and their historical dates; current protected permits confirm
finite windows of at most 30 minutes. No automatic renewal or new fields.
Keep static identity/target/ledger checks and historical anchor equality in
ledger replay unchanged. Original attempt timing retains its original dual
window checks; later execution/predecessor timing uses its own retained permit.
Same ongoing demo authorization, no extra general user approval or authority.

**Consequences.** Old failures, windows, evidence and consumed IDs remain
auditable; new permits cannot extend a reserved attempt, retry recovery or
clear a latch. Actual current exclusivity, fresh state checks, independent
implementation/test review and exact permits remain mandatory. No new migrate
or unrelated scope is admitted. This replaces the unapproved lineage proposal,
not executed history. Planner independently reviews this specification.

### One-run pre-business-dispatch disposition — 2026-12-16 (Planner review pending)

**Context.** Definitions run `b331aa37-ae85-4935-b048-e31dd4d85d8a`
terminated unknown/rollback-unconfirmed during native transaction initialization.
The retained diagnosis places failure before application dispatch; independent
durable readback captures unchanged migrated state, not definitions success.
Neither counts nor the ambiguous transaction probes certify rollback.

**Options.** Rewrite the terminal outcome or generally unlock unknown runs:
rejected. Perform SQL cleanup/recovery despite no business dispatch: unnecessary.
Select one reviewed append-only disposition applying existing closed
pre-dispatch semantics to this exact historical terminal.

**Decision.** Adopt §19.7's proposed fixed-run `no-business-dispatch`
disposition, requiring independent failed-source/trace/closure reconciliation
and durable unchanged-state evidence. Preserve unknown history and consumed
IDs. Resolve only this write block through a validated same-ledger append;
no generic mode, new ledger, authority service or general user approval.

**Consequences.** Independent corrected native read-only transaction
begin/rollback proof and source/test review precede any newly permitted
definitions attempt. Missing evidence, possible application dispatch,
ambiguous state or another latch stops. No rollback/success claim or business
SQL replay is authorized; Planner reviews before implementation/execution.

### Current-state read-consumer amendment — 2026-12-16 (Planner review pending)

**Context.** The user approved the next bounded read-only demo consuming the
populated Fabric catalog. Supplied accepted reconciliation establishes current
33-table schema and demo counts 1/2/1/6, unchanged draft `0.1.0`, six synthetic
documents, snapshot 2026-12-01 and quantity 2; original 29 tables remain
empty/inactive. Definitions' ordinary independent verification was accepted.
Instances' historical proof is zero-byte, terminal absent, cause unknown and
historical session closure unproven. WRITE HOLD persists; Witness is deferred.
Existing no-consumer wording and completed-write requirements cannot silently
be treated as permission to use these contents.

**Options.**

1. Relax published-only/governed readers or normal instances `verify`: rejected;
   this invents authority/history and broadens existing admission.
2. Require write-proof repair, hold release or Witness before any new reader:
   rejected for this explicitly approved current-state demo; the reader neither
   repairs history nor needs governed activation.
3. Use fixtures or reconstructed documents as the demo result: rejected; does
   not consume actual stored SQL rows.
4. Admit one isolated current-state reader with separate private read approval
   and evidence, leaving all historical/governed boundaries intact: selected.

**Decision.** Adopt proposed [§19.8](../api-contract.md#198-proposed--isolated-current-state-read-only-demo-consumer).
This is the sole exception to this ADR's no-consumer restriction and §19.4's
postcommit stop: new default-off `demo_read.py`, `adapters/demo_read_odbc.py`
and `operator_demo_read.py`, not another population mode or old-reader adapter.
The full input/SQL/result/bounds/failure specification lives in §19.8.
Normal `validate_dynamic`, `completed_write`, ordinary verify, governed readers
and original 29-table admission remain unchanged/fail-closed.

Bind a separately endorsed accepted-current-state baseline, original private
target/identity bindings, frozen historical ledger hash and a finite single-use
**read** admission. Compare all stored dynamic IDs/times/receipt bytes against
that baseline, without claiming dispatch-time validation or historical closure.
Take the original ledger's exclusion lock read-only; never append, reserve,
repair or release a historical latch. Store only separate new read-attempt
evidence. The accepted report validates expectations, never supplies result rows.

Use existing human Azure CLI Government identity and native ctypes Driver 18
primitives, without changing pinned sources or adding dependencies/pyodbc
fallback. A tiny isolated registry/decoder handles these four tables' binary
payloads, not arbitrary SQL. Autocommit stays ON; explicit SERIALIZABLE
BEGIN, two bounded read passes, ROLLBACK and confirmed idle/cleanup avoid the
old manual-mode probe ambiguity. No commit, write-lock hints or writes.
Original-table reads are bounded EXISTS only; source names do not resolve to
Gold queries. Unsupported consistency/visibility/cleanup stops without fallback.

**Consequences.** The deterministic dependency is demonstrably derived from
SQL-returned records and links while retaining draft/catalog/source/receipt/
hash provenance. Equality with accepted current rows is not ordinary historical
verification, publication, authority, Gold readiness or continuing currentness.
Separate local read-attempt files add minimal custody without mutating held
write history; private owner trust/exclusion is not a cross-host authority or
tamper-proof service. SERIALIZABLE reads can block and have finite budgets.
The isolated native decoder needs independent binary/type/cleanup tests rather
than pretending the initializer already supports these rowsets.

Planner reviews this authored amendment/contract independently before Backend
implementation; UnitTester and CodeReviewer own separate test/source gates.
Live read remains separately gated after source/test/docs review and exact
private config/target/operator/query/window/evidence approval. This amendment
authorizes no live call, write, grant, provisioning, HTTP/UI/model integration,
history repair, hold release or governed activation.

### Offline instances assessment amendment — 2026-12-17 (Planner review pending)

**Context.** Architect independently **APPROVED** the new top offline-only
assessment checkpoint in Planner's `docs/plan.md`, supplied base `33c2f30`.
That is not review of this authored amendment. The retained ledger has a
`complete` / `commit` acknowledgement at sequence 55, an existing empty
instances proof, no terminal for that write run and unproven old session
closure. Sequence 57 and the accepted reconciliation retain
`not-applied` / `readback-mismatch` for a different, readback run. Those
observations can corroborate current rows, not normal workflow completion.
The corrected accepted read retains `i2-demo-read-evidence-v1`, including two
full pass objects and cleanup/worker outcomes. Full revision 305e701 is
provenance only; PR #99 is not a dependency or merge prerequisite.

**Options.**

1. Reuse reader/custody/recovery imports or replay the ledger: rejected; crosses
   the approved isolation boundary and risks operational admission/mutation.
2. Repair evidence, append disposition, persist an assessment or clear HOLD:
   rejected; missing historical closure cannot be supplied by current state.
3. Add a signing/approval service or require nonexistent historical traces:
   rejected; neither is needed for bounded offline assessment of human-reviewed
   retained originals.
4. Standalone stdlib library, eight explicit raw-hash-bound protected files,
   immutable caller expectations and redacted in-memory output: selected.

**Decision.** Adopt [§19.10](../api-contract.md#1910-proposed--offline-instances-evidence-assessment-only)
as the complete callable, retained-format, cross-binding, finite custody/parser
and fixed-result/error specification. Only
`ontology/demo_instances_assessment.py` is proposed application source.
Duplicate small read-only safety validators locally, intentionally; no shared
helper extraction or operational imports. Inspect ledger structure/hash chain
and finite inline documents, never operationally replay it. Compare retained
current rows/provenance and full A/B observations without requalifying the
reader, a live schema, historical dispatch timing or an approval authority.

The eight required files are historical ledger, zero-byte proof, accepted
corrected read, accepted reconciliation, read config, baseline, consumed
admission and preparation provenance. Original owner-approval/execution/
attempt packets, population config/target files and source/archive trees are
not additional traversal inputs. Embedded snapshots/hash/path bindings suffice
for this assessment; no embedded path is followed. Preparation provenance's old
config hash is intentionally distinct from the corrected config hash.
Human reviewers supply expected full hashes and review labels directly in
immutable input records; labels are not signatures, and owner honesty/
independent derivation cannot be established by the function.

**Consequences.** Even completely favorable current 1/2/1/6 draft rows,
quantity 2, snapshot 2026-12-01, read cleanup and worker exit 0 return only
`current-state-corroborated-hold-unresolved`, with WRITE HOLD true and
authoritative false. Invalid/partial/conflicting inputs yield fixed redacted
rejection without partial favorable summaries. No writes, locks, persistence,
CLI/API/UI, native/process/network access, history repair or clearance.
Strict bounded no-follow stable reads reduce local substitution hazards;
they are not tamper-proof custody or a multi-host lease. Independent Planner
review precedes Backend; independent Unit Tester and Code Reviewer gates remain.

**HANDOFF — Planner:** independently review this amendment and §19.10; the author
approved only your plan, not these specifications. Backend handoff is one
standalone module after that review, with existing source, tests, protected
originals and accepted read format unchanged. No execution or publication.

### Fresh synthetic publication amendment — 2026-12-17

**Status:** Proposed; independent Planner review pending. Architect **APPROVED**
only the new Planner-authored top checkpoint in `docs/plan.md`, supplied base
`33c2f30`. No self-review, implementation, tests, SQL/cloud execution or
publication is asserted. Historical decisions/results above remain dated
history; this amendment adds a new narrowly authorized operation.

#### Context

User explicitly approved building and deploying a new Fabric-backed synthetic
publication of corroborated current `quartermaster-supply-chain@0.1.0`,
despite unresolved import history. Original 33-table contents, draft status,
six record snapshots, protected ledger/evidence and HOLD must remain unchanged.
Publication cannot manufacture a missing terminal or certify old session
closure. Ordinary population admission remains blocked.

Implemented I2 rejects publication and its mock release import is not an
approval workflow. The SQLite prototype's actors are not authenticated.
Protected accepted read references actual 305e701 provenance and unchanged
read evidence format; PR #99/#100 are supplied OPEN/unmerged, not dependencies.
Only one original approved human operator identity is established. An
independent agent/source review cannot be passed off as a second human
Government principal or as human acceptance of historical risk.

#### Options

1. Update held DemoCatalog status, reimport records, or seed original I2
   Release/assignment tables: rejected; mutates held state or fabricates
   governed activation and incompatible import authority.
2. Require Witness, new service/OBO/UI, second-human identity provisioning or
   broad I2 first: rejected; not necessary for this bounded owner-operated
   synthetic decision, and outside approved setup scope.
3. Reuse #99/#100 modules by stacking/importing private source: rejected;
   unnecessary runtime/merge dependency. Their evidence/provenance may be
   checked inertly without claiming the older base reader is corrected.
4. Separate immutable publication extension with minimal operator library:
   selected. Three new tables, three UPDATE/DELETE-blocking triggers, one
   fixed migration, one candidate/event chain and one immutable release.
   Original rows are referenced by complete content/snapshot hashes, not
   duplicated or reclassified.
5. Require two independently authenticated humans/signatures: stronger
   separation, but no such second identity/custody is established and this
   would require new setup. Instead explicitly distinguish independently
   reviewed technical input from original-human owner acceptance. No claim
   of production approval authority or non-importing-human review.
6. API-only append protection: smaller DDL but weaker accidental-mutation
   prevention. Select protective triggers on **new tables only**, plus closed
   INSERT vocabulary and full readback. A privileged owner can bypass DDL
   outside the tool; this is a disclosed custody limit, not new role grants.

#### Decision

Adopt proposed [API contract §19.9](../api-contract.md#199-proposed--fresh-synthetic-publication-held-history-stays-held)
as the normative exact inputs, byte/hash domains, seven DDL submissions,
object/constraint names, native acquisition/identity/transaction contract,
bounds, errors, phase custody and live gates.

Extension `i2-demo-publication-1` adds only DemoPublicationExtension,
DemoPublicationEvent and DemoPublishedCatalog plus their three named protective
triggers under existing ontology_i2. No schema/grants/cloud resources or
alterations to old objects. Fixed autocommit DDL retains partial failures
without replay/adoption/drop. Backend supplies reviewed concrete hashes and
expanded DDL before execution; offline design is not live qualification.

Two-pass fresh SERIALIZABLE acquisition validates complete SQL-returned
catalog/six records/receipts and original emptiness, never populates missing
rows from fixtures/reports. Event 1 records exact validated candidate. Independent
technical review (honestly human or agent) binds that candidate/event/evidence.
The original Government human owner then expressly accepts current contents
and unresolved history in protected approval custody. Matching CLI/token/SQL
identity is operator admission, not application authentication; report strings
alone confer no authority. Do not invent a second human or service identity.

Publish revalidates the full current contents in a new transaction under
the immutable extension-row/range locks. Insert review-accepted event 2,
publication event 3 and release atomically, read back before one COMMIT.
Released catalog bytes change only four governance fields, are revalidated
and frozen; original raw/canonical hashes, complete six-row snapshot hash
manifest and permanent historical caveat bind the artifact. Original draft
status never changes. Same-version future edits/republication are refused.
Independent fresh-session readback is required before reporting completed
publication. No assignment or consumer activation follows.

Retain read-only exclusion on the original ledger inode/hash and its unresolved
HOLD; new policy/custody explicitly authorizes only the new publication objects.
It cannot clear/replenish ordinary population permits or historical latches.
One owner-bound workflow/directory has non-replenishing phase attempts before
identity. Unknown dispatch/commit/cleanup/evidence or process death stops all
new writes; inspection is not replay permission. No ledger replacement,
automatic recovery or retrospective proof. Disable-only rollback preserves
committed immutable artifacts; repair requires an exact-state forward review.

#### Consequences

Meets the newly authorized build/deployment scope without pretending historical
population succeeded. Three tables and external review input avoid a general
governance subsystem, new dependencies or hosted/UI wiring. New triggers and
typed native INSERTs require independent tests/source review and actual target
acceptance; unsupported behavior fails closed, not fallback/provisioning.
Old readers can continue refusing the additive schema. New acquisition handles
only this extension's exact inventory and retained Q12b expectations.

Owner-controlled files/identity/handoff are bounded synthetic trust, not
cryptographic human signatures, two-human separation, cross-host locking or
protection against the privileged owner rewriting all custody. Independent
technical review and explicit human historical-risk acceptance must remain
separate claims. Witness and production-grade authority remain deferred.

Implementation/offline validation and independently reviewed implementation PR
precede live activity, no merge by us. Gate A reviews exact DDL/target/operator;
Gate B reviews fresh validation/technical input/human acceptance and exact
publication transaction under the existing user authorization. No additional
general user question is required absent a genuine scope/business change.

**HANDOFF — Planner:** independently review this amendment and §19.9; neither
has been reviewed by its author. Backend owns the exact six source/artifact
paths, UnitTester the three independent test paths, CodeReviewer source/SQL/
tests, DocsWriter subsequent existing-doc updates and Architect their review.
Authorized original operator and independent verifier own bounded live gates.
No code/tests/private artifacts/SQL/cloud/Git publication changed by this task.

## Consequences

### Historical consequences of the earlier population/read decisions

- Meets the requested real Fabric destination without manufacturing lifecycle
  authority or changing fail-closed governed runtime semantics.
- Definitions-only success remains partial; the bounded dataset is populated
  only after independent verification of all six actual instance rows.
- Four tables and inline links minimize scope, but do not claim a generic graph
  store, production permissions boundary, source history or full Gold coverage.
- The prior initialization grounds fixed autocommit DDL; it does not prove new
  SQL syntax, current rights or DML/locking behavior. Use existing Government
  Driver 18 connection patterns with explicit per-stage transaction policy;
  unsupported DML/locking stops that import, not an invented DDL experiment or
  a redirection into Witness. Offline mocks do not qualify the live target.
- Sequential DDL can leave four or fewer new objects without a singleton.
  That is retained partial state requiring explicit recovery review, never a
  migrated/usable extension. This bounded tradeoff removes an unnecessary
  transactional-DDL prerequisite without weakening collision/uncertainty stops.
- Independent Planner contract review precedes implementation. Independent
  source/tests review and separate exact-write approvals precede execution.
  The diagram follows reconciled population and must distinguish observed,
  proposed and partial states.

**HANDOFF — Planner:** independently review the current-state read-consumer
amendment and API contract §19.8 before implementation. This author approved
only Planner's current plan, not these authored artifacts. No live smoke is
approved; WRITE HOLD remains. Earlier handoff retained below is historical.

**Historical HANDOFF — Planner:** independently review the exact-state recovery amendment
and API contract §19.7; the author has not reviewed/approved either artifact.
Backend/UnitTester/Code Reviewer then own separate implementation/test reviews;
authorized operator and independent evidence reviewer own live reconciliation.
