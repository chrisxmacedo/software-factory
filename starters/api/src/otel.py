"""Export one health span and a zero error gauge when OTEL is configured."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager


def _endpoint() -> str | None:
    raw = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if not raw:
        return None
    return raw.removeprefix("http://").removeprefix("https://")


def setup_otel() -> None:
    endpoint = _endpoint()
    if endpoint is None:
        return
    from opentelemetry import metrics, trace
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
        OTLPMetricExporter,
    )
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create(
        {"service.name": os.environ.get("OTEL_SERVICE_NAME", "factory-api")}
    )
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(endpoint=endpoint, insecure=True),
            schedule_delay_millis=200,
        )
    )
    trace.set_tracer_provider(provider)
    reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=endpoint, insecure=True),
        export_interval_millis=2000,
        export_timeout_millis=1000,
    )
    metrics.set_meter_provider(
        MeterProvider(resource=resource, metric_readers=[reader])
    )

    def _errors(options: object) -> list:
        del options
        from opentelemetry.metrics import Observation

        return [Observation(0)]

    metrics.get_meter("factory-api").create_observable_gauge(
        "factory.errors", callbacks=[_errors]
    )


@contextmanager
def health_span(name: str) -> Iterator[None]:
    endpoint = _endpoint()
    if endpoint is None:
        yield
        return
    from opentelemetry import trace

    with trace.get_tracer("factory-api").start_as_current_span(name):
        yield
