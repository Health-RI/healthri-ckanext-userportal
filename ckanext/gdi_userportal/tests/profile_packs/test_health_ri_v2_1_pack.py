# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The ``health_ri_v2_1`` pack: the Health-RI metadata model 2.1.0, alone and next to the other packs.

The table below is the model: every property of ``hrishapes:DatasetShape`` and the CKAN field that carries it. The
pack must have a field for each, and no dataset field of the portal's own beyond them.
"""

import json
from pathlib import Path

import pytest
import yaml

from conftest import PACKS_DIR, load_module

# property of the Health-RI model (hrishapes:DatasetShape) -> the dataset field that carries it
HRI_DATASET = {
    "adms:identifier": "alternate_identifier",
    "adms:sample": "sample",
    "adms:status": "dataset_status",
    "adms:versionNotes": "version_notes",
    "dcat:contactPoint": "contact",
    "dcat:distribution": "distribution",
    "dcat:hasVersion": "has_version",
    "dcat:inSeries": "in_series",
    "dcat:keyword": "tags_translated",
    "dcat:landingPage": "url",
    "dcat:qualifiedRelation": "qualified_relation",
    "dcat:temporalResolution": "temporal_resolution",
    "dcat:theme": "theme",
    "dcat:version": "version",
    "dcatap:applicableLegislation": "applicable_legislation",
    "dct:accessRights": "access_rights",
    "dct:accrualPeriodicity": "frequency",
    "dct:alternative": "alternative_title",
    "dct:conformsTo": "conforms_to",
    "dct:creator": "creator",
    "dct:description": "notes_translated",
    "dct:identifier": "identifier",
    "dct:isReferencedBy": "is_referenced_by",
    "dct:issued": "issued",
    "dct:language": "language",
    "dct:modified": "modified",
    "dct:provenance": "provenance",
    "dct:publisher": "publisher",
    "dct:source": "source",
    "dct:spatial": "spatial_coverage",
    "dct:temporal": "temporal_coverage",
    "dct:title": "title_translated",
    "dct:type": "dcat_type",
    "dpv:hasLegalBasis": "legal_basis",
    "dpv:hasPersonalData": "personal_data",
    "dpv:hasPurpose": "purpose",
    "dqv:hasQualityAnnotation": "quality_annotation",
    "edam:has_topic": "has_topic",
    "foaf:page": "documentation",
    "healthdcatap:analytics": "analytics",
    "healthdcatap:hasCodeValues": "code_values",
    "healthdcatap:hasCodingSystem": "coding_system",
    "healthdcatap:hasVariables": "variables",
    "healthdcatap:healthTheme": "health_theme",
    "healthdcatap:maxTypicalAge": "max_typical_age",
    "healthdcatap:minTypicalAge": "min_typical_age",
    "healthdcatap:numberOfRecords": "number_of_records",
    "healthdcatap:numberOfUniqueIndividuals": "number_of_unique_individuals",
    "healthdcatap:populationCoverage": "population_coverage",
    "healthdcatap:retentionPeriod": "retention_period",
    "hri:anatomicalLocationCovered": "anatomical_location_covered",
    "hri:healthConditionOfInterest": "health_condition_of_interest",
    "prov:qualifiedAttribution": "qualified_attribution",
    "prov:wasGeneratedBy": "was_generated_by",
    "schema:measurementTechnique": "measurement_technique",
}
# Fields that are not properties of the model: CKAN's own, and the bookkeeping the portal keeps on every dataset
BOOKKEEPING = {"name", "owner_org", "uri"}
# What only the other packs have
NOT_IN_THE_MODEL = {
    "license_id",
    "trusted_data_holder",
    "hdab",
    "hdab_coordinator",
    "custodian",
    "health_category",
    "spatial_resolution_in_meters",
    "publisher_note",
    "publisher_type",
    "has_structured_data",
    "related_resource",
}
NEW_IN_2_1 = {"has_topic", "measurement_technique", "health_condition_of_interest", "anatomical_location_covered"}

MODES = [
    ["health_ri_v2_1"],
    ["health_ri_v2_1", "gdi_current"],
    ["gdi_current", "health_ri_v2_1"],
    ["health_ri_v2_1", "healthdcat_r8"],
    ["healthdcat_r8", "health_ri_v2_1"],
    ["health_ri_v2_1", "healthdcat_r8", "gdi_current"],
]


def names(fields):
    return [f["field_name"] for f in fields]


def dataset_fields(generator, profiles):
    return {f["field_name"]: f for f in generator.build_schema(profiles).schema["dataset_fields"]}


def resource_fields(generator, profiles):
    return {f["field_name"]: f for f in generator.build_schema(profiles).schema["resource_fields"]}


@pytest.mark.parametrize("profiles", MODES, ids=" + ".join)
def test_every_mode_generates_a_schema(generator, profiles):
    schema = generator.build_schema(profiles).schema

    assert names(schema["dataset_fields"]), "no dataset fields"
    assert names(schema["resource_fields"]), "no resource fields"


def test_every_property_of_the_model_has_a_field(generator):
    fields = dataset_fields(generator, ["health_ri_v2_1"])

    missing = {prop: field for prop, field in HRI_DATASET.items() if field not in fields}
    assert not missing


def test_the_pack_holds_the_model_and_nothing_else(generator):
    fields = set(dataset_fields(generator, ["health_ri_v2_1"]))

    assert fields == set(HRI_DATASET.values()) | BOOKKEEPING
    assert not fields & NOT_IN_THE_MODEL


def test_the_distribution_holds_the_properties_of_the_model(generator):
    fields = set(resource_fields(generator, ["health_ri_v2_1"]))

    # hrishapes:DistributionShape, and the service and checksum of a distribution
    assert {
        "status",
        "access_services",
        "access_url",
        "hash",
        "hash_algorithm",
        "compress_format",
        "download_url",
        "mimetype",
        "package_format",
        "temporal_resolution",
        "applicable_legislation",
        "availability",
        "conforms_to",
        "description_translated",
        "format",
        "issued",
        "language",
        "license",
        "modified",
        "rights",
        "name_translated",
        "documentation",
        "retention_period",
        "size",
    } <= fields
    assert "spatial_resolution_in_meters" not in fields
    assert "has_policy" not in fields and "checksum" not in fields


def test_the_new_properties_are_lists_of_translated_iris(generator):
    fields = dataset_fields(generator, ["health_ri_v2_1"])

    for name in NEW_IN_2_1:
        field = fields[name]
        assert field["preset"] == "multiple_text", name
        assert "scheming_multiple_text" in field["validators"], name
        assert field["translate"] is True, name


@pytest.mark.parametrize(
    ("name", "size"),
    [("has_topic", 9), ("measurement_technique", 27)],
)
def test_the_value_lists_are_offered_as_choices_but_do_not_restrict(generator, name, size):
    field = dataset_fields(generator, ["health_ri_v2_1"])[name]

    values = [choice["value"] for choice in field["choices"]]
    assert len(values) == size
    assert len(set(values)) == size
    assert all(value.startswith("http") for value in values)
    assert all(choice["label"] for choice in field["choices"])
    # scheming_multiple_text takes any text; a closed list would be scheming_multiple_choice
    assert "scheming_multiple_choice" not in field["validators"]
    assert field["form_snippet"] == "multiple_text_suggestions.html"


def test_the_form_snippet_of_the_suggestions_exists():
    template = PACKS_DIR.parent / "templates" / "scheming" / "form_snippets" / "multiple_text_suggestions.html"

    assert "<datalist" in template.read_text()


def test_provenance_is_a_list_of_statements_with_a_text_per_language(generator):
    field = dataset_fields(generator, ["health_ri_v2_1"])["provenance"]

    assert names(field["repeating_subfields"]) == ["label_translated"]
    assert field["repeating_subfields"][0]["preset"] == "fluent_markdown"


def test_the_alternative_title_has_a_language_per_value(generator):
    assert dataset_fields(generator, ["health_ri_v2_1"])["alternative_title"]["preset"] == "fluent_text"


def test_the_landing_page_and_the_type_are_lists(generator):
    fields = dataset_fields(generator, ["health_ri_v2_1"])

    for name in ("url", "dcat_type"):
        assert fields[name]["preset"] == "multiple_text"
        assert "scheming_multiple_text" in fields[name]["validators"]


def test_the_rights_of_a_distribution_are_one_iri(generator):
    field = resource_fields(generator, ["health_ri_v2_1"])["rights"]

    assert "preset" not in field
    assert field["display_snippet"] == "link.html"


def test_at_most_one_retention_period(generator):
    assert dataset_fields(generator, ["health_ri_v2_1"])["retention_period"]["repeating_once"] is True
    assert resource_fields(generator, ["health_ri_v2_1"])["retention_period"]["repeating_once"] is True


def test_an_agent_has_the_properties_of_the_model(generator):
    """hrishapes:AgentShape: name, identifier, email, homepage, country, type, publisher type and note."""
    agent = dataset_fields(generator, ["health_ri_v2_1"])["publisher"]

    assert {
        "name",
        "name_translated",
        "identifier",
        "email",
        "url",
        "country",
        "type",
        "publisher_type",
        "publisher_note",
    } <= set(names(agent["repeating_subfields"]))


def test_the_other_identifier_is_a_notation_with_a_schema_agency(generator):
    field = dataset_fields(generator, ["health_ri_v2_1"])["alternate_identifier"]

    assert names(field["repeating_subfields"]) == ["notation", "schema_agency"]
    assert field["solr"] == {"flatten": ["notation"], "text": False}


def test_the_activities_are_a_list_and_have_a_list_of_types(generator):
    field = dataset_fields(generator, ["health_ri_v2_1"])["was_generated_by"]

    assert "repeating_once" not in field
    types = {f["field_name"]: f for f in field["repeating_subfields"]}
    assert set(types) == {"uri", "dct_type"}
    assert types["dct_type"]["preset"] == "multiple_text"


def test_the_data_service_differs_from_the_original_only_in_three_subfields(generator):
    """hri_access_services is a copy of health_access_services: a text per language for the title and the description, and an
    adms:Identifier with a schema agency as the other identifier."""
    original = {f["field_name"]: f for f in resource_fields(generator, ["gdi_current"])["access_services"]["repeating_subfields"]}
    health_ri = {f["field_name"]: f for f in resource_fields(generator, ["health_ri_v2_1"])["access_services"]["repeating_subfields"]}

    assert list(original) == list(health_ri)
    assert {name for name in original if original[name] != health_ri[name]} == {"title", "description", "alternate_identifier"}
    assert names(health_ri["alternate_identifier"]["repeating_subfields"]) == ["notation", "schema_agency"]
    assert health_ri["title"]["preset"] == "fluent_text"
    assert health_ri["description"]["preset"] == "fluent_markdown"
    assert {k: v for k, v in original["title"].items() if k not in ("help_text",)} | {"preset": "fluent_text", "display_snippet": "all_languages.html"} == {
        k: v for k, v in health_ri["title"].items() if k != "help_text"
    }


def test_the_series_schema_is_the_one_of_the_original_model(generator):
    assert generator.build_schema(["health_ri_v2_1"]).series_schema.endswith("dataset_series_multilingual.yaml")


def test_the_pack_declares_its_rdf_profile_and_its_conformance_file(generator):
    pack = generator.Registry(generator.PACK_ROOT).pack("health_ri_v2_1")

    assert list(pack.rdf_profiles) == ["health_ri_v2_1"]
    assert (PACKS_DIR / pack.conformance).is_file()


@pytest.mark.parametrize("profiles", [["gdi_current", "health_ri_v2_1"], ["health_ri_v2_1", "healthdcat_r8"]])
def test_the_fields_the_packs_define_differently_are_declared(generator, profiles):
    """A conflict that is not declared fails the build; the declared ones are logged as resolved."""
    build = generator.build_schema(profiles)

    assert {conflict["field"] for conflict in build.conflicts} <= set(
        generator.Registry(generator.PACK_ROOT).pack("health_ri_v2_1").redefines
    ) | set(generator.Registry(generator.PACK_ROOT).pack("healthdcat_r8").redefines)


def test_the_first_pack_listed_decides_a_redefined_field(generator):
    first = dataset_fields(generator, ["health_ri_v2_1", "gdi_current"])["provenance"]
    second = dataset_fields(generator, ["gdi_current", "health_ri_v2_1"])["provenance"]

    assert "repeating_subfields" in first
    assert second["preset"] == "fluent_markdown"


# --- the conformance file ---------------------------------------------------------------


def conformance():
    return json.loads((PACKS_DIR / "conformance" / "health_ri_v2_1.json").read_text())


def test_the_model_requires_ten_properties_of_a_dataset_at_every_layer():
    document = conformance()

    expected = {
        "access rights",
        "applicable legislation",
        "contact point",
        "creator",
        "description",
        "identifier",
        "keyword",
        "publisher",
        "theme",
        "title",
    }
    for layer in ("PUBLIC", "RESTRICTED", "NON_PUBLIC"):
        assert {rule["property"] for rule in document["layers"][layer]["mandatory"]} == expected


def test_the_model_requires_a_title_an_access_url_and_a_licence_of_a_distribution():
    document = conformance()

    assert {r["property"] for r in document["classes"]["distribution"]["mandatory"]} == {"access URL", "licence", "title"}
    assert {r["property"] for r in document["classes"]["series"]["mandatory"]} == {"description", "title"}


def test_every_mandatory_field_is_a_field_of_the_pack(generator):
    document = conformance()
    schema = generator.build_schema(["health_ri_v2_1"]).schema
    core = {"title", "notes", "tags"}
    dataset = set(names(schema["dataset_fields"])) | core
    resource = set(names(schema["resource_fields"])) | {"name"}

    for rule in document["layers"]["PUBLIC"]["mandatory"]:
        assert set(rule["fields"]) <= dataset, rule
    for rule in document["classes"]["distribution"]["mandatory"]:
        assert set(rule["fields"]) <= resource, rule
    for rule in document["classes"]["series"]["mandatory"]:
        assert set(rule["fields"]) <= dataset, rule


# --- the builder, on a small shape file ---------------------------------------------------

SHAPES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix dcat: <http://www.w3.org/ns/dcat#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix : <http://example.org/> .

:DatasetShape a sh:NodeShape ; sh:targetClass dcat:Dataset ;
  sh:property [ sh:path dct:title ; sh:minCount 1 ] ,
              [ sh:path dct:publisher ; sh:minCount 1 ; sh:maxCount 1 ] ,
              [ sh:path dct:alternative ; sh:minCount 0 ] .
:DistributionShape a sh:NodeShape ; sh:targetClass dcat:Distribution ;
  sh:property [ sh:path dcat:accessURL ; sh:minCount 1 ; sh:maxCount 1 ] .
:SeriesShape a sh:NodeShape ; sh:targetClass dcat:DatasetSeries ;
  sh:property [ sh:path dct:title ; sh:minCount 1 ] .
"""
FIELDS = {
    "dataset": {"properties": {"dct:title": {"label": "title", "fields": ["title_translated"]}, "dct:publisher": {"label": "publisher", "fields": ["publisher"]}}},
    "distribution": {"properties": {"dcat:accessURL": {"label": "access URL", "fields": ["access_url"]}}},
    "series": {"properties": {"dct:title": {"label": "title", "fields": ["title_translated"]}}},
}


