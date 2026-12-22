# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The Solr schema follows the generated dataset schema (profile_packs/solr_schema.py).

The drift tests fail when a dataset field of an enabled profile would be indexed into a Solr
field that rejects its values, so a pack change cannot ship a schema.xml that is out of date.
"""

import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import yaml
from conftest import PACKAGE_DIR, PACKS_DIR, load_module

# solr_schema imports schema_fields by package, as it does when the start scripts run it with -m
sys.path.insert(0, str(PACKAGE_DIR.parents[1]))

from ckanext.gdi_userportal.profile_packs import solr_schema  # noqa: E402
from ckanext.gdi_userportal.profile_packs.schema_fields import FLUENT_PRESET_PREFIX, flattened_solr_fields, is_multiple  # noqa: E402

SCHEMA_XML = PACKAGE_DIR.parents[1] / "solr" / "schema.xml"
PACKS = [["gdi_current"], ["healthdcat_r8"], ["gdi_current", "healthdcat_r8"], ["healthdcat_r8", "gdi_current"]]


@pytest.fixture(scope="module")
def solr():
    return solr_schema


@pytest.fixture(scope="module")
def base(solr):
    return solr.parse_schema_xml(SCHEMA_XML)


def field(name, *subfields, **attributes):
    """A scheming field; the names after it are its repeating subfields."""
    made = {"field_name": name, **attributes}
    if subfields:
        made["repeating_subfields"] = [{"field_name": sub} for sub in subfields]
    return made


def spec(name, **attributes):
    return {"name": name, "type": "string", **attributes}


class Response:
    def __init__(self, body=b'{"responseHeader": {"status": 0}}'):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


# -- drift: the generated schemas against solr/schema.xml -------------------------------------------


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_no_dataset_field_is_indexed_into_a_field_that_rejects_its_values(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]

    assert solr.check(base, fields) == []


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_every_dataset_field_has_a_solr_field_of_its_own(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    for f in fields:
        name = f["field_name"]
        if f.get("repeating_subfields") or str(f.get("preset", "")).startswith(FLUENT_PRESET_PREFIX):
            continue  # objects: the indexing writes their values, see the test below
        assert name in wanted.fields or solr.matching_dynamic_field(name, wanted.dynamic_fields), name


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_the_type_of_a_dataset_is_multi_valued_in_solr_in_every_profile_and_has_no_second_field(generator, solr, base, packs):
    # one definition whichever profile is first: switching the mode must not change the field (that needs a reindex)
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    assert wanted.fields["dcat_type"]["multiValued"] is True
    assert "vocab_dcat_type" not in wanted.fields


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_a_repeating_field_has_no_solr_field_of_its_own_but_the_fields_it_is_flattened_into(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    for f in fields:
        if f.get("repeating_subfields") or str(f.get("preset", "")).startswith(FLUENT_PRESET_PREFIX):
            assert f["field_name"] not in wanted.fields, f["field_name"]
    assert "publisher_name" in wanted.fields


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_the_dataset_fields_are_made_from_the_dataset_schema_not_declared_in_schema_xml(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]

    assert [p for p in solr.check(base, fields) if "is declared in solr/schema.xml" in p] == []


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_the_numbers_and_dates_of_a_dataset_have_a_type_that_sorts_and_filters(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    for name, solr_type in (
        ("min_typical_age", "pint"),
        ("max_typical_age", "pint"),
        ("number_of_records", "long"),
        ("number_of_unique_individuals", "long"),
    ):
        assert wanted.fields[name]["type"] == solr_type and wanted.fields[name]["docValues"] is True, name
        assert wanted.fields[name]["stored"] is False, name
    for name in ("issued", "modified"):
        assert wanted.fields[name]["type"] == "date" and wanted.fields[name]["docValues"] is True, name


# The fields main declared in solr/schema.xml and the sync derives now (a copy, with the commit of main it is from).
MAIN_FIELDS = json.loads((Path(__file__).parent / "fixtures" / "main_solr_fields.json").read_text(encoding="utf-8"))["fields"]
# Declared by main, described by no pack any more: they stay in an existing core until the leftovers are removed.
NOT_DERIVED = {
    "population_coverage",
    "provenance",
    "vocab_qualified_attribution_agent_name",
    "vocab_qualified_attribution_role",
}


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_a_field_main_declared_is_derived_with_the_definition_main_gave_it(generator, solr, base, packs):
    """An existing core keeps indexing every field as it did: a derived field that differs from main's declaration in
    type, indexed, stored, multiValued or docValues would make the first sync refuse it (a reindex) on every start."""
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    differing = {
        name: solr._format_changes(solr._changes(wanted.fields[name], declared))
        for name, declared in MAIN_FIELDS.items()
        if name in wanted.fields and solr._changes(wanted.fields[name], declared)
    }

    assert differing == {}
    if packs[0] == "gdi_current":  # R8 first has no identifier or country on an agent, for instance
        assert {name for name in MAIN_FIELDS if name not in wanted.fields} == NOT_DERIVED


def test_a_field_declared_in_schema_xml_and_made_from_the_dataset_schema_is_reported(solr, base):
    declared = solr.SolrSchema(fields={**base.fields, "theme": spec("theme", multiValued=True)}, field_types=base.field_types)

    problems = solr.check(declared, [field("theme", preset="multiple_text")])

    assert any("theme is declared in solr/schema.xml" in problem for problem in problems)


def test_a_field_that_ckan_indexes_itself_may_be_declared_in_schema_xml_and_in_the_dataset_schema(solr, base):
    assert solr.check(base, [field("version"), field("license_id"), field("url")]) == []


AGENT = ["name", "uri", "email", "url", "type", "identifier", "country"]
# The subfields each profile indexes under the field name, as the solr keys of the fields say.
FLATTENED = {
    "gdi_current": {
        *("publisher_" + sub for sub in AGENT),
        *("creator_" + sub for sub in AGENT),
        *("contact_point_" + sub for sub in ("uri", "name", "email", "identifier", "url")),
        "qualified_relation_uri", "qualified_relation_relation", "qualified_relation_role",
        "quality_annotation_body", "quality_annotation_target", "quality_annotation_motivated_by",
        "retention_period_start", "retention_period_end",
        "spatial_coverage_uri",
        "vocab_qualified_attribution_role", "vocab_qualified_attribution_agent_name",
    },
    "healthdcat_r8": {
        *("publisher_" + sub for sub in ("name", "uri", "email", "url", "type")),
        *("creator_" + sub for sub in ("name", "uri", "type")),
        # the contact point of a dataset is the same field in both packs
        *("contact_point_" + sub for sub in ("uri", "name", "email", "identifier", "url")),
        "qualified_relation_uri", "qualified_relation_relation", "qualified_relation_role",
        "quality_annotation_body", "quality_annotation_target", "quality_annotation_motivated_by",
        "retention_period_start", "retention_period_end",
        "spatial_coverage_uri",
        "vocab_qualified_attribution_role", "vocab_qualified_attribution_agent_name",
    },
}


@pytest.mark.parametrize("pack", ["gdi_current", "healthdcat_r8"])
def test_a_pack_marks_the_fields_the_plugin_used_to_flatten_by_name(generator, pack):
    fields = generator.build_schema([pack]).schema["dataset_fields"]

    assert set(flattened_solr_fields(fields)) == FLATTENED[pack]


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_every_field_the_indexing_fills_is_multi_valued(generator, solr, base, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)

    names = flattened_solr_fields(fields)
    assert names
    for name in names:
        spec = wanted.fields.get(name) or wanted.dynamic_fields.get(solr.matching_dynamic_field(name, wanted.dynamic_fields))
        assert spec and spec.get("multiValued") is True, name


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_a_flattened_subfield_is_one_the_field_has(generator, solr, base, packs):
    # check() reports a flatten key that names a subfield the field lacks
    assert not [p for p in solr.check(base, generator.build_schema(packs).schema["dataset_fields"]) if "flattens" in p]


def test_a_flattened_field_that_schema_xml_lacks_is_derived_multi_valued(solr, base):
    without = solr.SolrSchema(
        fields={k: v for k, v in base.fields.items() if k != "publisher_country"}, field_types=set(base.field_types)
    )
    publisher = field("publisher", "country", solr={"flatten": ["country"]})

    derived = {spec["name"]: spec for spec in solr.derive_fields([publisher], without)}

    assert derived["publisher_country"]["multiValued"] is True
    assert derived["publisher_country"]["type"] == "string"


def test_a_flattened_field_that_schema_xml_declares_single_valued_is_reported(solr, base):
    single = solr.SolrSchema(
        fields={**base.fields, "publisher_country": spec("publisher_country", multiValued=False)},
        field_types=set(base.field_types),
    )
    publisher = field("publisher", "country", solr={"flatten": ["country"]})

    assert any("publisher_country" in problem and "single valued" in problem for problem in solr.check(single, [publisher]))


def test_a_flatten_key_that_names_a_missing_subfield_is_reported(solr, base):
    publisher = field("publisher", "name", solr={"flatten": ["name", "nme"]})

    problems = solr.check(base, [publisher])

    assert any("dataset_fields.publisher" in p and "'nme'" in p for p in problems)


def test_a_dotted_flatten_path_reaches_into_a_subfield_with_subfields(solr, base):
    attribution = field("qualified_attribution", "role", solr={"flatten": ["agent.name"]})
    attribution["repeating_subfields"].append(field("agent", "name"))

    assert solr.check(base, [attribution]) == []
    assert any("agent.nme" in p for p in solr.check(base, [{**attribution, "solr": {"flatten": ["agent.nme"]}}]))


def test_a_list_field_with_a_single_valued_solr_field_is_reported(solr, base):
    solr_base = solr.SolrSchema(fields={**base.fields, "theme": spec("theme", multiValued=False)}, field_types=base.field_types)
    problems = solr.check(solr_base, [field("theme", preset="multiple_text")])

    assert any("dataset_fields.theme" in problem and "single valued" in problem for problem in problems)


def test_a_list_field_whose_solr_field_holds_one_value_is_not_reported(solr, base):
    solr_base = solr.SolrSchema(fields={**base.fields, "url": spec("url")}, field_types=base.field_types)

    assert solr.check(solr_base, [field("url", preset="multiple_text", solr={"multiple": False})]) == []


# -- the fields that are derived ---------------------------------------------------------------------


@pytest.mark.parametrize("scheming_field, multivalued", [
    (field("a"), False),
    (field("a", preset="select"), False),
    (field("a", preset="multiple_text"), True),
    (field("a", preset="multiple_select"), True),
    (field("a", preset="dataset_series_in_series"), True),
    (field("a", validators="ignore_empty scheming_multiple_choice series_validator"), True),
    (field("a", validators="ignore_missing scheming_multiple_text"), True),
    (field("a", repeating_subfields=[field("b")]), True),
    (field("a", repeating_subfields=[field("b")], repeating_once=True), False),
])
def test_a_scheming_field_is_multi_valued_when_it_holds_a_list(scheming_field, multivalued):
    assert is_multiple(scheming_field) is multivalued


def test_only_the_fields_that_schema_xml_does_not_declare_are_derived(solr):
    base = solr.SolrSchema(
        fields={"declared": spec("declared")},
        dynamic_fields={"vocab_*": spec("vocab_*"), "*": spec("*")},
        field_types={"string"},
    )
    fields = [field("declared"), field("vocab_thing"), field("own", preset="multiple_text"), field("plain")]

    assert solr.derive_fields(fields, base) == [
        {"name": "own", "type": "string", "indexed": True, "stored": True, "multiValued": True},
        {"name": "plain", "type": "string", "indexed": True, "stored": True, "multiValued": False},
    ]


@pytest.mark.parametrize("scheming_field, solr_type", [
    (field("a"), "string"),
    (field("a", preset="select", validators="ignore_missing scheming_choices"), "string"),
    (field("a", validators="ignore_missing int_validator"), "long"),
    (field("a", validators="ignore_missing boolean_validator"), "boolean"),
    (field("a", preset="datetime_flex"), "string"),  # a partial date is not a Solr date: opt in with solr: type
    (field("a", preset="fluent_markdown"), "string"),
])
def test_the_type_follows_from_the_validators(solr, scheming_field, solr_type):
    assert solr.solr_settings(scheming_field)["type"] == solr_type


def test_a_solr_key_on_the_field_overrides_what_follows_from_it(solr):
    settings = solr.solr_settings(
        field("a", preset="datetime_flex", solr={"type": "date", "index": False, "store": False, "multiple": True})
    )

    assert settings == {"name": "a", "type": "date", "indexed": False, "stored": False, "multiValued": True, "docValues": True}


def test_a_solr_key_with_part_of_the_settings_keeps_the_rest(solr):
    settings = solr.solr_settings(field("a", validators="int_validator", solr={"store": False}))

    assert settings == {"name": "a", "type": "long", "indexed": True, "stored": False, "multiValued": False, "docValues": True}


def test_a_field_is_stored_and_a_string_has_no_doc_values_unless_it_says_so(solr):
    assert solr.solr_settings(field("a")) == {"name": "a", "type": "string", "indexed": True, "stored": True, "multiValued": False}


def test_a_field_of_objects_gets_no_solr_field(solr):
    base = solr.SolrSchema(dynamic_fields={"*": spec("*")}, field_types={"string"})
    fields = [field("contact", "name"), field("title_translated", preset="fluent_text"), field("plain")]

    assert solr.derive_fields(fields, base) == [
        {"name": "plain", "type": "string", "indexed": True, "stored": True, "multiValued": False}
    ]


@pytest.mark.parametrize("preset", ["fluent_text", "fluent_markdown", "fluent_core_translated", "fluent_tags"])
def test_every_fluent_preset_is_a_field_of_objects_without_a_solr_field(solr, preset):
    """title_translated, notes_translated (fluent_core_translated) and tags_translated (fluent_tags) hold a map by
    language that the indexing replaces; the sync must not keep a Solr field for them."""
    base = solr.SolrSchema(dynamic_fields={"*": spec("*")}, field_types={"string"})

    assert solr.derive_fields([field("x_translated", preset=preset), field("plain")], base) == [
        {"name": "plain", "type": "string", "indexed": True, "stored": True, "multiValued": False}
    ]


def test_a_solr_type_that_schema_xml_does_not_define_is_reported(solr, base):
    problems = solr.check(base, [field("zz_new", solr={"type": "no_such_type"})])

    assert problems and "no_such_type" in problems[0]


def test_a_solr_block_of_a_pack_field_reaches_the_generated_dataset_yaml_and_overrides_the_derived_field(
    generator, solr, base, tmp_path
):
    root = tmp_path / "packs"
    for kind in ("packs", "fragments"):
        (root / kind).mkdir(parents=True)
    (root / "packs" / "synthetic.yaml").write_text(
        yaml.safe_dump({"name": "synthetic", "fragments": ["frag"], "rdf_profiles": ["rdf_a"], "redefines": []})
    )
    stamp = {"field_name": "stamp", "label": "Stamp", "preset": "datetime_flex", "solr": {"type": "date", "store": True}}
    (root / "fragments" / "frag.yaml").write_text(yaml.safe_dump({"dataset_fields": [stamp]}))

    build = generator.build_schema(["synthetic"], root)
    generator.write_outputs(build, "synthetic", tmp_path / "out")
    written = yaml.safe_load((tmp_path / "out" / "dataset.yaml").read_text(encoding="utf-8"))["dataset_fields"]

    (field_in_yaml,) = [f for f in written if f["field_name"] == "stamp"]
    assert field_in_yaml["solr"] == {"type": "date", "store": True}
    assert solr.solr_settings(field_in_yaml) == {"name": "stamp", "type": "date", "indexed": True, "stored": True, "multiValued": False, "docValues": True}
    assert solr.check(base, written) == []


def test_schema_xml_is_read_with_its_fields_dynamic_fields_and_copy_fields(solr, base):
    assert base.fields["res_format"]["multiValued"] is True
    assert base.fields["id"]["required"] is True
    assert base.dynamic_fields["*"]["type"] == "string"
    assert ("title", "title_ngram") in base.copy_fields
    assert {"string", "text", "date"} <= base.field_types


def test_every_attribute_of_a_schema_xml_field_is_kept_with_booleans_as_json_booleans(solr, base):
    # replace-field replaces the whole definition: indexed_ts keeps its default and omitNorms its flag
    assert base.fields["indexed_ts"]["default"] == "NOW"
    assert base.fields["indexed_ts"]["stored"] is True
    omit = [name for name, attributes in base.fields.items() if attributes.get("omitNorms") is True]
    assert omit and all(base.fields[name]["omitNorms"] is True for name in omit)
    assert all(isinstance(value, bool) for attributes in base.fields.values() for key, value in attributes.items() if key in ("multiValued", "indexed", "stored", "docValues", "required", "omitNorms"))


def solr_style(spec):
    """A field as Solr reports it: the attributes, without those that hold their default."""
    defaults = {"multiValued": False, "indexed": True, "stored": True, "docValues": False, "required": False}
    return {key: value for key, value in spec.items() if defaults.get(key, object()) != value}


@pytest.mark.parametrize("packs", PACKS, ids="+".join)
def test_a_plan_applied_to_the_core_leaves_nothing_to_plan(solr, base, generator, packs):
    fields = generator.build_schema(packs).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)
    # an older core that stores nothing: every field and dynamic field differs in stored only
    live = solr.SolrSchema(
        fields={name: {**solr_style(spec), "stored": False} for name, spec in base.fields.items()},
        dynamic_fields={name: {**solr_style(spec), "stored": False} for name, spec in base.dynamic_fields.items()},
        copy_fields=list(base.copy_fields),
        field_types=set(base.field_types),
    )
    commands, problems = solr.plan(wanted, live, unused=lambda name: True)
    assert problems == [] and commands

    for command, spec in commands:
        if command.endswith("copy-field"):
            live.copy_fields.append((spec["source"], spec["dest"]))
        else:
            group = live.dynamic_fields if "dynamic" in command else live.fields
            group[spec["name"]] = solr_style(spec)
    assert solr.plan(wanted, live, unused=lambda name: True) == ([], [])


def test_a_replace_sends_the_whole_definition_of_the_field(solr, base):
    wanted = solr.SolrSchema(fields={"indexed_ts": base.fields["indexed_ts"]}, field_types=set(base.field_types))
    live = solr.SolrSchema(fields={"indexed_ts": {"name": "indexed_ts", "type": "date", "stored": False}}, field_types=set(base.field_types))
    commands, _ = solr.plan(wanted, live)

    assert commands == [("replace-field", base.fields["indexed_ts"])]
    assert commands[0][1]["default"] == "NOW"


def test_the_status_of_a_harvest_source_is_not_indexed(solr, base):
    # ckanext-harvest indexes the JSON of the last job (up to 20 gather and 20 object errors) into "status". The
    # catch-all dynamic field would index it as one string term, and Solr rejects a term over 32766 bytes.
    assert base.dynamic_fields["*"]["indexed"] is True
    assert base.fields["status"]["indexed"] is False
    # Solr 10 rejects every value of a string field that is neither indexed nor stored, so it stays stored
    assert base.fields["status"]["stored"] is True


def test_the_sync_adds_the_status_field_to_a_core_that_only_has_the_catch_all(solr, base):
    # an existing core keeps its managed-schema, so the field reaches it through the Schema API
    live = solr.SolrSchema(fields={}, dynamic_fields={"*": dict(base.dynamic_fields["*"])}, field_types=set(base.field_types))
    wanted = solr.SolrSchema(fields={"status": dict(base.fields["status"])}, field_types=set(base.field_types))

    commands, problems = solr.plan(wanted, live)

    assert problems == []
    assert commands == [("add-field", base.fields["status"])]


# -- the difference with a running core --------------------------------------------------------------


def live_schema(solr, **fields):
    return solr.SolrSchema(fields=fields, field_types={"string", "long"})


def test_a_missing_field_is_added(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", multiValued=True)}, field_types={"string"})
    commands, problems = solr.plan(wanted, live_schema(solr))

    assert commands == [("add-field", spec("a", multiValued=True))] and problems == []


def test_a_field_that_differs_only_in_a_stored_flag_is_replaced_at_once(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", stored=True)}, field_types={"string"})
    commands, problems = solr.plan(wanted, live_schema(solr, a={**spec("a"), "stored": False}))

    assert commands == [("replace-field", spec("a", stored=True))] and problems == []


def test_a_type_change_on_a_live_field_is_a_problem_without_the_flag(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", type="long")}, field_types={"string", "long"})
    commands, problems = solr.plan(wanted, live_schema(solr, a=spec("a")))

    assert commands == []
    assert len(problems) == 1 and "field a" in problems[0] and "type string -> long" in problems[0]
    assert "full reindex" in problems[0] and "--allow-replace" in problems[0]


def test_a_type_change_on_a_live_field_is_replaced_with_the_flag(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", type="long")}, field_types={"string", "long"})
    commands, problems = solr.plan(wanted, live_schema(solr, a=spec("a")), allow_replace=True)

    assert commands == [("replace-field", spec("a", type="long"))] and problems == []


@pytest.mark.parametrize("attribute, value", [("multiValued", True), ("indexed", False), ("docValues", True)])
def test_a_change_of_the_index_structure_needs_the_flag(solr, attribute, value):
    wanted = solr.SolrSchema(fields={"a": spec("a", **{attribute: value})}, field_types={"string"})

    assert solr.plan(wanted, live_schema(solr, a=spec("a")))[0] == []
    assert solr.plan(wanted, live_schema(solr, a=spec("a")), allow_replace=True)[0] == [
        ("replace-field", spec("a", **{attribute: value}))
    ]


def test_describe_names_the_old_and_new_value_of_each_replaced_attribute(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", type="long", stored=True)}, field_types={"string", "long"})
    live = live_schema(solr, a=spec("a", stored=False))
    commands, _ = solr.plan(wanted, live, allow_replace=True)

    text = solr.describe(commands[0], live)
    assert "type string -> long" in text and "stored false -> true" in text and "full reindex needed" in text


def test_describe_of_a_stored_only_replace_does_not_ask_for_a_reindex(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", stored=True)}, field_types={"string"})
    live = live_schema(solr, a={**spec("a"), "stored": False})
    commands, _ = solr.plan(wanted, live)

    assert solr.describe(commands[0], live) == "replace-field a (stored false -> true)"


def test_sync_without_the_flag_exits_non_zero_and_applies_nothing_for_the_type_change(solr, monkeypatch, tmp_path):
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("dataset_fields:\n- field_name: a\n  validators: ignore_missing int_validator\n", encoding="utf-8")
    schema_xml = tmp_path / "schema.xml"
    schema_xml.write_text('<schema name="t"><fieldType name="string" class="x"/><fieldType name="long" class="x"/>'
                          '<field name="id" type="string" indexed="true" stored="true"/></schema>', encoding="utf-8")
    live = live_schema(solr, a=spec("a"), id=spec("id"))
    live.field_types = {"string", "long"}
    applied = []
    monkeypatch.setattr(solr, "wait_for_solr", lambda url, seconds: True)
    monkeypatch.setattr(solr, "read_live_schema", lambda url: live)
    monkeypatch.setattr(solr, "document_count", lambda url, query="*:*": 1)
    monkeypatch.setattr(solr, "apply_commands", lambda url, commands: applied.extend(commands))

    code = solr.main(["sync", "--dataset-schema", str(dataset), "--schema-xml", str(schema_xml), "--solr-url", "http://solr", "--wait", "0"])
    assert code == 2 and applied == []

    code = solr.main(["sync", "--dataset-schema", str(dataset), "--schema-xml", str(schema_xml), "--solr-url", "http://solr", "--wait", "0", "--allow-replace"])
    assert code == 0 and [command for command, _ in applied] == ["replace-field"]


def _sync_inputs(tmp_path):
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("dataset_fields:\n- field_name: a\n  validators: ignore_missing int_validator\n", encoding="utf-8")
    schema_xml = tmp_path / "schema.xml"
    schema_xml.write_text('<schema name="t"><fieldType name="string" class="x"/><fieldType name="long" class="x"/>'
                          '<field name="id" type="string" indexed="true" stored="true"/></schema>', encoding="utf-8")
    return dataset, schema_xml


def _run_sync(solr, monkeypatch, tmp_path, live, *extra):
    dataset, schema_xml = _sync_inputs(tmp_path)
    live.field_types = {"string", "long"}
    monkeypatch.setattr(solr, "wait_for_solr", lambda url, seconds: True)
    monkeypatch.setattr(solr, "read_live_schema", lambda url: live)
    monkeypatch.setattr(solr, "document_count", lambda url, query="*:*": 1)
    monkeypatch.setattr(solr, "apply_commands", lambda url, commands: None)
    return solr.main(["sync", "--dataset-schema", str(dataset), "--schema-xml", str(schema_xml),
                      "--solr-url", "http://solr", "--wait", "0", *extra])


def test_sync_does_not_say_the_core_is_in_sync_when_a_change_was_refused(solr, monkeypatch, tmp_path, capsys):
    live = live_schema(solr, a=spec("a"), id=spec("id"))

    code = _run_sync(solr, monkeypatch, tmp_path, live)

    out = capsys.readouterr()
    assert code == 2
    assert "already has the wanted schema" not in out.out
    assert "the core is not in sync" in out.out


def test_sync_says_the_core_has_the_wanted_schema_when_there_is_nothing_to_do(solr, monkeypatch, tmp_path, capsys):
    dataset, schema_xml = _sync_inputs(tmp_path)
    wanted = solr.wanted_schema(solr.parse_schema_xml(str(schema_xml)), solr._load_dataset_fields(str(dataset)))
    live = solr.SolrSchema(fields={name: dict(field) for name, field in wanted.fields.items()})

    code = _run_sync(solr, monkeypatch, tmp_path, live)

    out = capsys.readouterr()
    assert code == 0
    assert "already has the wanted schema" in out.out
    assert "not in sync" not in out.out


def test_a_field_that_is_the_same_is_left_alone(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", multiValued=True, indexed=True)}, field_types={"string"})
    live = live_schema(solr, a={**spec("a", multiValued=True), "indexed": True, "stored": True})

    assert solr.plan(wanted, live)[0] == []


def test_the_defaults_of_solr_count_when_an_attribute_is_absent(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a")}, field_types={"string"})

    assert solr.plan(wanted, live_schema(solr, a={**spec("a"), "multiValued": False, "stored": True}))[0] == []
    assert solr.plan(wanted, live_schema(solr, a={**spec("a"), "multiValued": True}))[1] != []


def test_a_field_that_only_the_core_has_is_not_removed_unless_asked_for(solr):
    wanted = solr.SolrSchema(field_types={"string"})

    assert solr.plan(wanted, live_schema(solr, old=spec("old")))[0] == []


def test_dynamic_fields_and_copy_fields_are_synced_too(solr):
    wanted = solr.SolrSchema(
        dynamic_fields={"vocab_*": spec("vocab_*", multiValued=True)},
        copy_fields=[("title", "title_ngram"), ("name", "text")],
        field_types={"string"},
    )
    live = solr.SolrSchema(dynamic_fields={"vocab_*": spec("vocab_*")}, copy_fields=[("name", "text")], field_types={"string"})
    commands, _ = solr.plan(wanted, live, allow_replace=True)

    assert commands == [
        ("replace-dynamic-field", spec("vocab_*", multiValued=True)),
        ("add-copy-field", {"source": "title", "dest": "title_ngram"}),
    ]


def test_a_field_type_the_core_lacks_is_a_problem_not_a_command(solr):
    wanted = solr.SolrSchema(fields={"a": {"name": "a", "type": "text_ngram"}}, field_types={"text_ngram"})
    commands, problems = solr.plan(wanted, live_schema(solr))

    assert commands == [] and "text_ngram" in problems[0]


def test_a_core_made_from_schema_xml_only_lacks_the_derived_fields(solr, base, generator):
    fields = generator.build_schema(["gdi_current", "healthdcat_r8"]).schema["dataset_fields"]
    wanted = solr.wanted_schema(base, fields)
    live = solr.SolrSchema(
        fields=dict(base.fields),
        dynamic_fields=dict(base.dynamic_fields),
        copy_fields=list(base.copy_fields),
        field_types=set(base.field_types),
    )
    commands, problems = solr.plan(wanted, live, unused=lambda name: True)

    assert problems == []
    assert {command for command, _ in commands} == {"add-field"}
    assert {s["name"] for _, s in commands} == {s["name"] for s in solr.derive_fields(fields, base)}


def test_the_core_is_changed_through_the_schema_api(solr, monkeypatch):
    sent = []
    monkeypatch.setattr(solr.urllib.request, "urlopen", lambda request, timeout=None: sent.append(request) or Response())
    solr.apply_commands("http://solr:8983/solr/ckan/", [("add-field", spec("a", multiValued=True))])

    assert sent[0].full_url == "http://solr:8983/solr/ckan/schema"
    assert sent[0].data == b'{"add-field": {"name": "a", "type": "string", "multiValued": true}}'


def test_a_schema_api_error_is_raised(solr, monkeypatch):
    monkeypatch.setattr(
        solr.urllib.request, "urlopen", lambda request, timeout=None: Response(b'{"errors": [{"errorMessages": ["nope"]}]}')
    )

    with pytest.raises(solr.SolrSchemaError, match="nope"):
        solr.apply_commands("http://solr", [("add-field", spec("a"))])


# -- the fields nothing describes any more -------------------------------------------------------------


def test_a_field_that_nothing_describes_is_deleted_when_asked_for(solr):
    wanted = solr.SolrSchema(fields={"kept": spec("kept")}, field_types={"string"})
    live = live_schema(solr, kept=spec("kept"), old=spec("old"))

    commands, problems = solr.plan(wanted, live, remove_leftovers=True)

    assert commands == [("delete-field", {"name": "old"})] and problems == []


def test_the_copy_fields_of_a_deleted_field_go_first(solr):
    wanted = solr.SolrSchema(fields={"kept": spec("kept")}, copy_fields=[("kept", "text")], field_types={"string"})
    live = solr.SolrSchema(
        fields={"kept": spec("kept"), "old": spec("old")},
        copy_fields=[("kept", "text"), ("old", "text"), ("kept", "old")],
        field_types={"string"},
    )

    commands, _ = solr.plan(wanted, live, remove_leftovers=True)

    assert commands == [
        ("delete-copy-field", {"source": "old", "dest": "text"}),
        ("delete-copy-field", {"source": "kept", "dest": "old"}),
        ("delete-field", {"name": "old"}),
    ]


def test_the_retired_copy_of_the_urls_into_the_free_text_is_deleted_from_an_older_core(solr):
    wanted = solr.SolrSchema(copy_fields=[("title", "title_ngram")], field_types={"string"})
    live = solr.SolrSchema(
        copy_fields=[("title", "title_ngram"), ("urls", "text"), ("operator", "text")], field_types={"string"}
    )

    commands, problems = solr.plan(wanted, live)

    # Only the retired copy goes: a copy somebody added to the core is not the sync's to delete
    assert commands == [("delete-copy-field", {"source": "urls", "dest": "text"})] and problems == []


def test_the_shipped_schema_does_not_copy_the_urls_into_the_free_text(solr, base):
    assert ("urls", "text") not in base.copy_fields
    assert ("url", "urls") in base.copy_fields


def test_the_fields_solr_keeps_for_itself_and_the_dynamic_fields_are_never_deleted(solr):
    wanted = solr.SolrSchema(field_types={"string"})
    live = solr.SolrSchema(
        fields={"_version_": spec("_version_"), "_root_": spec("_root_")},
        dynamic_fields={"old_*": spec("old_*")},
        field_types={"string"},
    )

    assert solr.plan(wanted, live, remove_leftovers=True)[0] == []


def test_the_fields_of_every_dataset_type_are_wanted_so_none_of_them_is_a_leftover(solr, base):
    dataset = [field("title"), field("keyword")]
    series = [field("series_order_field")]
    live = solr.SolrSchema(
        fields={**base.fields, "series_order_field": spec("series_order_field"), "old": spec("old")},
        field_types=set(base.field_types) | {"string"},
    )

    complete = solr.leftovers(solr.wanted_schema(base, solr.merge_fields([dataset, series])), live)
    partial = solr.leftovers(solr.wanted_schema(base, dataset), live)

    assert complete == ["old"]
    assert partial == ["old", "series_order_field"]


def test_the_first_definition_of_a_field_wins_when_the_types_share_it(solr):
    merged = solr.merge_fields([[field("a", "x")], [field("a"), field("b")], [None, {"x": 1}]])

    assert [f["field_name"] for f in merged] == ["a", "b"]
    assert merged[0]["repeating_subfields"]


def test_a_field_that_two_packs_define_differently_is_known_by_every_definition(solr, base):
    """R8 keeps the alternative title as a list of texts, Health-RI 2.1.0 as a text per language: the Solr field of
    the definition that merge_fields drops must not turn into a leftover."""
    title = [field("title")]
    list_of_texts = [field("alt", preset="multiple_text", validators="ignore_missing scheming_multiple_text")]
    text_per_language = [field("alt", preset="fluent_text")]
    live = solr.SolrSchema(
        fields={**base.fields, "alt": spec("alt", multiValued=True), "old": spec("old")},
        field_types=set(base.field_types) | {"string"},
    )

    merged_first_wins = solr.wanted_schema(base, solr.merge_fields([title, text_per_language, list_of_texts]))
    known = solr.known_schema(base, title, [text_per_language, list_of_texts])

    assert solr.leftovers(merged_first_wins, live) == ["alt", "old"]
    assert solr.leftovers(known, live) == ["old"]


def test_a_delete_is_described(solr):
    assert solr.describe(("delete-field", {"name": "old"})) == "delete-field old"


# -- the command line ----------------------------------------------------------------------------------


@pytest.fixture
def stack(solr, tmp_path, monkeypatch):
    """A CKAN ini with two dataset schemas, and a core that has one field too many; the commands sent are recorded."""
    (tmp_path / "dataset.yaml").write_text("dataset_fields:\n- field_name: keyword\n")
    (tmp_path / "series.yaml").write_text("dataset_fields:\n- field_name: series_order_field\n")
    ini = tmp_path / "ckan.ini"
    ini.write_text(
        "[app:main]\nuse = egg:ckan\nscheming.dataset_schemas = %s %s\n"
        % ((tmp_path / "dataset.yaml").as_uri(), (tmp_path / "series.yaml").as_uri())
    )
    live = solr.SolrSchema(
        fields={"keyword": spec("keyword"), "series_order_field": spec("series_order_field"), "old": spec("old")},
        field_types={"string"},
    )
    sent = []
    monkeypatch.setattr(solr, "wait_for_solr", lambda url, seconds: True)
    monkeypatch.setattr(solr, "read_live_schema", lambda url: live)
    monkeypatch.setattr(solr, "document_count", lambda url, query="*:*": 1)
    monkeypatch.setattr(solr, "apply_commands", lambda url, commands: sent.extend(commands))
    # schema.xml of the test: nothing declared, so that only the dataset schemas count
    xml = tmp_path / "schema.xml"
    xml.write_text("<schema><types><fieldType name='string'/></types></schema>")

    class Stack:
        pass

    result = Stack()
    result.ini, result.dataset, result.series, result.xml, result.sent = ini, tmp_path / "dataset.yaml", tmp_path / "series.yaml", xml, sent
    result.live = live
    return result


def sync(solr, stack, *args):
    return solr.main(["sync", "--schema-xml", str(stack.xml), "--solr-url", "http://solr/solr/ckan", *args])


def test_sync_removes_the_leftover_fields_of_the_stack_when_asked_to(solr, stack, capsys):
    code = sync(solr, stack, "--ckan-ini", str(stack.ini), "--remove-leftovers")

    out = capsys.readouterr().out
    assert code == 0
    assert stack.sent == [("delete-field", {"name": "old"})]
    assert "delete-field old" in out and "removed=1" in out


def test_sync_never_removes_a_field_without_remove_leftovers_not_even_with_the_ini(solr, stack):
    assert sync(solr, stack, "--ckan-ini", str(stack.ini)) == 0

    assert stack.sent == []


def test_sync_with_a_dry_run_applies_nothing(solr, stack, capsys):
    sync(solr, stack, "--ckan-ini", str(stack.ini), "--remove-leftovers", "--dry-run")

    assert stack.sent == []
    assert "delete-field old" in capsys.readouterr().out


def test_keep_leftovers_is_accepted_and_does_nothing_but_warn(solr, stack, capsys):
    code = sync(solr, stack, "--ckan-ini", str(stack.ini), "--keep-leftovers")

    assert code == 0 and stack.sent == []
    assert "--keep-leftovers does nothing" in capsys.readouterr().err


def test_remove_leftovers_without_the_ini_is_refused_because_the_other_schemas_would_look_like_leftovers(solr, stack, capsys):
    with pytest.raises(SystemExit):
        sync(solr, stack, "--dataset-schema", str(stack.dataset), "--remove-leftovers")

    assert stack.sent == []
    assert "--remove-leftovers needs --ckan-ini" in capsys.readouterr().err


def test_sync_with_one_schema_file_keeps_everything(solr, stack):
    assert sync(solr, stack, "--dataset-schema", str(stack.dataset)) == 0

    assert stack.sent == []


def test_the_fields_of_a_profile_that_is_only_switched_off_are_not_leftovers(solr, stack, monkeypatch):
    """The stack's ini names no pack; the registry has healthdcat_r8, which defines alternative_title and source."""
    stack.live.fields.update({"alternative_title": spec("alternative_title", multiValued=True), "source": spec("source", multiValued=True)})

    assert sync(solr, stack, "--ckan-ini", str(stack.ini), "--remove-leftovers") == 0

    assert stack.sent == [("delete-field", {"name": "old"})]


