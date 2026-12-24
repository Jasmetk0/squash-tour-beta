"""One completed ordinary edition under two existing native archive orders."""
import pytest

from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_finals import MIXED, _spec
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _audit_saved_evidence, _create, _request, _selection, _source,
)

EARLY = "synthetic-z-played-first"
LATE = "synthetic-a-played-later"


def _restore_and_repeat_archived_edition(career, request, before, played, original):
    branch = "chronological-archive-control"
    career.fork(branch=branch, revision="chronological-archive-root")
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(before["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == before["tour_fingerprint"]
        assert not restored["edition_evidence"]

    restored_id = receipt["saved_revision"]["revision_id"]
    repeated = _play_segment(career, request, 8, 11, restored_id, branch=branch)
    assert repeated["matches"] == played["matches"]
    with career.serve(branch=branch) as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == repeated["saved_head_revision_id"]
        assert cold["edition_evidence"] == original["edition_evidence"]
        assert cold["state"]["rankings"][-1] == original["state"]["rankings"][-1]
    _audit_saved_evidence(career, branch, {
        "selection": request.model_dump_json(), "revision": repeated["saved_head_revision_id"],
        "archive_expectation": (EARLY, True), "bindings": [], "matches": {},
    })
    _replay_from_root(career, repeated, branch=branch)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == played["saved_head_revision_id"]


@pytest.mark.smoke
def test_existing_chronological_portfolio_closes_a_completed_ordinary_edition_earlier(tmp_path):
    early = _selection(_source(CLOCK, SMALL, event=EARLY, week=9))
    late = _selection(_source(CLOCK, SMALL, event=LATE, week=15))
    legacy = _request(late, early)
    chronological = legacy.model_copy(update={
        "schema_version": MIXED, "finals": (_spec(EARLY, 0, 20),),
    })

    for order, request, archived in (("id", legacy, False), ("chronological", chronological, True)):
        folder = tmp_path / order
        folder.mkdir()
        career = _create(folder, request)
        if archived:
            before = _play_segment(career, request, 1, 8, career.root)
            assert not before["matches"]
            played = _play_segment(career, request, 8, 11, before["saved_head_revision_id"])
        else:
            played = _play_segment(career, request, 1, 11, career.root)
        assert len(set(played["matches"])) == 11
        with career.serve() as tour:
            view = tour.view()
            assert view["saved_head_revision_id"] == played["saved_head_revision_id"]
            assert view["edition_evidence"].keys() == {EARLY}
            _assert_best_fifteen(view, {10: early}, set(played["matches"]), target=10)
        _audit_saved_evidence(career, career.source, {
            "selection": request.model_dump_json(),
            "revision": played["saved_head_revision_id"],
            "archive_expectation": (EARLY, archived),
            "bindings": [],
            "matches": {},
        })
        _replay_from_root(career, played)
        if archived:
            _restore_and_repeat_archived_edition(career, request, before, played, view)
    print("W52 archive order control matches=11 per Run archived_by_ID=0 "
          "archived_chronologically=1 official_awards_verified=2 restore_fork=1 root_replays=3", flush=True)
