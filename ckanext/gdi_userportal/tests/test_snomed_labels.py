# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The starter labels that migration 010 seeds for SNOMED concepts.

Plain files only: no CKAN, no database. The migration file imports its helpers when it runs.
"""

import importlib.util
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
VERSIONS = PACKAGE / "migrations" / "versions"
MIGRATION = VERSIONS / "010_snomed_labels.py"
CSV_FILE = VERSIONS / "010_snomed_labels.csv"


def _rows():
    import csv

    with open(CSV_FILE, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_migration_follows_the_value_list_migration():
    spec = importlib.util.spec_from_file_location("migration_010", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "010_snomed_labels"
    assert module.down_revision == "009_health_ri_value_list_translations"


def test_every_term_is_a_snomed_iri_with_an_english_and_a_dutch_label():
    by_term = {}
    for row in _rows():
        by_term.setdefault(row["term"], set()).add(row["lang_code"])

    assert by_term
    for term, languages in by_term.items():
        assert re.fullmatch(r"http://snomed\.info/id/\d{6,18}", term), term
        assert languages == {"en", "nl"}, term


def test_a_label_is_seeded_once_per_term_and_language():
    keys = [(row["term"], row["lang_code"]) for row in _rows()]

    assert len(keys) == len(set(keys))


def test_no_label_is_blank():
    assert all(row["term_translation"].strip() for row in _rows())


def test_the_csv_names_its_license():
    sidecar = CSV_FILE.with_name(CSV_FILE.name + ".license").read_text(encoding="utf-8")

    assert "SNOMED" in sidecar
    assert (PACKAGE.parent.parent / "LICENSES" / "LicenseRef-SNOMED-CT-Affiliate-License.txt").is_file()
