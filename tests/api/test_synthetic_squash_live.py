"""Persist three pilot command receipts. Reopen on a stock, unextended API."""

import json
import multiprocessing
from dataclasses import replace
from types import SimpleNamespace

import pytest

from beta_engine.application import calendar_tour_service
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from tests.api.test_calendar_tour_flow import command, edition, inspect, save_tour, tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_synthetic_squash_calendar import OFFSET
from tests.api.test_synthetic_squash_entry import (
    FIRST, SECOND, _check_cut, _check_draw, _opening, _reject_newer_snapshot,
)
from tests.api.test_synthetic_squash_plan import _nr_submission, _zero_point_ranking
from tests.support.synthetic_squash_live import (
    ACTION, URL, Selection, _binding, check_selection, mount_entry,
)
from tests.support.synthetic_squash_live_replay import (
    compare_approval, field_after_closing, replay_saved,
)
from tests.support.synthetic_squash_season import get, post, transition
from tests.support.synthetic_squash_timing import position
from tests.support.synthetic_squash_updates import EARLY


@pytest.mark.pr_critical
@pytest.mark.parametrize("extra", [
    {"ranking_week": 8}, {"submission_week": 4}, {"player_ids": []}, {"window": "wild_card"},
])
def test_operator_cannot_supply_dates_ranking_or_invalid_selection(extra):
    with pytest.raises(ValueError):
        Selection.model_validate_json(json.dumps({"window": "main", "player_ids": ["a"], **extra}))


@pytest.mark.pr_critical
@pytest.mark.parametrize("week,players,error", [
    (5, ("a", "a"), "Duplicate player"),
    (5, ("b",), "slot was already recorded"),
    (6, ("a",), "prior application"),
])
def test_synthetic_slot_is_atomic_and_main_also_covers_qualification(week, players, error):
    prior = _nr_submission("a", "token", 5)
    choice = Selection(window="main" if week == 5 else "qualification", player_ids=players)
    with pytest.raises(ValueError, match=error):
        check_selection(choice, (prior,), position(OFFSET, week))


@pytest.mark.pr_critical
@pytest.mark.parametrize("week,has_binding,message", [
    (4, True, "before adoption"),
    (5, True, "before adoption"),
    (6, False, "Missing binding"),
])
def test_future_repeated_and_skipped_adoption_are_rejected(week, has_binding, message):
    publication = _zero_point_ranking()
    tour = SimpleNamespace(week=position(OFFSET, week), rankings=(publication.ranking_snapshot,))
    with pytest.raises(ValueError, match=message):
        _binding(tour, publication if has_binding else None, publication.ranking_week, "apply")


@pytest.mark.pr_critical
def test_same_week_number_on_a_different_clock_is_not_a_publication():
    publication = _zero_point_ranking()
    clock = replace(OFFSET, start_year=OFFSET.start_year + 1)
    tour = SimpleNamespace(week=position(clock, 5), rankings=(publication.ranking_snapshot,))
    with pytest.raises(ValueError, match="another clock"):
        _binding(tour, None, publication.ranking_week, "apply")


def _fail_after_write(stage):
    if stage == "after_tour_write":
        raise ValueError("Synthetic failure after writing the Tour")


def _reject_changes(url, approval):
    cmd = approval["command"]
    post(url + "/execute", {**approval, "explicit_confirmation": False}, 422)
    stale = post(url + "/execute", {**approval, "expected_preview_fingerprint": "f" * 64}, 409)
    assert "stale" in stale["detail"]["message"]
    changed = {**cmd, "expected_saved_head": "stale"}
    post(url + "/execute", {**approval, "command": changed}, 409)
    invalid = {**cmd["data"], "player_ids": ["unknown"]}
    post(url + "/preview", {**cmd, "data": invalid}, 409)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(calendar_tour_service, "_fault_injection_point", _fail_after_write)
        error = post(url + "/execute", approval, 409)
        assert "Synthetic failure" in error["detail"]["message"]


