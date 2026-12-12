"""Ordinary ranked Edition on the real FAX clock. No Finals adoption claim.

Each CLI boundary starts a new Python process over the same Saved SQLite file.
Use the ordinary v2 HTTP route until the v10/v11 public adoption route is ready.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_followup_knockout import ROUNDS_EIGHT
from tests.api.test_calendar_tour_flow import command, setup
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.fax_finals_acceptance import (
    Bracket, EvidenceTour, check_notice, check_played, check_publication,
    play_and_confirm, publish_and_reopen,
)
from tests.support.fax_reference import fax_finals_plan

EVENT = "ordinary-w61-publication-control"
POINTS = fax_finals_plan()["ranking_points_table"]


def _advance(tour, view, week):
    # Reuse the exact preceding signed inspection as Preview input.
    cmd = command(view, "transition", name=f"control-w{week}")
    status, preview = _request("POST", tour.url + "/preview", cmd)
    assert status == 200, (week, preview)
    status, result = _request("POST", tour.url + "/execute", {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    assert status == 201 and result["manual_save_required"], (week, result)
    return tour.saved(tour.save()["revision_id"])


def _remember(directory, view):
    (directory / "head.json").write_text(json.dumps({key: view[key] for key in (
        "saved_head_revision_id", "checkpoint_fingerprint", "tour_fingerprint",
    )}), encoding="utf-8")


def _reopen(directory, tour):
    saved = json.loads((directory / "head.json").read_text(encoding="utf-8"))
    view = tour.saved(saved["saved_head_revision_id"])
    assert all(view[k] == value for k, value in saved.items())
    return view


def _bracket(view):
    authority, = view["state"]["editions"]
    assert authority["edition"]["schema_version"] == "calendar_tournament_edition.v2"
    assert not authority.get("canonical_binding")
    return Bracket(
        EVENT, 61, tuple(slot["player_id"] for slot in authority["draw"]["main"]["slots"]),
        tuple(f"{EVENT}:{suffix}" for suffix in ROUNDS_EIGHT), POINTS,
    )


def _reject_false_race(directory, tour, view):
    db = directory / "w61-control.sqlite"
    def digest():
        with db.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").digest()

    before = digest()
    head = view["saved_head_revision_id"]
    url = tour.url.removesuffix("/calendar-tour") + "/finals-race/0/fax-standings"
    status, rejected = _request("GET", url + "?week=60&expected_revision_id=" + head)
    assert status == 409, (status, rejected)
    assert digest() == before
    print("NO_SYNTHETIC_RACE", head, status, rejected, flush=True)


def main(directory, phase):
    db = f"sqlite:///{directory / 'w61-control.sqlite'}"
    with ApiServer(database_url=db) as server:
        tour = EvidenceTour(server, "run", "branch")
        if phase == "start":
            setup(server, RunCalendar.fax_default(season_count=3), count=10)
            start = tour.view()["state"]["week"]
            assert (start["season_index"], start["week"]) == (0, 2)
            tour.execute("create-edition", "control-create", data={
                "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 404,
                "edition_id": EVENT, "name": EVENT, "main_entrant_count": 8, "start_slot": 1,
                "week": {**start, "week": 61}, "announcement_week": {**start, "week": 60},
                "ranked": True, "validity_weeks": 61, "point_table": POINTS,
            })
            view = tour.saved(tour.save()["revision_id"])
            _remember(directory, view)
            print("SETUP", view["saved_head_revision_id"], start, flush=True)
            return
        view = _reopen(directory, tour)
        if phase.isdigit():
            first = view["state"]["week"]["week"] + 1
            assert first <= int(phase) <= 61
            for number in range(first, int(phase) + 1):
                started = time.monotonic()
                view = _advance(tour, view, number)
                assert view["state"]["week"]["week"] == number
                notice = view["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
                assert notice == ([EVENT] if number == 60 else [])
                print("SIGNED_WEEK", number, view["saved_head_revision_id"],
                      round(time.monotonic() - started, 2), "s", flush=True)
            _remember(directory, view)
            return
        if phase == "play":
            assert view["state"]["week"]["week"] == 61
            chosen = [p["player_id"] for p in view["players"] if p["status"] == "active"][:8]
            assert len(chosen) == len(set(chosen)) == 8
            tour.execute("submit", "control-submit", edition_id=EVENT, data={"player_ids": chosen})
            for action in ("approve", "draw"):
                tour.execute(action, "control-" + action, edition_id=EVENT)
            ready = tour.saved(tour.save()["revision_id"])
            bracket = _bracket(ready)
            assert set(bracket.players) == set(chosen)
            check_notice(ready, bracket)
            _reject_false_race(directory, tour, ready)
            confirmed = play_and_confirm(tour, ready, bracket)
            _remember(directory, confirmed)
            print("PLAYED", confirmed["saved_head_revision_id"], bracket.ids, flush=True)
            return
        bracket = _bracket(view)
        expected = check_played(bracket, view["edition_evidence"][EVENT])
        assert sum(r["main_points"] for r in expected.values()) == 5600
        if phase == "finish":
            check_publication(view, bracket, expected, week=2)
            _reject_false_race(directory, tour, view)
            status, summary = _request("GET", tour.url + "/seasons/0")
            assert status == 200 and summary["saved_head_revision_id"] == view["saved_head_revision_id"]
            season = summary["selected"]
            assert season["completed_edition_count"] == 1
            assert season["last_week_published_ranking"]["week"] == 61
            assert {r["player_id"]: r["awarded_points"] for r in season["players"]} == {
                pid: row["main_points"] for pid, row in expected.items()
            }
            print("W61_SIGNED_CONTROL", view["saved_head_revision_id"],
                  "S2 W2", {pid: row["main_points"] for pid, row in expected.items()},
                  "total", sum(r["main_points"] for r in expected.values()), flush=True)
            return
        assert phase == "publish"
        check_publication(view, bracket, expected, week=0)
    published, later = publish_and_reopen(db, bracket, view)
    _remember(directory, later)
    print("COLD_PUBLICATION", published["saved_head_revision_id"], later["saved_head_revision_id"],
          "exact_replays", len(bracket.ids), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run acceptance with Python assertions enabled")
    main(Path(sys.argv[1]), sys.argv[2])
