import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .router import router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

try:
    from services.observability.telemetry import setup_telemetry
    from services.observability.middleware import add_observability_middleware
except ImportError:
    def setup_telemetry(name): pass
    def add_observability_middleware(app, name): pass
setup_telemetry("agent-orchestrator")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(
        "Agent orchestrator starting | SK + MCP | plugins: Graph, Retrieval, Analysis | "
        "agents: planner, risk_analyst, news_monitor"
    )
    yield
    log.info("Agent orchestrator shut down")


app = FastAPI(
    title="FinSight Agent Orchestrator",
    description=(
        "Layer 5 â€” Semantic Kernel + MCP multi-agent orchestration. "
        "GPT-4o planner with FunctionChoiceBehavior.Auto dynamically selects from "
        "Graph (Neo4j), Retrieval (document search), and Analysis (LLM engine) plugins. "
        "MCP server exposes all tools to external agents."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "agent-orchestrator")
app.include_router(router)

from prometheus_client import make_asgi_app as _make_metrics
app.mount("/metrics", _make_metrics())
