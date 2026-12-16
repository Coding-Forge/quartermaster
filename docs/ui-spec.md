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

---

# Authenticated synthetic cloud pilot UI specification

**2026-12-15 — CP-02; Designer-authored; pending Architect + Frontend Dev review.**

This appended specification applies only to the separate cloud pilot in
`ontology/web/`. The I5 specification above is retained history and continues
to govern I5; its entry rules, thirteen reads, cursors and file restrictions
do not apply to this pilot. Existing local and unrelated flows remain unchanged.

Authority: the user-supplied **APPROVED** cloud-pilot checkpoint in
`docs/plan.md`, ADRs 0009–0011, and **only §18** of `docs/api-contract.md`.
Their historical pending/proposed headers are not changed here. This document
does not claim new approvals, deployment, actual authentication or cloud results.
§18 is the field/status/revision authority; no new API fields are requested
by this specification. Any implementation gap returns to Architect, not a
local-mode workaround.

The deliverable is a functional, minimally adapted existing catalog UI:
real Government Entra sign-in; browse/copy/edit/save; schema/reference
Validate; independent-person Review/Publish; exact release Assign; Retire;
Unassign; current/revision/history inspection. It is not a read-only
substitution, governed authority, anti-rollback system or operational-data UI.

## Flows

### CP-F1. Entry, sign-in and session boundary

1. The dedicated pilot entry/build serves `/` from `web/dist-pilot/`; the
   MSAL bridge is `/auth/redirect`. No query flag, browser setting or error
   can switch transport/mode. Default local entry/build/serve and I5 stay intact.
2. Always show **“Synthetic cloud pilot — not qualified governed authority.”**
   Supporting text: **“Synthetic catalog definitions and workflow only.
   No business-record queries, planning or agent execution.”**
3. Read public `GET /ontology-pilot/v1/web-config`. Validate the §18 success
   envelope/markers before using its nonsecret Government MSAL settings.
   Missing/invalid/unavailable config blocks sign-in and data panels; never
   offer connection, tenant, scope, role, grant or mock-actor inputs.
4. **Sign in with Government Entra** invokes bundled MSAL authorization-code/
   PKCE using exactly `authority`, `client_id`, `tenant_id`, `api_scope`,
   `redirect_uri`. Cache tokens in memory only. Do not construct a local
   authenticated identity from an MSAL account alone.
5. After obtaining an API token, load serially: protected `capabilities` →
   `catalog-schema` → `catalogs` → `use-cases`. Stop on error/session change.
   Require schema version 1.0.0, unchanged schema and §18 markers. Capabilities
   determine affordances; actual authentication/admission/SQL enforcement is
   server-owned. A liveness response is never proof of readiness.
6. Ready starts with **Choose a catalog**, **Choose a version**, and no use
   case selected, even for singleton lists. No latest/default/browsed-version
   assignment fallback. Sign-in success alone does not choose a catalog.
7. Account status is fixed **“Government Entra session”**, not an API-provided
   name/OID; §18 supplies no profile DTO. Provide **Sign out**, not an in-app
   actor/person switcher. A second reviewer must actually sign in separately.
8. Voluntary sign-out while dirty confirms **“Discard unsaved changes and
   sign out?”** Cancel keeps the form. Confirm invalidates/clears all client
   data and token references before MSAL sign-out. No draft/token browser
   persistence. A failed logout leaves the local UI cleared, with safe
   **“Sign-out could not complete. This workspace has been cleared.”**
9. Expiry/401, externally changed MSAL account, admission change or denial
   clears catalog/schema/capabilities/assignment/history/forms and pending
   results immediately; security invalidation takes precedence over dirty
   preservation and is not cancellable. Say **“Session or access changed.
   Workspace data and unsaved changes were cleared.”** Reauthentication
   requires a new initialization; no replay of the failed action.

Use a client session/context generation and captured resource/revision for
each async action. Invalidate before clearing; aborted or late completions
cannot restore data, success notices, focus or busy state for an old context.
There is no polling or automatic mutation retry, including after token refresh.
Acquire a token before submission. If interaction is needed before submission,
obtain sign-in explicitly, then require a fresh selection/read and new human
submission rather than retaining a queued write.

### CP-F2. Browse and inspect

- Catalog options are the existing scoped `catalogs.data` IDs/names; roles
  join by `capabilities.data.catalogs[].catalog_id`, not a global role array.
  Configured unused destination IDs come from capabilities, not the browse list.
- Catalog selection clears version, definition, page continuations, release
  and history views before requesting its versions. Version selection reads
  the exact head; no automatic first/singleton/latest selection. Show a
  placeholder until the user chooses.
