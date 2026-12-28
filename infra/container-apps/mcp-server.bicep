// Azure Container App — MCP server (stdio transport via HTTP bridge)
// Deployed separately from the REST API container for MCP-only workloads

param location string = resourceGroup().location
param environmentId string
param acrLoginServer string
param acrUsername string
@secure()
param acrPassword string
param imageTag string = 'latest'

resource mcpServerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: 'finsight-mcp-server'
  location: location
  properties: {
    managedEnvironmentId: environmentId
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: acrLoginServer
          username: acrUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        {
          name: 'acr-password'
          value: acrPassword
        }
      ]
      ingress: {
        external: false
        targetPort: 8005
        transport: 'http'
      }
    }
    template: {
      containers: [
        {
          name: 'agent-orchestrator'
          image: '${acrLoginServer}/agent-orchestrator:${imageTag}'
          command: ['python', 'mcp_runner.py']
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            { name: 'GRAPH_SERVICE_URL',      value: 'http://knowledge-graph:8002' }
            { name: 'RETRIEVAL_SERVICE_URL',  value: 'http://retrieval:8003' }
            { name: 'LLM_ENGINE_URL',         value: 'http://llm-engine:8004' }
            { name: 'LOG_LEVEL',              value: 'INFO' }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
        rules: [
          {
            name: 'http-scaling'
            http: {
              metadata: {
                concurrentRequests: '10'
              }
            }
          }
        ]
      }
    }
  }
}

output fqdn string = mcpServerApp.properties.configuration.ingress.fqdn ?? 'not-exposed'