@pytest.fixture(scope="module")
def build_module():
    pytest.importorskip("rdflib")
    return load_module("conformance_build_health_ri", PACKS_DIR / "conformance_build_health_ri.py")


def build_document(module, fields=None, shapes=SHAPES):
    return json.loads(module.build(shapes, yaml.safe_dump(fields or FIELDS)))


def test_the_builder_keeps_the_properties_with_a_minimum_of_one(build_module):
    document = build_document(build_module)

    publisher = {r["property"]: r for r in document["layers"]["PUBLIC"]["mandatory"]}
    assert sorted(publisher) == ["publisher", "title"]
    assert publisher["publisher"]["cardinality"] == "1..1"
    assert publisher["title"]["cardinality"] == "1..*"
    assert document["classes"]["distribution"]["mandatory"][0]["cardinality"] == "1..1"


def test_the_builder_writes_every_layer_alike(build_module):
    layers = build_document(build_module)["layers"]

    assert layers["PUBLIC"] == layers["RESTRICTED"] == layers["NON_PUBLIC"]


def test_the_builder_fails_for_a_required_property_without_fields(build_module):
    fields = json.loads(json.dumps(FIELDS))
    del fields["dataset"]["properties"]["dct:publisher"]

    with pytest.raises(build_module.ConformanceBuildError, match="dct:publisher"):
        build_document(build_module, fields)


def test_the_builder_fails_for_a_mapped_property_the_shapes_do_not_require(build_module):
    fields = json.loads(json.dumps(FIELDS))
    fields["dataset"]["properties"]["dct:alternative"] = {"label": "alternative", "fields": ["alternative_title"]}

    with pytest.raises(build_module.ConformanceBuildError, match="dct:alternative"):
        build_document(build_module, fields)


def test_the_builder_is_deterministic(build_module):
    assert build_module.build(SHAPES, yaml.safe_dump(FIELDS)) == build_module.build(SHAPES, yaml.safe_dump(FIELDS))


def test_the_committed_file_is_what_the_shapes_produce(build_module):
    """Needs the shapes of the model, which live outside this repository: set HEALTH_RI_SHAPES_TTL to check."""
    import os

    shapes = os.environ.get("HEALTH_RI_SHAPES_TTL")
    if not shapes:
        pytest.skip("HEALTH_RI_SHAPES_TTL is not set")
    fields = (PACKS_DIR / "conformance" / "health_ri_v2_1_fields.yaml").read_text()

    produced = build_module.build(Path(shapes).read_text(), fields, source_name=Path(shapes).name)
    assert produced == (PACKS_DIR / "conformance" / "health_ri_v2_1.json").read_text()