def test_sync_stops_when_a_schema_of_the_ini_cannot_be_found(solr, stack, capsys):
    stack.series.unlink()

    code = sync(solr, stack, "--ckan-ini", str(stack.ini))

    assert code == 1
    assert stack.sent == []
    assert "not found" in capsys.readouterr().err


def test_sync_stops_without_a_schema(solr, stack, capsys):
    assert sync(solr, stack) == 1
    assert "no dataset schema" in capsys.readouterr().err


def test_an_ini_without_dataset_schemas_is_an_error(solr, tmp_path):
    ini = tmp_path / "ckan.ini"
    ini.write_text("[app:main]\nuse = egg:ckan\n")

    with pytest.raises(solr.SolrSchemaError, match="scheming.dataset_schemas"):
        solr.schema_files_from_ini(ini)


def test_a_module_reference_names_a_file_inside_the_package(solr, tmp_path):
    path = solr.schema_files_from_ini(_ini_with(tmp_path, "ckanext.gdi_userportal:scheming/schemas/dataset_series_r8.yaml"))[0]

    assert path.name == "dataset_series_r8.yaml" and path.is_file()


def test_a_module_that_cannot_be_found_is_an_error(solr, tmp_path):
    with pytest.raises(solr.SolrSchemaError, match="no_such_module"):
        solr.schema_files_from_ini(_ini_with(tmp_path, "no_such_module:schemas/x.yaml"))


