import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import sec_producer as sp

BODY = "".join(f"<p>We face <span>credit</span> risk number {i} in our markets.</p>" for i in range(100))
FILING = f"""
<html><body>
<table><tr><td>Item 1A.</td><td>Risk Factors</td><td>5</td></tr>
<tr><td>Item 1B.</td><td>Unresolved Staff Comments</td><td>17</td></tr></table>
<p>See Part I, Item 1A, &ldquo;Risk Factors&rdquo; for details.</p>
<div><b>Item&#160;1A.</b> <b>Risk Factors</b></div>{BODY}
<div>Item 1B. Unresolved Staff Comments</div><p>None.</p>
<div>Item 2. Properties</div>
</body></html>
"""
FILING_ROW = {"form": "10-K", "accession": "0000320193-24-000123", "date": "2024-11-01", "url": "https://sec.test/x"}


class FakeProducer:
    def __init__(self):
        self.sent = []

    def publish(self, topic, payload, key=None):
        self.sent.append((topic, payload, key))
        return True


def test_finds_the_real_section_not_the_table_of_contents():
    section = sp.extract_risk_factors(sp.html_to_text(FILING))
    assert section.startswith("Item 1A. Risk Factors")
    assert "We face credit risk number 99 in our markets." in section
    assert "Unresolved Staff Comments" not in section


def test_missing_section_returns_none():
    assert sp.extract_risk_factors("Item 1. Business\nWe sell things.\nItem 2. Properties") is None


def test_split_keeps_all_text_within_the_limit():
    text = "\n".join(f"line {i} " + "x" * 50 for i in range(200)) + "\n" + "y" * 2500
    parts = sp.split_text(text, max_chars=1000)
    assert all(len(p) <= 1000 for p in parts)
    assert "".join(parts).replace("\n", "") == text.replace("\n", "")


def test_filing_url_points_at_the_document():
    assert sp.filing_url("0000320193", "0000320193-24-000123", "aapl.htm") == (
        "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl.htm"
    )


def test_event_ids_are_stable_between_runs():
    first, second = (sp.build_events("AAPL", "0000320193", FILING_ROW, "a\n" * 30_000) for _ in range(2))
    ids = [e["eventId"] for e in first]
    assert ids == [e["eventId"] for e in second]
    assert len(set(ids)) == len(ids) > 1


def test_publishes_filing_text_once(monkeypatch):
    class Response:
        content = FILING.encode()

    monkeypatch.setattr(sp, "COMPANY_CIKS", {"AAPL": "0000320193"})
    monkeypatch.setattr(sp, "fetch_recent_filings", lambda cik: [FILING_ROW])
    monkeypatch.setattr(sp, "_get", lambda url: Response())
    producer, seen = FakeProducer(), set()
    assert sp.fetch_and_publish(producer, seen) == 1
    assert sp.fetch_and_publish(producer, seen) == 0
    topic, payload, key = producer.sent[0]
    assert (topic, key) == ("raw-filings", "AAPL")
    assert "credit risk number 50" in payload["rawContent"]


def test_requires_a_real_contact():
    assert not sp.has_contact("")
    assert not sp.has_contact("FinSight dev@example.com")
    assert sp.has_contact("FinSight someone@school.test")


def test_a_sentence_that_mentions_the_section_is_not_its_heading():
    text = (
        "Item 1. Business\nRefer to\nItem 1A. Risk Factors – Risks Related to Demand” for a discussion of this.\n"
        + "Business details.\n" * 300
        + "Item 1A. Risk Factors\n" + "We depend on suppliers.\n" * 200 + "Item 1B. Unresolved Staff Comments\n"
    )
    section = sp.extract_risk_factors(text)
    assert section.startswith("Item 1A. Risk Factors\nWe depend on suppliers.")
    assert "Business details" not in section
