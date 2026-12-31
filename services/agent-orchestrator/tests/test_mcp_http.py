import pytest
from starlette.testclient import TestClient

from app.mcp_server import create_http_app

HEADERS = {"Accept": "application/json, text/event-stream"}
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}


def test_lists_the_tools_for_a_caller_with_the_key():
    with TestClient(create_http_app("test-key")) as client:
        reply = client.post("/mcp/", json=LIST_TOOLS, headers={**HEADERS, "Authorization": "Bearer test-key"})

    assert reply.status_code == 200
    assert "finsight_ask" in [tool["name"] for tool in reply.json()["result"]["tools"]]


@pytest.mark.parametrize("auth", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "test-key"}])
def test_refuses_callers_without_the_key(auth):
    with TestClient(create_http_app("test-key")) as client:
        assert client.post("/mcp/", json=LIST_TOOLS, headers={**HEADERS, **auth}).status_code == 401
        assert client.get("/health").status_code == 200


def test_will_not_start_without_a_key():
    with pytest.raises(ValueError):
        create_http_app("")
