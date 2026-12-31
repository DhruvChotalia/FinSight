import logging
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import news_producer as np

ARTICLE = {"title": "Apple beats estimates", "description": "Sales rose.", "url": "https://news.test/1",
           "publishedAt": "2026-12-30T10:00:00Z"}


class FakeProducer:
    def __init__(self):
        self.sent = []

    def publish(self, topic, payload, key=None):
        self.sent.append((topic, payload, key))
        return True


def test_headline_is_the_first_line():
    event = np.build_event("AAPL", ARTICLE)
    assert event["rawContent"].split("\n") == ["Apple beats estimates", "Sales rose."]
    assert event["source"] == "news"


def test_the_same_article_keeps_its_id():
    copy = {**ARTICLE, "url": "https://other.test/9"}   # the same story on another site
    assert np.build_event("AAPL", ARTICLE)["eventId"] == np.build_event("AAPL", copy)["eventId"]
    assert np.build_event("AAPL", ARTICLE)["eventId"] != np.build_event("MSFT", ARTICLE)["eventId"]


def test_skips_removed_articles():
    assert np.build_event("AAPL", {**ARTICLE, "title": "[Removed]"}) is None
    assert np.build_event("AAPL", {"title": None, "url": None}) is None


def test_publishes_an_article_once(monkeypatch):
    monkeypatch.setattr(np, "COMPANIES", {"AAPL": "Apple"})
    monkeypatch.setattr(np, "fetch_articles", lambda company: [ARTICLE])
    producer, seen = FakeProducer(), set()
    assert np.fetch_and_publish(producer, seen) == 1
    assert np.fetch_and_publish(producer, seen) == 0
    assert producer.sent[0][0] == "raw-news" and producer.sent[0][2] == "AAPL"


def test_stays_within_the_free_daily_limit():
    assert len(np.COMPANIES) * 24 / np.POLL_HOURS <= 100


def test_the_key_never_reaches_the_logs(monkeypatch, caplog):
    def refuse(url, params, headers, timeout):
        assert headers == {"X-Api-Key": "secret-key"}
        resp = requests.Response()
        resp.status_code, resp.url = 401, requests.Request("GET", url, params=params).prepare().url
        return resp

    monkeypatch.setattr(np, "NEWS_API_KEY", "secret-key")
    monkeypatch.setattr(np.requests, "get", refuse)
    with caplog.at_level(logging.INFO):
        assert np.fetch_and_publish(FakeProducer(), set()) == 0
    assert "401" in caplog.text and "secret-key" not in caplog.text
