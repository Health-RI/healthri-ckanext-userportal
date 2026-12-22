# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Characterization tests: what the plugin does with real datasets, recorded from main before the indexing and the
translation were made to follow the generated schema. The recording is the specification: the ``expected_*``
helpers and ``DELIBERATE_API_CHANGES`` list every difference from it that is intended, and a test fails on any other.

``fixtures/index_and_api_corpus.json`` was captured from a running stack with ``fixtures/capture_corpus.py``
(nothing is written to Solr or the database). For each dataset it holds

* what ``before_dataset_index`` received and returned, with the two lookups it makes (the series a dataset is in,
  the translations of the terms it indexes);
* what ``package_show`` returned, the terms the translation layer asks for, the translations it got back, and what
  ``replace_package`` made of the dataset in English and Dutch.

A change that moves any of this has to say so, with the reason, in ``expected_document`` or
``DELIBERATE_API_CHANGES``, as ``test_gdi_current_golden.py`` does for the schema.

What is not compared, because it does not reach Solr or does not mean anything to it:

* the order of a list of plain values (the plugin builds some of them from sets), and the white space around
  its values (the indexing strips what it flattens);
* a field with no value against a field that is not there (an empty list or an empty string);
* the repeating fields: scheming, which runs after this plugin, drops them from the document.
"""

import json
import re
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from ckan.plugins import toolkit

from ckanext.gdi_userportal import indexing
from ckanext.gdi_userportal.logic.action.translation_utils import (
    collect_values_to_translate,
    replace_package,
)
from ckanext.gdi_userportal.plugin import GdiUserPortalPlugin
from ckanext.gdi_userportal.profile_packs import generator, schema_fields

# The profiles the corpus was captured with, in their order: GDI_METADATA_PROFILES="gdi_current healthdcat_r8".
PROFILES = ["gdi_current", "healthdcat_r8"]
_GENERATED = generator.build_schema(PROFILES).schema
SCHEMAS = {
    "dataset": _GENERATED["dataset_fields"],
    # the series schema of the main profile (gdi_current)
    "dataset_series": yaml.safe_load(
        (Path(generator.__file__).parent.parent / "scheming" / "schemas" / "dataset_series_multilingual.yaml").read_text(
            encoding="utf-8"
        )
    )["dataset_fields"],
}

RESOURCE_FIELDS = _GENERATED["resource_fields"]
# CKAN core fields that are not in the schema and are shown as {name, display_name} all the same
CORE_TRANSLATED_FIELDS = ("type",)
# Keys of the captured API output that are None when the dataset has no value. expected_api drops those that
# are not fields of the schema.
RECORDED_PACKAGE_LIST = (
    "access_rights applicable_legislation code_values coding_system creator conforms_to dataset_status dcat_type "
    "has_version health_category health_theme frequency language legal_basis personal_data was_generated_by "
    "publisher publisher_type purpose qualified_attribution qualified_relation quality_annotation spatial_coverage "
    "status theme type"
).split()
RECORDED_RESOURCE_LIST = (
    "access_rights applicable_legislation compress_format conforms_to format hash_algorithm language license "
    "mimetype package_format status"
).split()

CORPUS = json.loads((Path(__file__).parent / "fixtures" / "index_and_api_corpus.json").read_text(encoding="utf-8"))
DATASETS = CORPUS["datasets"]
NAMES = [record["name"] for record in DATASETS]

# {(dataset name, language): {api key: expected value}}: intended differences from the captured API output.
DELIBERATE_API_CHANGES: dict = {}


def expected_api(record, language):
    """The captured dataset as the API is expected to serve it.

    The fields shown as ``{name, display_name}`` are the ones the schema marks ``translate``. The recording has a
    None for every name the plugin used to list; one that is not a field of the schema (``status`` of a dataset,
    ``access_rights`` of a distribution) is dropped from the expectation, because the API no longer makes it up. Every
    field of the schema is there: None, or [] for a list, when the dataset has no value for it.
    """
    expected = deepcopy(record["api_output"][language])
    # custodian and hdab_coordinator are marked ``agent: true`` (r8_additions.yaml, like publisher and hdab):
    # their agents get the identifier list that every agent has, empty when the record has none
    for key in ("custodian", "hdab_coordinator"):
        for agent in expected.get(key) or []:
            if isinstance(agent, dict):
                agent.setdefault("identifier", [])
    names = {field["field_name"] for field in SCHEMAS[record["type"]]} | set(CORE_TRANSLATED_FIELDS)
    resource_names = {field["field_name"] for field in RESOURCE_FIELDS}
    for key in RECORDED_PACKAGE_LIST:
        if key in expected and expected[key] is None and key not in names:
            del expected[key]
    for resource in expected.get("resources") or []:
        for key in RECORDED_RESOURCE_LIST:
            if key in resource and resource[key] is None and key not in resource_names:
                del resource[key]
    # the API shows every field of the schema, also one without a value: [] for a list, None for any other
    _fill(expected, SCHEMAS[record["type"]])
    for resource in expected.get("resources") or []:
        _fill(resource, RESOURCE_FIELDS)
    return {**expected, **DELIBERATE_API_CHANGES.get((record["name"], language), {})}


def _fill(record, fields):
    """Give the fields of the schema that the record has no value for their empty value, in repeating rows too."""
    for field in fields:
        name = field["field_name"]
        if record.get(name) is None:
            record[name] = schema_fields.empty_value(field)
        rows = record[name] if isinstance(record[name], list) else [record[name]]
        for row in rows:
            if isinstance(row, dict) and field.get("repeating_subfields"):
                _fill(row, field["repeating_subfields"])

# List fields that are indexed from the JSON text CKAN gives (``'["a"]'``) and decoded to a list: the fields
# that hold a list are read from the schema, not from a list of names kept in the plugin.
NOW_DECODED = ("alternative_title", "analytics", "distribution", "related_resource", "sample", "source")


def _canonical(value):
    """The value with every list of plain values sorted, so that only the content is compared."""
    if isinstance(value, dict):
        return {key: _canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        items = [_canonical(item) for item in value]
        if all(item is None or isinstance(item, (str, int, float, bool)) for item in items):
            items = [item.strip() if isinstance(item, str) else item for item in items]
            return sorted(items, key=repr)
        return items
    return value


def expected_document(record):
    """The captured document with the intended differences of the indexing."""
    expected = dict(record["index_output"])
    for key in NOW_DECODED:
        if isinstance(expected.get(key), str):
            expected[key] = json.loads(expected[key])
    # the locations of a dataset are a filter: one Solr value per location (solr: {flatten: [uri]})
    locations = record["index_input"].get("spatial_coverage") or []
    uris = [location["uri"] for location in locations if isinstance(location, dict) and location.get("uri")]
    if uris:
        expected["spatial_coverage_uri"] = uris
    # the labels of the terms are part of the free text, with what every field says (test below), not in
    # vocab_<field>_search fields
    for key in [key for key in expected if key.startswith("vocab_") and key.endswith("_search")]:
        del expected[key]
    # the JSON text and the objects of the fields of the schema are not indexed: their texts are in the free text
    for name in (field["field_name"] for field in SCHEMAS[record["type"]]):
        for key in [key for key in expected if key == "extras_" + name or key.startswith("extras_%s__" % name)]:
            del expected[key]
        if _is_json_structure(expected.get(name)):
            del expected[name]
    return expected


def _is_json_structure(value):
    if isinstance(value, str) and value.strip()[:1] in ("[", "{"):
        try:
            value = json.loads(value)
        except ValueError:
            return False
    return isinstance(value, dict) or (isinstance(value, list) and any(isinstance(item, dict) for item in value))


def _comparable(record, document):
    """The document as it is compared (see the module docstring)."""
    repeating = {field["field_name"] for field in SCHEMAS[record["type"]] if field.get("repeating_subfields")}
    kept = {
        key: value
        for key, value in document.items()
        if key not in repeating
        and key != "text"
        # the tokenised search_<field> fields are new (recorded main has none); test_indexing.py tests them
        and not key.startswith(schema_fields.SEARCH_FIELD_PREFIX)
        and value not in (None, "", [], {})
    }
    return _canonical(kept)


def _series_lookup(name):
    assert name == "package_show", f"the plugin asked for the action {name}"

    def package_show(context, data_dict):
        try:
            return CORPUS["series"][data_dict["id"]]
        except KeyError:
            raise toolkit.ObjectNotFound()

    return package_show


def _index_translations(terms):
    wanted = set(terms)
    return {term: values for term, values in CORPUS["term_translations_for_index"].items() if term in wanted}


def _index(record):
    fields = SCHEMAS[record["type"]]
    with patch("ckanext.gdi_userportal.plugin.toolkit.get_action", side_effect=_series_lookup), patch(
        "ckanext.gdi_userportal.plugin.get_all_translations", side_effect=_index_translations
    ), patch.object(GdiUserPortalPlugin, "_dataset_fields", return_value=fields):
        return GdiUserPortalPlugin().before_dataset_index(deepcopy(record["index_input"]))


@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_the_indexed_document_is_the_recorded_one(record):
    assert _comparable(record, _index(record)) == _comparable(record, expected_document(record))


@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_the_free_text_has_the_labels_the_search_fields_had(record):
    text = set(_index(record).get("text") or [])
    labels = {
        label
        for key, values in record["index_output"].items()
        if key.startswith("vocab_") and key.endswith("_search")
        for label in values
    }

    assert labels <= text


@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_no_object_and_no_json_text_of_a_schema_field_reaches_solr(record):
    document = _index(record)
    names = {field["field_name"] for field in SCHEMAS[record["type"]]}

    for key, value in document.items():
        assert not key.startswith("extras_") or key[len("extras_") :].split("__")[0] not in names, key
        if key in names:
            assert not _is_json_structure(value), key


@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_the_terms_to_translate_are_the_recorded_ones(record):
    assert sorted(map(str, collect_values_to_translate(deepcopy(record["api_package"])))) == record["terms"]


@pytest.mark.parametrize("language", ["en", "nl"])
@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_the_api_dataset_is_the_recorded_one(record, language):
    shown = replace_package(deepcopy(record["api_package"]), record["term_translations"][language], lang=language)

    assert _canonical(shown) == _canonical(expected_api(record, language))


# Checked over the raw text of the file, so that an address in a JSON-encoded string counts too. The message does not
# print the addresses: a failure must not copy personal data into a log.
CORPUS_TEXT = (Path(__file__).parent / "fixtures" / "index_and_api_corpus.json").read_text(encoding="utf-8")
E_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def test_the_corpus_has_no_e_mail_address_outside_the_example_domains():
    outside = [
        address
        for address in E_MAIL.findall(CORPUS_TEXT)
        if not address.lower().endswith(("@example.org", "@example.com"))
    ]

    assert not outside, f"{len(outside)} e-mail address(es) outside example.org and example.com in the corpus"


# -- the marks of the recorded fields ----------------------------------------------------------------

# The agents of the recorded fields, as the agent-marked field or subfield that holds them (the golden test strips
# these keys, so the marks are pinned here).
RECORDED_AGENTS = ("creator", "publisher", "qualified_attribution", "was_generated_by")


def _marked(field, key):
    """Whether the field, or one of its repeating subfields at any depth, carries the key."""
    return bool(field.get(key)) or any(_marked(sub, key) for sub in field.get("repeating_subfields") or [])


def test_every_recorded_field_the_schema_has_is_translated_and_the_agents_are_agents():
    schema = generator.build_schema(["gdi_current"]).schema
    dataset = {field["field_name"]: field for field in schema["dataset_fields"]}
    resource = {field["field_name"]: field for field in schema["resource_fields"]}

    untranslated = [name for name in RECORDED_PACKAGE_LIST if name in dataset and not _marked(dataset[name], "translate")]
    untranslated += [
        f"resource {name}" for name in RECORDED_RESOURCE_LIST if name in resource and not _marked(resource[name], "translate")
    ]
    not_agents = [name for name in RECORDED_AGENTS if not _marked(dataset[name], "agent")]

    assert untranslated == []
    assert not_agents == []


# -- the free text ----------------------------------------------------------------------------------

# Solr copies extras_*, res_extras_* and vocab_* into ``text`` itself (solr/schema.xml, copyField), so the copies
# that the document still has reach it whatever the plugin does. The copies the indexing drops are not copied by
# anyone: what they gave the free text has to be in the free text the plugin writes now. Exceptions, on purpose:
# the copies of a field marked ``text: false`` (out of the free text), JSON syntax (braces, keys, quotes: not text),
# and the empty values and "None" that indexing drops.


def _copied_strings(value):
    if isinstance(value, str) and value.strip()[:1] in ("[", "{"):
        try:
            value = json.loads(value)
        except ValueError:
            pass
    if isinstance(value, dict):
        return [text for item in value.values() for text in _copied_strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _copied_strings(item)]
    if isinstance(value, str):
        text = value.strip()
        return [text] if text and text != "None" else []
    return []


def _text_false(fields):
    return {field["field_name"] for field in fields if schema_fields.solr_options(field).get("text") is False}


TEXT_FALSE_KEYS = {"extras_" + name for name in _text_false(SCHEMAS["dataset"]) | _text_false(SCHEMAS["dataset_series"])}
TEXT_FALSE_KEYS |= {"res_extras_" + name for name in _text_false(RESOURCE_FIELDS)}


@pytest.mark.parametrize("record", DATASETS, ids=NAMES)
def test_the_free_text_keeps_what_the_dropped_extras_copies_gave_it(record):
    document = _index(record)
    text = set(document.get("text") or [])
    dropped = [
        key
        for key in record["index_output"]
        if key.startswith(("extras_", "res_extras_")) and key not in document and key not in TEXT_FALSE_KEYS
    ]
    given = [string for key in dropped for string in _copied_strings(record["index_output"][key])]

    # A link (a landing page, a download URL) is left out of the free text on purpose; a URI that names a term stays
    lost = [string for string in given if string not in text and not indexing._is_uri(string)]

    assert lost == []
