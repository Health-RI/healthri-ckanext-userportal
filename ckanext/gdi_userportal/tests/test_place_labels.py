# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""Looking up the labels of the places of the geographical coverage. No network: the answers are canned."""

import json

import pytest

from ckanext.gdi_userportal import place_labels

EU_IRI = "http://publications.europa.eu/resource/authority/country/NLD"
GEONAMES_IRI = "https://sws.geonames.org/2750405/"
CBS_IRI = "https://vocabs.cbs.nl/geo/def/landen/6030"

EU_BODY = b"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:skos="http://www.w3.org/2004/02/skos/core#">
  <rdf:Description rdf:about="http://publications.europa.eu/resource/authority/country/NLD">
    <skos:prefLabel xml:lang="en">Netherlands</skos:prefLabel>
    <skos:prefLabel xml:lang="nl">Nederland</skos:prefLabel>
    <skos:prefLabel xml:lang="fr">Pays-Bas</skos:prefLabel>
  </rdf:Description>
  <rdf:Description rdf:about="http://publications.europa.eu/resource/authority/country/BEL">
    <skos:prefLabel xml:lang="en">Belgium</skos:prefLabel>
  </rdf:Description>
</rdf:RDF>"""

GEONAMES_BODY = b"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:gn="http://www.geonames.org/ontology#">
  <gn:Feature rdf:about="https://sws.geonames.org/2750405/">
    <gn:name>The Netherlands</gn:name>
    <gn:officialName xml:lang="nl">Nederland</gn:officialName>
    <gn:alternateName xml:lang="en">Holland</gn:alternateName>
    <gn:alternateName xml:lang="de">Niederlande</gn:alternateName>
  </gn:Feature>
</rdf:RDF>"""

CBS_BODY = json.dumps(
    {
        "graph": [
            {"uri": CBS_IRI, "prefLabel": [{"lang": "nl", "value": "Nederland"}, {"lang": "en", "value": "Netherlands"}]},
            {"uri": "https://vocabs.cbs.nl/geo/def/landen/6029", "prefLabel": {"lang": "nl", "value": "Belgie"}},
        ]
    }
).encode()


def fetching(body, asked=None):
    def fetch(url, headers):
        if asked is not None:
            asked.append(url)
        return body

    return fetch


@pytest.fixture(autouse=True)
def _forget_attempts():
    place_labels._tried.clear()
    yield
    place_labels._tried.clear()


@pytest.mark.parametrize(
    "iri, source",
    [
        (EU_IRI, "eu"),
        ("https://publications.europa.eu/resource/authority/place/NLD_UTC", "eu"),
        ("http://publications.europa.eu/resource/authority/continent/EUR", "eu"),
        (GEONAMES_IRI, "geonames"),
        (CBS_IRI, "cbs"),
        ("http://publications.europa.eu/resource/authority/language/NLD", None),
        ("https://example.org/place/1", None),
        ("", None),
    ],
)
def test_the_source_of_an_iri(iri, source):
    assert place_labels.source_of(iri) == source


def test_an_eu_concept_gives_its_english_and_dutch_label_only():
    asked = []

    labels = place_labels.labels_of(EU_IRI, fetching(EU_BODY, asked))

    assert labels == {"en": "Netherlands", "nl": "Nederland"}
    assert asked == ["https://publications.europa.eu/resource/authority/country/NLD"]


def test_a_geonames_feature_prefers_the_official_name_then_an_alternate_then_the_default():
    asked = []

    labels = place_labels.labels_of(GEONAMES_IRI, fetching(GEONAMES_BODY, asked))

    assert labels == {"nl": "Nederland", "en": "Holland"}
    assert asked == ["https://sws.geonames.org/2750405/about.rdf"]


def test_a_geonames_feature_without_an_english_name_falls_back_on_its_default_name():
    body = GEONAMES_BODY.replace(b'<gn:alternateName xml:lang="en">Holland</gn:alternateName>', b"")

    assert place_labels.labels_of(GEONAMES_IRI, fetching(body))["en"] == "The Netherlands"


def test_a_cbs_concept_gives_the_labels_of_that_concept_only():
    asked = []

    labels = place_labels.labels_of(CBS_IRI, fetching(CBS_BODY, asked))

    assert labels == {"nl": "Nederland", "en": "Netherlands"}
    assert asked[0].startswith("https://vocabs.cbs.nl/rest/v1/data?uri=https%3A%2F%2Fvocabs.cbs.nl%2Fgeo%2Fdef%2Flanden%2F6030")


def test_an_iri_of_another_source_is_not_fetched():
    asked = []

    assert place_labels.labels_of("https://example.org/place/1", fetching(b"", asked)) == {}
    assert asked == []


def test_a_failed_or_unreadable_answer_gives_no_labels_and_no_error():
    def down(url, headers):
        raise ConnectionError("down")

    assert place_labels.labels_of(EU_IRI, down) == {}
    assert place_labels.labels_of(EU_IRI, fetching(b"not xml")) == {}
    assert place_labels.labels_of(CBS_IRI, fetching(b"not json")) == {}


def test_the_places_of_a_dataset_are_the_readable_iris_of_its_coverage():
    dataset = {"spatial_coverage": [{"uri": EU_IRI}, {"uri": "https://example.org/x"}, {"uri": EU_IRI}, {"text": "Utrecht"}]}

    assert place_labels.places_of(dataset) == [EU_IRI]
    assert place_labels.places_of({"spatial_coverage": json.dumps([{"uri": GEONAMES_IRI}])}) == [GEONAMES_IRI]
    assert place_labels.places_of({"spatial_coverage": "not json"}) == []
    assert place_labels.places_of({}) == []


def test_register_stores_the_labels_of_a_place_that_has_none():
    stored = []

    count = place_labels.register(
        {"spatial_coverage": [{"uri": EU_IRI}]}, lambda places: {}, stored.extend, fetching(EU_BODY)
    )

    assert count == 2
    assert {(row["term"], row["lang_code"], row["term_translation"]) for row in stored} == {
        (EU_IRI, "en", "Netherlands"),
        (EU_IRI, "nl", "Nederland"),
    }


def test_register_does_not_ask_for_a_place_that_has_both_labels():
    asked = []

    count = place_labels.register(
        {"spatial_coverage": [{"uri": EU_IRI}]},
        lambda places: {EU_IRI: {"en", "nl"}},
        lambda rows: pytest.fail("nothing to store"),
        fetching(EU_BODY, asked),
    )

    assert count == 0
    assert asked == []


def test_register_does_not_ask_again_for_a_place_it_just_tried():
    asked = []
    unknown = lambda places: {}  # noqa: E731
    dataset = {"spatial_coverage": [{"uri": GEONAMES_IRI}]}

    place_labels.register(dataset, unknown, lambda rows: None, fetching(b"", asked))
    place_labels.register(dataset, unknown, lambda rows: None, fetching(b"", asked))

    # an empty answer is no label, but the place was looked up: it is left alone for an hour
    assert len(asked) == 1


def test_register_looks_up_at_most_a_few_places_per_save():
    places = [{"uri": "https://sws.geonames.org/%d/" % number} for number in range(1, 20)]
    asked = []

    place_labels.register({"spatial_coverage": places}, lambda found: {}, lambda rows: None, fetching(GEONAMES_BODY, asked))

    assert len(asked) == place_labels.MAX_LOOKUPS_PER_SAVE
