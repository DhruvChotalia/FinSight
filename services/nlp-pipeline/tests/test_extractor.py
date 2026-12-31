import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.extractor import (
    extract_entities, extract_relations, keep_filing_entities, keep_news_entities, normalize_entity,
)
from app.models import ExtractedEntity


def test_ticker_extraction():
    text = "AAPL reported record earnings while TSLA missed estimates."
    entities = extract_entities(text)
    labels = {e.label for e in entities}
    tickers = [e.normalizedText for e in entities if e.label == "TICKER"]
    assert "TICKER" in labels
    assert "Apple Inc." in tickers


def test_risk_factor_extraction():
    text = "The company faces significant liquidity risk and credit risk from its loan portfolio."
    entities = extract_entities(text)
    risk_entities = [e for e in entities if e.label == "RISK_FACTOR"]
    assert len(risk_entities) >= 1
    risk_texts = [e.normalizedText.lower() for e in risk_entities]
    assert any("liquidity" in r or "credit" in r for r in risk_texts)


def test_risk_factor_at_sentence_start():
    entities = extract_entities("Credit risk rose sharply. The bank expects more credit risk.")
    risks = [e.normalizedText for e in entities if e.label == "RISK_FACTOR"]
    assert risks == ["credit risk"]


def test_org_extraction():
    text = "JPMorgan Chase announced a $2 billion buyback as Goldman Sachs reported record profits."
    entities = extract_entities(text)
    org_entities = [e for e in entities if e.label in ("ORG", "TICKER")]
    assert len(org_entities) >= 1


def test_money_extraction():
    text = "Apple reported revenue of $119.6 billion, up 6% year over year."
    entities = extract_entities(text)
    money_entities = [e for e in entities if e.label == "MONEY"]
    assert len(money_entities) >= 1


def test_deduplication():
    text = "Apple Apple Apple reported earnings. Apple stock rose."
    entities = extract_entities(text)
    apple_entities = [e for e in entities if "apple" in e.normalizedText.lower() or e.text.lower() == "apple"]
    assert len(apple_entities) <= 2  # deduplicated


def test_relations_company_to_risk():
    text = "Tesla faces significant market risk and currency risk in overseas operations."
    entities = extract_entities(text)
    relations = extract_relations(entities, "TSLA")
    risk_relations = [r for r in relations if r.relation == "HAS_RISK_FACTOR"]
    assert len(risk_relations) >= 1


def test_normalize_ticker():
    assert normalize_entity("AAPL", "TICKER") == "Apple Inc."
    assert normalize_entity("$TSLA", "TICKER") == "Tesla Inc."


def test_normalize_company_name_variants():
    for text in ("Apple", "Apple Inc", "Apple Inc."):
        assert normalize_entity(text, "ORG") == "Apple Inc."
    assert normalize_entity("Bank of America", "ORG") == "Bank of America Corporation"
    assert normalize_entity("Berkshire Hathaway", "ORG") == "Berkshire Hathaway Inc."


def test_empty_content_no_crash():
    entities = extract_entities("   ")
    assert isinstance(entities, list)


def test_regulator_extraction():
    text = "The SEC launched an investigation and the Federal Reserve raised interest rates."
    entities = extract_entities(text)
    reg_entities = [e for e in entities if e.label == "REGULATOR"]
    assert len(reg_entities) >= 1


def test_company_names_match_whole_words_only():
    assert normalize_entity("Rio Metals Group", "ORG") == "Rio Metals Group"
    assert normalize_entity("Meta", "ORG") == "Meta Platforms Inc."


def test_news_keeps_only_known_companies():
    def entity(label, name):
        return ExtractedEntity(text=name, label=label, normalizedText=name, startChar=0, endChar=0)

    entities = [entity("ORG", "Apple Inc."), entity("ORG", "Key Takeaways"), entity("PERSON", "Jim Cramer"),
                entity("RISK_FACTOR", "credit risk")]
    assert [e.normalizedText for e in keep_news_entities(entities)] == ["Apple Inc.", "credit risk"]


def test_filing_relations_only_involve_the_filer():
    text = "We compete with Microsoft and Google. We face credit risk and the FTC may investigate."
    entities = keep_filing_entities(extract_entities(text), "AAPL")
    relations = extract_relations(entities, "AAPL")
    assert {r.source for r in relations} == {"Apple Inc."}
    assert {r.target for r in relations} == {"credit risk", "FTC"}
