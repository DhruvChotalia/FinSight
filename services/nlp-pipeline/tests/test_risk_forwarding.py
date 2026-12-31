import pytest

from app import router
from app.models import ExtractedEntity, ProcessedDocument


def filing():
    return ProcessedDocument(
        eventId="e1", sourceTicker="AMZN", sourceType="sec-filing", publishedAt=None, url=None, rawContent="text",
        entities=[
            ExtractedEntity(text="AMZN", label="TICKER", normalizedText="Amazon.com Inc.", startChar=0, endChar=0),
            ExtractedEntity(text="credit risk", label="RISK_FACTOR", normalizedText="credit risk", startChar=0, endChar=0),
        ],
        relations=[],
    )


class FakeClient:
    def __init__(self, reply):
        self.reply = reply

    async def post(self, url, json):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self

    def raise_for_status(self):
        pass

    def json(self):
        return self.reply


@pytest.mark.asyncio
async def test_risks_with_proof_replace_phrase_matches(monkeypatch):
    monkeypatch.setattr(router, "LLM_SERVICE_URL", "http://llm")
    reply = {"risks": [{"name": "supply chain risk", "quote": "We rely on suppliers."}], "rejected": 0}
    doc = await router.add_llm_risks(FakeClient(reply), filing())
    risks = [e for e in doc.entities if e.label == "RISK_FACTOR"]
    assert [(e.normalizedText, e.evidence) for e in risks] == [("supply chain risk", "We rely on suppliers.")]
    assert [(r.source, r.relation, r.target) for r in doc.relations] == [
        ("Amazon.com Inc.", "HAS_RISK_FACTOR", "supply chain risk")]


@pytest.mark.asyncio
async def test_phrase_matches_are_kept_when_the_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(router, "LLM_SERVICE_URL", "http://llm")
    assert await router.add_llm_risks(FakeClient(RuntimeError("down")), filing()) == filing()


def article(source="news"):
    return ProcessedDocument(
        eventId="n1", sourceTicker="AAPL", sourceType=source, publishedAt=None, url=None,
        rawContent="Apple beats estimates\nSales rose.", entities=[], relations=[],
    )


@pytest.mark.asyncio
async def test_news_gets_a_label_from_its_headline(monkeypatch):
    monkeypatch.setattr(router, "LLM_SERVICE_URL", "http://llm")
    sent = []

    class Client(FakeClient):
        async def post(self, url, json):
            sent.append((url, json))
            return self

    doc = await router.add_sentiment(Client({"label": "Bullish", "model": "m"}), article())
    assert doc.sentiment == "Bullish"
    assert sent == [("http://llm/sentiment", {"text": "Apple beats estimates"})]


@pytest.mark.asyncio
async def test_news_is_kept_without_a_label_when_the_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(router, "LLM_SERVICE_URL", "http://llm")
    assert await router.add_sentiment(FakeClient(RuntimeError("down")), article()) == article()


@pytest.mark.asyncio
async def test_filings_do_not_get_a_sentiment(monkeypatch):
    monkeypatch.setattr(router, "LLM_SERVICE_URL", "http://llm")
    reply = FakeClient({"label": "Bullish", "model": "m"})
    assert (await router.add_sentiment(reply, article("sec-filing"))).sentiment is None
