# Bounded I5: offline read-only initialization and inspection UI

## Goal

Record the **delivered, independently tested user-approved offline I5 slice**:
initialization, explicit admitted selection, and read-only
current/history/provenance/gap inspection through a separately explicit
synthetic fixture client. The authenticated boundary remains unmounted and
the existing mock workspace is not replaced.

This Planner assignment edits **only `docs/plan.md`**. No application code,
tests, commands, installs, commits or merge operations are performed. This
checkpoint revision requires independent **Architect review**; Planner does
not review it. The earlier bounded plan and canonical UI-spec path delta were
Architect APPROVED; those approvals do not preapprove this final revision.

**Current disposition (supplied):** all five Frontend implementation files have
Architect and Code Reviewer APPROVAL; both independently Unit Tester-authored
specs have Code Reviewer APPROVAL, with all findings closed. API contract §14
has Planner + Frontend APPROVAL; the Designer-authored `docs/ui-spec.md` has
Architect + Frontend APPROVAL. Independent final validation is recorded below.
**This final plan and Docs Writer's concurrent README/roadmap await independent
review.** The next step is that documentation/evidence review, not another
implementation authorization. No current I5 PR, merge or subsequent-scope
approval is claimed.

### Baseline and evidence attribution

- The separately verified baseline reports I4 PR **#56 approved and merged**
  at **2026-12-14T01:37:46Z**, main merge commit
  **`35ba66f09a2543cc5b26e91352017793f2bbff39`**, seven PR checks and nine merge
  checks PASS, with all I4 code/test/documentation reviews approved.
  At that baseline verification the local I4 branch was `b711933`, the merge's
  second parent; cached `origin/main` at `8db4abb` and local main at `4f9854d`
  were stale, not the verified merged baseline. These are supplied independent
  verification facts, not Planner commands or a fresh checkout observation.
  Previously recorded pending-I4-review/merge and unauthorized-I5 statements
  are superseded by this supplied disposition and explicit I5 authorization.
- Supplied independent final I4 results: **76 focused / 198 contracts /
  38 adapters / 114 API PASS**, catalog validator and whitespace PASS.
  Counts overlap; do not sum them. Two SQLite warnings have **unverified
  provenance**; do not call them harmless, resolved or I4-caused.
- I4's registered synthetic oracle remains **2026-12-01, quantity 2 → corrected
  3**. An unproven selection means `evidence_unavailable` / unable to determine;
  verified `no_matching_authorized_evidence` is unsupported by that adapter.
  I5 neither executes I4 nor manufactures a no-match demonstration.
- Earlier supplied checkpoints retain I1/I7 #53, I2 #54 and I3 #55 as merged.
  Their approvals do not preapprove I5 or qualify live authentication/SQL.
  ADR 0001 remains accepted; ADRs 0002–0005 remain technically approved proposals,
  not blanket adopted policy. No human/live gate is closed.
- The baseline agent reported the **ten unrelated pre-existing files preserved**,
  including agent/design work. Their exact current inventory belongs to that
  separate agent; no fresh cleanliness or content verification is claimed here.
  Continue to preserve them. Never overwrite,
  delete, stage or normalize them. Stop on any proposed-path collision.

### Final I5 review and validation evidence

All entries are user-supplied independent dispositions/results, not Planner
execution or fresh implementation inspection.

