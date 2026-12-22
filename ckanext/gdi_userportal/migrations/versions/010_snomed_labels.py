# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Add English and Dutch labels for a starter set of SNOMED CT concepts

SNOMED IRIs come from the harvested metadata (health condition of interest, anatomical location covered) and
hold no label, so a search for the name of a concept finds nothing. These are common conditions and body
structures. More are added with `ckan gdi-userportal translations import <csv>`, or by a new migration of this kind.

The labels are written down by hand, not read from SNOMED: have them checked against the SNOMED CT browser and
the Dutch edition before relying on them. SNOMED CT is licensed (see the sidecar of the CSV).

Revision ID: 010_snomed_labels
Revises: 009_health_ri_value_list_translations
Create Date: 2026-12-22 12:00:00
"""

from typing import Union

# revision identifiers
revision: str = "010_snomed_labels"
down_revision: Union[str, None] = "009_health_ri_value_list_translations"
description: str = "Add English and Dutch labels for a starter set of SNOMED CT concepts"


def upgrade() -> int:
    """Apply the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import bulk_insert_translations, load_csv

    translations = load_csv("010_snomed_labels.csv")
    return bulk_insert_translations(translations)


def downgrade() -> int:
    """Revert the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import (
        delete_translations_by_terms,
        load_csv,
    )

    translations = load_csv("010_snomed_labels.csv")
    return delete_translations_by_terms(translations)
