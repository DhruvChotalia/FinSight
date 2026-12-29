"""
FastAPI reverse-proxy gateway (port 8000).
Routes all frontend /api calls to the correct backend micro-service.
Adds auth token forwarding, request-id tracing, and health aggregation.
"""
import os
import uuid
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

import httpx
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logger = logging.getLogger("gateway")

# ---------------------------------------------------------------------------
# Service registry
# ---------------------------------------------------------------------------
SERVICES = {
    "nlp":          os.getenv("NLP_URL",          "http://nlp-pipeline:8001"),
    "graph":        os.getenv("GRAPH_URL",         "http://knowledge-graph:8002"),
    "retrieval":    os.getenv("RETRIEVAL_URL",     "http://retrieval:8003"),
    "llm":          os.getenv("LLM_URL",           "http://llm-engine:8004"),
    "orchestrator": os.getenv("ORCHESTRATOR_URL",  "http://agent-orchestrator:8005"),
    "integration":  os.getenv("INTEGRATION_URL",   "http://graph-integration:8006"),
}

# Route prefix → service key
ROUTES = {
    "/graph/":        "graph",
    "/search":        "retrieval",
    "/index":         "retrieval",
    "/ask":           "llm",
    "/summarize":     "llm",
    "/analyze/":      "llm",
    "/orchestrate":   "orchestrator",
    "/mcp":           "orchestrator",
    "/alerts":        "integration",
    "/earnings":      "integration",
    "/process":       "nlp",
}

_client: Optional[httpx.AsyncClient] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _client
    _client = httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=5.0))
    yield
    await _client.aclose()


app = FastAPI(title="FinSight Gateway", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve_service(path: str) -> Optional[str]:
    for prefix, svc in ROUTES.items():
        if path.startswith(prefix):
            return SERVICES[svc]
    return None


@app.get("/health")
async def health():
    """Aggregate health from all services."""
    statuses = {}

    async def probe(name: str, base: str):
        try:
            r = await _client.get(
                f"{base}/health",
                timeout=httpx.Timeout(4.0, connect=2.0)
            )
            statuses[name] = "ok" if r.status_code == 200 else "degraded"
        except Exception:
            statuses[name] = "unreachable"

    await asyncio.wait_for(
        asyncio.gather(*[probe(n, u) for n, u in SERVICES.items()]),
        timeout=5.0
    )

    overall = "ok" if all(v == "ok" for v in statuses.values()) else "degraded"
    return JSONResponse({"status": overall, "services": statuses})


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, path: str):
    target_base = _resolve_service(f"/{path}")
    if target_base is None:
        raise HTTPException(status_code=404, detail=f"No service handles /{path}")

    url = f"{target_base}/{path}"
    if request.url.query:
        url += f"?{request.url.query}"

    headers = dict(request.headers)
    headers.pop("host", None)
    headers["x-request-id"] = headers.get("x-request-id", str(uuid.uuid4()))

    body = await request.body()

    try:
        resp = await _client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
        )
    except httpx.ConnectError as exc:
        logger.error("upstream connect error: %s → %s", path, exc)
        raise HTTPException(status_code=503, detail="Upstream service unavailable")
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Upstream service timed out")

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=dict(resp.headers),
        media_type=resp.headers.get("content-type"),
    )
