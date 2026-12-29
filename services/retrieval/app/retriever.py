import logging
from azure.search.documents.models import VectorizedQuery
from azure.search.documents.aio import SearchClient
from .models import SearchResult, SearchResponse
from .embeddings import embed_query
from .search_client import INDEX_NAME, get_search_client, is_configured

log = logging.getLogger(__name__)

SELECT_FIELDS = ["chunkId", "eventId", "content", "ticker", "sourceType", "publishedAt", "url", "entities"]


def _build_filter(ticker: str | None, source_type: str | None, date_from: str | None, date_to: str | None) -> str | None:
    clauses = []
    if ticker:
        clauses.append(f"ticker eq '{ticker.upper()}'")
    if source_type:
        clauses.append(f"sourceType eq '{source_type}'")
    if date_from:
        clauses.append(f"publishedAt ge {date_from}")
    if date_to:
        clauses.append(f"publishedAt le {date_to}")
    return " and ".join(clauses) if clauses else None


def _parse_result(r: dict, mode: str) -> SearchResult:
    return SearchResult(
        chunkId=r["chunkId"],
        eventId=r["eventId"],
        content=r["content"],
        score=r.get("@search.score", 0.0),
        ticker=r.get("ticker"),
        sourceType=r.get("sourceType", ""),
        publishedAt=r.get("publishedAt"),
        url=r.get("url"),
        entities=r.get("entities") or [],
        searchMode=mode,
    )


async def hybrid_search(
    query: str,
    top: int = 10,
    ticker: str | None = None,
    source_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    semantic: bool = True,
) -> SearchResponse:
    """
    Hybrid search: BM25 keyword search + HNSW vector search, optionally with
    Azure AI Search semantic reranking on top.

    This is the primary search mode for the agent layer — returns the best of
    keyword and dense retrieval, then re-ranks by semantic relevance.
    """
    client: SearchClient = get_search_client()
    odata_filter = _build_filter(ticker, source_type, date_from, date_to)

    query_vector = await embed_query(query)
    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=top * 2,          # over-fetch, let reranker trim
        fields="contentVector",
    )

    search_kwargs = dict(
        search_text=query,
        vector_queries=[vector_query],
        select=SELECT_FIELDS,
        top=top,
        filter=odata_filter,
    )

    if semantic:
        search_kwargs["query_type"] = "semantic"
        search_kwargs["semantic_configuration_name"] = "semantic-config"
        search_kwargs["query_caption"] = "extractive"
        search_kwargs["query_answer"] = "extractive"

    results = []
    async for r in await client.search(**search_kwargs):
        results.append(_parse_result(r, "hybrid" if not semantic else "hybrid+semantic"))

    return SearchResponse(
        query=query,
        results=results,
        totalCount=len(results),
        searchMode="hybrid+semantic" if semantic else "hybrid",
    )


async def vector_search(
    query: str,
    top: int = 10,
    ticker: str | None = None,
    source_type: str | None = None,
) -> SearchResponse:
    """Pure vector (ANN) search — good for semantic similarity without keyword matching."""
    client: SearchClient = get_search_client()
    odata_filter = _build_filter(ticker, source_type, None, None)

    query_vector = await embed_query(query)
    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=top,
        fields="contentVector",
    )

    results = []
    async for r in await client.search(
        search_text=None,
        vector_queries=[vector_query],
        select=SELECT_FIELDS,
        top=top,
        filter=odata_filter,
    ):
        results.append(_parse_result(r, "vector"))

    return SearchResponse(query=query, results=results, totalCount=len(results), searchMode="vector")


async def keyword_search(
    query: str,
    top: int = 10,
    ticker: str | None = None,
    source_type: str | None = None,
) -> SearchResponse:
    """Pure BM25 keyword search — fast, no embedding required."""
    client: SearchClient = get_search_client()
    odata_filter = _build_filter(ticker, source_type, None, None)

    results = []
    async for r in await client.search(
        search_text=query,
        select=SELECT_FIELDS,
        top=top,
        filter=odata_filter,
    ):
        results.append(_parse_result(r, "keyword"))

    return SearchResponse(query=query, results=results, totalCount=len(results), searchMode="keyword")


async def get_index_stats() -> dict:
    """Return document count and index name from Azure AI Search."""
    if not is_configured():
        # No search service exists yet, so nothing can have been indexed.
        return {"indexName": INDEX_NAME, "chunkCount": 0, "status": "not_configured"}

    client: SearchClient = get_search_client()
    count = await client.get_document_count()
    return {"indexName": INDEX_NAME, "chunkCount": count, "status": "ok"}
