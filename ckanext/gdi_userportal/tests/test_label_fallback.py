# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The label of a term: the language of the request, then English, then Dutch, then the term itself."""

from unittest.mock import patch

import pytest

from ckanext.gdi_userportal.logic.action import translation_utils

ROWS = [
    {"term": "both", "term_translation": "Both-nl", "lang_code": "nl"},
    {"term": "both", "term_translation": "Both-en", "lang_code": "en"},
    {"term": "dutch-only", "term_translation": "Alleen-nl", "lang_code": "nl"},
    {"term": "french", "term_translation": "Tout-en", "lang_code": "en"},
]


@pytest.fixture
def translate():
    def run(lang):
        with patch.object(translation_utils.toolkit, "get_action", return_value=lambda context, data: ROWS):
            return translation_utils.get_translations(["both", "dutch-only", "french", "none"], lang=lang)

    return run


def test_english_wins_over_dutch_when_the_language_of_the_request_has_no_label(translate):
    assert translate("de")["both"] == "Both-en"


def test_dutch_is_used_when_there_is_no_english_label(translate):
    assert translate("de")["dutch-only"] == "Alleen-nl"


def test_the_language_of_the_request_wins(translate):
    assert translate("nl")["both"] == "Both-nl"
    assert translate("nl")["dutch-only"] == "Alleen-nl"


def test_a_term_without_a_label_has_no_entry(translate):
    assert "none" not in translate("de")
