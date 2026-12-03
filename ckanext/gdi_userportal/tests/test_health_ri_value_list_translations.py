# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The labels that migration 009 seeds for the value lists of the Health-RI metadata model 2.1.0.

Plain files only: no CKAN, no database. The migration file imports its helpers when it runs.
"""

import csv
import importlib.util
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parent.parent
MIGRATION = PACKAGE / "migrations" / "versions" / "009_health_ri_value_list_translations.py"
CSV_FILE = PACKAGE / "migrations" / "versions" / "009_health_ri_value_list_translations.csv"
FRAGMENT = PACKAGE / "profile_packs" / "fragments" / "hri_additions.yaml"
VALUE_LIST_FIELDS = ("has_topic", "measurement_technique")


def _seeded():
    with open(CSV_FILE, encoding="utf-8", newline="") as f:
        return [(row["term"], row["term_translation"], row["lang_code"]) for row in csv.DictReader(f)]


def _choices():
    fields = yaml.safe_load(FRAGMENT.read_text(encoding="utf-8"))["dataset_fields"]
    return {
        choice["value"]: choice["label"]
        for field in fields
        if field["field_name"] in VALUE_LIST_FIELDS
        for choice in field["choices"]
    }


def test_migration_follows_the_vocabulary_migration():
    # By path: the package of the migrations imports CKAN
    spec = importlib.util.spec_from_file_location("migration_009", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "009_health_ri_value_list_translations"
    assert module.down_revision == "008_vocabulary_translations"


def test_every_value_of_the_two_lists_has_an_english_label():
    seeded = {term: label for term, label, lang in _seeded() if lang == "en"}

    assert seeded == _choices()
    assert len(seeded) == 9 + 27


def test_only_english_labels_are_seeded():
    assert {lang for _, _, lang in _seeded()} == {"en"}


def test_a_term_is_seeded_once():
    terms = [term for term, _, _ in _seeded()]

    assert len(terms) == len(set(terms))


def test_the_csv_carries_the_license_of_the_value_lists():
    sidecar = CSV_FILE.with_name(CSV_FILE.name + ".license").read_text(encoding="utf-8")

    assert "SPDX-License-Identifier: CC-BY-4.0" in sidecar