def _ini_with(tmp_path, value):
    ini = tmp_path / "ckan.ini"
    ini.write_text("[app:main]\nscheming.dataset_schemas = %s\n" % value)
    return ini


def test_a_copy_field_that_schema_xml_still_declares_is_added_again_after_its_source_is_deleted(solr):
    """A field made explicit before a dynamic field covered it: the copy field must survive, with the dynamic field as source."""
    wanted = solr.SolrSchema(
        fields={"ngram": spec("ngram")},
        dynamic_fields={"vocab_*": spec("vocab_*")},
        copy_fields=[("vocab_x", "ngram")],
        field_types={"string"},
    )
    live = solr.SolrSchema(
        fields={"ngram": spec("ngram"), "vocab_x": spec("vocab_x")},
        dynamic_fields={"vocab_*": spec("vocab_*")},
        copy_fields=[("vocab_x", "ngram")],
        field_types={"string"},
    )

    commands, _ = solr.plan(wanted, live, remove_leftovers=True)

    assert commands == [
        ("delete-copy-field", {"source": "vocab_x", "dest": "ngram"}),
        ("delete-field", {"name": "vocab_x"}),
        ("add-copy-field", {"source": "vocab_x", "dest": "ngram"}),
    ]


# -- a failing Solr: the wait window and the Schema API ------------------------------------------------