- Inspect the existing definition list, read-only Diagram, Details/properties,
  source references and workflow/history panels. Definition selection is
  presentation only. The diagram shows the last saved record, not staged edits.
  Temporary dragging, pan/zoom and Expand/Collapse map remain; no persisted
  layout or connection creation/reconnection/deletion.
- Version and history pages use limit 50; **Next versions/history page**
  uses exactly `next_after` as `after_version` or `after_revision`. First page
  omits the continuation. Replace the visible page, do not aggregate/count.
  Display **“Pages are not a snapshot. Refresh to read from the beginning.”**
  Binary version order is not semver recency. An empty history page can have
  Next; say **“No visible events on this page.”**, not “No history exists.”
- History **Inspect revision r** reads the exact immutable revision into a
  clearly labelled historical panel. It never replaces the mutation baseline,
  enables historical actions, resolves a pin or silently returns to current.
  **Return to current** clears that panel and performs a fresh exact head read.
  Copy is launched only from current-head inspection, including an explicitly
  inspected retired head; no copying an old revision through a nonexistent API.

### CP-F3. Copy, edit, save and stale revisions

1. **New draft version** opens the current authoring-style inline panel with
   fixed source catalog/version/revision and same destination catalog ID.
   **New ontology** instead offers only different configured destination IDs
   with editor role, excluding IDs already in the existing catalog list.
   This is an absence hint, not an atomic nonexistence guarantee.
2. Both copy modes require an explicit unused version plus catalog name,
   description and change summary, using existing field defaults/patterns.
   Copy is a metadata-only submission, not a full-document create/upsert.
   Do not offer definition edits/additions in either copy form: §18 `CopyDraft`
   cannot carry them. After copy returns revision 1, use **Edit draft**.
   Preserve source definitions, mappings, sources and owner/policy references.
   Cleared approval/release fields are server-owned. Retired-source copy
   explicitly says **“Creates a new draft; does not reactivate this release.”**
3. **Edit draft** is available to editors in draft/validated/reviewed states.
   Clone the exact current catalog in memory; make mutable-stage governance
   draft with null reviewed/published fields as §18 requires. Retain the
   fetched revision as immutable `expected_revision` until save or discard.
4. Reuse existing descriptive/property forms and append-only additions:
   catalog name/description/change summary; definition name/description/grain;
   property name/description/data type/unit/nullability/null semantics, with
   key nullability protected. Existing IDs, keys, bindings, relationship
   endpoints/cardinality, source settings and owner/policy handles are read-only.
   No raw JSON editor, deletion, remapping or new-source/provisioning form.
5. New entity/property/relationship forms use the existing `DefinitionCreation`
   rules: explicit mappings against existing sources, nonnullable complete
   composite keys, same-source endpoints and every endpoint key column.
   **Add to draft** stages only in memory. An unfinished addition locks Save
   until staged or cancelled and participates in the dirty/unload guards.
6. Schema enums, field limits, identifier/version patterns and cardinalities
   come from `catalog-schema.data.schema` using the existing form logic, not
   another editable frontend validation truth. Apply §18 transport bounds
   additionally. Server schema/reference/preservation checks are authoritative.
   Validation does not verify physical columns/types, units or business meaning.
7. **Save draft** PUTs the full catalog and the captured exact revision.
   Confirmed success consumes the returned `VersionRecord`, closes the form,
   refreshes affected list/history reads, and announces the returned revision
   and **“Validation and review cleared.”** Never expect 204 or assume a
   lifecycle action left the revision unchanged.
8. Save 409: keep all edits, staged/unfinished additions and old baseline;
   lock Save. Show **“Stored version changed. Your edits are preserved.
   Nothing was overwritten or retried.”** Offer **Keep editing** (local only)
   and **Discard edits and reload**. The latter requires explicit confirmation
   before clearing and GETting the exact head. Cancel confirmation preserves
   everything. No merge, refreshed expected revision, rebase or retry.
9. Copy 409 preserves copy inputs. `destination-exists` permits a deliberate
   different destination/version and new submission; `revision-conflict`
   locks submission until confirmed discard/reload of the source. Never
   increment the requested version or substitute another source automatically.
10. Ordinary definitely-unapplied save failures retain input; 422 maps safe
    issue paths/codes to fields plus an error summary. Unknown paths remain
    summary entries; never echo rejected submitted values. The user may
    correct and explicitly submit again; no retry button or background retry.

### CP-F4. Validate → independent Review → Publish → Retire

Use current `VersionRecord.state`, per-catalog roles and the returned revision
after **every** successful action. No historical snapshot can supply an
expected revision. Show all workflow controls with visible prerequisite text.

