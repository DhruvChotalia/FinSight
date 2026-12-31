import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from . import cache
from .search_client import ensure_index_exists, close_clients, search_provider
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
setup_telemetry("retrieval")
export_zero_counts()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Connecting to the search store (%s) and verifying its index...", search_provider())
    try:
        await ensure_index_exists()
        log.info("Retrieval service ready")
    except Exception as e:
        log.warning("Search store not available at startup: %s", e)
    yield
    await close_clients()
    await cache.close()
    log.info("Retrieval service shut down")


app = FastAPI(
    title="FinSight Retrieval",
    description=(
        "Layer 3 â€” Hybrid retrieval: sentence-aware chunking, embeddings (Gemini or Azure OpenAI), "
        "vector search + BM25 keyword search, stored in Neo4j or Azure AI Search"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "retrieval")
app.include_router(router)

from prometheus_client import make_asgi_app as _make_metrics
app.mount("/metrics", _make_metrics())
