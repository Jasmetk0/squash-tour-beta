"""Small independent structural and failure tests for Z2. No production writes."""

from dataclasses import replace
from unittest.mock import patch

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    calculate_calendar_official_ranking as stock,
)

from . import batch, ledger
from .reference import compare


def week(t):
    return batch.Week(season_index=t // 52, week=t % 52 + 1)


def award(name, points, *, completed=49, valid=None):
    return batch.Result(
        player_id="a", edition_id=name, main_points=points, completed_week=week(completed),
        first_publication_week=week(completed + 1), source_fingerprint=name,
        validity_weeks=valid,
    )


def pair():
    a = batch.Player(player_id="a", tie_break_token="aa", tour_entry_week=week(0))
    b = batch.Player(player_id="b", tie_break_token="bb", tour_entry_week=week(0))
    c = batch.Player(player_id="c", tie_break_token="cc", tour_entry_week=week(51))
    first = dict(
        run_id="run", branch_id="branch", run_calendar=RunCalendar.earth_default(),
        policy=batch.OfficialRankingPolicy(policy_id="p", best_n=2), week=week(51),
        players=(a, b, c), results=(
            award("gone", 23, completed=1, valid=1), award("due", 21, completed=50, valid=1),
            award("b", 13), award("a", 13), award("e", 0), award("🜂", 13),
        ),
    )
    zero = batch.Zero(
        zero_id="z", run_id="run", branch_id="branch", player_id="a",
        effective_week=week(52), duration_weeks=1, source_fingerprint="z",
    )
    second = dict(
        first, week=week(52), previous=stock(**first), disciplinary_zeros=(zero,),
        players=(c, b.model_copy(update={"retired": True}), a),
        results=first["results"] + (award("new", 13, completed=51),),
    )
    return first, second


@pytest.mark.parametrize("strategy", ["sort", "heap", "auto"])
@pytest.mark.parametrize("k", [1, 2, 15, 250])
def test_segmented_partial_selection_and_complete_proof(strategy, k):
    first, _ = pair()
    results = first["results"] + tuple(award(f"e{j}", j % 3) for j in range(120))
    first.update(results=results, policy=batch.OfficialRankingPolicy(policy_id="p", best_n=k))
    p = batch.prepare(**first)
    assert p.groups == [list(range(1, len(results))), [], []]
    assert p.eligible == [0, 1]
    assert list(p.editions) == sorted(r.edition_id for r in results[1:])
    expected = stock(**first)
    compare(expected, batch.materialize(p, batch.select(p, strategy)))
    compare(expected, batch.calculate(**first, strategy=strategy))


def test_advance_expire_append_zero_retire_and_enter():
    first, second = pair()
    calc = ledger.Ledger()
    with patch.object(ledger, "stock", wraps=stock) as oracle:
        compare(stock(**first), calc(**first))
        assert calc.reason == "cold"
        assert len(calc._window.expiry) == 5
        after = calc(**second)
        compare(stock(**second), after)
        assert calc.reason == "advance"
        assert calc.delta == dict(
            appended=1, expired=1, active=5, retired=1, newly_retired=1, zeros_appended=1,
        )
        assert [row.player_id for row in after.rows] == ["a", "c"]
        assert [r.edition_id for r in after.rows[0].counted_results] == ["new"]
        third = dict(second, previous=after, week=week(53))
        later = calc(**third)
        compare(stock(**third), later)
        assert [r.edition_id for r in later.rows[0].counted_results] == ["new", "a"]
        assert oracle.call_count == 1


@pytest.mark.parametrize("change", ["expired", "active", "removed", "reordered", "source",
                                     "policy", "extension", "previous", "branch", "invalidated"])
def test_discontinuity_never_uses_index(change):
    first, second = pair()
    calc = ledger.Ledger()
    calc(**first)
    results = list(second["results"])
    if change in ("expired", "active", "source"):
        i = 0 if change == "expired" else 2
        fields = {"source_fingerprint": "different"} if change == "source" else {"main_points": 98}
        results[i] = results[i].model_copy(update=fields)
    elif change == "removed":
        results = results[2:]
    elif change == "reordered":
        results.reverse()
    elif change == "policy":
        second["policy"] = batch.OfficialRankingPolicy(policy_id="changed", best_n=1)
    elif change == "extension":
        second["run_calendar"] = second["run_calendar"].extend_to(51)
    elif change == "previous":
        second["previous"] = stock(**dict(first, results=()))
    elif change == "branch":
        second.update(branch_id="other", previous=None, disciplinary_zeros=())
    else:
        calc.invalidate()
    second["results"] = tuple(results)
    with patch.object(ledger, "stock", wraps=stock) as oracle:
        compare(stock(**second), calc(**second))
        assert oracle.call_count == 1
        assert calc.reason != "advance"


@pytest.mark.parametrize("field,bad", [
    ("by_player", ()), ("expiry", ()), ("sizes", (True, 0)),
    ("target", 51.0), ("sources", (b"", b"")), ("retired", ("a",)),
])
def test_partial_or_mistyped_cache_is_discarded(field, bad):
    first, second = pair()
    calc = ledger.Ledger()
    calc(**first)
    calc._window = replace(calc._window, **{field: bad})
    with patch.object(ledger, "stock", wraps=stock) as oracle:
        compare(stock(**second), calc(**second))
        assert oracle.call_count == 1
        assert calc._window is None


def test_index_is_verified_even_if_seal_matches():
    first, second = pair()
    calc = ledger.Ledger()
    calc(**first)
    # A bad seed, with a matching private seal, drops one still-active result.
    pid, group = calc._window.by_player[0]
    calc._window = replace(calc._window, by_player=((pid, group[:-1]),))
    calc._seal = ledger._seal(calc._window)
    with patch.object(ledger, "stock", wraps=stock) as oracle:
        compare(stock(**second), calc(**second))
        assert oracle.call_count == 1
        assert calc._window is None


def test_cancel_after_selection_discards_state():
    first, second = pair()

    def cancel(_):
        raise KeyboardInterrupt

    calc = ledger.Ledger(fingerprint=cancel)
    calc(**first)
    with pytest.raises(KeyboardInterrupt):
        calc(**second)
    assert calc._window is None and calc._seal is None
    compare(stock(**second), calc(**second))
    assert calc.reason == "cold"


def test_invalid_input_after_warm_and_aba():
    first, second = pair()
    calc = ledger.Ledger()
    calc(**first)
    calc(**second)
    with pytest.raises(ValueError, match="One resolved result"):
        calc(**dict(first, results=first["results"] * 2))
    assert calc._window is None
    compare(stock(**first), calc(**first))
    assert calc.reason == "cold"
