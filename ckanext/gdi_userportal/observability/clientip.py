# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Client addresses for logs and spans.

A client IP is personal data, so it is truncated before it enters any log line or span attribute, unless
``LOG_CLIENT_IP_MODE`` says otherwise:

* ``truncate`` (default): IPv4 keeps the /24 (last octet zeroed), IPv6 keeps the /48.
* ``full``: the address as it was received.
* ``none``: no address is logged (the field is null).

The client is found in ``X-Forwarded-For``. ``TRUSTED_PROXY_COUNT`` is the number of proxies in front of CKAN that
add their entry to the header (default 1). Each of them appends the address of its own peer, so with the header
``a, b, c`` and one trusted proxy, ``c`` is the address the proxy saw and the first untrusted hop is the entry at
position ``len - TRUSTED_PROXY_COUNT``. With no entries left (or ``TRUSTED_PROXY_COUNT=0``) the header is ignored and
``REMOTE_ADDR`` is used. A header the proxy did not write is therefore never taken beyond the trusted hops.
"""

import ipaddress
import os

MODES = ("truncate", "full", "none")
DEFAULT_MODE = "truncate"
DEFAULT_TRUSTED_PROXY_COUNT = 1


def client_ip_mode(environ=None):
    """The mode of ``LOG_CLIENT_IP_MODE``. An unknown value gives the default, which is the privacy-safe one."""
    environ = os.environ if environ is None else environ
    value = (environ.get("LOG_CLIENT_IP_MODE") or DEFAULT_MODE).strip().lower()
    return value if value in MODES else DEFAULT_MODE


def trusted_proxy_count(environ=None):
    environ = os.environ if environ is None else environ
    raw = (environ.get("TRUSTED_PROXY_COUNT") or "").strip()
    if not raw:
        return DEFAULT_TRUSTED_PROXY_COUNT
    try:
        return max(0, int(raw))
    except ValueError:
        return DEFAULT_TRUSTED_PROXY_COUNT


def parse_address(raw):
    """The ``ipaddress`` object of an address as a proxy writes it (``1.2.3.4``, ``1.2.3.4:80``, ``[::1]:80``, ``::1``)."""
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if not value:
        return None
    if value.startswith("["):
        end = value.find("]")
        if end == -1:
            return None
        value = value[1:end]
    elif value.count(":") == 1:
        value = value.split(":", 1)[0]
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def resolve_client_address(forwarded_for_values, remote_addr, trusted_count):
    """
    The address of the client, untruncated. ``forwarded_for_values`` is the list of the X-Forwarded-For header
    lines (possibly empty); ``remote_addr`` is REMOTE_ADDR.
    """
    if trusted_count < 1:
        return remote_addr
    entries = []
    for line in forwarded_for_values or []:
        entries.extend(part.strip() for part in str(line).split(",") if part.strip())
    if len(entries) < trusted_count:
        return remote_addr
    candidate = entries[len(entries) - trusted_count]
    return candidate if parse_address(candidate) is not None else remote_addr


def truncate_address(raw, mode=DEFAULT_MODE):
    """The address as it may be logged under ``mode``, or None when it cannot be logged or is not an address."""
    if mode == "none":
        return None
    address = parse_address(raw)
    if address is None:
        return None
    if mode == "full":
        return str(address)
    if address.version == 6 and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network("{}/{}".format(address, prefix), strict=False).network_address)


def loggable_client_address(forwarded_for_values, remote_addr, environ=None):
    """Resolve the client and truncate it under the configured mode: the one value a log line or span may hold."""
    environ = os.environ if environ is None else environ
    client = resolve_client_address(forwarded_for_values, remote_addr, trusted_proxy_count(environ))
    return truncate_address(client, client_ip_mode(environ))
