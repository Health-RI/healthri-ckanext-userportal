# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The places where the profile packs meet CKAN, checked against the real CKAN code:

- the indexing of agents, the contact point and the repeated subfields (``plugin.before_dataset_index``)
  fills exactly the Solr fields that ``schema_fields.flattened_solr_fields`` lists for the dataset schema;
- the empty value of a series field stops its validator chain (``ignore_empty``), so nothing is stored;
- the harvest source lookup of a page is asked once per source for each request, the answers kept.

They need CKAN and the extension's requirements, so they are skipped without them. In a CKAN 2.11 environment:

    python -I -m pytest -p no:ckan ckanext/gdi_userportal/tests/profile_packs/test_ckan_glue.py
"""

import json

import pytest

pytest.importorskip("ckan")

from flask import Flask  # noqa: E402
from ckan.lib.navl.dictization_functions import missing, validate  # noqa: E402
from ckan.lib.navl.validators import ignore_empty  # noqa: E402

from ckanext.gdi_userportal import helpers, profile_visibility  # noqa: E402
from ckanext.gdi_userportal.plugin import GdiUserPortalPlugin  # noqa: E402
from ckanext.gdi_userportal.profile_packs import generator  # noqa: E402
from ckanext.gdi_userportal.profile_packs.schema_fields import flattened_solr_fields  # noqa: E402

INDEXED_PREFIXES = (
    "publisher_",
    "creator_",
    "contact_point_",
    "qualified_relation_",
    "quality_annotation_",
    "retention_period_",
)


@pytest.fixture
def generated_schema():
    """The dataset schema scheming would hold, as the generator makes it, for the indexing of the plugin."""
    from unittest.mock import patch

    schema = generator.build_schema(["gdi_current", "healthdcat_r8"]).schema
    with patch("ckanext.gdi_userportal.schema_access.dataset_schema", side_effect=lambda t=None: schema):
        yield schema


def test_the_plugin_fills_exactly_the_flattened_fields_that_schema_xml_is_checked_against(generated_schema):
    agent = {
        "name": "Ann",
        "uri": "http://a",
        "email": "a@example.org",
        "url": "http://a.example.org",
        "type": "organisation",
        "identifier": "id-1",
        "country": "NL",
    }
    record = {
        "name": "x",
        "publisher": json.dumps([agent]),
        "creator": json.dumps([agent]),
        "contact": json.dumps([{"name": "Bob", "uri": "http://c", "email": "b@example.org", "identifier": "j", "url": "http://cu"}]),
        "qualified_relation": json.dumps([{"uri": "http://q", "relation": "http://r", "role": "x"}]),
        "quality_annotation": json.dumps([{"body": "b", "target": "t", "motivated_by": "m"}]),
        "retention_period": json.dumps([{"start": "2020", "end": "2030"}]),
    }

    indexed = GdiUserPortalPlugin().before_dataset_index(dict(record))

    filled = {key for key in indexed if key not in record and key.startswith(INDEXED_PREFIXES)}
    expected = {name for name in flattened_solr_fields(generated_schema["dataset_fields"]) if name.startswith(INDEXED_PREFIXES)}
    assert filled == expected


@pytest.mark.parametrize("value", ["", []])
def test_an_empty_series_value_stops_the_chain_before_the_validators_that_would_store_it(value):
    fields = generator.build_schema(["healthdcat_r8"]).schema["dataset_fields"]
    (in_series,) = [f for f in fields if f["field_name"] == "in_series"]
    assert in_series["validators"].split()[0] == "ignore_empty"

    reached = []

    def stored(key, data, errors, context):
        reached.append(data.get(key))

    validate({"in_series": value}, {"in_series": [ignore_empty, stored]})

    # What ignore_empty guarantees: the validators after it do not run. An empty list stays in the validated
    # data as [] (not checked here: whether that is written is decided after validation, which needs a database).
    assert reached == []


def test_a_series_value_that_is_missing_stops_the_chain_too_and_a_value_reaches_the_validator():
    reached = []

    def stored(key, data, errors, context):
        reached.append(data.get(key))

    result, _ = validate({}, {"in_series": [ignore_empty, stored]})
    assert reached == [] and "in_series" not in result

    validate({"in_series": ["series-id"]}, {"in_series": [ignore_empty, stored]})
    assert reached == [["series-id"]]


def test_the_source_lookup_of_a_request_is_asked_once_per_source_and_keeps_the_unknown_ones(monkeypatch):
    asked = []

    def source_profiles(session, ids):
        asked.append(sorted(ids))
        known = {"known": "gdi_current", "plain": None}
        return {source_id: known[source_id] for source_id in ids if source_id in known}

    monkeypatch.setattr(profile_visibility, "source_profiles", source_profiles)
    app = Flask(__name__)

    with app.app_context():
        assert helpers._source_profiles(["known", "gone", "plain"]) == {"known": "gdi_current", "plain": None}
        assert helpers._source_profiles(["gone", "known"]) == {"known": "gdi_current"}  # the unknown one stays unknown
        assert helpers._source_profiles(["plain"]) == {"plain": None}
        assert asked == [["gone", "known", "plain"]]

    with app.app_context():  # the next request asks again
        helpers._source_profiles(["known"])
    assert asked[-1] == ["known"]


# The datasets of a group or organization list (the featured organizations on the home page) arrive cut down to
# CKAN's core fields, without ``extras``. Judged as they are, they lack every mandatory property that is not a core
# field and are called not conformant, which the dataset page, built from package_show, then contradicts.

FULL_RECORD = {"id": "d-1", "type": "dataset", "extras": [], "contact": [{"name": "A"}], "title": "full"}
TRIMMED_RECORD = {"id": "d-1", "type": "dataset", "title": "trimmed"}
SOME_INDICATOR = {"kind": "dataset", "profiles": [], "failing": []}


@pytest.fixture
def conformance(monkeypatch):
    """``helpers.profile_conformance`` with the service and the lookups stubbed; what it is asked is recorded."""
    from types import SimpleNamespace

    seen = SimpleNamespace(judged=[], read=[])

    def judge(record, config, source_profiles):
        seen.judged.append(record)
        return SOME_INDICATOR

    def get_action(name):
        def action(context, data_dict):
            seen.read.append((name, context, data_dict))
            return FULL_RECORD

        return action

    monkeypatch.setattr(helpers.conformance_service, "page_indicator", judge)
    monkeypatch.setattr(helpers.tk, "get_action", get_action)
    monkeypatch.setattr(helpers.tk, "current_user", SimpleNamespace(name="alice"), raising=False)
    return seen


def test_a_record_with_extras_is_judged_as_it_is(conformance):
    assert helpers.profile_conformance(FULL_RECORD) is SOME_INDICATOR

    assert conformance.judged == [FULL_RECORD]
    assert conformance.read == []


def test_a_trimmed_copy_is_read_again_by_its_id_and_the_whole_record_is_judged(conformance):
    assert helpers.profile_conformance(TRIMMED_RECORD) is SOME_INDICATOR

    assert conformance.read == [("package_show", {"user": "alice"}, {"id": "d-1"})]
    assert conformance.judged == [FULL_RECORD]


def test_a_trimmed_copy_that_cannot_be_read_again_is_unavailable_and_not_called_not_conformant(conformance, monkeypatch):
    def broken(name):
        raise RuntimeError("db down")

    monkeypatch.setattr(helpers.tk, "get_action", broken)

    assert helpers.profile_conformance(TRIMMED_RECORD) == {"error": True}
    assert conformance.judged == []


@pytest.mark.parametrize("record", [None, {"type": "dataset"}], ids=["no record", "no id to read it by"])
def test_what_has_no_id_to_read_it_by_is_left_to_the_service(conformance, record):
    assert helpers.profile_conformance(record) is SOME_INDICATOR

    assert conformance.read == []
    assert conformance.judged == [record]
