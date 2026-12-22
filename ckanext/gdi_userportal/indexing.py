# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The part of ``before_dataset_index`` that follows the generated dataset schema.

CKAN hands the indexer a dataset whose list fields are JSON text (``'["a", "b"]'``) and whose repeating
fields are lists of objects, which scheming turns into one ``extras_<field>__<subfield>`` text field each
once this plugin has run. Solr can neither filter nor facet on those, so the plugin writes plain
multi valued Solr fields of its own. Which ones it writes is not decided here but by the ``solr`` key of
the fields in the schema (``README.md``, section "Solr schema"):

``flatten``
    the subfields of a repeating field that get a Solr field each, ``<prefix>_<subfield>``; a dotted path
    reaches into a subfield that has subfields itself;
``prefix``
    the start of those names when it is not the name of the field;
``text``
    whether the field is searched as free text: it is, unless it says ``text: false``. Every text in it (every
    language, every subfield) goes into Solr's free-text field, and for a URI or code that has translations
    (CKAN's ``term_translation``) its labels in every language too, so that "Utrecht" finds a dataset that has
    ``.../place/NLD_UTC`` in a property. The JSON text CKAN made of the field (``extras_<field>``) and the objects
    of a repeating field are not indexed: Solr would search their braces and keys (``free_text_all``);
``canonical_prefix``
    the URI prefix the values of the field are indexed with: a value that starts with the same prefix in the other
    scheme (``https`` for ``http``) gets this one, and doubles go (``canonicalise_uris``);
``multiple: false``
    the Solr field holds one value although the scheming field is a list: the first value is kept. It is for a
    field that CKAN itself defines as one value (``url``); a field of a profile is multi valued in Solr whatever
    the profile says (``multiple: true``), so a filter on it does not change with the profile.

A multilingual keyword field (preset ``fluent_tags``, named ``<x>_translated``) adds its keywords to ``<x>``
(``merge_translated_keywords``): no mark is needed, as for the free text.

A field that holds a list and has no repeating subfields has its JSON text decoded to a real list, unless it says
``decode: false``: a plugin that runs after this one reads the text (ckanext-dataset-series reads ``in_series``).

Standard library only: the functions take the schema fields and the document and know no field name.
"""

from __future__ import annotations

import json
from typing import Any, Iterable, List, Mapping, Optional, Tuple

from ckanext.gdi_userportal import agent_names
from ckanext.gdi_userportal.profile_packs import schema_fields

EXTRAS_PREFIX = "extras_"


def _decode(value: Any) -> Any:
    """A JSON text holding a list or an object as that list or object; anything else as it is."""
    if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
        try:
            decoded = json.loads(value)
        except ValueError:
            return value
        if isinstance(decoded, (list, dict)):
            return decoded
    return value


def _is_empty(value: Any) -> bool:
    """Whether a value holds nothing: None, an empty text, an empty list or object. 0 and False are values."""
    return value is None or (isinstance(value, (str, list, tuple, Mapping)) and len(value) == 0)


def values_of(value: Any) -> List[Any]:
    """The values of a subfield: one, a list, or a JSON text holding a list. Empty values are left out."""
    value = _decode(value)
    if isinstance(value, (list, tuple)):
        return [item for item in value if not _is_empty(item)]
    return [] if _is_empty(value) else [value]


def _strings(node: Any) -> List[str]:
    """Every string in a value, however deep it is nested in lists and objects."""
    if isinstance(node, str):
        return [node] if node else []
    if isinstance(node, (list, tuple)):
        return [text for item in node for text in _strings(item)]
    if isinstance(node, Mapping):
        return [text for item in node.values() for text in _strings(item)]
    return []


def _leaf(node: Any) -> List[Any]:
    """What a path ends in: a value, the values of a list; an object stands for its name."""
    node = _decode(node)
    if isinstance(node, (list, tuple)):
        return [value for item in node for value in _leaf(item)]
    if isinstance(node, Mapping):
        return _strings(node.get("name"))
    return [] if _is_empty(node) else [node]


def _collect(node: Any, path: Tuple[str, ...]) -> List[Any]:
    """The values at ``path`` below ``node``, through lists and JSON texts on the way."""
    if not path:
        return _leaf(node)
    node = _decode(node)
    if isinstance(node, (list, tuple)):
        return [value for item in node for value in _collect(item, path)]
    if isinstance(node, Mapping):
        if path == ("name",):
            # a name may be nested in lists and objects; an agent that has none is named by its best translation
            names = _strings(_decode(node.get("name")))
            return names or [name for name in [agent_names.best_name(node.get("name_translated"))] if name]
        return _collect(node.get(path[0]), path[1:])
    if isinstance(node, str) and node and path == ("name",):
        return [node]  # an agent given as its name only
    return []


def _entries(raw: Any, paths: Iterable[Tuple[str, ...]]) -> Optional[List[Any]]:
    """The entries of a repeating field, or None when it holds nothing the paths could be read from."""
    raw = _decode(raw)
    if not raw:
        return None
    if isinstance(raw, Mapping):
        return [raw]
    if isinstance(raw, (list, tuple)):
        return list(raw)
    if isinstance(raw, str) and any(path[0] == "name" for path in paths):
        return [{"name": raw}]
    return None


def flatten(document: dict, field: Mapping) -> dict:
    """Write the ``solr.flatten`` subfields of a repeating field as multi valued Solr fields.

    When the field itself is not in the document, the ``extras_<field>__<subfield>`` text that CKAN made of a
    first level subfield is used instead.
    """
    paths = schema_fields.flatten_paths(field)
    if not paths:
        return document
    name, prefix = field["field_name"], schema_fields.flatten_prefix(field)
    entries = _entries(document.get(name), paths)
    for path in paths:
        if entries is not None:
            values = [value for entry in entries for value in _collect(entry, path)]
        elif len(path) == 1:
            values = values_of(document.get("%s%s__%s" % (EXTRAS_PREFIX, name, path[0])))
        else:
            values = []
        values = [value.strip() if isinstance(value, str) else value for value in values]
        values = list(dict.fromkeys(value for value in values if value != ""))
        if values:
            document["%s_%s" % (prefix, "_".join(path))] = values
    if schema_fields.solr_options(field).get("text") is False:
        # scheming would turn the list into extras_<field>__<subfield> text, with "None" for every empty value
        document.pop(name, None)
    return document


def normalise(document: dict, field: Mapping) -> dict:
    """Decode the JSON text of a list field, and drop the ``extras_`` copy of a field marked ``text: false``.

    A list or repeating field that only has its ``extras_<field>`` copy (a dataset that was not indexed through
    the schema) gets its value from there.
    """
    name = field["field_name"]
    options = schema_fields.solr_options(field)
    drops_text = options.get("text") is False
    repeating = bool(schema_fields.subfields(field))
    holds_list = (repeating or schema_fields.is_multiple(field)) and options.get("decode") is not False
    if not (drops_text or holds_list):
        return document

    extras_key = EXTRAS_PREFIX + name
    value = document.get(name)
    moved = value in (None, "") and bool(document.get(extras_key))
    if moved:
        value = document[extras_key]
    if value not in (None, ""):
        decoded = _decode(value)
        document[name] = decoded if holds_list and isinstance(decoded, list) else value
    if drops_text or (repeating and moved):
        document.pop(extras_key, None)
    return document


def keep_one_value(document: dict, field: Mapping) -> dict:
    """For a list field whose Solr field is single valued (``solr: {multiple: false}``) keep the first value."""
    options = schema_fields.solr_options(field)
    if options.get("multiple") is not False or not schema_fields.is_multiple(field):
        return document
    name = field["field_name"]
    value = _decode(document.get(name))
    if not isinstance(value, (list, tuple)):
        return document
    values = [str(item) for item in value if not _is_empty(item)]
    if values:
        document[name] = values[0]
    else:
        document.pop(name, None)
    return document


def _named(fields: Iterable[Mapping]) -> List[Mapping]:
    return [field for field in fields or [] if isinstance(field, Mapping) and field.get("field_name")]


def _other_scheme(prefix: str) -> str:
    """The prefix with the other URI scheme (``http`` for ``https`` and the other way round); empty for neither."""
    for scheme, other in (("http://", "https://"), ("https://", "http://")):
        if prefix.startswith(scheme):
            return other + prefix[len(scheme) :]
    return ""


def canonicalise_uris(document: dict, field: Mapping) -> dict:
    """Index the URIs of a field with the prefix its ``solr: {canonical_prefix}`` names, without doubles.

    ``https://publications.europa.eu/.../data-theme/HEAL`` and the ``http`` form are one term for the filters; the
    prefix says which form is the canonical one. Only a text that starts with the other form of the prefix changes.
    """
    prefix = schema_fields.canonical_prefix(field)
    other = _other_scheme(prefix)
    name = field["field_name"]
    value = document.get(name)
    if not prefix or not other or value is None:
        return document

    def canonical(item):
        return prefix + item[len(other) :] if isinstance(item, str) and item.startswith(other) else item

    if not isinstance(value, list):
        document[name] = canonical(value)
        return document
    items, seen = [], set()
    for item in map(canonical, value):
        if isinstance(item, str):
            if item in seen:
                continue
            seen.add(item)
        items.append(item)
    document[name] = items
    return document


def merge_translated_keywords(document: dict, field: Mapping) -> dict:
    """Add the keywords of a multilingual keyword field (``tags_translated``) to the field it translates (``tags``).

    Keywords somebody typed in one language are then found by the filter on the plain field too. A keyword is
    trimmed, a blank one is left out, and one the field already has is not added twice.
    """
    base = schema_fields.translated_keywords_of(field)
    if not base:
        return document
    raw = document.get(EXTRAS_PREFIX + field["field_name"])
    if not raw:
        return document
    try:
        translated = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return document
    if not isinstance(translated, dict):
        return document

    existing = document.get(base) or []
    if isinstance(existing, str):
        existing = [existing]
    merged = list(existing)
    seen = set(merged)
    for keywords in translated.values():
        for keyword in keywords if isinstance(keywords, list) else []:
            if isinstance(keyword, str) and keyword.strip() and keyword.strip() not in seen:
                seen.add(keyword.strip())
                merged.append(keyword.strip())
    document[base] = merged
    return document


def apply_all(document: dict, fields: Iterable[Mapping], fn) -> dict:
    """Run ``fn(document, field)`` for every named field of the schema, in the order of the schema."""
    for field in _named(fields):
        fn(document, field)
    return document


def normalise_all(document: dict, fields: Iterable[Mapping]) -> dict:
    return apply_all(document, fields, normalise)


def canonicalise_uris_all(document: dict, fields: Iterable[Mapping]) -> dict:
    return apply_all(document, fields, canonicalise_uris)


def merge_translated_keywords_all(document: dict, fields: Iterable[Mapping]) -> dict:
    return apply_all(document, fields, merge_translated_keywords)


def flatten_all(document: dict, fields: Iterable[Mapping]) -> dict:
    return apply_all(document, fields, flatten)


def keep_one_value_all(document: dict, fields: Iterable[Mapping]) -> dict:
    return apply_all(document, fields, keep_one_value)


FREE_TEXT_FIELD = "text"
RESOURCE_EXTRAS_PREFIX = "res_extras_"
_MAX_TERM_LENGTH = 200  # a longer text is a description, not a term that has a label


def _texts(node: Any) -> List[str]:
    """Every text in a value at any depth (a text per language, the subfields of a row); JSON texts are read."""
    node = _decode(node)
    if isinstance(node, str):
        text = node.strip()
        return [text] if text and text != "None" else []
    if isinstance(node, Mapping):
        return [text for item in node.values() for text in _texts(item)]
    if isinstance(node, (list, tuple)):
        return [text for item in node for text in _texts(item)]
    return []


def _is_structure(value: Any) -> bool:
    """A value that is an object, or a list holding objects: JSON that Solr can do nothing with."""
    value = _decode(value)
    return isinstance(value, Mapping) or (
        isinstance(value, (list, tuple)) and any(isinstance(item, Mapping) for item in value)
    )


def _field_texts(document: dict, name: str) -> List[str]:
    """What a field says: its own value, or its ``extras_`` copy, and the texts scheming made of its subfields."""
    value = document.get(name)
    if value in (None, ""):
        value = document.get(EXTRAS_PREFIX + name)
    texts = _texts(value)
    prefix = "%s%s__" % (EXTRAS_PREFIX, name)
    for key, item in document.items():
        if key.startswith(prefix):
            texts.extend(_texts(item))
    return texts


def _drop_json_copies(document: dict, name: str) -> None:
    """The ``extras_`` copies of a field and the object it holds: JSON text and objects are not searched."""
    document.pop(EXTRAS_PREFIX + name, None)
    prefix = "%s%s__" % (EXTRAS_PREFIX, name)
    for key in [key for key in document if key.startswith(prefix)]:
        del document[key]
    if _is_structure(document.get(name)):
        del document[name]


def _marked_texts(value: Any, plan: Mapping) -> List[str]:
    """The texts of the subfields a translation plan marks, in a value that is a row or a list of rows."""
    value = _decode(value)
    if isinstance(value, (list, tuple)):
        return [text for row in value for text in _marked_texts(row, plan)]
    if not isinstance(value, Mapping):
        return []
    texts: List[str] = []
    for name, node in plan.items():
        if node["mark"] is not None:
            texts.extend(_texts(value.get(name)))
        elif node["children"]:
            texts.extend(_marked_texts(value.get(name), node["children"]))
    return texts


def _term_texts(value: Any, field: Mapping) -> List[str]:
    """What the value of a field says that names a term with a label: all of it for a field that says
    ``translate``, else the texts of its subfields that do."""
    if schema_fields.translate_options(field) is not None:
        return _texts(value)
    plan = schema_fields.translation_plan(schema_fields.subfields(field))
    return _marked_texts(value, plan) if plan else []


def _field_value(document: dict, name: str) -> Any:
    """The value of a field: its own, or its ``extras_`` copy."""
    value = document.get(name)
    return document.get(EXTRAS_PREFIX + name) if value in (None, "") else value


def _subfield_texts(value: Any, names: List[str]) -> List[str]:
    """The texts of the named subfields in a value that is a row or a list of rows.

    A name with a dot reaches into a subfield of a subfield (``agent.name`` of a qualified attribution).
    """
    value = _decode(value)
    if isinstance(value, (list, tuple)):
        return [text for row in value for text in _subfield_texts(row, names)]
    if not isinstance(value, Mapping):
        return []
    texts: List[str] = []
    for name in names:
        head, _, rest = name.partition(".")
        texts.extend(_subfield_texts(value.get(head), [rest]) if rest else _texts(value.get(head)))
    return texts


def _named_subfield(field: Mapping, path: str) -> Mapping:
    """The definition of the subfield at ``path`` (``name``, or ``agent.name``) of a field; empty when there is none."""
    current: Mapping = field
    for name in path.split("."):
        current = schema_fields.by_name(schema_fields.subfields(current)).get(name) or {}
    return current


def _search_texts(document: dict, field: Mapping, subfields: List[str]) -> Tuple[List[str], List[str]]:
    """What goes into the tokenised Solr field of a field that says ``solr: {search: ...}``: ``(texts, terms)``.

    The texts are what the field says, in every language; the terms are the values that name a vocabulary term and
    get their labels in every language added (as for the free text). With subfields named, only their texts count,
    and only those that say ``translate`` are looked up: the name of a publisher is a name, its type is a term.
    """
    name = field["field_name"]
    if not subfields:
        terms = _term_texts(_field_value(document, name), field)
        return _without_links(_field_texts(document, name), terms), terms
    value = _field_value(document, name)
    texts = _subfield_texts(value, subfields)
    for subfield in subfields:
        texts.extend(_texts(document.get("%s%s__%s" % (EXTRAS_PREFIX, name, subfield))))
    # a named subfield that says ``translate`` (the type of a publisher) holds a term: its labels are added too
    terms = [
        text
        for subfield in subfields
        if schema_fields.translate_options(_named_subfield(field, subfield)) is not None
        for text in _subfield_texts(value, [subfield])
    ]
    return _without_links(texts, terms), terms


def _is_uri(text: str) -> bool:
    """Whether a text is a URL or URI."""
    return text.startswith(("http://", "https://", "urn:")) and not any(char.isspace() for char in text)


def _without_links(texts: List[str], terms: List[str]) -> List[str]:
    """The texts of a field without its links: a URL (a landing page, a download) is made of the words of a host and
    a path, which a query should not match. A URI that names a term (``terms``) stays: its label is looked up, and
    a term without a label is still found by its value."""
    named = set(terms)
    return [text for text in texts if text in named or not _is_uri(text)]


def _lookupable(text: str) -> bool:
    """Whether a text can be a term that has a label: a URI or a code, not a sentence."""
    return len(text) <= _MAX_TERM_LENGTH and not any(char.isspace() for char in text)


def free_text_all(
    document: dict,
    fields: Iterable[Mapping],
    translate=None,
    resource_fields: Iterable[Mapping] = (),
) -> dict:
    """Put what the fields say, and the labels of their terms, in the free-text Solr field.

    A field is searched as free text unless it says ``solr: {text: false}``: every text in it, in every language
    and subfield. The labels are added only for the values of a field that says ``translate`` (and of the
    subfields that do): a vocabulary term, a URI or a code, so that "Utrecht" finds the dataset that has
    ``.../place/NLD_UTC`` in a property. A URL that is not a term (a landing page, a download link) is left out
    of the free text: its words are those of a host and a path. Any other field (an identifier, an e-mail address, a date, a URL) is not
    looked up: a label such as "health" on every dataset of a theme would make a query match nearly everything.
    The JSON text CKAN made of the field (``extras_<field>``) and the objects of a repeating field are dropped
    from the document: Solr would index their braces and keys, or the objects as one string.

    ``translate`` takes a list of terms and gives ``{term: [labels]}``. The labels of the terms in the extras of
    the distributions (``res_extras_*``, which Solr copies to the free text itself) are added too, for the
    distribution fields that say ``translate``.
    """
    texts: List[str] = []
    terms: List[str] = []
    searched: List[Tuple[str, List[str], List[str]]] = []
    for field in _named(fields):
        name = field["field_name"]
        if schema_fields.solr_options(field).get("text") is not False:
            field_terms = _term_texts(_field_value(document, name), field)
            texts.extend(_without_links(_field_texts(document, name), field_terms))
            terms.extend(field_terms)
        wanted = schema_fields.search_subfields(field)
        if wanted is not None:
            searched.append((schema_fields.search_solr_field(field),) + _search_texts(document, field, wanted))
        _drop_json_copies(document, name)

    skipped = {
        RESOURCE_EXTRAS_PREFIX + field["field_name"]
        for field in _named(resource_fields)
        if schema_fields.solr_options(field).get("text") is False
    }
    resource_terms = [
        text
        for field in _named(resource_fields)
        if RESOURCE_EXTRAS_PREFIX + field["field_name"] not in skipped
        for text in _term_texts(document.get(RESOURCE_EXTRAS_PREFIX + field["field_name"]), field)
    ]

    searched_terms = [term for _, _, field_terms in searched for term in field_terms]
    to_look_up = [text for text in dict.fromkeys(terms + resource_terms + searched_terms) if _lookupable(text)]
    labels = translate(to_look_up) if translate and to_look_up else {}

    found = list(texts)
    for text in terms + resource_terms:
        found.extend(labels.get(text, []))

    for solr_field, field_texts, field_terms in searched:
        values = list(field_texts)
        for term in field_terms:
            values.extend(labels.get(term, []))
        values = list(dict.fromkeys(value for value in values if value))
        if values:
            document[solr_field] = values

    existing = document.get(FREE_TEXT_FIELD) or []
    existing = [existing] if isinstance(existing, str) else list(existing)
    found = list(dict.fromkeys(item for item in existing + found if item))
    if found:
        document[FREE_TEXT_FIELD] = found
    return document
