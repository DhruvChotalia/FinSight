import logging
import os
from azure.ai.inference.aio import ChatCompletionsClient
from azure.ai.inference.models import SystemMessage, UserMessage, AssistantMessage
from azure.core.credentials import AzureKeyCredential

log = logging.getLogger(__name__)

_client: ChatCompletionsClient | None = None


def get_inference_client() -> ChatCompletionsClient:
    """Singleton Azure AI Foundry ChatCompletionsClient (async)."""
    global _client
    if _client is None:
        _client = ChatCompletionsClient(
            endpoint=os.environ["AZURE_FOUNDRY_ENDPOINT"],
            credential=AzureKeyCredential(os.environ["AZURE_FOUNDRY_API_KEY"]),
        )
    return _client


async def chat_complete(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.1,
    max_tokens: int = 1024,
) -> tuple[str, int]:
    """
    Single-turn chat completion against the fine-tuned Llama 3.2 deployment.
    Returns (answer_text, total_tokens_used).
    """
    client = get_inference_client()
    deployment = os.getenv("AZURE_FOUNDRY_DEPLOYMENT_NAME", "llama-32-finsight-ft")

    log.debug("Calling %s | temp=%.2f | max_tokens=%d", deployment, temperature, max_tokens)

    response = await client.complete(
        messages=[
            SystemMessage(content=system_prompt),
            UserMessage(content=user_message),
        ],
        model=deployment,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    answer = response.choices[0].message.content
    tokens = response.usage.total_tokens if response.usage else None

    log.info("LLM response: %d tokens, finish_reason=%s", tokens or 0, response.choices[0].finish_reason)
    return answer, tokens


async def close_client() -> None:
    global _client
    if _client:
        await _client.close()
        _client = None
