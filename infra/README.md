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
  describe a declarative Linux VM shell, a separate candidate-image graph
  and empty ledger/head resources.
  They are not part of the hosted deployment and do not package the provider
  or initialize an ontology.

Authoritative boundaries are
[API contract §17](../docs/api-contract.md#17-proposed--independent-government-authority-foundation),
[ADR 0006](../docs/adr/0006-independent-government-authority-foundation.md)
and the [AF3 qualification plan](../docs/plan.md#current-checkpoint-offline-af3-qualification-plan--not-qualified).
[ADR 0007](../docs/adr/0007-authority-provisioning-only-bicep.md) and the
[current checkpoint](../docs/plan.md) preserve the provisioning-only history.
[ADR 0008 §6.4](../docs/adr/0008-authority-witness-runtime.md#64-hosting-decision-matrix-and-amendment-boundary)
governs the current witness-only Linux VM shell.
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
| Dedicated Government Linux VM witness shell | **1 dedicated Linux VM**, private NIC/NSG, OS disk and separate prospective state-disk attachment, separately administered; no reuse or mount in the hosted app, initializer or local prototype | Current `bicep/authority/witness.bicep` declares only the finite shell under ADR 0008 §6.4, including deny-all ingress/egress with no management exception. No actual region, SKU, image, administrator/key, subnet or DNS identity is selected. Runtime installation and authority launch remain blocked. The previously provisioned App Service shell is historical, not this VM. |
| Immutable checkpoint ledger | **1 dedicated Government Blob account and empty ledger container**, independently administered from both SQL databases and the head account | Authored in `bicep/authority/ledger.bicep`: versioning and creation-time version-level immutability capability only, **no locked protection**. Requires separately established inherited locked protection before any object and qualified complete-currentness/non-rollback inventory. Hold retention locks/holds, fixture objects and final epoch writes. |
| Mutable serialization head | **1 different Government Blob account and empty head container**, later to contain the pinned CAS head object | Authored in `bicep/authority/head.bicep`: no head object, versioning or immutability. Primary-endpoint conditional-write semantics and head custody remain unqualified. This recoverable head is not the independent proof of currentness. Hold object creation and mutation. |
| Checkpoint signing key | **1 exact-version RSA 3072-bit PS256 key** in an approved Government Key Vault | External to the current VM shell; the historical App Service `keySelection` input is not a VM input. Select custody and retain public verification bytes/fingerprint. Witness access must be exact-version sign/verify only, not key management. No additional vault count is prescribed; reuse must satisfy custody and effective-rights exclusions. Hold key creation/import, grants and signing. |
| Human journal OBO identity | **1 Entra confidential client plus its own matching certificate/private-key pair**, RSA **at least 3072 bits** | External to Bicep. Public certificate registration must match the protected runtime credential. Every journal SQL read/write, reconciliation and receipt inspection uses the authenticated human's delegated identity. Hold registration changes, certificate provisioning, delegated consent and SQL grants. |
| Witness Storage/Key Vault identity | **1 distinct Entra confidential client plus a different matching certificate/private-key pair**, RSA **at least 3072 bits** | External to Bicep. Explicit certificate credential for ledger read/list/create, head read/CAS and the pinned key's sign/verify only. No SQL, retention/key administration or approval authority. Hold registration changes, credential installation and grants. |
| Independent approval identities | **2 distinct approval-key identities**, one for Security Authority and one for Records/Recovery, with separately pinned versions/public verification material under §17 | External custody, separate from both runtime credentials and the checkpoint key. Approval private keys **never enter runtime**. Hold key ceremonies and approval signing for separately approved procedures. |
| Root, genesis and audit custody | Independently retained root/genesis, build/formats, approval/public-key material and durable audit/recovery evidence | Operational prerequisite, not supplied by Bicep. Retain the root/genesis outside both SQL restore domains. Select approved retention/residency and evidence custodians; storage/service implementation and any additional resource counts remain decisions. |
| Startup and time controls | Durable exclusive startup latch, single-active-instance controls, quarantine/ingress-stop capability and qualified UTC clock | Operational prerequisite. Stable latch storage and launch custody must survive process death/restart; no automatic authority-serving restart/failover or latch deletion to reopen. Clock maximum error must be ≤1 second under §17.4. The VM/state disk and static NSG denial implement none of these independent mechanisms; exact-target qualification remains a gate. |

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

**Current offline candidate-image checkpoint — 2026-12-15; documentation
submitted for independent review.** The separate image entry/module and two
resource-free guards have supplied independent Code Reviewer approval.
Independent validation reports **22 tests PASS, zero skips, 64.119s** with
Python **3.13.11** / Bicep **0.46.1 (545b338e2c)**: 12 authority compilation
inputs plus unchanged hosted main, all four new sources lint-clean, and clean
whitespace. This is 15 legacy tests plus seven image tests, not 22 new tests
or runtime qualification. See the [exact evidence and model
limitations](../docs/testing-and-validation.md#offline-candidate-image-checkpoint--2026-12-15).
No cloud what-if, application, adoption or qualification occurred here.

**Earlier offline VM-shell checkpoint — 2026-12-15; documentation pending
independent Architect review.** Current witness source is
`bicep/authority/witness.bicep`, `bicep/authority/modules/witness.bicep` and
the new resource-free `bicep/authority/modules/witness-require-valid.bicep`.
Independent tester `9137` reports **15 tests PASS in 49.164s, zero skips**:
`.venv/bin/python -m unittest discover -s infra/tests -p 'test_authority_bicep.py'`.
This compiled eight authority templates plus hosted main offline with Bicep
**0.46.1** / Python **3.13.11**. All three changed Bicep files passed
`lint --no-restore` (exit 0, no diagnostics); whitespace was clean.
Code Reviewer `ea35` returned final **APPROVED**, no findings, for all three
IaC files and tests. These are supplied independent results, not checks run
by this documentation author. They establish no real Government target/API,
subnet/address availability, key custody or actual isolation qualification.
The VM shell is **not an operational witness**.

**Historical App Service provisioning — 2026-12-15:** separately user-authorized
creation of three resource groups, a dedicated Linux S1/Standard plan with disabled witness shell,
and two distinct `Standard_LRS` / `StorageV2` accounts with private containers
in `usgovarizona` succeeded. Independent ARM observation passed **provisioning
state only**; networking remains denied. Ledger version-level immutability
capability is not retention protection; disabled is not stopped. The provider
is **not deployed or qualified**, and all remaining live gates need separate
approval. See the [dated evidence and limitations](../docs/testing-and-validation.md#empty-authority-resource-provisioning--2026-12-15).

The historical App Service implementation, synthetic examples and CI checks had
independent static Code Reviewer approval. **Historical offline validation:** 9 tests
in 24.052 seconds, compiling all seven authority templates and the hosted
template with Azure CLI/Bicep 0.46.1; `git diff --check` also passed. No cloud
operations occurred. These results are not deployment or Government
qualification. See the [validation record and offline steps](../docs/testing-and-validation.md#authority-bicep-provisioning-only-checkpoint).
The existing hosted `bicep/main.bicep` and
`parameters/customer.example.json` are unchanged.

### Independent entry points, inputs and custody scopes

The witness VM and ledger/head resource-group-scoped entry points below each
have a matching resource module that can
also be invoked directly with the same inputs. There is no
umbrella authority deployment or requirement that one deployer administer all
custody boundaries. Each later invocation must target its separately approved
**existing subscription/resource group**, under that custodian's approved
principal. No subscription, resource group or permission is created by those three
entry points. The separate [candidate-image entry](#candidate-image-only-finite-interface-and-retained-resources)
is subscription-scoped and does declare a resource group.

| Resource boundary | Entry point / directly invocable resource module | Required inputs | Synthetic parameter file |
|---|---|---|---|
| Witness deployment/head-side custody, subject to §17.3 exclusions | `bicep/authority/witness.bicep` / `bicep/authority/modules/witness.bicep` | Finite explicit VM-shell inputs summarized below; no App Service or `keySelection` inputs | **None.** `parameters/authority.witness.example.json` is historical App Service input and invalid for the current VM signature. |
| Independent immutable-record custody | `bicep/authority/ledger.bicep` / `bicep/authority/modules/ledger.bicep` | `accountName`, `containerName`, `peerHeadAccountName`, `location`, `storageSkuName` | `parameters/authority.ledger.example.json` |
| Mutable-head custody, separate from ledger custody | `bicep/authority/head.bicep` / `bicep/authority/modules/head.bicep` | `accountName`, `containerName`, `peerLedgerAccountName`, `location`, `storageSkuName` | `parameters/authority.head.example.json` |

Paths in this table are relative to `infra/`. Ledger/head and their existing
examples, shared guard and hosted `bicep/main.bicep` remain unchanged.
**Both `authority.witness.example.json` and
`authority.witness-key-reference.example.json`, and old App Service witness
deployment instructions, are historical only: do not pass them to the current
VM templates or reinterpret them as VM inputs.** Source replacement does not
migrate, adopt, stop, delete or redeploy the historical site/plan. No committed
VM parameter example or live deployment procedure is supplied.

Ledger/head locations retain `usgovvirginia`, `usgovarizona`, `usgovtexas`
and storage redundancy retains `Standard_LRS`/`Standard_ZRS`. VM location
requires explicit lowercase `usgov…`/`usdod…` syntax and `vmSize` a
`Standard_…` selection; neither syntax proves support. The VM guard enforces
`AzureUSGovernment` and equality of `deploymentScopeRef` to the actual
resource-group scope. Linux remains the default; Windows requires a new
decision. All supporting services must be Government, with no commercial
fallback. No actual region, SKU, image, key, subnet, address or DNS is selected;
historical S1/Standard and synthetic LRS choices are not recommendations.

Both storage interfaces require a different peer account name. Reconcile
reciprocal names, actual distinct account IDs/primary origins and effective
custodians in the restricted dossier across invocations. Syntactic inequality,
separate resource groups and principal labels cannot prove independent custody
or exclude inherited/group/break-glass access.

Ledger/head retain `modules/require-valid.bicep`. The VM module uses the separate
resource-free `modules/witness-require-valid.bicep`, whose computed cloud,
scope, name, review-reference, image, administrator/key, network/address and
state checks accept only `true`. These are not operator approval switches;
each VM resource has a dependency path to that guard.
The guards also apply when calling resource modules directly. Compilation
emits those constraints but does not execute ARM parameter validation.
The offline suite models the emitted expressions with synthetic inputs; it is
not the ARM engine or live validation.

### Candidate image only: finite interface and retained resources

`bicep/authority/witness-image.bicep` targets a subscription and declares one
resource group, then invokes `bicep/authority/modules/witness-image.bicep`.
The latter can target an existing resource group directly without declaring
one. Neither is connected to the VM shell or changes its image pin.
All inputs below are required, non-null and without defaults; unknown inputs
are rejected. Bounds are deliberately narrower than all possible Azure names.
ASCII values are preserved, not trimmed or case-normalized.

| Input | Finite contract |
|---|---|
| `deploymentScopeRef` | 1–2048 characters; exact actual subscription ID path for the entry, exact actual full RG ID path for the direct module |
| `resourceGroupName` | Entry only; 1–90 characters from `[A-Za-z0-9._()-]`, not ending in `.`; the module derives its RG from actual scope |
| `location` | 6–64 lowercase letters/digits, beginning `usgov` or `usdod`; syntax is not regional availability evidence |
| `stagingDiskName` | 1–80 characters from `[A-Za-z0-9_.-]`, first alphanumeric, last alphanumeric or `_` |
| `galleryName`, `imageDefinitionName` | Each 1–80 characters from `[A-Za-z0-9._-]`, first/last alphanumeric |
| `sourceImageVersion` | Only `24.04.202612110`; no `latest` or alternate version |
| `galleryIdentifier` | Sealed object with exactly `publisher`, `offer`, `sku`, each 1–128 characters from `[A-Za-z0-9._-]`; descriptive definition metadata, not platform-source selectors |

Both entry and direct module independently guard actual `AzureUSGovernment`
and exact scope. The entry derives the module's RG binding from actual
subscription and validated RG name. The image-only resource-free helpers
`modules/witness-image-subscription-require-valid.bicep` and
`modules/witness-image-require-valid.bicep` enforce computed true-only
constraints; these are not caller approval switches. Every resource creation
has a dependency path to its applicable guard, including the entry's RG.

The expanded graph is RG → unattached source-native managed OS disk and
default-private Azure Compute Gallery → definition → exact version `0.1.0`,
plus local nested deployments/guards only:

- The disk uses `FromImage` and the subscription/location-qualified platform
  source `Canonical:ubuntu-24_04-lts:server:24.04.202612110`, fixed
  `Standard_LRS`, `networkAccessPolicy=DenyAll` and
  `publicNetworkAccess=Disabled`. No `diskSizeGB`, resize, attachment, SAS/export
  or access grant is supplied. The reported native 30 GB is not a size setting
  or an observation made by this template.
- The gallery omits `sharingProfile` entirely: no public/community/direct
  sharing or permission operation. Default privacy is a declaration, not an
  effective-access or independent-custody attestation.
- The definition fixes Linux/x64/V2, `osState=Generalized` and
  `SecurityType=TrustedLaunchSupported`. `Generalized` describes the gallery
  definition, not a disk `osState` property, byte attestation or sanitization.
- Version `0.1.0` binds
  `properties.storageProfile.osDiskImage.source.id` to the declared disk,
  with no managed-image intermediate/data disks. `Full`, `excludeFromLatest=true`
  and exactly one same-location `Standard_LRS` regional replica with count 1
  are fixed. No multi-region replication or rollout is offered.

API pins are resource groups `2022-09-01`, disks `2023-10-02` and all three
gallery types `2023-07-03`. They are schema selections, not Government support
proof. Outputs are declared resource IDs and
`DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED`, never observed completion,
replication readiness, source attestation or runtime readiness.
No tracked candidate-image parameter example is needed: the approved plan
uses synthetic inline test fixtures. Historical App Service examples remain
unchanged and are invalid for this interface. Actual bindings belong only in
approved restricted configuration, such as ignored `*.local.json` files.

**External preflight and preservation holds.** Separately approved exact-target
checks must establish active/plan-null source availability, native size,
Linux/x64/V2/TrustedLaunchSupported metadata, Government API/region support,
ownership, actual existing RG placement and all name/resource collisions.
Mismatch stops for review, not an alternate source, weaker profile or terms
acceptance. Offline results do not prove capacity, immutable-property-safe
reconciliation, adoption or preservation of live resources.

Before any future reapplication/adoption, obtain a separately approved procedure
using the **exact reviewed template and parameters**, explicit Government
tenant/subscription/RG scope and ARM what-if with **Incremental semantics**.
Named-resource owners must review the preview before any apply. Stop on
unexpected resources, modifications, recreation/replacement or collisions;
even a clean preview is not proof that immutable properties reconcile safely.
No live commands or execution approval are supplied at this offline checkpoint.
Do not use portal/ad-hoc CLI changes or hidden deployment scripts to bypass it.

**Costs persist:** retain the unattached staging disk, billed until separate
cleanup approval, as well as the one billed Standard_LRS gallery replica.
Publication does not free the disk. There is no deletion/cleanup automation.
This graph creates no VM, boots nothing, generates no SSH key, mounts nothing,
installs/launches no runtime, grants no rights, accepts no terms and performs
no exports, Image Builder operation or sharing. Native dependencies, TLS,
custody, trust integration and AF3 remain unqualified and independently gated.
Existing VM, ledger/head, hosted sources and historical examples are unchanged.

### Current VM shell: finite inputs and fixed denial posture

The entry point forwards the same finite signature to its guarded module.
Required selections have no region/image/SKU/account/key defaults. Unknown,
missing or wrong-mode inputs are rejected; sealed disk profiles admit only
explicit capacity, storage class, caching and lifecycle choices. Use the
reviewed source and ADR 0008 §6.4 for exact bounds, not a generic resource object.

- **Placement/compute:** explicit scope/custody review, names, location,
  `vmSize`, exact same-scope gallery image version, `imageOsState`,
  `nativeProfileReviewRef` and `osDiskProfile`. State must be `Generalized`;
  OS creation is fixed `FromImage`, with mandatory nonempty `osProfile`.
  No `latest`, specialized image, inherited-account/OS-disk adoption,
  ephemeral OS, scale set or failover. Linux x86-64 image contents, sanitized
  provisioning behavior and native/CA profile remain external review gates.
- **Initial administration exception:** required `adminUsername`,
  `computerName`, exactly one external `adminSshPublicKey` and opaque
  `administrationReviewRef`. Username is `[a-z][a-z0-9_]{0,31}` with the
  ADR/source reserved-name exclusions; computer name is
  `[a-z]([a-z0-9-]{0,61}[a-z0-9])?`. Neither is normalized.
  The key is at most 1024 ASCII characters: literal `ssh-rsa`, one space and
  one canonical padded Base64 token; no comment, options, certificate or
  extra key. The emitted guard enforces the full RFC 4253 layout through
  equivalent canonical-encoding checks: algorithm `ssh-rsa`, positive minimal
  exponent 65537, positive minimal 3072/4096-bit modulus, exact lengths,
  padding/pad bits and no trailing bytes. Tests use an independent decoder.
  Exact inputs map into `osProfile`, with one derived
  `/home/<adminUsername>/.ssh/authorized_keys` path and password authentication
  disabled. No username/key/login path is output. The administration review
  reference is 1–256 ASCII characters matching
  `[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}`; it is syntax-checked, not fetched
  or authenticated. Actual approval must bind
  scope, image/state, account, computer name, canonical key and destination,
  accountable administrator and private-key custody/effective rights.
  This authorizes initial OS access semantics, **not witness/data/approval
  authority**; denied networking does not undo that authorization.
  This external administration input does not replace any of the five provider
  cryptographic identities or the separate TLS credential.
- **Network:** explicit `networkMode`, mode-specific names/references,
  address declarations and `privateAddressMode`, plus denial, management-path
  and dependency-review references. One private IPv4 NIC and dedicated NSG
  deny all inbound/outbound at priority 100, ahead of default VNet/load-balancer
  allows. Dedicated mode creates the declared VNet/subnet with default outbound
  access off; Reference mode creates/modifies no existing VNet/subnet.
  No allow rules, public IP, NAT, gateway, Bastion, peering, load balancer,
  DNS resource, SSH/probe exception or management ingress is provided.
- **State/external seams:** explicit `NewBlank` disk name or
  `ExistingReference` disk ID, never both, separate from OS; explicit
  `stateDiskProfile` and LUN 0–63, preserved with `Detach` on VM deletion.
  No formatting, mounts, permission changes, state initialization/reset,
  replacement or backup/restore. Protected-mount, DNS/TLS and external-dependency
  handoff references confer no access or approval and supply no mechanism.

All four network/allocation combinations are implemented:

| Network / allocation | Topology inputs | `subnetPrefix` | `privateAddress` |
|---|---|---|---|
| Dedicated / Dynamic | `networkName`, `subnetName`, `addressSpace`; no network/subnet references | Required | Absent |
| Dedicated / Static | Same Dedicated inputs | Required | Required |
| Reference / Dynamic | Same-scope `networkRef`, matching `subnetRef`; no dedicated names/`addressSpace` | Absent | Absent |
| Reference / Static | Same Reference inputs | Required declaration of actual existing-subnet prefix | Required |

Prefixes use canonical aligned RFC 1918 IPv4 CIDRs with lengths 8–29;
Dedicated address space contains the entire subnet. Static addresses exclude
the first four and last subnet addresses. In Reference/Static the prefix is
**only a declaration**: before any separately authorized provisioning the
network custodian must verify exact equality with an actual configured subnet
prefix, availability/no conflicts, inherited routes/rules and custody.
A containing supernet or invented subrange is not verification. Dynamic
mode proves no allocated address. The templates perform no live subnet lookup.
NSGs do not prove denial of non-filterable platform channels, actual isolation
or independent runtime quarantine; unsupported denial/provisioning behavior
stops for a precise decision, not an exception or bypass.

Private keys, passwords, OS-profile secrets, customData/userData, key
generation/retrieval, cloud-init/bootstrap, extensions, deployment scripts,
run-command, packages, startup/runtime installation, runtime managed identity,
grants and automatic authority-serving start/restart are absent and forbidden
in this shell. The VM declares `provisionVMAgent=false` and
`allowExtensionOperations=false`; these declarations do not prove that
image-baked agents or cloud-init cannot run. Actual image provisioning behavior
remains externally unqualified; an image needing prohibited payloads/exceptions
blocks use. This guide adds
no administrator reachability or launch procedure.

Only declared VM/NIC/NSG/OS/state-disk IDs and fixed blockers are output:
`DECLARATIVE_VM_SHELL_ONLY_NOT_QUALIFIED` is not deployment success, readiness,
observed isolation or launch permission. There are no site/plan/endpoint or
checkpoint-key-selection outputs. Compute APIs are pinned to
`Microsoft.Compute/virtualMachines@2024-03-01` and
`Microsoft.Compute/disks@2023-10-02`; network APIs to `2024-05-01`.
Compilation proves no Government API/image/SKU support or actual ARM acceptance.

### Historical App Service posture and unchanged Storage posture

- **Historical witness only, not current VM source:** a dedicated capacity-one
  Linux plan and site with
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

The historical witness used `Microsoft.Web@2023-12-01`; unchanged Storage
resources use `Microsoft.Storage@2023-05-01`. These pinned schema choices do not establish
Government regional/API support, inherited-protection compatibility or the
provider's required inventory/CAS behavior. Unsupported behavior blocks use;
do not weaken settings or substitute commercial endpoints.

### Historical Key Vault selection and restricted handoff

**The following `keySelection` interface and statuses describe only the old
App Service witness. The preserved example is not accepted by current VM
source; the initial administrator SSH public key is not the checkpoint key.**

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

Historical witness outputs and unchanged ledger/head outputs are structural
resource IDs, primary Government endpoint references, optional public key
references and fixed blockers. `provisioningStatus` is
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
