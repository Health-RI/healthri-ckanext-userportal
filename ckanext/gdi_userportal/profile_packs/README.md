<!--
SPDX-FileCopyrightText: 2026 Stichting Health-RI

SPDX-License-Identifier: Apache-2.0
-->

# Metadata profile packs

One CKAN deployment can load several metadata profiles ("packs"). They are chosen at container start with
`GDI_METADATA_PROFILES`, `GDI_METADATA_MAIN_PROFILE` and `GDI_METADATA_FORM_LANGUAGES`; the variables and examples are
in `docs/metadata-profiles.md` of `healthri-ckan-docker`.

ckanext-scheming cannot compose schemas at runtime, so the generator merges the schema fragments of the enabled packs
into one scheming `dataset` schema before CKAN starts. An unknown pack, a duplicate name, a main profile that is not
enabled, and an undeclared conflict stop the container from starting.

## Packs

| Pack | Metadata model | RDF profile chain |
|---|---|---|
| `gdi_current` | The portal's original model | `fairdatapoint_dcat_ap euro_dcat_ap_nl` |
| `healthdcat_r8` | HealthDCAT-AP Release 8 | `euro_health_dcat_ap_r8` |
| `health_ri_v2_1` | Health-RI metadata model 2.1.0 | `health_ri_v2_1` |

`healthdcat_r8` shares the neutral fields of `gdi_current` and adds `alternative_title`, `related_resource`, `source`,
`has_structured_data`, `variables`, `custodian` and `hdab_coordinator`. `dataset_status` and `trusted_data_holder` stay
`gdi_current` only, because R8 has no such property. `related_resource` and `source` reuse the key of the free extras
that exist today, so saved values become field values in place.

Both packs can be enabled together; "Supported modes" below says what that gives and what it does not. The fields that
the two packs define differently are declared with `redefines`, and the pack listed first decides which definition is
used (see "Merging").

The one shared field with more than R8 needs is the contact point of a dataset. R8's `vcard:Kind` shape caps
`vcard:hasEmail` and `vcard:hasURL` at one each, but is not closed and says nothing against a name or an identifier. A
narrower R8 field would only drop what a source sends, so the R8 pack uses the same `contact` field as `gdi_current`
(the fragment `dcat_ap_a`): name, translated name, identifier, e-mail and every contact page. A source that gives a
contact point several contact pages can therefore export a `vcard:Kind` that R8's SHACL shapes reject. The contact of a
dataset series and of a data service keep the narrow R8 shape.

### Supported modes

Both packs share **one** `dataset` type and one generated schema, so a field that both define has one shape, the one
of the pack listed first. That gives three modes that work:

| Mode | `GDI_METADATA_PROFILES` | What you get |
|---|---|---|
| gdi_current only | `gdi_current` (also when unset) | The portal's model, unchanged. |
| R8 only | `healthdcat_r8` | The R8 model for every dataset. Only for a deployment without `gdi_current` data: a stored `gdi_current` dataset does not validate against the R8 shapes. |
| gdi_current first, R8 added | `gdi_current healthdcat_r8` | Existing datasets keep their shapes. R8 contributes the 9 fields only it defines (`alternative_title`, `checksum` and `has_policy` of a distribution, `custodian`, `has_structured_data`, `hdab_coordinator`, `related_resource`, `source`, `variables`). |

In the third mode an R8 source is stored in the **`gdi_current` shape** for the 15 fields both packs define differently
(on the dataset `creator`, `publisher`, `hdab`, `in_series`, `spatial_coverage`, `qualified_attribution`,
`qualified_relation`, `was_generated_by`, `url` and `dcat_type`; on a distribution `access_services`, `access_url`,
`download_url`, `availability` and `rights`). A value that has no place in that shape is dropped on import, with a
warning where the harvester knows it. So "both" does **not** give an R8 source its full R8 model, and changing the
order of the list changes how every source is stored: after `healthdcat_r8 gdi_current` the `gdi_current` sources lose
the subfields R8 does not have, so do not reorder a deployment that holds data.

What else follows the main profile, not the profile of the source: the export (`/dataset/<id>.ttl`, `catalog.ttl`,
the DCAT endpoints) and the series schema. A deployment that needs the full R8 model for some datasets and the
`gdi_current` model for others needs separate dataset types; that is not built.

## What R8 changes

The R8 pack holds the properties of the R8 model and nothing else. What only `gdi_current` has stays in `gdi_current`:
the HealthDCAT-AP publisher note and type (on the dataset and on the agents), the license of the dataset, the retention
period of a distribution, the identifier and country of an agent, and the extra subfields of the activity and of a data
service. R8 types an agent with `dct:type` (the `type` subfield) and writes the description of a publisher as
`dct:description`. That subfield keeps the key `publisher_note`, because field names are the same in every profile, and
it is labelled "Description" in R8. In R8 the email and the contact page of a health agent belong to its contact point,
so the subfield `url` is labelled "Contact page".

**Fields R8 defines differently.** R8 defines `spatial_coverage`, `publisher`, `creator`,
`qualified_attribution`, `was_generated_by`, `hdab`, `qualified_relation` and the resource field `access_services`
differently (the contact point of a dataset is the same field in both packs, see above):

