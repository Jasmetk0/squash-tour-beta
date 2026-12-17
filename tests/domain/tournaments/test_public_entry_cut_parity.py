"""Parity of the optimized opt-in cut against the independent full resolver."""

import random

import pytest

from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.entry_portfolio import EntryPreference
from beta_engine.domain.tournaments.public_entry_forecast import (
    PublicEntryForecastPolicy,
    compare_entry_options,
    estimate_entries,
    estimate_entry,
)
from tests.domain.test_tournament_entry_field import app, authority, ranking_snapshot

FLOORS = {"main_points_floor": 15, "qualification_points_floor": 2}


def both(ranking, capacity, applicants, scenarios):
    reference = tuple(estimate_entry(ranking=ranking, scenarios=scenarios, applicant=a, capacity=capacity, **FLOORS)
                      for a in applicants)
    optimized = estimate_entries(ranking=ranking, scenarios=scenarios, applicants=applicants, capacity=capacity,
                                 **FLOORS)
    assert [row.model_dump_json() for row in optimized] == [row.model_dump_json() for row in reference]
    return reference, optimized


@pytest.mark.parametrize("main,qualification,qualifier_spots", [(4, 4, 1), (8, 4, 2), (4, 0, 0), (2, 4, 2)])
@pytest.mark.parametrize("ranked", [True, False])
def test_seeded_cut_estimates_and_complete_alternative_menu_are_byte_identical(
    main, qualification, qualifier_spots, ranked,
):
    rng = random.Random(57381)
    ranking = authority({"A": 10, "C": 1, "E": 2}) if ranked else authority().model_copy(
        update={"ranking_snapshot": ranking_snapshot({})},
    )
    capacity = TournamentEntryFieldCapacity(
        main_draw_size=main, qualification_draw_size=qualification, qualifier_spots=qualifier_spots,
    )
    policy = PublicEntryForecastPolicy(
        schema_version="public_entry_forecast_policy.v1", observation_count=3, minimum_observations=1,
        admission_weight=0.25, sporting_gain_weight=0.5, minimum_admission_rate=0.35,
    )
    pool = "ABCDEFGHI"
    for batch in range(50):
        applicants = tuple(app(p, rng.choice(("main", "qualification")), slot=rng.randrange(1, 5),
                               token=f"token-{10-index}") for index, p in enumerate(pool))
        scenarios = [()]
        if batch % 2:
            scenarios = []
        for _ in range(2):
            rows = [
                app(p, rng.choice(("main", "qualification")), slot=rng.choice((1, 2)),
                    token=f"token-{10-index}", eligible=bool(rng.randrange(3)))
                for index, p in enumerate(pool) if rng.random() < 0.7
            ]
            rng.shuffle(rows)
            scenarios.append(tuple(rows))
        scenarios = tuple(scenarios)
        reference, optimized = both(ranking, capacity, applicants, scenarios)
        # Complete player menus: maintain the same signing bytes as well as ratios.
        preferences = tuple(EntryPreference(player_id=a.player_id, edition_id=event, interested=batch % 3 != 0,
                                            score=0.42, evidence="f"*64)
                            for a in applicants for event in ("other", "event"))
        first = {(a.player_id, event): result for a, result in zip(applicants, reference, strict=True)
                 for event in ("event", "other")}
        second = {(a.player_id, event): result for a, result in zip(applicants, optimized, strict=True)
                  for event in ("event", "other")}
        assert [p.model_dump_json() for p in compare_entry_options(policy, preferences, first)] == [
            p.model_dump_json() for p in compare_entry_options(policy, reversed(preferences), second)
        ]


def test_cut_fallback_preserves_reference_scope_tie_and_application_identity_errors():
    ranking = authority()
    cap = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=4, qualifier_spots=1)
    original = app("Z", "main", token="nr-already-used")
    scenarios = ((original,),)
    bad_apps = (
        (app("Y", "qualification").model_copy(update={"branch_id": "foreign"}), "scope differs"),
        (app("Y", "qualification", token="nr-already-used"), "tie-break tokens must be unique"),
        (app("Y", "qualification").model_copy(update={"application_id": original.application_id}), "Duplicate"),
    )
    for bad, error in bad_apps:
        with pytest.raises(ValueError, match=error):
            estimate_entries(ranking=ranking, scenarios=scenarios, applicants=(bad,), capacity=cap, **FLOORS)
    # A hypothetical absent owner is ignored when the exact incumbent already
    # exists: fallback retains reference behavior, it never replaces that app.
    foreign_incumbent = original.model_copy(update={"branch_id": "foreign"})
    both(ranking, cap, (foreign_incumbent,), scenarios)
    bad_float = app("Y", "qualification").model_copy(update={"decision_slot_ordinal": None})
    with pytest.raises(ValueError):
        estimate_entries(ranking=ranking, scenarios=scenarios, applicants=(bad_float,), capacity=cap, **FLOORS)
