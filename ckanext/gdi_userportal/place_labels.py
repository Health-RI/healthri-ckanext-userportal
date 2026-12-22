# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The labels of the places a dataset covers (the geographical coverage of the Health-RI metadata model 2.1.0).

The model takes an IRI for a place: one of the lists of the EU Publications Office (continent, country, place), a
GeoNames feature, or a concept of the CBS vocabularies. The IRI says nothing to a person, and no migration can hold the
labels of every GeoNames feature, so they are looked up when a dataset is saved or harvested and stored in CKAN's
``term_translation`` table, where the labels of every other term are. A place that has a label is not asked again.

A lookup never fails a save or a harvest: a place that cannot be read (the site is down, the IRI is unknown) is
logged and left without a label. A place is not asked again for ``RETRY_AFTER_SECONDS``, whatever the answer.
"""

import json
import logging
import re
import time
from typing import Callable, Dict, Iterable, List, Optional
from urllib.parse import quote, urlparse
from xml.etree import ElementTree

log = logging.getLogger(__name__)

LANGUAGES = ("en", "nl")
TIMEOUT_SECONDS = 4
MAX_BYTES = 2_000_000
# one save does not wait for more places than this; the others are looked up by the next save
MAX_LOOKUPS_PER_SAVE = 5
RETRY_AFTER_SECONDS = 3600

EU_PATH = re.compile(r"^/resource/authority/(continent|country|place)/[^/]+$")
GEONAMES_PATH = re.compile(r"^/(\d+)/?$")

RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
SKOS = "{http://www.w3.org/2004/02/skos/core#}"
GN = "{http://www.geonames.org/ontology#}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

Fetch = Callable[[str, Dict[str, str]], Optional[bytes]]

_tried: Dict[str, float] = {}


def source_of(iri: str) -> Optional[str]:
    """``eu``, ``geonames`` or ``cbs`` for an IRI of a source we can read, ``None`` for any other."""
    parsed = urlparse(iri or "")
    host = parsed.netloc.lower()
    if host == "publications.europa.eu" and EU_PATH.match(parsed.path):
        return "eu"
    if host == "sws.geonames.org" and GEONAMES_PATH.match(parsed.path):
        return "geonames"
    if host == "vocabs.cbs.nl" and parsed.path.startswith("/"):
        return "cbs"
    return None


def _http_get(url: str, headers: Dict[str, str]) -> Optional[bytes]:
    import requests

    response = requests.get(url, headers=headers, timeout=TIMEOUT_SECONDS, stream=True)
    response.raise_for_status()
    body = response.raw.read(MAX_BYTES + 1, decode_content=True)
    if len(body) > MAX_BYTES:
        raise ValueError("the answer is larger than %d bytes" % MAX_BYTES)
    return body


def _same_iri(left: Optional[str], right: Optional[str]) -> bool:
    """The EU lists are written with ``http`` and ``https`` alike."""

    def strip(iri):
        return re.sub(r"^https?://", "", (iri or "").rstrip("/"))

    return strip(left) == strip(right)


def _language(value: Optional[str]) -> str:
    return (value or "").split("-")[0].lower()


def parse_eu(body: bytes, iri: str) -> Dict[str, str]:
    """The ``skos:prefLabel`` per language of a concept of an EU authority list (RDF/XML)."""
    labels: Dict[str, str] = {}
    for description in ElementTree.fromstring(body).iter(RDF + "Description"):
        if not _same_iri(description.get(RDF + "about"), iri):
            continue
        for label in description.findall(SKOS + "prefLabel"):
            language = _language(label.get(XML_LANG))
            if language in LANGUAGES and label.text and language not in labels:
                labels[language] = label.text.strip()
    return labels


def parse_geonames(body: bytes) -> Dict[str, str]:
    """The label per language of a GeoNames feature (``about.rdf``): the official name, else an alternate name,
    else (for English) ``gn:name``."""
    labels: Dict[str, str] = {}
    for feature in ElementTree.fromstring(body).iter(GN + "Feature"):
        for tag in ("officialName", "alternateName"):
            for name in feature.findall(GN + tag):
                language = _language(name.get(XML_LANG))
                if language in LANGUAGES and name.text and language not in labels:
                    labels[language] = name.text.strip()
        default = feature.find(GN + "name")
        if default is not None and default.text and "en" not in labels:
            labels["en"] = default.text.strip()
    return labels


def parse_cbs(body: bytes, iri: str) -> Dict[str, str]:
    """The ``prefLabel`` per language of a concept of the CBS vocabularies (Skosmos, JSON-LD)."""
    labels: Dict[str, str] = {}
    graph = json.loads(body).get("graph") or []
    for node in graph if isinstance(graph, list) else []:
        if not isinstance(node, dict) or not _same_iri(node.get("uri"), iri):
            continue
        pref = node.get("prefLabel") or []
        for label in pref if isinstance(pref, list) else [pref]:
            if isinstance(label, dict):
                language = _language(label.get("lang"))
                if language in LANGUAGES and label.get("value") and language not in labels:
                    labels[language] = str(label["value"]).strip()
    return labels


def labels_of(iri: str, fetch: Fetch = _http_get) -> Dict[str, str]:
    """``{language: label}`` of a place; empty for an IRI that is not of a source we read or cannot be read."""
    source = source_of(iri)
    if source is None:
        return {}
    try:
        if source == "eu":
            body = fetch(re.sub(r"^http://", "https://", iri), {"Accept": "application/rdf+xml"})
            return parse_eu(body, iri) if body else {}
        if source == "geonames":
            number = GEONAMES_PATH.match(urlparse(iri).path).group(1)
            body = fetch("https://sws.geonames.org/%s/about.rdf" % number, {"Accept": "application/rdf+xml"})
            return parse_geonames(body) if body else {}
        body = fetch(
            "https://vocabs.cbs.nl/rest/v1/data?uri=%s&format=application/json" % quote(iri, safe=""),
            {"Accept": "application/json"},
        )
        return parse_cbs(body, iri) if body else {}
    except Exception as error:  # noqa: BLE001 - a place without a label must never fail the save of a dataset
        log.warning("The label of the place %s could not be read: %s", iri, error)
        return {}


def places_of(data_dict: dict) -> List[str]:
    """The IRIs in the ``spatial_coverage`` of a dataset (a list of rows with a ``uri``, or its JSON text)."""
    value = data_dict.get("spatial_coverage")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if not isinstance(value, list):
        return []
    iris = [row.get("uri") for row in value if isinstance(row, dict)]
    return list(dict.fromkeys(iri for iri in iris if isinstance(iri, str) and source_of(iri)))


def missing_labels(places: Iterable[str], known: Dict[str, Iterable[str]], now: Optional[float] = None) -> List[str]:
    """The places that lack a label in one of the languages and were not looked up in the last ``RETRY_AFTER_SECONDS``."""
    now = time.time() if now is None else now
    return [
        place
        for place in places
        if set(LANGUAGES) - set(known.get(place, ())) and now - _tried.get(place, 0.0) > RETRY_AFTER_SECONDS
    ]


def register(
    data_dict: dict,
    known_languages: Callable[[List[str]], Dict[str, Iterable[str]]],
    store: Callable[[List[dict]], None],
    fetch: Fetch = _http_get,
) -> int:
    """Look up and store the labels the places of a dataset lack. Returns the number of labels stored.

    ``known_languages`` gives ``{place: languages that have a label}`` for places; ``store`` takes rows of
    ``{term, term_translation, lang_code}``.
    """
    places = places_of(data_dict)
    if not places:
        return 0
    wanted = missing_labels(places, known_languages(places))[:MAX_LOOKUPS_PER_SAVE]
    rows: List[dict] = []
    for place in wanted:
        labels = labels_of(place, fetch)
        _tried[place] = time.time()
        rows.extend({"term": place, "term_translation": label, "lang_code": language} for language, label in labels.items())
    if rows:
        store(rows)
    return len(rows)
