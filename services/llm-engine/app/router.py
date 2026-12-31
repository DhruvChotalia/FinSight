import logging
from fastapi import APIRouter, HTTPException, Query
from .models import AskRequest, SummarizeRequest, LLMAnswer, RiskSummary, RiskExtraction, RiskExtractionRequest, Sentiment, SentimentRequest
from .rag_pipeline import answer_question, summarize_company
from .inference_client import model_name
from .risk_extractor import extract_risks
from .sentiment import MODEL_NAME, SentimentUnavailable, classify

log = logging.getLogger(__name__)
router = APIRouter()


# ── RAG endpoints ─────────────────────────────────────────────────────────────

@router.post("/ask", response_model=LLMAnswer)
async def ask(req: AskRequest):
    """
    Retrieval-augmented financial Q&A.
    Fetches relevant chunks from Layer 3, builds a grounded prompt,
    and returns the chat model's answer with citations.
    """
    try:
        return await answer_question(req)
    except Exception as e:
        log.exception("RAG pipeline error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/summarize", response_model=RiskSummary)
async def summarize(req: SummarizeRequest):
    """
    Company focus-area summary (risk | performance | regulatory | sentiment).
    Retrieves top-k chunks for the ticker and returns a structured LLM summary.
    """
    try:
        return await summarize_company(req)
    except Exception as e:
        log.exception("Summarize pipeline error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-risks", response_model=RiskExtraction)
async def extract_filing_risks(req: RiskExtractionRequest):
    """Risks described in a filing, each backed by a sentence copied from it."""
    try:
        return await extract_risks(req.company, req.text)
    except Exception as e:
        log.exception("Risk extraction error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sentiment", response_model=Sentiment)
async def news_sentiment(req: SentimentRequest):
    """Sentiment of a headline, from FinSight's own fine-tuned model."""
    try:
        return Sentiment(label=await classify(req.text), model=MODEL_NAME)
    except SentimentUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/analyze/{ticker}", response_model=LLMAnswer)
async def analyze_ticker(
    ticker: str,
    focus: str = Query(default="risk", description="risk | performance | regulatory | sentiment"),
    top_k: int = Query(default=8, ge=1, le=20),
):
    """Convenience endpoint: /analyze/AAPL?focus=risk — no request body needed."""
    req = AskRequest(
        query=f"Analyze the {focus} profile of {ticker.upper()} based on recent filings and news.",
        ticker=ticker.upper(),
        top_k=top_k,
    )
    try:
        return await answer_question(req)
    except Exception as e:
        log.exception("Analyze endpoint error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    return {"status": "ok", "service": "llm-engine", "model": model_name()}
