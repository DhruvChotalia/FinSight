import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .inference_client import close_client
from .router import router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

from services.observability.telemetry import setup_telemetry
from services.observability.middleware import add_observability_middleware
setup_telemetry("llm-engine")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("LLM engine starting — Azure AI Foundry endpoint: %s",
             os.getenv("AZURE_FOUNDRY_ENDPOINT", "not configured"))
    yield
    await close_client()
    log.info("LLM engine shut down")


app = FastAPI(
    title="FinSight LLM Engine",
    description=(
        "Layer 4 — Fine-tuned Llama 3.2 on Azure AI Foundry. "
        "RAG pipeline: hybrid retrieval (Layer 3) → Jinja2 prompt → "
        "ChatCompletions → structured answer with citations."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

add_observability_middleware(app, "llm-engine")
app.include_router(router)
