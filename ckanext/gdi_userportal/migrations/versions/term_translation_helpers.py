# SPDX-FileCopyrightText: 2024 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Helper utilities for term translation migrations.

Provides reusable functions for loading seed data and executing
database operations in migration version files.

Available functions:
- load_csv: Load translations from a CSV file
- read_csv: Read and check a CSV file somebody maintains (the import command)
- bulk_insert_translations: Insert/update translations (UPSERT)
- bulk_delete_translations: Delete translations by term and lang_code
- delete_translations_by_terms: Delete translations based on a translations list
"""

import csv
import logging
import os
import re
from typing import List, Tuple

from sqlalchemy import text
from ckan import model

log = logging.getLogger(__name__)


def get_versions_path() -> str:
    """Get the path to the versions directory."""
    return os.path.dirname(__file__)


def load_csv(filename: str) -> List[Tuple[str, str, str]]:
    """
    Load translations from a CSV file in the versions directory.
    
    Args:
        filename: Name of the CSV file (e.g., "001_initial_translations.csv")
        
    Returns:
        List of (term, translation, lang_code) tuples
    """
    csv_path = os.path.join(get_versions_path(), filename)
    translations = []
    
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            term = row.get("term", "").strip()
            translation = row.get("term_translation", "").strip()
            lang_code = row.get("lang_code", "").strip()
            if term and translation and lang_code:
                translations.append((term, translation, lang_code))
    
    log.info(f"Loaded {len(translations)} translations from {filename}")
    return translations


_LANG_CODE = re.compile(r"^[A-Za-z]{2,3}([_-][A-Za-z0-9]{2,8})*$")


def read_csv(path: str) -> Tuple[List[Tuple[str, str, str]], List[str]]:
    """
    Read translations from any CSV file with the columns ``term``, ``term_translation`` and ``lang_code``.

    Unlike ``load_csv`` (the seed files of the migrations, trusted) this is for a file somebody maintains, so it
    reports what is wrong with it: a missing column, a row with an empty cell, a language code that is not one.

    Returns:
        ``(rows, problems)``: the (term, translation, lang_code) tuples that are fine, and a text per problem.
    """
    rows: List[Tuple[str, str, str]] = []
    problems: List[str] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = {"term", "term_translation", "lang_code"} - set(reader.fieldnames or [])
        if missing:
            return [], ["the header lacks the column(s) %s (term,term_translation,lang_code)" % ", ".join(sorted(missing))]
        for number, row in enumerate(reader, start=2):
            term = (row.get("term") or "").strip()
            translation = (row.get("term_translation") or "").strip()
            lang_code = (row.get("lang_code") or "").strip()
            if not (term or translation or lang_code):
                continue
            if not (term and translation and lang_code):
                problems.append("line %d: term, term_translation and lang_code must all be filled" % number)
            elif not _LANG_CODE.match(lang_code):
                problems.append("line %d: '%s' is not a language code (use en, nl, ...)" % (number, lang_code))
            else:
                rows.append((term, translation, lang_code))
    return rows, problems


def bulk_insert_translations(translations: List[Tuple[str, str, str]]) -> int:
    """
    Insert or update translations in the term_translation table.
    
    Uses UPSERT (INSERT ... ON CONFLICT DO UPDATE) for efficiency.
    
    Args:
        translations: List of (term, translation, lang_code) tuples
        
    Returns:
        Number of translations applied
    """
    if not translations:
        return 0
    
    engine = model.meta.engine
    
    upsert_sql = text("""
        INSERT INTO term_translation (term, term_translation, lang_code)
        VALUES (:term, :translation, :lang_code)
        ON CONFLICT (term, lang_code) DO UPDATE SET
            term_translation = EXCLUDED.term_translation
    """)
    
    count = 0
    with engine.begin() as conn:
        for term, translation, lang_code in translations:
            conn.execute(upsert_sql, {
                "term": term,
                "translation": translation,
                "lang_code": lang_code
            })
            count += 1

    log.info(f"Inserted/updated {count} translations")
    return count


def bulk_delete_translations(removals: List[Tuple[str, str]]) -> int:
    """
    Delete translations from the term_translation table.
    
    Args:
        removals: List of (term, lang_code) tuples to remove
        
    Returns:
        Number of translations removed
    """
    if not removals:
        return 0
    
    engine = model.meta.engine
    
    delete_sql = text("""
        DELETE FROM term_translation
        WHERE term = :term AND lang_code = :lang_code
    """)
    
    count = 0
    with engine.begin() as conn:
        for term, lang_code in removals:
            result = conn.execute(delete_sql, {
                "term": term,
                "lang_code": lang_code
            })
            count += result.rowcount

    log.info(f"Deleted {count} translations")
    return count


def delete_translations_by_terms(translations: List[Tuple[str, str, str]]) -> int:
    """
    Delete translations based on the translations list (for downgrade).
    
    Args:
        translations: List of (term, translation, lang_code) tuples
        
    Returns:
        Number of translations removed
    """
    removals = [(term, lang_code) for term, _, lang_code in translations]
    return bulk_delete_translations(removals)
