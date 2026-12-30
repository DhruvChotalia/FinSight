import logging
import os
import httpx
from fastapi import APIRouter, HTTPException, BackgroundTasks
from .models import FinancialEvent, ProcessedDocument
from .extractor import extract_entities, extract_relations, keep_filing_entities

log = logging.getLogger(__name__)
router = APIRouter()

GRAPH_SERVICE_URL = os.getenv("GRAPH_SERVICE_URL", "http://localhost:8002")
RETRIEVAL_SERVICE_URL = os.getenv("RETRIEVAL_SERVICE_URL", "http://localhost:8003")


async def forward_downstream(doc: ProcessedDocument):
    """Send processed document to graph service and retrieval service in parallel."""
    payload = doc.model_dump()
    async with httpx.AsyncClient(timeout=600.0) as client:
        for url, name in [
            (f"{GRAPH_SERVICE_URL}/ingest", "graph-service"),
            (f"{RETRIEVAL_SERVICE_URL}/index", "retrieval-service"),
        ]:
            try:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                log.debug("Forwarded eventId=%s to %s", doc.eventId, name)
            except Exception as e:
                log.error("Failed to forward eventId=%s to %s: %s", doc.eventId, name, e)


@router.post("/process", response_model=ProcessedDocument)
async def process_document(event: FinancialEvent, background_tasks: BackgroundTasks):
    if not event.rawContent or not event.rawContent.strip():
        raise HTTPException(status_code=422, detail="rawContent is empty")

    entities = extract_entities(event.rawContent)
    if event.source == "sec-filing" and event.ticker:
        entities = keep_filing_entities(entities, event.ticker)
    relations = extract_relations(entities, event.ticker)

    doc = ProcessedDocument(
        eventId=event.eventId,
        sourceTicker=event.ticker,
        sourceType=event.source,
        publishedAt=event.publishedAt,
        url=event.url,
        rawContent=event.rawContent,
        entities=entities,
        relations=relations,
    )

    log.info(
        "Processed eventId=%s source=%s entities=%d relations=%d",
        doc.eventId, doc.sourceType, doc.entityCount, len(doc.relations),
    )

    background_tasks.add_task(forward_downstream, doc)
    return doc


@router.get("/health")
async def health():
    return {"status": "ok", "service": "nlp-pipeline"}
