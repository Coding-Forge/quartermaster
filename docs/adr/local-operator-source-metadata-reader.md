# ADR: Local operator source metadata reader

**Date:** 2026-12-21<br>
**Status:** SUPERSEDED AS A WHOLE-BRANCH PR BY MAINLINE RECONCILIATION; current
implementation and qualification gates remain under independent review
**Planner plan review:** APPROVED

## 2026-12-26 mainline reconciliation

PR 111 was closed because it became stale and conflict-heavy after it diverged
from `main`. It is not evidence that the reviewed intent was merged.

Current `main` already contains substantial related implementation and offline
contracts, including the fixed SalesLT source-catalog reader, import intent,
readiness, migration gating and I2 fixtures. The current implementation does
not itself clear a live source read or target import. This ADR remains the
operator/source metadata design authority, while concrete `main` modules must
be reconciled against it without relabeling completed offline work as live
qualification.

Replacement work is limited to:

- documenting the actual implementation state and remaining gaps;
- correcting test-only SQL fixtures so they cannot be used as live target
  collaborators; and
- adding only independently approved, bounded implementation/tests needed to
  close verified gaps.

The authority runtime, Bicep, pilot, managed UI and I2 programs remain separate
checkpoints. They are not pulled into this replacement by a stale branch merge.

## Context

The reviewed checkpoint in `docs/plan.md` proposes a separate, default-off
local operator reader for metadata from a user-designated mirrored Fabric SQL
source. It is offline implementation and test planning, not approval for a
live connection or source capture.

The source is bounded to exactly these `SalesLT` tables:

- `Address`
- `Customer`
- `CustomerAddress`
- `Product`
- `ProductCategory`
- `ProductDescription`
- `ProductModelProductDescription`
- `SalesOrderDetail`
- `SalesOrderHeader`

The reader must capture only system-catalog metadata: columns, complete
ordered primary and unique keys, complete ordered foreign keys, and the
referenced primary/unique-key identity. It must not read business tables or
return business rows, values, samples, row counts used as business evidence,
or credential-column facts. `PasswordHash` and `PasswordSalt` are excluded
case-insensitively before normalization, hashing, serialization, or ontology
projection.

Existing `ontology/source_catalog.py`, the additive capture work, and
`ontology/adapters/operator_sql_preflight.py` are precedents only. In
particular, the preflight's broad metadata summary, CLI cache behavior and
target profile do not qualify this provider or this source. Its successful
connectivity is neither complete catalog visibility nor read authority for the
nine objects.

The local Azure CLI identity is not hosted on-behalf-of (OBO) authentication,
not an authority provider and not write permission. Existing hosted reads
continue to require certificate-backed per-user OBO; no unavailable OBO path
may fall back to the local CLI. There is no API endpoint for this capability.
It therefore introduces no REST, CORS or hosted application contract.

## Options

### 1. Use the existing operator preflight and broaden it into a reader

This reuses existing profile and CLI/ODBC scaffolding, but couples a broad,
target-oriented probe to a different closed source contract. It also risks
normalizing preflight data into source observations and treating CLI process
pipes as proof of a memory-only token lifecycle. Rejected.

### 2. Add a broadly configurable generic SQL metadata reader

A generic schema/object/endpoint reader would maximize reuse, but would admit
runtime-discovered scope, dynamic SQL and accidental source-row access. It
would also weaken the boundary between observation, user input and
configuration. Rejected.

### 3. Add a dedicated, closed local source metadata reader

Use an independently injected, default-off operator entry point, fixed
object/column/key queries and a separately supplied exact profile allowlist.
Reuse compatible capture types, but add or select an additive capture format
where provenance and unique-key facts cannot be truthfully represented by
the current shape. Selected because it provides the narrowest capability and
keeps all qualification gates explicit.

### 4. Omit the live-capable component and require manually supplied metadata

This is safer in the short term and remains the fallback, but does not satisfy
the separately planned reader. Manual supply may be used only as supplied
evidence and must remain distinct from source-observed facts. It cannot be
relabeled as a successful source capture. Rejected as the primary design,
retained as a fail-closed fallback.

## Decision

### 1. Boundary and data flow

The component is a local-only, operator-invoked reader under the `ontology/`
project. It has no import-time I/O and no effect unless an explicit
operator-only opt-in and a complete protected profile are supplied.

The admitted flow is:

1. Validate the invocation's explicit opt-in, closed profile selector and
   immutable exact endpoint/database allowlist before identity, driver or
   network work.
2. Assert the configured Azure Government cloud/account context and acquire
   a token only through the independently qualified CLI execution path.
