import logging
from datetime import datetime, timezone
from . import neo4j_search
from .models import ProcessedDocument, DocumentChunk
from .chunker import build_chunks
from .embeddings import embed_texts
from .instrumentation import chunks_indexed
from .search_client import get_search_client, search_provider

log = logging.getLogger(__name__)


def _to_iso_datetime(date_str: str | None) -> str | None:
    """Normalize date strings to ISO 8601 with timezone for Azure AI Search DateTimeOffset."""
    if not date_str:
        return None
    try:
        # Already full ISO 8601
        if "T" in date_str and ("Z" in date_str or "+" in date_str):
            return date_str
        # Date-only: add UTC midnight
        dt = datetime.strptime(date_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except ValueError:
        return None


async def _upload_to_azure(search_docs: list[dict], event_id: str) -> int:
    """Upload in batches of 1000 (Azure limit per request)."""
    client = get_search_client()
    batch_size = 1000
    total_uploaded = 0

    for i in range(0, len(search_docs), batch_size):
        batch = search_docs[i : i + batch_size]
        result = await client.upload_documents(documents=batch)
        succeeded = sum(1 for r in result if r.succeeded)
        failed = sum(1 for r in result if not r.succeeded)
        if failed:
            log.warning("Batch upload: %d succeeded, %d failed for eventId=%s", succeeded, failed, event_id)
        total_uploaded += succeeded
    return total_uploaded


async def index_document(doc: ProcessedDocument, max_tokens: int = 400, overlap_tokens: int = 80) -> dict:
    """
    Full pipeline: chunk → embed → upload to the search store.
    Returns summary stats.
    """
    chunks: list[DocumentChunk] = build_chunks(doc, max_tokens, overlap_tokens)
    log.info("Document %s split into %d chunks", doc.eventId, len(chunks))

    # Embed all chunks in batches
    contents = [c.content for c in chunks]
    vectors = await embed_texts(contents)

    # Attach vectors to chunks
    for chunk, vector in zip(chunks, vectors):
        chunk.contentVector = vector

    # Build the search documents
    search_docs = []
    for chunk in chunks:
        search_docs.append({
            "chunkId": chunk.chunkId,
            "eventId": chunk.eventId,
            "content": chunk.content,
            "contentVector": chunk.contentVector,
            "ticker": chunk.ticker,
            "sourceType": chunk.sourceType,
            "publishedAt": _to_iso_datetime(chunk.publishedAt),
            "chunkIndex": chunk.chunkIndex,
            "totalChunks": chunk.totalChunks,
            "tokenCount": chunk.tokenCount,
            "entities": chunk.entities,
            "url": chunk.url or "",
        })

    if search_provider() == "neo4j":
        total_uploaded = await neo4j_search.upload(search_docs)
    else:
        total_uploaded = await _upload_to_azure(search_docs, doc.eventId)

    chunks_indexed.add(total_uploaded)
    log.info("Indexed %d/%d chunks for eventId=%s", total_uploaded, len(chunks), doc.eventId)
    return {
        "eventId": doc.eventId,
        "chunksCreated": len(chunks),
        "chunksIndexed": total_uploaded,
        "ticker": doc.sourceTicker,
    }


async def delete_document(event_id: str) -> int:
    """Delete all chunks for a given eventId from the index."""
    if search_provider() == "neo4j":
        return await neo4j_search.delete(event_id)

    client = get_search_client()

    # Collect all chunk IDs for this event
    results = await client.search(
        search_text="*",
        filter=f"eventId eq '{event_id}'",
        select=["chunkId"],
    )
    chunk_ids = [{"chunkId": r["chunkId"]} async for r in results]

    if not chunk_ids:
        return 0

    await client.delete_documents(documents=chunk_ids)
    log.info("Deleted %d chunks for eventId=%s", len(chunk_ids), event_id)
    return len(chunk_ids)
