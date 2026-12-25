"""Use the actual Gen II Admin against a disposable Saved timeline."""
import pytest

from tests.api.test_gen2_publication_timeline import _create, selection
from tests.support.gen2_http import call


@pytest.mark.smoke
def test_prospective_ranking_review_is_scoped_and_read_only(tmp_path):
    request = selection()
    career = _create(tmp_path, request)
    with career.serve() as tour:
        before = tour.view()
        path = tour.url + "/ranking-policy/impact"
        change = {"expected_revision": career.root, "season_index": 0, "week": 6, "best_n": 8}
        report = call("POST", path, 200, change)
        assert report["previous"]["best_n"] == 4
        assert report["publications_in_scope"] == 5
        assert report["exclusive_stop_ordinal"] == 10
        assert report["warnings"] == ["MID_SEASON_CHANGE", "OUTSIDE_RECOMMENDED_BEST_N"]
        assert [ref["edition_id"] for ref in report["entry_references"]] == [request.editions[1].source.edition_id]
        assert report["review_only"] and not report["player_positions_projected"]
        assert call("POST", path, 200, change) == report
        for invalid in ({"week": 1}, {"week": 5}, {"expected_revision": "stale"}, {"best_n": 4}):
            call("POST", path, 409, {**change, **invalid})
        for invalid in ({"best_n": True}, {"best_n": 0}, {"apply": True}):
            call("POST", path, 422, {**change, **invalid})
        assert tour.view() == before
    assert career.audit()["head"] == career.root


@pytest.mark.smoke
def test_next_publication_uses_exact_reviewed_transition_without_mutating_the_save(tmp_path):
    from tests.api.test_gen2_ordinary_template_best_n import _play_segment
    from tests.api.test_gen2_ordinary_template_package import _play
    from tests.api.test_gen2_publication_timeline import plan, publication

    request = selection()
    first, _, third, fourth = request.ranking_timeline.changes
    request = request.model_copy(update={"ranking_timeline": plan(first, third, fourth)})
    career = _create(tmp_path, request)
    segment = _play_segment(career, request, 1, 10, career.root)
    assert len(segment["matches"]) == 11
    edition = request.editions[-1].source
    with career.serve() as tour:
        matches = _play(tour, (*edition.schedule.qualification, *edition.schedule.main))
        assert sum(map(len, matches)) == 11
        tour.step("confirm-result", "confirm-second", edition_id=edition.edition_id)
        before = tour.save()
    with career.serve() as tour:
        # Restart resets the session draft counter. Compare the entire cold view
        # on both sides of the review and the Saved authority across restart.
        cold = tour.view()
        assert cold == dict(before, draft_version=0)
        reviewed = tour.review("transition", "next-week")
        witness = {k:v for k, v in reviewed.items() if k != "explicit_confirmation"}
        path = tour.url + "/ranking-policy/impact"
        data = dict(expected_revision=before["saved_head_revision_id"], season_index=0, week=11, best_n=1,
                    transition=witness)
        report = call("POST", path, 200, data)
        assert report["player_positions_projected"] and report["review_only"]
        assert report["publications_in_scope"] == 1
        assert report["schema"] == "ordinary-ranking-impact.v2"
        proposal = report["projection"]
        changes = proposal["changes"]
        assert any(row["no_longer_counted"] and row["proposed_points"] < row["prior_points"] for row in changes)
        assert proposal["baseline_fingerprint"] != proposal["proposed_fingerprint"]
        assert call("POST", path, 200, data) == report
        call("POST", path, 409, {**data, "week": 13})
        call("POST", path, 409, {**data, "transition": {**witness, "expected_preview_fingerprint": "a"*64}})
        wrong = {**witness, "command": {**witness["command"], "action": "next-match"}}
        call("POST", path, 409, {**data, "transition": wrong})
        assert tour.view() == cold
        tour.execute(reviewed)
        after = tour.save()
        call("POST", path, 409, data)
        current = publication(after, 4)
        by_id = {r["player_id"]: r for r in current["rows"]}
        assert len(by_id) == proposal["roster_size"]
        for row in changes:
            original = by_id[row["player_id"]]
            assert (original["rank"], original["points"]) == (row["prior_rank"], row["prior_points"])
        print(f"reviewed changes={len(changes)} roster={len(by_id)}", flush=True)
    assert career.audit()["head"] == after["saved_head_revision_id"]


@pytest.mark.smoke
def test_next_season_best_n_change_cannot_rewrite_prior_publication(tmp_path):
    from tests.api.test_gen2_ordinary_template_best_n import _entry_for_week, _play_segment, _replay_from_root
    from tests.api.test_gen2_ordinary_template_package import _request
    from tests.api.test_gen2_publication_timeline import CLOCK, change, plan, publication

    request = _request(_entry_for_week(CLOCK, 1, 0, 51), _entry_for_week(CLOCK, 2, 0, 52), clock=CLOCK)
    rules = plan(change(CLOCK, 0, 4), change(CLOCK, 53, 2))
    request = request.model_copy(update={"ranking_timeline": rules})
    career = _create(tmp_path, request)
    segment = _play_segment(career, request, 1, 52, career.root)
    assert len(segment["matches"]) == 11
    from tests.api.test_gen2_ordinary_template_package import _play
    edition = request.editions[-1].source
    with career.serve() as tour:
        previous = publication(tour.view(), 4)
        matches = _play(tour, (*edition.schedule.qualification, *edition.schedule.main))
        assert sum(map(len, matches)) == 11
        tour.step("confirm-result", "confirm-closing", edition_id=edition.edition_id)
        tour.save()
    career.fork(branch="last-week", revision="last-week-root")
    with career.serve() as tour:
        before = tour.view()
        assert publication(before, 4) == previous
        reviewed = tour.review("season-transition", "next-season")
        witness = {k: v for k, v in reviewed.items() if k != "explicit_confirmation"}
        path = tour.url + "/ranking-policy/impact"
        data = dict(expected_revision=before["saved_head_revision_id"], season_index=1, week=1,
                    best_n=1, transition=witness)
        report = call("POST", path, 200, data)
        assert report["effective_ordinal"] == 52 and report["exclusive_stop_ordinal"] == 53
        assert report["warnings"] == ["OUTSIDE_RECOMMENDED_BEST_N"]
        proposal = report["projection"]
        changes = proposal["changes"]
        assert any(row["no_longer_counted"] and row["proposed_points"] < row["prior_points"] for row in changes)
        assert call("POST", path, 200, data) == report and tour.view() == before
        tour.execute(reviewed)
        after = tour.save()
        current = publication(after, 4)
        by_id = {r["player_id"]: r for r in current["rows"]}
        assert len(by_id) == proposal["roster_size"]
        for row in changes:
            original = by_id[row["player_id"]]
            assert (original["rank"], original["points"]) == (row["prior_rank"], row["prior_points"])
        print(f"reviewed changes={len(changes)} roster={len(by_id)} at S2W1", flush=True)
    with career.serve(branch="last-week") as tour:
        preserved = tour.view()
        assert publication(preserved, 4) == previous
    _replay_from_root(career, after)
    _replay_from_root(career, preserved, branch="last-week")
