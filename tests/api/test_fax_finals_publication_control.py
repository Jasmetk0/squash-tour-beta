"""Production SQLite/HTTP control for the verifier. This is a regular W4 event."""

from copy import deepcopy
from hashlib import sha256

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_followup_knockout import ROUNDS_EIGHT
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.fax_finals_acceptance import (
    Bracket,
    EvidenceTour,
    check_notice,
    check_played,
    check_publication,
    play_and_confirm,
    publish_and_reopen,
)
from tests.support.fax_reference import fax_finals_plan
from tests.support.verify_saved_fax_finals import verify

pytestmark = pytest.mark.pr_critical


def test_seven_real_matches_publication_restart_and_rejection_controls(tmp_path):
    db = f"sqlite:///{tmp_path / 'eight-player-control.sqlite'}"
    event = "eight-player-control"
    points = fax_finals_plan()["ranking_points_table"]
    with ApiServer(database_url=db) as server:
        setup(server, RunCalendar(4, 2, 2000, 3), count=8)
        tour = EvidenceTour(server, "run", "branch")
        start = tour.view()["state"]["week"]
        tour.execute("create-edition", "control-create", data={
            "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 404,
            "edition_id": event, "name": event, "main_entrant_count": 8, "start_slot": 1,
            "week": {**start, "week": 4}, "announcement_week": {**start, "week": 3},
            "ranked": True, "validity_weeks": 4, "point_table": points,
        })
        tour.save()
        tour.step("transition", "control-w3")
        before = tour.step("transition", "control-w4")
        tour.execute("submit", "control-submit", edition_id=event, data={
            "player_ids": [player["player_id"] for player in before["players"]],
        })
        for action in ("approve", "draw"):
            tour.execute(action, "control-" + action, edition_id=event)
        ready = tour.saved(tour.save()["revision_id"])
        (authority,) = ready["state"]["editions"]
        bracket = Bracket(
            event, 4, tuple(slot["player_id"] for slot in authority["draw"]["main"]["slots"]),
            tuple(f"{event}:{suffix}" for suffix in ROUNDS_EIGHT), points,
        )
        for fault in ("missing", "stale", "duplicate"):
            detached = deepcopy(ready)
            (notice,) = (t for t in detached["state"]["transitions"]
                         if event in t["public_event"].get("announced_edition_ids", ()))
            if fault == "stale":
                notice["target_week"]["week"] -= 1
            else:
                notice["public_event"]["announced_edition_ids"] = [] if fault == "missing" else [event, event]
            with pytest.raises(AssertionError, match="announcement"):
                check_notice(detached, bracket)
        confirmed = play_and_confirm(tour, ready, bracket)

    # The strict command must reject the control even with the correct authenticated head.
    path = tmp_path / "eight-player-control.sqlite"
    original = sha256(path.read_bytes()).digest()
    with pytest.raises(AssertionError, match="W61 FAX reference calendar"):
        verify(path, run="run", branch="branch", head=confirmed["saved_head_revision_id"], version="v10")
    assert sha256(path.read_bytes()).digest() == original
    published, _ = publish_and_reopen(db, bracket, confirmed)
    evidence = published["edition_evidence"][event]
    expected = check_played(bracket, evidence)
    assert sum(r["main_points"] for r in expected.values()) == 5600
    # Mutate detached inspection copies only. Never amend the signed SQLite data.
    for damage in ("missing", "duplicate", "no-rallies", "feeder", "points", "early"):
        changed = deepcopy(evidence)
        matches, results = changed["matches"], changed["results"]
        if damage == "missing":
            matches.pop()
        elif damage == "duplicate":
            matches[-1] = matches[0]
        elif damage == "no-rallies":
            matches[0]["rally_count"] = 0
        elif damage == "feeder":
            matches[-1]["player_a_id"] = "foreign-player"
        elif damage == "points":
            results[0]["main_points"] += 1
        else:
            results[0]["first_publication_week"] = {"season_index": 0, "week": 4}
        with pytest.raises(AssertionError):
            check_played(bracket, changed)
    for damage in ("duplicate", "missing", "wrong-player", "second-contribution", "wrong-total"):
        changed = deepcopy(published)
        row = changed["state"]["rankings"][-1]["rows"][0]
        (result,) = row["counted_results"]
        if damage == "duplicate":
            row["counted_results"].append(result)
            row["points"] *= 2
        elif damage == "missing":
            row.update(counted_results=[], points=0)
        elif damage == "wrong-player":
            result["player_id"] = "foreign-player"
        elif damage == "second-contribution":
            changed["contributions"][row["player_id"]] *= 2
        else:
            row["points"] += 1
        with pytest.raises(AssertionError):
            check_publication(changed, bracket, expected, week=1)
