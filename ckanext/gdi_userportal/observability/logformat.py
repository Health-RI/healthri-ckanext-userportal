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


class JsonFormatter(logging.Formatter):
    def format(self, record):
        stamp = datetime.fromtimestamp(record.created, timezone.utc)
        payload = {}
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        payload["timestamp"] = stamp.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        payload["level"] = record.levelname
        payload["logger"] = record.name
        payload["message"] = record.getMessage()
        if record.exc_info or record.exc_text:
            payload["exception"] = record.exc_text or self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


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
