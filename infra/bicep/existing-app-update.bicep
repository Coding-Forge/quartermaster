targetScope = 'resourceGroup'

@secure()
@description('Complete reviewed writable web configuration from the offline preparation helper. No runtime GET/list merge.')
param webConfiguration object

@secure()
@description('Complete reviewed application-settings replacement from the offline preparation helper, including every retained setting.')
param appSettings object

resource app 'Microsoft.Web/sites@2023-12-01' existing = {
  name: 'quartermaster-validation-c1cf2c'
}

resource settings 'Microsoft.Web/sites/config@2023-12-01' = {
  parent: app
  name: 'appsettings'
  properties: appSettings
}

resource web 'Microsoft.Web/sites/config@2023-12-01' = {
  parent: app
  name: 'web'
  properties: webConfiguration
  dependsOn: [
    settings
  ]
}
