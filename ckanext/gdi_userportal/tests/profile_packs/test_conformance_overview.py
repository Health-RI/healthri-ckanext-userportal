# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""The overview of the Conformance page: percentages per organization and what the other records lack."""

from ckanext.gdi_userportal import conformance_service

CONFIG = {"ckanext.dcat.metadata_profiles": "health_ri_v2_1"}
AGENT = [{"name": "a", "identifier": "1", "email": "a@example.org", "url": "https://example.org"}]
GOOD = {
    "access_rights": "http://publications.europa.eu/resource/authority/access-right/PUBLIC",
    "applicable_legislation": ["x"],
    "contact": [{"email": "a@example.org"}],
    "creator": AGENT,
    "publisher": AGENT,
    "notes": "n",
    "identifier": "i",
    "tags": [{"name": "t"}],
    "theme": ["t"],
    "title": "A title",
}
RESOURCE = {"id": "r", "name": "file", "access_url": "https://example.org/f", "license": "l"}


def _search(datasets, series=()):
    def package_search(query):
        records = list(series if "dataset_series" in query["fq"] else datasets)[query["start"]:]
        return {"results": records, "count": query["start"] + len(records)}

    return package_search


def _dataset(name, organization, **changes):
    return {**GOOD, "name": name, "organization": {"name": organization, "title": organization.upper()}, **changes}


def test_a_dataset_conforms_only_with_all_its_distributions():
    datasets = [
        _dataset("good", "one", resources=[RESOURCE]),
        _dataset("bad-resource", "one", resources=[{**RESOURCE, "license": ""}]),
        _dataset("bad-creator", "one", creator=[{"name": "a"}]),
        _dataset("fine", "two"),
    ]
    series = [{"name": "s", "title": "S", "type": "dataset_series"}]
    result = conformance_service.overview(_search(datasets, series), CONFIG)

    assert [(o["title"], o["checked"], o["conforming"], o["percentage"]) for o in result["organizations"]] == [
        ("ONE", 3, 1, 33),
        ("TWO", 1, 1, 100),
    ]
    assert (result["checked"], result["conforming"], result["percentage"]) == (4, 2, 50)
    listed = {d["name"]: d for d in result["datasets"]}
    assert set(listed) == {"bad-resource", "bad-creator"}
    assert listed["bad-resource"]["missing"] == []
    assert listed["bad-resource"]["resources"][0]["missing"] == ["licence"]
    assert "creator: email" in listed["bad-creator"]["missing"]
    assert [s["name"] for s in result["series"]] == ["s"]
    assert result["checked_series"] == 1


def test_no_datasets_has_no_percentage():
    result = conformance_service.overview(_search([]), CONFIG)
    assert result["percentage"] is None
    assert result["organizations"] == []
