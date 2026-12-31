"""
Shared pytest fixtures using testcontainers.
Spins up real Neo4j and Kafka containers, once per test session and only for
the tests that need them. Services under test run as in-process FastAPI apps
(httpx.AsyncClient) so the full code path runs without Docker networking
complexity in CI.
"""
import importlib
import importlib.util
import os
import sys
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from testcontainers.kafka import KafkaContainer
from testcontainers.neo4j import Neo4jContainer

# No trace collector runs here; without this, exports to it are retried at exit
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

SERVICES_DIR = Path(__file__).resolve().parents[2] / "services"
NEO4J_PASSWORD = "testpassword"

# ── Testcontainer fixtures ────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def neo4j_container():
    """Real Neo4j 5.18 container with the Graph Data Science plugin — session-scoped for speed."""
    container = Neo4jContainer("neo4j:5.18.0", username="neo4j", password=NEO4J_PASSWORD)
    with container.with_env("NEO4J_PLUGINS", '["graph-data-science"]') as neo4j:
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


# ── FastAPI app clients ───────────────────────────────────────────────────────

def _load_app(service: str):
    """Import a service's FastAPI app under its own package name.

    Every service calls its package "app", so a plain import would return
    whichever service was imported first.
    """
    package = service.replace("-", "_") + "_app"
    path = SERVICES_DIR / service / "app"
    spec = importlib.util.spec_from_file_location(
        package, path / "__init__.py", submodule_search_locations=[str(path)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[package] = module
    spec.loader.exec_module(module)
    return importlib.import_module(f"{package}.main").app


@pytest_asyncio.fixture(scope="session")
async def graph_client(neo4j_uri) -> AsyncGenerator[AsyncClient, None]:
    """In-process client for the knowledge-graph FastAPI app."""
    # Set before the import so the app picks up the testcontainer
    os.environ.update({
        "NEO4J_URI":      neo4j_uri,
        "NEO4J_USER":     "neo4j",
        "NEO4J_PASSWORD": NEO4J_PASSWORD,
        "ENVIRONMENT":    "test",
    })
    app = _load_app("knowledge-graph")
    # ASGITransport doesn't run startup, which creates the constraints and indexes
    async with app.router.lifespan_context(app), AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest_asyncio.fixture(scope="session")
async def nlp_client() -> AsyncGenerator[AsyncClient, None]:
    """In-process client for the NLP pipeline FastAPI app."""
    os.environ["ENVIRONMENT"] = "test"
    app = _load_app("nlp-pipeline")
    async with app.router.lifespan_context(app), AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


# ── Sample data factory ───────────────────────────────────────────────────────

def _entity(content: str, text: str, label: str, normalized: str | None = None) -> dict:
    start = content.index(text)
    return {
        "text": text, "label": label, "normalizedText": normalized or text,
        "startChar": start, "endChar": start + len(text),
    }


def _relation(source: str, relation: str, target: str, target_label: str) -> dict:
    return {
        "source": source, "sourceLabel": "ORG",
        "relation": relation,
        "target": target, "targetLabel": target_label,
    }


@pytest.fixture
def sample_document():
    content = (
        "Apple Inc (AAPL) faces significant regulatory risk from the SEC and FTC. "
        "Credit risk and market volatility remain key concerns. "
        "Tim Cook discussed liquidity risk in the earnings call."
    )
    return {
        "eventId":      "test-doc-001",
        "sourceTicker": "AAPL",
        "sourceType":   "sec-filing",
        "publishedAt":  "2024-11-01T00:00:00Z",
        "url":          None,
        "rawContent":   content,
        "entities": [
            _entity(content, "Apple Inc",       "ORG",    "Apple Inc."),
            _entity(content, "AAPL",            "TICKER", "Apple Inc."),
            _entity(content, "regulatory risk", "RISK_FACTOR"),
            _entity(content, "SEC",             "REGULATOR"),
            _entity(content, "FTC",             "REGULATOR"),
            _entity(content, "Credit risk",     "RISK_FACTOR"),
            _entity(content, "Tim Cook",        "PERSON"),
        ],
        "relations": [
            _relation("Apple Inc.", "HAS_RISK_FACTOR",          "regulatory risk", "RISK_FACTOR"),
            _relation("Apple Inc.", "HAS_RISK_FACTOR",          "Credit risk",     "RISK_FACTOR"),
            _relation("Apple Inc.", "MENTIONED_WITH_REGULATOR", "SEC",             "REGULATOR"),
            _relation("Apple Inc.", "MENTIONED_WITH_REGULATOR", "FTC",             "REGULATOR"),
        ],
        "entityCount": 7,
    }


@pytest.fixture
def sample_document_msft():
    content = (
        "Microsoft (MSFT) faces regulatory risk from the EU Commission and FTC. "
        "Operational risk related to cloud outages was highlighted by Satya Nadella."
    )
    return {
        "eventId":      "test-doc-002",
        "sourceTicker": "MSFT",
        "sourceType":   "sec-filing",
        "publishedAt":  "2024-10-15T00:00:00Z",
        "url":          None,
        "rawContent":   content,
        "entities": [
            _entity(content, "Microsoft",        "ORG",    "Microsoft Corporation"),
            _entity(content, "MSFT",             "TICKER", "Microsoft Corporation"),
            _entity(content, "regulatory risk",  "RISK_FACTOR"),
            _entity(content, "FTC",              "REGULATOR"),
            _entity(content, "Operational risk", "RISK_FACTOR"),
        ],
        "relations": [
            _relation("Microsoft Corporation", "HAS_RISK_FACTOR",          "regulatory risk",  "RISK_FACTOR"),
            _relation("Microsoft Corporation", "HAS_RISK_FACTOR",          "Operational risk", "RISK_FACTOR"),
            _relation("Microsoft Corporation", "MENTIONED_WITH_REGULATOR", "FTC",              "REGULATOR"),
        ],
        "entityCount": 5,
    }
