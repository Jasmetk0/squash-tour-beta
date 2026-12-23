"""The v2 Entry result: the same decisions, without repeating closed Edition lists."""

import random

import pytest
from pydantic import ValidationError

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPreference, FrozenEntryPortfolio, FrozenEntryPortfolioV2, OccupiedPriorities,
    _FreePriorities, _merged, close_entry_lists, entry_list_fingerprint, read_entry_portfolio_result, resolve_entry_portfolio,
)

pytestmark = pytest.mark.pr_critical
V2 = "entry_portfolio_result.v2"
PLAYERS = tuple(f"p{i}" for i in range(6))


def _frozen(week, slot, openings, applications, history=None):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    values = dict(
        run_id="run", branch_id="branch", week=RunWeekPosition(calendar=clock, season_index=0, week=week), slot=slot,
        eligible=tuple(sorted((p, row.edition_id) for p in PLAYERS for row in openings)),
        openings=openings, applications=applications,
    )
    if history is None:
        return FrozenEntryPortfolio(**values)
    return FrozenEntryPortfolioV2(**values, occupied_priorities=history[0], closed=history[1])


def _career(seed, weeks=24):
    """Overlapping Editions with withdrawals, re-entry, locks and frozen fields, in both formats."""
    rng = random.Random(seed)
    # edition -> (first Entry week, Main close, Final Commitment, Draw week)
    editions = {}
    for index in range(16):
        start = rng.randint(1, weeks - 6)
        main = start + rng.randint(0, 2)
        final = main + rng.randint(1, 2)
        editions[f"e{index:02d}"] = (start, main, final, final + 1)
    full, live, occupied = (), (), ()
    lists, steps = {}, []
    for week in range(1, weeks + 1):
        for slot in (1, 2):
            openings = tuple(
                EntryOpening(edition_id=e, window="main" if week <= main else "qualification",
                             source_fingerprint="0" * 64, final_commitment=(week, slot) == (final, 2),
                             field_frozen=e == "e03" and week > main)
                for e, (start, main, final, _) in sorted(editions.items()) if start <= week <= final)
            if not openings:
                continue
            preferences = tuple(
                EntryPreference(player_id=p, edition_id=row.edition_id, interested=rng.random() < 0.6,
                                score=rng.choice((0.1, 0.5, 0.5, 0.9)), evidence="1" * 64)
                for p in PLAYERS for row in openings)
            drawn = {e for e, (*_, draw) in editions.items() if draw < week}
            before = live
            live, occupied, closed = close_entry_lists(live, occupied, drawn)
            for row in closed:
                lists[row.edition_id] = tuple(a for a in before if a.edition_id == row.edition_id)
                assert (row.applications, row.fingerprint) == (
                    len(lists[row.edition_id]), entry_list_fingerprint(lists[row.edition_id]))
            if slot == 2 and rng.random() < 0.5 and (options := [a for a in live if a.status == "provisional"]):
                key = rng.choice(options).key
                full, live = (tuple(a.model_copy(update={"locked_through": (week, 2)}) if a.key == key else a
                                    for a in rows) for rows in (full, live))
            old = resolve_entry_portfolio(_frozen(week, slot, openings, full), preferences)
            new = resolve_entry_portfolio(_frozen(week, slot, openings, live, (occupied, closed)), preferences)
            steps.append((week, slot, drawn, old, new))
            full, live, occupied = old.applications, new.applications, new.occupied_priorities
    return steps, lists


@pytest.mark.parametrize("seed", range(20))
def test_v2_keeps_every_live_application_and_its_number_exactly(seed):
    steps, lists = _career(seed)
    assert lists
    for _, _, drawn, old, new in steps:
        assert new.applications == tuple(a for a in old.applications if a.edition_id not in drawn)
        assert (new.changed, new.attention, new.preferences_fingerprint) == (
            old.changed, old.attention, old.preferences_fingerprint)
    # Closed lists plus the live list are the complete v1 history.
    _, _, _, old, new = steps[-1]
    rebuilt = sorted((*new.applications, *(a for rows in lists.values() for a in rows)), key=lambda a: a.key)
    assert tuple(rebuilt) == old.applications


