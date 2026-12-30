"""
End-to-end pipeline integration test.
Validates the full flow: NLP extract → graph ingest → risk profile query.
This is the most important integration test — it verifies all layers talk correctly.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient


async def ingest(nlp_client: AsyncClient, graph_client: AsyncClient, event: dict) -> dict:
    """Extract an event with the NLP service and store its output, unchanged, in the graph."""
    nlp_resp = await nlp_client.post("/process", json=event)
    assert nlp_resp.status_code == 200
    processed = nlp_resp.json()
    ingest_resp = await graph_client.post("/ingest", json=processed)
    assert ingest_resp.status_code == 202
    return processed


pytestmark = [pytest.mark.asyncio(scope="session"), pytest.mark.timeout(180)]


class TestNLPToGraphPipeline:
    """Full pipeline: raw text → NLP → knowledge graph → risk profile."""

    async def test_full_pipeline_aapl(
        self, nlp_client: AsyncClient, graph_client: AsyncClient
    ):
        raw_text = (
            "Apple Inc (AAPL) disclosed regulatory risk and credit risk in its 10-K. "
            "The SEC opened an inquiry. Tim Cook confirmed elevated market risk."
        )

        processed = await ingest(nlp_client, graph_client, {
            "eventId":     "e2e-aapl-001",
            "rawContent":  raw_text,
            "source":      "sec-filing",
            "ticker":      "AAPL",
            "publishedAt": "2024-11-01T00:00:00Z",
        })
        assert len(processed["entities"]) >= 1
        assert len(processed["relations"]) >= 1

        # Verify risk profile reflects extracted entities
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
        AAPL and MSFT both mention 'regulatory risk'.
        After both are ingested, they must appear as connected companies.
        """
        docs = [
            {
                "eventId":    "e2e-xc-aapl",
                "rawContent": "Apple (AAPL) faces FTC antitrust probe. Regulatory risk elevated.",
                "source":     "news",
                "ticker":     "AAPL",
            },
            {
                "eventId":    "e2e-xc-msft",
                "rawContent": "Microsoft (MSFT) faces FTC scrutiny over acquisition. Regulatory risk is rising.",
                "source":     "news",
                "ticker":     "MSFT",
            },
        ]

        for doc in docs:
            await ingest(nlp_client, graph_client, doc)

        # Both companies share a risk factor → they must be connected
        connections_resp = await graph_client.get("/company/AAPL/connections")
        assert connections_resp.status_code == 200
        connections = connections_resp.json()["connections"]
        tickers = [c["ticker"] for c in connections]
        assert "MSFT" in tickers, \
            f"MSFT not in AAPL connections despite shared regulatory risk: {tickers}"

    async def test_risk_score_reflects_severity(
        self,
        nlp_client: AsyncClient,
        graph_client: AsyncClient,
    ):
        """
        A company with many risk factors must score higher than one with few.
        """
        low_risk_doc = {
            "eventId":    "e2e-low-risk",
            "rawContent": "Walmart (WMT) had a routine quarter with minor currency risk.",
            "source":     "news",
            "ticker":     "WMT",
        }
        high_risk_doc = {
            "eventId":    "e2e-high-risk",
            "rawContent": (
                "Goldman Sachs (GS) disclosed credit risk, market risk, liquidity risk, "
                "operational risk, regulatory risk, and cyber risk. "
                "SEC and FTC are investigating. Bankruptcy risk is a concern."
            ),
            "source":     "sec-filing",
            "ticker":     "GS",
        }

        for doc in [low_risk_doc, high_risk_doc]:
            await ingest(nlp_client, graph_client, doc)

        low_profile  = (await graph_client.get("/company/WMT/risk-profile")).json()
        high_profile = (await graph_client.get("/company/GS/risk-profile")).json()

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
            await ingest(nlp_client, graph_client, {
                "eventId":    f"stats-{ticker}",
                "rawContent": f"{ticker} Corp faces credit risk and regulatory risk from SEC.",
                "source":     "news",
                "ticker":     ticker,
            })

        stats = (await graph_client.get("/graph/stats")).json()
        assert stats["companyCount"] >= len(tickers)
