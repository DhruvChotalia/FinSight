from pydantic import BaseModel, Field
from typing import Optional


class Price(BaseModel):
    close: float
    changePercent: float            # from the previous trading day


class FinancialEvent(BaseModel):
    eventId: str
    source: str                     # "news" | "sec-filing" | "market-data"
    topic: Optional[str] = None
    rawContent: str
    ticker: Optional[str] = None
    publishedAt: Optional[str] = None
    url: Optional[str] = None
    price: Optional[Price] = None   # market-data only


class ExtractedEntity(BaseModel):
    text: str
    label: str                      # ORG, PERSON, MONEY, DATE, GPE, PERCENT, TICKER, RISK_FACTOR
    normalizedText: str             # resolved/normalized form
    startChar: int
    endChar: int
    confidence: float = 1.0
    evidence: Optional[str] = None  # sentence from the document that backs a risk


class EntityRelation(BaseModel):
    source: str                     # normalized entity text
    sourceLabel: str
    relation: str                   # e.g. "REPORTED_IN", "MENTIONED_WITH", "HAS_RISK_FACTOR"
    target: str
    targetLabel: str


class ProcessedDocument(BaseModel):
    eventId: str
    sourceTicker: Optional[str]
    sourceType: str
    publishedAt: Optional[str]
    url: Optional[str]
    rawContent: str
    entities: list[ExtractedEntity]
    relations: list[EntityRelation]
    entityCount: int = Field(default=0)
    sentiment: Optional[str] = None  # news only: Bearish | Bullish | Neutral
    price: Optional[Price] = None    # market-data only

    def model_post_init(self, __context):
        self.entityCount = len(self.entities)