| Action | Known client prerequisites | Request/result and explanation |
| --- | --- | --- |
| Validate | editor; draft; clean current record | POST `/validate`, `{expected_revision}` → VersionRecord. Records exact schema/document validation; not source qualification. |
| Review | reviewer; validated; clean current record | POST `/review`, same body → VersionRecord. Must be a genuinely different person from every editor of this version. |
| Publish | publisher; reviewed; clean current record | Confirm exact catalog/version/revision and immutable-release effect, then POST `/publish`, same body → VersionRecord. Every editor is excluded. |
| Retire | publisher; published; clean current record | Confirm **“Blocks new active resolution; retains release bytes, assignments and history.”** POST `/retire`, same body → VersionRecord. Does not unassign. |

Review and publisher may be the same non-editor human. Do not call application
person separation administrative independence/authority qualification.
Validated/reviewed state is the envelope state; draft governance fields are
still null. Display reviewer from `review`, not null draft governance.

**Architect attention — existing contract visibility limit:** capabilities
contains roles, but no current-person handle, cumulative-editor list or
per-action eligibility. Therefore disable actions accurately for known
role/state/pending/dirty prerequisites, and label Review/Publish
**“Server also checks that you have never edited this version.”** Do not
invent `can_review`, infer eligibility from paged history/null review fields,
request identity/grant input, or present the button as a guarantee of
eligibility. Person-separation denial uses the generic §18 403 handling;
the browser cannot truthfully identify its precise cause. If reviewers require
pre-disabling all otherwise-ineligible people, Architect must resolve that
contract gap before implementation; it is not an implicit new API requirement.

Lifecycle 409 is definitely unapplied: clear the actionable old head/release,
keep the safe failure message, and offer **Reload current version**. A fresh
read replaces the view, never reruns the transition or silently reapplies
validation/review. No fresh document/revision is taken from a conflict body.
403 clears admitted data per CP-F1, rather than silently downgrading to a
read-only workspace.

### CP-F5. Exact assignment, active check and unassignment

1. **Use-case assignments** opens the existing-style inline assignment panel,
   with explicit Use case placeholder. Options come from `use-cases.data`;
   capabilities supply matching scope, never browser-created admission.
2. Read the chosen use case's `assignment` and its separate history. Display
   revision even when target is null (initial 0 or retained positive revision).
   Null means **“Unassigned. No fallback target.”**
3. **Assign ontology / Change assignment** opens the target form. Proposed
   catalogs require publisher role; a current target additionally requires
   publisher on that catalog. Choose catalog, then an exact published version
   from its paged version summaries; both begin blank, independent of the
   main browsed catalog/version and any current pin.
4. Read that exact head before confirmation; require published state and
   nonnull `release`. Present all five `ReleasePin` fields without fabrication.
   A changed selection clears the old pin. Confirm the use case, expected
   assignment revision and exact target; PUT `{expected_revision,target}`.
   Target is the complete returned release pin, not catalog ID/version alone.
5. Success consumes returned `Assignment`, clears target input and any old
   active-check result, refreshes assignment history and announces its returned
   assignment revision. It does not change catalog revision or live routing.
6. **Check pinned release** explicitly GETs `/resolve`. Only that success
   displays **“Active at this check”**, `assignment_revision` and exact target;
   **“No continued-use guarantee or data query.”** Do not substitute catalog
   JSON or call legacy `/published`. Clear the result on any input/context
   change, new action, failure or reload. Retired/unassigned 409 says why active
   resolution is unavailable and leaves no previous success or fallback.
7. **Unassign ontology** requires a nonnull current target and publisher on it,
   even when retired. Confirm **“New resolutions fail until an explicit
   published release is assigned. No replacement is selected.”** POST
   `/unassign` with exact assignment revision. Success consumes returned
   Assignment and retains the new unassigned revision.
8. Assignment save 409 preserves the proposed selection, locks submission,
   clears obsolete active/pin-as-current displays and offers confirmed
   **Discard selection and reload assignment**. It never sends against a
   refreshed revision. Unassign 409 has no form to preserve: offer explicit
   Reload assignment, with no replay. Denial clears protected data.
9. Assignment history displays `previous_target` and `target` only as returned.
   No fabricated unassigned revision-0 event and no assignment snapshot route.
   A filtered page is not proof of complete history. Historical pin text is
   not an active release or an automatic catalog navigation/fallback.

### CP-F6. Locks, dirty guards and uncertain writes

- Maintain one shared mutation/read-action pending lock across catalog,
  authoring and assignment panels. Disable conflicting selectors, refresh,
  lifecycle actions, save, panel navigation and double submission while
  pending. Normal reads can be cancelled by sign-out/session invalidation;
  no UI Cancel write promises rollback. Sign out remains reachable; while
  a write is pending confirm that its outcome may be unknown, then clear the
  session immediately if confirmed. Do not abort-and-report “not saved.”
