# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Which enabled metadata profiles a dataset satisfies.

Computed on demand from the dataset itself, never stored. A dataset conforms to a profile when
every property the profile makes mandatory at the dataset's access layer (PUBLIC, RESTRICTED or
NON_PUBLIC, from ``access_rights``) has a value. Nothing blocks on the outcome.

Only the presence of a value is checked: not the maximum cardinality, the vocabulary a value
comes from, or R8's conditional rule that structured data needs
variables. A dataset without a value for a property is "not conformant", never an error, so every value shape
is accepted here. A rule set can also name nodes inside a record (``nested``: an agent, a column of a variable
table): each entry that is there is checked, and a missing property is named with its place, "creator 2: email".

The rules come from the pack manifests (``Registry.conformance`` in ``generator.py``). A pack
without rules has no mandatory properties and is satisfied by every dataset.

Standard library only.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

LAYERS = ("PUBLIC", "RESTRICTED", "NON_PUBLIC")
ACCESS_RIGHTS_FIELD = "access_rights"


def is_filled(value):
    """Whether ``value`` holds anything: a blank string, an empty container or null does not.

    A container is filled when anything inside it is, so a repeating field saved with one blank
    row is empty. ``False`` and ``0`` are values. A string that holds a JSON list or object is
    judged by what it decodes to, because extras can hold JSON text.
    """
    if value is None:
        return False
    if isinstance(value, (bool, int, float)):
        return True
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return False
        if text[0] in "[{":
            try:
                return is_filled(json.loads(text))
            except (ValueError, RecursionError):
                return True
        return True
    if isinstance(value, Mapping):
        return any(is_filled(item) for item in value.values())
    if isinstance(value, (list, tuple, set, frozenset)):
        return any(is_filled(item) for item in value)
    return True


def access_layer(dataset):
    """``(layer, problem)``: the layer from ``access_rights``, or None and why there is none."""
    candidate = _first_text(dataset.get(ACCESS_RIGHTS_FIELD))
    if candidate is None:
        return None, "access rights is missing"
    layer = candidate.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]
    layer = layer.strip().upper().replace("-", "_").replace(" ", "_")
    if layer in LAYERS:
        return layer, None
    return None, f"access rights {candidate!r} is not one of {', '.join(LAYERS)}"


def _first_text(value):
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in ("[", "{"):  # extras can hold JSON text, as is_filled also accepts
            try:
                return _first_text(json.loads(text))
            except (ValueError, RecursionError):
                pass
        return text or None
    if isinstance(value, Mapping):
        value = list(value.values())
    if isinstance(value, (list, tuple)):
        for item in value:
            text = _first_text(item)
            if text:
                return text
    return None


def _missing(record, rules, prefix=""):
    """The mandatory properties of ``rules`` that ``record`` and the nodes inside it lack."""
    missing = [
        {"property": prefix + rule["property"], "fields": list(rule["fields"])}
        for rule in rules.get("mandatory", [])
        if not any(is_filled(record.get(field)) for field in rule["fields"])
    ]
    for node in rules.get("nested", []):
        if node.get("self"):
            entries = [record] if any(is_filled(record.get(field)) for field in node["fields"]) else []
        else:
            entries = next((e for e in (_entries(record.get(f)) for f in node["fields"]) if e), [])
        for number, entry in enumerate(entries, start=1):
            place = node["property"] if len(entries) == 1 else f"{node['property']} {number}"
            missing += _missing(entry, node, f"{prefix}{place}: ")
    return missing


def _entries(value):
    """The filled nodes a value holds, as mappings; a bare text is a node without properties."""
    if isinstance(value, str) and value.strip()[:1] in ("[", "{"):
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            pass
    values = value if isinstance(value, (list, tuple)) else [value]
    return [item if isinstance(item, Mapping) else {} for item in values if is_filled(item)]


def evaluate(dataset, profiles, rules):
    """The conformance of ``dataset`` to each of ``profiles``.

    ``rules`` maps a profile name to its loaded conformance document, or to None when the
    profile declares no mandatory properties. Returns::

        {"access_layer": "NON_PUBLIC" or None,
         "profiles": {name: {"conformant": bool, "mandatory": int,
                             "missing": [{"property": label, "fields": [...]}],
                             "reason": text, only when there is no access layer}},
         "conformant_profiles": [name, ...]}
    """
    layer, problem = access_layer(dataset)
    results = {}
    for name in profiles:
        layer_rules = _layer_rules(rules.get(name), layer)
        if layer_rules is None:
            results[name] = {"conformant": False, "mandatory": 0, "missing": [], "reason": problem}
            continue
        missing = _missing(dataset, layer_rules)
        result = {
            "conformant": not missing,
            "mandatory": len(layer_rules.get("mandatory", [])),
            "missing": missing,
        }
        # access rights that are there but name no layer: the rules are the same in every layer, but the value is wrong
        if problem and rules.get(name) and is_filled(dataset.get(ACCESS_RIGHTS_FIELD)):
            result.update(conformant=False, reason=problem)
        results[name] = result
    return {
        "access_layer": layer,
        "profiles": results,
        "conformant_profiles": [name for name, result in results.items() if result["conformant"]],
    }


def evaluate_class(record, profiles, rules, kind):
    """The conformance of one distribution or dataset series (``kind``) to each of ``profiles``.

    A distribution is a resource of a dataset, a sample and an analytics distribution included (R8's shapes
    apply the distribution shape to them too). Their mandatory properties do not depend on the access layer, so
    none is needed. ``rules`` is as for ``evaluate``. Returns::

        {"profiles": {name: {"conformant": bool, "mandatory": int, "missing": [{"property", "fields"}]}},
         "conformant_profiles": [name, ...]}

    A profile that declares nothing for ``kind`` has no mandatory properties and is satisfied. Like
    ``evaluate``, whatever the record holds gives an answer, never an error.
    """
    record = record if isinstance(record, Mapping) else {}
    results = {}
    for name in profiles:
        class_rules = _class_rules(rules.get(name), kind)
        missing = _missing(record, class_rules)
        results[name] = {
            "conformant": not missing,
            "mandatory": len(class_rules.get("mandatory", [])),
            "missing": missing,
        }
    return {
        "profiles": results,
        "conformant_profiles": [name for name, result in results.items() if result["conformant"]],
    }


def _class_rules(document, kind):
    classes = document.get("classes") if document else None
    return (classes or {}).get(kind) or {}


def _layer_rules(document, layer):
    """The rules to check, ``{}`` for a profile without rules, None when they depend on a layer that is unknown."""
    if document is None:
        return {}
    if layer is not None:
        return document["layers"][layer]
    first, *others = document["layers"].values()
    # a model without access layers (Health-RI) asks the same of every dataset
    return first if all(other == first for other in others) else None
