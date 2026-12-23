"""Contract coverage for future package feeds on the current parentless runtime."""

from contextlib import closing
import json
from pathlib import Path

import pytest

from tests.api.test_gen2_admin_restore import _rows
from tests.support.gen2_native import NativeScenario, RankedMain
from tests.support.gen2_native_qmain import published_professionals


def _head(career, branch):
    with closing(career.sqlite()) as db:
        return db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?", (branch,),
        ).fetchone()


def _same_state(actual, expected):
    for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "edition_evidence",
                "contributions", "players", "saved_completed_seasons"):
        assert actual[key] == expected[key], key


@pytest.mark.pr_critical
def test_generated_package_is_the_reviewed_cup_shape_and_never_overwrites(tmp_path):
    source = Path(__file__).resolve().parents[1] / "fixtures" / "gen2_native_cup_package.json"
    assert RankedMain().document(NativeScenario().calendar) == json.loads(source.read_text(encoding="utf-8"))

    scenario = NativeScenario(main=RankedMain())
    target = tmp_path / "career.sqlite"
    sidecar = target.with_name(target.name + "-wal")
    with pytest.raises(ValueError, match="must not alias"):
        scenario.create(target, source=sidecar)
    assert not target.exists() and not sidecar.exists()

    sidecar.write_bytes(b"belongs to another career")
    with pytest.raises(FileExistsError):
        scenario.create(target)
    assert not target.exists() and sidecar.read_bytes() == b"belongs to another career"

    old_source = tmp_path / "preserve.json"
    old_source.write_text("unchanged", encoding="utf-8")
    with pytest.raises(FileExistsError):
        scenario.create(tmp_path / "other.sqlite", source=old_source)
    assert old_source.read_text(encoding="utf-8") == "unchanged"

