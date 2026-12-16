targetScope = 'resourceGroup'

import { RuntimeSettings } from './types.bicep'

@description('Exact existing resource-group ID approved for NEW pilot-only resources; not permission to adopt existing resources.')
@minLength(1)
@maxLength(2048)
param deploymentScopeRef string

@description('Owner-selected Government region. Availability of these API versions, SKU and networking remains an external prerequisite.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@minLength(5)
@maxLength(50)
param registryName string

@minLength(2)
@maxLength(60)
param appName string

@minLength(2)
@maxLength(40)
param planName string

@allowed(['B1', 'S1', 'P1v3'])
param planSkuName string

@description('Lowercase repository path only, without registry, tag or digest.')
@minLength(1)
@maxLength(128)
param imageRepository string

@description('Exact image SHA-256 hex, without prefix. Image publication is a separate approved stage.')
@minLength(64)
@maxLength(64)
param imageDigest string

@description('Approved website IPv4 CIDRs. No unrestricted prefix or service-tag bypass.')
@minLength(1)
@maxLength(20)
param websiteAllowedCidrs string[]

@description('Separately approved SCM IPv4 CIDRs; basic publishing remains disabled.')
@minLength(1)
@maxLength(20)
param scmAllowedCidrs string[]

@description('Existing Government RBAC Key Vault. No vault, certificate, secret, key or network configuration is changed.')
@minLength(3)
@maxLength(24)
param certificateVaultName string

@description('Owner-managed vault resource group in the deployment subscription. Cross-subscription custody requires reviewed extension.')
@minLength(1)
@maxLength(90)
param certificateVaultResourceGroupName string

@minLength(1)
@maxLength(127)
param certificateSecretName string

@description('Existing certificate-bearing secret version. Runtime retrieval is pinned to this version.')
@minLength(32)
@maxLength(32)
param certificateSecretVersion string

@description('Application configuration is default off; this is not a switch to local/mock identity.')
param enabled bool = false

@description('Resource startup is separately default off. Requires enabled, target qualification and previously approved supporting assignment references; no simultaneous grants.')
param startApp bool = false

@description('Operator assertion only, backed by separately approved actual-target evidence; not qualification by this template.')
param ownerQualifiedTarget bool = false

@description('Separate owner-approved image-pull RBAC stage; never granted at application startup.')
param provisionImagePullAssignment bool = false

@description('Separate owner-approved certificate RBAC stage. Exact custom action/scope support requires target qualification.')
param provisionCertificateReadAssignment bool = false

@description('Existing approved registry-scoped role-assignment ID when this graph must not create it. A reference is not an access proof.')
param existingImagePullAssignmentId string = ''

@description('Existing approved secret-name-scoped role-assignment ID when this graph must not create it. No vault-wide reference.')
param existingCertificateReadAssignmentId string = ''

@description('Closed runtime settings contract supplied privately. No credentials or certificate bytes. See README and runtime settings schema.')
param runtimeSettings RuntimeSettings

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

func labelValid(value string) bool => asciiSubset(value, 'abcdefghijklmnopqrstuvwxyz0123456789-') && !startsWith(value, '-') && !endsWith(value, '-') && !contains(value, '--')

func guidValid(value string) bool => length(split(value, '-')) == 5 ? (length(value) == 36 && asciiSubset(value, '0123456789abcdef-') && length(split(value, '-')[0]) == 8 && length(split(value, '-')[1]) == 4 && length(split(value, '-')[2]) == 4 && length(split(value, '-')[3]) == 4 && length(split(value, '-')[4]) == 12) : false

func hashValid(value string) bool => length(value) == 64 && asciiSubset(value, '0123456789abcdef')

func ipv4CidrValid(value string) bool => !contains([
  length(split(value, '/')) == 2
  length(split(split(value, '/')[0], '.')) == 4
  empty(filter(split(split(value, '/')[0], '.'), octet => empty(octet) || length(octet) > 3 || !asciiSubset(octet, '0123456789')))
  length(last(split(value, '/'))) >= 1
  length(last(split(value, '/'))) <= 2
  asciiSubset(last(split(value, '/')), '0123456789')
  empty(filter(split(split(value, '/')[0], '.'), octet => int(octet) < 0 || int(octet) > 255 || string(int(octet)) != octet))
  int(last(split(value, '/'))) >= 1
  int(last(split(value, '/'))) <= 32
  string(int(last(split(value, '/')))) == last(split(value, '/'))
], false)

var externalOrigin = 'https://${app.properties.defaultHostName}'
var certificateSecretUrl = 'https://${certificateVaultName}.vault.usgovcloudapi.net/secrets/${certificateSecretName}/${certificateSecretVersion}'
var imageReference = '${registryName}.azurecr.us/${imageRepository}@sha256:${imageDigest}'
var namesValid = !contains([
  asciiSubset(registryName, 'abcdefghijklmnopqrstuvwxyz0123456789')
  labelValid(appName)
  labelValid(planName)
  labelValid(certificateVaultName)
  asciiSubset(take(certificateVaultName, 1), 'abcdefghijklmnopqrstuvwxyz')
  asciiSubset(certificateSecretName, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-')
  asciiSubset(certificateSecretVersion, '0123456789abcdef')
  asciiSubset(certificateVaultResourceGroupName, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._()-')
  !endsWith(certificateVaultResourceGroupName, '.')
], false)
var imageValid = !contains([
  asciiSubset(imageDigest, '0123456789abcdef')
  asciiSubset(imageRepository, 'abcdefghijklmnopqrstuvwxyz0123456789-._/')
  !startsWith(imageRepository, '/')
  !endsWith(imageRepository, '/')
  !contains(imageRepository, '//')
  !contains(imageRepository, '..')
  empty(filter(split(imageRepository, '/'), segment => !asciiSubset(take(segment, 1), 'abcdefghijklmnopqrstuvwxyz0123456789') || !asciiSubset(last(segment), 'abcdefghijklmnopqrstuvwxyz0123456789')))
], false)
var ingressValid = empty(filter(concat(websiteAllowedCidrs, scmAllowedCidrs), cidr => !ipv4CidrValid(cidr)))
var registryScope = resourceId('Microsoft.ContainerRegistry/registries', registryName)
var secretScope = resourceId(subscription().subscriptionId, certificateVaultResourceGroupName, 'Microsoft.KeyVault/vaults/secrets', certificateVaultName, certificateSecretName)
var existingPullReferenceValid = contains(['${registryScope}/providers/Microsoft.Authorization/roleAssignments/${last(split(existingImagePullAssignmentId, '/'))}'], existingImagePullAssignmentId) && guidValid(last(split(existingImagePullAssignmentId, '/')))
var existingCertificateReferenceValid = contains(['${secretScope}/providers/Microsoft.Authorization/roleAssignments/${last(split(existingCertificateReadAssignmentId, '/'))}'], existingCertificateReadAssignmentId) && guidValid(last(split(existingCertificateReadAssignmentId, '/')))
var configurationValid = !contains([
  guidValid(runtimeSettings.tenant_id)
  guidValid(runtimeSettings.api_client_id)
  guidValid(runtimeSettings.web_client_id)
  length(runtimeSettings.spa_client_ids) >= 1
  length(runtimeSettings.spa_client_ids) <= 50
  empty(filter(runtimeSettings.spa_client_ids, client => !guidValid(client)))
  !contains(runtimeSettings.spa_client_ids, runtimeSettings.api_client_id)
  contains(runtimeSettings.spa_client_ids, runtimeSettings.web_client_id)
  length(union(runtimeSettings.spa_client_ids, [])) == length(runtimeSettings.spa_client_ids)
  length(runtimeSettings.trusted_proxy_cidrs) >= 1
  length(runtimeSettings.trusted_proxy_cidrs) <= 20
  empty(filter(runtimeSettings.trusted_proxy_cidrs, cidr => !ipv4CidrValid(cidr)))
  endsWith(runtimeSettings.sql_server, '.high-database.fabric.microsoft.us')
  length(first(split(runtimeSettings.sql_server, '.'))) >= 1
  labelValid(first(split(runtimeSettings.sql_server, '.')))
  length(split(runtimeSettings.sql_server, '.')) == 5
  length(runtimeSettings.sql_database) >= 1
  length(runtimeSettings.sql_database) <= 128
  asciiSubset(runtimeSettings.sql_database, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.- ')
  hashValid(runtimeSettings.schema_sha256)
  hashValid(runtimeSettings.validator_sha256)
  hashValid(runtimeSettings.migration_sha256)
  hashValid(runtimeSettings.admission_sha256)
  length(runtimeSettings.admission) >= 2
  length(runtimeSettings.admission) <= 50
  empty(filter(runtimeSettings.admission, entry => !guidValid(entry.tenant_id) || !contains([runtimeSettings.tenant_id], entry.tenant_id) || !guidValid(entry.oid)))
  length(runtimeSettings.target_qualification_ref) >= 1
  length(runtimeSettings.target_qualification_ref) <= 128
  asciiSubset(runtimeSettings.target_qualification_ref, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-')
], false)
var applicationConfiguration = union(runtimeSettings, {
  enabled: enabled
  public_origin: externalOrigin
  certificate_secret_url: certificateSecretUrl
  sql_schema: 'ontology_pilot_synthetic'
  allowed_sql_targets: [[runtimeSettings.sql_server, runtimeSettings.sql_database]]
  target_qualified: ownerQualifiedTarget
})
var startupValid = !contains([
  !enabled || ownerQualifiedTarget
  !startApp || (enabled && existingPullReferenceValid && existingCertificateReferenceValid && !provisionImagePullAssignment && !provisionCertificateReadAssignment)
  empty(existingImagePullAssignmentId) || existingPullReferenceValid
  empty(existingCertificateReadAssignmentId) || existingCertificateReferenceValid
  !(provisionImagePullAssignment && !empty(existingImagePullAssignmentId))
  !(provisionCertificateReadAssignment && !empty(existingCertificateReadAssignmentId))
], false)
var hostNameValid = !contains([
  endsWith(app.properties.defaultHostName, '.azurewebsites.us')
  length(app.properties.defaultHostName) > length('.azurewebsites.us')
  asciiSubset(app.properties.defaultHostName, 'abcdefghijklmnopqrstuvwxyz0123456789-.')
], false)

module validation './modules/require-valid.bicep' = {
  name: 'ontology-pilot-input-constraints'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name) && contains(['usgovvirginia', 'usgovarizona', 'usgovtexas'], location))
    scopeValid: any(contains([resourceGroup().id], deploymentScopeRef))
    namesValid: any(namesValid)
    imageValid: any(imageValid)
    ingressValid: any(ingressValid)
    configurationValid: any(configurationValid)
    startupValid: any(startupValid)
  }
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

resource imagePull 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (provisionImagePullAssignment) {
  name: guid(registry.id, app.id, 'ontology-pilot-image-pull')
  scope: registry
  properties: {
    principalId: app.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  }
  dependsOn: [validation]
}

module certificateAccess './modules/certificate-access.bicep' = if (provisionCertificateReadAssignment) {
  name: 'ontology-pilot-certificate-access'
  scope: resourceGroup(certificateVaultResourceGroupName)
  params: {
    deploymentScopeRef: '/subscriptions/${subscription().subscriptionId}/resourceGroups/${certificateVaultResourceGroupName}'
    appName: appName
    principalId: app.identity.principalId
    certificateVaultName: certificateVaultName
    certificateSecretName: certificateSecretName
    provisionCertificateReadAssignment: true
  }
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  kind: 'linux'
  sku: {
    name: planSkuName
    tier: planSkuName == 'B1' ? 'Basic' : (planSkuName == 'S1' ? 'Standard' : 'PremiumV3')
    capacity: 1
  }
  properties: { reserved: true }
  dependsOn: [validation]
}

resource app 'Microsoft.Web/sites@2023-12-01' = {
  name: appName
  location: location
  kind: 'app,linux,container'
  identity: { type: 'SystemAssigned' }
  properties: {
    enabled: startApp
    serverFarmId: plan.id
    httpsOnly: true
    clientAffinityEnabled: false
    publicNetworkAccess: 'Enabled'
    siteConfig: {
      linuxFxVersion: 'DOCKER|${imageReference}'
      acrUseManagedIdentityCreds: true
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      scmMinTlsVersion: '1.2'
      http20Enabled: true
      httpLoggingEnabled: false
      detailedErrorLoggingEnabled: false
      requestTracingEnabled: false
      remoteDebuggingEnabled: false
      webSocketsEnabled: false
      localMySqlEnabled: false
      ipSecurityRestrictionsDefaultAction: 'Deny'
      scmIpSecurityRestrictionsDefaultAction: 'Deny'
      scmIpSecurityRestrictionsUseMain: false
      ipSecurityRestrictions: [for (cidr, index) in websiteAllowedCidrs: {
        name: 'ApprovedPilotClient${index}'
        ipAddress: cidr
        action: 'Allow'
        priority: 100 + index
      }]
      scmIpSecurityRestrictions: [for (cidr, index) in scmAllowedCidrs: {
        name: 'ApprovedPilotScm${index}'
        ipAddress: cidr
        action: 'Allow'
        priority: 100 + index
      }]
    }
  }
}

module hostValidation './modules/require-valid.bicep' = {
  name: 'ontology-pilot-host-constraints'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name))
    scopeValid: true
    namesValid: any(hostNameValid)
    imageValid: true
    ingressValid: true
    configurationValid: true
    startupValid: true
  }
}

