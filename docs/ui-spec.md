# Offline I5 inspection UI specification

**Status:** Designer-authored; pending independent Architect + Frontend Dev review.
**Scope:** Approved offline I5 initialization, explicit admitted selection, and
read-only current/history/provenance inspection in `ontology/web/`.

Authority: `docs/plan.md` I5 and `docs/api-contract.md` §14, including its
client-owned epoch/cancellation and shared-clock clarifications. The caller
supplies Architect approval of the plan and Planner + Frontend approval of
§14; historical pending headers in those inputs are not new activation gates.
This document claims no independent approval, implementation or test results.
The strict I3 models in `ontology/api/authenticated_contract.py` remain the
field authority; §14 governs their offline consumption.

Only this document is authored in this task. Preserve the ten unrelated
files; their inventory/baseline verification remains separately owned.

## Flows

### 1. Entry and initialization

1. Select the workspace **once, at initial document load**:
   - Absent/empty `workspace`: retain the existing legacy `App` unchanged.
     Ignore I5 scenario parameters in that workspace.
   - Exactly one `workspace=offline-i5`: construct only the §14 fixture and
     client, then mount the separate `I5Workspace`.
   - Other nonempty or duplicate workspace values: show **“Unsupported
     workspace mode. No workspace was opened.”** Mount neither workspace.
   - In I5, absent `scenario` means `baseline`; empty, duplicate or unknown
     supplied scenario means **“Unsupported offline fixture scenario. No
     inspection session was started.”** Do not construct a substitute.
2. Show the permanent offline banner before any initialization result.
3. Initialize serially: `capabilities` → `catalog-schema` for offered,
   supported `1.0.0` → first `catalogs` page → first `use-cases` page.
   Use current first-page selectors and limit 50. Stop at the first
   non-success; never issue the rest of the chain after cancellation.
4. Require the exact §14 transport/header/mode/schema checks. If supported
   schema 1.0.0 is absent, show **“Unsupported catalog format. Inspection is
   unavailable in this offline lab.”** Do not load another validator.
5. On success, announce **“Offline initialization complete. Choose an
   admitted catalog or use case.”** No catalog, version, use case, source,
   record, dataset, checkpoint or effective instant is selected. Singleton
   pages still retain their placeholders.

Initialization is protocol setup, not sign-in. Its four resources may have
different recorded checkpoints; retain their individual stamps, requiring
one generation. `authenticated-synthetic-proposal` is a wire declaration,
never evidence that anyone authenticated.

### 2. Catalog: current → history → historical → current

1. Choose an offered **Catalog**. Clear version and every dependent view,
   source/reference/record selection and cursor before reading its first
   `versions` page. Do not select any returned version.
2. Choose an offered **Version**. Fetch that exact `catalog` with
   `{kind: current}` and show **Current inspection**.
3. Activate **History** to read the first `catalog-history` page, explicitly
   labeled **History inspection**. Do not fetch history in parallel with
   the current view.
4. An available event offers **Inspect catalog at checkpoint**. This
   explicit action reads the same offered catalog/version using the
   page's generation and event's `change_seq`. Show **Historical inspection**,
   with the selected checkpoint, not a reconstruction from the event text.
5. **Current inspection** from history/historical mode initiates a fresh
   current catalog read. Never silently return to current, retain an old
   current document as fresh, or choose another version.

Read/history actions require the corresponding offered capability action.
There is no “latest,” implicit first definition, diagram selection, editing
or lifecycle workflow in this slice.

### 3. Use case and assignment references

1. Choose an offered **Use case** to read its current `assignment`.
2. Show `target=null` as **“Unassigned. No catalog target is declared.”**
   Preserve `assignment_revision`, including zero or a retained positive
   revision. Never fill it from the browsed catalog.
3. **History** reads `assignment-history`; **Inspect assignment at
   checkpoint** reads `assignment` at that event checkpoint.
4. A catalog-pin target stays inert text until **Inspect catalog reference**.
   This action requires its exact catalog and version already offered by
   admitted pages. If necessary, the user first explicitly browses those
   pages/chooses those handles. Do not add a hidden option or fetch an
   unoffered version. With lawful handles, perform a fresh catalog read at
   the reference's enclosing stamp/event checkpoint and verify the pin.
5. Historical assignment/reference inspection remains separate from the
   current assignment. **Current inspection** performs a fresh current
   assignment read; it never assigns the inspected reference.

Unavailable references show **“Reference unavailable for inspection with the
currently offered handles.”** Names/IDs in free text do not offer handles.

### 4. Explicit source and binding inspection

1. **Source** options come only from the explicitly inspected, admitted
   catalog document's `catalog.sources`. Choose none initially.
2. Select a source and an admitted use case. **Inspect binding** is enabled
   only when the currently inspected catalog and fresh current assignment
   identify the same catalog/version/release. If missing/mismatched, explain
   **“Inspect the exact catalog release declared by the current assignment
   before inspecting this source binding.”** Do not switch either choice.
3. The one explicit action may run the §14 bounded serial chain:
   current `assignment` → exact selected `catalog` at its stamp → `binding`
   for that use case/source at the same stamp. Check the full pin, generation,
   release UID/hash, catalog UID, use-case UID, source ID/declaration and
   binding target. Stop on mismatch; show **“Inspection context changed.
   No binding is shown.”** No source UUID is derived from its name.
4. Successful **Inspect binding** enables a separate **History** action
   for `binding-history`. A historical binding event offers **Inspect binding
   at checkpoint**. Read the corresponding assignment, exact offered catalog,
   and selected source binding at that paired generation/checkpoint, checking
   reference/pin agreement. Do not rewrite the current assignment or binding.
