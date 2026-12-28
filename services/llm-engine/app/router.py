import logging
from fastapi import APIRouter, HTTPException, Query
from .models import AskRequest, SummarizeRequest, LLMAnswer, RiskSummary
from .rag_pipeline import answer_question, summarize_company
from .inference_client import get_inference_client

log = logging.getLogger(__name__)
router = APIRouter()


# ── RAG endpoints ─────────────────────────────────────────────────────────────

@router.post("/ask", response_model=LLMAnswer)
async def ask(req: AskRequest):
    """
    Retrieval-augmented financial Q&A.
    Fetches relevant chunks from Layer 3, builds a grounded prompt,
    and returns the fine-tuned Llama 3.2 answer with citations.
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
    try:
        # Lightweight check: verify client can be initialized (no network call)
        get_inference_client()
        return {"status": "ok", "service": "llm-engine", "model": "llama-32-finsight-ft"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM client init failed: {e}")