| Item | Final supplied disposition / evidence |
| --- | --- |
| `ontology/web/src/i5Client.ts`, `i5Fixtures.ts`, `I5Workspace.tsx`, `main.tsx`, `style.css` | Five Frontend-authored implementation files: **Architect + Code Reviewer APPROVED**. |
| `ontology/web/tests/i5-client.spec.ts`, `i5-workspace.spec.ts` | Two independently Unit Tester-authored specs: **Code Reviewer APPROVED; all findings closed**. |
| `docs/api-contract.md` §14 | Architect-authored client/fixture contract: **Planner + Frontend APPROVED**, including the revised client-owned epochs, shared runtime, supersession, deadlines, cursor expiry, deterministic scheduling and disposal. |
| `docs/ui-spec.md` | UI Designer-authored: **Architect + Frontend APPROVED**. Canonical path is reconciled. |
| Final targeted checks | **2 PASS**, plus **4 browser regressions PASS**. |
| Final focused suite | **247 PASS**. |
| Final full web suite | **282 PASS**; **build + typecheck PASS**. Counts overlap; do not sum them into a unique-test total. |
| Candidate identity / ordering | All **seven candidate-file hashes unchanged, 02:39:16–02:40:45Z**, on base HEAD **`35ba66f`**. This base is not a commit/hash of the delivered candidate bytes; exact digest values were not supplied here. No later run or byte identity is invented. |
| Warnings | Chunk-size, dependency `'use no memo'` and ignored root `VIRTUAL_ENV` mismatch warnings; **provenance unverified**. Do not call them harmless, resolved or I5-caused. |
| Backend validation | **No Python or SQL tests newly run** for I5; historical I4 evidence remains separately attributed. |
| Final documents | This final plan and Docs Writer's concurrent `ontology/README.md` / `docs/ontology-roadmap.md` are **pending independent review**. No I5 PR/merge or whole-worktree-clean claim. |

Exact independently reported commands, recorded as evidence only, not executed
or newly requested by Planner:

```text
npm --prefix ontology/web test -- tests/i5-client.spec.ts --grep 'byte parser boundaries|exactly zero tools' --reporter=line
npm --prefix ontology/web test -- tests/i5-client.spec.ts tests/i5-workspace.spec.ts --reporter=line
npm --prefix ontology/web test -- --reporter=line
```

These correspond to targeted, focused and full runs. The separate four-browser-
regression command was not supplied; do not invent it. The supplied build/
typecheck result is retained without inventing a separate command transcript.

### Inputs and observed implementation

Read `.github/copilot-instructions.md`, `docs/api-contract.md` §§2–3, 8–10,
**12 (I3)** and **13 (I4)**, plus independently reviewed **§14 (I5)**; the architecture design in
`docs/architecture/fabric-sql-ontology-design.md`; existing isolated web entry,
client, authoring, assignments, browser tests and Playwright configuration; and
I3's `ontology/api/authenticated_contract.py` / `authenticated_http.py`.
Older proposal/pending headers are historical, not new authorization gates.

The preserved legacy entry in `ontology/web/src/main.tsx` mounts `App.tsx`;
the explicit I5 entry separately mounts `I5Workspace`. Legacy `api.ts` sends
`X-Demo-Actor`, requires `X-Ontology-Mode: local-test-identities`, and supports
the current mutable loopback prototype. `App.tsx` and `UseCaseAssignments.tsx`
have some first/single-item browsing defaults; those remain legacy behavior,
not the selection rule for I5. Authoring already has dirty/unload guards.

I3 has **thirteen GET mock contracts**, default-off and unmounted, with
injected synthetic collaborators and `registered_tools=[]`. It has no binding
candidate or source-discovery endpoint. I4 is a separate offline Python
library, not an HTTP service. Neither is promoted into runtime by this plan.

## Scope / Out of scope

### In scope: deliberate offline mode and feasible harness

1. Keep `/` and all existing local-client behavior unchanged. The delivered
   explicit entry **`/?workspace=offline-i5`** is selected at initial page load
   in `main.tsx`, mounting a separate `I5Workspace`. An unknown nonempty
   workspace mode produces a fixed unsupported-mode notice, not a fallback.
   There is no in-app mode switch that could unmount a dirty legacy editor.
2. The I5 entry constructs **only an in-memory synthetic fixture transport**.
   It has no fetch/network/credential implementation, configurable origin,
   bearer input, actor selector or service discovery. Its internal
   `/ontology/v1` request descriptions are logical fixture keys, never
   requests forwarded to the existing API. The existing loopback server
   serves built assets only for this mode.
3. Use a distinct local transport discriminator **`offline-i5-fixture`** and
   persistent visible “Offline synthetic fixture — not authenticated / no
   live connection” labeling. Future-shaped fixture responses still require
   the exact **`X-Ontology-Contract: ontology-v1-proposed`** marker; capabilities
   require `contract="ontology-v1-proposed"`,
   `mode="authenticated-synthetic-proposal"` and `registered_tools=[]`.
   Those wire values describe the proposed contract, **not actual identity,
   qualification or deployed security**. The client must reject the legacy
   mode/header/envelopes, not accept a fallback union. No live client is built.