5. A history execution-pin reference offers **Inspect binding reference**
   only for the already offered use-case/catalog/version/source handles.
   The same fresh historical chain must validate it before the UI can
   offer its dataset pair. Otherwise use the unavailable-reference explanation.
6. **Current inspection** in this panel deliberately reruns the current
   binding chain. It does not activate or bind anything.

Null/unbound/unavailable targets stay distinct. No binding candidate,
source discovery, Bind, Assign, Approve or Execute control exists.

### 5. Offered record reference → revision → record view

1. Only a tagged `HistoryEvent.prior_target`/`new_target` of `kind=record`
   offers **Inspect record history**. Show whether it is the prior or new
   target and its record UID, record revision and nullable stored segment
   reference. No record inventory, UID entry/search, payload mining, endpoint
   navigation or input-link navigation is allowed.
2. That explicit action reads `record-history` for the offered UID. Only the
   registered synthetic I1 six-record group is supported.
3. Choose an offered **Record revision / checkpoint**. Show its effective
   ranges; do not choose a range start, checkpoint, segment or instant for
   the user. Choose **Timeline** or **Exact dataset** explicitly.
4. Enter **Effective instant (UTC)**, complete with `Z` and 0–7 fractional
   digits, within a supplied half-open range `[from, to)`. No default value,
   local-time conversion, date picker rounding or source-date substitution.
   Retain the exact precision; do not trim/repair invalid input.
5. Timeline **Inspect record** sends exactly the offered history generation,
   chosen `change_seq` checkpoint and entered instant.
6. Exact dataset additionally requires an independently explicitly inspected,
   admitted execution-pin reference supplying the exact dataset UID/hash in
   the same generation/source/release context. Choose that offered pair;
   never preselect it. The chosen revision checkpoint is the explicit
   checkpoint selection; I5 need not offer arbitrary checkpoint entry.
7. Enable **Inspect record** only for a complete, validated selector.
   Validate returned UID, revision/segment when constrained by the offered
   reference, release and selected-dataset identity. A mismatch fails closed;
   do not repair it with a different revision or segment. An effective range
   is not a map to stored segment numbers.

Exact dataset unavailable copy: **“No independently inspected matching dataset
reference is available. Timeline inspection still requires an explicit
checkpoint and effective instant.”** Do not fabricate dataset/snapshot
context from the record history or timeline view. Neither mode is execution.

### 6. Paging, cancellation and recovery

- Each paged resource has **Read first page** and, only while a valid
  continuation exists, **Next page**. Accessible names include the resource
  (for example, “Next catalog history page”). No previous-page cache,
  infinite scroll, automatic advance, aggregate totals or semver “latest.”
- First page explicitly uses limit 50 and current or the selected historical
  selector. Next page sends cursor only to the same operation/resource and
  replaces, never appends to, the visible page. Retain its exact issuing
  context/checkpoint/coverage; do not move a cursor into a new context.
- Cursors are internal client state only, never text, URL/history, DOM
  attributes, logs, traces or downloadable output. Context/input/session/
  generation changes, cancellation and errors clear affected continuations.
  An invalidated page needs a separate explicit **Read first page** action;
  no automatic restart or retry. Ancestor paging clears descendant choices;
  if a context change invalidated that ancestor's cursor, read its first
  page explicitly before continuing. Never transfer an old cursor.
- **Cancel pending request** is always available during an action, including
  serial initialization/binding. It cancels the captured ticket and replaces
  context before returning control, clears the affected result, descendants,
  cursors and pending selector input, and stops further serial reads.
  Show **“Request cancelled. No previous result is shown.”** No restart.
- **Reinitialize offline lab** cancels/invalidate-clears the session, choices,
  pages, references, selectors, provenance and expansions, then deliberately
  starts the four initialization reads against the same fixed scenario.
  It does not change scenario or identity. Disable this button while an
  action is pending; Cancel remains enabled.
- After generation conflict or 401, leave only the warning, safe failure
  and explicit reinitialization control; selectors are empty/unavailable.
  Other failures permit only fresh reads of still-offered exact selections
  or reinitialization, not replacement selection, fallback or a Retry loop.

## Screens

All screens are inline states of one workspace, not new routes or dialogs.
The permanent warning and session status precede every panel, including
empty/loading/error states. No in-app legacy link or mode/scenario switch is
provided; changing entry/scenario requires a new document load.

### S0. Entry notice, initialization and offline shell

```text
QUARTERMASTER / SEMANTIC WORKSPACE
Offline I5 inspection                         [Offline fixture lab]
+------------------------------------------------------------------+
| Offline synthetic fixture — not authenticated / no live connection |
| Read-only synthetic inspection. No sign-in, execution or writes.    |
+------------------------------------------------------------------+
Offline session: Initializing: supported schema… [Cancel pending request]
[Reinitialize offline lab]
[Initialization details ▸]
  Format / fixture contract / separate resource stamps (when admitted)
--------------------------------------------------------------------
[Catalog inspection]                       [Use-case inspection]
```

Unsupported entry notices use this same plain page typography and a fixed
notice, with no fixture/client/data panels mounted. No echoed query value.

| State | Visible content and controls |
| --- | --- |
| Loading | “Initializing offline lab: capabilities…” / “supported schema…” / “admitted catalogs…” / “admitted use cases…”. `aria-busy` on initialization region; Cancel enabled, selectors unavailable. |
| Success | “Offline lab ready.” Both browsing lanes enabled, all placeholders retained. Initialization details disclose exact contract/mode as **fixture declarations**, supported formats, schema identity and individual stamps. |
| Empty | Initialization succeeds even if both admitted pages are empty. “No admitted catalogs in this fixture page.” / “No admitted use cases in this fixture page.” No seed/create/sign-in instruction. |
| Error | Stop chain, show safe state from the failure table below; no partially initialized inspection controls. Explicit reinitialization only. |
| Cancelled | No partly initialized handles remain usable; “Initialization cancelled.” Reinitialize is enabled. |

