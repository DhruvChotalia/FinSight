import logging
import os

import httpx
from openai import AsyncOpenAI
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior
from semantic_kernel.connectors.ai.open_ai import (
    AzureChatCompletion,
    OpenAIChatCompletion,
    OpenAIChatPromptExecutionSettings,
)

from .gemini_transport import ThoughtSignatureTransport
from .plugins.analysis_plugin import AnalysisPlugin
from .plugins.graph_plugin import GraphPlugin
from .plugins.retrieval_plugin import RetrievalPlugin

log = logging.getLogger(__name__)

SERVICE_ID = "planner-llm"

# Providers reached through their OpenAI-compatible endpoints:
# name -> (base URL, API key variable, model variable, default model)
OPENAI_COMPATIBLE = {
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-3.5-flash-lite",
    ),
    "claude": (
        "https://api.anthropic.com/v1/",
        "ANTHROPIC_API_KEY", "CLAUDE_MODEL", "claude-haiku-5-5",
    ),
}


def build_chat_service() -> OpenAIChatCompletion | AzureChatCompletion:
    """The chat model that drives the planner, chosen by LLM_PROVIDER (gemini, claude or azure)."""
    provider = os.getenv("LLM_PROVIDER", "azure").strip().lower()
    if provider == "azure":
        return AzureChatCompletion(
            service_id=SERVICE_ID,
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o"),
            endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
        )
    if provider not in OPENAI_COMPATIBLE:
        raise ValueError(f"LLM_PROVIDER must be gemini, claude or azure, not {provider!r}")
    base_url, key_var, model_var, default_model = OPENAI_COMPATIBLE[provider]
    http_client = httpx.AsyncClient(transport=ThoughtSignatureTransport()) if provider == "gemini" else None
    return OpenAIChatCompletion(
        service_id=SERVICE_ID,
        ai_model_id=os.getenv(model_var) or default_model,
        async_client=AsyncOpenAI(
            base_url=base_url, api_key=os.environ[key_var], timeout=60, max_retries=4, http_client=http_client,
        ),
    )


def build_kernel(chat_service: OpenAIChatCompletion | AzureChatCompletion | None = None) -> Kernel:
    """
    Build and configure a Semantic Kernel instance with:
    - the planner's chat model
    - GraphPlugin     → Layer 2 Neo4j knowledge graph
    - RetrievalPlugin → Layer 3 hybrid document retrieval
    - AnalysisPlugin  → Layer 4 LLM engine
    """
    kernel = Kernel()
    kernel.add_service(chat_service or build_chat_service())
    kernel.add_plugin(GraphPlugin(), plugin_name="Graph")
    kernel.add_plugin(RetrievalPlugin(), plugin_name="Retrieval")
    kernel.add_plugin(AnalysisPlugin(), plugin_name="Analysis")

    log.info("Kernel built: 3 plugins registered (Graph, Retrieval, Analysis)")
    return kernel


def get_auto_execution_settings(max_iterations: int = 5) -> OpenAIChatPromptExecutionSettings:
    """
    FunctionChoiceBehavior.Auto — the kernel automatically selects which plugin
    functions to call based on the user query, with no hardcoded tool ordering.
    """
    settings = OpenAIChatPromptExecutionSettings(service_id=SERVICE_ID)
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto(
        maximum_auto_invoke_attempts=max_iterations
    )
    return settings
