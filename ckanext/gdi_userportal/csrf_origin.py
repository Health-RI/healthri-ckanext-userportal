# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
CSRF origin check that works behind a gateway that does not pass the ``Host`` header on.

Flask-WTF (with ``WTF_CSRF_SSL_STRICT``, on by default) rejects a POST over https whose ``Referer`` is not
``https://<request.host>/``. Behind an authenticating gateway (oauth2-proxy) that sets the upstream ``Host`` to the
internal name, CKAN sees that internal name as ``request.host``, while the browser's ``Referer`` holds the public
name. Every form POST then fails with "The referrer does not match the host", whoever is logged in.

This module turns the strict check of Flask-WTF off and does the same check itself, with one more accepted origin:
the public one, from ``ckan.site_url``. The token check of Flask-WTF is untouched, and a request from any other site
is still refused (400, as before). Nothing here changes a request that CKAN exempts from CSRF protection (API calls
with a token, exempt blueprints): the check only runs for a request that Flask-WTF has validated (``g.csrf_valid``).

Not installed when ``ckan.site_url`` is not an https URL or when ``WTF_CSRF_SSL_STRICT`` is already switched off.
"""

import logging
from urllib.parse import urlsplit

from flask import g, request
from flask_wtf.csrf import CSRFError, same_origin

log = logging.getLogger(__name__)


def public_origin(site_url):
    """``https://host[:port]/`` of the site URL, or None when it is not an https URL."""
    parts = urlsplit((site_url or "").strip())
    if parts.scheme != "https" or not parts.netloc:
        return None
    return f"https://{parts.netloc}/"


def install_csrf_origin_check(app, site_url):
    """Replace the strict referrer check of Flask-WTF by one that also accepts the origin of ``site_url``.

    Call after CKAN has registered its ``csrf_protect`` function: the check is appended to the before-request
    functions and relies on running after it. Returns whether the check was installed.
    """
    allowed_public = public_origin(site_url)
    if allowed_public is None or not app.config.get("WTF_CSRF_SSL_STRICT", True):
        return False

    app.config["WTF_CSRF_SSL_STRICT"] = False

    def check_origin():
        if not getattr(g, "csrf_valid", False) or not request.is_secure:
            return None
        if not request.referrer:
            raise CSRFError("The referrer header is missing.")
        for good in (f"https://{request.host}/", allowed_public):
            if same_origin(request.referrer, good):
                return None
        raise CSRFError("The referrer does not match the host.")

    app.before_request_funcs.setdefault(None, []).append(check_origin)
    return True