- An open authoring/assignment form locks outer context/navigation/actions,
  even before edits, matching existing patterns. Cancel returns focus to its
  launcher. Dirty cancellation/discard/sign-out asks confirmation; unfinished
  additions and target selections count. Browser unload uses the standard
  unsaved/pending guard; do not promise custom browser prompt text.
- All mutations use exact captured catalog/assignment/source revisions. Do
  not use latest/default, ETags, idempotency keys, local revision arithmetic
  as response data, or automatically acquire a fresh token and resubmit.
- A mutation transport failure, lost response, invalid success response,
  abort/deadline after submission, `outcome:"unknown"` or
  `outcome-unknown` is **not** a definite failed save. Show
  **“Outcome unknown. This change may have committed. Do not submit it again.
  Read the current record and history, then reconcile before continuing.”**
  Preserve local edits only within the still-valid admitted session and label
  them unconfirmed, never “unsaved” as proof of rollback.
- Lock all mutations in that session. Offer explicit **Read current record
  and history** for the captured exact resource (copy: exact destination plus
  source; assignment: selected use case), with safe request ID if received.
  Reads do not mutate or retry. A missing request ID/event is not rollback
  proof; failed/absent reads do not unlock. After both reads succeed show
  returned head/events beside the unconfirmed form and the fixed warning.
  **Discard local input and continue from these reads** requires confirmation
  that the human has reconciled; it clears forms/old baselines and uses only
  newly read heads. It does not assert whether the old request committed.
  If still unresolved, stop and contact the operator with the safe request ID.
  No new recovery/status endpoint, automatic replay or durable retry queue.
- On fresh sign-in/reload all mutation baselines require fresh admitted reads;
  no draft or unresolved write is restored from storage. Users are warned
  before leaving that unresolved writes must be reconciled in head/history
  before creating a new change. Session invalidation still clears everything.

## Screens

These are states/panels of the existing single catalog layout, not new routes,
tabs, dashboards or a redesign. Wireframes are descriptive documentation only.
All protected paths below are relative to `/ontology-pilot/v1`, and field
bindings refer to the decoded §18 `Success.data`, never local API DTO aliases.

### CP-S0. Session gate and persistent shell

```text
QUARTERMASTER / SEMANTIC WORKSPACE
Ontology catalog                         [Synthetic cloud pilot]
Synthetic cloud pilot — not qualified governed authority.
Synthetic catalog definitions/workflow only. No execution.
----------------------------------------------------------------
Government Entra session: [Signed out / Signing in / Ready]
[Sign in with Government Entra] OR [Sign out]
[safe status / fixed failure / request ID when available]
----------------------------------------------------------------
When admitted: [Catalog v] [Version v] [Refresh]
              [Use-case assignments]
```

| State | Content/interactions | Data binding |
| --- | --- | --- |
| Loading | “Loading sign-in configuration…”; then “Signing in…” / named initialization step; no catalog data mounted | `/web-config`, then CP-F1 reads |
| Empty/signed out | Sign-in button only after valid config; no preserved content | MSAL session state, not demo identity |
| Config missing | “Cloud pilot is unavailable: sign-in configuration could not be loaded. Contact the operator.” No setup form/local fallback; explicit Reload configuration only | Safe config failure or fixed client validation error |
| Denied | “Access denied. This workspace was cleared. Contact the operator if access is expected.” Sign out remains; no alternative read-only session | 403 codes in §18.6, no speculative role/target explanation |
| Expired | “Sign-in expired. Workspace cleared. Sign in again.” No write replay | 401 safe codes / MSAL session invalidation |
| Backend error | “Unable to initialize the cloud pilot.” Safe code/request ID; explicit Reload workspace performs fresh initialization, not last write | Valid Failure only; malformed responses use fixed local text |
| Success | Ready shell and blank explicit selectors | `capabilities.catalogs[].roles`, `.use_case_ids`, `.features`; schema and scoped lists |

Authentication cancellation returns signed out with a polite **“Sign-in was
not completed.”** Raw MSAL/Entra messages/claims are never rendered.

### CP-S1. Catalog, map/properties, workflow and history

```text
[Catalog v] [Version v] [Refresh]     [Use-case assignments]
Name / description           Version / revision / workflow state
[New ontology] [New draft version] [Edit draft]
visible permission/prerequisite explanation
+----------------+---------------------------+---------------------+
| Entity types   | Relationship map [Expand] | Definition details  |
| Relationships  | read-only saved diagram   | Properties/mappings |
+----------------+---------------------------+---------------------+
| Release workflow                    | Catalog history           |
| [Validate] [Review] [Publish]        | event / revision / actor  |
| [Retire] + visible prerequisites    | UTC / Inspect revision    |
| reviewer / validation / release     | [First page] [Next page]  |
+------------------------------------+---------------------------+
Source references (inert metadata)
[Historical revision r — inspection only] [Return to current]
```

