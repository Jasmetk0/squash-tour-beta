from itertools import permutations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryObligation,
    EntryOpening,
    EntryPreference,
    EntryTravelCheck,
    FrozenEntryPortfolio,
    PortfolioApplication,
    resolve_entry_portfolio,
)

HASH = "f" * 64
CLOCK = RunCalendar(start_year=2030, weeks_per_year=52, season_start_year_week=1, season_count=2)


def frozen(ordinal=1, *, openings=None, applications=(), obligations=(), travel=()):
    if openings is None:
        openings = tuple(EntryOpening(edition_id=e, window="main", source_fingerprint=HASH) for e in ("a", "b"))
    return FrozenEntryPortfolio(
        run_id="run", branch_id="branch", week=RunWeekPosition(calendar=CLOCK, season_index=0, week=4),
        slot=ordinal, openings=openings, eligible=tuple(("p", row.edition_id) for row in openings),
        applications=applications, obligations=obligations, travel=travel,
    )


def preference(edition, score, *, interested=True):
    return EntryPreference(player_id="p", edition_id=edition, interested=interested, score=score, evidence=HASH)


def test_portfolio_resolves_simultaneously_regardless_of_computation_order():
    snapshot = frozen()
    choices = (preference("a", 0.1), preference("b", 0.8))
    result = resolve_entry_portfolio(snapshot, choices)
    assert [app.priority for app in result.applications] == [2, 1]
    for order in permutations(choices):
        assert resolve_entry_portfolio(snapshot, order) == result
    assert snapshot.applications == ()
    with pytest.raises(ValueError, match="exactly cover"):
        resolve_entry_portfolio(snapshot, choices[:1])
    with pytest.raises(ValueError, match="exactly cover"):
        resolve_entry_portfolio(snapshot, (*choices, choices[0]))
    later = resolve_entry_portfolio(frozen(2, applications=result.applications),
                                   [preference("a", 0.9), preference("b", 0.3, interested=False)])
    assert [row.status for row in later.applications] == ["provisional", "withdrawn"]
    assert later.applications[0].application_id == result.applications[0].application_id
    q_windows = tuple(row.model_copy(update={"window": "qualification"}) for row in snapshot.openings)
    returns = resolve_entry_portfolio(frozen(3, openings=q_windows, applications=later.applications), choices)
    assert returns.applications[0].origin == "main"
    assert returns.applications[1].origin == "qualification"
    assert returns.applications[1].application_id != result.applications[1].application_id


def test_incumbent_lock_preserves_rank_and_eligibility_but_allows_real_confirmation():
    a = PortfolioApplication(edition_id="a", player_id="p", origin="main", application_id="protected",
                             priority=1, origin_position=(2, 1), locked_through=(4, 1))
    openings = (EntryOpening(edition_id="a", window="qualification", source_fingerprint=HASH,
                             field_frozen=True, final_commitment=True),
                EntryOpening(edition_id="b", window="main", source_fingerprint=HASH))
    result = resolve_entry_portfolio(frozen(2, openings=openings, applications=(a,)),
                                    [preference("a", 0.1, interested=False), preference("b", 0.9)])
    assert [(row.priority, row.status) for row in result.applications] == [(1, "confirmed"), (2, "provisional")]
    assert result.applications[0].application_id == "protected"


def test_same_week_is_not_a_conflict_but_exact_match_or_unresolved_travel_is():
    a = EntryObligation(edition_id="a", player_id="p", field="main", match_positions=((8, 1),))
    b = EntryObligation(edition_id="b", player_id="p", field="main", match_positions=((8, 2),))
    choices = (preference("a", 0.1), preference("b", 0.8))
    assert not resolve_entry_portfolio(frozen(obligations=(a, b)), choices).attention
    overlap = b.model_copy(update={"match_positions": ((8, 1),)})
    signal, = resolve_entry_portfolio(frozen(obligations=(a, overlap)), choices).attention
    assert (signal.reason, signal.timing) == ("match_collision", "main_close")
    travel = EntryTravelCheck(player_id="p", editions=("a", "b"), feasibility="unknown", source_fingerprint=HASH)
    signal, = resolve_entry_portfolio(frozen(obligations=(a, b), travel=(travel,)), choices).attention
    assert signal.reason == "travel_unresolved"
    conditional = b.model_copy(update={"still_competing_from": "a"})
    signal, = resolve_entry_portfolio(frozen(obligations=(a, conditional)), choices).attention
    assert signal.reason == "still_competing"
    assert signal.editions == ("a", "b")  # no preferential cancellation or sanction
