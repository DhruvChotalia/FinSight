import logging
from neo4j import AsyncDriver
from .instrumentation import graph_nodes_created
from .models import ProcessedDocument, ExtractedEntity, EntityRelation

log = logging.getLogger(__name__)

# Canonical company name → ticker.
# Names must match scripts/seed_neo4j.py and the NLP pipeline's TICKER_MAP:
# the graph allows one company per ticker, so a second spelling is rejected.
COMPANY_TICKERS = {
    "Apple Inc.": "AAPL", "Tesla Inc.": "TSLA", "JPMorgan Chase & Co.": "JPM",
    "Goldman Sachs Group Inc.": "GS", "Bank of America Corporation": "BAC",
    "Microsoft Corporation": "MSFT", "Amazon.com Inc.": "AMZN", "NVIDIA Corporation": "NVDA",
    "Alphabet": "GOOGL", "Meta Platforms Inc.": "META",
    "Berkshire Hathaway Inc.": "BRK.B", "Visa": "V", "Mastercard": "MA",
    "Johnson & Johnson": "JNJ", "Walmart": "WMT", "ExxonMobil": "XOM",
}
COMPANY_NAMES = {ticker: name for name, ticker in COMPANY_TICKERS.items()}

# Company sector lookup (extend as needed)
SECTOR_MAP = {
    "Apple Inc.": "Technology", "Tesla Inc.": "Automotive/EV",
    "JPMorgan Chase & Co.": "Financial Services", "Goldman Sachs Group Inc.": "Financial Services",
    "Bank of America Corporation": "Financial Services", "Microsoft Corporation": "Technology",
    "Amazon.com Inc.": "Technology/E-Commerce", "NVIDIA Corporation": "Semiconductors",
    "Alphabet": "Technology", "Meta Platforms Inc.": "Technology",
    "Berkshire Hathaway Inc.": "Conglomerate", "Visa": "Financial Services",
    "Mastercard": "Financial Services", "Johnson & Johnson": "Healthcare",
    "Walmart": "Retail", "ExxonMobil": "Energy",
}

RISK_CATEGORIES = {
    "liquidity risk": "Financial", "credit risk": "Financial",
    "market risk": "Financial", "operational risk": "Operational",
    "interest rate risk": "Financial", "currency risk": "Financial",
    "inflation risk": "Macroeconomic", "regulatory risk": "Compliance",
    "cybersecurity risk": "Technology", "supply chain risk": "Operational",
    "geopolitical risk": "Macroeconomic", "counterparty risk": "Financial",
    "default risk": "Financial", "systemic risk": "Financial",
    "concentration risk": "Financial",
    # Risk types the LLM engine extracts from filings
    "competition risk": "Strategic", "demand risk": "Strategic", "acquisition risk": "Strategic",
    "reputational risk": "Strategic", "talent risk": "Operational", "product quality risk": "Operational",
    "legal risk": "Compliance", "privacy risk": "Compliance", "tax risk": "Compliance",
    "intellectual property risk": "Compliance", "artificial intelligence risk": "Technology",
    "macroeconomic risk": "Macroeconomic", "climate risk": "Environmental",
}


async def ingest_document(driver: AsyncDriver, doc: ProcessedDocument) -> dict:
    """
    Ingest a ProcessedDocument into Neo4j using MERGE for all nodes and relationships.
    MERGE = create if not exists, update if exists — fully idempotent.
    """
    async with driver.session() as session:
        # 1. Upsert the Document node
        await session.run(
            """
            MERGE (d:Document {eventId: $eventId})
            SET d.sourceType = $sourceType,
                d.publishedAt = $publishedAt,
                d.url = $url,
                d.rawContent = $rawContent,
                d.entityCount = $entityCount,
                d.sentiment = coalesce($sentiment, d.sentiment)   // keep the label if the model is down on a re-send
            SET d += $price
            WITH d OPTIONAL MATCH (d)-[old:MENTIONS_RISK]->()   // a re-sent document replaces its risks
            DELETE old
            """,
            eventId=doc.eventId,
            sourceType=doc.sourceType,
            publishedAt=doc.publishedAt or "",
            url=doc.url or "",
            rawContent=doc.rawContent[:2000],  # truncate for graph storage
            entityCount=doc.entityCount,
            sentiment=doc.sentiment,
            price=doc.price.model_dump() if doc.price else {},
        )

        # 2. Upsert all entity nodes and link to document
        nodes_created = 0
        for entity in doc.entities:
            await _upsert_entity_node(session, entity)
            await _link_entity_to_document(session, entity, doc.eventId)
            nodes_created += 1

        # 3. Upsert all relationships between entities
        rels_created = 0
        for relation in doc.relations:
            await _upsert_relation(session, relation)
            rels_created += 1

        # 4. If sourceTicker is known, link document to its company
        if doc.sourceTicker:
            source_name = COMPANY_NAMES.get(doc.sourceTicker, doc.sourceTicker)
            await session.run(
                """
                MATCH (d:Document {eventId: $eventId})
                MERGE (c:Company {ticker: $ticker})
                ON CREATE SET c.name = $name, c.sector = $sector
                MERGE (d)-[:PUBLISHED_BY]->(c)
                """,
                eventId=doc.eventId,
                ticker=doc.sourceTicker,
                name=source_name,
                sector=SECTOR_MAP.get(source_name, "Unknown"),
            )

    log.info(
        "Ingested eventId=%s — %d entity nodes, %d relationships",
        doc.eventId, nodes_created, rels_created,
    )
    graph_nodes_created.add(nodes_created)
    return {"eventId": doc.eventId, "nodesUpserted": nodes_created, "relsUpserted": rels_created}


