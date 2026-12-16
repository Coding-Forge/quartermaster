# Isolated synthetic ontology pilot infrastructure

Offline-authored desired state for ADRs 0009–0011 / API §18 only. This is not
the legacy hosted application, local mock API, I2 or governed witness runtime.
No live resource, image, SQL, identity or network qualification follows from
compilation. No deployment/publishing workflow is supplied or authorized.

## Files and graph

- `bootstrap.bicep`: subscription-scope entry that creates the approved new
  pilot resource group and invokes the registry-only module.
- `modules/registry-bootstrap.bicep`: sole resource owner of the dedicated
  Basic ACR, with admin credentials disabled and no anonymous-pull enablement.
  No application, identity, grants, SQL, runtime settings or image digest.
- `modules/bootstrap-require-valid.bicep`: subscription-scope input guard
  for Government cloud, exact scope, names and locations before the RG resource.
  The RG explicitly depends on this guard; it provisions no resources.
- `main.bicep`: existing-resource-group/application entry, dedicated Linux
  App Service plan, reference to that existing approved pilot registry, dedicated
  system-assigned app identity, same-origin API/static-UI container and
  publishing restrictions. It does not create or reconcile the registry.
- `types.bicep`: closed, finite private runtime-configuration interface.
- `modules/require-valid.bicep`: true-only input guards gate resource creation;
  a separate post-site hostname guard depends on the created site's
  `defaultHostName` and gates app-settings writes, not all resource creation.
  A failed deployment does not imply no changes or automatic rollback.
  No scripts, bootstrap commands or remote modules.
- `modules/certificate-access.bicep`: separately opted-in RBAC-only stage in
  the existing vault's resource group. Direct invocation is default off too.
- `synthetic.bootstrap.parameters.json`, `synthetic.parameters.json`:
  separate nonoperational bootstrap/application documentation and test data.

The public origin is derived from the site's actual `defaultHostName`, checked
for a Government `.azurewebsites.us` hostname before writing app settings;
it is not guessed from the app name. This finite interface does not provision
custom DNS, domains or certificates. App Service
terminates public TLS, not the container. `WEBSITES_PORT=8000` is internal to
that hosting boundary. Deployment requires a separately reviewed image whose
default entry point starts the pilot; Bicep does not override it with guessed
paths or startup scripts. Infrastructure approval does not approve the
container/application or authorize live execution.
There is no independently provisioned container public listener.

Both website and SCM are deny-by-default with independently approved IPv4
CIDRs (1–20 each, `/1`–`/32`; no wildcard, service-tag or public-access bypass).
Basic SCM/FTP publishing, FTP, remote debugging, request tracing and generic
HTTP/error logging are disabled. HTTP requires HTTPS; website/SCM minimum TLS
is 1.2. The API remains responsible for verified bearer/OBO, exact origin/Host,
trusted proxy enforcement, strict CSP and its distinct MSAL bridge headers.
App Service restrictions do not replace those checks or qualify forwarded
headers. No CORS or CDN settings are added.

## Finite parameter contract

### Subscription bootstrap

`bootstrap.bicep` requires exactly `deploymentScopeRef` (the approved
subscription ID in `/subscriptions/<GUID>` form), `deploymentLocation`
(the explicit subscription deployment-record location, matching the actual
deployment), `resourceGroupName`, `location` (resource-group/registry location),
and `registryName`. Both locations are explicit Government candidates:
`usgovvirginia`, `usgovarizona` or `usgovtexas`. There are no defaults and no
application, digest, runtime-config, identity or grant inputs.

The deployment owner must verify new-resource/non-adoption conditions and
approve the exact subscription, deployment-record location, new RG/name/region
and registry. This template does not discover whether an unrelated named
resource exists or authorize its adoption. Registry creation belongs only to
bootstrap; `main` must reference that same approved registry in the same RG.
Changing/removing a stage does not delete resources or roll back earlier work.

### Stopped application and later approved stages

All parameters without a documented default are required:

