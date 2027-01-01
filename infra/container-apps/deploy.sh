#!/usr/bin/env bash
# Puts the FinSight MCP server on Azure Container Apps. Run it in Azure Cloud Shell.
#
#   bash deploy.sh <image tag>   the commit whose images the container-apps workflow published
#
# Creates a resource group holding only an environment and one app. The app shuts down when
# idle. To remove everything: az group delete --name finsight-mcp-rg
set -euo pipefail

TAG=${1:?Give the image tag, for example: bash deploy.sh 663819f...}
GROUP=finsight-mcp-rg
LOCATION=${LOCATION:-canadacentral}
IMAGES=ghcr.io/dhruvchotalia
cd "$(dirname "$0")"

echo "Subscription: $(az account show --query name -o tsv)"
read -rp "Neo4j address (neo4j+s://...): " NEO4J_URI
read -rp "Neo4j username: " NEO4J_USER
read -rsp "Neo4j password (hidden): " NEO4J_PASSWORD; echo
read -rsp "Gemini API key (hidden): " GEMINI_API_KEY; echo
for value in "$NEO4J_URI" "$NEO4J_USER" "$NEO4J_PASSWORD" "$GEMINI_API_KEY"; do
  [ -n "$value" ] || { echo "Every value is needed. Nothing was created."; exit 1; }
done
MCP_API_KEY=$(openssl rand -hex 32)

echo "Creating the resource group and environment (a few minutes)..."
az provider register --namespace Microsoft.App --wait
az group create --name "$GROUP" --location "$LOCATION" --output none
ENVIRONMENT_ID=$(az deployment group create --resource-group "$GROUP" --template-file containerapp-env.bicep \
  --query properties.outputs.environmentId.value -o tsv)

echo "Creating the app..."
MCP_URL=$(az deployment group create --resource-group "$GROUP" --template-file mcp-server.bicep \
  --parameters environmentId="$ENVIRONMENT_ID" imagePrefix="$IMAGES" imageTag="$TAG" \
    neo4jUri="$NEO4J_URI" neo4jUser="$NEO4J_USER" neo4jPassword="$NEO4J_PASSWORD" \
    geminiApiKey="$GEMINI_API_KEY" mcpApiKey="$MCP_API_KEY" \
  --query properties.outputs.mcpUrl.value -o tsv)

echo
echo "Address: $MCP_URL"
echo "Key:     $MCP_API_KEY"
echo "Save the key now and keep it private."
