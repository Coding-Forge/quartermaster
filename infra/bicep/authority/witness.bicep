targetScope = 'resourceGroup'

import { osDiskSettings, stateDiskSettings } from './modules/witness.bicep'

@minLength(1)
@maxLength(2048)
param deploymentScopeRef string
@minLength(1)
@maxLength(256)
param custodyReviewRef string
@minLength(1)
@maxLength(64)
param location string
@minLength(1)
@maxLength(64)
param vmName string
@minLength(1)
@maxLength(80)
param nicName string
@minLength(1)
@maxLength(80)
param nsgName string
@minLength(1)
@maxLength(80)
param osDiskName string
@minLength(1)
@maxLength(2048)
param linuxImageVersionRef string
@allowed(['Generalized'])
param imageOsState string
@minLength(1)
@maxLength(256)
param nativeProfileReviewRef string
@minLength(10)
@maxLength(80)
param vmSize string
param osDiskProfile osDiskSettings
@minLength(1)
@maxLength(32)
param adminUsername string
@minLength(1)
@maxLength(1024)
param adminSshPublicKey string
@minLength(1)
@maxLength(63)
param computerName string
@minLength(1)
@maxLength(256)
param administrationReviewRef string
@allowed(['Dedicated', 'Reference'])
param networkMode string
@maxLength(2048)
param networkRef string?
@maxLength(2048)
param subnetRef string?
@maxLength(64)
param networkName string?
@maxLength(80)
param subnetName string?
@maxLength(18)
param addressSpace string?
@maxLength(18)
param subnetPrefix string?
@allowed(['Dynamic', 'Static'])
param privateAddressMode string
@maxLength(15)
param privateAddress string?
@minLength(1)
@maxLength(256)
param denialPolicyReviewRef string
@minLength(1)
@maxLength(256)
param managementPathReviewRef string
@minLength(1)
@maxLength(256)
param egressDependencyReviewRef string
@allowed(['NewBlank', 'ExistingReference'])
param stateAttachmentMode string
@maxLength(2048)
param stateDiskRef string?
@maxLength(80)
param stateDiskName string?
param stateDiskProfile stateDiskSettings
@minValue(0)
@maxValue(63)
param stateLun int
@minLength(1)
@maxLength(256)
param protectedMountHandoffRef string
@minLength(1)
@maxLength(256)
param dnsTlsApprovalRef string
@minLength(1)
@maxLength(256)
param externalDependencyReviewRef string

module witness './modules/witness.bicep' = {
  name: 'authority-witness-${uniqueString(deployment().name)}'
  params: {
    deploymentScopeRef: deploymentScopeRef
    custodyReviewRef: custodyReviewRef
    location: location
    vmName: vmName
    nicName: nicName
    nsgName: nsgName
    osDiskName: osDiskName
    linuxImageVersionRef: linuxImageVersionRef
    imageOsState: imageOsState
    nativeProfileReviewRef: nativeProfileReviewRef
    vmSize: vmSize
    osDiskProfile: osDiskProfile
    adminUsername: adminUsername
    adminSshPublicKey: adminSshPublicKey
    computerName: computerName
    administrationReviewRef: administrationReviewRef
    networkMode: networkMode
    networkRef: networkRef
    subnetRef: subnetRef
    networkName: networkName
    subnetName: subnetName
    addressSpace: addressSpace
    subnetPrefix: subnetPrefix
    privateAddressMode: privateAddressMode
    privateAddress: privateAddress
    denialPolicyReviewRef: denialPolicyReviewRef
    managementPathReviewRef: managementPathReviewRef
    egressDependencyReviewRef: egressDependencyReviewRef
    stateAttachmentMode: stateAttachmentMode
    stateDiskRef: stateDiskRef
    stateDiskName: stateDiskName
    stateDiskProfile: stateDiskProfile
    stateLun: stateLun
    protectedMountHandoffRef: protectedMountHandoffRef
    dnsTlsApprovalRef: dnsTlsApprovalRef
    externalDependencyReviewRef: externalDependencyReviewRef
  }
}

output vmId string = witness.outputs.vmId
output nicId string = witness.outputs.nicId
output nsgId string = witness.outputs.nsgId
output osDiskId string = witness.outputs.osDiskId
output stateDiskId string = witness.outputs.stateDiskId
output provisioningStatus string = witness.outputs.provisioningStatus
output blockedPrerequisites array = witness.outputs.blockedPrerequisites
