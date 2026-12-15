targetScope = 'resourceGroup'

@minLength(3)
@maxLength(24)
param accountName string

@minLength(3)
@maxLength(63)
param containerName string

@minLength(3)
@maxLength(24)
param peerLedgerAccountName string

@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@allowed(['Standard_LRS', 'Standard_ZRS'])
param storageSkuName string

module head './modules/head.bicep' = {
  name: 'authority-head-${uniqueString(deployment().name)}'
  params: {
    accountName: accountName
    containerName: containerName
    peerLedgerAccountName: peerLedgerAccountName
    location: location
    storageSkuName: storageSkuName
  }
}

output accountId string = head.outputs.accountId
output containerId string = head.outputs.containerId
output primaryBlobEndpointReference string = head.outputs.primaryBlobEndpointReference
output provisioningStatus string = head.outputs.provisioningStatus
output blockedPrerequisites array = head.outputs.blockedPrerequisites
