import logging
import time
from azure.core.exceptions import AzureError
from fastapi import APIRouter, HTTPException, Query
from .models import ProcessedDocument, SearchResponse
from .instrumentation import search_duration, search_requests
from .indexer import index_document, delete_document
from .retriever import hybrid_search, vector_search, keyword_search, get_index_stats

log = logging.getLogger(__name__)
router = APIRouter()


# ── Indexing ──────────────────────────────────────────────────────────────────

@router.post("/index", status_code=202)
async def index(doc: ProcessedDocument):
    result = await index_document(doc)
    return result


@router.delete("/index/{event_id}")
async def delete_indexed_document(event_id: str):
    deleted = await delete_document(event_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail=f"No chunks found for eventId={event_id}")
    return {"eventId": event_id, "chunksDeleted": deleted}


# ── Search ────────────────────────────────────────────────────────────────────

@router.get("/search", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=2, description="Search query"),
    top: int = Query(default=10, ge=1, le=50),
    ticker: str | None = Query(default=None, description="Filter by ticker symbol (e.g. AAPL)"),
    source_type: str | None = Query(default=None, description="Filter by source: news | filing"),
    date_from: str | None = Query(default=None, description="ISO 8601 date lower bound"),
    date_to: str | None = Query(default=None, description="ISO 8601 date upper bound"),
    mode: str = Query(default="hybrid", description="Search mode: hybrid | vector | keyword"),
    semantic: bool = Query(default=True, description="Enable Azure semantic reranking (hybrid mode only)"),
):
    search_requests.add(1, {"mode": mode})
    start = time.perf_counter()
    if mode == "vector":
        response = await vector_search(q, top=top, ticker=ticker, source_type=source_type)
    elif mode == "keyword":
        response = await keyword_search(q, top=top, ticker=ticker, source_type=source_type)
    else:
        response = await hybrid_search(
            q,
            top=top,
            ticker=ticker,
            source_type=source_type,
            date_from=date_from,
            date_to=date_to,
            semantic=semantic,
        )
    # Successful round trips only: a failed call says nothing about search latency.
    search_duration.record((time.perf_counter() - start) * 1000, {"mode": mode})
    return response


# ── Index management ──────────────────────────────────────────────────────────

@router.get("/index/stats")
async def index_stats():
    try:
        return await get_index_stats()
    except AzureError as e:
        log.warning("Azure AI Search unavailable for index stats: %s", e)
        raise HTTPException(status_code=503, detail="Azure AI Search is unavailable")


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    return {"status": "ok", "service": "retrieval"}
