import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app, SERVICES


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def _mock_response(status=200, json_body=None):
    mock = MagicMock()
    mock.status_code = status
    mock.content = b'{"ok": true}'
    mock.headers = {"content-type": "application/json"}
    return mock


class TestRouting:
    def test_unknown_path_returns_404(self, client):
        resp = client.get("/unknown/route/xyz")
        assert resp.status_code == 404

    @patch("app.main._client")
    def test_graph_route_proxied(self, mock_client):
        mock_client.request = AsyncMock(return_value=_mock_response())
        c = TestClient(app)
        c.get("/graph/stats")
        called_url = mock_client.request.call_args[1]["url"]
        assert SERVICES["graph"] in called_url

    @patch("app.main._client")
    def test_search_route_proxied(self, mock_client):
        mock_client.request = AsyncMock(return_value=_mock_response())
        c = TestClient(app)
        c.get("/search?q=test")
        called_url = mock_client.request.call_args[1]["url"]
        assert SERVICES["retrieval"] in called_url

    @patch("app.main._client")
    def test_request_id_injected(self, mock_client):
        mock_client.request = AsyncMock(return_value=_mock_response())
        c = TestClient(app)
        c.get("/search?q=test")
        headers = mock_client.request.call_args[1]["headers"]
        assert "x-request-id" in headers

    @patch("app.main._client")
    def test_connect_error_returns_503(self, mock_client):
        import httpx
        mock_client.request = AsyncMock(side_effect=httpx.ConnectError("refused"))
        c = TestClient(app, raise_server_exceptions=False)
        resp = c.get("/graph/stats")
        assert resp.status_code == 503
