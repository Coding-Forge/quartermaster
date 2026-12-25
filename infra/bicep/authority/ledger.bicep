targetScope = 'resourceGroup'

@minLength(3)
@maxLength(24)
param accountName string

@minLength(3)
@maxLength(63)
param containerName string

@minLength(3)
@maxLength(24)
param peerHeadAccountName string

@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@allowed(['Standard_LRS', 'Standard_ZRS'])
param storageSkuName string

module ledger './modules/ledger.bicep' = {
  name: 'authority-ledger-${uniqueString(deployment().name)}'
  params: {
    accountName: accountName
    containerName: containerName
    peerHeadAccountName: peerHeadAccountName
    location: location
    storageSkuName: storageSkuName
  }
}

output accountId string = ledger.outputs.accountId
output containerId string = ledger.outputs.containerId
output primaryBlobEndpointReference string = ledger.outputs.primaryBlobEndpointReference
output provisioningStatus string = ledger.outputs.provisioningStatus
output blockedPrerequisites array = ledger.outputs.blockedPrerequisites