OK = b'{"responseHeader": {"status": 0}}'


def http_error(solr, code, body=b""):
    return solr.urllib.error.HTTPError("http://solr/ckan/schema", code, "reason %d" % code, {}, io.BytesIO(body))


def scripted(solr, monkeypatch, answers):
    """A urlopen that answers each request in turn: bytes are a body, an exception is raised. Returns the requests."""
    sent = []

    def opener(request, timeout=None):
        sent.append(request)
        answer = answers[len(sent) - 1]
        if isinstance(answer, BaseException):
            raise answer
        return Response(answer)

    monkeypatch.setattr(solr.urllib.request, "urlopen", opener)
    return sent


def fake_clock(solr, monkeypatch, instants):
    """The clock of wait_for_solr: monotonic reads the given instants, sleep records the pauses."""
    slept = []
    values = iter(instants)
    monkeypatch.setattr(solr, "time", SimpleNamespace(monotonic=lambda: next(values), sleep=slept.append))
    return slept


THREE = [("add-field", spec("a")), ("add-field", spec("b")), ("add-field", spec("c"))]


def test_all_commands_go_in_one_request_in_order_with_the_repeated_key(solr, monkeypatch):
    sent = scripted(solr, monkeypatch, [OK])

    solr.apply_commands("http://solr/ckan", THREE + [("add-copy-field", {"source": "a", "dest": "text"})])

    assert len(sent) == 1 and sent[0].full_url == "http://solr/ckan/schema"
    body = sent[0].data.decode()
    assert [body.index('"name": "%s"' % name) for name in "abc"] == sorted(body.index('"name": "%s"' % name) for name in "abc")
    assert body.count('"add-field"') == 3 and body.index('"add-copy-field"') > body.index('"name": "c"')
    pairs = json.loads(body, object_pairs_hook=lambda pairs: pairs)
    assert [key for key, _ in pairs] == ["add-field", "add-field", "add-field", "add-copy-field"]


