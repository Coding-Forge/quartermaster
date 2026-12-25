# ADR 0006: Independent Government SQL journal and non-rollback witness

**Date:** 2026-12-15 UTC
**Status:** ACCEPTED DESIGN via the user's merge of PR #76, following independent
Planner approval with no blockers. The user authorized proceeding with AF2
implementation, not qualification, provisioning or live use.
Security/identity/platform/records/operations qualification remains pending.

**2026-12-15 Linux VM/DNS amendment: APPROVED — DESIGN DOCUMENTATION ONLY.**
Independent Planner `0c38b6a2` returned APPROVED with no findings, as relayed
in the review handoff; not author self-approval.
The original acceptance above covers the original design only. The dated
amendment below proposes replacing only the witness's App Service hosting and
hostname eligibility; it does not extend prior implementation or live-use
authorization.

## Context

The verified `ontology_i2` shell is empty. Draft-first bootstrap/import
development does not authorize writes without the independently durable
authority/genesis gate in the approved proposal. The user explicitly chose to
preserve that gate and design a new separate Government SQL journal plus
independent witness first.

ADRs 0003-0005 and architecture section 10.4 require reconstructable intents,
independent prepare before target commit, verified durable outcome before
success, complete current policy/frontier and store-wide fencing on uncertainty.
`AuthorityFence` is an injected contract, not an implemented durable provider.
Private permits, mock actors, DDL approval and successful operator connections
do not establish authenticated administrative authority.

A journal in another schema or a signed checkpoint inside the same restored
database cannot establish a missing tail. A separately stored mutable head can
also be rewound. A signature proves who signed bytes, not that those bytes are
the current complete authority state.

## Options

1. **SQL-only journal/head or private signed files.** Smallest infrastructure,
   but cannot independently detect rollback/missing newer intents and policy.
   Rejected; TTLs/nonces do not repair that defect.
2. **Separate Government SQL plus an unspecified future witness.** Preserves
   the abstraction but postpones the central durability/currentness decision.
   Rejected for this concrete design checkpoint.
3. **Separate Fabric Government SQL journal; Government App Service
   witness/coordinator; independently administered locked immutable Blob event
   checkpoints, separate CAS Blob head, and Government Key Vault signing.**
   Concrete provider with explicit independent custody/currentness assumptions,
   bounded reconciliation cost and conservative crash fencing.
4. **External consensus/monotonic authority service or organizational provider.**
   Potential alternative if selected Blob semantics cannot be qualified, but no
   such provider is established. Designing one now exceeds the bounded task.

## Decision

