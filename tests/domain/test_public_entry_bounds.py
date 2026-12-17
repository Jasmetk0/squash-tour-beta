"""An outcome is credited only when every private order agrees."""

from itertools import permutations, product

import pytest

from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.public_entry_bounds import PublicEntryCut
from tests.domain.test_tournament_entry_field import app, authority

pytestmark = pytest.mark.pr_critical


def test_exhaustive_small_public_cut_matches_all_possible_private_orders():
    ranking = authority({"A": 100, "B": 80})
    ranks = {row.player_id: row.rank for row in ranking.ranking_snapshot.rows}
    windows = (None, "main", "qualification")
    existing = ("B", "X", "Y")
    queries = tuple(product(("A", "B", "X", "Z"), windows[1:]))
    for known in product(windows, repeat=len(existing)):
        earlier = {player: window for player, window in zip(existing, known) if window is not None}
        public = [(p, w, "confirmed" if i % 2 else "provisional") for i, (p, w) in enumerate(earlier.items())]
        for main, qualification in product((0, 1, 2), repeat=2):
            capacity = TournamentEntryFieldCapacity(
                main_draw_size=2, bye_slots=2 - main, qualification_draw_size=qualification,
            )
            cut = PublicEntryCut.build(direct_main_slots=capacity.direct_main_slots,
                                       qualification_slots=capacity.qualification_draw_size,
                                       official_ranks=ranks, applications=public)
            for candidate, now in queries:
                actual = dict(earlier)
                actual.setdefault(candidate, now)
                unranked = [p for p in actual if p not in ranks]
                outcomes = set()
                for ordering in permutations(unranked):
                    positions = {p: i for i, p in enumerate(ordering)}
                    field = TournamentEntryFieldResolver.build_initial(
                        authority=ranking, capacity=capacity,
                        applications=tuple(
                            app(player, window, slot=positions.get(player, 0) // 2 + 1,
                                token=f"opaque-{positions.get(player, 0)}")
                            for player, window in reversed(tuple(actual.items()))
                        ),
                    )
                    outcomes.add("main" if candidate in field.direct_main_player_ids else
                                 "qualification" if candidate in field.qualification_player_ids else "not_admitted")
                expected = next(iter(outcomes)) if len(outcomes) == 1 else None
                assert cut.outcome(candidate, now) == expected, (earlier, main, qualification, candidate, now, outcomes)


def test_partial_nr_order_never_becomes_a_probability_or_resolves_points_tier():
    cut = PublicEntryCut.build(
        direct_main_slots=1, qualification_slots=2, official_ranks={},
        applications=[("z", "main", "provisional"), ("a", "main", "confirmed"), ("b", "qualification", "confirmed")],
    )
    # z and a will both play, but neither Main/Q assignment follows from public data.
    assert cut.outcome("z", "qualification") is None
    assert cut.outcome("a", "main") is None
    assert cut.outcome("b", "main") == "qualification"
    # The answer for a new NR player is equally ambiguous, not earlier/later by ID.
    assert cut.outcome("000", "qualification") is None
    assert cut.outcome("zzz", "qualification") is None


@pytest.mark.parametrize(
    ("patch", "diagnostic"),
    [
        ({"direct_main_slots": True}, "capacities"),
        ({"qualification_slots": -1}, "capacities"),
        ({"official_ranks": {"A": 1, "B": 1}}, "unique"),
        ({"official_ranks": {"A": True}}, "positive integers"),
        ({"applications": [("A", "main", "withdrawn")]}, "confirmed/provisional"),
        ({"applications": [("A", "main", "confirmed"), ("A", "qualification", "provisional")]}, "application"),
        ({"applications": [("A", "foreign", "confirmed")]}, "window"),
        ({"applications": [("", "main", "provisional")]}, "identity"),
    ],
)
def test_invalid_public_scenarios_are_not_reinterpreted_as_known(patch, diagnostic):
    facts = {"direct_main_slots": 1, "qualification_slots": 1, "official_ranks": {"A": 1},
             "applications": [("A", "main", "confirmed")]}
    with pytest.raises(ValueError, match=diagnostic):
        PublicEntryCut.build(**{**facts, **patch})


def test_bound_rank_table_and_list_are_copied_and_candidate_input_is_checked():
    ranks = {"A": 1, "B": 2}
    listed = [("B", "qualification", "provisional")]
    cut = PublicEntryCut.build(
        direct_main_slots=1, qualification_slots=1, official_ranks=ranks, applications=listed,
    )
    listed.clear()
    ranks["C"] = 1
    assert cut.outcome("B", "main") == "qualification"
    assert cut.outcome("A", "main") == "main"
    assert cut.outcome("C", "qualification") == "not_admitted"
    with pytest.raises(ValueError, match="window"):
        cut.outcome("A", "invalid")
