import logging
from azure.search.documents.models import VectorizedQuery
from azure.search.documents.aio import SearchClient
from . import neo4j_search
from .models import SearchResult, SearchResponse
from .embeddings import embed_query
from .search_client import INDEX_NAME, get_search_client, is_configured, search_provider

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


def _neo4j_response(query: str, rows: list[dict], mode: str) -> SearchResponse:
    results = [_parse_result({**row["chunk"], "@search.score": row["score"]}, mode) for row in rows]
    return SearchResponse(query=query, results=results, totalCount=len(results), searchMode=mode)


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
    Hybrid search: BM25 keyword search + vector search, merged by rank. On Azure AI
    Search, semantic reranking can be added on top; Neo4j has no such reranker.

    This is the primary search mode for the agent layer — returns the best of
    keyword and dense retrieval.
    """
    if search_provider() == "neo4j":
        filters = (ticker, source_type, date_from, date_to)
        by_word = await neo4j_search.keyword(query, top * 2, *filters)
        by_meaning = await neo4j_search.vector(await embed_query(query), top * 2, *filters)
        return _neo4j_response(query, neo4j_search.fuse([by_word, by_meaning], top), "hybrid")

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
    date_from: str | None = None,
    date_to: str | None = None,
) -> SearchResponse:
    """Pure vector (ANN) search — good for semantic similarity without keyword matching."""
    if search_provider() == "neo4j":
        rows = await neo4j_search.vector(await embed_query(query), top, ticker, source_type, date_from, date_to)
        return _neo4j_response(query, rows, "vector")

    client: SearchClient = get_search_client()
    odata_filter = _build_filter(ticker, source_type, date_from, date_to)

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
    date_from: str | None = None,
    date_to: str | None = None,
) -> SearchResponse:
    """Pure BM25 keyword search — fast, no embedding required."""
    if search_provider() == "neo4j":
        rows = await neo4j_search.keyword(query, top, ticker, source_type, date_from, date_to)
        return _neo4j_response(query, rows, "keyword")

    client: SearchClient = get_search_client()
    odata_filter = _build_filter(ticker, source_type, date_from, date_to)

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
    """Return the chunk count and index name from the search store."""
    if search_provider() == "neo4j":
        return {"indexName": neo4j_search.INDEX_NAME, "chunkCount": await neo4j_search.count(), "status": "ok"}

    if not is_configured():
        # No search service exists yet, so nothing can have been indexed.
        return {"indexName": INDEX_NAME, "chunkCount": 0, "status": "not_configured"}

    client: SearchClient = get_search_client()
    count = await client.get_document_count()
    return {"indexName": INDEX_NAME, "chunkCount": count, "status": "ok"}
