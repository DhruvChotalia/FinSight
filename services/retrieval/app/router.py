import logging
from fastapi import APIRouter, HTTPException, Query
from .models import ProcessedDocument, SearchResponse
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
    if mode == "vector":
        return await vector_search(q, top=top, ticker=ticker, source_type=source_type)
    elif mode == "keyword":
        return await keyword_search(q, top=top, ticker=ticker, source_type=source_type)
    else:
        return await hybrid_search(
            q,
            top=top,
            ticker=ticker,
            source_type=source_type,
            date_from=date_from,
            date_to=date_to,
            semantic=semantic,
        )


# ── Index management ──────────────────────────────────────────────────────────

@router.get("/index/stats")
async def index_stats():
    return await get_index_stats()


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    try:
        stats = await get_index_stats()
        return {"status": "ok", "service": "retrieval", "azure_search": "connected", **stats}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Azure AI Search unreachable: {e}")
