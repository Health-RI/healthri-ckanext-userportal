<!--
SPDX-FileCopyrightText: 2024 PNED G.I.E.

SPDX-License-Identifier: CC-BY-4.0
-->

![release workflow](https://github.com/Health-RI/healthri-ckanext-userportal/actions/workflows/release.yml/badge.svg)
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=Health-RI_healthri-ckanext-userportal&metric=coverage)](https://sonarcloud.io/summary/new_code?id=Health-RI_healthri-ckanext-userportal)
![test workflow](https://github.com/Health-RI/healthri-ckanext-userportal/actions/workflows/ci.yml/badge.svg)
[![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=Health-RI_healthri-ckanext-userportal&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=Health-RI_healthri-ckanext-userportal)
[![GitHub contributors](https://img.shields.io/github/contributors/Health-RI/healthri-ckanext-userportal)](https://github.com/Health-RI/healthri-ckanext-userportal/graphs/contributors)
[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](CODE_OF_CONDUCT.md)

# ckanext-gdi-userportal

CKAN extension of the GDI User Portal. It holds the metadata profiles of the catalogue (the portal's own model
and HealthDCAT-AP Release 8), the dataset schema generated from them, the Solr indexing of datasets, the
translation of controlled vocabulary codes into labels for the API, and the profile conformance report.

The profiles, the schema and the Solr fields are described in
[ckanext/gdi_userportal/profile_packs/README.md](ckanext/gdi_userportal/profile_packs/README.md).

## Requirements

Developed and tested against CKAN 2.11 with ckanext-scheming, ckanext-fluent, ckanext-harvest,
ckanext-dataset-series and ckanext-dcat installed; the image of `healthri-ckan-docker` installs them.
The Python dependencies in `pyproject.toml` are only the packages this extension imports itself.

## Installation

To install ckanext-gdi-userportal:

1. Activate your CKAN virtual environment, for example:

     . /usr/lib/ckan/default/bin/activate

2. Clone the source and install it into the virtualenv:

       git clone https://github.com/Health-RI/healthri-ckanext-userportal.git
       cd healthri-ckanext-userportal
       pip install -e .

3. Add `gdi_userportal` to the `ckan.plugins` setting in your CKAN config file (by default
   `/etc/ckan/default/ckan.ini`).

4. Restart CKAN. For example if you've deployed CKAN with Apache on Ubuntu:

       sudo service apache2 reload

In the GDI User Portal stack the plugin is installed and configured by
[healthri-ckan-docker](https://github.com/Health-RI/healthri-ckan-docker); the
metadata profiles are selected there with `GDI_METADATA_PROFILES`.

## Config settings

| Option | Default | Meaning |
|---|---|---|
| `ckanext.gdi_userportal.intro_text` | none | Introduction text shown on the portal. Readable without signing in. |
| `ckanext.gdi_userportal.show_empty_properties` | `false` | Dataset and distribution pages also list the properties that have no value, with a dash. Environment variable: `CKANEXT__GDI_USERPORTAL__SHOW_EMPTY_PROPERTIES`. See the profile packs README, "Empty properties". |

### CSRF behind a gateway

CKAN's CSRF protection (Flask-WTF) refuses an https form POST whose `Referer` is not `https://<Host>/`. Behind a
gateway that sends the internal name as `Host`, that refuses every form POST (a 400, whoever is signed in). When
`ckan.site_url` is an https URL, the plugin replaces that check by one that also accepts the origin of
`ckan.site_url` (`ckanext/gdi_userportal/csrf_origin.py`). The token check, and the refusal of a missing or foreign
`Referer`, stay. Nothing is installed when `ckan.site_url` is not https or when `WTF_CSRF_SSL_STRICT` is already off.

## Developer installation

To install ckanext-gdi-userportal for development, activate your CKAN virtualenv and do:

    git clone https://github.com/Health-RI/healthri-ckanext-userportal.git
    cd healthri-ckanext-userportal
    pip install -e '.[dev]'

CI installs the same way with [uv](https://docs.astral.sh/uv/): `uv pip install --system -e '.[dev]'`.

Needed services, for a local CKAN:

Postgres:

    docker run -d \
      --name ckan-postgres \
      -e POSTGRES_USER=ckan_default \
      -e POSTGRES_PASSWORD=password \
      -e POSTGRES_DB=ckan_default \
      -v /path/to/your/data:/var/lib/postgresql/data \
      -p 5432:5432 \
      postgres

Solr: build the image from `solr/Dockerfile` in this repository. The core's schema is `solr/schema.xml`; the
dataset fields are added to it from the profiles when CKAN starts (see the profile packs README, "Solr schema").

Redis:

    docker run --name ckan-redis -p 6379:6379 -d redis:7

Add a new ckan.ini in your local repository and add the below values:

     sqlalchemy.url = postgresql://ckan_default:password@localhost:5432/ckan_default
     ckanext.dcat.rdf.profiles = euro_dcat_ap
     ckan.harvest.s3_rdf.aws_access_key = changeme
     ckan.harvest.s3_rdf.aws_secret_key = changeme

Full stack with Docker Compose: see the README of
[healthri-ckan-docker](https://github.com/Health-RI/healthri-ckan-docker).

## Configure User login

     ckan sysadmin add <username>    # Replace <username> with the actual username you want to create

## DB Set UP

To initialize local db:

     ckan db init

To initialize db with harvester tables:

     ckan db upgrade -p harvest

To clean the db:

     ckan db clean

## Term Translation Migrations

Versioned migrations load the translations of controlled vocabulary terms into CKAN's `term_translation` table.
They run on container startup, after the CKAN database upgrade.

For details, see [docs/term_translation_migrations.md](docs/term_translation_migrations.md).

Quick commands:

```bash
# Check migration status
docker exec <ckan-container> ckan gdi-userportal translations status

# Run all pending migrations manually
docker exec <ckan-container> ckan gdi-userportal translations migrate
```

### Labels for terms that have none (CSV import)

Some terms come without a label in any vocabulary we ship: SNOMED CT concepts such as `http://snomed.info/id/22298006`
(health condition of interest, anatomical location covered) have no open service to ask for one. Their labels are kept
in a CSV file somebody maintains, one row per term and language, with the same columns as the migrations:

```csv
term,term_translation,lang_code
http://snomed.info/id/22298006,Myocardial infarction,en
http://snomed.info/id/22298006,Hartinfarct,nl
```

```bash
# Check the file and see what would be written
docker exec -i <ckan-container> sh -c 'cat > /tmp/labels.csv' < labels.csv
docker exec <ckan-container> ckan gdi-userportal translations import /tmp/labels.csv --dry-run
# Write it (an existing label of the same term and language is replaced, nothing is deleted)
docker exec <ckan-container> ckan gdi-userportal translations import /tmp/labels.csv
# Make the datasets findable by the new labels
docker exec <ckan-container> ckan gdi-userportal search-index rebuild
```

The labels are shown in the API (`{value, label}`) and indexed in every language, so a dataset is found by the English and
by the Dutch word whatever the language of the request.

## Search indexing

The Solr fields of a dataset and the free-text field are derived from the dataset schema and the `solr` keys of its
fields. Which fields are searched as free text, how translated labels get into the index and what to run after a
change are described in the profile packs README, sections "What the indexing writes" and "Searching".

After a change to the indexing or to the translations, rebuild the search index:

```bash
docker exec <ckan-container> ckan -c /srv/app/ckan.ini gdi-userportal search-index rebuild
```

## Tests

To run the tests, do:

    pytest --ckan-ini=test.ini

The profile pack tests in `ckanext/gdi_userportal/tests/profile_packs` need only PyYAML, SQLAlchemy and pytest; see
the profile packs README, "Running it".

## Translation catalogues

The message catalogue lives in `ckanext/gdi_userportal/i18n/` (`babel.cfg` says which files are extracted). Run
these from the repository root, in an environment with the extension installed (Babel comes with CKAN):

    pybabel extract -F babel.cfg -k translate -k isPlural -c TRANSLATORS: -w 80 \
      -o ckanext/gdi_userportal/i18n/ckanext-gdi_userportal.pot .
    pybabel init -i ckanext/gdi_userportal/i18n/ckanext-gdi_userportal.pot -d ckanext/gdi_userportal/i18n \
      -D ckanext-gdi_userportal -l <locale>
    pybabel update -i ckanext/gdi_userportal/i18n/ckanext-gdi_userportal.pot -d ckanext/gdi_userportal/i18n \
      -D ckanext-gdi_userportal --previous
    pybabel compile -d ckanext/gdi_userportal/i18n -D ckanext-gdi_userportal --statistics

`extract` writes the template, `init` creates a catalogue for a new locale, `update` merges the template into the
existing catalogues and `compile` builds the `.mo` files CKAN loads.

## Releasing

A release is made by hand: Actions > Release > Run workflow, on the default branch.

1. Choose `bump`: `patch`, `minor` or `major`. The new version is the latest `vX.Y.Z` tag raised by that part; the
   first release is 1.0.0. Tags of the forks (`upstream/*`) are ignored.
2. Run it once with `dry_run` ticked. It refuses unless `test-summary` passed on the commit, builds and scans the
   Solr image, and shows the version and the release commit. It publishes nothing.
3. Run it again with `dry_run` unticked. It writes the version into `pyproject.toml` on a release commit, pushes
   `ghcr.io/health-ri/healthri-solr` with the tags `X.Y.Z`, `X.Y` and the commit SHA (with SBOM and provenance),
   tags the commit `vX.Y.Z` and creates the GitHub release with the generated notes as changelog.

The default branch is not changed: the release commit is reachable from the tag only, and `main` keeps the
placeholder version `0.0.0`. The tag is pushed last, so a failed scan leaves no tag behind.

## License

This work is licensed under multiple licenses. Because keeping this section up-to-date is challenging, here is a brief summary as of January 2024:

- All original source code is licensed under [Apache-2.0](./LICENSES/Apache-2.0.txt).
- All documentation is licensed under [CC-BY-4.0](./LICENSES/CC-BY-4.0.txt).
- Some configuration and data files are licensed under [CC-BY-4.0](./LICENSES/CC-BY-4.0.txt).
- For more accurate information, check the individual files.
