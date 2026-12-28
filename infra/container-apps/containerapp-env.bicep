// Azure Container Apps Environment + Log Analytics Workspace
// Deployed alongside AKS for lightweight, event-driven workloads

param location string = resourceGroup().location
param environmentName string = 'finsight-aca-env'
param logAnalyticsWorkspaceName string = 'finsight-logs'

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: logAnalyticsWorkspaceName
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

resource acaEnvironment 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: environmentName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

output environmentId string = acaEnvironment.id
output environmentName string = acaEnvironment.name
