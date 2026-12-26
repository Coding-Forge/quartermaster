# Ontology catalog contracts

## Source-backed managed records — default off

**2026-12-18 runtime checkpoint:** Code Reviewer `c7` approved the implemented
default-off startup/dependency composition and dedicated image/context source.
Focused runtime/infra/Bicep checks and the final workflow guard passed, per the
supplied handoff. **Actual Docker execution remains pending**; Docker was
unavailable locally. The earlier six-job ontology CI success for the managed
factory does not establish a pass for the new image job. Architect2c independently
reviews this documentation before commit. No managed migration, business import,
grants, drop, deployment, connected live UI or qualified authority is claimed.
Existing fixture/local, cloud-pilot and hosted paths do not automatically select
this runtime. Historical checkpoints below do not qualify it.

### Source coverage and authored preparation

The supplied source verification covers **123 existing synthetic rows across
16 configured SQL objects: 71 Silver and 52 Gold**, with fixed source snapshot
**2026-12-01**. Authored preparation yields **59 entities, 12 relationships and
52 evidence records**; this is not a target readback or a completed import.
Gold values are retained, not recalculated, and no downstream business rows or
joins are invented. The four Supplier `RiskScore` values preserve independently
captured native binary64 fidelity as typed `float64` bits, not decimal
reconstruction or a newly calculated score.

SQL object verification does **not** establish physical Fabric item kind:
Warehouse versus Lakehouse remains **`UNKNOWN`, verified false**
(`physical_item_type_verified: false`). Complete dual-item coverage is not
claimed. The one-row Explore view is excluded: classification, lineage and keys
remain unresolved. There is no inferred `PartId = PartNumber`. Eight scalar-array
references in `qm_gold_exposure_evidence.OpenPOEvidenceIds` remain unresolved as
managed links; retaining their source values does not resolve them.

`SourceCatalogArtifact` / `SourceCatalogImportReceipt` already existed and are
protected. Their metadata is not proof of this business-record import.
Initial managed history is **baseline-only**, not reconstructed earlier history;
sequential captures are not an atomic source snapshot. Source dates, capture
times and recorded/import times remain distinct.

### Implemented factory, native composition and packaging

| Surface | Actual contract |
|---|---|
| `api.managed.create_managed_router()` | Empty without explicit dependencies; separate `/ontology/v1` router, mode `source-backed-managed`, wire contract `ontology-managed-records-v1`. |
| `api.managed_app.create_app()` | Requires `ManagedComposition` and `ManagedHttpDependencies`; no-argument construction fails `managed-composition-disabled`. Verifies and preloads pinned asset bytes before listening; requests do not reread or adopt filesystem edits. |
| `managed_startup.py`, `managed_bootstrap.py`, `managed_settings.py`, `managed_runtime.py` | Supported default-off entry, closed bootstrap/settings and concrete management dependency composition; no SQL or authority operation at startup. |
| `managed_materials.py`, `managed_policy.py` | Exact-version Government Blob acquisition into process-owned sealed materials and concrete current, closure-complete data policy; not witness custody or permission grants. |
| `managed_composition.NativeManagedRequests` | Reuses Government JWT verification, ignores pilot workflow roles, requires independently qualified current data admission and constructs request-local native stores. |
| `managed_composition.native_operator_store()` | Separate explicitly supplied human/certificate operator binding, import only; no HTTP initialization/import, CLI-token fallback or management-caller reuse. |
| `managed_composition.native_witness_coordinator()` | Explicit extension of an existing compatible independently qualified AF2 established provider. Does not create genesis, start the provider, install schema or adopt a generation. The AF2 app must explicitly receive the coordinator and `enabled=True`. |
| `managed_composition.native_operator_worker_app()` | Private operator-worker status composition over the same live worker registry; not an import/bootstrap HTTP service or listener launcher. |
| `managed_packaging.measure_packaged_artifacts()` / `require_packaged_artifacts()` | Fixed source/dependency inventory and four independently retained group pins: extension reader, coordinator, target verifier and native transport. Measurements do not approve themselves. |

**Startup/image implementation now exists; acceptance is pending.**
The dedicated image command is `python ontology/managed_startup.py`, with
working directory `/app`, UID/GID `10001:10001`, one worker and container port
8000. This is not a new option on the hosted/pilot launchers; they cannot serve
the managed factory through configuration alone. `managed_packaging` still
measures artifacts, not an executable launcher.

The only platform bootstrap settings are `ONTOLOGY_MANAGED_ENABLED` (exact
`true`/`false`, default `false`) and `ONTOLOGY_MANAGED_BOOTSTRAP` (closed nonsecret
JSON matching `managed_bootstrap.Bootstrap`). Disabled startup exits 0 without
parsing bootstrap, acquiring credentials or opening a listener. Enabled startup
requires an independently approved bundle URL/version/SHA-256/length,
allowlisted Government storage accounts, the client ID of an already-attached
user-assigned managed identity, connection/transfer limits and clock bounds.
It fetches only the exact Blob version at `*.blob.core.usgovcloudapi.net`,
with no redirects, retries, environment proxy or latest-version fallback.
The Blob transfer's total deadline includes DNS, TLS, headers and body;
uncancellable DNS uses one non-joining daemon worker whose late result is
discarded. Refresh has explicit lifecycle/closure handling. Materials are
sealed process-owned file descriptors, not extracted paths or a disk cache.

The acquired settings/policy/binding/qualification/materials must match the
generation, packaging pins, image build, wire fingerprint and asset manifest.
Version-pinned Government Key Vault references supply delegation/cursor/TLS
materials; managed identity acquires protected materials, **never Fabric SQL**.
Transport supports qualified `direct-https` and `appservice-proxy` profiles;
proxy CIDRs/forwarded-header rules are explicit, not Uvicorn proxy-header trust.
Startup failure reports only `managed-startup-failed`, exit 1.

`managed/Dockerfile` and `managed/context.py` implement the dedicated Linux
amd64 nonroot image and allowlisted context, separate from the pilot image.
The context tool does not build/publish/deploy. Image inputs require independently
reviewed base-image digests, native Driver 18 hash, package versions and current
build/contract/asset pins. The workflow's inputs are **development inputs, not a
release or live qualification**; direct package pins do not freeze rolling APT
indexes/transitive dependencies. Image build/start and its four explicit
test selectors still require actual CI execution.

Packaging declares management extra `cloud-pilot` and witness extras
`authority-foundation` / `authority-runtime`. Native Driver 18, trusted Government
TLS roots, protected profiles, per-operation/principal qualification, bounded
clock, worker registry, cursor protection, custody and approvals are additional
prerequisites. There is no reuse or modification of the pilot runtime image.
Management receives its delegation certificate, **not witness custody**.
Hosted SQL uses the validated caller's certificate-backed Government OBO;
operator import also has its own explicit certificate-backed binding. Neither
has managed-identity, service-principal or Azure CLI SQL fallback.

The store checks current data admission and authority before and after reads.
Program/shared-object rules, historical revisions, endpoints and evidence inputs
belong to the disclosure closure; missing rules fail closed, not field-redacted
partial records. Pagination is bounded (default 50, maximum 100), with opaque
subject/admission/selection/checkpoint-bound cursors; use `limit` or `cursor`,
never both. Continuations forward the original checkpoint to both current policy
and witness admission; a cursor cannot bypass history scope. Browsing does not
grant data access.

### Managed HTTP surface and synthetic examples

This implemented subset is narrower than the proposed broader
[SQL API contract](../docs/api-contract.md); its distinct mode/envelope is not
that proposal's marker, the local API or `/ontology-pilot/v1`.

| Method and path under `/ontology/v1` | Purpose |
|---|---|
| `GET /web-config` | Protected-transport Government sign-in configuration; no bearer required by this route. |
| `GET /capabilities`, `GET /catalog-schema` | Authenticated current capabilities and catalog JSON Schema/hash. |
| `GET /catalogs/{id}/versions` | Bounded admitted versions. |
| `GET /catalogs/{id}/versions/{version}` | Current catalog, or explicit `revision`. |
| `GET /catalogs/{id}/versions/{version}/records` | Explicit `dataset_id`; optional `kind`, `definition_id`, paging. |
| `GET /records/{uid}` | Explicit `dataset_id`; optional exact `revision`. |
| `GET /catalogs/{id}/versions/{version}/history`, `GET /records/{uid}/history` | Bounded history; record history also requires `dataset_id`. |
| `PUT /catalogs/{id}/versions/{version}` | Save draft with expected revision/source-manifest hash and full catalog. |
| `POST /catalogs/{id}/versions` | Copy an admitted source version to an unused version, with expected source revision/manifest hash. |
| `GET /requests/{uuid}` | Current scoped mutation status; not a replay command. |

All routes enforce the injected protected transport policy. Except `web-config`,
they require one bearer header; asserted identity/mock headers are rejected.
PUT/POST require JSON and one UUID `Idempotency-Key`. Responses carry
`Cache-Control: no-store`, `X-Ontology-Contract`, `X-Ontology-Mode` and
`X-Request-ID`. The body contains `mode`, `contract`, `request_id` and either
`data` or `error`.

Illustrative messages only, **not commands or a live address**. IDs, version and
hash below are synthetic placeholders; actual pins must come from admitted
read results. For an otherwise authenticated/admitted request missing a dataset:

```http
GET /ontology/v1/catalogs/synthetic-catalog/versions/0.1.0/records
Authorization: Bearer <synthetic-placeholder>
```

```json
{
  "mode": "source-backed-managed",
  "contract": "ontology-managed-records-v1",
  "request_id": "00000000-0000-4000-8000-000000000001",
  "error": {"code": "dataset-selection-required", "outcome": "read", "issues": [], "conflict": null}
}
```

That selector failure is HTTP **422**. A copy request has this separate strict
shape (success is HTTP **201**, with a `CatalogRecord` in `data`):

```http
POST /ontology/v1/catalogs/synthetic-catalog/versions
Authorization: Bearer <synthetic-placeholder>
Content-Type: application/json
Idempotency-Key: 00000000-0000-4000-8000-000000000002

{
  "source_catalog_id": "synthetic-catalog",
  "source_version": "0.1.0",
  "expected_source_revision": 1,
  "expected_source_manifest_hash": "1111111111111111111111111111111111111111111111111111111111111111",
  "catalog_version": "0.2.0",
  "name": "Synthetic draft copy",
  "description": "Synthetic metadata-only example",
  "change_summary": "Copy admitted definitions"
}
```

If acknowledgment is uncertain, freeze mutations and inspect that exact UUID:

```http
GET /ontology/v1/requests/00000000-0000-4000-8000-000000000002
Authorization: Bearer <synthetic-placeholder>
```

Synthetic HTTP **200** example:

```json
{
  "mode": "source-backed-managed",
  "contract": "ontology-managed-records-v1",
  "request_id": "00000000-0000-4000-8000-000000000003",
  "data": {
    "request_uuid": "00000000-0000-4000-8000-000000000002",
    "status": "committed",
    "operation": "ontology.copy-catalog-version",
    "result": {"catalog_id": "synthetic-catalog", "catalog_version": "0.2.0", "revision": 1},
    "authority_reference": "synthetic-authority-reference"
  }
}
```

`pending`/`unknown` retain the fence; only an authoritative committed result or
confirmed abort resolves it. Missing receipt, connection closure or sign-out is
not proof of abort. No automatic retry follows an uncertain mutation.

### Managed UI and schema boundary

The separate `web/src/managed/` workspace implements explicit catalog/version,
source and dataset selection; Definitions, Records, Evidence and History;
read-only diagrams; typed keys/properties; exact-revision endpoints/evidence;
coverage, reconciliation and provenance; and form-based draft edit/copy.
Historical inspection is not editable. Conflicts preserve local inputs until
explicit discard/reload; uncertain writes freeze mutations and expose scoped
status checking. Session/access changes clear stale content and inputs.
Saving definitions does not import or repopulate records. Publication,
assignments, consumer execution, chat and MCP are not enabled capabilities.

