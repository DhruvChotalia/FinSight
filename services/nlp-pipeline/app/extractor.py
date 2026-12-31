import re
import spacy
from spacy.language import Language
from .models import ExtractedEntity, EntityRelation

# spaCy labels we care about
FINANCIAL_LABELS = {"ORG", "PERSON", "MONEY", "DATE", "GPE", "PERCENT", "TICKER", "RISK_FACTOR", "REGULATOR"}

# Known ticker → canonical company name mapping.
# Names must match scripts/seed_neo4j.py and the knowledge-graph service's COMPANY_TICKERS:
# the graph allows one company per ticker, so a second spelling is rejected.
TICKER_MAP = {
    "AAPL": "Apple Inc.", "TSLA": "Tesla Inc.", "JPM": "JPMorgan Chase & Co.",
    "GS": "Goldman Sachs Group Inc.", "BAC": "Bank of America Corporation",
    "MSFT": "Microsoft Corporation", "AMZN": "Amazon.com Inc.", "NVDA": "NVIDIA Corporation",
    "GOOGL": "Alphabet", "META": "Meta Platforms Inc.",
    "BRK": "Berkshire Hathaway Inc.", "BRK.B": "Berkshire Hathaway Inc.", "V": "Visa", "MA": "Mastercard",
    "JNJ": "Johnson & Johnson", "WMT": "Walmart", "XOM": "ExxonMobil",
}

# Reverse map: company name fragment → ticker
COMPANY_TO_TICKER = {v.lower(): k for k, v in TICKER_MAP.items()}
COMPANY_TO_TICKER.update({
    "apple": "AAPL", "tesla": "TSLA", "jpmorgan": "JPM", "goldman": "GS",
    "microsoft": "MSFT", "amazon": "AMZN", "nvidia": "NVDA", "google": "GOOGL",
    "alphabet": "GOOGL", "meta": "META", "facebook": "META", "walmart": "WMT",
    "exxon": "XOM", "visa": "V", "mastercard": "MA",
    "bank of america": "BAC", "berkshire": "BRK.B",
})

# Financial risk factor keywords
RISK_FACTOR_PATTERNS = [
    "liquidity risk", "credit risk", "market risk", "operational risk",
    "interest rate risk", "currency risk", "inflation risk", "regulatory risk",
    "cybersecurity risk", "supply chain risk", "geopolitical risk",
    "counterparty risk", "default risk", "systemic risk", "concentration risk",
    "recall risk", "market volatility",
]

# Regulatory bodies
REGULATOR_PATTERNS = [
    "SEC", "FINRA", "OSFI", "OCC", "FDIC", "Federal Reserve", "Fed",
    "Basel III", "Basel IV", "CFTC", "FCA", "ESMA", "FSB", "FTC", "NHTSA",
]


def build_nlp_pipeline() -> Language:
    nlp = spacy.load("en_core_web_lg")

    # Add custom EntityRuler before the NER component
    ruler = nlp.add_pipe("entity_ruler", before="ner")

    patterns = []

    # Ticker symbols (all-caps 1–5 chars preceded by $ or standalone)
    for ticker in TICKER_MAP:
        patterns.append({"label": "TICKER", "pattern": ticker})
        patterns.append({"label": "TICKER", "pattern": f"${ticker}"})

    # Risk factors, in any case so that "Credit risk" at the start of a sentence matches
    for phrase in RISK_FACTOR_PATTERNS:
        patterns.append({"label": "RISK_FACTOR", "pattern": [{"LOWER": word} for word in phrase.split()]})

    # Regulators
    for regulator in REGULATOR_PATTERNS:
        patterns.append({"label": "REGULATOR", "pattern": regulator})

    ruler.add_patterns(patterns)
    return nlp


# Singleton — load once at startup
_nlp: Language | None = None


def get_nlp() -> Language:
    global _nlp
    if _nlp is None:
        _nlp = build_nlp_pipeline()
    return _nlp


def normalize_entity(text: str, label: str) -> str:
    """Resolve entity text to its canonical form."""
    cleaned = text.strip().lstrip("$")

    if label == "TICKER":
        upper = cleaned.upper()
        return TICKER_MAP.get(upper, upper)

    if label == "ORG":
        lower = cleaned.lower()
        # Try to resolve org name to known company
        for fragment, ticker in COMPANY_TO_TICKER.items():
            if re.search(rf"\b{re.escape(fragment)}(?!\w)", lower):
                return TICKER_MAP.get(ticker, cleaned)

    if label == "RISK_FACTOR":
        return cleaned.lower()

    return cleaned


def extract_entities(text: str) -> list[ExtractedEntity]:
    nlp = get_nlp()
    doc = nlp(text)
    seen = set()
    entities = []

    for ent in doc.ents:
        if ent.label_ not in FINANCIAL_LABELS:
            continue
        normalized = normalize_entity(ent.text, ent.label_)
        dedup_key = (normalized.lower(), ent.label_)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        entities.append(ExtractedEntity(
            text=ent.text,
            label=ent.label_,
            normalizedText=normalized,
            startChar=ent.start_char,
            endChar=ent.end_char,
        ))

    return entities


def keep_filing_entities(entities: list[ExtractedEntity], source_ticker: str) -> list[ExtractedEntity]:
    """
    A filing describes the company that filed it. Keep that company, the risks and the
    regulators. Other names in the text (suppliers, laws, defined terms) are mostly noise.
    """
    company = TICKER_MAP.get(source_ticker, source_ticker)
    kept = [e for e in entities if e.label not in ("ORG", "TICKER", "PERSON")]
    kept.append(ExtractedEntity(
        text=source_ticker, label="TICKER", normalizedText=company, startChar=0, endChar=0,
    ))
    return kept


def keep_news_entities(entities: list[ExtractedEntity]) -> list[ExtractedEntity]:
    """
    Keep only companies FinSight knows. In headlines spaCy also labels words such as "EPS" or
    "Key Takeaways" as companies, and a person in the text often has no role at the company.
    """
    known = set(TICKER_MAP.values())
    return [
        e for e in entities
        if e.label != "PERSON" and (e.label not in ("ORG", "TICKER") or e.normalizedText in known)
    ]


def extract_relations(entities: list[ExtractedEntity], source_ticker: str | None) -> list[EntityRelation]:
    """Derive relations between extracted entities."""
    relations = []

    orgs = [e for e in entities if e.label in ("ORG", "TICKER")]
    risk_factors = [e for e in entities if e.label == "RISK_FACTOR"]
    persons = [e for e in entities if e.label == "PERSON"]
    regulators = [e for e in entities if e.label == "REGULATOR"]

    # Company → risk factor
    for org in orgs:
        for risk in risk_factors:
            relations.append(EntityRelation(
                source=org.normalizedText, sourceLabel=org.label,
                relation="HAS_RISK_FACTOR",
                target=risk.normalizedText, targetLabel="RISK_FACTOR",
            ))

    # Company → regulator (mentioned together = regulatory exposure)
    for org in orgs:
        for reg in regulators:
            relations.append(EntityRelation(
                source=org.normalizedText, sourceLabel=org.label,
                relation="MENTIONED_WITH_REGULATOR",
                target=reg.normalizedText, targetLabel="REGULATOR",
            ))

    # Person → company (executive relationship)
    if source_ticker and persons:
        company = TICKER_MAP.get(source_ticker, source_ticker)
        for person in persons:
            relations.append(EntityRelation(
                source=person.normalizedText, sourceLabel="PERSON",
                relation="ASSOCIATED_WITH",
                target=company, targetLabel="ORG",
            ))

    return relations
