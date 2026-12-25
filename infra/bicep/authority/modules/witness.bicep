targetScope = 'resourceGroup'

@export()
@sealed()
type osDiskSettings = {
  @minValue(1)
  @maxValue(4095)
  diskSizeGB: int
  storageAccountType: 'Standard_LRS' | 'StandardSSD_LRS' | 'Premium_LRS'
  caching: 'None' | 'ReadOnly' | 'ReadWrite'
  deleteOption: 'Delete' | 'Detach'
}

@export()
@sealed()
type stateDiskSettings = {
  @minValue(1)
  @maxValue(32767)
  diskSizeGB: int
  storageAccountType: 'Standard_LRS' | 'StandardSSD_LRS' | 'Premium_LRS'
  caching: 'None' | 'ReadOnly' | 'ReadWrite'
  deleteOption: 'Detach'
}

@minLength(1)
@maxLength(2048)
param deploymentScopeRef string
@minLength(1)
@maxLength(256)
param custodyReviewRef string
@description('Explicit Government placement declaration, not regional feature qualification.')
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

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

func resourceNameValid(value string, limit int) bool => length(value) >= 1 && length(value) <= limit && asciiSubset(value, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.') && asciiSubset(take(value, 1), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') && asciiSubset(last(value), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_')

func reviewReferenceValid(value string) bool => length(value) >= 1 && length(value) <= 256 && asciiSubset(take(value, 1), 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') && asciiSubset(value, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:/-')

func canonicalUnsigned(value string, limit int) bool => (length(value) >= 1 && length(value) <= 10 && asciiSubset(value, '0123456789')) ? (string(int(value)) == value && int(value) <= limit) : false

func ipv4Valid(value string) bool => length(split(value, '.')) == 4 ? empty(filter(split(value, '.'), octet => !canonicalUnsigned(octet, 255))) : false

func ipv4Number(value string) int => ipv4Valid(value) ? int(split(value, '.')[0]) * 16777216 + int(split(value, '.')[1]) * 65536 + int(split(value, '.')[2]) * 256 + int(split(value, '.')[3]) : -1

func privateIpv4(value string) bool => ipv4Valid(value) && ((ipv4Number(value) >= 167772160 && ipv4Number(value) <= 184549375) || (ipv4Number(value) >= 2886729728 && ipv4Number(value) <= 2887778303) || (ipv4Number(value) >= 3232235520 && ipv4Number(value) <= 3232301055))

func cidrBlockSize(prefix int) int => [4294967296, 2147483648, 1073741824, 536870912, 268435456, 134217728, 67108864, 33554432, 16777216, 8388608, 4194304, 2097152, 1048576, 524288, 262144, 131072, 65536, 32768, 16384, 8192, 4096, 2048, 1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1][prefix]

func cidrValid(value string) bool => length(split(value, '/')) == 2 ? (ipv4Valid(split(value, '/')[0]) && canonicalUnsigned(split(value, '/')[1], 29) ? int(split(value, '/')[1]) >= 8 && ipv4Number(split(value, '/')[0]) % cidrBlockSize(int(split(value, '/')[1])) == 0 : false) : false

func cidrStart(value string) int => cidrValid(value) ? ipv4Number(split(value, '/')[0]) : -1

func cidrEnd(value string) int => cidrValid(value) ? cidrStart(value) + cidrBlockSize(int(split(value, '/')[1])) - 1 : -1

func privateCidr(value string) bool => cidrValid(value) ? ((cidrStart(value) >= 167772160 && cidrEnd(value) <= 184549375) || (cidrStart(value) >= 2886729728 && cidrEnd(value) <= 2887778303) || (cidrStart(value) >= 3232235520 && cidrEnd(value) <= 3232301055)) : false

func scopedResource(value string, scope string, providerType string, nameLimit int) bool => startsWith(value, '${scope}/providers/${providerType}/') && resourceNameValid(last(split(value, '/')), nameLimit) && value == '${scope}/providers/${providerType}/${last(split(value, '/'))}'

var declaredScope = resourceGroup().id
var imageParts = split(linuxImageVersionRef, '/')
var imageGallery = length(imageParts) == 13 ? imageParts[8] : ''
var imageName = length(imageParts) == 13 ? imageParts[10] : ''
var imageVersion = length(imageParts) == 13 ? imageParts[12] : ''
var versionParts = split(imageVersion, '.')
var exactImageValid = !contains([
  resourceNameValid(imageGallery, 80)
  resourceNameValid(imageName, 80)
  length(versionParts) == 3
  empty(filter(versionParts, part => !canonicalUnsigned(part, 2147483647)))
  linuxImageVersionRef == '${declaredScope}/providers/Microsoft.Compute/galleries/${imageGallery}/images/${imageName}/versions/${imageVersion}'
  imageOsState == 'Generalized'
], false)

var namesValid = !contains([
  resourceNameValid(vmName, 64)
  resourceNameValid(nicName, 80)
  resourceNameValid(nsgName, 80)
  resourceNameValid(osDiskName, 80)
  length(location) >= 1
  length(location) <= 64
  length(location) > 5
  startsWith(location, 'usgov') || startsWith(location, 'usdod')
  asciiSubset(take(location, 1), 'abcdefghijklmnopqrstuvwxyz')
  asciiSubset(location, 'abcdefghijklmnopqrstuvwxyz0123456789')
  take(vmSize, 9) == 'Standard_'
  asciiSubset(vmSize, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')
], false)

var reviewReferences = [
  custodyReviewRef
  nativeProfileReviewRef
  administrationReviewRef
  denialPolicyReviewRef
  managementPathReviewRef
  egressDependencyReviewRef
  protectedMountHandoffRef
  dnsTlsApprovalRef
  externalDependencyReviewRef
]
var reviewsValid = empty(filter(reviewReferences, ref => !reviewReferenceValid(ref)))

var administratorValid = !contains([
  length(adminUsername) >= 1
  length(adminUsername) <= 32
  asciiSubset(take(adminUsername, 1), 'abcdefghijklmnopqrstuvwxyz')
  asciiSubset(adminUsername, 'abcdefghijklmnopqrstuvwxyz0123456789_')
  !contains(['administrator', 'admin', 'user', 'user1', 'test', 'user2', 'test1', 'user3', 'admin1', 'a', 'actuser', 'adm', 'admin2', 'aspnet', 'backup', 'console', 'david', 'guest', 'john', 'owner', 'root', 'server', 'sql', 'support', 'support_388945a0', 'sys', 'test2', 'test3', 'user4', 'user5'], adminUsername)
  length(computerName) >= 1
  length(computerName) <= 63
  asciiSubset(take(computerName, 1), 'abcdefghijklmnopqrstuvwxyz')
  asciiSubset(computerName, 'abcdefghijklmnopqrstuvwxyz0123456789-')
  asciiSubset(last(computerName), 'abcdefghijklmnopqrstuvwxyz0123456789')
], false)

// Fixed RFC 4253 fields consume bytes 0..22: ssh-rsa, e=65537,
// modulus length 385/513, and the required zero sign octet. At sextet 30,
// C/D encodes the remaining sign bits and the modulus's set high bit.
// Exact total lengths exclude trailing fields; final sextets fix RFC 4648 pad bits.
var keyToken = take(adminSshPublicKey, 8) == 'ssh-rsa ' ? skip(adminSshPublicKey, 8) : ''
var base64Alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
var rsa3072Valid = length(keyToken) == 544 ? !contains([
  take(keyToken, 30) == 'AAAAB3NzaC1yc2EAAAADAQABAAABgQ'
  contains('CD', substring(keyToken, 30, 1))
  asciiSubset(take(keyToken, 543), base64Alphabet)
  contains('AEIMQUYcgkosw048', substring(keyToken, 542, 1))
  substring(keyToken, 543, 1) == '='
], false) : false
var rsa4096Valid = length(keyToken) == 716 ? !contains([
  take(keyToken, 30) == 'AAAAB3NzaC1yc2EAAAADAQABAAACAQ'
  contains('CD', substring(keyToken, 30, 1))
  asciiSubset(take(keyToken, 714), base64Alphabet)
  contains('AQgw', substring(keyToken, 713, 1))
  substring(keyToken, 714, 2) == '=='
], false) : false
var sshKeyValid = take(adminSshPublicKey, 8) == 'ssh-rsa ' && length(adminSshPublicKey) <= 1024 && (rsa3072Valid || rsa4096Valid)

var selectedNetwork = networkRef ?? ''
var selectedSubnet = subnetRef ?? ''
var selectedNetworkName = networkName ?? ''
var selectedSubnetName = subnetName ?? ''
var selectedAddressSpace = addressSpace ?? ''
var selectedSubnetPrefix = subnetPrefix ?? ''
var selectedPrivateAddress = privateAddress ?? ''
var dedicatedNetworkValid = !contains([
  networkRef == null
  subnetRef == null
  resourceNameValid(selectedNetworkName, 64)
  resourceNameValid(selectedSubnetName, 80)
  privateCidr(selectedAddressSpace)
  privateCidr(selectedSubnetPrefix)
  cidrStart(selectedSubnetPrefix) >= cidrStart(selectedAddressSpace)
  cidrEnd(selectedSubnetPrefix) <= cidrEnd(selectedAddressSpace)
], false)
var referenceNetworkValid = !contains([
  networkName == null
  subnetName == null
  addressSpace == null
  privateAddressMode == 'Static' ? privateCidr(selectedSubnetPrefix) : subnetPrefix == null
  scopedResource(selectedNetwork, declaredScope, 'Microsoft.Network/virtualNetworks', 64)
  startsWith(selectedSubnet, '${selectedNetwork}/subnets/')
  resourceNameValid(last(split(selectedSubnet, '/')), 80)
  selectedSubnet == '${selectedNetwork}/subnets/${last(split(selectedSubnet, '/'))}'
], false)
var networkValid = networkMode == 'Dedicated' ? dedicatedNetworkValid : referenceNetworkValid
// In reference mode this is a declared prefix, not an observation of the subnet.
// Owners must independently verify its match and the address's availability.
var addressingValid = privateAddressMode == 'Dynamic' ? privateAddress == null : privateIpv4(selectedPrivateAddress) && privateCidr(selectedSubnetPrefix) && ipv4Number(selectedPrivateAddress) >= cidrStart(selectedSubnetPrefix) + 4 && ipv4Number(selectedPrivateAddress) < cidrEnd(selectedSubnetPrefix)

var selectedStateName = stateDiskName ?? ''
var selectedStateRef = stateDiskRef ?? ''
var stateValid = !contains([
  stateAttachmentMode == 'NewBlank' ? stateDiskRef == null && resourceNameValid(selectedStateName, 80) && toLower(selectedStateName) != toLower(osDiskName) : stateDiskName == null && scopedResource(selectedStateRef, declaredScope, 'Microsoft.Compute/disks', 80) && toLower(selectedStateRef) != toLower(resourceId('Microsoft.Compute/disks', osDiskName))
  stateDiskProfile.deleteOption == 'Detach'
  stateLun >= 0
  stateLun <= 63
], false)

module validation './witness-require-valid.bicep' = {
  name: 'authority-witness-constraints-${uniqueString(deployment().name)}'
  params: {
    governmentCloud: any(environment().name == 'AzureUSGovernment')
    scopeValid: any(deploymentScopeRef == declaredScope)
    namesValid: any(namesValid)
    reviewsValid: any(reviewsValid)
    imageValid: any(exactImageValid)
    administratorValid: any(administratorValid)
    sshKeyValid: any(sshKeyValid)
    networkValid: any(networkValid)
    addressingValid: any(addressingValid)
    stateValid: any(stateValid)
  }
}

resource nsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: nsgName
  location: location
  properties: {
    securityRules: [
      {
        name: 'DenyAllInbound'
        properties: {
          priority: 100
          access: 'Deny'
          direction: 'Inbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: '*'
          destinationAddressPrefix: '*'
        }
      }
      {
        name: 'DenyAllOutbound'
        properties: {
          priority: 100
          access: 'Deny'
          direction: 'Outbound'
          protocol: '*'
          sourcePortRange: '*'
          destinationPortRange: '*'
          sourceAddressPrefix: '*'
          destinationAddressPrefix: '*'
        }
      }
    ]
  }
  dependsOn: [validation]
}

resource network 'Microsoft.Network/virtualNetworks@2024-05-01' = if (networkMode == 'Dedicated') {
  name: selectedNetworkName
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [selectedAddressSpace]
    }
    subnets: [
      {
        name: selectedSubnetName
        properties: {
          addressPrefix: selectedSubnetPrefix
          defaultOutboundAccess: false
          networkSecurityGroup: { id: nsg.id }
          privateEndpointNetworkPolicies: 'Enabled'
          privateLinkServiceNetworkPolicies: 'Enabled'
        }
      }
    ]
  }
}