Bindings: Capabilities `contract`, `mode`, `catalog_schema_versions`,
`registered_tools` (must be empty), `stamp`; SchemaView `schema_version`,
`schema_hash`, `format_uid`, `stamp`, bounded `schema`; both admitted Pages'
`stamp`, `history_completeness`, `gaps`. Schema detail is an optional bounded
text disclosure, not a schema editor. A correlation ID is per read attempt,
not a session ID, actor or approval.

### S1. Explicit browsing and catalog inspection

```text
+ Catalog inspection -----------------------------------------------+
| Catalog [Choose a catalog v]   [Read first page] [Next page]        |
| Version [Choose a version v]   [Read first page] [Next page]        |
| Catalog/version page coverage and stamps                          |
| [Current inspection] [History]    Inspection mode: Current         |
| Selected name / description / exact version                       |
| At inspected checkpoint: published | Current state: retired        |
| Aggregate revision: … | Content revision: Unknown                  |
| [Provenance ▸] [Catalog document ▸]                                |
| Source [Choose a source v]                                        |
+------------------------------------------------------------------+
```

Before choices: **“Choose an admitted catalog, then an exact offered version.”**
Catalog selection loads versions only. Version selection loads current catalog.
Use controlled native selects with explicit empty options:
**Choose a catalog**, **Choose a version**, **Choose a source**.
Each offered catalog option shows `name — catalog_id`; versions show
`catalog_version — state`. No selected option generated from a missing target.

Catalog view bindings:

| Presentation | Fields |
| --- | --- |
| Name, description, exact semantic version, sources | Guarded, schema-supported fields in `CatalogView.catalog`: `name`, `description`, `catalog_id`, `catalog_version`, `sources`; source option label uses its supplied name when present plus `id`. |
| Separate counters | `revision` = aggregate/workflow revision; `content_revision` = content revision, null shown as **Unknown**, not zero. Never label either as semantic version. |
| State labels | `state` = **At inspected checkpoint**; `current_state` = **Current state**. Both appear even when equal. `inspection_only` is reported separately from this lab's always read-only behavior. |
| Provenance | `catalog_uid`, `version_uid`, `document_hash`, nullable `release` (`release_uid`, `release_hash`, `hash_domain`), `stamp`, `history_completeness`, `gaps`. Header correlation only: CatalogView has no body `correlation_id`. |
| Document | Bounded inert JSON expansion for admitted catalog definitions, source declarations and governance metadata. Label **“Declarations, not approval or permission.”** No graph/editor or derived instance counts. |

Loading hides the old affected view immediately. Empty version page:
**“No admitted versions in this fixture page. No version was selected.”**
No selected definition/source defaults. Errors clear sources, binding/record
descendants and old provenance. Retired/current-state differences remain
visible; a published/approved-looking declaration is not a green “authorized”
indicator.

### S2. Use case, assignment and source binding

```text
+ Use-case inspection ----------------------------------------------+
| Use case [Choose a use case v] [Read first page] [Next page]         |
| [Current inspection] [History]    Inspection mode: Current          |
| Assignment revision: …   At checkpoint: …   Current state: …       |
| Target: exact catalog/version/release, or Unassigned                |
| [Inspect catalog reference] [Provenance ▸]                          |
|                                                                  |
| Source binding (uses explicit source in Catalog inspection)        |
| Selected source: … / No source selected                            |
| [Inspect binding] [Current inspection] [History]                   |
| Binding revision: …  At checkpoint: …  Current state: …             |
| Exact dataset/snapshot/source declarations [Provenance ▸]           |
| Inspection metadata only — no execution permission.                |
+------------------------------------------------------------------+
```

Assignment bindings: `use_case_id`, `use_case_uid`,
`assignment_revision`, `state`, `current_state`, `target: CatalogPin|null`,
`stamp`, `inspection_only`, `history_completeness`, `correlation_id`.
Render CatalogPin fields separately: `store_generation`, `use_case_uid`,
`use_case_id`, `assignment_revision`, `catalog_uid`, `catalog_id`,
`catalog_version`, `release_uid`, `release_hash`, `hash_domain`.

Binding bindings: `use_case_uid`, `source_uid`, `source_id`,
`binding_uid|null`, `binding_revision`, `state`, `current_state`,
`target: ExecutionPin|null`, `stamp`, `history_completeness`,
`inspection_only`, `correlation_id`. Do not invent `gaps` on either view.
If completeness is noncomplete without supplied gap detail, say **“Coverage:
{value}. No gap detail supplied by this view.”**

ExecutionPin provenance separates `catalog_pin` from `bound_dataset`:
binding UID/revision; `source.source_uid`, `source_id`,
`snapshot.column`, `snapshot.value` (**Declared source snapshot date**);
`dataset_version`, `calculation_version`; `dataset_uid`,
`dataset_manifest_hash`; `snapshot_uid`, `snapshot_manifest_hash`;
`record_contracts` (`contract_uid`, `contract_version`, `schema_hash`);
`calculation_code_hash`. Do not label snapshot date as effective instant,
or an ExecutionPin as an execution token.

States: no use case → **“Choose an admitted use case.”** No source →
**“Choose a source from the inspected catalog.”** Unbound →
**“Unbound. No dataset target is declared.”** Unavailable →
**“Binding unavailable for inspection.”** Loading names the active serial
step; mismatch/error hides binding and dataset choices rather than retaining
the preceding successful target. Assignment and binding revisions never
substitute for each other.

### S3. Shared history and historical-reference panel