| State | Presentation | Data binding |
| --- | --- | --- |
| Loading | Clear affected old record; “Loading exact catalog version…”; region busy, actions disabled | `GET /catalogs/{id}/versions/{v}` |
| Empty | “Choose a catalog/version”; or “No existing catalogs/versions available. An admitted source is required to copy; contact the operator if none exists.” No fixture/seed command/button | catalogs list or versions `items=[]`; capabilities may still contain unused IDs |
| Error | No stale affected record, diagram, pin or actionable history; safe error and explicit fresh-read control; auth failures use CP-S0 | §18 Failure/client fixed failure |
| Success | Name, description, counts, saved map/details/sources; exact state/revision; scoped workflow | `catalog.*`, `.entity_types`, `.relationship_types`, `.sources`; `revision`, `state`, `document_sha256` |
| Validated/reviewed | Show validation document/schema hashes; reviewer handle/time only when returned | `validation.{document_sha256,schema_sha256}`, `review.{reviewer_ref,reviewed_at,document_sha256}` |
| Published/retired | Read-only original; Copy remains possible with editor destination rights. Retired envelope state takes precedence over frozen published governance text | `state`, `release.{catalog_id,catalog_version,release_id,published_revision,release_sha256}` |
| Historical | Separate “Historical revision r — inspection only”; same read-only definition presentation, no mutation controls/baseline adoption | `/revisions/{r}` returns VersionRecord; event revision is explicit selector |
| History loading/empty/error | Clear previous page; show resource-specific state without claiming the current head failed if only history failed | `/history` → `items[]`, `next_after`; initial history is a separate read after head |

History rows show `action`, `revision`, `actor_ref`, `occurred_at`,
`request_id`, nullable `document_sha256`, and returned targets as appropriate.
Use approved synthetic handles, not actor OIDs/emails. Source
`connection_ref` is inert read-only metadata, never a connection input/link.
There is no need to add a release download feature for this minimal pilot.
If existing presentation needs exact release-byte inspection, Architect must
confirm scope; the §18 release route is not an enveloped current resolver.

### CP-S2. Copy/edit form and conflict/reconciliation

```text
Create draft / Create separate ontology / Edit draft [Unsaved changes]
Source or editing: catalog / version / captured revision (read-only)
[Destination ID v, only New ontology] [Unused version, only copy]
[Name] [Description] [Change summary]
Edit only: [Definition v] [Existing descriptive/property fields]
           [New entity] [New relationship] [New property]
           [addition fields] [Add to draft] [Cancel addition]
[field errors / safe issues summary / preserved-edit conflict]
[Create draft OR Save draft] [Cancel]
On stale edit: [Keep editing] [Discard edits and reload]
On unknown:   [Read current record and history] (writes locked)
```

| State | Behavior/binding |
| --- | --- |
| Loading | Schema initialized before form; if unavailable no editable form/Save. “Preparing draft…” contains no old source form |
| Empty | Copy requires explicit destination version (and ID for new ontology); edit has cloned fields; no absent-source creation path |
| Error | Fields retained for definite non-auth failures, issues linked to fields; 409 and uncertainty follow CP-F3/F6, not ordinary error retry |
| Pending | “Creating draft…” / “Saving draft…”; disable fields/additions/navigation/double submit; keep status and Sign out reachable |
| Success | Returned revision/state announced, form closed; use returned exact catalog/version selection as the result of the user's action |

**Exact operation bindings:** both copy forms POST
`/catalogs/{destination}/versions` with
`{source_catalog_id,source_version,expected_source_revision,catalog_version,
name,description,change_summary}` → **201 VersionRecord**.
Do not use the local copy `expected_revision` field or local catalog-create
route. Edit PUTs `/catalogs/{id}/versions/{v}` with
`{expected_revision,catalog}` → **200 VersionRecord**.
`Field`/`Choice` and additions consume `catalog-schema.data.schema` (not the
outer `{schema,schema_sha256}` object as the schema). Keep `schema_sha256`
available as validation context, not user-editable metadata.

### CP-S3. Assignment and history panel

```text
Use-case assignments                                [Close assignments]
[Use case v] [Reload assignment]
Assignment revision n: Unassigned OR exact five-field release pin
Target state: Published / Retired (retained pin; unavailable for active use)
[Assign / Change assignment] [Unassign] [Check pinned release]
Editing: [Proposed catalog v] [Exact published version v]
         exact release identity + expected assignment revision
         [Save assignment] [Cancel assignment editing]
Assignment history: previous target -> target / actor / revision / UTC
[First history page] [Next history page]
[Active at this check / safe failure; no previous active result]
```

