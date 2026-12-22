# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
``sync`` against a fake Solr that speaks HTTP: the schema it holds, the Schema API with its all-or-none batches,
a core reload and a document count. It is what replicas that start together or one after another meet.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import PACKS_DIR, load_module

CORE = "/solr/ckan"


@pytest.fixture(scope="module")
def solr():
    return load_module("profile_pack_solr_schema_sync", PACKS_DIR / "solr_schema.py")


class FakeSolr:
    """The state of one core, and the requests it got. ``documents`` maps a query to its numFound (default 0)."""

    def __init__(self):
        self.fields = {"id": {"name": "id", "type": "string", "indexed": True, "stored": True}}
        self.dynamic_fields = {"*": {"name": "*", "type": "string", "indexed": True, "stored": False}}
        self.copy_fields = []
        self.documents = {}
        self.posts = []  # the batches that were applied, as lists of (command, spec)
        self.reloads = 0
        self.before_post = []  # callables that run once before a POST is handled: another replica
        self.answers = []  # statuses to answer the next POSTs with, instead of handling them (None: handle)
        self.requests = []

    def handle_post(self, commands):
        for action in list(self.before_post):
            self.before_post.remove(action)
            action(self)
        if self.answers:
            status = self.answers.pop(0)
            if status:
                return status, {"error": {"msg": "Solr said %d" % status, "code": status}}
        # all or none: every command is checked against the state as it is before the first is applied
        for command, spec in commands:
            if command == "add-field" and spec["name"] in self.fields:
                return 400, {"error": {"msg": "Field '%s' already exists." % spec["name"], "code": 400}}
            if command == "add-field" and spec["type"] == "no_such_type":
                return 400, {"error": {"msg": "unknown type", "code": 400}}
        for command, spec in commands:
            if command in ("add-field", "replace-field"):
                self.fields[spec["name"]] = dict(spec)
            elif command == "add-copy-field":
                self.copy_fields.append((spec["source"], spec["dest"]))
        self.posts.append(commands)
        return 200, {"responseHeader": {"status": 0}}