async def _upsert_entity_node(session, entity: ExtractedEntity):
    label = entity.label
    name = entity.normalizedText

    if label in ("TICKER", "ORG"):
        await session.run(
            """
            MERGE (c:Company {name: $name})
            ON CREATE SET c.ticker = $ticker, c.sector = $sector, c.firstSeen = timestamp()
            ON MATCH SET  c.lastSeen = timestamp()
            """,
            name=name,
            # Unknown tickers must stay null: the uniqueness constraint rejects a second ""
            ticker=_derive_ticker(name) or None,
            sector=SECTOR_MAP.get(name, "Unknown"),
        )

    elif label == "PERSON":
        await session.run(
            """
            MERGE (p:Person {normalizedName: $name})
            ON CREATE SET p.firstSeen = timestamp()
            ON MATCH SET  p.lastSeen = timestamp()
            """,
            name=name,
        )

    elif label == "RISK_FACTOR":
        await session.run(
            """
            MERGE (r:RiskFactor {name: $name})
            ON CREATE SET r.category = $category, r.firstSeen = timestamp()
            ON MATCH SET  r.mentionCount = coalesce(r.mentionCount, 0) + 1
            """,
            name=name,
            category=RISK_CATEGORIES.get(name.lower(), "General"),
        )

    elif label == "REGULATOR":
        await session.run(
            """
            MERGE (r:Regulator {name: $name})
            ON CREATE SET r.firstSeen = timestamp()
            ON MATCH SET  r.mentionCount = coalesce(r.mentionCount, 0) + 1
            """,
            name=name,
        )


async def _link_entity_to_document(session, entity: ExtractedEntity, event_id: str):
    label = entity.label
    name = entity.normalizedText

    if label in ("TICKER", "ORG"):
        await session.run(
            """
            MATCH (d:Document {eventId: $eventId})
            MATCH (c:Company {name: $name})
            MERGE (d)-[:MENTIONS_COMPANY]->(c)
            """,
            eventId=event_id, name=name,
        )
    elif label == "PERSON":
        await session.run(
            """
            MATCH (d:Document {eventId: $eventId})
            MATCH (p:Person {normalizedName: $name})
            MERGE (d)-[:MENTIONS_PERSON]->(p)
            """,
            eventId=event_id, name=name,
        )
    elif label == "RISK_FACTOR":
        await session.run(
            """
            MATCH (d:Document {eventId: $eventId})
            MATCH (r:RiskFactor {name: $name})
            MERGE (d)-[m:MENTIONS_RISK]->(r)
            SET m.quote = $quote
            """,
            eventId=event_id, name=name, quote=entity.evidence,
        )


async def _upsert_relation(session, relation: EntityRelation):
    rel_type = relation.relation.replace(" ", "_").upper()
    src_label = _node_label(relation.sourceLabel)
    tgt_label = _node_label(relation.targetLabel)
    src_key = _node_key(relation.sourceLabel)
    tgt_key = _node_key(relation.targetLabel)

    await session.run(
        f"""
        MERGE (src:{src_label} {{{src_key}: $source}})
        MERGE (tgt:{tgt_label} {{{tgt_key}: $target}})
        MERGE (src)-[r:{rel_type}]->(tgt)
        ON CREATE SET r.weight = 1, r.firstSeen = timestamp()
        ON MATCH SET  r.weight = r.weight + 1, r.lastSeen = timestamp()
        """,
        source=relation.source,
        target=relation.target,
    )


def _node_label(entity_label: str) -> str:
    mapping = {
        "ORG": "Company", "TICKER": "Company", "PERSON": "Person",
        "RISK_FACTOR": "RiskFactor", "REGULATOR": "Regulator",
    }
    return mapping.get(entity_label, "Entity")


def _node_key(entity_label: str) -> str:
    if entity_label == "PERSON":
        return "normalizedName"
    return "name"


def _derive_ticker(company_name: str) -> str:
    return COMPANY_TICKERS.get(company_name, "")
