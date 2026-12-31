import logging
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import market_producer as mp

QUOTE = {"05. price": "308.2200", "07. latest trading day": "2026-12-30", "10. change percent": "-0.9544%"}


class FakeProducer:
    def __init__(self):
        self.sent = []

    def publish(self, topic, payload, key=None):
        self.sent.append((topic, payload, key))
        return True


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(mp, "REQUEST_PAUSE_SECONDS", 0)
    monkeypatch.setattr(mp, "TICKERS", ["JPM"])
    monkeypatch.setattr(mp, "API_KEY", "secret-key")


def reply(monkeypatch, body, status=200):
    def get(url, params, timeout):
        resp = requests.Response()
        resp.status_code = status
        resp.json = lambda: body
        return resp
    monkeypatch.setattr(mp.requests, "get", get)


def test_event_holds_the_close_and_the_change():
    event = mp.build_event("JPM", QUOTE)
    assert event["price"] == {"close": 308.22, "changePercent": -0.9544}
    assert event["rawContent"] == "JPM shares closed at $308.22 on 2026-12-30, down 0.95% from the previous close."


def test_each_trading_day_is_sent_once(monkeypatch):
    reply(monkeypatch, {"Global Quote": QUOTE})
    producer, last_day = FakeProducer(), {}
    assert mp.fetch_and_publish(producer, last_day) == 1
    assert mp.fetch_and_publish(producer, last_day) == 0
    reply(monkeypatch, {"Global Quote": {**QUOTE, "07. latest trading day": "2026-12-31"}})
    assert mp.fetch_and_publish(producer, last_day) == 1
    assert {p["eventId"] for _, p, _ in producer.sent} == {"market-JPM"}


def test_stays_within_the_free_daily_limit():
    assert 8 * 24 / mp.POLL_HOURS <= 25


def test_the_key_never_reaches_the_logs(monkeypatch, caplog):
    def broken(url, params, timeout):
        raise requests.ConnectionError(f"Failed: {url}?apikey={params['apikey']}")

    with caplog.at_level(logging.INFO):
        reply(monkeypatch, {"Information": "Your API key secret-key reached its daily limit"})
        assert mp.fetch_and_publish(FakeProducer(), {}) == 0
        monkeypatch.setattr(mp.requests, "get", broken)
        assert mp.fetch_and_publish(FakeProducer(), {}) == 0
    assert "daily limit" in caplog.text and "ConnectionError" in caplog.text
    assert "secret-key" not in caplog.text
