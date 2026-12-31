import logging
import os
import httpx
from . import cache
from .models import AskRequest, SummarizeRequest, ContextChunk, Citation, LLMAnswer, RiskSummary
from .prompts import (
    FINANCIAL_ANALYST_SYSTEM_PROMPT,
    build_rag_prompt,
    build_summary_prompt,
)
from .inference_client import chat_complete, model_name

log = logging.getLogger(__name__)

ANSWER_CACHE_SECONDS = 24 * 3600
RETRIEVAL_URL = os.getenv("RETRIEVAL_SERVICE_URL", "http://retrieval:8003")


async def _retrieve_chunks(
    query: str,
    top_k: int,
    ticker: str | None = None,
    source_type: str | None = None,
) -> list[ContextChunk]:
    """Call Layer 3 retrieval service for hybrid-search context chunks."""
    params: dict = {"q": query, "top": top_k, "mode": "hybrid", "semantic": "true"}
    if ticker:
        params["ticker"] = ticker
    if source_type:
        params["source_type"] = source_type

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{RETRIEVAL_URL}/search", params=params)
        response.raise_for_status()

    data = response.json()
    return [ContextChunk(**r) for r in data.get("results", [])]


async def _complete(user_message: str, temperature: float) -> tuple[str, int | None, bool]:
    """
    The model's answer, its token count, and whether it was saved earlier. The prompt contains
    the retrieved passages, so the same question gets a new answer once its documents change.
    """
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1024"))
    key = cache.make_key("answer", model_name(), FINANCIAL_ANALYST_SYSTEM_PROMPT, user_message, temperature, max_tokens)
    if saved := await cache.get(key):
        return saved["answer"], saved["tokens"], True
    answer, tokens = await chat_complete(
        system_prompt=FINANCIAL_ANALYST_SYSTEM_PROMPT, user_message=user_message,
        temperature=temperature, max_tokens=max_tokens,
    )
    await cache.put(key, {"answer": answer, "tokens": tokens}, ANSWER_CACHE_SECONDS)
    return answer, tokens, False


def _build_citations(chunks: list[ContextChunk]) -> list[Citation]:
    return [
        Citation(
            chunkId=c.chunkId,
            sourceType=c.sourceType,
            publishedAt=c.publishedAt,
            url=c.url,
            snippet=c.content[:200],
        )
        for c in chunks
    ]


def _extract_key_points(answer: str) -> list[str]:
    """Pull bullet points from the LLM response (lines starting with - or •)."""
    points = []
    for line in answer.splitlines():
        stripped = line.strip()
        if stripped.startswith(("-", "•", "*")) and len(stripped) > 3:
            points.append(stripped.lstrip("-•* ").strip())
    return points[:7]


async def answer_question(req: AskRequest) -> LLMAnswer:
    """
    Full RAG pipeline:
    1. Retrieve top-k chunks from Layer 3 (hybrid search)
    2. Build grounded prompt via Jinja2 template
    3. Call the configured chat model, or reuse its saved answer
    4. Return structured answer with citations
    """
    chunks = await _retrieve_chunks(req.query, req.top_k, req.ticker, req.source_type)
    if not chunks:
        return LLMAnswer(
            query=req.query,
            answer="No relevant documents found in the knowledge base for this query.",
            citations=[],
            ticker=req.ticker,
            model=model_name(),
            contextChunksUsed=0,
            tokensUsed=None,
        )

    user_message = build_rag_prompt(req.query, chunks)
    answer, tokens, cached = await _complete(user_message, req.temperature)

    return LLMAnswer(
        query=req.query,
        answer=answer,
        citations=_build_citations(chunks),
        ticker=req.ticker,
        model=model_name(),
        contextChunksUsed=len(chunks),
        tokensUsed=tokens,
        cached=cached,
    )


async def summarize_company(req: SummarizeRequest) -> RiskSummary:
    """
    Company focus-area summary:
    1. Retrieve chunks filtered by ticker + focus keyword
    2. Build summarization prompt
    3. Call the chat model
    4. Parse bullet points from response
    """
    chunks = await _retrieve_chunks(
        query=f"{req.ticker} {req.focus}",
        top_k=req.top_k,
        ticker=req.ticker,
    )

    if not chunks:
        return RiskSummary(
            ticker=req.ticker,
            focus=req.focus,
            summary="Insufficient documents in knowledge base for this company.",
            keyPoints=[],
            citations=[],
            model=model_name(),
        )

    user_message = build_summary_prompt(req.ticker, req.focus, chunks)
    answer, _, _ = await _complete(user_message, 0.1)

    return RiskSummary(
        ticker=req.ticker,
        focus=req.focus,
        summary=answer,
        keyPoints=_extract_key_points(answer),
        citations=_build_citations(chunks),
        model=model_name(),
    )