| State | Behavior / data binding |
| --- | --- |
| Loading | Clear old assignment/history/resolve result; resource-specific busy status | `/assignment` → Assignment; `/history` → Page[Event] |
| Empty | “Choose a use case”; no admitted IDs: “No use cases admitted”; null target shows unassigned and exact revision; no published page candidates means “No active published versions on this page” with Next retained if present | use-case list; `target=null`, `revision`; version `items`, `next_after` |
| Error | No previous actionable pin/result; safe error/request ID; denied clears session data; form conflict retains proposed inputs only | Failure; no local `/published`, question/tool/planning request |
| Success | Exact current pin, separate assignment revision and `target_state`; history labels distinct from current; confirmation/new active-check are explicit | Assignment `{use_case_id,revision,target,target_state}`; Event `previous_target/target` |
| Save/unassign success | Announce returned assignment revision; no replacement selection; clear old resolve result | PUT `/assignment` / POST `/unassign` both **200 Assignment** |
| Resolve success/failure | Show exact returned check, not browsed version; retired/unassigned 409 never triggers fallback | GET `/resolve` → `{assignment_revision,target}` or `target-retired` / `assignment-unassigned` |

### Shared failure rendering and data boundaries

- Verify same-origin transport and §18 mode `synthetic-cloud-pilot`, contract
  `ontology-cloud-pilot-v1`, common marker headers and matching server request
  ID before consuming any envelope. Respect §18 payload/page/depth bounds.
  Wrong local/I3 envelopes, malformed/oversize responses or mismatched
  resource identities fail closed; no partly decoded catalog is shown.
- Render only safe fixed messages, fixed codes, issue paths/codes and safe
  request ID. Catalog strings/history remain literal text, never HTML,
  executable Markdown or arbitrary external links. Do not log bodies,
  bearer tokens, claims, SQL, connections, raw exceptions or identity arrays.
- 400/413/415: safe request-format/size explanation; keep admitted form input
  when definite not-applied, no bypass. 404: selected admitted object absent,
  no substitute. 422: correct linked fields. 429: “Pilot capacity reached.
  No change was queued.” No countdown/backoff/retry queue. 502/503/504/500:
  backend unavailable/invalid/deadline/internal fixed message; read results
  cleared, mutation behavior determined by `outcome`, not status alone.
- For any mutation with ambiguous delivery or unverifiable outcome, use the
  unknown-write lock even if no valid Failure can be decoded. A valid
  `outcome:"not-applied"` permits later deliberate corrected submission,
  subject to conflict/dirty guards; never silently retries.
- Context changes clear affected selections, continuations, diagram layout,
  details, historical inspection and resolve results before new requests.
  Session/account/admission changes clear **all** protected state, including
  schema and local edits, not just the visible panel.
- UI permissions explain per-catalog roles and workflow state in adjacent
  text, not hover-only titles. For assignment, explain missing publisher
  on the current/proposed target; no target data is disclosed on denied reads.
  Features absent from capabilities do not become mock alternatives; unexpected
  pilot feature declarations are a configuration/protocol failure. No silent
  read-only reduction of the required lifecycle.

## Component inventory

Logical components may be private functions; this inventory does not require
one file per component. Proposed props are UI boundaries, **not wire fields**.
All operations are typed pilot callbacks; shared pure views must not import
the local `request`, `useApi`, `ApiError`, actor selector or fixture clients.

| Component | Props | Variants | Used on |
| --- | --- | --- | --- |
| PilotShell / SessionGate | `sessionPhase`, `pending`, safe `failure`, `onSignIn`, `onSignOut`, children | config-loading / signed-out / initializing / ready / expired / denied / unavailable | CP-S0–3 |
| PilotWarning | fixed pilot copy | persistent | Every pilot state |
| CatalogSelectors | admitted catalogs, version page, controlled selections, lock/reasons, select/refresh/page callbacks | unchosen / loading / available / empty | CP-S1 |
| CatalogSummary / Details | readonly exact VersionRecord, selected definition, inspection label | current / historical / published / retired | CP-S1 |
| Diagram (reuse) | `catalog`, `select` | inline / expanded native dialog; definitions always read-only | CP-S1 |
| Authoring presentation (extract from Authoring) | `mode`, record/baseline, schema, destination options, draft/addition state, issues, lock, copy/save/discard callbacks | copy-version / copy-ontology / edit / conflict / unconfirmed | CP-S2 |
| Field / Choice (reuse FormFields) | existing labelled values/options, limits/patterns, required/disabled; associated error IDs as needed | text / multiline / select | CP-S2–3 |
| DefinitionCreation (pure reuse) | existing `mode,catalog,schema,definition,onAdd,onCancel,onDirty` | entity / relationship / property; append-only | CP-S2 |
| WorkflowControls | current record, per-catalog roles, lock, prerequisite reasons, transition callback | known-disabled / available-for-server-check / pending | CP-S1 |
| PilotAssignments (presentation extraction only) | admitted use cases/catalog roles, current Assignment, candidate pages/head, input/dirty state, typed operations | unchosen / unassigned / assigned / retired-target / editing / conflict | CP-S3 |
| HistoryPanel / PageControls | bounded Event page, label, loading/failure, `onFirst/onNext`, catalog revision inspect callback when applicable | catalog / assignment; empty-with-next / exhausted | CP-S1, CP-S3 |
| ActionFeedback / Reconciliation | fixed safe message/code/request ID/issues, outcome, lock, read/reconcile callbacks | success / validation / conflict / unknown / backend-error | All |
| Discard/action confirmation | fixed action/resource summary, confirm/cancel | dirty discard / publish / retire / assign / unassign / pending sign-out | CP-S0–3; existing native confirmation pattern |

