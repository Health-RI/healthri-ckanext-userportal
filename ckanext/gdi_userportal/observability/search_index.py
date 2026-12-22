# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Search index clear and rebuild with events.

The core command ``ckan search-index rebuild|clear`` cannot report its counts, and nothing in CKAN calls a hook around
it. So this module is what the catalogue runs instead: ``ckan gdi-userportal search-index rebuild|clear`` (see cli.py),
which does the same work through the same core functions and writes ``search_index.*`` events. The core command still
works, but it writes no events.
"""

import logging
import time

from ckanext.gdi_userportal.observability.events import error_text, log_event

log = logging.getLogger(__name__)

REBUILD_CONTEXT = {"ignore_auth": True, "validate": False, "use_cache": False}


def _elapsed_ms(started):
    return round((time.monotonic() - started) * 1000, 3)


def _package_ids(only_missing):
    from ckan import model
    from ckan.common import config
    from ckan.lib.search import query_for

    query = model.Session.query(model.Package.id)
    if config.get("ckan.search.remove_deleted_packages"):
        query = query.filter(model.Package.state != "deleted")
    package_ids = [row[0] for row in query.all()]
    if only_missing:
        indexed = set(query_for(model.Package).get_all_entity_ids(max_results=len(package_ids)))
        package_ids = [package_id for package_id in package_ids if package_id not in indexed]
    return package_ids


def _is_indexed(package_id):
    from ckan import model
    from ckan.lib.search import query_for

    return query_for(model.Package).run({"q": 'id:"%s"' % package_id, "rows": 0})["count"] > 0


def rebuild(package_id=None, only_missing=False, clear=False):
    """
    Rebuild the index of one dataset (``package_id``) or of all datasets. Returns the counts that the
    ``search_index.rebuild.finish`` event carries. A dataset that fails is counted and the rebuild goes on.
    """
    from ckan import logic, model
    from ckan.lib.search import commit, index_for

    scope = package_id or "all"
    log_event("search_index.rebuild.start", scope=scope, only_missing=only_missing, clear=clear)
    started = time.monotonic()
    indexed = failed = 0
    try:
        index = index_for(model.Package)
        if package_id:
            if only_missing and _is_indexed(package_id):
                pass  # the dataset is in the index already: nothing to rebuild
            else:
                package_dict = logic.get_action("package_show")(dict(REBUILD_CONTEXT), {"id": package_id})
                index.remove_dict(package_dict)
                index.insert_dict(package_dict)
                indexed = 1
        else:
            if clear and not only_missing:
                index.clear()
            for current_id in _package_ids(only_missing):
                try:
                    package_dict = logic.get_action("package_show")(dict(REBUILD_CONTEXT), {"id": current_id})
                    index.update_dict(package_dict, True)
                    indexed += 1
                except Exception as error:
                    failed += 1
                    log.warning("could not index the dataset %s: %s", current_id, error_text(error))
        commit()
    except Exception as error:
        log_event("search_index.rebuild.finish", level=logging.ERROR, scope=scope, status="error",
                  indexed=indexed, failed=failed + (1 if package_id else 0), duration_ms=_elapsed_ms(started),
                  error=error_text(error))
        raise
    log_event("search_index.rebuild.finish", scope=scope, status="ok", indexed=indexed, failed=failed,
              duration_ms=_elapsed_ms(started))
    return {"indexed": indexed, "failed": failed}


def clear(package_id=None):
    """Clear the index of one dataset, or of all of them, with ``search_index.clear.start`` and ``.finish`` events."""
    from ckan.lib.search import clear as clear_one, clear_all

    scope = package_id or "all"
    log_event("search_index.clear.start", scope=scope)
    started = time.monotonic()
    try:
        if package_id:
            clear_one(package_id)
        else:
            clear_all()
    except Exception:
        log_event("search_index.clear.finish", level=logging.ERROR, scope=scope, status="error",
                  duration_ms=_elapsed_ms(started))
        raise
    log_event("search_index.clear.finish", scope=scope, status="ok", duration_ms=_elapsed_ms(started))
