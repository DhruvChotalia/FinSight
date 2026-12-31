import json

import httpx
import pytest
from openai import AsyncOpenAI

from app import embeddings as em


def use_fake_api(monkeypatch, dims=em.DIMENSIONS, rate_limited=0):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) <= rate_limited:
            return httpx.Response(429, json={"error": {"message": "slow down"}})
        data = [{"object": "embedding", "index": i, "embedding": [float(len(t))] + [0.0] * (dims - 1)}
                for i, t in enumerate(body["input"])]
        del data[0]["index"]  # as Gemini does for the first item
        return httpx.Response(200, json={"object": "list", "model": "m", "data": data[::-1],
                                         "usage": {"prompt_tokens": 1, "total_tokens": 1}})

    monkeypatch.setenv("EMBEDDING_PROVIDER", "gemini")
    monkeypatch.setattr(em, "RATE_LIMIT_WAIT_SECONDS", 0)
    monkeypatch.setattr(em, "_client", AsyncOpenAI(
        base_url="https://emb.test/v1/", api_key="k", max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))))
    return calls


@pytest.mark.asyncio
async def test_batches_cover_every_text_and_vectors_have_length_one(monkeypatch):
    calls = use_fake_api(monkeypatch)
    vectors = await em.embed_texts([f"text {i}" for i in range(45)])
    assert [len(c["input"]) for c in calls] == [20, 20, 5]
    assert calls[0]["dimensions"] == em.DIMENSIONS
    assert len(vectors) == 45 and all(v[0] == 1.0 for v in vectors)


@pytest.mark.asyncio
async def test_vectors_match_their_texts(monkeypatch):
    use_fake_api(monkeypatch)
    monkeypatch.setattr(em, "_unit", lambda v: v)
    assert [v[0] for v in await em.embed_texts(["a", "bb", "ccc"])] == [1.0, 2.0, 3.0]


@pytest.mark.asyncio
async def test_waits_and_retries_when_rate_limited(monkeypatch):
    calls = use_fake_api(monkeypatch, rate_limited=2)
    assert len(await em.embed_texts(["a"])) == 1
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_wrong_vector_size_is_an_error(monkeypatch):
    use_fake_api(monkeypatch, dims=3072)
    with pytest.raises(RuntimeError, match="1536"):
        await em.embed_texts(["a"])


@pytest.mark.asyncio
async def test_a_repeated_question_is_embedded_once(monkeypatch):
    class FakeRedis(dict):
        async def get(self, key):
            return dict.get(self, key)

        async def set(self, key, value, ex):
            self[key] = value

    calls = use_fake_api(monkeypatch)
    monkeypatch.setattr(em.cache, "_client", FakeRedis())
    first, again = await em.embed_query("credit risk"), await em.embed_query("credit risk")
    assert first == again and len(calls) == 1
    await em.embed_query("tax risk")
    assert len(calls) == 2
