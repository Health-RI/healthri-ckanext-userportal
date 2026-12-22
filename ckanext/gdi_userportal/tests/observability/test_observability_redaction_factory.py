# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""Redaction holds after a later logging.config call replaced the handlers (the harvest migrations do that). Host tests."""

import io
import logging
import logging.config

from ckanext.gdi_userportal.observability.redaction import install_redaction

CANARY = "Canary-Factory-3c9b"
URL = "postgresql://ckan:%s@db/ckan" % CANARY


def test_a_new_handler_after_dictconfig_still_gets_redacted_text():
    install_redaction()
    logging.config.dictConfig({"version": 1, "disable_existing_loggers": True})  # replaces the handlers
    buffer = io.StringIO()
    handler = logging.StreamHandler(buffer)  # no RedactingFilter on this one
    logger = logging.getLogger("tests.factory.after_dictconfig")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        logger.info("connecting to %s", URL)
        logger.error("failed", exc_info=_exc_with(URL))
    finally:
        logger.removeHandler(handler)
    output = buffer.getvalue()
    assert CANARY not in output
    assert "postgresql://***:***@db/ckan" in output


def test_a_record_created_directly_is_redacted_too():
    install_redaction()
    record = logging.getLogRecordFactory()("n", logging.INFO, __file__, 1, "x %s", (URL,), None)
    assert CANARY not in record.getMessage()


def test_installing_twice_wraps_once():
    install_redaction()
    first = logging.getLogRecordFactory()
    install_redaction()
    assert logging.getLogRecordFactory() is first


def _exc_with(text):
    try:
        raise RuntimeError("bad %s" % text)
    except RuntimeError:
        import sys

        return sys.exc_info()