def test_a_400_is_a_conflict_that_says_none_was_applied_and_gives_the_reason_of_solr(solr, monkeypatch):
    body = b'{"responseHeader": {"status": 400}, "error": {"msg": "Field \'b\' already exists.", "code": 400}}'
    sent = scripted(solr, monkeypatch, [http_error(solr, 400, body)])

    with pytest.raises(solr.SolrConflict, match="none of the 3 commands was applied") as caught:
        solr.apply_commands("http://solr/ckan", THREE)

    assert len(sent) == 1
    assert "Field 'b' already exists." in str(caught.value) and "add-field a, add-field b, add-field c" in str(caught.value)
    assert isinstance(caught.value.__cause__.__cause__, solr.urllib.error.HTTPError)


def test_the_reason_of_solr_is_not_cut_at_300_characters(solr, monkeypatch):
    long_reason = "x" * 1500
    scripted(solr, monkeypatch, [http_error(solr, 400, json.dumps({"error": {"msg": long_reason}}).encode())])

    with pytest.raises(solr.SolrSchemaError) as caught:
        solr.apply_commands("http://solr/ckan", THREE[:1])

    assert long_reason in str(caught.value)


@pytest.mark.parametrize("answer", [500, 503])
def test_a_5xx_is_unavailable_not_a_conflict(solr, monkeypatch, answer):
    scripted(solr, monkeypatch, [http_error(solr, answer, b"reloading")])

    with pytest.raises(solr.SolrUnavailable):
        solr.apply_commands("http://solr/ckan", THREE[:1])