@pytest.mark.smoke
def test_generated_native_main_rolls_season_after_fork_and_save_crash(tmp_path):
    """Eight-player Main, cross-year clock, atomic Save rollback, cold Restore and replay."""
    main = RankedMain(edition_id="synthetic-main", size=8)
    scenario = NativeScenario(population=16, width=3, offset=2, main=main)
    career = scenario.create(tmp_path / "career.sqlite")
    eid = main.edition_id
    edition = main.document(scenario.calendar)["entities"][0]["payload"]
    with career.serve() as tour:
        start = tour.view()
        assert len(start["players"]) == scenario.population
        assert start["saved_head_revision_id"] == career.root
        assert tour.lineage()["native_root_revision_id"] == career.root
        tour.step("create-edition", "schedule-main", data=edition)
        tour.save()
        for week in (2, 3):
            tour.step("transition", f"open-w{week}")
            current = tour.save()
            assert current["state"]["week"]["week"] == week
        active = [p["player_id"] for p in current["players"] if p["status"] == "active"]
        retired = [p["player_id"] for p in current["players"] if p["status"] == "retired"]
        assert len(active) == 15 and len(retired) == 1
        assert "Retired" in str(tour.review(
            "submit", "reject-retired", edition_id=eid, data={"player_ids": retired}, expected=409,
        ))
        # Only a player who has already turned pro can enter.
        professionals = published_professionals(current)
        entrants = sorted(professionals)[:main.size]
        assert len(entrants) == main.size
        tour.step("submit", "submit-main", edition_id=eid, data={"player_ids": entrants})
        tour.step("approve", "approve-main", edition_id=eid)
        tour.step("draw", "draw-main", edition_id=eid)
        tour.save()
        played = [tour.step("next-slot", f"round-{i}") for i in (1, 2, 3)]
        assert [len(r["match_ids"]) for r in played] == [4, 2, 1]
        assert [r["slot"] for r in played] == sorted({r["slot"] for r in played})
        assert "Save and review again" in str(tour.review(
            "confirm-result", "confirm-unsaved-main", edition_id=eid, expected=409,
        ))
        tour.save()
        tour.step("confirm-result", "confirm-main", edition_id=eid)
        closed = tour.save()
        assert closed["saved_completed_seasons"] == []
        assert {r["status"] for rows in closed["contributions"].values() for r in rows} == {
            "awaiting_activation",
        }
        assert "season_transition_required" in str(tour.review("transition", "wrong-rollover", expected=409))

    source_head = _head(career, career.source)
    # Fork is an internal L5 operation; all subsequent sporting actions use
    # actual Admin HTTP, never a hand-edited SQLite revision or test stub.
    fork, fork_revision = "rollover-fork", "rollover-fork-root"
    career.fork(branch=fork, revision=fork_revision)
    with career.serve(branch=fork, crash_at="save_before_commit") as tour:
        assert tour.view()["saved_head_revision_id"] == fork_revision
        _same_state(tour.view(), closed)
        reviewed = tour.review("season-transition", "open-s2")
        result = tour.execute(reviewed)
        interrupted = tour.view()
        assert not interrupted["saved"] and interrupted["saved_head_revision_id"] == fork_revision
        assert interrupted["state"]["week"]["season_index"] == 1
        assert interrupted["state"]["week"]["week"] == 1
        assert interrupted["saved_completed_seasons"] == []
        journaled = _rows(career.database)
        tour.crash_during_save(interrupted)

    assert _rows(career.database) == journaled
    assert _head(career, career.source) == source_head
    with career.serve(branch=fork) as tour:
        # Recovery annotates this process's view. Every pre-crash field must
        # still match exactly, and the marker must identify this fork's HEAD.
        assert "draft_recovery" not in interrupted
        assert tour.view() == {
            **interrupted,
            "draft_recovery": {
                "schema_version": "gen2_admin_draft_recovery.v1",
                "status": "verified_working_draft",
                "entries": 1,
                "saved_head_revision_id": fork_revision,
            },
        }
        assert tour.execute(reviewed) == result
        assert _rows(career.database) == journaled
        published = tour.save()
        assert "draft_recovery" not in published
        publication = published["saved_head_revision_id"]
        assert published["saved_completed_seasons"] == [0]
        # The rank points post only at rollover. They come from actual rounds
        # and terminal confirmation, not fabricated contribution/ranking rows.
        ranking = published["state"]["rankings"][-1]["rows"]
        matches = published["edition_evidence"][eid]["matches"]
        assert len(matches) == len({m["match_id"] for m in matches}) == 7
        assert {m["match_id"] for m in matches} == {mid for r in played for mid in r["match_ids"]}
        assert all(m["rally_count"] > 0 for m in matches)
        points = [100, 60, 30, 30, 15, 15, 15, 15]
        assert [r["points"] for r in ranking] == points + [0] * (len(ranking) - len(points))
        assert set(professionals) <= {r["player_id"] for r in ranking} <= set(active)
        assert set(entrants) == {r["player_id"] for r in ranking if r["points"]}
        by_id = {match["match_id"]: match for match in matches}
        field = set(entrants)
        scores = {r["player_id"]: r["points"] for r in ranking}
        for round_result, loser_points in zip(played, (15, 30, 60), strict=True):
            participants, winners = [], set()
            for match_id in round_result["match_ids"]:
                match = by_id[match_id]
                pair = {match["player_a_id"], match["player_b_id"]}
                winner = match["winner_player_id"]
                assert match["slot"] == round_result["slot"] and winner in pair
                participants.extend(pair)
                winners.add(winner)
                loser, = pair - {winner}
                assert scores[loser] == loser_points
            assert len(participants) == len(set(participants)) and set(participants) == field
            field = winners
        assert field == {ranking[0]["player_id"]}
        retained = _rows(career.database)
        assert tour.execute(reviewed) == result  # retry even after the journal is cleared
        assert _rows(career.database) == retained

        target = closed["saved_head_revision_id"]
        review = tour.restore_review(target)
        assert review["target_saved_revision"]["root"] == source_head[1]
        restored = tour.restore(target, review=review)["saved_revision"]["revision_id"]
        _same_state(tour.view(), closed)
        retained = _rows(career.database)
        tour.restore(target, review=review, expected=409)
        assert _rows(career.database) == retained

    with career.serve(branch=fork) as tour:
        assert tour.view()["saved_head_revision_id"] == restored
        _same_state(tour.view(), closed)
        recovered = tour.restore(publication)["saved_revision"]["revision_id"]
        _same_state(tour.view(), published)
        assert [r["revision_id"] for r in tour.lineage()["saved_revisions"][-4:]] == [
            fork_revision, publication, restored, recovered,
        ]
    with career.serve() as tour:
        _same_state(tour.view(), closed)
        for sibling in (fork_revision, publication, restored, recovered):
            tour.revision(sibling, expected=409)

    assert _head(career, career.source) == source_head
    for branch, head, steps, revisions in (
        (career.source, source_head[0], 10, 6),
        (fork, recovered, 11, 10),
    ):
        assert career.audit(branch=branch) == {
            "started_at": career.root, "head": head, "anchor": "not-used",
            "steps": steps, "revisions": revisions,
        }
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert all(row[0].startswith("l5_") for row in
                   db.execute("SELECT name FROM sqlite_master WHERE type='table'"))
