# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The counts of a harvest job, from the ``report_status`` of its objects (no CKAN import: testable on the host)."""

COUNT_KEYS = {
    "added": "added",
    "updated": "updated",
    "deleted": "deleted",
    "errored": "errored",
    "not modified": "not_modified",
}


def summarise_counts(rows):
    """``rows`` are (report_status, count) pairs. Returns every count key, zero when a status has no object."""
    counts = {key: 0 for key in COUNT_KEYS.values()}
    for status, count in rows:
        key = COUNT_KEYS.get(status)
        if key:
            counts[key] += int(count or 0)
    return counts


def job_status(counts, aborted=False):
    """
    The status a finished job reports: ``aborted`` when an operator aborted it, ``failed`` when harvest recorded a
    gather error for it (a timeout, a source that could not be read, a crash the harvester caught), otherwise ``ok``.
    Objects that errored do not make a job failed: they are counted in ``errors`` (the source status shows them).
    """
    if aborted:
        return "aborted"
    if counts.get("gather_errors", 0) > 0:
        return "failed"
    return "ok"
