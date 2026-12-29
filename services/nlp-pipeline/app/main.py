import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .router import router
from .extractor import get_nlp

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

# Layer 9: OpenTelemetry setup (must run before app creation)
try:
    from services.observability.telemetry import setup_telemetry
    from services.observability.middleware import add_observability_middleware
except ImportError:
    def setup_telemetry(name): pass
    def add_observability_middleware(app, name): pass
setup_telemetry("nlp-pipeline")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm up spaCy model at startup â€” avoids cold start on first request
    log.info("Loading spaCy model en_core_web_lg...")
    get_nlp()
    log.info("spaCy model loaded and ready")
    yield
    log.info("NLP pipeline shutting down")


app = FastAPI(
    title="FinSight NLP Pipeline",
    description="Layer 1 â€” Financial entity extraction and relation detection",
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "nlp-pipeline")
app.include_router(router)

# Prometheus metrics endpoint (independent of OTel)
from prometheus_client import make_asgi_app as _make_metrics
app.mount("/metrics", _make_metrics())