resource appSettings 'Microsoft.Web/sites/config@2023-12-01' = {
  parent: app
  name: 'appsettings'
  properties: {
    WEBSITES_PORT: '8000'
    WEBSITES_ENABLE_APP_SERVICE_STORAGE: 'false'
    AZURE_AUTHORITY_HOST: 'https://login.microsoftonline.us/'
    ONTOLOGY_PILOT_ENABLED: toLower(string(enabled))
    ONTOLOGY_PILOT_CONFIG: string(applicationConfiguration)
  }
  dependsOn: [hostValidation]
}

resource ftpPolicy 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2023-12-01' = {
  parent: app
  name: 'ftp'
  properties: { allow: false }
}

resource scmPolicy 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2023-12-01' = {
  parent: app
  name: 'scm'
  properties: { allow: false }
}

output appId string = app.id
output planId string = plan.id
output registryId string = registry.id
output registryLoginServer string = '${registryName}.azurecr.us'
@description('Object/principal GUID of the dedicated app system-assigned identity, not a UAMI resource ID or client ID.')
output runtimeIdentityId string = app.identity.principalId
output publicOrigin string = externalOrigin
output provisioningStatus string = 'SYNTHETIC_PILOT_DECLARATIVE_CANDIDATE_NOT_QUALIFIED'