4. A fixed synthetic scenario set in the fixture transport provides deterministic
   success, empty, partial/unavailable, denial, stale cursor, generation change,
   cancellation/late completion and malformed-envelope cases. The offline entry
   may select only these named cases using an allowlisted `scenario` query
   value, defaulting to the baseline when absent; unknown values fail closed.
   Scenario selection is fixture setup, never identity/grant selection or
   arbitrary response/transport configuration. No scenario parameters are
   interpreted by the legacy workspace.
5. Reuse existing Playwright, build and loopback-server configuration. New tests
   import the pure fixture/client modules directly for contract checks and use
   explicit offline URLs for browser scenarios. Fixed in-memory delays/barriers
   and call traces belong to the fixture collaborator; do not expose production
   credentials, arbitrary browser globals or an authenticated test server.
   Tests assert that no data request escapes to either `/ontology/v1` or legacy
   API routes and that no external request occurs. Loopback asset serving is
   not a live-service authorization.

This resolves the feasible mode/harness choice within the approved offline
scope; it does not require a new identity, hosting or backend product decision.
Architect specified exact scenario timing/control interfaces in approved §14;
the delivered fixture/client boundary implements that independently reviewed
offline contract. This is not a new backend or runtime authorization.

### Read and selection boundary

- Initialize capabilities, supported schema and admitted catalog/use-case
  pages. Use only I3 §12.2's closed thirteen-read vocabulary. Select no catalog,
  version, use case, source, record, dataset or temporal target automatically,
  even when exactly one is offered. Current state is an explicitly labeled
  inspection mode; entering history or returning to current is deliberate.
- Explicit catalog selection permits version paging; explicit version
  selection permits its current view/history. Explicit use-case selection
  permits assignment/history. Source choices come from the already admitted
  selected catalog document, with assignment/release consistency checked
  before use-case binding inspection. No `/identity`, discovery, published
  convenience, binding-candidate, receipt or tool endpoint is invented.
- Binding pins and historical target references are **inspection metadata**.
  A reference may be inspected only after an explicit user action and a fresh
  fixture read subject to current synthetic admission. A historical reference
  never substitutes for the current assignment or grants access.
- Record access is limited to the registered synthetic I1 group and explicit
  admitted record references already offered by history. There is no new
  record inventory/search or arbitrary domain browser. Record inspection
  requires the full timeline selector, or the full exact-dataset selector
  including explicit effective instant; never derive it from a source date.
  Do not auto-follow input/endpoint links or invent unavailable selectors.

### Exclusions and repository boundaries

No governed writes, create/edit/lifecycle/assignment/binding controls in I5;
no tool planning/preparation/review/execution, I4 walkthrough or dependency
answer flow; no live auth/sign-in/MSAL, network service access, SQL drivers,
OBO/certificate/credential integration, I3 runtime mount, launcher/API changes,
SDK/model/MCP, new domains, dependency expansion or layout persistence.
No general workspace rewrite or promotion of mock provenance to authenticated facts.

Isolated work belongs in `ontology/web/src/`, `ontology/web/tests/` and docs.
`ontology/api/` and supporting `ontology/` contract/history/adapters are
**read-only references**, not backend implementation targets.
Hosted `foundry/service/web/src/`, `foundry/service/`, `foundry/agents/` and
`foundry/tools/` remain unchanged. Data preparation in `fabric/notebooks/`
and infrastructure in `infra/bicep/` remain unchanged. No replacement
`frontend/` or `backend/` tree.

### Delivered files and interfaces

The delivered boundary is five Frontend implementation files and two independent
Unit Tester specs. No tracked generated assets, manifests, lockfiles, dependency
or Playwright configuration changes are part of this slice. Continue to stop on
collisions with unrelated work.

