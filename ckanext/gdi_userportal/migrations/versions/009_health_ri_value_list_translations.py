# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Add English labels for the Health-RI value lists (domain of the data and measurement technique)

The labels are those of the value lists of the Health-RI metadata model 2.1.0 (CC-BY-4.0, see the sidecar
of the CSV). The model gives no Dutch labels, so none are seeded.

Revision ID: 009_health_ri_value_list_translations
Revises: 008_vocabulary_translations
Create Date: 2026-12-03 12:00:00
"""

from typing import Union

# revision identifiers
revision: str = "009_health_ri_value_list_translations"
down_revision: Union[str, None] = "008_vocabulary_translations"
description: str = "Add English labels for the Health-RI value lists (domain of the data, measurement technique)"


def upgrade() -> int:
    """Apply the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import bulk_insert_translations, load_csv

    translations = load_csv("009_health_ri_value_list_translations.csv")
    return bulk_insert_translations(translations)


def downgrade() -> int:
    """Revert the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import (
        delete_translations_by_terms,
        load_csv,
    )

    translations = load_csv("009_health_ri_value_list_translations.csv")
    return delete_translations_by_terms(translations)
