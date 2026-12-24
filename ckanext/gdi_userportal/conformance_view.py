# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The Conformance page, for sysadmins: how many datasets of each organization conform to the metadata model, and what
the others lack. Computed when the button is pressed and stored nowhere.
"""

import ckan.plugins.toolkit as toolkit
from flask import Blueprint

from ckanext.gdi_userportal.logic.action.get import conformance_overview_for


def index():
    context = {"user": toolkit.current_user.name}
    try:
        # the same people as the report action
        toolkit.check_access("gdi_metadata_profile_conformance_report", context, {})
    except toolkit.NotAuthorized:
        return toolkit.abort(403, toolkit._("Only sysadmins can see the conformance overview."))
    # reading only, so the button is a plain GET
    overview = conformance_overview_for(context) if toolkit.request.args.get("run") else None
    return toolkit.render("conformance/index.html", {"overview": overview})


def blueprint():
    bp = Blueprint("gdi_conformance", __name__)
    bp.add_url_rule("/conformance", view_func=index, endpoint="index")
    return bp