```text
+ Catalog / Assignment / Binding history ----------------------------+
| History inspection — inspection only                              |
| Generation … | Recorded checkpoint … | Coverage: baseline-only      |
| Gaps: legacy-events-not-exposed; revisions Unknown–Unknown          |
| Event: action … | Revision … | Content revision: Unknown            |
| Recorded time … | Recorded checkpoint … | Origin: mock-import       |
| Actor: Unknown / not supplied | Availability: available              |
| Prior target: inert reference [explicit inspect action if lawful]   |
| New target: inert reference   [explicit inspect action if lawful]    |
| [Inspect … at checkpoint]                                         |
| [Read first page] [Next page] [Current inspection]                  |
+------------------------------------------------------------------+
```

Use an ordered list of bounded event articles, in supplied ascending order.
Bind each event to `change_ref`, `change_seq`, `recorded_at`, `action`,
`revision`, nullable `content_revision`, nullable `actor_ref`, `origin`,
`availability`, `history_completeness`, `prior_target`, `new_target`.
Tag both target kind and prior/new role. Null target is **“No target supplied”**,
not a fabricated removal event. Null actor is **“Unknown / not supplied”**,
never a synthesized person or authenticated identity.

Each page shows its own `stamp`, `inspection_only`,
`history_completeness`, `gaps`; event coverage does not replace page coverage.
Every gap shows the supplied `code`, `from_revision`, `to_revision`, with
nullable bounds **Unknown**. Do not infer missing sequence counts, explain
hidden gaps, conflate deferred legacy-event exposure with deletion, or call
mock-import history authenticated original events.

| State | Copy/behavior |
| --- | --- |
| Loading | “Loading {resource} history…” Old affected history is removed; Cancel available. |
| Empty complete | “No admitted history events in this page. Coverage: complete for this admitted query.” Never “Nothing ever happened.” |
| Empty incomplete | “No admitted events in this page. Coverage: {value}.” Keep supplied gaps prominent. |
| Partial/baseline-only | Show items and coverage/gaps together; not a success notice implying full history. |
| Unavailable event | Show only supplied metadata, unavailable badge; no payload action pretending availability. |
| Historical view success | Mode explicitly says Historical inspection, selected checkpoint and separate current status. Return-to-current is always deliberate. |
| Paging failure | Clear affected history/references/records and continuation, show distinct failure; no restart. |

### S4. Offered record history and complete selector

```text
+ Record inspection — synthetic I1 group only -----------------------+
| Offered reference: UID … / revision … / segment …                  |
| Record history: coverage, gaps, generation, recorded checkpoint     |
| Revision / checkpoint [Choose a revision / checkpoint v]           |
| Recorded time … | Origin … | Content hash: … / Unknown              |
| Effective ranges [from, to) (to=null: Open-ended)                    |
| Inspection mode: ( ) Timeline  ( ) Exact dataset                    |
| Dataset [Choose an inspected dataset reference v]                  |
| Effective instant (UTC) [                                      ]   |
| Example format: YYYY-MM-DDTHH:mm:ss[.fraction]Z; no value selected   |
| [Inspect record] [Read first page] [Next page]                      |
| Record kind … | historical availability … | stored segment …       |
| [Payload ▸] [Provenance ▸]                                         |
+------------------------------------------------------------------+
```

Radio group starts with neither mode selected. Dataset select is disabled in
timeline mode and its selection is cleared on mode change. Mode changes,
revision changes, dataset changes and effective-instant edits synchronously
hide the prior record result and clear affected continuation/reference state.
Empty/invalid UTC/range errors use **“Enter a complete UTC instant with Z.”**
or **“Enter an instant within a supplied effective range.”** Associate errors
with the field; do not request transport reads on invalid input.

RecordRevisionSummary fields: `record_uid`, `record_revision`, `change_seq`,
`recorded_at`, `effective_ranges[].from/to`, nullable `content_hash`, `origin`,
`history_completeness`. These are summaries, not payloads. Empty ranges mean
**“No effective range is offered for this revision.”** Disable Inspect record.
Large range lists use the same local display-window bounds as other data.

RecordView bindings:

| Group | Fields and required distinction |
| --- | --- |
| Identity | `record_uid`, `record_kind`, `record_revision`, `source_uid`, nullable `definition_uid`/`evidence_kind` according to variant. Ordered `key` triples show property ID, exact type and value; boolean is not integer. |
| Recorded / effective | `stamp.store_generation`, `stamp.recorded_checkpoint`; selected effective instant; `segment.effective_from/to`. Preserve UTC precision; half-open and open-ended intervals are labeled. |
| Stored segment | `segment.segment_no`, `operation`, `snapshot_uid`, `ingest_uid`, nullable `calculation_uid`. No renumbering or source-date inference. |
| Availability | `historical_availability`, `release_state_at_checkpoint`, `current_release_state`; separate state at checkpoint and current state. |
| Release / contract | `release.release_uid`, `release_hash`, `hash_domain`, `contract_hash`; do not equate document/release/contract hashes. |
| Dataset | Timeline requires `selected_dataset=null`: **“Timeline inspection — no exact dataset selected.”** Otherwise show every supplied DatasetInspectionSelection field: dataset UID/hash, snapshot UID/hash, source UID, snapshot date, dataset/calculation versions, `dataset_state_at_checkpoint`, `current_dataset_state`. |
| Lineage | `segment.endpoints[].direction/entity_record_uid`; `input_links[].record_uid/record_revision/segment_no/role`, inert text only. No follow buttons/links. |
| Coverage / payload | `inspection_only`, `history_completeness`, `gaps`, `correlation_id`; bounded `segment.payload` only after full admission. |