| Path | Bounded responsibility |
| --- | --- |
| `docs/api-contract.md` §14 | Approved Architect-owned offline I5 client contract: complete consumed DTO/selector/error matrix, transport/scenario interface, exact markers, validation and state invalidation. Does not reinterpret §12 or add routes. |
| `docs/ui-spec.md` | Approved UI Designer-owned screen/state, keyboard/focus, narrow viewport and provenance/gap specification. |
| `ontology/web/src/i5Client.ts` | Separate read-only DTOs, strict runtime decoders, closed logical GET intents and cancellation/context-key handling. Approved §14 supersedes the initial interface sketch: `createI5Client` receives transport + shared runtime; the client alone allocates session/context/request epochs, issues context handles/read tickets and owns invalidation/supersession. UI supplies intent, issued handle and optional cancellation signal, never epoch values. Injected fixture transport returns bounded status/headers/raw UTF-8 bytes. No legacy request/useApi or Python runtime. |
| `ontology/web/src/i5Fixtures.ts` | Detached synthetic responses, allowlisted scenario factory, deterministic scheduling/cancellation and request trace. No persistence, files, identity integration, fetch or SQL. |
| `ontology/web/src/I5Workspace.tsx` | Initialization, explicit selection and inline current/history/provenance/record panels; local state keyed by full inspection context. No general workspace rewrite. |
| `ontology/web/src/main.tsx`, `style.css` | Small explicit-entry branch and scoped I5 presentation/accessibility styles; retain legacy mount and styles. |
| `ontology/web/tests/i5-client.spec.ts` | Unit Tester-owned Playwright-run pure client/fixture contract and state-key tests; no new test framework. |
| `ontology/web/tests/i5-workspace.spec.ts` | Unit Tester-owned independent browser scenarios, race/failure/accessibility and no-network/no-write assertions. |
| `ontology/README.md`, `docs/ontology-roadmap.md` | Docs Writer's final bounded usage/status/evidence reconciliation only. |

`api.ts`, `App.tsx`, `Authoring.tsx`, `DefinitionCreation.tsx`,
`UseCaseAssignments.tsx`, `ToolWalkthrough.tsx`, `OfflineQuestion.tsx` and
`MockPlanning.tsx` remain unchanged. Reuse existing catalog types only where
semantically identical; do not alias legacy envelopes/pins to I3 types.
If an extra shared-file edit proves necessary, return its concrete reason and
revised scope for independent review before editing it.

### Mandatory client/state invariants

- **Strict envelopes:** validate unknown/missing fields, required nulls,
  discriminated variants, boolean/integer types without coercion, safe integers,
  canonical UUID/hash/date/UTC formats, version grammar plus 128-character
  bound, array bounds/unique identities, pin/source/selector consistency and
  completeness/gap invariants against §12/current Python contracts. Arbitrary
  payload/schema JSON remains bounded data, not a second catalog authority.
  Specify a bounded raw-JSON decoder rejecting duplicate keys, invalid/nonfinite
  numbers and excessive depth before render; no new parsing dependency.
- Validate the whole response before exposing it: at most **1 MiB**, pages
  ≤100 items, gaps ≤20, cursors ≤4096 UTF-8 bytes; errors ≤8 KiB, fixed message
  ≤256 characters, issues ≤20. Require `Cache-Control: no-store` and canonical
  `X-Correlation-ID`; check body/header correlation equality where both exist.
  Reject malformed JSON, legacy `detail`/204, wrong status/content type/marker,
  inconsistent envelopes and unexpected registered tools with a local fixed
  safe error. No raw parser, transport or exception text is displayed.
- **Context/races:** key state by transport instance/scenario, local session
  epoch, selection IDs, complete selector, generation/checkpoint and relevant
  assignment/binding/release identities. Hide mismatched content synchronously
  on context change, not only after effects. Abort replaced/unmounted requests
  and ignore late completions even if cancellation is ignored by a fixture.
  Clear dependent selections/data/pages before new requests and on failures.
  Relevant status/pin/generation/admission changes invalidate dependent state.
- **Paging:** first-page filters are explicit; continuation sends cursor only
  to the identical resource. Keep pages at one checkpoint/context; do not merge
  foreign stamps, decode/render cursors or accept empty cursor-only pages.
  Recheck synthetic current admission each page. Stale/denied/expired cursors
  clear dependent history and stop, without first-page restart or retry.
