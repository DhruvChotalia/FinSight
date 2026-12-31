"""
Integration tests for the knowledge-graph service against a real Neo4j container.
Covers the full ingest → query pipeline: document ingestion, risk profiling,
company connections, shortest path, community detection.
"""
import asyncio

import pytest
from httpx import AsyncClient


pytestmark = [pytest.mark.asyncio(scope="session"), pytest.mark.timeout(180)]


class TestHealthCheck:
    async def test_health_returns_ok(self, graph_client: AsyncClient):
        resp = await graph_client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["neo4j"] == "connected"


class TestDocumentIngestion:
    async def test_ingest_single_document(
        self, graph_client: AsyncClient, sample_document: dict
    ):
        resp = await graph_client.post("/ingest", json=sample_document)
        assert resp.status_code == 202
        data = resp.json()
        assert data["nodesUpserted"] == len(sample_document["entities"])
        assert data["relsUpserted"] == len(sample_document["relations"])
        assert data["eventId"] == sample_document["eventId"]

    async def test_ingest_idempotent(
        self, graph_client: AsyncClient, sample_document: dict
    ):
        """Second ingest of same doc must MERGE, not duplicate."""
        await graph_client.post("/ingest", json=sample_document)
        stats_before = (await graph_client.get("/graph/stats")).json()
        resp = await graph_client.post("/ingest", json=sample_document)
        assert resp.status_code == 202
        assert (await graph_client.get("/graph/stats")).json() == stats_before

        profile = await graph_client.get(f"/company/{sample_document['sourceTicker']}/risk-profile")
        assert profile.status_code == 200
        data = profile.json()
        # Relationship weights increment on merge but nodes stay unique
        assert len(data["riskFactors"]) == len(set(data["riskFactors"]))

    async def test_news_keeps_its_sentiment(self, graph_client: AsyncClient, sample_document: dict):
        article = {**sample_document, "eventId": "news-sentiment-1", "sourceType": "news", "sentiment": "Bullish",
                   "rawContent": "Apple beats estimates\nSales rose.", "url": "https://news.test/1"}
        await graph_client.post("/ingest", json=article)
        await graph_client.post("/ingest", json={**article, "sentiment": None})   # the model was down on a re-send

        news = (await graph_client.get(f"/company/{article['sourceTicker']}/news")).json()
        item = next(n for n in news if n["url"] == article["url"])
        assert (item["headline"], item["sentiment"]) == ("Apple beats estimates", "Bullish")

    async def test_a_newer_price_replaces_the_old_one(self, graph_client: AsyncClient, sample_document: dict):
        ticker = sample_document["sourceTicker"]
        for day, close in [("2026-12-29", 300.0), ("2026-12-30", 308.22)]:
            await graph_client.post("/ingest", json={
                **sample_document, "eventId": f"market-{ticker}", "sourceType": "market-data", "publishedAt": day,
                "price": {"close": close, "changePercent": -0.95},
            })
        assert (await graph_client.get(f"/company/{ticker}/price")).json() == {
            "close": 308.22, "changePercent": -0.95, "tradingDay": "2026-12-30"}
        assert (await graph_client.get("/company/NOPRICE/price")).json() is None

    async def test_ingest_multiple_documents_same_ticker(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
        sample_document_msft: dict,
    ):
        await graph_client.post("/ingest", json=sample_document)
        await graph_client.post("/ingest", json=sample_document_msft)

        aapl = await graph_client.get("/company/AAPL/risk-profile")
        msft = await graph_client.get("/company/MSFT/risk-profile")
        assert aapl.status_code == 200
        assert msft.status_code == 200


    async def test_ingest_several_companies_without_a_known_ticker(
        self, graph_client: AsyncClient
    ):
        """Unlisted companies have no ticker and must not collide with each other."""
        for i, name in enumerate(["Acme Holdings", "Globex Partners"]):
            resp = await graph_client.post("/ingest", json={
                "eventId": f"unlisted-{i}", "sourceTicker": None, "sourceType": "news",
                "publishedAt": None, "url": None, "rawContent": f"{name} opened an office.",
                "entities": [{"text": name, "label": "ORG", "normalizedText": name,
                              "startChar": 0, "endChar": len(name)}],
                "relations": [],
            })
            assert resp.status_code == 202


