# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Logging set-up at plugin load: the request and event loggers write JSON to stdout, and every handler of the root
logger and of the other loggers redacts credentials. Called from the plugin's ``configure`` and from the CLI and the
start scripts that log events.
"""

from ckanext.gdi_userportal.observability.logformat import EVENT_LOGGER, REQUEST_LOGGER, configure_json_logger
from ckanext.gdi_userportal.observability.redaction import install_redaction


def configure_logging():
    configure_json_logger(REQUEST_LOGGER)
    configure_json_logger(EVENT_LOGGER)
    install_redaction()
