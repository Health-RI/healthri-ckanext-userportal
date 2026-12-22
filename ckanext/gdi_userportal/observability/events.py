# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Structured events: one JSON line per event on stdout, ``{"event": ..., "timestamp": ..., "level": ..., <fields>}``.

``log_event`` never raises: a failure to log must not fail the harvest, the index or the start of CKAN. Field values
are redacted and long strings are cut, so a text that a caller passes cannot carry a credential or grow without bound.
"""

import logging

from ckanext.gdi_userportal.observability.logformat import EVENT_LOGGER, configure_json_logger
from ckanext.gdi_userportal.observability.redaction import redact_text

MAX_VALUE_LENGTH = 200
MAX_ERROR_LENGTH = 200
TRUNCATED_SUFFIX = "...[truncated]"

log = logging.getLogger(__name__)


MAX_LIST_ITEMS = 5


def clean_value(value):
    """
    A value that is safe to log: numbers and booleans as they are, a list as a short list of such values, everything
    else as a redacted, bounded string.
    """
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [clean_value(item) for item in value[:MAX_LIST_ITEMS]]
    text = redact_text(value if isinstance(value, str) else str(value))
    if len(text) > MAX_VALUE_LENGTH:
        text = text[:MAX_VALUE_LENGTH] + TRUNCATED_SUFFIX
    return text


def error_text(error, limit=MAX_ERROR_LENGTH):
    """``ExceptionType: message`` of an exception, redacted and cut: the one form an error takes in an event."""
    text = redact_text("%s: %s" % (type(error).__name__, error))
    return text if len(text) <= limit else text[:limit] + TRUNCATED_SUFFIX


def event_logger():
    logger = configure_json_logger(EVENT_LOGGER)
    logger.disabled = False  # a later logging.config.fileConfig (the harvest migrations) disables existing loggers
    return logger


def log_event(event, level=logging.INFO, **fields):
    """Write the event ``event`` with ``fields``. Returns nothing and never raises."""
    try:
        payload = {"event": event}
        payload.update({key: clean_value(value) for key, value in fields.items()})
        event_logger().log(level, event, extra={"fields": payload})
    except Exception:  # the event is lost, the caller goes on
        log.warning("could not write the event %s", event, exc_info=True)