3. Pass the token directly in memory to the ODBC access-token transport with
   encrypted, hostname-verified transport and no fallback authentication.
4. Execute only the fixed, parameterized system-catalog query registry for
   the nine admitted objects. No caller supplies SQL, identifiers, schema,
   object, endpoint or database values at runtime.
5. Reconcile columns and ordered primary, unique and foreign-key membership
   across query result sets. Resolve every foreign key's referenced
   primary/unique key identity. Reject any external, missing or ambiguous
   endpoint; never discover another object to repair it.
6. Filter credential columns and all facts that depend on them. Normalize
   only complete metadata facts, annotate their origin as source-observed,
   and retain the separately supplied profile/scope facts as supplied
   provenance.
7. Build canonical, bounded capture bytes; create and verify immutable
   digests and a sanitized local receipt; then atomically persist one new
   owner-only file under ignored `ontology/.local/`.

This flow is metadata-only. There is no target writer, import, publication,
binding, schema change, DDL/DML, authority operation, Demo-table operation or
business-row query. No local or hosted UI or API is wired to it.

### 2. Profile, identity and transport

Protected configuration is operator-owned and must not be request, catalog,
model or environment selected. The selected profile must match an exact
pair from a separately supplied immutable endpoint/database allowlist by
string equality; a suffix or Government-looking name is not admission.
Runtime input is limited to selecting an already admitted profile or may be
absent entirely from the implementation contract.

Before token acquisition, the reader must assert:

- Azure CLI cloud/account context is Azure Government;
- the separately supplied expected account context matches exactly;
- the selected endpoint/database pair is admitted;
- the SQL resource audience and ODBC transport settings are the reviewed
  Government settings;
- encryption is enabled, server-certificate trust bypass is disabled and
  hostname validation is enabled; and
- the required process and ODBC dependency path is available without any
  implicit credential chain.

Profile, cloud, token, permission, driver, timeout and result errors use
distinct fixed safe codes. Raw subprocess output, driver diagnostics and
exceptions never cross the local result boundary. Endpoint, database, tenant,
account, username, connection string and token values are prohibited from
logs, exceptions, command output and artifacts.

Azure CLI output is not proven memory-only merely because the reader captures
stdout in memory. The full configured CLI token lifecycle, including cache,
file, extension and platform behavior, must be independently qualified. If
that lifecycle cannot be proved token-cache-free for the exact execution
environment, the reader must return a fixed unavailable code before acquiring
a token. It must not weaken the memory-only requirement, choose another
credential chain or fall back to hosted OBO.

Token material must not appear in argv, files, caches controlled by this
reader, capture data, receipts, logs or diagnostics. It is passed through an
injected boundary and removed from the reader's references after connection
creation. Connection and statement timeouts, cancellation and cleanup must be
bounded and independently tested with fakes.

### 3. Closed SQL and completeness

The query registry is fixed and code-reviewed. Each statement uses fixed
system-catalog identifiers and bound values. The statements may query
catalog views/functions necessary to:

- assert the exact nine-object inventory;
- obtain column ordinals and bounded type/nullability facets;
- obtain all primary-key and unique-key constraints with ordered members;
- obtain all foreign keys with ordered source members, referenced object
  identity and ordered referenced members; and
- identify the referenced primary or unique constraint exactly.

No runtime SQL, schema selection, arbitrary object selection, wildcard
metadata discovery or query against a business table is permitted.

A complete capture requires positive reconciliation:

- exactly nine unique table identities and no duplicate/missing object;
- every visible column inventory is contiguous and within explicit finite
  row, column, byte and time limits;
- every key constraint has a complete, unique and contiguous member order;
- every foreign key has a complete source and target member order of equal
  arity;
- every foreign-key endpoint is within the admitted nine-object set and
  maps exactly to the referenced primary or unique key, including constraint
  identity and ordered columns;
- every per-query row-count, per-object total, whole-capture byte count and
  elapsed-time limit is enforced before success;
- query descriptions, column types and result shapes are exact; and
- completeness and source catalog consistency are reconciled across the
  inventory, column and constraint queries.

Permission-filtered absence is not completeness. A query yielding no key may
mean a checked empty declaration set only when the qualified visibility path
establishes that zero is observable. Missing `VIEW DEFINITION` equivalent
visibility, unsupported catalog semantics, hidden/filtered metadata,
concurrent-inventory inconsistency, malformed values, missing columns,
unresolvable references, overflow or truncation are failures. The reader must
not return partial objects, truncated lists or `complete` with unknown facts.
Explicit finite query time and snapshot/consistency handling must be
implemented; if a consistent multi-query observation cannot be established,
the capture fails closed.

