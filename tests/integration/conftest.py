"""
Shared pytest fixtures using testcontainers.
Spins up real Neo4j and Kafka containers for each test session.
Services under test are started as in-process FastAPI apps (httpx.AsyncClient)
so the full code path runs without Docker networking complexity in CI.
"""
import os
import asyncio
import pytest
import pytest_asyncio
from typing import AsyncGenerator, Generator

from testcontainers.neo4j import Neo4jContainer
from testcontainers.kafka import KafkaContainer
from httpx import AsyncClient, ASGITransport

# ── Testcontainer fixtures ────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def neo4j_container():
    """Real Neo4j 5.18 container — session-scoped for speed."""
    with Neo4jContainer("neo4j:5.18.0") \
            .with_env("NEO4J_PLUGINS", '["apoc","graph-data-science"]') \
            .with_env("NEO4J_AUTH", "neo4j/testpassword") as neo4j:
        yield neo4j


@pytest.fixture(scope="session")
def kafka_container():
    """Real Kafka container — session-scoped."""
    with KafkaContainer("confluentinc/cp-kafka:7.6.0") as kafka:
        yield kafka


@pytest.fixture(scope="session")
def neo4j_uri(neo4j_container) -> str:
    return neo4j_container.get_connection_url()


@pytest.fixture(scope="session")
def kafka_bootstrap(kafka_container) -> str:
    return kafka_container.get_bootstrap_server()


# ── Environment injection ─────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def inject_env(neo4j_uri, kafka_bootstrap):
    """Point all services at the testcontainer instances."""
    os.environ.update({
        "NEO4J_URI":               neo4j_uri,
        "NEO4J_USER":              "neo4j",
        "NEO4J_PASSWORD":          "testpassword",
        "KAFKA_BOOTSTRAP_SERVERS": kafka_bootstrap,
        # Stub out cloud services — integration tests focus on graph + Kafka
        "AZURE_SEARCH_ENDPOINT":   "http://localhost:9999",
        "AZURE_SEARCH_KEY":        "stub",
        "AZURE_OPENAI_ENDPOINT":   "http://localhost:9999",
        "AZURE_OPENAI_KEY":        "stub",
        "AZURE_FOUNDRY_ENDPOINT":  "http://localhost:9999",
        "AZURE_FOUNDRY_KEY":       "stub",
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4317",
        "ENVIRONMENT":             "test",
    })
    yield


# ── FastAPI app clients ───────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def graph_client(inject_env) -> AsyncGenerator[AsyncClient, None]:
    """In-process client for the knowledge-graph FastAPI app."""
    # Import after env is set so the app picks up testcontainer URIs
    import sys
    sys.path.insert(0, "services/knowledge-graph")
    from app.main import app  # noqa: E402
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest_asyncio.fixture(scope="session")
async def nlp_client(inject_env) -> AsyncGenerator[AsyncClient, None]:
    import sys
    sys.path.insert(0, "services/nlp-pipeline")
    from app.main import app  # noqa: E402
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


# ── Sample data factory ───────────────────────────────────────────────────────

@pytest.fixture
def sample_document():
    return {
        "id":       "test-doc-001",
        "title":    "Apple Inc Q4 2024 10-K Filing",
        "content":  "Apple Inc (AAPL) faces significant regulatory risk from the SEC and FTC. "
                    "Credit risk and market volatility remain key concerns. "
                    "Tim Cook discussed liquidity risk in the earnings call.",
        "source":   "sec_edgar",
        "ticker":   "AAPL",
        "entities": [
            {"text": "Apple Inc",        "label": "ORG",         "start": 0,  "end": 9  },
            {"text": "AAPL",             "label": "TICKER",      "start": 11, "end": 15 },
            {"text": "regulatory risk",  "label": "RISK_FACTOR", "start": 44, "end": 59 },
            {"text": "SEC",              "label": "REGULATOR",   "start": 69, "end": 72 },
            {"text": "FTC",              "label": "REGULATOR",   "start": 77, "end": 80 },
            {"text": "Credit risk",      "label": "RISK_FACTOR", "start": 83, "end": 94 },
            {"text": "Tim Cook",         "label": "PERSON",      "start": 142,"end": 150},
        ],
        "relations": [
            {"source": "AAPL", "relation": "HAS_RISK_FACTOR",             "target": "regulatory risk"},
            {"source": "AAPL", "relation": "HAS_RISK_FACTOR",             "target": "Credit risk"},
            {"source": "AAPL", "relation": "MENTIONED_WITH_REGULATOR",    "target": "SEC"},
            {"source": "AAPL", "relation": "MENTIONED_WITH_REGULATOR",    "target": "FTC"},
        ],
        "published_at": "2024-11-01T00:00:00Z",
    }


@pytest.fixture
def sample_document_msft():
    return {
        "id":       "test-doc-002",
        "title":    "Microsoft Corp Annual Report 2024",
        "content":  "Microsoft (MSFT) faces regulatory risk from the EU Commission and FTC. "
                    "Operational risk related to cloud outages was highlighted by Satya Nadella.",
        "source":   "sec_edgar",
        "ticker":   "MSFT",
        "entities": [
            {"text": "Microsoft",        "label": "ORG",         "start": 0,  "end": 9  },
            {"text": "MSFT",             "label": "TICKER",      "start": 11, "end": 15 },
            {"text": "regulatory risk",  "label": "RISK_FACTOR", "start": 23, "end": 38 },
            {"text": "FTC",              "label": "REGULATOR",   "start": 56, "end": 59 },
            {"text": "Operational risk", "label": "RISK_FACTOR", "start": 62, "end": 78 },
        ],
        "relations": [
            {"source": "MSFT", "relation": "HAS_RISK_FACTOR",          "target": "regulatory risk"},
            {"source": "MSFT", "relation": "HAS_RISK_FACTOR",          "target": "Operational risk"},
            {"source": "MSFT", "relation": "MENTIONED_WITH_REGULATOR", "target": "FTC"},
        ],
        "published_at": "2024-10-15T00:00:00Z",
    }
