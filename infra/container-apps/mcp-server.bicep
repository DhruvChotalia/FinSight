// The FinSight MCP server and the three services its tools call, as one Container App.
// Containers in one app share localhost, so only the MCP server is reachable from outside.
//
// Cost: 1 vCPU and 2 GiB while running, nothing while idle. Azure's monthly free grant
// (180,000 vCPU-seconds and 360,000 GiB-seconds) covers 50 hours of that.

param location string = resourceGroup().location
param environmentId string
@description('Public images, for example ghcr.io/<owner>')
param imagePrefix string
param imageTag string
param neo4jUri string
param neo4jUser string = 'neo4j'
@secure()
param neo4jPassword string
@secure()
param geminiApiKey string
@secure()
@minLength(32)
param mcpApiKey string

var small = {
  cpu: json('0.25')
  memory: '0.5Gi'
}
// Calls wait until every container answers, so a cold start cannot fail half-ready
func readyOn(port int) object[] => [
  {
    type: 'Readiness'
    httpGet: { path: '/health', port: port }
    periodSeconds: 3
    failureThreshold: 40
  }
]
var neo4j = [
  { name: 'NEO4J_URI', value: neo4jUri }
  { name: 'NEO4J_USER', value: neo4jUser }
  { name: 'NEO4J_PASSWORD', secretRef: 'neo4j-password' }
]
var gemini = { name: 'GEMINI_API_KEY', secretRef: 'gemini-api-key' }

resource mcpServer 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'finsight-mcp-server'
  location: location
  properties: {
    managedEnvironmentId: environmentId
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8005
        allowInsecure: false
      }
      secrets: [
        { name: 'neo4j-password', value: neo4jPassword }
        { name: 'gemini-api-key', value: geminiApiKey }
        { name: 'mcp-api-key', value: mcpApiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'mcp-server'
          image: '${imagePrefix}/finsight-agent-orchestrator:${imageTag}'
          command: ['python', 'mcp_runner.py']
          resources: small
          probes: readyOn(8005)
          env: [
            { name: 'MCP_TRANSPORT', value: 'http' }
            { name: 'MCP_API_KEY', secretRef: 'mcp-api-key' }
            { name: 'GRAPH_SERVICE_URL', value: 'http://localhost:8002' }
            { name: 'RETRIEVAL_SERVICE_URL', value: 'http://localhost:8003' }
            { name: 'LLM_ENGINE_URL', value: 'http://localhost:8004' }
          ]
        }
        {
          name: 'knowledge-graph'
          image: '${imagePrefix}/finsight-knowledge-graph:${imageTag}'
          resources: small
          probes: readyOn(8002)
          env: neo4j
        }
        {
          name: 'retrieval'
          image: '${imagePrefix}/finsight-retrieval:${imageTag}'
          resources: small
          probes: readyOn(8003)
          env: concat(neo4j, [
            gemini
            { name: 'SEARCH_PROVIDER', value: 'neo4j' }
            { name: 'EMBEDDING_PROVIDER', value: 'gemini' }
          ])
        }
        {
          name: 'llm-engine'
          image: '${imagePrefix}/finsight-llm-engine:${imageTag}'
          resources: small
          probes: readyOn(8004)
          env: [
            gemini
            { name: 'LLM_PROVIDER', value: 'gemini' }
            { name: 'RETRIEVAL_SERVICE_URL', value: 'http://localhost:8003' }
          ]
        }
      ]
      scale: {
        minReplicas: 0   // shuts down when idle, which keeps it free
        maxReplicas: 1   // a busy day cannot multiply the cost
      }
    }
  }
}

output mcpUrl string = 'https://${mcpServer.properties.configuration.ingress.fqdn}/mcp/'