Available/upsert displays admitted payload. Tombstoned/tombstone displays
**“Tombstoned at the inspected checkpoint. No payload is supplied.”**
Do not substitute earlier bytes. Redacted/unavailable content is a lawful
410 state, never a successful blank RecordView. A typed 410 may show its
admitted stub and gaps, without keys, payload, invented hashes or actor data.
Quantity 2/3 is merely inspected fixture data, not an executed I4 answer,
no-match proof or dependency result.

### Shared failure, control and data-presentation states

The following are fixed local headings; validated service `code`, fixed
`message`, correlation/request IDs and bounded field issues may appear in a
**Failure details** disclosure. No raw exception/parser/transport text.
Errors are not metadata approval or live service observations.

| Outcome | Heading and recovery |
| --- | --- |
| 401 authentication/reauthentication required | **Authentication unavailable in this offline lab.** Clear initialized session; Reinitialize only. No sign-in, actor or credential prompt. |
| 403 denial | **Inspection denied.** Clear affected view/descendants/cursors and remove affected offered choices until explicit fresh admission. |
| 404 / operation unavailable, including lawful 405 exception | **Resource unavailable or not disclosed.** No existence inference or replacement target. Remove affected choices pending fresh admission. |
| 409 store-generation-conflict / observed generation change | **Fixture generation changed. Reinitialize to inspect again.** Reset whole session; no old checkpoint reinterpretation. |
| 409 pin-conflict / binding-conflict | **Inspection context changed.** Clear dependent pins, binding/dataset/record state and cursors; fresh exact reads only. |
| 409 cursor-stale / expired continuation | **History or page continuation is stale.** Clear chain; separate explicit Read first page, never auto-restart. |
| Lawful 410 | **History or effective state unavailable.** Show supplied `detail.history_completeness`, gaps and nullable admitted stub exactly; not global absence or complete history. Retain distinct redacted/disposed/unavailable labels when supplied. |
| Request/selector/format validation (400/413/415/422) | **Request or format unavailable for this inspection.** No selector repair/downgrade. Use issue paths/codes as text, `issues_truncated` as “Additional issues were not supplied.” |
| 429 | **Fixture read budget exceeded.** No timer/countdown or automatic retry. |
| capacity-unavailable | **Fixture capacity unavailable.** Explicit fresh lawful read or reinitialization only. |
| audit-unavailable / authority-fenced | **Audit unavailable.** / **Authority unavailable.** No stale payload or claim that this lab audited/authorized access. |
| evidence-invalid / integrity-mismatch | **Inspection integrity check failed.** Hide affected content; no partly trusted result. |
| Other validated storage/delegation/internal failure | **Fixture read unavailable.** Show fixed validated code/message if expanded, not diagnostics. |
| Service deadline / local-deadline | **Inspection deadline exceeded.** Ticket terminates; no spinning forever or automatic retry. Local deadline has no invented HTTP status/correlation ID. |
| protocol-invalid / wrong legacy mode / malformed data | **Invalid fixture response. No inspection data is shown.** Discard untrusted affected handles/context; explicit fresh admission or reinitialization. |
| fixture-unavailable | **Offline fixture unavailable.** No network discovery, legacy fallback or another scenario. |
| cancelled | **Request cancelled. No previous result is shown.** Explicit fresh action required. |
| context-superseded / disposed | Silent stale completion; never overwrite a newer panel, clear its busy state or announce its old denial. Announce an actual user context change once, not each abandoned ticket. |
| Invalid/exhausted local client control | **Offline inspection control unavailable.** No raw programming fault or fabricated service status; no further calls from a closed client. |

All successful/empty states retain truthful coverage. Previews, capability
actions, lifecycle names, source authentication declarations, governance fields,
pins and historical admission are **not approval, sign-in or present permission**.
There are no live-auth, execution, write, recovery/admin or governance controls.

#### Bounded untrusted text

- Render every label, key, scalar, issue, origin, reference and declaration as
  escaped text, never HTML/Markdown or an executable link. No raw HTML,
  automatic URLs, tooltips containing hidden full payloads or instructions
  followed from metadata.
- Validate the entire §14 bounded response before exposing anything.
  Display at most one ≤100-item page per resource; UI first-page limit is 50.
- JSON expansion is local only: at most 100 visible members/elements per
  expanded container, 1000 visible scalar rows across the active expanded
  value, and 2000 Unicode code points per text fragment. Nested expansion
  must respect the same global visible-row budget; disable further expansion
  with **“Display window limit reached. Collapse another section to expand.”**
- Start JSON containers collapsed. Controls: **Expand {field}**,
  **Collapse {field}**, **Next members**, **Next text fragment**. Replace the
  local window rather than accumulate it. Label **“Display window — local
  clipping, not a history gap.”** Local display-window actions make no reads.
- Keep supplied coverage/gaps outside collapsed payloads. Do not imply that
  clipped or undisclosed content does not exist. Clear expansions/fragments
  on context change; retain fully validated bounded data only for active views.

### Closed thirteen-read screen/control matrix

These are §14 logical fixture intents, **not network requests**. No other
operation, raw path/query or body is accepted by UI controls.

