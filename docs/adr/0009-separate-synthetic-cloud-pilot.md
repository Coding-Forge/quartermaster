# ADR 0009: Separate synthetic ontology cloud pilot

**Date:** 2026-12-15

**Status:** Proposed; Architect-authored, pending originating Planner review.

## Context

The current cloud-pilot checkpoint in `docs/plan.md` requests a working,
synthetic catalog-management application, not another authority experiment.
There is no existing deployable ontology management application:
`ontology/api/app.py` and `local_api.py` are loopback/mock-identity SQLite
prototypes; I2 is disabled synthetic SQL collaboration; I3's `/ontology/v1`
is an injected mock HTTP boundary. The legacy hosted application has different
contracts and packaging. None can be deployed merely by disabling guards.

The user explicitly authorizes separate pilot architecture, not activation or
amendment of governed contracts. Architecture approval authorizes no live
resource operation, credentials, migration, consent, grants or data writes.

## Options

1. Deploy the local API, swap `X-Demo-Actor` for a bearer header, or mount I3
   with fake collaborators: small diff, but misrepresents authentication,
   persistence and the existing isolation contracts.
2. Extend the existing hosted vanilla-JavaScript application/image: reuses
   packaging, but couples unrelated runtime, dependencies and release scope.
3. New isolated pilot application, reusing only explicit pure presentation,
   schema/validation and Government identity primitives: extra entry/build
   paths, but independently deployable and honestly labelled.

## Decision

Select option 3. The finite HTTP contract is
[API contract §18](../api-contract.md#18-proposed--separate-synthetic-cloud-pilot).
Use `/ontology-pilot/v1`, marker `ontology-cloud-pilot-v1`, mode
`synthetic-cloud-pilot`, and SQL schema `ontology_pilot_synthetic`.
These names never alias `/ontology/v1`, `ontology_i2`, authority storage or
local routes. No migration/import/promotion path to governed authority exists.

| Component | New ownership boundary |
|---|---|
| Factory and envelopes/routes | Backend: `ontology/api/cloud_pilot/` |
| Explicit launcher | Backend: `ontology/cloud_pilot.py` |
| Settings, auth/OBO, real ODBC store, operator tooling/context | Backend: `ontology/pilot/` |
| Reviewed SQL migrations/manifests | Backend: `ontology/migrations/cloud_pilot/` |
| Pilot React entry, MSAL/transport, pure UI extraction | Frontend: `ontology/web/`; separate `web/dist-pilot/` |
| Dedicated hosting/config graph | Infrastructure author: `infra/bicep/ontology-pilot/` |

Flow: React memory-only MSAL token → same-origin pilot API → Government JWT
verification → immutable server admission → certificate OBO → caller-bound
Database connection → scoped transactional SQL routine → bounded DTO → React.
Public health/config/static paths do not access SQL. No model, SDK planning,
fixture execution, business-row loader or operational evidence tool is wired.
Catalog source mappings remain definitions, never executable connection settings.

Keep local entry/build/serve/test defaults and behavior unchanged. The pilot
entry imports a pilot transport explicitly; requests, query parameters, browser
storage and error recovery cannot select modes or downgrade to mock transport.
Frontend owns any extraction of reusable form/diagram presentation behind
injected typed operations; Backend does not edit UI sources. No pilot bundle
imports the local actor selector, local execution clients or offline I5 harness.
UI Designer authors interactions in the existing UI-spec location; Architect
and Frontend review them before the parallel implementation wave.

## Consequences

- Implement the authenticated draft-save/reload/stale-409 vertical slice first,
  then the complete validate/review/publish/assign/retire/unassign/history
  lifecycle. A read-only replacement is not completion.
- Default-off startup, real adapter code and actual migration sources are
  required; tests may inject boundaries but production cannot mount fakes.
- Existing local mock behavior, I2/I3, authority libraries, historical
  documentation and legacy hosted behavior remain unchanged.
- “Independent review” means two admitted human participants, not independent
  administrative authority. Transactional exclusion remains mandatory.
  Witness, anti-rollback and administrative fencing/exclusion are deferred;
  SQL history is not proof against an administrator or database restore.
- This ADR does not self-approve its contract. The originating Planner reviews
  ADRs/API; Backend and Frontend check implementability. Independent testers
  own tests/build/lint and CodeReviewer reviews every changed source/test.

**HANDOFF:** Originating Planner `authorPlannere78dbe87-dcb9-4e30-992d-e47d843ce1ae`
for independent ADR/API review, then UI Designer → Architect + Frontend review.
