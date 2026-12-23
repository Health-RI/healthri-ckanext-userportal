# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The CSRF origin check behind a gateway that does not pass the Host header on. Host tests with a plain Flask app and the
stock Flask-WTF CSRFProtect (no CKAN): the app is called as the gateway does, with the internal name as Host and the
public name in the Referer.
"""

import pytest
from flask import Flask
from flask_wtf.csrf import CSRFProtect, generate_csrf

from ckanext.gdi_userportal.csrf_origin import install_csrf_origin_check, public_origin

PUBLIC = "https://catalogue.example"
INTERNAL = "https://internal.example"


def _app(site_url=PUBLIC, strict=True):
    app = Flask(__name__)
    app.config.update(SECRET_KEY="test", WTF_CSRF_SSL_STRICT=strict)
    csrf = CSRFProtect(app)

    @app.get("/form")
    def form():
        return generate_csrf()

    @app.post("/save")
    def save():
        return "saved"

    @app.post("/api")
    @csrf.exempt
    def api():
        return "api"

    app.installed = install_csrf_origin_check(app, site_url)
    return app


def _function_names(app):
    return [function.__name__ for function in app.before_request_funcs[None]]


def _post(app, path="/save", referer=None, token=True, base=INTERNAL):
    client = app.test_client()
    csrf_token = client.get("/form", base_url=base).get_data(as_text=True)
    headers = {"Referer": referer} if referer else {}
    data = {"csrf_token": csrf_token} if token else {}
    return client.post(path, data=data, headers=headers, base_url=base)


def test_the_public_referer_is_accepted_when_the_host_is_the_internal_name():
    response = _post(_app(), referer=f"{PUBLIC}/harvest/new")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "saved"


def test_the_referer_of_the_request_host_is_still_accepted():
    assert _post(_app(), referer=f"{INTERNAL}/harvest/new").status_code == 200


def test_the_stock_check_alone_refuses_the_same_request():
    """Without the replacement the same request is refused: this is the failure behind the gateway."""
    app = _app(site_url="")
    assert app.installed is False
    assert _post(app, referer=f"{PUBLIC}/harvest/new").status_code == 400


def test_a_referer_from_another_site_is_refused():
    assert _post(_app(), referer="https://evil.example/page").status_code == 400


def test_a_host_that_only_starts_like_the_public_one_is_refused():
    assert _post(_app(), referer="https://catalogue.example.evil.example/").status_code == 400


def test_a_plain_http_referer_of_the_public_host_is_refused():
    assert _post(_app(), referer="http://catalogue.example/harvest/new").status_code == 400


def test_a_missing_referer_is_refused():
    assert _post(_app(), referer=None).status_code == 400


def test_a_missing_token_is_refused_whatever_the_referer():
    assert _post(_app(), referer=f"{PUBLIC}/harvest/new", token=False).status_code == 400


def test_a_request_that_csrf_protection_exempts_needs_no_referer():
    assert _post(_app(), path="/api", referer=None, token=False).status_code == 200


def test_a_plain_http_request_is_not_checked_for_a_referer():
    assert _post(_app(), referer=None, base="http://internal.example").status_code == 200


def test_the_check_runs_after_the_csrf_protection():
    """It only looks at requests the token check has passed, so it has to come after that function."""
    names = _function_names(_app())
    assert names.index("csrf_protect") < names.index("check_origin")


@pytest.mark.parametrize("site_url", ["", None, "http://catalogue.example", "catalogue.example", "https://"])
def test_nothing_is_changed_without_an_https_site_url(site_url):
    app = _app(site_url=site_url)
    assert app.installed is False
    assert app.config["WTF_CSRF_SSL_STRICT"] is True
    assert "check_origin" not in _function_names(app)


def test_nothing_is_added_when_the_strict_check_is_switched_off_on_purpose():
    app = _app(strict=False)
    assert app.installed is False
    assert "check_origin" not in _function_names(app)


@pytest.mark.parametrize(
    ("site_url", "expected"),
    [
        ("https://catalogue.example", "https://catalogue.example/"),
        ("https://catalogue.example/", "https://catalogue.example/"),
        ("https://catalogue.example:8443/ckan", "https://catalogue.example:8443/"),
        ("http://catalogue.example", None),
        ("", None),
    ],
)
def test_the_public_origin(site_url, expected):
    assert public_origin(site_url) == expected
