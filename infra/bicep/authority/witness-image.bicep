targetScope = 'subscription'

import { galleryIdentifierSettings } from './modules/witness-image.bicep'

@minLength(1)
@maxLength(2048)
param deploymentScopeRef string
@minLength(1)
@maxLength(90)
param resourceGroupName string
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

var declaredScope = subscription().id
var namesValid = !contains([
  length(resourceGroupName) >= 1
  length(resourceGroupName) <= 90
  asciiSubset(resourceGroupName, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._()-')
  !endsWith(resourceGroupName, '.')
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
module validation './modules/witness-image-subscription-require-valid.bicep' = {
  name: 'authority-witness-image-subscription-constraints-${uniqueString(deployment().name)}'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name))
    scopeValid: any(length(deploymentScopeRef) >= 1 && length(deploymentScopeRef) <= 2048 && contains([declaredScope], deploymentScopeRef))
    namesValid: any(namesValid)
    sourceImageValid: any(contains(['24.04.202612110'], sourceImageVersion))
    identifierValid: any(identifierValid)
  }
}

resource candidateResourceGroup 'Microsoft.Resources/resourceGroups@2022-09-01' = {
  name: resourceGroupName
  location: location
  dependsOn: [validation]
}

module candidateImage './modules/witness-image.bicep' = {
  name: 'authority-witness-image-${uniqueString(deployment().name)}'
  scope: candidateResourceGroup
  params: {
    deploymentScopeRef: '${declaredScope}/resourceGroups/${resourceGroupName}'
    location: location
    stagingDiskName: stagingDiskName
    galleryName: galleryName
    imageDefinitionName: imageDefinitionName
    sourceImageVersion: sourceImageVersion
    galleryIdentifier: galleryIdentifier
  }
}

output resourceGroupId string = candidateResourceGroup.id
output stagingDiskId string = candidateImage.outputs.stagingDiskId
output galleryId string = candidateImage.outputs.galleryId
output imageDefinitionId string = candidateImage.outputs.imageDefinitionId
output imageVersionId string = candidateImage.outputs.imageVersionId
output provisioningStatus string = 'DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED'
