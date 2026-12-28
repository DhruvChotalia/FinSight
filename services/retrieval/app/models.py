from pydantic import BaseModel, Field
from typing import Optional


# ── Inbound (from NLP pipeline) ───────────────────────────────────────────────

class ExtractedEntity(BaseModel):
    text: str
    label: str
    normalizedText: str
    startChar: int
    endChar: int
    confidence: float = 1.0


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


# ── Internal ──────────────────────────────────────────────────────────────────

class DocumentChunk(BaseModel):
    chunkId: str                        # {eventId}_chunk_{index}
    eventId: str
    content: str
    chunkIndex: int
    totalChunks: int
    tokenCount: int
    ticker: Optional[str]
    sourceType: str
    publishedAt: Optional[str]
    url: Optional[str]
    entities: list[str] = Field(default_factory=list)   # normalized entity names in this chunk
    contentVector: Optional[list[float]] = None


# ── Outbound (search results) ─────────────────────────────────────────────────

class SearchResult(BaseModel):
    chunkId: str
    eventId: str
    content: str
    score: float
    ticker: Optional[str]
    sourceType: str
    publishedAt: Optional[str]
    url: Optional[str]
    entities: list[str]
    searchMode: str                     # "hybrid" | "vector" | "keyword" | "semantic"


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    totalCount: int
    searchMode: str


class IndexStats(BaseModel):
    indexName: str
    documentCount: int
    chunkCount: int
    storageSizeMb: float
