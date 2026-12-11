targetScope = 'resourceGroup'

@description('Reference deployment for a NEW Azure Government MVP. Not an update template for the existing pilot.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param location string = 'usgovvirginia'

@description('Registry region. Keep the existing value when moving app compute after a capacity failure.')
@allowed(['usgovvirginia', 'usgovarizona', 'usgovtexas'])
param registryLocation string = location

@minLength(5)
@maxLength(50)
param registryName string

@minLength(2)
@maxLength(60)
param appName string

param planName string = '${appName}-plan'
param tenantId string = tenant().tenantId
param apiClientId string
param webClientId string

@minLength(1)
@description('Approved delegated clients, including the dedicated SPA. Not user entitlements.')
param allowedClientIds array

@secure()
@description('Mapping of tenant-local user object IDs to synthetic program ID arrays. Supply privately.')
param programPolicies object

param sqlServer string
param sqlDatabase string
param sqlSchema string = 'dbo'
param projectEndpoint string
param agentName string = 'quartermaster-program-exposure'

@description('Explicit compatible prompt-agent version created in the customer project.')
param agentVersion string

@description('Optional separately created question-planner version. Empty keeps legacy question mode.')
param assistedAgentVersion string = ''

@description('Visible demo snapshot default for assisted questions; not a current operational date.')
param defaultSnapshot string = '2026-12-01'

@description('Default-off synthetic identity probe only. Requires separately approved Government Key Vault setup; does not enable exploration chat.')
param delegatedProbeEnabled bool = false
param delegatedApiClientId string = ''
param delegatedAllowedClientIds array = []

@description('Required delegated SQL identity for /ask. Managed identity is never used for Fabric retrieval.')
@allowed([true])
param delegatedChatEnabled bool = true
param delegatedChatApiClientId string = ''

@secure()
@description('Private object with allowedUserIds array for the delegated probe, separate from demo program policies.')
param delegatedProbeAccess object = {}

@description('Version-pinned https://<vault>.vault.usgovcloudapi.net/secrets/<name>/<version>. No key material.')
@minLength(1)
param delegatedCertificateSecretUrl string

@description('Approved IPv4/IPv6 CIDR for SCM and, when restrictWebsiteToClientCidr=true, website access.')
param allowedClientCidr string

@description('Keep website IP filtering unless public sign-in page access is explicitly approved. SCM always remains CIDR-restricted; API authentication and user entitlements are unchanged.')
param restrictWebsiteToClientCidr bool = true

@description('Repository and immutable digest, e.g. quartermaster-api@sha256:<64 hex characters>. Must exist before starting.')
param imageReference string

@description('Bootstrap disabled, build/push the image, grant backend access, then redeploy with startApp=true.')
param startApp bool = false
param materialReadinessEnabled bool = false

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: registryName
  location: registryLocation
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  kind: 'linux'
  sku: { name: 'B1', tier: 'Basic', capacity: 1 }
  properties: { reserved: true }
}

resource app 'Microsoft.Web/sites@2023-12-01' = {
  name: appName
  location: location
  kind: 'app,linux,container'
  identity: { type: 'SystemAssigned' }
  properties: {
    enabled: startApp
    serverFarmId: plan.id
    httpsOnly: true
    clientAffinityEnabled: false
    siteConfig: {
      linuxFxVersion: 'DOCKER|${registry.properties.loginServer}/${imageReference}'
      acrUseManagedIdentityCreds: true
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      scmMinTlsVersion: '1.2'
      http20Enabled: true
      ipSecurityRestrictionsDefaultAction: restrictWebsiteToClientCidr ? 'Deny' : 'Allow'
      scmIpSecurityRestrictionsDefaultAction: 'Deny'
      scmIpSecurityRestrictionsUseMain: false
      scmIpSecurityRestrictions: [{
        name: 'ApprovedDeploymentClients'
        ipAddress: allowedClientCidr
        action: 'Allow'
        priority: 100
      }]
      ipSecurityRestrictions: [{
        name: 'ApprovedDemoClients'
        ipAddress: allowedClientCidr
        action: 'Allow'
        priority: 100
      }]
      appSettings: concat([
        { name: 'WEBSITES_PORT', value: '8000' }
        { name: 'WEBSITES_ENABLE_APP_SERVICE_STORAGE', value: 'false' }
        { name: 'AZURE_GOV_TENANT_ID', value: tenantId }
        { name: 'QUARTERMASTER_API_CLIENT_ID', value: apiClientId }
        { name: 'QUARTERMASTER_WEB_CLIENT_ID', value: webClientId }
        { name: 'QUARTERMASTER_ALLOWED_CLIENT_IDS', value: string(allowedClientIds) }
        { name: 'QUARTERMASTER_PROGRAM_POLICIES', value: string(programPolicies) }
        { name: 'QUARTERMASTER_SQL_SERVER', value: sqlServer }
        { name: 'QUARTERMASTER_SQL_DATABASE', value: sqlDatabase }
        { name: 'QUARTERMASTER_SQL_SCHEMA', value: sqlSchema }
        { name: 'QUARTERMASTER_PROJECT_ENDPOINT', value: projectEndpoint }
        { name: 'QUARTERMASTER_AGENT_NAME', value: agentName }
        { name: 'QUARTERMASTER_AGENT_VERSION', value: agentVersion }
        { name: 'QUARTERMASTER_MATERIAL_READINESS_ENABLED', value: toLower(string(materialReadinessEnabled)) }
        { name: 'QUARTERMASTER_DELEGATED_PROBE_ENABLED', value: toLower(string(delegatedProbeEnabled)) }
        { name: 'QUARTERMASTER_DELEGATED_CHAT_ENABLED', value: toLower(string(delegatedChatEnabled)) }
      ], empty(assistedAgentVersion) ? [] : [
        { name: 'QUARTERMASTER_ASSISTED_AGENT_VERSION', value: assistedAgentVersion }
        { name: 'QUARTERMASTER_DEFAULT_SNAPSHOT', value: defaultSnapshot }
      ], !delegatedProbeEnabled ? [] : [
        { name: 'QUARTERMASTER_DELEGATED_API_CLIENT_ID', value: delegatedApiClientId }
        { name: 'QUARTERMASTER_DELEGATED_ALLOWED_CLIENT_IDS', value: string(delegatedAllowedClientIds) }
        { name: 'QUARTERMASTER_DELEGATED_ALLOWED_USER_IDS', value: string(delegatedProbeAccess.allowedUserIds) }
      ], !delegatedChatEnabled ? [] : [
        { name: 'QUARTERMASTER_DELEGATED_CHAT_API_CLIENT_ID', value: empty(delegatedChatApiClientId) ? apiClientId : delegatedChatApiClientId }
      ], !(delegatedProbeEnabled || delegatedChatEnabled) ? [] : [
        { name: 'QUARTERMASTER_DELEGATED_CERTIFICATE_SECRET_URL', value: delegatedCertificateSecretUrl }
      ])
    }
  }
}

resource pullRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, app.id, 'AcrPull')
  scope: registry
  properties: {
    principalId: app.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  }
}

resource ftpPolicy 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2023-12-01' = {
  parent: app
  name: 'ftp'
  properties: { allow: false }
}

resource scmPolicy 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2023-12-01' = {
  parent: app
  name: 'scm'
  properties: { allow: false }
}

output appUrl string = 'https://${app.properties.defaultHostName}'
output registryLoginServer string = registry.properties.loginServer
output runtimePrincipalId string = app.identity.principalId
