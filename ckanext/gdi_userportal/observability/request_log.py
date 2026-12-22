# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The request log: one JSON line per HTTP request, from Flask hooks (so the route is the matched URL rule and the
user is the one CKAN identified), plus the ``api_token.write`` event for a write action made with an API token.

Fields: timestamp, level, logger, event (``http.request``), request_id, method, route, status, latency_ms, client_ip
(truncated, see clientip.py), user_agent, user (the CKAN user name, null when anonymous), api_token_id (the token's
``jti``, never the token), bytes (response length, null when unknown), trace_id (the OpenTelemetry trace, null without one). The query string is never logged.

Settings: ``LOG_REQUEST_SKIP_PATHS`` (comma-separated path prefixes that are not logged; default: static and webassets
files and the health probes). A request ID that arrives in ``X-Request-Id`` is used when it is a plain token of at most
128 characters, otherwise a new one is made; the ID is sent back in the ``X-Request-Id`` response header.
"""

import base64
import json
import logging
import os
import re
import time
import uuid

from ckanext.gdi_userportal.observability.clientip import client_ip_mode, loggable_client_address
from ckanext.gdi_userportal.observability.events import clean_value, log_event
from ckanext.gdi_userportal.observability.logformat import REQUEST_LOGGER, configure_json_logger

REQUEST_ID_HEADER = "X-Request-Id"
DEFAULT_SKIP_PATHS = ("/static/", "/webassets/", "/api/util/status", "/api/3/action/status_show")
WRITE_METHODS = frozenset(("POST", "PUT", "PATCH", "DELETE"))
MAX_USER_AGENT = 300
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._\-]{1,128}$")
_ID_SEGMENT = re.compile(r"^(?:\d+|[0-9a-fA-F\-]{8,})$")

log = logging.getLogger(__name__)


def skip_paths(environ=None):
    environ = os.environ if environ is None else environ
    raw = environ.get("LOG_REQUEST_SKIP_PATHS")
    if raw is None or not raw.strip():
        return DEFAULT_SKIP_PATHS
    return tuple(part.strip() for part in raw.split(",") if part.strip())


def is_skipped(path, prefixes):
    return any(path.startswith(prefix) for prefix in prefixes)


def route_for(path, url_rule=None):
    """The matched URL rule. Without one (404, and the paths no rule matches) the path with its ids collapsed."""
    if url_rule:
        return url_rule
    segments = [("{id}" if _ID_SEGMENT.match(part) else part) for part in path.split("/")]
    return "/".join(segments)


def token_id(authorization):
    """
    The ``jti`` of a CKAN API token (a JWT) in an Authorization header, read without the secret: the id is not a
    secret, the token is. None for a header that is not a token (a session, no header, a legacy key).
    """
    if not authorization or not isinstance(authorization, str):
        return None
    value = authorization.strip()
    for scheme in ("Bearer ", "Token "):
        if value[: len(scheme)].lower() == scheme.lower():
            value = value[len(scheme):].strip()
            break
    parts = value.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4))
        claims = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    jti = claims.get("jti") if isinstance(claims, dict) else None
    return jti if isinstance(jti, str) and _REQUEST_ID.match(jti) else None


def action_name(path):
    """The action of ``/api/3/action/<name>``, or None."""
    marker = "/api/3/action/"
    if path.startswith(marker):
        return path[len(marker):].strip("/").split("/")[0] or None
    return None


def _incoming_request_id(headers):
    value = (headers.get(REQUEST_ID_HEADER) or "").strip()
    return value if _REQUEST_ID.match(value) else uuid.uuid4().hex


def _response_bytes(response):
    if response.content_length is not None:
        return response.content_length
    if response.is_streamed or response.direct_passthrough:
        return None
    return len(response.get_data())


def install_request_logging(app):
    """Register the request hooks on a Flask app. Idempotent."""
    from flask import g, request

    if getattr(app, "_gdi_request_logging", False):
        return
    app._gdi_request_logging = True
    configure_json_logger(REQUEST_LOGGER)
    prefixes = skip_paths()
    mode_ip = client_ip_mode()

    @app.before_request
    def _start_request_record():
        g.gdi_started = time.perf_counter()
        g.gdi_request_id = _incoming_request_id(request.headers)
        g.gdi_token_id = token_id(request.headers.get("Authorization"))
        g.gdi_logged = False
        g.gdi_trace_id = None
        try:
            from opentelemetry import trace

            span = trace.get_current_span()
            context = span.get_span_context()
            if context.is_valid:
                g.gdi_trace_id = format(context.trace_id, "032x")
            if span.is_recording():
                client = loggable_client_address(request.headers.getlist("X-Forwarded-For"), request.remote_addr)
                if client is not None:
                    span.set_attribute("client.address", client)
                    span.set_attribute("http.client_ip", client)
                span.set_attribute("request_id", g.gdi_request_id)
        except Exception:  # telemetry must not fail a request
            log.debug("could not set the span attributes of the request", exc_info=True)

    @app.after_request
    def _log_request(response):
        response.headers[REQUEST_ID_HEADER] = getattr(g, "gdi_request_id", uuid.uuid4().hex)
        if not is_skipped(request.path, prefixes):
            _write_record(response.status_code, response)
        return response

    @app.teardown_request
    def _log_unhandled(exc):
        # An exception that no handler answered: Flask's 500 may not pass through after_request.
        if exc is not None and not getattr(g, "gdi_logged", True) and not is_skipped(request.path, prefixes):
            _write_record(500, None)

    def _write_record(status, response):
        g.gdi_logged = True
        started = getattr(g, "gdi_started", None)
        latency = round((time.perf_counter() - started) * 1000, 3) if started is not None else None
        user = getattr(g, "user", None) or None
        api_token = getattr(g, "gdi_token_id", None)
        client = loggable_client_address(request.headers.getlist("X-Forwarded-For"), request.remote_addr)
        user_agent = clean_value((request.headers.get("User-Agent") or "")[:MAX_USER_AGENT]) or None
        route = route_for(request.path, request.url_rule.rule if request.url_rule else None)
        fields = {
            "event": "http.request",
            "request_id": g.gdi_request_id,
            "trace_id": getattr(g, "gdi_trace_id", None),
            "method": request.method,
            "route": route,
            "status": status,
            "latency_ms": latency,
            "client_ip": client,
            "user_agent": user_agent,
            "user": user,
            "api_token_id": api_token,
            "bytes": _response_bytes(response) if response is not None else None,
        }
        level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
        logging.getLogger(REQUEST_LOGGER).log(level, "%s %s %s", request.method, route, status, extra={"fields": fields})
        if api_token and request.method in WRITE_METHODS:
            log_event(
                "api_token.write",
                action=action_name(request.path) or route,
                token_id=api_token,
                user=user,
                method=request.method,
                status=status,
                request_id=g.gdi_request_id,
            )
