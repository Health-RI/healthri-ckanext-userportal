# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The harvest job events, from chained actions of ckanext-harvest (upstream, not changed here):

* ``harvest.job.start`` when a job is sent to the gather queue (``harvest_send_job_to_gather_queue``). Every start goes
  through that action, from the cron run and from a manual job.
* ``harvest.job.finish`` for each job that ``harvest_jobs_run`` marks as finished (the cron run does it every interval).
  The counts come from the objects of the job: added, updated, deleted, errored and not modified, from the
  ``report_status`` that the harvester sets on each object. A job that ``harvest_job_abort`` finishes is not in the
  running list of the cron run, so it is not reported.
"""

import logging

from ckan.plugins import toolkit

from ckanext.gdi_userportal.observability.events import log_event
from ckanext.gdi_userportal.observability.harvest_counts import summarise_counts

log = logging.getLogger(__name__)


def _source_fields(source):
    if source is None:
        return {}
    return {"source_id": source.id, "source_title": source.title, "source_type": source.type}


def _job_start_fields(job):
    return dict(_source_fields(job.source), job_id=job.id)


def _job_counts(job_id):
    from ckan import model
    from ckanext.harvest.model import HarvestGatherError, HarvestObject

    rows = (
        model.Session.query(HarvestObject.report_status, model.func.count(HarvestObject.id))
        .filter(HarvestObject.harvest_job_id == job_id)
        .group_by(HarvestObject.report_status)
        .all()
    )
    counts = summarise_counts(rows)
    gather_errors = (
        model.Session.query(model.func.count(HarvestGatherError.id))
        .filter(HarvestGatherError.harvest_job_id == job_id)
        .scalar()
    ) or 0
    counts["gather_errors"] = int(gather_errors)
    counts["errors"] = counts["errored"] + counts["gather_errors"]
    return counts


def _seconds_between(start, end):
    if start is None or end is None:
        return None
    return round((end - start).total_seconds(), 3)


@toolkit.chained_action
def harvest_send_job_to_gather_queue(next_action, context, data_dict):
    result = next_action(context, data_dict)
    try:
        from ckanext.harvest.model import HarvestJob

        job = HarvestJob.get(data_dict.get("id"))
        if job is not None:
            log_event("harvest.job.start", **_job_start_fields(job), status=job.status)
    except Exception:
        log.warning("could not write harvest.job.start", exc_info=True)
    return result


@toolkit.chained_action
def harvest_jobs_run(next_action, context, data_dict):
    try:
        from ckan import model
        from ckanext.harvest.model import HarvestJob

        running = [
            row[0]
            for row in model.Session.query(HarvestJob.id).filter(HarvestJob.status == "Running").all()
        ]
    except Exception:
        log.warning("could not list the running harvest jobs", exc_info=True)
        running = []

    result = next_action(context, data_dict)

    try:
        from ckanext.harvest.model import HarvestJob

        for job_id in running:
            job = HarvestJob.get(job_id)
            if job is None or job.status != "Finished":
                continue
            counts = _job_counts(job_id)
            log_event(
                "harvest.job.finish",
                **_job_start_fields(job),
                status=job.status,
                created=job.created.isoformat() if job.created else None,
                finished=job.finished.isoformat() if job.finished else None,
                duration_s=_seconds_between(job.created, job.finished),
                **counts,
            )
    except Exception:
        log.warning("could not write harvest.job.finish", exc_info=True)
    return result