def test_a_connection_error_is_unavailable_and_chains_the_cause(solr, monkeypatch):
    refused = solr.urllib.error.URLError("connection refused")
    scripted(solr, monkeypatch, [refused])

    with pytest.raises(solr.SolrUnavailable, match="connection refused") as caught:
        solr.apply_commands("http://solr/ckan", THREE)

    assert caught.value.__cause__.__cause__ is refused


def test_a_non_json_200_is_a_sync_error_not_a_traceback(solr, monkeypatch):
    scripted(solr, monkeypatch, [b"<html>proxy page</html>"])

    with pytest.raises(solr.SolrSchemaError, match="not JSON") as caught:
        solr.apply_commands("http://solr/ckan", THREE[:1])

    assert "none of the 1 commands was applied" in str(caught.value)


def test_wait_for_solr_fails_fast_on_a_404_and_names_the_status(solr, monkeypatch):
    sent = scripted(solr, monkeypatch, [http_error(solr, 404)])
    slept = fake_clock(solr, monkeypatch, [0])

    with pytest.raises(solr.SolrSchemaError, match="404"):
        solr.wait_for_solr("http://solr/wrong", 60)

    assert len(sent) == 1 and slept == []


@pytest.mark.parametrize("code", [401, 403])
def test_wait_for_solr_does_not_retry_a_refused_request(solr, monkeypatch, code):
    sent = scripted(solr, monkeypatch, [http_error(solr, code)] * 3)
    fake_clock(solr, monkeypatch, [0])

    with pytest.raises(solr.SolrSchemaError, match=str(code)):
        solr.wait_for_solr("http://solr/ckan", 60)

    assert len(sent) == 1


