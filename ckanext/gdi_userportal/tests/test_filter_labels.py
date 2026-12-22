# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The labels of the filters that migration 012 seeds. Plain files only: no CKAN, no database."""

import csv
import importlib.util
from pathlib import Path

VERSIONS = Path(__file__).resolve().parent.parent / "migrations" / "versions"


def _rows():
    with open(VERSIONS / "012_filter_labels.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_migration_follows_the_dutch_labels_migration():
    spec = importlib.util.spec_from_file_location("migration_012", VERSIONS / "012_filter_labels.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "012_filter_labels"
    assert module.down_revision == "011_domain_of_the_data_dutch_labels"


def test_every_filter_has_an_english_and_a_dutch_label_once():
    by_term = {}
    for row in _rows():
        assert row["term_translation"].strip()
        by_term.setdefault(row["term"], []).append(row["lang_code"])

    assert by_term
    for term, languages in by_term.items():
        assert sorted(languages) == ["en", "nl"], term


def test_the_filters_that_had_no_label_are_covered():
    terms = {row["term"] for row in _rows()}

    assert {"has_topic", "anatomical_location_covered", "health_condition_of_interest", "measurement_technique"} <= terms
    assert {"publisher_type", "creator_type", "was_generated_by_dct_type", "alternate_identifier_notation"} <= terms
