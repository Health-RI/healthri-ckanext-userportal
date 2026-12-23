# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The request log: one JSON line per HTTP request, from Flask hooks (so the route is the matched URL rule and the user is
the one CKAN identified), plus ``api_token.write`` for a write action made with an API token.

The field set is the one of the discovery service (healthri-discovery-service, src/observability.rs): event
``http.request``, request_id, trace_id, method, route, status, latency_ms, client_ip, user_agent, origin,
accept_language, has_authorization, bytes, query_len, query_hash; and, for CKAN, user and api_token_id. A field with no
value is left out. Level: INFO below 400, WARNING for 4xx, ERROR for 5xx.

The query string is never logged. For the free-text ``q`` of a request the line has its length and a hash instead:
``q`` is read from the query string, and from the JSON body only when CKAN has parsed that body already (the middleware
never reads a body). The hash is the first 8 bytes of the SHA-256 of ``q`` trimmed and lowercased, as 16 hex characters.

Settings: ``LOG_REQUEST_SKIP_PATHS`` (path prefixes not logged; default: static and webassets files and the health
probes). An incoming ``X-Request-Id`` is kept when it is a plain token of at most 128 characters, otherwise a new one is
made; the id is returned in the ``X-Request-Id`` response header.
"""

import base64
import hashlib
import json
import logging
import os
import re
import time
import uuid

from ckanext.gdi_userportal.observability.clientip import client_ip_mode, loggable_client_address
from ckanext.gdi_userportal.observability.events import error_text, log_event
from ckanext.gdi_userportal.observability.logformat import REQUEST_LOGGER, configure_json_logger
from ckanext.gdi_userportal.observability.redaction import redact_text

REQUEST_ID_HEADER = "X-Request-Id"
DEFAULT_SKIP_PATHS = ("/static/", "/webassets/", "/api/util/status", "/api/3/action/status_show")
WRITE_METHODS = frozenset(("POST", "PUT", "PATCH", "DELETE"))
LOGIN_PATH = "/user/login"
MAX_USER_AGENT = 200
MAX_HEADER = 256
AUTH_HEADERS = ("Authorization", "X-CKAN-API-Key")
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
    return "/".join(("{id}" if _ID_SEGMENT.match(part) else part) for part in path.split("/"))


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


def query_text_fields(text):
    """``query_len`` and ``query_hash`` of the free text of a request (never the text)."""
    if text is None:
        return {}
    digest = hashlib.sha256(text.strip().lower().encode("utf-8")).digest()[:8].hex()
    return {"query_len": len(text), "query_hash": digest}


def capped(value, limit):
    """A header value as the log keeps it: redacted and cut at ``limit`` characters, None when empty."""
    if not value:
        return None
    text = redact_text(value.strip())[:limit]
    return text or None


def _parsed_json_body(request):
    """The JSON body if CKAN already parsed it (the cache of get_json), else None. The body is never read here."""
    cached = getattr(request, "_cached_json", None)
    if isinstance(cached, tuple):
        for value in cached:
            if isinstance(value, dict):
                return value
    return None


def _query_text(request):
    text = request.args.get("q")
    if text is None:
        body = _parsed_json_body(request)
        text = body.get("q") if body else None
    return text if isinstance(text, str) else None


MAX_ERROR_BODY = 8192


def cap_text(value, limit=200):
    """Redacted and cut at ``limit`` characters: the form a cause takes in a log line."""
    text = redact_text(str(value))
    return text if len(text) <= limit else text[:limit] + "..."


def api_error(response):
    """
    The cause of an API error answer (CKAN's ``{"success": false, "error": {"__type": ..., "message": ...}}``), as
    ``Type: message``. None for any other answer, or one too large to read here.
    """
    if response is None or response.is_streamed or response.mimetype != "application/json":
        return None
    data = response.get_data()
    if len(data) > MAX_ERROR_BODY:
        return None
    try:
        body = json.loads(data)
    except ValueError:
        return None
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return None
    message = error.get("message", "")
    if not isinstance(message, str):
        message = json.dumps(message, default=str)
    return cap_text("%s: %s" % (error.get("__type") or "Error", message))


def _incoming_request_id(headers):
    value = (headers.get(REQUEST_ID_HEADER) or "").strip()
    return value if _REQUEST_ID.match(value) else uuid.uuid4().hex


def _response_bytes(response):
    if response.content_length is not None:
        return response.content_length
    if response.is_streamed or response.direct_passthrough:
        return None
    return len(response.get_data())


def _level(status):
    if status >= 500:
        return logging.ERROR
    if status >= 400:
        return logging.WARNING
    return logging.INFO


def install_request_logging(app):
    """Register the request hooks on a Flask app. Idempotent."""
    from flask import g, got_request_exception, request

    try:
        from opentelemetry import trace
    except ImportError:  # no telemetry installed: the log still works
        trace = None

    if getattr(app, "_gdi_request_logging", False):
        return
    app._gdi_request_logging = True
    configure_json_logger(REQUEST_LOGGER)
    prefixes = skip_paths()

    def _remember_error(sender, exception=None, **extra):
        # Flask sends this inside the request, before the 500 response is logged: the cause goes on the request line
        g.gdi_error = error_text(exception) if exception is not None else None

    # weak=False: the closure is not otherwise referenced, and blinker holds receivers weakly
    got_request_exception.connect(_remember_error, app, weak=False)

    @app.before_request
    def _start_request_record():
        g.gdi_started = time.perf_counter()
        g.gdi_request_id = _incoming_request_id(request.headers)
        g.gdi_token_id = token_id(request.headers.get("Authorization"))
        g.gdi_logged = False
        g.gdi_trace_id = None
        if trace is None:
            return
        try:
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

    def _ensure_started():
        # A before_request function that ran earlier may have answered the request (CKAN's CSRF check, the
        # identity check): Flask then skips the rest, so the record may not have been started.
        if getattr(g, "gdi_request_id", None) is None:
            _start_request_record()

    # First, so the request id, the start time and the span attributes cover CKAN's own before-request work
    # and a request that one of its functions answers.
    functions = app.before_request_funcs.setdefault(None, [])
    if _start_request_record in functions:
        functions.remove(_start_request_record)
    functions.insert(0, _start_request_record)

    @app.after_request
    def _log_request(response):
        _ensure_started()
        response.headers[REQUEST_ID_HEADER] = g.gdi_request_id
        if not is_skipped(request.path, prefixes):
            try:
                _write_record(response.status_code, response)
            except Exception:  # logging must not fail a request
                log.warning("could not write the request line", exc_info=True)
        if request.method == "POST" and request.path == LOGIN_PATH and response.status_code == 200:
            # CKAN answers a failed login with the form again, status 200
            log_event(
                "auth.login.failed",
                level=logging.WARNING,
                login=cap_text(request.form.get("login") or "", 64) or None,
                client_ip=loggable_client_address(request.headers.getlist("X-Forwarded-For"), request.remote_addr),
                request_id=g.gdi_request_id,
            )
        return response

    @app.teardown_request
    def _log_unhandled(exc):
        # An exception that no handler answered: Flask's 500 may not pass through after_request.
        if exc is not None and not getattr(g, "gdi_logged", False) and not is_skipped(request.path, prefixes):
            _ensure_started()
            _write_record(500, None)

    def _write_record(status, response):
        g.gdi_logged = True
        started = getattr(g, "gdi_started", None)
        latency = round((time.perf_counter() - started) * 1000, 3) if started is not None else None
        user = getattr(g, "user", None) or None
        api_token = getattr(g, "gdi_token_id", None)
        client = loggable_client_address(request.headers.getlist("X-Forwarded-For"), request.remote_addr)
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
            "user_agent": capped(request.headers.get("User-Agent"), MAX_USER_AGENT),
            "origin": capped(request.headers.get("Origin"), MAX_HEADER),
            "accept_language": capped(request.headers.get("Accept-Language"), MAX_HEADER),
            "has_authorization": any(request.headers.get(name) for name in AUTH_HEADERS),
            "bytes": _response_bytes(response) if response is not None else None,
            "user": user,
            "api_token_id": api_token,
        }
        if request.path.startswith("/api/"):
            fields["action"] = action_name(request.path)
        if status >= 500:
            # CKAN's action view catches its own exceptions and answers with the error as JSON: Flask never sees them
            fields["error"] = getattr(g, "gdi_error", None) or (api_error(response) if response is not None else None)
        elif status >= 400:
            fields["error"] = api_error(response) if response is not None else None
        fields.update(query_text_fields(_query_text(request)))
        logging.getLogger(REQUEST_LOGGER).log(_level(status), "http.request", extra={"fields": fields})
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
