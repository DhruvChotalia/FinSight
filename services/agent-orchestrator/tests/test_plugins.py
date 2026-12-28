import pytest
from unittest.mock import AsyncMock, patch, MagicMock


# ── GraphPlugin ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_graph_plugin_risk_profile_success():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "companyName": "Apple Inc", "ticker": "AAPL", "riskScore": 6.5,
        "riskFactors": ["supply chain risk", "credit risk"],
        "regulatoryExposures": ["SEC", "FTC"],
        "associatedPersons": ["Tim Cook"],
        "documentCount": 42,
    }

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        from app.plugins.graph_plugin import GraphPlugin
        plugin = GraphPlugin()
        result = await plugin.get_risk_profile("AAPL")

    assert "Apple Inc" in result
    assert "6.5" in result
    assert "supply chain risk" in result


@pytest.mark.asyncio
async def test_graph_plugin_risk_profile_not_found():
    mock_response = MagicMock()
    mock_response.status_code = 404

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        from app.plugins.graph_plugin import GraphPlugin
        plugin = GraphPlugin()
        result = await plugin.get_risk_profile("FAKE")

    assert "No risk profile" in result


@pytest.mark.asyncio
async def test_graph_plugin_connections():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "ticker": "AAPL",
        "connections": [
            {"ticker": "MSFT", "name": "Microsoft", "sharedRiskFactors": ["supply chain risk"], "connectionStrength": 5},
            {"ticker": "TSLA", "name": "Tesla", "sharedRiskFactors": ["regulatory risk"], "connectionStrength": 3},
        ],
    }

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        from app.plugins.graph_plugin import GraphPlugin
        plugin = GraphPlugin()
        result = await plugin.get_company_connections("AAPL")

    assert "MSFT" in result
    assert "TSLA" in result


# ── RetrievalPlugin ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_retrieval_plugin_search():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "results": [
            {
                "chunkId": "evt-001_chunk_0",
                "content": "Apple faces credit risk amid rising rates.",
                "score": 0.92,
                "ticker": "AAPL",
                "sourceType": "news",
                "publishedAt": "2026-12-01",
                "url": "https://example.com/1",
                "entities": ["Apple Inc"],
            }
        ]
    }

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        from app.plugins.retrieval_plugin import RetrievalPlugin
        plugin = RetrievalPlugin()
        result = await plugin.search_documents("Apple credit risk", "AAPL", 5)

    assert "Apple faces credit risk" in result
    assert "AAPL" in result


@pytest.mark.asyncio
async def test_retrieval_plugin_no_results():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"results": []}

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        from app.plugins.retrieval_plugin import RetrievalPlugin
        plugin = RetrievalPlugin()
        result = await plugin.search_documents("nonexistent query")

    assert "No documents found" in result


# ── Models ────────────────────────────────────────────────────────────────────

def test_orchestrate_request_defaults():
    from app.models import OrchestrateRequest
    req = OrchestrateRequest(query="What are the risks for AAPL?")
    assert req.agent == "planner"
    assert req.max_iterations == 5
    assert req.ticker is None


def test_orchestrate_request_with_ticker():
    from app.models import OrchestrateRequest
    req = OrchestrateRequest(query="Analyze TSLA risk", ticker="TSLA", agent="risk_analyst")
    assert req.ticker == "TSLA"
    assert req.agent == "risk_analyst"


def test_mcp_tools_response():
    from app.models import MCPTool, MCPToolsResponse
    tools = [MCPTool(name="test", description="A tool", inputSchema={"type": "object"})]
    resp = MCPToolsResponse(tools=tools, serverName="finsight", version="0.1.0")
    assert len(resp.tools) == 1
    assert resp.serverName == "finsight"
