"""Two W52 seasons played through native edition templates and official points."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_gen2_ordinary_template_best_n import (
    PLAY_WEEKS, _assert_best_fifteen, _entry_for_week, _play_segment, _replay_from_root,
)
from tests.api.test_gen2_ordinary_template_package import _create, _request

pytestmark = pytest.mark.smoke
HORIZON = RunCalendar.earth_default(start_year=2030, season_count=3)


def _selection():
    first = tuple(_entry_for_week(HORIZON, i, 0, week) for i, week in enumerate(PLAY_WEEKS, 1))
    original = first[0].components.award_template
    champion, *rest = original.main_awards
    revised = original.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    second = tuple(_entry_for_week(HORIZON, i, 1, week, award_template=revised)
                   for i, week in enumerate((3, 12, 51), len(first) + 1))
    return _request(*first, *second, clock=HORIZON)


def _check_saved(career, evidence, schedule, matches, target):
    with career.serve() as tour:
        view = tour.full_view()
        assert view["saved_head_revision_id"] == evidence["saved_head_revision_id"]
        assert view["tour_fingerprint"] == evidence["tour_fingerprint"]
        return _assert_best_fifteen(view, schedule, matches, clock=HORIZON, target=target)


def test_native_w52_two_seasons_preserve_results_and_expire_only_ranked_points(tmp_path):
    request = _selection()
    schedule = dict(zip((*PLAY_WEEKS, 55, 64, 103), request.editions, strict=True))
    career = _create(tmp_path, request)
    matches = set()
    head = career.root

    def segment(start, end):
        nonlocal head
        result = _play_segment(career, request, start, end, head)
        assert not matches.intersection(result["matches"])
        matches.update(result["matches"])
        head = result["saved_head_revision_id"]
        return result

    segment(1, 25)
    first = segment(25, 42)
    assert len(matches) == 187
    cut, _ = _check_saved(career, first, schedule, matches, target=41)
    assert cut > 0, "The first season must actually cross the Best 15 limit"
    early = segment(42, 55)
    early_id = schedule[55].source.edition_id
    refs = early["prior_season_refs"][early_id]
    assert set(refs) == {"51", "52"} and len(set(refs.values())) == 1
    assert len(matches) == 187
    expired = segment(55, 94)
    assert len(matches) == 209
    cut_after_expiry, retained = _check_saved(career, expired, schedule, matches, target=93)
    assert cut_after_expiry == 0
    assert retained == {schedule[w].source.edition_id for w in (55, 64)}
    final = segment(94, 105)
    assert len(matches) == 220
    cut_after_rollover, retained = _check_saved(career, final, schedule, matches, target=104)
    assert cut_after_rollover == 0
    assert retained == {schedule[w].source.edition_id for w in (55, 64, 103)}
    _replay_from_root(career, final)
    print(f"W52 two native seasons opened=S3W1 editions={len(schedule)} matches={len(matches)} "
          f"best15_cut_players={cut} old_awards_expired=1 prior_season_Entry=1 revised_champion=111 replay=1")
