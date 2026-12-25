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
def test_split_entry_impact_covers_later_roles_without_moving_an_earlier_cut(tmp_path):
    from tests.api.test_gen2_phase_publications import phase_request
    from tests.api.test_gen2_publication_timeline import change, plan

    request = phase_request()
    first, second = request.editions
    # Two seed lists can reuse one publication. The later explicit version
    # bounds the proposed change, even if an upcoming edition plays after it.
    policy = second.phase_policy.model_copy(update={"revision": 2, "qualification_seed_before_play_weeks": 2})
    second = second.model_copy(update={"phase_policy": policy})
    request = request.model_copy(update=dict(editions=(first, second),
                                             ranking_timeline=plan(change(request.calendar, 11, 5))))
    career = _create(tmp_path, request)
    with career.serve() as tour:
        before = tour.view()
        path = tour.url + "/ranking-policy/impact"

        def roles(week):
            report = call("POST", path, 200, dict(expected_revision=career.root, season_index=0, week=week, best_n=7))
            assert report["exclusive_stop_ordinal"] == 11
            assert report["schema"] == "ordinary-ranking-impact.v3"
            assert all(row["edition_id"] == second.source.edition_id for row in report["entry_references"])
            assert all(row["phase_policy"] == policy.fingerprint for row in report["entry_references"])
            return [(row["publication"], row["roles"]) for row in report["entry_references"]]

        seeds = [(10, ["main_seed", "qualification_seed"])]
        assert roles(11) == seeds
        assert roles(10) == [(9, ["qualification_entry"]), *seeds]
        assert roles(9) == [(8, ["main_entry"]), (9, ["qualification_entry"]), *seeds]
        assert tour.view() == before
    assert career.audit()["head"] == career.root