- `spatial_coverage`: a location that is an IRI with a geometry, a bounding box and a centroid (no label). It is
  called "Geographical coverage", and `spatial_resolution_in_meters` is called "Spatial resolution" (the IRI keeps the
  unit).
- `publisher`, `creator`, `hdab`, `was_generated_by`: plain agents with a name and a type. The health agents of a
  dataset add the `cv:ContactPoint`, whose email, contact page and telephone are lists because R8 allows `0..n` of each,
  with the opening hours. The publisher has a description.
- `qualified_attribution`: an activity with a label and a type.
- `qualified_relation`: a relationship with one or more relations and roles.
- `access_services`: the properties of `dcat:DataService` only.
- The retention period: at most one.
- A distribution carries the names R8 gives its properties: title, compression format, packaging format, byte size,
  licence and linked schemas. The labels differ from `gdi_current`, so these resource fields are redefined too.
- The checksum is an entity, as in R8 (`checksum` with an `algorithm`, one of the SPDX members, and a lower case
  hexadecimal `checksum_value`, checked by the validator `gdi_hex_binary`). `gdi_current` has the two plain fields
  `hash` and `hash_algorithm`. Each pack has its own fragment: `r8_checksum` and `gdi_resource_checksum`.
- The availability is one concept of the EU planned-availability vocabulary (a choice). `gdi_current` takes free text.

The pack declares these with `redefines`. With `gdi_current` listed first, the fields keep their `gdi_current`
subfields, and a parsed value for a subfield that is missing is dropped. A value for a subfield that holds one value
keeps the first, with a warning, so the dataset stays valid. List `healthdcat_r8` first to get the R8 versions, but only in a deployment without `gdi_current` data (see "Supported modes"). The main
profile is set apart from the order, so this does not change which mapping an export uses by default.

**Multiple values.** R8 allows several values where `gdi_current` holds one. In the R8 pack these are lists: the
relations and roles of `qualified_relation`, the roles of `qualified_attribution`, the landing page (`url`) and the type
(`dcat_type`) of a dataset, and the access URL (`access_url`) and download URL (`download_url`) of a distribution. The
rights of a distribution are a list of statements, each with an optional IRI and a label per language (`rights` with
the subfields `uri` and `label_translated`; the pack removes the `fluent_markdown` preset of `gdi_current` with a `null`
in its `overrides`). The title, description and endpoint description of a data service (`access_services`) hold a text
per language in the R8 pack (`fluent_text`; the subfield values are language maps).

Consumers that read one value of each (the Discovery Service) have to handle lists before an R8-first deployment
serves them; see "Known limits" in `docs/metadata-profiles.md` of `healthri-ckan-docker`.

The identifier stays single-valued. The RDF profile of `healthdcat_r8` (in ckanext-dcat) keeps the first value and logs
a warning when it drops others. The Solr field of `url` holds one value (`multiple: false` in the `solr` key, because CKAN
defines `url` as one value); the Solr field of `dcat_type` is multi valued in every profile, so its filter does not change with
the mode. See "Solr schema".

The R8 variants of the agent snippets and of `access_services` are copies. The tests in `test_healthdcat_r8_pack.py`
check that each equals the `gdi_current` one plus what R8 adds and minus what it leaves out.

## What the Health-RI model 2.1.0 changes