| Intent | Trigger / screen | Exact selector / identity source | Consumed result |
| --- | --- | --- | --- |
| `capabilities` | Initial load / explicit reinitialization, S0 | None | Capabilities, exact declarations, supported formats, stamp |
| `catalog-schema` | Second initialization step, S0 | Offered supported `schema_version=1.0.0` | SchemaView |
| `catalogs` | Third initialization step; catalog page buttons, S1 | First: current, limit 50; continuation: cursor only | Page[CatalogCapability], IDs/names/actions |
| `use-cases` | Fourth initialization step; use-case page buttons, S2 | Same PageSelector rules | Page[UseCaseCapability], IDs/names/actions |
| `versions` | Explicit catalog selection / version page buttons, S1 | Offered `catalog_id`, PageSelector | Page[VersionSummary], exact version/revisions/states/release |
| `catalog` | Explicit version/current/checkpoint/reference action, S1/S3; explicit binding chain | Offered catalog/version; current or paired generation/checkpoint | CatalogView |
| `catalog-history` | Explicit catalog History/page buttons, S3 | Same offered catalog/version, PageSelector | Page[HistoryEvent] |
| `assignment` | Explicit use-case/current/checkpoint action, S2/S3; binding chain | Offered `use_case_id`, current or paired generation/checkpoint | AssignmentView |
| `assignment-history` | Explicit use-case History/page buttons, S3 | Same offered use case, PageSelector | Page[HistoryEvent] |
| `binding` | Explicit Inspect binding/current/checkpoint/reference chain, S2/S3 | Offered use case + source from exact admitted catalog; paired chain stamp | BindingView |
| `binding-history` | Explicit binding History/page buttons after valid source context, S3 | Same use case/source, PageSelector | Page[HistoryEvent] |
| `record-history` | Inspect record history / page buttons, S4 | Only offered admitted record TargetRef UID, PageSelector | Page[RecordRevisionSummary] |
| `record` | Explicit Inspect record, S4 | Offered UID; complete Timeline or Exact dataset RecordSelector | RecordView or lawful typed 410 |

### Client-owned lifecycle and controlled UI state

§14, not component-local counters, owns request ordering:

1. Construct client with the fixture's runtime. Obtain its `currentContext`
   explicitly and subscribe to non-replaying context notices. UI never
   supplies epochs or constructs handles/tickets.
2. For selection edits, fresh reads (including same-key fresh reads), Cancel
   and other context invalidations, synchronously hide affected data and
   clear descendants, provenance, references, pages/cursors and expansions
   in the initiating transition. Call `replaceContext` with the bounded full
   canonical context key before new reads. Continuation instead uses its
   existing still-current issuing context; invalidated cursors cannot resume.
3. Context keys include scenario/transport instance context, selected IDs,
   current/history/historical mode, generation/checkpoint, complete record/
   dataset/effective selector and relevant assignment/binding/release
   identities. Do not put permissions, raw URLs or cursor bytes in keys.
4. Store the expected ticket identity/scope, issued context handle and
   captured full selection key per view. Commit **and render** only when
   `client.isCurrent(handle)`, expected ticket and full active key agree.
   Notice handlers synchronously invalidate affected render keys, doing no
   reentrant read/context changes. Effect cleanup alone is insufficient.
5. At most one ticket is pending. Serial action successes may remain in their
   same valid context; a new request number alone does not erase prior
   initialization resources. Stop any serial chain on first failure or lost
   context before allocating another read.
6. Client allocates session/context/request epochs, settles each ticket once,
   enforces the shared-runtime 60,000 ms deadline and suppresses late resolve/
   reject even if abort is ignored. Cancel is idempotent and ticket-specific;
   UI Cancel additionally replaces context to discard continuations.
   An old `finally` must not clear a newer spinner/selection/error.
7. On 401/generation conflict explicitly call `resetSession`; no transport
   field implicitly resets it. Other failures invalidate the affected
   context with `replaceContext`. No polling/background refresh/retry.
8. Unmount: unsubscribe as appropriate, `client.dispose()` before
   `fixture.dispose()`; a test owning a manual runtime disposes it last.
   No new read on disposal; no callback attempts focus on a removed node.
   Runtime/trace/control references never go on browser globals or the DOM.

Disable read/expansion actions that conflict with pending work. Ancestor
selects may remain enabled so choosing another offered context can
synchronously supersede an in-flight read; no global disabled overlay or
modal busy trap. Disable descendant selectors until their prerequisites are
valid. Every disabled action has adjacent visible prerequisite text.
Selector edits are not authored data: no save/discard confirmation is added.

## Component inventory

Logical components may remain private functions within `I5Workspace.tsx`;
this table does not authorize additional implementation files or a framework.
All value props are readonly, fully decoded data; callbacks cannot accept raw
transport configuration. Reuse styling, not legacy fetch hooks or DTO aliases.

| Component | Props | Variants | Used on |
| --- | --- | --- | --- |
| OfflineShell | `sessionState`, `onReinitialize`, `pending`, `onCancel`, children | initializing / ready / unavailable / cancelled | S0–S4 |
| OfflineWarning | none; fixed copy | persistent warning | All I5 states |
| AdmissionSelect | `id`, `label`, `placeholder`, `options`, controlled `value`, `disabled`, `hint`, `onChange` | catalog / version / use case / source / revision / dataset | S1, S2, S4 |
| InspectionModeControls | controlled `mode`, `canCurrent`, `canHistory`, `pending`, callbacks | current / history / historical (historical is a label, not a fabricated selector) | S1–S3 |
| ReadState | `phase`, fixed `heading`, safe `details`, `onFreshRead?` | loading / empty / error / cancelled / available | All panels |
| PageControls | `resourceLabel`, `canFirst`, `canNext` boolean, `pending`, callbacks | first / continuation / exhausted / invalidated | Paged resources; no cursor prop exposed to markup |
| StampCoverage | `stamp`, `completeness`, supplied `gaps?`, `inspectionOnly` | complete / partial / baseline-only / unavailable | All result pages/views |
| ProvenanceDetails | `label`, admitted ordered label/value entries, controlled expansion | catalog / assignment / binding / event / record / initialization | S0–S4 |
| HistoryList | `events`, page coverage, lawful inspect callbacks | catalog / assignment / binding | S3 |
| TargetReference | `role`, decoded tagged `target`, `canInspect`, `unavailableReason`, callback | catalog-pin / execution-pin / record / null | S2–S4 |
| RecordSelectorForm | offered revision/dataset options, controlled mode/checkpoint/instant, errors, pending, callbacks | unchosen / timeline / exact dataset / unavailable | S4 |
| BoundedData | `value`, controlled expansion/window state, fixed budgets | collapsed / expanded / local window / budget reached | Schema/catalog/payload/provenance long lists |
| SafeFailureDetails | decoded service error or fixed local error | service / local / typed 410 | S0–S4 |

