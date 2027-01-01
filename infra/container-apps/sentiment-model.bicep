// FinSight's own fine-tuned Llama 3.2 3B as a Container App: a llama.cpp server on CPU.
// It downloads the public 2 GB model file at every start, so no image has to be built or stored.
//
// Cost: 2 vCPU and 4 GiB while running, nothing while idle. Azure's monthly free grant
// (180,000 vCPU-seconds and 360,000 GiB-seconds) covers 25 hours of that, shared with other apps.

param location string = resourceGroup().location
param environmentId string
@secure()
@minLength(32)
param apiKey string

// The server only starts if the file is exactly the one that was tested
var start = '''
set -e
curl -sSfL --retry 5 -o /tmp/model.gguf https://huggingface.co/DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment-GGUF/resolve/main/llama-3.2-3b-finsight-sentiment-Q4_K_M.gguf
echo "0e981716662114bbbee38788dcd506ad9b30cd4b68376846a5ebe2c64fa0c06b  /tmp/model.gguf" | sha256sum -c
exec /app/llama-server -m /tmp/model.gguf --host 0.0.0.0 --port 8080 -c 1024 -np 1 -t 2 --no-ui --no-slots
'''

resource sentimentModel 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'finsight-sentiment-model'
  location: location
  properties: {
    managedEnvironmentId: environmentId
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8080
        allowInsecure: false
      }
      secrets: [
        { name: 'api-key', value: apiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'sentiment-model'
          image: 'ghcr.io/ggml-org/llama.cpp:server-v1.2.0'
          command: ['sh', '-c', start]
          resources: {
            cpu: 2
            memory: '4Gi'
          }
          env: [
            { name: 'LLAMA_API_KEY', secretRef: 'api-key' }
          ]
          probes: [
            {
              type: 'Startup'   // up to 5 minutes for the download
              tcpSocket: { port: 8080 }
              periodSeconds: 10
              failureThreshold: 30
            }
            {
              type: 'Readiness'   // /health only answers 200 once the model is loaded
              httpGet: { path: '/health', port: 8080 }
              periodSeconds: 3
              failureThreshold: 40
            }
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

output modelUrl string = 'https://${sentimentModel.properties.configuration.ingress.fqdn}'
