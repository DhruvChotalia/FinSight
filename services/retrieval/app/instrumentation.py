"""Records the shared FinSight retrieval metrics; a no-op where they aren't installed."""
try:
    from services.observability.metrics import chunks_indexed, search_duration, search_requests
except ImportError:
    from opentelemetry.metrics import NoOpMeter

    _meter = NoOpMeter("finsight")
    chunks_indexed = _meter.create_counter("finsight.retrieval.chunks_indexed")
    search_duration = _meter.create_histogram("finsight.retrieval.search_duration")
    search_requests = _meter.create_counter("finsight.retrieval.search_requests")


def export_zero_counts() -> None:
    """Export the counters from startup so rate() sees the first real increment.

    Call after setup_telemetry(): values added before it are dropped.
    """
    chunks_indexed.add(0)
    search_requests.add(0)
