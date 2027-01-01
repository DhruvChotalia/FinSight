// Container Apps environment for the hosted demo. Consumption plan only: no fixed cost.
// No Log Analytics workspace, so logs can only be watched live (az containerapp logs show).

param location string = resourceGroup().location
param environmentName string = 'finsight-aca-env'

resource acaEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: environmentName
  location: location
  properties: {}
}

output environmentId string = acaEnvironment.id
