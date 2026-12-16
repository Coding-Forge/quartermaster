targetScope = 'subscription'

@description('Exact approved subscription ID for NEW pilot-only RG/ACR resources. The owner must verify non-adoption separately.')
@minLength(1)
@maxLength(2048)
param deploymentScopeRef string

@description('Explicit approved subscription deployment-record location; must match the actual deployment location.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param deploymentLocation string

@minLength(1)
@maxLength(90)
param resourceGroupName string

@description('Explicit approved location for the new pilot RG and dedicated registry; not regional support qualification.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string

@minLength(5)
@maxLength(50)
param registryName string

func asciiSubset(value string, characters string) bool => empty(filter(range(0, length(value)), i => !contains(characters, substring(value, i, 1))))

var namesValid = !contains([
  asciiSubset(resourceGroupName, 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._()-')
  !endsWith(resourceGroupName, '.')
  asciiSubset(registryName, 'abcdefghijklmnopqrstuvwxyz0123456789')
], false)
var locationsValid = !contains([
  contains(['usgovvirginia', 'usgovarizona', 'usgovtexas'], deploymentLocation)
  contains(['usgovvirginia', 'usgovarizona', 'usgovtexas'], location)
  contains([deploymentLocation], deployment().location)
], false)

module validation './modules/bootstrap-require-valid.bicep' = {
  name: 'ontology-pilot-bootstrap-input-constraints'
  scope: subscription()
  params: {
    governmentCloud: any(contains(['AzureUSGovernment'], environment().name))
    scopeValid: any(contains([subscription().id], deploymentScopeRef))
    namesValid: any(namesValid)
    locationsValid: any(locationsValid)
  }
}

resource pilotResourceGroup 'Microsoft.Resources/resourceGroups@2022-09-01' = {
  name: resourceGroupName
  location: location
  dependsOn: [validation]
}

module registry './modules/registry-bootstrap.bicep' = {
  name: 'ontology-pilot-registry-bootstrap'
  scope: pilotResourceGroup
  params: {
    deploymentScopeRef: pilotResourceGroup.id
    location: location
    registryName: registryName
  }
}

output resourceGroupId string = pilotResourceGroup.id
output registryId string = registry.outputs.registryId
output registryLoginServer string = registry.outputs.registryLoginServer
