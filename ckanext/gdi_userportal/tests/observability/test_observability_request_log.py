# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The request log on a Flask app: one JSON line per request, the matched route, no query string, truncated client
address, the token id and never the token. Host tests with a plain Flask app (no CKAN).
"""

import base64
import io
import json
import logging

import pytest
from flask import Flask, g, request

from ckanext.gdi_userportal.observability.logformat import EVENT_LOGGER, JSON_HANDLER_MARKER, REQUEST_LOGGER, configure_json_logger
from ckanext.gdi_userportal.observability.request_log import (
    action_name,
    install_request_logging,
    route_for,
    token_id,
)

CANARY = "Canary-Secret-91c2"


def _jwt(claims, signature=CANARY):
    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    return "{}.{}.{}".format(part({"alg": "HS256"}), part(claims), signature)


TOKEN = _jwt({"jti": "tok-1234", "sub": "alice"})


@pytest.fixture
def buffer(monkeypatch):
    """Both JSON loggers write to one buffer of the test; the default environment of the settings."""
    for name in ("LOG_CLIENT_IP_MODE", "TRUSTED_PROXY_COUNT", "LOG_REQUEST_SKIP_PATHS"):
        monkeypatch.delenv(name, raising=False)
    out = io.StringIO()
    for name in (REQUEST_LOGGER, EVENT_LOGGER):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if getattr(handler, JSON_HANDLER_MARKER, False):
                logger.removeHandler(handler)
        configure_json_logger(name, stream=out)
    yield out
    for name in (REQUEST_LOGGER, EVENT_LOGGER):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if getattr(handler, JSON_HANDLER_MARKER, False):
                logger.removeHandler(handler)


def make_app(monkeypatch, **env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    app = Flask("request-log-test")
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.before_request
    def identify():
        g.user = request.headers.get("X-Test-User", "")

    @app.route("/dataset/<dataset_id>")
    def dataset(dataset_id):
        return "ok"

    @app.route("/api/3/action/<name>", methods=["GET", "POST"])
    def action(name):
        return "{}"

    @app.route("/boom")
    def boom():
        raise RuntimeError("failed with password=%s" % CANARY)

    @app.route("/static/<path:name>")
    def static_file(name):
        return "s"

    @app.route("/api/util/status")
    def status():
        return "{}"

    install_request_logging(app)
    return app


def _records(buffer, logger=REQUEST_LOGGER):
    lines = [json.loads(line) for line in buffer.getvalue().splitlines() if line.strip()]
    return [line for line in lines if line["logger"] == logger]


def test_one_line_per_request_with_the_fields(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    response = client.get("/dataset/abc-123", headers={"X-Test-User": "alice", "User-Agent": "curl/8"})
    (line,) = _records(buffer)
    assert response.headers["X-Request-Id"] == line["request_id"]
    assert line["method"] == "GET"
    assert line["route"] == "/dataset/<dataset_id>"
    assert line["status"] == 200
    assert line["user"] == "alice"
    assert line["user_agent"] == "curl/8"
    assert line["bytes"] == 2
    assert line["latency_ms"] >= 0
    assert line["client_ip"] is None or line["client_ip"].endswith(".0") or ":" in line["client_ip"]
    assert line["timestamp"].endswith("Z") and line["level"] == "INFO"


def test_anonymous_user_is_null(monkeypatch, buffer):
    make_app(monkeypatch).test_client().get("/dataset/x")
    (line,) = _records(buffer)
    assert line["user"] is None


def test_query_string_and_token_never_logged(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    client.get("/dataset/x?api_token=%s&q=%s" % (CANARY, CANARY), headers={"Authorization": "Bearer " + TOKEN})
    output = buffer.getvalue()
    assert CANARY not in output
    assert TOKEN not in output
    assert "tok-1234" in output  # the id, not the secret
    (line,) = _records(buffer)
    assert "?" not in line["route"] and line["route"] == "/dataset/<dataset_id>"


def test_api_token_write_is_an_event_with_the_id_only(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    client.post("/api/3/action/package_create", headers={"Authorization": "Bearer " + TOKEN, "X-Test-User": "alice"})
    client.get("/api/3/action/package_show", headers={"Authorization": "Bearer " + TOKEN, "X-Test-User": "alice"})
    events = _records(buffer, EVENT_LOGGER)
    assert len(events) == 1
    assert events[0]["event"] == "api_token.write"
    assert events[0]["action"] == "package_create"
    assert events[0]["token_id"] == "tok-1234"
    assert events[0]["user"] == "alice"
    assert CANARY not in buffer.getvalue()


def test_session_write_is_not_a_token_event(monkeypatch, buffer):
    make_app(monkeypatch).test_client().post("/api/3/action/package_create", headers={"X-Test-User": "bob"})
    assert _records(buffer, EVENT_LOGGER) == []


def test_client_address_is_truncated_behind_one_proxy(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    client.get("/dataset/x", headers={"X-Forwarded-For": "198.51.100.7, 10.0.0.2"})
    (line,) = _records(buffer)
    assert line["client_ip"] == "10.0.0.0"
    assert "198.51.100" not in buffer.getvalue()


def test_client_address_full_and_none_modes(monkeypatch, buffer):
    client = make_app(monkeypatch, LOG_CLIENT_IP_MODE="full").test_client()
    client.get("/dataset/x", headers={"X-Forwarded-For": "198.51.100.7, 10.0.0.2"})
    assert _records(buffer)[-1]["client_ip"] == "10.0.0.2"


def test_client_address_none_mode_logs_null(monkeypatch, buffer):
    client = make_app(monkeypatch, LOG_CLIENT_IP_MODE="none").test_client()
    client.get("/dataset/x", headers={"X-Forwarded-For": "198.51.100.7, 10.0.0.2"})
    (line,) = _records(buffer)
    assert line["client_ip"] is None
    assert "10.0.0" not in buffer.getvalue()


def test_incoming_request_id_is_kept_and_bad_one_replaced(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    kept = client.get("/dataset/x", headers={"X-Request-Id": "req-42.a"})
    assert kept.headers["X-Request-Id"] == "req-42.a"
    bad = 'bad id "quoted" <x>'
    replaced = client.get("/dataset/x", headers={"X-Request-Id": bad})
    assert replaced.headers["X-Request-Id"] != bad
    assert len(replaced.headers["X-Request-Id"]) == 32
    assert "bad id" not in buffer.getvalue()


def test_skipped_paths_are_not_logged(monkeypatch, buffer):
    client = make_app(monkeypatch).test_client()
    client.get("/static/site.css")
    client.get("/api/util/status")
    assert _records(buffer) == []


def test_skip_list_is_configurable(monkeypatch, buffer):
    client = make_app(monkeypatch, LOG_REQUEST_SKIP_PATHS="/dataset/").test_client()
    client.get("/dataset/x")
    client.get("/api/util/status")
    assert [line["route"] for line in _records(buffer)] == ["/api/util/status"]


def test_unmatched_path_is_collapsed(monkeypatch, buffer):
    make_app(monkeypatch).test_client().get("/nothing/12345678/abcdef12-3456-7890-abcd-ef1234567890")
    (line,) = _records(buffer)
    assert line["status"] == 404
    assert line["route"] == "/nothing/{id}/{id}"


def test_unhandled_error_is_logged_as_500_without_the_secret(monkeypatch, buffer):
    response = make_app(monkeypatch).test_client().get("/boom")
    assert response.status_code == 500
    (line,) = _records(buffer)
    assert line["status"] == 500
    assert line["level"] == "ERROR"
    assert CANARY not in buffer.getvalue()


def test_user_agent_with_a_credential_is_redacted(monkeypatch, buffer):
    make_app(monkeypatch).test_client().get("/dataset/x", headers={"User-Agent": "tool password=%s" % CANARY})
    assert CANARY not in buffer.getvalue()


def test_token_id_reads_the_jti_only():
    assert token_id("Bearer " + TOKEN) == "tok-1234"
    assert token_id("Token " + TOKEN) == "tok-1234"
    assert token_id(TOKEN) == "tok-1234"
    assert token_id("Basic dXNlcjpwYXNz") is None
    assert token_id("legacy-api-key-without-dots") is None
    assert token_id(None) is None
    assert token_id("a.b.c") is None  # not base64 JSON


def test_route_for_collapses_ids_without_a_rule():
    assert route_for("/dataset/abc", "/dataset/<id>") == "/dataset/<id>"
    assert route_for("/x/123456/y") == "/x/{id}/y"
    assert route_for("/x/plain-name") == "/x/plain-name"


def test_action_name():
    assert action_name("/api/3/action/package_patch") == "package_patch"
    assert action_name("/api/3/action/") is None
    assert action_name("/dataset/x") is None