resource nic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: nicName
  location: location
  properties: {
    enableIPForwarding: false
    enableAcceleratedNetworking: false
    networkSecurityGroup: { id: nsg.id }
    ipConfigurations: [
      {
        name: 'private'
        properties: union({
          primary: true
          privateIPAddressVersion: 'IPv4'
          privateIPAllocationMethod: privateAddressMode
          subnet: {
            id: networkMode == 'Dedicated' ? resourceId('Microsoft.Network/virtualNetworks/subnets', selectedNetworkName, selectedSubnetName) : selectedSubnet
          }
        }, privateAddressMode == 'Static' ? { privateIPAddress: selectedPrivateAddress } : {})
      }
    ]
  }
  dependsOn: [network]
}

resource state 'Microsoft.Compute/disks@2023-10-02' = if (stateAttachmentMode == 'NewBlank') {
  name: selectedStateName
  location: location
  sku: { name: stateDiskProfile.storageAccountType }
  properties: {
    creationData: { createOption: 'Empty' }
    diskSizeGB: stateDiskProfile.diskSizeGB
    maxShares: 1
    encryption: { type: 'EncryptionAtRestWithPlatformKey' }
    networkAccessPolicy: 'DenyAll'
    publicNetworkAccess: 'Disabled'
  }
  dependsOn: [validation]
}