def test_dropping_the_occupied_numbers_would_change_only_the_technical_label():
    """Documents why v2 carries the numbers, and what a priority number does not decide."""
    openings = (EntryOpening(edition_id="b", window="main", source_fingerprint="0" * 64),
                EntryOpening(edition_id="c", window="main", source_fingerprint="0" * 64))
    preferences = tuple(EntryPreference(player_id=p, edition_id=e, interested=True, score=s, evidence="1" * 64)
                        for p in PLAYERS for e, s in (("b", 0.2), ("c", 0.8)))
    occupied = tuple(OccupiedPriorities(player_id=p, ranges=((1, 3),)) for p in PLAYERS)
    carried = resolve_entry_portfolio(_frozen(5, 1, openings, (), (occupied, ())), preferences)
    dropped = resolve_entry_portfolio(_frozen(5, 1, openings, (), ((), ())), preferences)
    assert {a.edition_id: a.priority for a in carried.applications} == {"c": 4, "b": 5}
    assert {a.edition_id: a.priority for a in dropped.applications} == {"c": 1, "b": 2}
    without = [a.model_dump(exclude={"priority"}) for a in carried.applications]
    assert without == [a.model_dump(exclude={"priority"}) for a in dropped.applications]


def test_range_arithmetic_equals_the_listed_numbers():
    rng = random.Random(7)
    for _ in range(300):
        numbers = {rng.randint(1, 60) for _ in range(rng.randint(0, 45))}
        taken = {rng.randint(1, 60) for _ in range(rng.randint(0, 10))}
        single = [(number, number) for number in numbers]
        rng.shuffle(single)
        cut = rng.randint(0, len(single))
        ranges = _merged([*_merged(single[:cut]), *single[cut:]])
        if ranges:
            OccupiedPriorities(player_id="p", ranges=ranges)
        assert {n for first, last in ranges for n in range(first, last + 1)} == numbers
        free = _FreePriorities(taken, ranges)
        assert [free.next() for _ in range(30)] == [n for n in range(1, 200) if n not in numbers | taken][:30]


def test_a_huge_occupied_range_is_never_listed():
    """Listing these numbers would need about 10^12 steps, so finishing at all is the proof."""
    top = 10**12
    occupied = tuple(OccupiedPriorities(player_id=p, ranges=((1, top), (top + 2, 2 * top))) for p in PLAYERS)
    openings = tuple(EntryOpening(edition_id=e, window="main", source_fingerprint="0" * 64) for e in "bc")
    preferences = tuple(EntryPreference(player_id=p, edition_id=e, interested=True, score=s, evidence="1" * 64)
                        for p in PLAYERS for e, s in (("b", 0.2), ("c", 0.8)))
    result = resolve_entry_portfolio(_frozen(5, 1, openings, (), (occupied, ())), preferences)
    assert {a.edition_id: a.priority for a in result.applications} == {"c": top + 1, "b": 2 * top + 1}
    _, merged, _ = close_entry_lists(result.applications, occupied, {"b", "c"})
    assert {row.ranges for row in merged} == {((1, 2 * top + 1),)}


def test_closed_evidence_is_strict_and_formats_never_mix():
    steps, _ = _career(3)
    old, new = steps[-1][3], steps[-1][4]
    assert read_entry_portfolio_result(dumped_bytes(old), None) == old
    assert read_entry_portfolio_result(dumped_bytes(new), V2) == new
    with pytest.raises(ValidationError):
        read_entry_portfolio_result(dumped_bytes(new), None)
    with pytest.raises(ValidationError):
        read_entry_portfolio_result(dumped_bytes(old), V2)
    for ranges in ((), ((0, 1),), ((3, 2),), ((1, 2), (3, 4)), ((5, 6), (1, 2))):
        with pytest.raises(ValidationError):
            OccupiedPriorities(player_id="p", ranges=ranges)
    closing = next(new for *_, new in steps if new.closed)
    opening = (EntryOpening(edition_id=closing.closed[0].edition_id, window="main", source_fingerprint="0" * 64),)
    with pytest.raises(ValidationError, match="cannot open again"):
        _frozen(5, 1, opening, (), ((), closing.closed))
