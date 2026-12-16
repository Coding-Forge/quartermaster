targetScope = 'resourceGroup'

@export()
@sealed()
type galleryIdentifierSettings = {
  @minLength(1)
  @maxLength(128)
  publisher: string
  @minLength(1)
  @maxLength(128)
  offer: string
  @minLength(1)
  @maxLength(128)
  sku: string
}

@minLength(1)
@maxLength(2048)
param deploymentScopeRef string
@minLength(6)
@maxLength(64)
param location string
@minLength(1)
@maxLength(80)
param stagingDiskName string
@minLength(1)
@maxLength(80)
param galleryName string
@minLength(1)
@maxLength(80)
param imageDefinitionName string
@allowed(['24.04.202612110'])
param sourceImageVersion string
param galleryIdentifier galleryIdentifierSettings

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

func diskNameValid(value string) bool => length(value) >= 1 && length(value) <= 80 && asciiSubset(value, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-') && asciiSubset(take(value, 1), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') && asciiSubset(last(value), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_')

func galleryNameValid(value string) bool => length(value) >= 1 && length(value) <= 80 && asciiSubset(value, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-') && asciiSubset(take(value, 1), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') && asciiSubset(last(value), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')

func identifierFieldValid(value string) bool => length(value) >= 1 && length(value) <= 128 && asciiSubset(value, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-')

var declaredScope = resourceGroup().id
var namesValid = !contains([
  length(location) >= 6
  length(location) <= 64
  startsWith(location, 'usgov') || startsWith(location, 'usdod')
  asciiSubset(location, 'abcdefghijklmnopqrstuvwxyz0123456789')
  diskNameValid(stagingDiskName)
  galleryNameValid(galleryName)
  galleryNameValid(imageDefinitionName)
], false)
var identifierValid = !contains([
  identifierFieldValid(galleryIdentifier.publisher)
  identifierFieldValid(galleryIdentifier.offer)
  identifierFieldValid(galleryIdentifier.sku)
], false)

// Array membership keeps these exact bindings case-sensitive in emitted ARM.
module validation './witness-image-require-valid.bicep' = {
  name: 'authority-witness-image-constraints-${uniqueString(deployment().name)}'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name))
    scopeValid: any(length(deploymentScopeRef) >= 1 && length(deploymentScopeRef) <= 2048 && contains([declaredScope], deploymentScopeRef))
    namesValid: any(namesValid)
    sourceImageValid: any(contains(['24.04.202612110'], sourceImageVersion))
    identifierValid: any(identifierValid)
  }
}

resource stagingDisk 'Microsoft.Compute/disks@2023-10-02' = {
  name: stagingDiskName
  location: location
  sku: { name: 'Standard_LRS' }
  properties: {
    creationData: {
      createOption: 'FromImage'
      imageReference: {
        id: '${subscription().id}/providers/Microsoft.Compute/locations/${location}/publishers/Canonical/artifacttypes/vmimage/offers/ubuntu-24_04-lts/skus/server/versions/24.04.202612110'
      }
    }
    networkAccessPolicy: 'DenyAll'
    publicNetworkAccess: 'Disabled'
  }
  dependsOn: [validation]
}

resource gallery 'Microsoft.Compute/galleries@2023-07-03' = {
  name: galleryName
  location: location
  properties: {}
  dependsOn: [validation]
}

resource definition 'Microsoft.Compute/galleries/images@2023-07-03' = {
  parent: gallery
  name: imageDefinitionName
  location: location
  properties: {
    identifier: galleryIdentifier
    osType: 'Linux'
    osState: 'Generalized'
    architecture: 'x64'
    hyperVGeneration: 'V2'
    features: [
      {
        name: 'SecurityType'
        value: 'TrustedLaunchSupported'
      }
    ]
  }
}

resource version 'Microsoft.Compute/galleries/images/versions@2023-07-03' = {
  parent: definition
  name: '0.1.0'
  location: location
  properties: {
    storageProfile: {
      osDiskImage: {
        source: { id: stagingDisk.id }
      }
    }
    publishingProfile: {
      replicationMode: 'Full'
      excludeFromLatest: true
      targetRegions: [
        {
          name: location
          regionalReplicaCount: 1
          storageAccountType: 'Standard_LRS'
        }
      ]
    }
  }
}

output resourceGroupId string = declaredScope
output stagingDiskId string = stagingDisk.id
output galleryId string = gallery.id
output imageDefinitionId string = definition.id
output imageVersionId string = version.id
output provisioningStatus string = 'DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED'
