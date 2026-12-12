# Ontology catalog contracts

This isolated component starts with a JSON contract and a synthetic draft
catalog, plus a deterministic offline dependency proof. It does not change the
hosted Quartermaster API, create a Fabric database, call a model or implement an
ontology editor. The default commands remain fixture-only. An optional SQL
adapter is implemented and tested with mocks, but has no live entry point.
A local SQLite-backed publication prototype exercises the lifecycle using mock
actors; it is not an authenticated publication service or the planned Fabric
SQL catalog.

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
immutable `WorkflowActor` policy record. The API is intentionally local Python,
not an HTTP service or an operator command for publishing live catalogs.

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
