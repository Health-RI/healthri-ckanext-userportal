# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
Generate the mandatory-properties file of the ``health_ri_v2_1`` pack from the SHACL shapes of the model.

The Health-RI metadata model publishes its shapes in ``HRI-Datamodel-shapes.ttl``. This turns the properties with a
minimum cardinality of 1 on the dataset, the distribution and the dataset series into
``conformance/health_ri_v2_1.json``, naming the CKAN fields that carry each one (from
``conformance/health_ri_v2_1_fields.yaml``). Rerun it when the model publishes new shapes::

    python3 -m ckanext.gdi_userportal.profile_packs.conformance_build_health_ri \\
        --shapes path/to/HRI-Datamodel-shapes.ttl [--check]

``--check`` writes nothing and exits 1 when the committed file differs from what the shapes produce.

The model has no access layers, so the dataset's properties are written under each layer of the document
(``conformance.py`` reads a layer). Needs rdflib and PyYAML, which is fine for a build step: the generator and
``conformance.py`` read the JSON and stay standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml

PACK_ROOT = Path(__file__).resolve().parent
PROFILE = "health_ri_v2_1"
LAYERS = ("PUBLIC", "RESTRICTED", "NON_PUBLIC")

DCAT = "http://www.w3.org/ns/dcat#"
# The class each kind of the field mapping takes its shape from
TARGET_CLASSES = {
    "dataset": DCAT + "Dataset",
    "distribution": DCAT + "Distribution",
    "series": DCAT + "DatasetSeries",
}


class ConformanceBuildError(Exception):
    """The shapes and the field mapping do not agree, or a file is unreadable."""


