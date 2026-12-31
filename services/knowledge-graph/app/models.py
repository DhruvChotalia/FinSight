from pydantic import BaseModel
from typing import Optional


# ── Inbound (from NLP pipeline) ───────────────────────────────────────────────

class ExtractedEntity(BaseModel):
    text: str
    label: str
    normalizedText: str
    startChar: int
    endChar: int
    confidence: float = 1.0
    evidence: Optional[str] = None  # sentence from the document that backs a risk


class Price(BaseModel):
    close: float
    changePercent: float            # from the previous trading day


class EntityRelation(BaseModel):
    source: str
    sourceLabel: str
    relation: str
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
    entityCount: int = 0
    sentiment: Optional[str] = None  # news only: Bearish | Bullish | Neutral
    price: Optional[Price] = None    # market-data only


# ── Outbound (query responses) ────────────────────────────────────────────────

class RiskProfile(BaseModel):
    ticker: str
    companyName: str
    riskFactors: list[str]
    regulatoryExposures: list[str]          # regulators with authority over the company
    mentionedRegulators: list[str] = []     # regulators and rules its documents mention
    associatedPersons: list[str]
    documentCount: int
    riskScore: float                # derived from degree centrality


class RiskEvidence(BaseModel):
    risk: str
    quote: str                      # sentence copied from the filing
    publishedAt: Optional[str]
    url: Optional[str]


class NewsItem(BaseModel):
    headline: str
    sentiment: Optional[str]        # empty if the model was unavailable
    publishedAt: Optional[str]
    url: Optional[str]


class CompanyPrice(Price):
    tradingDay: str


class CompanyConnection(BaseModel):
    ticker: str
    name: str
    sharedRiskFactors: list[str]
    connectionStrength: int         # number of shared risk factors


class GraphStats(BaseModel):
    totalNodes: int
    totalRelationships: int
    companyCount: int
    personCount: int
    riskFactorCount: int
    documentCount: int


class ShortestPath(BaseModel):
    sourceTicker: str
    targetTicker: str
    pathLength: int
    path: list[dict]                # list of {node, label, relationship}


class CommunityClusters(BaseModel):
    method: str                     # louvain, or shared-risk when GDS is missing
    clusters: list[dict]            # [{clusterId, companies, dominantRisk}]
    totalClusters: int