- **Failure/recovery:** generation change, 401/403/404/409/410, fence/audit
  unavailability, capacity/deadline and malformed responses show safe distinct
  states. A lawful typed 410 gap/stub is not success, a blank complete history
  or global absence. Never auto-refresh/retry, choose replacement targets or
  fall back to fixtures of another mode. Offer only explicit reinitialization
  or fresh reads of still-offered exact selections; no automatic sign-in.
- **Presentation:** distinguish semantic version, aggregate/content revisions,
  independent assignment/binding revisions, recorded checkpoint/time, effective
  interval/instant, source snapshot/date/hash, selected dataset, release identity,
  stored segment number, historical state and current state. Preserve nullable
  unknown content revisions/actor refs and actual origins. Label mock-import,
  partial/baseline-only/retired/withdrawn/tombstoned/redacted/unavailable coverage
  truthfully; never synthesize actors/events/lineage or rebrand quantity as an
  executed I4 result. Display only fields actually supplied/admitted.
- **Safe text:** all metadata, payload scalars, labels, gap/error/issue text and
  provenance render as escaped text, never HTML/Markdown, executable links or
  instructions. Do not show cursors, hidden counts, grants, credentials or raw
  diagnostics. Capability hints and history are never permission.
- **Legacy dirty inputs:** the separate initial-load entry avoids sharing editor
  state. Preserve existing dirty/staged/unfinished-addition locks and
  beforeunload/cancel/conflict handling. Any later navigation integration must
  first demonstrate retained input on cancel and confirmed discard before
  unmount; otherwise do not integrate. I5 adds no authoring or layout storage.

## Tasks table

The table retains the reviewed task boundaries and Given/When/Then criteria.
Supplied completion status is recorded in each task; the independent final
dispositions/evidence above govern. Owners author their artifacts; reviewers
never approve their own work. Completed gates are not reopened by historical
future-tense acceptance criteria; final-document review remains pending.

