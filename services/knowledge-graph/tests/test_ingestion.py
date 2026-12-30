import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.models import ProcessedDocument, ExtractedEntity, EntityRelation
from app.ingestion import _node_label, _node_key, _derive_ticker, ingest_document


def make_doc(**kwargs) -> ProcessedDocument:
    defaults = dict(
        eventId="test-event-001",
        sourceTicker="AAPL",
        sourceType="news",
        publishedAt="2026-12-28",
        url="https://example.com/news/1",
        rawContent="Apple reported record earnings amid credit risk concerns.",
        entities=[
            ExtractedEntity(text="Apple Inc", label="ORG", normalizedText="Apple Inc.", startChar=0, endChar=9),
            ExtractedEntity(text="credit risk", label="RISK_FACTOR", normalizedText="credit risk", startChar=30, endChar=41),
        ],
        relations=[
            EntityRelation(source="Apple Inc.", sourceLabel="ORG", relation="HAS_RISK_FACTOR",
                           target="credit risk", targetLabel="RISK_FACTOR"),
        ],
        entityCount=2,
    )
    defaults.update(kwargs)
    return ProcessedDocument(**defaults)


def test_node_label_mapping():
    assert _node_label("ORG") == "Company"
    assert _node_label("TICKER") == "Company"
    assert _node_label("PERSON") == "Person"
    assert _node_label("RISK_FACTOR") == "RiskFactor"
    assert _node_label("REGULATOR") == "Regulator"


def test_node_key_mapping():
    assert _node_key("PERSON") == "normalizedName"
    assert _node_key("ORG") == "name"
    assert _node_key("RISK_FACTOR") == "name"


def test_derive_ticker():
    assert _derive_ticker("Apple Inc.") == "AAPL"
    assert _derive_ticker("Tesla Inc.") == "TSLA"
    assert _derive_ticker("Unknown Corp") == ""


def test_document_model_valid():
    doc = make_doc()
    assert doc.eventId == "test-event-001"
    assert len(doc.entities) == 2
    assert len(doc.relations) == 1


def test_document_entity_count():
    doc = make_doc(entityCount=5)
    assert doc.entityCount == 5


def test_document_empty_entities():
    doc = make_doc(entities=[], relations=[], entityCount=0)
    assert doc.entityCount == 0
    assert doc.entities == []


@pytest.mark.asyncio
async def test_ingest_document_calls_session():
    """Verify ingest_document runs without error given a mock driver."""
    mock_session = AsyncMock()
    mock_session.run = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    mock_driver = MagicMock()
    mock_driver.session = MagicMock(return_value=mock_session)

    doc = make_doc()
    result = await ingest_document(mock_driver, doc)

    assert result["eventId"] == "test-event-001"
    assert mock_session.run.called


@pytest.mark.asyncio
async def test_ingest_no_source_ticker():
    """Documents without a ticker should still ingest without error."""
    mock_session = AsyncMock()
    mock_session.run = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    mock_driver = MagicMock()
    mock_driver.session = MagicMock(return_value=mock_session)

    doc = make_doc(sourceTicker=None)
    result = await ingest_document(mock_driver, doc)
    assert result["eventId"] == "test-event-001"