| Parameters | Meaning |
|---|---|
| `deploymentScopeRef` | Exact approved existing resource-group ID, checked against deployment scope. Resource names must be new or belong to this already reviewed pilot graph; this template cannot prove non-adoption. |
| `location` | Explicit `usgovvirginia`, `usgovarizona` or `usgovtexas`. These are candidate names, not availability evidence. |
| `registryName`, `appName`, `planName` | Explicit bounded lowercase names. Registry is the existing approved bootstrap-owned ACR; not an unrelated registry. No inferred legacy resource references. |
| `planSkuName` | Explicit `B1`, `S1` or `P1v3`, one Linux worker. Owner approves exact supported SKU, cost and region before apply. Even disabled compute/registry can incur charges. |
| `imageRepository`, `imageDigest` | Repository within this dedicated registry and exactly 64 lowercase SHA-256 hex characters. No tag/latest, mutable build or external registry option. |
| `websiteAllowedCidrs`, `scmAllowedCidrs` | Separate approved ingress networks; synthetic examples use documentation-only addresses. |
| `certificateVaultResourceGroupName`, `certificateVaultName`, `certificateSecretName`, `certificateSecretVersion` | Existing same-subscription Government RBAC vault and exact existing certificate-bearing secret version. Vault may be owner-managed in a different resource group. No custody/network/resource adoption or key generation. |
| `enabled=false`, `startApp=false` | Separate configuration and resource-start gates. Start requires enabled, target qualification and both previously approved supporting assignment references. Start and role-creation flags cannot be combined. Disabled deployment never serves a mock application. |
| `ownerQualifiedTarget=false` | Explicit operator assertion backed by separately reviewed actual-target evidence. Not an output of offline tests. Required before enabled configuration. |
| `provisionImagePullAssignment=false` | Explicit owner-approved registry-scoped `AcrPull` assignment to the pilot identity only. |
| `provisionCertificateReadAssignment=false` | Explicit owner-approved creation of a get-secret-only custom role and secret-name-scoped assignment to that identity only. |
| `existingImagePullAssignmentId=''`, `existingCertificateReadAssignmentId=''` | Alternative exact-scope approved assignment references; cannot combine a reference with creation for the same grant. These references are not effective-permission proof. Owners must independently verify role, principal and inherited access. |
| `runtimeSettings` | Secure closed object below; never output or logged by this template. Actual values belong in owner-provided ignored `*.local.json` files. |

`runtimeSettings` contains `trusted_proxy_cidrs`, `tenant_id`, `api_client_id`,
`spa_client_ids`, `web_client_id`, `sql_server`, `sql_database`,
`schema_sha256`, `validator_sha256`, `migration_sha256`, `admission_sha256`,
`admission`, and `target_qualification_ref`. `types.bicep` closes its keys and
admission envelopes. The runtime validates full admission scope/roles, at least
two distinct human workflow participants, canonical digest bytes and exact
schema/validator fingerprints. ARM guards are not a second catalog authority.

Bicep builds `ONTOLOGY_PILOT_CONFIG` with those fields plus authoritative
`enabled`, `public_origin`, `certificate_secret_url`, fixed
`sql_schema=ontology_pilot_synthetic`, a single exact configured
`allowed_sql_targets` pair and `target_qualified`. It sets the separate
`ONTOLOGY_PILOT_ENABLED` startup flag. No arbitrary app settings, mock flags,
connection strings, tokens, private keys or request-selected bindings exist.
Only the app's dedicated **system-assigned** managed identity is attached.
`ManagedIdentityCredential()` selects that identity explicitly as a managed
identity mechanism, not a credential chain. No UAMI, `AZURE_CLIENT_ID`,
alternate identity setting or ACR user-assigned-identity selector is configured.
The exact preexisting SQL host must be one lowercase DNS label under
`.high-database.fabric.microsoft.us`; Warehouse/commercial hosts are rejected.
The finite database-name input admits ASCII letters/numbers, spaces, `_`, `-`
and `.` only. The application connects as the per-user certificate-OBO subject;
the app identity receives no SQL authority.

The example's all-zero image/migration/version placeholders, fake GUIDs,
documentation CIDRs and synthetic names are not usable operational bindings.
Its schema/validator hashes identify source bytes at authorship; admission
hash identifies precisely the example's ordered JSON admission array using
the runtime's compact UTF-8 encoding. Never enable/deploy this example.
`trusted_proxy_cidrs` must be replaced with exact owner-qualified App Service
ingress peers; it is not the website client allowlist. Wildcard trust and
direct client-supplied forwarding headers are forbidden.

## Supporting access and owner prerequisites

Supporting roles are **default off**, including direct module invocation.
The Key Vault custom role has only
`Microsoft.KeyVault/vaults/secrets/getSecret/action`; no management actions,
list, metadata, write, key or vault-wide grant. Exact Government support for
that custom data action and secret scope requires qualification before apply.
Azure RBAC isolates the secret **name**, not a version; the application pins
one version. Owners must accept the all-versions-at-that-name RBAC limit.
Neither template changes the external vault, its RBAC mode, firewall or
network. Existing approved assignment references avoid reconciliation of
owner-managed grants; changing an opt-in flag to false does not revoke a role
previously created by an incremental deployment.

