# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""One name per agent, for the filter on the name of a publisher or of an attribution agent.

An agent has a ``name`` and a ``name_translated`` (a text per language). The filter must show one entry per agent, not
one per language, so the value of the filter is the ``name``, or, when there is none, the best of the translations:
English, then Dutch, then the first. The other translations are stored as labels of that value (CKAN's
``term_translation``, as the labels of every term), so the filter shows the name in the language of the request, with the
same fallbacks: the language of the request, then English, then Dutch, then the value itself.
"""

from typing import Any, Dict, Iterable, List, Mapping, Optional

from ckanext.gdi_userportal.profile_packs import schema_fields

FALLBACK_LANGUAGES = ("en", "nl")


def _decoded(value: Any) -> Any:
    import json

    if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def texts_per_language(value: Any) -> Dict[str, str]:
    """``{language: text}`` of a ``name_translated`` value; empty texts are left out."""
    value = _decoded(value)
    if not isinstance(value, Mapping):
        return {}
    return {str(language): text.strip() for language, text in value.items() if isinstance(text, str) and text.strip()}


def best_name(translated: Any) -> Optional[str]:
    """The text of a ``name_translated`` value to use as the name: English, then Dutch, then the first."""
    texts = texts_per_language(translated)
    for language in FALLBACK_LANGUAGES:
        if language in texts:
            return texts[language]
    return next(iter(texts.values()), None)


def name_of(row: Mapping) -> Optional[str]:
    """The name of an agent row: its ``name``, else the best of its translations."""
    name = row.get("name")
    if isinstance(name, str) and name.strip():
        return name.strip()
    return best_name(row.get("name_translated"))


def _agent_rows(node: Any, path: List[str]) -> Iterable[Mapping]:
    node = _decoded(node)
    if isinstance(node, (list, tuple)):
        for item in node:
            yield from _agent_rows(item, path)
    elif isinstance(node, Mapping):
        if not path:
            yield node
        else:
            yield from _agent_rows(node.get(path[0]), path[1:])


def labels_of_names(document: Mapping, fields: Iterable[Mapping]) -> List[dict]:
    """The rows ``{term, term_translation, lang_code}`` that show the name of every agent of a dataset in each language
    it is written in: the term is the name the filter uses, the label the text of that language. A language whose text
    is the name itself gets a row too: without it a request in that language would fall back on another language."""
    rows: Dict[tuple, dict] = {}
    for path, field in schema_fields.walk(fields):
        if not schema_fields.is_agent(field):
            continue
        for agent in _agent_rows(document.get(path[0]), list(path[1:])):
            name = name_of(agent)
            if not name:
                continue
            for language, text in texts_per_language(agent.get("name_translated")).items():
                rows[(name, language)] = {"term": name, "term_translation": text, "lang_code": language}
    return list(rows.values())
