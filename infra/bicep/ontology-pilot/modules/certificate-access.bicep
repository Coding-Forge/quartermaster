targetScope = 'resourceGroup'

@minLength(1)
@maxLength(2048)
param deploymentScopeRef string

@description('Explicit owner-approved RBAC stage only. Direct invocation is default off too.')
param provisionCertificateReadAssignment bool = false

@minLength(2)
@maxLength(60)
param appName string

@minLength(36)
@maxLength(36)
param principalId string

@minLength(3)
@maxLength(24)
param certificateVaultName string

@minLength(1)
@maxLength(127)
param certificateSecretName string

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

func labelValid(value string) bool => asciiSubset(value, 'abcdefghijklmnopqrstuvwxyz0123456789-') && !startsWith(value, '-') && !endsWith(value, '-') && !contains(value, '--')

func guidValid(value string) bool => length(split(value, '-')) == 5 ? (length(value) == 36 && asciiSubset(value, '0123456789abcdef-') && length(split(value, '-')[0]) == 8 && length(split(value, '-')[1]) == 4 && length(split(value, '-')[2]) == 4 && length(split(value, '-')[3]) == 4 && length(split(value, '-')[4]) == 12) : false

var namesValid = !contains([
  labelValid(appName)
  labelValid(certificateVaultName)
  asciiSubset(take(certificateVaultName, 1), 'abcdefghijklmnopqrstuvwxyz')
  asciiSubset(certificateSecretName, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-')
], false)

module validation './require-valid.bicep' = {
  name: 'ontology-pilot-certificate-access-constraints'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name))
    scopeValid: any(contains([resourceGroup().id], deploymentScopeRef))
    namesValid: any(namesValid)
    imageValid: true
    ingressValid: true
    configurationValid: any(guidValid(principalId))
    startupValid: true
  }
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: certificateVaultName
}

resource certificateSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' existing = {
  parent: vault
  name: certificateSecretName
}

// RBAC cannot isolate a secret version. Runtime pins one version; access spans this name.
resource certificateReadRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = if (provisionCertificateReadAssignment) {
  name: guid(resourceGroup().id, appName, certificateVaultName, certificateSecretName, 'pilot-get-secret')
  properties: {
    roleName: '${appName}-${uniqueString(certificateVaultName, certificateSecretName)}-get-secret'
    description: 'Read one explicitly scoped pilot certificate secret; no list, metadata, write, key or SQL authority.'
    type: 'CustomRole'
    permissions: [{
      actions: []
      notActions: []
      dataActions: ['Microsoft.KeyVault/vaults/secrets/getSecret/action']
      notDataActions: []
    }]
    assignableScopes: [resourceGroup().id]
  }
  dependsOn: [validation]
}

resource certificateRead 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (provisionCertificateReadAssignment) {
  name: guid(certificateSecret.id, principalId, certificateReadRole!.id)
  scope: certificateSecret
  properties: {
    principalId: principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: certificateReadRole!.id
  }
}