def build(shapes_text, fields_text, profile=PROFILE, source_name="HRI-Datamodel-shapes.ttl"):
    """The conformance document for ``profile``. Deterministic: the same inputs give the same text."""
    try:
        mapping = yaml.safe_load(fields_text) or {}
    except yaml.YAMLError as error:
        raise ConformanceBuildError(f"cannot parse the field mapping: {error}") from error
    if not isinstance(mapping, dict) or set(mapping) - {"shapes"} != set(TARGET_CLASSES):
        raise ConformanceBuildError(f"the field mapping must name exactly: {', '.join(TARGET_CLASSES)} (and shapes)")

    required, links = _required_properties(shapes_text)
    shapes = mapping.get("shapes") or {}

    kinds = {}
    for kind, target in TARGET_CLASSES.items():
        body = mapping[kind]
        properties = body.get("properties") if isinstance(body, dict) else None
        if not isinstance(properties, dict) or not properties:
            raise ConformanceBuildError(f"{kind!r} in the field mapping needs a 'properties' mapping")
        shape = required.get(target)
        if shape is None:
            raise ConformanceBuildError(f"the shapes have no node shape for {target}")
        missing = sorted(set(shape) - set(properties))
        if missing:
            raise ConformanceBuildError(
                f"{kind}: the shapes require {', '.join(missing)}, which have no CKAN fields in the field mapping; "
                "add them to conformance/health_ri_v2_1_fields.yaml"
            )
        stale = sorted(set(properties) - set(shape))
        if stale:
            raise ConformanceBuildError(
                f"{kind}: the field mapping names {', '.join(stale)}, which the shapes do not require"
            )
        kinds[kind] = {
            "source": str(body.get("source", "")),
            "mandatory": _rules(kind, properties, shape),
            **_nested(kind, target, body, shapes, required, links, ()),
        }

    document = {
        "profile": profile,
        "source": {"file": source_name, "sha256": hashlib.sha256(shapes_text.encode("utf-8")).hexdigest()},
        "layers": {layer: {k: v for k, v in kinds["dataset"].items() if k != "source"} for layer in LAYERS},
        "classes": {kind: kinds[kind] for kind in ("distribution", "series")},
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def _rules(where, properties, shape):
    rules = []
    for path in sorted(properties, key=lambda p: (properties[p].get("label", p), p)):
        entry = properties[path]
        rules.append(
            {"property": entry.get("label", path), "cardinality": shape[path], "fields": _fields_of(where, path, entry)}
        )
    return rules


def _fields_of(where, path, entry):
    fields = entry.get("fields") if isinstance(entry, dict) else None
    if not fields or not isinstance(fields, list) or not all(isinstance(f, str) and f for f in fields):
        raise ConformanceBuildError(f"{where}: {path} needs a non-empty list of 'fields'")
    return fields


def _has_requirements(target, required, links, seen=()):
    if required.get(target):
        return True
    return any(
        _has_requirements(linked, required, links, seen + (target,))
        for linked in links.get(target, {}).values()
        if linked not in seen
    )


def _nested(where, target, body, shapes, required, links, seen):
    """``{"nested": [...]}`` for the nodes inside ``body``, or nothing when it names none."""
    named = body.get("nested") or {}
    linked = links.get(target, {})
    _refuse_unnamed(where, linked, named, required, links)
    nodes = [
        _node(where, path, entry, linked.get(path), shapes, required, links, seen) for path, entry in named.items()
    ]
    return {"nested": nodes} if nodes else {}


def _refuse_unnamed(where, linked, named, required, links):
    unnamed = sorted(
        path for path, target in linked.items() if path not in named and _has_requirements(target, required, links)
    )
    if unnamed:
        raise ConformanceBuildError(
            f"{where}: the shapes require properties inside {', '.join(unnamed)}, which the field mapping does not "
            "name under 'nested'"
        )


def _node(where, path, entry, linked, shapes, required, links, seen):
    """The rules of one nested property; ``linked`` is the class the shapes link there, or None."""
    name = entry.get("shape") if isinstance(entry, dict) else None
    shape = shapes.get(name)
    if not isinstance(shape, dict) or name in seen:
        raise ConformanceBuildError(f"{where}: {path} names an unknown or recursive shape {name!r}")
    target = shape.get("target")
    if linked is not None and linked != target:
        raise ConformanceBuildError(f"{where}: {path} links {linked} in the shapes, not {target}")
    wanted = required.get(target, {})
    properties = shape.get("properties") or {}
    if set(wanted) != set(properties):
        raise ConformanceBuildError(
            f"shape {name!r}: the shapes require {', '.join(sorted(wanted)) or 'nothing'}, the field mapping names "
            f"{', '.join(sorted(properties)) or 'nothing'}"
        )
    node = {"property": entry.get("label", path), "fields": _fields_of(where, path, entry)}
    if entry.get("self"):
        node["self"] = True
    node["mandatory"] = _rules(name, properties, wanted)
    node.update(_nested(name, target, shape, shapes, required, links, seen + (name,)))
    return node


def _required_properties(shapes_text):
    """``(required, links)``: per target class the paths with a minCount of 1 or more, as ``{path: "min..max"}``,
    and the paths whose value is a node with a shape of its own, as ``{path: that shape's target class}``."""
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import RDF, SH

    graph = Graph()
    try:
        graph.parse(data=shapes_text, format="turtle")
    except Exception as error:  # rdflib raises several parser errors
        raise ConformanceBuildError(f"cannot parse the shapes: {error}") from error

    def short(term):
        return graph.namespace_manager.normalizeUri(term) if isinstance(term, URIRef) else str(term)

    found, links = {}, {}
    for shape in graph.subjects(RDF.type, SH.NodeShape):
        for target in graph.objects(shape, SH.targetClass):
            properties = found.setdefault(str(target), {})
            for node in graph.objects(shape, SH.property):
                path = graph.value(node, SH.path)
                minimum = graph.value(node, SH.minCount)
                linked = graph.value(graph.value(node, SH.node), SH.targetClass) if graph.value(node, SH.node) else None
                if isinstance(path, URIRef) and linked is not None:
                    links.setdefault(str(target), {})[short(path)] = short(linked)
                if not isinstance(path, URIRef) or not isinstance(minimum, Literal) or int(minimum) < 1:
                    continue
                maximum = graph.value(node, SH.maxCount)
                properties[short(path)] = f"{int(minimum)}..{int(maximum) if maximum is not None else '*'}"
    # targets are looked up by their full IRI for the top-level classes and by prefixed name for the linked ones
    for table in (found, links):
        table.update({short(URIRef(key)): value for key, value in table.items()})
    return found, links


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--shapes", required=True, type=Path, help="HRI-Datamodel-shapes.ttl")
    parser.add_argument("--fields", type=Path, default=PACK_ROOT / "conformance" / f"{PROFILE}_fields.yaml")
    parser.add_argument("--output", type=Path, default=PACK_ROOT / "conformance" / f"{PROFILE}.json")
    parser.add_argument("--check", action="store_true", help="exit 1 when the output file is out of date")
    args = parser.parse_args(argv)

    try:
        text = build(
            args.shapes.read_text(encoding="utf-8"),
            args.fields.read_text(encoding="utf-8"),
            source_name=args.shapes.name,
        )
    except (OSError, ConformanceBuildError) as error:
        print(f"[conformance-build] ERROR {error}", file=sys.stderr)
        return 1

    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.is_file() else None
        if current != text:
            print(f"[conformance-build] {args.output} is out of date; rerun without --check", file=sys.stderr)
            return 1
        return 0
    args.output.write_text(text, encoding="utf-8")
    print(f"[conformance-build] wrote {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