`health_ri_v2_1` is the [Health-RI metadata model 2.1.0](https://github.com/Health-RI/health-ri-metadata/tree/v2.1.0).
It has its own RDF profile (`health_ri_v2_1` in ckanext-dcat, built on the HealthDCAT-AP profile and the shared health
mixin, not on the R8 profile) and its own pack, and it holds the properties of the model and nothing else. What only
`gdi_current` has is left out: the licence of the dataset, the trusted data holder, the health data access body, the
publisher note and type of the dataset, the spatial resolution and the health category.

**What the model adds** (fragment `hri_additions`):

- `has_topic` (`edam:has_topic`, the domain of the data) and `measurement_technique` (`schema:measurementTechnique`):
  lists of IRIs. The nine EDAM topics and the 27 techniques of the model's value lists are offered as suggestions in the
  form (`form_snippet: multiple_text_suggestions.html`, a `<datalist>` of the field's `choices`). **The lists are
  open**: any IRI is accepted and stored, also from a harvest, as the model's own SHACL shapes accept any IRI. Migration
  `009_health_ri_value_list_translations` seeds the English labels of the 36 terms (the model gives no Dutch).
- `health_condition_of_interest` and `anatomical_location_covered`: lists of IRIs, translated by the term translations.
- `alternative_title`: a text per language (`fluent_text`).
- `provenance`: a list of statements, each a `dct:ProvenanceStatement` with a label per language.
- `alternate_identifier`: an `adms:Identifier` with a notation and a schema agency, on the dataset and on a data service.
- `was_generated_by`: 0..* activities, each with a list of types (`hri_activity`).
- `source` and `variables` are shared with R8 (`health_shared_additions`).

**Fields the pack defines differently** (`redefines` in the manifest): `alternative_title`, `provenance`,
`alternate_identifier`, `url` and `dcat_type` (lists), `qualified_relation`, `was_generated_by`, `retention_period`
(at most one), the `rights` of a distribution (the IRI of a statement) and `access_services` (a title and a description
per language and the identifier above). With several packs enabled the pack listed first decides, as for R8.

**The RDF wire format** is the model's, which differs from the HealthDCAT-AP profile in places: the note and the type of
an agent are `healthdcatap:publishernote` and `healthdcatap:publishertype` (lower case), an agent is a `foaf:Agent` with
`foaf:mbox` and `foaf:homepage`, `hasVariables` points to an IRI, identifiers are literals, `adms:sample` is an IRI, the
dates are `xsd:dateTime` with a time zone (a date without a time is midnight UTC), and the quality annotations are
written as `dqv:QualityCertificate`. The tests in `ckanext-dcat` (`tests/profiles/health_ri_v2_1`) cover these.

**Conformance** is generated from the model's SHACL shapes, not written by hand (see "Conformance"). The model has no
access layers, so the same properties are mandatory in each layer.

**Verified** by parsing the model's `tests/testdata/knownGood.ttl` (two datasets and two dataset series), harvesting it
with a `dcat_rdf` source (all fields stored, `in_series` linked through the series mapping), and exporting the stored
datasets and series again with `?profiles=health_ri_v2_1`: the export validates against `HRI-Datamodel-shapes.ttl` with
pyshacl. Two limits: a `dcat:DataService` that no distribution refers to is not imported (the parser reaches a service
through `dcat:accessService`), and `alternate_identifier` is no longer a facet key of the dataset, because it is an
entity.

## Layout

```
profile_packs/
  generator.py             stdlib + PyYAML only; runs before prerun.py, and on the host in tests
  packs/<name>.yaml        manifest
  fragments/<name>.yaml    partial schema
  snippets/<name>.yaml     YAML reused by several fragments
  conformance/             mandatory properties per pack (see "Conformance")
  conformance.py           conformance of records, computed on demand
  conformance_build.py     generates conformance/healthdcat_r8.json
  conformance_build_health_ri.py  generates conformance/health_ri_v2_1.json
  prune.py                 the extras of retired profiles (see "Pruning")
  schema_fields.py         reads the dataset schema for the indexing and the API
  solr_schema.py           derives and syncs the Solr fields
```

### Pack manifest

```yaml
name: gdi_current          # must equal the file name
fragments: [core, ...]     # the schema; order matters (see "Merging")
rdf_profiles: [a, b]       # ckan.rdf.profiles entry points, in order
redefines: []              # "<section>.<field_name>" this pack defines differently from another pack
conformance: conformance/<name>.json   # optional: mandatory properties per access layer (generated)
keep_extras: []            # optional: dataset fields that stay when this pack is retired (see "Pruning")
series_schema: pkg:path/to/series.yaml # optional: the static scheming schema of the dataset series
overrides:                 # optional: keys that replace those of a field this pack defines, for this pack only
  dataset_fields.retention_period: {repeating_once: true}
field_order: fragments     # optional: fragments (the default) or alphabetical, see below
```

`overrides` is for a label or a cardinality that differs, so that a shared fragment does not need a copy. A key set to
`null` is removed from the field, which is how a pack replaces a preset with subfields of its own. The overridden field
still needs a `redefines` entry when another pack defines it too.

**Field order.** `field_order: alphabetical` orders the `dataset_fields` and the `resource_fields` of the generated schema
by label (a label per language is read in English, ignoring case), with the title and the description first
(`title_translated`, `notes_translated`, `name_translated`, `description_translated`). This is the order of the edit form
and of the display of a dataset and of a distribution. Without it the order is that of the fragments. With several packs
enabled the pack listed first decides. Both `healthdcat_r8` and `gdi_current` are alphabetical. The static series schemas,
`dataset_series_r8.yaml` and `dataset_series_multilingual.yaml`, are kept in the same order by hand, and a test checks
them. The subfields of a field keep their own order, which follows the model, except those of a data service
(`access_services`): they are in alphabetical order with title and description first, kept by hand in
`r8_access_services.yaml` and `health_access_services.yaml`, and checked by a test.
`scheming/schemas/dataset_multilingual.yaml` keeps the original field order. The acceptance test compares it with
`gdi_current` field by field, by name.

**Dataset series.** A series is not generated from fragments. Each pack that has a model for it ships a static schema
and names it with `series_schema`. With several packs enabled the one listed first decides, as for the redefined fields;
a pack without one is skipped. `gdi_current` keeps `dataset_series_multilingual.yaml`. `healthdcat_r8` has
`dataset_series_r8.yaml`, with the properties of `dcat:DatasetSeries` only: no ordering of the members (`series_order_*`,
which only drive the previous and next links of the series extension), no publisher fields of `gdi_current`, and one
contact page. The prune command does not look at series fields.

**Display keys.** Scheming passes keys it does not know through, and the display templates of this
extension use some on a subfield: `display_group` shows the subfields with the same value together
under that heading (the contact point of an agent: the email and URL in `gdi_current`, more in R8); `display_replaces: <subfield>` makes the
subfield take the row of that other one when it has a value, under its `display_label` (one or more
names per language replace the single name). A field with `repeating_once` is shown without a number,
and nested lists (variables, tables, columns) are indented.

**Hiding.** Datasets that follow a metadata profile that is not enabled are hidden (`profile_visibility.py`);
see "Datasets of a profile that is not enabled" in `docs/metadata-profiles.md` of `healthri-ckan-docker`.
The profile of a dataset is the one the harvester recorded on it at import, the extra `metadata_profile`
(ckanext-dcat writes it for every dataset and series it harvests, from the `metadata_profile` of the source, else the
main profile). A dataset without that extra, because it was harvested before it existed, follows the profile its
source names *now*, so giving such a source a profile moves its datasets to that profile; a dataset that records one
keeps it until the source is harvested again. A dataset no harvest source created, and one that follows the main
profile, is never hidden. The hide covers the search (and so every count), `package_list`, `package_autocomplete`,
`package_show`, `resource_show` and the resource views. It is a **display filter, not access control**: a call that
skips authorisation (code, the indexer) sees everything, and so does a **sysadmin**, in the search and on the page.
With `limit`, a page of `package_list` holds fewer names than the limit when some of its datasets are hidden.

**Empty properties.** A dataset page and a distribution page list what has a value. With the option
`ckanext.gdi_userportal.show_empty_properties = true` (the environment variable
`CKANEXT__GDI_USERPORTAL__SHOW_EMPTY_PROPERTIES=true`) they list every property the schema defines, with
a dash for those without a value, to see what the schema, the edit form and a harvest can hold. It is
off by default. The generated schema holds the fields of every enabled profile, so a dataset gets a dash
only for the fields of the profile of its harvest source (`conformance_service.empty_property_scope`, from
the fields each pack defines); a dataset no source says anything about gets all of them, and a field with a
value is always shown.

**Language fallback.** The edit form stores an empty value for a form language left blank
(`{"en": "Title", "nl": ""}`), and scheming and CKAN only fall back to another language when the key
is missing. `after_dataset_show` (`languages.py`) therefore drops the empty languages of the fluent
fields of a dataset, its resources and their nested subfields from what `package_show` returns, so a
page in Dutch shows the English title, description, keywords, population coverage and version notes
when there is no Dutch one. The stored value is unchanged, the edit form still offers every language,
and an empty core field (`title`, `notes`) takes the first language that has a value.

**Fragment**: header keys (`scheming_version`, `form_languages`, ...), `dataset_fields` and
`resource_fields`. Reuse a block with `!snippet <name>`; YAML anchors cannot span files.

## Merging

- Field order is the first occurrence along the enabled packs and their fragments, because it is the form order. A
  fragment is therefore a *contiguous* slice of the form, not a topic: a field that belongs to another profile and sits
  between two shared fields lives in a fragment of its own.
- A field defined identically by several packs is merged.
- A field defined differently needs a `redefines` entry in one of the packs defining it. The earlier pack in
  `GDI_METADATA_PROFILES` wins, and the resolution is logged and written to `provenance.json`.
- A field defined differently and not declared fails the build, naming the field, the packs and the keys that differ.
- `provenance.json` records which enabled packs define each field.

## Conformance

`conformance.py` (standard library only) says which enabled packs a dataset satisfies at its access layer (`evaluate`),
and which a distribution or a dataset series satisfies (`evaluate_class`, no layer). `conformance_service.py` wraps both
for:

- the API action `gdi_metadata_profile_conformance`, the sysadmin report action
  `gdi_metadata_profile_conformance_report`, and the `profiles conformance` command;
- the page helpers `h.gdi_profile_conformance` (dataset and series pages, `package/read.html`, and the lists,
  `snippets/package_item.html`) and `h.gdi_resource_conformance` (the distribution list,
  `package/snippets/resource_item.html`, and the distribution page);
- the harvest-log warning of ckanext-fairdatapoint, which calls the action.

Conformance is computed from the mandatory properties of each enabled profile, on every call. It is reported and never
enforced: nothing is stored, nothing is blocked, and the Solr schema and the index are not involved. A pack with no
`conformance` file has no mandatory properties.

A record is checked against the profile it comes from: the `metadata_profile` of its harvest source, the main profile
when the source names none, or every enabled profile when no source created it (`applicable_profiles`; the source lookup
is `profile_visibility.source_profiles`). A sample (`adms:sample`) and an analytics distribution
(`healthdcatap:analytics`) are stored as resources and are distributions: they are checked like any other and labelled by
`resource_kind`.

The report (`gdi_metadata_profile_conformance_report`, sysadmins only) scans the whole search in pages of
500 without facets, so it is a heavy call. The action lists at most `max_items` items per profile and
class (default 1000); a section that lost some is marked `truncated`, and so is the report, while the
counts stay the totals. `profiles conformance` lists every item and calls the same code without the cap.
A record that no selected profile applies to is counted under `skipped`, not as checked. When a
conformance cannot be computed (a broken pack or configuration, a failing lookup) the page shows
"Conformance unavailable" and every failure is logged at WARNING with the id of the record and the traceback; it
is not hidden. The tests set `conformance_service.STRICT`, which raises the failure again, so a bug fails a test.

The file of `healthdcat_r8` is **generated** from R8's cardinality rules and is never edited by hand:

```
conformance/healthdcat_r8_fields.yaml     R8 property label -> the CKAN fields that carry it (hand-written),
                                          and `classes`: what the SHACL shapes make mandatory on a
                                          distribution (access URL, applicable legislation) and a dataset
                                          series (applicable legislation, description, title)
conformance/healthdcat_r8.json            generated: the properties that are Mandatory per layer, and `classes`
```

R8's cardinality rules cover the dataset only. The distribution and series rules are the properties with a
minimum cardinality of 1 in the class tables of the R8 specification, which two layers of SHACL shapes give
together: R8's own `:Distribution_Shape` and `:DatasetSeries_Shape` require only the applicable legislation, and
the DCAT-AP 3.0.0 shapes that R8 extends require the access URL of a distribution and the title and description of
a series. They are identical in the public, restricted and non-public shapes, so they have no layer. The build
copies them as they are. The DCAT-AP shapes also warn about a series that no dataset refers to; that is only
recommended, so it is not a rule.

```
python3 profile_packs/conformance_build.py --rules path/to/healthdcat-cardinality-rules.json [--check]
```

The build fails when a mandatory property has no fields in the mapping, a mapped property is not mandatory in any
layer, or a rule contradicts itself. `--check` exits 1 when the committed file is out of date. The host test
`test_the_committed_file_is_what_the_real_rules_produce` does the same when `HEALTHDCAT_RULES_JSON` points at the rules
file. The generated file records the SHA-256 of the rules it came from.

The file of `health_ri_v2_1` is generated the same way, from the model's SHACL shapes (the properties with a minimum
cardinality of 1 on the dataset, the distribution and the dataset series), with its own builder:

```
conformance/health_ri_v2_1_fields.yaml   SHACL path -> the CKAN fields that carry it (hand-written)
conformance/health_ri_v2_1.json          generated, with the SHA-256 of the shapes it came from
python3 -m ckanext.gdi_userportal.profile_packs.conformance_build_health_ri --shapes path/to/HRI-Datamodel-shapes.ttl [--check]
```

The Health-RI rules also cover the nodes inside a record (`nested` in the fields file): agents, contact points, other
identifiers, provenance, qualified relations and attributions, checksums, access services and variables. Each entry
that is there is checked, and a missing property is named with its place (`creator 2: email`). The generator fails when
the shapes link a node with required properties that the fields file does not name. The model has no access layers, so
the properties are checked without access rights too, which are then listed as missing. The R8 rules have no `nested`.

The build needs rdflib and fails when a required property has no fields in the mapping or a mapped property is not
required. `--check` exits 1 when the committed file is out of date. The host test
`test_the_committed_file_is_what_the_shapes_produce` does the same when `HEALTH_RI_SHAPES_TTL` points at the shapes.

## Pruning

`generator.retired_fields(enabled)` lists the fields that only packs outside `enabled` define. The command
`ckan gdi-userportal profiles prune` uses it to find the extras to remove; see `prune.py`. It is a dry run unless
`--delete` is given, and it never removes a value that an enabled profile defines or shares: a field a pack lists under
`keep_extras` is never retired either. Use `keep_extras` for a field whose key the shared RDF code also keeps as a free
extra in every profile (`related_resource` and `source` in `healthdcat_r8`).

Resource fields of retired profiles are not pruned by this command.

`--delete` leaves two things alone. A dataset that follows a retired profile (the one recorded on it, else its
source's) is **hidden, not retired** (see "Hiding"): enabling the profile again brings it back, so its extras are only
reported ("Kept, not pruned"), whatever `GDI_METADATA_PROFILES` says at that moment. And what it deletes it records: `metadata_modified` of
the dataset is set, because the extras are part of the API output and a consumer that syncs on the modification time
must notice. The search index is rebuilt for those datasets. What the command covers that a reharvest does not: a
reharvest under an enabled profile also drops these extras (`package_update` replaces the whole set), but only for a
dataset it updates (ckanext-harvest skips one whose `metadata_modified` is not newer), and not for a dataset made by
hand, a deleted dataset or one of a source that no longer exists.

## Solr schema

`solr/schema.xml` is written by hand. It holds what the dataset schema cannot say: the field types and their analyzers,
CKAN's own fields (`id`, `name`, `title`, `res_*`, ...), the fields the plugin computes while indexing (temporal ranges,
`permission_labels`) and the `copyField` rules. **The dataset fields are not in it.** `solr_schema.py` makes a Solr field
of every dataset field, so a new field in a pack needs nothing in Solr.

Solr gives a field it does not know the catch-all `*` (not stored, **single valued**), so a profile field with several
values would fail the import ("multiple values encountered for non multiValued field"). `sync` closes that gap.

- `derive_fields` makes a Solr field of every dataset field, and of every field flattened from a repeating field
  (`solr: {flatten}`, below). The defaults mean that most fields say nothing:

  | key | default | when to say it with a `solr` key |
  |---|---|---|
  | `type` | `string`; `long` for `int_validator`, `boolean` for `boolean_validator` | a date: `type: date` (a partial date such as `2020` is not a Solr date, so a date is never guessed) |
  | `store` | **true** | `store: false` for a field that is never shown (it costs disk) |
  | `index` | true | `index: false` for a field that is only shown, never searched, filtered or sorted |
  | `multiple` | true when the scheming field is a list | `multiple: false` when the indexing keeps one value of the list |
  | `docValues` | true for a number, a date and a boolean (sorting, range filters and range facets need it) | follows from `type` |

  ```yaml
  - field_name: issued
    solr: {type: date}                       # every key is optional
  - field_name: number_of_records
    validators: ignore_missing int_validator # a long with docValues, stored: nothing else to say
  ```

  *Indexed* means Solr can search, filter, facet and sort on the field. *Stored* means Solr can return the original value
  in a query (the Solr UI shows it). CKAN does not need that: it serves a dataset from the JSON in
  `validated_data_dict`. `type` must be a field type of `schema.xml`; `check` reports one that is not.
- A field of objects has no Solr field of its own: a repeating field (a list of rows) and a text per language
  (`fluent_*`). The indexing writes their values (`flatten`, the free text), never the objects.
- A field that `schema.xml` declares as well wins over the dataset schema, so its `solr` key would silently do nothing.
  `check` fails for that (CKAN's own `name`, `url`, `version`, `license_id`, ... excepted): delete the line from
  `schema.xml` and describe the field with the `solr` key.
- `check` (the drift test, `tests/profile_packs/test_solr_schema.py`, for every pack and pack pair) also fails when a
  list field would land in a single valued Solr field, when a `flatten` key (below) names a subfield the field does not
  have, and when a Solr field the indexing fills is declared single valued in `schema.xml`. A field with
  `solr: {multiple: false}` is exempt.

**After a change of the type, the index or the docValues of an existing field**, Lucene refuses to mix old and new
documents in one core, and `sync` only changes the schema. Run `ckan gdi-userportal search-index clear`, reload the core
(`curl 'http://solr:8983/solr/admin/cores?action=RELOAD&core=ckan'`), then `ckan gdi-userportal search-index rebuild`. Without the reload
the rebuild stops at the first dataset with "cannot change field ... from index options=NONE to inconsistent index
options=DOCS". A change of `store` alone needs a rebuild only.

### What the indexing writes: the `solr` key

CKAN hands the indexer a dataset whose list fields are JSON text and whose repeating fields are lists of objects. Scheming
turns those into one `extras_<field>__<subfield>` text field each, which Solr can search but neither filter nor facet on.
`before_dataset_index` therefore writes plain multi valued Solr fields of its own. Which ones is decided by the `solr`
key of the fields in the schema, not by a list of names in the plugin (`indexing.py`; the schema is read through
`schema_fields.py`):

```yaml
- field_name: spatial_coverage
  solr: {flatten: [uri]}                  # -> spatial_coverage_uri: one value per location
- field_name: contact
  solr: {prefix: contact_point, flatten: [uri, name, email]}   # -> contact_point_uri, contact_point_name, ...
- field_name: qualified_attribution
  solr: {prefix: vocab_qualified_attribution, flatten: [role, agent.name]}   # a dot reaches into a subfield
- field_name: in_series
  solr: {text: false}                     # not searched as free text (ids); every other field is
- field_name: url
  solr: {multiple: false}                 # the first value; for a field CKAN itself defines as one value
- field_name: theme
  solr: {canonical_prefix: "http://publications.europa.eu/resource/authority/data-theme/"}
- field_name: has_topic
  solr: {search: true}                    # also a tokenised search_has_topic field, so that it can have its own weight
- field_name: publisher
  solr: {flatten: [name, email], search: [name]}   # search_publisher holds the names only
```

- `flatten` lists the subfields of a repeating field that get a Solr field each, `<prefix>_<subfield>`. `prefix` is the
  name of the field unless it says otherwise; a path with a dot is joined with `_`. Only what is listed is indexed: a
  geometry or a language map is not a useful filter. `derive_fields` makes the Solr field (a multi valued, stored string).
- `text` says whether the field's values are put in the free text by the indexing. It does, unless the field says
  `text: false` (for identifiers, dates and ids that mean nothing as a search word; a URL that is not a term is left out
  without it, and `solr/schema.xml` no longer copies the URL fields (`urls`) into `text`; one trap: `solr/schema.xml` copies
  every `vocab_*` field into `text` itself, so `text: false` does not hold for a field stored as `vocab_<name>`). The labels of a
  term in every language (CKAN's `term_translation`) are added only for the values of a field that says `translate`, and of the
  subfields that do (also for the `translate` fields of a distribution): a theme, a language, a place. A field without that mark
  (an identifier, an e-mail address, a date, a URL, a description) is searched by its own text and never looked up, so a free-text
  query such as "health" matches the datasets that are about health, not everything with a code that has a label. After a
  migration that changes labels, rebuild the index. The JSON text CKAN makes of a field (`extras_<field>`) and
  the objects of a repeating field are dropped from the document, so they are not indexed. A list of plain values
  (`theme`) stays under its own name, for the filters.
- `decode` is set on a list field to keep its JSON text as it is. Without it, a field that holds a list and has no
  repeating subfields gets its JSON text decoded to a list. Use `decode: false` for a field that another plugin reads
  as text while indexing: this plugin runs before ckanext-dataset-series, which does `json.loads` on `in_series`.
- `multiple: false` (with the `type`, `index` and `store` keys of the section above) says the Solr field holds one value
  although the scheming field is a list, as for the landing page of `healthdcat_r8` (`url` is a CKAN core field). The first
  value is kept. `multiple: true` says the opposite for a field that is one value in a profile and a list in another, so
  that its Solr field is the same in every profile (`dcat_type`).
- `search` gives the field a tokenised Solr field of its own, `search_<field>` (a multi valued `text` field, not stored;
  `derive_fields` makes it). The free text holds every searched property at one weight; a property that should count
  more is put here as well, and the discovery service gives the fields a weight in its `qf` (`SEARCH_QUERY_FIELDS`, the
  discovery service's README). `search: true` indexes every text of the field in every language and, for a field that says
  `translate`, the labels of its terms in every language too (so `Hartinfarct` finds a dataset that holds
  `http://snomed.info/id/22298006`, once that term has a label). `search: [name]` indexes only the named subfields (the
  name of a publisher, not its e-mail address or URL); a dot reaches into a subfield of a subfield (`agent.name` of a
  qualified attribution). Only a named subfield that says `translate` (the type of a publisher) is looked up. A field with `text: false` can still be
  searched this way. The labels come from CKAN's `term_translation` table: the migrations fill it for the value lists
  of the models, and `ckan gdi-userportal translations import <file.csv>` for terms that have none (below).
- `canonical_prefix` is the URI prefix a field is indexed with: a value that starts with the same prefix in the other
  scheme (`https://publications.europa.eu/...` for the `http` one above) is indexed with the prefix given, and doubles
  go. So one theme is one filter value, whichever form a source used. Other values are not touched.
- A multilingual keyword field (preset `fluent_tags`, named `<x>_translated`, as `tags_translated`) adds its keywords of
  every language to `<x>` (`tags`), so a keyword typed in one language is found by the filter on `tags`. No mark is
  needed. The API follows the same naming: every `<x>_translated` that holds keywords per language gives `<x>` the
  keywords in the language of the request, at any depth (`tags_translated` of the dataset, `keyword_translated` of an
  access service).

A pack states these keys next to the field it defines, so a pack that redefines a field (see `redefines`) states them
again, and the pack listed first wins, as for any other key. The series schemas carry them too. A field without a mark
is indexed under its own name when it has a value, and its text goes to the free text.

### Sync

`sync` runs from the start scripts after the generator. It compares `schema.xml` plus the derived fields with the running
core, and applies the difference through the Solr Schema API (`add-field`, `replace-field`, dynamic and copy fields). It
never deletes a field unless `--remove-leftovers` says so, and it never stops CKAN when Solr does not answer (see the exit
codes below). A core is created once from the Solr image and lives in a volume, so a changed `schema.xml` or a new profile
would never reach an existing core without it.

```
python3 -m ckanext.gdi_userportal.profile_packs.solr_schema sync --ckan-ini /srv/app/ckan.ini [--dry-run] [--allow-replace] [--remove-leftovers]
python3 -m ckanext.gdi_userportal.profile_packs.solr_schema reload --solr-url "$CKAN_SOLR_URL"
```

The fields come from every schema in `scheming.dataset_schemas` of the ini (the generated `dataset.yaml` and the series
schema, which has fields the dataset schema lacks, such as `series_order_field`), merged by field name with the first
definition winning.

**An existing core keeps its definitions.** The fields that `schema.xml` of main declared and that the sync derives now
(`tests/profile_packs/fixtures/main_solr_fields.json` is a copy of those declarations) must come out with the same type,
`indexed`, `stored`, `multiValued` and `docValues`, because a changed one is refused by the first sync (it needs a
reindex) on every start until someone runs `--allow-replace`. That is why the URL lists `analytics`, `distribution`,
`documentation`, `sample` and `applicable_legislation` say `solr: {index: false}`, and the typical ages say
`solr: {type: pint, store: false}`. `test_a_field_main_declared_is_derived_with_the_definition_main_gave_it` compares
them for every pack and pair, so a change of a default cannot slip through. Four fields main declared are described by
no pack any more (`population_coverage`, `provenance`, `vocab_qualified_attribution_agent_name` and
`vocab_qualified_attribution_role`); they stay in an existing core until the leftovers are removed.

**Leftovers are removed on request only.** A leftover is an explicit field of the core that is not in `schema.xml` and
not made from any schema: the fields of a retired profile, the fields of repeating fields an older version made
explicit, a field that a dynamic field of `schema.xml` covers. `sync` never deletes one by itself, at a start or
otherwise. `--remove-leftovers` (it needs `--ckan-ini`) does: it deletes the copy fields that name a leftover first,
then the field, then adds again a copy field that `schema.xml` still declares (its source is the dynamic field then).
What counts as a leftover is measured against the schemas of the ini **and the dataset fields of every pack in the
registry**, enabled or not, so the fields of a profile that is only switched off (`alternative_title`, `source`, ...)
are never removed. Fields Solr keeps for itself (`_version_`, ...) and dynamic fields are never touched. Run it once
after a rollout, from an operator shell: `solr_schema sync --ckan-ini ... --remove-leftovers`. `--keep-leftovers` is
accepted and does nothing. A field removed from the schema leaves its values in the old documents until
`ckan gdi-userportal search-index rebuild`.

**One request, and again when another replica got in first.** `sync` reads the core, plans, and sends every
command in one Schema API request. Solr applies a request all or none and reloads the core once, so a failure
leaves the core as it was. Solr answers 400 when another replica added the same field first, and does not answer
(or answers 5xx) while it reloads: `sync` then reads and plans again, up to 8 times, with a short random pause.
A request that Solr refuses with nothing changed in between is not tried again. Replicas that start together, one
after another (a rolling update) or restart therefore converge on the same schema without deleting anything, and a
run on a core that is already right sends nothing. `--dry-run` shows the plan of one read and sends nothing.

**What needs a reindex.** A change of `type`, `multiValued`, `indexed` or `docValues` on a field changes how its
values are indexed, and Lucene rejects updates to the field until the index is cleared and the core reloaded. That
also holds for a field the core has no definition of yet but indexes through a dynamic field now, mostly the
catch-all `*` (a boolean `trusted_data_holder` over the string `*`; a field that only stops being indexed, as `status`, is no such change). `sync` applies such a change only when no
document in the core holds a value of the field (a core without documents, a field that was never indexed); it
asks Solr once per such field, and reloads the core after the request. Otherwise it does not apply it: it prints the
old and new value, names the field as a problem and exits 2, and applies the other changes. `--allow-replace`
applies it and prints the sequence to run; other changes (`stored`, a default, `omitNorms`) are replaced at once.
Every replace sends the whole definition of the field from `schema.xml`, so nothing is reset.

```
ckan gdi-userportal search-index clear                      # search is empty from here until the rebuild ends
python3 -m ckanext.gdi_userportal.profile_packs.solr_schema reload --solr-url "$CKAN_SOLR_URL"
ckan gdi-userportal search-index rebuild
```

`reload` is the CoreAdmin `RELOAD` of the core the URL names, so no hand-written `curl` is needed. The clear is only
needed for a change that needed a reindex; the rebuild alone brings datasets indexed before a change that did not.

**Exit codes of `sync`**, for a start script:

| Code | Meaning | A start script should |
|---|---|---|
| 0 | The core has the wanted schema | go on |
| 1 | The core could not be read or changed: Solr does not answer, refuses the request after the retries, a URL with a user name or password | warn and go on |
| 2 | A change that needs `--allow-replace` and a reindex was refused; indexing works as it is | warn and go on |
| 3 | Indexing breaks until it is fixed: a field that has to hold a list is single valued in the core, or the core lacks a field type | stop |

The last line of a run is `solr-schema: summary: added=N replaced=N removed=N refused=N exit=N`, to find in the container logs.
A field type that the core lacks is reported, not added: recreate the core from the Solr image. Fields the plugin
builds itself while indexing stay hand-declared in `schema.xml`, and the check above keeps them in line with the plugin.

**Replicas.** What is safe at every start: `sync` without flags (additive, one request, retried). What an operator
runs once: a replace (`--allow-replace`, then the sequence above). A change of the profile set is a recreate of the
deployment, not a rolling update: replicas on different profile sets add each other's fields but never remove them.

The fields that `schema.xml` declares by hand (`publisher_name`, `contact_point_*`, ...) keep their own settings. A new
`flatten` key needs no line in `schema.xml`.

## Running it

```
python3 -m ckanext.gdi_userportal.profile_packs.generator --output-dir /srv/app/generated
```

It writes `dataset.yaml` and `provenance.json` there and prints the CKAN config options to apply. The start scripts feed
those to `ckan config-tool`.

Tests need only PyYAML, SQLAlchemy and pytest, and run on the host:

```
uv run --no-project --with pyyaml --with sqlalchemy --with pytest python -I -m pytest ckanext/gdi_userportal/tests/profile_packs
```

## Labels of places

`health_ri_v2_1` takes the geographical coverage (`spatial_coverage`) as a list of IRIs, as the model does: a place of the
EU Publications Office lists (`.../authority/continent`, `country`, `place`), a GeoNames feature (`https://sws.geonames.org/<id>/`)
or a concept of the CBS vocabularies (`https://vocabs.cbs.nl/...`). `place_labels.py` reads the English and Dutch label of
such an IRI when a dataset is saved or harvested (`after_dataset_create`, `after_dataset_update`) and stores it in
`term_translation`, so the IRI is shown with a label like any other term. A place that has both labels is not asked again;
a place that could not be read (or has one language only) is left alone for an hour. A lookup that fails is logged and
never fails the save or the harvest. At most five places are looked up per save; the next save does the others. The place is
not searched and has no filter.
