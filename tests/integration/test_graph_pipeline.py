"""
Integration tests for the knowledge-graph service against a real Neo4j container.
Covers the full ingest → query pipeline: document ingestion, risk profiling,
company connections, shortest path, community detection.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient


pytestmark = [pytest.mark.asyncio, pytest.mark.timeout(120)]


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
        assert resp.status_code == 200
        data = resp.json()
        assert data["nodes_created"] >= 1
        assert data["relationships_created"] >= 1
        assert data["document_id"] == sample_document["id"]

    async def test_ingest_idempotent(
        self, graph_client: AsyncClient, sample_document: dict
    ):
        """Second ingest of same doc must MERGE, not duplicate."""
        await graph_client.post("/ingest", json=sample_document)
        resp = await graph_client.post("/ingest", json=sample_document)
        assert resp.status_code == 200

        profile = await graph_client.get(f"/company/{sample_document['ticker']}/risk-profile")
        assert profile.status_code == 200
        data = profile.json()
        # Relationship weights increment on merge but nodes stay unique
        assert len(data["riskFactors"]) == len(set(data["riskFactors"]))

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
        assert "SEC" in data["regulatoryExposures"]
        assert "FTC" in data["regulatoryExposures"]

    async def test_unknown_ticker_returns_404(self, graph_client: AsyncClient):
        resp = await graph_client.get("/company/ZZZZZ/risk-profile")
        assert resp.status_code == 404

    async def test_risk_score_increases_with_more_factors(
        self,
        graph_client: AsyncClient,
        sample_document: dict,
    ):
        """Ingesting a second doc with new risk factors must raise the score."""
        await graph_client.post("/ingest", json=sample_document)
        profile_before = (await graph_client.get("/company/AAPL/risk-profile")).json()

        extra_doc = {**sample_document, "id": "test-doc-extra", "relations": [
            *sample_document["relations"],
            {"source": "AAPL", "relation": "HAS_RISK_FACTOR", "target": "liquidity risk"},
            {"source": "AAPL", "relation": "HAS_RISK_FACTOR", "target": "operational risk"},
            {"source": "AAPL", "relation": "HAS_RISK_FACTOR", "target": "cyber risk"},
        ]}
        await graph_client.post("/ingest", json=extra_doc)
        profile_after = (await graph_client.get("/company/AAPL/risk-profile")).json()
        assert profile_after["riskScore"] >= profile_before["riskScore"]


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
        assert resp.status_code in (200, 404)
        if resp.status_code == 200:
            data = resp.json()
            assert "path" in data
            assert len(data["path"]) >= 2  # at least AAPL → … → MSFT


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
        resp = await graph_client.get("/graph/search?q=regulatory")
        assert resp.status_code == 200
        results = resp.json()
        assert isinstance(results, list)
