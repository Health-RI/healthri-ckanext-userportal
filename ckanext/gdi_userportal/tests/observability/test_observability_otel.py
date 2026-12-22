# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The exported spans carry no raw client address: the Flask instrumentation writes the peer (REMOTE_ADDR) as net.peer.ip,
and the scrubber replaces it. Runs with the pinned OpenTelemetry packages (skipped without them).
"""

import json

import pytest

pytest.importorskip("opentelemetry.instrumentation.flask")
pytest.importorskip("opentelemetry.sdk.trace.export.in_memory_span_exporter")

from flask import Flask  # noqa: E402
from opentelemetry import trace  # noqa: E402
from opentelemetry.instrumentation.flask import FlaskInstrumentor  # noqa: E402
from opentelemetry.sdk.trace import TracerProvider  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

from ckanext.gdi_userportal.observability.otel import ClientAddressScrubber  # noqa: E402


@pytest.fixture
def exporter(monkeypatch):
    monkeypatch.delenv("LOG_CLIENT_IP_MODE", raising=False)
    memory = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(ClientAddressScrubber())
    provider.add_span_processor(SimpleSpanProcessor(memory))
    # the provider of this test only: the global one can be set once per process
    yield memory, provider


def _app(provider):
    app = Flask("otel-test")

    @app.route("/dataset/<name>")
    def dataset(name):
        return "ok"

    FlaskInstrumentor().instrument_app(app, tracer_provider=provider)
    return app


def test_no_raw_client_address_in_exported_spans(exporter):
    memory, provider = exporter
    app = _app(provider)
    app.test_client().get(
        "/dataset/abc",
        headers={"X-Forwarded-For": "198.51.100.77, 10.0.0.2", "User-Agent": "probe"},
        environ_overrides={"REMOTE_ADDR": "203.0.113.45"},
    )
    spans = memory.get_finished_spans()
    assert spans, "no span was exported"
    dumped = json.dumps([dict(span.attributes) for span in spans], default=str)
    for raw in ("198.51.100.77", "10.0.0.2", "203.0.113.45"):
        assert raw not in dumped, raw
    assert "203.0.113.0" in dumped  # the peer, truncated: net.peer.ip


def test_scrubber_mode_none_removes_addresses(exporter, monkeypatch):
    monkeypatch.setenv("LOG_CLIENT_IP_MODE", "none")
    memory, provider = exporter
    _app(provider).test_client().get("/dataset/abc", environ_overrides={"REMOTE_ADDR": "203.0.113.45"})
    dumped = json.dumps([dict(span.attributes) for span in memory.get_finished_spans()], default=str)
    assert "203.0.113.45" not in dumped
    assert "net.peer.ip" not in dumped


def test_non_address_attributes_are_untouched(exporter):
    memory, provider = exporter
    tracer = provider.get_tracer("t")
    with tracer.start_as_current_span("s") as span:
        span.set_attribute("http.route", "/dataset/<name>")
        span.set_attribute("net.peer.ip", "198.51.100.1")
    (finished,) = memory.get_finished_spans()
    assert finished.attributes["http.route"] == "/dataset/<name>"
    assert finished.attributes["net.peer.ip"] == "198.51.100.0"
