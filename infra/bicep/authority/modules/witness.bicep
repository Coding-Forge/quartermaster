targetScope = 'resourceGroup'

@sealed()
type keyReference = {
  @minLength(1)
  @maxLength(2048)
  vaultResourceId: string
  @minLength(1)
  @maxLength(2048)
  keyVersionUri: string
  @minLength(1)
  @maxLength(512)
  publicVerificationReference: string
  @minLength(64)
  @maxLength(64)
  publicVerificationSha256: string
}

@minLength(2)
@maxLength(60)
param appName string

@minLength(1)
@maxLength(60)
param planName string

@description('Explicit approved region; not a claim of regional API or SKU availability.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@allowed(['B1', 'B2', 'B3', 'S1', 'S2', 'S3', 'P1v2', 'P2v2', 'P3v2', 'P0v3', 'P1v3', 'P2v3', 'P3v3'])
param planSkuName string

@allowed(['Basic', 'Standard', 'PremiumV2', 'PremiumV3'])
param planSkuTier string

@description('Optional public references only. Null leaves key selection blocked; no key/vault is read or changed.')
param keySelection keyReference?

var letters = 'abcdefghijklmnopqrstuvwxyz'
var alphaNumeric = '${letters}0123456789'
var nameCharacters = '${alphaNumeric}-'
var hexCharacters = '0123456789abcdef'
var publicReferenceCharacters = '${nameCharacters}ABCDEFGHIJKLMNOPQRSTUVWXYZ._:/'
var resourceGroupCharacters = '${nameCharacters}ABCDEFGHIJKLMNOPQRSTUVWXYZ_().'
var skuTiers = {
  B1: 'Basic'
  B2: 'Basic'
  B3: 'Basic'
  S1: 'Standard'
  S2: 'Standard'
  S3: 'Standard'
  P1v2: 'PremiumV2'
  P2v2: 'PremiumV2'
  P3v2: 'PremiumV2'
  P0v3: 'PremiumV3'
  P1v3: 'PremiumV3'
  P2v3: 'PremiumV3'
  P3v3: 'PremiumV3'
}
var namesValid = !contains([
  empty(filter(range(0, length(appName)), i => !contains(nameCharacters, toLower(substring(appName, i, 1)))))
  !startsWith(appName, '-')
  !endsWith(appName, '-')
  empty(filter(range(0, length(planName)), i => !contains(nameCharacters, toLower(substring(planName, i, 1)))))
  !startsWith(planName, '-')
  !endsWith(planName, '-')
], false)

var selectedKey = keySelection ?? {
  vaultResourceId: ''
  keyVersionUri: ''
  publicVerificationReference: ''
  publicVerificationSha256: ''
}
var vaultIdParts = split(selectedKey.vaultResourceId, '/')
var vaultSubscription = length(vaultIdParts) == 9 ? vaultIdParts[2] : ''
var vaultResourceGroup = length(vaultIdParts) == 9 ? vaultIdParts[4] : ''
var vaultName = length(vaultIdParts) == 9 ? vaultIdParts[8] : ''
var keyUriParts = split(selectedKey.keyVersionUri, '/')
var keyName = length(keyUriParts) == 6 ? keyUriParts[4] : ''
var keyVersion = length(keyUriParts) == 6 ? keyUriParts[5] : ''
var vaultSubscriptionValid = !contains([
  length(vaultSubscription) == 36
  empty(filter(range(0, length(vaultSubscription)), i => contains([8, 13, 18, 23], i) ? substring(vaultSubscription, i, 1) != '-' : !contains(hexCharacters, toLower(substring(vaultSubscription, i, 1)))))
], false)
// Conservative ASCII resource-group/name subset; no normalization of a pin.
var vaultIdentityValid = !contains([
  vaultSubscriptionValid
  length(vaultResourceGroup) >= 1
  length(vaultResourceGroup) <= 90
  !endsWith(vaultResourceGroup, '.')
  empty(filter(range(0, length(vaultResourceGroup)), i => !contains(resourceGroupCharacters, substring(vaultResourceGroup, i, 1))))
  length(vaultName) >= 3
  length(vaultName) <= 24
  contains(letters, toLower(take(vaultName, 1)))
  !endsWith(vaultName, '-')
  !contains(vaultName, '--')
  empty(filter(range(0, length(vaultName)), i => !contains(nameCharacters, toLower(substring(vaultName, i, 1)))))
  toLower(selectedKey.vaultResourceId) == toLower('/subscriptions/${vaultSubscription}/resourceGroups/${vaultResourceGroup}/providers/Microsoft.KeyVault/vaults/${vaultName}')
], false)
// Exact reconstruction excludes credentials, ports, query/fragment, extra
// segments, commercial hosts and versionless URIs without fetching the key.
var keyUriValid = !contains([
  length(keyName) >= 1
  length(keyName) <= 127
  empty(filter(range(0, length(keyName)), i => !contains(nameCharacters, toLower(substring(keyName, i, 1)))))
  length(keyVersion) == 32
  empty(filter(range(0, length(keyVersion)), i => !contains(hexCharacters, toLower(substring(keyVersion, i, 1)))))
  selectedKey.keyVersionUri == 'https://${toLower(vaultName)}.vault.usgovcloudapi.net/keys/${keyName}/${keyVersion}'
], false)
// Public references have no user-info, query/fragment, percent escapes or
// whitespace. Their public contents and independent retention are not proven.
var verificationReferenceValid = !contains([
  length(selectedKey.publicVerificationReference) >= 1
  empty(filter(range(0, length(selectedKey.publicVerificationReference)), i => !contains(publicReferenceCharacters, substring(selectedKey.publicVerificationReference, i, 1))))
  length(selectedKey.publicVerificationSha256) == 64
  empty(filter(range(0, length(selectedKey.publicVerificationSha256)), i => !contains(hexCharacters, substring(selectedKey.publicVerificationSha256, i, 1))))
], false)

module validation './require-valid.bicep' = {
  name: 'authority-constraints-${uniqueString(deployment().name)}'
  params: {
    namesValid: any(namesValid)
    peerDistinct: true
    skuConsistent: any(skuTiers[planSkuName] == planSkuTier)
    keyReferenceValid: any(keySelection == null || (vaultIdentityValid && keyUriValid && verificationReferenceValid))
    governmentCloud: any(environment().name == 'AzureUSGovernment')
  }
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  kind: 'linux'
  sku: {
    name: planSkuName
    tier: planSkuTier
    capacity: 1
  }
  properties: { reserved: true }
  dependsOn: [validation]
}

// enabled=false is the supported disabled/offline request, not a stopped-state
// guarantee. The read-only state property is intentionally not emitted.
resource app 'Microsoft.Web/sites@2023-12-01' = {
  name: appName
  location: location
  kind: 'app,linux'
  properties: {
    enabled: false
    serverFarmId: plan.id
    httpsOnly: true
    publicNetworkAccess: 'Disabled'
    clientAffinityEnabled: false
    siteConfig: {
      alwaysOn: false
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      scmMinTlsVersion: '1.2'
      ipSecurityRestrictionsDefaultAction: 'Deny'
      scmIpSecurityRestrictionsDefaultAction: 'Deny'
      scmIpSecurityRestrictionsUseMain: false
      ipSecurityRestrictions: []
      scmIpSecurityRestrictions: []
      cors: {
        allowedOrigins: []
        supportCredentials: false
      }
    }
  }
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
output primarySiteEndpointReference string = 'https://${toLower(appName)}.azurewebsites.us'
output selectedKeyReference object = keySelection == null ? {} : {
  vaultResourceId: selectedKey.vaultResourceId
  keyVersionUri: selectedKey.keyVersionUri
  publicVerificationReference: selectedKey.publicVerificationReference
  publicVerificationSha256: selectedKey.publicVerificationSha256
}
output keySelectionStatus string = keySelection == null ? 'BLOCKED_KEY_SELECTION_MISSING' : 'BLOCKED_KEY_SELECTION_UNQUALIFIED'
output provisioningStatus string = 'PROVISIONING_ONLY_NOT_QUALIFIED'
output blockedPrerequisites array = [
  'OPERATIONAL_STOP_NOT_PERFORMED_OR_VERIFIED'
  'NETWORK_REACHABILITY_AND_EGRESS_ISOLATION_NOT_CONFIGURED'
  'EFFECTIVE_RIGHTS_AND_INDEPENDENT_CUSTODY_NOT_QUALIFIED'
  'EXACT_KEY_RSA3072_PS256_AND_PUBLIC_MATERIAL_NOT_QUALIFIED'
  'CREDENTIAL_CEREMONIES_NOT_COMPLETED'
  'FABRIC_JOURNAL_AND_ENTRA_NOT_CONFIGURED'
  'RUNTIME_PACKAGE_AND_AUTHORITY_LAUNCH_NOT_CONFIGURED'
  'DURABLE_SINGLE_ACTIVE_LATCH_QUARANTINE_AND_CLOCK_NOT_QUALIFIED'
  'GOVERNMENT_API_AND_SKU_AVAILABILITY_NOT_QUALIFIED'
  'AF3_AND_CLEAN_FINAL_GENESIS_NOT_COMPLETED'
]
