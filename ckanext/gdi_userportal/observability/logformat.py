# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
One JSON object per log line on stdout, which the container runtime collects. The request log and the event log use
it; the other loggers of CKAN keep their own format.
"""

import json
import logging
import sys
from datetime import datetime, timezone

JSON_HANDLER_MARKER = "_gdi_json_handler"
REQUEST_LOGGER = "gdi_userportal.request"
EVENT_LOGGER = "gdi_userportal.events"


CONTEXT_KEYS = ("request_id", "trace_id", "user")
MAX_EXCEPTION_LENGTH = 1500


class JsonFormatter(logging.Formatter):
    """
    One short object per line.

    An event (a record whose ``fields`` has an ``event``, every event and request line) is written as its event: no
    ``logger`` and no ``msg``, which would repeat the name. Any other record (CKAN, harvest, this extension) is written
    with ``logger`` and ``msg``. Both carry the request context of the record when it was made in a request
    (``request_id``, ``trace_id``, ``user``, see context.py). A traceback is one capped string in ``exc``. Null fields
    are left out: a missing field is not a null.
    """

    def format(self, record):
        stamp = datetime.fromtimestamp(record.created, timezone.utc)
        payload = {"timestamp": stamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"), "level": record.levelname}
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict) and "event" in fields:
            payload.update((key, value) for key, value in fields.items() if value is not None)
        else:
            payload["logger"] = record.name
            payload["msg"] = record.getMessage()
            if isinstance(fields, dict):
                payload.update((key, value) for key, value in fields.items() if value is not None)
        for key in CONTEXT_KEYS:
            value = getattr(record, key, None)
            if value and key not in payload:
                payload[key] = value
        if record.exc_info or record.exc_text:
            text = record.exc_text or self.formatException(record.exc_info)
            payload["exc"] = text if len(text) <= MAX_EXCEPTION_LENGTH else text[:MAX_EXCEPTION_LENGTH] + "...[truncated]"
        return json.dumps(payload, default=str, ensure_ascii=False)


def stdout_root_handlers():
    """The stream handlers of the root logger that write to stdout or stderr (the container's console)."""
    import sys

    return [
        handler
        for handler in logging.getLogger().handlers
        if isinstance(handler, logging.StreamHandler) and getattr(handler, "stream", None) in (sys.stdout, sys.stderr)
    ]


def configure_json_logger(name, stream=None):
    """
    Give the logger ``name`` one JSON handler on stdout (or ``stream``) with the redaction filter, and stop it from
    passing records to the root handlers. Calling it again changes nothing.
    """
    from ckanext.gdi_userportal.observability.redaction import RedactingFilter

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.disabled = False
    if not any(getattr(handler, JSON_HANDLER_MARKER, False) for handler in logger.handlers):
        handler = logging.StreamHandler(stream or sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler.addFilter(RedactingFilter())
        setattr(handler, JSON_HANDLER_MARKER, True)
        logger.addHandler(handler)
    return logger
