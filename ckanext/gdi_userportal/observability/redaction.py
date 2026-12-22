# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Redaction of credentials in log text.

``redact_text`` replaces the secret part of URLs with credentials, ``key=value`` and ``key: value`` pairs whose key
names a secret, ``Authorization`` header values and bare JWTs. ``RedactingFilter`` applies it to a log record
(message, arguments, traceback and the structured ``fields`` of an event) and is attached to the handlers, so that
it also covers records that a library logs.
"""

import logging
import re

from ckanext.gdi_userportal.observability.context import request_attributes

REDACTED = "***"

_URL_CREDENTIALS = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://)([^/\s:@]*):([^/\s@]+)@")
_AUTHORIZATION = re.compile(r"(?i)\b(authorization)(\s*[:=]\s*)(?:(bearer|basic|token)\s+)?([^\s,;'\"]+)")
_SCHEME_TOKEN = re.compile(r"(?i)\b(bearer|basic)(\s+)([A-Za-z0-9._~+/=\-]+)")
_KEY_VALUE = re.compile(
    r"(?i)\b([a-z0-9_.\-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)[a-z0-9_.\-]*)"
    r"(['\"]?\s*[=:]\s*)(\"|')?([^\s&;,'\"]+)"
)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}")


def redact_text(text):
    """Return ``text`` with every credential replaced. Non-strings are returned unchanged."""
    if not isinstance(text, str):
        return text
    text = _URL_CREDENTIALS.sub(lambda m: "{}{}:{}@".format(m.group(1), REDACTED, REDACTED), text)
    text = _AUTHORIZATION.sub(lambda m: "{}{}{}{}".format(m.group(1), m.group(2), (m.group(3) or "") + (" " if m.group(3) else ""), REDACTED), text)
    text = _SCHEME_TOKEN.sub(lambda m: "{}{}{}".format(m.group(1), m.group(2), REDACTED), text)
    text = _KEY_VALUE.sub(lambda m: "{}{}{}{}".format(m.group(1), m.group(2), m.group(3) or "", REDACTED), text)
    text = _JWT.sub(REDACTED, text)
    return text


def redact_value(value):
    """Redact a field value: strings are redacted, containers are walked, everything else is returned as it is."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


REDACTED_MARK = "_gdi_redacted"
_FACTORY_MARK = "_gdi_redacting_factory"


class RedactingFilter(logging.Filter):
    """Redact the message, the arguments, the traceback and the ``fields`` of a record. Never drops a record."""

    def filter(self, record):
        if getattr(record, REDACTED_MARK, False):
            return True
        setattr(record, REDACTED_MARK, True)
        try:
            message = record.getMessage()
        except Exception:  # a message that cannot be formatted is replaced rather than leaked unredacted
            message = "<unformattable log message>"
        record.msg = redact_text(message)
        record.args = ()
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = redact_text(record.exc_text)
        if record.stack_info:
            record.stack_info = redact_text(record.stack_info)
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            record.fields = redact_value(fields)
        return True


def install_record_redaction():
    """
    Redact every record when it is created, by wrapping the record factory. A handler filter alone does not hold once
    ``logging.config.fileConfig`` or ``dictConfig`` (the harvest migrations call it) has replaced the handlers. The
    record is formatted here, which only happens for a record that a logger emits (the level check is before it).
    Idempotent.
    """
    current = logging.getLogRecordFactory()
    if getattr(current, _FACTORY_MARK, False):
        return
    redact = RedactingFilter()

    def factory(*args, **kwargs):
        record = current(*args, **kwargs)
        for key, value in request_attributes().items():
            if not hasattr(record, key):
                setattr(record, key, value)
        redact.filter(record)
        return record

    setattr(factory, _FACTORY_MARK, True)
    logging.setLogRecordFactory(factory)


def install_redaction(logger_names=None):
    """
    Redact every new record (install_record_redaction) and attach a RedactingFilter to every handler of the root
    logger and of the named loggers (default: all loggers that have handlers). Idempotent: a handler gets one filter.
    """
    install_record_redaction()
    manager = logging.Logger.manager
    loggers = [logging.getLogger()]
    if logger_names is None:
        loggers += [item for item in manager.loggerDict.values() if isinstance(item, logging.Logger)]
    else:
        loggers += [logging.getLogger(name) for name in logger_names]
    for logger in loggers:
        for handler in logger.handlers:
            if not any(isinstance(item, RedactingFilter) for item in handler.filters):
                handler.addFilter(RedactingFilter())
