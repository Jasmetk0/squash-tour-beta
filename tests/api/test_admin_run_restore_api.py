"""Real HTTP recovery on app-created SQLite state; no match is simulated.

One genuine two-Run fixture per storage format is reused through isolated DBs.
Fault injection interrupts real publication; it never fabricates an API result.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest

from beta_engine.api.routers import admin_run_restore as router
from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.infrastructure.db import run_restore_operation_store as operation_store
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.run_restore_reservations import TABLE as RESERVATIONS
from beta_engine.main import create_app
from tests.api.test_run_restore_preparation_api import _follow
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.run_restore_replacement import (
    assert_incoming_saved_state, assert_spent_identity_union, bundle_bytes,
    command_row, create_replacement_source, run_rows, source_views,
)
from tests.support.sqlite_safety_backup import get_json, read_physical_database

pytestmark = pytest.mark.pr_critical

PREFIX = "/admin/run-archives/restore"
JOURNAL = "run_branch_archive_receipts"
OPERATION_ID = "a" * 64
HASH = "b" * 64


@dataclass
class HttpTarget:
    server: object
    database: Path
    root: Path
    source: dict


@pytest.fixture(scope="module")
def http_sources(tmp_path_factory):
    return {
        storage: create_replacement_source(
            storage, tmp_path_factory.mktemp("restore-http-source-" + storage),
        )
        for storage in ("v1", "saved_v2")
    }


def _server(database, root):
    server = ApiServer(database_url=f"sqlite:///{database}")
    if root is not None:
        # Configure the actual application before the existing harness loads it.
        server.app = create_app(
            database_url=f"sqlite:///{database}", run_restore_operations_root=root,
        )
        server.server.config.app = server.app
    return server


@contextmanager
def _target(directory, source, root=None):
    database = directory / "target.db"
    database.write_bytes(source["database_bytes"])
    operations = root if root is not None else database.with_name(
        database.name + ".run-restore-operations"
    )
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(ENVIRONMENT_VARIABLE, source["storage"])
        server = _server(database, root)
        try:
            with server:
                yield HttpTarget(server, database, operations, source)
        finally:
            server.app.state.runtime.repository._engine.dispose()


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    text: str

    def json(self):
        return json.loads(self.text)


def _open_http(message):
    try:
        return urlopen(message, timeout=120)
    except HTTPError as response:
        return response


def _send(method, url, content=None, headers=None):
    message = Request(url, data=content, headers=headers or {}, method=method)
    with _open_http(message) as response:
        return HttpResponse(response.getcode(), response.read().decode("utf-8"))


def _json_post(server, path, payload):
    return _send(
        "POST", server.base_url + path, json.dumps(payload).encode("utf-8"),
        {"Content-Type": "application/json"},
    )


def _successful(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def _error(response, code, status):
    assert response.status_code == status, response.text
    payload = response.json()
    assert set(payload) == {"detail"}
    detail = payload["detail"]
    assert set(detail) == {"code", "message", "operation_id", "published", "blockers"}
    assert detail["code"] == code
    assert type(detail["message"]) is str
    assert type(detail["published"]) is bool
    assert type(detail["blockers"]) is list
    return detail


def _upload(target, raw, nonce):
    query = urlencode({
        "target_run_id": target.source["run_id"], "prepare_request_id": nonce,
    })
    return _send(
        "POST", target.server.base_url + PREFIX + "/prepare?" + query, raw,
        {"Content-Type": "application/vnd.squash.saved-branch+json"},
    )


def _prepare(target, nonce="reviewed-http-operation"):
    before = read_physical_database(target.database)
    prepared = _successful(_upload(target, target.source["raw"], nonce), 201)
    assert set(prepared) == {
        "schema_version", "operation_id", "prepare_request_id",
        "preparation_fingerprint", "preview",
    }
    assert prepared["schema_version"] == "admin_run_restore_preparation.v1"
    assert prepared["prepare_request_id"] == nonce
    assert len(prepared["operation_id"]) == 64
    assert prepared["preview"]["can_replace"] is True
    assert prepared["preview"]["blockers"] == []
    assert prepared["preview"]["run_id"] == target.source["run_id"]
    assert read_physical_database(target.database) == before
    operation = target.root / prepared["operation_id"]
    assert (operation / "preparation" / "source.sqbranch").read_bytes() == target.source["raw"]
    assert (operation / "operation.json").is_file()
    return prepared


def _route(prepared, action):
    return PREFIX + "/operations/" + prepared["operation_id"] + "/" + action


def _pins(prepared):
    return {
        "preparation_fingerprint": prepared["preparation_fingerprint"],
        "expected_preview_fingerprint": prepared["preview"]["preview_fingerprint"],
    }


def _confirm_fields(prepared):
    return {
        **_pins(prepared), "reviewed_at": prepared["preview"]["reviewed_at"],
        "command_id": prepared["operation_id"] + "." + "1" * 32,
        "explicit_confirmation": True, "operator_label": "HTTP recovery operator",
        "audit_reason": "Replace the reviewed older metadata Run",
    }


def _return_fields(prepared, replacement):
    return {
        **_pins(prepared),
        "replacement_command_id": replacement["command_id"],
        "expected_current_fingerprint": replacement["after_fingerprint"],
        "command_id": prepared["operation_id"] + "." + "2" * 32,
        "explicit_confirmation": True, "operator_label": "HTTP recovery operator",
        "audit_reason": "Return the original reviewed dirty Draft and Saved state",
    }


def _return_pins(fields):
    return {name: fields[name] for name in (
        "preparation_fingerprint", "expected_preview_fingerprint",
        "replacement_command_id", "expected_current_fingerprint",
    )}


def _result(wire, prepared, mode):
    assert set(wire) == {"schema_version", "operation_id", "result"}
    assert wire["schema_version"] == "admin_run_restore_result.v1"
    assert wire["operation_id"] == prepared["operation_id"]
    assert wire["result"]["mode"] == mode
    assert wire["result"]["preparation_fingerprint"] == prepared["preparation_fingerprint"]
    assert wire["result"]["preview_fingerprint"] == prepared["preview"]["preview_fingerprint"]
    return wire["result"]


def _stored_result(database, command_id):
    snapshot = read_physical_database(database)
    table = command_row(snapshot, JOURNAL, command_id)
    row = dict(zip(table["columns"], table["rows"][0]))
    return json.loads(row["result_json"])


def _other_run_unchanged(before, after, source):
    run_id = source["copy_receipt"]["run_id"]
    assert run_rows(before, run_id, excluded=(RESERVATIONS,)) == run_rows(
        after, run_id, excluded=(RESERVATIONS,),
    )
    command_id = source["copy_preview"]["command_id"]
    assert command_row(before, JOURNAL, command_id) == command_row(after, JOURNAL, command_id)
    assert_spent_identity_union(before, after, run_id)


def _assert_sealed_comparison(prepared, source):
    comparison = prepared["preview"]["same_run_comparison"]
    assert comparison["run_id"] == source["run_id"]
    assert comparison["status"] == "different"
    branch = next(row for row in comparison["branches"] if row["branch_id"] == source["branch_id"])
    newer = next(row for row in branch["revisions"] if row["revision_id"] == source["newer_saved_revision_id"])
    assert newer["archive"] is None
    assert newer["target"] is not None
    assert branch["status"] == "different"


def _replace_without_reading_result(target, prepared):
    _follow(target.server, target.source["copy_receipt"]["run_id"], True)
    before = read_physical_database(target.database)
    assert _successful(_json_post(target.server, _route(prepared, "review"), _pins(prepared))) == prepared
    assert read_physical_database(target.database) == before
    fields = _confirm_fields(prepared)
    # Receive headers, deliberately discard the committed response body.
    message = Request(
        target.server.base_url + _route(prepared, "confirm"),
        data=json.dumps(fields).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with _open_http(message) as response:
        assert response.getcode() == 201, response.read()
    expected = _stored_result(target.database, fields["command_id"])
    assert expected["status"] == "restored"
    assert_incoming_saved_state(target.server, target.source)
    _other_run_unchanged(before, read_physical_database(target.database), target.source)
    return fields, expected


def _return_preview(server, prepared, fields):
    wire = _successful(_json_post(server, _route(prepared, "return-preview"), _return_pins(fields)))
    assert wire["schema_version"] == "admin_run_restore_return_preview.v1"
    assert wire["operation_id"] == prepared["operation_id"]
    preview = wire["preview"]
    assert preview["expected_preview_fingerprint"] == fields["expected_preview_fingerprint"]
    assert preview["expected_current_fingerprint"] == fields["expected_current_fingerprint"]
    return preview


def _cold_return(target, prepared, fields, expected):
    with ColdApiServer(database_url=f"sqlite:///{target.database}", directory=target.database.parent) as cold:
        before = read_physical_database(target.database)
        wire = _successful(_json_post(cold, _route(prepared, "confirm"), fields), 201)
        assert _result(wire, prepared, "replace_existing_run") == expected
        assert read_physical_database(target.database) == before
        _follow(cold, target.source["copy_receipt"]["run_id"], False)
        before = read_physical_database(target.database)
        returning = _return_fields(prepared, expected)
        preview = _return_preview(cold, prepared, returning)
        assert preview["can_return"] is True
        assert preview["blockers"] == []
        assert preview["current_target_fingerprint"] == expected["after_fingerprint"]
        assert read_physical_database(target.database) == before
        returned = _successful(_json_post(cold, _route(prepared, "return"), returning), 201)
        result = _result(returned, prepared, "return_run_backup")
        assert result["status"] == "returned"
        assert result["after_fingerprint"] == prepared["preview"]["return_fingerprint"]
        original = {
            path: value for path, value in target.source["views"].items()
            if f"/{target.source['run_id']}/" in path
        }
        assert source_views(cold, target.source, target.source["run_id"]) == original
        _other_run_unchanged(before, read_physical_database(target.database), target.source)
        return returning, returned


def _retry_without_files(target, prepared, replacement, returning):
    assert not target.root.exists()
    with ColdApiServer(database_url=f"sqlite:///{target.database}", directory=target.database.parent) as cold:
        before = read_physical_database(target.database)
        for action, fields, expected in (replacement, returning):
            wire = _successful(_json_post(cold, _route(prepared, action), fields), 201)
            assert wire["result"] == expected
        _error(_json_post(cold, _route(prepared, "review"), _pins(prepared)), "operation_not_found", 404)
        assert read_physical_database(target.database) == before
        assert not target.root.exists()


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_http_prepare_replace_return_and_exact_retry_survive_restart_and_missing_files(
    tmp_path, http_sources, storage,
):
    source = http_sources[storage]
    assert not source["source_database"].exists()
    with _target(tmp_path, source) as target:
        assert not target.root.exists()
        prepared = _prepare(target, "restore.http:" + storage)
        _assert_sealed_comparison(prepared, source)
        sealed = bundle_bytes(target.root)
        assert _successful(_upload(target, source["raw"], prepared["prepare_request_id"]), 201) == prepared
        fields, expected = _replace_without_reading_result(target, prepared)
        assert bundle_bytes(target.root) == sealed
    returning, returned = _cold_return(target, prepared, fields, expected)
    assert bundle_bytes(target.root) == sealed
    shutil.rmtree(target.root)
    _retry_without_files(
        target, prepared, ("confirm", fields, expected),
        ("return", returning, returned["result"]),
    )


def test_review_and_nonce_retry_keep_original_target_snapshot_after_change(
    tmp_path, http_sources,
):
    with _target(tmp_path, http_sources["v1"]) as target:
        prepared = _prepare(target)
        sealed = bundle_bytes(target.root)
        _follow(target.server, target.source["run_id"], True)
        before = read_physical_database(target.database)
        reviewed = _successful(_json_post(target.server, _route(prepared, "review"), _pins(prepared)))
        assert reviewed["preview"]["can_replace"] is False
        assert "stale_restore_preview" in {item["code"] for item in reviewed["preview"]["blockers"]}
        assert reviewed["preparation_fingerprint"] == prepared["preparation_fingerprint"]
        assert reviewed["preview"]["preview_fingerprint"] == prepared["preview"]["preview_fingerprint"]
        assert reviewed["preview"]["same_run_comparison"] == prepared["preview"]["same_run_comparison"]
        assert _successful(_upload(target, target.source["raw"], prepared["prepare_request_id"]), 201) == reviewed
        _error(_json_post(target.server, _route(prepared, "confirm"), _confirm_fields(prepared)),
               "stale_restore_preview", 409)
        assert read_physical_database(target.database) == before
        assert bundle_bytes(target.root) == sealed


def test_http_requires_original_pins_audit_consent_and_archive_binding(tmp_path, http_sources):
    with _target(tmp_path, http_sources["v1"]) as target:
        prepared = _prepare(target)
        before, sealed = read_physical_database(target.database), bundle_bytes(target.root)
        fields = _confirm_fields(prepared)
        failures = (
            ({"explicit_confirmation": False}, "confirmation_required", 400),
            ({"operator_label": " "}, "invalid_restore_audit", 400),
            ({"preparation_fingerprint": "0" * 64}, "operation_review_mismatch", 409),
            ({"expected_preview_fingerprint": "0" * 64}, "operation_review_mismatch", 409),
            ({"reviewed_at": "2001-01-01 00:00:00"}, "operation_review_mismatch", 409),
        )
        for changed, code, status in failures:
            _error(_json_post(target.server, _route(prepared, "confirm"), {**fields, **changed}), code, status)
        _error(_json_post(target.server, _route(prepared, "review"),
                          {**_pins(prepared), "expected_preview_fingerprint": "0" * 64}),
               "operation_review_mismatch", 409)
        _error(_upload(target, target.source["newer_raw"], prepared["prepare_request_id"]),
               "prepare_request_id_reused", 409)
        assert read_physical_database(target.database) == before
        assert bundle_bytes(target.root) == sealed


def _confirmed(target):
    prepared = _prepare(target)
    fields = _confirm_fields(prepared)
    wire = _successful(_json_post(target.server, _route(prepared, "confirm"), fields), 201)
    return prepared, fields, _result(wire, prepared, "replace_existing_run")


def test_readonly_return_preview_rejects_changed_a_but_exact_replace_retry_survives(
    tmp_path, http_sources,
):
    with _target(tmp_path, http_sources["v1"]) as target:
        prepared, fields, result = _confirmed(target)
        _follow(target.server, target.source["run_id"], True)
        before, sealed = read_physical_database(target.database), bundle_bytes(target.root)
        returning = _return_fields(prepared, result)
        preview = _return_preview(target.server, prepared, returning)
        assert preview["can_return"] is False
        assert preview["expected_current_fingerprint"] == result["after_fingerprint"]
        assert preview["current_target_fingerprint"] != result["after_fingerprint"]
        assert "stale_restore_target" in {item["code"] for item in preview["blockers"]}
        _error(_json_post(target.server, _route(prepared, "return"), returning), "stale_restore_target", 409)
        retry = _successful(_json_post(target.server, _route(prepared, "confirm"), fields), 201)
        assert retry["result"] == result
        assert read_physical_database(target.database) == before
        assert bundle_bytes(target.root) == sealed


def _name_saved_target(target):
    """Author current metadata, then obtain a real Saved witness via normal Save."""
    name = "Original target name before archive replacement"
    with closing(sqlite3.connect(target.database)) as connection:
        connection.execute("UPDATE runs SET display_name=? WHERE run_id=?", (name, target.source["run_id"]))
        connection.commit()
    path = f"/run-containers/{target.source['run_id']}/branches/{target.source['branch_id']}/working-draft"
    draft = get_json(target.server, path)
    assert draft["status"] == "dirty"
    status, saved = _request("POST", target.server.base_url + path + "/save",
                             {"expected_draft_version": draft["draft_version"]})
    assert status == 201, saved
    return name


def test_readonly_return_detects_another_run_taking_original_name(tmp_path, http_sources):
    with _target(tmp_path, http_sources["v1"]) as target:
        name = _name_saved_target(target)
        prepared, _, result = _confirmed(target)
        other_run, _, _ = _create_run(target.server, display_name=name)
        assert other_run != target.source["run_id"]
        before = read_physical_database(target.database)
        returning = _return_fields(prepared, result)
        preview = _return_preview(target.server, prepared, returning)
        assert preview["can_return"] is False
        assert preview["current_target_fingerprint"] == result["after_fingerprint"]
        assert {
            "code": "unsupported_metadata_restore", "table": "runs",
            "detail": "The restored name belongs to another Run",
        } in preview["blockers"]
        _error(_json_post(target.server, _route(prepared, "return"), returning),
               "unsupported_metadata_restore", 409)
        assert read_physical_database(target.database) == before


def test_other_operation_cannot_replay_committed_commands(tmp_path, http_sources, monkeypatch):
    with _target(tmp_path, http_sources["v1"]) as target:
        prepared, fields, result = _confirmed(target)
        foreign = {**prepared, "operation_id": "f" * 64}
        assert foreign["operation_id"] != prepared["operation_id"]
        before, sealed = read_physical_database(target.database), bundle_bytes(target.root)

        _error(_json_post(target.server, _route(prepared, "confirm"),
                          {**fields, "audit_reason": "A different consent"}),
               "command_id_reused", 409)

        def unexpected_lookup(*_args, **_kwargs):
            pytest.fail("A foreign operation reached the durable receipt lookup")

        monkeypatch.setattr(RunRestoreCommandService, "_prior_only", unexpected_lookup)
        _error(_json_post(target.server, _route(foreign, "confirm"), fields), "invalid_command_id", 400)
        returning = _return_fields(prepared, result)
        returning["command_id"] = foreign["operation_id"] + "." + "2" * 32
        _error(_json_post(target.server, _route(foreign, "return"), returning), "invalid_command_id", 400)
        _error(_json_post(target.server, _route(foreign, "return-preview"), _return_pins(returning)),
               "invalid_command_id", 400)
        assert read_physical_database(target.database) == before
        assert bundle_bytes(target.root) == sealed


@pytest.fixture(scope="module")
def rejected_target(tmp_path_factory, http_sources):
    directory = tmp_path_factory.mktemp("restore-http-rejected-requests")
    configured_root = directory / "server-configured-private-store"
    with _target(directory, http_sources["v1"], configured_root) as target:
        assert target.server.app.state.run_restore_operations_root == configured_root
        yield target, read_physical_database(target.database)


def _template(action):
    pins = {"preparation_fingerprint": HASH, "expected_preview_fingerprint": HASH}
    consent = {
        **pins, "command_id": OPERATION_ID + "." + "1" * 32,
        "explicit_confirmation": True, "operator_label": "Operator", "audit_reason": "Reason",
    }
    parent = {
        "replacement_command_id": OPERATION_ID + "." + "2" * 32,
        "expected_current_fingerprint": HASH,
    }
    return {
        "review": pins, "confirm": {**consent, "reviewed_at": "2026-12-12 09:00:00"},
        "return-preview": {**pins, **parent}, "return": {**consent, **parent},
    }[action]


def _rejected_unchanged(target, before):
    assert read_physical_database(target.database) == before
    assert not target.root.exists()


@pytest.mark.parametrize(("action", "changes"), (
    ("review", {"operation_directory": "/tmp/client-controlled"}),
    ("confirm", {"source_path": "/tmp/client-controlled"}),
    ("return-preview", {"mode": "replace_existing_run"}),
    ("return", {"reviewed_at": "2026-12-12 09:00:00"}),
    ("review", {"preparation_fingerprint": True}),
    ("confirm", {"explicit_confirmation": "true"}),
    ("return", {"explicit_confirmation": 1}),
    ("confirm", {"command_id": OPERATION_ID + "." + "A" * 32}),
    ("return-preview", {"replacement_command_id": 1}),
    ("confirm", {"operator_label": 42}),
))
def test_control_bodies_are_closed_and_never_coerce(rejected_target, action, changes):
    target, before = rejected_target
    path = PREFIX + "/operations/" + OPERATION_ID + "/" + action
    _error(_json_post(target.server, path, {**_template(action), **changes}),
           "invalid_restore_request", 400)
    _rejected_unchanged(target, before)


@pytest.mark.parametrize("operation", ("%2e%2e", "%5c..%5c", "A" * 64, "a" * 65))
def test_operation_path_is_an_opaque_lowercase_digest(rejected_target, operation):
    target, before = rejected_target
    path = PREFIX + "/operations/" + operation + "/review"
    _error(_json_post(target.server, path, _template("review")), "invalid_restore_request", 400)
    _rejected_unchanged(target, before)


@pytest.mark.parametrize("query_suffix", (
    "&target_run_id=duplicate", "&prepare_request_id=duplicate",
    "&operation_directory=%2Ftmp%2Fclient-controlled",
))
def test_prepare_query_rejects_duplicate_and_unknown_fields(rejected_target, query_suffix):
    target, before = rejected_target
    query = urlencode({"target_run_id": target.source["run_id"], "prepare_request_id": "strict-query"})
    response = _send(
        "POST", target.server.base_url + PREFIX + "/prepare?" + query + query_suffix,
        target.source["raw"],
    )
    _error(response, "invalid_restore_request", 400)
    _rejected_unchanged(target, before)


@pytest.mark.parametrize("raw", (
    b'{"preparation_fingerprint":NaN}',
    b'{"preparation_fingerprint":"first","preparation_fingerprint":"second"}',
    b'[]',
))
def test_json_control_parser_rejects_nonfinite_duplicate_and_nonobject_input(rejected_target, raw):
    target, before = rejected_target
    response = _send(
        "POST", target.server.base_url + PREFIX + "/operations/" + OPERATION_ID + "/review",
        raw, {"Content-Type": "application/json"},
    )
    _error(response, "invalid_restore_request", 400)
    _rejected_unchanged(target, before)


def test_control_transport_rejects_query_media_type_and_body_overflow(rejected_target):
    target, before = rejected_target
    path = PREFIX + "/operations/" + OPERATION_ID + "/review"
    _error(_json_post(target.server, path + "?operation_directory=foreign", _template("review")),
           "invalid_restore_request", 400)
    response = _send(
        "POST", target.server.base_url + path, json.dumps(_template("review")).encode("utf-8"),
        {"Content-Type": "text/plain"},
    )
    _error(response, "invalid_restore_content_type", 415)
    response = _send(
        "POST", target.server.base_url + path, b" " * (router.MAX_CONTROL_BYTES + 1),
        {"Content-Type": "application/json"},
    )
    _error(response, "restore_request_too_large", 413)
    _rejected_unchanged(target, before)


def test_source_upload_budget_is_checked_before_facade_or_storage(rejected_target, monkeypatch):
    target, before = rejected_target
    # Exercise the real streamed boundary at a scaled budget, without allocating 128 MiB.
    monkeypatch.setattr(router, "MAX_ARCHIVE_BYTES", 4)
    _error(_upload(target, b"12345", "bounded-upload"), "restore_request_too_large", 413)
    _rejected_unchanged(target, before)


def test_get_and_missing_operation_never_create_server_directories(rejected_target):
    target, before = rejected_target
    for path in (PREFIX + "/prepare", PREFIX + "/operations/" + OPERATION_ID + "/review"):
        response = _send("GET", target.server.base_url + path)
        assert response.status_code == 405, response.text
    _error(_json_post(
        target.server, PREFIX + "/operations/" + OPERATION_ID + "/review", _template("review"),
    ), "operation_not_found", 404)
    _rejected_unchanged(target, before)


def test_source_run_id_cannot_be_substituted_with_another_target(rejected_target):
    target, before = rejected_target
    query = urlencode({
        "target_run_id": target.source["copy_receipt"]["run_id"],
        "prepare_request_id": "foreign-run",
    })
    response = _send(
        "POST", target.server.base_url + PREFIX + "/prepare?" + query,
        target.source["raw"],
    )
    _error(response, "source_run_mismatch", 400)
    _rejected_unchanged(target, before)


def test_publication_uncertainty_is_structured_and_does_not_restart_preparation(
    tmp_path, http_sources, monkeypatch,
):
    with _target(tmp_path, http_sources["v1"]) as target:
        before = read_physical_database(target.database)
        publish = operation_store.publish_record

        def publish_then_fail(owner, filename, data, budget):
            publish(owner, filename, data, budget)
            raise OSError("Injected after actual request-record publication")

        with monkeypatch.context() as fault:
            fault.setattr(operation_store, "publish_record", publish_then_fail)
            detail = _error(_upload(target, target.source["raw"], "uncertain-publication"),
                            "operation_publication_uncertain", 503)
        assert detail["published"] is True
        operation = target.root / detail["operation_id"]
        assert (operation / "request.json").is_file()
        assert not (operation / "operation.json").exists()
        retained = bundle_bytes(target.root)
        retried = _error(_upload(target, target.source["raw"], "uncertain-publication"),
                         "operation_incomplete", 409)
        assert retried["operation_id"] == detail["operation_id"]
        assert retried["published"] is True
        assert bundle_bytes(target.root) == retained
        assert read_physical_database(target.database) == before