@pytest.fixture
def fake():
    state = FakeSolr()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body):
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            state.requests.append(self.path)
            if url.path == CORE + "/schema/fields":
                self._send(200, {"fields": list(state.fields.values())})
            elif url.path == CORE + "/schema/dynamicfields":
                self._send(200, {"dynamicFields": list(state.dynamic_fields.values())})
            elif url.path == CORE + "/schema/copyfields":
                self._send(200, {"copyFields": [{"source": a, "dest": b} for a, b in state.copy_fields]})
            elif url.path == CORE + "/schema/fieldtypes":
                self._send(200, {"fieldTypes": [{"name": n} for n in ("string", "boolean", "long", "no_such_type")]})
            elif url.path == CORE + "/select":
                self._send(200, {"response": {"numFound": state.documents.get(query["q"][0], 0)}})
            elif url.path == "/solr/admin/cores":
                state.reloads += 1
                self._send(200, {"responseHeader": {"status": 0}})
            else:
                self._send(404, {})

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            commands = json.loads(raw, object_pairs_hook=lambda pairs: pairs)
            status, body = state.handle_post([(command, dict(spec)) for command, spec in commands])
            self._send(status, body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    state.url = "http://127.0.0.1:%d%s" % (server.server_address[1], CORE)
    yield state
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def no_pause(solr, monkeypatch):
    monkeypatch.setattr(solr, "_pause", lambda: None)
    monkeypatch.setattr(solr.time, "sleep", lambda seconds: None)


def wanted_fields(solr, *specs, copy_fields=()):
    return solr.SolrSchema(
        fields={spec["name"]: spec for spec in specs},
        copy_fields=list(copy_fields),
        field_types={"string", "boolean", "long", "no_such_type"},
    )


def string(name, **attributes):
    return {"name": name, "type": "string", **attributes}


# -- one request, and again when another replica got in first -------------------------------------


def test_every_command_goes_in_one_request_in_the_order_of_the_plan(solr, fake):
    wanted = wanted_fields(solr, string("a"), string("b"), string("c"), copy_fields=[("a", "text")])

    result = solr.sync(fake.url, wanted)

    assert len(fake.posts) == 1
    assert [(command, spec.get("name", spec.get("source"))) for command, spec in fake.posts[0]] == [
        ("add-field", "a"),
        ("add-field", "b"),
        ("add-field", "c"),
        ("add-copy-field", "a"),
    ]
    assert len(result.applied) == 4 and result.attempts == 1 and not result.reloaded


def test_nothing_is_sent_when_the_core_has_the_wanted_schema(solr, fake):
    wanted = wanted_fields(solr, string("a"))
    solr.sync(fake.url, wanted)
    fake.posts.clear()

    result = solr.sync(fake.url, wanted)

    assert fake.posts == [] and result.applied == [] and result.problems == []


def test_a_replica_that_added_a_field_first_makes_the_sync_plan_again_and_converge(solr, fake):
    wanted = wanted_fields(solr, string("a"), string("b"), string("c"))
    # another replica adds b between our read and our post
    fake.before_post.append(lambda state: state.fields.update({"b": string("b")}))

    result = solr.sync(fake.url, wanted)

    assert result.attempts == 2
    assert [spec["name"] for _, spec in fake.posts[0]] == ["a", "c"]
    assert set(fake.fields) >= {"a", "b", "c"}


def test_a_core_that_is_reloading_is_tried_again(solr, fake):
    fake.answers = [503, 503, None]

    result = solr.sync(fake.url, wanted_fields(solr, string("a")))

    assert result.attempts == 3 and "a" in fake.fields


def test_the_sync_gives_up_after_the_last_attempt_and_says_why(solr, fake):
    fake.answers = [503] * 5

    with pytest.raises(solr.SolrSchemaError, match="gave up after 3 attempts.*Solr said 503"):
        solr.sync(fake.url, wanted_fields(solr, string("a")), attempts=3)

    assert fake.posts == []


def test_a_batch_that_solr_refuses_with_nothing_changed_is_not_tried_again(solr, fake, monkeypatch):
    attempts = []
    original = solr.apply_commands

    def counting(url, commands):
        attempts.append(1)
        return original(url, commands)

    monkeypatch.setattr(solr, "apply_commands", counting)

    with pytest.raises(solr.SolrSchemaError, match="unknown type"):
        solr.sync(fake.url, wanted_fields(solr, {"name": "bad", "type": "no_such_type"}))

    assert len(attempts) == 1  # the second plan is the same batch and nobody changed the core: not a race


def test_dry_run_sends_nothing(solr, fake, tmp_path, capsys):
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("dataset_fields:\n- field_name: a\n", encoding="utf-8")
    schema_xml = tmp_path / "schema.xml"
    schema_xml.write_text('<schema name="t"><fieldType name="string" class="x"/></schema>', encoding="utf-8")

    code = solr.main(["sync", "--dataset-schema", str(dataset), "--schema-xml", str(schema_xml),
                      "--solr-url", fake.url, "--wait", "0", "--dry-run"])

    assert code == 0 and fake.posts == []
    assert "add-field a" in capsys.readouterr().out


# -- a field that the catch-all indexes now ------------------------------------------------------------

TAKEOVER = {"name": "trusted", "type": "boolean", "indexed": True, "stored": True, "docValues": True}


def test_a_field_with_documents_that_the_catch_all_indexes_is_not_added_without_allow_replace(solr, fake):
    fake.documents = {"*:*": 40, "trusted:[* TO *]": 12}

    result = solr.sync(fake.url, wanted_fields(solr, TAKEOVER))

    assert fake.posts == [] and fake.reloads == 0
    assert len(result.problems) == 1 and "dynamic field *" in result.problems[0]
    assert "type string -> boolean" in result.problems[0]
    assert result.problems[0].severity == solr.EXIT_REFUSED


def test_allow_replace_adds_it_and_leaves_the_reload_to_the_operator(solr, fake):
    fake.documents = {"*:*": 40, "trusted:[* TO *]": 12}

    result = solr.sync(fake.url, wanted_fields(solr, TAKEOVER), allow_replace=True)

    assert [command for command, _ in fake.posts[0]] == ["add-field"]
    assert fake.reloads == 0 and not result.reloaded and result.reindex_needed


def test_a_field_no_document_holds_is_added_and_the_core_reloaded(solr, fake):
    fake.documents = {"*:*": 40}

    result = solr.sync(fake.url, wanted_fields(solr, TAKEOVER))

    assert [command for command, _ in fake.posts[0]] == ["add-field"]
    assert fake.reloads == 1 and result.reloaded and result.problems == []


def test_in_a_core_without_documents_nothing_is_asked_per_field(solr, fake):
    solr.sync(fake.url, wanted_fields(solr, TAKEOVER))

    assert not [path for path in fake.requests if "trusted" in path]
    assert fake.reloads == 1


def test_the_reload_is_not_asked_for_a_change_without_a_reindex(solr, fake):
    solr.sync(fake.url, wanted_fields(solr, string("plain", stored=True)))

    assert fake.reloads == 0


# -- exit codes, the reload action and the URL ---------------------------------------------------------


def run(solr, fake_or_url, tmp_path, dataset_yaml, *extra):
    dataset = tmp_path / "dataset.yaml"
    dataset.write_text(dataset_yaml, encoding="utf-8")
    schema_xml = tmp_path / "schema.xml"
    schema_xml.write_text('<schema name="t"><fieldType name="string" class="x"/><fieldType name="long" class="x"/></schema>',
                          encoding="utf-8")
    url = getattr(fake_or_url, "url", fake_or_url)
    return solr.main(["sync", "--dataset-schema", str(dataset), "--schema-xml", str(schema_xml),
                      "--solr-url", url, "--wait", "0", *extra])


def test_exit_0_when_the_core_converged(solr, fake, tmp_path):
    assert run(solr, fake, tmp_path, "dataset_fields:\n- field_name: a\n") == 0
    assert run(solr, fake, tmp_path, "dataset_fields:\n- field_name: a\n") == 0


def test_exit_2_for_a_refusal_that_leaves_indexing_working(solr, fake, tmp_path, capsys):
    fake.fields["a"] = string("a")
    fake.documents = {"*:*": 10, "a:[* TO *]": 10}

    code = run(solr, fake, tmp_path, "dataset_fields:\n- field_name: a\n  validators: ignore_missing int_validator\n")

    out = capsys.readouterr()
    assert code == 2 and fake.posts == []
    assert "the core is not in sync" in out.out and "summary: added=0 replaced=0 removed=0 refused=1 exit=2" in out.out


def test_exit_3_when_a_list_field_is_single_valued_in_the_core(solr, fake, tmp_path):
    fake.fields["tags"] = string("tags")
    fake.documents = {"*:*": 10, "tags:[* TO *]": 10}

    code = run(solr, fake, tmp_path, "dataset_fields:\n- field_name: tags\n  preset: multiple_text\n")

    assert code == 3 and fake.posts == []


def test_exit_1_when_solr_cannot_be_reached(solr, tmp_path):
    assert run(solr, "http://127.0.0.1:1/solr/ckan", tmp_path, "dataset_fields:\n- field_name: a\n") == 1


def test_exit_1_when_the_batch_is_refused(solr, fake, tmp_path, capsys):
    fake.answers = [400, 400]

    code = run(solr, fake, tmp_path, "dataset_fields:\n- field_name: a\n")

    assert code == 1 and "Solr said 400" in capsys.readouterr().err


def test_a_url_with_a_password_fails_at_once_without_a_request(solr, tmp_path, capsys):
    code = run(solr, "http://solr:secret@solr:8983/solr/ckan", tmp_path, "dataset_fields:\n- field_name: a\n")

    err = capsys.readouterr().err
    assert code == 1 and "user name or password" in err and "secret" not in err


def test_the_reload_url_is_made_from_the_core_url(solr):
    assert solr.reload_url("http://solr:8983/solr/ckan/") == "http://solr:8983/solr/admin/cores?action=RELOAD&core=ckan"


def test_the_reload_action_reloads_the_core(solr, fake, capsys):
    code = solr.main(["reload", "--solr-url", fake.url, "--wait", "0"])

    assert code == 0 and fake.reloads == 1
    assert "reloaded the core" in capsys.readouterr().out


def test_the_hint_after_allow_replace_gives_the_sequence_with_the_reload_command(solr, fake, tmp_path, capsys):
    fake.fields["a"] = string("a")
    fake.documents = {"*:*": 10, "a:[* TO *]": 10}

    code = run(solr, fake, tmp_path, "dataset_fields:\n- field_name: a\n  validators: ignore_missing int_validator\n",
               "--allow-replace")

    err = capsys.readouterr().err
    assert code == 0
    assert "1. ckan gdi-userportal search-index clear" in err and "2. python3 -m" in err and "action=RELOAD&core=ckan" in err
    assert "3. ckan gdi-userportal search-index rebuild" in err
