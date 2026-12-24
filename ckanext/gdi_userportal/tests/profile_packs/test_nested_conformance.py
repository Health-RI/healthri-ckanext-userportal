# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The required properties of the nodes inside a record (agents, contact points, checksums, variables)."""

import json

import pytest

from ckanext.gdi_userportal.profile_packs import conformance, conformance_build_health_ri, generator

PROFILE = "health_ri_v2_1"
AGENT = {"name": "An agent", "identifier": "1", "email": "a@example.org", "url": "https://example.org"}
PUBLIC = "http://publications.europa.eu/resource/authority/access-right/PUBLIC"


@pytest.fixture(scope="module")
def rules():
    registry = generator.Registry()
    return {PROFILE: registry.conformance(registry.pack(PROFILE))}


def _missing(rules, **dataset):
    result = conformance.evaluate({"access_rights": PUBLIC, **dataset}, [PROFILE], rules)["profiles"][PROFILE]
    return [item["property"] for item in result["missing"]]


def _nested(missing):
    return [name for name in missing if ": " in name]


def test_an_agent_needs_identifier_name_email_and_url(rules):
    creator = {"name": "An agent", "identifier": "1"}
    assert _nested(_missing(rules, creator=[creator])) == ["creator: URL", "creator: email"]


def test_a_complete_agent_lacks_nothing_and_each_entry_is_numbered(rules):
    assert _nested(_missing(rules, creator=[AGENT], publisher=[AGENT])) == []
    assert _nested(_missing(rules, creator=[AGENT, {**AGENT, "email": ""}])) == ["creator 2: email"]


def test_the_name_may_be_a_translation_and_a_blank_entry_is_no_entry(rules):
    agent = {**AGENT, "name": "", "name_translated": {"en": "An agent"}}
    assert _nested(_missing(rules, creator=[agent, {"name": "", "email": ""}])) == []


def test_nodes_within_nodes(rules):
    missing = _missing(
        rules,
        contact=[{"name": "Desk"}],
        qualified_attribution=[{"role": "r", "agent": [{**AGENT, "url": ""}]}],
        variables=[{"title_translated": {"en": "v"}, "tables": [{"columns": [{"name": "c"}]}]}],
    )
    assert _nested(missing) == [
        "contact point: email",
        "qualified attribution: agent: URL",
        "variables: table: title",
        "variables: table: column: datatype",
        "variables: table: column: description",
        "variables: table: column: title",
    ]


def test_a_checksum_and_an_access_service_of_a_distribution(rules):
    service = {"title": {"en": "s"}, "publisher": [AGENT]}
    resource = {"hash": "abc", "access_services": json.dumps([service])}
    result = conformance.evaluate_class(resource, [PROFILE], rules, "distribution")["profiles"][PROFILE]
    missing = [item["property"] for item in result["missing"]]
    assert "checksum: algorithm" in missing
    assert "checksum: value" not in missing
    assert "access service: endpoint URL" in missing
    assert "access service: title" not in missing


def test_without_access_rights_the_health_ri_properties_are_still_checked(rules):
    result = conformance.evaluate({"creator": [{"name": "x"}]}, [PROFILE], rules)["profiles"][PROFILE]
    missing = [item["property"] for item in result["missing"]]
    assert {"access rights", "title", "creator: email"} <= set(missing)
    assert not result["conformant"]
    assert "reason" not in result


def test_access_rights_that_name_no_layer_are_still_reported(rules):
    result = conformance.evaluate({"access_rights": "secret"}, [PROFILE], rules)["profiles"][PROFILE]
    assert not result["conformant"]
    assert "secret" in result["reason"]


SHAPES = """
    @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix dcat: <http://www.w3.org/ns/dcat#> .
    @prefix foaf: <http://xmlns.com/foaf/0.1/> . @prefix dct: <http://purl.org/dc/terms/> . @prefix : <urn:x:> .
    :Agent a sh:NodeShape ; sh:targetClass foaf:Agent ; sh:property [ sh:path foaf:mbox ; sh:minCount 1 ] .
    :Dataset a sh:NodeShape ; sh:targetClass dcat:Dataset ;
        sh:property [ sh:path dct:creator ; sh:minCount 1 ; sh:node :Agent ] .
    :Distribution a sh:NodeShape ; sh:targetClass dcat:Distribution ;
        sh:property [ sh:path dct:title ; sh:minCount 1 ] .
    :Series a sh:NodeShape ; sh:targetClass dcat:DatasetSeries ;
        sh:property [ sh:path dct:title ; sh:minCount 1 ] .
"""
NAMED = 'nested: {"dct:creator": {label: creator, fields: [creator], shape: agent, self: true}}'
AGENT_SHAPE = 'agent: {target: "foaf:Agent", properties: {"foaf:mbox": {label: email, fields: [email]}}}'


def _build(nested=NAMED, shape=AGENT_SHAPE):
    mapping = f"""
        dataset:
          properties: {{"dct:creator": {{fields: [creator]}}}}
          {nested}
        distribution: {{properties: {{"dct:title": {{fields: [name]}}}}}}
        series: {{properties: {{"dct:title": {{fields: [title]}}}}}}
        shapes:
          {shape}
    """
    return json.loads(conformance_build_health_ri.build(SHAPES, mapping))


def test_the_generator_writes_the_rules_of_a_nested_node():
    node = _build()["layers"]["PUBLIC"]["nested"][0]
    assert node == {
        "property": "creator",
        "fields": ["creator"],
        "self": True,
        "mandatory": [{"property": "email", "cardinality": "1..*", "fields": ["email"]}],
    }


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"nested": ""}, "inside dct:creator"),
        ({"shape": "other: {}"}, "unknown or recursive shape"),
        ({"shape": 'agent: {target: "vcard:Kind", properties: {}}'}, "links foaf:Agent"),
        ({"shape": 'agent: {target: "foaf:Agent", properties: {}}'}, "the shapes require foaf:mbox"),
        ({"shape": 'agent: {target: "foaf:Agent", properties: {"foaf:mbox": {}}}'}, "non-empty list"),
    ],
)
def test_the_generator_refuses_a_mapping_that_does_not_match_the_shapes(changes, message):
    with pytest.raises(conformance_build_health_ri.ConformanceBuildError, match=message):
        _build(**changes)
