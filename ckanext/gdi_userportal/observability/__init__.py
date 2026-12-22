# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Structured logs and telemetry of the catalogue: the request log, the redaction of credentials, the client address
(truncated before it reaches any log line or span), and the events of the harvester, the search index, the Solr
schema sync, the database upgrade and API token writes.

Every module here imports only the standard library at import time, so the tests run on the host without CKAN.
The settings are read from the environment when they are used, not when the module is imported.
"""
