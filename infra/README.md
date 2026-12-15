# Infrastructure inventory and provisioning handoff

Quartermaster is a **synthetic-only Azure Government / Fabric GCC High
reference solution** being developed as a reusable solution accelerator, not a
production-certified or one-click deployment. This guide identifies implemented
Bicep provisioning artifacts and resources still to select or request; it
does not authorize provisioning, access changes or deployment. Keep actual
tenant/resource/principal values and custody records in approved restricted
configuration, not public documentation. Never include credentials, CUI or real
supplier/program information.

There are two separate inventories:

- The **existing hosted solution baseline** supports the supply-chain UI/API.
  Its [Bicep template](bicep/main.bicep) creates only the hosting subset.
- The **authority provider** is a separate, default-off foundation for future
  ontology administration. Its implementation is independently reviewed, but
  platform/custody qualification and final provider genesis remain pending.
  Separate [authority Bicep artifacts](#authority-bicep-provisioning-only) now
  describe empty witness, ledger and head resources. They are not part of the
  hosted deployment and do not package the provider or initialize an ontology.

Authoritative boundaries are
[API contract §17](../docs/api-contract.md#17-proposed--independent-government-authority-foundation),
[ADR 0006](../docs/adr/0006-independent-government-authority-foundation.md)
and the [AF3 qualification plan](../docs/plan.md#current-checkpoint-offline-af3-qualification-plan--not-qualified).
[ADR 0007](../docs/adr/0007-authority-provisioning-only-bicep.md) and the
[current checkpoint](../docs/plan.md) describe the provisioning-only design.
Use the [customer deployment runbook](../docs/customer-deployment.md) for hosted
deployment approvals, acceptance and rollback, and the
[runtime configuration contract](../foundry/service/README.md#server-configuration)
for supported hosted settings. This page is not a replacement execution procedure.

## Immediate authority-provider list: provision, select or hold

**Select/request first; provision only under separate named-resource approval.**
The quantities below describe one final provider, not a fully duplicated
qualification environment. Government region availability and enforceable
permissions must be qualified on the exact selected resources.

| Resource or prerequisite | Quantity / selection | Provisioning boundary and hold |
|---|---|---|
| Fabric Government SQL journal database | **1 additional database**, separate from the prospective ontology database and its backup/restore domain; preferably a separately administered workspace | External to Bicep. Select journal administration and restore custody. The existing `ontology_catalog` is **not** this journal; another schema in the ontology database is insufficient. Capacity/workspace reuse or additions require review, not an assumed new capacity/workspace count. Hold journal DDL, DeploymentPin installation, grants and writes for separately approved procedures. |
| Dedicated Government App Service witness/coordinator | **1 dedicated application and dedicated Linux plan**, separately administered; no reuse or mount in the hosted Quartermaster app, initializer or local prototype | Authored in `bicep/authority/witness.bicep`: disabled/offline empty shell, not guaranteed stopped. Region and consistent SKU/tier are explicit inputs, not qualified sizing recommendations. Runtime package, operational stop verification and authority-serving launch remain separately blocked. |
| Immutable checkpoint ledger | **1 dedicated Government Blob account and empty ledger container**, independently administered from both SQL databases and the head account | Authored in `bicep/authority/ledger.bicep`: versioning and creation-time version-level immutability capability only, **no locked protection**. Requires separately established inherited locked protection before any object and qualified complete-currentness/non-rollback inventory. Hold retention locks/holds, fixture objects and final epoch writes. |
| Mutable serialization head | **1 different Government Blob account and empty head container**, later to contain the pinned CAS head object | Authored in `bicep/authority/head.bicep`: no head object, versioning or immutability. Primary-endpoint conditional-write semantics and head custody remain unqualified. This recoverable head is not the independent proof of currentness. Hold object creation and mutation. |
| Checkpoint signing key | **1 exact-version RSA 3072-bit PS256 key** in an approved Government Key Vault | Witness accepts optional **existing-vault/key references only**; no vault/key reads or changes. Select custody and retain public verification bytes/fingerprint. Witness access must be exact-version sign/verify only, not key management. No additional vault count is prescribed; reuse must satisfy custody and effective-rights exclusions. Hold key creation/import, grants and signing. |
| Human journal OBO identity | **1 Entra confidential client plus its own matching certificate/private-key pair**, RSA **at least 3072 bits** | External to Bicep. Public certificate registration must match the protected runtime credential. Every journal SQL read/write, reconciliation and receipt inspection uses the authenticated human's delegated identity. Hold registration changes, certificate provisioning, delegated consent and SQL grants. |
| Witness Storage/Key Vault identity | **1 distinct Entra confidential client plus a different matching certificate/private-key pair**, RSA **at least 3072 bits** | External to Bicep. Explicit certificate credential for ledger read/list/create, head read/CAS and the pinned key's sign/verify only. No SQL, retention/key administration or approval authority. Hold registration changes, credential installation and grants. |
| Independent approval identities | **2 distinct approval-key identities**, one for Security Authority and one for Records/Recovery, with separately pinned versions/public verification material under §17 | External custody, separate from both runtime credentials and the checkpoint key. Approval private keys **never enter runtime**. Hold key ceremonies and approval signing for separately approved procedures. |
| Root, genesis and audit custody | Independently retained root/genesis, build/formats, approval/public-key material and durable audit/recovery evidence | Operational prerequisite, not supplied by Bicep. Retain the root/genesis outside both SQL restore domains. Select approved retention/residency and evidence custodians; storage/service implementation and any additional resource counts remain decisions. |
| Startup and time controls | Durable exclusive startup latch, single-active-instance controls, quarantine/ingress-stop capability and qualified UTC clock | Operational prerequisite. Stable latch storage and launch custody must survive process death/restart; no automatic authority-serving restart/failover or latch deletion to reopen. Clock maximum error must be ≤1 second under §17.4. Packaging these controls and proving them on App Service remain gates. |

The provider therefore has **five distinct cryptographic identities**: the
OBO credential, witness credential, checkpoint key and two approval keys.
They must not be collapsed into one certificate/key or silently borrowed from
the hosted application. Use the exact signature/key requirements in
[§17.7](../docs/api-contract.md#177-closed-proposed-administrative-rest-surface);
credential custody must also avoid circular bootstrap retrieval.

At least **three distinct humans** initiate and approve a ceremony: the Journal
Operator, Security Authority Approver and Records/Recovery Approver. This is
**not a three-person total staffing model**. Total custody staffing follows
the incompatible-role exclusions in
[§17.3](../docs/api-contract.md#173-role-custody-identity-and-credentials),
including SQL administration, witness deployment/head custody, immutable-record
custody and signing custody. Review effective direct, group, inherited and
break-glass rights before provisioning; role labels alone are insufficient.

### Qualification resources are not final history

Keep destructive qualification fixtures, fixture genesis and exercised policy
histories explicitly separate from the **clean final provider history**. Final
genesis cannot adopt a previously exercised fixture history. Qualification
versus final duplication counts for databases, accounts, apps, keys and other
resources remain unresolved pending the approved AF3 harness and resource
dossier. Do not infer either that everything needs duplicating or that a tested
namespace can be deleted/reset and reused. The bounded event/operation budgets,
finite operating window and recovery obligations are defined in §17, not by
resource capacity alone.

## Authority Bicep: provisioning only

**Current status — 2026-12-15:** separately user-authorized creation of three
resource groups, a dedicated Linux S1/Standard plan with disabled witness shell,
and two distinct `Standard_LRS` / `StorageV2` accounts with private containers
in `usgovarizona` succeeded. Independent ARM observation passed **provisioning
state only**; networking remains denied. Ledger version-level immutability
capability is not retention protection; disabled is not stopped. The provider
is **not deployed or qualified**, and all remaining live gates need separate
approval. See the [dated evidence and limitations](../docs/testing-and-validation.md#empty-authority-resource-provisioning--2026-12-15).

The implementation, synthetic examples and CI checks have independent static
Code Reviewer approval. **Final independent offline validation passed:** 9 tests
in 24.052 seconds, compiling all seven authority templates and the hosted
template with Azure CLI/Bicep 0.46.1; `git diff --check` also passed. No cloud
operations occurred. These results are not deployment or Government
qualification. See the [validation record and offline steps](../docs/testing-and-validation.md#authority-bicep-provisioning-only-checkpoint).
The existing hosted `bicep/main.bicep` and
`parameters/customer.example.json` are unchanged.

### Independent entry points, inputs and custody scopes

Each resource-group-scoped entry point is independently invocable; its matching
resource module can also be invoked directly with the same inputs. There is no
umbrella authority deployment or requirement that one deployer administer all
custody boundaries. Each later invocation must target its separately approved
**existing subscription/resource group**, under that custodian's approved
principal. No subscription, resource group or permission is created.

| Resource boundary | Entry point / directly invocable resource module | Required inputs | Synthetic parameter file |
|---|---|---|---|
| Witness deployment/head-side custody, subject to §17.3 exclusions | `bicep/authority/witness.bicep` / `bicep/authority/modules/witness.bicep` | `appName`, `planName`, `location`, `planSkuName`, `planSkuTier`; optional `keySelection` | `parameters/authority.witness.example.json` |
| Independent immutable-record custody | `bicep/authority/ledger.bicep` / `bicep/authority/modules/ledger.bicep` | `accountName`, `containerName`, `peerHeadAccountName`, `location`, `storageSkuName` | `parameters/authority.ledger.example.json` |
| Mutable-head custody, separate from ledger custody | `bicep/authority/head.bicep` / `bicep/authority/modules/head.bicep` | `accountName`, `containerName`, `peerLedgerAccountName`, `location`, `storageSkuName` | `parameters/authority.head.example.json` |

Paths in this table are relative to `infra/`. All examples are synthetic
placeholders, not approved deployment inputs. Locations are explicitly selected
from `usgovvirginia`, `usgovarizona` and `usgovtexas`. Storage redundancy is
explicitly `Standard_LRS` or `Standard_ZRS`; the witness requires an admitted
dedicated Linux SKU and its matching tier. Example S1/Standard and LRS choices
are not sizing or regional-support recommendations.

Both storage interfaces require a different peer account name. Reconcile
reciprocal names, actual distinct account IDs/primary origins and effective
custodians in the restricted dossier across invocations. Syntactic inequality,
separate resource groups and principal labels cannot prove independent custody
or exclude inherited/group/break-glass access.

Each resource module depends on a nested
`bicep/authority/modules/require-valid.bicep` ARM parameter guard. It accepts
only `true` for computed name, peer-separation, SKU-consistency, key-reference
and Government-environment checks; these are not operator approval switches.
The guards also apply when calling resource modules directly. Compilation
emits those constraints but does not execute ARM parameter validation.
The offline suite models the emitted expressions with synthetic inputs; it is
not the ARM engine or live validation.

### Fixed empty-resource posture

- **Witness:** a dedicated capacity-one Linux plan and site with
  `enabled=false`, `alwaysOn=false`, HTTPS, TLS/SCM TLS 1.2, disabled FTP and
  FTP/SCM basic publishing, no affinity and no CORS origins. Public network
  access is disabled; site and SCM defaults deny with no allow rules.
  No image/package, startup command, runtime identity, app settings,
  credentials, slots or autoscale are supplied.
  **Disabled/offline is not actually stopped:** the API's `state` is read-only,
  and these artifacts provide no declarative stop guarantee. If required, a
  separately approved operational procedure must stop the named site and verify
  observed stopped status. Neither capacity one nor disabled/observed-stopped
  status supplies a durable single-active latch or prevents platform restart.
- **Storage:** two empty `StorageV2` accounts/containers, HTTPS/TLS 1.2,
  shared-key and anonymous Blob access disabled, OAuth default, public network
  access disabled, network default Deny/bypass None and no IP/VNet/resource
  exceptions. Containers are nonpublic; Blob CORS is empty. HNS/NFS/SFTP and
  cross-tenant replication are disabled; encryption is Microsoft-managed.
  No private endpoints/DNS/VNet integration, connectivity or egress-isolation
  solution is packaged. No objects, lifecycle deletion, restore automation
  or object replication are created.
- **Ledger capability, not protection:** Blob versioning is on and the empty
  container is created with `immutableStorageWithVersioning.enabled=true`.
  Treat enabling this capability as an **irreversible creation-time decision**,
  not a removable test setting; its significance must be disclosed in later
  named-resource provisioning approval. It supplies **no default retention,
  lock, hold or protected object**. The head has versioning off and no
  immutability. A separately reviewed Records/Security procedure must establish
  and verify sufficient inherited **locked version protection before any
  object**, including fixtures. The exact supported protection operation remains
  unresolved and external, not a guessed ARM resource or enablement toggle.

The witness uses `Microsoft.Web@2023-12-01`; Storage resources use
`Microsoft.Storage@2023-05-01`. These pinned schema choices do not establish
Government regional/API support, inherited-protection compatibility or the
provider's required inventory/CAS behavior. Unsupported behavior blocks use;
do not weaken settings or substitute commercial endpoints.

### Existing Key Vault selection and restricted handoff

`parameters/authority.witness-key-reference.example.json` supplies the optional
all-fields-together `keySelection` object: `vaultResourceId`,
`keyVersionUri`, `publicVerificationReference` and
`publicVerificationSha256`. The URI must identify the matching Government vault
and exact `/keys/name/version`; versionless/commercial/malformed references,
credentials and query/fragment additions are rejected by declared constraints.
Omission or `null` leaves key selection explicitly blocked.

This is **reference-only existing-vault reuse**: no vault/key resource,
lookup, public-key/secret retrieval, access policy, RBAC grant or key mutation.
Static shape checks do not verify public bytes/fingerprint, independent
retention, RSA exactly 3072-bit/PS256 suitability or enforceable exact-version
sign/verify rights. Reuse still requires §17.3 custody/effective-rights review.
Both confidential-client certificate pairs and both approval keys remain
separate from checkpoint signing; approval private keys never enter runtime.

Outputs are structural resource IDs, primary Government endpoint references,
optional public key references and fixed blockers. `provisioningStatus` is
`PROVISIONING_ONLY_NOT_QUALIFIED`; key status is
`BLOCKED_KEY_SELECTION_MISSING` or `BLOCKED_KEY_SELECTION_UNQUALIFIED`.
These are restricted dossier inputs, not credentials, readiness assertions,
signed runtime configuration, root/genesis material or launch instructions.
No provider runtime, Fabric journal/DDL, Entra registration/consent, Key Vault
resources, RBAC roles/grants, management locks, retention policies/holds,
operational stop, network enablement or diagnostics destinations are packaged.
AF3 qualification, durable launch/latch/quarantine/time controls and clean final
genesis remain separate gates.

## Hosted baseline: whole-solution prerequisites

These are required for a new hosted supply-chain installation independently of
the authority provider. Existing approved resources may be selected where the
runbook permits; this list does not prescribe additional capacities, workspaces,
vaults, plans, SKUs or regions.

| Component | Select/provide | Creation versus readiness |
|---|---|---|
| Government environment | Approved tenant, subscription, deployment resource group and deployment/build operators | External prerequisite. Approve residency, costs, ingress and service availability; subscription access is not permission for every subsequent action. |
| Fabric data platform | Approved GCC High capacity/workspace, default Lakehouse and its SQL analytics endpoint | External to Bicep. Synthetic Bronze/Silver/Gold preparation, guarded notebook writes and verification are separate approved operations. The hosted app reads persisted Gold evidence, not the provider journal or ontology target. |
| Foundry inference and agent | Government Foundry project, approved compatible model deployment and compatible prompt agent with an explicit tested numeric version pin | External to Bicep. Model/agent creation, publishing/version selection, project access and qualification require separate approval. Never copy a pilot version number as a portable identifier. |
| Hosted API and browser identity | Separate single-tenant API and SPA registrations; API delegated scope, approved clients and exact SPA redirect | External to Bicep. Registration creation does not complete tenant-admin consent, user admission or Fabric access. Keep program entitlements server-controlled. |
| Hosted OBO credential | API's matching public certificate registration and protected private credential in an **exact-version Government Key Vault secret** | External to Bicep. Approve vault network access, secret-scoped runtime read and downstream delegated SQL consent. This secret is distinct from the provider's checkpoint signing key and two confidential-client credentials. No private key in parameters, app settings, images or source. |
| Hosted compute and image registry | New ACR, Linux plan and App Service with system-assigned managed identity | Created by the existing Bicep reference, described below. An immutable image digest, approved runtime build and deployment/start are separate operations. |
| Effective data/service permissions | Approved users' Fabric item access and narrow Gold SQL SELECT; runtime access to Foundry, OBO secret and image registry | Only registry-scoped AcrPull is assigned by Bicep. All other grants, consent and user policy installation require separately approved procedures. Managed identity never substitutes for hosted-user SQL delegation. |
| Operational ownership | Restricted configuration, credential rotation, release/rollback, diagnostics, acceptance and recovery owners | Customer-owned prerequisites. Passing template deployment or `/healthz` is not end-to-end readiness or production/concurrent-isolation acceptance. |

### Exactly what the existing hosted Bicep creates

[`bicep/main.bicep`](bicep/main.bicep) targets a resource group and is a reference
for a **new hosted MVP**, not an update template for the existing pilot:

- Basic ACR with registry admin credentials disabled.
- Linux B1 App Service plan and container app with system-assigned managed
  identity; app start is disabled by default.
- Registry-scoped AcrPull for that identity and parameterized runtime settings.
- HTTPS/TLS settings, disabled FTP/SCM basic publishing, approved-CIDR SCM access
  and restricted-by-default website ingress. Separately approved public website
  ingress is an option, not private networking.

Those are template choices, **not approved sizing or regional-support
recommendations** for another customer or the witness. The template does not
create a tenant/subscription/resource group, Fabric capacity/workspace/items,
Foundry project/model/agent, Entra registrations/consent, Key Vault/secrets/keys,
authority resources (which have separate entry points above), private endpoints
or an end-to-end operational environment.
It does not build/push the runtime image, load evidence, grant backend/user
access, rotate credentials or qualify a deployment. Required role-assignment
and resource-creation privileges still need approval.

## Optional and conditional components

| Component | When needed / boundary |
|---|---|
| Separate Explore SQL target and views | Only when enabling Explore: an approved isolated GCC High SQL target distinct from supply-chain `/ask`, admitted users, configured views and their item/SQL permissions. Natural-language Explore and automatic routing also require an explicit compatible Government Foundry structured-output model deployment. This does not imply a new capacity/workspace for every feature. |
| Assisted-question planner version | Optional separately created compatible prompt-agent version; pin explicitly. It does not replace the required base hosted configuration or authorize new data access. |
| Delegated diagnostic probe | Default off; its dedicated audience/approved clients, synthetic-user admission and permissions require separate approval. It is not required for normal hosted supply-chain retrieval. |
| Material-readiness enrichment | Optional enablement after the required synthetic Gold evidence and grants are verified; deterministic enrichment, not another agent or new hosting resource. |
| Prospective ontology target | Select/pin the approved existing target identity separately from the additional journal. The authority foundation alone grants no ontology access or bootstrap/import rights. |
| Local ontology API/UI, offline fixtures and mock planning | Isolated local-only prototypes, not hosted deployment packages. Do not deploy or tunnel the mock-identity workspace. |
| Optional ontology delegated-SQL and planning-SDK libraries | Separately gated library work, not automatically enabled services or accelerator deployment modes. Live integration/model qualification needs its own approval. |

## Safe configuration handoff checklist

Prepare a **restricted dossier of field names and approved references**, not
credentials in a public issue or parameter example. Public handoffs should
contain only synthetic placeholders and safe approval/evidence references.
This checklist is an inventory, not a new provider configuration schema.

- **Environment:** cloud name, tenant/subscription/resource-group references,
  chosen region per resource, service/API availability evidence and cost owner.
- **Hosted resource pins:** registry/app/plan references, immutable image digest,
  API/SPA identifiers, audience/scope/approved-client and redirect references,
  Gold SQL host/database/schema, Foundry project/model/agent/version pins,
  versioned OBO secret reference and public-certificate match reference.
- **Provider resource pins:** separate journal identity and restore boundary,
  dedicated witness origin/build, two distinct Blob account/container
  references, immutable epoch namespace/head object, exact signing-key version
  and retained public-key fingerprint, and prospective target identity/hash.
- **Identity/custody:** references for both provider confidential clients and
  their matching certificate versions, both approval-key versions/public
  fingerprints, authenticated human/operator admission and independent
  custodians; effective-rights and break-glass review references. Private keys,
  tokens, passwords and raw user-policy mappings are not handoff content.
- **Network:** approved client/SCM CIDRs and website exposure decision; exact
  ingress/egress, DNS, primary endpoints, vault access and any separately
  designed network controls. Do not label CIDR filtering as private networking.
- **Records and recovery:** independently retained root/genesis/audit locations
  by reference, finite operating start/end and stop lead time, retention/hold
  approvals, retained verification/build material, residency, numerical RPO/RTO
  and durability targets, qualification-fixture/final-resource separation.
- **Operations:** startup-latch storage/exclusivity, single-instance launch and
  quarantine controls, qualified clock/error evidence, named stop/recovery
  owners, packaging/operator-harness status and separate approval references
  for setup, grants, DDL, qualification, recovery and final genesis.

Use explicit Government Entra authority `login.microsoftonline.us`.
Hosted Lakehouse SQL uses the configured
`*.high-datawarehouse.fabric.microsoft.us` endpoint; the provider journal uses
its separately pinned `*.high-database.fabric.microsoft.us` endpoint.
Government service families include App Service `*.azurewebsites.us`, Blob
`*.blob.core.usgovcloudapi.net`, Key Vault `*.vault.usgovcloudapi.net` and ACR
`*.azurecr.us`; use exact approved identities, not wildcard grants.
Foundry's scope remains `https://ai.azure.us/.default`.

The provider's Storage scope is deliberately
**`https://storage.azure.com/.default`**, the shared sovereign/public Storage
audience, **not** a commercial network endpoint. Token authority and Blob
endpoints remain Government. Do not invent a `storage.azure.us` scope or use
commercial/default credential or endpoint fallback. See
[§17.2](../docs/api-contract.md#172-concrete-topology-and-independent-trust)
for the authoritative endpoint/audience and platform-qualification constraints.

## Approval holds and readiness gates

Resource selection, resource creation and operational authority are different
checkpoints. Even an approved creation request does **not** authorize consent,
grants, journal DDL/pins, retention locks/holds, synthetic data/fixture writes,
image deployment/start, approval signing or genesis. Hold each for its own
reviewed, named-resource procedure and operator window. This guide provides no
deployment/live commands; linked offline validation commands grant no live
authority.

In particular, provider delivery still requires:

1. Approved resource/principal/custody dossier and decisions above.
2. Separately approved provider packaging/deployment and operator/qualification
   harness/runbooks, including recovery/reopening. The default-off API factory
   and SQL artifact are not a configured running service or complete live
   operator toolset.
3. Actual Government platform, permissions, OBO, transaction, immutable
   full-inventory/CAS/key, clock and durable startup/custody qualification, plus
   bounded fault/restore exercises. Generic WORM documentation, signatures and
   mocks do not prove complete currentness; failed qualification blocks use.
4. Independent acceptance and a separately approved **clean final provider
   genesis ceremony**, with retained root/genesis and exact-history equality.
5. A **separate future ontology bootstrap/import gate** and its reviewed
   contracts. Provider genesis leaves the ontology uninitialized and fenced;
   publication, assignments, evidence and application activation are not enabled.

The [AF3 plan](../docs/plan.md) owns sequencing and evidence requirements.
Neither this inventory, existing hosted demo success, Bicep resource creation,
nor provider implementation review establishes full-accelerator readiness.