def test_wait_for_solr_retries_a_5xx_and_connection_errors_until_the_core_answers(solr, monkeypatch):
    sent = scripted(solr, monkeypatch, [http_error(solr, 500), solr.urllib.error.URLError("refused"), OK])
    slept = fake_clock(solr, monkeypatch, [0, 1, 2])

    assert solr.wait_for_solr("http://solr/ckan", 60) is None
    assert len(sent) == 3 and len(slept) == 2


def test_wait_for_solr_reports_the_last_error_when_the_window_closes(solr, monkeypatch):
    scripted(solr, monkeypatch, [http_error(solr, 500)])
    fake_clock(solr, monkeypatch, [0, 0])

    with pytest.raises(solr.SolrSchemaError, match="does not answer.*500"):
        solr.wait_for_solr("http://solr/ckan", 0)


def test_a_takeover_is_described_with_the_dynamic_field_and_what_changes(solr):
    live = solr.SolrSchema(
        dynamic_fields={"*": {"name": "*", "type": "string", "indexed": True, "stored": False}},
        field_types={"string", "boolean"},
    )
    changing = ("add-field", {"name": "t", "type": "boolean", "indexed": True, "stored": False})
    same = ("add-field", {"name": "s", "type": "string", "indexed": True, "stored": False})

    assert solr.describe(changing, live) == (
        "add-field t (takes over from the dynamic field *: type string -> boolean; full reindex needed)"
    )
    assert solr.describe(same, live) == "add-field s (takes over from the dynamic field *)"


