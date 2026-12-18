"""Calendar-year rollover is not the prohibited cross-season Edition."""

import json

import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from tests.api.test_gen2_native_qmain_composition import play_rounds
from tests.api.test_gen2_native_qmain_cross_week import (
    CROSS_ADOPTION,
    CrossWeekCompositionCase,
)
from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native_qmain import (
    complete_match_hashes,
    players_in,
    published_professionals,
    same_sporting_state,
)


class W52CalendarYearCase(CrossWeekCompositionCase):
    def category(self):
        doc = super().category()
        payload = doc["entities"][0]["payload"]
        payload["announcement_week"]["week"] = 50
        payload["qualification_week"]["week"] = 51
        payload["week"]["week"] = 52
        return doc


def _identity(week):
    position = RunWeekPosition.model_validate_json(json.dumps(week))
    return position.season_index, position.week, position.calendar_position.calendar_year, position.calendar_position.year_week


@pytest.mark.smoke
def test_same_season_w51_q_into_w52_main_across_calendar_year_then_official_s2_w1(tmp_path):
    case = W52CalendarYearCase(
        "synthetic-allowed-calendar-year-boundary", main=4, qualification=4, qualifier_spots=1,
        main_seed_count=1, offset=2, population=16,
    )
    career = case.create(tmp_path)
    event = case.edition_id
    year = case.scenario.year
    with career.serve() as tour:
        review = _advance_to(tour, 0, 49)
        entries = published_professionals(review)[:case.entrants]
        assert len(entries) == case.entrants == 7
        tour.step("create-edition", "approve-calendar-year-straddling-edition", data={
            "schema_version": CROSS_ADOPTION, "edition_id": event, "player_ids": entries,
        })
        tour.save()
        _advance_to(tour, 0, 51)
        qmatches, qfield = play_rounds(tour, event, (2, 1), first_slot=1, phase="late-q")
        q_saved = tour.save()
        assert _identity(q_saved["state"]["week"]) == (0, 51, year, 52)
        assert not q_saved["next_slot"] and not _points(q_saved)

    with career.serve() as tour:
        same_sporting_state(tour.view(), q_saved)
        main_week = _advance_to(tour, 0, 52)
        assert _identity(main_week["state"]["week"]) == (0, 52, year + 1, 1)
        assert not _points(main_week)
        tour.review("season-transition", "cannot-close-outstanding-main", expected=409)
        mainmatches, mainfield = play_rounds(tour, event, (2, 1), first_slot=1, phase="late-main")
        complete = tour.save()
        matches = {r["match_id"]: r for r in complete["edition_evidence"][event]["matches"]}
        assert set(matches) == {*qmatches, *mainmatches} and len(matches) == 6
        assert {_identity(matches[m]["week"]) for m in qmatches} == {(0, 51, year, 52)}
        assert {_identity(matches[m]["week"]) for m in mainmatches} == {(0, 52, year + 1, 1)}
        winner = matches[qmatches[-1]]["winner_player_id"]
        assert winner in qfield and mainfield == set(entries) - (qfield - {winner})
        assert players_in(matches.values()) == set(entries)
        tour.step("confirm-result", "confirm-terminal-main-in-the-same-season", edition_id=event)
        tour.save()
        published = _advance_to(tour, 1, 1)
        assert published["saved_completed_seasons"] == [0]
        award_rows = _points(published)
        assert set(award_rows) == {(p, event) for p in entries}
        assert award_rows[(winner, event)]["qualification_points"] == 7
        assert {(r["first_publication_week"]["season_index"], r["first_publication_week"]["week"])
                for r in award_rows.values()} == {(1, 1)}
        assert _identity(published["state"]["week"]) == (1, 1, year + 1, 2)

    with career.serve() as tour:
        same_sporting_state(tour.view(), published)
    audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"] and audit["steps"] == 58
    assert len(complete_match_hashes(career, audit["head"], (*qmatches, *mainmatches))) == 6