Use **option 3** for the separate default-off implementation, as specified in
[`docs/api-contract.md` section 17](../api-contract.md#17-proposed--independent-government-authority-foundation).
This records the original accepted selection; the dated amendment below is
the proposed witness-only change to that selection.

The authoritative currentness proof is the complete, non-rollback immutable
event namespace plus independently pinned root/genesis and current policy,
compared against the full SQL history and CAS head under a serialization
barrier. It is not the head, timestamp, nonce or a valid old signature alone.
All slots are deterministic and contiguous; extra/missing/divergent SQL or
Blob records, orphan outcomes/prepares, stale heads and unresolved operations
fence. No longest-chain selection, automatic tail adoption or expiring fences.

This design **depends** on qualified current primary-endpoint full inventory
and immutable-at-creation protection against removal/namespace rollback for the
entire approved interval. Pin the exact storage identity outside SQL restores.
If these guarantees fail qualification, do not deploy using a weaker proof:
return for a different independently monotonic provider design.

Use authenticated human certificate-backed OBO for every journal SQL read/write;
no SQL workload identity or managed-identity fallback. The dedicated witness
uses a separate explicit certificate-backed client only for narrowly scoped
Blob/Key Vault data-plane operations. It cannot grant human authority or
substitute for missing delegation. Approval keys are separate from runtime
checkpoint signing keys. No default credentials or implicit key rotation.

Separate Journal Operator, Security Authority Approver, Records/Recovery
Approver, SQL Administrator, witness deployment/head, immutable-record and key
custody roles as specified in section 17.3. Genesis requires independent approvals
over full pinned root/policy/window bytes, authenticated operator initiation,
complete absence checks and independently retained genesis. Named personal
identities and actual target IDs remain future protected configuration.

The foundation's real implementation scope is provider genesis, bounded
administrative policy changes, complete-currentness checks and admitted receipt
inspection, including SQL/Storage/Key Vault adapters and failure handling.
It is not another mock-only library. The provider has no ontology write/read
authority: bootstrap/import and all release/assignment/binding/evidence/
activation operations remain disabled until their separate reviewed contracts.
No generic event/SQL/repair/grant API is selected.

Commit journal events locally, then persist/verify their full immutable
checkpoints and advance the conditional head; return success only after all
agree. Full prepare intents precede effects; terminal policy projection,
journal event and receipt commit atomically in SQL. External uncertainty is
not SQL rollback. Recovery requires independently approved reconciliation;
no distributed transaction or automatic reopening is claimed.

Parent-requested contract clarifications are part of this proposal:

* Authenticate/preliminarily admit only for bounded read-only verification.
  Prove the full current policy/frontier **before** head reservation; reserve
  only against that same verified ETag. Recheck under the barrier and before
  disclosure. A revoked/unadmitted caller cannot reserve a fence using a stale
  policy. A committed self-revocation suppresses the initiator's result rather
  than consulting the former policy or undoing the revocation.
* `provider-receipt-inspect` is an explicit action, requiring current
  journal-operator admission in exact scope plus the same initiating tenant/oid.
  Approver roles and historical grants confer no inspection override.
* A confirmed abort is a witnessed terminal outcome, distinct from committed
  and unknown. Atomically append its abort event/receipt and advance the SQL
  event frontier while preserving the previous effective policy; retain the
  prepare and consumed mutation allowance. Only matching immutable checkpoint,
  head agreement and final current admission permit an aborted result. Missing
  evidence remains unknown/fenced; no timeout-driven abort or replay.
* The 32-operation cap counts distinct mutating administrative UUIDs, including
  genesis, aborted/uncertain mutations and approved recovery, not read-only
  checks/inspection. Failed reserved mutations are never silently refunded.
  The approved root operating window is checked before reads/effects and
  proof/result return using a bounded-error qualified clock; expiry is not a
  frontier proof or permission to clear pending work.
* Cleanup completes while the head remains busy. Timeout, cancellation or
  cleanup uncertainty prevents normal success and retains the fence. If the
  final release CAS/closure is uncertain, the head may already be idle:
  operational quarantine and fail-closed startup still deny authority. Require
  one active witness instance, no automatic authority-serving restart/failover,
  and independently approved recovery; idle storage alone never reopens it.

Preserve all existing pinned I2 artifacts/format IDs, synthetic collaborator
restrictions, native initializer/query registry, local prototypes and hosted
behavior. Provider formats are separate. The separate provider SQL artifact is authored but unexecuted; no existing
ontology migration or application mount is included.

## 2026-12-15 amendment — Government Linux VM and exact DNS identity

### Context

The user selected Linux as the default unless a demonstrable Windows
requirement exists. The unchanged witness boundary requires actual direct
ASGI TLS. Microsoft's public
[App Service custom-container documentation, “Detect HTTPS session”](https://learn.microsoft.com/en-us/azure/app-service/configure-custom-container#detect-https-session)
describes front-end TLS termination with TLS requests not reaching the app.
That documented path does not satisfy this boundary; Linux App Service or a
custom domain alone does not repair it. This is a topology rationale, not an
exhaustive platform impossibility claim or Government feature qualification.

### Options

1. Retain the App Service topology/hostname restriction: the documented
   front-end-termination path is incompatible with direct ASGI TLS.
2. Select a dedicated, separately administered Azure Government Linux VM and
   one independently approved exact bare DNS identity: selected design
   direction, with all independent trust and qualification obligations retained.
3. Use Windows or weaken transport/proxy trust: no Windows need is established;
   it requires a documented requirement and new decision. Weakening transport
   is rejected.

### Decision

Propose option 2, replacing only option 3's witness hosting and App Service
hostname restriction. Journal, immutable ledger, separate CAS head, Key Vault,
root/currentness proof and custody exclusions remain unchanged.

Pin **one independently approved exact bare DNS hostname** in the protected
root. Require demonstrated DNS control, an independently approved matching TLS
certificate identity and separately controlled TLS-key custody. No actual
hostname, DNS/issuance/control mechanism, resource, region, SKU or principal is
selected. A suffix proves neither control nor Government placement. Compute
and every supporting resource/service must be Government; actual placement and
feature support remain unverified. No commercial fallback, wildcard admission,
aliases, discovery, request-selected host, port suffix or host rewrite.

Actual TLS ≥1.2 must terminate at ASGI with actual HTTPS scheme and exact bare
Host equality. No forwarded/proxy/platform-identity trust, scheme rewrite,
header stripping or TLS-terminating proxy substitute. Preserve separate
certificate/key custody, human bearer validation/certificate-backed human OBO,
all Government pins and the existing shared Storage OAuth audience.

### Consequences

The VM replaces App Service only in the amended design, not in deployed
topology. **2026-12-15 current-source alignment — pending independent Planner
review:** `ontology/authority_foundation/config.py:Root.check()` now accepts
the approved strict exact DNS grammar in API §17.2, retaining exact manifest
pin/root-hash checks. The former `[a-z0-9-]+\.azurewebsites\.us` restriction
and its implementation gap are historical, not current enforcement.
The supplied handoff reports BackendDev `7b8926e8`'s Root.check-only change,
11 focused tests PASS in 23.386s and CodeReviewer `3925fa6e` APPROVED code/tests;
these are reported results, not tests executed by this author.
Syntax eligibility is not independently approved identity, DNS control,
Government placement, TLS/Host-path qualification or deployment. No host/VM
is qualified or deployed by this offline change. No further root/config/schema/
binding/loader/launcher/code/test change is authorized by this ADR; target
qualification and all production/ontology writer/population gates remain.

A VM supplies none of the missing U-S/R/O/H/T/N mechanisms in
[ADR 0008 §6](0008-authority-witness-runtime.md#6-wr-i-trusted-integration--hosting-addendum--design-approved-operationally-blocked).
Independent authenticated custody/current keys, qualified SYSTEM UTC ≤1s and
bounded calls, consume-before-latch/post-claim/pre-listener checks, durable
cross-host/clone/restore/death single-use exclusion, independent idle/death/
uncertain-cleanup ingress quarantine, durable genesis retention outside both
SQL restore domains and protected persistent state remain mandatory.
One active launch, no authority-serving restart/failover, retry/refund/latch
reset or idle-head recovery remain unchanged. VM maintenance/reboot/backup
must not reopen authority. `platform-custody-v1` remains unavailable.

## Consequences

The following records the original accepted topology's consequences; the
design-approved amendment above substitutes a dedicated Government Linux VM for
App Service only, without reducing any qualification or custody obligation.

The topology is selected for review, rather than left as an unnamed provider.
It adds independently administered SQL, App Service, two Blob-account roles
and Key Vault/key custody. Whole-inventory verification, single-operation
serialization, no automatic retries and human OBO reduce availability and cap
scale intentionally: one epoch/target, 128 events and 32 mutating administrative
operations. Exhaustion stops new mutations, not otherwise admitted in-window
inspection, and never permits rotation/reset of history.

The trust model does not defeat collusion or compromise of witness deployment,
identity verification and immutable-storage administration. Separate custody
and non-rollback inventory require actual permission/restore evidence.
Appropriate Government endpoint documentation and generic WORM documentation
are not qualification of exact services, immutability/CAS APIs or durability.

Before live genesis, qualify platform/identity/transaction/storage/key behavior,
approve finite retention/operating interval, residency and numerical recovery
targets, and independently exercise crash, fork, orphan, abort, revoked-caller,
self-revocation, window-boundary, cleanup/quarantine and restore cases.
AF2 implements the provider in `ontology/authority_foundation/` as a separately
reviewed checkpoint. Mocked tests never close those later live gates.

**HANDOFF:** Design accepted; AF2 source, SQL artifact, tests and documentation
independently Code Reviewer approved, not approved for live use.
Security/identity/platform, records and operations qualification remains pending.
Code, SQL artifacts and mocks do not authorize private-input access, provisioning,
credential/cloud/SQL/native operation or ontology bootstrap/load/activation.

**AMENDMENT HANDOFF:** Independent Planner `0c38b6a2` APPROVED the Linux VM/DNS
amendment with no findings, DESIGN DOCUMENTATION ONLY; not self-approved.
No implementation, qualification, provisioning,
deployment, launch or genesis approval follows.