def test_a_field_that_the_catch_all_indexes_is_refused_when_documents_hold_it_and_added_when_none_does(solr):
    live = solr.SolrSchema(
        dynamic_fields={"*": {"name": "*", "type": "string", "indexed": True, "stored": False}},
        field_types={"string", "boolean"},
    )
    wanted = solr.SolrSchema(fields={"t": spec("t", type="boolean")}, field_types={"string", "boolean"})
    wanted.fields["t"]["type"] = "boolean"

    refused, problems = solr.plan(wanted, live, unused=lambda name: False)
    added, none = solr.plan(wanted, live, unused=lambda name: True)

    assert refused == [] and len(problems) == 1 and problems[0].severity == solr.EXIT_REFUSED
    assert [command for command, _ in added] == ["add-field"] and none == []
    assert solr.plan(wanted, live, allow_replace=True)[0] == added


def test_a_longer_dynamic_field_serves_a_name_before_the_catch_all(solr):
    patterns = {"*": spec("*"), "vocab_*": spec("vocab_*"), "*_ts": spec("*_ts")}

    assert solr.serving_dynamic_field("vocab_theme", patterns) == "vocab_*"
    assert solr.serving_dynamic_field("indexed_ts", patterns) == "*_ts"
    assert solr.serving_dynamic_field("anything", patterns) == "*"
    assert solr.serving_dynamic_field("anything", {"vocab_*": spec("vocab_*")}) is None


def test_a_single_valued_field_that_must_hold_a_list_is_a_problem_that_breaks_indexing(solr):
    wanted = solr.SolrSchema(fields={"a": spec("a", multiValued=True)}, field_types={"string"})
    live = live_schema(solr, a=spec("a"))

    problems = solr.plan(wanted, live)[1]

    assert len(problems) == 1 and problems[0].severity == solr.EXIT_BREAKS


def test_a_missing_field_type_is_a_problem_that_breaks_indexing(solr):
    wanted = solr.SolrSchema(fields={"a": {"name": "a", "type": "text_ngram"}}, field_types={"text_ngram"})

    assert solr.plan(wanted, live_schema(solr))[1][0].severity == solr.EXIT_BREAKS


def test_a_field_that_stops_being_indexed_is_added_over_the_catch_all_without_a_reindex(solr):
    """status of a harvest source: declared not indexed so that a long value stays out of the index. Solr takes that
    on a core that holds the field, without a reload."""
    live = solr.SolrSchema(
        dynamic_fields={"*": {"name": "*", "type": "string", "indexed": True, "stored": False}},
        field_types={"string"},
    )
    wanted = solr.SolrSchema(fields={"status": spec("status", indexed=False, stored=True)}, field_types={"string"})

    commands, problems = solr.plan(wanted, live, unused=lambda name: False)

    assert problems == [] and [command for command, _ in commands] == ["add-field"]
    assert not solr._reindex_needed(commands[0], live)
    assert "full reindex" not in solr.describe(commands[0], live)


def test_a_searched_field_is_derived_as_a_tokenised_multi_valued_text_field(solr, base):
    keywords = {"field_name": "keywords", "preset": "multiple_text", "solr": {"search": True}}
    publisher = field("publisher", "name", solr={"flatten": ["name"], "search": ["name"]})

    derived = {spec["name"]: spec for spec in solr.derive_fields([keywords, publisher], base)}

    for name in ("search_keywords", "search_publisher"):
        assert derived[name]["type"] == "text"
        assert derived[name]["multiValued"] is True
        assert derived[name]["indexed"] is True
        assert derived[name]["stored"] is False
    assert "search_other" not in derived


def test_a_field_without_the_search_mark_gets_no_search_field(solr, base):
    plain = {"field_name": "keywords", "preset": "multiple_text"}

    assert not [name for name in (s["name"] for s in solr.derive_fields([plain], base)) if name.startswith("search_")]


def test_a_search_field_that_schema_xml_declares_single_valued_is_reported(solr, base):
    single = solr.SolrSchema(
        fields={**base.fields, "search_keywords": spec("search_keywords", type="text", multiValued=False)},
        field_types=set(base.field_types),
    )
    keywords = {"field_name": "keywords", "preset": "multiple_text", "solr": {"search": True}}

    assert any("search_keywords" in problem for problem in solr.check(single, [keywords]))