var stateAttachmentId = stateAttachmentMode == 'NewBlank' ? resourceId('Microsoft.Compute/disks', selectedStateName) : selectedStateRef

resource vm 'Microsoft.Compute/virtualMachines@2024-03-01' = {
  name: vmName
  location: location
  properties: {
    hardwareProfile: { vmSize: vmSize }
    storageProfile: {
      imageReference: { id: linuxImageVersionRef }
      osDisk: {
        name: osDiskName
        osType: 'Linux'
        createOption: 'FromImage'
        diskSizeGB: osDiskProfile.diskSizeGB
        caching: osDiskProfile.caching
        deleteOption: osDiskProfile.deleteOption
        managedDisk: { storageAccountType: osDiskProfile.storageAccountType }
      }
      dataDisks: [
        {
          lun: stateLun
          createOption: 'Attach'
          caching: stateDiskProfile.caching
          deleteOption: stateDiskProfile.deleteOption
          diskSizeGB: stateDiskProfile.diskSizeGB
          managedDisk: {
            id: stateAttachmentId
            storageAccountType: stateDiskProfile.storageAccountType
          }
        }
      ]
    }
    osProfile: {
      adminUsername: adminUsername
      computerName: computerName
      allowExtensionOperations: false
      linuxConfiguration: {
        disablePasswordAuthentication: true
        provisionVMAgent: false
        ssh: {
          publicKeys: [
            {
              keyData: adminSshPublicKey
              path: '/home/${adminUsername}/.ssh/authorized_keys'
            }
          ]
        }
      }
    }
    networkProfile: {
      networkInterfaces: [
        {
          id: nic.id
          properties: {
            primary: true
            deleteOption: 'Detach'
          }
        }
      ]
    }
    diagnosticsProfile: { bootDiagnostics: { enabled: false } }
  }
  dependsOn: [validation, state]
}

