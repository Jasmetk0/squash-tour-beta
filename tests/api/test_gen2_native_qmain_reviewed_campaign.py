"""Real mixed-template W52 season and closed-history audit."""

import pytest

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.support.gen2_native_qmain import same_sporting_state
from tests.support.gen2_reviewed_campaign import ReviewedCampaign, advance_to


@pytest.mark.smoke
def test_reviewed_template_graph_plays_eight_actual_editions_and_reopens(tmp_path):
    case = ReviewedCampaign()
    career = case.create(tmp_path, confirm_changed_source=True)
    by_edition = {}
    seen = set()
    hashes = set()
    for window in case.windows:
        with career.serve() as tour:
            advance_to(tour, window.season, window.week - 2)
            fields = window.approve(tour, tuple(sorted(seen)))
            if seen:
                assert seen.intersection(pid for field in fields.values() for pid in field)
            seen.update(pid for field in fields.values() for pid in field)
            assert len(set.intersection(*(set(f) for f in fields.values()))) == 0
            by_edition.update(fields)
            for matches in window.play(tour).values():
                assert not hashes.intersection(r["match_id"] for r in matches)
                hashes.update(r["match_id"] for r in matches)
    with career.serve() as tour:
        advance_to(tour, 1, 1)
        next_year = tour.full_view()
        assert next_year["saved_completed_seasons"] == [0]
        assert set(_points(next_year)) == {(pid, eid) for eid, rows in by_edition.items() for pid in rows}
        assert sum(len(row["matches"]) for row in next_year["edition_evidence"].values()) == len(hashes) == 79
    with career.serve() as tour:
        cold = tour.full_view()
        same_sporting_state(cold, next_year)
        assert cold["saved_head_revision_id"] == next_year["saved_head_revision_id"]
    audit = career.audit()
    assert audit["anchor"] == "not-used"
    assert audit["head"] == next_year["saved_head_revision_id"]