class TestRiskProfile:
    async def test_risk_profile_contains_factors(
        self, graph_client: AsyncClient, sample_document: dict
    ):
        await graph_client.post("/ingest", json=sample_document)
        resp = await graph_client.get("/company/AAPL/risk-profile")
        assert resp.status_code == 200
        data = resp.json()

        assert data["ticker"] == "AAPL"
        assert data["riskScore"] >= 0.0
        assert data["riskScore"] <= 10.0
        assert "regulatory risk" in data["riskFactors"]
        assert "Credit risk" in data["riskFactors"]

    async def test_risk_profile_contains_regulators(
        self, graph_client: AsyncClient, sample_document: dict
    ):
        await graph_client.post("/ingest", json=sample_document)
        resp = await graph_client.get("/company/AAPL/risk-profile")
        data = resp.json()
        assert {"SEC", "FTC"} <= set(data["mentionedRegulators"])
        assert data["regulatoryExposures"] == []   # a mention doesn't mean "regulated by"

    async def test_unknown_ticker_returns_404(self, graph_client: AsyncClient):
        resp = await graph_client.get("/company/ZZZZZ/risk-profile")
        assert resp.status_code == 404

    async def test_risk_score_increases_with_more_factors(self, graph_client: AsyncClient):
        """Ingesting a second doc with new risk factors must raise the score."""
        # Uses a company no other test ingests: scores are capped at 10
        async def profile_after(event_id: str, risks: list[str]) -> dict:
            resp = await graph_client.post("/ingest", json={
                "eventId": event_id, "sourceTicker": "NVDA", "sourceType": "news",
                "publishedAt": None, "url": None, "rawContent": "NVIDIA update",
                "entities": [{"text": "NVDA", "label": "TICKER", "normalizedText": "NVIDIA Corporation",
                              "startChar": 0, "endChar": 4}],
                "relations": [{"source": "NVIDIA Corporation", "sourceLabel": "TICKER",
                               "relation": "HAS_RISK_FACTOR",
                               "target": risk, "targetLabel": "RISK_FACTOR"} for risk in risks],
            })
            assert resp.status_code == 202
            return (await graph_client.get("/company/NVDA/risk-profile")).json()

        before = await profile_after("test-score-1", ["market risk"])
        after = await profile_after("test-score-2", ["liquidity risk", "operational risk"])
        assert after["riskScore"] > before["riskScore"]


class TestCompanyConnections:
    async def test_shared_risk_factor_creates_connection(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
        sample_document_msft: dict,
    ):
        """AAPL and MSFT both have 'regulatory risk' → they should be connected."""
        await graph_client.post("/ingest", json=sample_document)
        await graph_client.post("/ingest", json=sample_document_msft)

        resp = await graph_client.get("/company/AAPL/connections")
        assert resp.status_code == 200
        data = resp.json()
        tickers = [c["ticker"] for c in data["connections"]]
        assert "MSFT" in tickers

    async def test_connection_includes_shared_risks(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
        sample_document_msft: dict,
    ):
        await graph_client.post("/ingest", json=sample_document)
        await graph_client.post("/ingest", json=sample_document_msft)

        resp = await graph_client.get("/company/AAPL/connections")
        data = resp.json()
        msft_conn = next(c for c in data["connections"] if c["ticker"] == "MSFT")
        assert "regulatory risk" in msft_conn["sharedRiskFactors"]


class TestShortestPath:
    async def test_shortest_path_between_connected_tickers(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
        sample_document_msft: dict,
    ):
        await graph_client.post("/ingest", json=sample_document)
        await graph_client.post("/ingest", json=sample_document_msft)

        resp = await graph_client.get("/company/AAPL/path-to/MSFT")
        assert resp.status_code == 200
        path = resp.json()["path"]
        # AAPL → shared node → MSFT
        assert [path[0]["node"], path[-1]["node"]] == ["Apple Inc.", "Microsoft Corporation"]
        assert len(path) == 3


class TestCommunities:
    async def test_companies_sharing_risks_form_one_group(self, graph_client: AsyncClient):
        risks = {
            "JPMorgan Chase & Co.": ["branch closures", "mortgage defaults"],
            "Bank of America Corporation": ["branch closures", "mortgage defaults"],
            "Tesla Inc.": ["battery shortages"],
        }
        for company, names in risks.items():
            resp = await graph_client.post("/ingest", json={
                "eventId": f"community-{company}", "sourceTicker": None, "sourceType": "news",
                "publishedAt": None, "url": None, "rawContent": company,
                "entities": [{"text": company, "label": "ORG", "normalizedText": company,
                              "startChar": 0, "endChar": len(company)}],
                "relations": [{"source": company, "sourceLabel": "ORG", "relation": "HAS_RISK_FACTOR",
                               "target": risk, "targetLabel": "RISK_FACTOR"} for risk in names],
            })
            assert resp.status_code == 202

        # Several at once: requests used to share one projection name and break each other
        replies = await asyncio.gather(*(graph_client.get("/graph/communities") for _ in range(4)))
        for reply in replies:
            data = reply.json()
            assert data["method"] == "louvain"
            group = next(c["companies"] for c in data["clusters"] if "JPM" in c["companies"])
            assert "BAC" in group
            assert "TSLA" not in group


class TestGraphStats:
    async def test_stats_counts_increase_after_ingest(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
    ):
        stats_before = (await graph_client.get("/graph/stats")).json()
        await graph_client.post("/ingest", json=sample_document)
        stats_after = (await graph_client.get("/graph/stats")).json()
        assert stats_after["totalNodes"] >= stats_before["totalNodes"]
        assert stats_after["totalRelationships"] >= stats_before["totalRelationships"]

    async def test_stats_has_required_fields(self, graph_client: AsyncClient):
        resp = await graph_client.get("/graph/stats")
        assert resp.status_code == 200
        data = resp.json()
        for field in ("totalNodes", "totalRelationships", "companyCount", "riskFactorCount"):
            assert field in data


class TestFullTextSearch:
    async def test_fulltext_search_finds_ingested_entity(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
    ):
        await graph_client.post("/ingest", json=sample_document)
        resp = await graph_client.get("/graph/search?q=Apple")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == len(data["results"])
        assert "AAPL" in [r["ticker"] for r in data["results"]]
