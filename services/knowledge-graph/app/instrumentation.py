"""Records the shared FinSight graph metrics; a no-op where they aren't installed."""
import functools
import time

try:
    from services.observability.metrics import (
        graph_nodes_created, graph_query_duration, set_risk_score,
    )
except ImportError:
    from opentelemetry.metrics import NoOpMeter

    _meter = NoOpMeter("finsight")
    graph_nodes_created = _meter.create_counter("finsight.graph.nodes_created")
    graph_query_duration = _meter.create_histogram("finsight.graph.query_duration")

    def set_risk_score(ticker: str, score: float) -> None:
        pass


def export_zero_counts() -> None:
    """Export the counters from startup so rate() sees the first real increment.

    Call after setup_telemetry(): values added before it are dropped.
    """
    graph_nodes_created.add(0)


def timed_query(name: str):
    """Record how long an async Neo4j query function takes, in milliseconds."""
    def decorator(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return await fn(*args, **kwargs)
            finally:
                graph_query_duration.record((time.perf_counter() - start) * 1000, {"query": name})
        return wrapper
    return decorator
