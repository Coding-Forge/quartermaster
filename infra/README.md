# Infrastructure inventory and provisioning handoff

Quartermaster is a **synthetic-only Azure Government / Fabric GCC High
reference solution**, not a production-certified or one-click solution
accelerator. This inventory identifies resources to select or request; it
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
  It is not part of the hosted deployment and does not initialize an ontology.

Authoritative boundaries are
[API contract §17](../docs/api-contract.md#17-proposed--independent-government-authority-foundation),
[ADR 0006](../docs/adr/0006-independent-government-authority-foundation.md)
and the [AF3 qualification plan](../docs/plan.md#current-checkpoint-offline-af3-qualification-plan--not-qualified).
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
| Dedicated Government App Service witness/coordinator | **1 dedicated application**, separately administered; no reuse or mount in the hosted Quartermaster app, initializer or local prototype | External to Bicep. Hosting plan placement, SKU, package/image and deployment procedure remain unresolved. Do not copy the hosted B1 template as a qualified witness deployment. Hold deployment and authority-serving launch. |
| Immutable checkpoint ledger | **1 dedicated Government Blob account and ledger container**, independently administered from both SQL databases and the head account | External to Bicep. Requires inherited locked immutability effective at object creation and complete-currentness/non-rollback inventory for the approved interval. Selection or ordinary Blob creation does not establish these properties. Hold retention locks/holds, fixture objects and final epoch writes. |
| Mutable serialization head | **1 different Government Blob account and head container**, containing the pinned CAS head object | External to Bicep. Select qualified primary-endpoint conditional-write semantics and head custody. This recoverable head is not the independent proof of currentness. Hold head creation and mutation. |
| Checkpoint signing key | **1 exact-version RSA 3072-bit PS256 key** in an approved Government Key Vault | External to Bicep. Select vault/key custody and retain public verification bytes/fingerprint. Witness access is exact-version sign/verify only, not key management. No additional vault count is prescribed; any vault reuse must satisfy custody and permission exclusions. Hold key creation/import, grants and signing. |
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

### Exactly what the existing Bicep creates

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
provider resources, private endpoints or an end-to-end operational environment.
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
reviewed, named-resource procedure and operator window; there are no execution
commands on this inventory page.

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
