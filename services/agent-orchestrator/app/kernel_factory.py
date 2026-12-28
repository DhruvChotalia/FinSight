import os
import logging
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior
from semantic_kernel.connectors.ai.open_ai.prompt_execution_settings.azure_chat_prompt_execution_settings import (
    AzureChatPromptExecutionSettings,
)
from .plugins.graph_plugin import GraphPlugin
from .plugins.retrieval_plugin import RetrievalPlugin
from .plugins.analysis_plugin import AnalysisPlugin

log = logging.getLogger(__name__)


def build_kernel() -> Kernel:
    """
    Build and configure a Semantic Kernel instance with:
    - Azure OpenAI GPT-4o as the planner model (orchestrator reasoning)
    - GraphPlugin     → Layer 2 Neo4j knowledge graph
    - RetrievalPlugin → Layer 3 Azure AI Search hybrid retrieval
    - AnalysisPlugin  → Layer 4 fine-tuned Llama 3.2 LLM engine
    """
    kernel = Kernel()

    # Azure OpenAI chat service — GPT-4o drives the planner's reasoning
    kernel.add_service(
        AzureChatCompletion(
            service_id="azure-gpt4o",
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o"),
            endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
        )
    )

    # Register all FinSight plugins
    kernel.add_plugin(GraphPlugin(), plugin_name="Graph")
    kernel.add_plugin(RetrievalPlugin(), plugin_name="Retrieval")
    kernel.add_plugin(AnalysisPlugin(), plugin_name="Analysis")

    log.info("Kernel built: 3 plugins registered (Graph, Retrieval, Analysis)")
    return kernel


def get_auto_execution_settings(max_iterations: int = 5) -> AzureChatPromptExecutionSettings:
    """
    FunctionChoiceBehavior.Auto — the kernel automatically selects which plugin
    functions to call based on the user query, with no hardcoded tool ordering.
    """
    settings = AzureChatPromptExecutionSettings(service_id="azure-gpt4o")
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto(
        maximum_auto_invoke_attempts=max_iterations
    )
    return settings
