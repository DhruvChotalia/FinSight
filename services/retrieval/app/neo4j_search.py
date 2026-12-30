"""
Document search inside the Neo4j database FinSight already runs: the free
alternative to Azure AI Search. Each chunk is a :Chunk node with a full-text index
(BM25 keyword search) and a vector index (HNSW search by meaning).
"""

import logging
import os
import re

from neo4j import AsyncDriver, AsyncGraphDatabase

from .embeddings import DIMENSIONS

log = logging.getLogger(__name__)

INDEX_NAME = "finsight-chunks"
RRF_K = 60   # standard constant for reciprocal rank fusion

SCHEMA = [
    "CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunkId IS UNIQUE",
    "CREATE INDEX chunk_event_index IF NOT EXISTS FOR (c:Chunk) ON (c.eventId)",
    "CREATE INDEX chunk_ticker_index IF NOT EXISTS FOR (c:Chunk) ON (c.ticker)",
    "CREATE FULLTEXT INDEX chunk_fulltext IF NOT EXISTS FOR (c:Chunk) ON EACH [c.content] "
    "OPTIONS {indexConfig: {`fulltext.analyzer`: 'english'}}",
    "CREATE VECTOR INDEX chunk_vector IF NOT EXISTS FOR (c:Chunk) ON (c.contentVector) "
    f"OPTIONS {{indexConfig: {{`vector.dimensions`: {DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}",
]

FILTER = """
    ($ticker IS NULL OR c.ticker = $ticker)
    AND ($sourceType IS NULL OR c.sourceType = $sourceType)
    AND ($dateFrom IS NULL OR left(c.publishedAt, 10) >= $dateFrom)
    AND ($dateTo IS NULL OR left(c.publishedAt, 10) <= $dateTo)
"""
RETURN = """
    RETURN c {.chunkId, .eventId, .content, .ticker, .sourceType, .publishedAt, .url, .entities} AS chunk, score
    ORDER BY score DESC LIMIT $top
"""
KEYWORD_QUERY = f"""
    CALL db.index.fulltext.queryNodes('chunk_fulltext', $text) YIELD node AS c, score
    WHERE {FILTER} {RETURN}
"""
VECTOR_QUERY = f"""
    CALL db.index.vector.queryNodes('chunk_vector', $top, $vector) YIELD node AS c, score
    {RETURN}
"""
# The vector index can't filter, and filtering its results afterwards could leave too
# few. A filtered search therefore compares against every matching chunk instead.
FILTERED_VECTOR_QUERY = f"""
    MATCH (c:Chunk) WHERE {FILTER}
    WITH c, vector.similarity.cosine(c.contentVector, $vector) AS score
    {RETURN}
"""

_driver: AsyncDriver | None = None
_schema_ready = False


def _get_driver() -> AsyncDriver:
    global _driver
    if _driver is None:
        _driver = AsyncGraphDatabase.driver(
            os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
        )
    return _driver


async def _run(query: str, **params) -> list[dict]:
    """Run one query, creating the indexes first if this is the first query since startup."""
    await ensure_index_exists()
    records, _, _ = await _get_driver().execute_query(query, params)
    return [r.data() for r in records]


async def ensure_index_exists() -> None:
    global _schema_ready
    if _schema_ready:
        return
    for statement in SCHEMA:
        await _get_driver().execute_query(statement)
    await _get_driver().execute_query("CALL db.awaitIndexes(60)")
    _schema_ready = True


async def upload(chunks: list[dict]) -> int:
    """Replace the document's chunks in one transaction, so a re-sent document never leaves old ones behind."""
    if not chunks:
        return 0
    rows = await _run(
        """
        OPTIONAL MATCH (old:Chunk {eventId: $eventId}) WHERE NOT old.chunkId IN $ids
        DETACH DELETE old
        WITH DISTINCT 1 AS done
        UNWIND $chunks AS chunk
        MERGE (c:Chunk {chunkId: chunk.chunkId})
        SET c = chunk
        RETURN count(c) AS saved
        """,
        eventId=chunks[0]["eventId"], ids=[c["chunkId"] for c in chunks], chunks=chunks,
    )
    return rows[0]["saved"]


async def delete(event_id: str) -> int:
    rows = await _run(
        "MATCH (c:Chunk {eventId: $eventId}) WITH collect(c) AS found "
        "FOREACH (c IN found | DETACH DELETE c) RETURN size(found) AS deleted",
        eventId=event_id,
    )
    return rows[0]["deleted"]


async def count() -> int:
    return (await _run("MATCH (c:Chunk) RETURN count(c) AS total"))[0]["total"]


def _filters(ticker, source_type, date_from, date_to) -> dict:
    return {
        "ticker": ticker.upper() if ticker else None,
        "sourceType": source_type or None,
        "dateFrom": date_from[:10] if date_from else None,
        "dateTo": date_to[:10] if date_to else None,
    }


async def keyword(query: str, top: int, ticker=None, source_type=None, date_from=None, date_to=None) -> list[dict]:
    # Keep only plain lower-case words, so nothing in the question is read as Lucene query syntax
    text = " ".join(re.findall(r"\w+", query.lower()))
    if not text:
        return []
    return await _run(KEYWORD_QUERY, text=text, top=top, **_filters(ticker, source_type, date_from, date_to))


async def vector(embedding: list[float], top: int, ticker=None, source_type=None, date_from=None, date_to=None) -> list[dict]:
    filters = _filters(ticker, source_type, date_from, date_to)
    query = FILTERED_VECTOR_QUERY if any(filters.values()) else VECTOR_QUERY
    return await _run(query, vector=embedding, top=top, **filters)


def fuse(rankings: list[list[dict]], top: int) -> list[dict]:
    """
    Reciprocal rank fusion, the method Azure AI Search uses for hybrid search: a chunk
    earns 1 / (60 + rank) from each list, so chunks that both searches rank high win.
    """
    scores: dict[str, float] = {}
    chunks: dict[str, dict] = {}
    for ranking in rankings:
        for rank, row in enumerate(ranking, start=1):
            chunk_id = row["chunk"]["chunkId"]
            chunks[chunk_id] = row["chunk"]
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (RRF_K + rank)
    best = sorted(scores, key=scores.get, reverse=True)[:top]
    return [{"chunk": chunks[i], "score": scores[i]} for i in best]


async def close() -> None:
    global _driver, _schema_ready
    if _driver:
        await _driver.close()
    _driver, _schema_ready = None, False
