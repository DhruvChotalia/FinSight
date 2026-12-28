import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .neo4j_client import get_driver, close_driver, verify_connectivity
from .schema import initialize_schema
from .router import router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

from services.observability.telemetry import setup_telemetry
from services.observability.middleware import add_observability_middleware
setup_telemetry("knowledge-graph")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Connecting to Neo4j and initializing schema...")
    await verify_connectivity()
    await initialize_schema(get_driver())
    log.info("Knowledge graph service ready")
    yield
    await close_driver()
    log.info("Knowledge graph service shut down")


app = FastAPI(
    title="FinSight Knowledge Graph",
    description="Layer 2 — Financial entity graph: companies, executives, risk factors, regulators",
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "knowledge-graph")
app.include_router(router)
