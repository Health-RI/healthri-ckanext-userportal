# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The harvest job events, from chained actions of ckanext-harvest (upstream, not changed here):

* ``harvest.job.start``: a job is sent to the gather queue (``harvest_send_job_to_gather_queue``).
* ``harvest.job.finish``, status ``ok`` | ``failed`` | ``aborted``:
  - ``harvest_jobs_run`` (the cron run) finishes the jobs it finds complete, timed out or without objects. A job with a
    gather error is ``failed`` (ERROR); one with only errored objects is ``ok`` with the count (WARNING).
  - ``harvest_job_abort`` finishes a job the operator aborted: ``aborted`` (WARNING). The abort is also recorded as a
    gather error on the job, so the harvest source page shows it.

The counts come from the objects of the job: added, updated, deleted, errored and not modified (the ``report_status``
the harvester sets on each object), gather_errors and errors (errored objects + gather errors).

A failure of the harvester itself is recorded by the harvester (see harvesters/s3_rdf_harvester.py) as a gather or object
error, so it reaches the job as ``failed`` here instead of leaving it finished with no error.
"""

import logging

from ckan.plugins import toolkit

from ckanext.gdi_userportal.observability.events import error_text, log_event
from ckanext.gdi_userportal.observability.harvest_counts import error_sample, job_status, summarise_counts

log = logging.getLogger(__name__)
ABORT_MESSAGE = "Aborted by an operator"


def _source_fields(source):
    if source is None:
        return {}
    return {"source_id": source.id, "source_title": source.title, "source_type": source.type}


def _job_errors(job_id):
    """(objects with an error, the error messages: gather errors first, then object errors)."""
    from ckan import model
    from ckanext.harvest.model import HarvestGatherError, HarvestObject, HarvestObjectError

    gather = [
        row[0]
        for row in model.Session.query(HarvestGatherError.message)
        .filter(HarvestGatherError.harvest_job_id == job_id)
        .all()
    ]
    rows = (
        model.Session.query(HarvestObjectError.harvest_object_id, HarvestObjectError.message)
        .join(HarvestObject, HarvestObjectError.harvest_object_id == HarvestObject.id)
        .filter(HarvestObject.harvest_job_id == job_id)
        .all()
    )
    objects = {row[0] for row in rows}
    return len(objects), gather, [row[1] for row in rows]


def _job_counts(job_id):
    from ckan import model
    from ckanext.harvest.model import HarvestGatherError, HarvestObject
    from sqlalchemy import func

    rows = (
        model.Session.query(HarvestObject.report_status, func.count(HarvestObject.id))
        .filter(HarvestObject.harvest_job_id == job_id)
        .group_by(HarvestObject.report_status)
        .all()
    )
    counts = summarise_counts(rows)
    gather_errors = (
        model.Session.query(func.count(HarvestGatherError.id))
        .filter(HarvestGatherError.harvest_job_id == job_id)
        .scalar()
    ) or 0
    counts["gather_errors"] = int(gather_errors)
    objects_with_errors, gather_messages, object_messages = _job_errors(job_id)
    # errors: the objects that were imported without a value or not at all (their messages are in error_sample)
    counts["errors"] = objects_with_errors
    counts["error_sample"] = error_sample(gather_messages + object_messages)
    return counts


def _seconds_between(start, end):
    if start is None or end is None:
        return None
    return round((end - start).total_seconds(), 3)


def _finish_fields(job, counts, status):
    return dict(
        _source_fields(job.source),
        job_id=job.id,
        status=status,
        created=job.created.isoformat() if job.created else None,
        finished=job.finished.isoformat() if job.finished else None,
        duration_s=_seconds_between(job.created, job.finished),
        **counts,
    )


def _finish_level(status, counts):
    if status == "failed":
        return logging.ERROR
    if status == "aborted" or counts.get("errors"):
        return logging.WARNING
    return logging.INFO


@toolkit.chained_action
def harvest_send_job_to_gather_queue(next_action, context, data_dict):
    result = next_action(context, data_dict)
    try:
        from ckanext.harvest.model import HarvestJob

        job = HarvestJob.get(data_dict.get("id"))
        if job is not None:
            log_event("harvest.job.start", **_source_fields(job.source), job_id=job.id, status=job.status)
    except Exception as error:
        log.warning("could not write harvest.job.start: %s", error_text(error))
    return result


@toolkit.chained_action
def harvest_jobs_run(next_action, context, data_dict):
    try:
        from ckan import model
        from ckanext.harvest.model import HarvestJob

        running = [row[0] for row in model.Session.query(HarvestJob.id).filter(HarvestJob.status == "Running").all()]
    except Exception as error:
        log.warning("could not list the running harvest jobs: %s", error_text(error))
        running = []

    result = next_action(context, data_dict)

    try:
        from ckanext.harvest.model import HarvestJob

        for job_id in running:
            job = HarvestJob.get(job_id)
            if job is None or job.status != "Finished":
                continue
            counts = _job_counts(job_id)
            status = job_status(counts)
            log_event("harvest.job.finish", level=_finish_level(status, counts), **_finish_fields(job, counts, status))
    except Exception as error:
        log.warning("could not write harvest.job.finish: %s", error_text(error))
    return result


@toolkit.chained_action
def harvest_job_abort(next_action, context, data_dict):
    from ckan import model
    from ckanext.harvest.model import HarvestJob

    open_before = [
        row[0] for row in model.Session.query(HarvestJob.id).filter(HarvestJob.status != "Finished").all()
    ]
    result = next_action(context, data_dict)

    try:
        from ckanext.harvest.model import HarvestGatherError

        # A column query, not HarvestJob.get: the job object of this session can still say Running after the action
        # has committed the change, and the abort would then be logged nowhere.
        statuses = dict(
            model.Session.query(HarvestJob.id, HarvestJob.status).filter(HarvestJob.id.in_(open_before)).all()
        )
        for job_id in open_before:
            if statuses.get(job_id) != "Finished":
                continue  # not the job that was aborted
            job = HarvestJob.get(job_id)
            if job is None:
                continue
            HarvestGatherError(message=ABORT_MESSAGE, job=job).save()
            counts = _job_counts(job_id)
            status = job_status(counts, aborted=True)
            log_event("harvest.job.finish", level=_finish_level(status, counts), **_finish_fields(job, counts, status))
    except Exception as error:
        log.warning("could not write harvest.job.finish for an abort: %s", error_text(error))
    return result
