# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The request context of a log record: the request_id, trace_id and user of the request that a record was made in, so
that an application log line (CKAN, harvest, this extension) can be joined to its request line. Attached by the record
factory (redaction.py) to every record made inside a Flask request; outside a request there is nothing to attach.
"""

CONTEXT_KEYS = ("request_id", "trace_id", "user")


def request_attributes():
    """The request_id, trace_id and user of the current request, without the keys that have no value."""
    try:
        from flask import g, has_request_context
    except ImportError:
        return {}
    if not has_request_context():
        return {}
    values = {
        "request_id": getattr(g, "gdi_request_id", None),
        "trace_id": getattr(g, "gdi_trace_id", None),
        "user": getattr(g, "user", None) or None,
    }
    return {key: value for key, value in values.items() if value}
