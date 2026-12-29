import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .neo4j_client import get_driver, close_driver, verify_connectivity
from .schema import initialize_schema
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
setup_telemetry("knowledge-graph")
export_zero_counts()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Connecting to Neo4j and initializing schema...")
    try:
        await verify_connectivity()
        await initialize_schema(get_driver())
        log.info("Knowledge graph service ready")
    except Exception as e:
        log.warning("Neo4j not available at startup: %s — service will retry on requests", e)
    yield
    await close_driver()
    log.info("Knowledge graph service shut down")


app = FastAPI(
    title="FinSight Knowledge Graph",
    description="Layer 2 â€” Financial entity graph: companies, executives, risk factors, regulators",
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "knowledge-graph")
app.include_router(router)

from prometheus_client import make_asgi_app as _make_metrics
app.mount("/metrics", _make_metrics())
