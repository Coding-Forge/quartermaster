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

@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@allowed(['B1', 'B2', 'B3', 'S1', 'S2', 'S3', 'P1v2', 'P2v2', 'P3v2', 'P0v3', 'P1v3', 'P2v3', 'P3v3'])
param planSkuName string

@allowed(['Basic', 'Standard', 'PremiumV2', 'PremiumV3'])
param planSkuTier string

@description('Optional public references only. Omit or set null to leave key selection explicitly blocked.')
param keySelection keyReference?

module witness './modules/witness.bicep' = {
  name: 'authority-witness-${uniqueString(deployment().name)}'
  params: {
    appName: appName
    planName: planName
    location: location
    planSkuName: planSkuName
    planSkuTier: planSkuTier
    keySelection: keySelection
  }
}

output appId string = witness.outputs.appId
output planId string = witness.outputs.planId
output primarySiteEndpointReference string = witness.outputs.primarySiteEndpointReference
output selectedKeyReference object = witness.outputs.selectedKeyReference
output keySelectionStatus string = witness.outputs.keySelectionStatus
output provisioningStatus string = witness.outputs.provisioningStatus
output blockedPrerequisites array = witness.outputs.blockedPrerequisites