output vmId string = vm.id
output nicId string = nic.id
output nsgId string = nsg.id
output osDiskId string = resourceId('Microsoft.Compute/disks', osDiskName)
output stateDiskId string = stateAttachmentId
output provisioningStatus string = 'DECLARATIVE_VM_SHELL_ONLY_NOT_QUALIFIED'
output blockedPrerequisites array = [
  'GOVERNMENT_EXACT_TARGET_IMAGE_X64_GENERALIZED_NATIVE_AND_SKU_NOT_QUALIFIED'
  'ADMINISTRATION_APPROVAL_KEY_CUSTODY_IMAGE_CONTENTS_AND_HANDOFF_NOT_VERIFIED'
  'NETWORK_REFERENCE_TOPOLOGY_STATIC_ALLOCATION_AND_PLATFORM_CHANNEL_DENIAL_NOT_QUALIFIED'
  'MANAGEMENT_DNS_TLS_AND_DEPENDENCY_PATHS_NOT_QUALIFIED'
  'PROTECTED_MOUNTS_STATE_FILESYSTEM_AND_NON_REWIND_CUSTODY_NOT_QUALIFIED'
  'INDEPENDENT_TIME_EXCLUSION_FENCING_AND_GENESIS_RETENTION_NOT_AVAILABLE'
  'RUNTIME_INSTALLATION_AND_AUTHORITY_LAUNCH_NOT_CONFIGURED'
  'AF3_AND_CLEAN_FINAL_GENESIS_NOT_COMPLETED'
]
