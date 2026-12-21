# Ontology SQL API contract and workspace impacts (S4)

**Date:** 2026-12-13
**Status:** S4 proposal independently APPROVED by Backend, Frontend and
Planner, per supplied final dispositions in `docs/plan.md`. Bounded I3
additions in §12 are Architect-authored and await independent review.
Those design dispositions do not establish authenticated route implementation,
deployment or author self-approval.

**Authority foundation (AF2):** The user accepted §17 and ADR 0006 by merging
PR #76 and authorized the separate default-off provider implementation.
Implementation/test review remains independent of that design approval.
No provisioning, live qualification or service activation is authorized.
Earlier sections retain their own dispositions.

## 1. Authority and compatibility boundary

This is the task-specific S4 REST/envelope and UX specification for the
[corrected SQL design](architecture/fabric-sql-ontology-design.md), especially
§§3.3–3.6, 4–7, 9 and 10.4. [ADR 0001](adr/0001-fabric-sql-ontology-persistence.md)
settles Fabric SQL persistence for management **and** managed business records;
ADRs 0002–0005 record the proposed implementation decisions. This document
neither approves permissions/records policies nor authorizes implementation,
DDL, sign-in, credentials, data movement, deployment or any live access.
Operator-confirmed SQL availability is not reopened.

Only this contract file is edited in this assignment. The local prototype, hosted application,
architecture documents, ADRs and independently authored S6 matrix are unchanged.
No environment-specific full server/generated database identifiers belong here.
Future profile selection is operator-owned and protected, not a request option.

### 1.1 Inspected current contracts versus future behavior

Sources: `ontology/api/app.py`, `ontology/publication.py`,
`ontology/contracts/catalog.schema.json`, `validate.py`, `local_tools.py`,
`ontology/README.md`; `ontology/web/src/api.ts`, `App.tsx`, `Authoring.tsx`,
`UseCaseAssignments.tsx`, `OfflineQuestion.tsx`, `ToolWalkthrough.tsx` and
`MockPlanning.tsx`.

| Area | Implemented local prototype | Proposed future contract |
|---|---|---|
| Mount/identity | Unprefixed loopback API; explicit test opt-in; `X-Demo-Actor`; bearer tokens rejected; response `X-Ontology-Mode: local-test-identities`. | Separate `/ontology/v1` authenticated service contract; Government bearer assertion; mock header rejected. Never deploy/tunnel the prototype. |
| Hosted service | Separate `foundry/service/hosted.py`, vanilla JS UI and delegated Gold/Explore reads. | Unchanged; this is not a replacement `/ask`, `/questions` or Explore contract. |
| Store | Local SQLite lifecycle/assignments and server-owned evidence fixtures; optional SQL reader unwired. | Default-off future SQL repository/profile, revisioned business records and governed exact dataset bindings. No implicit store migration. |
| Catalog | JSON Schema 1.0.0 plus reference validation; HTTP Pydantic envelopes only. | Same authority; retain exact schema/validator/hash formats for historical data. No `evidence_types` field added silently. |
| Catalog revision | Save/copy increments or starts revision; lifecycle actions do not increment it. | Every save/copy/lifecycle mutation appends and increments the version's aggregate workflow revision. |
| Lifecycle response | POST action returns 204; `api.ts` handles undefined response. | 200 structured mutation result with new revision/stamp/receipt identity. No compatibility alias returning 204. |
| Draft/copy request | DraftCreate has only `catalog`; edit/copy has expected revision. | All mutations, including create/copy, require generation, operation UUID and reason; save also carries exact expected revision. |
| Pins | Independent assignment revision; absent=0; exact catalog/version; unassign retains revision. | Preserve this, add exact immutable release UID/hash and independently revisioned source→Dataset/SourceSnapshot binding. |
| Reads/history | Detached current document and ordered local events; no full draft/business as-of history or paging. | Explicit inspection selectors, completeness/gaps, current admission and bounded immutable-checkpoint paging. |
| Tools/planning | Curated fixture-only discovery/context/execution; reviewed single-object dependency plan. Default-off deterministic mock; optional SDK library unwired. | Full future execution envelopes specified below, only for separately registered/qualified operations. No live model/MCP/general graph/SQL endpoint or automatic replacement of fixtures. |
| Errors | `{"detail": str or list}`; no durable SQL receipts or future error taxonomy. | Fixed safe error codes, bounded field issues, correlation UUID and explicit uncertain outcome. |
| UI selection | Some browsing controls select the first/single admitted catalog/use case/version. Execution source is explicitly selected in the walkthrough. | Browsing selection never assigns/binds/executes. No replacement execution target, dataset, source or temporal selector is auto-selected. |

Keep the current frontend request client for the prototype. A future adapter
must deliberately select the new contract, not strip mock headers and silently
reuse it. Neither client downgrades authentication, removes the prefix on error,
accepts the other mode header, or falls back to local fixtures/SQLite.
Existing local tests remain regressions for existing behavior, not SQL proof.

## 2. Boundary, identity and transport

The future UI/API use one configured HTTPS origin. No wildcard CORS; reject
nonapproved Origin/Host, query tokens, asserted identity headers and unsupported
media types. Bearer headers only; no cookie-auth or service-identity SQL fallback.
Trusted proxy configuration is server-controlled; untrusted forwarded headers
do not establish identity/origin. `X-Demo-Actor` is invalid on future routes.

Validate Government issuer/tenant, audience, signature, lifetime, approved
client (`azp`), delegated scope and tenant-local oid before admission or Fabric
access. **Every hosted Fabric read**, including metadata/history/receipt/binding
resolution, requires the user's certificate-backed OBO. Cached catalogs/pins
cannot bypass current admission. Future governed SQL writes use the proposed
delegated routine boundary, subject to independent qualification. No MI/SP SQL
read/write fallback is introduced here. Managed identity may retrieve an
approved protected certificate, not impersonate a SQL reader.

Profiles resolve exact operator-allowlisted Government host/database,
authority/audience, version-pinned certificate handle and source/object registry.
Safe generic suffix `*.high-database.fabric.microsoft.us` is not a wildcard
grant. Require encryption and certificate/hostname validation
(`Encrypt=yes;TrustServerCertificate=no`). Existing Warehouse settings are
not silently broadened. No endpoint, certificate, grants, actor or program
allowlist may be supplied in requests, catalog content or model arguments.

Each configured API mount has one explicit tenant/workspace context. Logical
catalog/use-case IDs resolve in that context; a source path ID resolves through
that use case's admitted release and protected source registry. UUIDs in pins
prevent confusing equal source names in different workspaces. A route cannot
select another workspace by a name, Host header or connection parameter.
Wider workspace routing requires separate scope.

Responses, including errors, carry:

* `Cache-Control: no-store`; no shared metadata/result cache.
* `X-Correlation-ID: <server-generated canonical UUID>` for that HTTP attempt.
* `X-Ontology-Contract: ontology-v1-proposed` during an explicitly enabled
  future synthetic qualification implementation; this is a version marker,
  not evidence of qualification. A deployed version marker must be selected
  explicitly later, not inferred from this proposal.

Do not reflect arbitrary incoming correlation strings. An operation's body
`request_id` is the durable mutation/deduplication UUID, distinct from the
per-attempt correlation ID; repeated receipt reads have new correlation IDs.
Authorization headers, tokens, certificates, connection strings, raw questions/
rows/SQL, exception text and free-form reasons stay out of general diagnostics.
Restricted authoritative audit holds only approved actor/change provenance.
Required audit/fence unavailability produces no data/success.

All server-provided prose is untrusted display text: catalog names/descriptions,
capability labels, source descriptions, field issues, error messages, history
labels, limitations and any future planner text. Render with text nodes/escaped
text, never HTML/Markdown execution, interpolation into SQL, links/actions or
instructions. A fixed safe error catalog does not relax this rendering rule.
Opaque tokens/cursors are transport data, not display prose or navigable URLs.

### 2.1 Bounded authenticated initialization, not an identity/grant API

The future UI replaces the legacy `/identity` actor selector with a validated
session and these admitted capability/read surfaces. No endpoint returns role
assignments, oid, tenant grants, program allowlists, certificate/profile handles
or connection settings. Server decisions remain authoritative on every call;
capability hints are not permissions, sign-in or authorization tokens.

```text
CatalogAction = "read"|"create-version"|"copy-from"|"copy-to"|
                "edit-draft"|"validate"|"review"|"publish"|"retire"|"history"
UseCaseAction = "read"|"assign"|"unassign"|"bind"|"unbind"|"history"
Capabilities = {
  contract: "ontology-v1-proposed",
  mode: "authenticated-synthetic-proposal",
  stamp: Stamp, correlation_id: UUID,
  catalog_schema_versions: list[string, min=1, max=8],
  registered_tools: list[
    "discover_sources"|"get_semantic_context"|
    "prepare_dependency_plan"|"execute_query_plan", max=4]
}
CatalogCapability = {catalog_id: Id, name: Text,
                     actions: list[CatalogAction, min=1, max=10]}
UseCaseCapability = {use_case_id: Id, name: Text,
                     actions: list[UseCaseAction, min=1, max=6]}
```

Arrays contain unique values; actions are server-filtered possibilities, not
proof that a version is in the correct lifecycle state or has no editor conflict.
`registered_tools=[]` is valid and means no tools are enabled. Schema versions
are explicitly configured supported formats, never a request-selected runtime.

| Method/path under `/ontology/v1` | Request | Success |
|---|---|---|
| `GET /capabilities` | No body/query. | 200 Capabilities after authentication/current admission and generation/fence checks; no automatic sign-in or profile probing. |
| `GET /catalogs` | Page selector §8. | 200 Page[CatalogCapability], only currently admitted catalog handles. No full workspace inventory/hidden counts. |
| `GET /use-cases` | Page selector §8. | 200 Page[UseCaseCapability], only currently admitted use-case handles. No implicit assignment. |

Initialization order: authenticated capability read → explicit catalog/use-case
selection from admitted pages → exact version/assignment read → explicit source
and candidate selection where appropriate. Empty pages mean no offered handles,
not instruction to seed fixtures or switch identities. Generation/policy/fence
change clears these hints; no mock-selector, cached grants or server profile
fallback. If an operator chooses not to expose candidate listing (§6.3.1), an
approved protected configuration may supply exact target handles to the service,
but that is a separately approved administrative binding operation, not a
browser-entered database/profile or silently selected target.

## 3. Shared Pydantic-style types and version semantics

Notation below specifies contracts, not executable application code.
All object envelopes are `strict=True, extra="forbid"`; nullable members are
required unless explicitly marked optional. No coercion of strings/bools into
integers. Unknown query/body fields, duplicate JSON keys, nonfinite numbers,
invalid UTF-8, recursive/oversized inputs are rejected before effects.

```text
Id             = string using catalog.schema.json #/$defs/id
CatalogVersion = string using catalog.schema.json catalog_version
SqlIdentifier  = string using catalog.schema.json #/$defs/identifier
Text           = string using catalog.schema.json #/$defs/text
UUID           = canonical lowercase UUID string
Hash           = lowercase hexadecimal SHA-256 string, length 64
Revision       = StrictInt in [1, 9007199254740991]
InitialRevision= StrictInt in [0, 9007199254740991]
Checkpoint     = InitialRevision
UtcInstant     = ISO 8601 UTC timestamp with Z, <=7 fractional digits
Date           = exact ISO YYYY-MM-DD
Lifecycle      = draft | validated | reviewed | published | retired
Completeness   = complete | partial | baseline-only | unavailable
Origin         = authenticated | mock-import | operator-import | recovery
Stamp          = {store_generation: UUID, recorded_checkpoint: Checkpoint}
ReleaseRef     = {release_uid: UUID,
                  hash_domain: "ontology-published-canonical-document-v1",
                  release_hash: Hash}
Mutation       = {request_id: UUID, expected_store_generation: UUID, reason: Text}
```

The integer ceiling is an explicit JSON/TypeScript safe-integer transport
bound, not permission to wrap a SQL bigint. Capacity beyond this bound fails
closed as unavailable pending a versioned transport change; never truncate or
round revisions/checkpoints.

**Storage admission, not a schema amendment:** catalog Schema 1.0.0 places no
length maximum on its semver string; the proposed physical store uses
`nvarchar(128)`. Retain the schema's definition unchanged, and separately require
at most **128 characters** for every catalog_version admitted into this SQL API
(body, copy source/destination, path, selector and nested pin). Its semver grammar
is ASCII, so this also fits 128 UTF-16 code units. A schema-valid longer version
gets 422 `storage-format-unsupported`, with a bounded `range` issue on the version
field, before effects; never truncate, hash-replace, normalize or mutate schema
1.0.0. The `/catalog-schema` response reports exact schema bytes, not a patched
maxLength. Capability documentation exposes this storage bound here. Legacy
oversized versions require an explicit future lossless representation/migration;
they are not imported under shortened IDs or invented pins.

### 3.1 Independent revisions

* `schema_version` and exact schema/validator/format hashes identify catalog
  encoding; physical schema level is not catalog_version.
* `catalog_version` is the author-chosen semantic version; released bytes cannot
  be replaced. `revision` is the **aggregate workflow revision**, incremented
  by every future save/copy/validate/review/publish/retire. It is the only catalog
  optimistic-concurrency head.
* `content_revision` in a CatalogView is a read projection: aggregate revision
  of the most recent authoring create/copy/save, **not** an independent counter
  or mutable table. Validation/review/publication/retirement leave it unchanged.
  Server-generated governance changes can change document bytes/hash without a
  new authored content revision. If unavailable on import, return null with a
  history gap rather than invent it. Never send it as expected_revision.
* Business `record_revision` identifies a full effective timeline for one stable
  entity/relationship/evidence identity; independent of workflow revision.
* `assignment_revision` is per use case; absent=0 and assign/reassign/unassign
  advance it. `binding_revision` is per use case/source; absent=0 and
  bind/rebind/unbind advance it. Both retain their last positive value when
  unassigned/unbound; neither resets or equals the other's counter.
* `recorded_checkpoint` is one committed cross-record database change_seq, not
  a source event timestamp. Source snapshot UID/hash, source date, dataset/
  calculation labels/hashes, and effective business intervals are distinct.
* `store_generation` fences restores/incompatible migrations even if all
  integer revisions and IDs happen to repeat. It is not a permission grant.

### 3.2 JSON Schema authority and payload handling

`CatalogDocument` is the entire existing JSON Schema-valid catalog, validated
also by existing reference/key/governance checks. Pydantic does not restate its
entity/property/relationship shape. Frontend field types/enums/limits come from
the fetched exact catalog schema, not a competing TypeScript validator.
`governance.status` has the schema's draft/published/retired values; workflow
validated/reviewed are envelope states, not new schema enum values.

Draft inputs require draft status and null reviewed_by/reviewed_at/published_at.
Server owns authenticated review/publication metadata. Review identity in the
catalog is an opaque schema-compatible principal handle; actual tenant/oid
provenance belongs in restricted audit, not a fabricated schema-breaking GUID
or a browser-provided approval. Edits clear validation/review and accumulate
editor exclusion. Released versions require a new semantic version for edits.

`catalog` inspection is an exact revision document, not a retired overlay on
Release bytes. A `ReleaseRef` always hashes the full canonical **published**
document including governance and `$schema`, with the established hash domain
and serialization from design §5. `document_hash` separately identifies the
returned revision document. Do not compare it as the release hash on a draft
or retired inspection.

Operational row schemas are separately governed RecordContracts, not new
fields in catalog Schema 1.0.0. Entity/relationship contracts bind a definition
in the exact release/source; evidence contracts bind release/source/evidence_kind
with null definition UID. Missing/unsupported contracts disable record writes
and corresponding projections, not bypass validation.

## 4. Universal mutation and receipt protocol

Every mutating route inherits Mutation: creation/copy, first assignment,
unassign, bind/unbind, record changes and any later separately specified
administrative operation. **No create/unassign exception.** Missing/malformed
generation is 422. For well-formed authenticated requests, check the exact
expected generation under the SQL clock lock before receipt interpretation,
counter changes, durable identity allocation or effects. Nested pin generations
must equal it. A stale generation is 409 even if a restored receipt/request ID
or expected revision matches.

After generation and current admission/fence checks:

1. Match same-generation request ID/actor/request hash, or reject reuse with
   changed semantic input. Hash binds authenticated tenant/oid, generation,
   method/path, all expected heads, payloads and exact target hashes; excludes
   bearer secrets/volatile correlation timestamps.
2. For a new operation, verify every expected head and current status, exact
   released-source invariants (§6) and closure. Creation requires absence.
3. Atomically append change/revisions/heads/projections/audit/receipt under the
   design's serialized committed clock. Headless bootstrap records cannot
   commit. Return only after mandatory authority-journal acknowledgement.
4. On audit/storage/closure failure roll back all authoritative effects. An
   external journal intent/SQL unknown commit may leave uncertainty; do not
   claim rollback. Fence reads/plans/token issuance while unresolved.

No automatic retry for 409, timeout, deadlock, 5xx, cancellation or lost response.
Cancel before commit rolls back; disconnect after commit may have committed.
Use explicit same-generation admitted receipt lookup, never a new UUID as a
blind retry. The inaccessible empty-store bootstrap/fenced recovery/import
exceptions require privileged generation-bound permits/manifests in the design;
they have **no ordinary HTTP bypass route/flag**.

```text
MutationResult = {
  request_id: UUID, correlation_id: UUID, replayed: bool,
  revision: Revision, state: Lifecycle | "assigned" | "unassigned" |
                           "bound" | "unbound",
  stamp: Stamp
}
Receipt = {
  request_id: UUID, correlation_id: UUID, request_hash: Hash,
  outcome: "committed", replayed: true,
  result: MutationResult | RecordChangeResult,
  inspection_only: true
}
```

`replayed=true` indicates a proven same-generation committed result, not a
rerun or fresh permission/active execution token. Replay preserves original
committed stamp/revision/state; current scope still gates disclosure. Correlation
ID is that of the present HTTP attempt; the durable receipt need not rewrite
its original result to record it. Do not return an old execution token in a
receipt; clients must explicitly resolve fresh current context separately.
Creates retain 201 on proven replay; other mutation routes retain 200.
No success is returned while the authority fence is unresolved.

| Method/path under `/ontology/v1` | Request | Success |
|---|---|---|
| `GET /mutations/{request_id}` | Required query `expected_store_generation=UUID`; no body. | 200 Receipt for currently admitted original subject/targets; generation checked under clock lock **before** interpreting receipt. |

404 means absent or existence-hidden, not a verified rollback during uncertain
connectivity. 409 covers generation mismatch or conflicting request-ID use.
An old-generation receipt may be inspected only through separately admitted
historical audit facilities, not this replay route and never as current success.
No route reports a fabricated “not committed” state from connectivity failure.

## 5. Catalog and lifecycle REST contract

```text
CatalogView = {
  catalog: CatalogDocument, catalog_uid: UUID, version_uid: UUID,
  revision: Revision, content_revision: Revision|null,
  state: Lifecycle, current_state: Lifecycle,
  document_hash: Hash, release: ReleaseRef|null, stamp: Stamp,
  inspection_only: bool, history_completeness: Completeness,
  gaps: list[HistoryGap, max=20]
}
DraftCreate = Mutation + {catalog: CatalogDocument}
DraftEdit   = DraftCreate + {expected_revision: Revision}
Transition  = Mutation + {expected_revision: Revision}
CatalogCopy = Mutation + {
  source_catalog_id: Id, source_version: CatalogVersion,
  expected_revision: Revision, catalog_version: CatalogVersion,
  name: Text, description: Text, change_summary: Text
}
SchemaView = {
  schema_version: string, schema_hash: Hash, format_uid: UUID,
  schema: dict, stamp: Stamp, correlation_id: UUID
}
```

CatalogCopy.expected_revision is the exact source aggregate revision, not the
new destination's revision; destination must be unused and admitted. Creates
require path/body identity agreement and unused destination version. Ordinary
new drafts do not carry a source dependency; if the user chooses the explicit
copy operation, source read/revision checks are atomic with destination insert.
Copy preserves mappings/owner/policy references, clears approval and starts
separate editor/version history; it creates no grants, physical source or domain.

| Method/path | Request/selector | Success and invariants |
|---|---|---|
| `GET /catalog-schema` | Optional registered `schema_version`; absent means explicitly configured authoring schema (initially 1.0.0), not latest discovery. | 200 SchemaView; retained exact formats only. Fabric-backed reads remain delegated. |
| `POST /catalogs/{id}` | CatalogCopy | 201 MutationResult, draft revision/content_revision 1 (content projection available on subsequent CatalogView). Source read and destination editor admission required. |
| `GET /catalogs/{id}/versions` | Page selector §8, current or explicit historical checkpoint. | 200 Page[VersionSummary]; stable key order, current catalog admission. |
| `POST /catalogs/{id}/versions` | DraftCreate | 201 MutationResult, draft revision 1. Catalog ID must be admitted; this does not create permission scope. |
| `GET /catalogs/{id}/versions/{v}` | Current or paired historical selector §8. | 200 CatalogView; no automatic alternative version. |
| `PUT /catalogs/{id}/versions/{v}` | DraftEdit | 200 MutationResult; unreleased version only; increments revision/content_revision and clears approval/validation. |
| `POST /catalogs/{id}/versions/{v}/validate` | Transition | 200 MutationResult; editor; draft→validated; exact revision revalidated, revision +1. |
| `POST /catalogs/{id}/versions/{v}/review` | Transition | 200 MutationResult; reviewer; validated→reviewed; current principal must never have edited this version; revision +1. |
| `POST /catalogs/{id}/versions/{v}/publish` | Transition | 200 MutationResult; publisher; reviewed→published; editor excluded; one immutable Release insert and revision +1. |
| `POST /catalogs/{id}/versions/{v}/retire` | Transition | 200 MutationResult; publisher; published→retired; revision +1 without modifying release bytes/hash. |
| `GET /catalogs/{id}/versions/{v}/published` | Current only; no historical execution selector. | 200 `{catalog: exact published CatalogDocument, release: ReleaseRef, stamp: Stamp, correlation_id: UUID}`; current active publication and admission, otherwise conflict/denial. It is not a use-case execution pin. |
| `GET /catalogs/{id}/versions/{v}/history` | Page selector §8. | 200 Page[HistoryEvent]; explicit current history permission. |

Minimum role separation follows the existing rule: any editor of a version
cannot review or publish it; reviewer and publisher may be the same non-editor.
Stronger quorum is a human governance decision, not an implied new rule.
Retired releases are inspectable only through admitted history routes and
always inspection-only. Mock imports never become authenticated approvals.

```text
VersionSummary = {
  catalog_id: Id, catalog_version: CatalogVersion, revision: Revision,
  content_revision: Revision|null, state: Lifecycle,
  current_state: Lifecycle, release: ReleaseRef|null
}
```

## 6. Assignments, exact bindings and execution context

### 6.1 Shared exact pin schemas

```text
CatalogPin = {
  store_generation: UUID,
  use_case_uid: UUID, use_case_id: Id, assignment_revision: Revision,
  catalog_uid: UUID, catalog_id: Id, catalog_version: CatalogVersion,
  release_uid: UUID, release_hash: Hash,
  hash_domain: "ontology-published-canonical-document-v1"
}
SourceDeclaration = {
  source_uid: UUID, source_id: Id,
  snapshot: {column: SqlIdentifier, value: Date},
  dataset_version: Id, calculation_version: Id
}
BoundDataset = {
  binding_uid: UUID, binding_revision: Revision,
  source: SourceDeclaration,
  dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash,
  record_contracts: list[{contract_uid: UUID, contract_version: string,
                         schema_hash: Hash}, min=1, max=16],
  calculation_code_hash: Hash
}
ExecutionPin = {catalog_pin: CatalogPin, bound_dataset: BoundDataset}
ExecutionContext = {
  pin: ExecutionPin, stamp: Stamp, correlation_id: UUID,
  inspection_only: false, context_token: OpaqueToken
}
```

`OpaqueToken` is server-authenticated, purpose/subject/policy-epoch bound,
short-lived (proposed maximum five minutes), max 16 KiB, replay-checkable only
against current state. Its exact encoding/key custody is a security-qualification
dependency, not a JWT algorithm/secret specified here. It binds **every**
ExecutionPin field, server policy epoch, permitted registered operation,
subject/tenant, expiry, generation and context fingerprint. A **context token**
binds only the source/pin/context, not arguments which have not yet been
provided. A distinct purpose-tagged **plan token**, minted by the read-only
preparation step in §6.4, binds the server-validated arguments and trusted
plan fingerprint. Neither token is accepted in the other's field/purpose.
Local UI review creates no token or persisted authority. Browser receives
only opaque context, not grants/token credentials; model gets admitted semantic
metadata, not this bearer-like execution handle, actor/grants or program rows.

Tokens are **not** authorization by possession, frozen permissions or a database
snapshot selector. Each use authenticates caller, checks current scope, exact
pin/binding/status/hash predicates and authority fence. A subject mismatch
is denied; a changed current pin/context is a conflict. No token can reactivate
historical/unassigned/unbound/retired/withdrawn targets.

Only expose dataset/snapshot manifests and contract/calculation details after
current metadata/provenance admission; an unadmitted target is existence-hidden.
Metadata admission is still not program/evidence admission.

### 6.2 Released-source equality is mandatory

Resolve each bound Dataset D/SourceSnapshot S through ReleaseSource to
CatalogSource CS **at the exact immutable released catalog revision**:

```text
binding.release = assignment.release = D.release
binding.source_uid = D.source_uid = S.source_uid = CS.source_uid
binding.dataset_uid = D.dataset_uid
binding.snapshot_uid = D.snapshot_uid = S.snapshot_uid
binding.dataset_manifest_hash = D.manifest_hash
binding.snapshot_manifest_hash = S.manifest_hash
S.as_of_date = CS.snapshot_date
D.dataset_version = CS.dataset_version
D.calculation_version = CS.calculation_version
```

Verify released projections against canonical release bytes. Sealing/activation
and bind/rebind validate all equalities transactionally. Execution resolution
and **final delivery repeat them**, along with current assignment/binding
revisions, release-hash recomputation, source/object registry, sealed/
nonwithdrawn state, current scopes/policy and independent authority fence.
FKs or matching dates alone are insufficient. UIDs/hashes supplement, never
override, released date/version declarations.

The initial dependency contract retains **2026-12-01**,
`quartermaster-starter-v1` and `direct-dependency-v1`. Do not replace the date
with today/latest. A correction under identical released declarations may
introduce new Snapshot/Dataset UIDs/manifests and explicit binding revision.
Changing declared date/dataset_version/calculation_version requires a new
validated/reviewed/published release, explicit assignment revision and a
matching explicit binding. A different manifest does not authorize relabeling.

### 6.3 Assignment and binding schemas/routes

```text
AssignmentView = {
  use_case_uid: UUID, use_case_id: Id, assignment_revision: InitialRevision,
  target: CatalogPin|null, state: "unassigned" | Lifecycle,
  current_state: "unassigned" | Lifecycle,
  stamp: Stamp, inspection_only: bool, correlation_id: UUID,
  history_completeness: Completeness
}
Assign = Mutation + {
  expected_revision: InitialRevision, catalog_id: Id,
  catalog_version: CatalogVersion, release_hash: Hash
}
Unassign = Mutation + {expected_revision: Revision}
Bind = Mutation + {
  expected_revision: InitialRevision, expected_assignment_revision: Revision,
  release_hash: Hash, dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash
}
Unbind = Mutation + {
  expected_revision: Revision, expected_assignment_revision: Revision,
  release_hash: Hash
}
BindingView = {
  use_case_uid: UUID, source_uid: UUID, source_id: Id,
  binding_uid: UUID|null, binding_revision: InitialRevision,
  state: "bound" | "unbound" | "unavailable",
  current_state: "bound" | "unbound" | "unavailable",
  target: ExecutionPin|null, stamp: Stamp,
  inspection_only: bool, correlation_id: UUID,
  history_completeness: Completeness
}
```

MutationResult.revision is the assignment or binding counter for its route;
clients must not reuse it as a catalog revision. Target-bearing reads include
the specifically named counters above. Assignment target null only when
unassigned; retired assigned target is retained and state visibly retired.
BindingView with state=unavailable may retain an admitted historical/current
target reference explaining stale assignment or withdrawn dataset, but issues
no execution token. A never-created binding is null UID/revision 0/unbound;
unbound later retains its UID and positive revision, target null.
Historical target generations stay historical, never new execution context.

| Method/path | Request/selector | Success |
|---|---|---|
| `GET /use-cases/{id}/assignment` | Current or historical selector §8. | 200 AssignmentView, including revision 0 if never assigned. Requires current use-case and each target's catalog admission. |
| `PUT /use-cases/{id}/assignment` | Assign | 200 MutationResult; publisher; current/new target scope; exact active release/hash. Same-target explicit assignment still advances revision. |
| `POST /use-cases/{id}/unassign` | Unassign with expected generation **and** positive expected assignment revision | 200 MutationResult, retained incremented revision/unassigned. Already unassigned conflicts; no replacement. |
| `GET /use-cases/{id}/published` | Current only. | 200 `{catalog: published CatalogDocument, pin: CatalogPin, stamp: Stamp, correlation_id: UUID}`. This resolves release only, not dataset execution capability. |
| `GET /use-cases/{id}/history` | Page selector §8. | 200 Page[HistoryEvent]; every target filtered by current scope. |
| `GET /use-cases/{id}/sources/{source_id}/binding` | Current or historical selector §8. | 200 BindingView; current source/catalog admission; no implicit selection. |
| `PUT /use-cases/{id}/sources/{source_id}/binding` | Bind | 200 MutationResult; admitted publisher; exact current assignment and current/proposed data/source scope; equalities §6.2 and sealed closure required. |
| `POST /use-cases/{id}/sources/{source_id}/unbind` | Unbind | 200 MutationResult; retained incremented binding revision/unbound; already unbound conflicts. |
| `GET /use-cases/{id}/sources/{source_id}/binding/history` | Page selector §8. | 200 Page[HistoryEvent]; admitted current history/provenance; never emits execution context tokens. |

Reassign away/back invalidates bindings by assignment revision even if the
release is identical. Rebind away/back invalidates old plans by binding revision
even if the manifests are identical. Unassignment/retirement/withdrawal/
revocation/generation change fails closed. No client/server repair, “only
candidate” inference, latest/default selection or source fallback.

### 6.3.1 Admitted exact binding candidates

The binding editor does not guess manifest UUIDs, enumerate raw storage or
accept operator connection settings. A bounded current-only candidate surface
offers already registered, sealed, admitted metadata:

```text
BindingCandidate = {
  source: SourceDeclaration, release: ReleaseRef,
  dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash,
  snapshot_as_of_date: Date, dataset_version: Id, calculation_version: Id,
  dataset_state_revision: Revision, status: "sealed"
}
```

| Method/path | Request | Success |
|---|---|---|
| `GET /use-cases/{id}/sources/{source_id}/binding-candidates` | First page: required `expected_assignment_revision`, `release_hash`; optional limit 1..100. Further pages: cursor only, binding those exact filters. No history/profile/date/latest selector. | 200 Page[BindingCandidate] with inspection_only=true; candidate listing itself cannot execute or bind. |

Requires current publisher/binding-selection admission and current catalog,
source and candidate provenance/data-scope admission. Filter before counts/
cursors; no source rows, grants or raw manifest payload. Resolve the current
assignment/release and enforce every §6.2 equality before offering each
candidate; mismatching declared date/version is **not** a candidate. Same-label
correction manifests remain separate offered entries, sorted by stable
`(dataset_uid,snapshot_uid)`, never ranked as a preferred/latest default.
No candidates is a bounded empty page, not a request to provision/seed/repair.
Stale assignment, changed scope/generation or withdrawal invalidates the cursor.
Bind still repeats all current checks under the clock lock; listing creates
no reservation/approval and cannot guarantee later success.

### 6.4 Future bounded execution envelope; not an enabled tool service

This subsection fixes the wire shape needed by the UI and later qualified
registered tools. It does **not** add live execution to the current
`/local-tools`, `/offline-dependencies` or `/mock-planning` routes, qualify the
SDK/model, approve generic graph queries, or authorize another endpoint now.

A future registration may use names `discover_sources`,
`get_semantic_context`, `prepare_dependency_plan`, `execute_query_plan` under
`POST /use-cases/{id}/tools/{name}` at the new prefix. Until independently
qualified and explicitly enabled, each is absent/404; no forwarding to the
legacy fixture service. Tool registration advertises strict schemas and
implemented capabilities, not live Fabric inventory or MCP.

```text
Operation = "supplier_dependencies"
SupplierId = string matching ^DEMO-SUP-[0-9]{3,8}$
DiscoverBody = {}
ContextBody = {source_id: Id}
BindingOffer =
  {state: "unbound", binding_revision: InitialRevision, pin: null} |
  {state: "unavailable", binding_revision: InitialRevision, pin: null} |
  {state: "bound", binding_revision: Revision, pin: ExecutionPin}
SourceOffer = {
  source: SourceDeclaration, description: Text,
  supported_operations: list[Operation, max=1],
  binding: BindingOffer,
  evidence_admission: "metadata-only"|"admitted"
}
DiscoverResponse = {
  catalog_pin: CatalogPin, stamp: Stamp, correlation_id: UUID,
  sources: list[SourceOffer, max=8], evidence_executed: false
}
SourceSemantics = {
  source: ReleasedCatalogSource,
  entity_types: list[ReleasedEntityType],
  relationship_types: list[ReleasedRelationshipType]
}
ContextResponse = {
  catalog_pin: CatalogPin, stamp: Stamp, correlation_id: UUID,
  source: SourceDeclaration, semantics: SourceSemantics,
  supported_operations: list[Operation, max=1],
  binding: BindingOffer,
  evidence_admission: "metadata-only"|"admitted",
  context: ExecutionContext|null, evidence_executed: false
}
PrepareBody = {
  operation: "supplier_dependencies", source_id: Id, supplier_id: SupplierId,
  expected_pin: ExecutionPin, context_token: OpaqueToken
}
PreparedDependencyPlan = {
  operation: "supplier_dependencies", source_id: Id, supplier_id: SupplierId,
  expected_pin: ExecutionPin, context_fingerprint: Hash,
  fingerprint_domain: "ontology-dependency-plan-v1",
  plan_fingerprint: Hash, plan_token: OpaqueToken,
  expires_at: UtcInstant
}
PrepareResponse = {
  plan: PreparedDependencyPlan, stamp: Stamp, correlation_id: UUID,
  evidence_executed: false
}
ExecuteBody = {
  operation: "supplier_dependencies", source_id: Id, supplier_id: SupplierId,
  expected_pin: ExecutionPin, context_fingerprint: Hash,
  fingerprint_domain: "ontology-dependency-plan-v1",
  plan_fingerprint: Hash, plan_token: OpaqueToken
}
DependencyEvidenceRef = {
  record_uid: UUID, record_revision: Revision, segment_no: Revision,
  bom_id: string, supplier_id: string, program_id: string, part_id: string,
  source_snapshot_uid: UUID, source_snapshot_manifest_hash: Hash,
  ingest_uid: UUID, calculation_uid: UUID|null
}
DependencyResult = {
  mode: "proposed-managed-synthetic", correlation_id: UUID,
  status: "answered" | "no_matching_authorized_evidence",
  pin: ExecutionPin, stamp: Stamp, inspection_only: false,
  supplier_id: SupplierId,
  programs: list[{program_id: string, part_ids: list[string]}, max=200],
  evidence: list[DependencyEvidenceRef, max=200],
  schedule_impact_calculated: false, limitations: list[Text, max=10]
}
```

These are new strict wire types, **not aliases** of legacy SourceDiscovery,
SemanticContext, DependencyPlan, PinnedAssignment or MockPlanningResult from
`web/src/api.ts`. Every listed member is required, including explicit nulls.
ReleasedCatalogSource/ReleasedEntityType/ReleasedRelationshipType mean exact
subdocuments validated by the corresponding existing catalog JSON Schema
definitions and validator, filtered by admitted source; not unconstrained dicts
or new competing Pydantic catalog schemas. Source/definition IDs, source UUID,
released date/version declarations and all pins agree throughout a response.
Arrays have no duplicate identities/operation values; semantics arrays are
bounded by the complete 1 MiB response and exact supported release, never
truncated. Exceeding eight admitted registered sources or any response capacity
returns a capacity error, not a partial source list.

BindingOffer.state=unbound means no current target (revision 0 only if never
bound); unavailable exposes no invalid/undisclosable target pin; bound requires
current valid exact binding and independently admitted provenance. All
bound-offer binding revisions equal their pin's binding revision.
`supported_operations` enumerates registered compatible semantics, **not**
program admission: it can contain supplier_dependencies for a metadata-only
caller. ContextResponse.context is nonnull **iff** binding is bound,
evidence_admission is admitted and that operation is supported. It then exactly
matches BindingOffer.pin, response stamp/generation and current subject/policy.
Otherwise context=null and no token is issued. Bound metadata-only callers may
see an admitted binding pin, but get no context token or row authority. A source
with missing binding may still return valid admitted semantics with unbound
offer/context null. Unadmitted sources are filtered/404, not placeholders;
discovery's sources=[] is valid and selects no replacement.

| Future registered POST `/use-cases/{id}/tools/{name}` | Body | 200 result |
|---|---|---|
| `discover_sources` | DiscoverBody | DiscoverResponse; metadata only; no rows/model/live inventory. |
| `get_semantic_context` | ContextBody | ContextResponse; metadata only; source-only request does not yet know supplier arguments. |
| `prepare_dependency_plan` | PrepareBody | PrepareResponse; validates context+arguments and returns trusted exact prepared plan; no evidence read/persistent review. |
| `execute_query_plan` | ExecuteBody | DependencyResult after independent current admission and bounded evidence checks. |

**Argument handoff and canonical fingerprints:**

1. The source-only ContextBody resolves the current full ExecutionPin; trusted
   service creates `context_fingerprint` as SHA-256 of canonical UTF-8 bytes of
   `{"domain":"ontology-source-context-v1","pin":ExecutionPin}`. The context
   token authenticates that fingerprint plus subject/tenant, policy epoch,
   operation, expiry and purpose `source-context`. It contains no supplier
   argument or falsely argument-bound plan.
2. The browser selects a supplier without changing source/pin, then sends
   PrepareBody with the unchanged context token and expected pin. Server
   authenticates token purpose/subject/policy/expiry, re-resolves current pin/
   hashes/source declaration/fence, checks program admission and validates
   exact SupplierId grammar. No trim, case-fold, Unicode normalization, type
   coercion or unknown-field acceptance. Wrong source/supplier/format is rejected,
   never repaired. Metadata-only caller is denied before evidence SQL.
3. Server constructs normalized PlanInput:
   `{"domain":"ontology-dependency-plan-v1","context_fingerprint":Hash,
   "operation":"supplier_dependencies","source_id":Id,"supplier_id":SupplierId,
   "expected_pin":ExecutionPin}`. `plan_fingerprint` is SHA-256 of its canonical
   bytes, **recomputed in trusted service code**, not accepted from the browser
   or model. Plan token purpose is `dependency-plan`; it authenticates the
   exact fingerprint, context fingerprint, full pin, arguments, subject/tenant,
   current policy epoch and expiry. Prepared plan expiry is no later than its
   source context expiry. PrepareResponse is a detached, bounded read result,
   not a stored review/approval record, mutation or SQL write.
4. For both fingerprint domains, canonical bytes use precisely
   `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
   allow_nan=False).encode("utf-8")`, no newline; object keys sorted, array
   order preserved, UUID/hash strings already canonical, no floating-point
   values. Before hashing, record_contracts are unique and sorted by canonical
   contract_uid; those exact array orders appear in every emitted pin. Fingerprint
   excludes opaque token bytes, expiry, stamp/checkpoint and correlation IDs;
   those variable security claims are separately authenticated by the token.
   Never hash a display string, HTML, question prose or legacy pin.
5. Browser displays **the exact returned PreparedDependencyPlan** as safe text
   for explicit local review. Changing supplier/source/pin clears plan/review/
   answer and requires a new preparation request. Local review makes no HTTP
   request, reads no rows, creates no persistent review authority and cannot be
   proven as human approval by the server.
6. On separate user execution, browser copies the prepared plan fields to
   ExecuteBody, omitting only expires_at (authenticated within plan_token).
   Server reauthenticates, validates the plan-token purpose/subject/expiry,
   recomputes context and plan fingerprints from validated ExecuteBody, checks
   equality with token claims and current full pin/declarations/fence, and then
   executes. It never trusts a supplied fingerprint as proof by itself. A field
   mismatch is 409 pin-conflict (malformed fields are 422); a foreign subject/
   invalid token is 403. A context token in plan_token is invalid, not promoted.
   Final delivery repeats all current authority/evidence checks in §6.2.

These are read-like calls, not persistent governance mutations. Mutation is
required if a future route persists managed state; none of these does. They
cannot bypass generation/fence checks using old token claims. No timestamps,
historical context, arbitrary object/mappings/SQL/grants or program lists are
accepted. Replay within a valid context is not a one-time persistent permit;
every execution is freshly admitted/bounded/audited and explicitly user initiated.

For the dependency operation use the exact fixed snapshot, registered
single-object projection, at most 16 mapped columns and fetch at most 201 rows
for a 200-row bound. Parameterize supplier/date/program and exact dataset
membership; no arbitrary SQL/joins/model arithmetic. Recheck all returned rows'
scope, supplier, synthetic IDs/types/nulls, positive BOM quantity, date/versions,
synthetic flag, `ScheduleImpactCalculated=false`, uniqueness/conflict behavior,
lineage and object/manifest identity. Any mismatch/overflow fails the entire
response, not partial evidence. Required lineage unknown on import is explicit
in inspection, but cannot silently satisfy this execution contract.

Program-001-only caller returns DEMO-BOM-001/DEMO-PART-001 for DEMO-SUP-001,
not the Program-002 row; independently admitted two-program fixture caller may
receive both. No match means no matching authorized evidence, not no global
impact. No inferred schedule slip/readiness/alternate source/multi-tier risk.
Persisted release state and the recovered authority frontier are checked before
fresh context issuance, not just when consuming pre-restore tokens.

## 7. Managed record mutation and inspection boundary

This is not limited to Supplier/Part/Program storage. Generic managed
entity/relationship/evidence records use approved row contracts and source-
qualified identities, **not** a generic arbitrary-query API. No new import,
seal, calculation, erasure or schema-admin REST endpoint is specified here.
Those separately approved operations must still obey universal generation,
atomic audit, authority fence, records policy and source equalities.

```text
TypedKey = ordered list[[property_id: Id, data_type: string, value: scalar]]
Endpoint = {direction: "source"|"target", entity_record_uid: UUID}
InputLink = {
  record_uid: UUID, record_revision: Revision, segment_no: Revision, role: Id
}
OperationalSegment = {
  effective_from: UtcInstant, effective_to: UtcInstant|null,
  operation: "upsert"|"tombstone",
  snapshot_uid: UUID, ingest_uid: UUID, calculation_uid: UUID|null,
  payload: dict|null, endpoints: list[Endpoint, max=2],
  input_links: list[InputLink, max=200]
}
ReadOperationalSegment = OperationalSegment + {segment_no: Revision}
RecordChange = {
  record_uid: UUID|null, source_id: Id,
  definition_id: Id|null, evidence_kind: Id|null,
  key: TypedKey, expected_revision: InitialRevision,
  contract_hash: Hash, correction_of_revision: Revision|null,
  segments: list[OperationalSegment, min=1, max=2000]
}
ChangeGroup = Mutation + {
  expected_pin: ExecutionPin, changes: list[RecordChange, min=1, max=200]
}
RecordChangeResult = {
  request_id: UUID, correlation_id: UUID, replayed: bool, stamp: Stamp,
  records: list[{record_uid: UUID, record_revision: Revision}, min=1, max=200]
}
```

Exactly one definition_id/evidence_kind is nonnull, matching the registered
contract variant; derive entity/relationship kind from the declared definition.
Creation is record_uid null/expected_revision 0 with absent complete qualified
key; existing updates require nonnull UID and positive exact expected revision.
No upsert-on-conflict by key, identity renaming or scope grants. Every component
of a complete composite key is required and compared canonically; initial
supported key encodings are string/integer/boolean as in the design.

Upsert has schema-valid payload; tombstone payload null. Relationship live
segments have exactly one endpoint per direction of the declared types/source;
other kinds have no relationship endpoint list. Input links are exact revision/
segment lineage, validated by the contract/closure. Redaction/erasure is **not**
a normal RecordChange operation. Server derives classification/scope labels
from approved contracts/provenance; no client scope_policy/program grant fields.
No arbitrary artifact URL; large artifact policies remain pending, initial
synthetic inline payload only.

At most 200 affected identities, **2,000 total** segments across the group,
1 MiB request, and the proposed 15-second database statement bound; a group
exceeding a bound fails in full. Full record timelines must be nonoverlapping;
required endpoint/evidence coverage must be exact. Changing current records
does not mutate sealed DatasetMember revisions or auto-rebind execution.
Every selected contract must match the pinned release/source. Authoring remains
disabled until operational schemas and governed write enforcement are approved.

| Method/path | Request/selector | Success |
|---|---|---|
| `POST /record-changes` | ChangeGroup | 201 RecordChangeResult for one atomic group, never 207/partial success. |
| `GET /records/{uid}` | Explicit selector §8; current data/history admission. | 200 RecordView for exact selected state/lineage or explicit tombstone stub. |
| `GET /records/{uid}/history` | Page selector §8. | 200 Page[RecordRevisionSummary]; admitted historical refs, not hidden payload bulk export. |

```text
RecordView = {
  record_uid: UUID, record_kind: "entity"|"relationship"|"evidence",
  record_revision: Revision, source_uid: UUID,
  definition_uid: UUID|null, evidence_kind: Id|null, key: TypedKey,
  release: ReleaseRef, contract_hash: Hash, stamp: Stamp,
  segment: ReadOperationalSegment|null,
  historical_availability: "available"|"tombstoned"|"redacted"|"unavailable",
  release_state_at_checkpoint: Lifecycle,
  current_release_state: Lifecycle|"unavailable",
  selected_dataset: DatasetInspectionSelection|null,
  inspection_only: true, history_completeness: Completeness,
  gaps: list[HistoryGap, max=20], correlation_id: UUID
}
DatasetInspectionSelection = {
  dataset_uid: UUID, dataset_manifest_hash: Hash,
  snapshot_uid: UUID, snapshot_manifest_hash: Hash, source_uid: UUID,
  snapshot_as_of_date: Date, dataset_version: Id, calculation_version: Id,
  dataset_state_at_checkpoint: "sealed"|"withdrawn",
  current_dataset_state: "sealed"|"withdrawn"|"unavailable"
}
```

ReadOperationalSegment adds the stored **segment_no** to the write shape, so
`(record_uid,record_revision,segment_no)` identifies the exact InputLink target.
Never renumber selected read segments for display or omit their stored identity.
OperationalSegment input has no segment_no: the service assigns stable
one-based ordinals within the new revision from the validated full submitted
timeline (required ascending effective_from order). Existing revision segment
numbers never change. A client cannot submit a read shape as a write by alias.

historical_availability describes the requested checkpoint/effective segment,
not whether the release/dataset is executable now. Release state at that
checkpoint and current release state are separate required fields. Dataset
selector mode requires nonnull selected_dataset with exact requested UID/hash,
resolved snapshot identity/hash/declarations and independent historical/current
dataset states; timeline mode requires selected_dataset=null, never an inferred
dataset. A payload available historically may remain inspection-only under a
currently retired release or withdrawn dataset, **only** if current disclosure
policy still admits it. Retirement/withdrawal do not become false historical
payload absence; current redaction/revocation may instead require 410/denial.
Current missing/disposed target is unavailable, not guessed sealed/published.

Record inspection never yields an ExecutionContext. An otherwise admitted
redacted/purged/missing historical payload is 410 with a lawful bounded stub/
gap in Error.detail (§9), not a partial RecordView or fabricated empty payload.
An admitted business
tombstone may be a 200 tombstoned stub without payload. If no segment covers
the requested effective instant, return 410 `effective-state-unavailable`,
not carry-forward or proof of nonexistence.

## 8. Historical/as-of reads and bounded pagination

### 8.1 Selectors and admission

Current catalog/assignment/binding reads omit historical selectors and capture
one committed Stamp. Historical aggregate reads use paired
`store_generation=UUID&checkpoint=Checkpoint`; timestamps are not revision
preconditions. The URL query name is `checkpoint`; response name is
`recorded_checkpoint`. Future/foreign-generation/out-of-range selectors conflict;
retained old-generation history, where available, is explicitly inspection-only.
Cross-generation inspection requires a verified recovery-manifest mapping;
absence is 410, never reinterpret an old number in the current generation.

Record inspection requires **one** selector mode, no implicit latest snapshot:

1. Timeline: `store_generation`, `checkpoint`, `effective_at=UtcInstant`.
2. Sealed dataset: `store_generation`, `checkpoint`, `dataset_uid`,
   `dataset_manifest_hash`, `effective_at=UtcInstant`.

The second mode constrains exact immutable DatasetRecord/Member selection at
the requested recorded checkpoint; effective_at only selects an applicable
member segment, never another dataset/revision. This additional explicit
instant disambiguates multi-segment datasets; it is not an implicit source
date→validity conversion. Snapshot identity is resolved from the admitted
Dataset and returned with lineage, never selected by date alone. Reject mixed/
incomplete modes, unsupported selector combinations and duplicate query keys.
Do not select a dataset that was unsealed/absent at the checkpoint.

History endpoints are explicitly historical even when initially capturing the
current checkpoint. Current **history + metadata + source + data** admission
gates every business payload/linked input and each historical target. Workflow
roles alone do not grant program scope. Current masks/retention/disposition/
privacy restrictions and authority fence override old content. Retired release
inspection is allowed only with current catalog/history admission, visibly
retired and inspection-only. Historical permission never grants present access.
Shared/multi-scope records require all required current scopes or a separately
validated scope-specific projection; one permitted program does not unlock
properties aggregated from another.

All records/catalog/assignment/binding/definition states in an inspection
response are reconstructed at **one recorded checkpoint**; exact datasets use
their sealed member selection instead of current record heads. Current status
and admission are also checked separately and shown in envelopes. Recheck
current policy/status/fence after the bounded read and before delivery; a
concurrent authority change discards the response, not retries it. A restored
generation alone is insufficient to reopen: full authority recovery through
the independent trusted watermark must be reconciled, including retirement,
unassignment, dataset withdrawal and binding changes.

### 8.2 Paging

```text
HistoryGap = {
  code: "baseline-only"|"overwritten-legacy-body"|"missing-source-history"|
        "retention-disposed"|"redacted"|"unsupported-format"|
        "legacy-events-not-exposed",
  from_revision: InitialRevision|null, to_revision: InitialRevision|null
}
HistoryEvent = {
  change_ref: UUID, change_seq: Checkpoint, recorded_at: UtcInstant,
  action: Id, revision: Revision, content_revision: Revision|null,
  actor_ref: Id|null, origin: Origin,
  prior_target: AdmittedTargetRef|null, new_target: AdmittedTargetRef|null,
  inspection_only: true, availability: "available"|"unavailable",
  history_completeness: Completeness
}
RecordRevisionSummary = {
  record_uid: UUID, record_revision: Revision, change_seq: Checkpoint,
  recorded_at: UtcInstant, effective_ranges: list[{from: UtcInstant,
                                               to: UtcInstant|null}, max=2000],
  content_hash: Hash|null, origin: Origin, history_completeness: Completeness
}
Page[T] = {
  items: list[T, max=100], next_cursor: OpaqueCursor|null,
  stamp: Stamp, inspection_only: bool, correlation_id: UUID,
  history_completeness: Completeness, gaps: list[HistoryGap, max=20]
}
```

```text
AdmittedTargetRef =
  {kind: "catalog-pin", pin: CatalogPin} |
  {kind: "execution-pin", pin: ExecutionPin} |
  {kind: "record", record_uid: UUID, record_revision: Revision,
   segment_no: Revision|null}
```

These are explicit tagged metadata references, without execution tokens or grants.
Only target refs independently admitted **now** may appear. Actor IDs are opaque
and null without separate actor-provenance admission. No raw audit reasons,
identity-directory details or hidden target existence.

**Legacy event exposure is deferred:** HistoryEvent represents only an actual
SQL ChangeSet/revision with its true SQL checkpoint and recorded_at.
LegacyEvent rows/source claims are not serialized into HistoryEvent and there
is no optional `legacy_claim` field/variant in v1. The actual SQL import
ChangeSet may appear with origin mock-import/operator-import and its real
import time, but never substitutes for the original prototype event or claims
it was authenticated in SQL. Source sequences/actor/time/repeated revisions
remain preserved internally in LegacyEvent/LegacyMap as the design requires.
Page/inspection completeness and bounded gaps explicitly report source event/
body history not exposed or unavailable. Add HistoryGap code
`"legacy-events-not-exposed"` for deferred event projections; it is not proof
that source evidence was deleted. A future legacy-event wire variant requires
separate versioned specification; never manufacture change_seq or SQL timestamps.

All Page schemas, including current capability/candidate pages, require
history_completeness and gaps. Current nonhistory metadata pages use complete/
[] when complete for their admitted query; history pages use truthful legacy/
retention coverage, not an unexplained empty list suggesting full history.

First page: optional `limit` integer 1..100 (default 50); optional paired
historical selectors, otherwise capture one committed checkpoint. Subsequent
page: `cursor` only (maximum 4 KiB); do not combine it with new filters,
limit or selectors. Cursor is authenticated opaque state binding resource/
query/limit, subject/tenant, exact generation/checkpoint, policy epoch and
last admitted key; expiry maximum five minutes. It is not an admission grant.

History sorts ascending `(change_seq, stable event/ref key)`, record revisions
by their change_seq/revision, versions by deterministic catalog version string/
version UID (not “latest semantic version”). Use keyset continuation, no raw
offset, grand totals, global sequence-gap explanations or hidden-item counts.
Filter each target before returning items and build cursors from admitted
state only. Bounded scanning must not emit cursor-only empty pages signalling
hidden rows; if the implementation cannot provide safe bounded paging, fail
closed rather than return partial/leaky pages. Response-size/scan budget is a
qualification item; 100 is a maximum, never permission to exceed 1 MiB payload.

Revalidate current policy each page. Changed policy/pin invalidates dependent
cursor/context with 409 or denies it outright; invalid/expired cursor is
409 `cursor-stale`, never auto-start a new page under a new checkpoint.
An unauthorized/malformed cursor gets a fixed safe rejection without decoding
its private contents in the response. Generation rotation invalidates active
cursors; historical inspection needs a fresh explicit admitted read.

## 9. Errors, bounds, audit and failure semantics

All success/error bodies are JSON (no HTML tracebacks). Future error shape:

```text
FieldIssue = {
  path: list[string|StrictInt, max=16],
  code: "required"|"type"|"range"|"format"|"unknown-field"|
        "reference"|"invariant"|"unsupported"
}
RecordUnavailableStub = {
  kind: "record", record_uid: UUID,
  record_revision: Revision|null, segment_no: Revision|null,
  availability: "redacted"|"unavailable"|"disposed"
}
CatalogUnavailableStub = {
  kind: "catalog-version", catalog_id: Id, catalog_version: CatalogVersion,
  revision: Revision|null,
  availability: "redacted"|"unavailable"|"disposed"
}
HistoryUnavailableDetail = {
  kind: "history-availability", history_completeness: Completeness,
  gaps: list[HistoryGap, max=5],
  stub: RecordUnavailableStub|CatalogUnavailableStub|null
}
Error = {
  code: FixedCode, message: FixedSafeMessage,
  request_id: UUID, correlation_id: UUID,
  retryable: false, outcome: "not-applied"|"unknown"|"not-applicable",
  issues: list[FieldIssue, max=20], issues_truncated: bool,
  detail: HistoryUnavailableDetail|null
}
```

Error.detail is a **required nullable** member, not extra arbitrary metadata.
Only 410 history/effective-state/format failures may carry its typed bounded
variant; all other responses set detail=null. A 410 may also set detail=null
when no lawful detail can be disclosed. Apply current history/metadata/source/
data/actor-disclosure restrictions first: stub identifiers/revision/segment and
gap ranges are present only when individually admitted. Nullable fields mean
unknown or nondisclosable, never fabricated zero/history. If a target identifier
itself is hidden, use ordinary existence-hidden 404 with detail=null, not a 410
stub revealing existence. No payload, full key, policy/reason prose, artifact
URL, secret, actor identity or potentially restricted digest is permitted in
these stubs. Explicit 410 detail must still fit the 8 KiB Error bound; omit
optional disclosure by setting nullable detail/stub null, never add extra fields
or return partial RecordView disguised as Error.

For a well-formed mutation, request_id is its operation UUID; otherwise it is
a server-generated per-attempt safe UUID, not reflection of malformed input.
Never infer “not-applied” for timeout/cancellation/connection loss after a
possible commit. Authority acknowledgement uncertainty is `outcome=unknown`;
client must not resubmit automatically. Read errors use not-applicable.

Error codes/messages come from a fixed catalog, message maximum 256 chars,
entire error maximum 8 KiB. Field paths contain only known envelope/schema
member names, bounded validated identifiers and integer indices; maximum 256
encoded characters per path. Unknown/private/client-supplied arbitrary member
names collapse to `"$unknown"`; no values, regex fragments, SQL, raw validator/
driver exception or catalog prose echoed. Issues are for admitted submitted
input, not details of hidden stored data. issues_truncated reveals only that
the submitted-input list was capped, never hidden-row counts.

| HTTP | Fixed code examples | Meaning/client action |
|---|---|---|
| 400 | `request-invalid` | Malformed transport/query syntax; no effects. |
| 401 | `authentication-required`, `reauthentication-required` | Invalid/missing API assertion or delegated reauth required; no sign-in/token fallback initiated by backend. Safe Bearer challenge only. |
| 403 | `scope-denied`, `workflow-denied`, `delegation-denied`, `origin-denied` | Valid identity lacks current admitted operation/data scope; no evidence SQL for empty program scope. Generic denial, no role/grant repair. |
| 404 | `resource-unavailable`, `operation-unavailable` | Absent or existence-hidden resource/unregistered route; same external shape, no denied-ID existence leak. |
| 409 | `revision-conflict`, `store-generation-conflict`, `pin-conflict`, `binding-conflict`, `lifecycle-conflict`, `request-id-conflict`, `cursor-stale` | No automatic retry; preserve input or refresh as specified in §10. Current revision details require separate admitted read, not hidden-state error dumps. |
| 410 | `history-unavailable`, `history-redacted`, `history-disposed`, `effective-state-unavailable`, `format-unavailable` | Currently admitted history cannot supply payload; lawful gap/stub only, never invented history/empty success. |
| 413 | `request-too-large`, `change-group-too-large` | 1 MiB input/record/segment limits exceeded; no partial apply. |
| 415 | `media-type-unsupported` | Require application/json for bodies, UTF-8, no unapproved compressed body bypass. |
| 422 | `validation-failed`, `source-declaration-mismatch`, `contract-unsupported`, `selector-invalid`, `storage-format-unsupported` | Strict envelope/schema/key/reference/interval/released date-version mismatch or schema-valid catalog version exceeding SQL storage admission; bounded safe field issues. JSON duplicate/nonfinite cases also 422. |
| 429 | `request-budget-exceeded` | Protected server admission limit exceeded; stop, no built-in retry loop. |
| 500 | `internal-error` | Unexpected bounded failure, no diagnostics in body; outcome unknown for a possible mutation commit. |
| 502 | `evidence-invalid`, `integrity-mismatch` | Upstream/stored evidence violates required scope/manifest/hash/closure; no partial answer or silent repair. |
| 503 | `storage-unavailable`, `delegation-unavailable`, `audit-unavailable`, `authority-fenced`, `commit-outcome-unknown`, `capacity-unavailable` | Missing configuration, unavailable required service/audit/fence, uncertain commit or safe-integer/response capacity; capability remains closed. |
| 504 | `deadline-exceeded` | Bounded deadline; possible commit remains unknown until receipt/fence reconciliation. |

Input source-declaration violations at seal/bind are 422 with no committed
change; a discovered persisted/execution mismatch is 502 integrity-mismatch
and prevents answer/token delivery, not a corrective rebind. Current stale
pin/declaration context is 409; no version/date repair. Permission denial wins
over exposing integrity details to an unadmitted caller. Missing required
generation is 422; stale generation is 409 before receipt interpretation.

1 MiB maximum response and request (decoded body), 100 items/page, 200 evidence
rows/16 columns, 200 record changes/2,000 total segments; proposed SQL statement
timeout 15 seconds. Initial total HTTP deadline proposed 60 seconds including
identity/SQL/journal work; no unbounded retries. These are proposed bounded
limits requiring Q qualification, not measured platform capacities.
Return a bounded capacity error instead of truncating evidence/lineage.
Cancellation closes request-local connections/credentials/clients; cannot
guarantee rollback after server commit. Mandatory read audit receipts precede
data delivery; transactional mutation audit and external authority durability
requirements are not replaced with access logs.

## 10. Workspace behavior and component impacts

This specifies future impacts only; no files in `ontology/web/src/` or the
API/store are changed.

| Component/input | Future behavior to preserve or add |
|---|---|
| `api.ts` | Separate authenticated contract adapter/types; safe-integer checks; parse 200 lifecycle results, structured errors/correlation, full pins and page cursors. Reject wrong contract/mode; never send mock actor with bearer or treat legacy 204/detail as new contract. |
| `App.tsx` | Show aggregate workflow revision versus authored content revision, semantic version/state and release hash; capture explicit generation for every mutation. History selection never replaces active assignment. Lifecycle pending locks navigation/edit/assignment/execution. |
| `Authoring.tsx`, `DefinitionCreation.tsx` | JSON Schema-driven fields and append-only existing form rules; save whole draft; include staged and unfinished additions in dirty guards. Preserve IDs/keys/mappings/source settings except separately governed additions. Incompatible source declarations need a new reviewed release, not binding edits. |
| `UseCaseAssignments.tsx` | Distinct assignment and per-source binding editors/counters; explicit unused/active target/source/dataset/manifest selection and confirmation. Existence of one source/version/manifest never assigns/binds it. MutationResult must be mapped to its correct counter. |
| `ToolWalkthrough.tsx` | Discovery→explicit source→semantic inspection/context token→argument preparation/prepared plan token→local review of exact returned plan→separate ExecuteBody. Compare full ExecutionPin/fingerprints, not legacy type aliases or only catalog/version/assignment. Changing any argument clears preparation/review. No request-supplied SQL/mappings/grants; review isn't publication approval. |
| `OfflineQuestion.tsx` | Existing fixture route remains local-only. Any future qualified dependency UI uses full context, exact snapshot/declarations and separate adapter; never silently switches backend or uses the browsed version. |
| `MockPlanning.tsx` | Deterministic opt-in stays legacy/mock-only; SDK library remains unwired. Shared busy lock/review clearing persists. New API contract does not enable model/inference. |
| `Diagram.tsx` | Definitions remain read-only; layout gestures do not mutate records/relationships. Render metadata as text. Historical diagram visibly inspection-only. |
| History/provenance presentation | Label effective instant/interval, recorded checkpoint/time, source snapshot/date/hash and current versus historical state independently. Show mock/partial/unavailable/retired/redacted provenance without claiming authenticated approvals or complete missing history. |

Initialize from §2.1 admitted capabilities/pages, not raw role/grant exports;
binding editor uses §6.3.1 candidates with explicit exact selection. All component
renderers apply §2 safe-text handling to **all** server prose, not only diagram
metadata. New strict DiscoverResponse/ContextResponse/PrepareResponse/ExecuteBody
types are separate from legacy api.ts fixtures; no fallback union accepts both.
Record inspection displays stored segment_no and selected dataset/snapshot
identity separately from current release/dataset execution status.

### 10.1 Conflicts, dirty inputs and asynchronous state

* **Save 409:** draft create/copy/edit and assignment/binding save retain all
  typed/staged input and selections. Block re-save with a refreshed revision/
  generation until explicit user resolution. “Discard and reload” requires
  confirmation; no silent rebase/overwrite/automatic retry. Create collision
  may allow explicit new unused destination after user review, never rename it
  automatically. Errors do not clear authored text.
* **Lifecycle 409:** no dirty authoring is permitted while lifecycle action is
  active. Clear stale plans/results; refresh admitted current state once as a
  read, tell the user the action was not retried. Never repost the action.
  Unassign/unbind confirmation actions follow this behavior when no editor is
  open; conflict during an editor save follows dirty-input preservation instead.
* **Unknown commit:** retain input read-only with uncertain-outcome notice and
  safe correlation/request ID. Offer explicit generation-checked receipt lookup,
  not “try again.” A proven commit clears pending draft only after the user can
  see its durable identity; receipt contents alone never reactivate a plan.
* **Shared locks:** one in-flight mutation/planning/discovery/execution flow
  locks sibling controls, identity/use-case/source selectors and competing
  actions. Dirty editors lock navigation; cancellation/unload warns for typed
  input and unfinished additions. No sibling component can race execution with
  assignment/binding changes. Distinct sibling keys avoid state reuse.
* **Stale clearing:** before starting a new request clear previous answer;
  source/input changes clear dependent semantic context, plan, review and answer.
  Identity/use-case/generation/assignment/binding/hash changes clear all dependent
  context immediately on render, not only after effect cleanup. Clear on denial/
  failure; hide mismatched answers even while refresh is pending.
* **Cancellation:** abort request-local work and ignore late completions using
  subject/context/request keys. Releasing a UI lock is not a claim that a
  mutation rolled back. Never render an old response into a new identity/context.
* **History:** inspection-only views have no save/review/publish/bind/execute
  controls. “Return to current” is an explicit navigation that reloads current
  state; it does not repair an unavailable pin. Current masks/revocation block
  history, cursors cannot bypass them, and paging never silently changes
  checkpoint. Dirty editor input must not be replaced by history navigation.
* **No fallback:** missing/retired/unassigned/withdrawn/unbound/mismatched
  selections stop the flow. No default, latest, auto-selected replacement source,
  snapshot, manifest, date, synthetic fixture or service identity. Release
  selection, metadata review and execution remain different user actions.

## 11. Implementation and review handoff

Implementation remains separately scoped, default-off, synthetic and isolated.
Before enabling future routes, finalize operational row schemas, current policy/
delegated actor enforcement, retained format handling, token/cursor custody,
authority coordinator/fence, SQL/TLS/OBO behavior, approved volume/deadline limits
and records/recovery policy. No native temporal/ledger/CDC/backup feature is
assumed. This specification cannot turn imported mock provenance into authority.

Independent Backend review owns persistence/envelope/status/transaction
reconciliation; Frontend review owns conflict/dirty/shared-lock/inspection
behavior and current-client compatibility; Planner reviews author-owned API
scope and contracts. Independent S6 review evaluates the Docs Writer's matrix,
not the author's own contract. Existing Unit Tester approval of that matrix's
testability/commands, supplied by the user, is not a test execution result.

The supplied final S4 dispositions supersede this document's earlier pending
re-review labels; they do not approve the new I3 specification below.

## 12. Bounded I3: disabled authenticated read-boundary contracts

### 12.1 Authority, implementation reconciliation and exclusions

This section specializes S4 for the user-authorized I3 slice in
[`docs/plan.md`](plan.md#tasks-table). Architect independently **APPROVED**
that updated plan's bounded technical scope. This is not a review of this
Architect-authored contract. Sections 2–3, the named read DTOs and §§8–9
remain authoritative except for the explicit narrower I3 rules here.
All thirteen routes below are proposals for an ephemeral mock test harness,
**not available routes** in the local or hosted application.

I1 provides the proposed synthetic direct-dependency record/history contract.
I2 implements a disabled, explicitly injected synthetic SQL library: one
six-record group, mock published-release baseline import/first assignment,
snapshot/dataset registration and seal, explicit whole-group append/binding,
bounded inspection, exact same-request receipt lookup, pure reconciliation
and artifact/retained-reader checks. Its inspection is bounded to 64 groups/
8 MiB; it supplies neither HTTP paging nor authenticated initialization.
`CurrentAdmission`, `AuthorityFence`, `SqlDependencies` and
`SqlHistoryRepository` remain unchanged. I2's synthetic `actor_ref` is not a
validated principal; its SQL inspection rejects current dataset withdrawal.
No API design statement here changes those capabilities or refusals.

I3 uses a **separate injected in-memory `SyntheticReadFactory`**, not I2's
repository, its SQL session abstraction, SQLite or the optional delegated
adapter. Synthetic fixtures may express S4 current/history states, including
null assignments/bindings and separately admitted withdrawn history, without
claiming I2 can persist or read all such states. History events must represent
explicit synthetic SQL ChangeSet-shaped facts, not promoted prototype events.
Operational fixtures remain limited to I1's registered direct-dependency group.

No driver, SQL/DDL execution, actual token verification/acquisition, JWKS,
MSAL, Key Vault, SDK/credential discovery, files/environment loading, persistent
store/cursor storage, mutation, recovery operation, UI, hosted change, launcher
activation or runtime mount is part of I3. No new ADR is needed: this narrows
the existing proposed decisions, without adopting them or qualifying security.

### 12.2 Closed HTTP surface and strict selectors

Paths are relative to `/ontology/v1` **only when explicitly test-mounted**.
All successes are 200 with the exact existing S4 DTO and required nullable
members; no new mutation/execution envelope or compatibility alias is added.

```text
AggregateSelector = {} | {store_generation: UUID, checkpoint: Checkpoint}
FirstPage = AggregateSelector + {limit?: StrictInt[1..100] = 50}
PageSelector = FirstPage | {cursor: OpaqueCursor}
RecordSelector =
  {store_generation: UUID, checkpoint: Checkpoint, effective_at: UtcInstant} |
  {store_generation: UUID, checkpoint: Checkpoint, effective_at: UtcInstant,
   dataset_uid: UUID, dataset_manifest_hash: Hash}
OpaqueCursor = opaque string, nonempty, maximum 4096 UTF-8 bytes
```

These are exclusive query alternatives, not JSON request bodies. HTTP integer
query values use canonical unsigned decimal syntax and range validation, then
become strict integers; this does not permit Pydantic body/output coercion.
Every GET has an empty body. Reject unknown/duplicate query keys, incomplete
pairs, mixed cursor/selectors/limit, duplicate bearer headers and ambiguous
resource paths; never trim, normalize or repair identifiers/selectors.
`schema_version` below is the sole schema query option.

| GET path | Query | Exact success DTO / I3 restriction |
|---|---|---|
| `/capabilities` | None | Capabilities; exact contract/mode from §2.1, `registered_tools=[]`. |
| `/catalogs` | PageSelector | Page[CatalogCapability]; currently admitted handles, actions only `read`/`history`. |
| `/use-cases` | PageSelector | Page[UseCaseCapability]; currently admitted handles, actions only `read`/`history`. |
| `/catalog-schema` | Optional registered `schema_version` | SchemaView; absent selects protected configured schema, never latest/discovery. |
| `/catalogs/{id}/versions` | PageSelector | Page[VersionSummary]; stable version-string/version-UID order. |
| `/catalogs/{id}/versions/{v}` | AggregateSelector | CatalogView; exact version, no latest/default. |
| `/catalogs/{id}/versions/{v}/history` | PageSelector | Page[HistoryEvent]; current history admission. |
| `/use-cases/{id}/assignment` | AggregateSelector | AssignmentView; explicit null target and retained independent revision. |
| `/use-cases/{id}/history` | PageSelector | Page[HistoryEvent]; independently admit each prior/new target now. |
| `/use-cases/{id}/sources/{source_id}/binding` | AggregateSelector | BindingView; admitted inspection reference, no execution context. |
| `/use-cases/{id}/sources/{source_id}/binding/history` | PageSelector | Page[HistoryEvent]; current target/source/history admission. |
| `/records/{uid}` | RecordSelector, required | RecordView; exact registered timeline or sealed-dataset selection. |
| `/records/{uid}/history` | PageSelector | Page[RecordRevisionSummary]; registered I1 group only. |

No other route/method is registered: exclude `/identity`, published-document
convenience reads, binding candidates, receipt lookup, mutations/lifecycle,
tools/planning/query/execute/context/admin/import/recovery. Disable implicit
HEAD, redirect aliases, docs/OpenAPI and preflight/CORS conveniences in the
test harness; they are not extra admitted routes. Unsupported registered-format
or operation branches fail explicitly, never fixture success by default.

Current aggregate reads capture one committed stamp. Historical selectors
must be paired, at or before that captured frontier. No cross-generation
mapping is implemented: a currently admitted unavailable old-generation
history request returns safe 410 `history-unavailable`; do not reinterpret
its checkpoint. Current stale-generation preconditions and continuation
cursors use the conflicts below, not an old-history success.
All version occurrences, including nested pins and collaborator outputs,
use the schema's grammar **and separate 128-character storage bound** (§3).
SchemaView retains exact schema/format/hash identity, not a patched schema.

RecordView and all historical selections/pages are inspection-only.
BindingView is inspection-only throughout I3 even though its target type is
named ExecutionPin; it carries no token. Other current read DTOs retain S4
flags: false where describing current rather than historical state is allowed,
but never means execution authority. Current nonhistory pages use complete/[]
only when truthful for the admitted query. Preserve actual checkpoints/times,
mock-import origin, gaps, null unknown content_revision, independent counters
and stored segment numbers. No effective carry-forward, invented event,
renumbered lineage, hidden count or gap explanation.

### 12.3 Protected dependencies and interface ownership

Every dependency is explicitly constructor-injected; required missing
dependencies fail closed. Internal records are strict, bounded and immutable
where possible; these are not request-supplied records or wire permissions.
Secrets have redacted/disabled repr and are never serialized.

| Interface / owner | Required inputs, result and responsibility |
|---|---|
| `BoundarySettings` / boundary configuration | One tenant/workspace; fixed Government issuer/authority, API audience, approved clients, delegated `access_as_user` scope, HTTPS origin/Host allowlists, profile/exact allowlist, version-pinned certificate reference, trusted schema/format/source registry and limits. Explicit protected values only. |
| `ApiTokenVerifier.verify` / identity collaborator | Secret bearer assertion, protected identity requirements, injected UTC time/deadline → `VerifiedCaller` with canonical tenant-local tenant/oid, approved client, delegated scopes and expiry, only on verifier acceptance of signature/key/issuer/audience/lifetime/delegated requirements. Reject app-only/missing oid. I3 implements no cryptography or browser-principal trust. |
| `CurrentPolicy.load/admit/recheck` / policy collaborator | VerifiedCaller + workspace → immutable PolicySnapshot with opaque subject binding/epoch. `admit(snapshot, ReadIntent, TargetDescriptor)` → safe projection/actor-disclosure decision or deny. `recheck(caller, snapshot, admitted-target-set)` confirms unchanged current epoch and permissions. Independent metadata/history/source/all-required-program and linked-input admission; no workflow-role shortcut. |
| `ReadIntent` / boundary; `TargetDescriptor` / protected registry and reader | Closed thirteen-operation enum, validated IDs/selectors/page state. Protected descriptors bind tenant/workspace, release/source/contract and target scope. Operation admission occurs before opening a snapshot; resource/linked-target admission occurs inside it before payload disclosure. Request IDs are lookup keys, never grants or connection selectors. |
| `CertificateObo.acquire` / delegation collaborator | VerifiedCaller + same request's secret assertion + protected profile/certificate version + deadline → request-local context-managed DelegationLease bound to subject/tenant, exact SQL scope/profile/certificate version and expiry. Distinct fixed reauth/denial/unavailable failures. No real acquisition/retrieval, credential chain or service/MI/SP/password/CLI fallback. |
| `ReadAuthority.check` / independent authority collaborator | Admitted subject/policy epoch and optional expected generation → AuthoritySnapshot with current generation, trusted independent watermark/fence revision and clear status, or deny. Recheck captured authority before delivery; missing/stale authority or unresolved recovery/journal intent/tail blocks even initialization. No prepare/acknowledge/recovery mutation API. |
| `SyntheticReadFactory.open` / synthetic read collaborator | Explicit mock-only permit, subject, policy, authority, lease, validated intent and deadline → context-managed read-only immutable ReadSnapshot. Exposes one stamp, protected descriptors, bounded typed projections and separate current status for rechecks. No SQL, files, store adapter, commit or write surface. |
| `ReadAudit.attempt/complete` / audit collaborator | Attempt: correlation UUID, opaque server subject ref, closed operation/fixed status → request-local handle before reading. Complete: handle, admitted response digest/stamp/policy epoch/fixed result → required acknowledgement before success. Failure/cancellation completion is best effort, never permission to deliver. No raw oid, bearer, rows, SQL, profile/certificate or free-form reason/error. |
| `CursorProtector.issue/resolve` / opaque-state collaborator | Issue immutable PageState; resolve opaque cursor against verified subject/tenant/workspace/route and current time. Returns authentic bound state or fixed failure under injected mock behavior only. Owns opacity/integrity/expiry behavior; boundary owns semantic equality, current admission and final checks. No home-grown unsigned JSON, real cryptography/key custody or persistent token store in I3. |

Use the existing **pure** `GovernmentDatabaseProfile.validate` rules:
exact protected `(host,database)` membership, database suffix
`*.high-database.fabric.microsoft.us`, authority
`https://login.microsoftonline.us`, SQL scope
`https://database.usgovcloudapi.net/.default`, encryption true,
trust-server-certificate false and hostname validation true. These are mock
profile admission conditions, not verified audience/TLS/platform behavior.
Never broaden Warehouse helpers or substitute Foundry/commercial scope.
Certificate/private endpoint details remain outside source and responses.

Clock, deadline/cancellation signal, correlation UUID source and bounded
diagnostic sink are injected too. A mock-only permit is a guardrail, not proof
that a collaborator cannot access a network. Qualified production identity,
policy, delegation, read, audit, opaque-state and independent fence collaborators
do not exist by virtue of these protocols or mock acceptance.

### 12.4 Required order and fail-closed delivery

1. Outer HTTP guard validates protected transport/Host/Origin and bounded syntax
   without resource lookup; reject identity/grant/mock headers, cookie/query
   tokens and untrusted forwarded-header assertions. Verify exactly one bearer.
2. Load current policy from the verified subject; admit the closed operation.
   Resolve any continuation's protected state/bindings after authentication,
   never treat possession as admission. Check independent authority and require
   an acknowledged audit attempt.
3. Acquire the request-local certificate-OBO lease, then open the synthetic
   snapshot. **No read-factory call before successful authentication,
   operation admission, authority, audit attempt and OBO.** Capabilities,
   schema and handle lists follow the same order, not a configuration probe.
4. Resolve descriptors at one checkpoint; admit every returned target and
   linked input before disclosing payload/refs. Validate schema/retained format,
   exact bytes/hashes, source declaration equalities (§6.2), lineage, selectors,
   current status and bounded output. Filter before cursor construction.
5. Buffer the entire wire result; recheck current policy, relevant publication,
   assignment, binding and dataset status, and captured authority. Require audit
   completion acknowledgement before success. Recheck freshness/expiry/deadline
   after that acknowledgement; audit may itself have raced revocation.
6. Close snapshot and lease on success, failure and cancellation; close each
   acquired resource exactly once. Discard success on cleanup failure. Before
   releasing the buffer, check deadline/expiry and current policy/authority
   again so changes during cleanup also suppress delivery. Authority's revision
   must cover relevant current-status changes, not merely generation equality.

Any deny, overflow, cancellation, mismatch or unavailable collaborator suppresses
the buffered success; no streaming, retries, automatic fresh page, rebind or
fixture/store/identity fallback. Final checks are application-side observations,
not an atomic transaction with HTTP delivery or proof against all concurrent
changes. Historical retired/withdrawn payload may be disclosed only when current
history/data policy explicitly permits and separate current status is truthful;
otherwise deny/410 as appropriate, never execute it.

### 12.5 Generation-bound opaque paging; no execution tokens

Only OpaqueCursor is issued in I3. Context/plan tokens from §6 and their
issuance/consumption are excluded, even when a read returns pin metadata.
The boundary constructs immutable internal state; only CursorProtector issues
or resolves its opaque transport form:

```text
PageState = {
  operation, canonical_route, normalized_query, limit,
  subject_binding, tenant_id, workspace_id, policy_epoch,
  store_generation, recorded_checkpoint,
  relevant_assignment_binding_status_fingerprint,
  last_admitted_stable_key, issued_at, expires_at
}
```

This is an internal bounded record, **not an extensible wire dictionary**.
Query fields/keys are typed per closed operation. State contains no assertion,
SQL credential, certificate/profile handle, grant list or hidden-target data.
Lifetime is at most five minutes and cannot exceed caller/lease validity at
issuance; cleanup ends the request lease, not current-admission requirements
on the next page. Each continuation obtains a new request-local lease.
Fixed checkpoint/keyset ordering follows §8.2; catalog/use-case handle pages
sort by their stable admitted IDs. No raw offsets, totals or latest restart.

Recheck subject/tenant/workspace/route, normalized query/limit, generation,
policy epoch and relevant status fingerprint on every continuation. Mutated,
expired, foreign-route/subject, stale generation/policy/status state is
409 `cursor-stale` or current admission denial, with no decoded state/detail.
Mixed cursor/query selectors are 422 `selector-invalid`. Never silently mint
a replacement first page. Scan at most **200 candidate descriptors/request**;
if a complete safe admitted page/continuation cannot be established within
that budget, return 503 `capacity-unavailable`. Do not truncate evidence,
explain hidden runs or return an empty page with only a continuation cursor.

Opacity/authenticity/tamper detection are requirements delegated to the injected
protector. Mock tamper/replay/expiry cases demonstrate call/validation behavior,
not token cryptographic strength. Hash validation likewise proves consistency
against supplied trusted artifacts only, not authentic storage, tamper-proof
history, independent audit durability or recovery completeness.

### 12.6 HTTP guard, safe failures and review boundary

`create_authenticated_router(enable_mock_contracts=False, dependencies=None)`
returns an **empty** APIRouter by default without resolving collaborators.
Enabling requires a complete explicit bundle and mock-only permit. No
module-level router/app, startup hook, CLI flag, launcher import/mount or
Uvicorn entry point. Tests alone construct an ephemeral app with docs disabled,
include the thirteen GET routes and wrap it with `AuthenticatedHttpGuard`.
The guard owns prefix-wide transport checks, buffering and error translation,
including routing/framework/unexpected failures; APIRouter dependencies alone
cannot protect otherwise unmatched responses. No existing app is wrapped.

Every enabled-prefix response, including 404/405/validation/internal failures,
carries `Cache-Control: no-store`, fresh canonical server `X-Correlation-ID`
and `X-Ontology-Contract: ontology-v1-proposed`. No wildcard CORS or
cross-origin preflight grant; protected HTTPS/Host/Origin checks use injected
ASGI transport facts, never request-selected settings or proxy trust.
No redirects, raw framework `detail`, HTML traceback or reflected correlation
string. Unsupported path is 404 `operation-unavailable`; unsupported method
on an allowlisted path is 405 `operation-unavailable`, with only `GET` in
`Allow`. Neither accesses a reader or discloses resource existence.

Use §9 Error exactly, with server-generated read request_id/correlation_id,
`outcome="not-applicable"`, `retryable=false`, required nullable detail and
bounded safe issues. Apply §9's 400/401/403/404/409/410/413/415/422/429/500/
502/503/504 mappings; no mutation uncertainty/receipt success in I3.
Malformed nonempty GET body is 400 `request-invalid` (413 if oversized);
unsupported supplied body encoding/media type is 415. Hidden targets are
ordinary 404/detail=null; admitted unavailable history may use only the lawful
typed bounded 410 gap/stub. Caller must be admitted before integrity detail;
corrupt collaborator output is fixed 502, not client field-error disclosure.
Audit failure is 503 `audit-unavailable`; missing/unresolved authority is
503 `authority-fenced`; deadline is 504 `deadline-exceeded`; unexpected or
unclassified cleanup failure is safe 500 `internal-error`.

Enforce 1 MiB decoded request and fully serialized response, 8 KiB Error,
256-character fixed messages, 20 safe issues and §3 safe-integer/UUID/hash/UTC
rules on both input and collaborator output. Use an injected clock for the
60-second total mock deadline and 15-second read-budget ceiling; these are
not measured SQL limits. Logs contain only server correlation/opaque safe IDs,
closed operations, fixed codes and bounded timings/counts without hidden
counts. Never raw tokens, oid, SQL/rows, profile, exception/validator values
or arbitrary request text. Admitted payload/prose is plain untrusted data,
not executable HTML/Markdown/SQL.

Planner independently reviews this contract; Backend/Frontend review the
bounded envelope/transport compatibility and Unit Tester owns independent
mock coverage. Contract authorship ran no tests and establishes no real JWT,
policy, OBO, cursor cryptography, TLS, SQL permission/locking, durable audit,
recovery or customer-isolation qualification. Only this file changes; preserve
unrelated untracked work. No implementation/tests/commits/live operations.

**HANDOFF:** Planner: independently review the §12 additions and status
reconciliation; no Architect self-review. After contract review, hand the
bounded plan/contracts to Backend Dev and independent Unit Tester, with
Frontend read-only compatibility review. Runtime mounting, real collaborators,
SQL integration and all human/live gates remain outside I3.

## 13. Bounded offline I4: INTERNAL LIBRARY contract only

### 13.1 Disposition, authority and closed scope

**Plan verdict: APPROVED.** Architect independently reviewed the corrected
current I4 section of `docs/plan.md`, including I4-G0, its six proposed files,
phase-specific proofs and final-delivery invariant. Preparation no longer
requires evidence closure or quantity validation. This verdict reviews
Planner's plan, **not this Architect-authored §13**; §13 awaits independent
Planner and Backend review.

The user explicitly approves the existing synthetic operational contract and
Supplier→Part→Program **2026-12-01, baseline quantity 2 → corrected 3**
offline oracle for this slice only. This is neither live nor domain-wide policy
approval. Earlier pending-I4/oracle statements in this document's historical
context do not override that approval. Supplied merged I1/I2/I3 dispositions
are not I4 implementation or test results.

This section narrows §§6.1–6.4 and 9 to manually constructed, default-disabled,
in-process Python contracts. It adds **no HTTP path/method/status, router,
Pydantic runtime model, application mount, launcher flag or UI**. In particular,
§6.4's future POST routes remain proposals; I3's thirteen-GET allowlist and
`registered_tools=[]` remain unchanged. HTTP authentication, headers, CORS and
token requirements are not implemented or simulated as deployed security here.
There is no network, SQL driver, auth/credential integration, model/SDK,
runtime/hosted change, DDL/schema execution, migration, mutation or new domain.

Only the following future implementation boundary is approved by the plan:

| Owner | New files / responsibility |
|---|---|
| Backend | `ontology/dependency_resolution.py`: immutable pin/proof/context/plan records and pure phase-aware verification. |
| Backend | `ontology/dependency_execution.py`: disabled settings, explicit mock-only dependencies/permit, orchestration, bounded validated results and safe failures. |
| Backend | `ontology/adapters/synthetic_dependency_sql.py`: separate driver-free reader over injected I2-shaped synthetic SQL sessions. |
| Independent Unit Tester | `ontology/contracts/test_dependency_resolution.py`, `ontology/contracts/test_dependency_execution.py`, `ontology/adapters/test_synthetic_dependency_sql.py`. |

These are proposed files, not a claim of implementation or a fresh checkout
inventory. Preserve unrelated work and stop on collisions. Existing modules,
schemas, storage capabilities, dependencies/extras and fixtures are read-only.
If these boundaries cannot meet the contract, return the concrete gap for
review; do not extend a capability or silently add a shared-file change.
No new architectural decision supersedes ADRs 0001–0005: the chosen separate
offline reader retains their proposed boundaries. Reusing the fixture executor,
live delegated Gold connector or historical inspector as execution authority
is rejected because none proves this exact current managed selection.

### 13.2 Internal records and call contract

The following is **schema notation, not executable code or wire DTOs**.
Use strict immutable/detached records, forbid unknown fields, copy nested
mutable inputs, enforce §3 canonical identifiers/safe integers/hash rules and
retained I1 schema limits. I1 supports UTC microseconds only; do not silently
accept a seventh fractional digit or coerce strings/bools into quantities.

```text
DependencyExecutionSettings = {enabled: StrictBool = false}
DependencyPin = {catalog_pin: CatalogPin, bound_dataset: BoundDataset}
ProofPhase = metadata | execution | final-delivery
PayloadValidation = not-performed | complete-selected-group-validated
DependencyClaims = {
  purpose: source-context | dependency-plan,
  subject_binding: protected opaque binding,
  tenant_uid: UUID, workspace_uid: UUID, policy_epoch: protected revision,
  issued_at: UtcInstant, expires_at: UtcInstant
}
SourceContext = {
  pin: DependencyPin, semantics: SourceSemantics,
  context_fingerprint: Hash, claims: DependencyClaims,
  stamp: Stamp, payload_validation: not-performed
}
PreparedDependencyPlan = {
  operation: supplier_dependencies, source_id: Id, supplier_id: SupplierId,
  expected_pin: DependencyPin, context_fingerprint: Hash,
  fingerprint_domain: ontology-dependency-plan-v1,
  plan_fingerprint: Hash, claims: DependencyClaims,
  stamp: Stamp, payload_validation: not-performed
}
ResolutionProof = metadata proof (§13.3) |
                  complete selected execution proof (§13.4)
```

These names are local to §13: the internal `PreparedDependencyPlan` is **not**
§6.4's wire object or a compatibility alias. No `context_token`, `plan_token`,
bearer assertion, secret or production token protection is introduced.
Claims are an injected in-process mock binding, not authenticated identity,
a transferable capability or permission by possession. Trusted construction/
comparison must reject fabricated or altered records; fingerprints alone
are not a signature. The mock permit binds this offline purpose/registration
and cannot authorize a live client.

`DependencyExecutionDependencies` explicitly injects the protected registry,
profile/exact allowlist, synthetic reader, current authority, audit, retained
validators, clock and cancellation/deadline collaborators. No environment,
filesystem, credentials or implicit policy lookup. Disabled construction
makes **zero collaborator calls**, including profile/client probing; disabled
operations return `operation-unavailable` without reads. Enabled construction
requires the complete explicit mock-only bundle; no real-mode option exists.

| Separate Python call on `DependencyExecutionService` | Input / result contract |
|---|---|
| `discover_sources` | Explicit use-case handle and trusted call context → bounded admitted source offers/current catalog pin/stamp, no rows. At most eight registered offers; empty is valid. Never auto-select even a sole source. |
| `get_semantic_context` | Explicit previously offered source identity/use case → admitted released semantics and binding availability; `SourceContext` only for a currently valid compatible bound selection and admitted execution context. Otherwise metadata-only semantics may be returned with no executable context. |
| `prepare_dependency_plan` | Detached inspected context, exact expected pin, operation/source/supplier → detached `PreparedDependencyPlan`; metadata proof only. No raw question, mapping, SQL, date selector, grants or program list. |
| `execute_query_plan` | Exact detached prepared plan after explicit local review, trusted current call context/cancellation → buffered internal dependency result or safe failure; no execute-on-prepare or automatic retry. |

Caller-facing arguments never supply subject, policy, authority status, registry
entries or proof phase. `DependencyAuthority.capture/recheck` owns independent
current admission, subject/epoch/generation/watermark/fence and relevant status
revisions. `DependencyReader.resolve_current/read_evidence/recheck_current`
owns exact persisted resolution and bounded reads, never permission issuance.
`DependencyReadAudit.attempt/complete` must succeed at the required boundaries.
Audit/authority ports are mock contracts, not actual identity/durable services.
Reader sessions are request-local, not carried inside plans or contexts.

Source identity must agree with the exact protected registration:
`quartermaster-gold`, logical object `dbo.qm_gold_exposure_evidence`,
operation `supplier_dependencies`, exact source/tenant/workspace UUIDs and
released mappings. That object is **logical evidence provenance**, not the
physical table queried by I4. Only the registered compatible five definitions
and six-record canonical group are supported. Use `LocalCatalog`'s detached
`from_published_document`/`describe_source` after release and metadata checks,
then compatible pure `dependency_plan`/`checked_projection` validation.
Reject unsupported/composite mappings not supported by this executor rather
than weakening those helpers; preserve complete typed keys in the group proof.
Do not invoke the fixture result wrapper or change `local_tools.py`.

Use §6.4's exact context/plan fingerprint domains, input field names,
canonical serialization and sorted unique contract references, recomputed in
trusted code. `DependencyPin` has the same canonical field structure as
ExecutionPin. Claims separately bind purpose/subject/tenant/workspace/epoch/
expiry; lifetime is at most five minutes and no later than context/admission
validity. Local review displays the exact prepared values, reads no rows and
creates no persistent authority. It is an explicit caller workflow requirement,
**not server-proven human review**; a boolean or detached plan is never trusted
permission. Any argument/source/pin change needs fresh preparation and review.

### 13.3 Metadata-only resolution and preparation

Discovery, source context and preparation may read only currently admitted
release/declaration, assignment/binding, manifest/member-reference, retained
contract, available lineage-reference and current status/fence metadata.
Preparation additionally checks current program/data eligibility without
reading data; metadata admission alone never confers execution eligibility.

Verify canonical release bytes/hash/domain against the trusted retained catalog
validator and protected registry. Resolve exact use-case/catalog/source UUIDs
and logical IDs, assignment/publication/binding revisions, active publication,
sealed/nonwithdrawn dataset, Dataset/SourceSnapshot UIDs and both manifests.
Recompute both manifest hashes from their bounded metadata; validate selected
member references and contract UID/version/schema hashes. Check all §6.2
equalities against canonical released declarations, specifically:

* `binding.release = assignment.release = Dataset.release`;
* all binding/Dataset/Snapshot/released-source identities agree;
* `Dataset.snapshot_uid = SourceSnapshot.snapshot_uid`;
* snapshot date is **2026-12-01**, dataset version
  **quartermaster-starter-v1**, calculation version **direct-dependency-v1**,
  equal to the exact released source declarations.

Include admitted available ingest/calculation/input-manifest references,
retained format/hash identities, captured stamp, publication/dataset/status
revisions, subject/policy epoch, generation, independent authority watermark
and clear fence. A reference/hash proves declared selection only.
Check current admission/status and deadline through audit/session cleanup
before returning context or plan, including the post-cleanup authority check.

Every context/preparation result explicitly reports
`payload_validation=not-performed` (**payload not validated**). Quantity
agreement, typed-key payload agreement, effective-segment coverage and evidence
input closure remain unverified. Missing metadata/reference availability
stays explicit and cannot be promoted to proof of execution compatibility.
**No `GroupHistory.group_bytes`, record/segment payload bytes, evidence rows,
preloaded group cache or embedded operational payload is read to prepare a
plan.** Do not fetch a canonical group and call it a metadata projection.
Partial preparation proof cannot satisfy execution even if every hash matches.

### 13.4 Separately reviewed execution and final delivery

Trusted orchestration selects the proof phase; callers cannot request a
metadata downgrade. Required order is:

1. Validate operation, source, supplier grammar, detached plan provenance/
   purpose/expiry/subject, full pin and recomputed fingerprints. Capture and
   check current independent metadata/source/provenance **and program/data**
   admission/fence. Empty or missing program scope is denial before any
   evidence/group-payload query; malformed/foreign/unprepared plans also fail
   before that query.
2. Record required read attempt; resolve the exact **current** selection.
   Repeat §13.3 checks freshly. Only now load the bounded complete selected
   six-record canonical group, not current record heads or another dataset.
3. Reuse unchanged `OperationalValidator` with trusted retained schemas on the
   complete group: release/contracts, all records and typed keys, full selected
   timelines/segments and payloads, endpoints, input links, manifests, ingest/
   calculation and change/provenance material. Recompute retained hashes and
   cross-check persisted projections, exact membership and current pin.
   Validate effective coverage at the registered synthetic oracle instant
   `2026-12-01T12:00:00Z`; no request-selected historical instant or inferred
   generic date-to-validity rule. Validate quantity agreement between `requires`
   and direct-dependency evidence, exact selected input revisions/segments,
   input-manifest closure and calculation UID/code hash; never current-head
   lineage. This is the first full payload proof, not a preparation assertion.
4. Read/project only bounded authorized matching evidence. Recheck all returned
   scope, supplier, synthetic ID/type/null/property facts, positive exact
   integer quantity, fixed date/versions, `IsSynthetic=true`,
   `ScheduleImpactCalculated=false`, registered source/object and exact
   record/revision/segment lineage against the validated selected group.
   Collapse identical duplicates only under the released registered rule;
   conflicting facts/identities invalidate the whole result.
5. Before delivery repeat **full selected-payload verification**, connection
   to returned evidence, and fresh current resolution/admission/status/fence
   checks. Retained immutable selected bytes may be revalidated without another
   evidence fetch; cached authority/status may not. Complete mandatory audit,
   roll back/close every request-local session, then perform a final independent
   authority/current-status recheck **after cleanup and before releasing the
   buffered output**. Keep status/revision coverage through audit and cleanup,
   not merely up to the evidence read. Failure anywhere suppresses all output.

The full proof must distinguish metadata-only and complete selected-group
validation structurally; neither a phase label nor an asserted hash/boolean is
sufficient. Current checks re-read release bytes/declarations, assignment,
publication, exact binding and dataset status, not just a generation/fingerprint.
Post-cleanup checks must use an independent explicitly injected authority
capable of attesting the covered current state; a closed session or its cached
snapshot cannot supply them. If that guarantee is unavailable, fail closed.
These mocks demonstrate ordering, not distributed live revocation guarantees.

Revocation, unassignment, retirement, unbind/rebind, withdrawal, assignment
away-and-back, changed policy/generation/watermark/fence, cancellation, expiry,
missing proof, audit failure or cleanup failure invalidates the plan/result.
There is no refresh-and-retry, latest/default selection, replacement source,
historical execution or fixture fallback. Read rollback/close does not establish
a mutation receipt, rollback outcome or recovery claim.

### 13.5 Separate adapter over actual I2 canonical storage

`SyntheticDependencySqlReader` uses only explicitly injected
`SyntheticSqlClient`/`SqlSession` and protected `GovernmentDatabaseProfile`
with exact host/database allowlist from `adapters/sql_profile.py`.
Retain explicit Government authority/scope/TLS fields without credentials or
network implementation. Static bounded parameterized **SELECTs only**;
no DML/DDL, stored mutation, autocommit, connector or credential helper.
All opened sessions roll back and close on success/failure/cancellation,
including failed proof/audit/rechecks; cleanup errors are not swallowed.

The implemented I2 projection inventory in `sql_repository.py`, not the fuller
proposed architecture table schema, is the physical read authority. Examples:
`Release.canonical_bytes`, `ReleaseSource.declaration_bytes`,
`RecordContract.contract_bytes`, `SourceSnapshot.snapshot_bytes`,
`Dataset.dataset_bytes`, `DatasetRecord`/`DatasetMember`,
`RecordRevision.record_bytes`, `RecordSegment.segment_bytes`,
`GroupHistory.group_bytes`, and existing provenance/status projections.
I2 does **not** persist scalar `SupplierId`, `ProgramId`, `BOMQuantity`,
`AsOfDate` or Gold rows. Never invent these columns, query the live Gold object
or silently substitute a new view/schema.

Constrain exact dataset/member revision/segment, supplier, fixed date and trusted
program scope **in the synthetic storage selection before payload delivery**,
using static predicates over the existing canonical representation where
necessary. JSON extraction/projection, if needed, uses only fixed registered
paths and actual persisted encodings; values remain parameters, never SQL or
path interpolation. This is bounded canonical storage selection, not arbitrary
business joins. Do not fetch all groups/rows and filter unauthorized payloads
in Python. Complete closure loads must independently admit every included input;
a permitted program cannot unlock a multi-program payload. If a safe bounded
complete admitted group cannot be selected with existing projections, return
unsupported/unavailable and bring the concrete gap back to review.

Fetch at most **201 evidence rows** as a **200-row** overflow sentinel and at
most **16 evidence columns** in the registered logical projection. The 201st
row, 17th column, projection drift or unbounded allocation fails the whole
result **before deduplication**, never truncates. A binary group envelope does
not evade logical row/column limits. Metadata/group loads independently retain
I1/I2 limits: 1 MiB per canonical value, six records per supported group,
at most 64 retained groups/8 MiB history allocation where history is needed;
no unbounded `fetchall` then slice. Enforce 1 MiB bounded input/output,
15-second per-read ceiling and 60-second total mock deadline with injected
clock/cancellation, without claiming measured SQL capacities.

`delegated_sql.py` provides only the scope/bounds/recheck design pattern:
do not import/invoke its live `DelegatedSqlEvidence`/identity/driver path.
`SqlHistoryRepository.inspect` remains inspection-only; do not promote its
output, call private mutation transaction methods, change `SUPPORTED_OPERATIONS`
or reuse I3's in-memory reader as a SQL execution bridge.

### 13.6 Results, gaps, outcomes and review handoff

Internal successful results carry a fixed **offline synthetic I4** mode
(never `offline-fixture` or authenticated/live), operation/supplier,
exact pin/stamp, answered programs/parts and bounded evidence, plus:

* exact record UID/revision/stored segment number and validated quantity;
* source/object identity, snapshot/date/manifest, dataset/manifest/version,
  ingest and calculation UID/version/code-hash/input-manifest provenance;
* retained origin, history completeness, admitted bounded gaps and limitations.

Quantity remains inspectable in the internal validated proof/result for the
oracle; this adds **no member to §6.4's `DependencyEvidenceRef` wire schema**.
Preserve `mock-import` and inspection-only origin annotations in retained
canonical artifacts; an internal successful execution does not rewrite those
artifacts into authenticated facts. Expose provenance/gaps only when currently
admitted, no hidden counts/totals, subjects, grants or profile details.
Baseline-only/partial history is not fabricated as complete. Nonessential
historical gaps may accompany a valid selected proof; missing required selected
payload/closure is unavailable, never an empty no-match success.

Distinct internal outcomes (not HTTP statuses) are:

| Outcome | Meaning / fixed safe code family |
|---|---|
| `answered` | Complete valid scoped selected evidence; all final checks passed. |
| `no_matching_authorized_evidence` | Retained overall contract outcome, **unsupported by this I4 adapter** under the user-approved narrowing in §13.7; not emitted for zero selected groups or empty rows. |
| `access_denied` | `scope-denied`/`resource-unavailable`; do not disclose hidden target existence. |
| `unsupported` | `operation-unavailable`/`contract-unsupported`; never repair/broaden mappings. |
| `stale_conflict` | `pin-conflict`/`binding-conflict`/`store-generation-conflict`; no retry. |
| `evidence_unavailable` | `selection-unproven`/`history-unavailable`/`effective-state-unavailable`; selection cannot be proven or required payload/lineage is unavailable. Not verified absence. |
| `invalid_evidence` | `evidence-invalid`/`integrity-mismatch`; persisted declarations/facts/closure mismatch. |
| `capacity_exceeded` | `request-too-large`/`capacity-unavailable`; no partial result. |
| `backend_failure` | `storage-unavailable`/`audit-unavailable`/`authority-fenced`/`internal-error`; buffered data suppressed. |
| `cancelled` / `deadline_exceeded` | Fixed cancellation/deadline code; cleanup and no late delivery. |
| `invalid_request` | `validation-failed`; strict submitted argument/record rejection, not stored-evidence disclosure. |

Use a bounded failure record with safe generated correlation ID, fixed code and
message, no raw collaborator exception, SQL, rows or secrets. Admission denial
takes precedence over integrity disclosure. Diagnostic/audit sinks receive only
approved opaque IDs/hashes/closed operations/codes and bounded safe timings/
counts, never payloads, raw SQL, questions, credentials, policy lists or hidden
counts. Missing required audit/authority/configuration fails closed; no HTTP
error wrapper or auth credential integration is added.

The approved oracle uses `synthetic_scenario`, independently arranged existing
I1/I2 mock release/binding fixtures and transactional checkpoints **10/25**:
exact D1/S1 selection returns quantity **2** at the fixed noon instant; corrected
D2/S2 returns **3** only after explicit binding revision and new preparation/
review. Merely storing a correction selects nothing. The old plan fails after
rebind, including away-and-back; admitted old checkpoint inspection remains 2
and never authorizes execution. Changed released date/version declarations need
new release, assignment and matching binding, never relabeling.

No commands, tests, code, commits or independent review of §13 were performed
by its author. Independent Planner and Backend review must establish contract
scope/feasibility before implementation; inability to satisfy existing-I2
selection or post-cleanup authority proof is a stop-and-report gap, not approval
to expand scope. Independent Unit Tester owns future adversarial phase/order,
oracle, scope, bounds, gap/provenance and late-failure evidence. Nothing here
qualifies real authentication/OBO, SQL semantics/locking, audit durability,
live revocation, recovery, production policy or customer isolation.

### 13.7 User-approved narrowing and required conformance corrections

**Amendment status: Architect-authored; pending independent Planner and Backend
review.** The user explicitly approved the recommended narrowing after the
supplier-filtered selection gap was reported: continue the verified fixed-date
baseline-2 → corrected-3 offline oracle; unproven selection means **unable to
determine**, never “no dependencies found.” This subsection controls any
conflicting empty-result interpretation above. It does not approve the
concurrently revised Planner plan or claim implementation conformance.

#### Narrowed outcome, not a fabricated absence proof

The overall contract retains `no_matching_authorized_evidence` for separately
scoped implementations able to prove it. **This adapter does not support or emit
that outcome.** Metadata manifests, identities, counts, hashes, predicates or
`NOT EXISTS` do not substitute for full selected payload/quantity/effective-
segment/input-closure validation. There is no existing persisted validation or
absence attestation, and this amendment invents none.

* Zero groups from the supplier-filtered, scope-safe storage selection yield
  `outcome=evidence_unavailable`, fixed code `selection-unproven`, with bounded
  safe message **“Unable to determine dependencies from the approved selection.”**
  This does not distinguish absent supplier, missing/corrupt group or
  inaccessible closure, confirm nonexistence, or disclose hidden scope.
* Independently established current denial, stale pin or safely admitted
  integrity failure retains its existing distinct outcome; do not erase those
  findings merely because a later selection is empty. Error precedence still
  prevents integrity/existence disclosure to an unadmitted caller.
* After a complete valid matching selected-group proof establishes expected
  evidence, an empty/missing evidence projection is invalid/unavailable evidence
  as established by the admitted checks, **not successful no-match**.
* Successful results in this adapter are `answered` only, with the verified
  matching supplier and quantity. Failure records contain no empty answer
  disguised as successful evidence.

Do not fetch another supplier's payload to enable the old empty-result branch,
relax the supplier predicate, select a different group, or add storage,
materialized proof, validation receipt or new capability. Genuine no-match
support remains separately scoped. No SQL/Gold/runtime integration is added.

#### Execution-only retained history and physical closure

The complete proof in §§13.4–13.5 includes a bounded **retained `HistoryState`**,
not just the selected correction's self-consistent group and ChangeSet.
Load required retained predecessors only after reviewed execution and current
data/provenance/history admission. Metadata preparation still reads **zero**
group, record, segment, historical envelope or evidence payloads.

1. Reuse unchanged `operational_history.validate_history` over the required
   admitted canonical retained sequence through the selected group. Establish
   baseline record revision **1** and null initial `previous_hash`; validate
   each correction's prior/correction revision links, stable qualified
   identities/contracts and transition rules against the actual predecessor.
   The selected group must be the exact bound dataset/member selection, not an
   inferred current head. Predecessors use their own exact historical manifests
   and selected revisions/segments, not the current dataset's membership.
2. Verify `previous_hash` against the preceding retained group's `change_hash`,
   strictly increasing recorded checkpoints and nondecreasing recorded times.
   Global checkpoints need **not** be consecutive: 10 then 25 is valid.
   Cross-check generation, group/source/release identities, request hashes,
   snapshot/dataset/calculation lineage and canonical bytes for every required
   group. No unexplained missing transition is repaired by matching labels.
3. Cross-check full physical closure for every required retained group:
   managed identities, record revisions and segment bytes, endpoints,
   evidence input links, contracts, snapshots/datasets and their membership,
   ingest/calculation provenance and the corresponding ChangeSet envelope.
   Verify envelope canonical bytes/hash, group linkage, registered namespace/
   use-case/binding selection and applicable expected-revision relationships.
   Neither a selected envelope nor its self-recomputed hash proves predecessor
   continuity by itself.
4. Verify applicable audit predecessor/hash continuity against actual retained,
   currently admitted references. The group-local `previous_hash` chain and
   global `previous_audit_hash` chain are distinct: do not equate them, assume
   adjacent group changes are adjacent global changes, or claim a complete
   global chain from a group-local subset. Required cross-group references need
   their own safe admitted proof; this grants no broader payload read. A required
   link that cannot safely be verified is a stop/unavailable condition.
5. Preserve truthful bounded `HistoryStatus` completeness/gaps. An annotation
   cannot excuse a missing required baseline/predecessor or replace validation.
   Required history missing, corrupt or inaccessible fails closed under the
   appropriate safe denial/unavailable/integrity outcome. Nonessential gaps
   remain explicit, never promoted to complete history.

Apply the **64-group/8-MiB** retained-history allocation limits and existing
per-value/proof bounds during bounded retrieval, not after unbounded loading;
each canonical value remains at most 1 MiB. No partial sequence or truncated
proof is successful. Independently admit every historical payload/input before
retrieval; a presently admitted program does not unlock other programs' history.
If existing projections cannot provide the required proof within these bounds,
report the concrete gap without changing storage or weakening the validator.

At final delivery repeat full retained-history/selected-group/physical-envelope
proof validation and its connection to returned evidence. Immutable retained
bytes may be reused, but current admission, policy, authority watermark/fence,
release/assignment/binding/dataset status and revisions must be freshly covered
through audit and rollback/close, including independent post-cleanup recheck.
Any late failure suppresses the entire buffered answer.

#### Scope-safe pre-read role and identity gate

**Before returning any group/history payload from storage**, establish all six
distinct protected registered roles: supplier, part, program, supplies,
requires and direct-dependency. Resolve roles through the protected definition/
contract registration and persisted canonical managed identity/kind/definition/
evidence-kind information, cross-checked with exact dataset membership and
record revision. Require six distinct record identities and exactly one of
each registered role. Envelope role labels alone are not scope authority.

The pre-read gate must cross-check envelope claims against those persisted
canonical identities and exact record/segment representations. Apply supplier,
fixed-date and all-required-program predicates according to those independently
established roles to **every** included timeline/input, including predecessors.
Relabeling a program record as a part must reject before any containing
operational payload is returned, not merely fail `OperationalValidator` later.
Fail closed on absent, ambiguous, duplicated or mismatched identities.

This gate uses only actual I2 projections and fixed registered paths with bound
values. It is not a new identity/permission service or persisted validation
attestation. Pre-read admission is necessary but does **not** validate quantity,
typed-key agreement, effective segments or input closure; full pure validation
after admitted retrieval remains mandatory. Neither phase substitutes for the
other. No unauthorized payload may be fetched and then filtered in Python.

#### Canonical encoding, issuance bounds and safe classification

* Retain I2's canonical ASCII-escaped UTF-8 bytes exactly. SQL JSON functions
  returning `nvarchar` must convert through `varchar` **before** binary comparison
  with these bytes; direct `nvarchar`→binary yields UTF-16 and is not equivalent.
  Compare actual canonical representations without trimming, normalization,
  reordering, re-encoding requests or changing persisted I2 data. Unsupported
  encodings/representations fail closed; this specifies no driver execution
  or target SQL qualification.
* Bound in-process context/plan issuance tables. Reclaim expired entries using
  the injected clock before enforcing capacity, without renewing expiry,
  recreating authority, silently reissuing plans or evicting valid entries to
  avoid a capacity failure. Submitted expired/removed records still fail closed;
  capacity exhaustion remains a distinct fixed safe failure. Reclamation loads
  no evidence and does nothing during disabled construction.
* Expected incompatibility from the reused pure semantic/mapping helper,
  including its unsupported-mapping `ValueError`, maps at that known boundary
  to fixed `unsupported` / `contract-unsupported`, not an unclassified backend
  failure. Do not expose exception text, blanket-classify arbitrary `ValueError`
  as unsupported, or relabel corrupt persisted evidence as a caller mistake.

No code, tests, validation commands, commits or live actions accompany this
amendment. Earlier conformance findings are not closed by specification text.

**HANDOFF:** Planner and Backend: independently review §13.7 and its §13.6
outcome reconciliation before implementation resumes. Architect will separately
review Planner's revised plan, not this Architect-authored amendment. Backend
must preserve zero-payload preparation, narrowed unproven-selection behavior,
pre-read scope safety and execution/final retained-history proof within existing
I2 storage; any remaining feasibility gap returns for review, not scope expansion.

## 14. Bounded offline I5: client and internal fixture-harness contract

**Status: Architect-authored proposal; pending independent Planner and Frontend
Dev review.** Architect **APPROVED** the bounded I5 plan's technical scope, not
this section. Separately supplied baseline verification establishes #56 merged
to main at `35ba66f09a2543cc5b26e91352017793f2bbff39`
(`2026-12-14T01:37:46Z`), with seven PR and nine merge checks PASS.
The local I4 branch remains `b711933` (the merge's second parent); cached
origin/main at `8db4abb` is stale, not the merged baseline. Ten unrelated files
were reported preserved. These are supplied verification results, not checks
performed by this author; no new user baseline decision is required.
Historical pending wording in §§12–13 is not a new activation or approval gate.

### 14.1 Authority, isolation and component boundary

This section specifies **offline synthetic initialization and read-only
inspection only**. It specializes §12's thirteen-read vocabulary for an
in-memory TypeScript client, not an HTTP deployment. No application, test,
command, install, commit or live action accompanies this specification.
Existing decisions in ADRs 0001–0005 retain their individual dispositions;
this narrower client contract adopts no additional persistence/security policy.

Observed implementation boundaries:

* `ontology/web/src/main.tsx` mounts `App`; `api.ts` uses fetch, `X-Demo-Actor`,
  legacy envelopes and `X-Ontology-Mode: local-test-identities`. Keep that client
  and all existing actor/authoring/assignment/question/planning/tool components
  unchanged. Do not reuse `request`, `useApi`, legacy pins or their error class.
* `api/authenticated_contract.py` contains strict I3 DTOs; `authenticated_http.py`
  has thirteen GET patterns and an empty default router. Existing Python HTTP
  tests alone construct an ephemeral guarded ASGI application with injected
  synthetic collaborators. That harness is **not a browser-accessible server**.
* I4 is a separate driver-free internal Python library. Neither its execution
  records nor I2 repository inspection is an I5 transport or HTTP service.
* Existing Playwright runs tests under `ontology/web/tests/`, builds with the
  existing TypeScript/Vite tooling, and owns loopback 8772 through the existing
  legacy launcher. It can run pure imported TypeScript client/fixture checks
  and explicit offline-entry browser cases without configuration/dependency
  changes. In I5 that server supplies static assets only; its legacy API remains
  available for legacy regression cases, never called by the I5 client.

Entry is initial document load at `/?workspace=offline-i5`. Absent/empty
workspace retains the existing legacy entry; any other nonempty value, or
duplicate workspace values, produces a fixed unsupported-mode notice with no
workspace mounted. There is no in-app mode switch, legacy-navigation link,
session bridge or automatic downgrade. `scenario` is interpreted only after
the explicit I5 mode is admitted, once at initialization; duplicate/unknown/
empty supplied values fail closed, while absence selects `baseline`.

Components and flow:

```text
main.tsx: explicit initial-load mode branch
  -> I5Workspace: selection/state epochs, read-only escaped-text panels
     -> i5Client: closed typed intents, strict byte/envelope/context validation
        -> i5Fixtures: detached in-memory synthetic response scripts
```

`i5Client.ts`, `i5Fixtures.ts` and `I5Workspace.tsx` are new proposed modules,
subject to the independent collision check; only small entry/scoped-style
integration is needed. No new diagram, routing library, global store, parser
dependency, manifest, launcher or shared legacy hook is needed. UI Designer
subsequently owns `docs/ui-spec.md` under the caller's requested deliverable
path; reconcile the plan's alternative UI-spec filename before that handoff.

There is **no Backend implementation task in this design**: TypeScript
fixture response descriptions are not a Python factory/repository/ASGI adapter.
If independent review finds a test-only Backend adapter/harness necessary,
stop and obtain a separately Planner-scoped, Backend-authored task and review
before using it. Never solve a fixture gap by mounting the authenticated router
in `app.py`, adding a launcher flag, weakening bearer checks or forwarding to
the existing Python test harness.

### 14.2 Closed typed client protocol and consumed DTO matrix

The following is interface notation, not executable application code.
All records are readonly/exact; `?` alone means optional. Required nullable
wire members stay required. Callers cannot supply raw paths/query strings,
methods, headers, body, origin, actor, identity or transport options.

```text
InspectionSelector = {kind: "current"} |
  {kind: "checkpoint", store_generation: UUID, checkpoint: Checkpoint}
FirstPageSelector = {kind: "first", selection: InspectionSelector,
                     limit: StrictInt[1..100]}
ContinuationSelector = {kind: "continue", cursor: OpaqueCursor}
PageSelector = FirstPageSelector | ContinuationSelector
RecordSelector = {kind: "timeline", store_generation: UUID,
                  checkpoint: Checkpoint, effective_at: UtcInstant} |
  {kind: "dataset", store_generation: UUID, checkpoint: Checkpoint,
   effective_at: UtcInstant, dataset_uid: UUID, dataset_manifest_hash: Hash}
RequestScope = {session_epoch: SafeInteger>=0, context_epoch: SafeInteger>=0,
                request_epoch: SafeInteger>=0}
ContextHandle = opaque client-issued readonly handle
ReadTicket<K> = {scope: RequestScope, context: ContextHandle,
                 result: Promise[ReadOutcome<K>]}
I5FixtureTransport = {kind: "offline-i5-fixture",
  respond(validatedIntent, scope: RequestScope, signal: AbortSignal)
    -> Promise[FixtureEnvelope]}
FixtureEnvelope = {status: StrictInt, headers: list[[string,string]],
                   body: Uint8Array}
createI5Client({transport: I5FixtureTransport, runtime: I5Runtime})
  -> I5ReadClient
I5ReadClient.currentContext() -> ContextHandle
I5ReadClient.replaceContext(context_key: string) -> ContextHandle
I5ReadClient.resetSession() -> ContextHandle
I5ReadClient.isCurrent(context: ContextHandle) -> boolean
I5ReadClient.read<K>(intent: ReadIntent<K>, context: ContextHandle,
                     options?: {signal?: AbortSignal}) -> ReadTicket<K>
I5ReadClient.cancel(ticket: ReadTicket<unknown>) -> void
I5ReadClient.subscribe(listener: (ContextNotice) -> void)
  -> (() -> void)
I5ReadClient.dispose() -> void
ContextNotice = {context: ContextHandle|null,
                  reason: "context-replaced"|"session-reset"|"disposed"}
ReadOutcome<K> =
  {kind: "success", transport: "offline-i5-fixture", scope: RequestScope,
   correlation_id: UUID, value: ResultOf<K>} |
  {kind: "service-error", transport: "offline-i5-fixture", scope: RequestScope,
   status: StrictInt, error: I3Error} |
  {kind: "local-error", scope: RequestScope,
   code: "protocol-invalid"|"fixture-unavailable"|"cancelled"|
         "context-superseded"|"local-deadline"}
```

Transport instance identity is held internally, not a browser-supplied string.
**The client alone allocates all three epochs.** UI/test code supplies neither
RequestScope nor epoch values; the transport only receives a captured scope.
Construction starts session=1, context=1, request=0 with an empty context key.
Each read synchronously increments the lifetime request counter once and
returns its ticket before transport work/Promise completion; request numbers
never reset. replaceContext always increments context, including a same-key
fresh read action; resetSession increments session and context and clears the
key. Neither resets request. Keys are bounded canonical JSON strings (≤16 KiB)
of the full selection context in §14.5, not permissions, URLs or cursor storage.
Only handles issued by that client instance are accepted; matching numeric
fields or a copied object cannot forge a handle. Counters never wrap; exhaustion
closes the client with fixed local control-failure text, no transport call.

replaceContext/resetSession synchronously install the new handle, invalidate
and abort old pending work, clear client-owned continuation state, and notify
subscribers before returning. dispose installs no current handle and notifies
once after invalidation/abort. isCurrent checks instance/handle identity and
disposal, not caller-provided epoch equality. subscribe is non-replaying;
the UI obtains currentContext explicitly, and unsubscribe is idempotent.
Listeners clear affected view state only; no reentrant read/context changes
inside notification. Listener failure cannot prevent other listeners or abort/
settlement and never escapes as raw diagnostics. There is no implicit
notification from a transport field: the UI explicitly calls resetSession on
401/generation conflict and replaceContext for other context invalidations.

Outcome scope is captured by trusted client code, never read from JSON. A
superseded/cancelled outcome exposes no decoded value or old service error.
Local errors use fixed client-owned messages; they do not impersonate an HTTP
status, correlation UUID, service error or authentication result.

`ReadIntent<K>` is the discriminated union below: precisely the operation,
listed required IDs and selector; no other fields. All descriptions represent
logical GETs under `/ontology/v1`, with no request body. The client alone
constructs the canonical logical resource from validated, unmodified IDs.
Selectors translate exactly to §12.2 query names (not JSON sent over a socket).
`kind` is a client discriminator and is not a wire query field.

| Operation / required identity | Logical resource | Selector | ResultOf |
| --- | --- | --- | --- |
| `capabilities` / none | `/capabilities` | none | Capabilities |
| `catalog-schema` / `schema_version` | `/catalog-schema` | exact offered SmallString as `schema_version` | SchemaView |
| `catalogs` / none | `/catalogs` | PageSelector | Page[CatalogCapability] |
| `use-cases` / none | `/use-cases` | PageSelector | Page[UseCaseCapability] |
| `versions` / `catalog_id: Id` | `/catalogs/{id}/versions` | PageSelector | Page[VersionSummary] |
| `catalog` / `catalog_id: Id, catalog_version: Version128` | `/catalogs/{id}/versions/{v}` | InspectionSelector | CatalogView |
| `catalog-history` / same catalog/version | `/catalogs/{id}/versions/{v}/history` | PageSelector | Page[HistoryEvent] |
| `assignment` / `use_case_id: Id` | `/use-cases/{id}/assignment` | InspectionSelector | AssignmentView |
| `assignment-history` / same use case | `/use-cases/{id}/history` | PageSelector | Page[HistoryEvent] |
| `binding` / `use_case_id: Id, source_id: Id` | `/use-cases/{id}/sources/{source_id}/binding` | InspectionSelector | BindingView |
| `binding-history` / same use case/source | `/use-cases/{id}/sources/{source_id}/binding/history` | PageSelector | Page[HistoryEvent] |
| `record-history` / `record_uid: UUID` | `/records/{uid}/history` | PageSelector | Page[RecordRevisionSummary] |
| `record` / same record UID | `/records/{uid}` | RecordSelector, required | RecordView |

No identity, discovery, candidate, published convenience, receipt, mutation,
context/plan/token or tool intent is representable. `Version128` means existing
ASCII semver grammar plus the separate 128-character storage-admission bound,
not a changed catalog schema.

**Field/schema source of truth:** the named strict models and their nested
members in `api/authenticated_contract.py` are the implemented I3 wire shape;
§12 specializes the broader §§2–9 proposal. Client DTOs must translate those
models field-for-field, including the following closed decoder dependencies.
Do not take the broader S4 action/error union or legacy TypeScript types.

| Consumed model | Required nested decoder closure / special rule |
| --- | --- |
| Capabilities | Stamp, UUID; exact contract/mode; unique 1..8 schema versions; tools exactly `[]`. |
| SchemaView | schema_version, schema_hash, format_uid, `schema`, stamp, correlation_id; `schema` is the wire alias, never `schema_`. |
| CatalogCapability / UseCaseCapability | Id, Text; unique actions only `read`/`history`, 1..2 values. |
| VersionSummary / CatalogView | Lifecycle, ReleaseRef, Stamp, HistoryGap; CatalogView has **no body correlation_id**. Catalog document is bounded catalog JSON, not the legacy Catalog projection. |
| AssignmentView | CatalogPin or null, Stamp, UUID, Completeness; retain independent zero/positive assignment revision, state/current_state and required inspection flag. No invented `gaps` member. |
| BindingView | ExecutionPin or null, Stamp, UUID, Completeness; required nullable binding_uid and target, independent revision; inspection_only exactly true. No invented `gaps` member. |
| CatalogPin | all §6.1 generation/use-case/catalog/release IDs, version, assignment_revision, release_hash and hash_domain. |
| ExecutionPin | CatalogPin + BoundDataset, SourceDeclaration/SnapshotDeclaration and 1..16 unique ContractRef identities; not execution authority. |
| HistoryEvent | TargetRef tagged catalog-pin/execution-pin/record variants, nullable actor_ref/content_revision/prior_target/new_target, actual origin and time/checkpoint; inspection_only true. No `legacy_claim`. |
| RecordRevisionSummary | EffectiveRange list ≤2000, required nullable content_hash; true origin and completeness, not a RecordView. |
| RecordView | ReleaseRef, TypedKey, ReadOperationalSegment, Endpoint, InputLink, DatasetInspectionSelection or null, Stamp, HistoryGap; inspection_only true. |
| Page[T] | exact §8.2 envelope, ≤100 items and ≤20 gaps; all fields including nullable next_cursor required. |
| I3Error | Error/FieldIssue/HistoryUnavailableDetail and tagged unavailable stubs from the Python module; read outcome only `not-applicable`, retryable false. |

Enforce model validators as well as field presence/types: complete iff no gaps
for Page/CatalogView/RecordView; ordered nullable gap bounds; content_revision
null or ≤revision (null CatalogView requires a gap); assignment target/state/
UID/revision agreement; binding initial identity/revision/state and nested
target/source/use-case agreement. VersionSummary retains required nullable
release/content_revision. Published/retired catalog views need a release;
retired and historical catalog/assignment views are inspection-only.

Record variant requires exactly one definition_uid/evidence_kind consistent
with record_kind; typed keys have 1..32 ordered triples of unique property IDs,
only exact string/integer/boolean values and matching type tags. A successful
RecordView has a nonnull segment, available/upsert or tombstoned/tombstone with
matching payload nullability, ≤2 distinct endpoint directions and ≤200 unique
input-link identities. Keep stored segment_no. Effective intervals/ranges are
nonempty half-open intervals when bounded. Redacted/unavailable payloads require
410, never a successful RecordView.

Validate response resource identities against the intent, all nested version/
UUID/hash/date/UTC formats, pin generation against response generation, history
change_seq ≤ enclosing checkpoint, and unique page identities. For pages use
catalog_id, use_case_id, catalog_version, change_ref or
(record_uid,record_revision), respectively. Verify source snapshot/declaration/
version and release/pin equalities wherever both operands are supplied.
Do not infer missing source UUIDs from source names: catalog documents contain
source IDs, not protected registry UUIDs.

Catalog JSON Schema remains the catalog authority. Fixture SchemaView contains
the exact supported schema 1.0.0, unchanged, with its actual format/hash
declaration; catalog fixtures retain all required fields (including synthetic,
source adapter/authentication and governance members omitted by legacy UI
projections). Ship detached synthetic fixtures consistent with that schema and
the existing reference/key validator, not imports of Python test modules or
operational runtime code. Client checks the bounded fields it consumes using
that schema's definitions and guards every property access; arbitrary schema/
catalog/payload JSON remains inert data, not a second hand-maintained catalog
authority or a claim that the browser reran the Python validator.
Only explicitly supported schema 1.0.0 is consumed in I5; if it is not offered,
stop with a safe unsupported-format notice. Fetching that supported format is
protocol initialization, not selecting a catalog/version or operational target.
Other offered formats are inert text, never dynamically loaded validators.

### 14.3 Byte, header, error and rendering admission

The transport returns raw UTF-8 bytes, not pre-parsed objects. Reject before
render/exposure: >1 MiB success body, >8 KiB error body, invalid UTF-8/BOM,
duplicate JSON keys (including escape-equivalent keys), malformed/trailing
JSON, nonfinite numbers and unsafe integers. Use a bounded dependency-free JSON
tokenizer/decoder with object-key tracking **before** any ordinary JSON.parse;
a reviver cannot detect duplicate keys. Store object members without prototype
mutation; `__proto__` and similar payload keys are inert data.

I5-specific parser ceilings, not amendments to I3 storage/schema: container
depth ≤32 (root=1), total value/member-name tokens ≤65536, numeric token ≤128
ASCII bytes. Validate JSON numeric grammar and exact integral magnitude before
Number conversion; finite nonintegral payload numbers may be displayed as
numbers, but overflow, nonzero underflow-to-zero and integral values outside
±9007199254740991 fail closed. No revision/checkpoint/key coercion or precision
repair. Strings/arrays remain within the whole-body ceiling and their named
model limits; Python string limits count Unicode code points, not UTF-16 units.
UUID is lowercase canonical 8-4-4-4-12 hex; hash is 64 lowercase hex; Date is
real Gregorian YYYY-MM-DD. UtcInstant is real Gregorian UTC with literal Z and
0..7 fractional digits. Compare instants at that precision, not through
millisecond-rounded Date values. No trim/case-fold/date inference.

Envelope headers use case-insensitive names; reject duplicate names and
CR/LF/NUL. Bound header list to 16 entries/8 KiB total. Required:

* Content-Type `application/json`, optionally `; charset=utf-8`, no other media
  type/encoding. No compressed/binary/bodyless result or 204/redirect handling.
* Cache-Control exactly `no-store`.
* X-Ontology-Contract exactly `ontology-v1-proposed`.
* X-Correlation-ID canonical UUID, equal to body correlation_id wherever that
  member exists. CatalogView uses the header only; do not add a wire field.

The fixture emits only these four headers. Decoder additionally permits only
an exact safe Bearer `WWW-Authenticate: Bearer` on 401 and `Allow: GET` on 405;
all other headers, including legacy X-Ontology-Mode, cookies, redirect,
credentials and CORS grants, are invalid fixture protocol. These are local
fixture bounds, not a claim about a deployed proxy's full HTTP header set.

200 alone uses the intent's success decoder. Errors use the exact fixed
`ERRORS` code/status/message triples in `authenticated_contract.py`; 405
`operation-unavailable` is the explicit §12.6 transport exception to its 404
mapping, never a client-issued method. Do not broaden to §9's mutation-only
codes. Require request_id/correlation_id UUIDs, fixed message ≤256 characters,
≤20 issues, boolean issues_truncated, retryable=false and
outcome=not-applicable. I3 FieldIssue.path permits only `$unknown`,
`catalog_version` and bounded nonnegative integer indices, ≤16 components and
≤256 characters in compact ASCII-escaped JSON. No raw detail strings/lists.
Unknown code/message/status, malformed error or missing headers is
protocol-invalid, not a partly trusted service error.

Only a lawful 410 may carry required nullable typed detail: ≤5 gaps,
history-availability discriminator and admitted record/catalog stub or null.
Validate all detail fields, requested resource identity where supplied, gap
ranges and nullable revision/segment; never treat it as data or global absence.
No payload, key, invented digest or actor fields may occur. All other errors
require detail=null. Display fixed local labels for denied (403), unavailable/
existence-hidden (404), stale selection/cursor (409), history unavailable (410),
budget/capacity/deadline, audit/fence unavailable, authentication unavailable
(401; **not** a sign-in prompt), integrity failure and protocol failure.
No automatic retry, first-page restart, reauthentication or fixture fallback.

Keep the transport discriminator separate from wire mode:
`authenticated-synthetic-proposal` never produces “signed in” or verified
identity. Every panel, loading/error/empty/history state retains the visible
**“Offline synthetic fixture — not authenticated / no live connection”**
banner. Origins such as mock-import remain unmodified. Display revisions,
clocks, release/source/snapshot/dataset/calculation identities and nullable
unknowns separately; a source snapshot date is not an effective instant.
Quantity 2/3 may be fixture inspection text, never an executed I4 answer or
verified no-match demonstration.

Render only escaped text, including schema/payload keys, metadata, messages,
issues, gap codes and provenance. No HTML/Markdown, executable links or
automatic endpoint/input navigation. Bound visible data to one ≤100-item page
per resource; replace on continuation rather than accumulating pages.
Use bounded explicit expansion for JSON: ≤100 visible members/elements per
expanded container, ≤1000 visible scalar rows and ≤2000 code points per text
fragment, with explicit local next-fragment/member controls and a “display
window” label. Do not call local clipping a server history gap or hide supplied
completeness. Keep the fully validated bounded value only for the active view;
never dump a 1 MiB JSON string into the DOM. Cursors never appear in text,
URL/history, DOM attributes, errors, traces or logs.

### 14.4 Explicit selection and reachable minimum read flows

1. **Initialize:** capabilities → exact supported schema → first admitted
   catalog page → first admitted use-case page. Serial calls, at most four;
   stop on failure. Different resources can capture different checkpoints;
   show their stamps independently and require one generation throughout.
   No catalog/version/use-case/source/record/dataset/temporal choice is set,
   even for singleton or empty lists. Empty admitted handles remain empty.
2. **Catalog:** explicit admitted catalog selection enables first version page;
   explicit offered version selection enables its current view, labeled
   Current inspection. Selecting History explicitly fetches its history page.
   Selecting an event/checkpoint explicitly permits that exact historical
   catalog read. Returning to Current is a user action with a fresh current
   read, not a replacement assignment or automatic refresh.
3. **Use case:** explicit admitted use-case selection reads its current
   assignment; explicit History reads assignment history. A target reference
   is text until the user asks to inspect it. Fresh target reads still require
   currently offered catalog/version handles and current synthetic admission;
   if not offered, show unavailable, never insert a hidden option. Null target
   is unassigned, not permission to choose the first catalog.
4. **Sources/bindings:** source options come only from an explicitly inspected
   admitted catalog document. Explicit source selection is required. Current
   binding inspection additionally requires an explicitly selected use case
   whose fresh current assignment names that exact catalog/version/release.
   One explicit Inspect binding action may perform the bounded chain:
   current assignment → selected exact catalog at that assignment's stamp →
   selected source binding at the same stamp. Compare full CatalogPin,
   release UID/hash/catalog UID, use-case UID, source ID/declaration and binding
   target; a mismatch suppresses the panel, not selects another release/source.
   A null/unavailable binding remains labeled as such. History is separately
   requested; historical assignment/binding target refs open inspection-only
   views at the explicitly chosen event checkpoint with fresh admitted reads,
   never replace the current assignment/binding or create an execution target.
5. **Records:** only an admitted HistoryEvent record TargetRef offers an entry
   to record history. Fixtures may supply such explicitly synthetic, scoped
   events under §12; do not invent a record inventory/search endpoint or mine
   free text/payload for IDs. Explicit Inspect record history reads that UID's
   revision page. User then explicitly chooses a revision/checkpoint from that
   page and enters a complete UTC effective instant within a supplied range.
   No default effective instant, including the range start or source date.
   Timeline inspection sends exactly that generation/change_seq/instant.
   An offered historical ref's revision/segment must match the returned view
   if that exact ref is being inspected; mismatch is not repaired with a
   different revision/segment. A range is not a stored segment-number map.
6. **Dataset record inspection:** available only when an independently
   explicitly inspected/admitted execution-pin reference supplies an exact
   dataset UID/hash in the same generation/source/release context as the
   offered record. User selects that pair and explicitly enters checkpoint/
   effective instant (or explicitly chooses an offered revision checkpoint).
   No arbitrary dataset entry, inferred manifest or automatic pin following.
   Verify selected_dataset matches the full requested UID/hash and any
   independently supplied snapshot/declaration; timeline mode requires null.
   If required handles/selectors cannot be lawfully offered, disable the
   action with an unavailable explanation, not a synthetic success.

All records stay within the registered synthetic I1 six-record group; fixture
history describes synthetic change facts, never promoted SQLite events.
Endpoint/input-link records are text provenance only, not additional offered
navigation targets. There is no multi-source join, I4 flow, data execution,
evidence answer, write control, natural-language question or live capability.

### 14.5 Session, cancellation, paging and dirty-state rules

Use transport-instance/scenario identity plus session/context/request epochs.
Context includes chosen catalog/version/use case/source, inspection mode,
generation/checkpoint, complete record/dataset/effective selector and all
relevant assignment/binding/release identities. A render exposes data only
when its complete captured key equals the active key **during that render**;
effect cleanup alone is insufficient.

At most one client ticket is pending; initialization and the explicit binding
chain are serial. Starting another read terminates the older pending ticket
as context-superseded before allocating/starting the new request. An explicit
selection change, Cancel action or fresh-read action first calls
replaceContext with its new/full key (same key permitted), and clears dependent
UI state in the same event transition, before read. Unmount calls dispose.
Request allocation is the read method's responsibility, never a UI increment.

cancel(ticket) is idempotent for an issued ticket, aborts its internal signal
and settles that pending ticket as cancelled; it changes no session/context
counter and never cancels another ticket. An optional caller signal forwards
only cancellation to that ticket; it is not the transport's authoritative
signal. An already-aborted signal yields an immediately settled cancelled
ticket and makes no transport call. A stale context yields a settled
context-superseded ticket with no transport call. Foreign tickets/handles,
new calls after dispose and invalid control inputs are fixed local programming
faults, not service errors. Repeated dispose/unsubscribe are safe no-ops.

Each ticket settles **exactly once**, without waiting for transport cooperation:
explicit cancel/signal abort → cancelled; context/session invalidation, new
read supersession or disposal → context-superseded; elapsed deadline →
local-deadline. Invalidation first marks the ticket terminal, then aborts its
internal controller, then resolves its result. Transport late resolve/reject
is consumed without an unhandled rejection, decoding, state change or second
settlement. The first terminal action wins; synchronous explicit invalidation
already performed before scheduled work takes priority over that work.
Normal transport rejection maps only to fixture-unavailable while current.

The client checks context/cancellation/deadline before transport, before
parsing, after decoding and immediately before settlement. Its runtime timer
enforces a 60,000 ms ceiling from read allocation, including transport/decoding;
at now >= deadline no service success/error may settle. A synchronous decoder
cannot be preempted by a timer, so the final time check is mandatory.
Termination cancels the ticket's timer and removes external-signal listeners.
No abort-ignoring collaborator can hold result settlement open.

The UI stores each view's expected ticket identity/scope and context handle,
not just a global busy flag. Commit/render requires isCurrent(handle), that
view's expected ticket, and its captured full key; an older result/finally
handler cannot clear a newer spinner, error or selection. Prior successful
resources in a serial chain may remain within the same context; a later
request counter alone does not invalidate their context. A context notice
synchronously invalidates dependent render keys before asynchronous completion
handlers can commit. Stop a multiread action at first non-success and check its
captured handle again before allocating the next serial read.

Changing an ancestor clears descendant selections, pages/cursors, opened
references, JSON expansions and provenance before starting another read.
Fresh reads of the same handle clear the old value first. Relevant changed
assignment/binding/release/status or admission response invalidates dependent
inspection state; no polling or background revalidation is invented.
Generation change or 401 clears the whole initialized session and requires
explicit reinitialization with empty selections. Other failures clear the
affected view and all descendants/cursors; 403/404 removes affected offered
choices until explicit fresh admission. Unknown protocol context is likewise
not retained as a trusted offered target. No persistent selections, browser
storage, service worker, URL-encoded cursors, shared cache or auto-restore.

First pages use explicit limit (UI uses 50) and current or paired historical
selector. Continuation sends **cursor only** to the identical operation/
canonical resource. Internally retain its issuing scope, limit, checkpoint/
generation and last visible ordering key; do not send those as extra query
fields. Validate identical page stamp/inspection mode/coverage across a
continuation and strictly increasing admitted ordering with no repeated item
identity. Stable ordering follows §§8.2/12.5; do not semver-sort into “latest.”
Reject empty cursor-only pages, repeated cursors, changed checkpoint or foreign
resource responses. No speculative next-page fetch or previous-page cache.
The fixture rechecks synthetic current admission/status/expiry on every page;
the browser cannot prove admission from an unchanged generation or cursor.
409/denial/expiry clears the chain and stops; only a separate explicit new
first-page action can begin again. Cursor expiry is at most five minutes,
never renewed by the client.

I5 has no authored/dirty catalog data. Selector edits do not create a save/
discard workflow; cancel clears pending selector input and retains no authority.
The initial-load-only mode branch avoids unmounting a dirty legacy editor.
Preserve legacy staged/unfinished additions, unload/cancel/conflict handling
and shared locks without modification. Any future in-app navigation must be
separately reviewed for confirmed discard/cancel input preservation first.

### 14.6 Fixed fixture scenarios and deterministic harness controls

`createI5Fixture` creates a fresh transport instance using the exact construction
and return protocol below; it reads no files, environment, Python module,
browser storage or remote resource.
Fixtures are detached raw JSON/headers with deterministic synthetic IDs and
admission/status scripts. Each logical call gets a distinct canonical
correlation UUID from a fixed per-instance sequence. It is not a server,
security collaborator, token verifier, protected-policy store or cryptographic
cursor qualification. No bearer/mock-actor/credential header is constructed.

Closed UI `scenario` names and their fixed behavior:

| Name | Response script after ordinary explicit selection |
| --- | --- |
| `baseline` | Admitted catalog/use-case/version pages, published catalog, current assignment/binding, synthetic mock-import history refs and registered record history/views. Include ≥2 admitted choices/pages where needed to exercise explicit paging; selecting nothing stays empty. |
| `empty` | Empty complete catalog/use-case pages, no cursor; no invented targets. |
| `gaps` | Admitted baseline-only/partial history with gaps and null actor/content revision, separately labeled retired/withdrawn inspection; requested unavailable record payload gives lawful typed 410. |
| `denied` | First explicitly selected catalog view gives 403 scope-denied; no payload. |
| `cursor-stale` | First continuation of selected catalog history gives 409 cursor-stale. |
| `generation-change` | First selected catalog-history continuation gives 409 store-generation-conflict; only subsequent explicit reinitialization offers the new generation, with empty selections. |
| `cancel-late` | First selected catalog view holds until abort; its success is released one scheduler turn after abort, deliberately ignoring cancellation. Old UI must never return. |
| `denied-late` | Same hold/abort ordering, but releases fixed 403; must not erase a newer view or display stale denial. |
| `malformed` | First explicitly selected catalog view returns duplicate escape-equivalent envelope keys; fails before render. |

No arbitrary fault/response/status/delay/clock/identity/query JSON may be
supplied through URL, DOM, browser globals or normal UI. Scenario change needs
a new document load and creates no identity/grants. Errors/admission/status
changes are scripted fixture observations, not live revocation detection.

**Construction, clock/scheduler ownership and direct-module test controls:**

```text
I5Runtime = {
  nowMs() -> SafeInteger>=0,
  schedule(delayMs: SafeInteger[0..300000],
           priority: "deadline"|"response", task: (() -> void))
    -> (() -> void)
}
Fixture = {transport: I5FixtureTransport, runtime: I5Runtime,
           trace: (() -> readonly TraceEntry[]), dispose: (() -> void)}
TestFixture = Fixture + {
  controls: {hold(callNo: StrictInt[1..200]) -> void,
             release(callNo: StrictInt[1..200]) -> void,
             pending() -> readonly StrictInt[]}
}
createI5Fixture(scenario: Scenario) -> Fixture
createI5Fixture(scenario: Scenario,
                options: {testRuntime: I5Runtime}) -> TestFixture
createI5TestRuntime() -> {
  runtime: I5Runtime,
  nextTurn() -> Promise[void],
  advance(milliseconds: SafeInteger[0..300000]) -> Promise[void],
  dispose() -> void
}
```

These are exported direct-module interfaces in `i5Fixtures.ts`, not new
files/configuration or UI controls. Scenario is exactly the closed name union
above. Normal UI construction is createI5Fixture(scenario), followed by
createI5Client({transport: fixture.transport, runtime: fixture.runtime}).
Pure tests instead construct a test runtime, inject its **same runtime
object** into the fixture, and pass the returned fixture.runtime to the client.
Separate clocks for cursor expiry and client deadline are not permitted.
Hand-authored negative test transports use that same runtime object too.

nowMs starts at 0 per runtime. Synthetic UTC time, where required for cursor
issuance/expiry, is `2026-12-01T00:00:00Z + nowMs`; historical fixture
recorded/effective dates remain supplied data, not this clock. No wall-clock
Date.now, timezone or caller initial-time parameter is consulted. Browser
runtime uses elapsed monotonic time from construction and native task timers;
it exposes no manual advance. Manual runtime moves only through advance;
nextTurn does not move time. Clock is never reset on client session/context
changes. Cursor expired means now >= issued+TTL, TTL ≤300,000 ms; client
deadline means now >= allocated+60,000 ms on the same timeline.

schedule returns an idempotent cancellation function. delay=0 always queues a
future task turn, never a synchronous callback or same-turn microtask. Each
turn takes a snapshot of due work: deadline tasks precede response tasks at
equal due time, then FIFO creation order within that priority. New zero-delay
tasks scheduled by a task/abort listener wait for the following turn. Drain
Promise continuations after each turn before selecting the next snapshot.
Explicit abort/context/dispose actions are synchronous and take priority over
any work not yet run. If a response callback runs at/after the client deadline,
the client's own final clock check still produces local-deadline, independent
of native browser timer delivery order.

Manual nextTurn executes one such due snapshot at the current time and drains
its Promise continuations; it resolves without work if none is due. Manual
advance(n) processes due timestamps chronologically up to and including
now+n, applying that same turn/microtask ordering, then leaves now at the
target. It processes newly queued due turns before returning; advance(0)
drains current-time work, whereas nextTurn allows observing a single turn.
Neither operation is reentrant. Bound each control operation to 4096 callbacks;
exhaustion is a fixed test-control fault, not partial successful advancement.
At an expiry/deadline boundary, deadline/expiry checks win over a same-time
response. No sleep/poll/real-time waiting is needed in pure tests.

Fixture call numbers start at 1 on respond and increase across client resets.
hold(n) must register a future not-yet-started call; its ordinary release will
wait until release(n). release requires a started held call, and schedules
delivery on the **next response turn**, never synchronously. Invalid,
duplicate, unknown, already released or disposed control calls fail with
fixed test-control text. pending lists started held calls in ascending order,
not response payloads. Normal nonheld calls schedule a response next turn.
The cancel-late/denied-late scenarios instead hold their specified call until
the passed internal AbortSignal aborts, then schedule its late response next
turn regardless of that signal; no manual release is needed or permitted for
that scenario-held call. A manual hold on that call is a test-control fault.
Abort marking always precedes that queued release. Client settlement never
waits for the late release; tests can observe settlement, then nextTurn to
prove the late envelope cannot mutate state.

trace returns immutable snapshots of entries
`{call_no, operation, resource_key, selector_kind, session_epoch,
context_epoch, request_epoch, phase}`. Phases started/aborted/released/settled
each appear at most once per call. settled here means the **transport Promise**
settled, not the client ticket; those differ in late scenarios. resource_key
contains only admitted synthetic IDs, no cursor/payload/diagnostics.
Maximum 200 calls/800 trace entries and 1024 queued runtime tasks; capacity
fails closed, never silent truncation or unbounded allocation.

Workspace/test owner disposes in order: client.dispose(), fixture.dispose(),
then testRuntime.dispose() if it owns a manual runtime. The client never
disposes a shared runtime/fixture. Fixture disposal idempotently rejects
remaining transport promises with a fixed local cancellation sentinel,
cancels its tasks, clears held buffers/cursor state and makes no new calls;
the client maps a current unexpected sentinel to fixture-unavailable and
ignores it if already terminal. The default fixture owns/disposes its browser
runtime; an injected manual runtime is owned only by its test creator.
Runtime disposal cancels queued tasks; it is not a substitute for disposing
clients/fixtures first. None of these references/controls/traces is attached
to window, a page endpoint, DOM attributes or browser globals.

For adversarial pure checks, the independently authored test collaborator
may return bounded hand-authored bytes/headers and fixed error catalog cases
through the same FixtureEnvelope protocol; no public scenario parameter is
added. Cover every consumed DTO, unknown/missing/nullable/duplicate field,
numeric/format/depth/byte limit, wrong marker/mode, bad status/error/header,
pin/selector mismatch, hidden 404, typed 410, stale/foreign/expired cursor,
admission/pin/status rotation, audit/fence/capacity/deadline and ignored-abort
late completions. A negative fixture may exceed a single bound intentionally
only in that test; the decoder must reject it without exposure.
Tests derive expected DTOs/statuses from §§12/14 and the Python contract,
not fixture implementation exports as their sole oracle.

### 14.7 Security, validation evidence and independent handoff

No fetch/XHR/WebSocket/EventSource/beacon, dynamic remote import, token/MSAL,
OBO, SQL/network/driver, authenticated mount, CORS/proxy change, tool planning/
execution, governed write, hosted change or dependency expansion is authorized.
The logical prefix is never forwarded anywhere. Missing fixture configuration
is a fixed local failure, not an opportunity to discover a backend or import
another mode. No secrets/configurable origin/connection inputs exist.

There is no production telemetry or authoritative audit implementation here.
Keep only bounded in-memory safe traces for direct harness assertions; no raw
JSON, cursor, prose, exception, hidden counts or credentials in console/logs.
No-store is a validated fixture marker plus a no-persistence client rule,
not proof that static assets cannot be cached or a security audit occurred.
Mock admission/fence/audit failures prove display/ordering behavior only.

Independent future evidence must include pure decoder/fixture checks, browser
explicit selection/empty/gap/provenance/current-history transitions, late
success/error after cancel/unmount, generation/paging failure and keyboard/
narrow-screen behavior. Browser request observation must show zero calls to
either logical `/ontology/v1` or legacy data routes and zero external requests;
only existing loopback document/assets are allowed for I5 pages. Separately
run the full existing web regressions for unchanged actor headers/defaults,
authoring dirty guards and original question/tool/planning flows.
No checks are run or inherited as fresh evidence by this contract author.

**HANDOFF:** Planner + Frontend Dev independently review §14 for scope,
source/record reachability, exact decoder feasibility and harness testability.
After both approve, UI Designer authors `docs/ui-spec.md`; Planner's path-only
alignment is independently Architect APPROVED. Architect + Frontend subsequently review that separately
authored UI spec. Any required Backend fixture adapter gets a separate
Backend-authored task, never an authenticated runtime activation. Baseline
verification remains separately owned; no self-review, implementation, tests,
commands, commits, live qualification or I6 authorization is claimed.

## 15. Mock-only SQL validation harness: INTERNAL LIBRARY contract

**Status: Architect-authored design; pending separate Planner + Backend
review of the interface clarifications below.** Planner approved the earlier
§15; Backend requested clarification of instrumentation registration and exact
evidence DTOs before build. That earlier approval is not approval of this
revision. Architect **APPROVED** the latest mock-only `docs/plan.md` scope,
subject to the user's controlling artifact instruction: this section is the
**only new contract artifact**, superseding that plan's proposed
`docs/architecture/mock-sql-validation-harness.md` path. Do not create the
second document. This is not self-approval of §15 or implementation approval.

### 15.1 Review basis, honest gap and limits of evidence

The existing S6 matrix §4.2 actually defines **TX03 atomic aggregate/audit,
TX04 universal generation, TX05 receipt/ambiguous commit, and TX10
invalidation/final delivery**. They are not invented IDs. This slice covers
only serial, I2-supported modeled portions of those rows. It excludes HTTP
422/409 behavior, the other mutation kinds in TX04, the wider invalidations
in TX10 and all Q/S/R/H qualification. TX06 is not selected. Cancellation
safety below is a runner resource bound, not added TX07 acceptance scope.

Source inspection: `sql_contract.py` supplies Selection/retained-format and
independent admission/fence ports; `sql_repository.py` supplies command-bound
append, locked-first generation checks, readback, commit/fence ordering and
exact receipt inspection. `operational_history.py` owns whole-group
orchestration/history, `operational_records.py` owns canonical validation, and
`operational_example.py` already constructs the quantity-2 → linked-3 example.
The catalog JSON Schema/retained catalog validator remain authoritative;
this section introduces no catalog, operational or Pydantic runtime schema.
`ontology/README.md` distinguishes those disabled libraries from the local
SQLite/API/React prototype and hosted application; none is wired here.

`contracts/test_sql_repository.py` already has a staged-row TableClient/
TableSession interpreter, rollback/receipt/audit tests, ambiguous persistence,
lost acknowledgement, generation ordering and final-authority tests.
`test_sql_rehearsal.py` independently constructs source inventories and reads
modeled committed target rows; `sql_rehearsal.py` already reconciles their
counts/keys/audit/receipts/hashes. Migration/default-off tests are existing
regressions, not a missing migration deliverable.
The narrow gap is **one reusable bounded case composition with detached,
uniform pre/boundary/post modeled-state observations and reached-fault
witnesses**, including projection/closure faults and postcommit uncertainty.
Do not duplicate the interpreter, reconciliation exporter or history engine.
No existing test execution result is inferred from reading source.

The **24** cases in §15.4 are a sufficient bounded branch decomposition,
**not a uniquely minimal number required by S6 or 24 new requirements**:
2 success controls + 4 rollback sites × 2 starting states + 3 stale operations
+ 3 commit/ack variants + 1 additional receipt-uncertainty sequence
+ 7 first/final authority variants. Do not add a Cartesian product of faults,
domains, schedulers or users. Correction is necessary only to observe retained
baseline preservation; the existing six-record synthetic example suffices.

All observations are **mock-only**, not evidence of physical SQL atomicity,
crash recovery, isolation/locks, durable journal/fence reconciliation,
Government authentication/OBO, permissions or live readiness.
Supplied merge/CI facts in the plan remain attributed historical evidence.

### 15.2 Ownership, injection and inert call boundary

Backend authors only `ontology/sql_validation_harness.py`; Unit Tester
independently authors adapters/tests in
`ontology/contracts/test_sql_validation_harness.py`, including actual validation.
Reuse the existing interpreter through test-only imports/composition, not a
copy or production import of tests. Existing runtime modules are read-only.
There is **no REST route, HTTP status contract, server, CLI, launcher, UI,
network/driver/credential adapter, filesystem output, new storage, DDL/schema,
dependency/configuration or capability-list change**.

The following is interface notation, not executable code. DTOs are exact,
deeply immutable records with tuples, strict scalar types and no arbitrary
metadata/extra fields. Internal records containing collaborators, profiles,
commands or raw state have no diagnostic repr/serialization.

```text
HarnessInput = {
  synthetic_only: StrictBool = false, case_id: CaseId,
  scenario: SyntheticScenario,
  baseline_selection: Selection, correction_selection: Selection,
  validator: OperationalValidator, retained_format: RetainedFormat
}
RunControl = {cancelled() -> StrictBool}
SyntheticCaseFactory.create(input: HarnessInput) -> SyntheticCase
SyntheticCase = {
  model_identity: opaque in-process object,
  dependencies: SqlDependencies, observer: ModelObserver,
  faults: SerialFaultController,
  receipt_authority: ReceiptAuthority | null,
  dispose() -> None
}
ReceiptAuthority = {
  admission: CurrentAdmission, fence: AuthorityFence,
  generation: UUID, synthetic_reconciled: Literal[true]
}
ModelObserver = {
  model_identity: opaque object,
  capture() -> ModelSnapshot
}
SerialFaultController = {
  model_identity: opaque object,
  bind_step(context: StepContext, witness: (FaultNotice -> None)) -> None,
  arm(spec: FaultSpec) -> None,
  before_call(site: CallSite) -> None,
  after_call(site: CallSite, disposition: "returned"|"raised") -> None,
  disarm() -> None,
  unbind_step() -> None
}
run_case(input: HarnessInput, *, factory: SyntheticCaseFactory,
         control: RunControl) -> HarnessObservation
```

`SqlDependencies` signatures, protected profile/allowlist validation and existing
repository contracts are unchanged. The injected client additionally exposes
the identical `model_identity` object; observer/controller/client identities
must match by **object identity**, not a caller string. Each factory call owns
a fresh in-memory model, no shared sessions/store/global state. A marker and
identity equality are collaborator assertions, not a sandbox or proof against
a malicious factory; independent tests must verify their actual shared state.
No live-capable/default factory ships with the library.

The runner, not the fault controller, constructs **harness-local forwarding
wrappers** for client/session, clock, admission and fence. They implement the
unchanged runtime protocols and are installed in a detached SqlDependencies
bundle passed only to this case's repository calls. The original bundle is
not mutated. The wrapped clock receives the wrapped session, so any SQL it
performs also crosses instrumentation. For test-only reuse of the existing
direct-table Clock, the session wrapper exposes an internal, nonserialized
`model_session` handle; an independently authored clock adapter may unwrap it
solely to stage that existing model's clock update. It must not issue raw
fetch/execute/commit calls through that handle. This is not a new runtime
SqlSession member or a production transport escape hatch.

For declared post-unknown receipt steps, the same runner wraps the separately
supplied ReceiptAuthority admission/fence, labeling those calls
`authority_source=receipt`; all other steps use `authority_source=original`.
Client, observer, clock and state identity are unchanged. This source label
appears in step context/counters, not as permission or a reconciled-state claim
derived by the runner. No existing runtime interface is edited.

Before any factory/collaborator work, require `synthetic_only is True`, an
exact CaseId and a valid immutable input envelope; otherwise raise only fixed
`harness-disabled` or `harness-input-invalid`. Do not retain unsafe inputs in
errors. No imports perform setup, read files/environment, probe dependencies,
discover configuration or construct a case. Absent opt-in makes zero calls.

Validate actual supplied canonical proposal bytes, retained-format bytes and
schema hashes with the unchanged validators. Require the existing one-group,
six-stable-identity direct-dependency example, same published synthetic release,
mock-import provenance and linked revisions 1/2, fixed source date
**2026-12-01**, effective instant **2026-12-01T12:00:00Z**, quantity **2/3**
and supplied transactional checkpoints **10/25**. Recorded timestamps remain
the supplied example stamps, not the source date or today's clock.
Selections share namespace/use-case/binding: baseline catalog=1,
assignment=0, binding=0, import_release=true; correction catalog=1,
assignment=1, binding=1, import_release=false.
No new domain/Program-002 fixture is needed. Fingerprint actual input bytes,
stamps, selections and retained-format encoding; never merely trust labels.
Runtime limits remain I1's 1 MiB canonical value, safe integers and depth 32.

The model starts with only StoreState/FormatRegistry preconditions as in the
existing fake: generation matching the scenario, checkpoint 0, null audit head,
correct physical/format version, restore_mode=0 and matching retained bytes.
All business setup, heads, receipts and audit are produced by actual
`append_group` calls. Initial observation must not silently admit prepopulated
business state. Failed setup stops the case without arming its target fault.

### 15.3 Runner semantics and independent instrumentation

One case per call, serial execution only. The runner owns a closed step list,
not caller-supplied SQL/actions/expected responses. Each append calls unchanged
`append_group` with a fresh command-bound repository; reads use unchanged
`SqlHistoryRepository.inspect` / `lookup_receipt`.
Capture **pre**, any declared **boundary**, and **post** for every attempted
repository operation, including setup and raised errors. Post is after the
repository context has rolled back/closed, before case disposal. Record final
disposal separately; never erase pre/post state to manufacture equality.

#### Unconditional step registration and forwarding order

These are harness-local exact records. Nonnegative counters below are strict
integers, never bools; call/step/session numbers start at 1.

```text
Phase = "setup"|"first"|"stage"|"selected"|"precommit"|"postcommit"|"final"|"cleanup"
Method = "begin"|"fetch"|"execute"|"commit"|"rollback"|"close"|
         "clock"|"admit"|"check"|"prepare"|"acknowledge"|"aborted"
SqlVerb = "select"|"insert"|"update"
StepContext = {
  step_no: StrictInt[1..6], role: "setup"|"target"|"inspection"|"receipt",
  operation: "append"|"inspect"|"lookup-receipt",
  selector: "B"|"C"|"I10"|"I25"|"L",
  authority_source: "original"|"receipt",
  target_dataset_uid: UUID, supplied_generation: UUID
}
CallSite = {
  step_no: StrictInt[1..6], call_no: StrictInt[1..4128],
  method: Method, phase: Phase, table: TableName|null,
  verb: SqlVerb|null, occurrence: StrictInt[1..4128]
}
FaultNotice = {
  call_no: StrictInt[1..4128],
  kind: "reached"|"fired"|"unsupported"
}
```

`bind_step` is mandatory **for every step, including setup and no-fault
controls**; it is not conditional on arm. Context contains only the supplied
selectors, not expected outcomes or result scripts. `before_call` and
`after_call` receive every forwarded call, even when no fault is armed.
They may operate only on the controller's injected synthetic model/fault
settings, never substitute a SQL result tuple. A no-fault step must make no
fault mutation. The test controller can configure the existing TableClient's
one-shot failure/commit settings or mutate an actual staged membership row.
The runner owns observations, counters, cancellation and call-site matching;
fault notices cannot create a call or increment forwarding counters.

Per step, the exact order is:

1. Select the registry step and the original/receipt wrapper bundle; create
   StepContext, zero all counters, register the active step in all wrappers.
   Call `bind_step` once; capture/validate/summarize pre-state. Check
   cancellation. Failure here leaves `outcome=not-started`, disarms/unbinds,
   stops the case and performs disposal; it never invokes a repository method.
2. If the registry step has a fault, call `arm` once and record armed. For an
   old-generation case the runner changes only the declared generation
   selector; no delegate receives a fabricated StoreState row.
3. Invoke the real repository method once. Each wrapper allocates a CallSite
   from the actual call (no SQL arguments escape), checks cancellation and
   limits, then calls `before_call`. If allowed, increment its **forwarded
   attempt** counter immediately before invoking the underlying collaborator.
   Delegate begin once and wrap its returned session before handing it to the
   repository. Preserve every runtime argument and return value unchanged.
4. On underlying return/raise, record exactly one return/raise count, then call
   `after_call` once with that disposition. A return means control returned
   normally, **not** that commit/admission/fence succeeded. A non-True commit
   is still a return. Preserve the returned value or original raised exception.
   Run required synchronous boundary capture before releasing that value/
   exception to the repository. No wrapper invents a rollback result.
5. After repository context cleanup, record its actual top-level returned/
   raised outcome and safe projection, capture post, disarm once if arm was
   attempted, and unbind once if bind was attempted. These finally actions run
   also on failure. Only then consider the next declared step. Final case
   disposal is distinct from repository/session and step cleanup.

`call_no` is runner-local, monotonically increasing across the case, allocated
also for a suppressed attempted call. `occurrence` counts actual call sites
within this step: by (method, table, verb) for fetch/execute, by method otherwise.
Thus fence.check occurrences 1/2/3 are not reset by phase. SQL classification
uses the unchanged module-owned statement vocabulary; a statement outside it
increments unsupported and fails closed before forwarding. Internal SQL text
is discarded, not hashed into evidence or exposed as diagnostics.

Phase mapping is fixed from the reached calls, not the expected outcome:
begin/control reads/first check/first admission = first; clock and append DML/
readback/second admission = stage; append third admission/check occurrence 2/
prepare = precommit; commit/ack/check occurrence 3/fourth admission =
postcommit. Read selected-group admission = selected; read final fence/checks/
last admission = final. Rollback/close/aborted are cleanup. Role=setup does not
change those port phases. Raw controller bind/arm/unbind use phase=setup.
For L, classify the second admission as final when the actual MutationReceipt
fetch returned no row, otherwise selected; its third admission is final.

The witness callback accepts notices **synchronously only during the matching
active before/after hook**, validates call_no against that real CallSite, and
never exposes observer/cancellation objects to collaborators. Reached/fired
must match the runner's selected site and each occur at most once per armed
fault. For an insert/fetch error or fence/ack denial, the controller emits
reached then fired after applying its one-shot setting and before delegate
invocation; fired triggers capture at that predelegate boundary. Membership
removal emits fired **after** actual removal, before the genuine SELECT.
Unknown commit emits reached before delegation and fired in after_call after
the actual commit return; capture then observes publication or nonpublication.
The old-generation selector fault is runner-owned: record reached/fired and
capture after the genuine first locked StoreState fetch returns, before its
unchanged rows reach the repository's generation comparison.
No fault notice alone proves its effect; independent tests inspect state/calls.

The runner also captures a boundary after **every** actual commit return or
raise, including successful no-fault B/C setup/control, before releasing it
to repository code. That boundary and a coincident fault boundary are one
image with both labels. Thus controls/setup have the same instrumentation
and synchronous observation path without needing an armed fault.

Observer/counter/event/witness validation exceptions are caught at that
boundary and latched as fixed evidence failures; they never replace an
underlying return/exception or interrupt repository cleanup. Capture is
nonrecursive: observer and controller bookkeeping calls are not forwarded
SQL/authority calls and cannot generate observations of themselves.
A controller hook exception is instead a control failure
`harness-fault-invalid`: before delegation suppress that noncleanup delegate
call and raise a private fixed local stop signal; after delegation preserve
the already observed return/exception and request stop at the next safe
boundary. Count this as suppressed only if delegation did not start.
Cleanup delegates always run despite cancellation or any evidence/control
latch; broken fault hooks are disabled for the remaining cleanup.

Fault adapters instrument **actual** `begin_synthetic`, SqlSession fetch/
execute/commit/rollback/close, clock.allocate, admission.admit and fence
check/prepare/acknowledge/aborted calls. Attribute SQL calls to their actual
allowlisted verb/table and ordinal, parsing only the unchanged repository's
closed statements internally. Never accept caller SQL, substitute canned
SELECT tuples or derive table contents from an expected verdict, proposal,
receipt/result object or desired totals. Unsupported statements must remain
observable even if repository exception normalization yields an expected code.

`FaultSpec` is a closed tagged union: insert-error(table=ChangeSet|
RecordSegment|MutationReceipt), remove-staged-member, old-generation,
unknown-commit(publish=false|true), acknowledge-false, fence-false(phase),
or receipt-fetch-error. The runner selects the spec from CaseId only.
The controller receives the spec, **not an expected code/state/PASS oracle**.
One fault may be armed per repository operation. The receipt-uncertainty
sequence arms its commit fault and later lookup fault on separate steps.

Events have exact shape
`{step_no, ordinal, kind, edge, phase, table, occurrence}`.
step_no is 1..6, ordinal is 1..512 across the case,
table is TableName|null, occurrence is a positive call occurrence or null,
and edge is attempt|return|raise|notice.
Kind is armed|reached|fired|disarmed|begin|clock|admit|fence-check|
prepare|commit-attempt|commit-return|acknowledge|aborted|rollback|close|
unsupported; phase is Phase as defined above.
They contain no arbitrary collaborator text. Occurrences start at 1 per
step and semantic site. Record attempts separately from returns.
Matching a real call emits reached; only applying the specified mutation/
failure emits fired. A no-op controller, unreached fault, wrong site/ordinal
or duplicated firing yields `fault_status=unreached|invalid`, not coverage.
No assertion of SQL success follows from an execute acknowledgement.

Boundary capture is synchronous in the injected adapter, before an insert
error, after member removal/before its read, after modeled commit publication/
before returning its outcome, or at the selected authority call before denial.
A boundary snapshot must come from the observer, never an event's claimed
effect. At most two boundary images per operation; capture an event that serves
both purposes once. Observer/event failures are latched as evidence failures,
not thrown into the repository to fabricate a different operational outcome.
After normal repository unwinding, stop further business steps on such failure.

`BoundaryObservation = {labels: tuple["fault"|"commit", min=1, max=2],
call_no: StrictInt[1..4128], image: Evidence[SnapshotSummary]}`.
Labels use this order with no duplicates. Pre/post images have no boundary
labels. At a predelegate fired notice, the fault boundary is captured before
the delegate attempt counter increments; after-return boundaries include that
call's attempt and return/raise counters. These timing rules do not move the
actual fault or replace any SQL operation.

Maintain per-step actual-call counters by verb/table, clock/admission/fence
phase, commits, acknowledgements, aborts, rollbacks, close attempts/returns,
sessions opened/still open, unsupported statements and first storage read.
Do not emit every SQL statement as a lifecycle event. Admission call ordinals
are append first/stage/precommit/postcommit = 1/2/3/4; successful selected
inspection and present-receipt lookup first/selected/final = 1/2/3; missing
receipt lookup first/final = 1/2. Counters witness existing checks, not new hooks.

### 15.4 Exact CaseId registry and selectors

Notation: **B** = baseline append with baseline Selection; **C** = correction
append with correction Selection. **I10/I25** inspect the scenario evidence
record at the explicit checkpoint/effective instant and exact corresponding
dataset UID/manifest hash. Their current Selection is catalog=1,
assignment=1, binding=1 after B or 2 after C, import_release=false.
**L** looks up the **original B command and original baseline Selection**,
not refreshed heads or a reconstructed request. Setup is observed separately.
All target append uncertainty/authority cases below use B; no unused C setup.

| CaseId (matrix ID) | Observed repository steps; exact injection |
| --- | --- |
| `tx03-baseline-control` (TX03) | B; I10. No fault. |
| `tx03-correction-control` (TX03) | setup B; C; I10; I25. No fault. |
| `tx03-baseline-audit` (TX03) | B; fail first ChangeSet INSERT before insertion. |
| `tx03-correction-audit` (TX03) | setup B; C; same target INSERT fault. |
| `tx03-baseline-projection` (TX03) | B; fail first RecordSegment INSERT before insertion. |
| `tx03-correction-projection` (TX03) | setup B; C; same target INSERT fault. |
| `tx03-baseline-receipt` (TX03) | B; fail first MutationReceipt INSERT before insertion. |
| `tx03-correction-receipt` (TX03) | setup B; C; same target INSERT fault. |
| `tx03-baseline-closure` (TX03) | B; remove the lexicographically first staged DatasetMember of B immediately before B's membership verification SELECT, then evaluate the real SELECT from staged rows. |
| `tx03-correction-closure` (TX03) | setup B; C; same mutation for C's dataset, **not** the earlier baseline-verification SELECT in C.snapshot. |
| `tx04-append-old-generation` (TX04) | setup B; C with only expected_store_generation changed to a distinct well-formed fixed synthetic UUID. |
| `tx04-inspect-old-generation` (TX04) | setup B; I10 with only store_generation changed likewise. |
| `tx04-receipt-old-generation` (TX04) | setup B, retaining an actual receipt; L with only command.expected_store_generation changed likewise. |
| `tx05-unknown-not-published` (TX05) | B; session.commit returns None without publishing staged tables. No receipt step. |
| `tx05-unknown-published` (TX05) | B; session.commit publishes staged tables, then returns None; separately L under supplied receipt authority. |
| `tx05-acknowledgement-lost` (TX05) | B; session.commit publishes and returns True; first fence.acknowledge returns False. No receipt step or automatic unfencing. |
| `tx05-missing-then-unavailable` (TX05) | B with nonpublishing commit returning None; separately L (missing); separately L with exception at its first MutationReceipt SELECT, under supplied receipt authority. |
| `tx10-append-first-fence` (TX10) | B; fence.check occurrence 1 returns False. |
| `tx10-append-precommit-fence` (TX10) | B; fence.check occurrence 2 returns False, before prepare/SQL commit. |
| `tx10-append-postcommit-fence` (TX10) | B; fence.check occurrence 3 returns False, after confirmed commit and acknowledgement. |
| `tx10-inspect-first-fence` (TX10) | setup B; I10; fence.check occurrence 1 returns False. |
| `tx10-inspect-final-fence` (TX10) | setup B; I10; fence.check occurrence 2 returns False. |
| `tx10-receipt-first-fence` (TX10) | setup B; L; fence.check occurrence 1 returns False. |
| `tx10-receipt-final-fence` (TX10) | setup B; L; fence.check occurrence 2 returns False. |

This table defines schedules, **not runtime expected-result scripts**. The
independent Unit Tester owns the following oracles:

* Controls: six stable identities, 6→12 record revisions, 1→2 groups/datasets/
  snapshots/receipts/ChangeSets, record/binding heads 1→2, catalog/assignment
  heads remain 1, checkpoint 10→25; I10 quantity 2 and I25 quantity 3.
  Baseline canonical bytes remain unchanged; history remains honestly
  baseline-only, not complete.
* Audit/segment/receipt/member faults: `audit-unavailable`,
  `storage-unavailable`, `storage-unavailable`, `integrity-mismatch`
  respectively; no target commit attempt/result, actual committed tables,
  heads, audit, receipts and clock unchanged, staged work discarded and session
  closed. Correction rollback preserves actual baseline bytes.
* Stale: first storage read is the locked StoreState generation gate;
  `store-generation-conflict` before FormatRegistry, receipt interpretation,
  fence/admission, clock allocation or writes. No new unlocked final-generation
  query is invented. TX10 uses the independent generation-sensitive fence.
* Commit/ack uncertainty and postcommit append fence denial:
  `commit-outcome-unknown`, exactly one target commit attempt, no append success.
  Persisted/not-persisted are separate **observed model facts**, never a
  reclassification of the unknown operation. Cleanup rollback may occur after
  attempted commit; it is not proof of rollback. No fence.aborted after a
  commit attempt. Lost acknowledgement cannot undo committed state.
* First/precommit fence denials: `authority-unavailable`, no target commit.
  Final inspection/receipt fence denial: `authority-unavailable`, no released
  payload/receipt. Failures never return execution authority.
* L after persisted unknown is receipt **inspection only**, not a new append
  success. Missing L is still unknown; injected receipt fetch failure yields
  the existing `_fetch` code `storage-unavailable`, not a fabricated HTTP code
  or proof of nonpersistence.

Only the two registry sequences explicitly containing post-unknown L receive
a non-null `receipt_authority`. It is independently supplied up front by the
synthetic factory, bound to the same generation/model and explicitly asserting
currently admitted/reconciled synthetic authority. For those L steps alone,
replace admission/fence in the otherwise identical dependencies. Preserve
original append-fence state/events, including unresolved intents. The runner
does not reconcile, clear, reopen or manufacture authority. The declaration
does not implement durable reconciliation; tests must distinguish it from
the original unresolved fence. No other case obtains this alternate authority.
No automatic L, replay/retry, request-ID replacement, generation refresh,
latest/default/source fallback or additional mutation is permitted.

### 15.5 Actual-state DTOs, hashing and safe returned evidence

Observer-only raw DTOs (never returned/logged):

```text
Cell = null | StrictBool | StrictInt[-9007199254740991..9007199254740991]
       | StrictString[<=16384 code points] | bytes[<=1048576]
TableRows = {table: TableName, columns: tuple[ColumnName,...],
             rows: tuple[tuple[Cell,...],...]}
StateImage = tuple[TableRows,...]
ActiveImage = {session_no: StrictInt, closed: StrictBool, tables: StateImage}
ModelSnapshot = {model_identity: opaque object, committed: StateImage,
                 active: tuple[ActiveImage,...]}
```

TableName is exactly the 27 tables in `sql_repository._COLUMNS` plus
**StoreState** and **FormatRegistry**. Column order/names are exactly that
existing mapping; StoreState columns are singleton, store_generation,
last_change, last_audit_hash, physical_schema_version, format_id, restore_mode;
FormatRegistry columns are format_id, format_bytes, format_hash.
No DDL introspection/execution or schema expansion is needed.
Every image explicitly enumerates all **29** tables once, including zero-row
tables. The test adapter enumerates actual model keys, rejects unknown keys,
and represents genuinely absent empty modeled tables as zero rows; it cannot
omit a populated table. Unknown/missing/extra columns, wrong row arity,
duplicate table labels or unsupported scalar types invalidate observation.
Do **not** deduplicate rows, collapse duplicate identities into dictionaries,
coerce bool/int/float, normalize strings or repair corruption.

`capture` detaches actual committed model rows and separately labels the
currently open session's staged rows. Closed sessions' historical buffers are
not active state. Raw immutable bytes may be shared; mutable containers may
not alias model or other captures. The runner validates and copies bounded
tuples at the boundary. Boundary captures expose staged effects; post captures
show actual committed state after cleanup. Model identity is checked but is
never serialized. No expected inventory or return object supplies these rows.

Hash encoding is harness-local, not a new I1 canonical/hash format:
use ASCII-escaped UTF-8 compact JSON **arrays only**, fixed field order,
`ensure_ascii=true`, no whitespace, floats, normalization or object key rules.
Encode cells as `["null"]`, `["bool",value]`, `["int",decimal-string]`,
`["str",value]`, or `["bytes",length,SHA256(raw-bytes)]`.
Encode a row as its ordered encoded-cell array. Sort encoded row byte strings
lexicographically **retaining duplicates**. A table hash is SHA-256 of
`["ontology-mock-sql-table-v1",table,columns,sorted-encoded-rows]`;
sorted-encoded-rows here contains the row arrays, not quoted JSON strings.
A state hash is SHA-256 of
`["ontology-mock-sql-state-v1",[[table,count,table-hash],...]]`,
with all tables sorted by ASCII table name. Committed and staged state use
the same content encoding and separate DTO labels, so equal contents can be
compared without conflating their persistence. Hash incrementally under bounds;
do not apply I1's 1 MiB document encoder to a whole raw snapshot.

This covers **every actual cell**: canonical identities, revisions/content,
release/contract, dataset/snapshot, audit envelopes/links and receipt bytes,
not just their stored digest columns. Binary length/digest is calculated from
actual bytes, never copied from a row's advertised hash.
Input fingerprint is SHA-256 of
`["ontology-mock-sql-input-v1",SHA256(baseline.proposal),
SHA256(correction.proposal),baseline-command-metadata-hash,
correction-command-metadata-hash,baseline-selection-hash,
correction-selection-hash,stamps-hash,SHA256(retained_format.encoded())]`.
The metadata hashes use I1 canonical encoding of the actual GroupCommand
metadata object with exactly `expected_store_generation`, `expected_revisions`,
`request_id`, `actor_ref`, `reason`, excluding proposal.
**Convert expected_revisions explicitly to a JSON list of JSON lists**:
`[[record_uid, expected_revision], ...]` in the supplied sorted tuple order,
as in I2's request-hash representation. Passing the tuple or nested tuples to
`canonical_bytes` is invalid; do not change that function or stringify tuples.
Selection hashes encode their actual field dictionaries. stamps-hash encodes
`{"baseline":{"change_seq":...,"recorded_at":...},
"correction":{"change_seq":...,"recorded_at":...}}` with actual stamp values.
All hash-domain arrays above are JSON lists when encoded. Only this explicit
structural tuple-to-list conversion is allowed: no scalar coercion, sorting
of expected revisions beyond their existing validation, new hash format or
change to I2 request hashes. No actor/reason text escapes through these hashes'
preimages. CaseId is reported separately.

Returned immutable DTOs:

```text
Evidence[T] = {availability: "available", value: T}
            | {availability: "unavailable", code: HarnessCode}
TableDigest = {table: TableName, count: StrictInt, hash: Hash}
Head = {table: "CatalogVersion"|"UseCase"|"ExecutionBinding"|"ManagedRecord",
        uid: UUID, revision: StrictInt|null}
StateSummary = {
  tables: tuple[TableDigest,...], state_hash: Hash,
  heads: tuple[Head,...],
  control: {generation: UUID, checkpoint: StrictInt,
            last_audit_hash: Hash|null},
  audit_count: StrictInt, receipt_count: StrictInt,
  receipt_bytes: tuple[{request_id: UUID, length: StrictInt, sha256: Hash},...]
}
SnapshotSummary = {
  committed: StateSummary,
  active: tuple[{session_no: StrictInt, state: StateSummary},...]
}
Tally = {attempts: Count, returns: Count, raises: Count}
Count = StrictInt[0..9007199254740991]
SqlTally = {verb: SqlVerb, table: TableName, tally: Tally}
PortTally = {method: "clock"|"admit"|"check"|"prepare"|"acknowledge"|"aborted",
             phase: Phase, tally: Tally}
StepCounters = {
  begin: Tally, commit: Tally, rollback: Tally, close: Tally,
  sql: tuple[SqlTally,...], ports: tuple[PortTally,...],
  first_storage_read: TableName|null,
  sessions_opened: Count, sessions_open_after: Count,
  unsupported_statements: Count, suppressed_calls: Count,
  authority_source: "original"|"receipt"
}
AppendProjection = {
  kind: "append", store_generation: UUID, recorded_checkpoint: Count,
  request_id: UUID, revisions: tuple[tuple[UUID,Count], exactly=6],
  change_hash: Hash
}
InspectProjection = {
  kind: "inspect", availability: "available"|"unavailable",
  recorded_checkpoint: Count, record_revision: Count|null,
  segment_no: Count|null, segment_length: Count|null,
  segment_sha256: Hash|null, quantity: StrictInt[0..9007199254740991]|null
}
ReceiptProjection = {kind: "receipt", presence: "present"|"missing",
                     length: Count|null, sha256: Hash|null}
ResultProjection = AppendProjection | InspectProjection | ReceiptProjection
OperationCode = "validation-failed"|"request-too-large"|"contract-unsupported"|
  "duplicate-json-key"|"store-generation-conflict"|"revision-conflict"|
  "capacity-unavailable"|"checkpoint-conflict"|"recorded-time-conflict"|
  "request-id-conflict"|"immutable-reference-conflict"|"identity-mismatch"|
  "identity-collision"|"integrity-mismatch"|"history-unavailable"|
  "source-declaration-mismatch"|"release-unavailable"|"lineage-mismatch"|
  "effective-state-unavailable"|"selector-invalid"|"audit-unavailable"|
  "commit-outcome-unknown"|"transaction-state-invalid"|"schema-incompatible"|
  "authority-unavailable"|"admission-denied"|"assignment-conflict"|
  "binding-conflict"|"binding-unavailable"|"storage-unavailable"|
  "receipt-unavailable"|"profile-denied"|"harness-operation-failed"
StepObservation = {
  step_no: StrictInt, role: "setup"|"target"|"inspection"|"receipt",
  operation: "append"|"inspect"|"lookup-receipt",
  selector: "B"|"C"|"I10"|"I25"|"L",
  outcome: "returned"|"raised"|"not-started",
  operation_code: OperationCode|null,
  result: ResultProjection|null,
  pre: Evidence[SnapshotSummary],
  boundaries: tuple[BoundaryObservation, max=2],
  post: Evidence[SnapshotSummary], events: tuple[Event,...],
  counters: StepCounters,
  fault_status: "none"|"armed"|"unreached"|"fired"|"invalid"
}
CleanupDetail = {
  disarm: "not-needed"|"returned"|"raised",
  unbind: "not-needed"|"returned"|"raised",
  dispose: "not-needed"|"returned"|"raised",
  extra_close: "not-needed"|"returned"|"raised",
  sessions_open_after: Count|null
}
ObservationHeader = {
  mode: "mock-sql-only", case_id: CaseId, matrix_id: "TX03"|"TX04"|"TX05"|"TX10",
  input_hash: Hash, retained_format_hash: Hash,
  completion: "complete"|"stopped"|"cancelled",
  evidence_code: HarnessCode|null,
  cleanup: "closed"|"uncertain", cleanup_detail: CleanupDetail
}
DetailedObservation = ObservationHeader + {
  kind: "detailed",
  steps: tuple[StepObservation,...],
  stopped_steps: tuple[StepTerminal,...]
}
StepTerminal = {
  step_no: StrictInt[1..6], selector: "B"|"C"|"I10"|"I25"|"L",
  outcome: "returned"|"raised"|"not-started",
  operation_code: OperationCode|null,
  result_state: "projected"|"withheld"|"none",
  commit: Tally, rollback: Tally, close: Tally,
  evidence: "available"|"unavailable",
  fault_status: "none"|"armed"|"unreached"|"fired"|"invalid"
}
CapacityObservation = ObservationHeader + {
  kind: "capacity", steps: tuple[StepTerminal, max=6],
  detail_availability: "unavailable", detail_code: "harness-capacity"
}
HarnessObservation = DetailedObservation | CapacityObservation
```

`+` means exact field composition, not arbitrary extension. Detailed steps plus
stopped_steps total at most six and contain each allocated step once in
step_no order; stopped_steps holds only not-started steps whose bind/pre/arm
failed and whose normal evidence record could not be constructed. Do not
allocate records for unattempted future registry steps. Global CleanupDetail
aggregates all attempted step disarm/unbind actions: raised dominates returned,
which dominates not-needed. Dispose/extra_close describe only final disposal.
The original fields are retained even when cleanup fails.

Every `sql` tuple enumerates all 3 × 29 verb/table keys once, including zero,
ordered by verb ASCII then table ASCII; every `ports` tuple enumerates all
6 × 8 method/Phase keys once, ordered by method ASCII then phase ASCII.
These are the **only** counter keys; there is no free-form map. An attempted
delegate contributes one attempt and exactly one return or raise when its
call finishes; returns+raises=attempts in completed evidence. Observations
inside a still-running delegate may have one outstanding attempt. A failed
begin returning normally but with invalid session still counts as a return;
validation separately fails evidence/model admission. Only a valid returned
session increments sessions_opened. Close return marks a session closed;
close raise keeps it outstanding/uncertain. SQL/port attempts plus the four
lifecycle tallies account for forwarded calls once each, not twice.
Suppressed calls have no delegate attempt/return/raise. Unsupported is counted
once per classified-unsupported attempted SQL call or distinct underlying
unsupported-statement notice, never twice for one call_no.

first_storage_read is set at the first **forwarded** fetch with verb=select;
begin is not a storage read. Commit/rollback/close are their actual delegate
calls, not inferred persistence events; commit.returns includes None/False.
Counters/trace from original and alternate authority never merge across steps.
An observer/control latch is not a repository operation result.

Returned operation has operation_code=null and either a correctly typed
projection or result=null if projection evidence failed; the latter latches
`harness-observation-unavailable`. Raised operation has result=null and its
allowlisted safe code (unknown error → harness-operation-failed).
Not-started has both null. A private cancellation/control stop that the
unchanged repository normalizes is recorded with its **actual normalized
code**, not relabeled by the observer; completion/evidence_code separately
identify the harness reason. No raw exception or in-process stop object escapes.

AppendProjection uses the actual result fields and sorted six revisions;
it contains no mode/inspection-only token. InspectProjection records actual
result availability; for available, all nullable segment/revision/quantity
fields are non-null, length/hash come from actual segment bytes and quantity
is the strict integer from the actual evidence payload. An unexpected type/
missing payload/quantity invalidates projection, not the underlying method's
returned outcome. For unavailable, segment length/hash/quantity are null;
record_revision/segment_no retain the actual nullable values.
Receipt missing requires null length/hash; present requires actual length/hash.
These are observational result variants, not assertions that bytes/quantities
equal the independent expected oracle.

StepTerminal is a small **explicitly incomplete** summary, never a successful
substitute for detailed evidence. result_state is projected only if a validated
projection is retained in a DetailedObservation step; in a CapacityObservation
it is withheld for a returned operation, otherwise none. No projection is
retained in a capacity envelope. evidence is unavailable there for every step,
including previously captured steps whose detail cannot be returned.

Heads are derived from actual head rows, preserving duplicate rows in sorted
tuples, not overwriting them in maps. Control requires exactly one valid
StoreState row; corrupt/missing control makes that summary unavailable.
Counts include ChangeSet and MutationReceipt; all-table hashes cover audit
targets, chain links and receipt fields. Safe projected IDs must belong to
the admitted synthetic scenario/selections (or the fixed old-generation UUID);
unexpected text/IDs do not escape. Invalid heads/control make the summary
unavailable, never silently default to zero/null. No equality claim can be
made from unavailable evidence.

Safe result projection is append stamp/request/revisions/change hash only;
inspection availability/checkpoint/revision/segment number, segment byte
length/SHA-256 and exact integer `bom-quantity` extracted from the **actual**
returned evidence segment; receipt present/missing plus actual byte length/
SHA-256 only. No raw segment, receipt or MutationResult authority is returned.
Do not compare quantities with 2/3 in the runner to assign PASS.

HarnessCode is the closed set `harness-disabled`, `harness-input-invalid`,
`harness-factory-unavailable`, `harness-model-invalid`,
`harness-observation-unavailable`, `harness-capacity`, `harness-fault-invalid`,
`harness-cancelled`, `harness-cleanup-uncertain`, `harness-operation-failed`.
Allowlist repository codes explicitly from the inspected I2 safe-code set;
unknown/secret-bearing exception codes map to `harness-operation-failed`.
Never emit exception messages/reprs/chains, raw rows/proposals, SQL/parameters,
actor/policy data, profiles/host/database, tickets or collaborator strings.
No logging/console/file sink is added. There is no built-in expected-results
table, PASS/matched boolean, automatic qualification or execution token.

### 15.6 Finite bounds, cancellation and cleanup

Hard ceilings per call: one case, six repository operations including setup/
inspection/receipt steps (registry maximum is four), two retained groups,
six stable identities, one open session; at most 4,096 total instrumented
session/authority/clock calls plus a reserved **32 cleanup-only forwarded
calls**, and 512 sanitized lifecycle events. No budget exception starts a new
business call. Cleanup reserve covers rollback/close/aborted only, including
one extra close during disposal; disarm/unbind/dispose are each invoked at most
once per applicable step/case and perform no new SQL/authority operation.
Per capture, committed plus active images together allow 2,048 rows, 1 MiB
per binary cell and 32 MiB total **typed encoding input** (count binary cells
at raw length, not digest size). Check size while copying, not after unbounded
materialization. At most pre + two boundaries + post per operation.
Process/discard raw images sequentially after summarization; never accumulate
raw history. Returned observation encoding is at most 256 KiB.

Overflow/unknown vocabulary fails closed, without truncating into apparently
complete evidence. The following precedence and fallback are exact:

1. Invalid input/disabled fails before the factory as specified in §15.2;
   no observation is promised for invalid input. Once fingerprints exist,
   factory failure returns DetailedObservation with steps/stopped_steps empty,
   completion=stopped, evidence_code=harness-factory-unavailable and cleanup
   uncertain (factory partial cleanup is not independently observed).
2. An in-limit invalid/failed snapshot produces unavailable evidence with
   harness-model-invalid or harness-observation-unavailable respectively;
   unknown vocabulary is harness-model-invalid. It never counts as equality.
   Capture overflow or event/call/row/byte/serialized-return overflow latches
   harness-capacity. Retain the underlying operation outcome independently,
   unwind cleanup, then stop; no more registry steps run.
3. Serialize the returned record using compact ASCII-escaped UTF-8 JSON with
   named DTO fields, tuples recursively represented as JSON lists, nulls
   retained, keys sorted, no nonfinite numbers/scalar conversion. Count bytes
   incrementally. If detailed output exceeds 262,144 bytes, discard **all**
   detailed steps/images/events/results from the returned record and emit
   CapacityObservation, never a prefix of detailed evidence. Also use this
   variant for any latched harness-capacity, with the allocated StepTerminal
   summaries retained. This fixed ≤6-step envelope must fit within **16 KiB**
   and is reserved before accumulating any detail. No unsafe dynamic strings
   or variable-size payload can enter it.
4. Final cleanup is attempted before choosing the final envelope. Any failed
   disarm/unbind/dispose/close or unaccounted open session makes cleanup=uncertain;
   otherwise cleanup=closed. A null sessions_open_after is unknown, not zero.
   evidence_code precedence is harness-cleanup-uncertain > harness-capacity >
   harness-fault-invalid > harness-model-invalid >
   harness-observation-unavailable > harness-factory-unavailable >
   harness-cancelled; use the highest actually latched code. Cancellation sets
   completion=cancelled even if a higher evidence code wins, otherwise any
   evidence/control failure sets stopped; complete requires neither.
   CapacityObservation.detail_code remains harness-capacity even if cleanup
   uncertainty takes evidence_code precedence. Operation codes/results are
   never overwritten by this evidence-code precedence.

The terminal summaries are populated as operations finish, including raised/
not-started outcomes and actual commit/rollback/close tallies, in a separate
fixed-size slot array, not reconstructed from truncated evidence or expected
effects. Factory failure has no allocated step. No later failure can convert
unknown into rollback or returned into raised. If a valid result was not
released because of cancellation/late evidence failure, retain outcome=returned
but withhold its result and mark unavailable evidence.
An observer is required to produce bounded snapshots, not fetch-all then slice.

`RunControl` is an explicit cooperative synchronous cancellation port, checked
before factory work/each step, at instrumented boundaries and before normal
return. Collaborators must finish in finite local work; there are no threads,
async jobs, sleeps, polling, performance timer or wall-clock qualification.
The existing synthetic begin timeout_seconds=15 remains unchanged; it is not
proof that arbitrary injected Python code can be preempted. A hanging or
malicious collaborator cannot be contained by this in-process library.

The wrappers check RunControl before each noncleanup forwarding attempt and
after each delegate return/raise, including no-fault steps and alternate
authority calls. Check again after each capture and before top-level result
release. Cancellation or an exception/non-bool from RunControl latches
harness-cancelled or harness-fault-invalid respectively. Before delegation it
suppresses that call and raises the same private fixed stop signal; after a
delegate completes it first records the actual disposition and required
boundary image, then stops at the next noncleanup boundary **within the current
repository normalization window**, preserving the recorded delegate disposition.
If there is no later noncleanup call in that window, raise the private stop
signal at the current after-call boundary before returning to repository code;
do not wait for a nonexistent next call. This is the cancellation-specific
exception to forwarding the delegate value unchanged in §15.3, not permission
to rewrite its observed disposition. Observer-only evidence failure does not inject a stop signal
into the current repository operation. Cleanup bypasses RunControl/hooks that
have failed, but still records its actual attempts/returns/raises.

Cancellation before commit must unwind the current repository context,
discard staged effects and close resources. For cancellation first observed
at/after an append's commit attempt, distinguish these two boundaries:

1. **Repository can still normalize the stop:** while the append's
   commit/postcommit exception-normalization window is active, deliver the
   private stop signal within that window and retain the repository's actual
   raised outcome and `operation_code=commit-outcome-unknown`. In particular,
   cancellation observed in the terminal postcommit `admit` after-call must
   stop there, after recording its actual disposition and any required
   boundary image, before that wrapper returns to the repository. There is
   no next noncleanup call to wait for. A successful session commit or final
   admission delegate return alone is not a returned repository success.
2. **Repository has actually returned success:** if cancellation is first
   observed only after the repository operation has returned successfully
   (for example during post capture or before top-level result release),
   preserve `outcome=returned` and `operation_code=null`; withhold the result,
   mark evidence unavailable and set completion=cancelled with
   evidence_code=harness-cancelled unless the existing precedence selects a
   higher latched code. Do not retroactively inject a stop or relabel that
   success as `commit-outcome-unknown`.

In both cases capture actual persistence and actual cleanup; never claim
cancellation rolled back published state. The instrumented adapter must record
the actual commit disposition and required modeled-publication boundary before
delivering a post-delegate stop. Once latched,
cancel suppresses new business/receipt steps, not cleanup. No retries/fallback.
Do not swallow SystemExit/KeyboardInterrupt or other process-termination
BaseExceptions; finally cleanup is best effort, with no manufactured report
promised after process death.

Unit Tester must independently test **both** boundaries, not infer one from
the other: cancellation in the terminal postcommit admission after-call must
produce the repository-normalized raised/`commit-outcome-unknown` outcome
without requiring a later business call; cancellation first observed after
actual repository success must retain returned/null operation code, withhold
the result and report cancelled/unavailable evidence. Each test must separately
verify actual published modeled rows, delegate disposition, resource cleanup
and suppression of subsequent registry steps using independent observations.

Always disarm faults and dispose the owned case exactly once in finally.
The repository owns transaction rollback/close; disposal only releases remaining
synthetic resources, never reverses published modeled state or acknowledges/
aborts an uncertain authority intent. If a session is still open, attempt its
close once during disposal and report uncertain cleanup; no hidden second
business transaction. Factory creation must clean partial allocation on error.
Disarm/dispose/capture failures use fixed safe codes, mark evidence unavailable/
cleanup uncertain, and cannot turn an operation failure/unknown into success
or a missing snapshot into equality. Report operation and evidence failures
separately, including postcommit cleanup failure.

### 15.7 Independent gates and design choice

Options considered: extend individual repository tests only (no common
observer boundary); build another emulator/exporter (duplicate scope and
tautological evidence risk); or a small injected serial library composition.
Choose the third, retaining ADRs 0001–0005's boundaries and unchanged I1/I2
semantics. Consequence: adapters and a trustworthy independent oracle remain
test-owner responsibilities; no new persistence/security decision or live
authority is established, and no separate ADR/contract artifact is needed.

Planner and Backend separately review this section before code. Backend authors
the library, **not its tests or validation**. Unit Tester independently wraps
the existing fake, verifies all 24 schedules/sites/codes, compares summaries/
hashes against a separate direct-row oracle and executes validation. Tests must
detect no-op/wrong-site faults, unsupported SQL, missing/duplicate/extra rows,
mutated identity/revision/head/content/dataset/snapshot/audit/receipt bytes,
bad types, omitted tables, snapshot aliasing/overflow, false model identity,
secret-bearing errors and cleanup/cancel failures. Unknown commits that
published must remain published even if cleanup calls rollback.
Passing expected codes without reached/fired witnesses or complete evidence
is not coverage. Tests never use this runner's summaries/hash helper as their
sole oracle or script SQL responses from expected outcomes.

Architect and Code Reviewer subsequently review implementation independently;
Architect does not review this authored contract. No commands, tests,
installations, commits or pushes accompany this design. Preserve all ten
unrelated files; only this existing contract file is edited. No new CLI,
network/live-capable adapter, storage, schema or runtime changes are authorized.

**HANDOFF:** Planner + Backend: independently review **docs/api-contract.md
§15** for scope/evidence and implementability respectively. Reconcile only the
plan's contract path to this user-selected artifact; do not create a duplicate.
After both approvals, Backend authors the isolated harness library and Unit
Tester owns independent fakes/tests/validation. Return any unreachable phase
or required runtime change as a blocker, not an implementation workaround.

## 16. INTERNAL — inert SQL integration preparation (successor proposal)

**Status:** Architect-authored contract, **awaiting independent Planner and
Backend review**. The current successor in `docs/plan.md` is independently
**APPROVED for preparation only**. This is not approval of this section,
implementation evidence, authenticated admission or physical qualification.
The user's current artifact instruction supersedes that plan's T2/T3/handoff
contract-location wording: review this section, not a second contract embedded
in the plan. Section 15 and the historical plans remain unchanged.

### 16.1 Purpose, components and non-capabilities

The bounded future deliverables are `ontology/sql_integration_tooling.py`,
independently authored `ontology/contracts/test_sql_integration_tooling.py`
and subsequent checkpoint updates in the existing plan. Neither new path was
present in the inspected ontology tree. Stop on a later collision or a required
change to an existing public interface. No dependency/CI/runtime edits follow
from this contract.

This adds cross-case **request identity → mock preparation permit → evidence
linkage**. It does not duplicate §15's observer, fault scheduler, model or
expected-state oracle. Options considered: another runner (duplicates §15 and
creates execution scope); documentation alone (no enforceable byte/permit/
coverage boundary); this pure library (selected, but cannot attest execution).
No new storage, identity or persistence decision requires another ADR.

Data flow, entirely in memory:

1. Caller supplies fixture/selection/artifact bytes and explicitly configured
   retained validation objects; `prepare_request` validates and fingerprints.
2. Caller separately supplies a mock permit and UTC instant;
   `admit_mock_request` assesses local preparation only.
3. An independently operated **existing** mock harness may supply observations
   to its caller. This library never invokes it. `bind_mock_evidence` validates
   the eight supplied observations and binds safe summaries to their content.

No client, credential, observer, factory, clock, ledger, storage or execution
port exists. No file/environment loading, network, SQL (including reads),
driver, schema application, DDL, seed, grants, retry, cleanup runner or target
configuration. New implementation uses standard-library facilities and existing
public domain modules only; existing validator dependencies are reused, not
replaced or installed. Do not import `contracts.validate` here: it loads a
schema file on import. Do not import test factories into production.

These are **Python-only** contracts: no paths/methods, Pydantic HTTP envelopes,
HTTP status codes, headers, CORS/proxy settings, API/CLI/launcher/UI mounts or
hosted changes. The local loopback/test-identity API, catalog Schema 1.0.0,
proposed operational Schema 0.1.0, I1 hashes, I2 capabilities and hosted OBO
behavior remain unchanged. Auth/CORS for existing services is not weakened.

### 16.2 Common types, encoding and entry behavior

Below, records are exact frozen, slotted DTOs; mutable nested maps/lists,
subclasses, unknown fields, coercions and arbitrary serialization hooks are
not accepted. Tuples are immutable. Raw-input DTOs use `repr=False`; outputs
contain only the specified safe values. Constructors alone confer no trust.

* `Hash`: exactly 64 lowercase hexadecimal ASCII characters.
* `UUID`: canonical lowercase hyphenated UUID text.
* `Count`: exact integer, not bool, in `0..9007199254740991`, further bounded
  by its containing structure.
* `UTC`: exact valid calendar instant `YYYY-MM-DDTHH:MM:SSZ` (whole seconds).
  No local/naive timestamps, offsets, leap seconds or implicit current time.
* `C(x)`: compact sorted-key ASCII-escaped UTF-8 JSON, named record fields,
  tuples as arrays, nulls retained, no floats/NaN/default/string conversion.
  Traverse only the exact admitted DTO types and primitive types. Enforce
  structural/byte limits while traversing, before unbounded materialization.
* `H(label, bytes) = SHA256(ASCII(label) || NUL || bytes).hexdigest()`.
  Labels below are literal and versioned. This encoding changes no I1/I2 hash.

All three calls are keyword-only and have `enabled=False`; payload parameters
default to `None` so opt-out needs no constructed collaborators. First action:
if `enabled is not True`, return exactly
`Disabled(mode="disabled", code="integration-disabled")`, without inspecting,
hashing, importing domain dependencies for, or calling any payload object.
Only literal True enables work. Ordinary Python signature errors are caller
programming errors, not an HTTP surface.

Enabled calls return their declared DTO or raise
`IntegrationToolingError(code: IntegrationCode)` with only that fixed code in
args/message, no attached payload, cause/context display or dynamic diagnostics.
Codes are closed:

`integration-input-invalid`, `integration-capacity`, `integration-format-invalid`,
`integration-artifact-invalid`, `integration-request-mismatch`,
`integration-permit-required`, `integration-permit-invalid`,
`integration-permit-mismatch`, `integration-permit-not-current`,
`integration-evidence-missing`, `integration-evidence-invalid`,
`integration-disposition-invalid`.

Validate in order: enabled, bounded outer shape, prepared integrity, permit,
observations, dispositions, bounded output. Missing permit is distinguished
from malformed permit. Other existing validation/ordinary collaborator errors
map to the relevant fixed code; never forward their text/code/repr. Do not
swallow process-termination BaseExceptions or promise evidence after death.
No logs, console, telemetry or serialization sink is installed.

After prepared integrity validation: missing permit →
`integration-permit-required`; invalid permit type/scope/hash syntax/closed
case tuple/timestamps or non-increasing window → `integration-permit-invalid`;
malformed explicit `now` → `integration-input-invalid`; otherwise well-formed
unequal request digest → `integration-permit-mismatch`; otherwise out-of-window
time → `integration-permit-not-current`. Observation validity precedes
disposition eligibility; contradictory evidence never becomes admissible
through BLOCKED.

### 16.3 Closed request and preparation

The exact ordered `SelectedCases` tuple is:

```text
tx03-baseline-control
tx03-correction-control
tx03-correction-audit
tx03-correction-receipt
tx04-append-old-generation
tx05-unknown-published
tx10-append-precommit-fence
tx10-append-postcommit-fence
```

Matrix IDs are respectively TX03, TX03, TX03, TX03, TX04, TX05, TX10, TX10.
No subset/reordering/duplicates/extra cases, plugins or TX06. All 24 existing
cases remain predecessor regressions, not new implementation work.

```text
prepare_request(*, enabled=False, input: PreparationInput | None=None)
    -> Disabled | PreparedRequest

PreparationInput = {
  fixture_bytes: bytes, selection_bytes: bytes,
  retained_format: sql_contract.RetainedFormat,
  validator: operational_records.OperationalValidator,
  artifact_bytes: bytes, manifest_bytes: bytes,
  declared_code_revision_hash: Hash, declared_design_revision_hash: Hash,
  case_ids: SelectedCases
}  # repr=False; do not retain this in an output
```

`fixture_bytes` is canonical JSON with exactly `baseline`, `correction`,
`baseline_stamp`, `correction_stamp`, `requires_record_uid`,
`evidence_record_uid`, `effective_at`. Each command has exactly the public
`GroupCommand` fields, except `proposal` is a JSON object encoded back to its
canonical bytes before constructing that existing DTO. Each stamp has exactly
`RecordedStamp`'s `change_seq`, `recorded_at`. `selection_bytes` is canonical
JSON with exactly `baseline`, `correction`, each with the exact existing
`Selection.document()` shape. Reject duplicate JSON keys/noncanonical bytes.

Use the public constructors and `synthetic_scenario` to require the canonical
six-identity/two-group proposal pair for the supplied published synthetic
catalog and generation; compare proposal bytes, expected heads, IDs, effective
instant and both stamps. The full command metadata must match that constructor,
not arbitrary actor/reason strings. Retain source date `2026-12-01`, effective
instant `2026-12-01T12:00:00Z`, quantities 2/3 and checkpoints 10/25.
Reject the harness's reserved old-generation UUID as the request generation.
Selections require baseline revision tuple `(1,0,0,True)` and correction
`(1,1,1,False)`, with the same namespace/use-case/binding UUIDs.

The supplied validator is an explicitly trusted, already constructed pure
domain collaborator, as in §15; it is not an authentication boundary or sandbox.
It must have no IO-capable catalog-check callback. Never construct/load it
implicitly. Use public `request_hash`, `change_hash` and `canonical_bytes` to
form the two committed documents for validation, then public
`validate_history(HistoryState(generation,25,(baseline,correction)), validator)`.
This is input validation only, not repository execution or an observation
oracle. Do not call `apply_group`, `append_group`, `run_case` or any transaction.

Require `retained_format.encoded()` success and its operational schema hash
equal to the validator's public `schema_hash`. Other retained reader/catalog/
canonicalizer fingerprints remain **trusted supplied declarations**, not
verified implementation/schema bytes; no private validator schema inspection.
Record that limitation explicitly. Never copy §15's private input fingerprint
algorithm. Run `check_artifact(sql_bytes=artifact_bytes,
manifest_bytes=manifest_bytes)`; its checksum/manifest check proves neither
routines nor target installation. Execution/activation stay false.

Every supplied byte document above is nonempty and at most 1 MiB; existing
canonical document limits also apply to each reconstructed committed group.
Maximum four supplied byte documents = 4 MiB. No truncation or compressed input.

```text
PreparedRequest = {
  mode: "mock-preparation-only", contract: "sql-integration-preparation-v1",
  case_ids: SelectedCases,
  fixture_hash: Hash, selection_hash: Hash,
  artifact_hash: Hash, manifest_hash: Hash,
  retained_format_hash: Hash, harness_retained_format_hash: Hash,
  declared_code_revision_hash: Hash, declared_design_revision_hash: Hash,
  fingerprint_assurance: "supplied-bytes-and-declared-retained-validator",
  identity_scope: IdentityScope,
  request_digest: Hash
}
IdentityScope = {
  generation: UUID, namespace_uid: UUID, use_case_uid: UUID, binding_uid: UUID,
  catalog_version_uid: UUID, record_uids: tuple[UUID,exactly=6,sorted,unique],
  baseline_request_id: UUID, correction_request_id: UUID
}
```

Hash the four actual supplied byte strings with respective labels
`qm-sql-prep-fixture-v1`, `qm-sql-prep-selection-v1`,
`qm-sql-prep-artifact-v1`, `qm-sql-prep-manifest-v1`.
`retained_format_hash = H("qm-sql-prep-retained-v1", retained_format.encoded())`.
Separately, `harness_retained_format_hash` is plain SHA256 of those encoded
bytes, matching §15; it is not the domain-separated hash above.
`request_digest = H("qm-sql-prep-request-v1", C(all other PreparedRequest fields))`.
Derive scope IDs from validated inputs, never a separate caller allowlist.
Code/design hashes are declarations only. Outputs never retain raw bytes,
validator, catalog, group/command objects or artifact assessments.

### 16.4 Separate mock preparation admission and permanent blockers

```text
MockPreparationPermit = {
  scope: "mock-preparation-only", request_digest: Hash,
  case_ids: SelectedCases, not_before: UTC, expires_at: UTC
}
admit_mock_request(*, enabled=False, prepared: PreparedRequest | None=None,
                  permit: MockPreparationPermit | None=None, now: UTC | None=None)
    -> Disabled | AdmissionAssessment
AdmissionAssessment = {
  mode: "mock-preparation-only", request_digest: Hash, permit_digest: Hash,
  assessed_at: UTC, not_before: UTC, expires_at: UTC,
  admitted_for: "local-evidence-preparation",
  missing_evidence: SelectedCases, readiness: Readiness,
  admission_digest: Hash
}
```

Revalidate exact prepared shape/digest. Require permit scope, request and case
tuple equality, `not_before < expires_at` and `not_before <= now < expires_at`.
`permit_digest = H("qm-sql-prep-permit-v1", C(permit))`;
`admission_digest = H("qm-sql-prep-admission-v1", C(all other assessment fields))`.
Do not read a system clock. AdmissionAssessment has no executed/matched flag.
The admission alone has all cases missing; no evidence has been submitted.

These DTOs/digests are forgeable local metadata, not signatures, issuer
verification, grants, anti-replay, single-use records or capabilities.
Repeated use is allowed within the window; there is no ledger. In particular,
admission does **not** permit execution even against a synthetic SQL target.
Neither a named target reference nor any target permit is an accepted field.

`Readiness` is exactly `{execution_permitted: False,
activation_permitted: False, open_levels: ("Q","S","R","H"),
blockers: tuple[Blocker,...]}`. Every assessment and bundle returns the same
following ordered blockers; no supplied reference/completion assertion removes
them. Each Blocker is exactly `{code, owner}` from this table (seven, below the
ceiling of 64; no free-form text):

| code | owner | Meaning; not established by this module |
|---|---|---|
| `target-permit-required` | `SQL/Sec/Ops/Data` | Separate named target/users/operations/fault/window/isolation/cleanup authorization under validation §6. |
| `profile-identity-unqualified` | `Operator/Identity/Network` | Q1 exact protected Government profile, OBO/certificate/TLS/driver/network. |
| `routines-enforcement-unqualified` | `Backend/SQL/Sec` | Q2–Q3 routines, direct-DML denial, constraints/types/locking/deadlines/errors. |
| `authority-recovery-unqualified` | `Sec/Ops` | Q6 durable independent policy/fence/journal/watermark/recovery authority. |
| `formats-domain-history-unaccepted` | `Data/Ops` | Q4/Q7 retained readers, synthetic manifest and domain/history gaps. |
| `retention-custody-unaccepted` | `Governance/Records/Ops` | Q5/Q7 retention/evidence custody. |
| `human-acceptance-required` | `SQL/Sec/Ops/Data` | Separate human operational/security/records acceptance. |

Q8 API/UX is not an inert-preparation prerequisite or permission to wire.
Customer concurrent-user/load/isolation certification is excluded, not added
as a mandatory work package. SQL target isolation limits still need their own
future permit. Mock clocks are not qualified SQL clocks.

### 16.5 Evidence binding, reported dispositions and custody

```text
bind_mock_evidence(*, enabled=False, prepared: PreparedRequest | None=None,
                  permit: MockPreparationPermit | None=None,
                  admission: AdmissionAssessment | None=None,
                  now: UTC | None=None,
                  entries: tuple[EvidenceEntry,exactly=8] | None=None)
    -> Disabled | EvidenceBundle
EvidenceEntry = {
  observation: sql_validation_harness.HarnessObservation,
  link: EvidenceLink,
  disposition: "PASS"|"FAIL"|"BLOCKED"|"NOT RUN"|"N/A",
  reason_code: DispositionReason
}  # repr=False; observations are supplied, never fetched/executed
EvidenceLink = {
  case_id: SelectedCase, request_digest: Hash,
  observation_digest: Hash, executor_reference: Hash
}
```

`EvidenceLink` is a public DTO exported by `sql_integration_tooling`, with
`frozen=True`, `slots=True`, `repr=False` and this exact keyword-only constructor
(all fields required; no defaults or additional fields):

```text
EvidenceLink(*, case_id: SelectedCase, request_digest: Hash,
             observation_digest: Hash, executor_reference: Hash)
```

`EvidenceEntry.link` requires that exact type, not a map or subclass.
Construction is inert; enabled boundary validation enforces the existing
field/linkage rules below. Its canonical encoding uses these same four named
fields, so naming the DTO changes neither the wire shape nor hash domains.
This clarification awaits independent Planner + Backend re-review; no author
approval is asserted.

Revalidate prepared/permit/admission digests, matching window/request/permit
and current time; require `admission.assessed_at <= now`. Exactly one entry
per selected case, in request order; matrix IDs must match. Missing entries
raise `integration-evidence-missing`; duplicate/extra/foreign/malformed entries
raise `integration-evidence-invalid`. Do not manufacture NOT RUN observations.

Admit only exact §15.5 detailed/capacity DTO variants and recursively validate
their documented closed shapes, vocabularies, ordering, counts, nullability
and §15.6 bounds. Dataclass construction/type hints are not validation.
Use §15's documented table/code/event vocabularies, not imports of private
helpers or a generic dataclass serializer. Restrict projected UUIDs to the
derived identity scope and the fixed old-generation handle where §15 permits
it. Require mode `mock-sql-only` and retained hash equal to the prepared
`harness_retained_format_hash`. Unsupported fields/strings reject; never echo.

Each `C(observation)` is at most 262,144 bytes; eight total at most 2,097,152
bytes. Compute
`observation_digest = H("qm-sql-prep-observation-v1", C(observation))`
over **all** admitted observation fields, not just the output projection;
require link digest/request/case equality. A reference is a Hash only, never
a path/URL, fetched object or authenticated executor identity.
The harness's original `input_hash` and `executor_reference` are explicitly
**reported provenance**. This library cannot recompute that private input
hash, prove invocation identity, detect a dishonest executor or prove that
the declared checkout/fixture produced these observations.

Reason pairs are closed: PASS/`executor-pass`, FAIL/`executor-fail`,
NOT RUN/`executor-not-run`, N/A/`executor-not-applicable`;
BLOCKED permits `executor-blocked`, `evidence-incomplete`, `capacity`,
`evidence-unavailable`, `cleanup-uncertain`, `fault-unreached`.
All are executor assertions, including PASS, not evaluator verdicts or
automatically assigned scores. N/A does not remove a selected case or close
any matrix row.

PASS additionally requires a detailed complete observation, no evidence_code
or stopped steps, cleanup closed with sessions_open_after=0 and no raised
cleanup action, all required pre/boundary/post evidence available, and a
retained result projection for every returned operation. Require the complete
documented §15.4 step schedule for that case and fired required fault witnesses;
controls require no fault. Unreached/armed/invalid faults, unsupported statements,
capacity, unavailable/stopped/cancelled evidence or uncertain cleanup forbid
PASS. These are **necessary completeness checks only**, not comparisons against
an expected-state oracle. Invalid PASS rejects; never silently downgrade it.

In particular, actual operation codes/outcomes are preserved independently of
disposition. `commit-outcome-unknown` may accompany an executor PASS for an
expected ambiguous-outcome scenario, but never becomes append success.
A receipt inspection is its own step, not replay or an append acknowledgement.
Persisted modeled rows, missing receipts or cleanup rollback are not proof of
rollback/success. No automatic lookup, replay, recovery or scoring.

```text
EvidenceBundle = {
  mode: "mock-preparation-only", request_digest: Hash,
  permit_digest: Hash, admission_digest: Hash, bound_at: UTC,
  provenance_assurance: "executor-reported-not-attested",
  cases: tuple[CaseEvidence,exactly=8], readiness: Readiness,
  bundle_digest: Hash
}
CaseEvidence = {
  case_id: SelectedCase, matrix_id: "TX03"|"TX04"|"TX05"|"TX10",
  observation_digest: Hash, reported_harness_input_hash: Hash,
  reported_executor_reference: Hash,
  disposition: Disposition, reason_code: DispositionReason,
  completion: "complete"|"stopped"|"cancelled",
  evidence_code: HarnessCode|null, cleanup: "closed"|"uncertain",
  evidence_availability: "available"|"unavailable",
  steps: tuple[BoundStep,max=6]
}
BoundStep = {
  step_no: StrictInt[1..6], selector: "B"|"C"|"I10"|"I25"|"L",
  outcome: "returned"|"raised"|"not-started", operation_code: OperationCode|null,
  fault_status: "none"|"armed"|"unreached"|"fired"|"invalid",
  commit: Tally, rollback: Tally, close: Tally,
  pre_digest: Hash|null, boundary_digests: tuple[Hash,max=2],
  post_digest: Hash|null, result_digest: Hash|null
}
```

HarnessCode, OperationCode and Tally retain §15's exact closed meanings.
For available images use `H("qm-sql-prep-snapshot-v1", C(SnapshotSummary))`;
for available result projections use
`H("qm-sql-prep-result-v1", C(ResultProjection))`. Null means unavailable,
not empty state/equality. Boundary digests cover available images in original
order; the full observation digest also binds labels/call numbers/unavailable
markers. Terminal/capacity summaries have null image/result digests and empty
boundary_digests, preserving their actual terminal codes/counters.
Evidence availability is available only when all required detailed evidence
is present; it is unavailable for any capacity/stopped-step/unavailable detail.
Merge detailed and terminal step slots by step_no without inventing steps.

The **supplied full observations** contain all-table counts/heads/audit/
receipt/clock/hashes and detached boundaries. This bundle retains content-bound
references and the bounded projection above, not another copy of that detail.
The executor must retain the matching observations separately under its
explicit custody policy; this module neither writes them nor verifies durable
availability. A hash alone is not retrievable or durable evidence. No claim
of independently durable evidence follows from normal return.

`bundle_digest = H("qm-sql-prep-bundle-v1", C(all other bundle fields))`.
PreparedRequest/AdmissionAssessment each have a 16 KiB encoding ceiling;
EvidenceBundle has a 65,536-byte ceiling including its digest. Overflow raises
`integration-capacity`, never truncates or returns partial/PASS evidence.
No raw fixture/rows/SQL/parameters, arbitrary text, exception messages,
actor/policy/ticket data, hosts/databases or credentials enter outputs.

### 16.6 Independent gates and limits of acceptance

Planner reviews scope/provenance/evidence and Backend separately reviews public
interface feasibility, strict DTO validation and capacities. Neither disposition
is supplied here; Architect does not review this authored section. In particular,
an unavailable public validator or need for private schema/hash access is a
blocker, not permission to change the predecessor or import a file-loading
validator. Trusted injected validation is not malicious-code containment.

After both contract approvals, Backend owns the one module; an independent
tester owns the narrow boundary tests, including one existing-factory
observation-binding test, not a second SQL emulator or 24-case oracle.
Existing harness regressions remain independent evidence. Plan T6/T7 then
govern independent execution/review against exact candidate bytes.

This contract authoring ran no code/tests, installs, git mutations or live
calls. Nothing here establishes DNS/TLS/OBO/permissions, physical SQL
transactions/atomicity/fencing/restore, authenticated approval, customer
concurrency, target readiness or production readiness. Later real reads/writes
need a separately reviewed plan and a separate named-target permit under
`fabric-sql-ontology-validation.md` §6; this module cannot enable them.

**HANDOFF:** Planner + Backend independently review **docs/api-contract.md §16**
before implementation. Reconcile only the successor plan's contract-location
references to this user-selected existing artifact; do not duplicate §16 in
the plan or modify §15. Preserve unrelated `.github/agents/` and
`docs/architecture/InteractiveUIforOntology.md` unread and unchanged.

## 17. PROPOSED — independent Government authority foundation

**Date:** 2026-12-15 UTC. **Status:** Design independently Planner-approved and
accepted by the user's merge of PR #76. AF2 implements the separate default-off
provider in [`ontology/authority_foundation/`](../ontology/authority_foundation/);
implementation/test review is a distinct checkpoint.
AF2 source, SQL artifact, tests, dependencies, CI and documentation are
independently Code Reviewer approved; this is not live-use approval.
Security/identity/platform/records/operations qualification remains pending.
The independent pre-write authority gate is preserved. No service is provisioned,
no platform capability qualified, and no live action authorized.
Decision and alternatives: [ADR 0006](adr/0006-independent-government-authority-foundation.md).

### 17.1 Exact result and compatibility boundary

The smallest useful result is a real, default-off provider capable of durably
establishing its own independently approved genesis and current administrative
policy, recording their full history, and refusing stale/incomplete authority.
It is not another mock-only preparation library. Its eventual implementation
includes the SQL and witness adapters; mocked tests alone cannot qualify it.

This section implements the *design* obligations of architecture §10.4,
ADRs 0003–0005 and `ontology/sql_contract.py:AuthorityFence`, not their live
activation. It does not redefine or wire that synthetic Python interface.
The existing I2 dependencies remain synthetic-only. Existing local SQLite,
loopback API/UI, hosted application, native initializer/query registry, SQL
artifacts/manifests, physical/format IDs and refusal behavior remain unchanged.

The first provider has one registered prospective ontology target and one
provider history. It can establish provider genesis, replace the bounded
administrative policy and inspect its own fence/receipts. All ontology
operations are disabled: no bootstrap, catalog import, release, assignment,
binding, evidence, reads/plans/execution or application activation. The future
first-draft writer, its schema extension, transaction/outcome-verification
profile and authority adapter require their own reviewed contract. This
foundation does not grant those operations by naming the prospective target.
No arbitrary event, SQL, repair, grant, policy language or target-registration API.

### 17.2 Concrete topology and independent trust

**2026-12-15 Linux VM/DNS amendment — APPROVED, DESIGN DOCUMENTATION ONLY.**
Independent Planner `0c38b6a2` returned APPROVED with no findings, as relayed
in the review handoff; not author self-approval.
The witness topology/identity text below proposes the witness-only change to
ADR 0006's originally accepted App Service selection. Prior approvals retain
their original scope; this amendment is not executable or deployment approval.

| Component | Selected proposed implementation and responsibility |
|---|---|
| Journal | A separate Fabric Government SQL **database**, preferably in a separately administered workspace, outside `ontology_i2` backup/restore and ordinary ontology administration. Contains full canonical intents, ordered outcomes and current projections. Not merely another schema in the ontology database. |
| Witness/coordinator | A dedicated, separately administered Azure Government Linux VM running the separate witness. Validates human assertions; uses certificate-backed human OBO for journal SQL; owns the closed transaction protocol and authenticated witness responses. No existing hosted-app or initializer mount. Linux is the default; Windows requires a demonstrated requirement and a new design decision. |
| Immutable witness ledger | Dedicated Government Blob account/container with locked, inherited immutability effective at object creation, no overwrite/delete/version removal during the approved operating interval. One signed, reconstructable checkpoint per journal event at a deterministic sequence key. Independently administered from both SQL databases and the mutable head account. |
| Serialization head | Separate Government Blob account containing one conditional-write/CAS head object. Serializes witness operations and records busy/pending state. Recoverable projection only; **not** the independent proof of currentness. No lease-expiry-based recovery. |
| Signing | Government Key Vault asymmetric signing key, exact version pinned; witness may sign/verify only. Custodians control key management and retained public verification material. Separate approval keys, inaccessible to witness runtime, authorize genesis/policy/recovery decisions. |
| Root of trust | Independently approved deployment/root manifest pins provider epoch, exact storage/database identities, immutable namespace, retained formats/build and approval/signing public-key versions. Records/security custody retains the signed root and genesis outside the two SQL restore domains. Requests cannot replace these pins. |

Government endpoint families are proposed allowlist constraints, not wildcard
grants: Entra `login.microsoftonline.us`, Fabric SQL
`*.high-database.fabric.microsoft.us`, Blob
`*.blob.core.usgovcloudapi.net`, Key Vault `*.vault.usgovcloudapi.net`.
Use exact protected identities, explicit qualified audiences/scopes and primary
storage endpoints; no commercial defaults, secondary/geo failover, redirects,
automatic account discovery or implicit credential chains.

**Witness identity is not a suffix allowlist:** one independently approved
exact bare DNS hostname is pinned in the protected root. Demonstrate DNS
control, independently approve its matching TLS certificate identity and
maintain separate protected TLS-key custody. No wildcard admission, aliases,
discovery, request-selected host, port suffix or host rewrite is permitted.
A DNS suffix or certificate alone proves neither Government hosting nor
independent control. Compute and every supporting resource/service must be
Government; no actual DNS name, region, SKU, principal, DNS/certificate
issuance/control mechanism or service feature availability is selected.
Commercial-Azure fallback is forbidden.

**Hostname grammar clarification — independently Planner APPROVED;
implemented in the separately authorized offline checkpoint.**
`Root.api_host` is syntactically eligible **only if all** of
the following hold on the supplied string, without transformation:

- It contains only lowercase ASCII letters `a`–`z`, digits `0`–`9`, hyphens
  and ASCII dots; total length is 3–253 ASCII characters (bytes).
- It consists of at least two nonempty dot-separated labels, each 1–63
  characters. Each label must fully match
  `[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?`: first/last characters are
  alphanumeric; hyphens are interior only. Repeated interior hyphens are
  allowed except for the IDNA exclusion below.
- The final label additionally starts with `[a-z]`. Single-character labels
  are allowed, including the final label; single-label hostnames are not.
  Numeric-only labels are allowed before the final label, never as that label.
- No label starts with `xn--`. Unicode names and ASCII IDNA A-labels are both
  rejected; no IDNA encode/decode or Unicode normalization is performed.

Thus empty labels, leading/trailing dots, uppercase/mixed case, whitespace,
underscores, wildcards, URLs/schemes, userinfo, paths, queries, fragments,
percent escapes, brackets and port suffixes are rejected, not repaired.
IPv4/IPv6 literals are rejected, including bracketed IPv6, zone identifiers
and integer/short/octal/hexadecimal IPv4 spellings: dots/label count,
letter-leading final label and the character rules exclude these forms.
No trimming, lowercasing, trailing-dot removal, URL parsing, DNS resolution,
search-domain expansion, alias discovery, default or request-derived host
selection is permitted by this eligibility check.

This deliberately chooses a bounded native-ASCII DNS subset over general
DNS/IDNA acceptance; the letter-leading final label excludes numeric-address
ambiguity without a resolver or new dependency. It uses the existing
`re.fullmatch`/`require` validation pattern in `Root.check()`, retaining
`422 invalid-protected-configuration` for syntax failure. Syntax alone
confers no admission: retain the exact, unmodified manifest `api_host` pin
comparison and root hash checks, direct ASGI TLS, exact certificate DNS SAN
identity and exact ASCII Host equality (no `:443`) under §17.7. Neither
`azurewebsites.us` nor any other suffix establishes Government placement,
DNS ownership or independent approval; those remain separately required.

**Deliberate compatibility:** lowercase non-IDNA legacy
`<label>.azurewebsites.us` names satisfying these bounds remain syntactically
eligible (for example, synthetic `witness-1.azurewebsites.us`); independently
approved names such as synthetic `witness.example` become syntactically
eligible too, not authorized targets. The old regex also accepted invalid
labels such as `-witness.azurewebsites.us`, `witness-.azurewebsites.us` and
labels longer than 63 characters; the new grammar rejects them without a
legacy exception. Formerly regex-accepted `xn--` labels are also deliberately
excluded. No existing root is rewritten or grandfathered, and no actual
target/live compatibility or readiness is asserted.

**Current executable state:** the separately authorized offline checkpoint
replaced only `Root.check()`'s `api_host` syntax predicate in
`ontology/authority_foundation/config.py`. It now enforces the grammar above
rather than the historical `[a-z0-9-]+\.azurewebsites\.us` restriction.
Per the supplied handoff, implementation and independently authored tests
are Code Reviewer APPROVED following focused offline validation. This closes
only the hostname-syntax implementation gap, not exact-target qualification,
deployment or live-use gates. Manifest/hash pinning, root format, binding,
loader, launcher and API behavior are unchanged. Direct ASGI TLS/exact Host
remain §17.7; all WR-I owner gaps and the unavailable production adapter
remain blockers. No actual root migration, target/live compatibility or
readiness is established.

The explicitly pinned Storage OAuth scope is
`https://storage.azure.com/.default`. Microsoft documents
[`https://storage.azure.com/` as the shared Storage resource for all public and sovereign clouds](https://learn.microsoft.com/en-us/azure/storage/blobs/authorize-access-azure-active-directory#microsoft-authentication-library-msal).
It is a token audience, not a network destination or selection of commercial
Azure. Token requests still use Government Entra and all Blob requests use the
exact approved Government accounts above. Do not invent a
`https://storage.azure.us/.default` audience or introduce scope/endpoint fallback.

The official [Government endpoint comparison](https://learn.microsoft.com/en-us/azure/azure-government/compare-azure-government-global-azure)
and [generic immutable Blob overview](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview),
plus the supplied [generic concurrency reference](https://learn.microsoft.com/en-us/azure/storage/blobs/concurrency-manage)
(strong consistency and `If-Match`/HTTP 412), are design references supplied
during assessment. They do **not** establish
Government availability of the selected conditional-write/immutability APIs,
strong listing/read semantics, regional durability or the necessary permissions.
The concurrency article's fetch/retry pattern is **not** this protocol: a 412
ends the attempted transition as a conflict/unknown outcome according to its
stage, never an automatic fetch/retry, refreshed-head write or tail adoption.

**Non-rollback assumption, explicit and qualification-blocking:** the immutable
namespace must offer a complete current primary-endpoint inventory, immutable
create-only slots and protection against removal/namespace rollback for the
entire operating interval. Exact container/account identity must remain pinned.
Restoring/replacing/rewinding that namespace is not an allowed maintenance
operation. The head and SQL may be restored only into quarantine.

If this assumption cannot be qualified, this candidate cannot establish a
trusted current frontier. Stop; require a separately designed independently
monotonic witness. Do not substitute TTLs, timestamps, nonces, signatures,
cached manifests or a mutable pointer for the missing guarantee.

The trusted computing base includes approved witness code/deployment, current
identity verification and the independently administered storage controls.
Collusion/compromise of these trust domains is not defeated by a hash chain or
Key Vault signature. SQL administrators alone must not be able to forge a
current accepted witness state. Privileged deployment/configuration and
permission changes require independent recorded approval; no tamper-proof claim.

### 17.3 Role custody, identity and credentials

Roles describe separation of duties, not selected people or provisioned grants.
Actual tenant/principal/object IDs remain protected configuration.

| Role | Authority; prohibited combination for this pilot |
|---|---|
| Journal Operator | Authenticated human allowed to execute the closed provider routines in exact scope; cannot approve own genesis/policy/recovery or administer witness storage/signing. |
| Security Authority Approver | Approves root, scope and policy using an independently controlled approval key; distinct from initiating operator and runtime/deployment/storage administrators. |
| Records/Recovery Approver | Independently approves retention/custody and genesis/recovery manifests; distinct from initiating operator and Security Authority Approver. |
| Journal Administrator | DDL/recovery only in separately approved windows; no witness account/key administration or routine operational approval. |
| Witness Deployment/Head Custodian | Approved witness VM/host deployment and head account administration; no immutable-ledger/key/SQL administration or approval-key use. |
| Immutable Records Custodian | Locked Blob retention/holds and inventory custody; no SQL/head administration or witness deployment. |
| Signing Custodian | Key lifecycle/public verification custody; no witness deployment, SQL/head/immutable-account administration or operational approval. |
| Witness Runtime | Narrow data-plane access below; cannot approve, deploy itself, change retention, rotate keys or administer accounts. |

Security/records owners must verify these role exclusions and approve break-glass
custody before provisioning. Break-glass use immediately fences the provider;
it never silently enables a direct-DML or signature bypass.

Human API authentication validates Government issuer/tenant, signature, audience,
lifetime, approved client, delegated scope and tenant-local oid before any
resource lookup. Reject app-only tokens, mock/asserted actors and policy supplied
through headers. Current approved policy maps validated identities to roles and
scope. Approval signatures are checked against pinned role keys/current policy;
an approval file's presence, owner label or private permit is not authority.

Two explicit, distinct certificate-backed confidential clients:

* **Journal OBO client:** validates the incoming human assertion and obtains
  that user's delegated SQL token. Journal routines enforce a nonspoofable
  correspondence between SQL delegated principal and authenticated tenant/oid;
  caller-writable session context is insufficient. No application-only SQL
  permission. Journal reads, reconciliation reads and receipt inspection also
  require current human OBO. Future ontology verification reads must obey the
  same per-user rule and are not enabled here.
* **Witness-only client:** explicitly injected certificate credential for
  Government Storage and Key Vault data-plane calls only. Custom least-privilege
  surfaces permit immutable-ledger read/list/create, head read/CAS-update and
  exact-version key sign/verify; no immutable overwrite/delete, retention/key
  management, SQL or Entra policy mutation. Validate that the selected platform
  can enforce those surfaces. It never authenticates the human or supplies
  missing SQL delegation.

No managed identity, default credential chain, Azure CLI credential, SQL service
principal or alternative authentication fallback in this provider. Runtime
certificates are protected deployment inputs under credential custody, distinct
from the Key Vault signing/approval keys; do not introduce a circular
"fetch the only bootstrap credential using itself" setup. All token caches are
request-local/in-memory. Rotation requires approved pinned-config changes and
retention of old verification material; never select "latest".

No background journal polling/reconciliation with an application SQL identity.
Without an admitted human/OBO session the service remains unavailable for
currentness checks. This availability cost is deliberate for the bounded
operator foundation, not a proposal for unattended application activation.

### 17.4 Logical storage, bytes and finite capacity

New provider physical ID: `authority-foundation-1`; canonical event format:
`authority-foundation-json-1`. These do not replace I2/I1 IDs.
[`journal.sql`](../ontology/authority_foundation/journal.sql) is an authored,
unexecuted provider artifact for the separate journal database, not an I2
migration or permission to submit DDL to any live target.

| Proposed journal structure | Required keys/invariants |
|---|---|
| `ProviderState` | Singleton; provider UUID/epoch, last event sequence/hash, current policy version/hash, prospective target root hash, fenced mode. Expected epoch checked under SERIALIZABLE update lock before receipt interpretation or effects. |
| `JournalEvent` | PK sequence, unique event UUID; operation UUID and phase; prior event hash; provider epoch; authenticated actor reference; operation/intent hash; recorded UTC; exact canonical bytes/hash. Append-only. Unique `(operation UUID, phase)`. |
| `ProviderPolicy` | Append-only version/full canonical bytes/hash; originating event FK. No overwriting past policy. |
| `OperationReceipt` | Unique operation UUID; initiating tenant/oid reference, request hash, terminal outcome `committed|aborted`, terminal event reference and safe result bytes/hash. SQL terminal event/policy projection/receipt commit together. Receipt is not usable as a terminal result until witnessed. No terminal receipt for a prepare alone. |

All proposals are relational constraints plus trusted routine validation;
constraints alone cannot authenticate actors or validate signatures.

Canonical JSON uses sorted object keys, ASCII escaping, compact separators,
no nonfinite numbers/duplicate keys, preserved array order and bounded UTF-8
input, consistent with retained I1 encoding but under a distinct hash domain.
Hash the canonical document with the self-hash/signature fields excluded;
sign `domain || canonical checkpoint bytes` with the exact pinned key version.
Domain strings distinguish requests, intents, events, policy, approvals and
checkpoints (`authority-foundation-<kind>-v1`). Retain original submitted
manifest SHA-256 separately from canonical intent hash. A digest alone is
never a reconstructable intent.

Each immutable slot is named by a fixed-width sequence (1..128) in the single
pinned epoch namespace. Its signed checkpoint retains **the complete canonical
journal event**, including complete before/after provider state and policy for
genesis/policy intent, or an exact immutable prepare-slot reference/hash for an
outcome. Thus copying the immutable namespace plus root/retained formats can
reconstruct every proposed change and its outcome without either SQL backup.
The checkpoint includes event hash, previous slot hash, operation/phase,
pending operation ID, acknowledged terminal frontier, policy version/hash,
provider epoch, target-root hash, signing-key version and checkpoint hash.
No tokens, passwords, private keys or connection strings in these bytes.

The mutable head contains those frontier fields, exact latest checkpoint
reference/hash and `phase=idle|busy`, `busy_operation_id: UUID|null`, plus storage
ETag. ETag is used only for conditional writes, never as durable authority.
No caller chooses object names, keys, accounts, SQL identifiers or signing keys.

Proposed hard bounds (qualification may reject them, not silently widen them):

* One provider epoch, one prospective ontology target, one in-flight operation;
  no queue, batching, paging, parallel writers or automatic retry.
* At most 128 journal events/checkpoints, 32 distinct **mutating administrative
  operation UUIDs** (genesis, policy changes and approved recovery operations),
  16 policy subjects and 16 committed policy versions. Prepares/outcomes for the
  same UUID consume one mutation allowance, not one each. Confirmed aborts and
  uncertain mutations consume their allowance; never refund it. Read-only
  checks/receipt inspections do not consume these 32 allowances or append
  journal events. Exhaustion stops new mutations, not admitted inspection
  within the operating window. No automatic epoch/namespace rotation.
  Reservation of a mutation in the head consumes its allowance before effects;
  carry the cumulative count in ProviderState, head and signed checkpoints.
  A head-only failed reservation stays fenced until approved reconciliation
  durably accounts for it; do not infer a refund from absent SQL/event rows.
  Conflicts/authentication/input failures before reservation consume no mutation
  allowance. Every request, including reads/rejections, is independently subject
  to the single-in-flight/no-queue rule and the 60-second request bound.
* HTTP decoded request <=64 KiB, response <=128 KiB, error <=8 KiB; intent
  <=32 KiB, canonical event <=48 KiB, signed checkpoint <=64 KiB. Entire immutable
  inventory <=8 MiB. All limits apply before allocation/write/signing.
* JSON depth <=12, strings <=1,024 characters except fixed canonical byte
  fields; role/operation lists <=8 items. UUID/hash/counter types from §3;
  provider event counters restricted to 0..128.
* Each verification scans the whole bounded immutable inventory (<=128 slots,
  at most 129 list entries to detect overflow), and the matching complete SQL
  event history. No prefix-only/latest-only acceptance or hidden continuation.
  At most 16 list pages per scan; continuation after that fails closed.
  At most three full verification scans per request (read-only admission,
  under-barrier proof, final disclosure proof), <=24 MiB immutable bytes and
  48 list pages total. These are sequential phases, not retry attempts.
* Per downstream call <=15 seconds; overall request/SQL transaction <=60
  seconds including authentication, signing, storage and cleanup. No SDK
  retries, redirects or unbounded waits. A deadline does not expire a busy fence.
* Retention duration is **not assigned** here. Records approval of a finite
  operating interval and retention covering all events, approvals, verification
  keys and recovery evidence is required before genesis. Stop before that
  interval ends or protection could lapse. No automatic purge/hold release.

The approved operating window is the immutable root/genesis interval
`[approved_operating_start, approved_operating_end)`, not a request option or
policy-change extension. Use a qualified UTC clock with a configured maximum
error <=1 second; inability to bound the clock fails closed. Before admission
proof reads, head reservation, every SQL/Blob/signing effect, terminal
acknowledgement and disclosure, the entire current clock-error interval must be
inside that window. Before reservation additionally require that its upper
bound plus the full 60-second request budget is strictly before the end.
Recheck at each stage and immediately before output; an earlier check is not
permission to finish after expiry. No proof/receipt success outside the window.
Expiry or clock uncertainty after reservation leaves the operation fenced and
the result unknown; no automatic abort, fence release or window extension.
Out-of-window recovery/records inspection needs a separately approved ceremony,
not an exception in these routes. The clock/window limits admission only; they
do not establish frontier currentness or expire an unresolved intent.

These are provider administrative bounds, not the 1 MiB catalog-storage limit.
No existing operator helper/native transport is assumed to implement them.

### 17.5 Genesis and full currentness proof

**Genesis is an explicitly approved ceremony, not first-request auto-seeding.**
The two independent approvers sign the exact root/genesis intent: provider
epoch, pinned resources/formats/build/keys, initial full policy, deny-all
ontology capability, prospective target identity hash, finite operating window
and retention approval reference. Signatures authorize only those exact bytes.
Runtime also requires the currently authenticated initiating operator and
independently checked role bindings. Protected initial root/key bindings are
installed through approved deployment custody, not accepted from the request.

Before effects verify complete absence of journal rows, head and immutable
objects under the exact preapproved namespace. Existing/partial state is a
conflict, never adoption/reset. Reserve the absent head using create-only CAS;
write and commit event 1 plus initial policy/receipt using human OBO, then create
and verify the locked immutable genesis checkpoint. Apply the final-admission,
cleanup and release rules below before CAS to idle or genesis success.
Return genesis success only after independent-inventory and SQL equality checks
and admission under the now-established initial policy. Genesis's pre-reservation
admission comes only from the independently approved root/role bindings and
signatures, not a nonexistent current policy.
The provider is now `established`, but the ontology remains
`uninitialized-and-fenced`: no ontology generation or StoreState is created.
Initial absence alone proves nothing about another target/namespace; exact
identities and no prior provider epoch are independently approved in the root.

**Every check/write/outcome starts with fresh verification, not a cached
certificate of currentness:**

1. **Preliminary authentication is not current-policy admission.** Validate
   human identity, protected tenant/client/operator admission and human OBO
   first. These checks permit only bounded read-only verification through the
   closed SQL verification surface; they grant neither head access effects nor
   disclosure of policy/frontier to the caller. Unknown subjects fail here.
   Read the head without writing. Busy/missing head fails closed. A cached or
   backup-local policy must never authorize reservation.
2. **Read-only current-policy admission before reservation:** enumerate the
   entire immutable history and compare complete SQL/head/policy as in steps
   4–5 below, using the observed idle head. Reread the head and require its
   ETag/frontier unchanged throughout this proof. Require the exact action and
   target scope under that proven current policy (and same initiating subject
   for receipt inspection). An unadmitted/revoked subject causes no head CAS,
   SQL write, signature or durable fence. If currentness cannot be proven,
   return a safe refusal without attempting to "establish" it by reservation.
3. Only the currently admitted subject may reserve `idle -> busy` using that
   **same** verified ETag and frontier, including any client expected-frontier
   precondition. A concurrent policy transition changes the head, so a stale
   admission cannot reserve it: CAS failure ends the request without retry or
   refreshed-head adoption. A missing head after genesis is a fault.
4. With the serialization barrier held, enumerate the **entire** pinned
   immutable namespace from the qualified primary endpoint. Require contiguous
   slots 1..N, exact signatures/format/epoch/root and prior-hash chain, no extra
   objects/versions/unrecognized keys, and no unexplained outcome/prepare.
   Verify locked immutability/protection through the approved operating window.
5. Under the journal lock compare all SQL events/projections/receipts against
   that complete chain and the exact head frontier; verify current full policy.
   Require no pending intent for a normal check/new operation. Head phase
   reservation by this request is the only permitted transient difference.
   Revalidate action, subject, scope and approvals under this current policy
   before any journal mutation or disclosure.
6. Require the externally held root/genesis pins and deployment/role custody
   still valid. For the final full proof, use the actual terminal policy, not
   the policy that admitted the request. Recheck identity/delegation validity,
   current action/subject/scope, operating window, cancellation/deadline and
   output bounds before releasing any data. Complete fallible journal/OBO/
   signing/read-client cleanup while the head is still busy. Only a fully
   verified terminal result or read observation may release the barrier by
   exact CAS; do not release an unresolved prepare. Subsequent authority use
   must recheck; this response is never an execution grant.

Timeout/cancellation or cleanup uncertainty after reservation suppresses all
normal success/proof/receipt output and retains the busy fence. No `finally`
block may unconditionally unlock it. The final head-release exchange itself
can have an uncertain outcome: do not claim the head is still busy if its CAS
may have committed. In that case the provider enters **operational quarantine**
and serves no authority output even if storage shows idle. One active witness
instance, no automatic authority-serving restart/failover, and fail-closed
startup are required. Process death/restart or uncertain release/closure
requires the independently approved recovery procedure before serving again;
an idle head alone cannot clear quarantine. If the deployment cannot enforce
that operational gate, it fails qualification. There is no cleanup retry or
head re-adoption to manufacture success.

Why this detects rollback: a rewound head or SQL backup leaves immutable slots
beyond its claimed frontier; exhaustive current inventory exposes the tail.
Head ahead, SQL ahead, missing slots, divergent bytes, duplicate slots/versions,
wrong epoch, unresolved prepares and immutable-only or SQL-only events all
fence. **Do not move a lagging head forward or truncate a tail automatically.**
An attacker who can hide/remove/rewind the immutable namespace defeats this
proof; independent administration and qualified non-rollback inventory, not
nonce/TTL/signing alone, are the explicit trust requirement.

A check linearizes at its verified barrier release, not forever through network
delivery. Before any future ontology SQL commit and before success/delivery the
coordinator must perform the prescribed fresh checks under the operation's
fence. No distributed atomicity with an HTTP response is promised.

### 17.6 Prepare/outcome, policy, crash and restore protocol

The witness barrier serializes all provider checks/changes; the journal lock
serializes all journal writes. Future target writers additionally own their
target StoreState lock. Lock order is coordinator barrier -> journal lock;
future target integration must specify deadlock-free acquisition and bounded
holding of the target lock before it is enabled. No target transaction exists
in this foundation.

For a policy change, perform §17.5's read-only current admission and conditional
reservation, reverify the old frontier/policy, and validate both approval signatures
over full old/new policy, expected epoch/frontier, operation UUID and request
hash. Append a full **prepare** event in SQL; commit once. Sign/create the
matching immutable slot under locked retention, read it back, then conditionally
advance the busy head to that slot with the pending operation retained.
Only now is preparation independently durable.

Apply the exact prepared policy in a second journal SQL transaction, appending
the **commit** outcome and terminal receipt atomically with the projection.
Persist/verify its immutable checkpoint, then advance the still-busy head to
that terminal frontier with no pending intent. Apply §17.5's final proof,
current-policy admission, cleanup and release before any result is returned.
The new policy applies conservatively during uncertainty: no ordinary operation
may use either version until resolved. Revocation is never undone by consulting
the old policy.

**Confirmed abort is a distinct durable terminal outcome.** It is allowed only
after independently verified closure/rollback of the effect transaction and
proof that the prepared replacement policy was not applied. Append an abort
event referencing the exact prepare UUID/sequence/intent hash, evidence
reference/hash and unchanged effective policy version/hash. In the **same SQL
transaction**, insert `OperationReceipt(terminal_outcome=aborted)` and advance
ProviderState's event/hash frontier, leaving the old effective policy projection
unchanged. Retain the full prepare and any consumed mutation allowance; do not
insert a new effective ProviderPolicy version, reuse the aborted request UUID
or claim that no administrative history was written. Persist/read back the
matching immutable abort checkpoint and conditionally advance the busy head
to that frontier. Only after SQL/immutable/head agreement, final current
admission/cleanup and release may an `aborted` terminal result/receipt be
disclosed. A missing outcome, prepare-only receipt, unsigned abort assertion or
rollback/closure uncertainty remains `unknown` and fenced. Confirmed abort is
not success of the requested policy change and never causes replay. No new
abort HTTP route or timeout-driven abort is introduced; controlled abort of an
in-flight prepared change and independently approved reconciliation use these
same obligations. Partial genesis is not an ordinary prepared-policy abort:
it remains unknown/fenced pending the separate recovery ceremony.

**Self-revocation:** a valid policy change may remove the initiating operator,
provided another operator and both independent approver roles remain. Recheck
against the committed replacement policy before output. If it removes the
initiator's action/scope, deliver no ProviderResult, receipt or frontier under
the old policy. Return only safe 403 with `outcome=unknown` (nondisclosure, not
an assertion of rollback); do not undo the committed revocation. When the
terminal state and cleanup are otherwise fully verified, the barrier may be
released without disclosing data, so other currently admitted operators can
continue. A now-revoked initiator also cannot inspect its old receipt. Any
remaining custody investigation is out-of-band, not an inspection-role bypass.
Timeout/cancellation/cleanup uncertainty still leaves the provider fenced/
quarantined, even when nondisclosure alone would not require a fence.

Absence of a commit marker is never proof of abort.
There is no policy revocation source outside this versioned pilot policy.
Adding one later requires an equally durable current revocation frontier.

Provider genesis is the special initial combined event described in §17.5,
with approval/root independent of the absent journal. Policy changes and
provider recovery never manufacture ontology authorization.

For later ontology integration, the existing prepare/acknowledge/aborted
obligations remain mandatory: complete reconstructable intent and independent
prepare **before target commit**; exact target-generation/event/change-hash
verification via human OBO and durable journal/immutable commit acknowledgement
**before success**. A caller's `committed=true` or digest is insufficient.
Target rollback requires confirmed transaction closure before abort. The
operation-specific verifier/row set is not supplied here: all such operations
remain unavailable until separately designed and reviewed.

| Crash/fault boundary | Required result |
|---|---|
| Before any reservation/effect | Fixed rejection; not-applied only when proven. |
| After busy-head reservation, before SQL commit | Busy fence survives restart; do not clear by TTL/lease or assume rollback. |
| SQL commit uncertain, or committed SQL with missing checkpoint | Unknown/fenced; SQL-ahead detection; no target write or success. |
| Checkpoint exists but head lags, or SQL rolled back/restored | Orphan/tail/lag; unknown/fenced even if checkpoint signature is valid. |
| Immutable create/sign/readback/head-CAS failure | Unknown/fenced; no overwrite, alternate object name or compensating deletion. |
| Terminal journal/immutable outcome disagrees or reply/cleanup lost | No normal success; retain busy fence, or operational quarantine if final head release may already have committed; explicit admitted receipt inspection/reconciliation only, never automatic re-execution. |
| Window/clock/deadline/cancellation fails after reservation | Unknown/fenced; no proof/receipt success, expiry-based abort, unconditional unlock or automatic reopening. |
| Two writers/fork/conflicting policy or root | Conditional conflict/fenced; never choose the highest sequence/hash or longest chain. |

Recovery is **not an API repair flag**. Disable ingress/target use, independently
freeze administrative writers and collect exact full SQL/immutable/head/root
inventories under human OBO. Security + Records/Recovery approvers authorize a
reconciliation manifest naming every mismatch, confirmed outcome evidence,
current restrictive policy and exact proposed repair. Missing proof stays
unresolved; an orphan signed intent is never automatically adopted.

Restore journal SQL into quarantine, not over the only copy. The immutable
ledger/root custody supplies the independently current high-water manifest,
including pending intents, not a backup-local frontier. Approved reconciliation
may rebuild verified projections/events from exact immutable bytes; missing SQL
tail checkpoints or ambiguous outcomes require independent investigation, not
fabricated history. Retain the old epoch/history and append an approved recovery
record/checkpoint before reopening; if current history cannot be preserved,
remain closed pending a separately reviewed new-epoch protocol. This checkpoint
does not define an executable recovery tool or allow counter resets.
Head restoration alone never reopens. Immutable-account recovery, retention
expiry, lost keys/root custody or loss of the complete inventory blocks
reopening; a restored signed old prefix cannot stand in for the missing tail.

### 17.7 Closed proposed administrative REST surface

Dedicated HTTPS origin only; prefix `/authority-foundation/v1`. These routes
are implemented only by the **separate default-off factory**, not mounted in
any existing application or configured running service. Default-off startup requires explicit
protected configuration and approved genesis mode versus established mode.
No browser UI/CORS: reject browser Origin requests, query tokens, cookies,
unapproved Host/proxy headers and request-selected connection details.
Authorization uses bearer headers only. TLS/mTLS transport, if configured, is
additional protection, never a substitute for human authentication/OBO.

For the design-approved §17.2 amendment, actual TLS ≥1.2 terminates at the ASGI
server, with actual HTTPS scheme and the one exact bare protected Host
matching the independently approved TLS identity. `Boundary._prepare` remains
the unchanged exact-Host/duplicate/header-bounds/forbidden-header source trace.
No aliases, port suffixes, Host/scheme rewrites, forwarded-header or platform
identity trust, opportunistic header stripping or proxy TLS-termination
substitute. The topology/DNS delta changes no REST path, method, strict
request/response schema, status, error, auth/OBO, CORS or logging contract.

Pydantic-style notation, strict/extra-forbid and §3 primitive types:

```text
Frontier = {
  provider_epoch: UUID, sequence: StrictInt[0..128], event_hash: Hash|null,
  policy_version: StrictInt[0..16], policy_hash: Hash|null
}
Subject = {tenant_id: UUID, oid: UUID,
           roles: list["journal-operator"|"security-approver"|"records-approver",
                       min=1, max=3]}
Policy = {
  version: StrictInt[1..16], subjects: list[Subject, min=3, max=16],
  prospective_target_root_hash: Hash,
  permitted_actions: ["provider-check", "provider-policy-change",
                      "provider-receipt-inspect"],
  ontology_operations_enabled: false
}
Approval = {
  role: "security-approver"|"records-approver",
  approval_key_version_ref: Id, approver_tenant_id: UUID, approver_oid: UUID,
  signed_intent_hash: Hash, signature: Base64url[max=1024]
}
Approvals = list[Approval, min=2, max=2]  # exactly one of each role
GenesisBody = {
  request_id: UUID, expected_root_manifest_hash: Hash,
  provider_epoch: UUID, initial_policy: Policy,
  approved_operating_start: UtcInstant, approved_operating_end: UtcInstant,
  retention_approval_ref: Id, raw_manifest_sha256: Hash,
  approvals: Approvals
}
PolicyBody = {
  request_id: UUID, expected_frontier: Frontier, policy: Policy,
  raw_manifest_sha256: Hash, approvals: Approvals
}
CheckBody = {request_id: UUID, expected_frontier: Frontier}
ProviderResult = {
  request_id: UUID, frontier: Frontier, checkpoint_hash: Hash,
  provider_state: "established", ontology_state: "uninitialized-and-fenced",
  outcome: "committed"|"aborted"|"observed", correlation_id: UUID
}
ReceiptView = {
  request_id: UUID, request_hash: Hash, frontier: Frontier,
  outcome: "committed"|"aborted"|"unknown",
  terminal_event_sequence: StrictInt[1..128]|null,
  checkpoint_hash: Hash|null,
  ontology_state: "uninitialized-and-fenced", correlation_id: UUID
}
FoundationError = {
  code: FixedCode, request_id: UUID, correlation_id: UUID,
  outcome: "not-applied"|"unknown"|"not-applicable", retryable: false
}
```

The signed intent is the domain-separated canonical full request excluding
`approvals`, plus initiating authenticated tenant/oid, fixed action/path and
root hash; signatures cannot authorize another subject, action or frontier.
Initial policy.version=1; policy replacements increment by exactly one and
preserve at least one operator and both independent approver roles. An aborted
proposal does not consume an effective policy-version number; a new request
can propose the next version only after abort is durably closed and under
fresh approvals/frontier. Role-exclusion checks prohibit
assigning incompatible roles to one subject. Signature algorithm is
RSA-PSS/SHA-256 with a pinned 3072-bit Key Vault key; no algorithm negotiation.
Retain public key bytes/fingerprint, not just a vault URI. Keys for approvals
and witness checkpoints are distinct.

| Method/path | Request / success | Admission and exact meaning |
|---|---|---|
| `POST /genesis` | GenesisBody / 201 ProviderResult(committed) | Genesis-only deployment mode, current human operator, independent approvals and complete absence. Exactly once; never startup seed. |
| `POST /policy-changes` | PolicyBody / 200 ProviderResult(committed or witnessed aborted) | Current operator with `provider-policy-change`, exact expected frontier, two approvals; full prepared change. Aborted means replacement not applied, not mutation success. No ontology grants. |
| `POST /checks` | CheckBody / 200 ProviderResult(observed) | Current admitted operator, exact expected frontier and full fresh proof; no reusable authority token. |
| `GET /operations/{request_id}` | Required `provider_epoch`, no other query / 200 ReceiptView | Current journal-operator with `provider-receipt-inspect`, same initiating tenant/oid, exact provider/target scope; epoch first, complete currentness proof, then witnessed receipt only. Not replay/resume. |

`permitted_actions` is the exact fixed three-action list above, not a
caller-defined grant language. For each action the subject must currently hold
`journal-operator` in the matching provider/target policy. Approver roles alone
grant none of these actions. `provider-check` does not imply receipt inspection;
`provider-receipt-inspect` additionally requires exact receipt-initiator equality.
Genesis alone uses the root ceremony rather than those established-mode rules.
The same action rule applies in read-only pre-admission, under the barrier and
immediately before disclosure; no historical-role or self-revocation exception.

A terminal ReceiptView requires non-null terminal_event_sequence and
checkpoint_hash matching the witnessed commit or abort event; `frontier` is the
currently verified provider frontier, which may be later than that event.
An abort receipt confirms only that the specified prepared effect was not
applied, while its prepare/abort journal history remains durable. For `unknown`,
both terminal fields are null; never expose an unacknowledged SQL terminal row
as committed or aborted. A witnessed-abort policy response uses the abort
frontier/checkpoint and the unchanged effective policy. Genesis returns only
201 committed; a check returns only observed.

Provider receipt inspection returns `unknown` only when the exact current
policy/identity/inspection rule and operating window can still be fully proven,
the request's outcome is nonterminal, and disclosure causes no fence release
or authority assertion. If a busy/unresolved frontier prevents this proof,
return 503 instead; no stale-policy diagnostic exception. A missing receipt
is 404, never proof of rollback.
No route returns raw actor lists, policy documents, intents, private object
names or signatures to general clients. Current frontier hashes are restricted
administrative metadata. No route lists arbitrary targets/events.

HTTP errors: 400 malformed syntax; 401 missing/invalid human assertion; 403
current role/approval/origin/delegation denied; 404 absent/existence-hidden
operation; 409 expected epoch/frontier/request-ID conflict or existing genesis;
413 byte/capacity input overflow; 415 non-JSON/compressed request; 422 strict
schema/signature-format/unsupported operation; 429 concurrent/admission budget;
502 verified integrity mismatch; 503 unavailable SQL/OBO/signing/storage,
busy/fenced/unknown outcome; 504 deadline. Invalid approval cryptography is
403, not a leaked key/role diagnostic. No automatic retries or `Retry-After`
execution advice. Unsafe internal exceptions map to fixed safe codes only.
Operating-window closure/clock uncertainty is 503 `operating-window-closed`:
not-applied before reservation/effects, unknown after a possible effect, and
not-applicable for a refused read. Current-disclosure denial after a committed
self-revocation is safe 403/unknown, never a successful stale-policy response.
Every response uses `Cache-Control: no-store`, server UUID correlation and
`X-Ontology-Contract: authority-foundation-v1-proposed`; errors <=8 KiB.
Malformed request IDs are replaced with server IDs, not reflected.

Diagnostics contain only safe correlation/operation IDs, fixed stage/result
codes, counts and latency. No SQL, raw intents/policy, signatures, tenant/oid,
tokens, endpoint IDs, certificates or exception text in general logs.
Restricted authoritative records retain approved actor/approval provenance.
Audit/cleanup failure suppresses normal success; cancellation never implies
rollback or releases a busy fence.

### 17.8 Review, implementation and later qualification gates

The user accepted this section and ADR 0006 by merging PR #76 and authorized
the AF2 implementation checkpoint, not grants, retention or live setup.
No further unspecified "choose a provider" decision is deferred here.

Later approval/qualification blockers are concrete:

1. **Platform/storage:** exact Government Fabric SQL transaction/routine and
   nonspoofable principal support; primary-endpoint complete/strong inventory,
   immutable-at-creation locked retention, create-only writes, ETag CAS and
   enforceable no-delete/no-overwrite roles on the selected Blob configuration.
   If non-rollback/current inventory cannot be established, reject this design's
   deployment rather than weaken §17.2.
2. **Identity/security:** human Government OBO into the separate journal,
   certificate audiences/scopes, two confidential-client separation, Key Vault
   signing algorithm/version support, exact role exclusions, root/key/deployment
   custody and break-glass procedure.
3. **Records/operations:** finite retention/operating interval and legal holds,
   regional residency, numerical durability/restore targets, availability cost
   of mandatory human OBO and bounded whole-history verification.
4. **Failure acceptance:** independently exercised process death at every
   reservation/SQL/checkpoint/head boundary; restored SQL/head, orphan/fork/
   missing-tail/expired-protection cases; no false fresh success, no
   auto-adoption, current-policy pre-reservation denial of revoked callers,
   witnessed-abort receipt/projection equality, self-revocation nondisclosure,
   exact mutation-count accounting, operating-window boundary refusal, and
   fail-closed restart/quarantine after uncertain release/cleanup. Mocks are necessary
   but insufficient for permission, transaction and durability claims.
5. **Separate future task:** reviewed first-draft physical extension, target
   transaction-owning writer and exact OBO outcome verifier, genesis linkage and
   pre-write gate integration. All remain blocked, even after provider
   implementation; subsequent named-target live authorizations are separate.
6. **Design-approved Linux VM/DNS amendment:** independently establish Government
   placement/support of compute and every supporting resource/service, DNS
   control, approved exact bare DNS/TLS identity and separate TLS-key custody.
   Qualify the actual direct-ASGI TLS ≥1.2/Host/complete-header path, protected
   durable exclusive state, maintenance/death/clone/restore single-use
   exclusion and independent idle/death/uncertain-cleanup ingress fencing.
   Preserve qualified SYSTEM UTC uncertainty ≤1s, bounded synchronous calls,
   consume-before-latch, post-claim/pre-listener refusal, independent durable
   genesis retention and no authority-serving restart/failover or automatic
   recovery. All U-S/R/O/H/T/N gaps remain open; the production adapter remains
   unavailable and use remains blocked. The offline hostname implementation
   in §17.2 closes only the former syntax restriction, not these qualification
   gates. Public documentation, a VM, capacity one, a local latch or ordinary
   Blob acknowledgement closes none of these gates.

## 18. PROPOSED — separate synthetic cloud pilot

**2026-12-15; Architect-authored; pending originating Planner review.**
This section alone specifies a **new**, separately labelled application:
`/ontology-pilot/v1`, contract `ontology-cloud-pilot-v1`, mode
`synthetic-cloud-pilot`, schema `ontology_pilot_synthetic`. It does not amend,
activate or inherit §1–17, `/ontology/v1`, authority/witness protocols,
`ontology_i2`, local test-identity routes/UI or the legacy hosted app.
It is a proposed implementable contract, not deployed behavior or cloud proof.
ADRs [0009](adr/0009-separate-synthetic-cloud-pilot.md),
[0010](adr/0010-pilot-delegated-sql-workflow.md) and
[0011](adr/0011-pilot-hosting-and-deployment-stages.md) record the decisions.

### 18.1 Components, bounds and common wire types

Backend owns new `ontology/api/cloud_pilot/`, `ontology/pilot/`,
`ontology/cloud_pilot.py` and `ontology/migrations/cloud_pilot/`. Frontend
owns the separate pilot entry/transport and pure extraction under
`ontology/web/`; default local entry/build/serve behavior stays unchanged.
Infrastructure author owns `infra/bicep/ontology-pilot/` and pilot pipelines.
No production factory accepts a request-selected store, transport or identity.
Only test factories may inject mocked collaborators.

All DTOs below are Pydantic-style **specifications**, not executable models:
strict types, required fields unless an explicit default is shown,
`extra="forbid"`, no coercion of strings/bools to integers. Reject unknown or
duplicate query keys, duplicate JSON keys, nonfinite numbers, compressed bodies,
malformed UTF-8 and unpaired surrogates. No bearer/identity in URL/cookie/body.
IDs use the existing catalog schema `$defs.id`, max 128; versions use its
three-part numeric pattern plus transport max 128. Versions are opaque strings,
not an instruction to select latest. UUIDs are lowercase canonical strings.
`Revision = int[1..9007199254740991]`; `AssignmentRevision` also allows 0.
Overflow fails before effects. UTC timestamps use RFC3339 with `Z`.
`Hash` is 64 lowercase SHA-256 hex characters.

Limits: request body ≤1 MiB, catalog/release bytes ≤768 KiB, JSON depth ≤32;
JSON response ≤1 MiB, errors ≤8 KiB. Read pages have `limit=50`, range 1..100;
read at most limit+1 rows, never unbounded fetch-then-slice. Admission contains
1..50 users, 1..50 catalog IDs and 0..50 use-case IDs. At least two distinct
approved human person handles/OIDs are required for an enabled deployment.
No global history scan is exposed. SQL statement/lock deadline 15 seconds,
connection deadline 30 seconds; request deadline 60 seconds. At most two
in-flight SQL operations per process; excess is 429, not a queued write retry.

```text
Success[T] = {
  mode: Literal["synthetic-cloud-pilot"],
  contract: Literal["ontology-cloud-pilot-v1"],
  request_id: UUID, data: T
}
Failure = {
  mode: Literal["synthetic-cloud-pilot"],
  contract: Literal["ontology-cloud-pilot-v1"], request_id: UUID,
  error: {
    code: ErrorCode, message: SafeFixedText,
    outcome: Literal["not-applied","unknown","not-applicable"],
    issues: list[{path: str, code: str}]  # <=20; no submitted values
  }
}
Page[T] = {items: list[T], next_after: str | int | null}
State = Literal["draft","validated","reviewed","published","retired"]
ReleasePin = {
  catalog_id: Id, catalog_version: Version, release_id: UUID,
  published_revision: Revision, release_sha256: Hash
}
VersionSummary = {
  catalog_id: Id, catalog_version: Version, revision: Revision, state: State,
  document_sha256: Hash, release: ReleasePin | null
}
VersionRecord = VersionSummary & {
  catalog: CatalogDocument,
  validation: {document_sha256: Hash, schema_sha256: Hash} | null,
  review: {reviewer_ref: Id, reviewed_at: UTC, document_sha256: Hash} | null
}
Assignment = {
  use_case_id: Id, revision: AssignmentRevision, target: ReleasePin | null,
  target_state: Literal["published","retired"] | null
}
Event = {
  revision: Revision, action: Action, request_id: UUID,
  actor_ref: Id, occurred_at: UTC, document_sha256: Hash | null,
  previous_target: ReleasePin | null, target: ReleasePin | null
}
```

`CatalogDocument` is the unchanged `catalog.schema.json` 1.0.0, including
`is_synthetic=true`, with `validate_catalog` reference checks. Pydantic
envelopes do not replace it. `actor_ref`/`reviewer_ref` are approved synthetic
person handles, satisfying `$defs.id`; never place an OID (which need not
match that grammar), name or email in `governance.reviewed_by`.
OID/tenant/protected SQL identity are internal audit provenance, not general
browser history fields. `Action` is exactly `seed-draft`, `copy-draft`,
`save-draft`, `validate`, `review`, `publish`, `retire`, `assign`, `unassign`.

All API responses, including failures, carry `Cache-Control: no-store`,
`X-Ontology-Mode: synthetic-cloud-pilot`,
`X-Ontology-Contract: ontology-cloud-pilot-v1`,
and server-generated `X-Request-ID` matching the envelope. Incoming request
IDs are not trusted/reused. Success follows confirmed commit and DTO/size
validation; response-delivery failure never means rollback. The sole non-envelope
API success is the explicitly documented release-byte route below.
No 204 mutation responses, governed receipts/stamps, fences, checkpoint tokens,
idempotency keys, ETags-as-writes or automatic mutation retries are defined.

### 18.2 Authentication, admission and connection order

1. Enforce configured HTTPS external origin/Host and trusted proxy boundary,
   route/method/body/header bounds; reject `X-Demo-Actor`, local-identity,
   asserted-role/grant and asserted-user headers. Never trust App Service
   principal headers as bearer verification. No CORS; an Origin when present
   must equal the configured public origin. No wildcard proxy trust.
2. Validate one Bearer access token, ≤16,384 characters, RS256 only, exact
   v2 issuer `https://login.microsoftonline.us/{tenant_id}/v2.0`, exact
   configured single API-client GUID audience, canonical `tid` and `oid`,
   `ver=2.0`, required numeric `exp`, `nbf`, `iat` with ≤30s clock leeway,
   delegated `scp` containing `access_as_user`, and `azp` in the exact approved
   SPA client list (not the API registration). Reject app-only assertions.
   Owner admits user objects only; `oid` by itself is not evidence of humanity.
3. Signing keys come only from the fixed tenant Government discovery/JWKS
   endpoints, never token `jku`/`x5u`/issuer-selected URLs. TLS validation,
   no redirects, 10s network deadline, ≤256 KiB/32 signing keys. Cache a
   successfully obtained key set for at most 300s; unknown `kid` permits one
   bounded refresh, never acceptance of an unknown key or stale expired set.
   Cache unavailability is 503, cryptographically invalid tokens are 401.
   Do not copy indefinite per-key caching defaults without bounding them.
4. Look up `(tid, oid)` in immutable server-only admission. Every request
   rechecks current action role/catalog/use-case scope before OBO/SQL.
   Explicit path resources must be admitted even if absent. For assignment
   operations, initial use-case admission precedes SQL; current/proposed
   targets are additionally checked transactionally and before disclosure.
   Bodies cannot provide identities, roles, grants, certificate references,
   SQL/connection/profile settings or policy updates. Source `connection_ref`
   remains inert schema metadata and cannot redirect the store.
5. Retrieve only the approved **versioned** Government Key Vault certificate
   reference; MI may read that secret, not SQL. Validate certificate/key match,
   validity and RSA≥2048 as existing helpers do. Create a request-local MSAL
   confidential client/cache and exchange the validated API assertion for
   `https://database.usgovcloudapi.net/.default` through Government Entra.
   No credential chain, client-credentials SQL, CLI or service-identity fallback.
6. Open a fresh caller-token SQL connection, pooling/recovery disabled, to the
   exact configured host/database pair. Require Database suffix
   `*.high-database.fabric.microsoft.us` **and** exact allowlist membership;
   suffix alone is not admission. Warehouse
   `*.high-datawarehouse.fabric.microsoft.us` settings/connectors are not
   accepted or silently widened. Driver 18, TCP/1433, Encrypt=yes,
   TrustServerCertificate=no, hostname verification, bound values only;
   no request connection strings or identifier interpolation.
7. Via `read_subject`, compare protected SQL principal mapping to validated
   `(tid, oid, person_ref)` and policy digest before the requested operation.
   Same-connection routines derive/check identity and current SQL policy again.
   Close cursor/connection/client and erase request references on every exit;
   no token or connection caching across users. No SQL before JWT/admission.

Settings are strict and have no commercial/default-discovery alternatives.
Required groups: enabled flag, public origin/trusted ingress, tenant, separate
SPA/API registrations/scope, versioned certificate reference, exact SQL
host/database/schema, reviewed schema/validator/migration digests,
admission manifest/digest and explicit owner-qualified target profile.
The qualification setting is an operator assertion backed by later actual
evidence, not a mocked witness record, new qualification framework or proof.
Missing/invalid groups, fewer than two admitted humans, unknown settings or
mock-mode flags prevent enabled factory/container startup. Disabled deployment
does not serve a fallback application. No SQL/DDL probe runs at import/startup.
Schema/manifest mismatches detected by a request fail closed.
Admission must permit at least one complete two-human catalog workflow: an
editor and a different person admitted as reviewer/publisher for that catalog.
This static consistency check neither verifies real user objects nor grants
them rights; owners verify both people, mappings and effective SQL permissions
later. Person handles are immutable identity bindings, not editable role labels.

### 18.3 Closed REST surface

All paths below are relative to `/ontology-pilot/v1`; all protected successes
use `Success[data-type]`. Unlisted methods/routes are 405/404 with the safe
failure envelope, not static-SPA fallback. No PATCH or generic action/SQL route.

```text
CopyDraft = {
  source_catalog_id: Id, source_version: Version,
  expected_source_revision: Revision,
  catalog_version: Version, name: SchemaText, description: SchemaText,
  change_summary: SchemaText
}
SaveDraft = {expected_revision: Revision, catalog: CatalogDocument}
Transition = {expected_revision: Revision}
Assign = {expected_revision: AssignmentRevision, target: ReleasePin}
Unassign = {expected_revision: AssignmentRevision}
```

| Method/path | Request / success data | Admission and meaning |
|---|---|---|
| GET `/health` | none / `{status:"ok"}` 200 | Public liveness only; no identity/config secrets/SQL or readiness claim. |
| GET `/web-config` | none / `{tenant_id:UUID,client_id:UUID,api_scope:str,authority:str,redirect_uri:str}` 200 | Public, approved nonsecret SPA settings only; no roles/OIDs/SQL. Scope `api://{api_client_id}/access_as_user`; exact origin + `/auth/redirect`. |
| GET `/capabilities` | none / `{catalogs:list[{catalog_id:Id,roles:list[Role]}],use_case_ids:list[Id],features:list[str]}` 200 | Auth/admission only, no SQL; configured catalogs may be unused. `Role` editor/reviewer/publisher. Fixed features `catalog-management`, `assignment-management`, `history`; no execution/planning. |
| GET `/catalog-schema` | none / `{schema:dict,schema_sha256:Hash}` 200 | Auth/admission; packaged unchanged schema, no SQL. No selector. |
| GET `/catalogs` | none / `list[{catalog_id:Id,name:SchemaText}]` 200 | OBO scoped existing catalogs only, binary catalog ID order; ≤50. Never selects a version. |
| GET `/catalogs/{id}/versions` | `?limit=50&after_version=Version` / `Page[VersionSummary]` 200 | Any catalog role; ascending binary version-string order (not semver latest). `after_version` omitted initially. |
| POST `/catalogs/{id}/versions` | CopyDraft / VersionRecord 201 + exact version `Location` | Source read plus destination editor. Creates revision 1 by copying; same ID means unused new version, different ID requires entirely unused destination catalog. |
| GET `/catalogs/{id}/versions/{v}` | none / VersionRecord 200 | Any catalog role, exact current head including retired inspection. |
| PUT `/catalogs/{id}/versions/{v}` | SaveDraft / VersionRecord 200 | Editor; matching IDs and expected revision; full draft save, no upsert. |
| POST `/catalogs/{id}/versions/{v}/validate` | Transition / VersionRecord 200 | Editor; draft→validated; schema/reference validation, not physical-source validation. |
| POST `/catalogs/{id}/versions/{v}/review` | Transition / VersionRecord 200 | Reviewer, non-editor human; validated→reviewed. |
| POST `/catalogs/{id}/versions/{v}/publish` | Transition / VersionRecord 200 | Publisher, non-editor human; reviewed→published. |
| POST `/catalogs/{id}/versions/{v}/retire` | Transition / VersionRecord 200 | Publisher; published→retired; does not delete/unassign/rewrite release. |
| GET `/catalogs/{id}/versions/{v}/history` | `?limit=50&after_revision=Revision` / `Page[Event]` 200 | Current catalog admission; ascending revisions; omit `after_revision` initially. |
| GET `/catalogs/{id}/versions/{v}/revisions/{r}` | none / VersionRecord 200 | Exact immutable revision, inspection only; never active resolution. |
| GET `/catalogs/{id}/versions/{v}/release` | none / exact stored JSON bytes, 200 | Current catalog admission; published **or retired inspection**, not an active-consumption route. Headers below. |
| GET `/use-cases` | none / `list[{use_case_id:Id}]` 200 | Configured admitted IDs only, ≤50, binary order; admission does not assign a pin; no SQL. |
| GET `/use-cases/{id}/assignment` | none / Assignment 200 | Use-case admission + current-target catalog admission, checked in SQL. Never assigned = revision 0; unassignment retains incremented revision. |
| PUT `/use-cases/{id}/assignment` | Assign / Assignment 200 | Publisher on proposed and any current target plus use-case admission. Exact pin and expected assignment revision; no implicit selection. |
| POST `/use-cases/{id}/unassign` | Unassign / Assignment 200 | Publisher on current target + use-case admission; no DELETE-body ambiguity. |
| GET `/use-cases/{id}/history` | `?limit=50&after_revision=Revision` / `Page[Event]` 200 | Use-case + all target catalog admissions for each returned event; current-target admission also required. Filter whole event if either target not admitted. |
| GET `/use-cases/{id}/resolve` | none / `{assignment_revision:Revision,target:ReleasePin}` 200 | Use-case/current-target admission, exact active published target only; retired/unassigned 409. No rows/tools are executed. |

The table's release route returns `application/json` **without envelope**;
headers include the common markers, `X-Release-ID`, `X-Release-SHA256`,
`X-Published-Revision`, `X-Current-Revision`, and
`X-Ontology-Inspection: historical`. Return immutable stored bytes, not a
re-serialization. The client must enforce the byte bound/hash before download
or inspection. Only `/resolve` establishes active state at its transaction
point; release/history downloads confer no active authorization.

No query/body is allowed except those listed. Pages use exclusive keyset
continuations: `next_after` is the last scanned version/revision if more
physical rows remain, otherwise null. SQL filters admission before returning
events; bounded scanning of at most 101 physical rows can produce an empty
filtered page with a continuation. No unauthorized target fields are exposed.
There is no cross-page snapshot/currentness guarantee, count or cursor service;
each page rechecks current admission. Revisions/events already returned are
immutable, but newly created versions can sort behind an earlier continuation.
UI refreshes explicitly rather than treating traversal as a complete snapshot.

### 18.4 Lifecycle, authoring, pins and release bytes

- Seed/copy starts a fresh draft at revision 1 with no validation/review/release
  or assignment; the executing human is its first editor. Copy preserves
  definitions, sources, owner/policy references; changes only destination IDs,
  version/name/description/change summary and cleared governance metadata.
  Source revision, read admission and destination nonexistence are checked in
  the same transaction. Copy can inspect/copy a retired source explicitly,
  but yields a new draft, never reactivates its release. Editors are cumulative
  per destination version, not inherited from the source version.
- Save is allowed from draft/validated/reviewed only. Even identical submitted
  bytes advance revision, set draft, clear validation/review, and union the
  editor's OID/person handle into the permanent editor set. Draft governance
  must be `status=draft`, reviewed/published fields null. Existing IDs,
  keys/bindings/endpoints/cardinalities/source settings and owner/policy
  references cannot be removed/rebound. Existing descriptive/property
  metadata is editable; new definitions/properties are append-only, explicitly
  mapped to existing sources with complete keys and same-source endpoints,
  matching current local form scope. No physical provisioning/type inference.
- Validate, review, publish and retire each advance revision by exactly one,
  even without document-byte changes. Validate records the exact document and
  schema/validator digest. Review binds that validation/document hash and
  records the DB-derived non-editor reviewer and DB UTC time. Review/publish
  exclude **any** cumulative editor OID or person handle, regardless of later
  role changes. Reviewer/publisher may be one non-editor person. Repeated
  transitions from the wrong state return 409, never no-op success.
- Mutable-stage catalog governance remains draft/null; review metadata is in
  the workflow envelope/SQL revision. At publish the routine derives published
  governance status/reviewer/time and its own UTC publication time. It validates
  the final document and freezes one release ID, published revision and bytes.
  Post-publish saves/review/revalidation/publish are forbidden; copy to a new
  version is the edit path.
- Release format `pilot-release-utf8-v1`: a single BOM-free UTF-8 encoding of
  the stored validated document after the routine's publication-field updates,
  produced by the fixed migration's JSON serializer. No whitespace/key-order
  normalization is promised beyond that pinned implementation; no JCS or
  Python/SQL serializer equivalence is asserted. The exact stored octets are
  canonical **for this release**, with SHA-256 over those octets. Persist
  bytes/hash together; never reconstruct bytes from relational projections.
  Target JSON modification/UTF-8 conversion/hash behavior needs qualification.
- Retirement appends a retired workflow revision and preserves the exact
  release bytes/hash/published revision. Its inspection document remains the
  published release; the envelope says retired. Do not rewrite governance in
  the frozen bytes to `retired`. Earlier mutable/published snapshots remain
  inspectable and clearly historical.
- Assignment/reassignment/unassignment each advances the **assignment**
  revision only, with one snapshot/audit. Pin includes exact release ID/hash/
  published revision, not the catalog's later retirement revision. Routine
  compares all pin fields to the release and locks its current version state.
  Assigning the already pinned active target explicitly still advances the
  revision. Unassigning an already unassigned use case returns 409.
- Retirement and assignment/resolve serialize through the same SQL lock.
  Retirement is allowed while assigned, retaining the historical/current pin
  for inspection; it **blocks active resolution**, not history. A transaction
  after retirement commits cannot assign/resolve that release. A resolver
  linearized before retirement may finish delivering later: no lease,
  continued-use guarantee or external-consumer recall is claimed.
  Reassignment/unassignment needs current-target scope even when retired.
  No latest/default/cached-release or local-fixture fallback exists.

### 18.5 SQL schema, routine boundary and atomicity

All following objects are **new** under `ontology_pilot_synthetic`; no object,
grant, import or migration touches I2/governed/legacy namespaces.
Binary/case-sensitive logical-key comparisons; UTC `datetime2(7)`,
GUID `uniqueidentifier`, bounded IDs/versions `nvarchar(128)`, revisions
`bigint` constrained to the safe-integer bounds, hashes `binary(32)`,
bounded UTF-8 octets `varbinary(max)`. JSON projections may use `nvarchar(max)`
but do not define release identity. PK/UQ/FK/CHECK details must be explicit in
reviewed DDL; do not assume temporal/ledger/CDC or deferred constraints.

| Table | Required key/content |
|---|---|
| `SchemaMigration` | PK version; artifact/manifest/schema/validator digests, applied UTC, operator binding; exact reviewed version chain only. |
| `StoreLock` | PK singleton=1; created only by fresh migration; serial transaction lock target, not a witness/fence. |
| `PolicyState` | Singleton manifest digest/version. |
| `PrincipalBinding` | PK database principal ID; unique SID and `(tenant_id,oid)`; tenant/OID, immutable person handle, enabled; no mock/group bindings. |
| `CatalogGrant` | PK `(principal_id,catalog_id,role)`; role editor/reviewer/publisher. |
| `UseCaseGrant` | PK `(principal_id,use_case_id)`; scope only, never automatic assignment. |
| `Catalog` | PK catalog ID; current display name from admitted definitions. |
| `CatalogVersion` | PK `(catalog_id,version)`; head revision/state, nullable release ID; unique release when present. |
| `CatalogRevision` | PK `(catalog_id,version,revision)`; complete bytes/hash/state, validation/review bindings, release reference, request ID, actor/time/action; immutable after insert. |
| `VersionEditor` | PK `(catalog_id,version,tenant_id,oid)`; immutable person handle and first edit revision; never delete/reset. |
| `Release` | PK release UUID; UQ `(catalog_id,version)`; published revision FK, exact immutable bytes/hash/format and schema/validator digests. |
| `UseCaseAssignment` | PK use-case ID; head revision, nullable release UUID. |
| `AssignmentRevision` | PK `(use_case_id,revision)`; target/previous-target pins, action/actor/time/request ID; immutable, revisions start 1. |
| `AuditEvent` | PK request UUID; unique domain key + domain revision; domain catalog-version or assignment, action, actor tenant/OID/person/principal binding, target-bearing provenance, hashes and DB UTC. |

Revision 0 unassigned is virtual until the first assignment; no revision-0
audit/snapshot is manufactured. Head bootstrap may use a nullable pointer
inside a transaction, but every committed head must reference its completed
revision. Cyclic release/revision links are populated in a checked insertion
order with nullable bootstrap fields; no deferred-FK claim. Precommit checks
assert head, snapshot, editor set, release and audit consistency. Uniqueness/
FK checks alone do not replace those routine checks.

Finite top-level routine names:
`read_subject`, `list_catalogs`, `list_versions`, `read_version`,
`list_version_history`, `read_version_revision`, `read_release`,
`read_assignment`, `list_assignment_history`, `resolve_assignment`,
`copy_draft`, `save_draft`, `validate_version`, `review_version`,
`publish_version`, `retire_version`, `assign_release`, `unassign`.
Separate operator-only `seed_draft`; fixed reviewed migration scripts are not
callable runtime routes. Public config/schema/capabilities/use-case IDs come
from packaged/server config, not SQL. Helpers are private, no schema-wide
EXECUTE grant. RPC values are parameterized; names are a static allowlist.

Read routines take only selectors, bounded page parameters and expected policy
digest. Mutations additionally take their specified domain body and the
server-generated request ID; **no actor/grants/connection/session identity
parameters**. `seed_draft` accepts only an approved synthetic manifest/catalog
digest and draft document, with separately approved seed-executor permission;
it enforces unused destination, validation, editor provenance and atomic audit.
No seed routine can insert a reviewed/published/retired state or assignment.

ADRs 0010's caller-context principal mapping and execute-only rights are
mandatory. All routines begin SERIALIZABLE, take
`StoreLock WITH (UPDLOCK,HOLDLOCK)` first, derive/check current protected
principal/policy and scopes, then access heads in binary key order. The
singleton must pre-exist; missing/duplicate lock state is storage failure.
Protected policy-maintenance and seed tooling obey the same lock order.
Read operations therefore have one transaction point for head/publication
checks; copy's source/destination absence and retire/assign conflicts serialize.
This intentionally coarse exclusion is not administrative exclusion.

Mutation routine: check expected revision/state/nonexistence → enforce role/
person separation and fixed catalog schema/reference/preservation checks →
derive revision/time/release changes → insert immutable snapshot/editor union/
release if any → update head → insert exactly one audit → check invariants →
COMMIT → emit typed result/confirmed-commit marker. No result rows before commit.
Known denials/errors roll back everything. SQL must not trust an API boolean
claiming validation; its fixed validator covers the unchanged schema authority
as specified in ADR 0010. Review/publish check the hash actually validated/
reviewed, not just a state string. A post-save validation can never apply to a
different revision. Missing/duplicate/unexpected SQL result sets or bindings
are failures, not permissively coerced responses.

The real ODBC adapter invokes a transaction-owning routine with no outer
transaction, drains/checks bounded result metadata and confirmed-commit output.
No write replay/reconnection. Lost connection, cancellation, deadline or invalid
output after a possible COMMIT is `outcome-unknown`, even if rollback/close
succeeds. Deadlock/timeout is `not-applied` only with definite full rollback
observed. Success must not be inferred from affected-row counts.
Uncertain UI state blocks further mutations until an explicit admitted
head/history read and human reconciliation; absence of its request ID is not,
alone, proof of rollback. There is no durable automatic retry queue.

### 18.6 Browser, transport, configuration and safe failures

Pilot React uses approved Government MSAL authorization-code/PKCE, bundled
locally, memory token cache only, no local-session/demo branch or persistent
token storage. Fetch same-origin fixed-prefix endpoints with bearer headers,
`credentials:"omit"`, `cache:"no-store"`, `redirect:"error"`. Acquire tokens
**before** submission; a failed/uncertain mutation is never reissued after
token refresh. Verify mode/contract before consuming data. Session/account/
admission changes clear catalog, pins/history and pending results immediately.

Serve only `web/dist-pilot/`: `/`, fixed `/assets/*`, and `/auth/redirect`.
No repository/source directories, wildcard API-to-index fallback, docs/OpenAPI
or service worker. Main CSP:
`default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; connect-src 'self' https://login.microsoftonline.us; frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'`.
The narrowly scoped style-attribute allowance supports existing React Flow
positioning; no inline script/eval/CDN. Independent browser tests must confirm
the actual diagram/MSAL bundle works without broadening script CSP.
Redirect bridge allows `frame-ancestors 'self'` and `X-Frame-Options:SAMEORIGIN`;
main uses DENY. Both have nosniff, no-referrer, no-store; HTTPS has HSTS.
Do not apply a Cross-Origin-Opener-Policy that breaks the MSAL popup/bridge.
No CORS/Access-Control-Allow-Origin. TLS may terminate at qualified App Service
ingress; explicit origin/proxy enforcement must not trust client-sent forwarded
headers. API and bridge cannot redirect bearer requests.

These are component/transport requirements, **not a new UI specification**.
UI Designer specifies interactions; preserve existing dirty/unfinished-form
guards and read-only diagram accessibility. Save-409 retains edits until
confirmed discard/reload; lifecycle/assignment conflicts refresh without retry
and do not silently reuse approval or change a pin. Sign-out/session changes
clear data; stale async results cannot repopulate it. Persistent UI badge says
“Synthetic cloud pilot — not qualified governed authority.” Roles in UI are
affordances only; server/SQL enforce authorization. Render metadata/errors as
text, never HTML.

| HTTP | Fixed error codes / meaning |
|---|---|
| 400 | `request-invalid`: malformed encoding/JSON/query/duplicate fields. |
| 401 | `authentication-required`, `token-invalid`, `reauthentication-required`; safe Bearer challenge, no raw Entra claims/errors; no automatic write replay. |
| 403 | `access-denied`, `origin-denied`, `identity-binding-denied`, `delegation-denied`; reject before SQL when determinable; do not disclose target/policy. |
| 404 | `not-found`: admitted object/revision/release absent, or unknown route. Unadmitted objects get generic 403 without existence lookup. |
| 405 | `method-not-allowed`, correct Allow header. |
| 409 | `revision-conflict`, `destination-exists`, `state-conflict`, `assignment-unassigned`, `target-retired`, `pin-mismatch`; definite no mutation effects. No fresh document/revision is automatically substituted. |
| 413 | `request-too-large`. |
| 415 | `media-type-unsupported`: JSON required for bodies; compression unsupported. |
| 422 | `validation-failed`: strict DTO/catalog/reference/preservation errors, fixed paths/codes only. |
| 429 | `capacity-exceeded`; no mutation enqueued, no retry instruction. |
| 502 | `store-result-invalid`: malformed/inconsistent read output; no partial data. |
| 503 | `identity-unavailable`, `configuration-mismatch`, `store-unavailable`, `outcome-unknown`; last code whenever a mutation may have committed. |
| 504 | `deadline-exceeded` only for reads or definitely unapplied mutation; otherwise 503 `outcome-unknown`. |
| 500 | `internal-error`: fixed safe message; possible mutation effects still classified unknown. |

Failure `outcome` is `not-applicable` for reads/transport-only requests,
`not-applied` for mutations definitely rejected/rolled back, `unknown` after
possible effects. Failures never claim committed success without a verified
result. No raw Pydantic/jsonschema/ODBC/MSAL/Key Vault exception text, submitted
values, SQL, tokens, certificates, connection strings or identity/grant arrays
in error bodies/logs. Log only server request ID, fixed route/action/result/stage,
latency and counts; disable generic access logs containing URLs/headers/bodies.
Restricted SQL audit retains approved identity provenance. Diagnostic logging
failure cannot downgrade authoritative audit requirements or leak a result.

### 18.7 Delivery, independent tests and remaining owner decisions

The plan checkpoint is Architect-reviewed separately; this authored section
and ADRs require **originating Planner review before implementation**, with
Backend/Frontend implementability review. UI Designer → Architect **and**
Frontend review precedes the disjoint Backend/Frontend/infra implementation
wave. Independent UnitTester authors/runs application/browser tests and all
build/lint; independent infrastructure author/tester owns infra/pipeline work.
CodeReviewer reviews all changed application/SQL/UI/container/IaC/pipeline and
test sources. No developer self-authored/run tests/build/lint.

Independent test handoff (not executions or instructions to run cloud now):

- Network-blocked unit/browser tests instrument actual request order:
  bad JWT/scope/catalog/use-case admission performs no OBO/SQL; missing
  certificate/delegation never falls back; Database vs Warehouse settings,
  principal/digest mismatch and wrong markers fail closed.
- Draft slice: copy fresh draft, save/reload revision, old revision 409,
  failed copy/save no partial snapshot/head/audit, every successful save
  advances, save conflict preserves inputs, production factory rejects fakes.
- Lifecycle: every transition advances; all editors (including earlier
  editors/aliases/role changes) excluded from review/publish; reviewer/publisher
  may share a non-editor; save clears validation/review; release hash/bytes
  survive retirement; exact pin/current/proposed admission; history filtering;
  no post-retire resolve or fallback. Direct SQL DML/routine bypass assertions
  are authored independently; mocks do not prove actual privileges.
- Fault/race model tests: stale publish vs save, competing saves, copy absence,
  assign vs retire, head/audit insertion failures, lost commit response, token
  expiry and cancellation never cause replay. Actual SQL scripts/permissions/
  locks and container native drivers require separate real-target observations.
- Tester reports exact commands, working directory, prerequisites, exits,
  counts/skips and scope; later runbooks provide numbered exact actions against
  implemented tools. No invented commands/results or fake “live SQL engine”.
  Preserve local/API/I3/legacy regressions; test local and pilot builds separately.

Dedicated container/COPY allowlist, native ODBC/TLS dependencies, ontology-only
uv extra, synthetic configuration, operator migration/seed and smoke tools and
Bicep stages follow ADR 0011. Migration runner requires explicit exact target/
schema, reviewed checksums/version chain and confirmation; refuses existing
unrecognized initialization, never overwrites or runs on API startup.
Migration/consent/grants are separately approved stages, not infrastructure
imperative-workaround scripts. Seed only draft definitions, never mock approvals,
releases or assignments. No actual target, credential, subscription/tenant
profile or local-custody reads are needed for implementation.

Genuine unresolved live decisions, to bundle with the owner before execution:

1. SQL/security owner qualification of **selected** individual contained-user
   `USER_ID`+SID mapping, caller-context ownership chaining/execute-only
   permissions, inherited workspace rights, fixed catalog-validation routines,
   JSON/UTF-8/hash support, SERIALIZABLE/lock semantics, ODBC commit/error
   behavior and exact Government host/audience/driver compatibility. No
   unverified Fabric function/permission guarantee is asserted. Unsupported
   mechanisms require a focused architecture amendment, not broad DML/fallback.
2. Exact host/database/new namespace and approved migration/digest, two real
   humans/person mappings/roles, SPA/API registrations/redirect/scope/consent,
   versioned certificate custody/access and protected server/SQL admission.
   Actual settings are later owner-provided ignored files, not tracked examples.
3. Dedicated Government hosting/registry/network names, region/SKU/API support,
   TLS/proxy/CSP behavior, cost and approved declarative prerequisite coverage.
   App Service front TLS is acceptable; witness direct TLS is irrelevant here.
4. Named-resource preview/apply, image publication, separate SQL migration,
   separate grants/consent, bounded draft seed/smoke write budget and execution
   approval. First real proof is authenticated draft save/new-request reload/
   stale-409 with no extra audit; full real-user lifecycle/race smoke follows.

None is a witness/anti-rollback qualification prerequisite. Offline full
lifecycle implementation continues while owner inputs wait; no read-only
substitution and no claim that mock transactions prove cloud behavior.

**HANDOFF:** Originating Planner
`authorPlannere78dbe87-dcb9-4e30-992d-e47d843ce1ae` independently reviews §18
and ADRs 0009–0011, then UI Designer → Architect + Frontend review and parallel
disjoint authorship with independent testing/final CodeReviewer approval.
No application/test/UI-spec edits, tests/build/lint, installs, keys, cloud
operations or commits were performed in this architecture checkpoint.

   ## 18. PROPOSED — bounded metadata-only `ontology_i2` catalog surface

   **Date:** 2026-12-21. This is a task-specific future REST design for the
   metadata-only candidate scope in
   [`fabric-sql-ontology-design.md` §13](architecture/fabric-sql-ontology-design.md#13-bounded-metadata-only-ontology_i2-catalog-delta).
   It is not a deployed route, current UI read path, live SQL writer, authority
   integration, source capture, or population result. The current local
   `ontology/api/app.py` remains a loopback/test-identity SQLite prototype. The
   hosted `foundry/service/hosted.py` remains a separate application. Do not
   retarget either implementation or describe either as implementing this
   contract.

   ### 18.1 Closed catalog scope and representations

   This contract uses only the exact nine mirrored `SalesLT.*` candidates, five
   `qm_gold_*` tables, and eleven `qm_silver_*` candidates enumerated in
   architecture §13.1. No Bronze objects, source rows, row counts, source samples,
   `dbo` utilities, unreplicated objects, `PasswordHash`/`PasswordSalt` properties,
   or cross-source relationship edges are admitted. A Silver-to-Gold lineage
   link is verified only when the relevant notebook directly reads that persisted
   Silver table as a table input. Use the per-output input matrix in architecture
   §13.1: notably, the two Gold outputs from `build_silver_gold.ipynb` are
   computed from Bronze-loaded records before their sibling Silver outputs are
   written, and `qm_silver_part_lifecycle` is not read by
   `qm_gold_obsolescence_evidence`. Same-notebook in-memory derivation, common
   Bronze ancestry, co-emission, or a source-table label does not establish a
   Silver-table input link. Candidate Silver metadata without a verified direct
   link remains unresolved for Silver-to-Gold lineage; it is not silently
   omitted as if absent or represented as a completed mapping.

   The existing catalog JSON Schema 1.0.0 remains authoritative for catalog
   definitions. This API does not extend it with source-capture fields or treat
   Pydantic envelopes as an alternate catalog schema. Captured physical SQL
   metadata, notebook lineage evidence, completeness and import outcome are
   separate provenance DTOs referencing immutable capture artifacts. Preserve
   `SourceCatalogArtifact` bytes and `SourceCatalogImportReceipt` rows exactly;
   these names denote protected evidence, not new schema claims or permission to
   rewrite/delete. Do not expose protected artifact bytes directly. Return only an
   admitted, credential-filtered projection.

   ### 18.2 Strict DTOs

   All envelopes use strict Pydantic-style validation, `extra="forbid"`, canonical
   UUIDs and lowercase SHA-256 digests, duplicate-key/nonfinite-number rejection,
   bounded UTF-8 JSON, and the shared safe `Error`, `FieldIssue`, `Stamp`,
   `Mutation`, `Page`, correlation, size and status semantics in §§2–4 and 9.
   Required nullable values remain present; null means a known SQL null only when
   the field's state says `known`, never missing metadata.

   ```text
   CaptureCompleteness = "complete"|"partial"|"unavailable"
   MetadataState = "known"|"unknown"|"not-captured"|"excluded"|"unavailable"
   ConstraintCaptureState = "complete"|"partial"|"unknown"|"not-captured"|"unavailable"
   CandidateLayer = "saleslt-mirror"|"silver"|"gold"
   AdmissionState = "admitted"|"unresolved"|"excluded"

   MetadataValue[T] = {
     state: MetadataState,
     value: T|null
   }
   CapturedColumn = {
     ordinal: StrictInt >= 1,
     name: SqlIdentifier,
     native_type: MetadataValue[Text],
     nullable: MetadataValue[StrictBool],
     length: MetadataValue[StrictInt >= 0],
     precision: MetadataValue[StrictInt >= 0],
     scale: MetadataValue[StrictInt >= 0],
     collation: MetadataValue[Text],
     character_semantics: MetadataValue[Text]
   }
   SourceKeyFact = {
     constraint_ref: MetadataValue[Id],
     columns: list[SqlIdentifier, min=1, max=64],
     declaration_state: "declared"|"unknown"|"not-captured"|"unavailable"
   }
   SourceForeignKeyFact = {
     constraint_ref: MetadataValue[Id],
     source_object_ref: Id,
     source_columns: list[SqlIdentifier, min=1, max=64],
     target_object_ref: Id,
     target_columns: list[SqlIdentifier, min=1, max=64],
     declaration_state: "declared"|"unknown"|"not-captured"|"unavailable"
   }
   CapturedObject = {
     source_ref: Id,
     object_ref: Id,
     schema_name: SqlIdentifier,
     object_name: SqlIdentifier,
     object_kind: MetadataValue[Text],
     layer: CandidateLayer,
     admission: AdmissionState,
     completeness: CaptureCompleteness,
     columns: list[CapturedColumn, max=512],
     primary_keys: list[SourceKeyFact, max=64],
     primary_key_capture_state: ConstraintCaptureState,
     foreign_keys: list[SourceForeignKeyFact, max=256],
     foreign_key_capture_state: ConstraintCaptureState,
     exclusion_policy: list["credential-columns-filtered"],
     gaps: list[FixedGap, max=100]
   }
   SourceCaptureView = {
     capture_id: UUID,
     source_ref: Id,
     artifact_hash: Hash,
     captured_at: UtcInstant,
     capture_contract: Id,
     capture_method: Id,
     capture_tool_version: Text,
     completeness: CaptureCompleteness,
     objects: list[CapturedObject, max=64],
     stamp: Stamp,
     correlation_id: UUID
   }
   NotebookEvidenceRef = {
     notebook_ref: Id,
     notebook_digest: Hash,
     # Only persisted table inputs actually read by the notebook; not
     # same-notebook sibling outputs or in-memory intermediate derivations.
     input_object_refs: list[Id, min=1, max=32],
     output_object_ref: Id,
     evidence_state: "verified"|"unresolved"
   }
   LineageView = {
     source_object_ref: Id,
     output_object_ref: Id,
     relation_kind: "notebook-derived-from",
     evidence: NotebookEvidenceRef,
     completeness: "complete"|"partial"|"unavailable"
   }
   CatalogObjectView = {
     source_ref: Id,
     object_ref: Id,
     layer: CandidateLayer,
     admission: AdmissionState,
     catalog_definition_id: Id|null,
     capture_id: UUID|null,
     artifact_hash: Hash|null,
     columns: list[CapturedColumn, max=512],
     ontology_properties: list[CatalogPropertyView, max=512],
     source_keys: list[SourceKeyFact, max=64],
     source_foreign_keys: list[SourceForeignKeyFact, max=256],
     lineage: list[LineageView, max=128],
     completeness: CaptureCompleteness,
     stamp: Stamp
   }
   SourceCaptureRequest = Mutation + {
     source_scope: "saleslt-mirror"|"quartermaster-lakehouse",
     candidate_refs: list[Id, min=1, max=16]
   }
   MetadataImportRequest = Mutation + {
     expected_revision: Revision,
     capture_ids: list[UUID, min=1, max=16],
     notebook_evidence: list[NotebookEvidenceRef, max=64]
   }
   ```

   `FixedGap` uses a fixed gap code and bounded safe object/member path, not raw
   SQL error text or arbitrary source prose. `CatalogPropertyView` distinguishes
   the ontology property type/null semantics/mapping from the captured native SQL
   type and its metadata state. `object_kind`, collation and character semantics
   retain their source metadata state; a value is never inferred when it is
   unknown, not captured, excluded or unavailable. The key/FK capture-state
   fields describe completeness of each declaration set: `complete` with an
   empty list means the source was checked and no declarations were supplied;
   partial, unknown, not-captured or unavailable sets do not establish absence.
   `constraint_ref` preserves whether the source declaration identity is known,
   while each fact preserves its declaration state. `capture_contract` identifies
   the DTO/contract version; `capture_method` and `capture_tool_version` separately
   identify how and with which tool version the immutable artifact was captured.
   The API does not infer a catalog property from every captured column.
   `LineageView` is emitted for a Silver-to-Gold pair only when its source is a
   persisted Silver table directly read by the notebook that produces the Gold
   output, as specified in architecture §13.1. Notebook evidence may document
   other derivation steps, but this DTO does not turn an in-memory intermediate
   or a sibling Silver output into a table-input edge. Where a notebook's Gold
   output has no direct Silver table input, no Silver-to-Gold `LineageView` is
   returned for it.

   Capture references and candidate refs resolve through protected server
   configuration to the exact approved source identities and allowlists. A
   request cannot supply a server, database, schema wildcard, connection string,
   query, SQL, arbitrary table, principal, credential, policy or source endpoint.
   For SalesLT the candidate registry is exactly the nine table names in §18.1;
   for curated Lakehouse metadata it is exactly the five Gold and eleven Silver
   candidates. The DTO's `max=16` is the safe per-request total because
   `source_scope` selects exactly one registry: a SalesLT request is additionally
   limited to at most nine candidate refs, while a Lakehouse request is limited
   to at most sixteen (five Gold plus eleven Silver). Reject duplicate refs and
   any ref outside the selected scope's exact allowlist; refs may narrow, never
   expand, that set. Silver refs may be retained as unresolved capture evidence,
   but a Silver candidate is admitted to the catalog only after verified direct
   table-input lineage to at least one of the five named Gold outputs, as
   specified in §18.1 and architecture §13.1. Unverified Silver lineage remains
   unresolved and cannot be promoted or imported as an admitted catalog object.

   ### 18.3 Proposed routes and outcomes

   All paths below are future `/ontology/v1` surfaces. Source capture creation is
   an operator-controlled, separately gated operation; it is not a browser
   capability and is unavailable until the exact live-source read gate and
   authenticated capture adapter are independently approved. Catalog reads and
   mutations require current admission, current generation/authority fencing and
   the caller's certificate-backed OBO for every Fabric read.

   | Method and path | Request/selector | Success and constraints |
   |---|---|---|
   | `POST /source-captures` | `SourceCaptureRequest`; allowlisted scope and candidate IDs only. | 201 `SourceCaptureView`. Captures schema metadata only; does not read rows. A faithfully partial capture may be retained and returned with explicit gaps; it is never promoted implicitly. |
   | `GET /source-captures/{capture_id}` | Exact capture ID; no raw artifact download. | 200 `SourceCaptureView`, with credential columns filtered. Current source/metadata admission applies; no source access fallback. |
   | `GET /catalogs/{catalog_id}/objects` | Existing page selector plus required `layer`; optional admitted `source_ref` and `admission` filter. | 200 `Page[CatalogObjectView]`; stable ordering and current catalog/scope filtering. Candidate status does not imply publication. |
   | `GET /catalogs/{catalog_id}/objects/{source_ref}/{object_ref}` | Exact source-qualified `{source_ref, object_ref}` path pair and paired version/checkpoint selector. | 200 `CatalogObjectView`; the pair must resolve to the same admitted captured/catalog object. Metadata and ontology definitions remain distinct. No implicit source replacement. |
   | `GET /catalogs/{catalog_id}/lineage` | Page selector and optional exact source/output object refs. | 200 page of `LineageView`; only notebook-backed lineage, never a semantic relationship or business-row result. |
   | `GET /catalogs/{catalog_id}/versions/{version}/relationship-types` | Existing catalog/version inspection selector. | 200 page of catalog relationship definitions and their exact source/key mappings; no source FK is automatically converted into an ontology definition. |
   | `POST /catalogs/{catalog_id}/versions/{version}/source-imports` | `MetadataImportRequest`, including expected aggregate revision and universal `Mutation` fields. | 200 `MutationResult`; append one audited catalog revision only after the referenced captures and notebook evidence pass scope, integrity, exact-candidate, schema, same-source and completeness checks. |
   | `PUT /catalogs/{catalog_id}/versions/{version}` | Existing `DraftEdit` full-document request from §5. | 200 `MutationResult`; remains the authoring surface for explicit relationship definitions, subject to schema and same-source endpoint checks. No relationship-instance endpoint is defined. |

   `POST /source-captures` records a source-capture operation; it does not change
   the catalog's expected revision. `POST .../source-imports` is the catalog
   mutation and must include the current expected revision and store generation.
   The source capture and catalog import are not a distributed transaction. An
   already committed capture remains immutable if a later catalog import fails.
   Every import result identifies the exact capture digest(s), catalog revision
   and audit receipt only when that catalog transaction is proven committed.

   For imports, unresolved candidate lineage, incomplete required key/column
   metadata, capture hash mismatch, unknown object identity, a sensitive-field
   filter failure, invalid catalog reference, cross-source relationship, or
   unsupported/incomplete mapping is a no-effect validation failure. It may
   remain in capture evidence, but it does not create an apparently complete
   catalog object or relationship. A partial response is never represented as a
   successful catalog import. Relationship authoring edits definitions only:
   there is no endpoint for asserting source or ontology relationship instances.

   ### 18.4 Status codes and safe failures

   Apply the shared error envelope and bounded taxonomy in §9, with these
   operation-specific applications:

   | HTTP | Use in this delta |
   |---|---|
   | 200 | Admitted metadata/catalog read or committed import/edit result. Explicit completeness and admission states remain in the body. |
   | 201 | Newly recorded source-capture artifact/receipt only after durable capture audit. It is not a catalog revision or source-row import. |
   | 400 / 415 | Malformed path/query/JSON or unsupported media type; no effects. |
   | 401 / 403 | Missing/invalid Government assertion, failed OBO, current-scope denial or disallowed origin; no fixture/mock identity fallback. |
   | 404 | Unknown or existence-hidden capture/catalog/object; do not reveal excluded inventory. |
   | 409 | Stale store generation/revision, reused request ID with different intent, conflicting capture identity, or stale catalog state; do not auto-rebase/retry. |
   | 413 / 429 | Request, candidate, page or protected operation budget exceeded; no truncation into a success. |
   | 422 | Invalid envelope, candidate outside the fixed allowlist, incomplete/contradictory capture for a required mapping, invalid catalog/lineage reference, unsupported mapping or cross-source relationship. No catalog side effects. |
   | 500 / 502 | Fixed internal error or integrity/source-contract failure; no partial success, raw driver details or inferred absence. |
   | 503 / 504 | Storage, audit, authority fence, OBO/source adapter or deadline unavailable. After a possible write/capture commit the outcome may be `unknown`; resolve through the same-generation receipt, never retry under a new ID. |

   The API response is `Cache-Control: no-store`, includes a server-generated
   correlation UUID and uses the existing proposed contract marker only if a
   future explicitly selected implementation is enabled. No wildcard CORS,
   shared cache, source URL, raw artifact download, SQL text, bearer token, actor
   selection, connection profile, exception body, or credentials are returned.
   General logs retain only safe operation/correlation IDs, fixed outcome codes,
   bounded counts and latency; restricted audit carries the required approved
   actor/change provenance.

   ### 18.5 Persistence and explicit non-implementation

   An accepted import appends catalog document bytes/hash and aggregate revision,
   `ChangeSet`, `AuditTarget` and `MutationReceipt` under the existing I2
   transaction/revision contract and separately records references to the
   immutable source capture and import receipt. The source-capture lifecycle is
   not allowed to mutate the protected original `SourceCatalogArtifact` or
   `SourceCatalogImportReceipt`. A timeout, audit outage, authority-fence failure
   or ambiguous commit never yields a success-shaped response; a known failure
   does not partially advance the catalog head. A response lost after possible
   commit is `outcome="unknown"`, not “not applied.”

   No API or UI behavior described here is implemented by this documentation
   delta. No authority/genesis, live schema writer, SQL permissions, source read,
   target write, catalog population, row verification or deployment is claimed.
   The source gate, target gate and separately approved destructive-cleanup gate
   remain independent. The local React/FastAPI prototype and hosted vanilla
   JavaScript/FastAPI application are not changed or conflated.

   **HANDOFF:** Planner for independent review of §18 and the corresponding
   architecture §13. No author self-review, implementation, live access or
   qualification is claimed.

**HANDOFF:** Design accepted; AF2 code, unexecuted SQL, mocked tests and
documentation are independently Code Reviewer approved. Identity/security, platform,
records and operations qualification is not established by design/code review
or mocks. No private reads, cloud/token/SQL/native action, provisioning,
delegation, ontology migration/load or activation performed.

## 19. PROPOSED — bounded I2 draft/demo operator population

**2026-12-16; Architect-authored; revised for Planner findings 1–4;
independent recheck pending.**
The current amendment in `docs/plan.md` is **Architect APPROVED**: DP1
resolves its physical-format/finite-payload questions below. This disposition
reviews Planner's plan, not this contract. No implementation or live result is
claimed. [ADR 0012](adr/0012-isolated-i2-demo-population.md) records the decision.

### 19.1 Closed scope and compatibility

**Read-consumer exception proposed 2026-12-16:** §19.8 alone admits a new,
isolated current-state demo reader. It does not expose demo rows to any old
reader, amend ordinary `inspect`/`verify`, or authorize live execution.

Deliver an executable `ontology/operator_demo_population.py` and supporting
`ontology/` modules, not another mock-only runner. The approved destination is
the existing Fabric database display name `ontology_catalog`, existing schema
`ontology_i2`; physical host/database identifiers must be privately verified.
Checkpoint 1 stores unchanged draft definitions; checkpoint 2 stores actual
bounded synthetic instances. Only both reconciled checkpoints establish this
bounded demo population. Then produce the separately reviewed draw.io page.

This is **not** `/ontology/v1`, `/ontology-pilot/v1`, the loopback API, hosted
OBO, or governed I2 activation. There are **no new HTTP paths/methods, status
codes, CORS rules or UI changes**. Existing routes/authentication remain
unchanged. No network listener, browser access, bearer input or request-selected
target is added. Witness/genesis/authority service, MI and hosted OBO are
**not prerequisites for this operator-only demo**. They are not bypassed in
any governed runtime. Existing CLI identity is suitable subject to §19.5.

Inspected implementation: `sql_contract.py`, `sql_migrations.py`,
`operator_initialize.py`, `adapters/operator_initialization.py`,
`adapters/operator_sql_preflight.py`, `operational_records.py`,
`operational_example.py`, `contracts/validate.py`, the catalog fixture and
existing migrations, plus local/hosted API entry points and component README.
`CatalogRevision.state` admits only published/retired; operational revisions
depend on `Release`. `synthetic_scenario()` requires published input. Do not
relabel the fixture or call that constructor with a fabricated release.
Its baseline facts below may be explicitly reproduced; its wrapper may not.

Preserve original migration bytes/manifests, format IDs, `SqlDependencies`,
retained readers, refusal tests and authority fences. Do not seed or modify
any original table, including `FormatRegistry`, `StoreState`, `ChangeSet`,
`CatalogRevision`, `Release`, assignment/binding/dataset/operational/receipt
tables. No union/view/adapter exposes demo rows to old readers. Old schema
checks may continue to refuse unknown additions; do not broaden them to make
the demo appear activated. No hosted image/upload or API startup wiring.

### 19.2 Versioned additive storage

New reviewed artifacts: `ontology/migrations/0002_i2_demo_population.sql`
and `.manifest.json`; extension identifier **`i2-draft-demo-1`**. This is a
separate extension, not a change to `i2-direct-dependency-1` or I1's format.
Do not rerun schema initialization (it correctly refuses an existing schema).

Exactly four new tables, no new schema, routines, views, triggers, external
objects, synonyms, grants or changes to existing constraints/indexes:

| `ontology_i2` table | Required columns / constraints |
|---|---|
| `DemoExtension` | `extension_id` PK fixed `i2-draft-demo-1`; `migration_sha256`, `manifest_sha256`, `base_schema_sha256`; `run_id` unique; `installed_at_utc`; `operator_reference`. Exactly one row, inserted by migration. |
| `DemoImportReceipt` | `import_id` PK; `extension_id` FK to DemoExtension; `checkpoint` unique, restricted to `definitions` or `instances`; `run_id` unique; `manifest_bytes`, `manifest_sha256`, `payload_sha256`, `catalog_sha256`; `row_count` (1 or 6 respectively); `recorded_at_utc`; `operator_reference`. Receipt means rows committed together, **not** independent verification or publication. |
| `DemoCatalog` | `catalog_id`, `catalog_version` composite PK fixed `quartermaster-supply-chain`, `0.1.0`; `import_id` unique FK to definitions receipt; `status` fixed `draft`; `raw_bytes`, `raw_sha256`, `canonical_bytes`, `canonical_sha256`; `schema_sha256`, `validator_sha256`. Exactly one row; definitions remain inside the complete catalog document, not five invented revisions. |
| `DemoRecord` | `catalog_id`, `catalog_version` FK to DemoCatalog plus `record_id` form PK; `import_id` FK to instances receipt; `record_kind`, `definition_id` (nullable only for evidence), `evidence_kind` (nonnull only for evidence); `source_id` fixed `quartermaster-gold`; `as_of_date` fixed `2026-12-01`; `key_bytes`, `key_sha256`, `record_bytes`, `record_sha256`. Exactly six rows enumerated below. |

All columns NOT NULL except the two explicitly nullable kind selectors.
Use `uniqueidentifier` for run/import IDs; `date` for snapshot;
`varchar(32)` for UTC timestamps with canonical UTC validation;
`nvarchar(128) COLLATE Latin1_General_100_BIN2` for identifiers/operator
references; `char(64)` binary-collated lowercase SHA-256; `int` for row_count;
`varbinary(max)` for bytes. Extension/checkpoint/kind strings may use
binary-collated `varchar(64)`. Named CHECKs enforce fixed values, role/kind
combinations and byte limits; FKs are NO ACTION. PK record IDs are restricted
to the six roles in §19.3, with matching kind/definition/evidence selectors.
No updates/deletes/cascades are executable loader operations.

Cross-row endpoint/input integrity and receipt-checkpoint matching are
validated by the loader inside its transaction and independently on readback;
embedded links are not SQL FKs. This deliberately small representation is not
a general graph store or production integrity boundary. Catalog JSON Schema
and reference validation remain authoritative for definitions. The demo record
envelope is a distinct, strict bounded contract, not an I1 operational document.

The migration manifest pins exact SQL/raw artifact hashes, statement order,
column/type/collation/check/FK/index inventory, before/after **schema-only**
fingerprints and the singleton insert template. It contains no instance
inserts or grants. Runtime physical object/index IDs are not schema identity.
Baseline: privately verified original 29-table schema, all 29 tables empty,
and zero existing demo objects. After migration: 33 tables, one extension row;
all other tables empty. Imports require the exact matching extension/inventory.
Any existing migration target, even empty/matching, blocks **migration**.
Definitions require zero catalog/record/receipt rows; instances require exactly
the verified definitions catalog/receipt, zero records and no instances receipt.
No adoption/upsert, additional catalogs, correction revision or generic import.

### 19.3 Exact finite payload and provenance

Definitions input is the unchanged raw
`ontology/contracts/fixtures/supply-chain.catalog.json`. Preserve its raw bytes
and separately its canonical bytes. It contains **1 source, 3 entity types,
2 relationship types, 6 properties total** (supplier 1, part 2, program 1,
supplies 0, requires 2). Governance stays draft with reviewed_by/reviewed_at/
published_at null. Logical owner/policy/connection references stay inert:
do not resolve them, create principals or infer grants.

Checkpoint 2 is the **baseline only** from `operational_example.py`:
quantity 2, not its quantity-3 correction. This is one synthetic example group,
not the full Gold dataset or a read from Fabric Gold. No notebook rerun or
external data read is involved. Every record has these envelope fields:

```text
DemoRecordDocument = {                         # strict, extra="forbid"
  mode: Literal["i2-draft-demo"], is_synthetic: Literal[true],
  record_id: Role, kind: Literal["entity","relationship","evidence"],
  definition_id: Role | null, evidence_kind: Literal["direct-dependency"] | null,
  source_id: Literal["quartermaster-gold"], as_of_date: Literal["2026-12-01"],
  key: list[tuple[field: str, type: Literal["string"], value: str]],
  payload: dict, endpoints: list[{direction: "source"|"target", record_id: Role}],
  input_links: list[{role: Role, record_id: Role}]
}
```

`Role` is exactly supplier, part, program, supplies, requires, direct-dependency.
No UUID release/source/workspace identities are copied from the mock example.
Complete keys are ordered arrays of typed triples. IDs are local to the exact
catalog/source/snapshot/import, never global business identities.

| record_id / kind | Exact payload | Exact key fields/values and links |
|---|---|---|
| supplier / entity | `{"supplier-id":"DEMO-SUP-001"}` | `supplier-id=DEMO-SUP-001` |
| part / entity | `{"part-number":"DEMO-PART-001","sole-source":true}` | `part-number=DEMO-PART-001` |
| program / entity | `{"program-id":"DEMO-PROG-001"}` | `program-id=DEMO-PROG-001` |
| supplies / relationship | `{}` | `source.supplier-id=DEMO-SUP-001`, `target.part-number=DEMO-PART-001`; endpoints source→supplier, target→part |
| requires / relationship | `{"bom-id":"DEMO-BOM-001","bom-quantity":2}` | `source.program-id=DEMO-PROG-001`, `target.part-number=DEMO-PART-001`; endpoints source→program, target→part |
| direct-dependency / evidence | Exact object below | `object-schema=dbo`, `object-name=qm_gold_exposure_evidence`, `bom-id=DEMO-BOM-001`; five input links |

```json
{"supplier-id":"DEMO-SUP-001","part-number":"DEMO-PART-001","program-id":"DEMO-PROG-001","sole-source":true,"bom-id":"DEMO-BOM-001","bom-quantity":2,"as-of-date":"2026-12-01","dataset-version":"quartermaster-starter-v1","calculation-version":"direct-dependency-v1","is-synthetic":true,"schedule-impact-calculated":false,"object-schema":"dbo","object-name":"qm_gold_exposure_evidence"}
```

Entity/relationship definition_id equals record_id, evidence_kind=null;
evidence definition_id=null, evidence_kind=direct-dependency. Nonrelationships
have empty endpoints; nonevidence has empty input_links. Relationship endpoint
order is source then target. Evidence input_links are exactly
`{role:r,record_id:r}` for supplier, part, program, supplies, requires, in that
order. Thus **3 entities + 2 relationships + 1 evidence = 6 records,
4 endpoint links, 5 evidence input links**. Links refer to these stored records,
not external files/URLs. `requires` keys follow endpoint-key grain; BOMId remains
lineage as in the catalog/example, not an invented key component.

Use the existing canonicalizer semantics
`i1-sorted-ascii-json-preserve-arrays-v1` (sorted keys, compact separators,
ASCII escaping, array order preserved, no floats/coercion/normalization);
reuse the pure helper, not the release validator/repository. SHA-256 is over
exact bytes; distinct raw/canonical hashes must not be interchanged.
Instance payload hash is SHA-256 of the canonical array in the Role order
above. Definition payload hash is SHA-256 of the canonical catalog.

Two tracked finite import manifests (proposed
`ontology/migrations/0002_i2_demo_definitions.manifest.json` and
`0002_i2_demo_instances.manifest.json`) pin all source paths/raw hashes,
catalog/schema/validator/canonicalizer bytes and hashes, this contract's
payload version, counts, ordered record/key/link hashes, and relevant
`operational_example.py`/`operational_records.py` bytes. Instance manifest
includes the six complete record documents above, draft catalog hash,
`example_semantics="baseline-quantity-2-only"`,
`completeness="one-synthetic-group-only"`,
`transform_version="i2-draft-demo-projection-v1"`,
`calculation_version="direct-dependency-v1"`,
`dataset_version="quartermaster-starter-v1"`,
`snapshot="2026-12-01"` and
`limitations=["synthetic-example-not-live-source","no-schedule-impact","no-source-history"]`.
These are demo provenance labels, not registered/sealed Dataset or CalculationRun.
Recorded timestamps are actual import UTC, never backdated to the snapshot.
No invented effective intervals, revision history, reviews or assignments.

Backend must compute and pin actual digest literals from reviewed bytes in
these manifests; none are claimed calculated here. UnitTester independently
derives/compares them. Approval must name those actual manifest/artifact
digests; placeholders, runtime-learned expected hashes and self-hashing cycles
are invalid. A manifest hash is external to its own bytes. Migration receipt
values are bound by the private permit, not embedded into its SQL hash.

### 19.4 Executable modes, bounds and transaction ownership

The population mode matrix below remains closed. The separate §19.8 reader
is not another population mode. Its explicit admission is the sole exception
to the postcommit “stop/use no consumer” restriction for these accepted demo
contents; governed consumption and all writes remain stopped.

Proposed closed CLI (not implemented/runnable yet):

```text
operator_demo_population.py --allow-demo-population
  --mode validate|inspect|migrate|definitions|instances|verify
  --manifest ABSOLUTE_FILE
  [--config ABSOLUTE_FILE --permit ABSOLUTE_FILE --custody-directory ABSOLUTE_DIR]
```

No opt-in means fixed `disabled`, before config/file/identity/driver/network
access. Reject duplicate/unknown arguments without echo. The closed matrix is:

| Mode | Allowed manifest `stage` | Private arguments | Required state / result |
|---|---|---|---|
| validate | migration, definitions, instances | none | Offline artifact/payload validation only; no target state claim |
| inspect | migration, definitions, instances | config + read permit + custody directory | Exact cumulative **before** state for that stage |
| migrate | migration only | config + write permit + custody directory | Before migration → migrated |
| definitions | definitions only | config + write permit + custody directory | Migrated → definitions |
| instances | instances only | config + write permit + custody directory | Definitions → instances |
| verify | migration, definitions, instances | config + read permit + custody directory | Exact cumulative **after** state for that stage |

`--permit` selects the indicated strict read/write envelope (§19.5), not two
permit flags. Partial private argument sets and wrong manifest/mode combinations
fail before identity/driver access. The same strict config schema applies to
all five online modes; validate accepts none of it. Read modes have no expected
future state or payload digest fields. Inspect is not loose discovery: mismatch
retains observed evidence but fails. Verify never writes or migrates, accepts a
before state, resumes an attempt, clears an uncertainty latch, or verifies a
later stage as an earlier one. To verify instances, supply the instances
manifest; it pins both predecessor manifests and verifies the whole cumulative
state. Definitions likewise pins migration. Previous verification evidence
hashes are required in the next write permit, not a future hash guessed by a
read invocation. Neither read mode creates schema/rows. No mode runs another
mode automatically; no arbitrary SQL/path/target overrides.
Allowlisted tracked artifacts only, read once with symlink/race/hash checks;
configuration/manifests cannot supply executable SQL or external payload refs.

All three manifests are strict `extra="forbid"` envelopes sharing
`format="i2-draft-demo-manifest-v1"`, `stage`, `extension_id`, ordered
`artifacts:[{path,raw_sha256}]`, and the applicable finite payload fields in
§19.3. Paths are repository-relative members of the reviewed artifact allowlist,
not directories/URLs. The migration-specific fields are exactly
`base_schema_sha256`, `after_schema_sha256`, `before_inventory`,
`after_inventory`, `sql_sha256`,
`statements:[{ordinal,byte_offset,byte_length,sha256,operation,table}]` and
`extension_template`. There are exactly five contiguous, ordered SQL slices:
CREATE TABLE DemoExtension, DemoImportReceipt, DemoCatalog, DemoRecord, then
one parameterized INSERT into DemoExtension. No GO/dynamic SQL, conditional
DDL, extra statement, user-supplied SQL or other row insert is accepted.
Ordinals are integers 1–5, offsets/lengths are byte counts over strict UTF-8
SQL with first offset 0, each next offset equal to the prior end, and final
end equal to raw SQL length. Slice and whole-file hashes must match reviewed
bytes. Inventories are the complete schema arrays defined in §19.5; their
digests must equal the corresponding schema-only hashes. The final INSERT
lists the seven columns in the template order below and exactly seven `?`
value markers, bound in that order; it cannot choose identifiers at runtime.
`extension_template` has exactly `extension_id="i2-draft-demo-1"`,
`migration_sha256=sql_sha256`, `manifest_sha256="$manifest-sha256"`,
`base_schema_sha256`, `run_id="$permit.run_id"`,
`installed_at_utc="$actual-utc"`, `operator_reference="$permit.operator_reference"`.
These are closed substitution markers, never expressions. `$manifest-sha256`
is the hash of the final raw manifest bytes, stored only after hashing, not a
self-hash field. Migration `payload_sha256` hashes this instantiated singleton
under the deterministic projection below (omitting only run ID/time); the
projection digest lives in the write permit, not the manifest. No circular
state/hash dependency or arbitrary migration payload is admitted.

Limits: catalog raw/canonical each ≤64 KiB; record ≤8 KiB; key ≤2 KiB;
manifest ≤128 KiB; SQL artifact ≤128 KiB; total imported payload ≤256 KiB;
JSON depth ≤16, strict UTF-8/unique keys/no nonfinite/floating values.
Exact counts above are limits, not defaults. One active online process per
stable target ledger, not per evidence directory; one non-replenishing attempt
per permit/run UUID, reserved durably before identity/SQL work (§19.5).
No automatic retry/resume/replay.
One SQL connection at a time; close before opening independent readback.
Connection timeout 15s, statement/lock timeout 15s, transaction budget 60s,
whole invocation 180s. Capture bounded private evidence ≤2 MiB.

The new loader/adapter owns the connection, autocommit setting, transaction,
commit/rollback and cleanup; injectable low-level clients must not commit.
Imports use autocommit off, XACT_ABORT ON, SERIALIZABLE with target-qualified
locking of the extension row and checkpoint key ranges. Recheck exact state,
artifact/approval window and original empty-table invariants under the lock.
Use fixed reviewed SQL and bound parameter values only. Insert receipt then
catalog, or receipt then **all six records**, in a single transaction; validate
stored bytes/rows/links/counts before commit. No receipt is committed alone.
Close, reconnect and independently query committed bytes/counts/hashes.

**Migration deliberately uses sequential autocommit, not transactional DDL.**
The existing initializer and `adapters/operator_initialization_odbc.py`
verify Driver 18 autocommit=1 and submit fixed SQL slices individually.
The recorded 2026-12-15 04:02:06Z–04:02:23Z initialization completed 38 DDL
statements and independently reconciled 29 empty tables (see
`docs/testing-and-validation.md`, Fabric schema initialization evidence).
That supports this bounded fixed-DDL approach, not DDL rollback or new target
observations. Reuse its native connection/session/statement checks and
intent-before-dispatch/completion capture pattern, with a new reviewed artifact
registry; do not broaden or rerun the old initializer.

For migrate only, verify autocommit on and zero entry transaction state,
exclusive coordinated schema-change window, exact absent demo objects and
unchanged base before the first slice. Capture intent/completion for each of
the four CREATEs (constraints inline), then the singleton INSERT. No BEGIN,
transactional-DDL qualification experiment or rollback claim is required.
Stop at the first failure; confirmed earlier creations remain. Known partial
DDL is `partial-applied` and is never a successful migrated state; unacknowledged
submission is `unknown`. A missing singleton does not prove no DDL ran.
Neither state permits retry/resume/adoption/automatic cleanup; fresh read-only
inspection and a separately reviewed scoped recovery decision are required.
Even all four empty tables without the singleton block a second migrate.
Fresh independent verification alone establishes the migrated stage.

Only the two data imports require atomic DML. The existing native initializer
has no transaction-completion interface and is not an import client. The
existing `operator_sql_preflight.py` supplies a Driver 18 `pyodbc` connection
pattern, but uses autocommit=True; the new adapter must explicitly own
autocommit=False, commit/rollback, bound binary/UUID parameters and result
draining, with no imported helper changing its transaction policy. Before
either import, verify actual Driver 18/session transaction settings and required
DML/locking support on the approved target. Unsupported settings/SQL stop the
import (`transaction-unsupported`); do not substitute autocommit row inserts.
Offline review/tests establish the implementation, not target atomicity.
Any genuinely unresolved target DML/locking incompatibility is reported at
that boundary, not a blanket prerequisite for the already-evidenced DDL path.

Known precommit failure: rollback, confirm transaction closure and read-only
reconcile previous state; report rolled-back only with confirmation. Failure
to confirm rollback, lost commit acknowledgement, cancellation/process death
after dispatch or mismatched readback: **outcome unknown**, stop writes,
preserve private attempt/evidence and require separately approved inspection.
Never infer rollback from a missing receipt or rerun to find out.
This rollback policy applies to DML, not already autocommitted migration slices.
Committed rows remain immutable; postcommit reversal is stop/use no consumer,
retain evidence, and obtain a new specifically reviewed deletion/migration
approval. No DROP/DELETE rollback is shipped by this task.

### 19.5 Private target, identity and evidence

§19.8 uses separate current-state read admission/evidence, not these consumed
population permits or completed-write verification. Nothing in that exception
supplies missing historical evidence or releases the target's WRITE HOLD.

Reuse `GovernmentDatabaseProfile` and operator preflight/initialization
validation/custody patterns, **not** their old permits or synthetic I2 session
interfaces. Autocommit submission is appropriate only for §19.4's migration,
not the imports. Private config is strict,
owner-only mode 0600, regular single-link file under ignored `ontology/.local/`,
with no symlink traversal. Custody directory is owner-only 0700, bounded and
durable; reserve attempt and verify evidence can be retained before submission.
No implicit environment/config discovery or token/endpoint CLI arguments.

The strict config fields are exactly `profile` (existing
GovernmentDatabaseProfile fields), `expected_tenant_id`,
`expected_subscription_id`, `expected_operator_oid`,
`expected_sql_principal`, `target_evidence_path`, `target_evidence_sha256`,
`ledger_path`, `ledger_id`, `ledger_genesis_sha256`. Profile fields are exactly
`host`, `database`, `authority`, `scope`, `encrypt`,
`trust_server_certificate`, `hostname_validation`, with the existing
GovernmentDatabaseProfile checks; `expected_sql_principal` is the exact
privately approved SQL principal name, not a principal to create.
UUIDs are canonical
lowercase hyphenated strings; hashes are lowercase 64-hex; all private paths
are absolute protected local paths. The profile binds exactly one allowlisted
Government host/generated physical database, authority and SQL audience;
it cannot contain credentials, executable SQL, mode flags or grant settings.
Keep display-name→physical database/workspace membership
verification in private owner-approved target evidence; display names/suffixes
alone are insufficient. Require current schema inventory/fingerprint, database
identity equality, database VIEW DEFINITION, complete visibility of all 29
original tables, existing required SQL rights and an approved exclusive change
window. Any nonempty original table or conflicting/partial extension stops.
Permissions are verified, never granted; no identity fallback/escalation.

Use existing signed-in Azure CLI human account only, with
`environmentName=AzureUSGovernment`, exact tenant/subscription/user context and
token oid equal to the separately approved operator. Pin Government SQL
resource `https://database.usgovcloudapi.net/`, issuer/tenant/audience/lifetime
consistency and encrypted Driver 18 transport
(`Encrypt=yes;TrustServerCertificate=no`, hostname validation). SQL service
validates the token; local decoding is a consistency check, not signature
authentication. Verify actual admitted SQL principal against the privately
approved mapping. Stop if that mapping/visibility cannot be established.
No `az login`, cloud/account switching, consent, grants, certificate setup,
OBO/MI/SP/default credential chain or provisioning is performed by this tool.

**Local custody, not an authority service.** During owner-approved offline
private-input preparation, create one protected durable target ledger outside
the selectable evidence directories; assign its UUID once and retain the hash
of its immutable genesis (format, ledger UUID, exact physical target/profile
digest). The owner-approved target evidence pins this genesis and its canonical
absolute path; config and every permit must match that same binding. Neither a
new config file nor another `--custody-directory` authorizes another ledger.
Target evidence is the protected human-approved anchor, not runner-generated
authority. This retains the existing private-owner trust boundary; it is not
tamper resistance against an owner who rewrites all approval inputs.

The loader never creates, replaces, truncates, relocates, resets or repairs the
ledger. Missing/unreadable/corrupt, mismatched genesis/UUID/path/target, symlink,
wrong ownership/mode/link count, duplicate IDs, broken record chain or
invalid reservation encoding fail `custody-invalid` before identity/network.
The directory is 0700, ledger 0600, regular single-link, no symlink traversal.
Ledger growth is bounded at 8 MiB; exhaustion stops before reservation/SQL,
never rotates or truncates it. This is single-operator local exclusion, not a
cross-host lease; operating from copied private roots is not authorized.
Hold one exclusive ledger lock for the entire invocation. Atomically reserve
both permit_id and run_id and fsync the reservation before identity access;
IDs are consumed on every exit including pre-SQL failure and process death.
Append bounded, sequenced, hash-chained intent/completion/outcome entries and
fsync before SQL dispatch and after acknowledgement; do not remove entries.
Each reservation records its protected evidence destination; completed writes
record the final evidence hash and exact stage/run/import IDs and time bounds.
Readback/verify resolves that stage's write and predecessor evidence through
these ledger references, checks file protection/hash and artifact/target
binding, and never substitutes the current read permit's IDs for write IDs.
Absent/incomplete required write evidence prevents successful verification.
Evidence destinations are custody files, never executable/payload references.
The selectable custody directory holds evidence only and must be writable and
durable before reservation. It cannot change exclusion or replenish attempts.

An unfinished dispatched intent, partial migration or unknown DML outcome
latches the physical target against **all later writes**, even with new IDs
or another evidence directory. A closed, fully captured pre-dispatch failure
does not latch it. Read-only inspect/verify may reserve fresh IDs against a
valid latched ledger and retain reconciliation evidence; they never clear the
latch. Missing/corrupt ledger requires private recovery/reconciliation of the
original ledger and retained evidence, not a new identity/file. Any clearing
or recovery write needs a separately reviewed exact-state recovery decision;
no reset/repair/unlock CLI is delivered. Normal success does not require a
new authority, signature service, Witness deployment or cloud resource.

Private permits are strict extra-forbid discriminated envelopes. Shared fields:

```text
{permit_id: UUID, run_id: UUID, mode: NonValidateMode, stage: Stage,
 config_sha256: Hash, expected_operator_oid: UUID, operator_reference: Id,
 target_evidence_sha256: Hash, expected_schema_sha256: Hash,
 ledger_id: UUID, ledger_genesis_sha256: Hash,
 manifest_sha256: Hash,
 not_before_utc: UTC, expires_utc: UTC, max_attempts: Literal[1],
 approval_reference: Id}
```

For `inspect|verify`, add exactly
`expected_observed_projection_sha256: Hash`. It is the known before-state for
inspect or the deterministic committed stage expectation for verify, never a
future observation/evidence hash. There is no `payload_sha256`,
`expected_before_sha256`, `expected_after_sha256`, import ID or migration SQL
hash field in a read permit. Artifacts and predecessor manifests are still
validated transitively via the selected manifest.

For `migrate|definitions|instances`, add exactly
`migration_sha256`, `payload_sha256`, `expected_before_projection_sha256`,
`expected_after_projection_sha256`, `prior_verification_evidence_sha256`
(null for migrate, required hash otherwise), and `import_id` (null for migrate,
one prechosen UUID for either import). Expected schema is before-state schema.
Definitions/instances bind their own run/import IDs and exact verified
predecessor evidence; they do not prescribe predecessor runtime IDs.

These are protected records of the user's approved demo scope and the exact
operator/window/artifact binding, not a new signed authority/Witness system
or a grant. Do not reopen the user's population authorization or require
another approval service. Existing consumed initialization permits cannot be
reused. Check the current bounded window before each DDL dispatch, DML dispatch
and DML commit; expiry stops remaining work, never refunds an attempt.

**Deterministic expectation versus full observed evidence.** Name all state
hashes `projection_sha256`; never compare a preapproved hash to full evidence.
Projection version is `i2-draft-demo-state-v1`:

- Canonical document is `{format, schema, tables}`. `schema` contains all
  original and admitted demo table/column/type/collation/nullability/constraint/
  FK/index definitions from the reviewed inventories, no engine object IDs,
  allocation statistics or creation/modification timestamps. Normalize engine
  expressions with the existing reviewed schema-comparison semantics, not
  whitespace-stripping. Sort schema objects by binary UTF-8 qualified name,
  members by declared ordinal (constraint/index names break ties).
- `tables` contains **every** original and demo table in binary UTF-8 qualified
  name order, each `{name, count, rows}`; absent demo tables are absent schema/
  table entries, not empty-table substitutes. Every original table must have
  count=0 and rows=[] at every stage. Demo rows contain every column except
  DemoExtension.run_id/installed_at_utc and
  DemoImportReceipt.run_id/recorded_at_utc. Exclude no payload/provenance/hash
  bytes, including manifest bytes and operator_reference.
- Replace each receipt `import_id` and its DemoCatalog/DemoRecord FK values
  with the semantic string `definitions` or `instances`, determined by the
  joined receipt checkpoint, before sorting/hashing; reject missing/ambiguous
  joins. All other identifiers/values remain exact. Sort rows by canonical
  encoded PK tuple bytes after this replacement; PK column order is the
  reviewed SQL declaration order. Binary columns encode as lowercase hex
  strings; integers remain strict integers, null remains JSON null, all SQL
  text is exact Unicode, dates are YYYY-MM-DD. No float, trimming, collation
  folding or Unicode normalization. Apply §19.3's sorted-ASCII compact JSON
  canonicalizer to the complete document, no BOM/newline; hash those bytes
  with SHA-256. Schema-only fingerprints use the same schema array encoding.
- Payload digests remain distinct: canonical catalog or six-record array
  (§19.3); migration hashes the projected singleton column object above.
  Raw artifact, payload, schema, state projection and evidence digests are
  distinct typed fields, never interchangeable. State expectations are computed
  offline from fixed artifacts, known predecessor rows and the permit's
  operator reference, not learned from the observed output. They live outside
  the manifests they hash, avoiding a self-hashing cycle.

Excluded dynamic values are still **validated**, not trusted or discarded.
For the current write, UUIDs equal the permit and durable reservation; import
IDs are unique and FKs exact. For predecessors, validate canonical UUIDs,
uniqueness, exact receipt/catalog/record joins and equality to independently
retained predecessor evidence/ledger. Independent verify binds current dynamic
values to the completed write reservation/evidence too. UTC timestamps must
be canonical `YYYY-MM-DDTHH:MM:SS.ffffffZ`, within that stage's captured dispatch/
acknowledgement interval and approved window, with definitions before instances;
permit validation requires enough window for the invocation budget. Capture
actual bounds and reject unknown/unverifiable time/ID provenance. Engine IDs
may differ from any prior environment but must map uniquely to the observed
qualified inventory without extra objects.

Full observed evidence retains all returned columns, physical IDs, UUIDs,
timestamps, query/dispatch/acknowledgement bounds and validation results,
in addition to canonical projection bytes/digest. Its `evidence_sha256` is
SHA-256 over the final canonical evidence document (binary values hex, arrays
in recorded query/row order), with that digest stored externally, not inside
its own document. It is calculated **after** capture and cannot be a future
approval expectation. A matching projection without successful dynamic checks,
complete capture and fresh readback is not verification.

General stdout/diagnostics contain only mode, run UUID, counts/hashes, fixed
error code and outcome; no principal details, host/database strings, tokens,
connection strings, raw SQL/rows, private paths or exception text. Private
evidence retains approved target/identity comparisons, exact manifests,
before/after inventories/counts/digests, submission/transaction/cleanup outcomes,
timestamps and fresh-connection readback bytes/hashes. Never persist tokens.
Evidence hashes prove matching bytes, not independent authority or successful
commit by themselves. A separate reviewer/operator uses `verify` with its own
fresh permit/process and source manifests; it must not trust the loader receipt
as its sole oracle or use a cached/mock result. This fresh read permit requires
only the already-derivable expected projection, never a not-yet-produced
full after-evidence hash.

Result envelope (CLI JSON, not an HTTP response):

```text
{mode: Mode, run_id: UUID|null, code: FixedCode|null,
 outcome: "disabled"|"validated"|"inspected"|"not-applied"|"rolled-back"|
          "partial-applied"|"committed-unverified"|"verified"|"unknown",
 counts: dict[AllowlistedTableOrKind, StrictInt],
 manifest_sha256: Hash|null, evidence_sha256: Hash|null}
```

Fixed failures: `disabled`, `request-invalid`, `config-invalid`,
`artifact-mismatch`, `payload-invalid`, `bounds-exceeded`, `approval-denied`,
`identity-denied`, `target-mismatch`, `schema-mismatch`, `existing-target`,
`permission-denied`, `transaction-unsupported`, `timeout`, `cancelled`,
`sql-failed`, `rollback-unconfirmed`, `commit-unknown`, `readback-mismatch`,
`evidence-failed`, `cleanup-failed`, `custody-invalid`, `attempt-consumed`,
`target-latched`, `partial-ddl`. Exit 0 only for successful requested mode
with complete evidence/cleanup; nonzero otherwise. Commit known but readback
unavailable is committed-unverified, not rollback or population success.

### 19.6 Independent acceptance and operator handoff

Planner reviews §19/ADR 0012 before implementation. Backend authors executable
loader, adapter and versioned artifacts; UnitTester independently authors
network-blocked tests in `ontology/contracts/`; independent code review covers
both. Required cases: default-off before side effects; strict parser/hash/bounds;
wrong cloud/tenant/operator/physical target/SQL principal; incomplete visibility;
nonempty original tables; existing/partial/conflicting demo state; stale permit;
duplicate invocation/concurrency across different evidence directories;
missing/corrupt/replaced ledger and target-wide uncertainty latch;
every valid/invalid mode/manifest/private-config combination; migration slice/
template/hash-cycle rejection; equal deterministic projections despite distinct
valid runtime IDs/times, but rejection of invalid dynamic values; read-only
permits without future hashes; exact-stage verify rejecting earlier/later states;
partial/autocommit DDL failure at each slice with no retry/rollback claim;
incorrect keys/endpoints/input links or
quantity/snapshot; driver commit injection; rollback/cancellation/ambiguous
commit; evidence/cleanup failures; fresh readback tampering. Retain all original
production activation/authority refusal regressions without weakened assertions.

Later operator runbook must provide numbered executable steps, each with
explicit working directory
`/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/catalog-demo-population`,
preprovisioned Python 3.13/uv/locked dependencies/native Driver 18 prerequisites,
separate exact-target approvals, private file preparation, exact implemented
commands, expected output and fixed failure-report fields. No install or command
is requested in this design review. The proposed invocation order is:
offline validate → approved inspect → separately approved migrate → independent
migration verify → separately approved definitions → independent definitions
verify → separately approved instances → independent instances verify.

Expected cumulative table rows:

| Stage | DemoExtension | DemoImportReceipt | DemoCatalog | DemoRecord | Original 29 tables |
|---|---:|---:|---:|---:|---:|
| migrated | 1 | 0 | 0 | 0 | 0 each, unchanged |
| definitions reconciled | 1 | 1 | 1 | 0 | 0 each, unchanged |
| instances reconciled | 1 | 2 | 1 | 6 | 0 each, unchanged |

Independent verification compares exact raw/canonical document bytes, manifest
digests, all six payloads/complete keys, four endpoints, five evidence links,
provenance and schema/production invariants. Definitions-only success must be
labelled partial. The later editable diagram distinguishes actual verified
state from proposal, definitions from instances, and operator/importer/tester/
reviewer responsibilities from SQL grants. It must state Witness deferred and
original governed runtime unchanged. No draw.io success/population claim now.

### 19.7 PROPOSED amendment — exact-state completion of the failed migration

This is the separately reviewed exact-state recovery decision required by
§§19.4–19.5, not a deployed recovery capability or permission to replay migrate.
It covers only failed run `28e5b742-1af1-47be-a5ef-b7eb6cd35309`.
The user's direction to proceed with bounded population includes this tightly
coupled correction/completion; no renewed general population approval, Witness,
new resource or authority service is required. Independent Planner review,
source/test/CodeReviewer review and a protected exact operator/window/artifact
recovery permit remain required before execution. This amendment does not
itself prepare that permit or execute a write.

**Evidence basis and limits.** Paths below are relative to the delivery checkout:

| Retained file | SHA-256 |
|---|---|
| `ontology/.local/demo-population-run/evidence/migrate/28e5b742-1af1-47be-a5ef-b7eb6cd35309.json` | `439c1c91c477cdbee161b4c45d1472ead624ad1e6d839823833fa536be1c446e` |
| `ontology/.local/demo-population-run/diagnosis.private.json` | `867f44636f757e625d9ff859f0dec1f964edaf4d86b2cf24e803d06b564cbf64` |
| `ontology/.local/demo-population-run/reconciliation.private.json` | `ef6650d800ef25b0c62da4a2f216236933b606893a36ae97ce3bb7c4ab288f53` |

The diagnosis confirms unquoted reserved T-SQL identifier `checkpoint` in
slice 2 and adapter INSERT/SELECT/checkpoint-locking SQL. Quote `[checkpoint]`
at every executable reference; retain the logical field name and schema
semantics. No server SQLSTATE/native error/message was retained: the concrete
source defect is consistent with the stop, not proof of the exact returned
server diagnostic. The failed run acknowledged only slice 1, with
`partial-ddl` / `partial-applied`; definitions and instances did not run.

The reconciliation file persists the independently reported UnitTester read
at 2026-12-16 13:41:00–13:41:37 UTC: exactly 30 tables, original 29 visible,
unchanged and each empty; only DemoExtension added, exact reviewed schema,
empty; DemoImportReceipt/DemoCatalog/DemoRecord absent. Reported normalized
schema SHA-256 is
`0459bae72ac038d61325efc40d8160f8dad7c37709d3f527b662a71f429b010d`.
The persister did not perform those reads or independently recheck custody.
Full raw observations were **not** durably retained; their reported in-memory
hash is not a retained evidence hash or a state-projection expectation.
The reported zero transaction count/state concerns that session only.
These limitations require fresh complete durable before-state capture, not
reconstruction of missing observations or another general qualification program.

**Closed recovery envelope.** Extend the existing default-off CLI only with
`recover-migration`; admit one new strict manifest stage `migration-recovery`
for `validate|inspect|recover-migration|verify`. All existing mode/stage pairs
and refusals remain unchanged. Inspect requires the exact partial before-state;
verify requires the exact migrated after-state. Only this recovery-specific
verify may append the narrowly defined completion event below. No new HTTP
path, Pydantic HTTP envelope, authentication, CORS or hosted/local UI changes.

The strict extra-forbid recovery manifest has:

```text
{format: Literal["i2-draft-demo-recovery-v1"],
 stage: Literal["migration-recovery"], extension_id: Literal["i2-draft-demo-1"],
 failed_run_id: UUID, failed_evidence_sha256: Hash,
 diagnosis_sha256: Hash, reconciliation_sha256: Hash,
 original_migration_sql_sha256: Hash, original_migration_manifest_sha256: Hash,
 corrected_migration_manifest_sha256: Hash,
 artifacts: list[{path: ReviewedRepositoryPath, raw_sha256: Hash}],
 before_inventory: CompleteSchemaArray, after_inventory: CompleteSchemaArray,
 statements: list[{ordinal: StrictInt, source_ordinal: StrictInt,
                  byte_offset: StrictInt, byte_length: StrictInt, sha256: Hash,
                  operation: FixedOperation, table: AllowlistedDemoTable}]}
```

Hashes/run above are pinned literals from the retained evidence, not freely
selectable recovery targets. Original SQL hash is
`827d4c38e233f8be53530cfaa05eea3ecd9a1be5878ae28cd995b39b315d13fb`;
original raw migration-manifest hash is
`9c5bb4cc7c4a0d5b1b5898dd69540a1f9b20d31d3acebe33f868868ac584c541`.
Backend must deliver a separately versioned corrected full migration artifact
and manifest, independently reviewed registry pins, and this recovery manifest.
Its exactly four slices are ordinals 1–4 mapped to corrected full-migration
source ordinals 2–5: three CREATEs then the parameterized singleton INSERT.
Offsets/lengths/hashes address those exact slices in the corrected full SQL;
they cover its suffix, not its retained first CREATE. No conditional CREATE,
ALTER, DROP, cleanup, other insert, target override or arbitrary SQL is admitted.
Corrected first-CREATE schema must equal the observed retained DemoExtension.
After inventory equals the corrected full migration's unchanged logical schema.

Recovery write permits use §19.5's shared and write fields, with
`mode="recover-migration"`, `stage="migration-recovery"`, `import_id=null`,
`prior_verification_evidence_sha256=null`, and add exactly
`failed_run_id`, `failed_evidence_sha256`, `diagnosis_sha256`,
`reconciliation_sha256`, `expected_ledger_tip_sha256`.
These bind the pinned files above and the last ledger record immediately
before reservation; any intervening append requires a newly reviewed permit,
not an adjusted expectation/retry. `manifest_sha256` pins the recovery manifest;
`migration_sha256` pins corrected full SQL; schema/before/after/payload hashes
retain their distinct §19.5 meanings. Read permits retain their existing fields,
select the recovery manifest and pin the known exact partial/migrated
projection; no future full-observation hash is requested. Compute the partial
projection offline from the reviewed original inventory plus empty
DemoExtension, using §19.5, not from the unretained in-memory hash.

**Bounded dispatch and custody.** Reuse the same protected config, target,
human identity, Government transport, visibility checks, ledger UUID/genesis/
path, exclusive target lock, timeouts, evidence limits and single-use IDs.
Before identity access, validate the entire original chain/evidence and reserve
new recovery permit/run IDs durably in that ledger. The only latch exception
permits this one bound recovery while the named failure remains latched.
Any unrelated pending/unknown/partial write still blocks it. A prior dispatched
recovery cannot be retried by a new permit; further completion needs another
separately reviewed exact-state decision.

Under the exclusive coordinated schema-change window, freshly capture and
durably retain complete actual inventory/rows, target/identity comparisons and
schema/state projection before any corrective dispatch. Require exactly the
reported partial state, no extra/colliding objects or constraints, all original
29 tables unchanged and empty, and no demo rows. Recheck the window and exact
expected state before each remaining slice (including acknowledged additions).
Use verified autocommit and zero entry transaction state; retain each
intent-before-dispatch and acknowledgement. Preserve DemoExtension unchanged;
never resubmit its CREATE. Stop on first mismatch/failure/uncertainty; retain
partial additions and latch, with no rollback/retry/cleanup claim.

A narrow native syntax check may precede mutation on a dedicated session with
`SET PARSEONLY ON`, only where supported and proven nonexecuting for the exact
reviewed statements through the selected driver. Cover the corrected DDL and
parameterized singleton/adapter INSERT, SELECT and locking SELECT syntax;
retain exact hashes, session settings and results. Do not interpolate values
or execute statements as a fallback when parameter-marker handling or
PARSEONLY is unsupported. Close the parse session before any execution session;
failure or uncertain cleanup stops. Record unsupported coverage explicitly
for review before dispatch; no silent skip. Parsing proves syntax only, not
permissions, binding, schema compatibility or DML atomicity; it introduces no
resource changes, authority program or prerequisite Witness experiment.

**Honest provenance and completion.** Preserve original commit `588d1e5`,
original executed SQL/manifest bytes (including original EOF whitespace),
captured hashes and all failed ledger/evidence bytes. Do not repin old records
to corrected bytes or relabel the first attempt successful. Corrected delivery
files and import manifests/registry pins are new reviewed revisions; the
original migration manifest's extra EOF blank line is not edited in this task.
The singleton records corrected full SQL and corrected full migration-manifest
hashes, recovery run ID/operator and actual insertion time using the existing
seven-column template. These identify the reviewed completion target, **not**
a claim that corrected slice 1 or a full corrected migration was executed.
Retained recovery evidence explicitly maps original acknowledged slice 1 plus
corrected slices 2–5 and their actual runs/hashes/times. No schema column or
invented import/publication receipt is added to hide that composite provenance.

After four acknowledgements, close execution and capture complete fresh-session
after-state evidence with full dynamic validation. Return
`committed-unverified` until independent verification; no definitions/instances
yet. Ordinary migration verification and later predecessor resolution must
recognize this explicit composite provenance, never fabricate a successful
original migration outcome or replace original IDs/times.

An independent `verify` against the recovery manifest reserves its own read
IDs, resolves both retained attempts and exact corrected artifacts, checks all
33 table schemas and expected rows (singleton only), original empty-table
invariants and singleton recovery-run/time bounds. Only after durable recovery
and independent verification evidence and confirmed session cleanup, append
and fsync one hash-chained `recovery-completion` event in the existing ledger.
Its strict data fields are `failed_run_id`, `failed_evidence_sha256`,
`recovery_run_id`, `recovery_evidence_sha256`, `verification_run_id`,
`verification_evidence_sha256`, `recovery_manifest_sha256`, `at_utc`.
All references must resolve uniquely to matching protected reservations,
outcomes/evidence and this reviewed recovery; reject duplicate completion.
This event resolves only the named failure and its successful recovery's
write block; it does not edit their terminal records, refund attempts, erase
pending history or clear any unrelated latch. Completion-event absence,
invalidity, evidence loss, persistence failure or a new uncertain dispatch
keeps writes blocked. No generic unlock/reset/adoption command is introduced.

After completion, ordinary definitions then instances may proceed only with
their own exact corrected manifests/permits and independently verified
predecessor evidence. The migration predecessor is the composite recovery plus
independent verification, not the failed run alone. Preserve existing result
envelope/fixed errors; no recovery HTTP status codes. Independent tests must
cover wrong failed-run/evidence/tip, state drift/collisions/nonempty originals,
every slice failure, duplicate recovery/completion, process death and missing
durable evidence/event, native-parse nonexecution/unsupported coverage,
honest composite provenance and later-stage predecessor rejection/acceptance.
No live recovery, source implementation, tests or author self-review is
performed by this amendment.

#### Historical anchor window; current finite mode permits (proposed)

The original target anchor's change window expired during independent review;
the protected recovery-inspect preparation records no SQL, reservation or
consumption. For this closed recovery and its remaining definitions/instances,
retain the **exact original config and target anchor**, including their dates
and raw hashes. The anchor's `schema_change_window` remains historical scope
evidence for the first migration attempt, not the current execution clock.
Current protected mode permits supply the finite execution windows under the
ongoing user demo authorization. This narrowly supersedes the requirement to
intersect current time with the anchor window for the operations below.
No new config/anchor lineage, file format, field, ledger or trust framework.

Apply this exception only with original config SHA-256
`6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b`
and original target-anchor SHA-256
`1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09`,
for `inspect|recover-migration|verify` with this exact recovery manifest, and
`inspect|definitions|instances|verify` with the reviewed corrected definitions/
instances manifests and their existing stage restrictions. It does not admit
another `migrate`, other target, arbitrary manifest or scope. Retain the
original-window behavior outside this closed exception.

Keep all anchor/config parsing, raw-hash, profile, physical mapping, tenant,
subscription, operator/SQL-principal, schema/collation, approval-reference and
ledger path/UUID/genesis checks unchanged. Historical reservation anchor hashes
must still equal that unchanged anchor hash; do not relax ledger replay.
Continue validating the anchor's historical timestamps as well-formed and
ordered. Do not rewrite dates or claim a past window remains exclusive.
Original attempt timing remains checked against its original permit **and**
original anchor window; later attempts use their own retained permits.

Each new permit retains the existing extra-forbid schema, exact config/anchor/
artifact bindings, explicit mode/stage, new single-use permit/run IDs and
`max_attempts=1`. Require canonical ordered UTC bounds of at most 30 minutes,
current time within those bounds, and the full 180-second invocation budget
at entry. Recheck that permit window before each dispatch and DML commit as
already required. The protected permit records the operator's current finite
window confirmation, including the exclusive coordinated schema-change window
for recovery DDL; ongoing general user authorization alone does not establish
current exclusivity. No extra signer, new general user approval or approval
service is introduced. Later independent read/verification permits may use
their own finite windows; predecessor execution timing is validated against
the predecessor's retained permit, not the verifier's dates or the historical
anchor dates.

Never edit/reuse an expired permit, extend a reserved attempt, replenish an
attempt or automatically issue another permit/retry. Expiry stops remaining
work with the existing outcome/latch semantics. A new explicitly prepared
permit is not authority to repeat dispatched recovery. All failed-history,
exact-state, payload/artifact, source/test review and completion requirements
remain; only the failure-specific verified completion event resolves its
latch. After recovery inspect, any recovery write permit binds the actual
post-inspect ledger tip. Definitions/instances still require their separately
verified composite predecessors and exact permits.

Backend changes only the scoped current-window gate and timing validation
needed for these permits; no anchor rewrite or historical-hash compatibility
mechanism. Independent focused tests/review must cover successful current
permits with the historical expired anchor, rejection of expired/not-yet-valid/
overlong permits or insufficient entry budget, unchanged static bindings and
ledger replay, original attempt timing, later predecessor timing, unrelated
mode/target exclusion, expiry during execution, and unchanged consumed-ID/
latch/retry refusals. No private inputs, ledger, source/tests or cloud state
are changed by this specification.

#### One-run pre-business-dispatch disposition (proposed)

Definitions run `b331aa37-ae85-4935-b048-e31dd4d85d8a` reserved at ledger
sequence 24 and terminated at 25 as `rollback-unconfirmed` / `unknown`.
Retain that outcome verbatim. Its protected failed evidence SHA-256 is
`39385689fa9f2a4acb467afb55fd801827c34268e4c46107d6a3ddded35125fa`.
`ontology/.local/demo-population-run/definitions-diagnosis.private.json`
records a transaction-initialization failure before application dispatch:
session controls and state probes only, no business intent/completion,
explicit BEGIN, locking read, business INSERT or COMMIT; no write bounds,
written rows or observations. The probes returned 1/1 then 0/1 without
capturing pre-query state. Their behavior cannot establish the exact cause
or successful rollback; no native server diagnostic was retained.

Independent definitions verify run `b8e6aadc-1df9-4618-baa9-7a5fe0160046`,
evidence SHA-256
`6e959da9bcf303422381b8c566c09d797693dcf43f2c97de0f9df950b9ce9904`,
durably captured the unchanged migrated **before-state**, not successful
definitions: 33 matching schemas, DemoExtension unchanged with one row,
other demo tables empty, original 29 unchanged/empty and fresh-session
pre-query count/state 0/0. Its `readback-mismatch` / `not-applied` result
remains unchanged because it expected the definitions after-state.

§19.5 already exempts closed pre-dispatch failures from latching, but does
not authorize overriding a recorded unknown terminal. This one-run amendment
allows an independently reviewed **no-business-dispatch disposition**, not
recovery SQL, rollback certification or a generic unknown-outcome unlock.
Before accepting it, validate the entire same-ledger chain, retained protected
files/hashes, exact original config/target bindings, completed migration
recovery event and independent full unchanged-state observations. Independently
reconcile the failed trace's complete captured SQL hashes to the source used
in that attempt and its control flow; establish that no application dispatch
was reachable before failure and that the client session was closed.
Absence of ledger intents or unchanged counts alone is insufficient.
Missing trace coverage, closure evidence, any possible business dispatch or
an unrelated pending/unknown write keeps the latch. A later source fix must
not be substituted for the source that actually executed.

After Planner contract review and independent diagnosis/evidence review,
the reviewed implementation may append/fsync exactly one
`pre-dispatch-disposition` record under the existing exclusive ledger lock,
without SQL or a new general-purpose CLI mode. Strict data fields:
`failed_run_id`, `failed_evidence_sha256`, `diagnosis_sha256`,
`reconciliation_run_id`, `reconciliation_evidence_sha256`,
`expected_previous_record_sha256`, `approval_reference`, `at_utc`,
`classification: Literal["no-business-dispatch"]`.
Bind the diagnosis's actual retained raw hash at preparation, not a future
hash or invented historical value. All run/evidence identities above are
fixed; require the actual current ledger tip, matching retained terminal
records and evidence, no prior disposition, and no intervening data write.
On missing evidence, drift or append/persistence failure remain blocked.
This event resolves **only** the named run's write block. Preserve sequence 25,
its unknown code/outcome, all consumed permit/run/import IDs, original
artifact provenance and every other latch. Do not mark the run rolled-back,
successful, refunded or resumable; replay validates the disposition rather
than rewriting terminal state. No ledger replacement, deletion or adoption.

Before any new data attempt, UnitTester must independently perform and retain
the narrowly reviewed **read-only native transaction begin/rollback probe**
using the corrected Driver 18 manual-mode path on this same approved target:
capture pre-query state without probe-induced ambiguity, establish required
entry 0/0 and owned active state/settings, issue no business DML/DDL, rollback,
verify actual closure 0/0 and close the connection. Preserve complete bounded
private trace and fixed pass/failure disposition. Unsupported or ambiguous
behavior stops; do not relax required state values or infer rollback from
table counts. This is the specific initialization check, not a new authority
or broad qualification program.

After independent source/test/CodeReviewer approval, passing native probe,
accepted disposition and fresh exact before-state checks, a newly prepared
ordinary definitions permit may authorize a **new attempt**, not replay of
dispatched business SQL. It uses new single-use IDs and the verified migration
predecessor, not the failed definitions verify as a successful predecessor.
Existing finite windows, atomic DML and independent after-stage verification
remain mandatory. Ongoing user demo authorization suffices; no extra general
approval or Witness service. Focused independent tests must reject any
business dispatch, missing/modified evidence, duplicate/wrong-run disposition,
wrong tip, unrelated latch and failed native-probe prerequisite.
This specification performs no classification append, probe or data attempt.

**HANDOFF — Planner:** independently review §19.7 and ADR 0012, including the
historical-anchor/current-permit window amendment. Backend then
owns the minimal correction/recovery implementation and new artifact pins;
UnitTester owns independent tests and CodeReviewer reviews source/tests.
Authorized operator and independent verifier own later exact-state execution
and evidence, not the contract author.

**HANDOFF — Planner:** independently review §19 and ADR 0012; this author has
reviewed only your plan. Then Backend/UnitTester/Code Reviewer implement and
independently validate DP2/DP5 before any separately approved operator action.

### 19.8 PROPOSED — isolated current-state read-only demo consumer

**2026-12-16; Architect-authored; independent Planner review required.**
Architect **APPROVED** the current Planner-authored read-only checkpoint in
`docs/plan.md`, with no blocking findings. That disposition is not review of
this amendment, implementation approval or a live-read permit. This section
and ADR 0012's read-consumer amendment resolve that plan's three blocking
contract decisions. Earlier population/recovery history is not rewritten.

#### Admission and non-authority boundary

Supplied accepted reconciliation is **current-state only**: 33 matching table
schemas, original 29 empty/inactive, and DemoExtension/DemoImportReceipt/
DemoCatalog/DemoRecord counts **1/2/1/6**. Draft `0.1.0`, snapshot `2026-12-01`,
quantity 2, four endpoints and five evidence inputs match. Definitions'
ordinary verification was accepted. Instances' historical proof is zero-byte,
terminal absent, cause unknown and historical session closure unproven.
**WRITE HOLD persists; Witness remains deferred.**

Admit a separately named, default-off library/CLI consuming only these four
demo tables, subject to all gates below. This is an explicit new demo-reader
exception to §§19.1/19.4 and ADR 0012's no-consumer wording, not reinterpretation
of population permission. It does **not** call or relax `validate_dynamic`,
`Ledger.completed_write`, `validate_state`, published-only constructors,
governed I2/I4/delegated readers or their refusal/schema checks. Normal instances
`verify` must still fail with the missing historical proof. Do not invent a
terminal, dispatch interval, release, approval, pin, sealed dataset or closure.
Source object names remain provenance text: never query Gold or resolve
catalog connection/owner/policy references.

The only success claim is **synthetic current-state demo consumption**, one
stored Supplier→Part←Program group. Not normal historical verification,
publication/authority, native Fabric IQ, source history/completeness, Gold
readiness, hosted-user admission or production qualification. No hosted, HTTP,
UI, listener, model, infrastructure, grant or cloud-setup changes. Accordingly
there are no REST paths/methods, HTTP status codes or CORS changes.

#### Minimal components and entry points

Proposed new files only:

| File | Responsibility |
|---|---|
| `ontology/demo_read.py` | Strict read-input/result validation, admission orchestration, pure row-to-dependency projection and protected read evidence |
| `ontology/adapters/demo_read_odbc.py` | Isolated fixed read registry and native ctypes ODBC acquisition/transaction/cleanup |
| `ontology/operator_demo_read.py` | Strict CLI and bounded process supervision; no alternate modes |

Use the isolated locked `sql-preflight` extra; no new dependencies or hosted
imports/wiring. Imports must not inspect files/environment, load drivers, start
processes or obtain identity. Reuse pure `demo_population` decoding,
canonicalization, artifact/hash/draft validation and `projection`; reviewed
artifact expectations may validate rows but **never supply returned rows**.
`load_bundle` may build expectations offline; `documents`, `expected_rows`,
`synthetic_scenario` and fixtures must not populate the acquisition/result.
Keep recovery-pinned files, manifests and registry bytes unchanged.

Library entry: `consume(*, enabled=False, config_path=None,
admission_path=None, cli_runner=None, session_factory=None) -> DemoReadOutcome`.
Injection seams are Python-test collaborators, never config/CLI transport
selectors. The production library and CLI use the same supervised acquisition
path; no unbounded in-process live escape hatch. A pure
`project_dependency(validated_sql_capture)` may be separately tested without
identity/files/network, but does not confer admission or produce read success.

Proposed CLI syntax, **not an execution instruction or implemented command**:

```text
ontology/operator_demo_read.py --allow-demo-read
  --config ABSOLUTE_FILE --admission ABSOLUTE_FILE
```

No supplier, manifest, mode, SQL, connection, grants, target, limits or output-path
switches. Missing opt-in returns `disabled` before imports with side effects or
file/credential/driver access. Reject duplicate/unknown/abbreviated switches,
partial arguments and nonabsolute paths without echo, before file access.
After that syntactic gate, read only the explicit protected inputs; invalid
content fails before identity/driver/network. No environment/default discovery.

#### Exact private input schemas

All envelopes are strict `extra="forbid"` with no coercion. `Hash` is lowercase
64-hex SHA-256, `UUID` canonical lowercase, `UTC` §19.5 canonical microsecond
UTC, `Id` 1–128 printable ASCII characters without control characters.
`Ref = {path: AbsoluteProtectedFile, sha256: Hash}` hashes exact raw file bytes.
Snapshot each file once with no symlink traversal, owner/mode/link/race/size
checks; hash snapshots, not a later reopen. Inputs and evidence live only under
ignored `ontology/.local/`. Files are owner-only 0600, directories 0700,
regular/single-link, same effective owner. No URLs, executable references,
secrets or raw connection strings.

```text
ReadConfig = {
  format: Literal["i2-demo-read-config-v1"],
  population_config: Ref,
  baseline: Ref,
  evidence_directory: AbsoluteProtectedDirectory
}
ReadBaseline = {
  format: Literal["i2-demo-current-state-baseline-v1"],
  population_config_sha256: Hash,
  target_evidence_sha256: Hash,
  reconciliation: Ref, reconciliation_review_reference: Id,
  historical_ledger: {path: AbsoluteProtectedFile, ledger_id: UUID,
                       genesis_sha256: Hash, size_bytes: StrictInt,
                       file_sha256: Hash},
  schema_sha256: Hash, projection_sha256: Hash, demo_rows_sha256: Hash,
  historical_write_evidence: Literal["instances-proof-missing-terminal-absent"],
  historical_session_closure: Literal["unproven"],
  write_hold: Literal[true]
}
ReadAdmission = {
  format: Literal["i2-demo-read-admission-v1"],
  purpose: Literal["current-state-demo-read-only"],
  admission_id: UUID, run_id: UUID,
  config_sha256: Hash, baseline_sha256: Hash,
  query_set_sha256: Hash, reader_source_sha256: Hash,
  expected_operator_oid: UUID,
  not_before_utc: UTC, expires_utc: UTC,
  max_attempts: Literal[1], approval_reference: Id
}
```

Config/admission ≤16 KiB each, baseline ≤32 KiB, reconciliation ≤2 MiB.
Population config and immutable target anchor retain the exact §19.5
implemented fields/protection, including profile, tenant/subscription/operator,
SQL principal, physical target mapping, collation and ledger genesis/path.
Parse/validate these static fields without invoking population `load_inputs`
or its current/historical write windows. The new admission supplies the only
current read window: positive and ≤30 minutes, with ≥180 seconds remaining
at reservation. The old schema-change window is historical context, not a
renewed permission or prerequisite for this new read. No historical input is
renewed/rewritten. Profile must match the protected target anchor exactly:
workspace `ontology`, display database `ontology_catalog`, generated physical
database/host already approved, schema `ontology_i2`. Allowlist is that single
anchored pair, not a host suffix or config self-assertion.

The target owner and independent reconciliation reviewer prepare/endorse the
baseline offline from the **already accepted durable reconciliation**, not
from this consumer's fresh output. No literal private identifiers/hashes are
asserted here. Before live approval, all Ref hashes, schema/projection/full-row
expectations and code/query fingerprints must be actual independently checked
values; missing/placeholder/self-learned expectations stop. A hashed report or
approval-reference string is a private human trust binding, not signed authority.
Hash-check the retained reconciliation but never use it as runtime row input.

`demo_rows_sha256` hashes canonical
`{DemoExtension:[...],DemoImportReceipt:[...],DemoCatalog:[...],DemoRecord:[...]}`
using all §19.2 columns, rows in declared PK order, binary as lowercase hex,
SQL UUIDs canonicalized lowercase, snapshot ISO date, other text exact.
It includes dynamic IDs, import times, operator references and receipt bytes.
`projection_sha256` uses §19.5's unchanged projection with original rows=[],
after original emptiness has been checked; `schema_sha256` hashes the
normalized schema array. Thus new reads compare dynamic values to **accepted
current observations**, not to nonexistent historical dispatch/closure proof.
Still check UUID uniqueness/receipt joins, canonical timestamp syntax and
extension≤definitions≤instances timestamp ordering. Do not claim that ordering
proves write-time windows or session closure.

#### Exclusion, attempts and read evidence — no historical custody mutation

Do not instantiate population `Ledger`, reserve a population permit, append
to its log or clear any latch. Open the anchored historical ledger **read-only**,
acquire nonblocking exclusive `flock` on that same inode, and retain the fd/lock
until worker death/cleanup and evidence finalization. Validate protection,
size (1..8 MiB), exact baseline whole-file hash, genesis/identity and canonical
sequence/previous-hash chain. Incomplete known instances history is admissible
only because its complete retained ledger bytes equal the accepted baseline;
malformed chain, missing ledger, changed tip or another writer/reader stops.
Do not require `completed_write` or manufacture an outcome for the unfinished
run. Recheck inode/path identity, size and whole-file hash before return.
Existing local exclusion is not a cross-host lease or SQL authorization:
separate approval must exclude other operators/processes on this target for
the read window. No copied/replacement ledger or lock file.

The sole local writes are **new separate read-attempt evidence**, never SQL or
existing population custody. `evidence_directory` is one pre-established
owner-controlled directory bound by config/admission; alternate directories
cannot replenish an admission. Parent creates `<admission_id>.attempt` with
O_EXCL/O_NOFOLLOW, mode 0600, containing format/run/admission/config/baseline
hashes and start UTC; fsync file and directory **before identity**. Existing
attempt (including incomplete/failure) consumes admission; never reset/refund/
resume/overwrite. Run ID must also be unique among bounded attempt headers.
Directory admission scan is capped at 1024 entries/1 MiB headers; exhaustion or
unknown entries fail closed, not rotation. Independent approvals must not
reissue either ID. This is private single-operator attempt custody, not Witness.

Create `<admission_id>.evidence.json` exclusively, bounded ≤2 MiB canonical
JSON; partial/zero-byte files remain failures, never reusable success.
Persist/fsync before result, then fsync directory. Attempt and evidence formats
are `i2-demo-read-attempt-v1` and `i2-demo-read-evidence-v1`. Evidence retains
input hashes/approval reference, exact private target/identity comparisons,
query IDs/hashes/dispatch bounds, complete pass-A schema and four-table rows,
pass-B per-query digests/counts, validation results, derived dependency,
rollback/closure/handle/worker outcomes, historical ledger before/after hashes,
and explicit current-state-only/hold/history limitations. Use §19.5's binary
hex/canonical rules. Repeated equal pass-B bytes may be represented by their
digest; on mismatch retain bounded offending observation instead of success.
No tokens, connection strings or unfiltered diagnostics/exceptions. Store the
final evidence hash externally in the result, not in its own document.
Required evidence failure means no dependency result, even if SQL matched.

#### Identity, exact read SQL and native transport

After reservation, reuse `operator_sql_preflight.OperatorConfig`, `_identity`
and bounded `run_azure_cli`, plus `operator_initialization.validate_token`.
Require already signed-in human AzureUSGovernment tenant/subscription and
approved oid, Government issuer/audience/lifetime consistency, and remaining
token lifetime for the invocation. No login, account switch, default credential,
SP/MI/OBO fallback, grant, certificate setup or retry. SQL authenticates the
token; local decoding is only consistency checking. Require exact SQL principal,
physical database, database collation and schema owner `dbo`, database VIEW
DEFINITION and SELECT on all 33 tables. Do not require CREATE/ALTER/INSERT/
CONTROL rights or infer hosted-user authorization. Insufficient complete
metadata/data visibility fails closed without provisioning.

The new immutable registry has only the following operations; inputs cannot
add SQL. Hash the canonical registry `{queries:{id:{sql,columns,max_rows}},
controls:{id:sql},sequence}` with SHA-256; separately hash the canonical map
of repository-relative new-reader and reused-helper paths to raw source hashes
as `reader_source_sha256`. Backend pins the complete explicit path map in the
reader; UnitTester independently checks it. No directory glob or runtime
learning from remote data. Admission binds both actual digests.

| Operation | Exact SQL/projection rule |
|---|---|
| Session setup | The nine `SESSION` statements in `adapters/demo_population_odbc.py`, with semicolon terminators; then `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;`. Only lock timeout 15000; no mutation SQL. |
| Identity | `SELECT CAST(DB_NAME() AS nvarchar(128)) AS database_name, CAST(USER_NAME() AS nvarchar(128)) AS principal_name, HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION') AS view_definition, CAST(DATABASEPROPERTYEX(DB_NAME(),'Collation') AS nvarchar(128)) AS database_collation, CAST(USER_NAME(s.principal_id) AS nvarchar(128)) AS schema_owner FROM sys.schemas AS s WHERE s.name=N'ontology_i2';` Exactly one row. |
| Permission, each of 33 fixed table names | `SELECT HAS_PERMS_BY_NAME(N'ontology_i2.<T>','OBJECT','SELECT') AS can_select;` Exactly one integer 1. `<T>` is build-time expansion of the original `TABLES` tuple plus the four §19.2 names, never interpolated config. |
| Schema | Unchanged `operator_initialization_queries.QUERIES` SQL/typed projections Q2,Q3,Q4,Q5,Q6,Q7,Q8,Q9,Q10,Q11a,Q11b,Q12a,Q12b only; max 512 each, overflow probe at 513. Reuse reviewed `_schema`/normalization semantics as pure helpers without constructing a population Odbc client or changing pinned bytes. Require exact 33-table after_inventory, no extra objects/triggers/permissions, Q12a explicit permission count zero, complete mapping/visibility. |
| Original emptiness | Unchanged Q13 SQL for each of the 29 original TABLES: one integer `has_rows=0`. Only EXISTS, never fetch governed operational rows or use them as evidence. |
| Four demo counts | `SELECT COUNT_BIG(*) AS row_count FROM ontology_i2.[<T>];` One strict integer per fixed demo table; require 1/2/1/6 respectively. |
| Four demo rowsets | `SELECT TOP (<N+1>) <projection> FROM ontology_i2.[<T>] ORDER BY <PK>;` N=1/2/1/6 respectively. Projection is **every** column in `demo_population_odbc.COLUMNS[T]` order; PK is `PRIMARY[T]`. Quote all column names, including `[checkpoint]`. Cast UUIDs to `nvarchar(36)`, snapshot via `CONVERT(nvarchar(10),[as_of_date],23)`, and every other text column to `nvarchar(declared_length)` with its original alias. Leave int/binary unchanged. No WHERE: extra/out-of-scope rows must fail, not disappear behind selectors. Exact requested catalog/source/snapshot is enforced on returned rows. |
| Read transaction | `BEGIN TRANSACTION;` and **only** `ROLLBACK TRANSACTION;` for completion; no COMMIT or write path. |
| State probe | `DECLARE @entry_count int = @@TRANCOUNT; DECLARE @entry_state smallint = XACT_STATE(); SELECT @entry_count AS transaction_count, @entry_state AS transaction_state, @@LOCK_TIMEOUT AS lock_timeout_ms, CAST(CASE WHEN (@@OPTIONS & 2)=2 THEN 1 ELSE 0 END AS int) AS implicit_transactions, transaction_isolation_level AS isolation_level FROM sys.dm_exec_sessions WHERE session_id=@@SPID;` Exactly one row; expected idle 0/0, active 1/1, postrollback 0/0, timeout 15000, implicit=0, isolation=4. |

**2026-12-16 state-probe correction; independent Planner review required:**
the exact batch above precaptures count/state before the DMV SELECT, following
the initializer/population typed-variable precedent without changing those
pinned helpers. Preserve column order and ODBC types exactly:
`transaction_count` INTEGER (4), `transaction_state` SMALLINT (5),
`lock_timeout_ms` INTEGER (4), `implicit_transactions` INTEGER (4),
`isolation_level` SMALLINT (5). Idle 0/1 remains a failure before BEGIN; no
state comparison, autocommit ON, isolation, BEGIN/ROLLBACK/cleanup, metadata,
extra-result or failure semantics change. The supplied direct-evaluation
observation is count=0/state=1; engine observation timing remains a hypothesis,
not a proven cause. The earlier 14 synthetic tests support comparator/native
decoding only, not live qualification of this correction. This amendment
authorizes no live retry, historical evidence rewrite or WRITE HOLD clearance.

All value/selector parameters are the empty tuple: finite literals and compiled
table/projection expansions eliminate need for generic parameter handling.
Never interpolate data/config, accept arbitrary queries/connections, follow
provenance objects, or import initializer DDL/control sequences wholesale.
The low-level dispatcher must reject any operation/SQL/hash/column/max-row
mismatch before native dispatch; only the state machine can choose operations.

Use `operator_initialization_odbc`'s installed-manager/Driver-18 verification,
NativeODBC ABI/width, connect, guarded checked-call, diagnostic, cancellation
and handle-lifecycle primitives in an isolated supervised worker. Do not use
pyodbc as a fallback or mutate the initializer's immutable QUERIES/CONTROLS.
Its `execute`/`get_cell` do **not** already support these custom rowsets or
varbinary(max): implement the small isolated read dispatcher/decoder in the new
adapter, retaining exact SQLDescribeCol name/type checks, one-row fetches and
SQLMoreResults=SQL_NO_DATA. Text projections above are SQL_WVARCHAR (-9);
row_count SQL_BIGINT (-5), integers SQL_INTEGER (4), state SQL_SMALLINT (5);
the five binary payload columns below require SQL_VARBINARY (-3).

**2026-12-16 binary-descriptor correction; independent Planner review required:**
this amends the proposed reader contract, not a claim of implemented or
observed platform behavior. At this checkpoint the adapter's registry and
`ReadSession._cell` still select SQL_LONGVARBINARY (-4); the narrowly approved
follow-up changes both expectations to SQL_VARBINARY (-3), leaving SQL text
and raw binary projections unchanged. Exactly these `BINARY_CAPS` entries
receive that descriptor and the existing byte caps:

| Table.column | SQLDescribeColW SQL type | SQLGetData C target | Buffer cap (bytes) |
|---|---|---|---|
| DemoCatalog.raw_bytes | SQL_VARBINARY (-3) | SQL_C_BINARY (-2) | 65536 |
| DemoCatalog.canonical_bytes | SQL_VARBINARY (-3) | SQL_C_BINARY (-2) | 65536 |
| DemoImportReceipt.manifest_bytes | SQL_VARBINARY (-3) | SQL_C_BINARY (-2) | 131072 |
| DemoRecord.record_bytes | SQL_VARBINARY (-3) | SQL_C_BINARY (-2) | 8192 |
| DemoRecord.key_bytes | SQL_VARBINARY (-3) | SQL_C_BINARY (-2) | 2048 |

The original and corrected demo DDL declare all five as `varbinary(max) NOT
NULL`, with the listed DATALENGTH bounds; the reader selects them without
conversion. Microsoft's [Data Type Usage](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-results/data-type-usage)
explicitly maps `varbinary(max)` to SQL_VARBINARY, and
[SQLDescribeCol](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-api/sqldescribecol)
documents the large-value SQL_VARBINARY descriptor. These are legacy SQL Server
Native Client references: they support this documented-mapping contract
correction, not an observed Driver 18/Fabric GCC High mapping. MAX storage and
client buffer caps do not themselves imply SQL_LONGVARBINARY.

The supplied corrected-state-probe live attempt passed BEGIN/active checks,
then failed `payload-invalid` in `rows:DemoImportReceipt`; ROLLBACK, idle
confirmation, close and worker exit 0 were reported. No failing column or
descriptor was retained. Descriptor mismatch is not a proven cause, and this
correction does not establish a successful payload read or authorize a live
retry, diagnostic capture, permit reuse or WRITE HOLD clearance. Actual
platform compatibility remains unqualified; any future authorized observation
that conflicts with this exact mapping requires contract resolution, not
automatic acceptance of another type.

Before fetching, require the existing exact column count, order, names and
SQLDescribeColW type equality. For these five columns reject SQL_LONGVARBINARY
(-4), SQL_BINARY (-2) and every SQL type other than -3 with `payload-invalid`;
SQL_C_BINARY (-2) is only the retrieval target, not an accepted SQL descriptor.
Do not introduce a dual-type/blanket allowlist, short cast or payload conversion.

For each binary cell use one SQLGetData(SQL_C_BINARY=-2) into the explicit
column-sized buffer above. Require SQL_SUCCESS (0), rejecting
SQL_SUCCESS_WITH_INFO, truncation/warnings and native failures under the
existing checked-call/diagnostic rules. Require a known indicator in
`0 <= indicator <= cap`; NULL (SQL_NULL_DATA), SQL_NO_TOTAL and other negative
or over-cap indicators fail the existing `bounds-exceeded` guard. All five
binary fields are required; NULL is never an empty payload. Preserve exactly
the indicated bytes, including embedded zero bytes, without terminator
interpretation, padding or truncation, then encode as lowercase hex. A zero
indicator is permitted by the bounded decoder but the existing downstream
nonempty/hash/JSON validation must reject an empty required payload. No second
GetData call, chunking or unbounded loop is admitted. Text uses existing
bounded UTF-16 checks and exact declared-length bounds; nullable kind selectors
alone may be NULL. No stringification/type coercion, trimming or collation
folding. UUID case normalization is only for SQL UUID casts; validate the
canonical encoding. Extra/missing columns, result sets or diagnostics stop.
Native scratch caps are not guarantees about driver-internal allocation.
Integer/row-type checks, hashes, row bounds, extra-result rejection and all
transaction, cleanup, two-pass, admission, custody and privacy gates are
unchanged. Independent literal native-descriptor/payload regressions and
Planner approval of this amendment are required before accepting the source
correction; registry-derived fixtures alone do not qualify the mapping.

#### Read transaction, drift detection and cleanup

One connection, native autocommit **ON throughout**, verified as in existing
NativeODBC.connect. Setup and idle probe precede explicit BEGIN. No manual-mode
toggle, SQLEndTran requirement or probe-induced manual transaction. BEGIN then
active probe establishes one explicit SERIALIZABLE **read** transaction.
No UPDLOCK, write locks requested, NOLOCK, snapshot-enablement assumption or
isolation fallback. Shared/range locks are ordinary transient read coordination.

Within that transaction acquire **pass A** in registry order: identity,
permissions, schema, original emptiness, four counts, four complete rowsets.
Validate exact schema plus strict §19.2/19.3 stored draft/catalog/record
bytes, JSON Schema/references, hashes, complete keys, kinds, source/snapshot,
receipt manifests and payload/catalog hashes. Verify extension's corrected/
recovery composite provenance and manifests against the accepted baseline
and pinned artifacts, not a fabricated fresh migration. Then capture **pass B**
in the same order and require exact typed observations equal A, including
engine inventory IDs and dynamic row values. Compare both against baseline
schema/projection/full-row digests. No standalone per-statement autocommit
reads may substitute for this transaction. Matching passes do not certify
historical write time or immutability after the read.

Issue ROLLBACK and confirm fresh idle probe 0/0 with implicit=0 on the same
autocommit-on connection, then free statement/disconnect/free handles and
observe worker termination before final evidence/result. No post-rollback
data query or second connection. Read duration is explicit in evidence; no
claim of a continuing/latest/atomic historical snapshot. Unsupported isolation,
blocking, drift, timeout, rollback/closure ambiguity or failed teardown produces
no result, not an isolation downgrade or partial answer.

On any exit after BEGIN may have dispatched, attempt only that fixed rollback
and idle probe if the connection is usable and budget permits; otherwise
cancel/close and record closure unconfirmed. Bound cancellation/cleanup to
5 seconds, then terminate the supervised worker process group and confirm its
death. A killed worker is not proof of server-side closure. Preserve the
failed attempt and existing hold; no repair, reconnection or retry. Parent owns
historical fd/lock so worker termination cannot unlock it prematurely.

Budgets: login 15s; statement and lock 15s (a reused stricter native 10s
statement timer is acceptable); transaction 60s from BEGIN; invocation 180s
including cleanup/evidence. Parent watchdog bounds native/CLI work; library
uses the same supervisor. Each metadata rowset ≤512 plus one overflow sentinel;
each demo rowset exact N plus one sentinel; scalar rowsets exactly one.
Aggregate decoded SQL capture ≤512 KiB per pass, final evidence ≤2 MiB;
count bytes before accumulation, never fetch-all then truncate. Existing
§19.3 JSON/individual artifact limits also apply. Check both monotonic budgets
and current admission window before identity, connect, each dispatch, rollback
and delivery; cleanup after expiry is permitted only to close the owned
transaction/handles, never to continue acquisition. No automatic retries.

#### Derived result, provenance and failures

Build the dependency from **validated SQL-returned documents**, not expected
fixture values: resolve supplies' source/target to supplier/part, requires'
source/target to program/the **same complete part key**, then verify all five
direct-dependency input roles resolve to those stored records. Match entity
keys/payloads, catalog endpoint/property mappings and evidence fields exactly.
Read quantity from stored requires, require strict integer 2 and equality with
evidence; derive IDs/BOM/sole-source/snapshot and dataset/calculation labels
from their matched stored payloads. Missing/extra/tampered input invalidates
the whole result. Do not compute schedule exposure or aggregate other groups.

Pydantic-style shapes (plain immutable Python records/strict validators are
sufficient; Pydantic is not a dependency requirement):

```text
Dependency = {
  supplier_id: Literal["DEMO-SUP-001"], part_number: Literal["DEMO-PART-001"],
  program_id: Literal["DEMO-PROG-001"], bom_id: Literal["DEMO-BOM-001"],
  bom_quantity: Literal[2], sole_source: Literal[true],
  as_of_date: Literal["2026-12-01"]
}
Provenance = {
  extension_id: Literal["i2-draft-demo-1"],
  catalog_id: Literal["quartermaster-supply-chain"],
  catalog_version: Literal["0.1.0"], catalog_status: Literal["draft"],
  source_id: Literal["quartermaster-gold"],
  catalog_raw_sha256: Hash, catalog_canonical_sha256: Hash,
  schema_sha256: Hash, validator_sha256: Hash,
  receipts: list[{checkpoint: "definitions"|"instances", import_id: UUID,
                  run_id: UUID, recorded_at_utc: UTC, manifest_sha256: Hash,
                  payload_sha256: Hash, catalog_sha256: Hash, row_count: StrictInt}],
  records: list[{record_id: Role, key_sha256: Hash, record_sha256: Hash}],
  endpoint_links: Literal[4], evidence_input_links: Literal[5],
  dataset_version: Literal["quartermaster-starter-v1"],
  calculation_version: Literal["direct-dependency-v1"],
  projection_sha256: Hash, demo_rows_sha256: Hash, baseline_sha256: Hash
}
DemoReadOutcome = {
  mode: Literal["i2-demo-current-state-read"],
  outcome: "disabled"|"rejected"|"read-failed"|"consumed-current-state-only",
  run_id: UUID|null, code: FixedReadCode|null,
  dependency: Dependency|null, provenance: Provenance|null,
  evidence_sha256: Hash|null,
  limitations: Literal[[
    "synthetic-current-state-only", "one-synthetic-group-only",
    "draft-not-publication-or-authority", "not-gold-readiness",
    "no-schedule-impact", "no-source-history",
    "instances-historical-proof-missing", "historical-session-closure-unproven",
    "write-hold-remains"
  ]]
}
```

Receipts are exactly two in definitions/instances order, records exactly six
in §19.3 Role order, no extras. Full extension row, operator references,
receipt manifest bytes and accepted reconciliation hash/review reference remain
in private evidence linked by `evidence_sha256`; never discard provenance
merely because it is not printed. Library outcomes are not HTTP responses or
records for insertion into a governed evidence store. Every non-success has
dependency/provenance=null; disabled/rejected-before-reservation has run_id=null.
No cached/stale/partial result.

CLI prints one bounded ≤4 KiB JSON object containing only mode/outcome/run_id/
code/evidence_sha256/limitations plus `counts` (the four fixed demo counts on
success, otherwise `{}`), `snapshot` and `quantity` (SQL-derived on success,
otherwise null). No raw rows, principal, endpoint/database, private path,
SQL, arbitrary question/text or exception output. The library's provenance is
private, not a license to log it. No generic driver/access logs or telemetry.

FixedReadCode is null only on complete success; otherwise one of `disabled`,
`request-invalid`, `config-invalid`, `artifact-mismatch`, `approval-denied`,
`baseline-invalid`, `custody-invalid`, `attempt-consumed`, `identity-denied`,
`target-mismatch`, `permission-denied`, `schema-mismatch`, `payload-invalid`,
`bounds-exceeded`, `drift-detected`, `transaction-unsupported`, `timeout`,
`cancelled`, `sql-failed`, `rollback-unconfirmed`, `cleanup-failed`,
`evidence-failed`. Preserve the primary failure and cleanup failure separately
in private evidence; never stringify native exceptions. CLI exit 0 only for
consumed-current-state-only with durable evidence and confirmed cleanup;
exit 1 for every other outcome. No `verified`, `published`, `unlocked`,
write-success, or hold-cleared outcome exists.

#### Independent gates and implementation handoff

Planner independently reviews this contract/ADR before Backend implementation.
UnitTester independently authors network-blocked acquisition-to-result tests;
CodeReviewer gates source/tests and unchanged old-reader/ordinary-verify
refusals. Include disabled/no-side-effect paths, admission/identity/visibility,
strict native columns/binary bounds, transaction traces, every broken key/link/
hash, mismatched A/B, changed baseline/ledger, worker cancellation/teardown,
evidence fsync/attempt reuse and SQL allowlisting. Prove missing SQL rows cannot
be supplied by fixtures/expected generators and altered rows change or
invalidate the derived dependency. Do not modify pinned population sources to
make tests pass. Docs review follows actual source/test results.

**Live smoke is not authorized here.** After independent source/test/docs
approval, the target owner must separately approve actual config/baseline/
admission/code/query hashes, exact physical target/operator/principal, full
query scope, read window/exclusion and evidence destination; an authorized
operator executes once and an independent reviewer checks the SQL-derived
read evidence. Missing prerequisites/rights/approval stop without setup or
cloud calls. Record “live SQL read not run” until actually observed. Even a
successful smoke leaves WRITE HOLD and normal instances verification failure
unchanged. No IaC, SQL/cloud call, code/test execution or live observation was
performed to author this amendment.

**HANDOFF — Planner:** independently review §19.8 and ADR 0012's read-consumer
amendment; the author has reviewed only your plan. On approval, Backend owns
the three isolated files, UnitTester owns independent tests and CodeReviewer
owns source/test acceptance. Later operator live-read approval remains separate.

### 19.9 PROPOSED — fresh synthetic publication; held history stays held

**2026-12-17; Architect-authored; Planner independent review pending.**
**Plan review: APPROVED**, limited to the new top “bounded synthetic Fabric
publication” checkpoint in `docs/plan.md`, supplied base `33c2f30`. No blocking
plan findings. This is not approval of this authored contract/ADR, implemented
behavior, execution, or historical clearance. User authorization covers build
and bounded deployment after the stated independent gates; it need not be
requested again for each internal gate.

#### Boundary, inspected formats and compatibility decision

This is a **new current-contents publication decision**, not continuation of
the failed import. HOLD, missing instances proof/terminal, unproven historical
session closure, old ledger/evidence bytes, original 29 empty/inactive tables
and original demo **1/2/1/6**, including `DemoCatalog.status='draft'`, remain.
Only the three new tables and three protective triggers below may be created.
Only those new tables may receive INSERTs. No reimport, six-record copy,
original UPDATE/DELETE, source resolution, assignment, hosted activation,
native Fabric IQ, Witness, broad I2, identity/grant/consent setup or new target.
“Published” here always means **bounded synthetic publication with unresolved
history**, never certification of that history or production authority.

Static inspection basis: implemented `publication.py`, `sql_contract.py`,
`sql_repository.py`, population/schema/custody/recovery/DML and native operator
modules, catalog schema/validator, local API and component READMEs. The local
SQLite lifecycle uses mock actors; it supplies neither identity nor SQL storage.
`sql_contract.require_operation` explicitly refuses publication; its
`Selection.import_release` is a **mock baseline import**, not an approval
mechanism. Its original Release/record/assignment formats require governed
state absent here. **Use a separate extension**, not that repository/import
format or any widening of its allowlist/fences.

Protected inputs inspected include original config/target/baseline/provenance
and corrected read approval/execution envelopes. The retained execution record
identifies accepted read evidence
`1316697b-3dc6-48bb-a116-76c869badf10.evidence.json` with raw SHA-256
`4129f52b39af4ba88e59391b3bbe1dc959c489c325b31c61e24ab0253abf107e`;
accepted reader provenance pins commit
`305e70102633c8b045f2bb93a9cedc1d597a9557`. These are **read provenance**, not
new write authority. The large single-line retained observations are not
reprinted or treated as fixtures. Runtime must decode/hash their actual bytes
and independently check the bounded structures before any expected-value pin
is used. No new six-record digest literals are asserted by this amendment.

Actual retained formats, not a proposed replacement:

* `i2-draft-demo-evidence-v1`: `observations[0]` has `identity`, `metadata`,
  `observed_at_utc`, `schema`, `tables`; binary cells are lowercase hex.
  The accepted reconciliation honestly has `outcome=not-applied`,
  `code=readback-mismatch`, `acknowledged_ddl=0`, not successful ordinary verify.
* `i2-demo-read-evidence-v1`: two complete `passes` keyed by query ID;
  SQL documents are under `passes[n]["rows:DemoCatalog"]` and
  `passes[n]["rows:DemoRecord"]`, not the derived `dependency` or a new
  “snapshot” field. `provenance.records` contains only
  `record_id,key_sha256,record_sha256`; receipt provenance is not full receipt
  storage. Validate the full retained rows/manifests, not these summaries alone.
* The baseline is the unchanged `i2-demo-current-state-baseline-v1` of §19.8.
  Reconciliation `metadata.Q12b` is an ordered inventory of
  `{object_id,parent_id,internal_type}`; parent zero is possible. The accepted
  correction checks exact retained inventory, rather than assuming every
  internal parent belongs to the target schema. Compare original inventory
  exactly; do not silently accept arbitrary internal objects.
* Actual `DemoRecord` columns/order and its canonical document/typed-key
  triples remain §§19.2–19.3 and `demo_population_odbc.COLUMNS/PRIMARY`.
  Receipt PK ordering is SQL uniqueidentifier ordering, not lexical UUID order.
  The publication's **semantic six-record order** below is deliberately separate.

PR #99/#100 are supplied OPEN/unmerged. Neither their source nor modules are
dependencies, imports, merges or prerequisites. In particular do not import
`demo_read`/`demo_read_odbc` and thereby require #99's corrected reader.
Independently implement this extension's finite acquisition/validation boundary
from the inspected contracts, including exact retained Q12b comparison. Do not
import #100's assessment evaluator; its supplied
`current-state-corroborated-hold-unresolved` is corroboration only. Retained
305e701 source is inert provenance, never executed/imported from private paths.

#### Components and closed operator API

Backend authors only these new source/artifact paths:

| Path | Responsibility |
|---|---|
| `ontology/demo_publication.py` | Pure strict envelopes, candidate/release construction and current-content validation; default-off orchestration |
| `ontology/demo_publication_custody.py` | Explicit protected inputs, held-ledger read-only exclusion, non-replenishing phase reservations and durable evidence |
| `ontology/adapters/demo_publication_odbc.py` | Closed native Driver 18 registry, bounded acquisition/typed value binding, owned transactions and cleanup |
| `ontology/operator_demo_publication.py` | Explicit CLI, parent-owned custody and supervised worker; no alternative live library path |
| `ontology/migrations/0004_i2_demo_publication.sql` | Exactly the seven ordered submissions below |
| `ontology/migrations/0004_i2_demo_publication.manifest.json` | Exact raw SQL/slice hashes, inventory, trigger definitions, fixed DML/query/control registry and explicit transitive source-path/hash map |

No changes to recovery-pinned helpers, manifests, registry, old readers,
launcher, Docker/upload allowlists, UI/API or hosted code. Pure canonical/
catalog validation, Government profile/CLI identity and low-level native ABI/
driver/handle primitives at the supplied base may be reused explicitly.
Do not instantiate population `Ledger`, call `validate_dynamic`,
`completed_write`, ordinary `verify`, population adapters' import entry points
or mock published-document constructors. No new dependency/SDK/model.

Library (immutable plain Python DTOs suffice; no Pydantic dependency):
`run(*, enabled=False, mode=None, config_path=None, permit_path=None,
cli_runner=None, session_factory=None) -> PublicationOutcome`.
Test collaborators are Python-only injection seams; production always uses the
same parent/worker supervision. CLI:

```text
ontology/operator_demo_publication.py --allow-demo-publication
  --mode validate-artifacts|install|inspect-install|validate-current|publish|inspect-release
  --config ABSOLUTE_FILE --permit ABSOLUTE_FILE
```

No SQL/target/identity/source/role/body/limit/output switches. No implicit env,
files, current catalog, “latest”, credential discovery or fallback. Disabled
returns before file/credential/driver access; imports do no I/O. Strict argument
parsing rejects unknown/duplicate/abbreviated/partial switches without echo.
`validate-artifacts` is entirely offline, including its permit/input checks;
it never reserves a live attempt. All other modes require fresh phase permits.

**REST disposition: none.** No new paths, methods, HTTP schemas/status codes,
listener, CORS or browser authentication. Existing loopback mock and hosted OBO
contracts remain unchanged. An operator token never becomes application auth.

#### Exact inputs and bounded approval trust

Use §19.8 `Hash`, `UUID`, `UTC` (six fractional UTC digits), `Ref`,
protected 0600 files/0700 directories, no-symlink/single-link/same-owner/race
checks; all private inputs/evidence stay ignored. JSON is strict
`extra=forbid`, duplicate keys/floats/coercion rejected. `Id` here is 1–128
printable ASCII; `PersonRef` additionally matches catalog `$defs.id`.
`Mode` is the closed CLI enum. All fields below are required; null only where
shown. A `Ref` always hashes exact raw file bytes, never a path string.

```text
PublicationConfig = {
  format: "i2-demo-publication-config-v1",
  population_config: Ref, baseline: Ref, accepted_read: Ref,
  reader_provenance: Ref, policy: Ref,
  custody_directory: AbsoluteProtectedDirectory
}
PublicationPolicy = {
  format: "i2-demo-publication-policy-v1", workflow_id: UUID,
  population_config_sha256: Hash, target_evidence_sha256: Hash,
  baseline_sha256: Hash, accepted_read_sha256: Hash,
  historical_ledger_sha256: Hash,
  custody_directory: AbsoluteProtectedDirectory,
  custody_device: StrictInt[0..2^63-1], custody_inode: StrictInt[1..2^63-1],
  operator_oid: UUID, owner_person_ref: PersonRef,
  approval_basis: Ref,
  scope: "new-synthetic-current-contents-publication-only",
  historical_write_hold: true, historical_session_closure: "unproven",
  ordinary_population_admission: "blocked",
  technical_review_required: true,
  human_owner_acceptance_required: true
}
PublicationPermit = {
  format: "i2-demo-publication-permit-v1",
  mode: Mode, workflow_id: UUID, permit_id: UUID, run_id: UUID,
  config_sha256: Hash, policy_sha256: Hash, manifest_sha256: Hash,
  source_set_sha256: Hash, query_set_sha256: Hash,
  expected_operator_oid: UUID,
  expected_event_count: StrictInt[0..3],
  expected_event_tip_sha256: Hash|null,
  predecessor_evidence: Ref|null,
  original_publish_permit: Ref|null,
  install_recovery: Ref|null,
  inspection_completion: Ref|null,
  owner_approval: Ref|null, technical_review: Ref|null,
  not_before_utc: UTC, expires_utc: UTC, max_attempts: 1,
  approval_reference: Id
}
TechnicalReview = {
  format: "i2-demo-publication-technical-review-v1",
  reviewer_kind: "human"|"agent", reviewer_ref: Id,
  author_refs: list[Id,1..8], independent_of_authors: true,
  candidate_sha256: Hash, validation_event_sha256: Hash,
  validation_evidence: Ref, policy_sha256: Hash,
  source_set_sha256: Hash, query_set_sha256: Hash,
  decision: "approve-current-contents", findings: [],
  reviewed_at_utc: UTC
}
OwnerApproval = {
  format: "i2-demo-publication-owner-approval-v1",
  workflow_id: UUID, operator_oid: UUID, owner_person_ref: PersonRef,
  policy_sha256: Hash, target_evidence_sha256: Hash,
  candidate_sha256: Hash, validation_event_sha256: Hash,
  validation_evidence: Ref, technical_review: Ref,
  validation_completion: ValidationCompletion,
  release_id: UUID, review_event_id: UUID, publication_event_id: UUID,
  decision: "publish-current-synthetic-contents",
  accepts_unresolved_import_history: true,
  accepts_unproven_historical_session_closure: true,
  preserves_population_hold: true, permits_hosted_activation: false,
  reviewed_at_utc: UTC, not_before_utc: UTC, expires_utc: UTC,
  approval_basis: Ref
}
ValidationCompletion = {
  format: "i2-demo-publication-validation-completion-v1",
  workflow_id: UUID, validation_permit_id: UUID, validation_run_id: UUID,
  validation_attempt_sha256: Hash, validation_permit_sha256: Hash,
  validation_evidence_sha256: Hash,
  attested_by: PersonRef, operator_oid: UUID,
  transport: "cli"|"library", cli_exit_code: Literal[0]|null,
  received_at_utc: UTC,
  successful_result: PublicationOutcome,
  successful_result_sha256: Hash
}
```

**Post-return validation-completion amendment — 2026-12-17; Planner
independent review pending.** The required `validation_completion` above is
part of the existing protected OwnerApproval, not a new file, marker, policy,
SQL object or authority service. It closes the validation-to-publication
admission gap: **successful durable validation evidence alone is
nonauthorizing**, even when its outcome is `validated-current` and code null.
That evidence may have been persisted before a later expiry, cancellation,
deadline or cleanup failure. Never rewrite it to conceal that ordering.

The original supervising human operator/owner creates this attestation
**outside and after** the validate-current invocation, only after actually
receiving its successful post-final-gate result. For CLI transport the
supervisor must receive the complete result and process exit 0; for library
transport it must observe normal return of the exact result, with
cli_exit_code=null. CLI exit code must be 0, not null. A successful worker
message, SQL commit, persisted evidence, file presence or prospective approval
is not receipt of invocation completion. Exception/cancellation, failure/
unknown return, nonzero/missing CLI exit, missing result or process death
before observed successful completion prohibits issuing the attestation.
TechnicalReview may review bytes but does not attest human receipt; an agent
claim or a marker written inside the invocation cannot substitute.

`successful_result` is exactly the public PublicationOutcome object actually
received (`PublicationOutcome.to_dict()` for the library; decoded sole JSON
result for CLI), with no private catalog bytes or additional keys. Require
mode=`i2-demo-publication`, phase=`validate-current`,
outcome=`validated-current`, code=null, the consumed validation run ID,
matching nonnull evidence/candidate hashes, release_id=null,
catalog_bytes_sha256=null, historical_write_hold=true and the exact caveats.
`successful_result_sha256` is SHA-256 of canonical(successful_result), not
stdout whitespace/newline bytes and not a reconstructed desired success.
The embedded result is ≤4 KiB canonical; the unchanged whole OwnerApproval
limit remains 16 KiB. No new Ref or secret/completion token is introduced.

Before **publish reservation or any credentials/SQL**, under original
held-ledger exclusion and the same policy-bound custody directory, validate
the completion against the actual consumed
`<workflow_id>.validate-current.attempt` and retained validation evidence.
Require its workflow/permit/run IDs, attempt raw SHA-256 and permit raw
SHA-256 equal that canonical attempt header/file and evidence; require
validation_evidence_sha256 equal both actual evidence bytes and the existing
OwnerApproval/TechnicalReview validation_evidence Ref hash. Require the embedded
result's candidate hash equal the actual validated candidate and both review/
owner decisions, and its evidence hash equal those same evidence bytes.
Attested person/OID must equal the policy's original human owner/operator;
received_at_utc must be canonical, no earlier than evidence.completed_at_utc
and no later than OwnerApproval.reviewed_at_utc. Apply existing protected
snapshot/hash/path-identity and pre-dispatch rechecks; no field is learned from
SQL or auto-filled from a successful-looking evidence row. Missing, partial,
ill-formed or mismatched completion is `publication-latched`, with no publish
reservation/credential access. Other existing failures/bounds remain.

This is the existing **human-owner handoff trust**, not cryptographic proof
that a return reached a person. The owner must convey and endorse the actual
received result when issuing the existing publish approval/permit; runtime
checks those explicit bindings but cannot independently prove human observation
against an owner rewriting all protected inputs. No attestation may be issued
retrospectively from evidence or an uncertain finalization marker. If actual
successful completion was not observed, publication remains latched even if
later read-only inspection observes committed validation. Such inspection
does not manufacture completion, clear HOLD or authorize replay.

Implement a finite boundary: persist immutable evidence and finish fallible
cleanup/result construction, then actually check the current invocation
window/deadline/cancellation before returning success. If those checks fail,
return failed/unknown as already specified and issue no completion attestation.
Do **not** solve this by repeatedly writing success/failure markers followed
by another time check. An in-invocation durable success marker cannot prove
its own successful return; none is added or accepted for admission here.
The outside supervisor's observed result is the separate handoff. This changes
neither evidence bytes/schema nor phase attempts, SQL transactions, limits or
ordinary population HOLD; it only adds the required nested owner assertion.
Original publish permits still hash their exact OwnerApproval, so the existing
consumed-publish-permit inspection binding includes this assertion unchanged.

Independent acceptance must cover validation commit plus success evidence
persisted before late expiry/cleanup failure, cancellation/process death before
observed completion, absent/partial/mismatched completion and nonzero CLI exit:
all block publish before reservation/credentials. Also cover actual successful
post-final-gate result plus matching separately issued owner attestation, and
prove no invocation auto-creates the attestation or rewrites evidence. No
tests/source/live operations are claimed by this amendment.

Policy preparation is an **explicit offline human-owner handoff**, not a
first-run initializer. Owner pins one workflow, original target/operator,
original held ledger, one pre-established directory/inode, accepted baseline/
read/provenance, reviewed deployment artifacts and the actual new user approval
record in `approval_basis`. Config/policy snapshots are independently checked
before execution. Runtime cannot learn expected hashes from live SQL, generate
policy/approval, rotate custody, renew permits or accept arbitrary role strings.
All Ref files must be present and checked before credentials; accepted-read
and reconciliation bytes supply expectations only, never fresh result rows.

**New approval policy (not inherited mock editor/reviewer roles):** original
human Government operator is the sole SQL executor, publisher and human owner
acceptor, exactly the operator in protected original config/target. This person
may have initiated the old import; publication does not imply a non-importing
human reviewed its history. Independent technical review must be by a different
author/reviewer identity from all implementation/candidate-review authors,
recorded and checked by the owner at handoff. It may be an explicitly labelled
agent review. It does **not** substitute for the original human's affirmative
acceptance of current contents and historical risk. The owner verifies report
origin/independence and endorses its exact hash through OwnerApproval.
Do not manufacture a second human OID, signed authority, SQL reviewer role or
Entra registration. `reviewer_kind=agent`, a PASS label or a reference string
alone never authorizes publish.

Trust is the existing human-owner protected-file/handoff boundary, with actual
human approval conveyed to the executor and matched by the already signed-in
human CLI/SQL session. File permissions/hashes cannot prove human authorship
against that same OS owner or an agent able to rewrite all owner files. The
executor must have the owner's independently conveyed exact approval hash;
absent that custody handoff it stops, even if a file says approved. No
cryptographic approval service or two-human separation claim is made. Neither
the human identity nor this policy grants application users any rights.

Permit matrix: install/inspect-install/validate-current expect 0 events and
null tip; publish expects exactly event 1 and its hash; inspect-release expects
3 and event 3 hash on the ordinary confirmed path. `owner_approval`/
`technical_review` are nonnull only for
publish/inspect-release. `predecessor_evidence` is null for install and offline
validation; otherwise respectively install, inspect-install, validate-current,
publish evidence, all exact durable successful predecessor bytes. No cyclic
future evidence hash. Inspect-release may inspect an uncertain publish using
its retained failed/unknown evidence; its expected tip may then be null. If
process death left no evidence, predecessor_evidence may be null for this
read-only mode alone, provided the exact consumed publish attempt, original
publish permit/owner approval/technical review and validation evidence are
retained and independently bound by the inspection handoff. Never synthesize
the missing evidence. Inspect all three possible states (event 1 only, complete
release/events, inconsistent); only a complete internally checked release can
produce verified inspection. An absent/inconsistent release fails inspection,
never supplies replay authority. Inspection cannot change the prior unknown
invocation's outcome. Policy and historical anchors never change.

**Explicit consumed-permit binding amendment — 2026-12-17; Planner review
pending.** `original_publish_permit` is a required nullable field in the closed
PublicationPermit schema. It must be nonnull **only** for inspect-release when
publish evidence is absent or does not establish complete successful
`committed-unverified` completion with null code and confirmed idle/closure/
worker death. It is required on that exceptional path, and must be null in
every other mode and on ordinary successful-predecessor inspection. Missing
is not implicit null; do not rewrite any consumed permit or synthesize fields.
A present but malformed/partial evidence file is not silently treated as
absent; existing evidence-validation refusals remain.

The Ref names the **original consumed publish permit**, not new execution
authority. Snapshot its protected raw bytes once, at most 16 KiB, before
credentials and inspection reservation; hash them against the explicit Ref,
retain that snapshot and include its path/raw hash in inspection evidence's
existing `input_hashes`. Apply existing no-symlink/owner/mode/link/race checks
and snapshot/path-identity rechecks before dispatch and disclosure. No directory
search, environment discovery, approval_basis extension or new storage object.
On the ordinary path the existing successful publish evidence's `input_hashes`
must identify exactly one original-permit path by its consumed attempt's
`permit_sha256`; read/check that explicit binding, never discover another file.
If exceptional publish evidence exists, its original-permit binding must agree
with the supplied Ref; conflicting or duplicate bindings fail closed.

Before reserving inspection, under the **original held-ledger exclusion and
same policy-bound custody directory/inode**, require the already consumed
`<workflow_id>.publish.attempt`. Check the original permit's raw SHA-256 equals
both Ref.sha256 and that header's `permit_sha256`; its workflow/permit/run IDs,
mode=publish, config/policy hashes and original reservation start must match
the canonical attempt header. Inspection's permit/run IDs must remain fresh
and distinct. Strictly validate the original closed permit: max_attempts=1,
original_publish_permit=null, expected_event_count=1 and expected tip equal
the retained validation event hash; manifest/source/query/config/policy hashes,
workflow and expected operator must equal the inspection's reviewed bindings.
Original predecessor_evidence must be the exact retained validate-current
evidence Ref bound by OwnerApproval and TechnicalReview. Original owner/
technical-review Refs must exactly equal inspection's Refs, including raw
hashes; their candidate/validation-event/evidence/policy/source/query bindings,
owner identity, target and release/event IDs must match the validated retained
candidate/event and the unchanged original-human approval. Do not accept a
replacement approval, refreshed candidate or supplied attempt as custody.

Validate the original permit/owner window syntax, positive duration≤30 minutes
and original reservation start within their intersection with >180 seconds
remaining then. These are **historical reservation checks**, not proof of
dispatch/commit timing or session closure. They need not be current at
inspection. Only the fresh inspection permit supplies current inspection
authority/window; do not renew or execute the expired/consumed publish permit.
All existing original-ledger hash/HOLD, predecessor custody, single inspection
attempt, fresh SQL identity, two-pass inspection and uncertain-outcome rules
still apply. Never reserve publish again, write/replay, clear HOLD or convert
the original unknown invocation into success.

Safe refusals use existing codes: missing/ill-formed Ref or wrong nullability/
permit shape/window is `approval-denied`; raw Ref hash mismatch is
`artifact-mismatch`; missing/changed protected file, consumed-header/hash/ID
or custody mismatch is `custody-invalid`; owner/review/candidate/validation
binding mismatch is `review-invalid`; size overflow is `bounds-exceeded`.
No submitted paths/values escape. This specified exceptional path is not
`artifact-format-unsupported` once implemented. Independently test absent and
failed evidence, matching consumed permit, every binding/window/race mismatch,
wrong-mode/ordinary-path nonnull field and zero publish re-execution. No new
limits, retry mechanism, dependencies (including #99/#100) or ADR decision.

#### Candidate, snapshots, release bytes and event envelopes

Use existing `demo_population.canonical` semantics, including bounded tuples
converted to JSON arrays, sorted keys/ASCII escaping/compact encoding, preserved
arrays and no Unicode normalization. Raw blob SHA-256 is over exact octets.
New envelope hash is SHA-256 of those canonical bytes **including** its fixed
`format`; no self-hash field. This distinguishes the new domains from I1/I2.

`HistoryCaveat` is exactly this ordered list, persisted in candidate, all events
and release manifest (not injected into the catalog schema):

```text
["synthetic-current-contents-publication-only","one-synthetic-group-only",
 "instances-historical-proof-missing","historical-terminal-absent",
 "historical-session-closure-unproven","historical-import-not-certified",
 "population-write-hold-remains","no-hosted-activation","no-source-history",
 "not-gold-readiness","no-schedule-impact"]
```

Every hash below is recomputed from **fresh SQL-returned bytes**, then compared
to the accepted retained baseline, not trusted from a row's advertised digest.
Six semantic identities in this exact order:
`supplier,part,program,supplies,requires,direct-dependency`. Full storage
identity is `(catalog_id,catalog_version,record_id)` with source
`quartermaster-gold`, date `2026-12-01`, actual instances import UUID; retain
all of them. `row_sha256` hashes the complete stored row object using every
existing COLUMNS field, binary as lowercase hex. This binds selectors, IDs and
bytes in addition to key/document digests. No six operational documents are
stored in the new SQL tables.

```text
RecordSnapshot = {
  format: "i2-demo-publication-record-snapshot-v1",
  catalog_id: "quartermaster-supply-chain", catalog_version: "0.1.0",
  source_id: "quartermaster-gold", as_of_date: "2026-12-01",
  instances_import_id: UUID,
  records: list[{record_id: Role, key_sha256: Hash,
                 record_sha256: Hash, row_sha256: Hash}, exactly 6 in order]
}
Candidate = {
  format: "i2-demo-publication-candidate-v1", workflow_id: UUID,
  catalog_id: "quartermaster-supply-chain", catalog_version: "0.1.0",
  original_status: "draft", original_raw_sha256: Hash,
  original_canonical_sha256: Hash, schema_sha256: Hash, validator_sha256: Hash,
  record_snapshot: RecordSnapshot, record_snapshot_sha256: Hash,
  demo_rows_sha256: Hash, baseline_sha256: Hash, accepted_read_sha256: Hash,
  historical_ledger_sha256: Hash, target_evidence_sha256: Hash,
  policy_sha256: Hash, source_set_sha256: Hash, query_set_sha256: Hash,
  caveats: HistoryCaveat
}
ReleaseManifest = {
  format: "i2-demo-publication-release-v1", workflow_id: UUID, release_id: UUID,
  state: "published-synthetic-current-contents",
  candidate: Candidate, candidate_sha256: Hash,
  catalog_bytes_sha256: Hash, catalog_encoding: "canonical-ascii-json-v1",
  owner_person_ref: PersonRef, owner_approval_sha256: Hash,
  technical_review_sha256: Hash,
  reviewed_at_utc: UTC, published_at_utc: UTC,
  validation_event_id: UUID, review_event_id: UUID, publication_event_id: UUID,
  caveats: HistoryCaveat
}
PublicationEvent = {
  format: "i2-demo-publication-event-v1", workflow_id: UUID,
  event_id: UUID, sequence: StrictInt[1..3],
  kind: "validated"|"review-accepted"|"published",
  run_id: UUID, occurred_at_utc: UTC, previous_event_sha256: Hash|null,
  candidate_sha256: Hash, actor_oid: UUID, owner_person_ref: PersonRef,
  policy_sha256: Hash, target_evidence_sha256: Hash,
  details: ValidationDetails|DecisionDetails, caveats: HistoryCaveat
}
ValidationDetails = {
  candidate: Candidate, acquisition_sha256: Hash,
  original_raw_length: StrictInt[1..65536],
  record_snapshot_sha256: Hash
}
DecisionDetails = {
  validation_event_sha256: Hash, validation_evidence_sha256: Hash,
  owner_approval_sha256: Hash, technical_review_sha256: Hash,
  release_id: UUID, release_manifest_sha256: Hash, catalog_bytes_sha256: Hash
}
```

Event sequences/kinds are fixed 1/validated, 2/review-accepted, 3/published.
1 uses ValidationDetails and null predecessor; 2/3 use DecisionDetails and
exact prior event hash. Event actors always identify the actual SQL executor;
event 2 records **acceptance of external review**, not reviewer SQL login or
agent-as-human authentication. `acquisition_sha256` hashes canonical
`{format:"i2-demo-publication-acquisition-v1",passes:[A,B]}` of the pre-DML
capture. Final evidence is external, avoiding evidence/event self-hash cycles.
Event IDs and release ID are fixed in the reviewed publish permit's referenced
OwnerApproval before dispatch; all three IDs must be distinct and different
from the validation event ID. No runtime-selected replacement IDs. Validation
event ID is its validate-current `run_id`; publish run ID is shared by 2/3.

Construct published catalog from the freshly decoded original raw document.
Change **only** `governance.status="published"`, `reviewed_by=owner_person_ref`,
`reviewed_at=OwnerApproval.reviewed_at_utc`, `published_at=published_at_utc`.
The latter is captured once by the supervised operator UTC clock before DML,
inside the current window; it is not the 2026-12-01 business snapshot. Revalidate
with unchanged catalog JSON Schema/reference validator, canonicalize once,
persist those exact bytes and hash. Reverse just those four fields and require
canonical equality with original canonical document; all mappings/owners/
policies/change_summary/definitions remain. Original raw bytes/hash remain
bound independently, not reconstructed from canonical JSON.

Release identity is `(catalog_id,catalog_version,release_id,manifest_sha256,
catalog_bytes_sha256)`. This **separate immutable publication artifact** is
not I2 Release or a usable assignment pin. Held catalog stays DRAFT forever in
this scope. No save/review-again/retire/replace path; even identical republish
is a conflict. Any future contents/version policy needs a new reviewed scope;
same-version changed bytes are always refused.

#### Exact additive SQL storage and append-only enforcement

New extension ID `i2-demo-publication-1`; 36 tables after install. The following
is normative DDL specification, **not an execution instruction**. All text
columns explicitly use `Latin1_General_100_BIN2`; `H` below means
`char(64) COLLATE Latin1_General_100_BIN2 NOT NULL`, `U` means
`uniqueidentifier NOT NULL`, `T` means
`varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL`.
Backend expands these aliases in the fixed artifact; no runtime DDL generation.
For every H, a named `CK_<table>_<column>_Hash` requires
`DATALENGTH(column)=64 AND column NOT LIKE '%[^0-9a-f]%'`.
All FKs are NO ACTION; no defaults, identity, computed columns, cascades or
secondary indexes beyond PK/UQ backing indexes.

| Table | Exact ordered columns and constraints |
|---|---|
| `ontology_i2.DemoPublicationExtension` | `singleton tinyint NOT NULL`; `extension_id varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL`; `workflow_id U`; `install_run_id U`; `installed_at_utc T`; `migration_sha256 H`; `manifest_sha256 H`; `policy_sha256 H`; `target_evidence_sha256 H`; `historical_ledger_sha256 H`; `baseline_sha256 H`. `PK_DemoPublicationExtension(singleton)`; `UQ_DemoPublicationExtension_Workflow(workflow_id)`; `UQ_DemoPublicationExtension_Run(install_run_id)`; `CK_DemoPublicationExtension_Id(singleton=1 AND extension_id='i2-demo-publication-1')`. |
| `ontology_i2.DemoPublicationEvent` | `event_sequence tinyint NOT NULL`; `event_id U`; `singleton tinyint NOT NULL`; `run_id U`; `event_kind varchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL`; `candidate_sha256 H`; `previous_event_sha256 char(64) COLLATE Latin1_General_100_BIN2 NULL`; `event_bytes varbinary(max) NOT NULL`; `event_sha256 H`. `PK_DemoPublicationEvent(event_sequence)`; `UQ_DemoPublicationEvent_Id(event_id)`; `UQ_DemoPublicationEvent_RunKind(run_id,event_kind)`; `FK_DemoPublicationEvent_Extension(singleton) REFERENCES DemoPublicationExtension(singleton)`; `CK_DemoPublicationEvent_Kind` enforces `(1,'validated',NULL)` or `(2,'review-accepted',nonnull)` or `(3,'published',nonnull)` for sequence/kind/previous hash; nullable predecessor gets the same hash CHECK when nonnull; `CK_DemoPublicationEvent_Bytes` requires length 1..32768. |
| `ontology_i2.DemoPublishedCatalog` | `catalog_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL`; `catalog_version nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL`; `release_id U`; `singleton tinyint NOT NULL`; `candidate_sha256 H`; `original_raw_sha256 H`; `original_canonical_sha256 H`; `record_snapshot_bytes varbinary(max) NOT NULL`; `record_snapshot_sha256 H`; `catalog_bytes varbinary(max) NOT NULL`; `catalog_bytes_sha256 H`; `manifest_bytes varbinary(max) NOT NULL`; `manifest_sha256 H`; `validation_event_id U`; `review_event_id U`; `publication_event_id U`. `PK_DemoPublishedCatalog(catalog_id,catalog_version)`; `UQ_DemoPublishedCatalog_Id(release_id)`; FK named `FK_DemoPublishedCatalog_Extension` on singleton; FKs `FK_DemoPublishedCatalog_Validation`, `_Review`, `_Publication` on the respective event IDs to DemoPublicationEvent(event_id); `CK_DemoPublishedCatalog_Id` fixes catalog ID/version as above; `CK_DemoPublishedCatalog_Bytes` requires snapshot 1..8192, catalog 1..65536, manifest 1..32768. |

Each PK/UQ/FK/CHECK name above is prefixed exactly as shown; the three release
event FKs use the complete `FK_DemoPublishedCatalog_...` prefix. CHECK grammar
for event kinds is the explicit OR of the three allowed cases; singleton=1 is
also enforced by its FK. Hash/JSON/UTC/cross-row semantics are checked in code
and readback; CHECKs do not authenticate reviewers or replace validation.
No FK, trigger, index or constraint is added to any of the original 33 tables.

Submission order is exactly:

1. CREATE DemoPublicationExtension.
2. CREATE DemoPublicationEvent.
3. CREATE DemoPublishedCatalog.
4–6. CREATE respectively `TR_DemoPublicationExtension_AppendOnly`,
   `TR_DemoPublicationEvent_AppendOnly`, `TR_DemoPublishedCatalog_AppendOnly`.
   Each exact template is
   `CREATE TRIGGER ontology_i2.<name> ON ontology_i2.<table> AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; THROW 51019, 'demo-publication-append-only', 1; END;`
   and is a separate submission, with no GO or dynamic SQL.
7. Parameter-bound INSERT of exactly one DemoPublicationExtension row in the
   declared column order. No other seed rows.

New-table DML vocabulary is only `INSERT INTO ontology_i2.[<T>]
(<all declared columns, quoted, in order>) VALUES (<one ? per column>)`,
expanded at build time for these three names. No UPDATE/DELETE/TRUNCATE/MERGE,
IF NOT EXISTS/upsert, grant, trigger-disable, ALTER/DROP or arbitrary exec.
SQL hashes/slices, concrete constraints, trigger module definitions and complete
before/after inventories must be independently reviewed/pinned before install.
DDL is seven sequential **autocommit** submissions, no transactional-DDL claim.
Unsupported triggers/constraints/visibility stop; do not remove protections or
provision a different target to make it work.

Append-only is enforced by this closed API and enabled SQL triggers against
ordinary UPDATE/DELETE. PK/UQ prevent overwrite/republication. TRUNCATE/DDL
are absent from the tool, not made impossible for a privileged database owner.
Exact module/constraint/permission/inventory checks plus retained hashes detect
drift on each use. Existing privileged operator could bypass DDL protections
outside the tool: that remains an explicit human custody trust limit, not a
tamper-proof ledger or justification for new grants/authority infrastructure.

#### Acquisition, identity and transaction protocol

Private physical binding is the **unchanged** original population config SHA
`6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b`
and target anchor SHA
`1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09`.
Resolve exact existing host/generated database/tenant/subscription/operator OID/
SQL principal from those protected files, never public defaults or these
documents. Display workspace/database/schema: `ontology`/`ontology_catalog`/
`ontology_i2`. Exact profile equality and single anchored pair admission,
Government authority `https://login.microsoftonline.us`, SQL scope
`https://database.usgovcloudapi.net/.default`, anchored
`*.high-database.fabric.microsoft.us`, TLS/hostname validation, no certificate
trust bypass. Never substitute Warehouse, commercial Azure or a new database.

After durable reservation, reuse bounded original human CLI identity checks:
already signed-in AzureUSGovernment human account, exact tenant/subscription/
OID, consistent issuer/audience/lifetime with sufficient remaining duration,
then actual token-authenticated SQL principal/database/collation/schema owner
`dbo`. Local token decoding is consistency checking, not signature validation
or proof of an authenticated application caller. No sign-in/switch, MI/SP,
OBO, credential chain, cached cross-user connection or SQL fallback.
Install requires existing CREATE TABLE/ALTER schema capability; DML modes
require existing INSERT on their specific new tables; all modes require VIEW
DEFINITION and SELECT on all expected tables. Insufficient rights stop without
grants. Existing explicit-permission inventory stays unchanged; no “zero
permissions” relaxation to accommodate a new grant.

Registry uses §19.8 session setup/state precapture/metadata SQL and original
EXISTS checks, independently compiled here. Add `SET XACT_ABORT ON;`; state
probe additionally captures its bit as int and requires 1. Native autocommit
stays ON throughout. Explicit SERIALIZABLE BEGIN/COMMIT/ROLLBACK only; idle
0/0, active 1/1, implicit=0, isolation=4, lock timeout 15000. No manual-mode
toggle, `SQLEndTran` completion substitution, NOLOCK or isolation fallback.
Driver 18/installed-manager/ABI/checked-call/diagnostic/handle supervision is
reused, but its initializer dispatcher is **not** a generic custom-row/DML
client. New adapter owns finite SQLDescribeCol/SQLGetData and binding logic.

Closed acquire pass order: identity and permissions; schema/modules/permissions
inventory; all 29 original EXISTS=0; four old counts=1/2/1/6; all four complete
old rowsets; new extension/event/release counts and complete rows. Use §19.8's
TOP(N+1), complete COLUMNS/PK order, Unicode text projections, UUID/date
conversions and exact binary descriptor **SQL_VARBINARY (-3)**, retrieval
SQL_C_BINARY (-2), one bounded GetData, no warnings/truncation/extra results.
New counts caps 1/3/1; byte caps are the DDL limits above. Scalar count SQL is
COUNT_BIG; metadata cap 512+overflow per rowset. Extend inventory explicitly
for only the three named tables/three exact enabled trigger modules; do not
change old normalizers/readers. Original Q12b inventory is preserved exactly
as a subset identified by retained object IDs. New internal inventory entries
must have known new-table parent IDs, allowed documented internal types
enumerated in the reviewed migration manifest and no unknown children; exact
installed full Q12b is pinned by independent inspect-install evidence thereafter.
No runtime-learned general allowlist.

Validate old raw/canonical catalog and every six record/key/document/link/
selector/hash/receipt byte, manifests and composite migration provenance as in
§19.8, against actual retained baseline; quantity=2, fixed snapshot, four
endpoints/five evidence links. Never obtain a missing SQL row from expected
manifests, fixture generators or the accepted read. Validate all stored new
envelopes/hashes/chain/foreign references too, not only new row counts.

Transactions:

* **install:** require all six new object names absent, exact original 33-table
  schema/inventory and matching held 1/2/1/6. Before DDL use a separate
  read-only BEGIN/two-pass/ROLLBACK capture with only the original 33-table
  vocabulary (never query not-yet-created tables). Confirm idle before
  proceeding on the same connection in autocommit mode. Submit the seven
  fixed slices once in order, recording each possible dispatch and
  acknowledgement; no user wait/review while connected. Stop at first
  failure. After seven acknowledgements use a fresh explicit read transaction
  on that connection for two-pass full installed capture, ROLLBACK and idle/
  closure proof. The 60s bound applies separately to each owned read
  transaction; overall invocation remains 180s. This self-readback is not
  independent inspect-install verification.
* **inspect-install / inspect-release:** BEGIN, two identical full acquire
  passes, validate expected stage, ROLLBACK, idle/close/worker-death proof.
  Install inspection requires extension=1/events=0/release=0. Release inspection
  requires 1/3/1, reads and hashes actual stored release bytes, compares both
  old contents and predecessor events, never reconstructs its returned bytes.
* **validate-current:** BEGIN; first lock
  `SELECT [singleton] FROM ontology_i2.[DemoPublicationExtension] WITH (UPDLOCK,HOLDLOCK) WHERE [singleton]=1;`;
  then lock full DemoPublicationEvent and DemoPublishedCatalog key ranges in
  that order using `SELECT TOP (4) [event_sequence] ... WITH (UPDLOCK,HOLDLOCK) ORDER BY [event_sequence];`
  and `SELECT TOP (2) [catalog_id],[catalog_version] ... WITH (UPDLOCK,HOLDLOCK) ORDER BY [catalog_id],[catalog_version];`.
  Require both empty. Two identical full acquire passes under those locks;
  validate/recompute candidate. INSERT event 1 only, read it back exactly,
  recheck policy/window/custody, COMMIT once, idle/close/worker-death proof.
  Persist full validation evidence before normal return. No release yet.
* **publish:** no human waiting while a SQL transaction is held. First verify
  external independent TechnicalReview and original-human OwnerApproval bind
  exact event 1/candidate/validation evidence/artifacts/policy/target and current
  finite window. BEGIN and same locks/order. Require event 1 only, exact
  expected hash/bytes, no release. Two fresh identical acquire passes and
  **full content revalidation**; recomputed Candidate must byte-equal event 1.
  Any content/schema/receipt/identity/history/custody drift makes review stale,
  not auto-refreshed. Construct/check final published bytes/manifest/events.
  INSERT event 2, event 3, then release (event FKs now satisfied).
  Read back all three rows and old data before commit; compare unchanged
  originals to pre-DML capture, event 1 unchanged, exact new rows/chain/IDs/
  bytes/hashes. Recheck all admission/window/custody immediately before one
  COMMIT. **Release + review acceptance + publication audit are atomic.**
  Confirm idle/cleanup and durable evidence; return committed-unverified,
  never final published completion.

Acquire old tables with shared SERIALIZABLE locks throughout DML; no old-table
write hints/DML. Extension lock serializes even an empty new event/release
range; concurrent operations fail/timeout or conflict without retry. A second
validation/publish never appends another revision or returns idempotent success.
After final COMMIT dispatch, any lost acknowledgement/state/cleanup/evidence
failure is unknown; a subsequent rollback cannot establish noncommit.

Typed parameter binding is local to the fixed new INSERT registry:
binary SQL_VARBINARY with explicit length, integer tinyint values only 1..3,
UUID canonical text bound as SQL_GUID, exact bounded Unicode/ASCII text to its
declared SQL type, and explicit SQL_NULL_DATA only for event 1 predecessor.
No hex/SQL literal concatenation, data-at-execution streaming, user identifiers
or generic caller-selected SQL. Bind failure stops before dispatch.

#### Custody, bounds, failures and exact-once attempts

Retain nonblocking exclusive flock on the **original anchored historical
ledger inode**, opened read-only, before any reservation/identity and until
worker death/evidence finalization. Check protection, full bytes/genesis/chain/
size/hash before and after against baseline. Do not append a publication event
to the old ledger, repair its terminal, clear its latch or call its admission
machine. The only exception to historical population HOLD is **these exact
new publication objects and decisions**, explicitly owner-accepted above.
All ordinary population admission remains blocked, even if publication succeeds.
New custody never resets or supersedes original custody; changed/missing old
ledger/evidence or additional unexplained old latches stop the new workflow.

One pre-established policy-bound custody directory/inode/workflow, not an
arbitrary output path, owns five fixed phase slots. Reserve
`<workflow_id>.<mode>.attempt` with O_EXCL/O_NOFOLLOW, 0600 and file+directory
fsync **before identity**, containing exactly
`{format:"i2-demo-publication-attempt-v1",workflow_id,mode,permit_id,run_id,
config_sha256,policy_sha256,permit_sha256,started_at_utc}`.
Never initialize/replace missing custody. Scan at most 16 entries/64 KiB of
headers; accept only this workflow's five attempt/evidence pairs. Permit/run
IDs are unique across phases. An existing attempt, failed/partial evidence or
process death consumes that phase forever. New run/permit IDs, paths, policy
files or windows cannot replenish it. Mutating phases must have every
required predecessor's complete evidence; publish additionally requires the
separately issued post-return `OwnerApproval.validation_completion` above.
Any unresolved new mutation fences all later mutations. Read-only inspection
is separately permitted, not retry.
Original owner supplies target-wide exclusion across hosts/processes; flock
alone does not establish that fact. No background restart/recovery.

Evidence file `<workflow_id>.<mode>.evidence.json`, exclusive 0600, format
`i2-demo-publication-evidence-v1`, is strict:
`{format,workflow_id,mode,run_id,permit_sha256,input_hashes,started_at_utc,
completed_at_utc,identity_comparisons,dispatches,passes,candidate,
new_rows,commit_attempted,commit_acknowledged,rollback_confirmed,idle_confirmed,
closed,worker_dead,worker_exitcode,code,cleanup_code,outcome,
historical_ledger_before_sha256,historical_ledger_after_sha256,caveats}`.
`input_hashes` is the complete explicit path/raw-hash map of snapshotted private
inputs; no tokens. `passes` is zero, one or two actual bounded captures
(failures may be incomplete, success exactly two); `new_rows` contains actual
post-DML readback, not desired writes; candidate nullable on failure.
Identity comparisons use §19.8 safe private Government/oid/SQL comparisons.
Dispatch entries contain only registry operation ID/hash, start/end UTC and
returned/raised fixed code; no arbitrary SQL/errors. No raw driver diagnostics.
Install evidence additionally retains the acknowledged submission count and
its separate pre-DDL capture in `new_rows` as
`{acknowledged_ddl:0..7,pre_install_passes:list[Capture,0..2],
installed_capture:Capture|null}`; the top-level `passes` are its two
post-install passes on success (incomplete observations on failure).
other modes use `{events:list[StoredEvent,0..3],release:StoredRelease|null}`.
Capture is exactly the ordered registry query-ID to typed row-array mapping;
StoredEvent/StoredRelease use every DDL column, binary as lowercase hex.
Full envelopes/caveats and all links are retained privately. File+directory
fsync and original-ledger recheck precede normal result. Evidence hash is
external, not inside its own bytes.

Bounds: config/permit/policy/each approval/review ≤16 KiB; baseline/provenance
≤32 KiB each; accepted read/reconciliation ≤2 MiB each; original ledger ≤8 MiB;
new manifest ≤256 KiB; explicit source map ≤64 paths, each file ≤512 KiB.
Fresh decoded capture ≤768 KiB per pass, final evidence ≤4 MiB, new SQL event/
release/snapshot individual bounds as DDL, JSON depth≤16, arrays≤2048,
strings≤262144 only for bounded hex, other strings constrained by schemas.
Count bytes before accumulation; no fetch-all/truncate. Five phase attempts
maximum; one connection/worker/in-flight operation; no queue/retries.
Login≤15s, each SQL/lock≤15s, owned transaction≤60s, invocation≤180s including
identity/evidence/cleanup, cleanup≤5s then terminate process group and confirm
death. A killed worker is not proof of server-side session closure.
Current phase and owner-approval windows positive≤30 minutes, intersecting
for publish, >180 seconds remain at reservation. Check monotonic budgets and
UTC window before every dispatch/commit and disclosure; after expiry only
owned rollback/cancel/close is allowed. Old anchor window is historical only.

```text
PublicationOutcome = {
  mode: "i2-demo-publication", phase: Mode|null,
  outcome: "disabled"|"rejected"|"failed"|"unknown"|"artifacts-valid"|
           "installed-unverified"|"installed-verified"|"validated-current"|
           "committed-unverified"|"published-current-contents-verified",
  run_id: UUID|null, code: PublicationCode|null,
  evidence_sha256: Hash|null, candidate_sha256: Hash|null,
  release_id: UUID|null, catalog_bytes_sha256: Hash|null,
  historical_write_hold: true, caveats: HistoryCaveat
}
```

Code is null only on complete phase success. Reuse fixed §19.8 failures plus
`existing-target`, `event-conflict`, `release-conflict`, `review-stale`,
`review-invalid`, `owner-approval-missing`, `publication-latched`,
`partial-ddl`, `commit-outcome-unknown`, `artifact-format-unsupported`.
No submitted values/exceptions in messages. Conflict ≠ success. Disabled and
pre-reservation rejection have null run ID; all failures have null candidate/
release/catalog result fields (private evidence may retain observations).
CLI prints only this ≤4 KiB safe envelope, never release bytes, identities,
target/path, raw rows or SQL. Exit 0 for complete phase success only, otherwise
1; offline success is not live approval. Library `inspect-release` may return
a separate private immutable byte value only after all checks/evidence; no
generic export-path option or consumer admission is created.

Before commit dispatch, failure requires owned ROLLBACK, idle/closure checks
and unchanged-state evidence. After any possible commit dispatch, ambiguity,
process death, evidence failure or unconfirmed cleanup yields unknown and
stops writes. Read-only exact release/event inspection can record observed
committed/not-observed/inconsistent state; absence is not permission to replay.
DDL partial/uncertain results retain acknowledged objects and evidence; no
automatic adoption, DROP, compensation, rollback claim or suffix recovery.
Rollback is disable workflow/no consumer activation; committed releases remain
immutable. Any repair/removal/new attempt requires a separately reviewed
exact-state forward decision, never ordinary population unlock.

#### Delivery gates, author paths and acceptance

1. **Offline first.** Planner independently reviews this §19.9 and ADR
   amendment. Backend implements the six paths above; UnitTester independently
   authors `ontology/contracts/test_demo_publication.py`,
   `ontology/contracts/test_demo_publication_custody.py`,
   `ontology/adapters/test_demo_publication_odbc.py`. No UI tests required.
   In worktree root
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/worktrees/fabric-demo-publication-20261217`,
   prerequisites Python 3.13/uv and FP2 approval, use the existing plan's
   `uv sync --project ontology --locked --extra sql-preflight`, catalog validator
   and both full contracts/adapters discovery commands. Targeted commands:
   `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_demo_publication*.py'`
   and
   `uv run --project ontology --locked --extra sql-preflight python -m unittest discover -s ontology/adapters -p 'test_demo_publication_odbc.py'`.
   Mock/block all network/token/native operations. Run `git diff --check`.
   Expected: all pass; report exact commands/counts/sanitized failures to
   CodeReviewer and stop on failure. No tests were run to author this design.
2. **Independent exact-byte review and PR first.** CodeReviewer reviews final
   source, test independence, expanded DDL/constraints/trigger bodies, registry/
   typed bindings/transaction statements and preservation tests. DocsWriter
   updates existing README/runbook/testing docs; Architect independently reviews
   those, not this contract. Backend/delivery owner opens the implementation
   PR after approvals/offline tests and reports actual CI/artifact hashes.
   No merge by us, no hidden #99/#100 stack. PR review does not itself execute
   SQL. This architect task performs no Git publication.
3. **Live gate A — exact additive installation.** Under the already authorized
   scope, independent operation review pins actual private config/policy/
   manifest/query/source hashes, target/operator/exclusion/window and seven
   submissions. Offline `validate-artifacts` must pass. From that same worktree
   root, approved operator runs the reviewed CLI invocation once with
   `--mode install` and its actual absolute config/permit paths. Expected
   installed-unverified, exactly seven acknowledgements; otherwise stop with
   safe outcome/evidence hash. Independent UnitTester/operator fresh-session
   `--mode inspect-install` with its distinct permit must show exact three
   tables/three enabled trigger definitions/singleton, events=0/releases=0,
   unchanged original schema/objects/bytes/1/2/1/6 and held custody hashes.
   Pin actual installed inventory in that evidence; partial/conflict stops.
4. **Live gate B — exact current-content decision/publication.** Same directory/
   reviewed CLI, `--mode validate-current` once with its permit; expected durable
   event 1 + candidate and two matching fresh passes, no release. Independent
   technical reviewer examines actual evidence/content/envelopes and returns
   TechnicalReview. Original human owner explicitly accepts unresolved history
   in OwnerApproval after that review; operational reviewer checks exact
   publisher target/identity and INSERT/readback/COMMIT scope. Then operator
   runs `--mode publish` once with the approved paths. Expected
   committed-unverified only; no repeated user-consent ceremony is required for
   these internal gates, but no missing approval/custody may be invented.
5. **Independent live completion.** Fresh connection, distinct inspect-release
   permit, reviewed `--mode inspect-release`: expected
   published-current-contents-verified only after two-pass stored-byte/hash/
   three-event/owner-review linkage verification and durable evidence. Confirm
   original 29 empty/inactive, 1/2/1/6 still DRAFT, quantity 2/date unchanged,
   old ledger/evidence hashes unchanged, HOLD and normal admission refusal
   remain, no assignments/hosted activation. Report failed/uncertain phase and
   evidence hash instead of “published” on any failure. No cleanup/retry.

Exact CLI commands for steps 3–5 substitute **existing protected absolute
paths** into the closed syntax above; DocsWriter must record those actual
private handoff commands, prerequisite approvals and expected output without
putting private values into public docs or inventing files here. No cloud
resource/config change is needed: only the reviewed additive DDL in the
existing Fabric SQL target. If implementation discovers required Azure
configuration/provisioning, stop that part; Bicep-only independent scope review,
not ad-hoc commands or hidden deploymentScripts.

Acceptance requires success and every failure class in FP4, independently
observed transaction/call traces, actual bytes rather than expected-result
fixtures, all old source/artifact fingerprints unchanged and ordinary held
population still refusing. Include trigger UPDATE/DELETE rollback behavior,
PK/range-lock races, malicious owner/review files without handoff, same-author
technical review, agent/human distinction, same-version repeated publication,
commit lost both persisted/nonpersisted, process death and missing evidence.
Mocks establish contract behavior, not Fabric compatibility or human authority.

#### Exact failed-install parser recovery — 2026-12-17

**PROPOSED; independent Planner review pending. Plan review: APPROVED** for
Planner `319dcd0f`'s top recovery checkpoint in `docs/plan.md`, supplied base
`8d9459b30fa702fe1b92f9adc3423876aaa74c19` in worktree
`ontology/.local/worktrees/publication-parser-recovery-20261217`. This reviews
the plan, not this authored contract or implementation. #101/#102 are supplied
merged. Earlier “not run live” language is historical. No operation, validator,
test or credential acquisition was performed to author this amendment.

**Exact exception, not generic recovery.** One install failed with
`code=partial-ddl`, outcome failed, CLI exit 1, after all seven autocommit
acknowledgements. Supplied independent UnitTester/CodeReviewer diagnosis
identifies the first parser failure: manifest `column NOT LIKE pattern`
versus SQL Server's retained `NOT column LIKE pattern`. Later predicates have
not yet passed corrected validation. Protected attempt, permit, packet source
inventory and install-observation envelopes were statically inspected; the
large raw evidence is retained, not replaced by its observation summary.
Required anchors, to be rehashed/checked before admission:

| Binding | Exact retained identity |
|---|---|
| Workflow | `e82adb6d-f6bd-4cfe-bc1b-ebe11d5c946f` |
| Consumed install run / permit | `ef5e4398-20e6-4e7f-8ae4-b1ef16f54d4d` / `32359c17-e58f-4cac-8392-247390b50f09` |
| Install attempt raw hash | `0ffaa98d1bd50f1045ea23a7b552796bd32bbb576dd0d447efa6e7d3f27060ce` |
| Original install permit raw hash | `d5c8aa4e43ea930335ab6e9b0297953cd146ab6a0829ac516f39b411b70702f1` |
| Failed evidence raw hash | `d544ed5c2f5b095de2ac8c5e2abd50ad4c06a03a1ea74b10e23603a0118fe909` |
| Original config / policy raw hashes | `6d0ea8a88080e37c7bdc74aba10e915e34c8e791b8aebc6fb889b0aa607a7335` / `cd90d5f25830cd22561cd9fa9b0aa693651080f7ce4db6ab7d54f44cae4fc6d4` |
| Original install manifest / source set | `c52a42241a8a026e8e7f98e6f864edc5bbe76be4b799c89f6753b158669f7eec` / `f3e824f032916e95d9b9bd586ee42dcfdef822f1fbf010ae2849cce677b01565` |
| Unchanged registry / complete SQL bytes | `84f54c3236c7cecacf7a929df83b61130e8051f1a6d6bf9bc3e17e19fcdeb02a` / `5f122d754da297760aea75586714cfea4f4a0046bde101ba986abc2cc303863c` |

Failed evidence is the original protected file
`ontology/.local/demo-publication-prep-20261217T182706Z-068ae92544284af7/custody/e82adb6d-f6bd-4cfe-bc1b-ebe11d5c946f.install.evidence.json`.
Its actual storage shape remains existing Evidence: `passes[0]` and
`passes[1]` are complete equal installed query-ID maps;
`new_rows={acknowledged_ddl:7,pre_install_passes:[A,B],
installed_capture:null}`. Do not require or fabricate nonnull installed_capture.
Cleanup must have code/cleanup_code as failed/null respectively (`code` is
`partial-ddl`), rollback_confirmed/idle_confirmed/closed/worker_dead=true,
worker_exitcode=0, commit_attempted/commit_acknowledged=false. Require the exact
two pre-install captures too, with A=B and original 33-table validation.
Installed captures must show extension/events/releases **1/0/0**, original
1/2/1/6 DRAFT, 29 empty tables and all exact objects/constraints/modules.
Acknowledgements and cleanup do not turn the old invocation into success.

**Finite parser change.** Preserve existing atom/comparison/BETWEEN/AND/OR
semantics, full token consumption and operand/array order. Add one bounded
unary-NOT layer between comparison and AND (comparison > NOT > AND > OR).
Accept prefix NOT only when its fully parsed operand, optionally enclosed
in parentheses, is one positive LIKE predicate with a column left operand
and string-literal pattern. Normalize that AST to the existing `not-like`
node used by infix `column NOT LIKE literal`. For example,
`NOT a LIKE p AND b=1` groups as `(NOT (a LIKE p)) AND (b=1)`, never
`NOT ((a LIKE p) AND (b=1))`. Here p denotes a literal, not a permitted
identifier argument. Reject NOT over AND/OR, comparisons, BETWEEN, IS NULL,
another NOT/not-like, bare columns, unsupported functions/casts/subqueries,
ESCAPE and trailing tokens; no De Morgan/double-negation/general optimizer.
Retain length≤16384 code points; cap tokens≤4096 and nesting≤32 before
recursion. This normalization applies symmetrically to observed and manifest
predicates, not text replacement or an unchecked “equivalent” flag.
All retained predicates/metadata must pass; another unsupported form stops
for review, never triggers automatic grammar expansion.

**Manifest/source preservation.** Keep tracked and protected
`0004_i2_demo_publication.manifest.json` and all SQL bytes unchanged.
Backend's only additional authored artifact is
`ontology/migrations/0004_i2_demo_publication_reader_v2.manifest.json`,
a reader manifest, **not executable migration/DDL**. Its closed schema stays
the existing migration-manifest schema; every member except `source_hashes`
must canonical-equal the original manifest, including all seven submission
offsets/lengths/hashes, inventories/check expressions, trigger definitions,
allowed internal types and complete registry. SQL file bytes must equal the
retained originals; registry equality covers queries, controls, INSERTs,
bindings and pass/lock order, not just SELECT hashes. Explicit source-map
keys stay unchanged. Only the four publication Python paths listed in R3
may differ; adapter must differ, and the actual delta must exactly equal the
reviewed declaration below. Preserve every other helper/schema/data artifact.
Old private source bytes are inert hash inputs, never imported/executed.
Normal non-recovery admission is not given an old-manifest exception.

The corrected runtime uses the new fixed reader-manifest path for its current
fingerprint; original extension-row manifest identity remains the old hash.
No “accept either hash”, manifest overwrite, source-hash substitution or
config/policy replacement. Changed runtime/source/manifest expectations must
be actual independently reviewed bytes before a live permit is issued.

**Closed compatibility input.** `PublicationPermit.install_recovery` is a
required nullable field for newly prepared corrected-runtime permits. It is
null on the ordinary path and always null for install. For this recovery it
is nonnull for offline validate-artifacts and each of inspect-install,
validate-current, publish, inspect-release, always the same final Ref after
offline preparation. No new mode, CLI switch, listener or REST route.
Historical install permits are decoded using their exact pre-amendment closed
field set, only in this pinned historical binding path; never inject this
field into or rewrite consumed bytes.

```text
InstallRecovery = {                         # extra=forbid, no coercion
  format: "i2-demo-publication-install-recovery-v1",
  purpose: "one-failed-install-parser-compatibility",
  workflow_id: UUID, config_sha256: Hash, policy_sha256: Hash,
  custody_device: StrictInt[0..2^63-1], custody_inode: StrictInt[1..2^63-1],
  install_attempt: Ref, install_permit: Ref, failed_install_evidence: Ref,
  original_manifest: Ref,
  original_sources: list[{repository_path: Id, artifact: Ref}, 1..64],
  original_source_set_sha256: Hash, query_set_sha256: Hash,
  original_extension_rows_sha256: Hash,
  corrected_manifest_sha256: Hash, corrected_source_set_sha256: Hash,
  changed_source_paths: list[Id,1..4],
  owner_person_ref: PersonRef,
  approval_basis: "existing-target-approval-exact-parser-recovery",
  review_reference: Id,
  offline_validation: Ref|null
}
RecoveryValidation = {
  format: "i2-demo-publication-recovery-validation-v1",
  binding_sha256: Hash, failed_install_evidence_sha256: Hash,
  original_manifest_sha256: Hash, corrected_manifest_sha256: Hash,
  original_source_set_sha256: Hash, corrected_source_set_sha256: Hash,
  query_set_sha256: Hash,
  captures: list[{capture_sha256: Hash, predicate_count: StrictInt[1..512],
                  validated_predicate_count: StrictInt[1..512]}, exactly 2],
  original_extension_rows_sha256: Hash,
  checks: Literal[["historical-bindings","sql-registry-unchanged",
    "source-delta-exact","pre-install-originals","complete-installed-metadata",
    "all-predicates","original-payloads","immutable-extension","new-counts"]],
  outcome: "retained-captures-valid", code: null
}
```

`repository_path`/changed paths are exact admitted repository-relative paths,
not arbitrary executable/file selectors; sort lists by ASCII path and reject
duplicates. Source list keys must exactly match original manifest.source_hashes
(the current 26-source map, excluding its own manifest), including all
transitive files; retain the manifest separately. Recompute that map's canonical
digest and each actual old file hash, never trust the packet's totals alone.
`changed_source_paths` is exactly the actual old→corrected hash-map delta and
a subset of the four R3 Python paths. Declaration query hash equals original,
corrected registry and permit query hash. Old/new manifest/source identities
are unequal where correction requires, never silently equated.

`original_extension_rows_sha256` hashes canonical
`failed_evidence.passes[0]["rows:DemoPublicationExtension"]` (the **whole
one-row array**, all eleven columns), equal to pass 1 and every fresh inspection.
The retained observation reports
`a48983201c5ebc661dad0264aae5e4d288a195afacd615ab8871b733cd1b5aaa`;
independently rederive it from actual evidence before pinning. Validate each
row field: original singleton/extension/workflow/install run/time, migration
SQL hash, **original** manifest hash, original policy/target/ledger/baseline.
Do not rebuild the expected row using corrected permit.manifest_sha256.
Derive the original row from those exact retained captures; no invented
installed_at timestamp or successful install capture.

The same original human owner must endorse the exact declaration/old→new
pair through existing protected-file/operator handoff after independent
source/test/compatibility review. This protected declaration is the endorsement
input, not a second approval-policy or role artifact. Policy/config/workflow/
directory/inode and historical anchors equal the unchanged originals.
`approval_basis` is the fixed scope label for the existing target authorization,
not proof that review or human handoff happened. The supervising operator must
actually verify owner identity against policy, exact declaration/permit hashes
and the referenced independent source/test/compatibility findings before
handing the fresh permit to this workflow. A review-reference string, owner
field, owner-controlled file or matching hashes alone cannot supply that
endorsement. Trust remains the existing owner/operator custody boundary, not
signatures, authenticated application authority or restored history.

**Offline gate, no circular approval.** Declaration is ≤32 KiB, report≤16 KiB,
original permit≤16 KiB, attempt≤4 KiB, failed evidence≤2 MiB, each source≤512 KiB,
manifest≤256 KiB; existing aggregate/capture/invocation limits remain. Snapshot
all Refs with existing protection/stability checks before credentials, hash
and recheck under original ledger exclusion. No discovery from remote rows or
new custody directory. Compatibility artifacts/report stay outside the fixed
attempt/evidence directory, which retains its existing admitted names/bounds.

`binding_sha256 = SHA256(canonical({format:
"i2-demo-publication-recovery-binding-v1", declaration: D}))`, where D is
the declaration with **only offline_validation omitted**. This explicit
projection prevents report→declaration→report self-hashing; it excludes
nothing else. Offline preparation may supply offline_validation=null only
to validate-artifacts. UnitTester calls the corrected pure helper
`demo_publication.validate_retained_install(inputs) -> RecoveryValidation`
using the explicit config/permit/declaration snapshots loaded by the same
offline validate-artifacts path. This helper is a supporting pure validator,
not a new public run mode or transport. It validates **both actual retained
installed captures**, all Q8 predicates against every expected manifest CHECK,
complete metadata/keys/FKs/triggers/permissions, original data and new 1/0/0,
plus both pre-install captures and all old/new artifact/custody bindings.
It must use recovery-read inspection semantics, not rerun the failing old
code or demand install success/non-null installed_capture.

Report counts are computed from the actual matched new-table CHECK inventory;
validated count must equal predicate count in each capture, no skip/first-error
success. Report is deterministic from the bound bytes; each capture hash
hashes its complete canonical query map. UnitTester retains the canonical
returned report and actual commands/results for independent CodeReviewer
review. Owner then pins its Ref in the final declaration and a fresh permit;
binding_sha256 remains unchanged. Live modes require nonnull offline_validation,
hash-check it and recompute this pure report to exact canonical equality
**before reservation/credentials**. This is offline validation of retained
observations, not a new successful live installation.

Exact future offline action: from this recovery worktree root, UnitTester
uses the plan's `uv run --offline --no-sync --project ontology --locked`
environment and existing reviewed config at
`ontology/.local/demo-publication-prep-20261217T182706Z-068ae92544284af7/publication-config.private.json`
(resolved under the original repository root, not guessed inside this worktree).
Load a separately prepared explicit corrected **validate-artifacts** permit
with install_recovery Ref through the existing library path, call the pure
helper above on those snapshotted inputs, and retain its complete canonical
return. The failed-evidence Ref must name the exact file/hash above. Actual
new declaration/permit/report absolute paths must be recorded by the independent
preparer; none exist by implication of this document. No old permit reuse,
new loader command, environment discovery or SQL/native/token call.
Success requires all report checks and the complete plan R4 suites passing;
record actual counts/exits, stop on any later predicate failure. Do not
reexecute any validator as part of this Architect authoring task.

**Fresh inspection gate and transitions.**

1. `inspect-install` uses the existing **unused** phase slot in the same
   original custody inode. Fresh permit≤30 minutes, max_attempts=1 and
   >180 seconds remaining binds current corrected source/reader manifest,
   unchanged query/config/policy, final install_recovery Ref and
   predecessor_evidence=the exact failed install evidence Ref. Expect events=0,
   tip=null, owner_approval/technical_review/original_publish_permit=null.
   The failed install predicate above is the sole exception to ordinary
   successful-install/non-null-installed_capture admission. Other failures,
   missing evidence, fewer/more acknowledgements, unconfirmed closure, extra
   custody entries/latches, or an already consumed inspect slot stop. Never
   reserve install, alter the old attempt or treat it as successful.
2. Read-only exclusion on the original historical ledger and exact target-wide
   operator exclusion remain mandatory. Old permit/window is historical:
   validate original reservation and seven dispatch acknowledgements against
   that retained permit/identity/artifact binding, never renew it. Fresh
   Government human identity and SELECT/VIEW DEFINITION admission use only
   the original operator/physical target. No extra rights/grants/identity setup.
   Explicit SERIALIZABLE BEGIN, two full installed PASS captures and ROLLBACK/
   idle/closed/worker-death proof; **no UPDLOCK, INSERT, COMMIT or DDL**.
   Registry/SQL/control bytes stay unchanged; choose only its existing
   read-only operations.
3. Require fresh passes byte-equal to one another and, after typed canonical
   encoding, to the complete two retained installed captures. Run corrected
   full validation on both; retain raw observed CHECK expressions, not repaired
   metadata. Pin actual new-object IDs/Q12b/modules and whole extension row.
   Old 33 artifacts/ledger/data remain exact. Required cleanup/evidence and
   final invocation gates precede a fresh `installed-verified` **inspection**
   result; failed install stays `failed/partial-ddl` with null installed_capture.
   New inspection evidence keeps the existing closed Evidence format,
   `new_rows={events:[],release:null}`, full fresh passes and complete
   `input_hashes` including declaration/report, original permit/attempt/failed
   evidence and old manifest/source references. No evidence rewrite/addition
   to an old file and no SQL “recovery completed” row.
4. `validate-current` is separately permitted only after successful corrected
   inspect-install evidence in that exact phase slot **and the actual
   post-final-return receipt defined below**. Fresh permit uses the
   **same final recovery Ref/current source/reader manifest/unchanged query/
   original config/policy** and predecessor_evidence=that fresh inspection.
   The historical install failure remains recorded; replace only its ordinary
   success prerequisite with the exact exception plus successful fresh
   inspection, never globally skip the install phase. Recover install_run_id/
   install_extension from the bound failed captures, and installed metadata
   baseline from the **fresh inspection**. Revalidate all binding/report/
   extension/metadata equality before reservation and in the transaction.
   Then the existing two-pass locked validation and event-1-only atomic
   transaction applies unchanged.
5. Candidate/event 1 identify the corrected source set and unchanged query,
   not the old runtime. Acquisition hash binds the full fresh capture including
   original immutable extension row. Recovery declaration/report/raw original
   evidence hashes remain in validation evidence.input_hashes. This existing
   linkage suffices: do not modify catalog/snapshot/event/release schemas or
   reclassify old provenance to make hashes equal.
6. `publish` independently requires that same final recovery Ref and exact
   corrected source/manifest/query/config/policy lineage; predecessor is the
   newly successful validate-current evidence/event. Existing TechnicalReview,
   original-human OwnerApproval and **validation_completion** must bind its
   actual returned result/run/attempt/evidence/candidate. No successful-looking
   validation file, offline report or recovery endorsement supplies human
   post-return receipt. Existing fresh content revalidation, atomic events
   2/3+immutable release, cleanup and completion gates remain. Release's owner
   approval hash binds validation evidence and therefore the recovery lineage.
7. `inspect-release` keeps the same Ref/corrected pair and all ordinary or
   uncertain-publish rules, including original_publish_permit where required.
   Its consumed publish permit must itself have that exact recovery Ref;
   never treat the old install permit as a publish permit. If source/manifest/
   declaration changes after inspection or validation, any phase is missing/
   fails, or content/schema/SQL drifts, stop. No second pair, declaration
   replacement, retry/refund, regenerated inspection or implicit compatibility.

Only the exact historical install failure gets this scoped progression
exception. It is not generic adoption, a latch reset or HOLD clearance.
Existing non-recovery paths retain their refusals; subsequent uncertain
mutations still fence. Recovery-inspection failure permanently consumes its
slot and blocks validation/publication; read-only inspection elsewhere remains
only as already admitted, not new repair authority. Disable-only rollback
retains acknowledged objects; no writes to extension, original records or
ledger, and no removal/reinstallation/compensation/consumer activation.

**Recovery-inspection post-return completion fence — 2026-12-17; Planner
independent review pending.** Durable `installed-verified` inspection evidence
alone is nonauthorizing: persistence can precede custody-close failure, late
expiry/deadline, cancellation or failed disclosure. Existing
OwnerApproval.validation_completion protects publication, not event-1 creation.
Require this separate protected, closed receipt from the **original supervising
human owner/operator**, outside and only after the inspection invocation:

```text
InspectionCompletion = {                    # extra=forbid; ≤16 KiB
  format: "i2-demo-publication-inspection-completion-v1",
  workflow_id: UUID, install_recovery: Ref,
  inspection_permit: Ref, inspection_permit_id: UUID, inspection_run_id: UUID,
  inspection_attempt_sha256: Hash, inspection_evidence_sha256: Hash,
  attested_by: PersonRef, operator_oid: UUID,
  transport: "cli"|"library", cli_exit_code: Literal[0]|null,
  received_at_utc: UTC,
  successful_result: PublicationOutcome, successful_result_sha256: Hash
}
```

The human must actually observe the complete successful **post-final-gate
return**: normal library return, or complete CLI result **and process exit 0**.
cli_exit_code is null only for library transport. Never issue from worker
success, durable evidence, preapproval, an agent assertion or a runtime-generated
receipt/marker. Failed/unknown return, exception, missing/nonzero exit,
interruption or process death before observed successful completion prohibits
issuance, even if immutable evidence says installed-verified/code null.
The receipt records that earlier external observation; it does not attest its
own persistence/return, so no recursive finalization marker is needed.

Embed the exact received public result (library to_dict()/sole decoded CLI JSON,
no private bytes/extra keys), ≤4 KiB canonical. Require mode=i2-demo-publication,
phase=inspect-install, outcome=installed-verified, code=null, actual consumed
inspection run ID, nonnull evidence/candidate hashes matching retained
inspection evidence/canonical candidate, release_id/catalog_bytes_sha256=null,
historical_write_hold=true and exact caveats. Hash canonical(successful_result),
not reconstructed success or stdout whitespace. Attested person/OID equal
original policy owner/operator; received_at_utc is canonical, no earlier than
inspection evidence.completed_at_utc and no later than current admission time.
Original inspection permit/window/dispatches remain historically checked,
never current execution authority.

For newly prepared permits, inspection_completion is required-null for
validate-artifacts/install/inspect-install and every non-recovery mode. It is
a required nonnull Ref for recovery validate-current/publish/inspect-release.
Keep receipt outside the fixed custody attempt/evidence directory. Do not
change the frozen InstallRecovery declaration/report to add it: inspection
permit cannot reference its own future receipt. The fresh validate-current
permit explicitly binds the receipt's raw hash; later recovery permits must
carry that same Ref/hash, matching validation evidence.input_hashes. This adds
no mode, config/policy, SQL object, catalog/event/release schema or authority.

**Before validate-current reservation or any credentials/SQL**, under original
ledger exclusion/custody admission, snapshot/hash-check the receipt and explicit
inspection_permit Ref with existing owner/mode/link/path/stability rules.
Bind permit raw hash/IDs to the consumed inspect-install attempt and evidence;
bind attempt raw hash to that exact existing slot, evidence hash to actual
immutable predecessor bytes, and workflow/config/policy/operator/target/current
source/reader-manifest/query/final recovery Ref to the approved lineage.
Require original inspection permit.mode=inspect-install,
predecessor_evidence=the pinned failed install evidence, and no prospective
completion Ref. All inspection evidence success/cleanup/capture/lineage gates
remain conjunctive, never replaced by the receipt. Retain receipt/inspection
permit hashes in new evidence.input_hashes and apply existing snapshot rechecks.
Missing, partial, ill-formed, changed or mismatched completion is
`publication-latched`: **no validation reservation, token/native/SQL access
or event 1**. Publish/later recovery lineage rechecks the same binding and
still separately requires human validation_completion before publication.

Historical compatibility is read-only and closed: original failed-install
permit retains its pre-recovery field set; an already-consumed recovery
inspect-install permit may have its exact preceding field set with
install_recovery but without inspection_completion. Accept that shape only
as the raw-hash-bound historical inspection_permit, never a new execution
permit or a substitute receipt. Do not rewrite bytes or infer successful
return from historical evidence. If actual successful receipt was never
observed, no attestation can be manufactured retrospectively. The consumed
inspection slot stays consumed and downstream mutation stays latched.
Receipt loss/write failure likewise blocks until an actual valid protected
receipt of the genuinely observed successful return is available; it cannot
repair a failed/unknown invocation or authorize retry/refund/HOLD clearance.
Trust is the existing honest human handoff, not cryptographic proof against
an owner falsifying all protected inputs; no new authenticated caller role.

**Required independent regressions (existing R4/R5 fix loop; no new plan):**
1. After Planner review and Backend fix, UnitTester, from this recovery worktree
   root with existing dependencies and network/native/credentials blocked, runs
   `uv run --offline --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_demo_publication_custody.py'`
   and
   `uv run --offline --no-sync --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_operator_demo_publication.py'`.
   Inject late expiry/deadline and custody-close failure **after success
   evidence persistence**, cancellation/death and result/exit loss. A subsequent
   validate-current must reject before reservation/credentials and leave event
   count zero, evidence bytes/hash and consumed slots unchanged.
2. Cover CLI nonzero/missing exit despite success JSON, library failure/unknown,
   missing/partial/unsafe receipt and failed receipt write; wrong result/hash,
   attempt/permit/evidence/run/workflow/owner/time/recovery/source bindings;
   runtime-autoissued/preapproved receipts are not valid human handoff.
   Positive end-to-end mock: actual successful return observed externally,
   then receipt/ fresh validation permit issued, event 1 admitted once;
   publish still refuses absent human validation_completion. Cover exact
   historical permit shapes without weakening new permits or ordinary paths.
3. Rerun plan R4's existing full offline regressions and retained-capture
   validation against final changed fingerprints; report commands, actual
   counts/exits and sanitized failures to CodeReviewer. Expected: all pass,
   zero live access, no skipped fence cases. No execution is asserted here;
   Backend freeze and independent-validator ownership remain unchanged.

**Errors and independent acceptance.** Use existing fixed codes: unsupported/
malformed recovery envelope or wrong scope/old→new identity is
`approval-denied`; artifact/source/SQL/registry/hash mismatch
`artifact-mismatch`; missing/changed protected files or original attempt/
inode/chain/consumed IDs `custody-invalid`; incomplete/failed/missing offline
report or predecessor progression `publication-latched`; fresh CHECK/metadata/
trigger mismatch `schema-mismatch`; fresh-versus-retained drift
`drift-detected`; extra events/releases existing conflict codes; exhausted
phase `attempt-consumed`; bounds/cleanup/evidence/time use existing codes.
No sensitive values/SQL/exception text in output. Valid specified recovery
is not `artifact-format-unsupported` after implementation.

Backend `795963cf` owns the four existing publication Python paths plus the
new reader manifest only; SQL and old manifest stay byte-identical.
UnitTester `4d0f903b` independently extends existing publication contract/
custody/operator/adapter suites; no new dependencies or source tree.
CodeReviewer `b98` reviews exact bytes and complete retained-predicate results.
Required matrix: prefix/infix NOT LIKE equivalence and precedence; forbidden
NOT operands/forms/trailing tokens/depth/size; every actual retained CHECK;
old null installed_capture accepted **only** for the exact failed case;
wrong evidence/attempt/permit/run/workflow/operator/inode/window; missing/
forged/mismatched report/declaration; altered full extension column, either
manifest/source delta/helper/SQL slice/registry/trigger/Q12b; fresh A/B or
retained drift; insufficient visibility; cancellation/closure/fsync/process
death and single-use exhaustion. End-to-end mocks must traverse corrected
inspect→validate→human receipt→publish→inspect with old install still failed,
and reject mixed old/new fingerprints at every boundary. Prove no DDL/native
write/COMMIT in recovery inspection and no fixture substitution for SQL rows.
Run the plan's exact offline commands from this worktree root with existing
dependencies, zero network/credentials; report actual results, not prior counts.
No test or live success is asserted here. Independent contract/source/test/docs
and exact-target operation gates precede any later execution under the existing
bounded user authorization; no new blanket approval or repeated general
consent is inferred.

**HANDOFF — Planner:** independently review this recovery amendment and the
matching ADR 0012 exception before Backend resumes. Architect approved only
your recovery plan; author has not reviewed this contract.

**Historical HANDOFF — Planner:** independently review §19.9 and the matching ADR 0012
amendment. Plan disposition above reviews only your plan. Backend owns source,
UnitTester independently owns tests, CodeReviewer owns source/SQL/test review;
later DocsWriter/Architect and authorized operator/independent verifier own
their distinct gates. HOLD remains permanently explicit in this scope.
