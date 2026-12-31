import pytest
from redis.exceptions import ConnectionError as RedisDown

from app import cache, rag_pipeline
from app.models import AskRequest, ContextChunk


class FakeRedis:
    def __init__(self, down=False):
        self.data, self.down = {}, down

    async def get(self, key):
        if self.down:
            raise RedisDown("down")
        return self.data.get(key)

    async def set(self, key, value, ex):
        if self.down:
            raise RedisDown("down")
        assert ex > 0   # every entry must expire
        self.data[key] = value


@pytest.fixture
def pipeline(monkeypatch):
    """The answer pipeline with a fake search service and model. Returns the model's calls and the passages."""
    calls, passages = [], ["JPMorgan faces credit risk."]

    async def search(*args, **kwargs):
        return [ContextChunk(chunkId=f"c{i}", content=p, score=1, ticker="JPM", sourceType="sec-filing",
                             publishedAt=None, url=None, entities=[]) for i, p in enumerate(passages)]

    async def model(**kwargs):
        calls.append(kwargs)
        return f"Answer {len(calls)}", 10

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setattr(rag_pipeline, "_retrieve_chunks", search)
    monkeypatch.setattr(rag_pipeline, "chat_complete", model)
    monkeypatch.setattr(cache, "_client", FakeRedis())
    return calls, passages


async def ask(query="What are the top risks?"):
    result = await rag_pipeline.answer_question(AskRequest(query=query))
    return result.answer, result.cached


@pytest.mark.asyncio
async def test_a_repeated_question_reuses_the_answer(pipeline):
    assert [await ask(), await ask()] == [("Answer 1", False), ("Answer 1", True)]
    assert len(pipeline[0]) == 1


@pytest.mark.asyncio
async def test_new_documents_get_a_new_answer(pipeline):
    await ask()
    pipeline[1].append("New filing: JPMorgan faces currency risk.")
    assert await ask() == ("Answer 2", False)


@pytest.mark.asyncio
async def test_a_different_question_or_model_gets_its_own_answer(pipeline, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    await ask()
    assert await ask("What does it say about talent?") == ("Answer 2", False)
    monkeypatch.setenv("GEMINI_MODEL", "another-model")
    assert await ask() == ("Answer 3", False)


@pytest.mark.asyncio
async def test_answers_still_work_when_redis_is_down(pipeline, monkeypatch):
    monkeypatch.setattr(cache, "_client", FakeRedis(down=True))
    assert [await ask(), await ask()] == [("Answer 1", False), ("Answer 2", False)]
