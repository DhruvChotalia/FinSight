"""Unit tests for observability telemetry bootstrap and middleware."""
import json
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient


class TestSetupTelemetry:
    def test_setup_idempotent(self):
        """Calling setup_telemetry twice should not raise or double-register."""
        from services.observability import telemetry as t
        t._initialized = False  # reset for test isolation

        with patch("services.observability.telemetry.OTLPSpanExporter"), \
             patch("services.observability.telemetry.FastAPIInstrumentor"), \
             patch("services.observability.telemetry.HTTPXClientInstrumentor"), \
             patch("services.observability.telemetry.LoggingInstrumentor"), \
             patch("services.observability.telemetry.PrometheusMetricReader"):
            from services.observability.telemetry import setup_telemetry
            setup_telemetry("test-service-1")
            setup_telemetry("test-service-1")  # second call must be no-op
        t._initialized = False

    def test_get_tracer_returns_tracer(self):
        from services.observability.telemetry import get_tracer
        from opentelemetry import trace
        tracer = get_tracer("test")
        assert tracer is not None

    def test_get_meter_returns_meter(self):
        from services.observability.telemetry import get_meter
        meter = get_meter("test")
        assert meter is not None


class TestStructuredLoggingMiddleware:
    def test_request_id_injected_in_response(self):
        app = FastAPI()

        @app.get("/ping")
        def ping():
            return {"ok": True}

        from services.observability.middleware import add_observability_middleware
        add_observability_middleware(app, "test-svc")
        client = TestClient(app)
        resp = client.get("/ping")
        assert resp.status_code == 200
        assert "x-request-id" in resp.headers

    def test_custom_request_id_propagated(self):
        app = FastAPI()

        @app.get("/ping")
        def ping():
            return {"ok": True}

        from services.observability.middleware import add_observability_middleware
        add_observability_middleware(app, "test-svc")
        client = TestClient(app)
        resp = client.get("/ping", headers={"x-request-id": "test-123"})
        assert resp.headers["x-request-id"] == "test-123"


class TestMetricsModule:
    def test_counters_exist(self):
        from services.observability import metrics as m
        assert m.documents_processed is not None
        assert m.entities_extracted is not None
        assert m.llm_requests is not None
        assert m.alerts_generated is not None
        assert m.search_requests is not None
        assert m.graph_nodes_created is not None

    def test_histograms_exist(self):
        from services.observability import metrics as m
        assert m.nlp_processing_duration is not None
        assert m.llm_duration is not None
        assert m.graph_query_duration is not None
        assert m.search_duration is not None
