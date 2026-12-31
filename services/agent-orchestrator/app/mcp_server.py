"""
FinSight MCP Server.

Exposes FinSight's capabilities as Model Context Protocol tools so that any
MCP-compatible client (Claude Desktop, Claude Code, other agents) can call
them directly without going through the REST API.

Tools exposed:
  finsight_risk_profile       — Layer 2: company risk profile from Neo4j
  finsight_company_connections — Layer 2: peer risk connections
  finsight_search             — Layer 3: hybrid document search
  finsight_ask                — Layer 4: RAG financial Q&A
  finsight_summarize          — Layer 4: company focus summary
"""

import logging
import os
import secrets
from contextlib import asynccontextmanager

import httpx
from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

log = logging.getLogger(__name__)

GRAPH_URL = os.getenv("GRAPH_SERVICE_URL", "http://knowledge-graph:8002")
RETRIEVAL_URL = os.getenv("RETRIEVAL_SERVICE_URL", "http://retrieval:8003")
LLM_URL = os.getenv("LLM_ENGINE_URL", "http://llm-engine:8004")

server = Server("finsight")


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="finsight_risk_profile",
            description="Get the risk profile for a company from the FinSight knowledge graph. Returns risk factors, regulatory exposures, executives, and risk score.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Stock ticker symbol (e.g. AAPL, JPM)"},
                },
                "required": ["ticker"],
            },
        ),
        types.Tool(
            name="finsight_company_connections",
            description="Find companies most connected to a given company via shared risk factors in the knowledge graph.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Stock ticker symbol"},
                },
                "required": ["ticker"],
            },
        ),
        types.Tool(
            name="finsight_search",
            description="Search FinSight's financial document knowledge base using hybrid retrieval (vector + BM25 + semantic reranking) across SEC filings and news.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Natural language search query"},
                    "ticker": {"type": "string", "description": "Optional: filter by ticker symbol"},
                    "top": {"type": "integer", "description": "Number of results (1-10)", "default": 5},
                    "mode": {"type": "string", "enum": ["hybrid", "vector", "keyword"], "default": "hybrid"},
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="finsight_ask",
            description="Ask the FinSight LLM a financial question. Automatically retrieves relevant context and returns a cited answer.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Financial question"},
                    "ticker": {"type": "string", "description": "Optional: focus on a specific company"},
                    "top_k": {"type": "integer", "description": "Context chunks to retrieve (1-15)", "default": 6},
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="finsight_summarize",
            description="Generate a structured company summary focused on risk, performance, regulatory, or sentiment profile.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string", "description": "Stock ticker symbol"},
                    "focus": {
                        "type": "string",
                        "enum": ["risk", "performance", "regulatory", "sentiment"],
                        "default": "risk",
                    },
                },
                "required": ["ticker"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        if name == "finsight_risk_profile":
            ticker = arguments["ticker"].upper()
            r = await client.get(f"{GRAPH_URL}/company/{ticker}/risk-profile")
            if r.status_code == 404:
                text = f"No risk profile found for {ticker}."
            else:
                r.raise_for_status()
                d = r.json()
                text = (
                    f"Company: {d['companyName']} ({d['ticker']})\n"
                    f"Illustrative risk score (demo value, not calculated): {d['riskScore']}/10\n"
                    f"Risk Factors: {', '.join(d['riskFactors'])}\n"
                    f"Regulated by: {', '.join(d['regulatoryExposures']) or 'none recorded'}\n"
                    f"Regulators and rules mentioned in its documents (not necessarily its regulators): "
                    f"{', '.join(d.get('mentionedRegulators', [])) or 'none recorded'}\n"
                    f"Persons: {', '.join(d['associatedPersons'])}\n"
                    f"Documents: {d['documentCount']}"
                )

        elif name == "finsight_company_connections":
            ticker = arguments["ticker"].upper()
            r = await client.get(f"{GRAPH_URL}/company/{ticker}/connections")
            r.raise_for_status()
            conns = r.json().get("connections", [])
            if not conns:
                text = f"No peer connections found for {ticker}."
            else:
                lines = [f"Peers of {ticker}:"]
                for c in conns[:5]:
                    lines.append(f"  {c['ticker']}: {', '.join(c['sharedRiskFactors'][:3])}")
                text = "\n".join(lines)

        elif name == "finsight_search":
            params = {
                "q": arguments["query"],
                "top": arguments.get("top", 5),
                "mode": arguments.get("mode", "hybrid"),
            }
            if arguments.get("ticker"):
                params["ticker"] = arguments["ticker"].upper()
            r = await client.get(f"{RETRIEVAL_URL}/search", params=params)
            r.raise_for_status()
            results = r.json().get("results", [])
            if not results:
                text = "No results found."
            else:
                lines = []
                for i, res in enumerate(results):
                    lines.append(
                        f"[{i}] {res['sourceType']} | {res.get('ticker','N/A')} | {res.get('publishedAt','')}\n"
                        f"{res['content'][:300]}"
                    )
                text = "\n\n".join(lines)

        elif name == "finsight_ask":
            payload = {
                "query": arguments["query"],
                "top_k": arguments.get("top_k", 6),
                "temperature": 0.1,
            }
            if arguments.get("ticker"):
                payload["ticker"] = arguments["ticker"].upper()
            r = await client.post(f"{LLM_URL}/ask", json=payload)
            r.raise_for_status()
            d = r.json()
            text = d["answer"]

        elif name == "finsight_summarize":
            payload = {
                "ticker": arguments["ticker"].upper(),
                "focus": arguments.get("focus", "risk"),
                "top_k": 8,
            }
            r = await client.post(f"{LLM_URL}/summarize", json=payload)
            r.raise_for_status()
            d = r.json()
            bullets = "\n".join(f"• {p}" for p in d.get("keyPoints", []))
            text = f"{bullets}\n\n{d['summary']}".strip()

        else:
            text = f"Unknown tool: {name}"

    return [types.TextContent(type="text", text=text)]


async def run_mcp_server() -> None:
    """Run the MCP server over stdio (standard MCP transport)."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def create_http_app(api_key: str) -> Starlette:
    """The same tools over HTTP at /mcp, for hosting the server online.

    Every call needs the key: the tools spend the owner's LLM quota.
    """
    if not api_key:
        raise ValueError("Set MCP_API_KEY before serving MCP over HTTP")
    expected = f"Bearer {api_key}".encode()
    # Stateless: the host may stop idle copies or send calls to different ones
    sessions = StreamableHTTPSessionManager(app=server, stateless=True, json_response=True)

    async def handle_mcp(scope, receive, send) -> None:
        sent = dict(scope["headers"]).get(b"authorization", b"")
        if not secrets.compare_digest(sent, expected):
            await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
            return
        await sessions.handle_request(scope, receive, send)

    async def health(_request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @asynccontextmanager
    async def lifespan(_app):
        async with sessions.run():
            yield

    return Starlette(routes=[Route("/health", health), Mount("/mcp", app=handle_mcp)], lifespan=lifespan)