## Tokens

Follow existing `ontology/web/src/style.css`; introduce no new palette,
font, spacing scale or dependency. Any implementation styles must be scoped
under the I5 root (for example, `.i5-workspace`) and leave legacy rules intact.

| Purpose | Existing value / use |
| --- | --- |
| Typography | Segoe UI, system-ui, sans-serif; line-height 1.5. H1 30px, section headings 18px; existing 13px panel and 12px metadata/code sizes. Labels and warnings remain readable at browser zoom. |
| Main text / secondary | `#203748` / `#526a7c` on white or `#f1f5f8` |
| Page / panels / borders | `#f1f5f8` / white / `#d5dfe6`; control border `#acbac6` |
| Primary / hover | `#164f70` / `#0c3e5b` with white text |
| Warning | `#fff5dd` background, `#e8cf8e` border, `#654d1b` text |
| Error | `#fff0ef` background, `#e6b6b0` border, `#872e25` text |
| Focus | Existing 3px outline / 3px offset. Within I5 use existing dark primary `#164f70` where the existing cyan cannot provide 3:1 against the adjacent surface; no new color token. |
| Spacing / radius | Existing 8/10/12/14/16/18/20/22/30/36px values; 6px controls and 8px panels. No layout storage. |
| Status styling | Text-first neutral inspection/coverage labels; never green permission/approval cues. Retired/withdrawn/tombstoned/redacted/unavailable written out, not color-only. |

At >1150px, browsing/inspection lanes use two equal flexible columns; each
panel is `min-width: 0`. Keep shared history/record panels beneath their
parent lane in reading order. At ≤1150px stack catalog, use case, history,
record panels in DOM order. At ≤700px use existing 18px outer padding,
full-width selects and wrapped action rows; labels precede inputs.

Support 320 CSS px width and 400% zoom without page-level horizontal scroll.
Long names, UUIDs, hashes, issue paths and untrusted strings wrap anywhere;
native select option text may abbreviate visually but the full selected
value is available in wrapping adjacent text. No hover-only disclosure.
Use definition lists/cards, not mandatory wide tables. JSON text wraps;
avoid fixed-height nested scrolling and sticky content that obscures focus.
No graph, drag interaction, persisted layout, new dashboard or modal viewer.

## Accessibility checklist

- [ ] WCAG 2.2 AA: semantic `main`, one H1, ordered H2/H3 hierarchy, labeled
  sections/fieldsets, native buttons/selects/inputs; no clickable text spans.
- [ ] Keyboard DOM order: shell Reinitialize/Cancel as available →
  initialization disclosures → catalog selector/page controls → version
  selector/page controls → catalog mode/content/source → use-case controls/
  assignment → binding → history actions → record selector/results.
  Responsive visual order matches DOM order. No positive tabindex.
- [ ] Current/History are semantic buttons with controlled `aria-pressed`
  and `aria-controls`, not incomplete ARIA tabs. Radio modes use a labeled
  fieldset; history is an ordered list, provenance a definition list.
- [ ] Every select/input has a persistent visible label, empty placeholder,
  visible prerequisite/error text and `aria-describedby`; invalid UTC fields
  set `aria-invalid`. Required selector fields are identified in text.
- [ ] Async regions use `aria-busy`; one persistent polite
  `role=status`/`aria-live=polite` region announces initialization steps,
  completion, cancellation and page replacement concisely. A new actionable
  failure is announced once via `role=alert`; no duplicate alert/status
  reading of the whole data panel and no late stale announcements.
- [ ] Starting a read keeps focus on its stable triggering control when it
  remains usable; if it becomes disabled, focus Cancel pending request.
  Do not auto-focus arriving payloads or steal focus from ongoing selection.
- [ ] If Cancel disappears while focused, return to its surviving invoking
  control; if unavailable/removed, focus the affected section heading with
  programmatic `tabindex=-1`. On initialization cancellation/failure or
  session reset, use the stable session heading/Reinitialize control.
- [ ] Changing context clears descendant focused elements only after moving
  focus to the initiating ancestor. Fresh page replacement recovers removed
  focus to the stable page control/section heading. Async success/late
  completion does not unexpectedly relocate focus. Unmount disposes without
  focus traps or focus attempts into removed content.
- [ ] Expand/collapse controls expose `aria-expanded`/`aria-controls`;
  collapse/next-window restores focus to its stable disclosure/window button
  if a child disappears. No modal, Escape interception or trapped Tab cycle.
- [ ] Pointer targets meet ≥24×24 CSS px; retain existing ≥40px standard
  controls. Focus remains visible and unobscured. All operations work with
  keyboard alone; no drag, hover-only tooltips or timing-dependent gestures.
- [ ] Text contrast ≥4.5:1 (large text ≥3:1); focus and meaningful nontext
  controls ≥3:1. Test inherited borders/focus on actual I5 surfaces; supplement
  low-contrast borders locally using existing dark palette values, without
  changing legacy styling. Do not convey state by opacity/color alone.
- [ ] Reflow/zoom, long unbroken text, forced colors and reduced motion are
  supported. No essential animation; no automatic countdown refresh.
