targetScope = 'resourceGroup'

@description('Exact owner-approved existing site name; never inferred from the pilot.')
param appName string

@secure()
@description('Complete reviewed writable web configuration, including the immutable managed image and fixed startup command. No runtime GET/list merge.')
param webConfiguration object

@secure()
@description('Complete reviewed application-settings replacement; managed enablement must be false.')
param appSettings object

resource app 'Microsoft.Web/sites@2023-12-01' existing = {
  name: appName
}

// The operator independently verifies Stopped immediately before and after the
// update under exclusive maintenance. Neither enabled nor state is written.
resource settings 'Microsoft.Web/sites/config@2023-12-01' = {
  parent: app
  name: 'appsettings'
  properties: union(appSettings, {
    ONTOLOGY_MANAGED_ENABLED: 'false'
  })
}

resource web 'Microsoft.Web/sites/config@2023-12-01' = {
  parent: app
  name: 'web'
  properties: webConfiguration
  dependsOn: [
    settings
  ]
}
