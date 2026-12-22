# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Add the labels of the filters of the Health-RI metadata model 2.1.0 that have none

The discovery service shows a filter under the label that CKAN's term_translation gives its facet field. The filters of
the property list that were not filters before (the domain of the data, the anatomical location, ...) had none, so the
filter panel showed the name of the Solr field. The Dutch labels are written down by hand: have them checked.

Revision ID: 012_filter_labels
Revises: 011_domain_of_the_data_dutch_labels
Create Date: 2026-12-22 15:00:00
"""

from typing import Union

# revision identifiers
revision: str = "012_filter_labels"
down_revision: Union[str, None] = "011_domain_of_the_data_dutch_labels"
description: str = "Add the labels of the filters of the Health-RI model 2.1.0 that have none"


def upgrade() -> int:
    """Apply the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import bulk_insert_translations, load_csv

    translations = load_csv("012_filter_labels.csv")
    return bulk_insert_translations(translations)


def downgrade() -> int:
    """Revert the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import (
        delete_translations_by_terms,
        load_csv,
    )

    translations = load_csv("012_filter_labels.csv")
    return delete_translations_by_terms(translations)