API versions are pinned: Resource Groups `2022-09-01`, Web `2023-12-01`,
ACR/Key Vault `2023-07-01`, Authorization `2022-04-01`. They are authored
API choices, **not** verified Government compatibility. Any required
VNet/private endpoint/egress/DNS additions must return for reviewed IaC and
cost/owner approval. No portal/ad-hoc resource configuration is a fallback.

Each live stage requires separate approval of its own prerequisites. Bootstrap
requires only its exact subscription/deployment location, new RG/registry
scope/names/regions, Basic SKU/API choices and applicable network/cost review;
it requires no future image digest, application settings or app principal.
The actual built image digest and complete runtime settings must be approved
before the stopped-application deployment. Later support-access and
identity/SQL stages require their certificate custody/reference, exact
principal/scopes/RBAC, Government SPA/API registrations/redirects/consent and
existing Fabric Database host/database approvals. Before startup, owners must
qualify proxy-header behavior and restricted container reachability, effective
support permissions, actual OBO principal identity, execute-only SQL rights,
SID/ownership-chaining/JSON/locking semantics and the protected manifest,
and complete the separately approved migration and draft-seed stages.
No Entra resource permissions, SQL database/grants, consent or migration is
created by this graph. No authority witness/direct-TLS requirement is imported.

## Review stages and outputs

1. **Offline only:** independent infrastructure tester compiles all templates,
   tests emitted ARM constraints/negative inputs and lints with existing tooling.
   The workflow installs pinned Bicep `0.46.1` on its disposable runner and runs
   only those checks and whitespace validation. No login, OIDC write
   permission, environment secret, deploy, what-if, image publish or SQL step.
   Application/container/browser checks remain independently owned.
2. **Later, separately authorized RG/registry bootstrap:** preview/apply the
   exact reviewed subscription bootstrap. This creates only RG and Basic ACR
   plus validation/module deployments; no app, principal or grant.
3. **Separate approved artifact build/publication:** build/publish the reviewed
   allowlisted image in that exact ACR using the approved image-build path.
   Record its actual immutable digest. The authorized build identity must
   already have approved build/publish rights; bootstrap supplies none and
   never enables admin credentials. Missing access stops for owner resolution.
   Do not substitute placeholder digests/settings or require local Docker
   when the approved path is an ACR build.
4. **Separate stopped-application apply:** use `main` with the actual image
   digest, complete owner-provided runtime settings, `enabled=false`,
   `startApp=false` and both supporting-role switches false. This creates the
   stopped site and its actual system-assigned principal without depending on
   grants to a not-yet-created identity.
5. **Separate supporting-access stage:** approve/apply narrow support RBAC
   while stopped, or verify existing approved assignments against that actual
   principal and exact scopes. The grant stages require the site principal;
   the site never depends on creation of its own grants. No startup grant runs.
6. **Separate owner-authorized database application stage:** reviewed exact
   migration checksums/target/schema/journal, then separate identity mappings,
   least-privilege grants and consent. No startup DDL or resource-creation loop.
7. **Separate qualification/seed/activation/smoke approvals:** complete actual
   target/identity/network prerequisites, draft-only synthetic per-user
   OBO seed, then approved configuration while stopped and authenticated draft
   save/reload/stale-409 proof; full two-person lifecycle proof comes later.
   Start only in a subsequent approved apply with both existing assignment
   references and both role-creation flags false. The references do not prove
   propagation or permission; owners check these independently first. Stop the
   app before changing sensitive configuration, then separately approve its
   restart. No automatic retry or proof from health alone.

Bootstrap outputs are only `resourceGroupId`, `registryId` and
`registryLoginServer`, needed by the next approved stage. They make no
readiness claim and synthesize no principal or permission.

Application outputs are only `appId`, `planId`, `registryId`, `registryLoginServer`,
`runtimeIdentityId` (the app's system-assigned object/principal GUID, not a UAMI
resource ID or client ID), `publicOrigin`, and fixed
`provisioningStatus=SYNTHETIC_PILOT_DECLARATIVE_CANDIDATE_NOT_QUALIFIED`.
They omit admission, tenant/user data, SQL targets, secret references and
sensitive settings. They do not assert readiness or actual connectivity.
