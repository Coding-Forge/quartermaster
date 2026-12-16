# ADR 0010: Pilot delegated identity, least privilege and atomic workflow

**Date:** 2026-12-15

**Status:** Proposed; target capabilities unqualified; pending Planner review.

## Context

Every Fabric catalog/history read and mutation must use certificate-backed
per-user Government OBO. API admission alone is insufficient if a delegated SQL
user can forge actor/grants in a routine or directly update heads/audit.
Existing Government helpers are useful but Warehouse settings/connectors reject
Database endpoints. I2 and local SQLite do not establish live SQL behavior.

## Options

1. Application-identity SQL writer or MI/CLI fallback: easier permissions,
   violates the required per-user boundary; rejected.
2. Broad delegated DML with API-only workflow/validation: simpler SQL,
   permits bypass and spoofed approval/history; rejected.
3. Individual delegated database principals, protected role/person bindings,
   execute-only caller-context routines and transactional exclusion: selected,
   subject to exact-target qualification, with additional SQL implementation.
4. API-signed SQL commands or a separate witness: adds credentials/protocols
   and is not required for this pilot; not selected.

## Decision

### Identity and current policy

Use the strict JWT/OBO order and settings in API §18.2. Import Government JWT,
certificate parsing and OBO helpers only where their behavior matches; do not
instantiate Warehouse-only `HostedProbeSettings` or call Warehouse-only
`exposure.connect_with_token` for a Database host. A new small ODBC connector
uses the explicitly admitted Database target, Driver 18 token authentication,
TLS hostname verification and zero connection recovery. No root dependency
or legacy helper widening is authorized.

Select **individual contained database-user mapping**, not display-name/OID
guessing or caller-set session context:

- Each admitted human has a separately approved individual external database
  user; no group-shared, guest, `dbo` or service-principal runtime identity.
- Fixed modules run **as caller**, with no `EXECUTE AS OWNER`. Inside the
  module, resolve `USER_ID()` and the corresponding
  `sys.database_principals.sid` against protected `PrincipalBinding`.
  Bind both local principal ID and SID, tenant/OID and immutable person handle.
  ID reuse or any ambiguous/missing mapping denies.
- Same-owner static ownership chaining is the proposed means for modules to
  touch private tables without giving callers table permissions. No dynamic
  SQL, impersonation, caller-created modules or runtime schema ownership.
- These are selected SQL mechanisms to implement and qualify, **not claims
  that Fabric Government supports them correctly**. Database/security owners
  must verify caller context, SID visibility/stability, ownership chaining,
  permission-denial behavior and OBO principal identity on the actual target.
  If unsupported, stop for a reviewed alternative; never grant broad DML.

Server-only admission maps `(tid, oid)` to catalog roles, use-case scope and
person handle. Protected SQL grant tables contain the same approved manifest.
Each routine checks the manifest digest, its derived principal and current
scopes itself. Digest disagreement denies; it does not import server policy.
The API first reads its subject binding using the same OBO connection and
compares it to its validated JWT/config before invoking an operation. Routines
derive the actor again and take **no actor, role, grant or connection argument**.
Direct routine invocation cannot impersonate an actor or skip lifecycle rules.

Runtime principals get CONNECT and EXECUTE on enumerated top-level pilot
routines only; no base-table SELECT/DML, schema/database alteration, role/grant
administration, impersonation, ownership or validator-helper execution.
Explicitly inspect inherited/group/Fabric workspace rights: an admitted person
with broader effective rights is not a qualified runtime principal. Revoke
unexpected public routine execution. Migration/seed permissions are separate,
explicitly approved, never assigned to the runtime application identity.
No current phase grants anything.

### Transactions and validation

Use actual SQL routines and a real ODBC adapter, not an in-memory SQL engine.
Each top-level routine owns one SERIALIZABLE transaction; ODBC invokes it
outside an enclosing application transaction and accepts output only after
the routine confirms COMMIT. Driver autocommit at this RPC boundary must not
be confused with independent auto-committed workflow statements.

For this small synthetic pilot, choose one protected singleton `StoreLock`
row. Every pilot read/mutation/policy-maintenance transaction first takes an
update/serializable lock on it, then checks policy, then accesses version and
assignment heads in binary key order. All cooperating transactions therefore
serialize, including absent destinations and assignment/retirement. This is
deliberately lower throughput than per-object locking; no app lock, lease,
external fencing or witness is implied. Routine errors roll back; a missing
audit/revision insert is never tolerated as partial success.

SQL routines enforce the fixed catalog grammar/reference checks as well as
workflow, scope, revision and immutability rules; an API-supplied
`validated=true` is not an authority. `catalog.schema.json` plus
`contracts/validate.py` remain the authored schema/reference authority. The
pilot migration must include a reviewed, fixed SQL implementation of that
schema version's checks (closed fields/types/bounds/enums/formats, unique IDs,
complete mappings, nullable keys and same-source endpoints), plus authoring
preservation rules. This is not a new general JSON Schema engine or a second
editable schema. Independently test parity, including direct routine denials.
`ISJSON` alone is insufficient. Unsupported JSON/string/format facilities are
an explicit target-qualification failure, not permission to trust a boolean.

The concrete tables, routine surface, state machine and release-byte format
are specified in API §18.4–18.5. Every successful domain mutation advances its
own revision and appends exactly one revision and audit row atomically.
The cumulative editor set excludes both matching OID and matching person
handle from review/publish; role changes cannot erase that set. Owners admit
at least two genuinely distinct human participants. Reviewer and publisher
may be the same non-editor.

### Uncertainty

Never automatically replay a mutation on token refresh, timeout, deadlock,
disconnect or lost response. Return `outcome-unknown` when COMMIT may have
occurred; rollback/close does not prove otherwise. A read may reconcile the
head/history and request ID, but there is no retry/outcome-recovery service.
Later explicit edits require a fresh read, reconciliation and human decision.

## Consequences

The global lock simplifies correctness at the cost of serial throughput;
bounded waits return safe errors without retry. Current resolution after a
retirement commit fails closed, but a response linearized earlier is not
retroactively recalled. Immutable releases and SQL audit protect normal
workflow, not against privileged rewrite/restore.

Owner qualification of the selected principal/routine/JSON/locking/ODBC
mechanisms is a genuine external decision before live execution. Offline
implementation proceeds against this selected design while unsupported target
facts remain visibly open. Mocks are necessary but never cloud transaction or
least-privilege proof; no witness prerequisites are introduced.

**HANDOFF:** Originating Planner reviews this ADR/API independently; Backend
implements; independent UnitTester covers denials/races/faults; SQL/identity
owners qualify the exact Government target only under later approval.
