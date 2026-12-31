import logging
import os
import httpx
from fastapi import APIRouter, HTTPException, BackgroundTasks
from .models import ExtractedEntity, FinancialEvent, ProcessedDocument
from .extractor import extract_entities, extract_relations, keep_filing_entities, keep_news_entities

log = logging.getLogger(__name__)
router = APIRouter()

GRAPH_SERVICE_URL = os.getenv("GRAPH_SERVICE_URL", "http://localhost:8002")
RETRIEVAL_SERVICE_URL = os.getenv("RETRIEVAL_SERVICE_URL", "http://localhost:8003")
LLM_SERVICE_URL = os.getenv("LLM_SERVICE_URL", "")   # empty: use only the fixed phrase list


async def add_llm_risks(client: httpx.AsyncClient, doc: ProcessedDocument) -> ProcessedDocument:
    """
    Replace a filing's phrase-matched risks with the ones the LLM engine found, each backed
    by a quote. If the engine is unavailable, the phrase matches stay.
    """
    if not LLM_SERVICE_URL or doc.sourceType != "sec-filing" or not doc.sourceTicker:
        return doc
    company = next(e for e in doc.entities if e.label == "TICKER")
    try:
        resp = await client.post(
            f"{LLM_SERVICE_URL}/extract-risks", json={"company": company.normalizedText, "text": doc.rawContent},
        )
        resp.raise_for_status()
        found = resp.json()["risks"]
    except Exception as e:
        log.error("Risk extraction failed for eventId=%s, using phrase matches: %s", doc.eventId, e)
        return doc

    entities = [e for e in doc.entities if e.label != "RISK_FACTOR"] + [
        ExtractedEntity(text=r["name"], label="RISK_FACTOR", normalizedText=r["name"],
                        startChar=0, endChar=0, evidence=r["quote"])
        for r in found
    ]
    return ProcessedDocument(**{
        **doc.model_dump(exclude={"entities", "relations", "entityCount"}),
        "entities": entities, "relations": extract_relations(entities, doc.sourceTicker),
    })


async def add_sentiment(client: httpx.AsyncClient, doc: ProcessedDocument) -> ProcessedDocument:
    """
    Label a news article from its headline (the first line), the kind of text the model was
    trained on. If the model is unavailable, the article is stored without a label.
    """
    if not LLM_SERVICE_URL or doc.sourceType != "news":
        return doc
    headline = doc.rawContent.strip().split("\n")[0][:1000]
    try:
        resp = await client.post(f"{LLM_SERVICE_URL}/sentiment", json={"text": headline})
        resp.raise_for_status()
        return doc.model_copy(update={"sentiment": resp.json()["label"]})
    except Exception as e:
        log.error("No sentiment for eventId=%s: %s", doc.eventId, e)
        return doc


async def forward_downstream(doc: ProcessedDocument):
    """Send the processed document to the graph service, then the retrieval service."""
    async with httpx.AsyncClient(timeout=1800.0) as client:   # rate limits can make a filing wait
        doc = await add_llm_risks(client, doc)
        payload = (await add_sentiment(client, doc)).model_dump()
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
    elif event.source in ("news", "market-data"):
        entities = keep_news_entities(entities)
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
        price=event.price,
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
