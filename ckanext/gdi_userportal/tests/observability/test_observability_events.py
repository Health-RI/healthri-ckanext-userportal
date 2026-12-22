# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The JSON event log and the event helper: one JSON line per event, redacted and bounded. Host tests."""

import io
import json
import logging

import pytest

from ckanext.gdi_userportal.observability import events
from ckanext.gdi_userportal.observability.events import MAX_VALUE_LENGTH, clean_value, log_event
from ckanext.gdi_userportal.observability.harvest_counts import summarise_counts
from ckanext.gdi_userportal.observability.logformat import EVENT_LOGGER, JSON_HANDLER_MARKER, configure_json_logger

CANARY = "Canary-Pass-7f3a"


@pytest.fixture
def stream(monkeypatch):
    """The event logger writes to a buffer of this test."""
    buffer = io.StringIO()
    logger = logging.getLogger(EVENT_LOGGER)
    for handler in list(logger.handlers):
        if getattr(handler, JSON_HANDLER_MARKER, False):
            logger.removeHandler(handler)
    configure_json_logger(EVENT_LOGGER, stream=buffer)
    yield buffer
    for handler in list(logger.handlers):
        if getattr(handler, JSON_HANDLER_MARKER, False):
            logger.removeHandler(handler)


def _lines(buffer):
    return [json.loads(line) for line in buffer.getvalue().splitlines() if line.strip()]


def test_event_is_one_json_line_with_its_fields(stream):
    log_event("harvest.job.finish", source_id="s1", added=3, errored=0, status="Finished")
    (line,) = _lines(stream)
    assert line["event"] == "harvest.job.finish"
    assert line["level"] == "INFO"
    assert "logger" not in line and "message" not in line  # the event name is the line
    assert line["added"] == 3 and line["errored"] == 0
    assert line["timestamp"].endswith("Z")


def test_credentials_in_fields_never_reach_the_line(stream):
    log_event("db.upgrade", plugin="ckan", url="postgresql://ckan:%s@db/ckan" % CANARY, note="password=%s" % CANARY)
    assert CANARY not in stream.getvalue()
    assert "postgresql://***:***@db/ckan" in stream.getvalue()


def test_long_values_are_cut(stream):
    log_event("solr_schema.summary", detail="x" * (MAX_VALUE_LENGTH + 100))
    (line,) = _lines(stream)
    assert len(line["detail"]) <= MAX_VALUE_LENGTH + len(events.TRUNCATED_SUFFIX)
    assert line["detail"].endswith(events.TRUNCATED_SUFFIX)


def test_numbers_booleans_and_none_are_kept():
    assert clean_value(4) == 4
    assert clean_value(True) is True
    assert clean_value(None) is None
    assert clean_value(2.5) == 2.5


def test_objects_are_logged_as_redacted_strings(stream):
    class Thing:
        def __str__(self):
            return "conn postgresql://u:%s@h/db" % CANARY

    log_event("search_index.rebuild.start", target=Thing())
    assert CANARY not in stream.getvalue()


def test_log_event_never_raises(stream):
    class Broken:
        def __str__(self):
            raise RuntimeError("no string")

    log_event("harvest.job.start", value=Broken())  # must not raise


def test_summarise_counts_maps_report_status():
    rows = [("added", 2), ("updated", 1), ("errored", 3), ("not modified", 5), ("deleted", None), (None, 4)]
    assert summarise_counts(rows) == {
        "added": 2,
        "updated": 1,
        "deleted": 0,
        "errored": 3,
        "not_modified": 5,
    }


def test_summarise_counts_of_an_empty_job_is_all_zero():
    assert set(summarise_counts([]).values()) == {0}


def test_error_text_is_typed_redacted_and_capped():
    from ckanext.gdi_userportal.observability.events import error_text

    text = error_text(RuntimeError("could not connect to postgresql://u:%s@db/x" % CANARY))
    assert text.startswith("RuntimeError: ")
    assert CANARY not in text and "postgresql://***:***@db/x" in text
    assert len(error_text(ValueError("x" * 1000))) <= 200 + len(events.TRUNCATED_SUFFIX)


def test_job_status_rule():
    from ckanext.gdi_userportal.observability.harvest_counts import job_status

    assert job_status({"gather_errors": 0, "errored": 4}) == "ok"  # object errors are counted, not a failed job
    assert job_status({"gather_errors": 1, "errored": 0}) == "failed"
    assert job_status({"gather_errors": 0}, aborted=True) == "aborted"
    assert job_status({}) == "ok"


def test_application_line_is_short_and_capped():
    from ckanext.gdi_userportal.observability.logformat import JsonFormatter

    try:
        raise ValueError("x" * 5000)
    except ValueError:
        import sys

        exc_info = sys.exc_info()
    record = logging.LogRecord("ckan.lib.search", logging.ERROR, __file__, 1, "search failed", (), exc_info)
    line = JsonFormatter().format(record)
    data = json.loads(line)
    assert set(data) == {"timestamp", "level", "logger", "msg", "exc"}
    assert len(data["exc"]) <= 1520
    assert "\n" not in line  # one line


def test_an_error_sample_is_a_short_list_of_capped_messages(stream):
    from ckanext.gdi_userportal.observability.harvest_counts import error_sample

    messages = ["Import stage failed: %s" % ("x" * 400)] + ["dataset | property p | reason password=%s" % CANARY] * 7
    sample = error_sample(messages)
    assert len(sample) == 5
    assert all(len(item) <= 200 for item in sample)
    assert CANARY not in " ".join(sample)

    log_event("harvest.job.finish", status="ok", error_sample=sample)
    (line,) = _lines(stream)
    assert isinstance(line["error_sample"], list) and len(line["error_sample"]) == 5
    assert CANARY not in stream.getvalue()
