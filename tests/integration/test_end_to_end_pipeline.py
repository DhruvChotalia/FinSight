"""
End-to-end pipeline integration test.
Validates the full flow: NLP extract → graph ingest → risk profile query.
This is the most important integration test — it verifies all layers talk correctly.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient


pytestmark = [pytest.mark.asyncio, pytest.mark.timeout(180)]


class TestNLPToGraphPipeline:
    """Full pipeline: raw text → NLP → knowledge graph → risk profile."""

    async def test_full_pipeline_aapl(
        self, nlp_client: AsyncClient, graph_client: AsyncClient
    ):
        raw_text = (
            "Apple Inc (AAPL) disclosed regulatory risk and credit risk in its 10-K. "
            "The SEC opened an inquiry. Tim Cook confirmed elevated market risk."
        )

        # Step 1: NLP extraction
        nlp_resp = await nlp_client.post("/process", json={
            "id":      "e2e-aapl-001",
            "content": raw_text,
            "source":  "sec_edgar",
            "ticker":  "AAPL",
        })
        assert nlp_resp.status_code == 200
        processed = nlp_resp.json()
        assert len(processed["entities"]) >= 1
        assert len(processed["relations"]) >= 1

        # Step 2: Graph ingestion using NLP output
        ingest_payload = {
            "id":          "e2e-aapl-001",
            "title":       "Apple 10-K",
            "content":     raw_text,
            "source":      "sec_edgar",
            "ticker":      "AAPL",
            "entities":    processed["entities"],
            "relations":   processed["relations"],
            "published_at": "2024-11-01T00:00:00Z",
        }
        ingest_resp = await graph_client.post("/ingest", json=ingest_payload)
        assert ingest_resp.status_code == 200

        # Step 3: Verify risk profile reflects extracted entities
        profile_resp = await graph_client.get("/company/AAPL/risk-profile")
        assert profile_resp.status_code == 200
        profile = profile_resp.json()
        assert profile["ticker"] == "AAPL"
        assert profile["riskScore"] > 0
        assert len(profile["riskFactors"]) >= 1

    async def test_cross_company_risk_contagion(
        self,
        nlp_client: AsyncClient,
        graph_client: AsyncClient,
    ):
        """
        AAPL and MSFT both mention 'regulatory risk' and 'FTC'.
        After both are ingested, they must appear as connected companies.
        """
        docs = [
            {
                "id":      "e2e-xc-aapl",
                "content": "Apple (AAPL) faces FTC antitrust probe. Regulatory risk elevated.",
                "source":  "news",
                "ticker":  "AAPL",
            },
            {
                "id":      "e2e-xc-msft",
                "content": "Microsoft (MSFT) faces FTC regulatory scrutiny over acquisition.",
                "source":  "news",
                "ticker":  "MSFT",
            },
        ]

        for doc in docs:
            nlp_resp = await nlp_client.post("/process", json=doc)
            assert nlp_resp.status_code == 200
            processed = nlp_resp.json()

            await graph_client.post("/ingest", json={
                **doc,
                "title":       doc["id"],
                "entities":    processed["entities"],
                "relations":   processed["relations"],
                "published_at": "2024-11-01T00:00:00Z",
            })

        # Both companies share FTC + regulatory risk → they must be connected
        connections_resp = await graph_client.get("/company/AAPL/connections")
        assert connections_resp.status_code == 200
        connections = connections_resp.json()["connections"]
        tickers = [c["ticker"] for c in connections]
        assert "MSFT" in tickers, \
            f"MSFT not in AAPL connections despite shared FTC risk: {tickers}"

    async def test_risk_score_reflects_severity(
        self,
        nlp_client: AsyncClient,
        graph_client: AsyncClient,
    ):
        """
        A company with many risk factors must score higher than one with few.
        """
        low_risk_doc = {
            "id":      "e2e-low-risk",
            "content": "StableCorp (STBL) had a routine quarter with minor currency risk.",
            "source":  "news",
            "ticker":  "STBL",
        }
        high_risk_doc = {
            "id":      "e2e-high-risk",
            "content": (
                "RiskyCorp (RSKY) disclosed credit risk, market risk, liquidity risk, "
                "operational risk, regulatory risk, and cyber risk. "
                "SEC and FTC are investigating. Bankruptcy risk is a concern."
            ),
            "source":  "sec_edgar",
            "ticker":  "RSKY",
        }

        for doc in [low_risk_doc, high_risk_doc]:
            nlp_resp = await nlp_client.post("/process", json=doc)
            processed = nlp_resp.json()
            await graph_client.post("/ingest", json={
                **doc,
                "title":       doc["id"],
                "entities":    processed.get("entities", []),
                "relations":   processed.get("relations", []),
                "published_at": "2024-11-01T00:00:00Z",
            })

        low_profile  = (await graph_client.get("/company/STBL/risk-profile")).json()
        high_profile = (await graph_client.get("/company/RSKY/risk-profile")).json()

        assert high_profile["riskScore"] > low_profile["riskScore"], (
            f"High-risk company ({high_profile['riskScore']}) should outscore "
            f"low-risk ({low_profile['riskScore']})"
        )


class TestGraphStatsAfterPipeline:
    async def test_stats_counts_all_ingested_companies(
        self,
        nlp_client: AsyncClient,
        graph_client: AsyncClient,
    ):
        tickers = ["AAA", "BBB", "CCC"]
        for ticker in tickers:
            nlp_resp = await nlp_client.post("/process", json={
                "id":      f"stats-{ticker}",
                "content": f"{ticker} Corp faces credit risk and regulatory risk from SEC.",
                "source":  "news",
                "ticker":  ticker,
            })
            processed = nlp_resp.json()
            await graph_client.post("/ingest", json={
                "id":          f"stats-{ticker}",
                "title":       f"{ticker} Doc",
                "content":     f"{ticker} Corp faces risk.",
                "source":      "news",
                "ticker":      ticker,
                "entities":    processed.get("entities", []),
                "relations":   processed.get("relations", []),
                "published_at": "2024-11-01T00:00:00Z",
            })

        stats = (await graph_client.get("/graph/stats")).json()
        assert stats["companyCount"] >= len(tickers)
