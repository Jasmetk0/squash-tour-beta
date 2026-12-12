"""Cross the first live publication without relaxing historical validation."""

from types import SimpleNamespace

import pytest

from beta_engine.application.fax_opening_history import (
    CALENDAR, ELEVEN_NOTICE, EIGHT_MAIN, HISTORY, OPENING_MAIN,
    archived_main_binding, reviewed_plan,
)
from beta_engine.application.fax_opening_main_review import (
    _verified_main_submissions,
    exact_entry_publication,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import ranking_week
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming, resolve_entry_timing
from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain, OpeningMainTiming
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement

pytestmark = pytest.mark.pr_critical
CLOCK = RunCalendar.fax_default()


def at(ordinal):
    return entry_position(CLOCK, ordinal)


def timing():
    return OpeningMainTiming(announcement=at(-2), main_open=at(-1), draw=at(5))


def test_week_one_publication_does_not_invent_week_zero():
    source = timing()
    dates = source.resolve(at(6))
    assert dates["main_close"] == dates["ranking_publication_week"] == at(0)
    assert dates["default_ranking_completed_week"] == at(-1)
    assert dates["qualification_open"] == dates["qualification_close"] == at(1)
    old = PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(-2), main_open=at(-1), draw=at(5),
    )
    with pytest.raises(ValueError, match="prestart publication"):
        resolve_entry_timing(old, at(6))
    assert reviewed_plan(dict(EIGHT_MAIN)) == EIGHT_MAIN
    with pytest.raises(ValueError, match="Unreviewed"):
        reviewed_plan(dict(ELEVEN_NOTICE, archived_main=[]))


def test_only_notice_for_third_edition_before_w1():
    source = OpeningMainTiming(announcement=at(-1), main_open=at(0), draw=at(6))
    dates = source.resolve(at(7))
    assert dates["default_ranking_completed_week"] == at(0)
    assert dates["ranking_publication_week"] == at(1)
    assert dates["qualification_close"] == at(2)


@pytest.mark.parametrize("changes", [
    {"announcement": at(-1)}, {"announcement": at(-3), "main_open": at(-2)},
    {"draw": at(1)}, {"draw": at(6)},
    {"draw": entry_position(RunCalendar.fax_default(start_year=2001), 5)},
])
def test_invalid_boundaries(changes):
    with pytest.raises(ValueError):
        timing().model_copy(update=changes).resolve(at(6))


def test_archived_notice_does_not_project_a_live_ranking():
    t = timing()
    notice = PublicAnnouncement(
        schema_version=ANNOUNCEMENT, run_id="r", branch_id="b", record_id="n",
        event_id="e", edition_version="1" * 64, effective=at(-2),
        provenance="test", source_fingerprint="2" * 64,
        timing_fingerprint=canonical_hash(t.model_dump(mode="json")),
    )
    source = AnnouncedOpeningMain(timing=t, announcement=notice)
    args = dict(run_id="r", branch_id="b", event_id="e", version="1" * 64, play=at(6))
    assert source.verify(**args) == source
    assert source.public_at(at(-3), play=at(6)) is None
    assert source.public_at(at(-2), play=at(6))["window"] == "not_open"
    assert source.public_at(at(-1), play=at(6)) == {
        "event_id": "e", "window": "main", "ranking": None
    }
    with pytest.raises(ValueError, match="historical dates"):
        source.public_at(at(0), play=at(6))
    for changes in ({"branch_id": "c"}, {"event_id": "other"}, {"version": "2" * 64}):
        with pytest.raises(ValueError, match="Opening notice"):
            source.verify(**{**args, **changes})


def snapshot(ordinal):
    return SimpleNamespace(
        week=ranking_week(at(ordinal)), run_id="r", branch_id="b",
        run_calendar=CLOCK.to_metadata(),
    )


@pytest.mark.parametrize("case", ["missing", "ambiguous", "foreign", "calendar", "future", "historical"])
def test_only_exact_owned_publication_including_after_w2(case):
    one, two = snapshot(0), snapshot(1)
    tour = SimpleNamespace(week=at(1), rankings=(one, two), run_id="r", branch_id="b")
    assert exact_entry_publication(tour, at(0)) is one
    position = at(0)
    if case == "missing":
        tour.rankings = (two,)
    elif case == "ambiguous":
        tour.rankings = (one, one, two)
    elif case == "foreign":
        one.branch_id = "other"
    elif case == "calendar":
        one.run_calendar = RunCalendar.fax_default(start_year=2001).to_metadata()
    elif case == "future":
        tour.week = at(0)
        position = at(1)
    else:
        position = at(-1)
    with pytest.raises(ValueError):
        exact_entry_publication(tour, position)


def test_imported_history_cannot_bypass_the_approved_opening_and_policy():
    packages = SimpleNamespace(package_versions=[
        SimpleNamespace(package_id=HISTORY, provenance={"following": ELEVEN_NOTICE})
    ])
    event = SimpleNamespace(source_package_id=CALENDAR, source_entity_id=OPENING_MAIN[0])
    life = SimpleNamespace(policy=SimpleNamespace(policy_id="other", requires_turn_pro=True))
    with pytest.raises(ValueError, match="reviewed FAX lifecycle"):
        archived_main_binding(packages, event, at(6), life)
    life.policy.policy_id = "fax-opening-native.v1"
    with pytest.raises(ValueError, match="approved FAX Calendar"):
        archived_main_binding(packages, event, at(6), life)


@pytest.mark.parametrize("changed", [{"event_id": OPENING_MAIN[1]}, {"player_id": "foreign"},
                                     {"nr_tie_break_token": "changed"}])
def test_same_application_id_does_not_authorize_another_submission(changed):
    row = SimpleNamespace(application_id="a", player_id="p", event_id=OPENING_MAIN[0],
                          nr_tie_break_token="original", entry_window="main")
    batch = SimpleNamespace(submissions=(row,))
    slot = SimpleNamespace(to_validated_entry_slot=lambda: SimpleNamespace(
        to_submission_batch=lambda: batch
    ))
    assert _verified_main_submissions(slot, [row]) == [row]
    with pytest.raises(ValueError, match="original simultaneous"):
        _verified_main_submissions(slot, [SimpleNamespace(**{**vars(row), **changed})])
