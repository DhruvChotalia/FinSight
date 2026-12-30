import json

import httpx
import pytest
from openai import AsyncOpenAI

from app import inference_client as ic


def fake_client(seen: list, content: str | None = "Credit risk is rising."):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 5, "total_tokens": 12},
        })
    return AsyncOpenAI(base_url="https://llm.test/v1/", api_key="k",
                       http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL", "ANTHROPIC_API_KEY", "CLAUDE_MODEL"):
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize("name, key_var, model", [
    ("gemini", "GEMINI_API_KEY", "gemini-3.5-flash-lite"),
    ("claude", "ANTHROPIC_API_KEY", "claude-haiku-5-5"),
])
def test_model_is_reported_once_a_real_key_is_set(monkeypatch, name, key_var, model):
    monkeypatch.setenv("LLM_PROVIDER", name)
    assert ic.model_name() == "not configured"
    monkeypatch.setenv(key_var, "your_api_key")
    assert ic.model_name() == "not configured"
    monkeypatch.setenv(key_var, "real")
    assert ic.model_name() == model


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemni")
    with pytest.raises(ValueError):
        ic.model_name()


@pytest.mark.asyncio
@pytest.mark.parametrize("name, key_var, sends_temperature", [
    ("gemini", "GEMINI_API_KEY", True), ("claude", "ANTHROPIC_API_KEY", False),
])
async def test_chat_complete(monkeypatch, name, key_var, sends_temperature):
    seen = []
    monkeypatch.setenv("LLM_PROVIDER", name)
    monkeypatch.setenv(key_var, "real")
    monkeypatch.setattr(ic, "_client", fake_client(seen))
    assert await ic.chat_complete("system", "question") == ("Credit risk is rising.", 12)
    assert [m["role"] for m in seen[0]["messages"]] == ["system", "user"]
    assert ("temperature" in seen[0]) == sends_temperature


@pytest.mark.asyncio
async def test_empty_answer_is_an_error(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "real")
    monkeypatch.setattr(ic, "_client", fake_client([], content=None))
    with pytest.raises(RuntimeError, match="no text"):
        await ic.chat_complete("system", "question")
