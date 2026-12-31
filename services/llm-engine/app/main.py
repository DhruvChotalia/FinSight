import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from . import cache
from .inference_client import close_client, model_name
from .instrumentation import export_zero_counts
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
setup_telemetry("llm-engine")
export_zero_counts()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("LLM engine starting — model: %s", model_name())
    yield
    await close_client()
    await cache.close()
    log.info("LLM engine shut down")


app = FastAPI(
    title="FinSight LLM Engine",
    description=(
        "Layer 4 — RAG engine. Hybrid retrieval (Layer 3) → Jinja2 prompt → "
        "chat model → answer with citations. LLM_PROVIDER selects Gemini, "
        "Claude or Azure."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "llm-engine")
app.include_router(router)

from prometheus_client import make_asgi_app as _make_metrics
app.mount("/metrics", _make_metrics())
