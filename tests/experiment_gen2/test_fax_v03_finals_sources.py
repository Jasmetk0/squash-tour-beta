"""Fail closed at the diagnostic FAX v0.3 Finals bridge boundary."""
from types import SimpleNamespace as NS

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt, CalendarTourTransition, canonical_award_result,
)
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.experiment_gen2 import native_fax_v03_season as bridge

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def cutoff():
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    week = RunWeekPosition(calendar=clock, season_index=1, week=55)
    ranking_week = RankingWeek(season_index=1, week=55)
    owner = dict(run_id="r", branch_id="b")
    life = NS(**owner, week=week, policy=NS(requires_turn_pro=True))
    official = NS(**owner, week=ranking_week, fingerprint="a" * 64)
    transition = CalendarTourTransition(
        command_id="advance", completed_week=RunWeekPosition(calendar=clock, season_index=1, week=54), target_week=week,
        sporting_advance_fingerprint="b" * 64, ranking_fingerprint=official.fingerprint,
        health_fingerprint="c" * 64, ages=(), retired_player_ids=(), public_event={},
    )
    signed = NS(week=week, transitions=(transition,), receipts=())
    seq = NS(element_digests=lambda _: ())
    rt = NS(**owner, signed=signed, state=signed, pending={}, _check_head=lambda: None,
            history_at=lambda _: (life, None), ranking_at=lambda _: official,
            sink=None, closed={"tour.transitions": seq, "tour.receipts": seq})
    return rt, life, official, transition


def test_cutoff_accepts_only_saved_matching_transition(cutoff):
    rt, life, official, transition = cutoff
    assert bridge._cutoff_inputs(rt, official.week, 115) == (life, official, transition)


def test_cutoff_recovers_real_closed_transition(cutoff, monkeypatch):
    rt, life, official, transition = cutoff
    rt.signed.transitions = ()
    rt.closed["tour.transitions"] = NS(element_digests=lambda _: ("digest",))
    monkeypatch.setattr(bridge, "read_history", lambda sink, digest: transition.model_dump_json())
    assert bridge._cutoff_inputs(rt, official.week, 115) == (life, official, transition)


@pytest.mark.parametrize("damage", ["missing", "duplicate", "ranking", "owner", "dirty", "other-week"])
def test_cutoff_rejects_missing_or_detached_evidence(cutoff, damage):
    rt, life, official, transition = cutoff
    if damage == "missing":
        rt.signed.transitions = ()
    elif damage == "duplicate":
        rt.signed.transitions *= 2
    elif damage == "ranking":
        official.fingerprint = "d" * 64
    elif damage == "owner":
        life.branch_id = "foreign"
    elif damage == "dirty":
        rt.pending["unsaved"] = True
    else:
        rt.signed.week = transition.completed_week
    with pytest.raises(ValueError):
        bridge._cutoff_inputs(rt, official.week, 115)


def test_only_unique_terminal_receipts_count(cutoff):
    rt, *_ = cutoff
    terminal = {"fingerprint": "actual", "prepared_awards": []}
    receipt = CalendarTourReceipt(
        command_id="slot", request={}, result={"completed_editions": {"event": terminal}},
    )
    # A confirmation receipt alone is not the independent terminal award evidence.
    confirm = CalendarTourReceipt(
        command_id="confirm", request={}, result={"action": "confirm-result", "edition_id": "event"},
    )
    rt.signed.receipts = (confirm,)
    with pytest.raises(ValueError, match="Missing terminal"):
        bridge._collect_confirmed_ordinary_editions(rt, {"event"})
    rt.signed.receipts = (confirm, receipt)
    assert bridge._collect_confirmed_ordinary_editions(rt, {"event"}) == {"event": terminal}
    rt.signed.receipts += (receipt,)
    with pytest.raises(ValueError, match="Duplicate terminal"):
        bridge._collect_confirmed_ordinary_editions(rt, {"event"})


@pytest.fixture
def terminal_source(cutoff):
    rt, *_ = cutoff
    points = {"champion": 18}
    authority = NS(
        edition=NS(edition_id="event", fingerprint="e" * 64, validity_weeks=61,
                   week=NS(season_index=1, week=3), point_table=points, ranked=True),
        tournament_fingerprint="d" * 64, draw=NS(run_id=rt.run_id, branch_id=rt.branch_id),
        result_confirmed=True, canonical_binding=NS(
            source_event=NS(event_id="event", category="GOLD", end_season_week=3, tour_level="WORLD_TOUR"),
            draw_input=NS(direct_main_player_ids=("p",), wild_card_player_ids=(), qualification_player_ids=()),
        ),
    )
    award = TournamentPlayerPointAwardAuthority(
        player_id="p", reached_stage="champion", ranking_points_awarded=18,
        race_points_awarded=12, qualifier=False, award_fingerprint="a" * 64,
        source_player_result_fingerprint="c" * 64,
    )
    row = canonical_award_result(
        authority, award, edition_id="event", completed=CalendarRankingWeek(season_index=1, week=3),
        published=CalendarRankingWeek(season_index=1, week=4),
    )
    rt.history_edition = lambda _: authority
    terminal = {"fingerprint": authority.tournament_fingerprint, "prepared_awards": [award.model_dump(mode="json")]}
    return rt, authority, award, terminal, {("event", "p"): row}, points


def checked(source):
    rt, _, _, terminal, contributions, points = source
    return bridge._checked_race_awards(rt, "event", terminal, contributions, 3, 1, "GOLD", points)


def test_race_points_do_not_default_to_ranking_points(terminal_source):
    rt, authority, award, terminal, contributions, points = terminal_source
    assert checked(terminal_source) == (authority, (award,))
    assert award.race_points_awarded == 12 and not contributions


@pytest.mark.parametrize("damage", ["receipt", "missing-awards", "duplicate-awards", "missing-row",
                                     "row-fingerprint", "row-points", "unconfirmed", "foreign", "category"])
def test_reject_incomplete_or_detached_awards(terminal_source, damage):
    _, authority, award, terminal, contributions, _ = terminal_source
    if damage == "receipt":
        terminal["fingerprint"] = "foreign"
    elif damage == "missing-awards":
        del terminal["prepared_awards"]
    elif damage == "duplicate-awards":
        terminal["prepared_awards"] *= 2
    elif damage == "missing-row":
        contributions.clear()
    elif damage == "row-fingerprint":
        contributions[("event", "p")] = contributions[("event", "p")].model_copy(update={"source_fingerprint": "bad"})
    elif damage == "row-points":
        contributions[("event", "p")] = contributions[("event", "p")].model_copy(update={"main_points": 19})
    elif damage == "unconfirmed":
        authority.result_confirmed = False
    elif damage == "foreign":
        authority.draw.branch_id = "foreign"
    else:
        authority.canonical_binding.source_event.category = "SILVER"
    with pytest.raises(ValueError):
        checked(terminal_source)