| ID | Task | Owner agent | Depends on | Acceptance criteria |
| --- | --- | --- | --- | --- |
| I5-B0 | **Completed:** baseline/preservation facts; no merge action by Planner. | Separate baseline agent | Supplied PR #56 disposition | **Given** the supplied I4 checkpoint and ten unrelated files, **when** the baseline is independently checked, **then** actual base/merge facts and collisions are reported without inventing a hash, altering unrelated work or transferring I4 approvals to I5. |
| I5-P1 | **Completed:** initial bounded plan and path-only delta Architect APPROVED. This final checkpoint revision awaits same Architect review. | Architect | I5-B0 | **Given** this Planner-authored plan, **when** Architect reviews it, **then** an explicit APPROVED or numbered CHANGES REQUESTED addresses mode isolation, thirteen-read limit, minimal files, feasible harness and sequencing; no self-review. |
| I5-C1 | **Completed:** exact offline client/fixture contract §14 authored; backend surface unchanged. | Architect | I5-P1 initial approval | **Given** §12 DTOs and unmounted factories, **when** §14 is authored, **then** every consumed intent/envelope/selector/error, scenario control and strict decoder rule is specified with the exact markers above; no new route, runtime auth, bearer workaround or I4 execution appears. |
| I5-C2 | **Completed:** §14 Planner + Frontend APPROVED, including revised ownership/runtime contract. | Planner + Frontend Dev | I5-C1 | **Given** Architect's §14, **when** both independent reviews complete, **then** scope/testability and frontend implementability each receive explicit disposition, including source/record reachability without extra endpoints and no mode fallback; Planner reviews only Architect output, not this plan. |
| I5-U1 | **Completed:** bounded UI specification authored at `docs/ui-spec.md`. | UI Designer | I5-C2 approved | **Given** the approved contract, **when** the named UI spec is authored, **then** initialization, explicit placeholders/selections, current/history transitions, all failure/gap states, focus/loading/cancellation behavior and mobile layouts are specified without write/execute controls or new product domains. |
| I5-U2 | **Completed:** UI specification Architect + Frontend APPROVED. | Architect + Frontend Dev | I5-U1 | **Given** the Designer's spec, **when** both reviewers assess it, **then** contract conformance and implementability/accessibility have explicit approval; neither contract authorship nor plan approval substitutes for this review. |
| I5-F1 | **Delivered:** strict client and deterministic in-memory fixture mode; Architect + Code Reviewer APPROVED. | Frontend Dev | I5-U2 approved | **Given** explicit offline entry and approved contracts, **when** capabilities/read/invalid/cancel scenarios run, **then** only injected logical GET fixture calls occur, strict validation precedes exposure, exact markers are enforced and legacy api.ts/default behavior is untouched. Test authorship remains independent. |
| I5-F2 | **Delivered:** read-only UI and small entry/style integration; all five implementation files Architect + Code Reviewer APPROVED. | Frontend Dev | I5-F1 | **Given** admitted fixture pages and explicit user choices, **when** inspecting current/history/provenance or changing context, **then** the invariants above hold, no singleton/next/latest target is chosen, stale content is hidden immediately, history grants no authority, all prose is text and keyboard/narrow-screen access works. |
| I5-T1 | **Completed:** both independent Unit Tester-authored specs Code Reviewer APPROVED; all findings closed. | Unit Tester | I5-F2 | **Given** independently derived §12/§14 expectations, **when** tests are authored, **then** they cover the validation and scenario matrix below with traces/race assertions, not expected outcomes obtained from the implementation under test; no dependency or API harness expansion occurs. |
| I5-T2 | **Completed:** final targeted 2 + browser regressions 4 / focused 247 / full 282 PASS, build + typecheck PASS; seven hashes unchanged in supplied window. | Unit Tester | I5-T1 | **Given** final candidate bytes, **when** isolated validation runs, **then** report commands/results, unverified warning provenance and base/artifact identity separately; no new Python/SQL run or live security claim follows. |
| I5-R1 | **Completed:** implementation Architect + Code Reviewer APPROVED; both test specs Code Reviewer APPROVED; all findings closed. | Code Reviewer; Architect for implementation conformance | I5-T2 | **Given** final implementation/tests and independent evidence, **when** reviewers assess them, **then** dispositions cover strict decoding, race/cancellation, no data-network/write/runtime promotion and regression safety; approvals apply only to reviewed bytes. |
| I5-D1 | **Pending independent review:** final plan and concurrent README/roadmap checkpoint reconciliation. | Planner for plan; Docs Writer for README/roadmap; same Architect reviewer | I5-R1 approved | **Given** actual final evidence, **when** these final documents are independently reviewed, **then** explicit offline entry/limitations, verified baseline and supplied results are accurate; no current docs approval, I5 PR/merge, I6 scope or human/live-gate closure is preclaimed. |

### Independent validation selection and exit evidence

This records independent evidence, **not a new execution request**. No commands
are run by Planner. Unit Tester used `.github/copilot-instructions.md`'s existing
isolated `ontology/web` build and Playwright targets with Node.js 24 and the
existing Chromium/uv/API test prerequisites already approved and available.
No installs/system changes are authorized here. Existing Playwright owns
loopback **8772**, temporary legacy API storage and `reuseExistingServer=false`;
do not reuse another server or run port-conflicting suites concurrently.

Retained validation acceptance scope (supplied final results above; not fresh
Planner execution or an additional test authorization):

1. Pure client/fixture tests: every consumed DTO, exact headers/correlation,
   required nulls/unknown fields, duplicate JSON keys, byte/depth/numeric bounds,
   pin/selector mismatch, wrong mode/legacy result, fixed safe errors, lawful
   410 details and malformed/oversized error fail-closed behavior.
2. Browser happy/empty paths: initialization selects nothing, singletons still
   require choice, admitted paging and explicit source/record/history selection
   work without hidden enumeration, tools or writes. Show genuine supplied
   completeness/gaps/provenance and independent clocks/counters.
3. Adversarial paths: delayed old completion after context change/unmount,
   ignored abort, denial while pending, admission/status/generation rotation,
   stale/expired/foreign cursor, changed checkpoint and hidden/unavailable
   targets. Assert immediate stale hiding, zero automatic retry/replacement,
   cursor-only continuation and no implicit history-to-current execution.
4. Injection/accessibility: hostile metadata/error/payload text never executes;
   keyboard focus, loading/disabled/cancel controls, narrow viewport and
   explicit return-to-current remain usable. Assert no data/external network,
   credentials, mutation methods, persisted selection/layout or actor identity.
