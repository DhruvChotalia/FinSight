"""
FastAPI middleware for structured JSON logging with trace context injection.
Wraps every request with request-id, latency, status, and OTEL trace IDs.
"""
import time
import uuid
import logging
import json
from typing import Callable

from fastapi import Request, Response
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

logger = logging.getLogger("finsight.access")


class StructuredLoggingMiddleware:
    """Logs every HTTP request as a structured JSON line with OTEL trace context."""

    def __init__(self, app, service_name: str):
        self.app = app
        self.service_name = service_name

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        start = time.perf_counter()

        # Inject request-id for downstream propagation
        scope["state"] = getattr(scope, "state", {})

        status_code = 500
        async def send_wrapper(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            span = trace.get_current_span()
            span_ctx = span.get_span_context()

            log_record = {
                "service":    self.service_name,
                "request_id": request_id,
                "method":     request.method,
                "path":       request.url.path,
                "status":     status_code,
                "duration_ms": round(duration_ms, 2),
                "trace_id":   format(span_ctx.trace_id, "032x") if span_ctx.is_valid else None,
                "span_id":    format(span_ctx.span_id,  "016x") if span_ctx.is_valid else None,
            }
            level = logging.WARNING if status_code >= 400 else logging.INFO
            logger.log(level, json.dumps(log_record))


def add_observability_middleware(app, service_name: str) -> None:
    """Attach structured logging and OTEL HTTP traces/metrics to a FastAPI app."""
    from starlette.middleware.base import BaseHTTPMiddleware
    app.add_middleware(BaseHTTPMiddleware, dispatch=_make_dispatch(service_name))
    # The global FastAPIInstrumentor().instrument() only patches fastapi.FastAPI,
    # which misses services that did `from fastapi import FastAPI` beforehand.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/metrics,/health")


def _make_dispatch(service_name: str) -> Callable:
    async def dispatch(request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000

        span = trace.get_current_span()
        span_ctx = span.get_span_context()

        log_record = {
            "service":     service_name,
            "request_id":  request_id,
            "method":      request.method,
            "path":        request.url.path,
            "status":      response.status_code,
            "duration_ms": round(duration_ms, 2),
            "trace_id":    format(span_ctx.trace_id, "032x") if span_ctx.is_valid else None,
            "span_id":     format(span_ctx.span_id,  "016x") if span_ctx.is_valid else None,
        }
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        logger.log(level, json.dumps(log_record))

        response.headers["x-request-id"] = request_id
        return response

    return dispatch
