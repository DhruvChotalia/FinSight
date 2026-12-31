from pydantic import BaseModel, Field
from typing import Optional


# ── Requests ──────────────────────────────────────────────────────────────────

class AskRequest(BaseModel):
    query: str = Field(..., min_length=5, description="Natural language financial question")
    ticker: Optional[str] = Field(None, description="Narrow retrieval to a specific company")
    source_type: Optional[str] = Field(None, description="news | sec-filing")
    top_k: int = Field(default=6, ge=1, le=20, description="Number of context chunks to retrieve")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)


class SummarizeRequest(BaseModel):
    ticker: str = Field(..., description="Company ticker to summarize")
    focus: str = Field(
        default="risk",
        description="Aspect to summarize: risk | performance | regulatory | sentiment",
    )
    top_k: int = Field(default=8, ge=1, le=20)


# ── Retrieved context ─────────────────────────────────────────────────────────

class ContextChunk(BaseModel):
    chunkId: str
    content: str
    score: float
    ticker: Optional[str]
    sourceType: str
    publishedAt: Optional[str]
    url: Optional[str]
    entities: list[str]


# ── Responses ─────────────────────────────────────────────────────────────────

class Citation(BaseModel):
    chunkId: str
    sourceType: str
    publishedAt: Optional[str]
    url: Optional[str]
    snippet: str                    # First 200 chars of the chunk


class LLMAnswer(BaseModel):
    query: str
    answer: str
    citations: list[Citation]
    ticker: Optional[str]
    model: str
    contextChunksUsed: int
    tokensUsed: Optional[int]
    cached: bool = False            # a saved answer: the model wasn't called again


class RiskSummary(BaseModel):
    ticker: str
    focus: str
    summary: str
    keyPoints: list[str]
    citations: list[Citation]
    model: str


# ── Risk extraction ───────────────────────────────────────────────────────────

class RiskExtractionRequest(BaseModel):
    company: str
    text: str = Field(..., min_length=1)


class ExtractedRisk(BaseModel):
    name: str
    quote: str                      # sentence copied from the text


class RiskExtraction(BaseModel):
    risks: list[ExtractedRisk]
    rejected: int                   # risks dropped because their quote isn't in the text


# ── News sentiment ────────────────────────────────────────────────────────────

class SentimentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000, description="A headline or short post")


class Sentiment(BaseModel):
    label: str                      # Bearish | Bullish | Neutral
    model: str


# ── Fine-tuning dataset ───────────────────────────────────────────────────────

class TrainingExample(BaseModel):
    messages: list[dict]            # OpenAI/Llama chat format: role + content


class DatasetStats(BaseModel):
    totalExamples: int
    outputPath: str
    tickers: list[str]
    sourceTypes: list[str]
