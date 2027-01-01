// Container Apps environment for the hosted demo. Only the Consumption profile, so no fixed cost.
// No Log Analytics workspace, so logs can only be watched live (az containerapp logs show).

param location string = resourceGroup().location
param environmentName string = 'finsight-aca-env'

resource acaEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: environmentName
  location: location
  properties: {
    // Azure may otherwise create an "express" environment, which allows one container per app
    environmentMode: 'WorkloadProfiles'
    workloadProfiles: [
      { name: 'Consumption', workloadProfileType: 'Consumption' }
    ]
  }
}

output environmentId string = acaEnvironment.id