5. Full existing `ontology/web` Playwright regressions, especially
   `workspace.spec.ts`, `authoring.spec.ts`, `definitions.spec.ts`,
   `assignments.spec.ts`, `tool-walkthrough.spec.ts`, `offline-question.spec.ts`
   and `mock-planning.spec.ts`: legacy requests/headers/defaults/dirty guards
   remain unchanged. New tests use the same runner, not a new framework.

If unforeseen Python/contract implementation edits are proposed, stop for scope
review rather than making them. Existing unittest discovery roots
`ontology/contracts`, `ontology/adapters`, `ontology/api` and catalog validator
remain the repository's backend regression targets, selected only if justified
by an independently approved scope change. Do not reclassify supplied I4
198/38/114 counts as I5 runs. Hosted, notebook and infrastructure suites are
not selected for this frontend-only slice.

Initial plan, client contract, UI spec, implementation/test review and final-byte
independent validation are complete per the supplied dispositions. **Final
checkpoint documentation/evidence review remains open** for this plan and the
concurrent README/roadmap. Record unrun checks and warnings honestly. Offline UI
acceptance proves only synthetic behavior; **no broad I6 authorization**,
authenticated runtime acceptance or human/live qualification follows.

## Risks

- Future-shaped `authenticated-synthetic-proposal` wire mode could mislead:
  pair it with the distinct fixture transport and persistent offline labeling;
  never show “signed in” or verified identity.
- §12 intentionally lacks source discovery/candidates/record inventory:
  constrain selection to admitted catalog/history references, not extra APIs.
- Handwritten strict decoding can diverge from Python contracts or miss
  duplicate keys/unsafe numbers: approved §14 specifies the consumed matrix;
  independent negative-test evidence supports only this reviewed offline slice.
- Cancellation is advisory; full-context render guards plus request epochs
  must suppress late successes. Cursor possession and unchanged generation
  alone do not prove current admission.
- Fixtures cannot prove JWT/OBO/TLS/SQL permissions, durable audit/fence,
  production cursor security, records policy or live concurrency guarantees.
- Shared stylesheet/entry edits can regress the legacy prototype or dirty
  guards; keep them small/scoped and require the complete existing web suite.
- Baseline/path collisions or undocumented final edits invalidate evidence:
  preserve unrelated files, stop on collisions and rerun affected validation.
- The two historical SQLite warnings remain provenance-unverified; new
  observations require separate attribution, not presumed resolution.
- Final I5 chunk-size, dependency `'use no memo'` and ignored root `VIRTUAL_ENV`
  mismatch warnings also have unverified provenance; technical passes do not
  establish their cause or resolution.

## Open questions

- No missing user product decision currently blocks this bounded offline
  interpretation. Do not invent a sign-in, candidate-binding, I4 demo or live
  gate as a prerequisite.
- No outstanding contract/spec/code/test finding is supplied. Approved §14 and
  the independently approved UI spec settle this slice's DTO/selector,
  client-owned epoch, shared runtime/scheduler and presentation boundaries.
- Baseline merge facts are independently supplied above; seven final candidate
  hashes were reported unchanged. Current cleanliness, exact digest values or
  any later branch/PR/merge state are not supplied and must not be invented.
- The same Architect must review this final Planner-authored checkpoint and
  independently assess concurrent README/roadmap accuracy. Earlier approvals
  do not approve these final document revisions.
- If an essential interaction cannot be represented by the admitted thirteen
  reads or would require changing protected/shared files, report the concrete
  limitation for user decision rather than widening this slice.
- Production identity/client integration, runtime mounting, genuine absence
  proof, governed writes, I4 execution UX and broader I6/live acceptance remain
  separately scoped future decisions.

**HANDOFF:** Ready for the **same Architect's independent final-plan review**.
Client contract, UI spec, five implementation files, two independent test specs
and final validation have the supplied completed dispositions above; do not
restart those gates or treat this plan as self-reviewed. Docs Writer concurrently
owns README/roadmap; all three final checkpoint documents await independent
review. Preserve the ten unrelated files. No I5 PR/merge, subsequent-scope
authorization, live activation, human-gate closure or I6 expansion is claimed.
