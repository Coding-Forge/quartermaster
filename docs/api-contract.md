# Ontology SQL API contract and workspace impacts (S4)

**Date:** 2026-12-13
**Status:** S4 proposal independently APPROVED by Backend, Frontend and
Planner, per supplied final dispositions in `docs/plan.md`. Bounded I3
additions in §12 are Architect-authored and await independent review.
No authenticated route implementation, deployment or self-review is claimed.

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
