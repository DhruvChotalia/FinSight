import pytest

from app import neo4j_search as ns
from app import retriever
from app.search_client import search_provider


def row(chunk_id, score=1.0):
    return {"score": score, "chunk": {
        "chunkId": chunk_id, "eventId": "e", "content": "text", "ticker": "AAPL",
        "sourceType": "sec-filing", "publishedAt": None, "url": "", "entities": [],
    }}


def test_fusion_prefers_chunks_found_by_both_searches():
    fused = ns.fuse([[row("a"), row("b")], [row("b"), row("c")]], top=2)
    assert [r["chunk"]["chunkId"] for r in fused] == ["b", "a"]
    assert fused[0]["score"] == pytest.approx(1 / 62 + 1 / 61)


@pytest.mark.asyncio
async def test_question_punctuation_is_not_read_as_query_syntax(monkeypatch):
    seen = {}

    async def fake_run(query, **params):
        seen.update(params)
        return []

    monkeypatch.setattr(ns, "_run", fake_run)
    await ns.keyword('What are Apple\'s risks? (AND "supply/chain":)', 5, ticker="aapl")
    assert seen["text"] == "what are apple s risks and supply chain"
    assert seen["ticker"] == "AAPL"


@pytest.mark.asyncio
@pytest.mark.parametrize("ticker, query", [(None, ns.VECTOR_QUERY), ("AAPL", ns.FILTERED_VECTOR_QUERY)])
async def test_filtered_vector_search_compares_every_matching_chunk(monkeypatch, ticker, query):
    seen = []

    async def fake_run(q, **params):
        seen.append(q)
        return []

    monkeypatch.setattr(ns, "_run", fake_run)
    await ns.vector([1.0], 5, ticker=ticker)
    assert seen == [query]


@pytest.mark.asyncio
async def test_hybrid_search_reports_the_mode_that_really_ran(monkeypatch):
    async def fake_embed(query):
        return [1.0]

    async def fake_search(*args):
        return [row("a")]

    monkeypatch.setenv("SEARCH_PROVIDER", "neo4j")
    monkeypatch.setattr(retriever, "embed_query", fake_embed)
    monkeypatch.setattr(ns, "keyword", fake_search)
    monkeypatch.setattr(ns, "vector", fake_search)
    response = await retriever.hybrid_search("risks", semantic=True)
    assert response.searchMode == "hybrid"
    assert response.totalCount == 1


def test_unknown_search_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("SEARCH_PROVIDER", "elastic")
    with pytest.raises(ValueError):
        search_provider()


@pytest.mark.parametrize("mode", ["vector", "keyword", "hybrid"])
def test_every_mode_applies_the_date_filter(monkeypatch, mode):
    from fastapi.testclient import TestClient
    from app.main import app

    seen = []

    async def fake_run(query, **params):
        seen.append(params)
        return []

    async def fake_embed(query):
        return [1.0]

    monkeypatch.setenv("SEARCH_PROVIDER", "neo4j")
    monkeypatch.setattr(ns, "_run", fake_run)
    monkeypatch.setattr(retriever, "embed_query", fake_embed)
    response = TestClient(app).get("/search", params={"q": "loans", "mode": mode, "date_from": "2027-01-01"})
    assert response.status_code == 200
    assert seen and all(p["dateFrom"] == "2027-01-01" for p in seen)
