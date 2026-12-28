import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .search_client import ensure_index_exists, close_clients
from .router import router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

from services.observability.telemetry import setup_telemetry
from services.observability.middleware import add_observability_middleware
setup_telemetry("retrieval")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Connecting to Azure AI Search and verifying index...")
    await ensure_index_exists()
    log.info("Retrieval service ready")
    yield
    await close_clients()
    log.info("Retrieval service shut down")


app = FastAPI(
    title="FinSight Retrieval",
    description=(
        "Layer 3 — Hybrid retrieval: sentence-aware chunking, Azure OpenAI embeddings, "
        "HNSW vector search + BM25 keyword search + semantic reranking"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "retrieval")
app.include_router(router)
