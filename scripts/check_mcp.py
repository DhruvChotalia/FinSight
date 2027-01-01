"""Call the hosted MCP server the way a real client does.

Usage: MCP_URL=https://.../mcp/ MCP_API_KEY=... python scripts/check_mcp.py
"""
import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = os.environ["MCP_URL"]
KEY = os.environ["MCP_API_KEY"]


async def main() -> None:
    refused = httpx.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, timeout=60)
    assert refused.status_code == 401, f"a call without the key got {refused.status_code}"

    async with streamablehttp_client(URL, headers={"Authorization": f"Bearer {KEY}"}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [tool.name for tool in (await session.list_tools()).tools]
            assert len(tools) == 5, tools
            result = await session.call_tool("finsight_risk_profile", {"ticker": "JPM"})
            text = result.content[0].text
            assert not result.isError and "JPMorgan" in text, text
    print("Refuses calls without the key, lists 5 tools and reads JPMorgan from the graph")


asyncio.run(main())
