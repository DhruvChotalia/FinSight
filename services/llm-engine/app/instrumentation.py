"""Records the shared FinSight LLM metrics; a no-op where they aren't installed."""
try:
    from services.observability.metrics import llm_duration, llm_requests, llm_tokens_used
except ImportError:
    from opentelemetry.metrics import NoOpMeter

    _meter = NoOpMeter("finsight")
    llm_duration = _meter.create_histogram("finsight.llm.inference_duration")
    llm_requests = _meter.create_counter("finsight.llm.requests")
    llm_tokens_used = _meter.create_counter("finsight.llm.tokens_used")


def export_zero_counts() -> None:
    """Export the counters from startup so rate() sees the first real increment.

    Call after setup_telemetry(): values added before it are dropped.
    """
    llm_requests.add(0)
    llm_tokens_used.add(0)
