"""Light checks on the independent rollover probe. Full play is an explicit CLI operation."""
from collections import defaultdict
from itertools import permutations

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_rolling_w52_publications import BRIDGE, FIRST
from tests.support.dense_w52 import campaign
from tests.support.dense_w52_play import _check_prior_entry, _record_results
from tests.support.dense_w52_rollover import (
    BOUNDS, EXPECTED, _check_final_week_ids, _check_history, _check_phases, _verify_boundary, selection,
)

pytestmark = pytest.mark.smoke


def test_rollover_preserves_every_late_component_and_starts_a_different_selection():
    _, original, players = campaign()
    _, short, population, cross = selection()
    assert original.calendar == short.calendar and players == population
    assert original.entry_ranking == short.entry_ranking
    assert original != short
    expected = [item for item in original.editions
                if item.source.schedule.main[-1].week.ordinal + 1 in (2, 7, 48, 50, 52, 57)]
    assert list(short.editions) == expected
    assert cross == "synthetic-wave-2-04-gold"
    assert [sum(n for week, n in EXPECTED.items() if week < end) for end in BOUNDS] == [
        98, 157, 157, 157, 472, 540, 625, 625, 625, 684,
    ]


def test_expiry_removes_only_the_opening_points_and_retains_history():
    proof = {eid: "saved-" + eid for eid in (*FIRST, BRIDGE)}
    history = {}
    for week in (53, 54, 55, 58):
        awards = defaultdict(list)
        entrants = set()
        for eid in proof:
            rows = [dict(player_id=eid, main_points=10, qualification_points=4)]
            _record_results(rows, entrants, awards, eid, 7 if eid == BRIDGE else 2, week)
        counted = set(awards)
        _check_history(week, history, proof, counted)
        assert counted == (set(proof) if week <= 54 else {BRIDGE})
        assert history == proof
        with pytest.raises(AssertionError, match="expiry"):
            _check_history(week, history, proof, counted ^ FIRST.keys())
    with pytest.raises(AssertionError, match="history changed"):
        _check_history(58, history, {**proof, next(iter(FIRST)): "other"}, {BRIDGE})
    with pytest.raises(AssertionError, match="history changed"):
        _check_history(58, history, {BRIDGE: proof[BRIDGE]}, {BRIDGE})


def test_reopened_s2_w1_checks_the_previous_publication():
    ranking = dict(previous_fingerprint="s1-last")
    _check_prior_entry(ranking, "s1-last")
    for value in (None, "", "s1-early", "s2-first"):
        with pytest.raises(AssertionError, match="frozen"):
            _check_prior_entry(ranking, value)


def test_rollover_rejects_all_swaps_and_missing_application_evidence():
    weeks = (52, 53, 54, 55)
    tables = dict(zip(weeks, ("m", "q", "ms", "qs"), strict=True))
    entry = canonical_hash(dict(main="m", qualification="q"))
    raw = dict(ranking_snapshot_fingerprint=canonical_hash(dict(entry=entry, main_seed="ms", qualification_seed="qs")))
    for order in permutations(tables.values()):
        if order != tuple(tables.values()):
            with pytest.raises(AssertionError):
                _check_phases(dict(zip(weeks, order, strict=True)), "m", "m", raw)
    for close, draw in (("bad", "m"), ("m", "bad"), ("bad", "bad")):
        with pytest.raises(AssertionError):
            _check_phases(tables, close, draw, raw)

    records = {
        51: dict(prior_season_main_applications={"event": {"51": 7}}, draw_receipts={}),
        52: dict(prior_season_refs={"event": {"52": "m"}}, draw_receipts={}),
        55: dict(draw_rankings={"event": "m"}, draw_receipts={"event": {"binding": {"draw_input": raw}}}),
    }
    _verify_boundary("event", records, tables)
    records[51]["prior_season_main_applications"]["event"]["51"] = 0
    with pytest.raises(AssertionError):
        _verify_boundary("event", records, tables)


def test_split_week_check_rejects_moved_ids_even_if_all_counts_still_match():
    played = {w: {"matches": [f"{w}-{i}" for i in range(EXPECTED[w])]} for w in (51, 52)}
    weeks = {w: set(row["matches"]) for w, row in played.items()}
    _check_final_week_ids(played, weeks)
    for w in (51, 52):
        weeks[w].remove(f"{w}-0")
        weeks[w].add(f"{103-w}-0")
    assert len(weeks[51]) == 68 and len(weeks[52]) == 85 and len(weeks[51] | weeks[52]) == 153
    with pytest.raises(AssertionError, match="histories differ"):
        _check_final_week_ids(played, weeks)
