import logging
from fastapi import APIRouter, HTTPException
from .models import OrchestrateRequest, OrchestrateResponse, MCPToolsResponse, MCPTool
from .kernel_factory import build_kernel
from .agents.planner import run_planner
from .agents.risk_analyst import run_risk_analyst
from .agents.news_monitor import run_news_monitor

log = logging.getLogger(__name__)
router = APIRouter()

# MCP tool registry — mirrors what mcp_server.py exposes
_MCP_TOOLS = [
    MCPTool(
        name="finsight_risk_profile",
        description="Get the risk profile for a company from the FinSight knowledge graph.",
        inputSchema={"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]},
    ),
    MCPTool(
        name="finsight_company_connections",
        description="Find companies connected via shared risk factors.",
        inputSchema={"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]},
    ),
    MCPTool(
        name="finsight_search",
        description="Hybrid document search over SEC filings and news.",
        inputSchema={"type": "object", "properties": {"query": {"type": "string"}, "ticker": {"type": "string"}}, "required": ["query"]},
    ),
    MCPTool(
        name="finsight_ask",
        description="RAG financial Q&A with fine-tuned Llama 3.2.",
        inputSchema={"type": "object", "properties": {"query": {"type": "string"}, "ticker": {"type": "string"}}, "required": ["query"]},
    ),
    MCPTool(
        name="finsight_summarize",
        description="Structured company profile summary (risk/performance/regulatory/sentiment).",
        inputSchema={"type": "object", "properties": {"ticker": {"type": "string"}, "focus": {"type": "string"}}, "required": ["ticker"]},
    ),
]


@router.post("/orchestrate", response_model=OrchestrateResponse)
async def orchestrate(req: OrchestrateRequest):
    """
    Route to the appropriate agent based on req.agent:
    - planner       → SK FunctionChoiceBehavior.Auto (GPT-4o picks tools dynamically)
    - risk_analyst  → Deterministic 4-step risk report
    - news_monitor  → 3-step news sentiment + risk cross-reference
    """
    kernel = build_kernel()
    try:
        if req.agent == "risk_analyst":
            if not req.ticker:
                raise HTTPException(status_code=400, detail="ticker required for risk_analyst agent")
            return await run_risk_analyst(kernel, req.ticker, req.query, req.max_iterations)

        elif req.agent == "news_monitor":
            if not req.ticker:
                raise HTTPException(status_code=400, detail="ticker required for news_monitor agent")
            return await run_news_monitor(kernel, req.ticker, req.query)

        else:  # default: planner
            return await run_planner(kernel, req.query, req.ticker, req.max_iterations)

    except Exception as e:
        log.exception("Orchestration error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp/tools", response_model=MCPToolsResponse)
async def list_mcp_tools():
    """List all tools exposed by the FinSight MCP server."""
    return MCPToolsResponse(tools=_MCP_TOOLS, serverName="finsight", version="0.1.0")


@router.get("/health")
async def health():
    try:
        kernel = build_kernel()
        plugin_names = list(kernel.plugins.keys())
        return {
            "status": "ok",
            "service": "agent-orchestrator",
            "plugins": plugin_names,
            "agents": ["planner", "risk_analyst", "news_monitor"],
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Kernel init failed: {e}")
