"""
Azure AI ML fine-tuning job submission for Llama 3.2.

Usage:
    python fine_tuning/finetune_job.py --dataset /path/to/train.jsonl

This submits a supervised fine-tuning job to Azure AI Foundry via the azure-ai-ml SDK.
The base model is Meta-Llama-3.2-3B-Instruct from the Azure Model Catalog.

This script does not currently run and has never been run. With the versions in
requirements.txt, azure-ai-ml 1.16.0 fails to import against marshmallow 4, and that
azure-ai-ml version has no FineTuningJob class.
"""

import argparse
import os
import logging
from pathlib import Path
from azure.ai.ml import MLClient
from azure.ai.ml.entities import (
    FineTuningJob,
    ServerlessConnection,
)
from azure.ai.ml.constants import AssetTypes
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
log = logging.getLogger(__name__)


def get_ml_client() -> MLClient:
    return MLClient(
        credential=DefaultAzureCredential(),
        subscription_id=os.environ["AZURE_SUBSCRIPTION_ID"],
        resource_group_name=os.environ["AZURE_RESOURCE_GROUP"],
        workspace_name=os.environ["AZURE_ML_WORKSPACE"],
    )


def submit_finetune_job(dataset_path: str, job_name: str = "finsight-llama32-ft") -> str:
    """
    Submit a supervised fine-tuning job on Azure AI Foundry.
    Returns the job name for tracking.

    Base model: Meta-Llama-3.2-3B-Instruct (Azure Model Catalog)
    Training format: chat-completion JSONL (messages: system/user/assistant)
    """
    client = get_ml_client()

    dataset_abs = Path(dataset_path).resolve()
    if not dataset_abs.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_abs}")

    log.info("Submitting fine-tuning job '%s' with dataset: %s", job_name, dataset_abs)

    job = FineTuningJob(
        name=job_name,
        display_name="FinSight Llama 3.2 Financial QA Fine-Tune",
        model="azureml://registries/azureml-meta/models/Meta-Llama-3.2-3B-Instruct/versions/1",
        task="ChatCompletion",
        training_data=str(dataset_abs),
        hyperparameters={
            "num_train_epochs": "3",
            "per_device_train_batch_size": "4",
            "learning_rate": "2e-5",
            "lr_scheduler_type": "cosine",
            "warmup_ratio": "0.03",
        },
        outputs={
            "registered_model": {
                "name": "finsight-llama32-ft",
                "type": AssetTypes.MLFLOW_MODEL,
            }
        },
    )

    returned_job = client.jobs.create_or_update(job)
    log.info("Job submitted: %s | Studio URL: %s", returned_job.name, returned_job.studio_url)
    return returned_job.name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Submit FinSight Llama 3.2 fine-tuning job")
    parser.add_argument("--dataset", required=True, help="Path to training JSONL file")
    parser.add_argument("--job-name", default="finsight-llama32-ft", help="Azure ML job name")
    args = parser.parse_args()

    job_name = submit_finetune_job(args.dataset, args.job_name)
    print(f"Job submitted: {job_name}")
    print("Monitor at: https://ml.azure.com")
