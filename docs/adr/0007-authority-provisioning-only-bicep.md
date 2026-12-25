# ADR 0007: Provisioning-only authority Bicep boundaries

**Date:** 2026-12-15
**Status:** APPROVED — independently reviewed for scoped artifact implementation;
not user acceptance, deployment authorization or live approval.

## Context

The new Bicep checkpoint atop `docs/plan.md` is **APPROVED for scoped
implementation**, not deployment. This ADR supplies its concrete architecture;
it does not approve itself. The user authorizes Bicep artifacts only, with no
live operations, grants, consent, locks, application changes or API changes.
The local resource guide's “external to Bicep” authority inventory describes
the current implementation, not a prohibition on these new artifacts.

[Contract §17](../api-contract.md#17-proposed--independent-government-authority-foundation)
and [ADR 0006](0006-independent-government-authority-foundation.md) remain
authoritative. The selected provider is implemented separately but unqualified.
`ontology/authority_foundation/config.py` requires different Blob account
origins and exact Government pins. `transports.py` requires container
version-level immutability capability and a policy, lists versions/snapshots/
deleted/uncommitted blobs, rejects extra versions, and checks each checkpoint's
locked retention through the operating end. Its creates set no retention:
protection must already be inherited at creation. Ordinary container WORM alone
is not an adequate mapping.

## Options

1. Reuse hosted `main.bicep`: rejected; brings image/identity/AcrPull and start
   controls inappropriate to this custody and authorization boundary.
2. One authority deployment with enable/grant/lock/start booleans: rejected;
   conflates incompatible administrators and makes approval look like a switch.
3. Independently invocable, hardened empty-resource modules, with unavailable
   operational phases documented explicitly: selected.

## Decision

### Resource and parameter interfaces

Use resource-group-scoped `infra/bicep/authority/{witness,ledger,head}.bicep`
entry points and matching `modules/{witness,ledger,head}.bicep`. Each invocation
targets its independently approved existing subscription/resource group;
no umbrella deployment requires one principal across custody boundaries.
No resource groups, subscriptions or role resources are created.

| Module | Required inputs | Provisioned resources |
| --- | --- | --- |
| Witness | Explicit app/plan names, Government region, approved dedicated Linux plan SKU name/tier | One new plan, capacity one; one disabled site; disabled FTP/SCM basic-publishing policies |
| Ledger | Explicit ledger account/container names, distinct peer head account name, Government region, approved redundancy | One new `StorageV2` account, default Blob service and empty ledger container |
| Head | Explicit head account/container names, distinct peer ledger account name, Government region, approved redundancy | One different new `StorageV2` account, default Blob service and empty mutable-head container |

Use `Microsoft.Web` API `2023-12-01` for the witness shell and publishing
policies; use `Microsoft.Storage` API `2023-05-01` for accounts, Blob services
and containers. These are authored ARM schema choices, **not verified
Government regional support**. Pin versions; unsupported properties block
deployment rather than allowing a weaker fallback.

Required locations have no implicit default; restrict to the repository's
Government region set, without asserting service availability. Storage SKU
choices are explicit `Standard_LRS` or `Standard_ZRS`, subject to regional
qualification; no geo-secondary/failover configuration. Plan SKU/tier must be
a consistent dedicated Linux pair, not a copied sizing recommendation.
Validate provider naming limits and syntactic rules. Both storage entry points
and modules require the peer name and reject equality; offline checks cover
both direct and wrapped use. Cross-invocation dossier reconciliation must
confirm reciprocal names, actual different IDs/origins and custody: a supplied
peer string cannot prove another deployment exists or who controls it.
Do not silently deploy when required validation fails; distinguish static
validator checks from compiler/ARM-enforced constraints.

### Fixed security settings, not enablement parameters

- **Witness:** `enabled=false`, HTTPS only, TLS/SCM TLS at least 1.2, FTP
  disabled, basic publishing disabled, affinity off, `alwaysOn=false`.
  Disable public network access and set both site/SCM restriction defaults
  to Deny, with no allow rules. No ingress override, runtime identity, image,
  package, startup command, slots, autoscale, credentials, connection strings
  or runtime app settings. No CORS origins. A blank package is not authority;
  `enabled=false` requests the deployment-supported disabled/offline condition,
  not a guarantee that App Service is actually stopped. For
  `Microsoft.Web/sites@2023-12-01`, `state` is read-only: do not emit
  `state: 'Stopped'` as a desired-state setting. This provisioning-only design
  provides no declarative stop guarantee. If actual stopped status is required,
  a separately approved operational stop procedure must stop the named site
  and verify its observed stopped status; that procedure is not implemented or
  authorized here. Do not add deployment scripts or live operations to close
  this gap. Capacity one, disabled/offline settings and even an observed stopped
  status do not enforce a persistent single-active latch or prevent platform
  restart. Network controls do not establish egress isolation or control-plane
  exclusion.
- **Both accounts:** HTTPS only, TLS 1.2 minimum, shared-key access disabled,
  anonymous Blob access disabled, OAuth default, public network access
  disabled; network default Deny, bypass None, no IP/VNet/resource-access
  exceptions. Containers have `publicAccess=None`; Blob CORS rules are empty.
  Disable HNS, NFS, SFTP and cross-tenant replication. Use Microsoft-managed
  encryption; no CMK/bootstrap-key dependency or additional vault.
  No private endpoints/DNS/VNet integration are implicitly created: all
  runtime connectivity remains unavailable pending separate network design.
- **Ledger capability:** Blob service `isVersioningEnabled=true`; container
  `immutableStorageWithVersioning.enabled=true` at initial creation. Select
  container-level capability, not an account-wide default retention policy.
  This creation-time capability is not a retention lock and is not freely
  reversible; disclose it in the later named-resource provisioning approval.
  Omit retention policies, holds, append exceptions and immutability-policy
  resources. Head versioning is explicitly off and has no immutability.
  No lifecycle deletion, restore automation, object replication or object writes.

The documented ARM mapping is supported by the
[container schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/2023-05-01/storageaccounts/blobservices/containers)
and [Blob service schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/2023-05-01/storageaccounts/blobservices).
Neither reference proves the provider's data-plane checks work in Government.
Empty ledger provisioning is deliberately unusable: a separately approved
Records/Security procedure must establish and verify default inherited locked
version protection **before any object**, with adequate retention. Its exact
supported management/data-plane operation remains unresolved, not implemented
as a guessed resource or a toggle. Qualification must show the exact transport
headers/list semantics, including no duplicate historical versions for a slot.

### Optional key reference and handoff

The witness entry point may accept an absent selection or a reference-only
object containing vault resource ID, exact HTTPS Government `/keys/name/version`
URI, retained public-verification reference and SHA-256 fingerprint. Require
all fields together when present; reject commercial/versionless/malformed URIs,
credentials, query/fragment and mismatched vault identity. Do not fetch a vault,
key, public key or secret: use strings, not property/list/getSecret expressions.
No vault/key is created or modified. Static validation cannot prove key bytes,
RSA exactly 3072/PS256 suitability, or effective exact-version sign/verify rights.
Existing-vault reuse remains conditional on §17.3 custody, effective inherited/
break-glass exclusions and independent verification-material retention.

Outputs contain only structural IDs, primary Government endpoint references,
optional public key references and fixed provisioning-only/not-qualified
blockers. Missing key selection remains explicitly blocked. No credentials,
ready/live flag, generated runtime/root/genesis configuration or launch command.
These outputs flow to a restricted dossier, not directly into provider startup.
No logs/diagnostic export destinations are provisioned implicitly; later evidence
retention/observability needs its own approved design. Offline diagnostics use
safe paths/fixed failure codes, never private input values or raw credentials.

### Acceptance and unavailable phases

Independent code/test authors must compile every new module/entry point offline
and check valid/invalid synthetic parameters and compiled graphs for the fixed
settings above, peer equality, key-pin validation, safe outputs and forbidden
resources/actions. Exclude role assignments/definitions, management locks,
retention/hold/key mutations, deployment scripts, extension/package deployment,
data-plane calls, discovery and credential reads. Hosted `main.bicep` and its
parameters remain unchanged, including its existing hosted-only AcrPull behavior.
No tests or compilation were run for this architecture review.

Separate future named-resource approvals, not booleans in these templates, own:
any required operational stop and stopped-status verification; network
reachability; retention protection; effective least-privilege grants
and custody review; key/credential ceremonies; Fabric journal and Entra setup;
package/launch, durable latch/quarantine and qualified clock; AF3 fault/restore
qualification; and clean final provider genesis. Both certificate clients and
both approval keys stay separate from checkpoint signing; approval private keys
never enter runtime. No managed-identity/default-chain fallback. Fabric journal
and Entra automation remain external prerequisites, not substitute SQL/Graph
resources. No new endpoints or API contract edits.

## Consequences

Later approved deployment can create real empty resources without granting
authority or data-plane access. It still creates billable resources and
creation-time ledger capability; artifact approval authorizes no deployment.
Bicep cannot prove nonrollback/current inventory, no-overwrite enforcement,
control-plane exclusion, independent custody, or persistent single-active
startup safety. No production readiness is implied. Failure to qualify the
selected account/Blob behavior requires design review, not relaxed checks.

Unresolved choices are approved scopes/regions/SKU/custodians; Government API
and inherited protection compatibility; enforceable ledger create-only and
exact-key rights; network/credential/observability design; durable launch/latch
and time controls; qualification-versus-final resource separation.

## Review history and delivery metadata

- Independent Planner **APPROVED** this ADR, including the disabled/offline
  versus actually-stopped clarification: independently reviewed for scoped
  artifact implementation, not user acceptance or live approval.
- Static Code Reviewer **APPROVED** the implementation and compiler fix.
- The independent tester reports **9 passing offline tests**, compiling
  **7 authority files plus hosted `main.bicep`**. These later independent
  results do not alter the factual history that the architecture author ran
  no tests or compilation.
- Final test adjustment, documentation reviews and delivery remain pending.
- PR #79 delivery baseline is recorded as verified delivery metadata:
  merged **2026-12-15T12:53:18Z**, main **`648b188`**. This is not cloud
  evidence. These review/test/delivery updates are supplied follow-up metadata,
  not checks rerun by this author or evidence of live readiness.

**HANDOFF:** Original Planner-role reviewer to check these metadata-only
updates in `docs/adr/0007-authority-provisioning-only-bicep.md`. The ADR is
independently reviewed for scoped artifact implementation; its architecture
contract remains unchanged. Final test adjustment, documentation reviews and
delivery remain pending; no user acceptance or live approval is implied.
Only this ADR was edited; no plan/API/code/test edits, commands, tests,
compilation, live calls, self-review, delegation or commits by this author.
