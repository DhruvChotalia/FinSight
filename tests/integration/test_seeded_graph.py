"""
News about the companies in scripts/seed_neo4j.py must attach to the seeded nodes.
The seed script, the NLP pipeline and the knowledge graph each hold company names,
and the graph rejects a second name for the same ticker.
"""
import asyncio
import importlib.util
from collections import Counter
from pathlib import Path

import pytest
from httpx import AsyncClient
from neo4j import GraphDatabase

from conftest import NEO4J_PASSWORD

pytestmark = [pytest.mark.asyncio(scope="session"), pytest.mark.timeout(180)]

_spec = importlib.util.spec_from_file_location(
    "seed_neo4j", Path(__file__).resolve().parents[2] / "scripts" / "seed_neo4j.py"
)
seed_neo4j = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed_neo4j)


@pytest.fixture(scope="module")
def seeded_graph(graph_client: AsyncClient, neo4j_uri: str):
    """The demo graph. Emptied afterwards: its curated scores would affect other tests."""
    seed_neo4j.URI, seed_neo4j.AUTH = neo4j_uri, ("neo4j", NEO4J_PASSWORD)
    loop = asyncio.new_event_loop()
    loop.run_until_complete(seed_neo4j.seed())
    loop.close()
    yield graph_client
    with GraphDatabase.driver(neo4j_uri, auth=seed_neo4j.AUTH) as driver:
        driver.execute_query("MATCH (n) DETACH DELETE n")


async def test_every_seeded_fact_has_a_source_and_date(seeded_graph: AsyncClient, neo4j_uri: str):
    """The README promises this. Also checks the node and relationship counts it quotes."""
    facts = """
        MATCH (r:RiskFactor)
        RETURN 'risk factor' AS kind, r.description AS fact, r.source_url AS url, r.as_of AS as_of
        UNION ALL MATCH (a:Alert)
        RETURN 'alert' AS kind, a.title AS fact, a.source_url AS url, a.as_of AS as_of
        UNION ALL MATCH (c:Company)-[l:REGULATED_BY]->(r)
        RETURN 'regulator' AS kind, c.ticker + ' ' + r.name AS fact, l.source_url AS url, l.as_of AS as_of
        UNION ALL MATCH ()-[l:RELATED_TO]->()
        RETURN 'relationship' AS kind, l.description AS fact, l.source_url AS url, l.as_of AS as_of
    """
    with GraphDatabase.driver(neo4j_uri, auth=seed_neo4j.AUTH) as driver:
        rows = driver.execute_query(facts).records
        nodes = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
        rels = driver.execute_query("MATCH ()-[r]->() RETURN count(r) AS n").records[0]["n"]

    unsourced = [(r["kind"], r["fact"]) for r in rows
                 if not (r["url"] or "").startswith("https://") or r["as_of"] is None]
    assert unsourced == []
    assert Counter(r["kind"] for r in rows) == {
        "risk factor": 33, "regulator": 38, "relationship": 10, "alert": 8,
    }
    assert (nodes, rels) == (71, 89)


@pytest.mark.parametrize("company", seed_neo4j.COMPANIES, ids=lambda c: c["ticker"])
async def test_news_attaches_to_seeded_company(
    nlp_client: AsyncClient, seeded_graph: AsyncClient, company: dict
):
    ticker, name = company["ticker"], company["name"]
    before = (await seeded_graph.get(f"/company/{ticker}/risk-profile")).json()
    assert before["companyName"] == name

    processed = (await nlp_client.post("/process", json={
        "eventId": f"seeded-{ticker}", "source": "news", "ticker": ticker,
        "rawContent": f"Shares of {ticker} fell on Monday. {name} warned of counterparty risk.",
    })).json()
    companies = {e["normalizedText"] for e in processed["entities"] if e["label"] in ("ORG", "TICKER")}
    assert companies == {name}

    resp = await seeded_graph.post("/ingest", json=processed)
    assert resp.status_code == 202

    after = (await seeded_graph.get(f"/company/{ticker}/risk-profile")).json()
    assert after["companyName"] == name
    assert after["documentCount"] == before["documentCount"] + 1
    assert "counterparty risk" in after["riskFactors"]
    stats = (await seeded_graph.get("/graph/stats")).json()
    assert stats["companyCount"] == len(seed_neo4j.COMPANIES)
