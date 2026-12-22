# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The Dutch labels that migration 011 seeds for the domain of the data (the has_topic value list).

Plain files only: no CKAN, no database. The migration file imports its helpers when it runs.
"""

import csv
import importlib.util
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
VERSIONS = PACKAGE / "migrations" / "versions"
MIGRATION = VERSIONS / "011_domain_of_the_data_dutch_labels.py"


def _rows(name):
    with open(VERSIONS / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_migration_follows_the_snomed_migration():
    spec = importlib.util.spec_from_file_location("migration_011", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "011_domain_of_the_data_dutch_labels"
    assert module.down_revision == "010_snomed_labels"


def test_every_term_has_a_dutch_label_and_an_english_one_in_migration_009():
    english = {
        row["term"]
        for row in _rows("009_health_ri_value_list_translations.csv")
        if row["lang_code"] == "en"
    }
    dutch = _rows("011_domain_of_the_data_dutch_labels.csv")

    assert len(dutch) == 9  # the nine terms of edam-has-topic.tsv of the model 2.1.0
    for row in dutch:
        assert row["lang_code"] == "nl"
        assert row["term_translation"].strip()
        assert row["term"] in english, row["term"]


def test_a_label_is_seeded_once_per_term_and_language():
    keys = [(row["term"], row["lang_code"]) for row in _rows("011_domain_of_the_data_dutch_labels.csv")]

    assert len(keys) == len(set(keys))
