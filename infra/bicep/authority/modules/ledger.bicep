targetScope = 'resourceGroup'

@minLength(3)
@maxLength(24)
param accountName string

@minLength(3)
@maxLength(63)
param containerName string

@description('Syntactic peer pin only; reciprocal IDs, origins and custody require separate reconciliation.')
@minLength(3)
@maxLength(24)
param peerHeadAccountName string

@description('Explicit approved region; not a claim of regional API or SKU availability.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@allowed(['Standard_LRS', 'Standard_ZRS'])
param storageSkuName string

var accountCharacters = 'abcdefghijklmnopqrstuvwxyz0123456789'
var containerCharacters = '${accountCharacters}-'
var namesValid = !contains([
  empty(filter(range(0, length(accountName)), i => !contains(accountCharacters, substring(accountName, i, 1))))
  empty(filter(range(0, length(peerHeadAccountName)), i => !contains(accountCharacters, substring(peerHeadAccountName, i, 1))))
  empty(filter(range(0, length(containerName)), i => !contains(containerCharacters, substring(containerName, i, 1))))
  !startsWith(containerName, '-')
  !endsWith(containerName, '-')
  !contains(containerName, '--')
], false)

module validation './require-valid.bicep' = {
  name: 'authority-constraints-${uniqueString(deployment().name)}'
  params: {
    namesValid: any(namesValid)
    peerDistinct: any(accountName != peerHeadAccountName)
    skuConsistent: true
    keyReferenceValid: true
    governmentCloud: any(environment().name == 'AzureUSGovernment')
  }
}

resource account 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: accountName
  location: location
  kind: 'StorageV2'
  sku: { name: storageSkuName }
  properties: {
    supportsHttpsTrafficOnly: true
    minimumTlsVersion: 'TLS1_2'
    allowSharedKeyAccess: false
    allowBlobPublicAccess: false
    defaultToOAuthAuthentication: true
    publicNetworkAccess: 'Disabled'
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'None'
      ipRules: []
      virtualNetworkRules: []
      resourceAccessRules: []
    }
    isHnsEnabled: false
    isNfsV3Enabled: false
    isSftpEnabled: false
    allowCrossTenantReplication: false
    encryption: {
      keySource: 'Microsoft.Storage'
      services: {
        blob: { enabled: true, keyType: 'Account' }
        file: { enabled: true, keyType: 'Account' }
      }
    }
  }
  dependsOn: [validation]
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: account
  name: 'default'
  properties: {
    isVersioningEnabled: true
    cors: { corsRules: [] }
  }
}

// Creation-time capability only: no policy, retention period, hold or lock.
// Inherited locked version protection must be approved and established before
// the first object; this empty container is deliberately unusable by the provider.
resource container 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: containerName
  properties: {
    publicAccess: 'None'
    immutableStorageWithVersioning: { enabled: true }
  }
}

output accountId string = account.id
output containerId string = container.id
output primaryBlobEndpointReference string = 'https://${accountName}.blob.core.usgovcloudapi.net/'
output provisioningStatus string = 'PROVISIONING_ONLY_NOT_QUALIFIED'
output blockedPrerequisites array = [
  'RECIPROCAL_ACCOUNT_PINS_AND_INDEPENDENT_CUSTODY_UNVERIFIED'
  'NETWORK_REACHABILITY_NOT_CONFIGURED'
  'INHERITED_LOCKED_VERSION_PROTECTION_NOT_ESTABLISHED'
  'EFFECTIVE_CREATE_ONLY_RIGHTS_NOT_QUALIFIED'
  'GOVERNMENT_API_AND_TRANSPORT_BEHAVIOR_NOT_QUALIFIED'
  'AF3_AND_CLEAN_FINAL_GENESIS_NOT_COMPLETED'
]