## Tokens

Reuse `ontology/web/src/style.css`; any pilot-only adjustments are scoped to
the pilot root so local/I5 presentation/behavior does not change.

| Token | Existing value / requirement |
| --- | --- |
| Font / rhythm | Segoe UI, system-ui, sans-serif; line-height 1.5 |
| Type sizes | H1 30px, summary title 23px, H2 18px, H3 14px; body/form 16px; supporting panel text 13px, metadata/code 12px; badge/brand 11px |
| Text / secondary | `#203748` / `#526a7c` on white or page `#f1f5f8` |
| Page / panel / divider | `#f1f5f8` / `#ffffff` / `#d5dfe6`; dividers decorative, not sole input boundary |
| Primary / hover | `#164f70` / `#0c3e5b`, white text |
| Warning | `#fff5dd` background / `#654d1b` text / `#e8cf8e` decorative border |
| Error | `#fff0ef` / `#872e25` / `#e6b6b0` decorative border |
| Success | Existing `#edf8f2` background, `#203748` text; message/revision, never color alone |
| State chips | Existing draft/validated/reviewed/published/retired palette, explicit state text; published is workflow, not authority qualification |
| Focus / control boundary | Pilot uses existing dark primary `#164f70` for 3px focus + 3px offset and meaningful control borders where inherited cyan/light borders fail 3:1 |
| Spacing / radius | Existing 8/10/12/14/16/18/20/22/30/36px; controls 6px, panels 8px; standard minimum control height 40px |

Keep the existing desktop list/map/details arrangement (190px / flexible /
325px), workflow/history two-column grid and inline forms. At ≤1150px stack
list, map, details and lower panels in reading order. At ≤700px use 18px page
padding, full-width labelled controls and wrapped action rows. At 320 CSS px
and 400% zoom prevent page-level horizontal scroll; shrink flexible graph
container, wrap hashes/IDs/issues, allow details/history natural height.
No new palette, font, dependency, animation, dashboard or persistent layout.

## Accessibility checklist

- [ ] WCAG 2.2 AA: one main/H1, ordered headings, labelled regions/fieldsets,
  native buttons/selects/inputs; persistent visible labels and required text.
- [ ] Keyboard/focus order follows DOM/visual order: Sign in/out → catalog →
  version/page controls → Refresh → assignments launcher → authoring launchers/
  opened form → definition list → map controls → details → workflow → history
  → sources. Open assignment panel follows its launcher and locks the other
  workspace actions. No positive tabindex or drag-only operation.
- [ ] Move focus to the opened form/panel heading (`tabindex=-1`); restore to
  launcher on close/save. Focus first invalid field or linked error summary
  after failed submission. Conflict/unknown alerts leave form focus stable;
  discard returns focus to the current panel heading.
- [ ] Disabled actions have adjacent visible prerequisite text associated
  with their action group; never rely only on disabled opacity/title.
  Do not hide required lifecycle actions to disguise unavailable permissions.
- [ ] Error summaries link to field IDs; invalid fields use `aria-invalid`
  and `aria-describedby`. Unmapped issue paths remain safe summary text.
  Sensitive errors use fixed messages, not inaccessible/raw exception dumps.
- [ ] One polite `role=status` announces read/save/transition completion and
  exact returned revision; actionable errors announced once with `role=alert`.
  Regions expose `aria-busy`. No stale-session announcements or duplicate
  alert/status reading of an entire document.
- [ ] Selection/context clears recover removed focus to initiating control;
  sign-out/expiry/denial moves focus to the session heading/sign-in affordance
  after immediately clearing data. Async completion never focuses old content.
