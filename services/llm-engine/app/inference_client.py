import logging
import os
import time

from azure.ai.inference.aio import ChatCompletionsClient
from azure.ai.inference.models import SystemMessage, UserMessage
from azure.core.credentials import AzureKeyCredential
from openai import AsyncOpenAI

from .instrumentation import llm_duration, llm_requests, llm_tokens_used

log = logging.getLogger(__name__)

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
NOT_CONFIGURED = "not configured"

# At its default "minimal" thinking, gemini-3.5-flash-lite often invents words ("Inovoidability").
# Thinking counts towards max_tokens, so it gets room of its own.
GEMINI_REASONING_EFFORT = "low"
GEMINI_THINKING_TOKENS = 3072

_client: ChatCompletionsClient | AsyncOpenAI | None = None


def provider() -> str:
    """The model provider in use: gemini, claude or azure."""
    name = os.getenv("LLM_PROVIDER", "azure").strip().lower()
    if name != "azure" and name not in OPENAI_COMPATIBLE:
        raise ValueError(f"LLM_PROVIDER must be gemini, claude or azure, not {name!r}")
    return name


def _is_set(value: str | None) -> bool:
    return bool(value) and not value.startswith("your_") and "your-resource" not in value


def model_name() -> str:
    """The chat model in use, or "not configured" until real credentials are set."""
    name = provider()
    if name == "azure":
        if not _is_set(os.getenv("AZURE_FOUNDRY_ENDPOINT")):
            return NOT_CONFIGURED
        return os.getenv("AZURE_FOUNDRY_DEPLOYMENT_NAME") or NOT_CONFIGURED
    _, key_var, model_var, default_model = OPENAI_COMPATIBLE[name]
    if not _is_set(os.getenv(key_var)):
        return NOT_CONFIGURED
    return os.getenv(model_var) or default_model


def get_inference_client() -> ChatCompletionsClient | AsyncOpenAI:
    """Async client for the configured provider, created once."""
    global _client
    if _client is None:
        name = provider()
        if name == "azure":
            _client = ChatCompletionsClient(
                endpoint=os.environ["AZURE_FOUNDRY_ENDPOINT"],
                credential=AzureKeyCredential(os.environ["AZURE_FOUNDRY_API_KEY"]),
            )
        else:
            base_url, key_var, _, _ = OPENAI_COMPATIBLE[name]
            _client = AsyncOpenAI(base_url=base_url, api_key=os.environ[key_var], timeout=60, max_retries=4)
    return _client


async def _complete(system_prompt: str, user_message: str, temperature: float, max_tokens: int):
    client, model = get_inference_client(), model_name()
    if provider() == "azure":
        return await client.complete(
            messages=[SystemMessage(content=system_prompt), UserMessage(content=user_message)],
            model=model, temperature=temperature, max_tokens=max_tokens,
        )
    options = {"max_tokens": max_tokens}
    if provider() == "gemini":
        options["temperature"] = temperature
        options["reasoning_effort"] = GEMINI_REASONING_EFFORT
        options["max_tokens"] = max_tokens + GEMINI_THINKING_TOKENS
    return await client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}],
        **options,
    )


async def chat_complete(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.1,
    max_tokens: int = 1024,
) -> tuple[str, int | None]:
    """
    Single-turn chat completion against the configured provider.
    Returns (answer_text, total_tokens_used).
    """
    if model_name() == NOT_CONFIGURED:
        raise RuntimeError(f"No API key is set for LLM_PROVIDER={provider()}")

    llm_requests.add(1)
    start = time.perf_counter()
    response = await _complete(system_prompt, user_message, temperature, max_tokens)
    llm_duration.record((time.perf_counter() - start) * 1000)

    choice = response.choices[0]
    if not choice.message.content:
        raise RuntimeError(f"The model returned no text (finish_reason={choice.finish_reason})")
    tokens = response.usage.total_tokens if response.usage else None
    llm_tokens_used.add(tokens or 0)

    log.info("LLM response from %s: %d tokens, finish_reason=%s", model_name(), tokens or 0, choice.finish_reason)
    return choice.message.content, tokens


async def close_client() -> None:
    global _client
    if _client:
        await _client.close()
        _client = None
