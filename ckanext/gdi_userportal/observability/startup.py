# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The one ``startup`` event of a container start: the settings that decide what the logs and the telemetry contain.
Host names only for the URLs, never a credential, a path or a query.
"""

from urllib.parse import urlsplit

from ckanext.gdi_userportal.observability.clientip import client_ip_mode, trusted_proxy_count
from ckanext.gdi_userportal.observability.request_log import skip_paths

OTEL_ENDPOINTS = ("OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "CONTAINERAPP_OTEL_TRACING_GRPC_ENDPOINT")


def _host(url):
    if not url:
        return None
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def startup_settings(environ):
    """The fields of the ``startup`` event, from an environment mapping."""
    plugins = (environ.get("CKAN__PLUGINS") or "").split()
    otel_enabled = (environ.get("OTEL_SDK_DISABLED") or "").lower() != "true" and any(
        environ.get(name) for name in OTEL_ENDPOINTS
    )
    settings = {
        "plugins": len(plugins),
        "profiles": environ.get("GDI_METADATA_PROFILES") or None,
        "ip_mode": client_ip_mode(environ),
        "trusted_proxies": trusted_proxy_count(environ),
        "otel": otel_enabled,
        "otel_service": environ.get("OTEL_SERVICE_NAME") or "catalog-ckan",
        "skip_paths": len(skip_paths(environ)),
        "site_host": _host(environ.get("CKAN_SITE_URL")),
        "db_host": _host(environ.get("CKAN_SQLALCHEMY_URL")),
        "solr_host": _host(environ.get("CKAN_SOLR_URL")),
        "redis_host": environ.get("CKAN__HARVEST__MQ__HOSTNAME") or None,
    }
    return {key: value for key, value in settings.items() if value is not None}
