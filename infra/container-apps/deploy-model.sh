#!/usr/bin/env bash
# Puts FinSight's fine-tuned model on Azure Container Apps. Run it in Azure Cloud Shell:
#
#   bash deploy-model.sh
#
# Creates a resource group holding only an environment and one app. The app shuts down when
# idle. To remove everything: az group delete --name finsight-model-rg
set -euo pipefail

GROUP=finsight-model-rg
LOCATION=${LOCATION:-canadacentral}
cd "$(dirname "$0")"

echo "Subscription: $(az account show --query name -o tsv)"
MODEL_KEY=$(openssl rand -hex 32)

echo "Creating the resource group and environment (a few minutes)..."
az provider register --namespace Microsoft.App --wait
az group create --name "$GROUP" --location "$LOCATION" --output none
ENVIRONMENT_ID=$(az deployment group create --resource-group "$GROUP" --template-file containerapp-env.bicep \
  --query properties.outputs.environmentId.value -o tsv)

echo "Creating the app..."
MODEL_URL=$(az deployment group create --resource-group "$GROUP" --template-file sentiment-model.bicep \
  --parameters environmentId="$ENVIRONMENT_ID" apiKey="$MODEL_KEY" \
  --query properties.outputs.modelUrl.value -o tsv)

echo
echo "Address: $MODEL_URL"
echo "Key:     $MODEL_KEY"
echo "Save the key now and keep it private."
