# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""One name per agent: the value of the filter on the name of a publisher, and the labels that show it per language."""

import json

from ckanext.gdi_userportal import agent_names, indexing

PUBLISHER = {
    "field_name": "publisher",
    "agent": True,
    "solr": {"flatten": ["name"]},
    "repeating_subfields": [{"field_name": "name"}, {"field_name": "name_translated"}],
}
ATTRIBUTION = {
    "field_name": "qualified_attribution",
    "solr": {"prefix": "vocab_qualified_attribution", "flatten": ["role", "agent.name"]},
    "repeating_subfields": [
        {"field_name": "role"},
        {
            "field_name": "agent",
            "agent": True,
            "repeating_subfields": [{"field_name": "name"}, {"field_name": "name_translated"}],
        },
    ],
}


def test_the_name_is_the_value_of_the_filter_when_there_is_one():
    row = {"name": "Erasmus MC", "name_translated": {"en": "Erasmus Medical Center", "nl": "Erasmus MC"}}

    assert agent_names.name_of(row) == "Erasmus MC"


def test_without_a_name_the_best_translation_is_english_then_dutch_then_the_first():
    assert agent_names.name_of({"name_translated": {"nl": "Universiteit", "en": "University"}}) == "University"
    assert agent_names.name_of({"name_translated": {"nl": "Universiteit", "fr": "Université"}}) == "Universiteit"
    assert agent_names.name_of({"name_translated": {"fr": "Université", "de": "Universität"}}) == "Université"
    assert agent_names.name_of({"name_translated": json.dumps({"nl": "Universiteit"})}) == "Universiteit"
    assert agent_names.name_of({"name": " ", "name_translated": {}}) is None


def test_the_filter_gets_one_value_per_agent_not_one_per_language():
    document = {"publisher": [{"name_translated": {"en": "Erasmus Medical Center", "nl": "Erasmus MC"}}]}

    indexing.flatten(document, PUBLISHER)

    assert document["publisher_name"] == ["Erasmus Medical Center"]


def test_a_nested_agent_is_named_the_same_way():
    document = {"qualified_attribution": [{"role": "funder", "agent": [{"name_translated": {"nl": "ZonMw"}}]}]}

    indexing.flatten(document, ATTRIBUTION)

    assert document["vocab_qualified_attribution_agent_name"] == ["ZonMw"]


def test_the_other_languages_are_stored_as_labels_of_the_name():
    document = {
        "publisher": [{"name": "Erasmus MC", "name_translated": {"en": "Erasmus Medical Center", "nl": "Erasmus MC"}}],
        "qualified_attribution": [{"agent": [{"name_translated": {"en": "Funder", "nl": "Financier"}}]}],
    }

    rows = agent_names.labels_of_names(document, [PUBLISHER, ATTRIBUTION])

    assert {(r["term"], r["lang_code"], r["term_translation"]) for r in rows} == {
        ("Erasmus MC", "en", "Erasmus Medical Center"),
        ("Erasmus MC", "nl", "Erasmus MC"),  # the language of the name has a row too: no fallback on another language
        ("Funder", "en", "Funder"),
        ("Funder", "nl", "Financier"),
    }


def test_a_field_that_is_not_an_agent_gives_no_labels():
    contact = {**PUBLISHER, "field_name": "contact", "agent": False}

    assert agent_names.labels_of_names({"contact": [{"name": "A", "name_translated": {"nl": "B"}}]}, [contact]) == []