- [ ] Safe text is accessible text: hostile markup stays literal, no raw HTML,
  Markdown, executable links or fabricated “verified” accessible names.

## Acceptance criteria and bounded implementation handoff

These are requirements for independently authored future tests, not tests run
or a request for the user to execute commands.

1. **Entry isolation:** `/` and empty workspace preserve legacy client,
   mock-actor headers/default selections, authoring/unfinished-addition locks,
   dirty cancel/unload/conflict behavior and existing flows. Duplicate/unknown
   workspace or I5 scenario values mount no substitute. Only explicit initial
   offline entry uses fixtures; no in-app mode switch, identity control,
   credentials, bearer tokens or new navigation unmounts legacy editors.
2. **Initialization/selection:** Assert the exact serial four-call order and
   stop-on-first-failure/cancel. No target choice follows initialization,
   singleton pages, paging or null targets. Every thirteen-read matrix row
   is reachable only through its listed explicit action and offered handles;
   no source discovery, record search, manufactured dataset context or write.
3. **Inspection truth:** Current/history/historical transitions make fresh
   appropriate reads. Event/reference inspections remain separate from
   current assignment/binding. Null actor/content revision, independent
   counters/clocks, true origins, declaration warnings, retired/withdrawn
   states, coverage/gaps and typed 410 stubs remain truthful. Timeline has
   no dataset context. Exact dataset needs the independently inspected pin
   and explicit checkpoint/instant; endpoint/input links never offer records.
4. **Strict admission:** Pure checks cover all consumed DTOs and §14 limits,
   exact markers/mode, wrong legacy envelopes, required nulls, unknown/missing
   fields, duplicate escape-equivalent JSON keys, numbers/depth/bytes,
   headers/correlation, pin/selector/resource mismatch, safe fixed errors
   and malformed 410. No partly trusted value reaches a screen.
5. **Paging/reset:** Assert limit 50 first pages, cursor-only continuation,
   one visible page, no foreign stamp/coverage/order merge, no cursor in DOM/
   URL/logs/traces and no automatic restart. Input/context/cancel/session/
   generation/error changes clear affected continuations/references/expansion.
   Hidden/denied choices require fresh admission, not replacement selection.
6. **Client lifecycle:** Pure direct-module tests own deterministic runtime
   injection per §14.6; fixture/client share the same runtime object. Assert
   client-only monotonically allocated epochs, unforgeable handles, exact-once
   terminal settlement, ticket-specific cancel, stale handle no transport,
   already-aborted signal, late resolve/reject consumption, unsubscribe/
   dispose idempotence and disposal order. Same-key fresh reads invalidate;
   old completion/finally cannot change a newer view/busy state.
7. **Timing:** Use `createI5TestRuntime`, `hold/release`, `nextTurn/advance`
   and bounded safe traces only through module imports. Assert queued
   next-turn response ordering, abort before late release, deadline priority
   at 60,000 ms and cursor expiry at its declared ≤300,000 ms boundary,
   including final clock checks. No real-time sleeps, browser-global hooks,
   arbitrary URL/DOM delays, wall-clock dependence or separate clocks.
8. **Fixed browser scenarios:** Cover `baseline`, `empty`, `gaps`, `denied`,
   `cursor-stale`, `generation-change`, `cancel-late`, `denied-late`,
   `malformed`. Browser Cancel/context change must immediately hide stale
   content; late success/403 must never restore or erase a newer panel.
   Cover keyboard Cancel/focus recovery and explicit reinitialization.
   Additional adversarial statuses/rotation/disposal races use direct-module
   negative collaborators, not new public scenario/configuration features.
9. **Accessible/safe presentation:** Keyboard-only selectors/modes/disclosures,
   focus/live-region behavior, 320px reflow/zoom, long text and hostile payload
   strings satisfy the checklist. Bounded expansions/windows remain navigable,
   with no raw HTML, unbounded DOM dump, clickable lineage or trap.
10. **Existing harness and regressions:** Unit Tester owns the planned
    `ontology/web/tests/i5-client.spec.ts` (pure imported checks) and
    `i5-workspace.spec.ts` (browser checks), independently deriving expectations
    from §§12/14/Python models, not implementation fixtures alone. Use the
    existing Playwright loopback **8772**, temporary legacy fixture server,
    `reuseExistingServer=false`, one-worker configuration and existing
    build/toolchain. No new dependency/config/server/launcher/backend adapter.
    Browser observations on explicit I5 pages permit only same-origin
    documents/assets: zero logical `/ontology/v1`, legacy data, external,
    fetch/XHR/WebSocket/EventSource/beacon or mutation requests. Legacy suites
    remain independently run regressions, not live security/SQL evidence.

Frontend implementation remains confined to the five planned files:
`i5Client.ts`, `i5Fixtures.ts`, `I5Workspace.tsx`, `main.tsx`, `style.css`
under `ontology/web/src/`. No changes to `api.ts`, `App.tsx`, existing
authoring/assignment/diagram/question/planning/tool modules, hosted vanilla-JS
workspace, API mounts, manifests, dependencies or persistence. If a necessary
interaction cannot fit the closed reads or these files, return the concrete
gap for scope review rather than inventing endpoints or features.

**HANDOFF:** Ready for independent **Architect + Frontend Dev review** of this
UI specification, especially reference reachability, context/cursor lifecycle
and accessible focus recovery. Designer has authored only `docs/ui-spec.md`;
no self-review/approval, implementation, tests, commands, installs, commits or
pushes are claimed. Frontend build and the two independently owned Unit Tester
specs follow only after both UI reviews approve. Offline acceptance does not
authorize live authentication/API activation, execution, writes, new domains,
I6 expansion or closure of human/live qualification gates.
