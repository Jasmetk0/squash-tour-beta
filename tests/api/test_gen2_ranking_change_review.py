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
def test_admin_future_policy_does_not_conflate_main_admission_and_seeding(tmp_path):
    from tests.api.test_gen2_phase_publications import phase_request
    from tests.api.test_gen2_publication_timeline import change, plan

    source = phase_request()
    request = source.model_copy(update={
        "ranking_timeline": plan(change(source.calendar, 11, 8)), "entry_ranking": None,
    })
    career = _create(tmp_path, request)
    with career.serve() as tour:
        before = tour.view()
        path = tour.url + "/ranking-policy/impact"
        payload = {"expected_revision": career.root, "season_index": 0, "week": 10, "best_n": 12}
        report = call("POST", path, 200, payload)
        refs = report["entry_references"]
        assert [(r["publication"], r["role"]) for r in refs] == [(9, "qualification_entry"), (10, "main_seed")]
        assert all(r["phase_policy"] == request.editions[1].phase_policy.fingerprint for r in refs)
        assert report["exclusive_stop_ordinal"] == 11
        assert report["publications_in_scope"] == 2
        report = call("POST", path, 200, {**payload, "week": 9})
        assert [r["role"] for r in report["entry_references"]] == ["main_entry", "qualification_entry", "main_seed"]
        assert tour.view() == before
    assert career.audit()["head"] == career.root
