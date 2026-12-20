"""Optional OpenTelemetry spans. Never export questions, prompts, identities or drafts."""

from contextlib import contextmanager, nullcontext
from functools import lru_cache
import logging
import os


@lru_cache(maxsize=1)
def tracer():
    if os.getenv("SUPPORT_OTEL") != "true":
        return None
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": "trailhead-support"}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(timeout=5)))
        return provider.get_tracer("support.graph")
    except (ImportError, ValueError, RuntimeError):
        logging.warning("Optional telemetry unavailable. Local decision traces remain enabled.")
        return None


@contextmanager
def span(name):
    active = tracer()
    scope = (
        active.start_as_current_span(
            "support." + name, record_exception=False, set_status_on_exception=False
        )
        if active
        else nullcontext()
    )
    with scope as current:
        try:
            yield current
        except Exception:
            if current:
                current.set_attribute("support.failed", True)
            raise
