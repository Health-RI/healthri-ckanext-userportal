# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Add Dutch labels for the domain of the data (edam:has_topic) of the Health-RI metadata model 2.1.0

Migration 009 holds the English labels of the value list. The Dutch labels are written down by hand, not taken from
EDAM or MeSH: have them checked by someone who knows the terms before relying on them.

Revision ID: 011_domain_of_the_data_dutch_labels
Revises: 010_snomed_labels
Create Date: 2026-12-22 14:00:00
"""

from typing import Union

# revision identifiers
revision: str = "011_domain_of_the_data_dutch_labels"
down_revision: Union[str, None] = "010_snomed_labels"
description: str = "Add Dutch labels for the domain of the data (edam:has_topic) of the Health-RI model 2.1.0"


def upgrade() -> int:
    """Apply the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import bulk_insert_translations, load_csv

    translations = load_csv("011_domain_of_the_data_dutch_labels.csv")
    return bulk_insert_translations(translations)


def downgrade() -> int:
    """Revert the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import (
        delete_translations_by_terms,
        load_csv,
    )

    translations = load_csv("011_domain_of_the_data_dutch_labels.csv")
    return delete_translations_by_terms(translations)
