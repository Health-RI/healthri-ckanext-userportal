# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""Redaction of credentials in log text. Host tests: no CKAN, no database."""

import logging
import sys

from ckanext.gdi_userportal.observability.redaction import RedactingFilter, redact_text, redact_value

CANARY = "Canary-Pass-7f3a"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJqdGkiOiJ0b2stMSJ9.c2lnbmF0dXJlLWNhbmFyeQ"


def test_url_password_is_replaced_and_host_kept():
    text = "sqlalchemy.url = postgresql://ckan_default:%s@db:5432/ckan" % CANARY
    redacted = redact_text(text)
    assert CANARY not in redacted
    assert "postgresql://***:***@db:5432/ckan" in redacted


def test_url_without_password_is_unchanged():
    text = "connecting to postgresql://ckan_default@db:5432/ckan"
    assert redact_text(text) == text


def test_key_value_forms_are_redacted():
    cases = [
        "password=%s" % CANARY,
        "ckan user add admin password=%s email=a@b.nl" % CANARY,
        "api_token: %s" % CANARY,
        "CKAN_SECRET_KEY=%s" % CANARY,
        '{"token": "%s"}' % CANARY,
    ]
    for text in cases:
        redacted = redact_text(text)
        assert CANARY not in redacted, text


def test_authorization_header_values_are_redacted():
    for text in (
        "Authorization: Bearer %s" % CANARY,
        "Authorization: Basic %s" % CANARY,
        "Authorization: %s" % CANARY,
    ):
        assert CANARY not in redact_text(text), text


def test_bare_jwt_is_redacted():
    text = "token was %s and more" % JWT
    redacted = redact_text(text)
    assert JWT not in redacted
    assert "signature" not in redacted


def test_ordinary_text_is_unchanged():
    text = "harvest source 'Cohort X' finished: added=3 updated=1 errored=0 at http://example.org/catalogue"
    assert redact_text(text) == text


def test_non_strings_pass_through():
    assert redact_text(None) is None
    assert redact_text(3) == 3
    assert redact_value({"n": 1, "u": "postgresql://a:%s@h/db" % CANARY})["n"] == 1


def _record(msg, args=(), exc=None, fields=None):
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, args, exc)
    if fields is not None:
        record.fields = fields
    return record


def test_filter_redacts_formatted_arguments():
    record = _record("connecting to %s", ("postgresql://u:%s@h/db" % CANARY,))
    RedactingFilter().filter(record)
    assert CANARY not in record.getMessage()


def test_filter_redacts_the_traceback():
    try:
        raise RuntimeError("failed for postgresql://u:%s@h/db" % CANARY)
    except RuntimeError:
        exc_info = sys.exc_info()
    record = _record("boom", exc=exc_info)
    RedactingFilter().filter(record)
    assert CANARY not in record.exc_text
    assert "postgresql://***:***@h/db" in record.exc_text


def test_filter_redacts_structured_fields_and_never_drops():
    record = _record("event", fields={"event": "x", "url": "postgresql://u:%s@h/db" % CANARY, "n": 2})
    assert RedactingFilter().filter(record) is True
    assert CANARY not in repr(record.fields)
    assert record.fields["n"] == 2
