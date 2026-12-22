# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The startup event: the observability settings, host names only, no credential. Host tests."""

from ckanext.gdi_userportal.observability.startup import startup_settings

CANARY = "Canary-Startup-44a0"


def test_startup_settings_hold_no_credential_and_only_hosts():
    env = {
        "CKAN__PLUGINS": "envvars scheming_datasets gdi_userportal harvest",
        "GDI_METADATA_PROFILES": "gdi_current,healthdcat_r8",
        "CKAN_SITE_URL": "https://catalogue.example/path?x=1",
        "CKAN_SQLALCHEMY_URL": "postgresql://ckan:%s@db.internal:5432/ckan" % CANARY,
        "CKAN_SOLR_URL": "http://solr.internal:8983/solr/ckan",
        "CKAN__HARVEST__MQ__HOSTNAME": "redis.internal",
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector.internal:4318",
        "OTEL_SERVICE_NAME": "catalog-ckan",
        "TRUSTED_PROXY_COUNT": "2",
    }
    settings = startup_settings(env)
    text = repr(settings)
    assert CANARY not in text and "postgresql" not in text and "/path" not in text
    assert settings["plugins"] == 4
    assert settings["profiles"] == "gdi_current,healthdcat_r8"
    assert settings["ip_mode"] == "truncate"
    assert settings["trusted_proxies"] == 2
    assert settings["otel"] is True
    assert settings["site_host"] == "catalogue.example"
    assert settings["db_host"] == "db.internal"
    assert settings["solr_host"] == "solr.internal"


def test_otel_is_off_when_disabled_or_without_endpoint():
    assert startup_settings({"OTEL_SDK_DISABLED": "true", "OTEL_EXPORTER_OTLP_ENDPOINT": "x"})["otel"] is False
    assert startup_settings({})["otel"] is False


def test_missing_values_are_left_out():
    settings = startup_settings({})
    assert "site_host" not in settings and "profiles" not in settings
    assert settings["plugins"] == 0 and settings["ip_mode"] == "truncate"
