"""Manual native-fork attribute Set through real HTTP, SQLite, Save and reopen."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.sporting import PlayerSportingRecord
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, setup
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer, _request


def _player(tour, player_id, *, for_edit=False):
    query = "?include_attribute_edit=true" if for_edit else ""
    code, body = _request("GET", tour.url + f"/players/{player_id}" + query)
    assert code == 200, body
    return body


def _review_set(target, opening, prior):
    assert prior["manual_attribute_edit"] == {
        "draft_version": opening["draft_version"],
        "tour_fingerprint": opening["tour_fingerprint"],
        "sporting_started": False,
    }
    initial_record = PlayerSportingRecord.model_validate_json(json.dumps(prior["record"]))
    player_id = initial_record.player_id
    old = initial_record.attribute_value("Footwork")
    value = 0 if old else 200
    data = {"player_id": player_id, "attribute": "Footwork", "value": value}
    set_command = command(
        opening, "set-player-attribute", name="reviewed-attribute-set", data=data
    )
    code, preview = _request("POST", target.url + "/preview", set_command)
    assert code == 200, preview
    impact = preview["impact"]
    expected_attributes = [
        [name, value if name == "Footwork" else rating]
        for name, rating in initial_record.attributes
    ]
    expected_record = prior["record"] | {"attributes": expected_attributes}
    expected_ovr = PlayerSportingRecord.model_validate_json(json.dumps(expected_record)).ovr
    assert impact == {
        "schema_version": "native_player_attribute_set.v1",
        "origin": "Manual",
        "effective_week": opening["state"]["week"],
        "player_id": player_id,
        "attribute": "Footwork",
        "value_before": old,
        "value_after": value,
        "ovr_before": initial_record.ovr,
        "ovr_after": expected_ovr,
    }
    request = {
        "command": set_command,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    return request, impact, expected_record


def _reject_invalid_set_requests(target, request):
    set_command = request["command"]
    data = set_command["data"]
    for invalid in (
        {"value": True},
        {"value": "110"},
        {"value": 201},
        {"attribute": "OVR"},
        {"player_id": "missing-player"},
        {"unexpected": True},
    ):
        status, rejection = _request(
            "POST", target.url + "/preview",
            set_command | {"data": data | invalid},
        )
        assert status == 409, rejection
    status, rejection = _request(
        "POST", target.url + "/execute",
        request | {"expected_preview_fingerprint": "0" * 64},
    )
    assert status == 409, rejection


def _apply_set(target, request, opening, impact):
    set_command = request["command"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        retries = list(pool.map(
            lambda _: _request("POST", target.url + "/execute", request), range(2)
        ))
    assert retries[0] == retries[1] and retries[0][0] == 201
    _, result = retries[0]
    assert result["impact"] == impact and result["manual_save_required"]
    after = target.view()
    assert not after["saved"]
    assert after["draft_version"] == opening["draft_version"] + 1
    assert after["saved_head_revision_id"] == opening["saved_head_revision_id"]
    stale = set_command | {"command_id": "different-command-stale-basis"}
    assert _request("POST", target.url + "/preview", stale)[0] == 409
    conflict = request | {"command": set_command | {"audit_reason": "different"}}
    assert _request("POST", target.url + "/execute", conflict)[0] == 409


def _assert_saved_audit(saved, request, opening, impact):
    set_command = request["command"]
    expected_audit = {
        **impact,
        "command_id": set_command["command_id"],
        "operator_label": set_command["operator_label"],
        "audit_reason": set_command["audit_reason"],
    }
    assert saved["change_summary"]["manual_player_attribute_changes"] == [expected_audit]
    assert saved["parent_revision_id"] == opening["saved_head_revision_id"]


@pytest.mark.pr_critical
def test_manual_attribute_set_is_scoped_confirmed_saved_and_replayed(tmp_path):
    path = tmp_path / "manual-attribute.sqlite3"
    database_url = f"sqlite:///{path}"
    calendar = RunCalendar(7, 1, 2030, 3)
    with ApiServer(database_url=database_url) as server:
        repo, _ = setup(server, calendar, 4)
        source = sign_prospects(server, repo, calendar)
        original = Tour(server, "branch")
        original_view = original.view()
        created = fork(server, source["revision_id"])
        branch_id = created["branch_id"]
        target = Tour(server, branch_id)
        opening = target.view()
        player_id = opening["players"][0]["player_id"]
        peer_id = opening["players"][1]["player_id"]
        assert "manual_attribute_edit" not in _player(target, player_id)
        prior = _player(target, player_id, for_edit=True)
        peer_before = _player(target, peer_id)["record"]
        before = _dump(path)
        request, impact, expected_record = _review_set(target, opening, prior)
        set_command = request["command"]
        _reject_invalid_set_requests(target, request)
        status, rejection = _request(
            "POST", original.url + "/preview",
            command(original_view, "set-player-attribute", data=set_command["data"]),
        )
        assert status == 409 and "native fork" in rejection["detail"]["message"]
        assert _dump(path) == before

        _apply_set(target, request, opening, impact)
        assert _player(target, player_id)["record"] == expected_record
        assert _player(target, peer_id)["record"] == peer_before
        assert _player(original, player_id)["record"] == prior["record"]

        saved = target.save()
        _assert_saved_audit(saved, request, opening, impact)
        assert original.view() == original_view
        assert target.view()["saved"]

    with ApiServer(database_url=database_url) as server:
        target = Tour(server, branch_id)
        reloaded = _player(target, player_id)
        assert reloaded["record"] == expected_record
        assert reloaded["saved_head_revision_id"] == saved["revision_id"]
        next_saved = target.advance("normal-development-after-attribute-set")
        assert "manual_player_attribute_changes" not in next_saved["change_summary"]
        assert _player(Tour(server, "branch"), player_id)["record"] == prior["record"]


@pytest.mark.pr_critical
def test_manual_attribute_set_rejects_an_inherited_open_slot(tmp_path, prepared_slots):
    path = tmp_path / "partial-slot.sqlite3"
    copy_database(prepared_slots, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        original = Tour(server, "branch")
        original.execute("next-match", "source-starts-frozen-slot")
        partial = original.save()
        created = fork(server, partial["revision_id"])
        target = Tour(server, created["branch_id"])
        view = target.view()
        assert view["next_slot"]["completed"] == 1
        assert view["next_slot"]["remaining"] == 3
        player = _player(target, view["players"][0]["player_id"], for_edit=True)
        assert player["manual_attribute_edit"] == {
            "draft_version": view["draft_version"],
            "tour_fingerprint": view["tour_fingerprint"],
            "sporting_started": True,
        }
        before = _dump(path)
        status, rejection = _request(
            "POST",
            target.url + "/preview",
            command(
                view,
                "set-player-attribute",
                data={
                    "player_id": view["players"][0]["player_id"],
                    "attribute": "Footwork",
                    "value": 200,
                },
            ),
        )
        assert status == 409 and "already has sporting play" in rejection["detail"]["message"]
        assert _dump(path) == before
