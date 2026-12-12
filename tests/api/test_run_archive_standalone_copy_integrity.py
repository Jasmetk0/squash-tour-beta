"""Real HTTP/SQLite rejection of altered copied standalone match evidence."""

from __future__ import annotations

import json
import sqlite3

import pytest

from beta_engine.application import run_archive_copy_command_service as copy_commands
from beta_engine.domain.run_archive_copy_receipt import validate_archive_copy_command_receipt
from beta_engine.domain.run_branch_archive import encode, fail
from beta_engine.domain.simulation_slots import AuthoritativeMatchInput, fingerprint
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_standalone_copy_api import standalone_source
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.run_archive_copy_http import CREATED_AT, copy_confirm, copy_preview

pytestmark = [
    pytest.mark.pr_critical,
    pytest.mark.parametrize("standalone_source", ("v1",), indirect=True),
]


def _copied_match(server, raw):
    preview = copy_preview(
        server, raw, command_id="integrity-copy", created_at=CREATED_AT,
    )
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    return receipt


def _root(server, receipt):
    return (
        server.base_url
        + f"/admin/runs/{receipt['run_id']}/branches/{receipt['selected_branch_id']}"
        + "/authoritative-simulation"
    )


def _read_paths():
    return (
        "/standalone-match",
        "/match-replays",
        "/match-replay?group_id=standalone-match-group-1",
        "/match-replay/context?group_id=standalone-match-group-1",
    )


def _rehash_live_group(connection, scope):
    row = connection.execute(
        "SELECT * FROM simulation_event_groups WHERE run_id=? AND branch_id=?",
        scope,
    ).fetchone()
    payload = json.loads(row["payload_json"])
    payload["authoritative_input"]["branch_id"] = "forged-historical-owner"
    protected = AuthoritativeMatchInput.model_validate_json(
        json.dumps(payload["authoritative_input"])
    )
    result_fp = fingerprint({
        "input": protected.fingerprint, "result": payload["result"],
    })
    payload["result_fingerprint"] = result_fp
    for effect in payload["effects"]:
        effect["branch_id"] = protected.branch_id
        effect["match_input_fingerprint"] = protected.fingerprint
        effect["authoritative_result_fingerprint"] = result_fp
    # This passes the old replay reader's declared payload/column hash check.
    # The sealed origin must still reject the forged owner and derived hashes.
    connection.execute(
        "UPDATE simulation_event_groups SET payload_json=?, "
        "match_input_fingerprint=?,result_fingerprint=? WHERE run_id=? AND branch_id=?",
        (encode(payload).decode(), protected.fingerprint, result_fp, *scope),
    )


def _rehash_live_receipt(connection, scope):
    row = dict(connection.execute(
        "SELECT * FROM authoritative_simulation_commands WHERE run_id=? AND branch_id=?",
        scope,
    ).fetchone())
    payload = json.loads(row["result_json"])
    payload["source_request_fingerprint"] = "f" * 64
    row["result_json"] = encode(payload).decode()
    row["request_fingerprint"] = fingerprint(payload)
    # A self-consistent evidence wrapper alone does not authenticate its source.
    assert validate_archive_copy_command_receipt(row) is not None
    connection.execute(
        "UPDATE authoritative_simulation_commands SET result_json=?, "
        "request_fingerprint=? WHERE run_id=? AND branch_id=?",
        (row["result_json"], row["request_fingerprint"], *scope),
    )


def _delete_live_triple(connection, scope):
    for table in (
        "authoritative_simulation_commands", "simulation_event_groups", "simulation_slots",
    ):
        connection.execute(
            f"DELETE FROM {table} WHERE run_id=? AND branch_id=?", scope,
        )


MUTATIONS = {
    "rehashed_group_owner": _rehash_live_group,
    "rehashed_source_receipt": _rehash_live_receipt,
    "deleted_complete_triple": _delete_live_triple,
}


@pytest.mark.parametrize("mutation", tuple(MUTATIONS))
def test_warm_copied_match_reads_reject_changed_physical_evidence(
    tmp_path, standalone_source, mutation,
):
    raw, _, _ = standalone_source
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        receipt = _copied_match(server, raw)
        root = _root(server, receipt)
        for path in _read_paths():
            status, body = _request("GET", root + path)
            assert status == 200, body
        scope = receipt["run_id"], receipt["selected_branch_id"]
        with sqlite3.connect(target) as connection:
            connection.row_factory = sqlite3.Row
            MUTATIONS[mutation](connection, scope)
        changed = _dump(target)
        for path in _read_paths():
            status, body = _request("GET", root + path)
            assert status == 409, body
        assert _dump(target) == changed


def test_copied_original_simulation_command_is_not_retryable(
    tmp_path, standalone_source,
):
    raw, _, _ = standalone_source
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        receipt = _copied_match(server, raw)
        root = _root(server, receipt)
        before = _dump(target)
        status, body = _request("POST", root + "/standalone-match/simulate", {
            "command_id": "play-manual",
            "expected_workspace_fingerprint": "1" * 64,
            "seed": 777,
            "operator_label": "Admin",
            "audit_reason": "Real manual pair portability",
        })
        assert status == 409, body
        assert body["detail"]["code"] == "standalone_match_simulation_conflict"
        assert "not retryable" in body["detail"]["message"]
        assert _dump(target) == before
        status, replay = _request("GET", root + "/match-replay?group_id=standalone-match-group-1")
        assert status == 200 and replay["verified"] is True, replay


def _fault_after_sporting_install(install, observed, expected_scope):
    def interrupted(repository, session, archive):
        install(repository, session, archive)
        scope = archive.run.run_id, archive.run.viewer_branch_id
        assert scope == expected_scope
        for table in (
            "simulation_slots", "simulation_event_groups", "authoritative_simulation_commands",
        ):
            count = session.connection().exec_driver_sql(
                f"SELECT COUNT(*) FROM {table} WHERE run_id=? AND branch_id=?", scope,
            ).scalar_one()
            assert count == 1, table
        observed.append(scope)
        fail("test_standalone_copy_interruption", "Interrupted after actual sporting installation")
    return interrupted


def test_standalone_copy_rolls_back_actual_sporting_rows_before_receipt_and_retries(
    tmp_path, monkeypatch, standalone_source,
):
    raw, _, _ = standalone_source
    target = tmp_path / "interrupted.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        preview = copy_preview(
            server, raw, command_id="interrupted-match-copy", created_at=CREATED_AT,
        )
        expected_scope = (
            preview["candidate"]["run_id"], preview["candidate"]["viewer_branch_id"],
        )
        observed = []
        interrupted = _fault_after_sporting_install(
            copy_commands.install_archive, observed, expected_scope,
        )
        before = _dump(target)
        with monkeypatch.context() as guarded:
            guarded.setattr(copy_commands, "install_archive", interrupted)
            status, failed = copy_confirm(server, raw, preview)
        assert observed == [expected_scope]
        assert status == 409, failed
        assert failed["detail"]["code"] == "test_standalone_copy_interruption"
        assert _dump(target) == before
        status, receipt = copy_confirm(server, raw, preview)
        assert status == 201, receipt
        committed = _dump(target)
        assert copy_confirm(server, raw, preview) == (201, receipt)
        assert _dump(target) == committed
        for path in _read_paths():
            status, body = _request("GET", _root(server, receipt) + path)
            assert status == 200, body
