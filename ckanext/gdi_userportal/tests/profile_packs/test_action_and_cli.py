# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
The conformance API action and the ``profiles prune`` command, with CKAN's globals patched.

These need CKAN and this extension importable, but no database and no running CKAN:

    uv run --no-project --python 3.11 --with ckan==2.11.8 --with-requirements <ckan freeze> \
        --with sqlalchemy --with pytest --with-editable . python -I -m pytest -p no:ckan <this file>

Without CKAN the module is skipped. The prune command runs against SQLite.
"""

import json
import logging
from types import SimpleNamespace
from unittest import mock

import pytest

pytest.importorskip("ckan")
pytest.importorskip("sqlalchemy")

from click.testing import CliRunner  # noqa: E402
from ckan.logic import NotAuthorized, ValidationError  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from ckanext.gdi_userportal import cli, conformance_service  # noqa: E402
from ckanext.gdi_userportal.logic.action import get as get_module  # noqa: E402
from ckanext.gdi_userportal.logic.auth import get as auth_module  # noqa: E402

from test_conformance import NON_PUBLIC, non_public_dataset  # noqa: E402


# --- the API action ----------------------------------------------------------------------


def run_action(package, config, data_dict=None, context=None):
    get_action = mock.MagicMock(return_value=mock.MagicMock(return_value=package))
    toolkit = SimpleNamespace(get_action=get_action, config=config, ValidationError=ValidationError)
    with mock.patch.object(get_module, "toolkit", toolkit):
        result = get_module.gdi_metadata_profile_conformance(context if context is not None else {"user": "u"}, data_dict)
    return result, get_action


def dataset(**extra):
    return {"id": "d1", "name": "one", "type": "dataset", **extra}


BOTH = {"ckanext.dcat.metadata_profiles": "healthdcat_r8 gdi_current", "ckanext.dcat.metadata_profiles.main": "gdi_current"}


@pytest.mark.parametrize("data_dict", [None, {}, {"id": ""}])
def test_the_action_needs_an_id(data_dict):
    with pytest.raises(ValidationError):
        run_action(dataset(), BOTH, data_dict)


def test_the_action_reads_the_dataset_through_package_show_with_a_copy_of_the_context():
    context = {"user": "u", "keep": "me"}
    _, get_action = run_action(dataset(), BOTH, {"id": "one"}, context)

    get_action.assert_called_once_with("package_show")
    (passed, data), _ = get_action.return_value.call_args
    assert data == {"id": "one"}
    assert passed == context
    assert passed is not context  # package_show writes into the context it is given


def test_a_record_that_is_neither_a_dataset_nor_a_series_is_rejected():
    with pytest.raises(ValidationError, match="only computed for datasets and dataset series"):
        run_action(dataset(type="showcase"), BOTH, {"id": "one"})


def test_a_dataset_series_is_judged_on_its_mandatory_properties_and_has_no_access_layer():
    ok, _ = run_action(
        dataset(
            type="dataset_series",
            title="A series",
            notes="What the series holds",
            applicable_legislation=["http://data.europa.eu/eli/reg/2025/327/oj"],
        ),
        BOTH,
        {"id": "one"},
    )
    bad, _ = run_action(dataset(type="dataset_series"), BOTH, {"id": "one"})

    assert (ok["type"], ok["access_layer"], ok["distributions"]) == ("dataset_series", None, [])
    assert ok["conformant_profiles"] == ["healthdcat_r8", "gdi_current"]
    assert bad["conformant_profiles"] == ["gdi_current"]
    assert bad["profiles"]["healthdcat_r8"]["missing"][0]["property"] == "applicable legislation"


def test_the_action_judges_every_distribution_samples_and_analytics_included():
    record = dataset(
        sample=["https://example.org/s"],
        resources=[
            {"id": "r1", "url": "https://example.org/p", "uri": "https://example.org/p"},
            {"id": "r2", "url": "https://example.org/s", "uri": "https://example.org/s"},
        ],
    )

    result, _ = run_action(record, BOTH, {"id": "one"})

    assert [(item["id"], item["kind"], item["conformant_profiles"]) for item in result["distributions"]] == [
        ("r1", "distribution", ["gdi_current"]),
        ("r2", "sample", ["gdi_current"]),
    ]


def test_without_a_harvest_source_every_enabled_profile_applies():
    result, _ = run_action(dataset(), BOTH, {"id": "one"})

    assert result["applicable_profiles"] == ["healthdcat_r8", "gdi_current"]
    assert (result["basis"], result["source_profile"]) == ("enabled", None)


def test_the_profile_of_the_harvest_source_is_the_one_that_applies():
    record = dataset(extras=[{"key": "harvest_source_id", "value": "s1"}])

    with mock.patch.object(get_module, "_source_profiles", lambda ids: {"s1": "gdi_current"}):
        result, _ = run_action(record, BOTH, {"id": "one"})

    assert result["applicable_profiles"] == ["gdi_current"]
    assert (result["basis"], result["source_profile"]) == ("source", "gdi_current")
    assert set(result["profiles"]) == {"healthdcat_r8", "gdi_current"}  # the answer for every profile stays complete


def test_a_profile_that_does_not_apply_never_makes_a_record_conformant():
    # gdi_current has no mandatory properties, so every record satisfies it; for a record of an R8 source that
    # must not be reported as conformance
    record = dataset(
        extras=[{"key": "harvest_source_id", "value": "s1"}],
        resources=[{"id": "r1", "url": "https://example.org/p", "uri": "https://example.org/p"}],
    )

    with mock.patch.object(get_module, "_source_profiles", lambda ids: {"s1": "healthdcat_r8"}):
        result, _ = run_action(record, BOTH, {"id": "one"})

    assert result["applicable_profiles"] == ["healthdcat_r8"]
    assert result["profiles"]["gdi_current"]["conformant"] is True  # the full answer stays available
    assert result["conformant_profiles"] == []
    assert result["distributions"][0]["conformant_profiles"] == []


def test_a_source_whose_profile_is_not_enabled_leaves_the_action_nothing_to_check():
    record = dataset(extras=[{"key": "harvest_source_id", "value": "s1"}])

    with mock.patch.object(get_module, "_source_profiles", lambda ids: {"s1": "healthdcat_r8"}):
        result, _ = run_action(record, {"ckanext.dcat.metadata_profiles": "gdi_current"}, {"id": "one"})

    assert result["applicable_profiles"] == []
    assert (result["basis"], result["source_profile"]) == ("source", "healthdcat_r8")


def test_the_action_answers_for_every_enabled_profile_and_names_the_main_one():
    result, _ = run_action({**dataset(), **non_public_dataset()}, BOTH, {"id": "one"})

    assert result["main_profile"] == "gdi_current"
    assert result["access_layer"] == "NON_PUBLIC"
    assert set(result["profiles"]) == {"healthdcat_r8", "gdi_current"}
    assert result["conformant_profiles"] == ["healthdcat_r8", "gdi_current"]
    assert (result["id"], result["name"]) == ("d1", "one")


def test_an_old_dataset_is_not_conformant_and_does_not_raise():
    result, _ = run_action(dataset(title="Old", notes=None, extras=[{"key": "guid", "value": "x"}]), BOTH, {"id": "one"})

    assert result["conformant_profiles"] == ["gdi_current"]
    assert "access rights is missing" in result["profiles"]["healthdcat_r8"]["reason"]


def test_the_main_profile_defaults_to_the_first_enabled_one():
    result, _ = run_action(dataset(), {"ckanext.dcat.metadata_profiles": "healthdcat_r8 gdi_current"}, {"id": "one"})

    assert result["main_profile"] == "healthdcat_r8"


@pytest.mark.parametrize("config", [{}, {"ckanext.dcat.metadata_profiles": ""}])
def test_a_deployment_without_generated_config_is_gdi_current_only(config):
    result, _ = run_action(dataset(access_rights=NON_PUBLIC), config, {"id": "one"})

    assert list(result["profiles"]) == ["gdi_current"]
    assert result["main_profile"] == "gdi_current"


# --- the report action and its command ---------------------------------------------------


def report_datasets():
    return [
        {"id": "d1", "name": "one", "title": "One", "type": "dataset", **non_public_dataset()},
        {"id": "d2", "name": "two", "title": "Two", "type": "dataset"},
    ]


def search_result(query):
    """What package_search answers: the datasets for a dataset query, nothing for a series query."""
    records = report_datasets() if query["fq"].endswith(":dataset") else []
    return {"count": len(records), "results": records}


def run_report(config, data_dict=None, context=None, check_access=None):
    package_search = mock.MagicMock(side_effect=lambda ctx, query: search_result(query))
    toolkit = SimpleNamespace(
        get_action=mock.MagicMock(return_value=package_search),
        check_access=check_access or mock.MagicMock(),
        config=config,
        ValidationError=ValidationError,
    )
    with mock.patch.object(get_module, "toolkit", toolkit):
        result = get_module.gdi_metadata_profile_conformance_report(
            context if context is not None else {"user": "u"}, data_dict
        )
    return result, toolkit, package_search


def test_the_report_checks_access_before_it_searches():
    context = {"user": "u"}
    _, toolkit, _ = run_report(BOTH, {"profile": ""}, context)

    toolkit.check_access.assert_called_once_with("gdi_metadata_profile_conformance_report", context, {"profile": ""})


def test_a_user_who_may_not_read_the_report_gets_no_search_and_no_data():
    denied = mock.MagicMock(side_effect=NotAuthorized("sysadmins only"))

    with pytest.raises(NotAuthorized):
        run_report(BOTH, None, None, denied)

    denied.assert_called_once()


def test_the_report_action_lists_what_does_not_conform():
    result, toolkit, _ = run_report(BOTH)

    assert (result["checked"], result["checked_series"], result["checked_distributions"]) == (2, 0, 1)
    assert result["profiles"]["gdi_current"]["datasets"]["non_conformant"] == 0
    (entry,) = result["profiles"]["healthdcat_r8"]["datasets"]["items"]
    assert entry["name"] == "two"
    assert "access rights is missing" in entry["reason"]
    (distribution,) = result["profiles"]["healthdcat_r8"]["distributions"]["items"]
    assert (distribution["dataset"], distribution["missing"]) == ("one", ["access URL", "applicable legislation"])
    toolkit.get_action.assert_called_once_with("package_search")


def test_the_report_action_checks_each_record_against_the_profile_of_its_source():
    sources = {"s-gdi": "gdi_current"}
    datasets = [
        {"id": "d1", "name": "one", "type": "dataset", "extras": [{"key": "harvest_source_id", "value": "s-gdi"}]},
        {"id": "d2", "name": "two", "type": "dataset"},
    ]
    toolkit = SimpleNamespace(
        get_action=mock.MagicMock(
            return_value=lambda ctx, query: {"count": 2, "results": datasets} if query["fq"].endswith(":dataset") else {"count": 0, "results": []}
        ),
        check_access=mock.MagicMock(),
        config=BOTH,
        ValidationError=ValidationError,
    )

    with mock.patch.object(get_module, "toolkit", toolkit), mock.patch.object(get_module, "_source_profiles", lambda ids: sources):
        result = get_module.gdi_metadata_profile_conformance_report({"user": "u"}, None)

    assert result["profiles"]["healthdcat_r8"]["datasets"]["checked"] == 1  # the one made by hand
    assert result["profiles"]["gdi_current"]["datasets"]["checked"] == 2


def test_the_report_action_searches_with_a_copy_of_the_context():
    context = {"user": "u", "keep": "me"}
    _, _, package_search = run_report(BOTH, None, context)

    (passed, _), _ = package_search.call_args
    assert passed == context
    assert passed is not context  # package_search writes into the context it is given


def test_the_report_action_caps_the_listed_items_and_says_so():
    failing = [{"id": f"f{i}", "name": f"f{i}", "type": "dataset"} for i in range(3)]
    toolkit = SimpleNamespace(
        get_action=mock.MagicMock(return_value=lambda ctx, query: answering(failing)(query)),
        check_access=mock.MagicMock(),
        config=BOTH,
        ValidationError=ValidationError,
    )

    with mock.patch.object(get_module, "toolkit", toolkit):
        result = get_module.gdi_metadata_profile_conformance_report({"user": "u"}, {"max_items": 2})

    section = result["profiles"]["healthdcat_r8"]["datasets"]
    assert (section["checked"], section["non_conformant"], len(section["items"]), section["truncated"]) == (3, 3, 2, True)
    assert (result["truncated"], result["max_items"]) == (True, 2)


def test_the_report_action_lists_up_to_a_thousand_items_by_default():
    assert get_module._report_max_items(None) == conformance_service.REPORT_MAX_ITEMS == 1000
    assert get_module._report_max_items("") == 1000
    assert get_module._report_max_items("250") == 250


@pytest.mark.parametrize("value", ["0", "-3", "lots", [], 1.5 + 0j])
def test_the_report_action_rejects_a_max_items_that_is_not_a_whole_number_of_at_least_one(value):
    with pytest.raises(ValidationError, match="max_items"):
        run_report(BOTH, {"max_items": value})


def test_the_report_action_asks_the_search_for_no_facets():
    _, _, package_search = run_report(BOTH)

    assert package_search.call_args_list and all(call.args[1]["facet"] == "false" for call in package_search.call_args_list)


def test_the_report_action_can_be_limited_to_an_enabled_profile():
    result, _, _ = run_report(BOTH, {"profile": " gdi_current "})

    assert list(result["profiles"]) == ["gdi_current"]


def test_the_report_action_rejects_a_profile_that_is_not_enabled():
    with pytest.raises(ValidationError, match="not enabled"):
        run_report({"ckanext.dcat.metadata_profiles": "gdi_current"}, {"profile": "healthdcat_r8"})


def test_only_sysadmins_pass_the_report_auth_function():
    with mock.patch.object(auth_module, "toolkit", SimpleNamespace(_=lambda text: text)):
        outcome = auth_module.gdi_metadata_profile_conformance_report({}, {})

    assert outcome["success"] is False


def answering(records):
    """A package_search that answers the dataset query with ``records`` and the series query with nothing."""
    return lambda query: {"count": len(records), "results": records} if query["fq"].endswith(":dataset") else {"count": 0, "results": []}


def conformance_command(args, answer=search_result):
    """Run ``profiles conformance`` over ``answer`` as the site user; returns the result and the search calls."""
    calls = []

    def get_action(name):
        if name == "get_site_user":
            return lambda context, data_dict: {"name": "site-user"}
        assert name == "package_search"

        def search(context, query):
            calls.append((context, query))
            return answer(query)

        return search

    with mock.patch("ckan.plugins.toolkit.get_action", get_action, create=True), mock.patch(
        "ckan.plugins.toolkit.check_access", mock.MagicMock(), create=True
    ), mock.patch("ckan.plugins.toolkit.config", BOTH, create=True):
        result = CliRunner().invoke(cli.gdi_userportal, ["profiles", "conformance", *args])
    return result, calls


def test_the_command_prints_what_does_not_conform():
    result, calls = conformance_command([])

    assert result.exit_code == 0
    assert "Checked 2 dataset(s), 0 series and 1 distribution(s)" in result.output
    assert "healthdcat_r8: 1 of 2 dataset(s) do not conform; 1 of 1 distribution(s) do not conform" in result.output
    assert "  one / " in result.output  # the distribution, under its dataset
    assert "gdi_current: all conform (2 dataset(s), 0 series, 1 distribution(s))" in result.output
    assert calls and all(context == {"user": "site-user"} for context, _ in calls)


def test_the_command_can_print_json_for_one_profile():
    result, calls = conformance_command(["--profile", "gdi_current", "--json"])

    assert result.exit_code == 0
    profiles = json.loads(result.output)["profiles"]
    assert list(profiles) == ["gdi_current"]
    assert profiles["gdi_current"]["datasets"] == {"checked": 2, "non_conformant": 0, "items": []}
    assert "truncated" not in json.loads(result.output)
    assert calls and all(context == {"user": "site-user"} for context, _ in calls)


def test_the_command_reports_a_profile_that_is_not_enabled_without_a_traceback():
    result, _ = conformance_command(["--profile", "x"])

    assert result.exit_code == 1
    assert "not enabled" in result.output
    assert "Traceback" not in result.output


def test_the_command_lists_every_item_the_action_would_cap():
    failing = [{"id": f"f{i}", "name": f"f{i}", "title": f"F{i}", "type": "dataset"} for i in range(3)]

    with mock.patch.object(conformance_service, "REPORT_MAX_ITEMS", 2):  # the action would list two of the three
        result, _ = conformance_command([], answering(failing))

    assert result.exit_code == 0
    assert all(f"  f{i}" in result.output for i in range(3))


# --- the prune command -------------------------------------------------------------------


@pytest.fixture(autouse=True)
def fresh_table_cache():
    from ckanext.gdi_userportal.profile_packs import prune as profile_prune

    profile_prune.reset_table_cache()
    yield
    profile_prune.reset_table_cache()


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE package (id TEXT PRIMARY KEY, name TEXT, type TEXT, state TEXT, private BOOLEAN, metadata_modified TEXT)"))
        connection.execute(
            text("CREATE TABLE package_extra (id TEXT PRIMARY KEY, key TEXT, value TEXT, state TEXT, package_id TEXT)")
        )
        connection.execute(text("INSERT INTO package VALUES ('p1', 'ds-one', 'dataset', 'active', 0, '2026-01-01 00:00:00')"))
        for index, key in enumerate(["custodian", "has_structured_data", "related_resource", "guid"]):
            connection.execute(
                text("INSERT INTO package_extra VALUES (:id, :key, 'v', 'active', 'p1')"), {"id": f"e{index}", "key": key}
            )
    with Session(engine) as session:
        yield session


def keys(session):
    return [k for (k,) in session.execute(text("SELECT key FROM package_extra ORDER BY key"))]


def prune(db, args=(), input_=None, profiles="gdi_current", rebuild=None):
    rebuild = rebuild or mock.MagicMock()
    config = {"ckanext.dcat.metadata_profiles": profiles} if profiles is not None else {}
    with mock.patch("ckan.model.Session", db), \
            mock.patch("ckan.lib.search.rebuild", rebuild), \
            mock.patch("ckan.plugins.toolkit.config", config, create=True):
        result = CliRunner().invoke(cli.gdi_userportal, ["profiles", "prune", *args], input=input_)
    return result, rebuild


def test_prune_is_a_dry_run_by_default(db):
    result, rebuild = prune(db)

    assert result.exit_code == 0
    assert "custodian, has_structured_data" in result.output
    assert "Dry run: nothing was changed. Rerun with --delete" in result.output
    assert keys(db) == ["custodian", "guid", "has_structured_data", "related_resource"]
    rebuild.assert_not_called()


def test_prune_never_lists_the_extras_every_profile_keeps(db):
    result, _ = prune(db)

    listed = result.output.split("Orphaned extras")[1]
    assert "related_resource" not in listed
    assert "guid" not in listed


def test_declining_the_confirmation_deletes_nothing(db):
    result, rebuild = prune(db, ["--delete"], input_="n\n")

    assert result.exit_code != 0
    assert "Aborted" in result.output
    assert len(keys(db)) == 4
    rebuild.assert_not_called()


def test_confirming_deletes_the_orphans_and_reindexes_the_dataset(db):
    result, rebuild = prune(db, ["--delete"], input_="y\n")

    assert result.exit_code == 0
    assert "Deleted 2 extra(s) from 1 dataset(s)." in result.output
    assert keys(db) == ["guid", "related_resource"]
    rebuild.assert_called_once_with(package_id="p1")


def test_yes_skips_the_confirmation(db):
    result, _ = prune(db, ["--delete", "--yes"])

    assert result.exit_code == 0
    assert keys(db) == ["guid", "related_resource"]


def test_delete_with_nothing_to_prune_does_not_ask_or_touch_anything(db):
    result, rebuild = prune(db, ["--delete"], profiles="healthdcat_r8 gdi_current")

    assert result.exit_code == 0
    assert "Orphaned extras: 0 on 0 dataset(s)" in result.output
    assert len(keys(db)) == 4
    rebuild.assert_not_called()


def test_a_failed_reindex_is_logged_and_fails_the_command_but_the_delete_stands(db, caplog):
    with caplog.at_level(logging.ERROR, logger="ckanext.gdi_userportal.cli"):
        result, _ = prune(db, ["--delete", "--yes"], rebuild=mock.MagicMock(side_effect=RuntimeError("solr down")))

    assert result.exit_code == 1
    assert keys(db) == ["guid", "related_resource"]
    assert "could not reindex ds-one: solr down" in result.output
    assert "ckan gdi-userportal search-index rebuild" in result.output
    assert "1 of 1 dataset(s) could not be reindexed: ds-one" in result.output
    logged = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert any("ds-one" in record.getMessage() for record in logged)


def test_a_reindex_that_works_for_every_dataset_exits_zero(db):
    result, rebuild = prune(db, ["--delete", "--yes"])

    assert result.exit_code == 0
    assert "Reindexed 1 dataset(s)." in result.output
    rebuild.assert_called_once_with(package_id="p1")


def test_a_failed_delete_rolls_back_and_fails(db):
    with mock.patch.object(db, "rollback", wraps=db.rollback) as rollback, \
            mock.patch("ckanext.gdi_userportal.profile_packs.prune.delete_orphaned_extras", side_effect=RuntimeError("db gone")):
        result, rebuild = prune(db, ["--delete", "--yes"])

    assert result.exit_code != 0
    assert isinstance(result.exception, RuntimeError)
    rollback.assert_called_once_with()
    rebuild.assert_not_called()
    assert len(keys(db)) == 4


@pytest.mark.parametrize("profiles", [None, "", "   "])
def test_prune_refuses_to_guess_the_enabled_profiles(db, profiles):
    result, rebuild = prune(db, ["--delete", "--yes"], profiles=profiles)

    assert result.exit_code == 1
    assert "is not set, so the enabled profiles are unknown" in result.output
    assert len(keys(db)) == 4
    rebuild.assert_not_called()


def test_prune_refuses_an_unknown_enabled_profile(db):
    result, _ = prune(db, ["--delete", "--yes"], profiles="nope")

    assert result.exit_code == 1
    assert "unknown metadata profile 'nope'" in result.output
    assert len(keys(db)) == 4


def modified(db, package_id):
    return db.execute(text("SELECT metadata_modified FROM package WHERE id = :id"), {"id": package_id}).scalar()


def test_a_delete_sets_metadata_modified_of_the_dataset(db):
    prune(db, ["--delete", "--yes"])

    assert modified(db, "p1") != "2026-01-01 00:00:00"


def hide_the_dataset(db, profile="healthdcat_r8"):
    """p1 was harvested by a source that names a profile this deployment does not enable."""
    import json

    db.execute(text("CREATE TABLE harvest_source (id TEXT PRIMARY KEY, title TEXT, active BOOLEAN, config TEXT)"))
    db.execute(
        text("CREATE TABLE harvest_object (id TEXT, package_id TEXT, harvest_source_id TEXT, current BOOLEAN, import_finished TEXT, gathered TEXT)")
    )
    db.execute(text("INSERT INTO harvest_source VALUES ('s1', 'Oslo', 1, :c)"), {"c": json.dumps({"metadata_profile": profile})})
    db.execute(text("INSERT INTO harvest_object VALUES ('o1', 'p1', 's1', 1, '2026-01-01', '2026-01-01')"))
    db.commit()


def test_a_hidden_dataset_keeps_its_extras_and_is_reported_as_kept(db):
    hide_the_dataset(db)

    result, rebuild = prune(db, ["--delete", "--yes"])

    assert result.exit_code == 0
    assert "Kept, not pruned: 2 extra(s) on 1 hidden dataset(s)" in result.output
    assert "Orphaned extras: 0 on 0 dataset(s)" in result.output
    assert "Deleted" not in result.output
    assert keys(db) == ["custodian", "guid", "has_structured_data", "related_resource"]
    assert modified(db, "p1") == "2026-01-01 00:00:00"
    rebuild.assert_not_called()


def test_a_dataset_whose_source_names_an_enabled_profile_is_pruned(db):
    hide_the_dataset(db, profile="gdi_current")

    result, _ = prune(db, ["--delete", "--yes"])

    assert "Kept, not pruned" not in result.output
    assert keys(db) == ["guid", "related_resource"]
