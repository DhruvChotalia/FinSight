import json
import os
import sys

import httpx
import pytest
from openai import AsyncOpenAI
from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.agents.planner import run_planner
from app.gemini_transport import ThoughtSignatureTransport
from app.kernel_factory import SERVICE_ID, build_chat_service, build_kernel


def completion(message: dict, reason: str) -> httpx.Response:
    return httpx.Response(200, json={
        "id": "1", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": reason, "message": {"role": "assistant", **message}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    })


@pytest.mark.asyncio
async def test_planner_calls_the_tool_the_model_picks_and_reports_it(monkeypatch):
    """The model asks for a tool, the kernel runs it, and the model answers from the result."""
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        if len(requests) == 1:
            name = next(t["function"]["name"] for t in body["tools"]
                        if t["function"]["name"].endswith("get_risk_profile"))
            return completion({"content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "extra_content": {"google": {"thought_signature": "sig-1"}},
                "function": {"name": name, "arguments": '{"ticker": "AAPL"}'},
            }]}, "tool_calls")
        return completion({"content": "Apple faces regulatory risk."}, "stop")

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={
            "ticker": "AAPL", "companyName": "Apple Inc.", "riskScore": 5.0, "riskFactors": ["regulatory risk"],
            "regulatoryExposures": ["FTC"], "associatedPersons": [], "documentCount": 1,
        })

    client = AsyncOpenAI(base_url="https://llm.test/v1/", api_key="k",
                         http_client=httpx.AsyncClient(
                             transport=ThoughtSignatureTransport(httpx.MockTransport(handler))))
    kernel = build_kernel(OpenAIChatCompletion(service_id=SERVICE_ID, ai_model_id="m", async_client=client))
    monkeypatch.setattr("app.plugins.graph_plugin.httpx.AsyncClient.get", fake_get)

    result = await run_planner(kernel, "What are Apple's risks?", "AAPL")

    assert result.answer == "Apple faces regulatory risk."
    assert result.toolsInvoked == ["Graph.get_risk_profile"]
    assert result.steps[0].toolInput == {"ticker": "AAPL"}
    assert "regulatory risk" in result.steps[0].toolOutput
    assert any(m["role"] == "tool" for m in requests[1]["messages"])
    call = next(m for m in requests[1]["messages"] if m.get("tool_calls"))["tool_calls"][0]
    assert call["extra_content"]["google"]["thought_signature"] == "sig-1"


@pytest.mark.parametrize("provider, key_var, model", [
    ("gemini", "GEMINI_API_KEY", "gemini-3.5-flash-lite"),
    ("claude", "ANTHROPIC_API_KEY", "claude-haiku-5-5"),
])
def test_provider_is_chosen_by_setting(monkeypatch, provider, key_var, model):
    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv(key_var, "k")
    monkeypatch.delenv(key_var.replace("ANTHROPIC_API_KEY", "CLAUDE_MODEL").replace("GEMINI_API_KEY", "GEMINI_MODEL"), raising=False)
    assert build_chat_service().ai_model_id == model