- [ ] Diagram has equivalent keyboard-accessible definition list and details.
  Expand map uses the existing labelled native dialog: focus inside on open,
  modal Tab containment, Escape/Collapse closes, return focus to Expand.
  Temporary node dragging is optional; no editing requires it.
- [ ] Native confirmation supports keyboard Cancel/Confirm and focus return.
  No custom modal framework required. Browser unload warning is supplemental,
  not the only dirty guard. Sign-in supports password managers, paste and
  Government Entra authentication without new cognitive challenges.
- [ ] Text contrast ≥4.5:1 (large ≥3:1), meaningful controls/focus ≥3:1; focus
  visible/unobscured; ≥24×24px targets (keep ≥40px standard controls).
  Check enabled, disabled explanation, error and warning surfaces separately.
- [ ] 320px reflow, 200% text/400% zoom, forced colors and reduced motion;
  no timed auto-refresh, hover-only information or essential animation.
  Long text/hash/pin values remain fully accessible without tooltip dependence.

## Delivery order and component/path handoff

Requirements for independent acceptance authors/reviewers, **not commands to
run or cloud approval**:

1. **First cloud acceptance is the draft slice:** actual admitted Government
   sign-in → browse exact source → copy revision-1 draft → edit/save → reload
   returned saved revision → a bounded competing save makes the old revision
   stale → 409 retains local edits and requires confirmed discard/reload.
   The deployed runtime must use the real authenticated pilot API and SQL,
   not local actors or fake cloud transport. No result is claimed here.
2. **Then the mandatory full lifecycle:** actual editor save/Validate →
   actual different admitted human Review/Publish → explicit exact release
   Assign → history/revision inspection → Retire → active Check fails closed
   with retained pin → Unassign retains incremented assignment revision.
   Reviewer/publisher may be one non-editor identity. Two mock personas,
   role labels or account aliases of one person do not satisfy acceptance.
3. Independent acceptance also covers per-action revision advancement,
   save-reset validation/review, current/proposed catalog permissions, repeated
   state conflicts, stale lifecycle/assignment, absent published candidates,
   backend/config/denied/expired states, lost-write response with no replay,
   sign-out/account/context late responses, unfinished additions and keyboard/
   status/error behavior. Live acceptance needs the plan's separate named
   resource, identity, migration/grant and bounded-write approvals.
4. Draft-slice delivery is labelled as that checkpoint, not completion of the
   full pilot. Disabled permissions are explained, not replaced by a silently
   read-only app or fixtures. Local/I5/hosted unrelated flows remain unchanged.

**Existing component sources:** `ontology/web/src/App.tsx` (layout, Details,
workflow/history presentation only); `Authoring.tsx` (extract pure forms;
do not reuse its actor/hooks/local create requests); `DefinitionCreation.tsx`;
`FormFields.tsx`; `Diagram.tsx`; `UseCaseAssignments.tsx` (extract only assignment
presentation/dirty guards, never its execution/planning imports).
`ontology/web/src/api.ts` remains the local transport, not the pilot adapter.

**Proposed Frontend destinations** (not files authored or claimed to exist):
`ontology/web/src/pilot/main.tsx` (dedicated mount),
`ontology/web/src/pilot/PilotWorkspace.tsx` (session shell/panels),
`ontology/web/src/pilot/auth.ts` (memory-only MSAL),
`ontology/web/src/pilot/api.ts` (strict §18 transport/DTOs/typed operations).
Frontend owns minimal shared-presentation extraction in the existing files
above and isolated pilot HTML/bridge/build configuration under `ontology/web/`,
with output `ontology/web/dist-pilot/`. Names can be consolidated by Frontend
without changing these boundaries. No new framework or replacement UI tree.
Do not import `OfflineQuestion`, `ToolWalkthrough`, `MockPlanning`,
`DependencyAnswer`, `I5Workspace`, `i5Client` or `i5Fixtures` into the pilot.
Do not edit `foundry/service/web/src/` or broaden `ontology/api/app.py`.
Backend's separate integration boundary is `ontology/api/cloud_pilot/`;
no UI-authored backend/API requirement or change is introduced.

**HANDOFF:** Authored only the appended cloud-pilot section in
`docs/ui-spec.md` in worktree
`ontology/.local/ontology-cloud-pilot-0cff1c05` (supplied branch
`feat/ontology-cloud-pilot-0cff1c05`); prior I5 history preserved.
Ready for independent **Architect + Frontend Dev review**, including the
explicit cumulative-editor affordance limitation and §18 transport/form
extraction. No self-review, code, tests/builds, cloud operations, installs,
commits, screenshots, layout mock files or other documentation edits performed.
