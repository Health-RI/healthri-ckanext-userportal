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