`npm --prefix ontology/web run build:managed` is the package build surface, not
a server. It requires a fresh operator-selected `ONTOLOGY_MANAGED_BUILD_ID`
and the reviewed backend's `ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT`; it writes
ignored `web/dist-managed/managed-build.json` with asset hashes. The factory
requires the exact manifest SHA-256, build ID and wire fingerprint plus
`factory_id: ontology.api.managed_app.create_app`. It checks bytes, not just
filenames; no hardcoded historical build/hash is a current pin. See the numbered
[offline validation procedure](../docs/testing-and-validation.md#managed-business-records--supplied-validation).
There is no managed `serve` script; the dedicated startup above is implemented,
but no customer/live deployment or full browser acceptance is established.

Physical schema version **`ontology-managed-records-3`** retains **23 managed
tables plus 2 protected SourceCatalog tables = 25** after separately approved
Demo cleanup. `0006_managed_*.sql` precedes guarded empty-v2 retirement `0007`;
the eight retired tables are `GroupHistory`, `BindingRevision`,
`ExecutionBinding`, `AssignmentRevision`, `UseCase`, `ReleaseSource`, `Release`
and `CalculationRun`. Retained release/calculation references are NULL-only;
unsupported publication/consumer capabilities fail closed.
`0008` is a separate exact-seven Demo archive/approval/recovery-qualified cleanup,
never a startup drop. Retirement and cleanup precede first initialization/import.
The supplied current target remains **38 tables / 13 existing rows**, including
the protected SourceCatalog pair at **1 + 1 rows** and **all seven Demo tables**.
The 25-table inventory is a guarded future outcome, not the current database.
The reviewed `0007` correction admits only legitimate enabled/trusted owned
CHECK-column dependencies; eight existing tests passed, not native DDL
qualification/execution. Runnable maintenance tooling under development is
unreviewed and excluded from this checkpoint; it is not an available operator
capability.
Fresh post-cleanup baselines and separate initialization/import approvals are
required; the first initialization and import share one guarded transaction,
not a standalone bootstrap. See the [ordered operational hold](../docs/customer-deployment.md#managed-business-records--operational-hold).
Identity/target, AF2 custody/recovery and initialization/import qualification
remain separate gates. Successful managed mutations, AF2-confirmed abort
acknowledgment, full browser acceptance and customer concurrency are not
established by this runtime checkpoint; concurrency is operator backlog.

## Source-derived catalog slice — 2026-12-18

**Code-only approval:** supplied CodeReviewer `aae0e4bd` approval; independent
executor `6e624c98` reports scoped offline checks **PASS**, not live qualification. This separate,
default-off capability does not replace the isolated fixture workspace below.
The path is **actual source → definitions/mappings in `ontology_i2` → hosted
question/UI**, with business rows read from the source, not replicated.
It does not initialize core mock six-record data, overwrite `Demo*` content,
publish a catalog or implement an approval service.

`source_catalog_import.build_source_artifact()` accepts only three exact
SHA-256-bound observed capture byte streams and explicit `SourceCatalogBuildConfig`
metadata. There is no artifact-builder CLI, capture discovery or latest-file
fallback. The portable curated observation is
[`contracts/fixtures/source-derived-observation.json`](contracts/fixtures/source-derived-observation.json);
its observed timestamps and original capture hashes are provenance, not hosted
authorization evidence. Private capture contents are not documented here.

The first slice maps Supplier, Part and Program, with `supplies`/`requires`
relationships, from the **same recorded Supplier–Part–Program row** in
`dbo.qm_gold_exposure_evidence`: fixed snapshot `2026-12-01`, dataset
`quartermaster-starter-v1`, calculation `direct-dependency-v1`. These are scoped
projection identities, not global SQL keys. There is no Warehouse join, broad
discovery, inferred unit, alternate availability, readiness or schedule-slip
calculation. Identical projections collapse; conflicts reject the batch.

The embedded catalog stays **DRAFT**, with review/publication fields unset.
The separate hosted reader requires operator admission and an exact artifact/
registry/admission pin; it cannot bypass the existing published-document reader.
See the [hosted configuration and API](../foundry/service/README.md#source-derived-catalog-runtime--default-off).

### Artifact retention and operator import

`migrations/0005_source_catalog.sql` adds only
`ontology_i2.SourceCatalogArtifact` and `ontology_i2.SourceCatalogImportReceipt`,
plus their append-only UPDATE/DELETE triggers. It assumes the schema exists.
There are **four `GO`-separated batches**, each CREATE TRIGGER in its own batch.
`adapters.source_catalog_odbc.source_catalog_migration_batches()` only returns
these four strings; it does not execute them. Neither the importer nor startup
installs schema, grants permissions or activates anything.

Artifacts use sorted-key compact UTF-8 JSON, literal Unicode, retained array
order and **no trailing newline**, capped at 65,536 bytes; SHA-256 binds these
canonical bytes. Artifact ID/version is immutable. A confirmed import retains
artifact and canonical receipt atomically; the receipt records request UUID,
artifact identity/hash, UTC import time and the operator approval reference
(a recorded reference, not authenticated approval).

Exact repeated imports return the original receipt, not a second receipt.
Reusing a request UUID with changed bytes **or changed operator reference**
conflicts; changed content at an existing ID/version conflicts. A new UUID for
already-retained identical content returns the original receipt. No automatic
retry follows conflict, deadlock or failure.

`operator_source_catalog_import.py` is an explicit import-only CLI, using the
existing checked **AzureUSGovernment human CLI identity**, not hosted OBO or an
authentication proof for hosted users. The optional `sql-preflight` dependencies
and native Driver 18 must already be installed before an approved live attempt.
For protected config, exact flags, approval gates and unknown-commit handling,
see the [operational runbook](../docs/customer-deployment.md#source-catalog-operations--approval-gated).
Validation status and prepared offline commands are recorded
[separately](../docs/testing-and-validation.md#source-catalog-integration--validation-record).

The default isolated local workspace starts with a JSON contract and a synthetic draft
catalog, plus a deterministic offline dependency proof. It does not change the
hosted Quartermaster API, create a Fabric database or call a model.
The default commands remain fixture-only. An optional SQL
adapter is implemented and tested with mocks, but has no live entry point.
A local SQLite-backed publication prototype exercises the lifecycle using mock
actors; it is not an authenticated publication service or the planned Fabric
SQL catalog.
An optional local FastAPI wrapper exposes that prototype using explicit test
identities and loopback-only requests. It is separate from the deployed app.
An optional React/TypeScript/Vite workspace now adds browsing, a read-only
React Flow diagram, form-based draft authoring, separate ontology creation and
lifecycle controls over that same local API. Use-case pins can also drive the
fixed synthetic dependency question in that workspace; this is not live agent
routing or a live Fabric query. A separate tool walkthrough exposes explicit
source discovery, semantic inspection and plan review/execution.
An offline injectable planning contract now tests bounded source selection and
plan proposals with mocked responses; it has no model client or UI/API entry point.
The separate default-off mock planning workspace uses deterministic responses.
An optional Government SDK transport is mock-verified only and remains unwired
from every runtime entry point; no live inference has been qualified or performed.
Its governed library wrapper now reuses the same async planning core as the mock
workspace, with the complete SDK path tested using mocked clients and credentials.
The merged I1 offline operational core adds a proposed synthetic row contract
and injectable revision/history library. I2, merged in PR #54, adds a disabled SQL
repository/history library, authored schema artifacts and pure offline checks;
neither slice has startup or runtime wiring or real SQL qualification.
I3, merged in PR #55, adds disabled, injectable authenticated read-boundary
contracts and an ephemeral mock HTTP harness, not available application routes
or actual authentication/storage integration.
I4, merged in PR #56, adds a separate default-off **INTERNAL Python library** for
registered synthetic Supplier→Part→Program execution over injected I2-shaped
SQL collaborators. It has no SQL driver, network, identity integration or
runtime entry point and does not replace the fixture tools or Gold adapter.
The user-authorized I5 web slice adds a separate, explicit offline fixture
entry for read-only initialization, admitted selection and current/history/
provenance inspection. It is not a production authenticated client and does
not execute I4 or activate I3.
The mock-only SQL validation harness adds a separate, default-off INTERNAL
library composing existing I2 methods with explicitly injected synthetic
collaborators. Its 24 serial cases observe modeled state, not physical SQL.
A separate default-off preparation library now binds an exact eight-case
request, mock preparation admission and supplied evidence; it never runs cases
or completes SQL integration.
A separate default-off, local-only Government SQL reader has a dedicated
source-only profile and bounded `SalesLT` metadata capture command. Its
configuration, operator flow and limits are documented below. The source-capture
command was attempted after code review and returned
`SOURCE_ENDPOINT_BINDING_ABSENT` before CLI token acquisition, ODBC, metadata
queries or capture. No source metadata was read and no capture was created.
Offline tests are not live-source qualification.
A separate default-off [operator metadata preflight](#operator-sql-metadata-preflight)
provides a narrowly scoped live-capable CLI. Its tests use mocked identity and
ODBC only; it is not wired into the local workspace or hosted application.
A separate default-off [operator initialization tool](#operator-schema-initialization-tool)
now implements fixed-artifact reads/DDL with a real ctypes connector. Its
separately approved schema-only attempt on 2026-12-15 UTC confirmed all 38 DDL
statements and captured verification. **Historical 2026-12-15 initialization
checkpoint:** the empty 29-table `ontology_i2` schema was independently
reconciled as **VERIFIED_INERT_SHELL**, with no content, grants or runtime
activation at that checkpoint. That state is superseded by the later accepted
current-state reconciliation: 33 tables with the populated demo extension
(1/2/1/6), while the original 29 remain empty/inactive. This later reconciliation
is historical evidence, not a read performed by the new consumer.
See the [execution and reconciliation evidence](../docs/testing-and-validation.md#fabric-schema-initialization-evidence).

See the [progress and roadmap](../docs/ontology-roadmap.md) for completed
milestones, remaining work and the proposed approval sequence.

**2026-12-16 read-consumer update:** a separate, implemented default-off
[current-state demo reader](#isolated-read-only-fabric-demo-consumer) now has a
live-capable library/CLI. Its approval and tests are **offline only**;
**no live reader result accepted or qualified**. Three older attempts were
rejected; a later correctly staged precapture attempt passed transaction checks
but failed receipt acquisition. The current binary-descriptor correction has
not been run live. This does not change the default
fixture workspace or qualify the older delegated SQL adapter.

## Bounded synthetic Fabric publication

**2026-12-17 — parser recovery approved offline; fresh live inspection not executed.**
`operator_demo_publication.py` provides six closed modes:
`validate-artifacts`, `install`, `inspect-install`, `validate-current`,
`publish`, `inspect-release`. This is separate from the SQLite mock lifecycle,
the held population workflow and every hosted/local API or UI. There is no new
HTTP endpoint, consumer assignment or native Fabric IQ activation.

The user authorized a fresh, bounded synthetic release of current
`quartermaster-supply-chain@0.1.0`, despite historical HOLD. The extension adds
only `DemoPublicationExtension`, `DemoPublicationEvent`, `DemoPublishedCatalog`
and their three append-only triggers to the existing Fabric SQL database.
Event 1 validates current contents; events 2/3 record accepted review and
publication atomically with immutable release bytes. Six original records
are hash-bound, not copied. The held draft, original **1/2/1/6**, original
**29 empty/inactive tables**, ledger/evidence bytes and HOLD remain unchanged.
This is SQL DDL/data publication, not Azure infrastructure provisioning or
general I2 approval.

Follow the numbered [operator runbook](../docs/customer-deployment.md#bounded-synthetic-fabric-publication--operator-runbook)
for prerequisites, exact working directory, the recovery inspection sequence,
separate live gates and stop conditions. **Do not rerun install.** Before
validate-current reservation or credentials, the original human must separately
supply `InspectionCompletion` only after actually receiving successful
post-final-gate inspect-install return (CLI JSON and exit 0). After
validate-current, that human must
actually receive its successful **post-final-gate result and CLI exit 0**;
durable evidence alone cannot authorize publication. Independent technical
review and that human's explicit owner acceptance are separate requirements.
An AI must not manufacture the human completion attestation.

Exact input/candidate/hash contracts remain in
[API contract §19.9](../docs/api-contract.md#199-proposed--fresh-synthetic-publication-held-history-stays-held)
and [ADR 0012](../docs/adr/0012-isolated-i2-demo-population.md#fresh-synthetic-publication-amendment--2026-12-17);
their proposal/review headings retain specification history. Current supplied
source/test approval and **PASS** retained-capture offline validation are recorded in
[testing and validation](../docs/testing-and-validation.md#bounded-synthetic-fabric-publication--validation-status).
Same CodeReviewer **b98 FINAL OFFLINE ACCEPTANCE APPROVED** all nine source/test
artifacts. Independent runner **c98** reports **96 contract/custody PASS in
626.930s**, **3 operator PASS in 0.684s**, and **18 adapter PASS in 0.051s**:
**117 distinct cases across three separate runs**, not one combined run.
Both actual retained captures passed **20/20 predicates each** in **0.435206s**;
75 protected files remained unchanged.

The actual first install acknowledged **all seven autocommit submissions**;
two equal retained captures showed three new tables, three triggers and
extension/events/releases **1/0/0**. Nevertheless it **FAILED**, CLI exit **1**,
`partial-ddl`, `installed_capture:null`; its attempt remains consumed.
Reported cleanup completed, but did not undo autocommitted DDL. It is neither
verified installation nor publication. Original **1/2/1/6 DRAFT**, 29 empty
tables, 33 original files and **HOLD** remain unchanged.

The finite parser now accepts SQL Server's normalized prefix `NOT column LIKE
literal` only as the supported `NOT LIKE` predicate; it is not general NOT
support. Read-only recovery binds the original failed permit/attempt/evidence
and entire immutable extension row to reviewed corrected runtime through a
closed compatibility declaration/report. The new
`0004_i2_demo_publication_reader_v2.manifest.json` is a reader fingerprint,
not new DDL; original SQL, manifest and query registry are preserved.
No DDL retry, old-row rewrite or automatic progression is authorized.
Fresh live recovery inspection, validate-current and publication remain
**not executed** at this checkpoint.
No live command was run to author these docs. Architect accuracy review is pending.

## Isolated read-only Fabric demo consumer

**Offline-preparation checkpoint — 2026-12-17 (supplied hand-off):**
RP1 Architect approved the plan before artifact authoring; RP4 independent
Unit Tester **PASS**, RP5 Architect **APPROVED**, and RP6 Code Reviewer
**APPROVED, no findings**, cover offline preparation only. The private
general-purpose source/preparation/evidence roots under the enclosing
`ontology/.local/` use suffix `20261217T132137Z-3f5118b79acc9051`.
The extraction contains **45 source files**, exact committed `33c2f30` bytes,
including all **17 runtime files** and the complete transitive artifact closure;
the preparation packet contains **14 files**, and the evidence directory is empty.
Packet manifest SHA-256:
`bc0f6251439ae0c729a6a9af6b628927d99591b8287e66aecf88a6848e0852a6`.

Verification was offline hash/custody/strict-configuration checking; the original
ledger is unchanged. No source behavior changes, new tests, native loading,
consumer invocation, network/cloud access, admission or approval window followed.
The candidate index remains **PENDING**; subsequent approvals are external records,
not rewrites of that snapshot. This is ready for **separately approved admission
preparation/live-read authorization**, not automatic execution.

**WRITE HOLD remains.** The **SQL_VARBINARY (-3)** reader is still unexecuted live.
Expected **1/2/1/6**, snapshot **2026-12-01**, quantity **2** are retained
expectations, not new observations; **never reimport**.
This documentation amendment awaits independent Architect review; the supplied
offline approvals do not approve this writing.

The approved isolated implementation follows
[API contract §19.8](../docs/api-contract.md#198-proposed--isolated-current-state-read-only-demo-consumer)
and [ADR 0012's read-consumer amendment](../docs/adr/0012-isolated-i2-demo-population.md#current-state-read-consumer-amendment--2026-12-16-planner-review-pending).
Their retained proposal/review headings are specification history, not live
execution evidence. Supplied Code Reviewer **41cacfaf APPROVED** the
Backend-authored source and independently UnitTester-authored tests, with no
findings, offline only. See the [scoped validation record](../docs/testing-and-validation.md#isolated-read-only-demo-consumer--offline-validation).
This documentation continuation awaits current independent Architect accuracy review.

**Repository delivery — 2026-12-17:** the supplied verified record confirms
[PR #96](https://github.com/Coding-Forge/quartermaster/pull/96) merged at
**02:42:24 UTC**, head `713dcca7497cc23a7caa109fc7b38b94fbd44110`,
merge `39018236c39ce1fa36c00ed0c6d48e4206a4186b`, preceded by
[PR #95](https://github.com/Coding-Forge/quartermaster/pull/95), merged as
`ea1d5ee`. This supersedes pending repository-publication status only.
PR #96 had **9 successful checks**; `authority-foundation` was **CANCELLED**,
not passed. GitHub recorded **no reviews**. The PR body reports independent
source/test/docs approvals; that report is not a recorded GitHub review or
evidence of any missing approval. Repository delivery is **not ontology
publication or live qualification**, and does not approve this continuation.
The next operation requires separate **exact-target/operator/current-byte
READ approval**, not another import; accepted synthetic counts **1/2/1/6**
and **WRITE HOLD** remain unchanged.

**Latest supplied checkpoint — binary descriptors:** same Code Reviewer
**193e3a57 APPROVED final source/tests**, including the contract-test follow-up,
per the final hand-off (superseding the plan's pending-review status).
The only three source changes are binary discriminators **-4 → -3**:
the adapter query registry, `ReadSession._cell` and the dependent
`demo_read.py::_typed_capture`. All five binary columns require exact
**SQL_VARBINARY (-3)**; **SQL_C_BINARY (-2)** remains the retrieval target,
not an accepted SQL descriptor. SQL_LONGVARBINARY (-4) and SQL_BINARY (-2)
remain rejected. Caps are unchanged: `raw_bytes=65536`,
`canonical_bytes=65536`, `manifest_bytes=131072`, `record_bytes=8192`,
`key_bytes=2048`. One-call bounded retrieval, exact metadata equality,
nonempty/hash/JSON validation and all nonbinary guards remain unchanged.

Microsoft's legacy SQL Server Native Client
[Data Type Usage](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-results/data-type-usage)
and [SQLDescribeCol](https://learn.microsoft.com/en-us/sql/relational-databases/native-client-odbc-api/sqldescribecol)
documentation maps `varbinary(max)` to SQL_VARBINARY. This is documented
legacy mapping, **not retained Driver 18 descriptor evidence** or proof of
the failed live read's cause.

The earlier typed state precapture remains: `@@TRANCOUNT` into
`@entry_count int` and `XACT_STATE()` into `@entry_state smallint` before
the DMV SELECT. The same
five columns/order and ODBC types remain: `transaction_count` INTEGER (4),
`transaction_state` SMALLINT (5), `lock_timeout_ms` INTEGER (4),
`implicit_transactions` INTEGER (4), `isolation_level` SMALLINT (5).
Strict idle **0/0**, active **1/1** and postrollback **0/0** checks remain;
idle **0/1** still refuses before BEGIN. Autocommit ON, timeout **15000**,
implicit **0**, isolation **4**, BEGIN/ROLLBACK, decoding/extra-result guards
and cleanup are unchanged.

The three older rejected attempts retained the **count=0/state=1 row
fingerprint**; no read was accepted. Observation timing remains a
**hypothesis, not a proven engine cause**. A later correctly staged precapture
attempt (`bd9b5377`) passed BEGIN/active checks, then failed `payload-invalid`
in `rows:DemoImportReceipt`; ROLLBACK, idle confirmation, close and worker
exit **0** were reported. The failing column/type was not retained and the
cause remains unproven. This was not a successful receipt/dependency read.

Supplied final independent offline results, not documentation-author execution:
**22 adapter tests PASS in 0.510s**, **33 contract tests PASS in 15.216s**;
two cleanup methods repeated five times each: **10 PASS in 14.849s**;
**Ruff on four scoped Python files and diff check PASS**. Intermediate issues
were corrected: the missing dependent typed-capture alignment, a new-test
fixture/lint issue and a prior flaky assertion of callback completion order.
The latter now observes dispatch synchronously with controlled callback
timings in tests only; **production cleanup is unchanged**.
Review binds the final source/tests, not future edits or live behavior.
Current source fingerprints changed despite unchanged SQL; fresh binding of
the final source/query fingerprints is required. Old permits are **not reusable**;
historical evidence and consumed admissions remain unchanged. No live retry,
execution, dependency/UI/API/migration qualification or WRITE HOLD clearance
follows. Architect reviews this documentation separately.

| Implemented file | Responsibility |
|---|---|
| `demo_read.py` | Strict inputs/admission, read-only historical-ledger exclusion, supervised acquisition, SQL-row validation, dependency projection and separate read evidence |
| `adapters/demo_read_odbc.py` | Immutable query registry, native ctypes decoder, two-pass read transaction and worker cleanup |
| `operator_demo_read.py` | Strict argument parsing and bounded redacted JSON output; no alternate modes |

This consumes only the accepted custom SQL demo extension: **1
DemoExtension / 2 DemoImportReceipt / 1 draft DemoCatalog / 6 DemoRecord**.
It validates stored `quartermaster-supply-chain` draft `0.1.0`, source
`quartermaster-gold`, snapshot **2026-12-01**, complete keys, four endpoint
links and five evidence input links. The deterministic Supplier→Part←Program
result comes from returned SQL documents and links, with BOM quantity **2**.
Local artifacts and the accepted reconciliation are validation expectations,
never runtime rows or a fixture fallback. Source object names are inert
provenance, not instructions to query Gold.

**WRITE HOLD remains.** Instances' historical proof is zero-byte, terminal
absent, cause unknown and historical session closure unproven. This reader
does not repair that proof, append to historical custody, clear a latch,
publish the draft or make ordinary instances `verify` succeed. Original 29
tables/readers remain unchanged and inert; original-table checks use only
bounded emptiness queries. Witness remains deferred. There is no hosted,
UI, HTTP, model, Fabric IQ, MCP or full governed I2 activation, Gold readiness,
schedule-impact calculation or source-history claim.

### Entry points and result shapes

Library signature:

```text
consume(*, enabled=False, config_path=None, admission_path=None,
        cli_runner=None, session_factory=None) -> DemoReadOutcome
```

`enabled=False` returns `disabled` without file/identity/driver/network work.
Enabled paths must be normalized absolute strings. Injection collaborators
are Python test seams, not CLI/config transport choices. Both enabled entry
points use the supervised worker; there is no in-process live shortcut.
`project_dependency(ValidatedSqlCapture)` is a pure projection, not admission
or evidence of a successful read.

The CLI accepts exactly `--allow-demo-read --config ABSOLUTE_FILE --admission
ABSOLUTE_FILE`, each once. No opt-in means `disabled` even with malformed
arguments. With opt-in, unknown/duplicate/abbreviated options, missing values
or non-normalized/nonabsolute paths return `rejected` / `request-invalid`
before file access. There is no `--help` mode, supplier/question, SQL, manifest,
target, limit, output-path or retry switch.

`DemoReadOutcome.to_dict()` is the **private** library envelope:
`mode`, `outcome`, `run_id`, `code`, `dependency`, `provenance`,
`evidence_sha256`, `limitations`. Outcomes are `disabled`, `rejected`,
`read-failed` or `consumed-current-state-only`; every failure has null
dependency/provenance. Pre-reservation rejection has null run ID.
On success the dependency is:

```json
{
  "supplier_id": "DEMO-SUP-001",
  "part_number": "DEMO-PART-001",
  "program_id": "DEMO-PROG-001",
  "bom_id": "DEMO-BOM-001",
  "bom_quantity": 2,
  "sole_source": true,
  "as_of_date": "2026-12-01"
}
```

Private provenance retains extension/catalog/version/draft/source identity;
raw/canonical catalog, schema and validator hashes; two ordered receipts
(checkpoint, import/run IDs, UTC, manifest/payload/catalog hashes, row count);
six ordered record/key hashes; endpoint/evidence link counts; dataset
`quartermaster-starter-v1`, calculation `direct-dependency-v1`; and
projection/full-demo-row/baseline hashes. Do not log `to_dict()` or provenance.

The CLI prints only one ≤4 KiB JSON object. The following is an
**illustrative success shape, not an observed result**; bracketed values are
nonoperational placeholders, not actual UUID/hash values:

```json
{
  "mode": "i2-demo-current-state-read",
  "outcome": "consumed-current-state-only",
  "run_id": "<private-run-uuid>",
  "code": null,
  "evidence_sha256": "<private-evidence-sha256>",
  "limitations": [
    "synthetic-current-state-only",
    "one-synthetic-group-only",
    "draft-not-publication-or-authority",
    "not-gold-readiness",
    "no-schedule-impact",
    "no-source-history",
    "instances-historical-proof-missing",
    "historical-session-closure-unproven",
    "write-hold-remains"
  ],
  "counts": {
    "DemoExtension": 1,
    "DemoImportReceipt": 2,
    "DemoCatalog": 1,
    "DemoRecord": 6
  },
  "snapshot": "2026-12-01",
  "quantity": 2
}
```

On non-success `counts={}`, `snapshot=null`, `quantity=null`; limitations
remain. Exit **0 only** for complete `consumed-current-state-only` with durable
evidence and confirmed cleanup; **1 for all other outcomes**, including
intentional disabled/rejected checks. No raw rows, private paths, endpoints,
principal, SQL or exceptions are printed.

### Protected configuration and admission

These are field inventories, **not permission/admission templates**. All
objects reject extra/missing fields and coercion. `Ref` means exactly
`{path, sha256}`, hashing raw protected file bytes. Hashes are lowercase 64-hex;
UUIDs canonical lowercase; UTC uses six fractional digits and `Z`;
references are 1–128 printable ASCII characters.

| Object / maximum input size | Exact fields |
|---|---|
| Read config / 16 KiB | `format="i2-demo-read-config-v1"`, `population_config: Ref`, `baseline: Ref`, `evidence_directory` |
| Baseline / 32 KiB | `format="i2-demo-current-state-baseline-v1"`, `population_config_sha256`, `target_evidence_sha256`, `reconciliation: Ref`, `reconciliation_review_reference`, `historical_ledger`, `schema_sha256`, `projection_sha256`, `demo_rows_sha256`, `historical_write_evidence="instances-proof-missing-terminal-absent"`, `historical_session_closure="unproven"`, `write_hold=true` |
| Baseline `historical_ledger` | `path`, `ledger_id`, `genesis_sha256`, `size_bytes`, `file_sha256` |
| Read admission / 16 KiB | `format="i2-demo-read-admission-v1"`, `purpose="current-state-demo-read-only"`, `admission_id`, `run_id`, `config_sha256`, `baseline_sha256`, `query_set_sha256`, `reader_source_sha256`, `expected_operator_oid`, `not_before_utc`, `expires_utc`, `max_attempts=1`, `approval_reference` |

The referenced unchanged population config has exactly `profile`,
`expected_tenant_id`, `expected_subscription_id`, `expected_operator_oid`,
`expected_sql_principal`, `target_evidence_path`, `target_evidence_sha256`,
`ledger_path`, `ledger_id`, `ledger_genesis_sha256`. Profile has exactly
`host`, `database`, `authority`, `scope`, `encrypt`,
`trust_server_certificate`, `hostname_validation`. It must equal the
owner-approved target anchor: the single physical Government host/database,
`login.microsoftonline.us`, SQL audience `https://database.usgovcloudapi.net/`,
encryption/hostname validation on and trust-server-certificate off.
Workspace `ontology` and display database `ontology_catalog` are not sufficient
connection coordinates. Existing target-anchor fields/protection remain as
described in the population runbook below; no historical dates are rewritten.

Inputs/evidence belong only under the checkout's or enclosing shared ignored
`ontology/.local/` roots, with owner-only **0700** directories and **0600**
regular single-link files, no symlink traversal. Referenced reconciliation
is ≤2 MiB; historical ledger 1..8 MiB. The target owner and independent
reconciliation reviewer endorse baseline hashes from the already accepted
durable report, never this consumer's fresh output. Full demo-row hashing
includes dynamic IDs/times/receipt bytes; it is not historical dispatch proof.

Admission binds actual final reader/helper source-map and query-registry
fingerprints, raw config/baseline, operator and a positive **≤30-minute**
window with the **180-second** invocation budget remaining at entry/reservation.
It must be newly endorsed for the final source bytes, including the final
binary-descriptor correction; an earlier source fingerprint is not reusable. The old
schema-change window is historical context, not current read approval.
These are private human trust bindings, not signed authorization or SQL grants.

The reader locks the original ledger inode exclusively/nonblocking while
opening it **read-only**, checking whole-file hash/genesis/chain and rechecking
identity/hash before return. It never instantiates the population ledger or
reserves a write permit. The sole local writes are separate new
`<admission_id>.attempt` and `<admission_id>.evidence.json` files in the one
pre-established evidence directory. Reservation is durable before identity;
IDs are single-use even after failure/death. Never delete/reset/refund/resume,
move directories to replenish attempts or overwrite partial evidence.
Directory scanning is capped at 1024 entries/1 MiB attempt headers; evidence
at 2 MiB. Exhaustion/unknown entries stop, not automatic rotation.

### Numbered operator runbook: offline checks versus gated live READ

**Do not execute a live read now.** For every step the explicit working
directory is the deliberately nonoperational absolute placeholder
`/ABSOLUTE/PATH/TO/REVIEWED-CHECKOUT`. As a prerequisite, replace this placeholder
with your absolute checkout root in both the working-directory declaration and
the `cd` command below before using the offline steps.
For offline checks, use the reviewed `fix/demo-read-binary-descriptors`
worktree. **For any separately authorized live invocation, use only a directly
staged archive of the exact reviewed bytes under the enclosing
`ontology/.local/`, not the nested Git worktree
`ontology/.local/worktrees/demo-read-binary-descriptors`.** Select that staged
root as the live cwd and bind fresh admission to its final fingerprints;
staging does not authorize execution or permit reuse.
These instructions were not executed by the documentation author.

1. **Prepare the offline boundary.** Use Linux, Python **3.13**, uv and the
   preprovisioned locked isolated ontology environment; do not migrate the
   root `.venv`. The network-blocked mock suites need no signed-in identity,
   SQL rights or installed native driver. For the adapter command below the
   existing `sql-preflight` extra must already be available. Dependency
   downloads/system installs require separate preparation approval and are
   not part of this runbook. Establish the cwd explicitly:

   ```bash
   cd /ABSOLUTE/PATH/TO/REVIEWED-CHECKOUT
   ```

   Expect the reviewed checkout. Stop on missing prerequisites; report only
   the missing prerequisite, never private environment/config contents.
2. **Check the inert CLI, offline, with no private files.** From that cwd:

   ```bash
   uv run --project ontology --locked --no-sync python ontology/operator_demo_read.py
   uv run --project ontology --locked --no-sync python ontology/operator_demo_read.py --allow-demo-read
   ```

   Expect exit **1** for each: first `disabled` / `disabled`, second
   `rejected` / `request-invalid`, both with null run/evidence hash, empty
   counts, null snapshot/quantity and all limitations. Neither command
   admits identity/driver/network access. If different, stop and report
   command, exit status and redacted fixed outcome/code.
3. **Reproduce focused mock checks only when requested.** From that cwd,
   with the preprovisioned dependencies and network/identity/SQL mocked:

   ```bash
   uv run --project ontology --locked --no-sync python ontology/contracts/validate.py
   uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_demo_read.py'
   uv run --project ontology --locked --no-sync --extra sql-preflight python -m unittest discover -s ontology/adapters -p 'test_demo_read_odbc.py'
   ```

   Expect schema/reference validation and passing focused suites (supplied
   latest checkpoint: **33 contracts + 22 adapters**). These are not
   driver/SQL qualification. On failure report actual counts, safe failing
   test IDs and fixed codes; redact synthetic token strings and all private
   paths/identifiers. Do not substitute live clients to resolve a mock failure.
4. **STOP at the separate live-read gate.** Only after independent source,
   test and documentation approval may the target owner approve the exact
   final config/baseline/source/query hashes, physical target, human operator,
   SQL principal, full query scope, finite window, target-wide exclusion and
   durable evidence destination. An independent evidence reviewer must be
   assigned. The reused native verifier requires already provisioned
   **CPython 3.13**, **little-endian glibc Linux on aarch64 or x86_64**,
   verified **Debian/Ubuntu unixODBC 2.3.12 with nonlegacy LP64 ABI**,
   Microsoft ODBC **Driver 18**, CA trust and Government connectivity, plus an
   already signed-in AzureUSGovernment human Azure CLI identity matching
   tenant/subscription/oid. Native ctypes is used; the locked `sql-preflight`
   extra is retained, **not a pyodbc fallback**. Require database
   `VIEW DEFINITION`, exact principal/database/collation, schema owner `dbo`,
   full schema visibility and existing SELECT on all 33 tables. No login,
   account/cloud switch, grants, provisioning, write rights or fallback
   identity is supplied by this procedure. Missing approval/rights means
   **live SQL read not run**; do not probe the target to fill gaps.
5. **Future approved invocation only—not a command to run now.** From the
   directly staged reviewed archive root described above, an authorized
   operator would use this exact command structure
   once, substituting only independently approved protected absolute paths.
   The placeholders below are deliberately nonoperational:

   ```text
   uv run --project ontology --locked --no-sync --extra sql-preflight python ontology/operator_demo_read.py --allow-demo-read --config <APPROVED_ABSOLUTE_READ_CONFIG> --admission <APPROVED_ABSOLUTE_READ_ADMISSION>
   ```

   The fixed registry performs session setup, SERIALIZABLE with autocommit
   ON, an idle probe, explicit BEGIN, active probe and two matching passes of
   identity/33 SELECT permissions/schema/original emptiness/demo counts and
   complete demo rows. It finishes with **ROLLBACK**, idle confirmation,
   handle cleanup and observed worker death—never COMMIT, DDL/DML, arbitrary
   SQL, post-rollback data reads, reconnect or retry. Limits include 512
   metadata rows per rowset, exact 1/2/1/6 demo bounds with overflow probes,
   512 KiB per capture pass, native statement 10s/lock 15s, transaction 60s,
   invocation 180s and cleanup 5s. Unsupported isolation/visibility or any
   mismatch stops without a result.
6. **Independent acceptance and failure reporting.** Expected future success
   is exit 0 and exactly the bounded summary shape above, plus private
   exclusively created/fsynced read evidence. The reviewer checks SQL-derived
   provenance, both passes, unchanged historical ledger, rollback/cleanup,
   evidence hash and limitations; summary counts alone are insufficient.
   No accepted live reader result is recorded; the three older attempts were
   rejected; the later staged precapture attempt failed receipt acquisition
   despite passing transaction/cleanup checks. The current binary correction
   has not been run live. On failure stop:
   report command with paths replaced by placeholders, UTC window, exit
   status, outcome/code and safe test IDs/counts only. Run/evidence IDs and
   hashes go only through the approved private evidence channel; never send
   raw JSON evidence, tokens, SQL diagnostics, principal/target identifiers
   or tracebacks to public issues. Preserve every attempt and historical
   file, including partial/zero-byte files. Do not rerun with new IDs to
   bypass a consumed attempt. Any new attempt needs separate review/admission.

#### Common failures and troubleshooting

| Fixed code(s) | Action; no automatic retry |
|---|---|
| `disabled`, `request-invalid` | Expected for step 2; otherwise check the exact three CLI switches and normalized absolute path syntax offline. Never print supplied paths. |
| `config-invalid`, `baseline-invalid`, `artifact-mismatch`, `approval-denied` | Stop for owner/reviewer comparison of strict fields, raw hashes, final source/query fingerprint and current window. Do not self-learn hashes from SQL, edit historical bindings or renew a reserved admission. |
| `custody-invalid`, `attempt-consumed`, `bounds-exceeded` | Stop for private owner review of protection, original ledger/lock, directory bounds and retained attempts. No chmod/reset/replacement/rotation workaround is authorized here. |
| `identity-denied`, `target-mismatch`, `permission-denied`, `schema-mismatch` | Stop for independent comparison with the approved existing identity/target/rights/schema. Do not sign in, switch accounts, grant rights or change schema. |
| `payload-invalid`, `drift-detected` | No dependency accepted; independently inspect bounded private evidence against the accepted baseline. No fixture fallback or source-name resolution. |
| `transaction-unsupported`, `timeout`, `cancelled`, `sql-failed`, `rollback-unconfirmed`, `cleanup-failed` | Preserve primary/cleanup codes in private evidence; stop for independent closure review. Worker death alone is not proof of server-side closure. No isolation downgrade, reconnect or cleanup SQL by hand. |
| `evidence-failed` | No success even if rows matched. Preserve partial evidence and consumed attempt; investigate privately, without reconstructing proof or releasing WRITE HOLD. |

## Draft demo artifact and roles diagram

Open the editable two-page [catalog demo diagram](../docs/architecture/catalog-demo.drawio)
locally in draw.io for the artifact/role overview and finite six-record payload.
**2026-12-16 supplied checkpoint `7973979`:** code approved and pushed.
Final focused suites **11 + 5 passed**; preceding full suites **contracts 362 /
adapters 182 passed**. Native transaction commit and rollback were qualified
on the actual Driver 18 path; this does not qualify PARSEONLY or broader
governed authority. Architect approved the preceding recovery docs and diagram
XML; this update awaits Architect review. Supplied independent UnitTester
**visual validation PASS for both revision-1 pages**: official draw.io
26.0.16 Graph/mxCodec SVG export and local Chromium PNG rendering. Page 1's
connector-label overlap is fixed with no new clipping/edge issues; page 2 is
byte-identical to the previously accepted page. This validates diagram
presentation only, not historical write evidence or removal of the write hold.

**CURRENT-STATE RECONCILIATION—HISTORICAL WRITE EVIDENCE INCOMPLETE.**
Supplied independent UnitTester fresh read at **2026-12-16
15:34:52.708600 UTC**, durably reported and matched against locally compiled
artifacts and retained ledger checks, confirms actual counts:
**1 extension / 2 receipts / 1 unchanged draft catalog / 6 synthetic documents**.
Exact catalog/document bytes, keys, metadata hashes, **4 endpoint links**,
**5 evidence links**, fixed **2026-12-01** snapshot, quantity **2**, both
receipts/provenance and all **33 reviewed table schemas** matched.
Original **29 tables remain empty/inactive**. This is a loaded **custom SQL
demo extension**, not full governed I2 activation or the full Gold dataset;
no publication, assignment, grants or hosted activation.

**WRITE HOLD REMAINS.** The one instances write received a commit
acknowledgement, but runtime evidence persistence failed with a zero-byte
file (exit **1**, `evidence-failed` / `committed-unverified`). Ordinary
instances `verify` correctly failed closed because the old write proof is
missing. Preserve the zero-byte file, commit acknowledgement at ledger
sequence **55** and absent terminal; do not reconstruct historical proof,
infer historical session closure or retry/replay writes. Fresh matching proves
current contents, **not full normal-workflow success** or a cleared latch.
The same CodeReviewer **approved the durable current-state reconciliation
only**: exact current data **1/2/1/6 is accepted**. The old evidence-write
failure's underlying cause remains **unknown**; fresh capture succeeded
without error, not proof of a cause or a code fix.
Definitions' earlier independent acceptance remains valid.

**Retained history:** initial migration stopped at SQL slice 2 after
**1 acknowledgement** (`partial-ddl` / `partial-applied`); its independent
readback found only exact empty `DemoExtension` added. The source defect was
unquoted reserved `checkpoint`; the exact returned server diagnostic was not
retained. Recovery retains original slice 1 plus corrected slices 2–5 as
composite provenance, never a successful replay of the failed migration.
Original `0002_i2_demo_population.sql` and its manifest remain byte-for-byte
as in `588d1e5`, **history/audit only**, not execution inputs.
Corrected fresh-target artifacts are `0003_i2_demo_population_corrected.sql`
and `.manifest.json`; the separate exact-state completion artifact is
`0003_i2_demo_migration_recovery.manifest.json` under the supplied
cross-approved [§19.7](../docs/api-contract.md#197-proposed-amendment--exact-state-completion-of-the-failed-migration).
Native PARSEONLY remains **unsupported/unqualified**, with no execution
fallback. See the [execution record](../docs/testing-and-validation.md#i2-demo-population--execution-and-validation-record)
for supplied results and remaining independent gates.

The [current demo amendment](../docs/plan.md) and
[ADR 0012](../docs/adr/0012-isolated-i2-demo-population.md) explicitly defer
Witness for this isolated operator demo, superseding older prerequisite
sequencing for that path only. The diagram explains its earlier
restore-rollback/currentness rationale; future governed authority gates,
the original 29 tables and hosted runtime remain unchanged. After verified
population, update stage labels, actual counts and safe evidence references;
definitions-only verification must remain labelled partial.

### Demo I2 operator runbook

This is the separate default-off `operator_demo_population.py` CLI implementing
the bounded [§19 operator contract](../docs/api-contract.md#19-proposed--bounded-i2-draftdemo-operator-population),
not an HTTP API, hosted activation or governed publication. It is a **custom
SQL catalog**, not native Fabric IQ ontology or MCP. The contract's
retained proposal/implementation labels are not execution evidence. Four
additive demo-only tables are intended to retain draft content; original I2 readers and all
29 original tables remain unchanged/empty. No Release, approval, use-case pin,
sealed dataset, production FormatRegistry/StoreState seed or grants are made.
Source/owner/policy references are inert provenance, not queries or authority.
Witness is **not a prerequisite for this explicit user-approved synthetic
demo**; future production qualification is a separate scope. Hosted Fabric
access still requires per-user certificate-backed OBO.

**Implementation roles at `7973979`:**

| Artifact | Responsibility / limit |
|---|---|
| `demo_population.py`, `demo_population_registry.py`, finite manifests | Payload/schema checks and exact artifact bindings; catalog metadata is not authority |
| `demo_population_operator.py`, `operator_demo_population.py` | Bounded default-off stage orchestration and CLI |
| `adapters/demo_population_odbc.py` | Retained recovery-pinned SQL collaborator |
| `adapters/demo_population_dml_odbc.py` | Mode-aware DML transaction owner; imports alone enter manual mode for one owned transaction |
| `demo_population_recovery.py` | One reviewed exact-state completion with composite provenance; not generic resume |
| `demo_population_custody.py`, `demo_population_disposition.py` | Protected local ledger/evidence and one fixed pre-dispatch custody disposition; **not Witness** or non-rollback authority |

**Ownership and hold:** the private target owner supplies protected bindings,
the existing ledger and exact stage approvals; the authorized human operator
executes; independent testers/reviewers close source/test gates; an independent
evidence reviewer reconciles each stage. These are responsibilities, not
permission grants. Supplied current **read-only** metadata checks verified the
exact Government target/caller/permissions and empty original 29 tables.
They do not authorize a write or replace fresh state/window checks. Keep
private evidence identifiers, endpoints and principal IDs out of tracked docs.

#### Required protected inputs

Online modes require **all three** of `--config`, `--permit` and
`--custody-directory`; offline `validate` accepts **none**. Missing opt-in
returns `disabled` before file/identity/driver access. Unknown/duplicate
arguments, unlisted manifests and wrong mode/stage combinations fail closed.

- Use already approved Python 3.13/uv dependencies in the existing shared
  ontology environment, including the locked `sql-preflight` extra (`pyodbc`).
  Existing native Microsoft ODBC Driver 18, unixODBC/CA trust, Government
  network access and signed-in Azure CLI **human** identity are required online.
  Do not install, sign in, switch cloud/account, grant rights or create resources
  to unblock this procedure. No root `.venv`, OBO/MI/SP/default-chain fallback
  or dependency synchronization is part of these commands.
- Private paths must be normalized absolute paths under this checkout's
  `ontology/.local/` or the enclosing shared `ontology/.local/`. Protected
  files must be owned by the executing OS user, mode **0600**, regular,
  single-link, without symlink traversal; custody and ledger directories
  must be owner-only **0700**. Custody must be writable and durable.
- Config has exactly: `profile`, `expected_tenant_id`,
  `expected_subscription_id`, `expected_operator_oid`, `expected_sql_principal`,
  `target_evidence_path`, `target_evidence_sha256`, `ledger_path`, `ledger_id`,
  `ledger_genesis_sha256`. Profile has exactly `host`, `database`, `authority`,
  `scope`, `encrypt`, `trust_server_certificate`, `hostname_validation`.
  Require the exact approved physical Government Database host/database,
  `login.microsoftonline.us`, SQL audience
  `https://database.usgovcloudapi.net/`, encryption/hostname validation on,
  and trust-server-certificate off. Display names alone are not a connection.
- Owner-approved target evidence binds that profile to workspace `ontology`,
  display database `ontology_catalog`, exact tenant/subscription/operator,
  original schema fingerprint, database collation and exclusive schema-change
  window. Require full schema visibility, database `VIEW DEFINITION`, exact
  SQL principal and existing stage-specific rights; never issue grants.
- Every online invocation, **including inspect/verify**, needs a fresh
  single-use permit/run UUID pair, `max_attempts: 1`, current UTC window,
  config/target/manifest/schema hashes, operator/approval references and the
  same ledger UUID/genesis binding. Read permits add only
  `expected_observed_projection_sha256`; write permits instead add
  `migration_sha256`, `payload_sha256`,
  `expected_before_projection_sha256`, `expected_after_projection_sha256`,
  `prior_verification_evidence_sha256`, `import_id`. The last two are null
  for migration; imports require a prechosen import UUID and the preceding
  successful **verify** evidence hash. Use the exact closed schemas in
  [§19.5](../docs/api-contract.md#195-private-target-identity-and-evidence);
  UUIDs are canonical, hashes lowercase 64-hex and UTC timestamps include six
  fractional digits plus `Z`. Outside the closed §19.7 window exception below,
  both approval windows need at least 180 seconds remaining at admission.
  Expected projections must be approved independently,
  not copied from the state being accepted.
- The target owner must already have prepared the protected, anchored ledger
  and retained predecessor evidence. The CLI has **no ledger initializer,
  repair or reset**. IDs are consumed durably before identity access. Changing
  permits or evidence directories does not reset attempts or a target latch.
  This is local single-operator custody, not witnessed/tamper-proof authority.

**Supplied Planner approval — §19.7/ADR minimal window amendment:** retain
the exact original config, target anchor, ledger UUID/genesis, dates and raw
hashes. The anchor window is historical evidence for the original attempt,
not the current clock. Only the enumerated closed exception uses fresh
protected current permits: `inspect|recover-migration|verify` with the exact
recovery manifest, and `inspect|definitions|instances|verify` with the reviewed
corrected import manifests, retaining stage restrictions and exact §19.7
config/anchor bindings. It never admits `migrate` or another target/manifest.
Each permit window is **at most 30 minutes**, current and ordered, with the
full **180-second** budget at entry and required dispatch/commit rechecks;
the recovery permit confirms the current exclusive schema-change window.
Do not rewrite historical dates or infer current exclusivity from them.
Original attempt timing remains bound to its original anchor/permit; later
predecessors retain their own permit timing. No new anchor lineage or general
user approval is required. Old expired permits remain consumed/refused:
never edit/reuse them, extend reserved attempts or bypass static replay/latch
rules. New permits do not authorize repeating dispatched recovery.
The window/payload fixes are included in the supplied approved code checkpoint;
contract or code approval alone does not establish a stage's live outcome.

For the **historical exact partial-state recovery only**, §19.7 additionally binds the
named failed run, failed evidence, diagnosis, reconciliation and exact ledger
tip (`failed_run_id`, `failed_evidence_sha256`, `diagnosis_sha256`,
`reconciliation_sha256`, `expected_ledger_tip_sha256`). Use the same protected
config/ledger UUID/genesis/path and retained evidence, not a replacement ledger.
The recovery write permit selects `mode: "recover-migration"` and
`stage: "migration-recovery"`; `import_id` and
`prior_verification_evidence_sha256` are null. Read permits retain §19.5 fields
and select the recovery manifest. A preceding inspect appends to the ledger:
the owner must bind the write permit to the actual tip immediately before
reservation; never edit a permit or retry to bypass a changed tip.
Fresh complete durable before-state capture is required: the earlier reported
readback did not retain full raw observations. Its in-memory hash is not a
retained evidence hash or an approved projection.

#### Commands for later approved execution

**Reference sequence, not an instruction to replay:** current contents now
independently match **1/2/1/6**, but historical instances write evidence is
incomplete and the **write hold remains**. Do not rerun migration, recovery,
definitions or instances. The fresh durable reconciliation is not an ordinary
`verify` success, replacement write evidence or authority to clear the hold.
Any further read would need its own exact approval/permit; none is planned.
Current-state report approval does not approve historical write evidence.
Native PARSEONLY coverage is unsupported/unqualified;
its exact uncovered SQL hashes/limitation must be recorded and reviewed before
the recovery permit, with no execution fallback or silent skip.
Run one command at a time and stop at any unexpected result. For
**every numbered step**, the working directory is the worktree root below;
steps 2–6 require step 1's shell settings. Private filenames are safe examples,
not delivered approvals. The owner must confirm the existing shared environment
path and supply real protected files there; do not generate approvals from
these examples.

1. **Select the existing environment and paths (local shell setup only).**
   Prerequisites: owner-confirmed existing environment/dependencies above;
   no cloud approval is needed merely to set these shell values.

   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.local/catalog-demo-population
   export UV_PROJECT_ENVIRONMENT=/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch/ontology/.venv
   PRIVATE="$PWD/ontology/.local/demo-operator"
   MIGRATION="$PWD/ontology/migrations/0003_i2_demo_population_corrected.manifest.json"
   RECOVERY="$PWD/ontology/migrations/0003_i2_demo_migration_recovery.manifest.json"
   DEFINITIONS="$PWD/ontology/migrations/0002_i2_demo_definitions.manifest.json"
   INSTANCES="$PWD/ontology/migrations/0002_i2_demo_instances.manifest.json"
   demo_i2() {
     uv run --project ontology --locked --no-sync --extra sql-preflight python ontology/operator_demo_population.py --allow-demo-population "$@"
   }
   ```

   Expected: shell variables/function set, no SQL or file creation. If the
   environment/path is unavailable, report that prerequisite and stop; no install.

2. **Validate the four current bundles offline.** Requires step 1 and the
   reviewed artifact snapshot; no credentials, private arguments or live
   approval. Each selected manifest transitively checks its predecessors.

   ```bash
   demo_i2 --mode validate --manifest "$MIGRATION"
   demo_i2 --mode validate --manifest "$RECOVERY"
   demo_i2 --mode validate --manifest "$DEFINITIONS"
   demo_i2 --mode validate --manifest "$INSTANCES"
   ```

   Expected per command: exit 0, `code: null`, `outcome: "validated"`,
   selected manifest hash, empty counts; no target-state or test-pass claim.
   Failure: report the failing stage and safe failure fields below; do not
   edit pinned artifacts/hashes to make validation pass.

**Branch selection:** steps 3–4 below apply **only to a separately approved
fresh target** with the original 29 empty tables and no demo tables. They must
**not** be run on this already-used target. For the historical exact partial
state only, the
[exact-state recovery branch](#current-partial-target--exact-state-recovery-only)
was the bounded completion path, not a repeatable migration. Steps 5–6
describe one-time imports; do not repeat the committed definitions stage.

3. **Fresh target only: inspect the exact pre-migration state (read-only SQL).** Requires closed
   independent source/test gates and fresh exact-target read approval/config,
   read permit, stable ledger and custody. No new sign-in or rights changes.

   ```bash
   demo_i2 --mode inspect --manifest "$MIGRATION" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/inspect-migration.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected: exit 0, `code: null`, `outcome: "inspected"`; exact original
   29-table inventory, every count zero, no demo tables. Inspect is an exact
   **before-stage** comparison, not loose discovery. Failure stops writes.

4. **Fresh target only: migrate once, then independently verify migration.** Requires step 3,
   separate exact migration write approval and exclusive change window.
   The independent verification uses its own read approval/permit and process.

   ```bash
   demo_i2 --mode migrate --manifest "$MIGRATION" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/migrate.local.json" --custody-directory "$PRIVATE/evidence"
   demo_i2 --mode verify --manifest "$MIGRATION" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/verify-migration.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected for each: exit 0, `code: null`, `outcome: "verified"`; 33 tables,
   `DemoExtension=1`, other demo tables empty, original 29 empty.
   The operator must stop between commands on failure. Only independent
   verification/reconciliation closes migration; loader readback alone does not.

5. **Import definitions once, then independently verify definitions.**
   Requires independently accepted step 4 verification evidence **or the
   recovery branch's independent verification and durable completion event**, a separately
   approved definitions write permit binding its hash, and a fresh verify
   read permit. This checkpoint is **definitions-only / partial demo**.

   ```bash
   demo_i2 --mode definitions --manifest "$DEFINITIONS" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/definitions.local.json" --custody-directory "$PRIVATE/evidence"
   demo_i2 --mode verify --manifest "$DEFINITIONS" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/verify-definitions.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected for each: exit 0, null code, verified outcome; cumulative
   `DemoExtension=1`, `DemoImportReceipt=1`, `DemoCatalog=1`, `DemoRecord=0`.
   Preserve unchanged `quartermaster-supply-chain` draft `0.1.0` raw/canonical
   bytes: **1 source, 3 entity types, 2 relationship types, 6 properties**;
   review/publication fields stay null. Original 29 tables stay empty.

6. **Import instances once, then independently verify the full bounded demo.**
   Requires independently accepted step 5 verification evidence, separate
   exact instances write approval/permit binding its hash, and fresh verify
   read approval/permit. No fabricated release or rerun of Fabric notebooks.

   ```bash
   demo_i2 --mode instances --manifest "$INSTANCES" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/instances.local.json" --custody-directory "$PRIVATE/evidence"
   demo_i2 --mode verify --manifest "$INSTANCES" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/verify-instances.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected for each: exit 0, null code, verified outcome; cumulative counts
   **1 extension, 2 import receipts, 1 draft catalog, 6 records**, original 29
   empty. Records are exactly **3 entities** (supplier/part/program),
   **2 relationships** (supplies/requires), **1 direct-dependency evidence**
   with **4 endpoints and 5 input links**, BOM quantity **2**, snapshot
   **2026-12-01**. This is one synthetic example, not full Gold data,
   schedule-impact calculation, source discovery or governed publication.
   These are normal-path expectations, **not this attempt's historical
   outcome**. The supplied fresh read matches the loaded draft + six documents,
   but ordinary instances `verify` failed closed for missing write proof.
   Describe this attempt only with the qualified current-state reconciliation
   label above, never full normal-workflow success.

`verify` checks the exact cumulative **after-state for its selected stage**;
an instances state cannot pass definitions verification. Optional later
`inspect` likewise requires the matching stage's before-state and its own read
permit. It cannot be used to adopt partial state or clear a latch.

#### Current partial target — exact-state recovery only

**Historical exact-state procedure, not current instructions or a repeatable
recovery path.** The target is now beyond this before-state; definitions are
accepted and the draft + six documents are fresh-read matched, with historical
instances write evidence incomplete. Do not replay `migrate` with either migration manifest,
recreate `DemoExtension`, reset/replace the ledger, DROP objects or clean up.
The only allowed completion path is reviewed exact-state recovery under §19.7.
For every step below use the worktree root and shell settings from step 1;
prerequisites include step 2 validation, closed independent correction/recovery
source/test and documentation gates, the retained protected evidence chain,
existing environment/identity/rights, an exclusive window and separate
exact-target permits for each invocation.

1. **Independently inspect the bound partial state (read-only).**

   ```bash
   demo_i2 --mode inspect --manifest "$RECOVERY" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/inspect-recovery.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected: exit 0, null code, `outcome: "inspected"`; exactly 30 tables,
   original 29 unchanged/empty, exact empty `DemoExtension`, other three demo
   tables absent. Any mismatch stops recovery. Retain complete fresh private
   observations; this read does not clear a latch or authorize writes.

2. **Complete only the four reviewed remaining slices once.** Requires the
   owner-issued fresh recovery write permit binding the current ledger tip,
   exact partial before-state, corrected SQL/recovery manifest and reviewed
   unsupported native-parse coverage.

   ```bash
   demo_i2 --mode recover-migration --manifest "$RECOVERY" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/recover-migration.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected: four acknowledgements, **three CREATEs plus singleton INSERT**
   (corrected source slices 2–5), preserving the existing `DemoExtension`.
   Successful dispatch/readback remains `outcome: "committed-unverified"`,
   **not** permission to import. Stop before the next step for independent
   evidence acceptance. Any failure/uncertainty retains the latch and all
   additions; no second recovery attempt with new IDs.

3. **Independently verify using the recovery manifest in a separate process.**
   Requires accepted recovery evidence and its own exact read approval/permit.

   ```bash
   demo_i2 --mode verify --manifest "$RECOVERY" --config "$PRIVATE/config.local.json" --permit "$PRIVATE/verify-recovery.local.json" --custody-directory "$PRIVATE/evidence"
   ```

   Expected: exit 0, null code, verified outcome; all 33 schemas exact,
   `DemoExtension=1`, other demo tables empty, original 29 unchanged/empty;
   durable independent verification and `recovery-completion` event in the
   **existing** ledger. Composite provenance retains original acknowledged
   slice 1 plus corrected slices 2–5; it never relabels the failed run successful.
   Missing evidence/event or uncertain cleanup keeps imports blocked. Only
   after independent acceptance may ordinary steps 5 then 6 proceed, using
   current corrected-chain import manifests and separate permits bound to
   verified predecessor evidence.

For each failure report mode/stage, exit status, fixed code/outcome and safe
aggregate counts only; retain the full evidence privately as described below.

#### Failure reporting and stop rules

Each invocation emits one redacted JSON envelope: `mode`, `run_id`, `code`,
`outcome`, `counts`, `manifest_sha256`, `evidence_sha256`. Exit 0 requires null
code and validated/inspected/verified outcome. Recovery write completion instead
remains `committed-unverified`; only the independent recovery verification
above may follow after evidence acceptance, never imports directly.
Every unexpected result stops the sequence. Report command **mode/stage**, exit status, fixed code/outcome and
safe aggregate counts. Exchange run/evidence hashes and retained evidence
only through the approved private channel; never paste private paths/IDs,
tokens, principal names, connection strings or raw SQL/exception output into
tracked docs. Missing output is not success.

- `artifact-mismatch` / `payload-invalid`: wrong/tampered bundle; stop for
  source owner review. `config-invalid` / `approval-denied` /
  `identity-denied` / `target-mismatch` / `permission-denied`: owner resolves
  the private binding/window/rights; no fallback or escalation.
- `custody-invalid` / `attempt-consumed` / `target-latched`: preserve the
  original ledger/evidence and stop. Never reset, replace, copy or truncate
  custody to obtain another attempt. Ledger limit is 8 MiB, evidence 2 MiB.
- `migrate` owns **five sequential autocommit submissions**: four CREATE TABLE
  statements and one extension singleton INSERT. First failure stops.
  `partial-applied` / `partial-ddl` retains acknowledged DDL; unacknowledged
  dispatch is `unknown`. Neither is usable migration or rollback. Even four
  empty demo tables without a singleton block rerun/adoption/automatic cleanup.
- Imports own separate SERIALIZABLE/XACT_ABORT DML transactions:
  receipt+catalog or receipt+all six records, validated before commit.
  The mode-aware DML adapter starts in autocommit for controls and unambiguous
  pre-query entry checks (count/state **0/0**), then switches to manual mode
  for locking reads and one owned active transaction (**1/1**). It uses
  connection `commit()`/`rollback()`; only a returned completion call allows
  switching back to autocommit and confirming closure **0/0**. No intervening
  manual-mode SQL may reopen a transaction; no explicit-BEGIN workaround.
  `transaction-unsupported` stops; never substitute autocommit inserts.
  Statement/lock/connect bounds are 15 seconds, transaction 60 seconds,
  invocation approximately 180 seconds; expiry/cancellation is not permission
  to retry. `rolled-back` requires rollback and fresh prior-state readback.
- `commit-unknown`, `rollback-unconfirmed`, timeout/process death after
  dispatch or `unknown`: **no retry/replay/resume**. `committed-unverified`,
  readback/evidence/cleanup failure likewise requires stopping and retaining
  committed/possibly committed content. Missing receipts do not prove rollback.
  The target-wide latch blocks further writes even with new IDs/directories.
  Separately approved read-only reconciliation cannot itself clear it; partial
  state may fail the exact inspect/verify comparison while retaining evidence.
  §19.7's migration exception resolves only its named failure after durable
  independent verification and completion event. Its separate fixed
  `pre-dispatch-disposition` is a **local custody event**, not recovery SQL:
  it requires independent complete original-source/trace review, session
  closure evidence, unchanged-state reconciliation, exact ledger tip and
  durable same-ledger append. It resolves only the named pre-business-dispatch
  block; the original unknown/rollback-unconfirmed terminal and consumed IDs
  stay unchanged. Counts or missing intents alone cannot justify it.
  A new import also requires the retained independent corrected native probe,
  exact before-state, verified predecessor and new permit; the failed verify
  is never a successful predecessor. There is no general disposition CLI,
  generic unlock, DROP/DELETE/reset, automatic retry or cleanup.

Stage dispositions and independent reconciliation belong in the
[demo evidence record](../docs/testing-and-validation.md#i2-demo-population--execution-and-validation-record),
not in a command example.

## Separate synthetic cloud-pilot backend

**2026-12-15 supplied handoff:** Backend source and independent tests are
**APPROVED by `761ec48b`**, exact hash verified. The implemented backend follows
[API contract §18](../docs/api-contract.md#18-proposed--separate-synthetic-cloud-pilot)
and ADRs [0009](../docs/adr/0009-separate-synthetic-cloud-pilot.md),
[0010](../docs/adr/0010-pilot-delegated-sql-workflow.md) and
[0011](../docs/adr/0011-pilot-hosting-and-deployment-stages.md). Their retained
proposal labels are not deployment evidence. This checkpoint is **not
independently witnessed or qualified governed authority**.

| Boundary | Implemented behavior |
|---|---|
| Entry | `cloud_pilot.py` → `api.cloud_pilot.create_app`; dedicated runtime, not `local_api.py` or the legacy hosted app |
| Wire identity | `/ontology-pilot/v1`, mode `synthetic-cloud-pilot`, contract `ontology-cloud-pilot-v1` |
| Storage | Fixed `ontology_pilot_synthetic` routines via real ODBC adapter; never `ontology_i2`, SQLite or authority storage |
| Local/governed preservation | Local loopback/test-identity defaults stay local-only; governed `/ontology/v1` remains separate and is not activated |
| Scope | Catalog draft copy/save, validate/review/publish/retire, exact release pins, assign/unassign/resolve and bounded history |
| Exclusions | No model/planning, fixture execution, business-row loading, automatic source queries, witness or promotion into governed authority |

### Startup and protected settings

The isolated uv extra is `cloud-pilot`, resolved by `ontology/uv.lock`; it does
not change the root environment or legacy requirements. The actual launcher is
`uv run --project ontology --locked --extra cloud-pilot python ontology/cloud_pilot.py`.
This identifies the runtime entry, **not an instruction to start it here**.
Approved configuration, native dependencies, ingress and named-resource startup
approval must precede any live run; see the [operator hold](../docs/customer-deployment.md#separate-ontology-cloud-pilot--operational-hold).

`ONTOLOGY_PILOT_ENABLED` accepts only `true` or `false`, defaults to `false`,
and disabled launch exits with `Synthetic cloud pilot disabled.` It does not
serve a mock fallback. Enabled launch requires `ONTOLOGY_PILOT_CONFIG` JSON
with `enabled:true` and these strict fields (unknown fields are rejected):

| Fields | Requirement |
|---|---|
| `public_origin`, `trusted_proxy_cidrs` | Exact lowercase HTTPS origin without path; explicit ingress CIDRs, no `/0` trust |
| `tenant_id`, `api_client_id`, `spa_client_ids`, `web_client_id` | Government tenant, distinct API/SPA registrations; web client in approved SPA list |
| `certificate_secret_url` | Version-pinned `https://…vault.usgovcloudapi.net/secrets/{name}/{version}` certificate reference |
| `sql_server`, `sql_database`, `sql_schema`, `allowed_sql_targets` | Exact allowlisted Database host/database pair; `*.high-database.fabric.microsoft.us`, schema `ontology_pilot_synthetic`; Warehouse suffix rejected |
| `schema_sha256`, `validator_sha256`, `migration_sha256` | Reviewed artifact digests; packaged schema/validator must match |
| `admission`, `admission_sha256` | Protected manifest and digest; each entry has `tenant_id`, `oid`, immutable synthetic `person_ref`, catalog-role map and `use_case_ids` |
| `target_qualified`, `target_qualification_ref` | Explicit owner assertion and evidence reference; setting true is not itself qualification |

Enabled runtime/operator configuration requires at least two genuine,
owner-approved human-policy entries: an editor and a distinct non-editor
reviewer/publisher. Only the editor participates in the first
draft/save/new-request reload/stale-409 milestone; no concurrent second-person
sign-in is required. Missing real second-person bindings hold enabled
configuration, not RG+ACR bootstrap, which requires no human admission.
This is the approved configuration contract, not an open architecture decision.
Never fabricate identities, relax admission or invent a qualification reference.
No SQL probe, migration, seed or policy installation happens at import/startup.
The launcher binds `0.0.0.0:8000` behind qualified ingress, disables uvicorn
proxy-header trust and generic access logs, and is not the local demo server.

### Authentication, SQL and lifecycle

Transport enforces HTTPS, exact Host/Origin and explicit proxy trust; demo,
asserted-user/role/grant and App Service principal headers are rejected.
Protected routes validate Government delegated JWTs (RS256, exact tenant/API
audience, `access_as_user`, approved SPA `azp`) before admission, OBO or SQL.
Keys come from the fixed Government tenant endpoint with bounded caching.
The versioned certificate is retrieved from Government Key Vault; a
request-local certificate OBO exchange requests
`https://database.usgovcloudapi.net/.default`. Managed identity may read the
certificate, **never SQL**; there is no CLI/client-credentials SQL fallback.

Each SQL operation opens a fresh caller-token Driver 18 connection, encrypted
with certificate/hostname verification, no pooling/recovery. `read_subject`
checks principal, person and policy/schema/validator/migration digests on that
connection before the operation. Fixed parameterized routines derive the
caller again from `USER_ID()` + principal SID and protected bindings; requests
cannot provide actors, grants, SQL, connections or executable source mappings.
Runtime rights must be separately approved execute-only rights on enumerated
top-level routines, not private helpers/base tables or schema-wide EXECUTE.

The SQL sources implement SERIALIZABLE transactions using the singleton
`StoreLock` first, with snapshot/head/audit changes and confirmed commit before
success output. These are authored mechanisms, **not native Fabric proof**.
Copy/seed starts revision 1 in draft. Saves advance the revision, reset
validation/review and accumulate editors. Validate → review → publish each
advances the revision; every editor OID/person handle is excluded from
review/publication. A reviewer may also publish if they are a different human
from all editors. Published bytes are immutable; retirement preserves bytes
and historical pins but blocks active resolution. Assignment revisions are
separate; pins require the exact release ID/hash/published revision, with no
latest/default/fixture fallback. Initial imports are fixture drafts only.

### HTTP surface and synthetic wire examples

Paths below are relative to `/ontology-pilot/v1`. See §18 for full DTOs.

| Surface | Routes |
|---|---|
| Public, no SQL | GET `/health`, `/web-config` |
| Authenticated, no SQL | GET `/capabilities`, `/catalog-schema`, `/use-cases` |
| Catalogs | GET `/catalogs`; GET/POST `/catalogs/{id}/versions`; GET/PUT `/catalogs/{id}/versions/{v}` |
| Lifecycle | POST exact-version `/validate`, `/review`, `/publish`, `/retire`, body `{"expected_revision":N}` |
| Inspection | GET exact-version `/history`, `/revisions/{r}`, `/release` |
| Pins | GET/PUT `/use-cases/{id}/assignment`; POST `/use-cases/{id}/unassign`; GET `/use-cases/{id}/history`, `/resolve` |

**Illustrative wire data only, not captured evidence or live test instructions.**
Public liveness request `GET /ontology-pilot/v1/health` returns HTTP 200:

```json
{"mode":"synthetic-cloud-pilot","contract":"ontology-cloud-pilot-v1","request_id":"11111111-1111-4111-8111-111111111111","data":{"status":"ok"}}
```

An admitted bearer-authenticated `GET /ontology-pilot/v1/use-cases/demo-use-case/assignment`
for a never-assigned synthetic use case returns HTTP 200, for example:

```json
{"mode":"synthetic-cloud-pilot","contract":"ontology-cloud-pilot-v1","request_id":"22222222-2222-4222-8222-222222222222","data":{"use_case_id":"demo-use-case","revision":0,"target":null,"target_state":null}}
```

A stale `POST /ontology-pilot/v1/catalogs/supply-chain/versions/0.1.0/validate`
with JSON body `{"expected_revision":1}` returns HTTP 409, for example:

```json
{"mode":"synthetic-cloud-pilot","contract":"ontology-cloud-pilot-v1","request_id":"33333333-3333-4333-8333-333333333333","error":{"code":"revision-conflict","message":"Revision conflict.","outcome":"not-applied","issues":[]}}
```

Save uses PUT with `{"expected_revision":N,"catalog":<complete catalog document>}`;
copy uses POST on the versions collection with `source_catalog_id`,
`source_version`, `expected_source_revision`, destination `catalog_version`,
`name`, `description`, `change_summary`. No omitted fields are inferred.
Successful copy returns 201 + exact-version `Location`; save/transitions return
200 + a full version record. Assignment PUT supplies `expected_revision` and
the complete release pin; unassign POST supplies only `expected_revision`.

Responses have `Cache-Control:no-store`, `X-Ontology-Mode`,
`X-Ontology-Contract` and server-generated `X-Request-ID` matching the envelope.
The release route alone returns exact stored JSON bytes without an envelope,
with release ID/hash, published/current revision and `historical` inspection
headers. Inspection is not active authorization; `/resolve` checks active
publication at its transaction point. Pages use `limit` 1–100 (default 50)
and exclusive `after_version`/`after_revision`; filtered history may be empty
with a continuation. Versions are binary-ordered strings, never “latest.”

Bodies/responses are bounded to 1 MiB, catalogs/releases to 768 KiB, JSON depth
to 32. Unknown/duplicate fields/query keys, compressed bodies and malformed
UTF-8 fail closed. There are two SQL slots per process, a 30-second connection
timeout, 15-second SQL/lock deadlines and a 60-second request budget.
429 is not a queued write. After possible mutation dispatch, lost/invalid
output, cancellation or deadline can return 503 `outcome-unknown`.
**Never replay a mutation automatically**, including after token refresh.
Reconcile an admitted head/history and request ID with a human first; absence
of an event alone does not establish rollback.

### Packaging and checkpoint limits

`pilot/context.py` creates explicit allowlisted image/operator contexts outside
the checkout, rejecting symlinks/existing destinations. `pilot/Dockerfile`
uses owner-supplied digest-pinned Node 24, Python 3.13 and uv images, locked
`cloud-pilot` dependencies and the separate `build:pilot` asset build. Native
Driver 18/unixODBC/CA versions and repository checksum are required inputs, not
qualified pins supplied by this documentation. Runtime is nonroot, default-off,
serves only `web/dist-pilot/`, and excludes operator migrations/seeding.

Backend evidence is **32 API passes; final 26 contract passes, zero skips**;
earlier regressions are **146 API / 291 catalog passes**. Final UI source,
shared components and browser tests are **APPROVED by `162`**; final bootstrap,
main, tests and offline workflow are **APPROVED by `77`**, per the latest
handoff. Browser/build/CSP and bootstrap checks passed; the Infra author's
scoped `infra/bicep/ontology-pilot/README.md` is also Architect-approved and
remains author-owned. Final CI wiring of both already-passing browser suites
is a separate pending delta owned by the original author/tester/reviewer;
the supplied local results do not assert those suites have run in CI.
Docker/Podman were unavailable: no image build/start, native SQL or OBO proof.
Use the [validation record](../docs/testing-and-validation.md#synthetic-cloud-pilot--supplied-offline-evidence)
for reproduction scope and the [operational runbook](../docs/customer-deployment.md#separate-ontology-cloud-pilot--operational-hold)
for separate migration/policy/draft-seed approvals and troubleshooting.

## Persistence target versus local status

Planner-approved [ADR 0001](../docs/adr/0001-fabric-sql-ontology-persistence.md)
and the revised [interim architecture](../docs/architecture/interim-agent-ontology.md)
select **Fabric SQL database** as the authoritative target for all
ontology-managed persistence: catalog/metadata, definitions and mappings,
governance/releases, use-case pins and histories, plus business entities,
relationships and evidence with provenance and revision history. External
systems may remain authoritative for their own data; future ontology
Lakehouse/Delta projections would be derived. The historical PDF/HTML are
unchanged.

Fabric SQL availability is **operator-confirmed**, not a general availability
blocker. The user confirmed workspace `ontology` and database display name
`ontology_catalog`; these display names do not identify a physical connection.
The database was pre-existing; the separately approved operator attempt has now
created the inert schema described above. After the ODBC
compatibility correction merged in PR #61, a separately approved
[operator preflight](../docs/testing-and-validation.md#successful-operator-sql-metadata-preflight)
passed all three probes: connectivity, configured physical database-name match
and bounded metadata summary. It reported zero visible non-Microsoft tables,
views and procedures, with database `VIEW DEFINITION` granted. These observations
remain permission-filtered and non-atomic, not proof of universal emptiness,
schema readiness or hosted OBO. Full host/generated InitialCatalog strings
are intentionally omitted.

The supplied final handoff records **independent proposal approvals**,
superseding earlier pending-review labels in the linked artifacts:

- [SQL design](../docs/architecture/fabric-sql-ontology-design.md) and
  ADRs [0002](../docs/adr/0002-relational-json-ontology-records.md),
  [0003](../docs/adr/0003-explicit-ontology-history-and-atomicity.md),
  [0004](../docs/adr/0004-delegated-ontology-access-and-governed-writes.md) and
  [0005](../docs/adr/0005-bounded-ontology-migration-and-recovery.md):
  **APPROVED by Planner and Backend**.
- [S4 API/UX contract](../docs/api-contract.md): **APPROVED by Backend, Frontend
  and Planner after fixes**; future `/ontology/v1`, not current local endpoints.
- [S6 validation strategy](../docs/architecture/fabric-sql-ontology-validation.md):
  **APPROVED by Unit Tester and Architect**; proposed coverage, not SQL results.

**I1 merged in PR #53; I2 merged in PR #54; I3 merged in PR #55, per the user.** The supplied prior
summary records I2 documentation approval without a new reviewer-specific
disposition. I3 implementation/test conformance and plan/README/roadmap approvals
are complete; its earlier pending-checkpoint wording is historical.
**All three I4 implementation modules are Architect and Code Reviewer APPROVED;
all three independently authored Unit Tester files are Code Reviewer APPROVED,
with all findings closed**, per the supplied handoff. This documentation
records the implemented I4 checkpoint under
[Planner's plan](../docs/plan.md#tasks-table); Planner maintains that plan.
I4 code/test/documentation reviews subsequently completed and PR #56 merged
to main at supplied commit `35ba66f09a2543cc5b26e91352017793f2bbff39`.
This supersedes earlier pending-I4 documentation/PR wording.
**I5 is explicitly user-authorized and implemented within the offline read-only
scope.** Architect approved its design plan; Architect-authored API contract
§14 was approved by Planner and Frontend; the UI Designer-authored UI spec was
approved by Architect and Frontend. All five Frontend implementation files are
Architect and Code Reviewer APPROVED; both independently Unit Tester-authored
specs are Code Reviewer APPROVED, with all findings closed, per the handoff.
I5 subsequently merged in PR #57. Recovery verified the current baseline HEAD
as `15f497d29e95dea585a45af07efae54cc2b8c869` (`15f497d`), per the supplied
recovery handoff; earlier pending-I5-review/merge wording is superseded.
For the bounded SQL harness checkpoint, the plan is Architect APPROVED,
contract §15 is Planner + Backend APPROVED, and current code/tests and H6
scope are independently Code Reviewer APPROVED, per the current handoff.
These documentation changes still require independent Architect technical
review; none of those approvals establishes live readiness.
Neither forced persistent SQLite setup nor more general
availability proof is a prerequisite. Design/code approval is not schema
execution, cutover authorization, platform qualification or human
security/retention approval.
Exact Government profile/capacity, permissions/OBO, governed writes,
history/integrity and recovery still require qualification; SQL is not
automatically tamper-proof history. Hosted Fabric reads retain per-user
certificate-backed OBO with no managed-identity/service-principal SQL fallback.
I2's SQL repository remains **disabled and unwired**. Its authored schema was
installed only through the separate approved operator attempt, not through I2
runtime activation or a completed application migration. There is no DDL
runner, driver/identity import, environment discovery or SQL execution in this
slice's validation. The separate mock-verified delegated read adapter is not
the persistence implementation.
I3 uses a separate injected in-memory reader, not I2, SQLite or that adapter.
Current SQLite and separate hosted synthetic Lakehouse/Gold behavior are unchanged.

All SQLite setup/run/export commands below remain **local prototype** options,
not SQL prerequisites. Legacy Checkpoint A preparation is optional and deferred;
use its exporter only with an already existing synthetic published pin. If
prerequisites are absent, leave preparation pending: do not create persistent
SQLite storage, seed, publish or assign a pin to unblock SQL work. Human
expectation, exact-input/privacy/disclosure and live-inference approvals remain
open. The single-use schema-only approval does not authorize further
provisioning, migration, live operation or deployment.

**Previous checkpoint (merged in PR #59):** The inert SQL preparation plan and contract §16
are independently APPROVED; code/tests and H6 scope are independently Code
Reviewer APPROVED, per the supplied handoff. This supersedes their pending
labels in those read-only artifacts, not any live gate. Delivery lead accepted
consolidating the planned SQL/operational subsets into the full 278-test run;
those subset commands were not separately run. Final CodeReviewer evidence
re-review is APPROVED after explicit Delivery lead consolidation acceptance;
the reporting gap is closed. The I1–I5 results below and the
[final preparation execution record](../docs/testing-and-validation.md#inert-sql-integration-preparation-checkpoint)
are supplied independent results, not documentation-author runs. Earlier backend
validation and user-reported 35 browser passes remain separate historical
evidence in the [roadmap](../docs/ontology-roadmap.md#what-we-have-accomplished).

## Local operator Government SQL source reader

`ontology/operator_source_catalog.py` is a standalone, default-off local
operator tool. It is not wired to the hosted application, local workspace,
importer or an API. Use it only after explicit approval for this specific
source metadata read and with the exact approved source binding configured
privately. Do not discover, substitute, broaden or print endpoint/configuration
values. The source-capture command was attempted after code review and returned
`SOURCE_ENDPOINT_BINDING_ABSENT` before CLI token acquisition, ODBC, metadata
queries or capture. No source metadata was read and no capture was created.

### Dedicated source-only profile

The reader has a separate strict configuration shape. It is not a target
`GovernmentDatabaseProfile`, does not change or widen that target profile or
the target SQL preflight, and must not be used for target access. The JSON
configuration has exactly these top-level members:

| Member | Required shape |
|---|---|
| `source_profile` | Object with exactly `host`, `database`, `source_id`, `authority`, `scope`, `encrypt`, `trust_server_certificate` and `hostname_validation` |
| `source_allowlist` | Array with exactly one object containing `host`, `database` and `source_id`; it must match the approved source binding |
| `expected_tenant_id` | Required UUID string, kept in private local configuration |
| `expected_subscription_id` | Required UUID string, kept in private local configuration |

The source profile accepts exactly one lowercase ASCII DNS label before the
Government high-datawarehouse suffix. Its database is exactly `ingots` and its
source ID exactly `saleslt-mirror`; the one allowlist entry is constrained to
that same approved host, database and source ID. The Government authority is
exactly `https://login.microsoftonline.us` and the SQL scope exactly
`https://database.usgovcloudapi.net/.default`. TLS settings must require
encryption, disable server-certificate trust bypass, and enable hostname
validation (`encrypt: true`, `trust_server_certificate: false`,
`hostname_validation: true`). No endpoint example or private identity values
are included here.

Keep the approved configuration owner-only in ignored `ontology/.local/`.
Never commit it or disclose its endpoint or tenant/subscription identifiers.
The host and database in this source-only configuration are not target
bindings.

### Approved operator sequence and command

1. Obtain explicit approval for the specific local source-metadata read.
   Confirm the exact approved binding and source allowlist privately; do not
   infer or substitute a host or binding.
2. Confirm Azure CLI is already using the approved Azure Government user
   session. The reader checks the Government cloud context; it does not sign
   in, switch accounts, or fall back to another identity. Install the isolated
   ontology SQL-preflight dependencies with `uv sync --project ontology
   --locked --extra sql-preflight` if they are not already installed, and
   ensure the approved local environment has ODBC Driver 18 for SQL Server.
3. From the repository root, replace the path placeholder below with the
   already-approved private config path under `ontology/.local/`, then run
   only this explicit opt-in command:

   ```bash
   uv run --project ontology --locked --extra sql-preflight \
     python ontology/operator_source_catalog.py \
     --operator-source-capture \
     --config ontology/.local/<approved-private-config-file>
   ```

   The Government CLI token is held in memory for the operation only; it is
   not written to the capture, logs or configuration. Do not copy tokens or
   raw diagnostics into reports.
4. The reader defines nine fixed SQL statement templates: one database-name
   template, one aggregate-count template and seven system-catalog templates.
   A successful capture executes ten statements because the aggregate-count
   template runs once before capture and once after capture; the database-name
   template and the seven system-catalog templates run once each. The
   database-name template verifies database identity and is not a system-catalog
   query. The system-catalog capture is bounded to these nine `SalesLT`
   objects: `Address`, `Customer`,
   `CustomerAddress`, `Product`, `ProductCategory`, `ProductDescription`,
   `ProductModelProductDescription`, `SalesOrderDetail` and
   `SalesOrderHeader`. It does not select business rows, values, samples or
   business row counts. Credential columns are excluded.
5. Keep source-observed metadata distinct from supplied key/foreign-key facts;
   supplied facts are not source observations. Provenance is sanitized and
   must not expose endpoint/database values, tokens, principal details,
   connection strings or raw diagnostics.
6. If a capture is produced, the tool stores it and its evidence sidecar only
   in ignored, restrictive `ontology/.local/`. Do not commit, share or include
   either file in a report. A command result or local file is not independent
   validation of source contents.

The reader is **not** hosted OBO, a hosted authority provider, a target
binding, a target writer or import enablement. It performs no DDL, DML, target
writes, catalog import or Demo cleanup, and does not qualify hosted access or
authorize a later source or target operation. It is default-off; without its
explicit opt-in it does not run. Missing/invalid binding, wrong cloud context,
missing driver, database mismatch, denied/incomplete catalog visibility, or a
changed source catalog stops the operation; resolve prerequisites only through
the approved operator process, without widening scope. The recorded attempt
returned `SOURCE_ENDPOINT_BINDING_ABSENT` before CLI token acquisition, ODBC,
metadata queries or capture; no source metadata was read and no capture was
created.

## Offline property fragments

`source_catalog_draft.py` projects property definitions and column mappings
from an existing parsed source capture or a digest-pinned
`ask-metadata-recapture-v1` document. The recapture path checks the fixed
inventory and column queries, table inventory and column facets. It emits no
source binding, keys, relationships or governance, and does not create a
catalog or write to SQL. Its digest detects changed bytes, not source
authenticity; recapture and historical key observations remain separate.

`captured_document_property_fragment` also accepts bounded v1 and v2 capture
documents using the import-intent parser. It projects only admitted, complete
tables without reported capture gaps and with known column types and
nullability, without converting source metadata into keys or relationships.
The caller must retain capture provenance separately; the fragment is not
proof of source identity or import readiness.

`source_draft_projection.project_draft` additionally accepts the bytes and
explicit SHA-256 pins of the retained 14-object Gold/Silver draft and its
observation transcription. It reconciles object identities, column facets,
candidate keys and nonempty snapshot/version aggregate evidence before
returning partial entity/property fragments. IDs are deterministic local
draft identifiers; nullable columns remain nullable. Each candidate key is
retained only in its scoped evidence with notebook attribution, not promoted
to an unscoped entity key. Per-version observations do not establish uniqueness
across versions.

The result is deliberately neither a 1.0 catalog nor a 1.1 proposal. It omits
source IDs, duplicate policy, governance, entity descriptions and relationships.
Property descriptions are generic placeholders, not reviewed business meaning.
Snapshot-scoped candidate keys are not physical constraints or guarantees for
other slices, and may not satisfy the catalog's key requirements. Digest
matching does not authenticate either input or establish source continuity,
deployed notebook identity, hosted access, or target readiness. This library
does not read files, access services, write the target, or connect the UI.

## Offline catalog proposal 1.1

`contracts/catalog-proposal-1.1.schema.json` describes a separate draft-only
proposal, not a catalog format admitted by the application. It retains the
1.0 source requirements, requires the `offline-catalog-shape-only` proposal
marker and requires an explicit calculation mode:
`calculated` requires a version, while `non-calculated` and `unknown` require
a null version. These are unverified caller-supplied claims, not source-layer
classification or evidence that a calculation is absent.

`contracts/catalog_proposal.py` checks JSON shape only and resolves its 1.0
schema references locally. It does not validate cross-references, source
identity, keys, lineage, governance authority or suitability for import.
The existing 1.0 schema, Gold validation, publication, readers and UI remain
unchanged and do not accept this proposal. No proposal is generated or loaded
by this component.

## Reviewed offline source-metadata capture

`ontology/source_catalog.py`, the `0002_source_catalog_capture` JSON Schema and
manifest define a metadata-only offline contract. The separate local operator
reader above does not change this contract or grant import authority.
Architecture §13 and API §18 are proposals/contracts, not approval for live
implementation or operation.
The capture records object, column, key and declared foreign-key
metadata plus provenance; it does not read or capture business rows, row counts,
samples or column values. It is not a catalog amendment, live SQL reader, SQL
deployment artifact or source-row import.

The mirror can record zero primary keys only as a complete empty-PK result:
the exact nine-object `SalesLT` inventory, qualified metadata visibility,
stable before-and-after constraint counts, complete capture and object
completeness, and complete PK, unique-key, and foreign-key capture states must
all be confirmed. If a live-reader check fails, the reader returns an error
and produces no capture; only the broader offline catalog representation may
retain unknown/incomplete states. Absence of returned rows is never treated
as evidence of no primary keys. Zero PKs do not suppress separately declared
unique keys. Evidence may assert an actual Azure SQL origin, but identity is
not independently verified and no specific database is bound; it remains
separate from mirror capture. This complete-empty behavior is contract
behavior exercised through fake/fake-SQL tests; it is not live Azure SQL
qualification or evidence of a live mirror result.

The allowlist is source-qualified and closed:

- `saleslt-mirror`, schema `SalesLT`: exactly nine mirrored candidates:
  `Address`, `Customer`, `CustomerAddress`, `Product`, `ProductCategory`,
  `ProductDescription`, `ProductModelProductDescription`, `SalesOrderDetail`
  and `SalesOrderHeader`.
- `quartermaster-lakehouse`, schema `dbo`: exactly five Gold candidates:
  `qm_gold_exposure_evidence`, `qm_gold_program_exposure`,
  `qm_gold_obsolescence_evidence`, `qm_gold_supplier_risk_evidence` and
  `qm_gold_material_readiness_evidence`.
- The same Lakehouse scope has eleven Silver candidates:
  `qm_silver_supplier`, `qm_silver_part`, `qm_silver_program`, `qm_silver_bom`,
  `qm_silver_purchase_order`, `qm_silver_part_lifecycle`,
  `qm_silver_inventory_balance`, `qm_silver_schedule_buffer`,
  `qm_silver_program_demand`, `qm_silver_inventory_allocation` and
  `qm_silver_po_allocation`.

The allowlist is closed: `SalesLT.ProductModel`, all `dbo` utilities, all Bronze
objects, and all unlisted objects are explicitly excluded. No object outside
the enumerated allowlist is admitted.

The exactly seven untouched target tables are `DemoCatalog`, `DemoExtension`,
`DemoImportReceipt`, `DemoPublicationEvent`, `DemoPublicationExtension`,
`DemoPublishedCatalog`, and `DemoRecord`. `SourceCatalogArtifact` and
`SourceCatalogImportReceipt` remain preserved.

Candidate identities include both the source reference and physical schema
identity. A capture or foreign-key reference cannot substitute the other
source, widen a scope or name an excluded object. `PasswordHash` and
`PasswordSalt` are filtered, and credentials, connection information, sensitive
endpoints and raw source text are prohibited from the protected artifact shape.
Protected artifacts preserve canonical source bytes and are not to be
redeserialized, rewritten or exposed.

Each metadata facet has a typed state:
`known`, `unknown`, `not-captured`, `excluded` or `unavailable`.
Constraint sets also distinguish complete/partial/unknown/not-captured/
unavailable. A non-`known` value is null, a complete state with an empty
constraint list means the declaration set was checked, and absence of metadata
does not mean absence of an object or constraint. `unverified`/unresolved
lineage is retained as such and is never inferred, published or promoted.

Lineage is notebook provenance, not an ontology relationship or join. A
Silver-to-Gold link exists only for a persisted Silver table directly read by
the notebook that produces the Gold output. Verified direct inputs are:

- supplier risk: `qm_silver_part`, `qm_silver_bom`,
  `qm_silver_purchase_order`;
- material readiness: `qm_silver_program`, `qm_silver_part`, `qm_silver_bom`,
  `qm_silver_purchase_order`, `qm_silver_inventory_balance`,
  `qm_silver_schedule_buffer`, `qm_silver_program_demand`,
  `qm_silver_inventory_allocation`, `qm_silver_po_allocation`;
- obsolescence: `qm_silver_part` and `qm_silver_bom`.

The two `build_silver_gold` Gold outputs have no direct Silver inputs;
`qm_silver_part_lifecycle` is not a direct input to obsolescence Gold. Same-
notebook derivation, co-emission, in-memory values or common Bronze ancestry
does not create a Silver edge. Candidate Silver objects remain unresolved
unless they have a verified direct input link to a named Gold output.

Source foreign keys remain source facts; they do not synthesize ontology
relationships or relationship instances. The contract rejects cross-source
foreign-key endpoints and the same rule permits no relationship edge between
SalesLT and Lakehouse objects or between other distinct source identities.
Only explicitly reviewed catalog relationship definitions can use complete
same-source key mappings.

The offline capture manifest and module do not include SQL execution, a source
adapter, a target writer, physical schema changes, catalog import, an HTTP
route, authority genesis or destructive cleanup. The existing legacy SQL
repository remains unchanged and disabled, and this contract does not make
`ontology_i2` a populated target.

The supplied independent offline test result passed the 17
`ontology/contracts/test_source_catalog.py` methods, covering allowlists,
qualified identities, metadata states, key/FK validation, credential and row
protection, canonical serialization, direct-lineage-only Silver admission and
manifest/schema flags. These are mock/fixture results, not source verification,
live SQL qualification or catalog population.

### Offline validation

Use the repository root. These commands do not connect to a source or target,
import data, write SQL, drop tables or enable any adapter:

```bash
cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_source_catalog.py'
```

Expected: `OK` from the offline source-catalog suite. No live credentials,
server configuration or optional driver setup are required.

According to the execution records for this implementation, as of this
documentation checkpoint, `ontology_i2` was not populated and no target writes
were performed. No named Demo tables were dropped according to those records.
The offline code/tests do not establish any external target state. The local UI
remains disconnected from this capture contract and has no live source-capture
or catalog-authoritative read path.

## Reviewed offline metadata import intent

`ontology/source_catalog_import_intent.py` implements a pure offline metadata
candidate/import-intent validator. It accepts caller-supplied
`source-capture-1.0.0` or `source-capture-2.0.0` captures plus supplied
lineage evidence, validates the closed source/object allowlist and mapping
manifest, and returns a deterministic transient intent document. It does not
read a source, write a target or perform SQL, network, persistence or identity
operations.

The implementation preserves legacy v1 capture bytes and compatibility while
adapting v1 facts to the bounded result: v1 has no unique-key or
constraint-state facts, so those remain `not-captured` and legacy objects
requiring that evidence are unresolved. The additive v2 capture contract
supports ordered primary and unique keys, ordered source/target foreign-key
endpoints, referenced-key identity and constraint/declaration states. A v2
foreign key is eligible only when its exact same-source target object, key
identity, ordered columns, endpoint completeness and states can all be
resolved. PK/unique/FK facts and lineage do not infer ontology relationships,
joins or business entities.

Lineage remains restricted to the pinned direct-table notebook links already
reviewed in this component. Supplied lineage is emitted as provenance only;
missing or unresolved lineage creates gaps and does not become an inferred
edge. In particular, only tracked/pinned direct Silver inputs to named Gold
outputs are accepted. The affected Silver candidates remain unresolved when
they have no pinned direct link, leaving completeness partial and recording a
provenance gap. This does not by itself make the Gold exposure or
program-exposure objects unresolved: their admission is governed by captured
object metadata and required key/FK evidence. Missing pinned Silver lineage by
itself does not force `outcome: "blocked"`; the intent may be
`candidate-prepared` with explicit gaps. Missing required SalesLT or Gold
objects, incomplete required key metadata or unresolved required FK targets
still block complete preparation. Partial, unknown, excluded and unavailable
metadata remains explicit rather than being promoted to complete.

This intent validator remains a pure offline component: by itself it has no
source reader, target writer, HTTP endpoint or UI integration, and it creates
no business rows or edges. Its intent envelope is not a persistence receipt or
evidence of a catalog revision or reload. The reviewed importer below composes
this validator with separate, default-off metadata read and write components;
their presence does not change the intent validator's contract.

### Offline validation

Use the repository root. These commands do not connect to a source or target,
create or read business rows, enable a reader/writer, write SQL or start the UI:

```bash
cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_source_catalog_import_intent.py'
uv run --project ontology --locked --no-sync python ontology/contracts/validate.py
```

Expected: `OK` for the import-intent suite and successful draft-catalog
validation. Neither command claims live metadata or target state.

## Reviewed operator-supplied PK evidence

`operator-supplied-pk-evidence-1.0.0` is a separately supplied, offline
assertion contract for primary-key evidence. The contract/schema does not by
itself make an actual evidence document private, local, or non-fixture;
custody of the document is separate and must keep it private and local rather
than treating it as a fixture or baseline. Synthetic tests use only generic
identifiers.

The contract's provenance is separate from mirror capture. An actual evidence
document asserts user-supplied SSMS origin and actual Azure SQL database
origin, but its identity is unverified and no specific server or database is
bound or verified by the contract. It names only the fixed nine-table
`SalesLT` scope already admitted for the mirror (`Address`, `Customer`,
`CustomerAddress`, `Product`, `ProductCategory`, `ProductDescription`,
`ProductModelProductDescription`, `SalesOrderDetail`, and
`SalesOrderHeader`).

Validation is strict: the schema and checker require exactly the nine-table
inventory and one table entry per table. Composite-key member ordinals must
be contiguous starting at 1, and column names must be unique case-insensitively
within each table's key. Additional fields, duplicate
JSON keys, invalid dates, unlisted objects, empty or duplicate key members,
and invalid/prohibited identifiers are rejected. Validation canonicalizes only
the asserted document; it does not read or modify a source.

The mirror currently reports no declared primary keys. Mirror capture remains
source-observed metadata, and this separate evidence must not be merged into
mirror capture or used to replace its captured key states. The contract does
not establish database or operator authenticity, mirror constraints, import
readiness, joins or relationship edges, target writes, catalog population, or
UI integration. It creates no evidence of successful import or live target
state.

## Offline I2 seed evidence assessment

[`i2_seed_contract.py`](i2_seed_contract.py) assesses supplied source, mapping
and target-inventory evidence without creating seed bytes or granting write
permission. Candidate names are restricted to the existing SalesLT mirror and
Lakehouse Silver and Gold lists. Foreign-key endpoints must match in source
kind, workspace, deployment and database; matching fields do not establish
physical identity, lineage or key declarations. Independent verification
remains required. Synthetic tests do not establish live source or target
state.

The separate `report_candidate_metadata_gaps` function projects the existing
bounded offline import intent into unresolved and excluded candidate references
and fixed-code metadata gaps; caller-supplied gap details outside fixed member
paths are redacted. It retains input hashes for traceability, not as independent
verification. The report always identifies source verification,
catalog reconciliation and key/grain checks as not assessed, row checks as not
performed, and persistence as blocked. It does not expose import-intent
readiness, source columns or keys, relationships, catalog or seed bytes, or
make source or target requests. It neither validates definitions, keys, grains
or duplicate/orphan rules nor completes I2-P2; those remain separately evidenced
work.

`report_definition_gaps` separately checks supplied `Definition` declarations
for basic identity, source-reference, grain, key, mapping and duplicate/orphan
rule presence and shape. It returns fixed gap codes and zero-based input
positions, not supplied names, mappings, catalog or seed bytes. Every candidate
remains unresolved even when no declaration gaps are reported: source
verification, catalog reconciliation, semantic approval and row checks are
not performed, and persistence remains blocked. The report does not verify
source columns, key identity, endpoints, rule semantics, completeness against
a catalog, or data quality. It flags entity endpoint declarations and key
members mapped to the same column as shape gaps; it does not change
`assess_seed`. It is not a replacement for that assessment and does not
complete I2-P2.

`report_definition_source_gaps` also compares those supplied declarations
against explicitly supplied source metadata using exact source references. It
reports unavailable or ambiguous references, incomplete metadata, unmapped
columns and mismatches with the supplied ordered primary key. Results contain
only input positions and fixed codes; all candidates remain unresolved. These
comparisons do not verify deployed identity, physical columns or keys, lineage,
semantic approval, catalog reconciliation or row data. They infer no joins,
make no source or target requests, produce no catalog or seed bytes and leave
persistence blocked. Complete-empty key metadata is unavailable evidence, not
proof that a deployed source has no key.

`report_entity_catalog_gaps` compares explicitly supplied entity declarations
with a supplied decoded catalog by exact entity ID, grain, ordered key and
property-column map. Missing or duplicate entities and malformed or mismatched
fields are reported by fixed code and input position; relationships remain
unassessed. The catalog is not parsed or schema-validated by this comparison,
and matching fields do not verify its property definitions, source bindings,
physical sources, semantics or data. No catalog or seed bytes, source or target
operations, or admission result are produced; all candidates remain unresolved
and persistence remains blocked.

`report_relationship_catalog_gaps` separately compares relationship IDs, grain
and property-column maps in a supplied decoded catalog. It never interprets
the flattened endpoint mappings as source or target roles, and explicitly
reports endpoint and relationship-key assessment as unavailable. Empty
relationship property maps can be compared because the catalog schema permits
them, but the existing declaration report and `assess_seed` still require
nonempty property mappings. Entities are not assessed by this report. All
candidates remain unresolved; the report does not validate the catalog, verify
source identity or semantics, inspect rows, infer joins, produce seed/catalog
bytes or permit persistence.

`report_property_catalog_gaps` separately compares property IDs declared in a
candidate's property-column map with property IDs in the matching entity or
relationship record of a supplied decoded catalog. It reports missing,
ambiguous or malformed property declarations by fixed code and input position.
It does not compare property data types, nullability, units or descriptions,
validate the catalog, verify source semantics or physical columns, inspect
rows, or admit/import/persist the catalog.

`report_reconciliation_rule_catalog_gaps` compares an exact duplicate-rule
text in a candidate against the catalog binding's `duplicate_policy`. Orphan
rules are explicitly unassessed because the existing decoded catalog contract
does not declare an orphan reconciliation field. Missing, ambiguous or malformed
binding records remain unresolved with fixed gaps. The report performs no
row/count reconciliation, catalog validation, source or semantic verification,
seed/catalog admission or persistence.

`report_orphan_reconciliation_gaps` accepts only a tuple of supplied
`RowCheck` records and reports missing, ambiguous, malformed or nonzero orphan
counts without qualifying independent evidence. It does not verify evidence,
derive joins, inspect source rows, validate a catalog or permit persistence.

`report_i2_p2_reconciliation_gaps` aggregates the existing offline entity,
relationship, property, duplicate-policy and orphan gap reports. It also emits
a fixed gap for supplied `i1-canonical-json-0.1.0`,
`0003_source_catalog_import` or `ontology_catalog_import` draft formats so
those schemas cannot be mistaken for I2. Missing draft format is explicitly
unavailable. The aggregate emits unresolved candidates and fixed gaps only;
it performs no validation/admission, source or semantic verification, row
checks, seed/catalog bytes or persistence.

`prepare_i2_protected_inventory` is the pure I2-P4 inventory projection.
It requires the exact 29-table and two protected-artifact inventory shape,
tracks synthetic dependency visibility and recovery qualification, and always
returns a blocked disposition. Cleanup is never enabled; unknown dependencies,
unqualified recovery or drift preserve the protected-artifact and persistence
blocks. It performs no I/O, SQL, live transport or cleanup.

`prepare_i2_mutation_contract` is the pure I2-P3 precondition projection.
It accepts a synthetic baseline and explicit staged audit, receipt and
authority-fence flags. It returns only a blocked frozen disposition: bootstrap,
format, revision, audit, receipt or fence gaps are fixed reasons; no live
collaborator, SQL, credential, network, default transport or persistence
permission is added. The disposition never represents mutation success.

## Reviewed end-to-end source-catalog metadata importer

The approved extension is implemented in
[`source_catalog_import_readiness.py`](source_catalog_import_readiness.py),
[`source_catalog_importer.py`](source_catalog_importer.py) and
[`source_catalog_import_sql.py`](source_catalog_import_sql.py). The readiness
validator composes the existing import-intent validator and requires complete
admitted inventory/key evidence plus exactly the 14 code-pinned direct Gold
lineage links listed above. It adds no lineage edges: unlinked candidate
objects remain unresolved. A separate canonical semantic manifest must supply
the catalog IDs, descriptions, grain and complete source-column-to-property
mappings; these are validated, not inferred or invented by the importer.

The importer's injected source-reader contract is fixed to SQL Server
system-catalog metadata for the nine replicated `SalesLT` tables. It reads no
business rows or values and has no driver, profile discovery, credential
lookup, connection factory or startup wiring. It requires an explicitly
injected source provider whose Government profile, delegated OBO identity,
ODBC driver and read-only bounded scope are independently qualified. The
separate local operator reader described above is not wired into this importer
and does not authorize an import. Lakehouse captures and lineage evidence
remain supplied inputs to the offline preparation path; this code does not
crawl or read Lakehouse metadata.

The dedicated target path is an injected metadata-only repository/transaction
implementation. Its intended commit binds a canonical import document and
semantic-manifest hash to an exact existing target, catalog, catalog version,
store generation and current head, then performs guarded append/readback with
receipt and unknown-outcome fencing. It has no default target profile,
connection or enabled authority provider. No `CatalogVersion`, store
generation or metadata head is seeded or bootstrapped; a supplied
`CatalogVersion=0` count is not an identity or binding. The prepared import
document is metadata and provenance only: no business data, row values or
business-record/entity/relationship writes are imported.

[`0003_source_catalog_import.sql`](migrations/0003_source_catalog_import.sql)
and its [manifest](migrations/0003_source_catalog_import.manifest.json) define a
separate additive metadata-catalog schema. They do not alter I2 tables or
`SourceCatalogArtifact` / `SourceCatalogImportReceipt`, target either protected
table as a sink, or include Demo drops/cleanup. The manifest has
`execution_permitted: false` and `activation_permitted: false`; the migration
runner enforces the execution denial even if a caller supplies its opt-in and
an operator capability. Artifact checks are offline checks only, not a DDL
runner.

Nothing in this implementation authorizes a live operation. The missing
preconditions include qualified Government source and target profiles,
source and target OBO/ODBC, an independently verified exact existing target/
catalog/version/generation/head binding, complete inventory and protected-byte
preflight, semantic manifest, qualified authority genesis/provider, and
qualified transaction and recovery behavior. Expected inventory counts and
protected-byte snapshots remain **UNVERIFIED**. According to the execution
records for this implementation, no live source or target reads, DDL or writes
were performed. The code/tests do not establish external target state; no target
population or catalog revision is claimed. There is no API endpoint or UI
behavior for this importer.

The offline tests use synthetic captures and injected fakes/mocks. They cover
readiness and exact lineage, the fixed SalesLT reader's bounded metadata
contract, semantic-manifest and binding validation, default-off authority and
target gates, mocked transaction/readback/replay/unknown-outcome handling, and
migration checksum/DDL-denial behavior. These tests do not qualify a live SQL
provider or demonstrate target population. See the [validation record](../docs/testing-and-validation.md#source-catalog-importer-offline-validation)
for the supplied test results and exact commands.

## Independent authority foundation

The optional `authority_foundation/` component implements the separate provider
specified in [contract section 17](../docs/api-contract.md#17-proposed--independent-government-authority-foundation)
and [ADR 0006](../docs/adr/0006-independent-government-authority-foundation.md).
It includes actual journal SQL and Government Storage/Key Vault adapters and a
separate default-off administrative API factory. It is not the synthetic I2
repository, the local test-identity API, the hosted application or a catalog
loader. Provider SQL targets a separately approved **journal database**, not
the existing `ontology_i2` schema.

The factory is `ontology.authority_foundation.api.create_app`; it defaults to
`enabled=False`. Explicitly enabling it requires a provider built from protected
configuration and a qualified startup gate; the enabled ASGI lifespan consumes
a persistent single-launch latch. Do not delete/reset that latch to bypass a
restart or quarantine refusal. The authored artifact is
[`authority_foundation/journal.sql`](authority_foundation/journal.sql); the factory
does not install it or automatically seed provider genesis.

No launcher or current application automatically enables it. Requests cannot
select credentials, resources, keys, grants or targets. Human journal access
requires certificate-backed OBO; the separately configured witness credential
is restricted to Storage/Key Vault, never an SQL fallback. Government platform,
identity/custody, immutable-inventory and restore guarantees still require
independent qualification. Mocked tests cannot establish them.
Storage explicitly pins Microsoft's shared sovereign-cloud token audience
`https://storage.azure.com/.default`; this does not change the Government Entra
or Blob request endpoints. See the contract for the official audience reference.

For local checks only:

1. **Install the optional test dependencies.** Working directory: the
   Quartermaster checkout root (containing `ontology/pyproject.toml`).
   Prerequisites: Python 3.13 and `uv`; this performs package installation, not
   cloud setup. No cloud credentials, consent, PIM, SQL connection or system
   package changes are needed.

   ```bash
   cd /path/to/quartermaster
   uv sync --project ontology --locked --extra authority-foundation
   ```

   Expected: the isolated ontology environment synchronizes successfully.
   If it fails, report the dependency/tool error and command exit status;
   do not supply credentials or install system packages to unblock these tests.

2. **Run the provider's offline regression suite.** Working directory: that
   same Quartermaster checkout root. Cloud, identity and native SQL operations
   are mocked; no live approval or configuration is required.

   ```bash
   cd /path/to/quartermaster
   uv run --project ontology --locked --extra authority-foundation python -m unittest discover -s ontology/contracts/authority_foundation -p 'test_*.py'
   ```

   Expected: `OK`, with no live token acquisition or network/SQL connection. If it
   fails, report the test names, fixed error codes and exit status; redact
   credentials and do not retry against live resources.

Do not run the authored SQL or start a live witness from these test instructions.
Named-resource provisioning, permissions, approved finite retention/window,
live qualification and genesis need separate approval. This implementation
does not populate, publish or activate an ontology. The
[remaining population sequence](../docs/plan.md#current-checkpoint-independent-authority-provider-implementation)
still requires the draft-compatible catalog schema/loader and an approved live
load after the authority gate is satisfied.

## Operator SQL metadata preflight

`sql_preflight.py` is a standalone, default-off operator check for a separately
approved Fabric Government SQL database. It is not the delegated adapter, an I2
transport, a schema installer or a qualification runner. The existing editor,
offline inspection workspace, hosted OBO requirements and preparation blockers
are unchanged. Workspace `ontology` and database display name `ontology_catalog`
are context only; use the exact physical host and generated Initial Catalog
from the operator's private connection information.

The CLI checks an existing **AzureUSGovernment user** session against explicit
tenant/subscription IDs. It never signs in, changes cloud/account, chooses a
credential chain or falls back to a service identity. It requests a Government
SQL token and uses ODBC Driver 18 with encryption, certificate validation and no
connection retry. This is operator identity, **not hosted-user OBO**.

Only three fixed SELECT probes are available: a connectivity constant, a bound
database-name match, and counts of visible non-Microsoft tables/views/procedures
plus the database `VIEW DEFINITION` permission. There are no business-row reads,
object-name exports, caller-supplied SQL, writes, transaction methods, migration,
grants or cleanup scripts. Counts are permission-filtered and not an atomic
snapshot; **zero visible objects does not prove an empty database**. Denied or
unknown metadata visibility does not trigger grants or wider discovery.

### Offline validation

1. **Use the repository root**, with Python 3.13, uv and the existing locked
   ontology environment. These commands require no cloud approval or optional
   driver installation:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/contracts -p 'test_sql_preflight.py'
   uv run --project ontology --locked --no-sync python -m unittest discover -s ontology/adapters -p 'test_operator_sql_preflight.py'
   ```
   Expect `OK` for both mocked suites. If either fails, report the failed command
   and test failure, without private configuration or credentials.

### Separately approved operator run (not performed for this checkpoint)

1. **Obtain explicit target/access/read approval first.** From repository root
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`, confirm the
   intended existing Government CLI user session has approved access to the
   physical database. Azure CLI, Python 3.13, uv and system ODBC Driver 18 are
   prerequisites; system-package changes on shared hosts require coordination.
   Do not sign in, switch accounts, install system drivers or grant permissions
   implicitly. After approval to install the isolated Python extra:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   uv sync --project ontology --locked --extra sql-preflight
   ```
   Expect successful dependency resolution. On failure report only the failed
   command and sanitized package error.
2. **Prepare private target configuration in the same repository root.** Create
   `ontology/.local/preflight.local.json` using a local editor, owned by the
   operator and inaccessible to group/other users:
   ```bash
   mkdir -p ontology/.local
   chmod 700 ontology/.local
   ```
   Use this shape, replacing all placeholders privately; never commit or paste
   the completed file. The examples below are placeholders, not target settings:
   ```json
   {
     "profile": {
       "host": "<exact-government-database-host>",
       "database": "<exact-generated-initial-catalog>",
       "authority": "https://login.microsoftonline.us",
       "scope": "https://database.usgovcloudapi.net/.default",
       "encrypt": true,
       "trust_server_certificate": false,
       "hostname_validation": true
     },
     "allowlist": [
       {
         "host": "<same-exact-host>",
         "database": "<same-exact-initial-catalog>"
       }
     ],
     "expected_tenant_id": "<canonical-lowercase-tenant-uuid>",
     "expected_subscription_id": "<canonical-lowercase-subscription-uuid>"
   }
   ```
   Then run `chmod 600 ontology/.local/preflight.local.json`. Expect a regular,
   non-symlink file under the ignored directory, at most 16 KiB. Unknown or
   duplicate fields and invalid Government/TLS settings are rejected. If this
   step fails, report only the fixed validation code, not the file contents.
3. **Run only within the approved scope**, still from that repository root:
   ```bash
   uv run --project ontology --locked --extra sql-preflight python ontology/sql_preflight.py --allow-operator-preflight --config ontology/.local/preflight.local.json
   ```
   Expect one bounded JSON result with completed probe IDs, booleans/counts and
   caveats, or a fixed failure stage/code. Report that safe JSON and the exit
   status; do not report tokens, raw driver/CLI diagnostics or connection details.
   A failure stops without retry, SQL writes or a fallback identity. A successful
   result establishes only these operator connectivity/metadata reads—not
   workspace association, schema readiness, SQL history/atomicity/recovery,
   hosted authorization or permission to apply the ontology schema.

## Operator schema initialization tool

`operator_initialize.py` is a standalone, default-off operator CLI, not an
application/API entry point or an I2 runtime activation. Code Reviewer approved
implementation/tests and the successor plan per the supplied handoff.
The [single approved schema-only execution](../docs/testing-and-validation.md#fabric-schema-initialization-evidence)
is not standing live authority or operational-store qualification.
See the [strict permit contract](../docs/plan.md#oi-contract--closed-admission-and-executable-bytes)
and [offline evidence](../docs/testing-and-validation.md#operator-initialization-tool-offline-checkpoint).
The earlier successful metadata preflight does not authorize this tool.

The immutable registry permits only preliminary Q1–Q5/Q12b in `read` mode.
`initialize` repeats admission around nine fixed session controls and Q14,
submits the 38 pinned candidate DDL slices individually, then captures fixed
metadata/session checks and row-existence checks for all 29 tables. Any existing
`ontology_i2` namespace blocks, even empty or matching. Outside user objects,
unknown visibility, missing database CONTROL/SELECT/VIEW DEFINITION or owner
mismatch also block. There is no arbitrary SQL, retry, reconnect, resume,
adoption, repair, cleanup, rollback, seed, grants or activation.

Q14 captures transaction count/state into typed local variables before its full
projection. Both entry values must still be exactly `0`; all other session
checks remain mandatory. This is a fixed batch with one result set, no table
reads and no transaction repair. Its revised query-set fingerprint requires
fresh approved permits even though the pinned DDL artifacts are unchanged.
Editor comparisons and mocked tests did not qualify the full revised batch;
the recorded live attempt subsequently completed all three Q14 checks. This
does not identify the original mismatch's cause or authorize another attempt;
nonzero values or extra driver results still stop.

### Offline checks (no live approval needed)

1. **Purpose:** validate mocked behavior and unchanged catalog contracts.
   **Root:** `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
   **Prerequisites:** Python 3.13, uv and the existing locked ontology environment;
   no installs are needed. If missing, stop and arrange environment setup
   separately, rather than installing drivers or accessing cloud services.
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_operator_initialization*.py'
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/adapters -p 'test_*.py'
   uv run --offline --project ontology --locked --no-sync python -B -m unittest discover -s ontology/contracts -p 'test_*.py'
   uv run --offline --project ontology --locked --no-sync python -B ontology/contracts/validate.py
   ```
   Expect `OK` (53 focused tests **included in**, not additional to, 123 adapter
   tests; 291 contracts) and `Valid draft catalog: quartermaster-supply-chain 0.1.0`.
   Report a failed command, exit status and sanitized failing test IDs/tracebacks.
2. **Purpose:** observe the safe default without reading private inputs.
   Use the same root/environment; no cloud approval is needed.
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   uv run --offline --project ontology --locked --no-sync python -B ontology/operator_initialize.py
   ```
   Expected exit `1`, with exactly:
   ```json
   {"version":"1","disposition":"BLOCKED_BEFORE_DDL","code":"disabled"}
   ```
   Report only that output/exit status or sanitized launcher errors.

### Future invocation reference — not instructions to execute now

1. **Purpose/prerequisites/approvals:** before any future invocation, obtain
   separate target-specific access, evidence-custody and read approval; for
   initialization also obtain DDL/change-window approval explicitly accepting
   existing database CONTROL and a non-atomic committed prefix. Work only from
   `/home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch`.
   Require an existing AzureUSGovernment CLI **user** session matching the
   configured tenant/subscription and permit-bound user OID: this is operator
   user-role access, **not hosted OBO**. No sign-in, account switching or
   permission changes are implicit.

   The real connector supports only little-endian glibc Linux ARM64 (`aarch64`)
   or x86_64, CPython 3.13, Debian/Ubuntu unixODBC 2.3.12 nonlegacy LP64
   metadata/provenance and registered Microsoft ODBC Driver 18. Unsupported or
   inconclusive ABI checks fail closed. It uses ctypes, not the preflight
   pyodbc connector. Installed native behavior, private routing/TLS, SQL
   compatibility and effective live timing need separate qualification.
2. **Purpose:** privately prepare approved inputs, not generate approval.
   Under the same root, use an owner-only editor to prepare the config beneath
   `ontology/.local/` using the [preflight config shape](#separately-approved-operator-run-not-performed-for-this-checkpoint):
   exactly `profile`, `allowlist`, `expected_tenant_id`,
   `expected_subscription_id`; `profile` contains `host`, `database`,
   `authority`, `scope`, `encrypt`, `trust_server_certificate`,
   `hostname_validation`, and each allowlist entry contains `host`, `database`.
   Bind the exact private physical target; never print its host/generated
   catalog or the fixed-target snapshot. Require owner-only regular,
   single-link, non-symlink input files (each at most 16 KiB), safe traversal
   and a precreated owner-only custody directory on trusted local disk
   (ext*, XFS, btrfs or ZFS; not network/FUSE/tmpfs).

   Approvers must supply closed, hash-bound permits per the linked contract.
   Common fields are `version`, `permit_id`, `mode`, `approval_reference`,
   `operator_reference`, `config_sha256`, `expected_user_oid`,
   `not_before_utc`, `expires_utc`, `query_set_sha256`, `limits_id`,
   `custody_reference`. DDL also binds the read permit, source/candidate
   SQL/manifests and statement map hashes, `owner: "dbo"`,
   `schema_change_window_reference`, and literal-true
   `accept_existing_database_control`, `accept_non_atomic_committed_prefix`,
   `allow_session_controls`, `allow_verification_reads`. Windows are at most
   3,600 seconds and must fit the remaining attempt.

   **Optional standalone read** needs its own read permit. **Initialization**
   needs a fresh read permit plus a distinct DDL permit binding that read
   permit's exact bytes; a consumed standalone permit cannot be reused.
   There is no permit autogeneration or implicit approval.
   Expected result of preparation is private, reviewed inputs only, no SQL
   change. Report only fixed validation codes on failure, never file contents.
3. **Purpose:** reference the exact invocation for a separately approved future
   attempt. The filenames below are illustrative private paths, not existing
   permits. Choose only the approved mode; these are **not sequential steps**:
   ```bash
   cd /home/brandon/projects/fabric/quartermaster-fabric-foundry-gcch
   # Optional standalone read, only with its separate approval/permit:
   uv run --offline --project ontology --locked --no-sync python -B ontology/operator_initialize.py --allow-operator-initialization --mode read --config "$PWD/ontology/.local/preflight.local.json" --read-permit "$PWD/ontology/.local/operator-read.permit.json" --custody-directory "$PWD/ontology/.local/operator-custody"
   # Initialization instead, only with fresh read + DDL approval/permits:
   uv run --offline --project ontology --locked --no-sync python -B ontology/operator_initialize.py --allow-operator-initialization --mode initialize --config "$PWD/ontology/.local/preflight.local.json" --read-permit "$PWD/ontology/.local/initialization-read.permit.json" --ddl-permit "$PWD/ontology/.local/initialization-ddl.permit.json" --custody-directory "$PWD/ontology/.local/operator-custody"
   ```
   All path arguments must be absolute. `read` rejects `--ddl-permit`.
   `--offline` prevents uv dependency resolution online, **not** the tool's
   approved CLI token request/network connection.

   Expect one redacted JSON summary: `version`, `mode`, `disposition`, `code`,
   `attempt_id`, `confirmed_prefix`, `inflight_ordinal`, `closure_confirmed`,
   `capture_complete`, `artifact_hashes`, `custody_reference`, `caveats`.
   Exit `0` requires no error code, complete capture and confirmed closure.
   `READ_CHECKS_PASSED` is only a preliminary observation, not an emptiness
   certificate or DDL permit. All 38 confirmed DDL completions yield
   **`CREATED_UNVERIFIED`, not `VERIFIED_INERT_SHELL`**; even exit `0` needs
   subsequent independent offline reconciliation, and never activates a store.

### Custody, limits and failure handling

Single-use reservation is durable **only within the selected custody directory**,
not signed authority, SQL grants or global replay protection. Reservation precedes
credentials; failure/crash after reservation consumes the permit without refund.
Do not delete consumption records or move custody roots to retry.

Private custody uses `.operator-initialization.lock`,
`consumed-<permit_id>.json` and an attempt-UUID directory containing `pins.json`,
zero-based `NNN-intent.json`, `NNN-capture.json` (SELECT) or
`NNN-complete.json` (control/DDL), and `final.json` when durable finalization
succeeds. The terminal receipt extends the safe summary with `authorizations`,
`started_utc`, `observed_startup_utc`, `observed_final_utc`. Private authorization
records retain `attempt`, `label`, `permit_id`, `permit_sha256`,
`approval_reference`, `operator_reference`, `custody_reference`,
`not_before_utc`, `expires_utc`, `schema_change_window_reference`, `observed_utc`.
Keep snapshots, captures, physical names and private receipts out of shared
output; never print tokens, principals, raw CLI/native diagnostics or config.

Bounded canonical query envelopes are durably captured and acknowledged before
controller-side semantic admission, so rejected session-state or verification
values remain privately inspectable. Malformed envelopes/nonempty diagnostic
lists are rejected before capture submission. A capture file or completion ACK is **not admission
or verification**: the same projection/type/value checks must pass before any
next intent/SQL dispatch, and rejection keeps `capture_complete=false`.
Parsing and semantic checks share the existing one-second local allowance;
custody retains its separate existing ACK deadline. Older missing captures
cannot be recovered from a closed session.

The worker independently checks semantics before forwarding and, on rejection,
stops accepting execute commands while forwarding the bounded result with a
closed private `admission_error` completion status. The controller durably
captures it, independently checks it and honors either gate's rejection.
This optional status is query-only, not a bypass or a new public result field;
legacy successful frames are unchanged. PR #71 addressed only controller-side
ordering: older worker-rejected results may still be absent from custody.

The existing private final receipt may also contain one validated
`diagnostic_context`: task-bound `phase`, triggering ODBC `call`, permitted
`attribute` (or `null`), five-character `sqlstate`, signed `native_code` and
triggering `return_code`. See the [closed private contract](../docs/plan.md#closed-private-context).
Only a completely validated first unexpected record can supply these fields;
raw message text is never retained. Every unexpected record, including warnings,
still stops execution, except for the narrow connection-context notice policy
below. No new diagnostic CLI mode, flag or live authority is added.
Legacy receipts remain unchanged when no valid context is available.

For DBC-handle `SQLDriverConnectW` returning `SQL_SUCCESS_WITH_INFO` only,
SQLSTATE `01000` with native code `5701`/`5703` is an admitted informational
database/language-context notice, not target/permission evidence. Accept one to
eight fully validated notices only after terminal `SQL_NO_DATA`; a ninth record,
any other diagnostic, truncation or malformed record fails. The entire chain
shares the existing 1,024-byte UTF-8 text limit and remaining envelope allowance.
An unexpected complete record after admitted notices may supply private failure
context; admitted notices themselves are not retained. All postconnection and
metadata target/admission checks remain mandatory. See the
[bounded notice contract](../docs/plan.md#narrow-exception-to-unexpected-diagnostic-rejection).

The first validated context survives later cleanup faults without changing the
primary public error or closure/UNKNOWN rules. A first context with `phase=close`
describes teardown, not the original failure; cancellation overlap also does not
establish causation. The public JSON/error text excludes this private context.
Old receipts cannot acquire missing codes retroactively. Further live access
still requires fresh approval and fresh, non-reused permits.

The 1,860-second supervised phase (60 bootstrap + 1,800 connected capture)
**excludes untimed imports/precredential protection setup**, so is not a total
CLI wall-clock guarantee. Limits include 512 metadata rows, 16,384 UTF-8 bytes
per text value, 65,536-byte capture/summary envelopes and 8 MiB aggregate
private attempt files, not a bound on driver-internal allocation.
Supervisor/worker disable dumpability; the CLI launcher does so before exec,
but **post-exec Azure CLI nondumpability is not guaranteed**. Core limits do not
guarantee protection from privileged inspection/collectors, swap or persistence;
Azure CLI owns its cache, and complete token erasure is not guaranteed.

On failure, stop: report only exit status and the safe summary, for example
`disposition=BLOCKED_BEFORE_DDL, code=permit-invalid` or
`disposition=UNKNOWN, code=timeout` (illustrative excerpts, not full receipts).
`request-invalid` means check exact flags/absolute paths; `snapshot-invalid` or
`config-invalid` means inspect ownership/traversal/schema privately;
`permit-invalid`/`permit-expired`/`permit-consumed` require approval-owner
resolution, not editing around admission. `platform-denied`/`abi-unverified`/
`dependency-unavailable` require separate platform qualification, not bypasses
or automatic installs. `eligibility-denied` forbids adopting an existing schema.
Custody/capture/verification failures leave evidence incomplete.
`CONFIRMED_DDL_PREFIX` preserves confirmed progress; `UNKNOWN` preserves
in-flight/closure uncertainty. Process termination is **not server cancellation
or rollback**. Residual-state reads, remediation or another attempt require
separate reviewed authority; never retry/resume/clean up automatically.

## Validate locally

From the repository root, using Python 3.13 and uv:

```bash
uv sync --project ontology --locked
uv run --project ontology --locked python ontology/contracts/validate.py
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_catalog.py' -k test_composite_keys_require_all_endpoint_columns
```

uv manages a separate `ontology/.venv` and committed `uv.lock`. It does not
migrate the existing application's requirements files or root environment.

## I1 offline operational core (proposed synthetic contract)

[`operational_records.py`](operational_records.py),
[`operational_history.py`](operational_history.py) and
[`operational_example.py`](operational_example.py) are pure, explicitly invoked
library modules. Imports/default startup perform no I/O or activation.
The separately versioned
[`operational-direct-dependency.schema.json`](contracts/operational-direct-dependency.schema.json)
is **proposed synthetic version 0.1.0**, not a domain-approved row model,
SQL schema or HTTP envelope. Catalog Schema **1.0.0 is unchanged**.

### Usage and oracle

- Construct `OperationalValidator(operational_schema, catalog_schema,
  catalog_check)` with explicit retained schema dictionaries and the existing
  `contracts.validate.validate_catalog` check. Schema references must be local;
  the library does not load or fetch schemas.
- Call `synthetic_scenario(released_catalog, validator=...,
  store_generation=...)` with an **explicit already-published synthetic catalog**.
  It returns baseline/correction `GroupCommand` values and illustrative stamps;
  it does not read a fixture, publish, approve, create a pin or initialize a store.
  This is a callable constructor, **not a demo CLI**.
- Supply `GroupRepository` and `GroupAudit` implementations explicitly to
  `apply_group`. I1 itself supplies neither repository nor storage engine;
  [I2](#i2-disabled-sql-persistence-library) adds explicit synthetic SQL collaborators.
  `GroupCommand` requires the exact generation and all six expected record heads
  (zero for creation); corrections replace the entire group and link revisions.
  The repository's transactional clock, not the command, allocates checkpoints.
- Inspect retained `HistoryState` using `inspect_record` with explicit generation,
  checkpoint, effective instant and record UUID. Optional dataset selection
  requires both exact dataset UUID and manifest hash. Results are inspection-only,
  not execution permission; callers must enforce current disclosure/data admission.

The closed group is three entities (`supplier`, `part`, `program`), two
relationships (`supplies`, `requires`) and one `direct-dependency` evidence
record with null definition identity. Validation requires exact role/kind,
tenant/workspace/source-qualified identity, ordered complete typed composite keys,
full endpoint keys and evidence input revision/segment links. Strings, integers
and booleans are distinct; `true` is not integer `1`. Exact published release
bytes/hash, released source date/dataset/calculation declarations, contract/schema
hashes, source-snapshot and dataset manifests, and provenance must agree.
Canonical hashing preserves array order and exact values; it is not RFC 8785.

For the constructor's synthetic `2026-12-01T12:00:00Z` inspection instant:

| Recorded checkpoint | Quantity in `requires` and evidence |
| --- | --- |
| Before 10 | Unavailable; no earlier history invented |
| 10–24 | 2, baseline revision 1 |
| 25 | 3, linked correction revision 2; old bytes retained |

These results require an injected clock supplying the example's checkpoints 10
and 25. Effective intervals are half-open, within the synthetic December 1 day;
they are not inferred source history. Missing effective state, exact dataset
misses and history gaps never fall back to an older timeline or latest dataset.
`baseline-only`, `partial` and `unavailable` completeness/gaps remain explicit:
unavailable is not “no dependency.”

### Limits and failure handling

Only this fixed topology, inline upserts and string/integer/boolean properties
are supported; no delete, external payload or general graph executor exists.
Inputs are bounded to 1 MiB, integers to ±9007199254740991, UTC instants to
microseconds, segments to 32 per record and retained groups to 64.
Duplicate JSON keys, floats/nonfinite numbers and oversized integers (including
5,000-digit tokens) fail with fixed safe errors, not raw parser diagnostics.

`store-generation-conflict` / `revision-conflict` require explicit reconciliation,
not automatic retry. For `source-declaration-mismatch` / `integrity-mismatch`,
check exact retained declarations, bytes and manifests; do not silently repair
hashes or substitute fixtures. `contract-unsupported` means the variant is outside
this slice. `audit-unavailable` returns no mutation success; `commit-outcome-unknown`
must remain unknown, not be treated as rollback or retried automatically.

Repository state, clock and authoritative audit must stage/commit in the same
injected transaction and roll back on precommit failure. **This is a collaborator
protocol, not a storage/atomicity or tamper-proof guarantee.** I1 adds no driver,
storage implementation, external authority journal/fence, durable receipt/replay
service, API/UI route, launcher mode, live access or identity authority.
I2 supplies a bounded repository and injected fence contract, not a durable
external authority implementation.
Existing UI, SQLite and hosted flows are unchanged; no persistent-store setup or
user `npm test` run is needed for this pure-library slice.

### I1 validation evidence

Optional reproduction uses Python 3.13 and the isolated uv environment above.
From the repository root, after `uv sync --project ontology --locked`:

```bash
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_operational*.py'
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
uv run --project ontology --locked python ontology/contracts/validate.py
```

The historical final I1 Unit Tester handoff reports **33 focused tests, 120 full
contract tests, catalog validation, diff and all-16-untracked-file whitespace
checks PASS** on `feat/ontology-operational-core`, baseline
`aec56324792e6f38c67282b29e0673dd974290fb`, then with I1 changes uncommitted.
I1 subsequently merged in PR #53; these counts describe that earlier run.
Code Reviewer approved all six I1 artifacts after exact role/kind, bool/int
equality and bounded integer parsing fixes; the final read-only review did not
rerun tests. Architect approved conformance of the original fixes.
These are offline/mock results, not SQL platform qualification or business
approval. No tests were run by this documentation author. The historical pending
I1/I7 documentation-review status is superseded by I1's reviewed documentation
merging in PR #53. I5 subsequently merged in PR #57; its earlier pending
documentation-review narrative is historical.
I2's separate authorization and evidence follow below.

## I2 disabled SQL persistence library

Reviewed checkout: `feat/ontology-sql-persistence`, baseline
`4904e45b2b4393b86b71de5757fde9232f47ee0f`, following the user's
merged-PR-#53/proceed-I2 instruction. This is library/artifact implementation,
**not live Fabric SQL acceptance**. Catalog Schema **1.0.0**, I1's proposed
operational schema **0.1.0**, canonical hashing, local SQLite and hosted synthetic
Gold behavior remain unchanged. No DB, API, UI, launcher or startup changes exist.

### Supported scope

- [`sql_contract.py`](sql_contract.py) closes the capability set to
  `append-direct-dependency-group`, `inspect-direct-dependency`,
  `lookup-direct-dependency-receipt` and `rehearse-synthetic-manifest`.
- [`sql_repository.py`](sql_repository.py) implements I1's injected repository
  and audit protocols for the same six-record group only. A first append can
  explicitly import an already-published **synthetic mock** revision-1 release
  and make the first assignment; this is not publication or approval.
  Each whole-group append registers/seals an exact dataset and explicitly
  binds/rebinds it, retaining immutable release, snapshot, revision, segment,
  endpoint, evidence-link, audit and receipt bytes.
- Exact source-qualified identities, typed complete keys, release/source
  declarations and dataset/snapshot manifests must match retained bytes and
  their relational projections. Heads have independent expected revisions.
  Bounded dataset membership readback normalizes UUID-string order rather than
  assuming SQL `uniqueidentifier` order is lexical; missing, duplicate, extra
  and overflow rows still fail.
- Inspection requires explicit generation, recorded checkpoint and effective
  instant; optional dataset selection requires both UUID and manifest hash.
  Current heads/admission and the persisted as-of assignment/binding are checked
  together, without substituting the current dataset for an exact historical
  selection. Current dataset withdrawal denies historical inspection and
  receipt disclosure, even when the old checkpoint was sealed; state is checked
  again before delivery. Retired-history inspection requires explicit current
  history admission and never grants execution permission.
- History remains bounded to 64 groups and 8 MiB total, with I1's per-document
  limits and explicit completeness/gaps. No paging, latest/default fallback or
  invented pre-baseline history is supplied. The 10/25 example checkpoints come
  from an injected test clock; `SqlClock` increments transactionally by one.

### Explicit construction and callable usage

This is a Python collaborator contract, **not a CLI or HTTP endpoint**.
Construct `SqlDependencies` explicitly with a synthetic client, validated
Government profile and immutable exact host/database allowlist, I1 validator,
matching `RetainedFormat`, current admission policy, independent authority fence
and transactional clock. There are no defaults, environment lookups, connection
strings or credential chains. Do not supply private connection identifiers in
examples or adapt SQLite/the delegated live connector into this boundary.

`GovernmentDatabaseProfile.validate` in
[`adapters/sql_profile.py`](adapters/sql_profile.py) requires an exact allowlisted
pair, the Government Fabric database suffix, Government authority/SQL scope,
encryption and hostname validation with server-certificate trust bypass disabled.
Its `begin` calls only injected `begin_synthetic` with `SERIALIZABLE` and a
15-second timeout; these are mock transport requirements, not verified isolation
or authentication. `SqlSession` must bound fetch allocation and normalize UUIDs,
bytes, counters and bits at the injected boundary.

Illustrative calls below assume explicitly constructed synthetic inputs and
collaborators; they do not load files, initialize storage or authorize a client:

```python
from sql_repository import append_group, SqlHistoryRepository
from sql_migrations import check_artifact, check_upgrade
from sql_rehearsal import rehearse

result = append_group(command, selection=selection, dependencies=dependencies)
reader = SqlHistoryRepository(dependencies=dependencies)
inspection = reader.inspect(
    store_generation=generation, actor_ref=mock_actor_ref,
    selection=current_selection, group_uid=group_uid,
    checkpoint=checkpoint, effective_at=effective_at, record_uid=record_uid,
)
receipt_bytes_or_none = reader.lookup_receipt(command, selection=selection)
artifact = check_artifact(sql_bytes=sql_bytes, manifest_bytes=manifest_bytes)
reconciliation = rehearse(source_inventory, target_inventory, validator=validator)
```

`Selection` carries namespace/use-case/binding UUIDs and the expected catalog,
assignment and binding revisions; the command separately carries generation and
all six record heads. First import uses `import_release=True`, catalog revision
1 and assignment/binding heads 0. A correction uses `import_release=False`,
assignment revision 1 and the exact preceding binding head. Use a new
command-bound repository per mutation; `append_group` constructs one and calls
unchanged I1 `apply_group` with `SqlGroupAudit`.

`CurrentAdmission.admit` must check current catalog/source/history, program/data,
publisher selection and current/proposed target scope inside the locked
transaction and before delivery. Stored handles grant nothing.
`AuthorityFence` must independently check a gap-free current watermark, retain
canonical intent before SQL commit and acknowledge the verified outcome before
success. The mock fence proves neither durability nor permissions; no external
journal, recovery coordinator or real governed routines are supplied.

### Artifact checks and rehearsal, not migration

[`0001_i2_direct_dependency.sql`](migrations/0001_i2_direct_dependency.sql) and
its [manifest](migrations/0001_i2_direct_dependency.manifest.json) are authored
physical format `i2-direct-dependency-1` artifacts only. They supply no
StoreState seed, grants or transaction-owning routines. Do not execute them.
[`check_artifact`](sql_migrations.py) checks caller-supplied bytes/checksum and
manifest claims without parsing/executing SQL; execution and activation remain
false. `check_upgrade` accepts explicit generation/version, retained-before/after
formats, active format IDs and an unchanged-history claim. It only assesses
same-version reader preservation: changed/dropped readers, validator/canonicalizer
drift, rewrites, other versions and downgrades fail closed. It permits no writes
or activation and does not independently inspect a database.

[`rehearse`](sql_rehearsal.py) compares caller-supplied `SyntheticInventory`
source and independently supplied target: exact counts, full keys, revisions,
segments, hashes, selections, audit envelopes, receipts, provenance and gaps.
The result is an inspection-only canonical manifest/hash, not an import permit
or durability/permissions proof. It reads no SQLite, Delta, SQL, files or
environment and moves no data. Comparing an inventory with itself does not
prove migration; legacy history conversion is refused.

### Errors, limits and troubleshooting

| Safe result/error | Required handling |
| --- | --- |
| `profile-denied` | Check protected exact allowlist, Government authority/scope and TLS flags; never broaden to wildcard/commercial settings. |
| Generation/revision/assignment/binding conflict | Reconcile explicit expected state; no automatic retry, reassignment or target substitution. |
| `source-declaration-mismatch`, `integrity-mismatch`, `release-unavailable` | Compare retained exact bytes, normalized projections, declarations and manifests; do not repair hashes or replace with fixtures. |
| `admission-denied`, `authority-unavailable`, `binding-unavailable` | Stop disclosure/mutation; current denial, withdrawal or unresolved fence cannot be bypassed with historical state. |
| `audit-unavailable`, `storage-unavailable`, `capacity-unavailable` | Return no success; do not truncate history or substitute another store. |
| `commit-outcome-unknown` | Keep **UNKNOWN**; no replay/retry or assumption of rollback. Exact same-generation/request/input receipt lookup is inspection only. `None` also means UNKNOWN, not rollback. |
| `migration-artifact-invalid`, `schema-incompatible` | Stop at the pure check; do not rewrite old bytes, regenerate hashes or activate a schema. |

Broader lifecycle editing/review/publication/retirement, reassignment/unassignment,
unbind, withdrawal mutations, deletion/redaction, arbitrary graphs/SQL, external
payloads, partial writes, bootstrap, replay, recovery/unfencing and actual
migration/schema activation are refused. Authenticated/live transport, OBO,
permissions, direct-DML denial, SQL syntax/constraints/locking/collation and
recovery remain unqualified. Synthetic `mock-import` provenance is not domain
approval or human security/privacy/retention/holds/deletion policy approval.

### I2 supplied independent validation

For optional independent reproduction (not run by this author):

1. Use the repository root, Python 3.13 and uv; no SQL/cloud/identity approval
   or credentials are needed for these synthetic/static suites. Prepare only
   the isolated environment with `uv sync --project ontology --locked`.
2. From that same root, run:

   ```bash
   uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_sql_*.py'
   uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'
   uv run --project ontology --locked python -m unittest discover -s ontology/adapters -p 'test_sql_profile.py'
   uv run --project ontology --locked python ontology/contracts/validate.py
   ```

3. Expect passing unittest summaries and catalog validation. Report the failing
   command and safe error/traceback with private identifiers removed; do not
   connect to SQL to troubleshoot these mocks.

The final Unit Tester handoff reports **26 SQL-focused / 146 full contract /
2 profile tests**, catalog validator and whitespace checks **PASS**. The full
suite emitted two unclosed SQLite `ResourceWarning`s without failures; no
unrelated fix is included. Counts are observations, not permanent targets.
No npm tests are needed: this slice makes no UI changes.

Code Reviewer **APPROVED all 11 artifacts** (seven implementation/artifact files
and four test files). Architect conformance **APPROVED** after current-withdrawal
denial, current/historical binding and source-projection checks; the nonlexical
UUID ordering issue is fixed. These approvals and static/mock runs are not
SQL execution or live acceptance. I2 PR #54 is merged per the user; the supplied
prior summary records its documentation approved, without inventing a new
reviewer-specific record. I3's separate authorization and evidence follow.

## I3 disabled authenticated read-boundary contracts

Implemented against [API contract §12](../docs/api-contract.md#12-bounded-i3-disabled-authenticated-read-boundary-contracts):

| Module under `ontology/api/` | Responsibility |
| --- | --- |
| [`authenticated_contract.py`](api/authenticated_contract.py) | Strict frozen DTOs, selectors, page state and fixed safe errors; unknown fields/coercion rejected. |
| [`authenticated_boundary.py`](api/authenticated_boundary.py) | Explicit protected settings/collaborators and fail-closed read lifecycle. |
| [`authenticated_reads.py`](api/authenticated_reads.py) | Descriptor admission, retained-artifact/provenance validation, bounded projections and paging. |
| [`authenticated_http.py`](api/authenticated_http.py) | Default-empty router factory and prefix-wide buffered `AuthenticatedHttpGuard` for ephemeral tests. |

`create_authenticated_router()` returns an empty router by default without
resolving collaborators. An explicitly enabled mock test harness requires a
complete `BoundaryDependencies` bundle, `MockOnlyPermit`, trusted transport
inspector and outer guard; enabling the router alone does not open reads.
There is **no active route, application mount, launcher mode or activation
command**. Tests construct the ephemeral app with docs/OpenAPI disabled.
The existing local API/workspace still uses mock actors, not these contracts.

### Thirteen bodyless GET contracts

The following paths are relative to `/ontology/v1` **in the test harness only**.
Every success is 200 with the named strict DTO and required nullable members.

| GET path | Query selector | Success DTO |
| --- | --- | --- |
| `/capabilities` | None | `Capabilities`, no registered tools |
| `/catalogs` | Page | `Page[CatalogCapability]` |
| `/use-cases` | Page | `Page[UseCaseCapability]` |
| `/catalog-schema` | Optional registered `schema_version` | `SchemaView` |
| `/catalogs/{id}/versions` | Page | `Page[VersionSummary]` |
| `/catalogs/{id}/versions/{v}` | Aggregate | `CatalogView` |
| `/catalogs/{id}/versions/{v}/history` | Page | `Page[HistoryEvent]` |
| `/use-cases/{id}/assignment` | Aggregate | `AssignmentView` |
| `/use-cases/{id}/history` | Page | `Page[HistoryEvent]` |
| `/use-cases/{id}/sources/{source_id}/binding` | Aggregate | `BindingView` |
| `/use-cases/{id}/sources/{source_id}/binding/history` | Page | `Page[HistoryEvent]` |
| `/records/{uid}` | Record, required | `RecordView` |
| `/records/{uid}/history` | Page | `Page[RecordRevisionSummary]` |

- **Aggregate:** no query for current state, or paired `store_generation` UUID
  and `checkpoint` for historical inspection at/before the captured frontier.
- **Page:** aggregate selectors plus optional `limit` (1–100, default 50), or
  `cursor` alone. No mixed cursor/limit/selectors, offsets, totals or latest restart.
- **Record:** required generation, checkpoint and `effective_at`; optional
  `dataset_uid` and `dataset_manifest_hash` must occur together.
- Schema selection is explicit registered version or the protected configured
  default, never latest/discovery. HTTP counters use canonical unsigned decimal
  syntax; UUID/hash/UTC/ID rules and safe-integer bounds apply.

All requests are bodyless; unknown/duplicate query keys, incomplete selector
pairs, duplicate bearer headers and ambiguous paths fail rather than normalize.
No mutations, identity/grant endpoints, receipt lookup, binding candidates,
published-document convenience routes, tools, context/plan/execution tokens,
CORS/preflight grants, HEAD, redirect aliases or documentation routes are added.

### Injected configuration, trust and delivery

**Protected settings are mock-only inputs, not deployable configuration.**
Nothing reads environment, files or credentials. `BoundarySettings` explicitly
binds one tenant/workspace, Government issuer/authority, API audience, approved
clients, delegated `access_as_user` scope, HTTPS Hosts/origins, exact profile
allowlist, certificate-version reference, retained format/source registry and
limits. The pure `GovernmentDatabaseProfile.validate` checks Government database
suffix, authority/SQL scope and TLS flags against an exact host/database pair;
it establishes no connection or verified TLS/permissions.

All collaborators are explicit; missing ones fail closed:

- `ApiTokenVerifier.verify` supplies a verified delegated caller under the mock
  contract; I3 performs no JWT signature/key/issuer infrastructure or cryptography.
- `CurrentPolicy.load/admit/recheck` owns current operation, metadata, history,
  source, all-required-program and linked-target decisions. IDs are lookup keys,
  not grants; workflow roles or metadata admission do not confer data admission.
- `CertificateObo.acquire` supplies a request-local context-managed mock lease,
  bound to the same caller/assertion, protected profile and certificate version.
  No actual OBO/token acquisition or MI/SP/password/CLI fallback exists.
- `ReadAuthority.check` supplies independent clear generation, watermark,
  fence revision and status fingerprint; generation equality alone is insufficient.
- `SyntheticReadFactory.open` supplies an immutable in-memory `ReadSnapshot`
  with descriptors, projections, selected status and separate current status.
  It is not I2's SQL abstraction, SQLite or a delegated adapter.
- `FormatRegistry` supplies exact retained schema bytes/identity, existing
  catalog and I1 operational validation, registered source declarations and
  conjunctive record program scope; no discovery or patched schemas.
- `ReadAudit.attempt/complete` requires attempt acknowledgement before reading
  and completion acknowledgement before success. It receives safe references,
  digest/stamp/epoch and fixed results, not raw identity/assertions/rows.
- `CursorProtector.issue/resolve` owns opaque-state integrity/expiry under mocks.
  Clock, cancellation, correlation UUID source, diagnostics and transport facts
  are also injected. No qualified production implementation is supplied.

Ordering is transport/syntax → caller verification → current operation admission
→ independent authority → audit attempt → mock OBO lease → synthetic snapshot.
Before projection, the complete descriptor closure must be admitted, including
actual prior/new pins, releases, sources, datasets, endpoints and exact linked
record revision/segment inputs. Metadata descriptors cannot substitute for
record/input descriptors. Exact retained bytes/hashes, source snapshot-column
and declaration equalities, manifests, contracts and lineage must agree.
Canonical hashing is consistency checking against supplied trusted artifacts,
not storage authenticity or tamper-proof history.

Pages filter before payload/cursor construction and scan at most 200 candidate
descriptors. Every reported gap, including null-ended redaction/disposition,
requires protected `GapProvenance` matching route, operation, selectors, stamp,
policy epoch and limit, plus its registered target's fully admitted closure and
explicit gap-disclosure decision. A hidden or unattributed gap cannot become
public, silently disappear into “complete” history, or yield a cursor-only page;
failure to establish safe coverage suppresses the page.

Historical selections keep their own revisions, pin and health at the selected
checkpoint, separately from current publication/assignment/binding/dataset health.
A historical binding can retain its old pin after valid rebind/reassignment;
current binding health is checked against the **current binding's own target**.
Current stale pins fail. Retired/withdrawn historical data requires explicit
current history/data admission and remains inspection-only; this does not
broaden I2's current-withdrawal denial. Preserve null targets, independent
counters, unknown content revisions, mock-import facts, actual event times,
gaps and stored segment numbers. No effective carry-forward, fabricated
pre-baseline history, latest dataset or generation remapping is supplied.

The whole result is buffered. Current policy, reader status and independent
authority are rechecked around audit acknowledgement and cleanup, with caller/
lease expiry, deadline and cancellation checks. Acquired snapshot/lease resources
close once; cleanup failure discards success. These observations are not an
atomic transaction with HTTP delivery or proof against every concurrent change.

Opaque cursors bind subject/tenant/workspace/route, normalized query/limit,
policy epoch, generation, fixed checkpoint, relevant status fingerprint and last
admitted stable key. Lifetime is at most five minutes and caller/lease validity;
each continuation reacquires a request-local lease and current admission.
Tamper/replay/expiry mocks do not qualify cursor cryptography or persistent state.

### Synthetic wire examples (not activation instructions)

These are illustrative test-harness messages, not requests to a running service.
Bearer assertions are deliberately omitted; the harness injects mock trust only.

```http
GET /ontology/v1/capabilities HTTP/1.1
Host: ontology.example.invalid
```

Illustrative 200 body:

```json
{
  "contract": "ontology-v1-proposed",
  "mode": "authenticated-synthetic-proposal",
  "stamp": {
    "store_generation": "00000000-0000-4000-8000-000000000001",
    "recorded_checkpoint": 25
  },
  "correlation_id": "00000000-0000-4000-8000-000000000002",
  "catalog_schema_versions": ["1.0.0"],
  "registered_tools": []
}
```

A bodyless `GET /ontology/v1/catalogs?limit=1&cursor=mock-cursor` mixes exclusive
page alternatives and returns 422, without verifier/reader access:

```json
{
  "code": "selector-invalid",
  "message": "Invalid selector.",
  "request_id": "00000000-0000-4000-8000-000000000003",
  "correlation_id": "00000000-0000-4000-8000-000000000004",
  "retryable": false,
  "outcome": "not-applicable",
  "issues": [],
  "issues_truncated": false,
  "detail": null
}
```

### Safe errors, limits and troubleshooting

Every guarded-prefix HTTP response, including failures, carries
`Cache-Control: no-store`, fresh server `X-Correlation-ID` and
`X-Ontology-Contract: ontology-v1-proposed`. Errors use the strict `Error`
envelope above, never reflected values, raw framework `detail` or tracebacks.
The HTTP guard currently emits `detail=null`; typed bounded history-detail DTOs
do not establish that gap/stub details are delivered.

| Safe failure | Handling in mock development |
| --- | --- |
| 400 `request-invalid`; 413 `request-too-large`; 415 `media-type-unsupported` | Keep GET body empty; inspect bounded synthetic syntax/media settings, not real credentials. |
| 401 authentication/reauthentication; 403 scope/delegation/origin denial | Check injected verifier, lease, policy and transport fixtures. Never bypass denial or substitute an identity. |
| 404 `resource-unavailable` / `operation-unavailable`; 405 `operation-unavailable` | Hidden targets disclose no existence detail. Unsupported methods advertise only `Allow: GET`; no reader access for unmatched routes/methods. |
| 409 generation/pin/binding conflict or `cursor-stale` | Reconcile explicit mock state; no automatic retry, fresh page or rebind. |
| 410 history/effective-state/format unavailable | Preserve unavailable history; no older/latest timeline, dataset or old-generation remapping. |
| 422 `selector-invalid` / `storage-format-unsupported` | Fix explicit selectors or version grammar/storage bound, never trim or repair values. |
| 502 `integrity-mismatch` / `evidence-invalid` | Check exact retained artifacts, descriptor closure and source/lineage proofs; no hash repair or fixture fallback. |
| 503 audit/authority/capacity/storage/delegation unavailable | Stop delivery; missing fence, unacknowledged audit or unresolved safe page coverage is not success. |
| 504 `deadline-exceeded`; 500 `internal-error` | Check injected clock/cancellation and cleanup behavior; never release buffered success or raw exceptions. |

Version strings require the catalog grammar **and a separate 128-character
storage bound**, including nested pins and collaborator outputs. A 129-character
path version returns 422 `storage-format-unsupported` with exactly
`issues=[{"path":["catalog_version"],"code":"range"}]`; no submitted value or
private field name is reflected. Corrupt output is a safe server-side failure,
not a client validation disclosure.

Request/serialized success are bounded to 1 MiB; Error to 8 KiB, fixed messages
to 256 characters and issues to 20. Configured mock deadlines cannot exceed
60 seconds total / 15 seconds reading. No streaming, retries, SQL driver,
network/credential use, storage activation, mutations, UI or hosted changes
are delivered. Protected mock permits cannot prove collaborators incapable
of I/O. Real authentication, OBO, TLS, SQL permissions/locking, durable audit,
recovery fences and cursor cryptography remain unqualified. The separate offline
I4 library below does not activate I3 or close any live gate.

### I3 supplied independent evidence and review status

Evidence applies to the **then-current uncommitted working-tree bytes, including
untracked I3 files, based on HEAD
`03d0597d36cdb9d84f15fc0cef7c92f68a24c65a`**. HEAD identifies the baseline,
not the tested I3 contents or a merged I3 commit. These are not
documentation-author runs. Unit Tester independently authored
`test_authenticated_contract.py`, `test_authenticated_boundary.py`,
`test_authenticated_reads.py` and `test_authenticated_http.py` under `ontology/api/`.
Backend authored the four implementation modules above.

Reported commands from the repository root (Python 3.13, isolated uv project,
API extra and `api-test` group for API suites) and observations:

| Command | Unit Tester-reported result |
| --- | --- |
| `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_authenticated_*.py'` | 85 PASS |
| `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'` | 114 PASS |
| `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'` | 146 PASS |
| `uv run --project ontology --locked python ontology/contracts/validate.py` | PASS |
| `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_authenticated_reads.py' -k test_record_and_record_history_reject_registered_snapshot_column_mismatch` | 1 PASS; one method covers record and record-history registered snapshot-column mismatch rejection; subset, not an additional disjoint total |
| `git --no-pager diff --check` | PASS; tracked whitespace only |
| `git --no-pager diff --no-index --check /dev/null ontology/api/test_authenticated_contract.py` | PASS |
| `git --no-pager diff --no-index --check /dev/null ontology/api/test_authenticated_boundary.py` | PASS |
| `git --no-pager diff --no-index --check /dev/null ontology/api/test_authenticated_reads.py` | PASS |
| `git --no-pager diff --no-index --check /dev/null ontology/api/test_authenticated_http.py` | PASS |

The exact whitespace commands above were supplied by the original tester;
the tracked check alone does not cover untracked files.
The original tester confirms that the targeted 1, focused 85, full API 114,
contracts 146, validator and whitespace results were all obtained **after both
the validated-history snapshot fixture and positive gap-provenance fixture
edits**, against those then-current working-tree bytes, including untracked
files. No later test edits or implementation changes were reported.
Two unclosed SQLite `ResourceWarning`s occurred in the contracts suite without
failures; their pre-existing origin is **not established**. Counts describe
that run, not permanent targets. No installs/tests/commits/pushes were performed
by this documentation author; no browser test is required by this no-UI slice.

**Review dispositions:** Architect conformance **APPROVED**; final Code Reviewer
verdict **APPROVED all eight implementation/test artifacts, no blocking
findings**, per the updated handoff. The final snapshot-column-validated history
fixture is closed; gap-provenance fixture alignment preserves negative assertions.
These approvals are separate from Unit Tester's reported 85/114/146 evidence.
**I3 PR #55 subsequently merged**, with supplied main merge commit
`8db4abb55aa34abb3239a5b0a3bb22098eed5585`; its plan, README and roadmap
approvals are complete and all seven CI checks passed, per the handoff.
The earlier working-tree runs are historical evidence, not fresh runs against
that merge. The current review gate is I5 documentation/evidence review below,
not reopening I3 approval. Human policy and live qualification remain open.

## I4 default-off internal synthetic dependency library

Implemented against [API contract §13](../docs/api-contract.md#13-bounded-offline-i4-internal-library-contract-only),
especially its §13.6/§13.7 outcome and proof boundaries. Planning/specification
headers describe their authoring checkpoints; the supplied approved
implementation/test dispositions above describe this delivered library.

| Module | Implemented responsibility |
| --- | --- |
| [`dependency_resolution.py`](dependency_resolution.py) | Detached immutable pins, contexts, plans and phase-distinct metadata/selected-group proofs; pure release, manifest, payload, retained-history and physical-envelope verification. |
| [`dependency_execution.py`](dependency_execution.py) | Disabled-by-default async Python calls, explicit mock authority/audit, bounded issuance and buffered evidence results with final checks. |
| [`adapters/synthetic_dependency_sql.py`](adapters/synthetic_dependency_sql.py) | Driver-free request-local reader using static parameterized SELECT contracts over existing I2 canonical projections. |

This is **not an API**: no new routes, UI, launcher mount, startup wiring,
model/SDK, cloud/identity integration, network client, SQL driver, schema
execution, mutations or storage expansion. I3's thirteen-GET allowlist and empty
registered-tools capability, shared I2/I3 modules, local SQLite, fixture tools,
delegated Gold adapter and hosted runtime remain unchanged.
`quartermaster-gold` / `dbo.qm_gold_exposure_evidence` identifies registered
logical evidence provenance, not a live Gold table queried by I4.

### Construction, preparation and separate execution

`DependencyExecutionService()` defaults to
`DependencyExecutionSettings(enabled=False)` and makes zero collaborator calls.
Disabled operations return `unsupported` / `operation-unavailable`.
An explicitly enabled synthetic instance requires the complete
`DependencyExecutionDependencies`: protected exact registration(s),
`DependencyMockPermit`, `GovernmentDatabaseProfile` and exact immutable
host/database allowlist, reader, independent current authority, audit,
`OperationalValidator`, matching `RetainedFormat`, clock and cancellation.
Nothing discovers settings, credentials or a connection from the environment.
The `delegated-sql` extra in the reported adapter test commands below does not
give this reader a driver or live transport.

The reader accepts only an injected `SyntheticSqlClient`/`SqlSession` with the
existing profile/TLS/Government checks and mock `SERIALIZABLE` session contract.
The authority must independently attest current metadata/source/provenance,
program/data and required history scope/status, including after session close.
A cached attestation or closed-session snapshot is insufficient.
These collaborators are mock contracts, not actual authentication, OBO,
durable audit/fence or SQL isolation guarantees.

Illustrative **in-process synthetic calls**, not a launcher or HTTP recipe:
assume an explicitly constructed `service`, protected `call` context and
registered `use_case_id`; stop on any `DependencyFailure`.

```python
offers = await service.discover_sources(call=call, use_case_id=use_case_id)
# Caller explicitly selects an offered source; no sole-source auto-selection.
context_result = await service.get_semantic_context(
    call=call, use_case_id=use_case_id, source_id="quartermaster-gold",
)
# Proceed only with a non-null context after inspecting its exact semantics.
context = context_result.context
plan = await service.prepare_dependency_plan(
    call=call, use_case_id=use_case_id, context=context,
    expected_pin=context.pin, operation="supplier_dependencies",
    source_id="quartermaster-gold", supplier_id="DEMO-SUP-001",
)
```

Discovery, context and preparation return `payload_validation="not-performed"`.
They verify current release/declarations, assignment/binding, manifests,
contracts and available lineage references, but read **no operational group,
record, segment, historical envelope or evidence payloads**. Preparation checks
current program/data eligibility without reading those payloads. Quantity,
typed-key agreement, effective segments and evidence input closure remain
unverified. Metadata admission alone never grants execution permission.

Display and explicitly review the exact prepared values locally before the
separate call below. Review reads no rows, creates no persisted authority and
is a caller workflow, **not server-proven human approval**:

```python
result = await service.execute_query_plan(
    call=call, use_case_id=use_case_id, plan=plan,
)
```

Contexts/plans are instance-issued, detached, purpose/subject/policy/expiry-bound
mock records, not bearer tokens or grants. Claims live at most five minutes;
plan expiry cannot exceed context/admission validity. Context and plan issuance
tables each cap at 64 entries; expired entries are reclaimed before capacity
checks without reviving them or evicting valid entries. Argument/source/pin
changes require new preparation and review, not repair or automatic retry.

### Execution proof, bounds and outcomes

Only separately requested execution can load the complete admitted selected
six-record canonical group and its required retained history. Before returning
any containing payload, static selection gates all six distinct protected roles
(`supplier`, `part`, `program`, `supplies`, `requires`, `direct-dependency`)
against protected registration, persisted canonical identities, exact membership
and record/segment representations. Supplier, fixed-date and all-required-program
scope apply to every included timeline/input, including predecessors. Forged
role labels or one admitted program cannot unlock a different/mixed closure;
later Python validation is not a substitute for this pre-read gate.

Execution and final delivery both reuse unchanged `OperationalValidator` and
`validate_history`: baseline revision 1, correction/prior links, previous hashes,
checkpoint/time ordering, exact historical manifests/member selections,
physical identities/records/segments/endpoints/input links, provenance and
ChangeSet envelopes must agree. Group-local history and audit predecessor
chains are distinct; an external audit predecessor that cannot be proven within
the admitted bounded closure fails closed, without broader reads.

- Preflight exact history inventory/lengths **before the first payload fetch**:
  at most **64 groups / 8 MiB**, including bounded physical/envelope allocation;
  no unbounded load then slice. Each canonical value remains at most 1 MiB.
- Evidence allows **200 rows / 16 columns**; the 201st-row overflow sentinel
  fails before deduplication. No truncation or partial answer.
- Canonical comparisons preserve I2 ASCII-escaped UTF-8 bytes; SQL text passes
  through `varchar` before binary conversion, not direct UTF-16 binary encoding.
- Input/output is bounded to 1 MiB, each read to 15 seconds and the overall mock
  operation to 60 seconds with injected clock/cancellation.
- Final delivery revalidates the full selected/retained-history/physical proof
  and evidence connection. Immutable proof bytes may be reused; current
  authority/status cannot. Fresh checks continue through required audit,
  rollback/close and independent **post-cleanup** recheck. Any late failure
  discards the entire buffered answer.

The user-approved oracle is **2026-12-01T12:00:00Z**, dataset version
`quartermaster-starter-v1`, calculation `direct-dependency-v1`: explicit baseline
D1/S1 selection yields quantity **2** at synthetic checkpoint 10; explicit
corrected D2/S2 binding and new preparation/review yield **3** at 25. Storing a
correction alone selects nothing. The old plan fails after rebind, including
away-and-back; old-checkpoint inspection remains 2, not execution authority.
This approves only the synthetic row contract/scenario, not production/domain
policy or general historical execution.

Success is `DependencyResult.status="answered"`, mode `offline-synthetic-i4`,
`payload_validation="complete-selected-group-validated"`, with exact pin/stamp,
programs/parts, evidence quantity and record/revision/segment, snapshot/dataset/
ingest/calculation provenance, retained mock origin, completeness, admitted gaps
and scoped limitations. It adds no field to the proposed S4 HTTP evidence DTO.
Baseline-only/partial history is not relabeled complete; gaps cannot excuse a
missing required predecessor. No global impact, readiness or delivery-slip
claim follows; `schedule_impact_calculated` remains false.

**This adapter cannot prove absence and never emits
`no_matching_authorized_evidence` or an empty successful answer.** For example,
an unproven synthetic supplier selection returns this failure shape (illustrative
correlation ID), not “no dependencies”:

```text
DependencyFailure(
    outcome="evidence_unavailable", code="selection-unproven",
    correlation_id="00000000-0000-4000-8000-000000000001",
    message="Unable to determine dependencies from the approved selection.",
)
```

The failure does not distinguish an absent supplier from missing/corrupt or
inaccessible closure. Empty evidence after a valid matching proof is invalid
evidence, not verified no-match. Genuine absence proof needs separate scope;
no wider supplier/history reads, new indexes or fallback are authorized.

### Common failures and troubleshooting

| Internal outcome / example code | Handling |
| --- | --- |
| `unsupported` / `operation-unavailable`, `contract-unsupported`, `profile-denied` | Check explicit mock bundle, protected registration, exact allowlist and supported mapping. Expected helper incompatibility is safe unsupported, not raw `ValueError`; never broaden mappings/profile or enable a live client. |
| `access_denied` / `scope-denied` | Stop; metadata access is not data/history admission. Do not fetch hidden payloads to diagnose scope. |
| `stale_conflict` / `pin-conflict`, `binding-conflict` | Reconcile current explicit selection; any new attempt requires fresh preparation/review. No refresh-and-retry or latest/default selection. |
| `evidence_unavailable` / `selection-unproven`, `history-unavailable` | Report unable to determine or unavailable required history; never infer absence or read another supplier/predecessor as fallback. |
| `invalid_evidence` / `integrity-mismatch`, `evidence-invalid` | Stop on retained declaration/quantity/lineage/physical-proof mismatch; do not repair hashes or substitute fixtures. |
| `capacity_exceeded` / `capacity-unavailable`, `request-too-large` | Reject the whole operation; do not truncate groups, rows or proof. |
| `backend_failure` / `audit-unavailable`, `authority-unavailable`, `storage-unavailable` | Suppress output, including audit/cleanup/post-cleanup failures. No SQL-driver or identity troubleshooting is needed for mocks. |
| `cancelled`, `deadline_exceeded`, `invalid_request` | Stop with safe generated correlation/code; do not expose raw exceptions, SQL or evidence. |

There is no fallback, automatic retry, historical execution, source substitution
or activation command.

### I4 supplied independent validation

Unit Tester's final **uncommitted tree**, based on HEAD
`8db4abb55aa34abb3239a5b0a3bb22098eed5585`, is the evidence target, not a tested
I4 commit. The three independently authored files are
`contracts/test_dependency_resolution.py`, `contracts/test_dependency_execution.py`
and `adapters/test_synthetic_dependency_sql.py` under `ontology/`.
All results below are supplied observations, **not documentation-author runs**.
Commands were reported from the repository root with Python 3.13 and the
isolated uv project; adapter runs use the existing `delegated-sql` extra and API
runs use `api` / `api-test`. No install, command or test was run for this edit.

| Reported command | Unit Tester result |
| --- | --- |
| `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_dependency*.py'` | 52 PASS |
| `uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_synthetic_dependency_sql.py'` | 24 PASS |
| `uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*.py'` | 198 PASS |
| `uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_*.py'` | 38 PASS |
| `uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'` | 114 PASS |
| `uv run --project ontology --locked python ontology/contracts/validate.py` | PASS |
| `uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_synthetic_dependency_sql.py' -k static_sql -k cte_read_only -k specialized_fake -k weakened_root -k whole_group_mixed` | 5 PASS; targeted subset |
| `git diff --check` | PASS |
| `git diff --no-index --check -- /dev/null ontology/contracts/test_dependency_resolution.py` | PASS |
| `git diff --no-index --check -- /dev/null ontology/contracts/test_dependency_execution.py` | PASS |
| `git diff --no-index --check -- /dev/null ontology/adapters/test_synthetic_dependency_sql.py` | PASS |

The handoff confirms full suites followed final EOF cleanup and post-hash match;
implementation hashes remained unchanged. Counts overlap and are **not additive**.
Two unclosed SQLite `ResourceWarning`s appeared in contracts without failures;
their provenance is unverified, not proven harmless or I4-caused.
Static assertions, spies and specialized fakes establish mock boundary evidence,
**not SQL semantics/locking, OBO, live revocation or platform qualification**.
No browser test is selected for this no-UI slice.

I4 documentation review subsequently completed and PR #56 merged at supplied
main commit `35ba66f09a2543cc5b26e91352017793f2bbff39`. The historical runs above
are not fresh runs against that merge. I5 was subsequently explicitly authorized
for the offline read-only web slice below; live schema/identity qualification,
migration/recovery, cloud work and authenticated runtime integration remain gated.

## I5 offline read-only inspection workspace

Implemented in [`web/src/i5Client.ts`](web/src/i5Client.ts),
[`i5Fixtures.ts`](web/src/i5Fixtures.ts) and
[`I5Workspace.tsx`](web/src/I5Workspace.tsx), with initial-load selection in
`main.tsx` and scoped presentation in `style.css`. See
[API contract §14](../docs/api-contract.md#14-bounded-offline-i5-client-and-internal-fixture-harness-contract)
and the [UI specification](../docs/ui-spec.md). Their pending-review headers
record earlier authoring stages; supplied independent approvals are recorded
above, not new runtime authority.

### Entry and local prerequisites

I5 is selected **only at initial document load** with
`/?workspace=offline-i5`. It always displays:
**“Offline synthetic fixture — not authenticated / no live connection”.**
There is no sign-in, actor selector, bearer input, configurable backend origin,
browser-global test control or in-app workspace switch.

For an optional manual inspection, not an instruction to run anything during
this documentation checkpoint:

1. Work from the **repository root**, with the existing isolated web
   prerequisites already available: Node.js 24, installed web dependencies,
   uv and the isolated optional API environment. Any install or system change
   needs separate permission. Stop/discard legacy editing deliberately before
   navigating away; I5 provides no dirty-editor mode switch.
2. Use the existing package scripts: `npm --prefix ontology/web run build`,
   then `npm --prefix ontology/web run serve`. Build includes TypeScript
   checking. The serve script runs the **legacy loopback test-identity launcher**,
   seeds its temporary synthetic SQLite store and serves built assets; it is
   not an I3 mount or an I5 backend. Do not initialize persistent SQLite,
   publish or assign a pin for I5.
3. Open `http://127.0.0.1:8771/?workspace=offline-i5`. Expect the offline
   warning, completed initialization and empty catalog/use-case placeholders.
   The I5 page uses only static assets from that server: all data is detached
   in-memory TypeScript fixtures, with no legacy or `/ontology/v1` data calls.
   `/` (or absent/empty `workspace`) still opens the unchanged legacy workspace.
4. If entry or initialization fails, report the fixed visible message, entry
   and scenario, and build failure summary if applicable—not tokens, raw
   payloads or cursors. Use the recovery table below. Stop the optional local
   server with Ctrl+C when finished.

Unknown nonempty or duplicate `workspace` values mount neither workspace.
Only I5 interprets `scenario`: absent means `baseline`; empty, duplicate or
unknown supplied values start no inspection session. To select a fixed script,
use, for example, `/?workspace=offline-i5&scenario=gaps` on a new document load.

| Scenario | Fixed synthetic behavior |
| --- | --- |
| `baseline` | Admitted pages and explicit current/history/reference inspection. |
| `empty` | Empty complete catalog/use-case pages; no substitute targets. |
| `gaps` | Baseline-only history, unknown actor/content revision, retired current release state, partial/unavailable binding and lawful record-unavailable 410. |
| `denied` | First selected catalog view is denied (403). |
| `cursor-stale` | First catalog-history continuation is stale (409). |
| `generation-change` | That continuation conflicts; explicit reinitialization offers the new generation with empty selections. |
| `cancel-late`, `denied-late` | First selected catalog view waits for cancellation, then releases a late success/denial that must not restore or erase newer content. |
| `malformed` | First selected catalog view contains duplicate escape-equivalent JSON keys and is rejected. |

These are allowlisted fixture scripts, not identity, grant or arbitrary response
configuration. Reinitialization retains the scenario. Neither real authentication,
current live admission nor secure production cursors is demonstrated.

### Closed thirteen-read client

The transport discriminator is `offline-i5-fixture`. These are **logical,
bodyless GET descriptions only**, never HTTP requests to mounted endpoints.
All logical paths below are under `/ontology/v1`.

| Client operation | Logical resource |
| --- | --- |
| `capabilities` | `/capabilities` |
| `catalog-schema` | `/catalog-schema` (exact supported offered schema) |
| `catalogs` | `/catalogs` |
| `use-cases` | `/use-cases` |
| `versions` | `/catalogs/{id}/versions` |
| `catalog` | `/catalogs/{id}/versions/{v}` |
| `catalog-history` | `/catalogs/{id}/versions/{v}/history` |
| `assignment` | `/use-cases/{id}/assignment` |
| `assignment-history` | `/use-cases/{id}/history` |
| `binding` | `/use-cases/{id}/sources/{source_id}/binding` |
| `binding-history` | `/use-cases/{id}/sources/{source_id}/binding/history` |
| `record-history` | `/records/{uid}/history` |
| `record` | `/records/{uid}` (complete record selector required) |

No identity, discovery, binding-candidate, record inventory/search, published
convenience, receipt, write or tool operation is representable. Capabilities
must declare `contract="ontology-v1-proposed"`,
`mode="authenticated-synthetic-proposal"` and **exactly zero tools** (`[]`).
That future-shaped wire mode does not mean anybody authenticated.

Synthetic direct-module usage (not a CLI, runtime mount or browser console API):

```typescript
import { createI5Client } from "./i5Client";
import { createI5Fixture } from "./i5Fixtures";

const fixture = createI5Fixture("baseline");
const client = createI5Client({
  transport: fixture.transport,
  runtime: fixture.runtime,
});
const ticket = client.read(
  { operation: "capabilities" },
  client.currentContext(),
);
const outcome = await ticket.result; // Validate kind before using value.
client.dispose();
fixture.dispose();
```

The fixture's first capabilities response is a 200 UTF-8 JSON envelope with
`Content-Type: application/json`, `Cache-Control: no-store`,
`X-Ontology-Contract: ontology-v1-proposed` and
`X-Correlation-ID: 715a3b46-f4e2-44e1-a983-0000000003e9`:

```json
{
  "contract": "ontology-v1-proposed",
  "mode": "authenticated-synthetic-proposal",
  "stamp": {
    "store_generation": "715a3b46-f4e2-44e1-a983-000000000001",
    "recorded_checkpoint": 40
  },
  "correlation_id": "715a3b46-f4e2-44e1-a983-0000000003e9",
  "catalog_schema_versions": ["1.0.0"],
  "registered_tools": []
}
```

For deterministic direct-module tests, `createI5TestRuntime()` supplies a
manual runtime. Construct `createI5Fixture("baseline", {testRuntime:
testRuntime.runtime})` and pass **that fixture's runtime** to the client.
`controls.hold/release/pending`, `nextTurn/advance` and bounded `trace()` are
module interfaces, never attached to `window` or exposed through URLs.
Dispose client, fixture, then the owned manual runtime. The normal UI uses
`createI5Fixture(scenario)` with its own elapsed-monotonic runtime.

### Explicit selection, history and provenance

- Initialization is serial: capabilities → supported schema **1.0.0** →
  first admitted catalog page → first admitted use-case page (limit 50).
  It stops on the first failure and selects no target, even on singleton pages.
- Choose an admitted catalog, then an exact offered version. Choose a use case
  independently to inspect its assignment. Source options come only from the
  explicitly inspected catalog document; no source is chosen automatically.
  Binding inspection requires the exact release declared by the current
  assignment and explicitly chosen source. It freshly checks assignment →
  exact catalog → binding at the captured assignment stamp, without rebinding.
- **History**, an event's **Inspect … at checkpoint**, and **Current inspection**
  are separate explicit actions. Returning to current performs a fresh read.
  Historical references never replace current assignments/bindings or grant
  permission. References need currently offered handles and fresh synthetic
  admission; missing handles show unavailable, not hidden options or fallback.
- Only tagged admitted history record references offer record history, limited
  to the synthetic six-record I1 group. Choose a revision/checkpoint and
  **Timeline** or **Exact dataset**, then enter a complete UTC effective instant
  within a supplied half-open range. Preserve 0–7 fractional digits; there is
  no inferred range start, source-date instant or precision repair.
  Exact dataset additionally needs an independently inspected matching
  execution-pin dataset UID/manifest-hash pair and explicit pair selection.
  Missing selectors/references leave inspection disabled/unavailable.
- Provenance separates semantic version, aggregate/content revision, assignment/
  binding revision, generation/checkpoint, recorded time, effective range/instant,
  release identity/hash, source snapshot/date, dataset and stored segment number.
  Keep supplied `mock-import` origins and nullable unknown actor/content hashes.
  Completeness/gaps, historical availability and current release/dataset state
  are distinct; a gap or empty admitted page is not global absence.
  Quantity **2 → 3**, checkpoints **10/25** and the December 1 synthetic range
  are inspected fixture facts, not an executed I4 answer or absence proof.

### Bounds, stale-state handling and accessibility

The client rejects wrong/legacy headers, modes, statuses, unknown/missing
fields, malformed errors, inconsistent identities/selectors and correlation
mismatches before exposure. It requires the exact contract marker and no-store.
Raw parsing rejects duplicate keys, invalid UTF-8/BOM, nonfinite/unsafe numbers,
numeric precision loss and excess allocation: success ≤1 MiB, errors ≤8 KiB,
depth ≤32, ≤65536 value/member-name tokens and numeric tokens ≤128 ASCII bytes.
Pages are ≤100 items, gaps ≤20 and cursors ≤4096 UTF-8 bytes.

Continuation is opaque and cursor-only for the same resource/context; pages
replace rather than accumulate, preserving stamp, coverage and ordering.
Cursors are never displayed, decoded as authority, persisted or logged.
Stale/denied/expired continuation stops and clears the chain—no automatic retry
or first-page restart. Client session/context/request epochs, expected-ticket
identity and full-context render guards hide stale content synchronously.
Cancel, replacement and unmount terminate pending work; ignored-abort late
successes/errors cannot restore data or clear newer state. Reads have a
60-second ceiling. No selection, browser storage or layout persistence exists.

Metadata, payloads, errors and provenance render as escaped text, not HTML,
Markdown, executable links or instructions. Endpoint/input links are inert.
Explicit JSON expansion shows ≤100 members per container, ≤1000 scalar rows
per expanded value and ≤2000 code points per text fragment. “Display window”
means local clipping, **not** a server history gap.

The UI uses labeled native controls, fieldsets, pressed-state Current/History
buttons, resource-named paging, polite status announcements, failure alerts,
busy states and invalid-instant hints. Pending work exposes Cancel; focus
recovers to a surviving invoking control or the stable session heading.
Scoped styles provide visible focus, wrapping, single-column narrow layouts
and forced-color borders. This describes implemented mechanisms and supplied
test evidence, not accessibility certification.

### Recovery and limitations

| Visible condition | Operator action |
| --- | --- |
| Unsupported workspace/scenario | Correct the explicit entry to one allowlisted value on a new document load; no fallback is mounted. |
| No admitted catalogs/use cases | Leave selections empty or explicitly reinitialize; do not seed/publish/assign to manufacture handles. |
| Reference/dataset unavailable | Explicitly inspect still-offered matching handles; otherwise leave unavailable. Do not invent IDs, hashes or effective instants. |
| 403 denial / 404 not disclosed | Affected choices/results are removed; use explicit fresh admission/reinitialization, not an actor or credential change. |
| Stale cursor / changed inspection context | Dependent history is cleared. Explicitly read a fresh first page or still-offered exact target; never reuse/retry the cursor. |
| Generation conflict / 401 | Session choices are cleared. Reinitialize explicitly; authentication is unavailable here, with no sign-in prompt. |
| 410 history/effective state unavailable | Retain supplied coverage/gaps/stub. Do not infer no dependency, resurrect an older state or replace selectors. |
| Protocol-invalid / integrity failure | No payload is trusted. Use explicit reinitialization or stop and report the fixed message; no raw diagnostics or fixture substitution. |
| Audit/fence/capacity/deadline unavailable | Stop the read; do not bypass the boundary or auto-retry. These are synthetic observations, not live service diagnostics. |
| Cancelled / late completion | Old results stay hidden. Make a separate explicit selection/read or reinitialize. |

I5 adds no execution, planning, authoring, lifecycle/assignment/binding writes,
auth activation, network/SQL/model client or driver. I3 remains unmounted.
Legacy `/`, `api.ts`, mock actors, authoring dirty guards and original question/
tool/planning flows remain unchanged. No dependencies or harness configuration
changed. Real JWT/OBO, SQL permission/transaction behavior, durable audit/fence,
production cursors, migration/recovery and live acceptance remain unqualified.

### I5 supplied independent validation (historical)

The user-supplied final Unit Tester evidence applies to the **uncommitted
candidate bytes based on HEAD `35ba66f09a2543cc5b26e91352017793f2bbff39`**,
not a committed-tree hash. All seven candidate hashes (five implementation
files and the two independent specs) remained unchanged across the
**2026-12-14 02:39:16–02:40:45Z** test span. This is supplied attribution, not
hash verification or test execution by this documentation author.

Reported commands were run from the repository root using the existing
isolated web prerequisites/runner:

| Reported command or check | Independent result |
| --- | --- |
| `npm --prefix ontology/web test -- tests/i5-client.spec.ts --grep 'byte parser boundaries\|exactly zero tools' --reporter=line` | 2 PASS |
| Four targeted browser regressions | 4 PASS; exact selector command not supplied in the final handoff, so not reconstructed here. |
| `npm --prefix ontology/web test -- tests/i5-client.spec.ts tests/i5-workspace.spec.ts --reporter=line` | 247 PASS |
| `npm --prefix ontology/web test -- --reporter=line` | 282 PASS |
| Package-script build/typecheck stages | All PASS (`test` runs `build`; `build` runs `tsc --noEmit && vite build`). |

Counts overlap and **must not be added**. Playwright's loopback port **8772**
was released between and after runs, per Unit Tester; it must not be shared
with another suite. Warnings included chunk size, a dependency's `'use no memo'`
directive and an ignored root `VIRTUAL_ENV` mismatch. Their provenance is
unverified; no failures were reported, and no pre-existing-origin claim is made.
No Python, SQL or live tests were rerun for this web-only slice. Earlier backend
results are historical and are not I5 revalidation.

I5 subsequently merged in PR #57; recovery verified baseline HEAD `15f497d`,
per the current supplied handoff. This supersedes the earlier pending-I5-docs/
merge status, without turning these historical browser results into harness
or live evidence. Broader implementation and live work need separate authority.

## Mock-only SQL validation harness

[`sql_validation_harness.py`](sql_validation_harness.py) implements the
[§15 INTERNAL library contract](../docs/api-contract.md#15-mock-only-sql-validation-harness-internal-library-contract).
It calls existing `append_group`, `SqlHistoryRepository.inspect` and
`lookup_receipt` methods against an explicitly injected in-memory model.
There is no REST endpoint, CLI, default factory, SQL driver, network/identity
adapter, environment discovery, filesystem output or startup wiring.
Imports do not activate it. Local SQLite/API/web and hosted paths stay unchanged.

### Explicit injection example

This is a caller-owned Python integration fragment, not a standalone launcher.
Use the isolated `ontology/` module path. Every argument below must already be
constructed explicitly from synthetic inputs; the library neither loads
fixtures nor imports test adapters:

```python
from sql_validation_harness import HarnessInput, run_case

def observe_correction(*, scenario, baseline_selection, correction_selection,
                       validator, retained_format, factory, control):
    return run_case(
        HarnessInput(
            synthetic_only=True,
            case_id="tx03-correction-control",
            scenario=scenario,
            baseline_selection=baseline_selection,
            correction_selection=correction_selection,
            validator=validator,
            retained_format=retained_format,
        ),
        factory=factory,
        control=control,
    )
```

- Supply the existing `SyntheticScenario`: six stable Supplier/Part/Program
  records, baseline quantity 2 at checkpoint 10, linked correction 3 at 25,
  source date `2026-12-01`, effective instant `2026-12-01T12:00:00Z`.
  Retained validator/format and exact selections must match those bytes.
- `factory.create(input)` must return a fresh `SyntheticCase` with
  `SqlDependencies`, observer, serial fault controller and disposal callback.
  Client/observer/controller share the same opaque `model_identity` object.
  Begin with StoreState/FormatRegistry preconditions only; business setup goes
  through the real repository methods. A synthetic marker is not a sandbox.
- `control.cancelled()` must return a strict bool. Only the two declared
  post-unknown receipt sequences accept separately injected
  `ReceiptAuthority`; the runner never reconciles or reopens authority.
- Independent adapters and the direct-row oracle are in
  [`contracts/test_sql_validation_harness.py`](contracts/test_sql_validation_harness.py),
  reusing the existing test-only TableClient/TableSession interpreter.
  They are not a production connector or a default factory.

For this control, a complete detailed observation has mode `mock-sql-only`,
matrix `TX03`, separate B/C/I10/I25 steps and inspection quantities 2/3.
That is an illustrative modeled result, not a built-in PASS verdict.
Returned immutable evidence contains input/format fingerprints, safe operation
projections, all-29-table counts/hashes, heads, generation/checkpoint, audit/
receipt summaries, reached/fired witnesses and lifecycle counters.
Pre/fault/commit/post images distinguish committed from active staged state;
every actual commit return/raise has a synchronous detached boundary capture.
Raw rows, SQL, credentials, exception text and execution authority are not output.

### Bounds and troubleshooting

One closed case per call; 24 cases total across TX03/04/05/10 only (not TX06).
Limits include six repository operations (current schedules use at most four),
two groups, six identities, one open session, 2,048 snapshot rows, 1 MiB per
binary cell, 32 MiB snapshot input, 512 events and 256 KiB returned evidence.
Overflow produces explicitly incomplete capacity evidence, never truncated PASS.

| Condition | Handling |
| --- | --- |
| `harness-disabled` / `harness-input-invalid` | Raised before factory work; check explicit opt-in, closed case ID, retained bytes and exact synthetic selections. Do not introduce defaults. |
| `harness-model-invalid` / `harness-observation-unavailable` | Check shared model identity and complete detached row images. Unavailable evidence cannot prove equality. |
| `harness-capacity` / `harness-fault-invalid` | Check finite bounds, strict control values and actual fault site/witnesses; do not truncate or count an unreached fault as coverage. |
| `store-generation-conflict` / `authority-unavailable` | Preserve refusal; no generation refresh, authority reopening, retry or fallback. |
| `commit-outcome-unknown` | Keep operation uncertainty separate from observed persistence. Published rows or a later inspected receipt are not append success; missing receipts are not rollback proof. |
| `harness-cancelled` / `harness-cleanup-uncertain` | Stop new steps; inspect cleanup disposition without assuming publication was reversed. Cleanup still runs. |

Cancellation at the terminal postcommit admission boundary remains inside the
repository normalization window: raised `commit-outcome-unknown`, committed
modeled rows retained. Cancellation first observed after repository success
retains `outcome=returned`/null operation code but withholds the result and marks
evidence unavailable. Neither case claims cancellation rolled back publication.
Operation outcome, evidence availability and cleanup status are separate.

See the [24-case matrix and final independent execution record](../docs/testing-and-validation.md#mock-only-sql-validation-harness-checkpoint)
for exact commands, results, candidate hashes and warnings. Earlier 41/239/240
passes are not final evidence. No physical SQL, network, identity, isolation,
durable recovery or live Q/S/R/H qualification is claimed.

## Inert SQL integration preparation

[`sql_integration_tooling.py`](sql_integration_tooling.py) implements the
[§16 INTERNAL Python contract](../docs/api-contract.md#16-internal--inert-sql-integration-preparation-successor-proposal):
`prepare_request`, `admit_mock_request` and `bind_mock_evidence`. Useful
preparation means validating supplied synthetic bytes, binding request identity,
checking a separate mock permit/window and linking bounded evidence. It is
**not completed SQL integration or physical qualification**.
All three calls default to `Disabled(mode="disabled",
code="integration-disabled")` before payload processing; only literal
`enabled=True` opts in.

The exact ordered `SELECTED_CASES` tuple is closed:

| Matrix | Existing selected cases, in order |
| --- | --- |
| TX03 | `tx03-baseline-control`, `tx03-correction-control`, `tx03-correction-audit`, `tx03-correction-receipt` |
| TX04 | `tx04-append-old-generation` |
| TX05 | `tx05-unknown-published` |
| TX10 | `tx10-append-precommit-fence`, `tx10-append-postcommit-fence` |

### Explicit preparation/admission/binding fragment

Use the isolated `ontology/` module path; this is not a launcher or HTTP API.
Inject an already constructed `PreparationInput` as `preparation_input`:
canonical fixture/selection bytes for the existing six-identity/two-group
scenario, retained format and trusted pure `OperationalValidator`, SQL artifact/
manifest bytes, declared code/design hashes and `SELECTED_CASES`. The library
loads no files. The validator's callback must be pure; injection is not a sandbox.
Actual supplied bytes are fingerprinted; code/design and other retained
reader/catalog/canonicalizer fingerprints remain declarations.

```python
from sql_integration_tooling import (
    MockPreparationPermit, prepare_request, admit_mock_request,
    bind_mock_evidence,
)

prepared = prepare_request(enabled=True, input=preparation_input)
now = "2026-12-14T12:56:00Z"  # injected illustrative UTC, not a clock read
permit = MockPreparationPermit(
    scope="mock-preparation-only",
    request_digest=prepared.request_digest,
    case_ids=prepared.case_ids,
    not_before="2026-12-14T12:55:00Z",
    expires_at="2026-12-14T13:05:00Z",
)
admission = admit_mock_request(
    enabled=True, prepared=prepared, permit=permit, now=now,
)
# entries: eight caller-supplied EvidenceEntry values, in selected-case order
bundle = bind_mock_evidence(
    enabled=True, prepared=prepared, permit=permit, admission=admission,
    now=now, entries=entries,
)
# admission.admitted_for == "local-evidence-preparation"
# admission.missing_evidence == prepared.case_ids
# bundle.provenance_assurance == "executor-reported-not-attested"
# bundle.readiness.execution_permitted is False
# bundle.readiness.activation_permitted is False
```

Each entry carries an existing `HarnessObservation`, an `EvidenceLink` with
keyword-only `case_id`, `request_digest`, `observation_digest` and
`executor_reference`, plus disposition/reason. The executor supplies the
observation digest using §16's named-field canonical encoding and
`qm-sql-prep-observation-v1` hash domain; no new serializer or runner is needed
here. The binder verifies actual safe observation content against that digest.
`reported_harness_input_hash` and `reported_executor_reference` in returned
cases are **reported provenance**, not proof of invocation or checkout identity.
Retain full matching observations separately: the bundle contains bounded
projections/hashes, and this library neither stores nor guarantees their custody.

Permits and unkeyed hashes are forgeable local metadata, **not authority,
authentication, signatures, grants, anti-replay or execution capabilities**.
The window is `[not_before, expires_at)` and is rechecked at binding; there is
no clock service or single-use ledger. PASS/FAIL/BLOCKED/NOT RUN/N/A remain
executor assertions, not evaluator verdicts. Incomplete/capacity/unavailable/
cancelled evidence, uncertain cleanup or unreached required faults cannot PASS.
`commit-outcome-unknown` stays unknown even with reported PASS; persisted rows,
receipt inspection and cleanup rollback do not turn it into append success.

### Bounds, safe failures and permanent blockers

Four input byte documents are each bounded to 1 MiB; observations to 256 KiB
each/2 MiB aggregate; prepared/admission outputs to 16 KiB each and bundle to
64 KiB. Overflow rejects, never truncates. `IntegrationToolingError.code`
contains only a closed safe code; do not log payloads or collaborator errors.

| Result/code | Handling |
| --- | --- |
| `integration-disabled` | Expected default return; opt in explicitly only for local preparation. |
| `integration-input-invalid` / `integration-format-invalid` / `integration-artifact-invalid` | Check exact canonical synthetic inputs, retained declarations and artifact/manifest bytes; no target installation is implied. |
| `integration-request-mismatch` / `integration-permit-required` / `integration-permit-invalid` / `integration-permit-mismatch` / `integration-permit-not-current` | Check prepared integrity, separate matching permit and explicit whole-second UTC time; do not bypass admission or infer live authorization. |
| `integration-evidence-missing` / `integration-evidence-invalid` / `integration-disposition-invalid` | Supply all eight exact safe observations/links in order and eligible disposition pairs; never fabricate NOT RUN or downgrade invalid PASS. |
| `integration-capacity` | Reduce to admitted bounds; do not truncate evidence. |

Every assessment/bundle permanently retains execution/activation false, Q/S/R/H
open and seven blockers: target permit, profile/identity, routines/enforcement,
authority/recovery, formats/domain/history, retention/custody and human
acceptance (exact codes/owners in §16.4). No reference or completion flag clears
them. No SQL connector, credentials/environment discovery, network, SQL/DDL
execution, storage, API/UI/launcher/hosted wiring or concurrency qualification
is added. TX06 is excluded. Future target work needs separate reviewed scope
and explicit authorization; this module has no execution port.

See the [final independent results and candidate hashes](../docs/testing-and-validation.md#inert-sql-integration-preparation-checkpoint).

## Offline dependency proof

```bash
uv run --project ontology --locked python ontology/offline_demo.py --allow-draft
```

This answers the fixed question "Which programs depend on DEMO-SUP-001?" from
[`examples/supply-chain.evidence.json`](examples/supply-chain.evidence.json).
The evidence is a small synthetic projection of the two relevant starter
notebook Gold records. It includes Program 001 and Program 002; the example
fixture caller is admitted only to Program 001, which is the only returned
program. Results retain catalog/source versions, snapshot, part and BOM IDs.

[`local_catalog.py`](local_catalog.py) supplies source-scoped semantic context
after checking a `FixtureAccess` policy. This is the first local store
interface, not live Fabric discovery. The proof resolves the logical
`supplies`/`requires` path and physical column mappings from that context;
unsupported paths, joins and incompatible bindings fail before evidence reads.
The fixture adapter filters by program, supplier and exact snapshot, and the
consumer rechecks its returned scope, versions, types, provenance identities
and row bounds before rendering an answer. Missing evidence is not a claim
of no global dependency or impact.

The draft catalog remains unchanged. Without `--allow-draft`, consumption
requires published metadata; retired catalogs are always rejected. The opt-in
labels the response as a development draft and does not publish or approve it.
This proof accepts a structured `--supplier-id`, not arbitrary natural-language
questions. No model interprets the displayed question.

The local workspace can run this same proof using a use-case pin instead of a
file-selected catalog; see [Running the assigned synthetic question](#running-the-assigned-synthetic-question).
The original CLI behavior and explicit draft opt-in remain unchanged.

`FixtureAccess` is a compatibility name for the immutable `CatalogAccess`
policy record. Neither class authenticates callers. The offline example uses
trusted mock configuration, not token validation, an
entitlement source or a deployment security boundary. The evidence file
contains both programs and is locally readable. Real adapters must validate
the caller, resolve protected configuration, preserve delegated Fabric access,
enforce source permissions and repeat these checks against actual services.

## Local publication workflow (mock actors only)

From the repository root:

```bash
uv run --project ontology --locked python ontology/publication_demo.py
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_publication.py'
```

The demo creates a temporary SQLite file, uses three synthetic actors, exercises
`draft -> validated -> reviewed -> published -> retired`, prints the audit
history, then deletes the temporary store. It never changes the draft fixture
or calls a cloud service. The full contract test command also runs these tests.

[`publication.py`](publication.py) exposes `LocalPublicationStore` and an
immutable `WorkflowActor` policy record. This store interface is local Python.
The optional HTTP wrapper below uses the same rules, not a separate approval
implementation; neither interface publishes live catalogs.

| Action | Required role | Rule |
|---|---|---|
| `save_draft(actor, catalog)` | editor | Creates an unused catalog ID/version at revision 1; input must pass the existing validator and have no supplied review/publication metadata |
| `save_draft(actor, catalog, expected_revision=n)` | editor | Edits an unreleased version, increments revision and clears validation/review |
| `validate(..., expected_revision=n)` | editor | Revalidates the draft and marks that exact revision validated |
| `review(..., expected_revision=n)` | reviewer | Requires validation; records the mock reviewer and UTC timestamp |
| `publish(..., expected_revision=n)` | publisher | Requires review; creates an immutable published JSON snapshot |
| `retire(..., expected_revision=n)` | publisher | Disables active reads while preserving the original published snapshot |

Transition methods take `(actor, catalog_id, catalog_version)` before the keyword
revision. Every operation requires the catalog ID in the actor's explicit
`catalog_ids` set. Anyone who edited a version is barred from reviewing or
publishing it, even with multiple roles. A non-editor may hold both reviewer
and publisher roles; distinct people for those two actions are not required.
Edits, transitions and audit entries commit together. Stale revisions, skipped
states, repeated transitions and reuse of a released version are rejected.
New semantic content must use a new `catalog_version`; the schema is unchanged.

`get_version(actor, catalog_id, version)` returns workflow state, revision and
a detached catalog document. A reviewed draft includes generated review fields;
clear those fields before submitting it as a new draft edit.
`read_published(...)` returns only active published content; drafts and retired
versions fail. `history(...)` returns the ordered revision/action/actor/time
records. Readers must hold at least one workflow role for that catalog.
Retirement changes effective status, not the original release bytes.

**Trust boundary:** callers construct `WorkflowActor` themselves in this
prototype. Roles are mocked trusted configuration, not token validation, actual
human approval or Fabric permissions. The local database and history are not
tamper-proof against filesystem owners. Keep any persistent experimentation in
an explicitly created, ignored `ontology/.local/` directory or outside the
repository; SQLite is a transactional test store, not a change to the planned
SQL database in Fabric. There is no authenticated API, live adapter wiring,
migration/backup service or production publication authority.

Published documents remain compatible with the JSON contract and local reader.
An exported JSON copy does not receive later retirement/revocation updates, and
an already loaded `LocalCatalog` is a snapshot. A future live consumer must check
the authoritative publication state on each request; this prototype does not
upgrade existing file-based consumption into such a service.

## Local management API (test identities only)

Install the optional API and test dependencies without migrating the hosted app:

```bash
uv sync --project ontology --locked --extra api --group api-test
uv run --project ontology --locked --extra api --group api-test python -m unittest discover -s ontology/api -p 'test_*.py'
```

For a manual session, start from the repository root:

```bash
uv run --project ontology --locked --extra api python ontology/local_api.py --allow-test-identities --seed-fixture
```

This binds **only `127.0.0.1:8771`**, creates a temporary SQLite store and seeds
the synthetic draft. Stop with Ctrl+C; the temporary store is removed on normal
shutdown. No server starts merely by importing a module. Without the explicit
test-identity flag, the launcher refuses to start.

To keep local work between sessions, first create the ignored directory with
`mkdir -p ontology/.local`, then add `--store ontology/.local/publication.sqlite`.
The parent directory must exist. `--seed-fixture` only inserts an unused fixture
version and never overwrites an existing draft, published or retired version.
Omit it to start with an empty store. `--port` selects another loopback port;
there is deliberately no `--host`, proxy or public-listening option.

Use the configured synthetic selector header:

```bash
curl -sS http://127.0.0.1:8771/health
curl -sS -H 'X-Demo-Actor: demo-editor' http://127.0.0.1:8771/identity
curl -sS -H 'X-Demo-Actor: demo-editor' http://127.0.0.1:8771/catalogs/quartermaster-supply-chain/versions
curl -sS -H 'X-Demo-Actor: demo-editor' -H 'Content-Type: application/json' \
  -d '{"expected_revision":1}' \
  http://127.0.0.1:8771/catalogs/quartermaster-supply-chain/versions/0.1.0/validate
```

The launcher configures `demo-editor`, `demo-reviewer` and `demo-publisher`,
each with only its named role and access to `quartermaster-supply-chain`.
Those are **not authenticated users**: any local process can select one.
Do not use real bearer tokens, sensitive metadata, reverse proxies, tunnels or
shared/customer hosting. Proxy identity headers are not trusted. Both the
launcher and application reject non-loopback operation; local peers and
filesystem owners remain trusted. Another process can still expose a loopback
service through a tunnel, so the safeguards are not production authentication.

[`api/app.py`](api/app.py) provides an opt-in application factory for tests.
There is no global ASGI `app` for accidental deployment. The JSON catalog
schema remains authoritative; Pydantic validates HTTP envelopes and strict
revisions, not a competing catalog definition. Initial assignment creation uses
revision 0; existing catalog/assignment mutations use their exact loaded revision.

| Method and path | Purpose |
|---|---|
| `GET /health` | Anonymous local status, explicit test mode and no Fabric connection |
| `GET /identity` | Current configured test identity, roles, catalog IDs and use-case IDs |
| `GET /catalog-schema` | Existing JSON Schema, unchanged |
| `POST /catalogs/{id}` | Create a separate ontology by copying an admitted source version into an unused, approved catalog ID |
| `GET /catalogs/{id}/versions` | Admitted version summaries, ordered by version string, not an implicit latest selection |
| `POST /catalogs/{id}/versions` | Create from `{"catalog": <draft object>}` |
| `GET /catalogs/{id}/versions/{version}` | Current workflow state, revision and catalog |
| `PUT /catalogs/{id}/versions/{version}` | Edit using `{"catalog": <draft object>, "expected_revision": n}` |
| `POST /catalogs/{id}/versions/{version}/{action}` | `validate`, `review`, `publish` or `retire`, using `{"expected_revision": n}` |
| `GET /catalogs/{id}/versions/{version}/published` | Read only an actively published catalog, checking current store state |
| `GET /catalogs/{id}/versions/{version}/history` | Ordered workflow events |
| `GET /use-cases/{id}/assignment` | Current explicit pin and its assignment revision, or unassigned |
| `PUT /use-cases/{id}/assignment` | Publisher-only pin to an exact active published version using `catalog_id`, `catalog_version` and `expected_revision` |
| `POST /use-cases/{id}/unassign` | Publisher-only removal of the pin using `expected_revision`; retains revision and history |
| `GET /use-cases/{id}/history` | Ordered assignment events, limited to admitted catalogs |
| `GET /use-cases/{id}/published` | Resolve the exact pin, rechecking both scopes and current publication state |
| `POST /use-cases/{id}/offline-dependencies` | Run the fixed synthetic dependency proof for `{"supplier_id":"DEMO-SUP-001"}` using the current pin and server-configured fixture access |
| `GET /local-tools` | Describe the three local tool input schemas; no source metadata or permissions |
| `POST /use-cases/{id}/tools/{name}` | Invoke fixture-only discovery, semantic context or a validated dependency plan using the current pin |

All management routes require `X-Demo-Actor`. Mutation requests require
`application/json`; duplicate keys, non-finite numbers, unknown envelope fields,
forged review metadata and bodies larger than 1 MiB are rejected. Success is
201 for create, 200 for reads/edits/fixture questions and 204 for transitions. Missing/unknown
test identities return 401; denied role/catalog/use-case access 403; missing admitted
versions 404; stale revisions/invalid lifecycle states 409; oversized bodies
413; unsupported content types 415; invalid content 422; local storage failures
a sanitized 503. Requests cannot supply roles, grants, SQL settings or a database
path. Responses are marked `X-Ontology-Mode: local-test-identities` and
`Cache-Control: no-store`; non-local Hosts and cross-origin requests are rejected.

Raw OpenAPI is available at `/openapi.json`, without catalog contents. Hosted
Swagger/ReDoc pages are disabled to avoid external UI assets. The optional
browser workspace below is bundled locally. No Entra authentication, OBO adapter
integration, live SQL or deployment is included.
The API tests use in-process clients, block sockets/CLI execution and exercise
the lifecycle with a real temporary SQLite store. Real HTTP on loopback is
still a development check, not live tenant or production acceptance.

## Local ontology workspace

The separate [`web/`](web/) project uses React, TypeScript, Vite and React Flow.
From the repository root, with Node.js 24 and the optional API dependencies:

```bash
uv sync --project ontology --locked --extra api
npm --prefix ontology/web ci
npm --prefix ontology/web run build
npm --prefix ontology/web run serve
```

Open `http://127.0.0.1:8771`. This serves the built UI and API from the **same
loopback origin**, with the existing explicit test-identity opt-in, a temporary
SQLite store and seeded synthetic draft. Stop any previous API session on that
port first; do not proxy or tunnel the service. Ctrl+C stops it and removes the
temporary store. No Vite development server or CORS exception is required.

The equivalent Python launch command supports the existing store/port options:

```bash
uv run --project ontology --locked --extra api python ontology/local_api.py --allow-test-identities --seed-fixture --web
```

`--web` is opt-in and refuses to start without `web/dist/index.html`. Only the
built `web/dist/` directory is mounted; API routes keep their normal behavior.
No source files or repository directories are served. Build/test output is
ignored and is not included in the existing Quartermaster runtime image.

The workspace provides catalog/version selectors, entity/relationship lists,
a pan/zoom diagram, property/key/cardinality/source-mapping details, governance,
source-version context and audit history. The graph shows **types**, not actual
suppliers, parts or programs. **Expand map** opens a near-full-window view;
**Collapse map** or Escape returns to the workspace. Both views support pan,
zoom and Fit view. Node boxes can be dragged to rearrange the view, with
connections following automatically. Positions and viewport are retained when
expanding/collapsing but reset when the diagram reloads or navigation changes;
they are never saved to the catalog and do not change its revision or approval.
The workspace and both graph views use a consistent light color scheme, including
when the browser prefers dark mode, so relationship labels and controls remain
readable against their backgrounds. Form grids top-align mixed controls with
consistent input/select text sizing while retaining the narrow-screen layout.
Connections cannot be created, reconnected or deleted.
Editor-role users can copy an existing catalog to a new draft version
and edit definitions through forms, including adding entity types, mapped
properties and relationships. Removing definitions, changing existing keys or
bindings, direct graph authoring and raw JSON editing remain future slices.

The identity selector is explicitly labeled as a **test identity, not sign-in**.
Lifecycle buttons reflect role and state, but the backend remains authoritative.
Publish and retire require confirmation. Requests carry the exact loaded
revision. A lifecycle-action conflict reloads current metadata without retrying
the action; draft-save conflicts preserve form input as described below.
Identity/navigation changes and request failures hide old content; pending
fetches are aborted. Actor selection is in memory only, and the UI has no SQL
credentials, connection configuration or production authentication.

### Draft creation and form-based editing

Select **Demo editor** and an exact version, then use **New draft version** to
copy its definitions to an explicitly chosen, unused `major.minor.patch` version.
The source can be draft, published or retired; its stored content is never
overwritten. Review/publication fields are cleared in the copy, and a change
summary is required. A duplicate target version is rejected without clearing the
form, so the editor can choose another version.

Use **Edit draft** to modify an existing draft, validated or reviewed version.
Published/retired versions cannot be edited in place. The forms support catalog
name/description/change summary, existing entity/relationship name/description/
grain, and existing property name/description/data type/nullability/unit/null
semantics. Existing IDs, aliases, keys, mappings, relationship endpoints/cardinality,
source settings and governance ownership/policy references stay unchanged.
Key properties cannot be made nullable. Blank unit fields mean undeclared units,
not inferred units. The map continues to show the last saved definitions.

Property-type choices, version pattern and text limits come from the existing
`/catalog-schema` endpoint. If that schema cannot be loaded, editing fails closed.
The API remains the validation authority. Saving does not establish that physical
columns, source types, units or business meanings match the edited declarations;
independent review and later approved source verification remain necessary.

Creating starts at revision 1; saving an existing draft increments its revision.
Both require new validation/review and reload the stored version. A
validation/backend error preserves form input.
A 409 on an existing-draft save also preserves input, disables further saving
and never retries or overwrites; **Reload stored draft** requires confirmation
before discarding local edits and reading the current stored revision.

While a form is open, identity/catalog/version navigation, refresh and lifecycle
actions are disabled. **Cancel editing** confirms discarding changed input;
the browser also warns about leaving a dirty form. Unsaved input is held only
in tab memory, not local storage. Saved work still follows the local API's
temporary-versus-explicit-persistent-store behavior.

### Adding entity types, properties and relationships

Within **Edit draft** or **New draft version**, use **New entity type**,
**New property** or **New relationship** under Existing definitions.
New property applies to the selected entity or relationship.
Published/retired versions must first be copied to an unused draft version.
The separate **New ontology** operation remains a template copy; edit that new
draft afterward to add domain-specific definitions.

- New entity types require a stable ID, name, description, grain, existing
  catalog source, mapped object schema/name, and at least one mapped property.
  Select every property forming the key; composite keys are supported and key
  properties cannot be nullable. Aliases start empty.
- New properties require their own ID, meaning, data type, null semantics and
  mapped column, with optional unit and nullability. They append to the selected
  definition and its property-column map without changing existing keys or mappings.
- New relationships require an ID, meaning, grain and explicit object mapping.
  Both endpoints must use the same selected catalog source. Map every source
  and target key, including every composite-key component, to columns in the
  relationship object. Select both cardinalities. Relationship properties are
  optional and use the same explicit property mapping fields.

Property types, cardinalities, identifier patterns/lengths and the duplicate
policy come from `/catalog-schema`. Identifier checks use the schema's
ECMAScript regexes rather than HTML `pattern`'s different Unicode-set syntax.
The backend's existing schema/semantic validation remains authoritative.
Duplicate IDs are rejected within their definition-kind/property scopes.
Changing an endpoint clears its key mappings; changing the source clears both
endpoints and their mappings.

**Add to draft** only stages an addition in tab memory. Other editor fields
and saving are locked until the addition is finished or canceled.
**Save draft** (or **Create draft** for a new version) then persists the full
document using the existing revision-checked API, resets validation/review and
reloads the graph. The diagram shows the last saved definitions, not unfinished
or staged additions. Changed unfinished additions require confirmation to
discard, and are included in dirty-form/unload protection. Save failures and
stale revisions preserve staged additions with the existing conflict behavior.

IDs, keys and mappings become read-only once added to the draft form; descriptive
and property metadata can still be edited. Canceling the overall editor discards
all unsaved changes if an addition needs to be rebuilt. Individual deletion,
rebinding existing definitions and graph-driven creation are not included.
Adding a mapped definition does not create physical objects, query sources,
grant source access or verify that columns, units or declared types match reality.
Only existing catalog source references are selectable; source settings and
governance owner/policy references remain unchanged.

### Multiple ontologies

The store separates catalogs by `catalog_id` and versions by
`(catalog_id, catalog_version)`. Each ontology has independent definitions,
versions, content revisions, workflow state and audit history. Multiple
ontologies, and multiple versions of one ontology, can remain published.
There is no global active/default-version pointer or automatic agent routing.
Use cases may explicitly pin one published version as described below.

Approve additional destination IDs at **server startup**, for example:

```bash
npm --prefix ontology/web run serve -- --catalog-id synthetic-maintenance --catalog-id synthetic-procurement
```

Alternatively, append the repeatable `--catalog-id` option to the Python
launcher command. The existing supply-chain fixture ID is always included.
Additional IDs must match the JSON Schema ID format; they are admitted for all
three configured demo roles but are not automatically seeded. Browser requests
cannot add IDs, assign roles or change those grants. Existing stored catalogs
omitted from a later launch's approved set are not listed or accessible through
that launch; their stored content is not deleted.

Restart the local API after changing its code or approved IDs. Restarting the
default temporary server discards its test data; use the existing explicit
`--store` option for persistent local experiments. A page refresh alone does not
add the new endpoint or change the server's admission configuration.

Select an existing catalog/version as a template, choose **New ontology**, and
select an unused approved ID. Supply the initial version, name, description and
change summary. This creates a separate draft at revision 1 with its own
`copy-catalog` audit event. It does not merely create another version of the
source. Use the **Catalog** selector to switch between ontologies, then the
**Version** selector to choose an exact version. An approved ID without versions
shows an empty state until created.

The copy endpoint accepts `source_catalog_id`, `source_version`,
`expected_revision`, `catalog_version`, `name`, `description` and
`change_summary`. It checks source admission and destination editor permission,
then verifies the source revision, destination nonexistence and full catalog
schema inside one transaction. Any existing destination version, including a
retired one, prevents reusing that catalog ID. A successful copy clears review
and publication metadata and records only the copying actor as the new
version's initial editor. Source content/history is unchanged. Normal editing,
new-version creation and lifecycle actions then operate independently.

Definitions, stable type/property IDs, source mappings and owner/policy
references are inherited unchanged. Copying a supply-chain ontology under a
maintenance ID **does not turn it into a maintenance domain model**, create
physical sources, grant source access or verify those mappings. Use the draft
definition forms described above to add domain-specific types and relationships
with explicit mappings afterward; existing bindings remain read-only.
Creation inputs survive validation/conflict errors. If the destination already
exists, choose another approved ID; if the source revision changed, cancel
editing to reload it. There is no automatic overwrite or retry.

### Published-version assignments to use cases

Approve use-case IDs at **server startup**, independently of catalog IDs:

```bash
npm --prefix ontology/web run serve -- --use-case-id supply-chain-impact --use-case-id procurement-planning
```

These repeatable options also work with the Python launcher and can be combined
with `--catalog-id` and an explicit persistent `--store`. IDs follow the catalog
schema's stable-ID format. All three demo actors receive the configured use-case
scope; none is admitted by default. Admission does **not** create an assignment,
publish a draft, grant source access or connect an agent. Existing assignments
outside a later launch's scope remain stored but are inaccessible through it.
Restart the local API to load these changes/options; a refresh alone is
insufficient. Restarting a temporary server discards its local data.

Open **Use-case assignments** independently of the catalog/version being browsed.
Choose an admitted use case. **Demo publisher** can use **Assign ontology** or
**Change assignment**, explicitly select an admitted catalog and an exact
published version, and confirm **Save assignment**. Draft, validated, reviewed
and retired versions are not selectable; the server checks again when saving.
There is no preselected latest version. Several use cases may pin the same
release, and different use cases may pin different catalogs or versions.

Assignment changes require publisher role, use-case scope and catalog scope.
Changing/removing a current pin also requires access to its current catalog.
Assign, reassign and unassign increment a separate **assignment revision** and
atomically record the actor, time, action and target. The target recorded for
unassignment is the removed pin. An initially unassigned use case has revision
0; unassignment retains the incremented revision to reject stale creation
requests. Published catalog bytes, catalog revisions and publication history
are unchanged. These are mock policies and local audit records, not production
authentication or a new approval authority.

**Check pinned release** calls the local resolver, returning the exact release
and assignment revision without executing a data query. Resolution checks
current use-case/catalog admission, the current assignment and publication
state in one store transaction. Missing/unassigned or retired targets fail
closed: no default, semantically latest or alternative version is selected.
Retirement preserves the pin/history but makes resolution unavailable.
**Unassign ontology** explicitly disables new resolutions until reassigned.
Neither action revokes already exported/cached metadata; a future consumer
must resolve again rather than treating an old snapshot as continuing authority.

Assignment history is separate from catalog publication history and never
reveals events for catalogs outside the actor's current scope. Non-publishers
can inspect admitted pins/history and check releases, but cannot change them.
While the panel is open, workspace navigation and other mutations are locked.
Changed assignment selections have cancel/unload guards. Save failures preserve
selection; a 409 disables saving without retrying, and **Reload stored
assignment** confirms discarding the selection before loading current state.
The resolver now supplies the exact release to the fixed synthetic dependency
proof below. It is not wired to the existing hosted application, delegated SQL
adapter or a live agent. Pins are local configuration, not question
classification, cross-ontology composition or data permissions.

### Running the assigned synthetic question

After publishing and assigning a compatible supply-chain version, remain in
**Use-case assignments** and find **Synthetic dependency question**. Enter
`DEMO-SUP-001` (the default) and select **Run synthetic question**. Any of the
three configured demo roles can run the question when admitted to the use case,
its pinned catalog and the fixed fixture policy; publisher role is required
only for changing assignments.

This answers the existing fixed supplier-dependency question, not arbitrary
natural language. Each request resolves the current pin through the publication
store, validates a detached published catalog document, and reuses the existing
dependency planner and evidence checks. It does not choose a catalog/version
from the question, current browse selection or a file fallback. Draft,
unassigned, retired, inaccessible or incompatible targets cannot bypass these
checks. A newly published version does not affect the answer until a publisher
explicitly reassigns the use case.

The answer shows its use-case/assignment revision, catalog ID/version,
source object, exact snapshot, dataset/calculation versions, mock program scope
and checked supplier/part/program/BOM evidence. The fixture contains two
programs, but launcher policies admit only `DEMO-PROG-001`. Try `DEMO-SUP-999`
to see an empty authorized result; it is **not proof of no global impact**.
No schedule impact is calculated. No model, SQL connection or cloud service is
invoked, and running the proof does not change catalog or assignment history.

`create_app(..., fixture_access={principal_id: CatalogAccess(...)})` supplies
server-controlled mock metadata/source/program policy. This mapping is
snapshotted at app creation and may only name configured test actors. Omitting
an actor's policy denies the proof rather than inferring access from its
workflow role. The local launcher configures the same bounded fixture policy
for all three demo actors, independently of their editor/reviewer/publisher
roles. The request accepts only the synthetic supplier identifier, never
grants, a source, a version, an evidence path or a draft override.

Answers are request-start snapshots, not continuing publication/permission
authority. Every run resolves again; there is no cached-catalog shortcut or
automatic retry. Starting a question, changing its supplier, reloading the
panel, changing use case/identity or receiving an error clears/hides previous
answers. In-flight requests lock panel navigation; request cleanup aborts
detached browser work. Results appear only when the refreshed pin still matches
their assignment revision/catalog/version and remains published.

Build and **restart the local API** to load this backend addition, preserving
any existing `--store`, `--catalog-id` and `--use-case-id` options. A page refresh
alone cannot install the endpoint. **Temporary stores reset on restart**; no
running preview is migrated or restarted automatically. Once the new server is
running, questions use its current store without further restarts or exports.
The CLI file-based proof, hosted application and delegated SQL adapter keep
their existing behavior.

### Governed local tool boundary

The local API also exposes three tool contracts from `local_tools.py`. These
are ordinary in-process Python/HTTP operations, **not an MCP server, an agent,
natural-language routing or live Fabric inventory**. The workspace's separate
**Local tool walkthrough** exposes these operations; the synthetic-question
button keeps its existing behavior.

`GET /local-tools` advertises names, descriptions and strict JSON input schemas.
`POST /use-cases/{id}/tools/{name}` accepts the tool arguments directly as its
JSON body. All requests require a configured test identity and existing local
request protections. Invocation additionally requires an independent
server-configured `fixture_access` policy, even for discovery.

| Tool | Arguments | Behavior |
|---|---|---|
| `discover_sources` | `{}` | Resolve the active pin and list only admitted source IDs, descriptions, snapshots and supported fixture operations |
| `get_semantic_context` | `source_id` | Resolve again and return only that admitted source's definitions and mappings |
| `execute_query_plan` | `operation`, `source_id`, `supplier_id`, `expected_assignment` | Resolve again, require the exact reviewed assignment, validate the fixed dependency operation and execute checked fixture evidence |

In **Use-case assignments**, with an active published pin:

1. Select **Discover sources** in **Local tool walkthrough**. No source is
   automatically selected and no rows are queried.
2. Choose a **Discovered source**, then select **Inspect semantic context**.
   Inspect entity/relationship names and expand **Source definitions and physical
   mappings** for the full returned source-scoped context.
3. Enter **Plan supplier ID**, initially `DEMO-SUP-001`, then select **Review
   dependency plan**. The displayed JSON includes the source, operation, supplier
   and complete expected assignment. This step is local and does not query data
   or approve publication.
4. Select **Execute reviewed plan** to run the checked fixture operation.
   The result retains the same assignment/source/snapshot/BOM provenance and
   scope caveats as the existing synthetic question. Try `DEMO-SUP-999` for an
   authorized-empty result.

Changing source or supplier clears dependent plans and answers. New discovery,
tool failures, panel reload, assignment edits and use-case/identity changes clear
old walkthrough context. Requests lock panel navigation and the other question
controls; detached requests are aborted. After each tool call, the workspace
refreshes the pin and shows context/plans/results only when they still match an
active published assignment. A stale plan fails rather than selecting a new pin;
discover and inspect again. Unsupported/empty discovery never enables execution.
The JSON view wraps at narrow widths and displays metadata as text, never HTML.

Build the UI and restart an older backend to load the tool endpoints, preserving
existing launch options. Temporary stores reset on restart; no running preview
is restarted or migrated automatically.

Discovery and semantic reads never query rows. Metadata visibility does not
grant program access: a metadata-only caller may discover a source but still
cannot execute. Discovery lists the approved catalog's sources, not sources
found by crawling Fabric. Descriptions and definitions are untrusted metadata,
not instructions. A source may be visible with no supported fixture operations.

The only execution operation is `supplier_dependencies`. The caller cannot
provide SQL, columns, joins, object names, credentials, permissions or row limits.
Physical mappings come from the release and must target the registered fixture
object `quartermaster-gold / dbo.qm_gold_exposure_evidence`. The existing
200-row evidence cap, exact snapshot, classification, scope and projection
checks still apply. No delegated SQL adapter or live connection is invoked.

For example, after publishing and assigning a compatible release, use the
following standard-library client against a **restarted** local API. It prints
discovery and semantic context, then submits an explicit structured plan:

```bash
python3 - <<'PY'
import json
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8771/use-cases/supply-chain-impact/tools/"

def call(name, arguments):
    request = Request(base + name, data=json.dumps(arguments).encode(), headers={
        "X-Demo-Actor": "demo-reviewer", "Content-Type": "application/json",
    })
    with urlopen(request, timeout=10) as response:
        return json.load(response)

print(json.dumps(call("discover_sources", {}), indent=2))
context = call("get_semantic_context", {"source_id": "quartermaster-gold"})
print(json.dumps(context, indent=2))
plan = {
    "operation": "supplier_dependencies", "source_id": "quartermaster-gold",
    "supplier_id": "DEMO-SUP-001", "expected_assignment": context["assignment"],
}
print(json.dumps(call("execute_query_plan", plan), indent=2))
PY
```

`expected_assignment` contains `use_case_id`, `revision`, `catalog_id` and
`catalog_version` from discovery/context. If the pin changes, execution returns
409 rather than adapting or retrying the old plan. Even unassigning and
reassigning the same release invalidates it. Retired, unassigned, inaccessible
or unsupported targets fail without fallback. Each successful response retains
its request-start assignment snapshot; this is not ongoing authorization.
No new durable query history or model/data boundary is introduced.

Run the browser suite after installing its browser runtime:

```bash
(cd ontology/web && npx playwright install chromium)
npm --prefix ontology/web test
```

`npm test` includes TypeScript checking and a production build. Playwright starts
and stops its own same-origin server on loopback port 8772 with temporary storage.
Tests exercise browsing, expanded-map keyboard dismissal and focus restoration,
temporary node dragging without catalog writes, role-specific lifecycle actions,
confirmation/cancellation, stale revisions, identity/error clearing, empty
states and narrow screens. Authoring cases cover immutable published copies,
review reset, existing property edits, validation/conflict preservation,
schema-loading failure and unsaved-change protection. Multi-ontology cases
cover independent edits, versions and
publication, stale source revisions, duplicate destination IDs, catalog-switch
failures and narrow-screen creation. Definition-creation cases cover composite
keys, mapped entity/relationship properties, complete endpoint mappings, review
reset, duplicate/invalid inputs, stale-save preservation, same-source endpoints
and unfinished-addition protection. Assignment cases cover explicit published
selection, role gates, audit, confirmation/cancellation, conflict preservation,
retired-target resolution without fallback, API failure clearing and startup
admission. Synthetic-question cases cover exact version/reassignment evidence,
authorized empty results, retired/unassigned rejection, request locks, stale
answer clearing, identity/use-case changes and narrow-screen presentation.
Tool walkthrough cases cover explicit selection/review, exact submitted plans,
stale-pin rejection, failure/context clearing, cross-panel request locks,
unsupported/empty sources and narrow JSON display.
No existing application server is reused.
Chromium also requires Linux runtime libraries; coordinate system-package installation
on shared machines. CI installs them only on its disposable runner.

## Offline Checkpoint A input preparation

[`prepare_planning_evidence.py`](prepare_planning_evidence.py) exports
**unapproved logical inputs for local human review**, not planner results.
It uses only the base ontology dependencies. There is no SDK, network, model,
planner invocation, evidence-row read, scoring, execution or attempt-ledger write.
This capability completes the offline preparation implementation, **not
Checkpoint A acceptance**; see the [pending human decisions](../docs/ontology-roadmap.md#checkpoint-a-preparation--pending-human-acceptance).

### Existing store and explicit mock configuration

Supply an **existing persistent synthetic SQLite publication store** containing
an active published release and an existing use-case assignment. The tool opens
it in SQLite `mode=rw`; it never initializes, migrates, seeds, publishes or
assigns anything. The seed fixture is draft and is not a valid published pin.
The publication demo and test helpers use temporary stores; they do not supply
persistent authority for an operator's export.

The following is the exact **SYNTHETIC** configuration used by the focused tests'
initial published fixture. Save an operator-owned copy, for example as ignored
`ontology/.local/planning-preparation.local.json`. Before running, replace
`expected_assignment` with the **actual existing published pin and assignment
revision from your store**; revision `1` and version `0.1.0` below are examples,
not inferred defaults or claims about your store. Set actor/access policy
explicitly for the intended local mock review; these are trusted operator
configuration, **not authentication or permission grants**.

```json
{
  "schema_version": "1.0.0",
  "mode": "offline-local-input-preparation",
  "expected_assignment": {
    "use_case_id": "supply-chain-impact",
    "revision": 1,
    "catalog_id": "quartermaster-supply-chain",
    "catalog_version": "0.1.0"
  },
  "source_id": "quartermaster-gold",
  "expected_snapshot": "2026-12-01",
  "actor": {
    "principal_id": "demo-reviewer",
    "roles": ["reviewer"],
    "catalog_ids": ["quartermaster-supply-chain"],
    "use_case_ids": ["supply-chain-impact"]
  },
  "access": {
    "metadata_policy_refs": ["demo-catalog-readers"],
    "source_ids": ["quartermaster-gold"],
    "program_ids": ["DEMO-PROG-001"]
  }
}
```

`load_preparation_config(path)` requires all fields in this versioned envelope.
Unknown fields, duplicate JSON keys, nonfinite numbers, duplicate array items,
invalid policy/assignment types and configurations over 1 MiB are rejected.
The snapshot is fixed to `2026-12-01`; this is not a general-purpose exporter.
No environment configuration is loaded.

Create the destination yourself before running: the tool does **not** make
directories. The resolved output directory must be outside the checkout or
under its actual ignored `ontology/.local/`; symlinking `.local` to another
checkout directory does not exempt that directory. For example, with the
existing store and locally saved configuration above:

```bash
mkdir -p ontology/.local/checkpoint-a
uv run --project ontology --locked python ontology/prepare_planning_evidence.py \
  --store ontology/.local/publication.sqlite \
  --config ontology/.local/planning-preparation.local.json \
  --output-dir ontology/.local/checkpoint-a \
  --allow-test-identities
```

All three paths and `--allow-test-identities` are explicit; there is no draft
override, automatic publication/assignment or latest/default fallback. This
example does not create a config or store.

### Bundle, receipt and consistency boundary

The library entry point is
`prepare_planning_evidence(*, store, actor, access, expected_assignment, source_id, expected_snapshot, output_dir)`.
One SQLite `BEGIN IMMEDIATE` reservation holds through export and blocks
cooperating local writers. Reads recheck the exact assignment and complete
active synthetic published release; a final release/pin and corpus check occurs
before linking the artifact. The transaction rolls back without application
writes. Paths and ancestors must remain trusted and stable; the reservation
does not protect against filesystem-owner tampering or make exports track later
retirement, reassignment or revocation.

For each fixed smoke case, preparation calls only `discover_sources` then
`get_semantic_context`, requires exactly one eligible source with the configured
identity/snapshot, and applies the shared `async_planning.project_planner_input`.
The case order is:

1. `known-supplier` — `Which programs depend on DEMO-SUP-001?`
2. `unknown-fixture-supplier` — `Which programs depend on DEMO-SUP-999?`
3. `metadata-without-program-access` — `Which programs depend on DEMO-SUP-001?`

The third case uses **zero program access**, preserving metadata/source
admission without modifying the configured policy. Each case contains
`select_source` and `plan` projections: **six projections in one bundle**, not
six files or six model submissions.

The only final output file is:

```text
ontology/.local/checkpoint-a/
  planning-inputs-<sha256-of-bundle-bytes>.json
```

Its exact top-level fields are:

| Fields | Contents |
|---|---|
| `schema_version`, `mode`, `status`, `scope` | `"1.0.0"`, `"offline-local-input-preparation"`, `"UNAPPROVED"`, `"offline-local-input-review"` |
| `human_acceptance`, `external_disclosure`, `sdk_profile` | Each `"pending"` |
| `expected_assignment` | Full configured/resolved use-case ID, assignment revision, catalog ID/version |
| `release` | `hash_domain: "ontology-published-canonical-document-v1"` and `sha256` of the **entire resolved published catalog, including governance** |
| `corpus_ref` | `planning_acceptance.corpus_reference(load_corpus())`, in `corpus-id:version:sha256` form |
| `source_id`, `snapshot` | Configured source and fixed snapshot |
| `cases` | Ordered records with `case_id`, `select_source`, `plan`; each stage contains `projection` and its `sha256` |
| `warnings` | Unsanitized text, mock policy, pending human/disclosure/profile review and no-live-authority warnings |

Canonical bytes use UTF-8 JSON with sorted keys, compact separators,
`ensure_ascii=True` and `allow_nan=False`. Release, projection and bundle digests
are SHA-256 over their respective canonical JSON values. The release's versioned
hash-domain label identifies this canonical-document interpretation: it is
**not a hash of stored SQLite/release bytes or a domain-prefixed string**.
Projection hashes match `qualification_run.input_fingerprint` semantics without
importing that runner. Identical resolved inputs produce identical bundle bytes;
these docs claim no current operator artifact or digest.

The tool stages a mode-`0600` file in the destination, fsyncs it, atomically
hard-links the content-addressed final name without clobbering, removes staging
and fsyncs the directory. An existing final filename is refused even for equal
bytes. CLI success exits `0` and prints only a JSON receipt with exactly
`local_ref` (the basename), `sha256` (bundle digest), `case_count: 3`,
`projection_count: 6` and `byte_count`. It does not print projections, questions,
policy or absolute paths. The library returns the same fields as a
`PreparationReceipt`; there is no separate receipt file.

### Errors and review limits

Failures exit `2` with only `{"code": "...", "message": "..."}` on stderr and
no success receipt. Diagnostics use fixed sanitized messages.

| Code | Operator action |
|---|---|
| `invalid-config` | Check required CLI flags, strict config, fixed source/snapshot and types; no test-identity opt-in also fails here |
| `admission-denied` | Check mock workflow/catalog/use-case and metadata/source admission, including the single eligible source |
| `pin-conflict` | Reinspect the actual active pin/revision and publication; do not silently substitute a draft or new target |
| `store-unavailable` | Check the existing database, compatible schema and local lock contention; no initialization/migration is attempted |
| `invalid-destination` | Supply an existing directory in a permitted resolved location |
| `prelink-failure` | No final output was linked by this attempt; check destination permissions, existing final filename or input/corpus drift |
| `postlink-durability` | A complete final artifact may remain, but success/durability was not confirmed; inspect locally rather than treating it as success or blindly retrying |

The tool never replaces or removes an existing final artifact and does not
retry. Structural identity/grants, physical bindings and rows are excluded from
the projections, but the bundle separately records the assignment. **Free text
is NOT sanitized**: inspect questions, logical metadata, descriptions and
properties locally before any disclosure. Logical hashes do not freeze final
SDK instructions, wire schemas, deployment/settings or request controls.
Human acceptance, external-disclosure approval and SDK-profile evidence remain
pending; the bundle grants no live authority, production qualification or
evidence-execution permission.

Focused regression command (base dependencies only):

```bash
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_planning_evidence.py'
```

## Offline bounded planning contract

[`local_planning.py`](local_planning.py) adds
`plan_question(store, actor, access, planner, *, use_case_id, question)`.
The `planner` is an explicitly injected callable, used only with mocked
responses. **The synchronous contract has no model client, HTTP endpoint,
natural-language parser, live discovery or automatic execution.** The separate
opt-in mock workspace flow below does not call this synchronous contract. Questions
are passed as data; tests supply the proposed interpretation rather than proving
that a real model can interpret them correctly.

The trusted orchestration follows this fixed, bounded sequence:

1. Invoke `discover_sources` against the current published pin and independent
   metadata policy. Offer only admitted sources supporting the fixture operation.
   If none are available, return unsupported without calling the planner.
2. Call the planner with stage `select_source`, the question, admitted candidate
   metadata and a strict response schema. Accept source selection, clarification
   or unsupported. A selection must name an offered source.
3. Invoke `get_semantic_context` for that source and require the same assignment.
   Call the planner once more, with stage `plan`, the question, inspected context
   and a strict proposal schema. Accept a structured dependency proposal,
   clarification or unsupported; the proposal must retain the inspected source.
4. Attach the expected assignment in trusted code, validate against the existing
   `execute_query_plan` contract, and recheck the active pin before returning.
   No evidence is queried. Executing later still requires explicit review and the
   existing execution tool's fresh publication, scope and evidence checks.

Each callable receives a detached dictionary with `stage`, fixed `instructions`,
untrusted `data` and `response_schema`. Caller identities, role/program grants,
credentials and evidence rows are never supplied. Metadata descriptions cannot
alter allowed outcomes, sources or operations. Callables cannot supply SQL,
permissions, an ontology pin or a factual answer through the response schema.

Source-selection responses are
`{"outcome":"select_source","source_id":"quartermaster-gold"}`.
A proposal is
`{"outcome":"plan","operation":"supplier_dependencies","source_id":"quartermaster-gold","supplier_id":"DEMO-SUP-001"}`.
Either stage can instead return
`{"outcome":"clarification","message":"Specify the supplier."}` or
`{"outcome":"unsupported","message":"This operation is not supported."}`.
These messages are planner text, not checked factual answers. No clarification
conversation is resumed automatically.

Bounds are two planner calls, two metadata-tool calls, 2,000 question characters,
128 KiB per serialized planner input and 16 KiB per output. Unknown fields,
nonfinite/non-JSON values, malformed outcomes, hidden-source selection and
changed pins fail without retries or alternative-source searches. A metadata-only
caller may obtain a proposal but does not thereby receive program/data access.
Planning returns a request-local snapshot, not continuing authorization.

Successful results distinguish `planned`, `clarification` and `unsupported`,
retain the checked assignment and call counts, and set `evidence_executed` to
false. Only planned results contain a governed plan; none contain an answer.
Publication/scope conflicts and dependency failures propagate without retry.
No model-time deadline/cancellation guarantee is claimed for an arbitrary injected
synchronous callable. A live adapter, model/data boundary, timeout design and
production authentication require a separately approved slice.

Run the network/CLI/execution-blocked planning regressions:

```bash
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_local_planning.py'
```

The normal contract suite and CI discover these tests automatically. Existing
workspace, CLI, API and delegated SQL behavior remain unchanged, and no running
preview needs to be restarted for this library/test-only addition.

### Default-off async mock transport

[`mock_planning.py`](mock_planning.py) implements the **local-only adapter test
boundary**, independently of the unchanged synchronous callable. Its entry point
is `await plan_question_with_mock_transport(store, actor, access, *,
use_case_id, question, transport, count_tokens, enabled=True)`.
Without explicit boolean opt-in it rejects the request before metadata reads,
transport calls or token counting. The library creates no SDK, credential factory,
endpoint, environment-variable configuration, API or UI. The separate local
integration below explicitly wires deterministic mocks, not a live client.
Projection, wire normalization, deadlines and governed orchestration now live in
[`async_planning.py`](async_planning.py), which has no SDK dependency. The mock
wrapper preserves its signature, result mode and fixture behavior. Shared errors
use transport-neutral wording; there is no automatic SDK selection.

An explicitly injected async transport receives a detached Responses-shaped
request and `connect_timeout` / `read_timeout` keyword arguments; tests inject
`AsyncMock`, not a network client. An injected synchronous token counter sees the
entire serialized request contract, including instructions and schema, and must
return an integer within 8,192 input tokens. Mock counts are not model-qualified
token measurements. Requests specify `store=False`, `tool_choice="none"` and
1,024 maximum output tokens, with no tools, history or model-selected settings.

Allowlisted projection retains logical source descriptions, supported operations,
snapshot **values**, logical entity/property definitions and keys, and relationship
endpoints/cardinality. It excludes assignment/catalog identifiers, caller policy,
physical bindings, join/snapshot columns and connection/authentication settings.
Free-text descriptions are still untrusted and may mention sensitive or physical
details; structural projection is **not** content review or export authorization.

Wire schemas use required root-object fields with nullable inactive values.
Responses must contain exactly one completed assistant message and one text item,
decoded as one finite, duplicate-key-free JSON object. Mixed outcomes, unknown
fields/items, refusals, incomplete responses and dependency failures stop without
repair/retry. Normalization then uses the original strict local validators.
The adapter retains the two-call/two-metadata-read bounds, trusted assignment
attachment and final authoritative pin check; it never executes evidence.

For this mocked slice, only the narrow question shape
`Which programs depend on DEMO-SUP-001?` (with one valid synthetic supplier ID)
is admitted. Other wording, missing/multiple IDs, additional filters, dates,
forecasts and writes return clarification **without a transport call** rather
than risk silently dropping conditions. A proposed supplier must equal the
explicit question identifier. This conservative template gate is not a general
natural-language parser or proof of model interpretation quality.

Default limits are 5-second connect, 20-second per-call and 45-second overall
deadlines; `PlanningLimits` may tighten, not increase, them. Each call is clamped
to remaining time. Cooperative async transport work is canceled on timeout or
caller cancellation; a returned result after suppressed cancellation is rejected.
Blocking token counters/local SQLite operations are not made preemptible, and a
transport that never yields or ignores cancellation indefinitely is outside this
contract. This boundary cannot revoke remote processing or charges.

Run both planning suites (also included in normal contract discovery/CI):

```bash
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_*planning.py'
```

### Opt-in mock planning workspace

The local API/workspace can now exercise the async boundary using deterministic
responses from [`api/mock_planner.py`](api/mock_planner.py). **This is not model
inference or natural-language qualification.** No SDK, credential acquisition,
network transport, live source discovery or Fabric read is added. The mock token
counter is a fixed zero placeholder, not a model-token measurement; byte bounds
and request deadlines still apply.

Mock planning is **off by default**. `create_app(..., allow_mock_planning=True)`
or the launcher's separate `--allow-mock-planning` switch enables it. Browser
requests cannot enable it or select a transport, model, endpoint, pin or grants.
Configured-test-identity `GET /mock-planning` reports configuration; the
`POST /use-cases/{id}/mock-planning` route is registered only when enabled and
accepts exactly `{"question":"Which programs depend on DEMO-SUP-001?"}`. The
existing loopback/Host/same-origin/test-identity guards and independent fixture
metadata policy apply. Unknown/extra request fields fail; no program scope is
inferred from workflow roles. Planning returns no rows or factual answer.

Build the UI, then explicitly start or restart your local preview with opt-in:

```bash
npm --prefix ontology/web run build
npm --prefix ontology/web run serve -- --allow-mock-planning --use-case-id supply-chain-impact
```

Restarting a temporary-store preview resets publication and assignments. Use
the existing persistent-store instructions if you need to retain them. Reload
the browser after changing launcher flags; never restart an existing preview
implicitly. No public deployment or tunneling is supported.

Validate, review and publish through the normal workspace governance flow, then
pin a compatible published version in **Use-case assignments**. The new **Mock question planning**
panel appears only when enabled:

1. Enter the reviewed synthetic question shape with one valid supplier ID and
   click **Plan mock question**. Discovery/context remain governed metadata reads;
   no evidence request occurs. Other wording/extra conditions clarify, and no
   admitted supported source returns unsupported without planner calls.
2. Inspect the proposed JSON supplier/source/current pin and click **Review mock
   plan**. This only marks local review; it is not publication approval or a grant.
3. Click **Execute reviewed mock plan** to invoke the unchanged fixture execution
   tool. It freshly checks the complete expected pin, publication and program
   scope. Metadata-only callers can plan but cannot thereby obtain evidence.

All three question/tool flows share pending locks. Input changes, errors, reload,
assignment editing, identity/use-case changes and stale/retired pins clear or hide
prior plans, review state and answers. Requests are not retried; no replacement
source/version is selected. Browser requests are aborted when their panel detaches;
this is not a guarantee of server-side disconnect cancellation or remote revocation.
Plans are request-local and never persisted to history. The original synthetic
proof and explicit tool walkthrough remain available.

The API tests cover default-off registration, launcher opt-in, strict envelopes,
planning without evidence, separate execution, policy/publication guards and
sanitized dependency failures. Five browser cases cover the review flow and
stale-state/locking behavior, with version namespace `8.x`. Playwright explicitly
enables the mock flow only on its owned temporary-store server at port 8772.

### Government planning SDK transport (mock-verified only)

[`planning_sdk/adapter.py`](planning_sdk/adapter.py) adds `PlannerSettings` and
the async callable `GovernmentPlanningTransport`. **It is an unwired library,
not live-inference approval or a new launcher/API mode.** The existing
`--allow-mock-planning` panel always uses deterministic mocks, even if SDK
configuration values exist. No real credentials, tokens, inference, grants,
provisioning, deployment or live Fabric operations were used for this slice.

`PlannerSettings()` defaults disabled. `PlannerSettings.from_environment(mapping,
approved_project_endpoints=frozenset(...))` reads an **explicitly provided**
trusted mapping, not process settings automatically. `ONTOLOGY_PLANNER_ENABLED`
must be exactly `true` or `false` (default `false`); enabled settings require
`ONTOLOGY_PLANNER_PROJECT_ENDPOINT`, `ONTOLOGY_PLANNER_DEPLOYMENT` and
`ONTOLOGY_PLANNER_AUTH_MODE` (`government-developer` or `managed-identity`).
The project URL must be exact, operator-allowlisted HTTPS Government project
syntax with no userinfo, port, query, fragment, encoded path or trailing slash.
There is no suffix-only admission, model-selected endpoint/deployment or fallback.

Constructing the transport creates no SDK client or credential. Disabled calls
stop before SDK imports, token counting or credential factories. Enabled calls
require an explicitly supplied async credential-context factory and a token
counter qualified for the selected model. **No credential implementation or
automatic credential chain is provided.** The factory receives the declared
auth mode and Government authority `login.microsoftonline.us`; actual principal,
tenant/cloud, role and processing approval remain operator-owned qualification,
not facts established by a mode string or mock. Managed identity here could
invoke Foundry only, never replace per-user Fabric OBO.

The transport accepts only the existing minimized planning request, fixed
instructions/wire schemas and stateless controls. A local schema derived from
the catalog contract rejects nested physical bindings, columns, assignments,
identity, grants and extra settings. The synthetic question-template gate
remains; structure cannot certify that free text is safe to export. It serializes
only the allowlisted projection to the SDK and supplies the deployment from
trusted settings. Token counting covers the full final SDK request, including
instructions/schema/deployment, with the 8,192-token and 128-KiB limits. No
tokenizer is guessed; mock counts do not qualify a real model.

Each call owns fresh async credential, Project, HTTP and OpenAI contexts, all
closed on success/failure/cancellation. The Government scope
`https://ai.azure.us/.default` overrides both SDK credential scopes and the
OpenAI bearer provider; alternate scope requests and string API keys fail.
The Project API is explicitly `v1`, preview and SDK request logging are disabled,
both SDK retry counts are zero, and requests use `store=False`, no tools/history,
`tool_choice="none"` and 1,024 maximum output tokens. HTTP environment proxies
are disabled, redirects are rejected and a request hook permits only POST to
the exact approved project's `/openai/v1/responses` URL. No other SDK operation
is called. SDK/library logging and retention still require live qualification;
these controls do not establish zero retention.

Connect/read bounds are at most 5/20 seconds, passed from the caller's remaining
deadline. The transport also bounds the complete async call, including token
acquisition/context setup, by that read deadline. It rejects late results even
when a dependency suppresses cancellation; blocking imports/token counters and
noncooperative dependencies are not made preemptible. It returns the complete
SDK response envelope only after existing strict wire normalization accepts it,
preserving refusal/incomplete/unknown-item rejection rather than flattening
`output_text`. SDK failures are sanitized without repair or retry.

The transport alone does **not** resolve source permissions, attach/recheck
ontology pins or orchestrate two model stages. The governed library wrapper below
adds those checks; any future runtime integration must
preserve the existing governed planning boundary, 45-second overall deadline,
separate explicit execution and operator-reviewed synthetic corpus. A local
mock-qualification record is implemented below; actual deployment/version/upgrade policy, Government
identity/API compatibility, tokenization, privacy/residency/retention and spend
approval remain pending; no live test or runtime wiring is authorized here.

Install/test the isolated optional extra; all SDK clients, network and token
operations are mocked, including the SDK's import-time platform probe:

```bash
uv sync --project ontology --locked --extra planning-sdk
uv run --project ontology --locked --extra planning-sdk python -m unittest discover -s ontology/planning_sdk -p 'test_*.py'
```

The `planning-sdk` CI job runs this separate suite; base contract/API/workspace
commands do not require the extra. The SDK's async client and Government defaults
were checked against [Microsoft's SDK reference](https://learn.microsoft.com/en-us/python/api/azure-ai-projects/azure.ai.projects.aio.aiprojectclient?view=azure-python)
and the locked package implementation. This is local compatibility evidence,
not qualification against an actual Government endpoint/model.

### Governed SDK planning library (mock-verified only)

[`planning_sdk/planning.py`](planning_sdk/planning.py) adds
`await plan_question_with_sdk(store, actor, access, *, use_case_id, question,
settings=None, credential_factory=None, count_tokens=None, limits=None,
qualification=None, qualification_target=None)`.
Defaults reject the call before store reads, token counting or client creation.
An explicitly enabled `PlannerSettings`, approved injected async credential
factory, model-qualified token counter and matching local mock-qualification
record/target declaration are required. **No API, UI, launcher,
automatic credential chain or live qualification entry point is added.** The
existing mock workspace stays deterministic.

The wrapper uses the dependency-neutral `plan_question_async` core rather than
duplicating the publication/policy checks. It discovers admitted sources from the
exact current published pin, obtains one source-scoped semantic context, accepts
at most two SDK proposals, then attaches the trusted expected assignment and
rechecks authoritative publication/assignment before returning. The model receives
only minimized logical metadata; it cannot choose a pin, permissions or SQL.
No evidence executes, no factual answer is returned and no alternative source,
retry, repair or clarification conversation is attempted.

The SDK's `count_input_tokens` preflight translates the same minimized payload
into final SDK arguments before counting. The counter therefore always sees the
deployment and serialized SDK input, including instructions/schema. It is checked
again at submission: up to four token checks for two model calls, not additional
model requests. The 45-second overall deadline encloses both stages; each SDK
call's connect/read limits are clamped to remaining time. Invalid sources,
invented supplier IDs, denied metadata, reassignment/retirement, malformed/refused
output and cancellations produce no executable plan. Known SDK response-error
types remain distinct from sanitized dependency failures.

Results use `mode: government-sdk-planning-prototype`, with the checked assignment,
plan or clarification/unsupported message, call counts and `evidence_executed:
false`; none contain an answer. Metadata-only callers may plan but gain no row
access. Catalog actors/policies are still local test records, not production
authentication. Any later fixture execution remains a separately reviewed action
through the existing tool and fresh pin/program-policy checks.

Integration regressions use published local catalogs and mocked SDK/network/
token access, alongside the 12 SDK transport tests, in the existing `planning-sdk`
CI suite. They verify the complete two-stage boundary, authority/empty admission,
source/supplier rejection, terminal/refused/malformed outcomes, final token bounds
and timeout/cancellation cleanup. The synchronous offline planner, mock wrapper
contract and default-off API/workspace remain unchanged apart from their shared
core implementation. These mocks still do not qualify a real model, identity,
retention policy or spend boundary.

### Local planning qualification record (mock-only)

[`planning_sdk/qualification.py`](planning_sdk/qualification.py) adds an explicit
local compatibility gate to the SDK planning wrapper. Missing records now fail
closed rather than allowing an enabled library call to proceed. Neither the
deterministic mock wrapper/workspace nor the low-level SDK transport primitive
loads a qualification record or changes behavior.

`draft_qualification_manifest(settings, target, limits=None)` returns an in-memory
**draft**, with `review: null`. It never writes a file or automatically marks tests
as approval. `target` must be a complete trusted dictionary of nonsecret labels:
`model_name`, `model_version`, `deployment_type`, `region`, `upgrade_policy`,
`credential_profile_ref` and `token_counter_ref`. Supply it separately to the
SDK wrapper as `qualification_target`; never derive the current target from the
record being checked, browser input or model output.

The version `1.0.0` record contains:

| Field | Local check |
|---|---|
| `scope` / `status` | Only `local-mocked-sdk-only`; only `draft` or `mock-verified` are recognized, and drafts cannot pass |
| `profile.settings` / `profile.target` | Exact Government endpoint, deployment, auth mode, authority/scope, Project/Responses API versions and separately supplied target declarations |
| `profile.runtime` | Exact installed Python and relevant SDK/HTTP/identity/validator package versions |
| `profile.contracts` | Prompt/wire version and hashes; SHA-256 fingerprints of the projection/orchestration, SDK/qualification/evaluator code, publication/tools/catalog validators, schemas, corpus, dependency manifest and lockfile |
| `profile.acceptance_corpus_ref` | Content-addressed reference to the exact bundled proposed synthetic acceptance corpus |
| `profile.limits` | Exact connect/read/overall deadlines and existing call, character, byte and token bounds |
| `review` | UTC `reviewed_at` and exclusive `expires_at`, plus nonempty `test_report_ref` / `boundary_review_ref` handles and a `synthetic_corpus_ref` matching the profile |

After separately reviewing the **mock-only** evidence, a caller may supply a
`mock-verified` record with those review fields. Test-report and boundary-review
references are opaque nonsecret identifiers, not credentials, personal identities,
URLs or evidence contents. The corpus reference is
`corpus-id:version:sha256` from `planning_acceptance.corpus_reference`; a label
alone is rejected. No approved record is checked into this repository; tests construct
synthetic records only. Use ignored `ontology/.local/` for operator-owned local
artifacts, never secrets or live approval claims.

`load_qualification_manifest(path)` reads only the explicitly supplied JSON path,
bounded to 64 KiB, rejecting duplicate keys, nonfinite values and malformed JSON.
Loading is not validation. `validate_qualification(manifest, settings, target,
limits=None)` rejects unknown/missing fields, future/expired reviews and any
profile drift. Changing even a qualified file's bytes or tightening a deadline
requires a new record; validation never silently refreshes it. Missing installed
packages or implementation files fail closed without leaking dependency errors.

The SDK wrapper snapshots the supplied record/target and checks compatibility
before store access, before and after each qualified token count, around each
SDK stage and before returning. A changed implementation or expiry therefore
prevents further SDK work or an accepted result; these checks do not revoke
already submitted provider processing or charges. The record and evidence
references never enter the model payload. Local file/version checks are
synchronous and do not make blocking work preemptible. The wrapper's overall
deadline also covers these checks and rejects late results after blocking work.

**This is not signed approval, credential verification, a network sandbox or
live qualification.** A self-authored `mock-verified` status does not establish
evidence authenticity or that an injected dependency is actually mocked. Target
labels do not inspect the remote model/version, upgrade policy, region, actual
principal or tokenizer. No `live-qualified` state, cloud lookup, live runner or
runtime integration exists. Actual identity/permissions, synthetic export review,
quality, deployment/residency/retention, quota and spend acceptance remain
separately approved work; a deployment alias or local record cannot pin a remote
model or grant permission.

### Proposed synthetic planning acceptance corpus

[`contracts/fixtures/planning-acceptance.corpus.json`](contracts/fixtures/planning-acceptance.corpus.json)
contains **28 proposed cases**, validated by
[`planning-acceptance.schema.json`](contracts/planning-acceptance.schema.json).
It is a local regression proposal, **not human-reviewed ground truth or live-model
qualification**. Questions, source/supplier identifiers and scenarios are synthetic.
Each case states its question, controlled scenario, expected behavior, exact
structured outcome/plan, SDK-call count and metadata-tool trace.

The cases cover exact supplier plans, metadata-only admission, empty/denied
metadata, missing pins, missing/ambiguous/multiple suppliers, extra filters/dates,
forecasts/writes/joins, an unreviewed paraphrase, hidden/changed sources, wrong or
missing arguments, injected pins, reassignment/retirement, refusal/incomplete/
malformed output, dependency failure, deadline and cancellation. The current
template gate returns **clarification before SDK access** for unreviewed wording;
these cases do not demonstrate natural-language understanding or model refusal
quality. Planning `DEMO-SUP-999` does not read rows or establish no global impact.
Multiple simultaneously eligible sources remain untested: the fixed fixture
registry admits only one physical source/operation tuple.

[`planning_acceptance.py`](planning_acceptance.py) is a local scorer, not a model
runner. `evaluate_acceptance(corpus, observations)` requires every case exactly
once and a matching content-addressed corpus reference. Replay observations
contain a result **or** fixed error code, independent SDK-call/tool/evidence
counters and a separately captured trusted assignment. The scorer checks exact
arguments and pin, strict result shape, question, counts/tool order, no evidence
access and no result after error. Missing/duplicate/unknown observations and stale
corpus references fail closed. Reports contain case IDs, pass/fail codes and
counts, never questions, raw output, plans, exception messages or credentials.

The SDK replay test uses a fresh published local store per case, separately
scripted mocked responses/faults and independent observation capture; response
scripts never read expected outcomes. Network/CLI/evidence guards must remain
uncalled, and pending SDK contexts must close. Run the existing suites, or the
focused harness:

```bash
uv run --project ontology --locked --extra planning-sdk python -m unittest discover -s ontology/planning_sdk -p 'test_acceptance.py'
uv run --project ontology --locked python -m unittest discover -s ontology/contracts -p 'test_planning_acceptance.py'
```

An explicitly supplied replay JSON can also be scored without importing SDK
clients, choosing credentials or making requests:

```bash
uv run --project ontology --locked python ontology/planning_acceptance.py ontology/.local/planning-replay.json
```

Its envelope is `schema_version: "1.0.0"`, `mode: "mocked-sdk-replay"`,
`corpus_ref` and `cases`; each observation has `case_id`, `result`, `error`,
`expected_assignment`, `sdk_calls`, `tool_names` and `evidence_calls`.
Exit status is 0 for all passing, 1 for mismatches and 2 for invalid inputs.
No replay/report is written automatically and no qualification is promoted.
The scorer is checked in the base contracts CI suite; mocked replays run in the
existing optional SDK CI job.

Changing the corpus (including proposed expectations) or evaluator invalidates
existing mock qualification records. Passing scripted mocks proves contract/
harness behavior only, not real model quality, terminal-message adequacy,
identity, safety of exported free text, latency, retention/residency or spend.
Self-reported replay observations are not authenticated evidence. Human review
of expectations and separately approved live evaluation remain required.

The
[planning-only live-model pilot](../docs/architecture/interim-agent-ontology.md#planning-only-live-model-pilot-proposed)
defines the live adapter's minimized metadata boundary, Government configuration,
strict wire-to-local schema normalization, request controls and approval gates.
The mock workspace and mock-verified governed SDK library are implemented; live
inference and SDK API/UI/runtime integration remain unqualified and unwired.
The [live-qualification readiness review](../docs/architecture/interim-agent-ontology.md#live-qualification-readiness-review-planning-only)
records the remaining decisions, deliberate tooling blockers and proposed bounded
smoke subset. Every live approval is pending; merging that checklist authorizes
no sign-in, service call, spend or runtime enablement.
Existing local root-`oneOf` schemas must not be passed unchanged to provider
structured outputs; local semantic validation remains authoritative.

### Mock qualification-only run contract

[`planning_sdk/qualification_run.py`](planning_sdk/qualification_run.py) adds
`run_mock_qualification`, a **default-off library contract tested only with mocked
SDK, credential, token and network operations**. There is no live permit state,
CLI, API/UI/launcher wiring or automatic qualification promotion. The existing
workspace stays deterministic. A mock label cannot prove an injected dependency
is mocked; this library is not a process-wide network sandbox.

`draft_mock_run_permit(qualification, *, run_id, expected_assignment,
projected_inputs, case_ids=SMOKE_CASE_IDS, max_attempts=6)` returns an in-memory
draft with no approval or file writes. Supply separately inspected dry-run logical
inputs from `project_planner_input` for both `select_source` and `plan` for every
selected case. The permit binds their canonical JSON SHA-256 fingerprints, the
whole mock qualification record, the exact trusted assignment and a single-use
opaque run ID. Hashing does not review or release free text.

Only `local-mocked-qualification-run` scope and `draft` / `mock-authorized` states
exist. An explicitly supplied mock-authorized permit needs UTC `not_before` and
exclusive `expires_at` values, plus opaque nonsecret `run_approval_ref` and
`synthetic_release_ref` handles under `approval`. Its window cannot outlive the
qualification review. These are mock approval labels, not authenticated or signed
permission. Both the enabled SDK settings and runner `enabled=True` are required,
along with the existing qualification/target, explicitly injected dependencies,
trusted local actor/access and an explicit durable ledger.

Select one to three unique cases from `known-supplier`,
`unknown-fixture-supplier` and `metadata-without-program-access`. The runner
processes them serially, at most two submissions per case in selection/plan order
and six total, with no retries, repairs, alternate sources or evidence execution.
The metadata-only case removes program scope; it never grants metadata or data
access. Before SDK imports or credential/client work, each admission rechecks
the current permit/pin, exact logical input hash, stage order and remaining
attempt budget. Final SDK controls, schema/instructions, deployment and full
request token counting remain governed by the qualification-bound transport.

[`QualificationRunLedger`](planning_sdk/run_ledger.py) takes an explicit local
SQLite file, separate from the publication database; use ignored
`ontology/.local/` for operator-owned artifacts. Its fresh-connection
`BEGIN IMMEDIATE` transactions durably claim the run ID and reserve each attempt
**before** credential/client work. Reservations are never refunded, including
credential failures, cancellation, deadline expiry and incomplete process exits.
Reopening the same file cannot reclaim any existing ID. A crash or failed final
evidence write can leave a `running` row with spent reservations and no report:
that is incomplete, not success, and requires a separately approved new run ID.
No automatic resume/reset exists. Ledger loss, replacement or manual edits are
operator-controlled and defeat continuity; this is not authentication, tamper
protection, a cloud monetary cap or customer concurrent-user isolation acceptance.

The runner stops the entire run at the first mismatch or admission/dependency
failure. Final qualification, permit/deadline and current-pin checks must pass
after scoring. It persists only IDs/fingerprints, case/tool names, fixed failure
codes, status and conservative reserved counts, never questions, metadata,
plans, model output, exception messages or credentials. A normal return requires
successful report persistence; external cancellation is propagated after an
attempt to save redacted evidence. Local synchronous persistence is not
preemptible and can finish after the run window. Reports describe completed
pre-commit checks, not continuing authority when later read.

Reserved input/output bounds are attempts multiplied by 8,192 / 1,024; six
attempts therefore reserve 49,152 / 6,144. They are **not actual token usage,
billed charges, delivery receipts or total HTTP-request counts**. The scorer uses
these conservative admission counts and observed metadata-tool attempts; row
access is forbidden by the orchestration, not measured by independent provider
telemetry. Guarded tests separately assert that evidence/network hooks remain
unused. All reports keep `live_model_quality_verified: false`. Live execution,
target/identity verification, export/tokenizer/privacy/spend decisions and
customer-owned acceptance remain pending; passing mocks authorizes none of them.

## Delegated SQL adapter (mock-verified only)

From the repository root:

```bash
uv sync --project ontology --locked --extra delegated-sql
uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_*.py'
uv run --project ontology --locked --extra delegated-sql python -m unittest discover -s ontology/adapters -p 'test_delegated_sql.py' -k test_government_obo_parameterized_read_and_connection_cleanup
```

[`adapters/delegated_sql.py`](adapters/delegated_sql.py) adds a request-local
reader with an explicit `SqlSource`: approved Government endpoint/database,
version-pinned certificate reference, allowed clients/users, logical source
and connection references, and a separate schema/object allowlist.
These settings and the per-user `CatalogAccess` mapping are trusted application
configuration, never question/model arguments.

The adapter reuses `foundry/service/delegated_identity.py` for Government
delegated-token validation and certificate-backed OBO,
`delegated_probe.py` for the existing settings/certificate provider, and
`foundry/tools/exposure.py` for token-based SQL connections. It neither invokes
the probe queries nor reads the hosted app's environment configuration.
It binds access to the validated token's object ID and refuses a substituted
scope. Metadata must be published and admitted by policy before any certificate
or SQL request. The source/object registry is checked independently of catalog
bindings. Publication fields still require a future trusted publication service;
they are not cryptographic proof of approval.

Only a backend-built parameterized `SELECT` is supported: supplier, exact
snapshot and authorized programs are bound values. Identifier validation,
projection limits, a 15-second query timeout and the existing 200-row evidence
limit remain enforced. The reader rechecks returned scope, versions and
classification; connection/cursor cleanup occurs on failures too. Each read
acquires a fresh OBO client/token cache and SQL connection. Managed identity
can retrieve the supporting certificate, never replace the user for SQL.

Tests block socket connections and CLI subprocesses, use locally signed
synthetic API tokens, and mock certificate retrieval, MSAL and ODBC. They cover
sequential request isolation, not concurrent-user or live-tenant acceptance.
The adapter has not been called against Fabric or wired into the offline CLI,
an HTTP API, the deployed app or its image. A future live entry point needs
explicit approval, real protected configuration, published catalog handling
and response labels appropriate to live execution rather than offline fixtures.

## Contract and example

[`contracts/catalog.schema.json`](contracts/catalog.schema.json) is the
structural authority, using JSON Schema Draft 2020-12.
[`contracts/validate.py`](contracts/validate.py) additionally checks identifier
uniqueness, references, complete/non-null entity keys, property mappings,
same-source relationship endpoints and publication/review ordering.
The validator uses `jsonschema`; future Pydantic API models must preserve this
contract rather than define a competing format.

[`contracts/fixtures/supply-chain.catalog.json`](contracts/fixtures/supply-chain.catalog.json)
describes `Supplier -> supplies -> Part <- requires <- Program` using the
existing `dbo.qm_gold_exposure_evidence` column and version names. It is a
reviewable draft, not a published catalog or proof of source access.

- Entity and relationship definitions are metadata, not copies of suppliers,
  parts or program records. Property IDs are local to their owning definition.
- Entity identities are qualified by logical source ID, entity type and the
  complete declared key. The source snapshot identifies the observation context;
  matching names or column names alone never establishes identity.
- Source `connection_ref` and `metadata_policy_ref` values are symbolic handles,
  not credentials, endpoints, permissions or implemented policy checks. A future
  consumer must resolve them from trusted configuration and enforce caller
  authorization before exposing metadata or reading rows. Unresolved policy
  references must fail closed.
- The initial source contract is synthetic, read-only Fabric SQL using delegated
  user identity and an exact snapshot. It carries dataset/calculation versions.
  Bindings are identifiers and mappings, never model-provided SQL.
- Source rows repeat entities across program/BOM evidence. Bindings declare that
  identical projections collapse and conflicting facts fail; the validator
  checks definitions only, not rows or physical column existence.
- Cardinality describes the recorded relationship, not supplier alternates or
  future performance. Cross-source mappings, data execution and domain
  calculations are outside this first contract.
- `schema_version` versions the format; `catalog_version` versions the semantic
  content independently. Published/retired metadata requires review/publication
  timestamps, but this validator does not authenticate reviewers, authorize
  publication, enforce stored-version immutability or implement workflow
  transitions. The separate local prototype exercises those workflow rules,
  but authenticated publication remains a future service.

See the [interim architecture](../docs/architecture/interim-agent-ontology.md)
for the broader catalog, delegated-access and agent design. Later slices can
add calculation references and richer provenance after the first dependency
question proves the contract; these definitions do not claim readiness or
program delivery-slip calculations.
