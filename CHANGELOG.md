<!--
SPDX-FileCopyrightText: 2024 PNED G.I.E.

SPDX-License-Identifier: CC-BY-4.0
-->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

From 1.0.0 on, the changes of each release are the notes of its [GitHub Release](https://github.com/Health-RI/healthri-ckanext-userportal/releases); this file keeps the history up to v1.15.2 of the GDI User Portal, from which this repository was forked (those tags are `upstream/v*`).


## [v1.15.2] - 2026-12-14

### Changed
- test(templates): render conformance templates with newstyle gettext like CKAN by @Mohammed Aslam in 0d54ad2
- doc: update CHANGELOG.md for v1.15.1 by @LNDS-Sysadmins in 1fffa53


### Fixed
- fix(templates): pass gettext placeholders as kwargs so conformance badges render by @Mohammed Aslam in f99039d


## [v1.15.1] - 2026-12-12

### Changed
- chore: set the package version to 1.15.0 by @Bruno Pacheco in 9d2ddaa
- doc: update CHANGELOG.md for v1.15.0 by @LNDS-Sysadmins in 4868e25


### Fixed
- fix(solr): store the status field so Solr 10 accepts it by @Bruno Pacheco in 64966cd


## [v1.15.0] - 2026-12-12

### Added
- feat: check a record against the profile recorded on it by @Quinten in 64e9967
- feat: hide datasets by the profile recorded on them, in lists too by @Quinten in 84ce525
- feat: sync the Solr schema in one request and retry when a replica got in first by @Quinten in 0519fdd
- feat: show conformance badges to sysadmins and editors only by @Quinten in 401288c
- feat: show every schema field in enhanced_package_show, empty when unset by @Quinten in 671dade
- feat: remove leftover fields from the Solr core in sync by @Quinten in 6cf5539
- feat: default the form languages to the locales the catalogue offers by @Quinten in cb11a95
- feat: give a harvester the terms of a dataset that have a label by @Quinten in 624544f
- feat: make the Solr fields of the datasets from the dataset schema by @Quinten in ddd696c
- feat: search the values and labels of every field as free text by @Quinten in 92e5205
- feat: save datasets without the fields that hold nothing by @Quinten in 4a6778b
- feat: translate and shape agents as the schema says by @Quinten in 6fc1e6b
- feat: index what the solr key of a field says by @Quinten in 7259c77
- feat: group the contact details of a gdi_current agent under a contact point by @Quinten in 0306b18
- feat: label a plain distribution in the resource list like a sample by @Quinten in 0c373ee
- feat: list empty properties only for the profile of the harvest source by @Quinten in 4a33ed6
- feat: check each record against the profile it comes from by @Quinten in 98af590
- feat: add R8 conformance rules for distributions and series by @Quinten in 09284a0
- feat: show profile conformance on dataset pages and lists by @Quinten in 509ea20
- feat: report datasets that do not conform to the enabled profiles by @Quinten in 7bc1fef
- feat: infer Solr types, add a solr override and check flattened fields by @Quinten in 8e1bfba
- feat: derive Solr fields from the dataset schema and sync the core by @Quinten in 4b25e57
- feat: order the gdi_current schemas alphabetically, title and description first by @Quinten in 17201f0
- feat: parse an S3 source with the profile it names by @Quinten in feda4fb
- feat: hide datasets of a harvest source whose profile is not enabled by @Quinten in 60fc6c5
- feat: configure the form languages with GDI_METADATA_FORM_LANGUAGES by @Quinten in 59baa23
- feat: make the R8 data service title and description multilingual by @Quinten in 94f221d
- feat: order the R8 data service subfields alphabetically by @Quinten in 2469d0c
- feat: give R8 a checksum entity and a controlled availability by @Quinten in a3cf739
- feat: widen R8 distribution cardinalities, order R8 schemas by label by @Quinten in f093dfb
- feat: optionally list the properties that have no value by @Quinten in c9f3707
- feat: name the R8 distribution properties as R8 does by @Quinten in 317464d
- feat: make the R8 opening hours multilingual with several frequencies by @Quinten in 85da354
- feat: make the landing page and type of an R8 dataset lists by @Quinten in ce5e0d5
- feat: align the R8 schema with the R8 property names and cardinalities by @Quinten in 7098617
- feat: show nested lists, one-value fields and contact points clearly by @Quinten in b55e15b
- feat: let a pack override keys of a field it defines by @Quinten in 08291cc
- feat: let an R8 relationship hold several relations and roles by @Quinten in 4d4cf6a
- feat: give R8 its own series schema and a distribution policy by @Quinten in 5835d65
- feat: show only populated model properties on dataset pages by @Quinten in 7024479
- feat: add a command to prune the extras of retired metadata profiles by @Quinten in 9e5ab5b
- feat: compute the conformance of a dataset to the enabled metadata profiles by @Quinten in e33854f
- feat: add the R8 contact point, opening hours and data service documentation by @Quinten in fac84d8
- feat: add the healthdcat_r8 pack with the R8 dataset fields by @Quinten in 6e9d844
- feat: add metadata profile registry and schema generator by @Quinten in 543d28b


### Changed
- ci: sync the profile pack fields into the test Solr and keep loggers enabled by @Bruno Pacheco in d56b3f8
- ci: test against the dcat v2.6.1 release by @Bruno Pacheco in 9899264
- ci: test against the dcat v2.6.1 release by @Bruno Pacheco in f7fb24b
- ci: test against the dcat v2.6.1 release by @Bruno Pacheco in 8b3fcb6
- ci: test against the dcat v2.6.0 release by @Bruno Pacheco in 4717800
- ci: test against the dcat v2.6.0 release by @Bruno Pacheco in 3402895
- ci: test against the dcat v2.6.0 release by @Bruno Pacheco in 3ef5a93
- chore(deps): update botocore monorepo to v1.44.23 by @Renovate Bot in aa19849
- test: expect the shared contact point fields in the R8 Solr flatten set by @Quinten in f009080
- test: create, read and update a dataset in every supported mode through CKAN by @Quinten in 68f7622
- chore(deps): update registry.access.redhat.com/ubi9-minimal docker tag to v1796882034 by @Renovate Bot in 25049fd
- refactor: index every dataset type, drop vocab_dcat_type and all_values by @Quinten in a26e55a
- docs: restore the two TODOs about the dcat_type vocabulary and the language validator by @Quinten in 240baaa
- docs: restore why the baselines and the seed exist by @Quinten in f6caf1b
- docs: note that schema.xml copies vocab_* into the free text whatever text says by @Quinten in 6637f26
- docs: say in the R8 pack which mode lists which pack first by @Quinten in f3fe192
- docs: state the supported profile modes and the limits of the hide and of the export by @Quinten in 3c4b338
- test: commit the R8 cardinality rules and check the conformance file against them by @Quinten in 6b7c563
- test: check that the sync adds the status field to a core that has none by @Quinten in b03c020
- chore(deps): update opentelemetry monorepo to v1.46.1 (minor) (#515) by @LNDS-Sysadmins in f1709a2
- chore(deps): update botocore monorepo to v1.44.20 (#509) by @LNDS-Sysadmins in 663df79
- chore(deps): update opentelemetry monorepo (#511) by @LNDS-Sysadmins in fdb4c22
- chore(deps): update astral-sh/setup-uv action to v10.4.2 (#513) by @LNDS-Sysadmins in 272a559
- chore(deps): update registry.access.redhat.com/ubi9-minimal docker tag to v1796160851 (#514) by @LNDS-Sysadmins in c35d522
- docs: correct the requirements note, the cleanup scope and a test docstring by @Quinten in 0d700aa
- test: pin the free text and the marks of the recorded fields by @Quinten in 21eb5b3
- test: pin the non-JSON text that starts like a list by @Quinten in 6b886a5
- refactor: remove the unused JSON helper and collapse the *_all loops by @Quinten in ed94d8e
- perf: build the translation plans once per schema, fill the show only by @Quinten in 6433196
- test: cover the solr block, the indexing, the series chain and the lookup by @Quinten in 20c3a97
- test: drop a dead branch and tighten a vacuous hex assertion by @Quinten in ed10a2f
- test: pin the R8 merge against the static gdi_current schema by @Quinten in 2104d8f
- perf: narrow the harvest source scan to configs that name a profile by @Quinten in 7b03b5c
- docs: list every source of the Solr free text by @Quinten in bbfd758
- docs: say what the leftover rule is, without the history by @Quinten in 4e5f9df
- docs: point the R8 pack comment at the profile packs README by @Quinten in 56dcc28
- docs: tidy the profile packs README and correct its indexing claims by @Quinten in c2ae652
- docs: describe the migration startup and file names that exist by @Quinten in e83d245
- docs: rewrite the README setup, config and search sections by @Quinten in 835f0bf
- docs: drop history from comments and test docstrings by @Quinten in 181ec6d
- docs: state the conformance and prune decisions in the docstrings by @Quinten in a34c463
- refactor: index theme URIs and keywords from the schema, not plugin.py by @Quinten in 0cecd07
- docs: drop the Solr comments from the schemas by @Quinten in 1df51a3
- chore: remove the unused post variant of enhanced_package_search by @Quinten in 865769e
- refactor: read the dataset schema through one module by @Quinten in 6a5193c
- test: record how real datasets are indexed and translated by @Quinten in 08bd04d
- chore(deps): update docker.io/solr docker tag to v10.1.0 (#484) by @LNDS-Sysadmins in f34cd22
- chore(deps): update botocore monorepo to v1.44.12 (#480) by @LNDS-Sysadmins in 7a61f91
- chore(deps): update oras-project/setup-oras action to v2.0.4 (#504) by @LNDS-Sysadmins in de66db2
- chore(deps): update astral-sh/setup-uv action to v10.4.0 (#506) by @LNDS-Sysadmins in 788b374
- chore(deps): update registry.access.redhat.com/ubi9-minimal docker tag to v1795198241 (#507) by @LNDS-Sysadmins in b5aba65
- chore(deps): update sonarsource/sonarqube-scan-action action to v8.5.1 (#508) by @LNDS-Sysadmins in 1d9dba0
- chore(deps): update opentelemetry monorepo (#488) by @LNDS-Sysadmins in 6d542a4
- chore(deps): update botocore monorepo to v1.44.5 (#494) by @LNDS-Sysadmins in ded9a78
- chore(deps): update sonarsource/sonarqube-scan-action action to v8.5.0 (#482) by @LNDS-Sysadmins in d9e61e7
- chore(deps): update oras-project/setup-oras action to v2.0.3 (#483) by @LNDS-Sysadmins in f2efec3
- chore(deps): update astral-sh/setup-uv action to v10.3.3 (#485) by @LNDS-Sysadmins in 38060f8
- chore(deps): update docker/login-action action to v4.8.0 (#492) by @LNDS-Sysadmins in e370655
- chore(deps): update eclipse-temurin docker tag to v21.0.13_9-jdk (#487) by @LNDS-Sysadmins in 756c600
- chore: add licence headers to the conformance templates by @Quinten in 2b89fef
- docs: describe the profile scope of the empty properties by @Quinten in ea905a4
- docs: describe per-source conformance and the class rules by @Quinten in 8202c0d
- docs: describe the conformance service and where it shows by @Quinten in 98b1a04
- chore: add licence headers to the R8 conformance rules and the display templates by @Quinten in befb443
- docs: describe the conformance rules and the prune rule of the profile packs by @Quinten in 04728ed
- docs: describe the healthdcat_r8 pack and the pack order by @Quinten in 4e88499
- refactor: split pack fragments at publisher, hdab and access services by @Quinten in a1dd1ed
- test: compare the generated gdi_current schema to the static schema by @Quinten in 343e941
- refactor: move the dataset schema into gdi_current profile pack fragments by @Quinten in a4bba97
- chore(deps): update dependency opentelemetry-api to v1.45.1 [security] (#477) by @LNDS-Sysadmins in ccf6ea2
- chore(deps): update botocore monorepo to v1.43.118 (#467) by @LNDS-Sysadmins in 812c183
- chore(deps): update opentelemetry monorepo to v1.45.1 (minor) (#453) by @LNDS-Sysadmins in 064892d
- chore(deps): update docker/login-action action to v4.7.0 (#479) by @LNDS-Sysadmins in f4f1bb6
- chore(deps): update eclipse-temurin docker tag to v21.0.12_8-jdk (#478) by @LNDS-Sysadmins in f4c8f9c
- doc: update CHANGELOG.md for v1.14.5 (#476) by @github-actions[bot] in 8b013ae


### Fixed
- fix(solr): keep only the Jetty stopgap on Solr 10.1.0 by @Bruno Pacheco in 05e1f85
- chore: add the REUSE license of the main Solr fields fixture by @Bruno Pacheco in 66504e4
- fix: use the gdi_current contact point in the R8 pack by @Quinten in b60ddbb
- fix: list only applicable profiles as conformant in the conformance action by @Quinten in 4ed0d4b
- refactor: clean blank values through package_patch, not SQL by @Quinten in e4963db
- fix: look up term labels only for the fields that say translate by @Quinten in c26576e
- fix: keep the extras of hidden datasets out of prune --delete and record the change by @Quinten in 0ccd3cb
- fix: derive the fields main declared with the definitions main gave them by @Quinten in 4eb5410
- fix: build the conformance texts as whole translatable strings by @Quinten in 4088a2a
- fix: log every conformance failure at warning and raise it in the tests by @Quinten in 73a59b9
- fix: add a field that only stops being indexed over the catch-all without a reindex by @Quinten in 687a7f5
- fix: keep no Solr field for any ckanext-fluent field of objects by @Quinten in 634a463
- fix: name the labels-missing marker so the free text does not copy it by @Quinten in fdc1889
- fix: do not say the core has the wanted schema when changes were refused by @Quinten in 11a19ba
- fix: show a harvested value that is not an http(s) URL as text, not as a link by @Quinten in 1492433
- fix: do not write the language fallback back when a dataset is read for an update by @Quinten in a01a779
- fix: keep None for a translated field a search row lacks by @Quinten in 2f9fe8f
- fix: index the values 0 and False by @Quinten in fd44fad
- fix: mark datasets indexed without their term labels by @Quinten in 53bab36
- fix: cap the listed items of the conformance report action by @Quinten in 06b651c
- fix: fail clean-blank-values when a reindex or a read fails by @Quinten in 29199e5
- fix: leave CKAN core dataset columns out of the retired-field report by @Quinten in ffcfb5e
- fix: count only the records a report checked against a profile by @Quinten in 3c88bf2
- fix: fail the prune command when a dataset could not be reindexed by @Quinten in f1d5345
- fix: show an unavailable indicator and log, not hide, a conformance failure by @Quinten in ae00384
- fix: raise when the dataset schema cannot be read by @Quinten in d2ce9f5
- fix: hide datasets of retired profiles for every package_show call by @Quinten in cc716d5
- fix: fail fast on a Solr 4xx and report a partial sync by @Quinten in 0225505
- fix: anonymise the person in the indexing corpus by @Quinten in afff2d5
- fix: refuse a type or index-structure change on a live Solr field by @Quinten in a2b75e4
- fix: send every schema.xml attribute in a Solr replace-field by @Quinten in 77dc92a
- fix(solr): do not index the status of a harvest source by @Claude in e5dfbf6
- docs: fix yaml and schema.xml comments and the checksum help text by @Quinten in e6e85cf
- chore: add a licence sidecar to the indexing corpus fixture by @Quinten in 957a8a7
- fix: mark R8 custodian and hdab_coordinator as agents by @Quinten in 7e6cd3f
- fix: make the publisher note of a dataset series multilingual by @Quinten in 3d518f0
- fix: require the access URL and the series title and description in R8 by @Quinten in 86ffd58
- fix: store no in_series for a dataset that is in no series, in gdi_current too by @Quinten in 2008661
- fix: store nothing for an R8 dataset that is in no series by @Quinten in 8b93838
- fix: fall back to the available language for empty fluent values by @Quinten in a1b1feb
- fix: index lists in the landing page, type, relation and role fields by @Quinten in e308e6f
- fix: make the R8 contact point and location conform to R8 by @Quinten in bf4816e
- fix: limit the R8 pack to the properties of the R8 model by @Quinten in 9518d0c
- fix: label the R8 opening hours and variables texts without translations by @Quinten in e591231
- fix: keep the legacy publisher fields out of the R8 pack by @Quinten in 7a3246f
- fix: report an unknown profile before a main profile mismatch by @Quinten in 880bc94
- fix: emit scheming presets together with the generated schema by @Quinten in 7e56c59


### Removed
- docs: remove template stubs and broken links from CONTRIBUTING by @Quinten in d40dd2b
- docs: drop the reference to the removed R8 gap analysis by @Quinten in 1b34bca


## [v1.14.5] - 2026-10-24

### Changed
- doc: update CHANGELOG.md for v1.14.4 (#473) by @github-actions[bot] in b3ed212


### Fixed
- fix(solr): replace vulnerable jars bundled in Solr 10.0.0 (#474) by @Bruno Pacheco in 98af803


## [v1.14.4] - 2026-10-24

### Changed
- doc: update CHANGELOG.md for v1.14.3 (#471) by @github-actions[bot] in 3fbf22b


### Fixed
- fix(solr): remove unused gosu binary from the Solr image (#472) by @Bruno Pacheco in 437092a


## [v1.14.3] - 2026-10-24

### Changed
- chore(deps): update astral-sh/setup-uv action to v10.3.2 (#468) by @LNDS-Sysadmins in 28a2850
- doc: update CHANGELOG.md for v1.14.2 (#466) by @github-actions[bot] in a2f19f3


### Fixed
- fix: remediate eMudhra/emSign distrust in Solr image and certifi (CVE-2026-91403) (#470) by @Bruno Pacheco in 015f975


## [v1.14.2] - 2026-10-12

### Changed
- chore: update changelog for v1.14.1 (#462) by @github-actions[bot] in 47521fd
- chore(deps): update astral-sh/setup-uv action to v10.3.0 by @Renovate Bot in afc4d0a
- chore(deps): update botocore monorepo to v1.43.111 by @Renovate Bot in e53a286


### Fixed
- fix: always return the identifier of an agent as a list (#465) by @Quinten in 112f9af


## [v1.14.1] - 2026-10-08

### Added
- feat: support several countries and identifiers per agent (#458) by @Quinten in e327b2f


### Fixed
- Merge pull request #459 from GenomicDataInfrastructure/fix/resolve-labels by @Quinten in 3751b37
- fix: return keywords in the language of the request (#457) by @Quinten in 4dd3a52
- fix: sort facet items alphabetically, ignoring case (#456) by @Quinten in 4c3f0df


## [v1.14.0] - 2026-09-23

### Changed
- Update plugin.py by @Quinten in c97d351
- Update test_plugin.py by @Quinten in 42962c2
- Update schema.xml by @Quinten in b50d313
- Handle flattened fallback for repeated fields by @Quinten in 4fcf715
- Update dataset_multilingual.yaml by @Quinten in 071cc80
- Update dataset_multilingual.yaml by @Quinten in 24e5a1e
- Fail fast on translations and clean schema by @Quinten in c9e7a76
- Update .github/workflows/release.yml by @Quinten in f1655ba
- Update dataset_multilingual.yaml by @Quinten in 3c40e78
- Add translations for dataset status terms by @Quinten in a693d4b
- Update dataset_multilingual.yaml by @Quinten in 4ae6f69
- Handle flattened publisher/creator fallback by @Quinten in a93fd45
- Update test_plugin.py by @Quinten in f67f4a5
- Update release.yml by @Quinten in db2d8ee
- Update release.yml by @Quinten in ee8e43a
- Index agent country metadata by @Quinten in 47db758
- Update release.yml by @Quinten in ccea015
- Rename provenance activity field by @Quinten in 179a71d
- Feat: Translate provenance activity dct_type by @Quinten in 76fd1d6
- Add dataset status field to schema by @Quinten in 4574679
- Fix formatting in schema.xml for unique individuals field by @Quinten in 1495bed
- Fix formatting of number_of_records field in schema by @Quinten in 72fd6da
- Update schema.xml by @Quinten in f72c662
- Update schema.xml by @Quinten in 300a37d
- Update schema.xml by @Quinten in 9f8b1d5
- move line by @Quinten in 2efec2d
- Update requirements.txt by @Quinten in 626ea92
- Clean up CHANGELOG by removing empty section by @Quinten in 82508f5
- Update trivy_db_cache.yml by @Quinten in 9bb1c77
- Clean up CHANGELOG by removing redundant entries by @Quinten in 01a3107
- Update trivy_db_cache.yml by @Quinten in 88740a5
- Update schema.xml by @Quinten in 056ba9c


### Fixed
- fix: suppress unpatched netty CVE-2026-75595 in solr image scan (#450) by @Quinten in 181d740
- fix: resolve country as a label for creator and publisher by @Quinten in a021fde
- fix: close Solr indexing gaps and multi-entry field corruption by @Quinten in 6963649


## [v1.13.0] - 2026-07-20

## Changed
- doc: update CHANGELOG.md for v1.13.0 by @LNDS-Sysadmins in 5d4cf91
- chore(deps): update botocore monorepo to v1.43.51 by @Renovate Bot in 55f0385
- chore(deps): update opentelemetry monorepo to v1.44.0 by @Renovate Bot in fbf526d
- chore(deps): update sonarsource/sonarqube-scan-action action to v8.2.1 by @Renovate Bot in 329942d
- chore(deps): update oras-project/setup-oras digest to 1d808f7 by @Renovate Bot in 34648e4
- chore(deps): update astral-sh/setup-uv action to v8.3.2 by @Renovate Bot in 6b4ded7
- doc: update CHANGELOG.md for v1.12.0 by @LNDS-Sysadmins in fbe987e


## [v1.12.0] - 2026-07-06

### Changed
- Update 006_typical_age_translation.py by @Quinten in 5293ab3
- chore: add nl and en translation by @SeanBerrieHRI in d682768
- Update trivy_db_cache.yml by @Quinten in 73c3ced
- Update test_plugin.py by @Quinten in 1411208
- Feat: addition of temporal coverage indexing and filtering by @Quinten in 77cbd8d
- Apply suggestions from code review by @Quinten in fb71484
- Rename qualified_attribution_* Solr fields to vocab_qualified_attribution_* by @Quinten in bf50dad
- doc: update CHANGELOG.md for v1.11.29 by @LNDS-Sysadmins in 8e7c30e
- doc: update CHANGELOG.md for v1.11.28 by @LNDS-Sysadmins in 94499fa


### Fixed
- fix: align opentelemetry-instrumentation pins with 1.43.0 API/SDK bump by @Quinten in eeac830
- fix sourcery comments by @Quinten in 1c360eb
- fix test by @Quinten in 220a111
- fix: vocab_ prefix by @Quinten in 51407c5


## [v1.11.29] - 2026-06-24

### Changed
- Update test_plugin.py by @Quinten in 8289ca2
- Update test_plugin.py by @Quinten in 8cb0d67
- Add qual. attr. role in index & change type of name by @Quinten in 4c53141
- Update 005_qualified_attribution_filter_translations.py by @Quinten in d2edd23
- Update 005_qualified_attribution_filter_translations.py by @Quinten in a2552c3


### Removed
- Remove pairs in tests by @Quinten in 8617c31
- Remove vocab_qualified_attribution_* by @Quinten in 79f99fa


## [v1.11.28] - 2026-06-22

### Changed
- Remove obsolete license file for qualified attribution filter translations by @Hans-christian in b335523
- chore(deps): update botocore monorepo to v1.43.34 by @Renovate Bot in 6e39168
- chore(deps): update actions/checkout action to v7 by @Renovate Bot in caad326
- Add coverage for qualified attribution parsing by @Hans-christian in 6a2333f
- Add REUSE metadata for qualified attribution translations by @Hans-christian in 5f7a103
- Add qualified attribution indexing behavior by @Hans-christian in 8d32191
- Expose nested dataset help texts by @Hans-christian in 7c5c34c
- chore(deps): update botocore monorepo to v1.43.31 by @Renovate Bot in 29896b3
- Clean up CHANGELOG by removing redundant entries by @Hans-Christian in fa650e5
- Remove duplicate entry in CHANGELOG.md by @Hans-Christian in 7506ee0
- Clarify help text normalization inputs by @Hans-christian in 34274e4
- Update ckanext/gdi_userportal/tests/test_filter_help_texts.py by @Hans-Christian in 1d16593
- Normalize multiline help text values by @Hans-christian in 22b4a07
- doc: update CHANGELOG.md for v1.11.27 by @LNDS-Sysadmins in e7e8a7f
- Add qualified attribution fields and indexing by @Quinten in e2877ef


## [v1.11.27] - 2026-06-16

### Changed
- Use built-in type hints in help text action by @Hans-christian in 6109261
- Order imports in help text action by @Hans-christian in 6f0dfee
- Clarify help text helper return value by @Hans-christian in 98d53f6
- chore(deps): update botocore monorepo to v1.43.30 by @Renovate Bot in 6b7c6ff
- Use Python 3.8 compatible tuple typing by @Hans-christian in 1bdaa8e
- Initial plan by @copilot-swe-agent[bot] in bd7c404
- Add dataset detail help text endpoint by @Hans-christian in d988079
- Cover filter help text action branches by @Hans-christian in 2599f6f
- Add filter help texts for HealthDCAT facets by @Hans-christian in c404daf
- Fix filter help text unit tests by @Hans-christian in b5e8cc3
- Add anonymous auth for filter help texts by @Hans-christian in d23c44f
- Add dataset series filter help text by @Hans-christian in 6f4496b
- Rename filter key to facet key by @Hans-christian in 0e2c300
- Add multilingual filter help text by @Hans-christian in dbe0558
- chore(deps): update botocore monorepo to v1.43.27 by @Renovate Bot in df169f4
- chore(deps): update sonarsource/sonarqube-scan-action action to v8.2.0 (#389) by @LNDS-Sysadmins in a19feb1
- chore(deps): update botocore monorepo to v1.43.26 (#390) by @LNDS-Sysadmins in 065010f
- chore(deps): update astral-sh/setup-uv action to v8.2.0 (#387) by @LNDS-Sysadmins in 20fd6da
- chore(deps): update botocore monorepo to v1.43.25 (#388) by @LNDS-Sysadmins in 094a15e
- chore(deps): update sonarsource/sonarqube-scan-action action to v8.1.0 (#381) by @LNDS-Sysadmins in daaa74f
- chore(deps): update docker/build-push-action digest to f9f3042 (#382) by @LNDS-Sysadmins in ac3da5f
- chore(deps): update ckan/ckan-solr docker tag to v2.12 (#377) by @LNDS-Sysadmins in 268662b
- chore(deps): update botocore monorepo to v1.43.22 (#378) by @LNDS-Sysadmins in cfb8f2e
- chore(deps): update ckan/ckan-postgres-dev docker tag to v2.12 (#379) by @LNDS-Sysadmins in 7c5565e
- chore(deps): update docker/login-action digest to 650006c (#383) by @LNDS-Sysadmins in 9976ec3
- chore(deps): update docker/metadata-action digest to 80c7e94 (#384) by @LNDS-Sysadmins in 24bc538
- chore(deps): update actions/checkout action to v6.0.3 (#385) by @LNDS-Sysadmins in 5b75ef8
- chore(deps): update actions/checkout digest to df4cb1c (#386) by @LNDS-Sysadmins in 3164f14
- chore(deps): update botocore monorepo to v1.43.6 (#376) by @LNDS-Sysadmins in de101c2
- chore(deps): update botocore monorepo to v1.43.4 (#375) by @LNDS-Sysadmins in c728c72
- Update test.yml by @Hans-Christian in 152d029
- Update GitHub Actions workflow to simplify installation by @Hans-Christian in 6663f55
- Add GPG installation to test workflow by @Hans-Christian in 71f847c
- Rename Sonar scan step to SonarQube Scan by @Hans-Christian in 0fe2798
- chore(deps): update sonarsource/sonarqube-scan-action action to v7.2.1 (#371) by @LNDS-Sysadmins in 6fd577b
- Add skipSignatureVerification to Sonar scan action by @Hans-Christian in 020b7b3
- chore(deps): update sonarsource/sonarqube-scan-action action to v8 by @Renovate Bot in 1e19ddd
- chore(deps): update botocore monorepo to v1.43.3 by @Renovate Bot in 3d80ad0
- chore(deps): update botocore monorepo to v1.42.97 (#370) by @LNDS-Sysadmins in fd3c3d8
- chore(deps): update botocore monorepo to v1.42.95 (#368) by @LNDS-Sysadmins in d274c4a
- chore(deps): update opentelemetry monorepo (#369) by @LNDS-Sysadmins in 9e83768
- chore(deps): update aquasecurity/trivy-action action to v0.36.0 (#367) by @LNDS-Sysadmins in 2861855
- chore(deps): update astral-sh/setup-uv action to v8.1.0 (#366) by @LNDS-Sysadmins in 1dbf7d2
- chore(deps): update botocore monorepo to v1.42.93 (#365) by @LNDS-Sysadmins in 2af4d0a
- doc: update CHANGELOG.md for v1.11.26 (#364) by @github-actions[bot] in 6ccb475


### Fixed
- fix(ci): align action pin version comments for zizmor by @copilot-swe-agent[bot] in 2139290
- fix: update ckanext-scheming install to use valid pip egg fragment syntax (#374) by @Copilot in d507f11


## [v1.11.26] - 2026-04-16

### Changed
- chore(deps): update botocore monorepo to v1.42.89 (#358) by @LNDS-Sysadmins in 6922e12
- doc: update CHANGELOG.md for v1.11.25 (#362) by @github-actions[bot] in 4b8c85e
- Implement theme URI normalization and canonicalization in GdiUserPortalPlugin (#363) by @Kacem Bechka in aa14ad6


## [v1.11.25] - 2026-04-15

### Changed
- Use multiple_text for URL fields; add Solr field by @Quinten in 009a131
- doc: update CHANGELOG.md for v1.11.24 by @LNDS-Sysadmins in a2e2475


## [v1.11.24] - 2026-04-14

### Changed
- Update ckanext/gdi_userportal/plugin.py by @Hans-Christian in e6090c5
- chore(deps): update actions/cache digest to 27d5ce7 by @Renovate Bot in a31d4b0
- Select OTLP exporter by protocol by @Hans-christian in 5ccdcfc
- Update CHANGELOG.md to reflect recent changes by @Quinten in 11aab02
- doc: update CHANGELOG.md for v1.11.23 by @LNDS-Sysadmins in 07c46e6
- Turn off indexing for some schema fields; add distribution by @Quinten in 345433d


## [v1.11.23] - 2026-04-13

### Added
- feat(search): index translated labels for conforms_to, code_values, and coding_system by @Hans-christian in 73dd126
- feat(temporal): use temporal_coverage in userportal schemas by @Quinten in 02e2da4


### Changed
- Update requirements.txt by @Hans-Christian in f9d4363
- chore: add zizmor for automated scan and mitigation for current issues (#348) by @Kacem Bechka in 664d0ce
- test: update test to include dataset-level extras and resource conforms_to coverage as suggested by @Hans-christian in 0292aca
- Remove v1.11.20 entry from CHANGELOG.md by @Hans-Christian in c5f24fc


### Fixed
- fix: align opentelemetry instrumentation pins by @Hans-christian in 360562a
- fix: correct test assertion order to match actual collection sequence by @Hans-christian in f6dba1e
- fix: remove duplicate README section and enhance existing search indexing docs by @Hans-christian in b08e004
- fix: address SonarCloud comments - consolidate deduplication utility, refactor search field building, enhance test coverage, and document translated search indexing by @Hans-christian in ef12f37


## [v1.11.21] - 2026-03-24

### Changed
- Update opentelemetry-instrumentation-flask version by @Hans-Christian in 213e9a0
- Update opentelemetry-instrumentation version by @Hans-Christian in 536a44b
- chore(deps): update opentelemetry monorepo to v1.40.0 by @Renovate Bot in 71a3b9c
- chore(deps): update botocore monorepo to v1.42.74 by @Renovate Bot in 5d9df2c
- Add dataset series indexing edge case tests by @Hans-christian in e96b6c4
- Apply suggestions from code review by @Hans-Christian in 625a37c
- Update ckanext/gdi_userportal/tests/test_plugin.py by @Hans-Christian in 90b04d2
- Add translations dataset series by @Hans-christian in 95d6471
- Update test.yml by @Quinten in c70f01d
- Update dataset_series_multilingual.yaml by @Quinten in 5712dbc
- Remove resource_fields from multilingual schema by @Quinten in 5dd425b
- chore(deps): update botocore monorepo to v1.42.71 by @Renovate Bot in 1ec3f99
- Fix YAML indentation in scheming schema by @Quinten in cd17095
- Update dataset_series_multilingual.yaml by @Quinten in 9dd0d66
- Rework dataset_series schema fields and ordering by @Quinten in 50f0218
- chore(deps): update botocore monorepo to v1.42.70 by @Renovate Bot in 31c8cf7


### Fixed
- Add dataset series search facet and harvest schema fix by @Hans-christian in 3209fcb


## [v1.11.20] - 2026-03-11

### Changed
- chore(deps): update botocore monorepo to v1.42.65 (#333) by @LNDS-Sysadmins in 012726e
- chore(deps): update docker.io/solr docker tag to v10 by @Renovate Bot in ddc47e4
- chore(deps): update botocore monorepo to v1.42.63 (#331) by @LNDS-Sysadmins in 9c37d06
- chore(deps): update aquasecurity/trivy-action action to v0.35.0 (#332) by @LNDS-Sysadmins in c3b5bf0
- chore(deps): update botocore monorepo to v1.42.62 (#327) by @LNDS-Sysadmins in 24e7d29
- chore(deps): update docker/build-push-action action to v7 (#329) by @LNDS-Sysadmins in 6b8b3e6
- chore(deps): update docker/metadata-action action to v6 (#330) by @LNDS-Sysadmins in a1f12f1
- doc: update CHANGELOG.md for v1.11.19 (#326) by @github-actions[bot] in c2adf63


## [v1.11.19] - 2026-03-04

### Changed
- chore: add more labels on HealthDCAT-AP (#325) by @Bruno Pacheco in 98d5c9b
- chore: add more labels on HealthDCAT-AP (#324) by @Bruno Pacheco in b75711e
- chore(deps): update docker/login-action action to v4 (#322) by @LNDS-Sysadmins in ccf538d
- chore(deps): update botocore monorepo to v1.42.60 (#321) by @LNDS-Sysadmins in 1adb6a8
- chore(deps): update aquasecurity/trivy-action action to v0.34.2 (#320) by @LNDS-Sysadmins in 9c4fa7b
- chore(deps): update botocore monorepo to v1.42.59 (#319) by @LNDS-Sysadmins in 85fe73f
- chore(deps): update botocore monorepo to v1.42.57 by @Renovate Bot in 4ad24d3


## [v1.11.17] - 2026-02-05

### Changed
- Fix YAML indentation and add access service theme by @Quinten in 5d5cf0b
- chore(deps): update botocore monorepo to v1.42.42 (#302) by @LNDS-Sysadmins in b0e3080
- chore(deps): update botocore monorepo to v1.42.40 (#301) by @LNDS-Sysadmins in 0dbf76d


### Fixed
- fix(dcat): avoid redirects for dataset series RDF/ttl .. exports (#304) by @Kacem Bechka in cebec9b


## [v1.11.15] - 2026-01-30

### Added
- feat: Implement term translation migration system for GDI User Portal by @nolliia in 09eeaf6


### Changed
- chore: update changelog for v1.11.15 (#296) by @github-actions[bot] in 00df8d7
- chore(deps): update botocore monorepo to v1.42.38 by @Renovate Bot in 78871cd
- Enhance term translation migration system and addressing comments by @nolliia in 67289f1
- added the missing test for commands that we added in plugin.py by @nolliia in 7dc4943
- chore(deps): update botocore monorepo to v1.42.36 (#293) by @LNDS-Sysadmins in 831a18d
- chore(deps): update botocore monorepo to v1.42.35 by @Renovate Bot in 8f44576
- chore(deps): update docker.io/solr docker tag to v9.10.1 by @Renovate Bot in 5a9001c
- doc: update CHANGELOG.md for v1.11.14 by @LNDS-Sysadmins in ff7a2df
- doc: update CHANGELOG.md for v1.11.12 by @LNDS-Sysadmins in 9ff7e4a


### Fixed
- chore(deps): update botocore monorepo to v1.42.38 (patch) #295 by @nolliia in 3f63e01
- fix missing reuse license by @nolliia in 9207ceb


## [v1.11.15] - 2026-01-30

### Added
- feat: Implement term translation migration system for GDI User Portal by @nolliia in 09eeaf6


### Changed
- chore(deps): update botocore monorepo to v1.42.38 by @Renovate Bot in 78871cd
- Enhance term translation migration system and addressing comments by @nolliia in 67289f1
- added the missing test for commands that we added in plugin.py by @nolliia in 7dc4943
- chore(deps): update botocore monorepo to v1.42.36 (#293) by @LNDS-Sysadmins in 831a18d
- chore(deps): update botocore monorepo to v1.42.35 by @Renovate Bot in 8f44576
- chore(deps): update docker.io/solr docker tag to v9.10.1 by @Renovate Bot in 5a9001c
- doc: update CHANGELOG.md for v1.11.14 by @LNDS-Sysadmins in ff7a2df
- doc: update CHANGELOG.md for v1.11.12 by @LNDS-Sysadmins in 9ff7e4a


### Fixed
- chore(deps): update botocore monorepo to v1.42.38 (patch) #295 by @nolliia in 3f63e01
- fix missing reuse license by @nolliia in 9207ceb


## [v1.11.14] - 2026-01-23

### Changed
- 
## [v1.11.12] - 2026-01-21

### Changed
- added some logging by @Hans-christian in 63075d0
- chore(deps): update botocore monorepo to v1.42.23 by @Renovate Bot in aaff88f
- chore(deps): update botocore monorepo to v1.42.18 by @Renovate Bot in 2f9eaca
- chore(deps): update botocore monorepo to v1.42.16 (#284) by @LNDS-Sysadmins in 91e76d1
- chore(deps): update botocore monorepo to v1.42.15 (#283) by @LNDS-Sysadmins in 690b1bf
- chore(deps): update botocore monorepo to v1.42.14 (#282) by @LNDS-Sysadmins in 4828ed3
- chore(deps): update botocore monorepo to v1.42.13 (#281) by @LNDS-Sysadmins in 3eac5d7
- chore(deps): update botocore monorepo to v1.42.12 (#280) by @LNDS-Sysadmins in 43d5ccb
- doc: update CHANGELOG.md for v1.11.11 (#279) by @github-actions[bot] in 7e086d2


### Fixed
- fix(tags) Sanitize tags to list of strings by @Hans-christian in 980637e


## [v1.11.11] - 2025-12-17

### Changed
- chore(deps): update botocore monorepo to v1.42.11 (#278) by @LNDS-Sysadmins in b4df6a4
- doc: update CHANGELOG.md for v1.11.10 (#274) by @github-actions[bot] in c181969
- chore(deps): add group botocore monorepo to renovate config (#277) by @Bruno Pacheco in 345d06a


## [v1.11.10] - 2025-12-16

### Changed
- chore(deps): update boto3 and botocore versions (#273) by @Bruno Pacheco in 2df545f
- Clean up CHANGELOG.md by removing old entries by @Quinten in ea9c6c3
- doc: update CHANGELOG.md for v1.11.9 by @LNDS-Sysadmins in 61131c0


## [v1.11.9] - 2025-12-15

### Added
- feat(contact page) Re add contact page url by @Hans-christian in 2cb03da


### Changed
- Add preset and validators to hvd_category field by @Quinten in f1d03dd
- Add hvd_category field to dataset schema by @Quinten in b077596


## [v1.11.8] - 2025-11-17

### Added
- feat(resolved-fields) add more fields which are resolvable by @Hans-christian in e948733


### Changed
- Update requirements.txt by @Quinten in 7df94ac


### Fixed
- fix UT by @Hans-christian in 0644a91


## [v1.11.7] - 2025-11-13

### Changed
- chore(deps): update dependency boto3 to v1.40.71 by @Renovate Bot in 902045a
- chore(deps): update dependency botocore to v1.40.71 (#245) by @LNDS-Sysadmins in c8cdcbb
- chore(deps): update dependency botocore to v1.40.70 by @Renovate Bot in b479a17
- chore(deps): update dependency boto3 to v1.40.70 by @Renovate Bot in 24a07ac
- Apply suggestions from code review by @Hans-Christian in f3115d9
- Update test_translation_utils.py by @Quinten in 090b4fa
- Update translation_utils.py by @Quinten in 6a9cead
- chore(deps): update docker.io/solr docker tag to v9.10.0 by @Renovate Bot in d7de1c1
- chore(deps): update dependency botocore to v1.40.69 by @Renovate Bot in 0d182ea
- chore(deps): update dependency boto3 to v1.40.69 by @Renovate Bot in 2449ccb
- update boto3, botocore, opentelemetry-* by @Rania Hamdani in 7166929
- doc: update CHANGELOG.md for v1.11.6 by @LNDS-Sysadmins in 9372f06


### Fixed
- fix(fluent) remove fluent for some values by @Hans-christian in 6d4a5b8


## [v1.11.6] - 2025-10-30

### Changed
- doc: update CHANGELOG.md for v1.11.5 by @LNDS-Sysadmins in b7ec7c2
- doc: update CHANGELOG.md for v1.11.3 by @LNDS-Sysadmins in 22f47f9


### Fixed
- fix(qualified-attribution) fix qualified attribution by @Hans-christian in 169cd3f


### Removed
- Refactor CHANGELOG.md to remove duplicates by @Hans-Christian in c346a5b


## [v1.11.5] - 2025-10-22

### Changed
- doc: update CHANGELOG.md for v1.11.4 by @LNDS-Sysadmins in 22b9110


### Fixed
- fix(status-translation) fix translation of status by @Hans-Christian in 6c4ee82


## [v1.11.4] - 2025-10-20

### Fixed
- fix(adms:status) Use correct ontology to validate against by @Hans-christian in 1e4d151

## [v1.11.3] - 2025-10-09

### Added
- feat(translate) More translate fields by @Hans-christian in c42bdd8

### Changed
- chore(deps): update dependency botocore to v1.40.48 by @Renovate Bot in 2cb54bf
- chore(deps): update dependency boto3 to v1.40.48 by @Renovate Bot in 43cdcca

## [v1.11.2] - 2025-10-08

### Changed
- chore(deps): update dependency botocore to v1.40.47 by @Renovate Bot in c2e95ad
- chore(deps): update dependency boto3 to v1.40.47 by @Renovate Bot in 4cdae49


### Fixed
- fix(version_notes) Fix version notes by @Hans-christian in 8cf0466


## [v1.11.1] - 2025-10-07

### Added
- feat(multilingual) Add multi lingual support for english and dutch by @Hans-christian in b630983
- feat(gdi_userportal): honor accept-language for enhanced package responses by @Hans-christian in 653c3cc


### Changed
- chore(deps): update dependency botocore to v1.40.46 by @Renovate Bot in c6509cc
- chore(deps): update dependency boto3 to v1.40.46 by @Renovate Bot in 003ec84
- chore(deps): update fsfe/reuse-action action to v6 by @Renovate Bot in 1e71a9a
- Remove duplicate 'spatial_uri' from PACKAGE_REPLACE_FIELDS by @Quinten in f4dd187
- Add translation support for access_services fields by @Quinten in e80d6e3
- doc: update CHANGELOG.md for v1.11.0 by @LNDS-Sysadmins in a9d814d


### Fixed
- fix(facets) correct display of facets in dropdowns by @Hans-christian in 05ccf9c
- fix(versioning) fix versioning by @Hans-christian in 08c2b28


## [v1.11.0] - 2025-09-17

### Changed
- Update CHANGELOG.md by @Hans-Christian in 2cc50ff
- doc: update CHANGELOG.md for v1.10.0 by @LNDS-Sysadmins in 84d68b3


### Fixed
- fix(language) Also parse language to facet translations by @Hans-christian in 101e0c8


## [v1.10.0] - 2025-09-17

### Added
- feat: Use of accept lang instead of CKAN LANG by @Hans-christian in 8bed781


### Changed
- Replace pytz with zoneinfo for timezone handling by @Quinten in 8a3fb32
- chore(deps): update dependency botocore to v1.40.32 by @Renovate Bot in 5a8f2fd
- doc: update CHANGELOG.md for v1.9.0 by @LNDS-Sysadmins in 4d3808f


### Fixed
- fix: add logging for unsupported language by @Hans-christian in 738cdad


## [v1.9.0] - 2025-09-12

### Changed
- doc: update CHANGELOG.md for v1.8.0 by @LNDS-Sysadmins in 6ae4b00


### Fixed
- fix temporal and retention by @Hans-christian in 15be412


## [v1.8.0] - 2025-09-09

### Changed
- Update requirements.txt by @Hans-Christian in 1b4f1d9
- Update requirements.txt by @Hans-Christian in bb21040
- chore(deps): update dependency botocore to v1.40.26 by @Renovate Bot in 26fc0d2
- chore(deps): update opentelemetry monorepo to v1.36.0 by @Renovate Bot in 2f6eaaa
- chore(deps): update aquasecurity/trivy-action action to v0.33.1 by @Renovate Bot in deb1be5
- doc: update CHANGELOG.md for v1.7.0 by @LNDS-Sysadmins in 067c65d


### Fixed
- fix(accesservic) remove override of accesservice by @Hans-christian in 79a3de4


## [v1.7.0] - 2025-09-03

### Changed
- chore(deps): update actions/checkout action to v5 by @Renovate Bot in 94e547f
- chore(deps): update docker.io/solr docker tag to v9.9.0 by @Renovate Bot in ca76d1b
- doc: update CHANGELOG.md for v1.6.0 by @LNDS-Sysadmins in 453acfd
- chore(deps): update dependency boto3 to v1.39.4 by @Renovate Bot in 4ea55bc


## [v1.6.0] - 2025-07-17

### Added
- feat(retention) add missing retention period by @Hans-christian in 9da16ef


### Changed
- Correct datetime flex by @Hans-christian in adc6cce
- chore(deps): update dependency botocore to v1.39.4 by @Renovate Bot in cb8a74d
- doc: update CHANGELOG.md for v1.5.0 (#182) by @github-actions[bot] in c35e22b


## [v1.5.0] - 2025-07-08

### Changed
- chore(deps): update dependency boto3 to v1.39.3 (#178) by @LNDS-Sysadmins in d3b2c37
- chore(deps): update aquasecurity/trivy-action action to v0.32.0 (#181) by @LNDS-Sysadmins in b6dc157
- doc: update CHANGELOG.md for v1.4.0 by @LNDS-Sysadmins in ddde64f


## [v1.4.0] - 2025-07-02

### Added
- feat(dataseries) Dataseries support by @Hans-christian in acff709
- fix(ckan) Correct permissions for CKAN container feat(config) Cleanup test.yaml feat(update) Update all packages to conform ckan 2.11 fix(release) Remove obsolete configuration and update DCAT by @Hans-Christian van der Werf in 9bf3a18


### Changed
- Update requirements.txt by @Hans-Christian in 7bb28d8
- chore(deps): update dependency boto3 to v1.38.34 by @Renovate Bot in 7c007ff
- chore(deps): update opentelemetry monorepo to v1.34.1 by @Renovate Bot in a2c3b7b
- chore(deps): update dependency botocore to v1.38.33 by @Renovate Bot in b81fa54
- chore(deps): update dependency boto3 to v1.38.33 by @Renovate Bot in 3a2fcc4
- chore(deps): update sonarsource/sonarcloud-github-action action to v5 by @Renovate Bot in f771185
- chore(deps): update redis docker tag to v8 by @Renovate Bot in 75032c5
- chore(deps): update aquasecurity/trivy-action action to v0.31.0 by @Renovate Bot in 356d05c
- chore(deps): update dependency botocore to v1.37.38 by @Renovate Bot in 99ac210
- doc: update CHANGELOG.md for v1.3.13 by @LNDS-Sysadmins in 801e3c6


### Fixed
- fix requirements by @Hans-christian in 22daaee
- fix(sonarcloud) fix missing sonarcloud by @Hans-christian in a60aaf1


### Removed
- remove sudo 2 by @Hans-christian in eacbaed
- remove sudo by @Hans-christian in 47414d4
- remove unused methods by @Hans-christian in 6ffedb7


## [v1.3.13] - 2025-04-11

### Added
- feat(ART-14066): fix release process by @jadzlnds in 0c947b2
- feat(ART-14066): fix release process by @jadzlnds in efb98ff
- feat(ART-14066): fix release process by @jadzlnds in 0fc0a80
- feat(ART-14066): fix release process by @jadzlnds in caff023
- feat(time) Use date-time flex instead of dcat time by @Hans-Chrstian in 5130fee


### Changed
- chore(deps): update dependency botocore to v1.37.31 by @Renovate Bot in 87ea9bc
- Update gdi_userportal.yaml by @Hans-Christian in fb3dda0
- 📜 Update CHANGELOG.md for v1.3.4 by @jadzlnds in 6388f80
- chore(deps): update dependency boto3 to v1.37.18 by @Renovate Bot in 6e94752


### Fixed
- fix(release) Remove obsolete depency by @Hans-Chrstian in 8a91eba


## [v1.3.12] - 2025-04-04

### Changed
- chore(deps): update dependency botocore to v1.37.23 by @Renovate Bot in 10deef7
- chore(deps): update dependency pytz to v2025.2 (#159) by @LNDS-Sysadmins in 594334c
- chore(deps): update dependency botocore to v1.37.22 (#158) by @LNDS-Sysadmins in 293312a
- chore(deps): update dependency botocore to v1.37.18 (#157) by @LNDS-Sysadmins in eb735b8
- chore(deps): update dependency boto3 to v1.37.17 (#154) by @LNDS-Sysadmins in 579509f
- chore(deps): update dependency botocore to v1.37.17 (#155) by @LNDS-Sysadmins in bbf5f3c
- chore(deps): update opentelemetry monorepo (#153) by @LNDS-Sysadmins in 535fb50
- chore(deps): update opentelemetry monorepo to v1.31.0 (#138) by @LNDS-Sysadmins in 7351863
- chore(deps): update docker.io/solr docker tag to v9.8.1 (#151) by @LNDS-Sysadmins in f5a8676
- chore(deps): update aquasecurity/trivy-action action to v0.30.0 (#152) by @LNDS-Sysadmins in adee04a
- chore(deps): update dependency pytz to v2025 (#145) by @LNDS-Sysadmins in fcd009b
- chore(deps): update dependency boto3 to v1.36.26 (#143) by @LNDS-Sysadmins in 99d41d5



## [v1.3.11] - 2025-04-04

### Fixed
- fix(ART-12367): fix dcat version by @jadz94 in 74010b8



## [v1.3.10] - 2025-04-04

### Added
- feat(ART-11313): add unit test by @jadz94 in c929c6c
- feat(ART-11313): add unit test by @jadz94 in 9631e58
- feat(ART-11313): update requirements by @jadz94 in 34f3a0f
- feat(ART-11313): update requirements by @jadz94 in 07edb39
- feat(ART-11313): update error handling by @jadz94 in 668a7b6
- feat(ART-11313): update license by @jadz94 in 27b14e1
- feat(ART-11313): add s3 harvester by @jadz94 in 580253e


### Changed
- chore(deps): update docker.io/solr docker tag to v9.8.0 (#141) by @LNDS-Sysadmins in 169737a



## [v1.3.9] - 2025-04-04

### Added
- feat(ART-11336): add dcat_type to normalized fields by @Antoine Dorard in ed9df99
- feat(ART-7222): reorg to fail first for faster processes by @jadz94 in 4b9d351
- feat(ART-7222): add sonar config for coverage collection by @jadz94 in ba53213
- feat(ART-7222): test without unused images to because of memory issue by @jadz94 in 889f79a
- feat(ART-7222): add sonar config for coverage collection by @jadz94 in f229a42
- feat(ART-7222): add sonar config for coverage collection by @jadz94 in 2b60bda
- feat(ART-7222): add sonar config for coverage collection by @jadz94 in 2ef40bb


### Changed
- chore(deps): group opentelemetry PRs (#136) by @Bruno Pacheco in 2efe99a


### Fixed
- fix(ART-11336): reference of dcat_type missing in PACKAGE_REPLACE_FIELDS by @Antoine Dorard in 2a3578b



## [v1.3.8] - 2025-04-04

### Changed
- chore(deps): decrease trivy severity by @Bruno Pacheco in 354e02e


### Fixed
- fix: ART-10739/missing publishers by @Kacem Bechka in c03a58f



## [v1.3.7] - 2025-04-04

### Added
- feat: Update and adopt CKAN DCAT 2.1.0 changes (#127) by @Hans-Christian in 8056579


### Changed
- chore(deps): update dependency opentelemetry-instrumentation-flask to v0.49b2 (#124) by @LNDS-Sysadmins in dc82305
- chore(deps): update dependency opentelemetry-sdk to v1.28.2 (#125) by @LNDS-Sysadmins in 4f9069e
- chore(deps): update aquasecurity/trivy-action action to v0.29.0 by @Renovate Bot in 194a937
- chore(deps): update dependency opentelemetry-instrumentation to v0.49b2 by @Renovate Bot in f3af957
- chore(deps): update dependency opentelemetry-exporter-otlp-proto-http to v1.28.2 by @Renovate Bot in f214ec0
- chore(deps): update dependency opentelemetry-api to v1.28.2 by @Renovate Bot in 4adb500
- chore(deps): update fsfe/reuse-action action to v5 (#120) by @LNDS-Sysadmins in 982c23c
- chore(deps): update dependency opentelemetry-instrumentation-flask to v0.49b1 (#118) by @LNDS-Sysadmins in 45e0e58
- chore(deps): update dependency opentelemetry-sdk to v1.28.1 (#119) by @LNDS-Sysadmins in ffff335
- chore(deps): update dependency opentelemetry-instrumentation to v0.49b1 (#117) by @LNDS-Sysadmins in ab486c6
- chore(deps): update dependency opentelemetry-exporter-otlp-proto-http to v1.28.1 (#116) by @LNDS-Sysadmins in 4eb693c
- chore(deps): update dependency opentelemetry-api to v1.28.1 (#115) by @LNDS-Sysadmins in ec079ea


### Fixed
- fix(Dockerfile): use COPY instead of ADD for secure file handling (#130) by @Hans-Christian in 5aa3ae1



## [v1.3.6] - 2025-04-04

### Changed
- chore(deps): upgrade opentelemetry components by @Bruno Pacheco in de2774d
- chore(deps): update dependency opentelemetry-api to v1.28.0 (#112) by @LNDS-Sysadmins in f4d4074
- chore(deps): update dependency opentelemetry-sdk to v1.28.0 (#114) by @LNDS-Sysadmins in 0c4b3a7
- chore(deps): update dependency opentelemetry-exporter-otlp-proto-http to v1.28.0 (#113) by @LNDS-Sysadmins in cb3411f



## [v1.3.5] - 2025-04-04

### Added
- feat: add language to ckan resource (#110) by @Bruno Pacheco in 202273e


### Changed
- chore(deps): add docker.io to solr base image (#111) by @Bruno Pacheco in dff7113
- chore: add OTEL (#109) by @Bruno Pacheco in a87d022
- chore: use cached trivy db by @Bruno Pacheco in 26ed4a4
- chore: cache trivy db by @Bruno Pacheco in 9a015a7



## [v1.3.4] - 2025-04-04

### Changed
- Update translation_utils.py by @Hans-Christian in 43e482f
- chore(deps): update aquasecurity/trivy-action action to v0.28.0 by @Renovate Bot in 0d28b0c
- chore: update CHANGELOG.md by @Bruno Pacheco in dc0ca52


### Fixed
- fix(translations): populate translations with a fallback language by @Mark Janse in 3c36a98


## [v1.3.3] - 2024-10-14

### Changed
* chore(deps): update aquasecurity/trivy-action action to v0.27.0 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/103
* fix: fix bug themes not normalized when searching datasets duplicates and clutter in display by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/105
* chore: index publisher and creator name in solr by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/106

## [v1.3.2] - 2024-10-09

### Changed
* chore(deps): update aquasecurity/trivy-action action to v0.25.0 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/100
* chore(deps): update aquasecurity/trivy-action action to v0.26.0 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/101
* chore(deps): use solr slim image by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/102

## [v1.3.1] - 2024-09-29

### Changed
* feat: Upgrade to DCAT AP 3 by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/99

## [v1.3.0] - 2024-09-14

### Changed
* feat: Flexible datetime scheming by @Markus92 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/90
* feat(scheming): added Dutch translation to all fields for the Scheming by @Markus92 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/91
* feat: make enhanced package search as post by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/92
* chore: add error handling and logging to enhanced_package_search by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/94

### Removed
* feat(auth): remove Keycloak integration from CKAN and user portal by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/93

## [v1.2.4] - 2024-08-14

### Added
* feat: Enhance creator parsing in DCAT profile and ckan by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/54
* feat: renovate integration by @sehaartuc in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/56
* feat: add Vulnscan by @sehaartuc in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/55
* feat: Enhance creator parsing in DCAT profile and ckan by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/84

### Changed
* chore: change schema to accept multiValues contact points with repeating subfields by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/51
* chore(deps): update fsfe/reuse-action action to v4 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/61
* chore(deps): update docker/build-push-action action to v6 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/60
* chore(deps): update docker/metadata-action digest to a64d048 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/58
* chore(deps): update docker/login-action digest to 0d4c9c5 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/57
* chore(deps): update oss-review-toolkit/ort-ci-github-action digest to 81698a9 by @LNDS-Sysadmins in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/59
* feat(solr-schema): Add multi-valued creator field with subfields for … by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/89


## [v1.2.3] - 2024-05-23

## Changed
* chore: change schema to accept multiValues contact points with repeating subfields by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/51

## [v1.2.2] - 2024-04-17

### Fixed
* fix: replace spatial_uri str value by ValueLabel by @brunopacheco1
* ci: fix registry push permissions for releases by @brunopacheco1

## [v1.2.1] - 2024-04-16

### Fixed
* fix: fix empty values handling by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/47

## [v1.2.0] - 2024-04-16

### Added
* chore: `enhanced_package_show` and `enhanced_package_show`  endpoints by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/45 as per https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/issues/43

## [v1.1.2] - 2024-04-04

### Removed
* chore!: drop `*_list` endpoints by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/42

### Fixed
* fix: rename deprecated; fix typos by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/41

## [v1.1.1] - 2024-04-02

### Fixed
* fix: fix dcat ap fields indexation by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/40

## [V1.1.0] - 2024-03-25

### Added
* feat: new endpoint to map urls to labels by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/37

### Fixed
* fix: replace deprecated typos by @a-nayden in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/37

## [v1.0.1] - 2024-03-01

### Added
* chore: #10 add licenses and copyrights by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/32

### Fixed
* fix(theme-fetcher): handle empty iterable in theme reduction process by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/36

## [v1.0.0] - 2024-01-30

### Added

* Setup CKAN extension for GDI - User Portal by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/1
* Update LICENSE by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/2
* Feature/ckan UI by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/3
* Feature/ckan UI by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/4
* Create ort.yml by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/8
* Enable OIDC PKCE by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/12
* 14 dynamically load data in frond end by @hcvdwerf in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/15
* Add fields to scheming_package_show by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/16
* Add link to harvest view for sys admins by @inderps in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/20
* Endpoints listing unique values by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/22
* check key existence before trying to get the value from a dataset for… by @admy7 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/24
* chore: add CI/CD and changelog by @brunopacheco1 in https://github.com/GenomicDataInfrastructure/gdi-userportal-ckanext-gdi-userportal/pull/31
