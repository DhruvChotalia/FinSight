"""
Standalone MCP server entry point.

Run as:
    python mcp_runner.py

Claude Desktop config (~/.claude/claude_desktop_config.json):
    {
      "mcpServers": {
        "finsight": {
          "command": "python",
          "args": ["C:/path/to/FinSight/services/agent-orchestrator/mcp_runner.py"],
          "env": {
            "GRAPH_SERVICE_URL": "http://localhost:8002",
            "RETRIEVAL_SERVICE_URL": "http://localhost:8003",
            "LLM_ENGINE_URL": "http://localhost:8004"
          }
        }
      }
    }

To serve it over HTTP instead, set MCP_TRANSPORT=http and MCP_API_KEY. Clients connect to
/mcp/ and send the key as "Authorization: Bearer <key>".
"""

import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

from app.mcp_server import create_http_app, run_mcp_server

if __name__ == "__main__":
    if os.getenv("MCP_TRANSPORT", "stdio") == "http":
        import uvicorn

        uvicorn.run(create_http_app(os.getenv("MCP_API_KEY", "")), host="0.0.0.0", port=int(os.getenv("PORT", "8005")))
    else:
        asyncio.run(run_mcp_server())
