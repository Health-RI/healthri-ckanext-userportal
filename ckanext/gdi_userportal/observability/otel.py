# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
A span processor that keeps client addresses out of the exported spans.

The Flask instrumentation writes the peer address as ``net.peer.ip`` (REMOTE_ADDR, which is the proxy in front of
CKAN, and the client when there is none), and other instrumentations write addresses under other keys. Every attribute
whose value is an IP address is replaced by its truncated form (see clientip.py), or removed in ``none`` mode. It runs in
``on_end``, after the instrumentation has set its attributes and before the batch exporter reads them, so it covers
the attributes that the wsgi middleware sets before our own hooks run.
"""

from opentelemetry.attributes import BoundedAttributes
from opentelemetry.sdk.trace import SpanProcessor

from ckanext.gdi_userportal.observability.clientip import client_ip_mode, parse_address, truncate_address


class ClientAddressScrubber(SpanProcessor):
    def on_start(self, span, parent_context=None):
        return None

    def on_end(self, span):
        attributes = getattr(span, "_attributes", None)
        if not attributes:
            return
        mode = client_ip_mode()
        changed = False
        scrubbed = {}
        for key, value in attributes.items():
            if isinstance(value, str) and parse_address(value) is not None:
                truncated = truncate_address(value, mode)
                changed = True
                if truncated is not None:
                    scrubbed[key] = truncated
                continue
            scrubbed[key] = value
        if changed:
            # An ended span holds its attributes immutable: the scrubbed set replaces them (same limits, same flag)
            span._attributes = BoundedAttributes(
                maxlen=attributes.maxlen,
                attributes=scrubbed,
                immutable=True,
                max_value_len=attributes.max_value_len,
            )

    def shutdown(self):
        return None

    def force_flush(self, timeout_millis=30000):
        return True
