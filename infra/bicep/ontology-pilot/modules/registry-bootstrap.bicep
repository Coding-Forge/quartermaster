targetScope = 'resourceGroup'

@description('Exact approved pilot resource-group ID created by the subscription bootstrap.')
@minLength(1)
@maxLength(2048)
param deploymentScopeRef string

@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@minLength(5)
@maxLength(50)
param registryName string

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

module validation './require-valid.bicep' = {
  name: 'ontology-pilot-registry-input-constraints'
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name) && contains(['usgovvirginia', 'usgovarizona', 'usgovtexas'], location))
    scopeValid: any(contains([resourceGroup().id], deploymentScopeRef))
    namesValid: any(asciiSubset(registryName, 'abcdefghijklmnopqrstuvwxyz0123456789'))
    imageValid: true
    ingressValid: true
    configurationValid: true
    startupValid: true
  }
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: registryName
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
  dependsOn: [validation]
}

output registryId string = registry.id
output registryLoginServer string = '${registryName}.azurecr.us'