def _review(server, path, cmd):
    before = _dump(path)
    url = server.base_url + URL
    post(tour_url(server) + "/preview", {**cmd, "action": "submit"}, 409)
    review = post(url + "/preview", cmd, 200)
    approval = {
        "command": cmd, "expected_preview_fingerprint": review["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    _reject_changes(url, approval)
    assert _dump(path) == before
    return approval, review["impact"]


def _confirm(server, path, view, ids):
    week = view["state"]["week"]["week"]
    window = "qualification" if week == 6 else "main"
    cmd = command(
        view, ACTION, edition_id=EARLY.key, name=f"sample-window-{week}",
        data={"window": window, "player_ids": ids},
    )
    approval, expected = _review(server, path, cmd)
    public = server.base_url + "/viewer/runs/run/calendar-tour"
    original = get(public)
    url = server.base_url + URL + "/execute"
    draft = post(url, approval)
    assert draft["result"] == expected
    assert not draft["inspection"]["saved"] and get(public) == original
    assert draft["inspection"]["saved_head_revision_id"] == view["saved_head_revision_id"]
    save_tour(server)
    saved = _dump(path)
    assert post(url, approval)["result"] == expected
    post(url, {**approval, "command": {**cmd, "seed": 232}}, 409)
    assert _dump(path) == saved
    print("SAMPLE_LIVE_SAVE", week, window, len(ids), expected["ranking"], flush=True)


def _start(server, path):
    view = _opening(server)
    _confirm(server, path, view, [p["player_id"] for p in view["players"][4:]])


def _main(server, path):
    _, _, (first,) = replay_saved(server, 1)
    edition(server, FIRST.key, size=4)
    view = transition(server, inspect(server), 0, 5)
    rows = view["state"]["rankings"][-1]["rows"]
    assert [r["points"] for r in rows] == [120, 60, 30, 30, 0, 0]
    assert {s.player_id for s in first.submissions} == {r["player_id"] for r in rows[4:]}
    _confirm(server, path, view, [r["player_id"] for r in rows[1:4]])


def _qualification(server, path):
    _, target, _ = replay_saved(server, 2)
    order = target.ranking_authority.ranking_snapshot.rows
    view = transition(server, inspect(server), 0, 6)
    repeated = command(
        view, ACTION, edition_id=EARLY.key, name="repeated",
        data={"window": "qualification", "player_ids": [order[1].player_id]},
    )
    error = post(server.base_url + URL + "/preview", repeated, 409)
    assert "prior application" in error["detail"]["message"]
    _confirm(server, path, view, [order[0].player_id])


def _review_field(server, path, week):
    before = _dump(path)
    view = inspect(server)
    assert view["state"]["week"]["week"] == week
    target, rows, field = field_after_closing(server)
    anchor = target.ranking_authority
    _check_cut(rows, field, anchor)
    proof = _check_draw(anchor, field)
    compare_approval(server, view, target, field)
    if week == 8:
        _reject_newer_snapshot(server, view, anchor, field)
    assert not target.edition.capacity.qualifier_spots
    payload = target.model_dump(mode="json")
    payload["field"] = field.model_dump(mode="json")
    with pytest.raises(ValueError, match="foreign Edition ranking binding"):
        CalendarEditionAuthority.model_validate_json(json.dumps(payload))
    assert _dump(path) == before
    print("SAMPLE_LIVE_CUT", week, anchor.ranking_snapshot_fingerprint, proof, flush=True)
    return proof


def _draw_week(server, path):
    with pytest.raises(ValueError, match="still open"):
        field_after_closing(server)
    transition(server, inspect(server), 0, 7)
    proof = _review_field(server, path, 7)
    edition(server, SECOND.key, size=4)
    transition(server, inspect(server), 0, 8)
    return proof


def _play_week(server, path):
    return _review_field(server, path, 8)


def _phase(path, step, sender):
    server = ApiServer(database_url=f"sqlite:///{path}")
    if step < 3:
        mount_entry(server)
    with server:
        if step >= 3:
            post(server.base_url + URL + "/preview", {}, 404)
        operation = (_start, _main, _qualification, _draw_week, _play_week)[step]
        sender.send(operation(server, path))


def _run(context, path, step):
    receiver, sender = context.Pipe(duplex=False)
    with receiver, sender:
        child = context.Process(target=_phase, args=(path, step, sender))
        child.start()
        child.join()
        assert child.exitcode == 0, (step, child.exitcode)
        pid = child.pid
        child.close()
        assert receiver.poll()
        return pid, receiver.recv()


@pytest.mark.smoke
@pytest.mark.long_season
def test_saved_window_commands_survive_restarts_and_the_later_publication(tmp_path):
    context = multiprocessing.get_context("spawn")
    runs = [_run(context, tmp_path / "live.sqlite", step) for step in range(5)]
    assert len({pid for pid, _ in runs}) == 5
    assert runs[3][1] == runs[4][1] and len(runs[4][1]) == 3
    print("SAMPLE_LIVE_PASS", [pid for pid, _ in runs], "W5 main=3 q=2 reserve=1", flush=True)
