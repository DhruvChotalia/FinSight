import logging
from fastapi import APIRouter, HTTPException, Query
from .models import CompanyPrice, NewsItem, ProcessedDocument, RiskEvidence, RiskProfile, GraphStats, ShortestPath, CommunityClusters
from .neo4j_client import get_driver
from .ingestion import ingest_document
from .queries import (
    get_company_news, get_company_price, get_risk_evidence, get_risk_profile, get_company_connections, get_graph_stats,
    get_shortest_path, get_top_risk_companies, get_community_clusters,
    fulltext_search,
)

log = logging.getLogger(__name__)
router = APIRouter()


# ── Ingestion ─────────────────────────────────────────────────────────────────

@router.post("/ingest", status_code=202)
async def ingest(doc: ProcessedDocument):
    result = await ingest_document(get_driver(), doc)
    return result


# ── Company queries ───────────────────────────────────────────────────────────

@router.get("/company/{ticker}/risk-profile", response_model=RiskProfile)
async def company_risk_profile(ticker: str):
    profile = await get_risk_profile(get_driver(), ticker.upper())
    if not profile:
        raise HTTPException(status_code=404, detail=f"Company {ticker} not found in graph")
    return profile


@router.get("/company/{ticker}/risk-evidence", response_model=list[RiskEvidence])
async def company_risk_evidence(ticker: str):
    return await get_risk_evidence(get_driver(), ticker.upper())


@router.get("/company/{ticker}/news", response_model=list[NewsItem])
async def company_news(ticker: str, limit: int = Query(default=10, ge=1, le=50)):
    return await get_company_news(get_driver(), ticker.upper(), limit)


@router.get("/company/{ticker}/price", response_model=CompanyPrice | None)
async def company_price(ticker: str):
    return await get_company_price(get_driver(), ticker.upper())


@router.get("/company/{ticker}/connections")
async def company_connections(ticker: str):
    connections = await get_company_connections(get_driver(), ticker.upper())
    return {"ticker": ticker.upper(), "connections": [c.model_dump() for c in connections]}


@router.get("/company/{ticker}/path-to/{target_ticker}", response_model=ShortestPath)
async def shortest_path(ticker: str, target_ticker: str):
    path = await get_shortest_path(get_driver(), ticker.upper(), target_ticker.upper())
    if not path:
        raise HTTPException(
            status_code=404,
            detail=f"No path found between {ticker} and {target_ticker} within 6 hops",
        )
    return path


# ── Risk factor queries ───────────────────────────────────────────────────────

@router.get("/risk-factor/{risk_name}/companies")
async def risk_factor_companies(
    risk_name: str,
    limit: int = Query(default=10, ge=1, le=50),
):
    companies = await get_top_risk_companies(get_driver(), risk_name, limit)
    return {"riskFactor": risk_name, "companies": companies}


# ── Graph-level analytics ─────────────────────────────────────────────────────

@router.get("/graph/stats", response_model=GraphStats)
async def graph_stats():
    return await get_graph_stats(get_driver())


@router.get("/graph/communities", response_model=CommunityClusters)
async def community_clusters():
    return await get_community_clusters(get_driver())


@router.get("/graph/search")
async def search(
    q: str = Query(..., min_length=2, description="Full-text search query"),
    limit: int = Query(default=20, ge=1, le=100),
):
    results = await fulltext_search(get_driver(), q, limit)
    return {"query": q, "results": results, "count": len(results)}


# ── Health ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    try:
        from .neo4j_client import verify_connectivity
        await verify_connectivity()
        return {"status": "ok", "service": "knowledge-graph", "neo4j": "connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Neo4j unreachable: {e}")