### 4. Sensitive facts, provenance and capture format

`PasswordHash` and `PasswordSalt` are removed before any normalized fact is
retained. The remaining key/member facts must be validated after filtering.
A key or foreign key whose complete identity depends on an excluded credential
member causes the affected capture to fail; it is not silently shortened,
converted to a different key or emitted as a valid key.

The capture format must separate, at field or envelope level:

- `source-observed`: system-catalog facts returned by this reader;
- `operator-supplied`: profile/scope selection and exact expected identities;
- fixed code/version information; and
- explicit non-observation states or rejected gaps.

Operator-supplied facts may corroborate or constrain observations but must
never be promoted to source-observed facts. Legacy capture bytes remain
unchanged. If the existing `source-capture-1.0.0` shape cannot represent
ordered unique keys, constraint state, referenced-key identity or this
provenance distinction, use a separately versioned additive format rather than
silently changing old bytes or labels.

Canonical capture bytes are immutable. The reader verifies the canonical
round trip, canonical payload hash and artifact hash before persistence.
The sanitized capture receipt binds at minimum the capture format/version,
source-reference token, capture ID, UTC time, payload hash, artifact hash,
query-registry version and fixed success/result counts. It contains no endpoint,
database, tenant, account, token, connection string or raw source data.
The receipt is immutable, does not certify authority, and is not an import
receipt.

### 5. Local artifact custody

The capture destination must be an explicit new path beneath ignored
`ontology/.local/`. The reader must:

- verify the resolved path remains beneath the pinned repository-local
  ignored directory;
- reject symlinks in every path component and reject path traversal;
- verify the destination and temporary file are regular, operator-owned files;
- create with owner-only read/write permissions and never relax permissions;
- use exclusive creation for a unique new file and refuse overwrite;
- write, flush and verify bytes in a temporary file in the same directory;
- atomically rename only to a verified new destination;
- remove any temporary or partial file on every failure; and
- verify Git's ignored status before accepting that destination and again
  after successful creation.

Ignored storage is not access control. The operator's directory ownership,
host access controls and record custody remain prerequisites. A capture is
not copied to logs, UI state, tracked files or any hosted service. No token or
protected profile is serialized in the capture or receipt.

### 6. Verification and gating

Offline tests must use injected fake CLI runners, identity responses, ODBC
connectors/cursors, bounded clock/process behavior and temporary synthetic
storage. They must block network and live subprocess access. Required
coverage includes:

- default-off and local-isolation behavior;
- exact profile allowlist match and every mismatch;
- Government cloud/account and audience mismatch;
- in-memory token handling and proof that no token reaches argv, files,
  capture, receipt or logs;
- no implicit credential chain and no hosted-OBO fallback;
- exact query strings and bound parameters;
- the exact nine-object set with duplicate/missing/external endpoint failure;
- ordered composite PK, unique and FK handling and referenced-key identity;
- credential-column and dependent-key filtering;
- visible zero-key/zero-FK versus unknown/unavailable distinction;
- missing visibility, malformed result, concurrent inconsistency, row/column/
  byte overflow, timeout and cleanup failure;
- supplied provenance versus source-observed provenance;
- canonical bytes, digest and receipt verification; and
- ignored-path, symlink, traversal, permissions, overwrite and no-partial-
  artifact failure.

No production source is required for these tests, and passing them is not live
qualification. After implementation, independent code, test, security and
Planner feasibility reviews must pass. Only then may the user separately
approve one bounded read-only capture for one exact privately supplied
endpoint/database profile, operator, permission set, query version and time
window. A failure does not authorize retry or additional capture.

## Consequences

The design can produce a reviewed, sanitized snapshot of the specified
source's object metadata without changing the local workspace, hosted
application or source. It deliberately favors completeness failure over a
useful but partial inventory.

The exact source may still fail qualification because catalog constraints are
not exposed, permissions do not provide complete visibility, foreign keys
leave the nine-object scope, or the available Azure CLI cannot be qualified
as memory-only. In each case the permitted outcome is a safe failure, not a
weaker capture or alternate credential path.

Source capture does **not** qualify target binding, target authority, source
or target permissions for later use, a transaction/recovery design, an
importer, or a governed write. It does not enable import, publication,
assignment, ontology authority, hosted access or certificate-backed OBO
replacement. A local capture is evidence only and requires a separate
verified contract before any later mapping or target use.

No API endpoint, REST contract, CORS policy or hosted authentication change is
introduced. The restricted API contract and architecture document are not
changed by this decision.

**HANDOFF:** Planner must independently review this ADR for plan scope and
implementation feasibility. No implementation, live capture, import, target
binding or authority action is approved by this review.
