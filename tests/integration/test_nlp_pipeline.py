"""
Integration tests for the NLP pipeline service.
Validates entity extraction quality and relation detection on financial text,
using the real spaCy model (en_core_web_lg + EntityRuler) via ASGI client.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient


pytestmark = [pytest.mark.asyncio(scope="session"), pytest.mark.timeout(120)]

# Financial texts with known expected entities
FINANCIAL_TEXTS = [
    {
        "eventId": "nlp-test-001",
        "rawContent": "Apple Inc (AAPL) faces SEC scrutiny over antitrust practices. "
                   "Credit risk and market volatility remain elevated.",
        "source":  "news",
        "expect_tickers":    ["AAPL"],
        "expect_risk_factors": ["Credit risk", "market volatility"],
        "expect_regulators": ["SEC"],
    },
    {
        "eventId": "nlp-test-002",
        "rawContent": "JPMorgan Chase (JPM) disclosed liquidity risk in its 10-K filing. "
                   "The Federal Reserve conducted a stress test assessing operational risk.",
        "source":  "sec_edgar",
        "expect_tickers":    ["JPM"],
        "expect_risk_factors": ["liquidity risk", "operational risk"],
        "expect_regulators": ["Federal Reserve"],
    },
    {
        "eventId": "nlp-test-003",
        "rawContent": "Tesla (TSLA) is exposed to supply chain risk. "
                   "NHTSA opened an investigation into recall risk.",
        "source":  "news",
        "expect_tickers":    ["TSLA"],
        "expect_risk_factors": ["supply chain risk", "recall risk"],
        "expect_regulators": ["NHTSA"],
    },
]


class TestNLPHealth:
    async def test_health(self, nlp_client: AsyncClient):
        resp = await nlp_client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestEntityExtraction:
    @pytest.mark.parametrize("case", FINANCIAL_TEXTS)
    async def test_ticker_extracted(self, nlp_client: AsyncClient, case: dict):
        resp = await nlp_client.post("/process", json={
            "eventId": case["eventId"], "rawContent": case["rawContent"], "source": case["source"]
        })
        assert resp.status_code == 200
        data = resp.json()
        tickers_found = [e["text"] for e in data["entities"] if e["label"] == "TICKER"]
        for ticker in case["expect_tickers"]:
            assert ticker in tickers_found, f"Expected ticker {ticker!r} not found: {tickers_found}"

    @pytest.mark.parametrize("case", FINANCIAL_TEXTS)
    async def test_risk_factors_extracted(self, nlp_client: AsyncClient, case: dict):
        resp = await nlp_client.post("/process", json={
            "eventId": case["eventId"], "rawContent": case["rawContent"], "source": case["source"]
        })
        data = resp.json()
        risk_factors = [e["text"] for e in data["entities"] if e["label"] == "RISK_FACTOR"]
        for rf in case["expect_risk_factors"]:
            assert any(rf.lower() in f.lower() for f in risk_factors), \
                f"Expected risk factor {rf!r} not found in {risk_factors}"

    @pytest.mark.parametrize("case", FINANCIAL_TEXTS)
    async def test_regulators_extracted(self, nlp_client: AsyncClient, case: dict):
        resp = await nlp_client.post("/process", json={
            "eventId": case["eventId"], "rawContent": case["rawContent"], "source": case["source"]
        })
        data = resp.json()
        regulators = [e["text"] for e in data["entities"] if e["label"] == "REGULATOR"]
        for reg in case["expect_regulators"]:
            assert any(reg.lower() in r.lower() for r in regulators), \
                f"Expected regulator {reg!r} not found in {regulators}"


class TestRelationDetection:
    async def test_has_risk_factor_relation(self, nlp_client: AsyncClient):
        resp = await nlp_client.post("/process", json={
            "eventId": "rel-test-001",
            "rawContent": "Goldman Sachs (GS) faces significant credit risk exposure.",
            "source":  "sec_edgar",
        })
        assert resp.status_code == 200
        data = resp.json()
        relations = data.get("relations", [])
        risk_relations = [r for r in relations if r["relation"] == "HAS_RISK_FACTOR"]
        assert len(risk_relations) >= 1

    async def test_regulator_relation(self, nlp_client: AsyncClient):
        resp = await nlp_client.post("/process", json={
            "eventId": "rel-test-002",
            "rawContent": "Microsoft (MSFT) received a letter from the FTC regarding antitrust.",
            "source":  "news",
        })
        data = resp.json()
        relations = data.get("relations", [])
        reg_relations = [r for r in relations if r["relation"] == "MENTIONED_WITH_REGULATOR"]
        assert len(reg_relations) >= 1


class TestProcessingPerformance:
    async def test_single_doc_under_500ms(self, nlp_client: AsyncClient):
        import time
        start = time.perf_counter()
        resp = await nlp_client.post("/process", json={
            "eventId": "perf-test-001",
            "rawContent": "Apple Inc (AAPL) regulatory risk SEC credit risk market risk.",
            "source":  "news",
        })
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert resp.status_code == 200
        assert elapsed_ms < 500, f"NLP processing too slow: {elapsed_ms:.0f}ms"

    async def test_long_document_handled(self, nlp_client: AsyncClient):
        """A 5000-word 10-K excerpt must process without timeout or error."""
        long_text = (
            "Apple Inc (AAPL) faces regulatory risk from the SEC and FTC. "
            "Credit risk, market risk, and liquidity risk are primary concerns. "
        ) * 100  # ~5000 words
        resp = await nlp_client.post("/process", json={
            "eventId": "perf-long-001",
            "rawContent": long_text,
            "source":  "sec_edgar",
        })
        assert resp.status_code == 200


class TestOutputSchema:
    async def test_response_has_required_fields(self, nlp_client: AsyncClient):
        resp = await nlp_client.post("/process", json={
            "eventId": "schema-test-001", "rawContent": "AAPL faces credit risk.", "source": "news"
        })
        data = resp.json()
        assert "eventId" in data
        assert "entities" in data
        assert "relations" in data
        assert data["entities"]
        for entity in data["entities"]:
            assert "text" in entity
            assert "label" in entity
            assert "startChar" in entity
            assert "endChar" in entity
