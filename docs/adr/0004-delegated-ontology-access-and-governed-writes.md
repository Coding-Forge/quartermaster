# ADR 0004: Current-admission history and delegated governed SQL access

**Date:** 2026-12-13
**Status:** Proposed; inherited mandatory read-OBO requirement remains binding.

## Context

ADR 0001 and hosted identity contracts require per-user certificate-backed OBO
for every hosted Fabric read. An operator's supplied interactive connection
does not establish application identity, consent, grants or write authority.
Existing helpers validate Warehouse hostnames, not the target database profile.

## Options

1. Service identity for metadata/history or fallback: simplifies operations but
   violates the mandatory delegated-read boundary and can expand user access.
2. Honor historical grants on historical reads: aids replay but bypasses current
   revocation and exposes formerly admitted records.
3. Current admission on every read, user certificate OBO and narrowly governed
   delegated writes: consistent authority at the cost of explicit policy,
   database-surface and Government integration qualification.

## Decision

Propose option 3, as detailed in
[the security design](../architecture/fabric-sql-ontology-design.md#6-government-identity-authorization-and-privacy).
Current metadata, source, program/data and explicit history scope gate historical
inspection. Historical permission never authorizes current access or execution.
Retired releases require inspection-only history admission, never pin fallback.

All hosted Fabric metadata/history/evidence reads use authenticated per-user
certificate OBO, no managed-identity/service-principal SQL fallback. Propose the
same user OBO for future writes restricted to governed transactional routines;
nonspoofable delegated actor mapping and role/scope enforcement must be proven.
No application-only writer is selected. Local mock identities confer no rights.

Use a separate operator-allowlisted database profile with explicit Government
authority/audience and TLS encryption/certificate validation. Safe generic
suffix is `*.high-database.fabric.microsoft.us`, not wildcard permission.
Never broaden Warehouse settings silently or commit exact environment details.
Managed identity may retrieve the protected certificate, not read SQL as a user.

## Consequences

Absent/denied configuration, delegation, current policy or required audit fails
closed. Routine encapsulation, row surfaces and least privileges need independent
security/SQL qualification; no broad base-table grants to compensate. Reviewer
and publisher may be the same non-editor as in the local minimum; stronger
separation is a human governance decision. Operator availability confirmation
stands; unresolved feature/permission evidence blocks use, not this design.

**HANDOFF:** Planner and Backend Dev for independent review; identity/security/
privacy/governance owners for authenticated policy and grants. No self-review,
credential operation or live permission verification.
