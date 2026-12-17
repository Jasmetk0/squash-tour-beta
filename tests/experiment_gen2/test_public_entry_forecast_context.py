"""Public forecast policy must not learn which hidden unranked player comes first."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.entry_portfolio import EntryPreference
from beta_engine.domain.tournaments.public_entry_forecast import (
    PUBLIC_BOUNDS_POLICY,
    PublicEntryForecastPolicy,
)
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.public_entry_forecast_context import (
    forecast_public_choices,
)

pytestmark = pytest.mark.pr_critical


def test_native_context_ignores_private_priority_and_refuses_partial_certainty(monkeypatch):
    clock = RunCalendar.fax_default()
    week = RunWeekPosition(calendar=clock, season_index=0, week=4)
    name = "synthetic-public-only"
    spec = SimpleNamespace(
        edition_id=name, dates=lambda: {"ranking_publication_week": week},
        point_table={"M": 20, "Q": 4},
        shape=SimpleNamespace(
            main_entrants=2, qualification_entrants=2, qualifier_spots=1,
            main_points_stages=("M",), qualification_points_stages=("Q",),
        ),
    )
    # No player lifecycle list, no private ties, no fingerprint of private data.
    life = SimpleNamespace(run_id="r", branch_id="b", week=week)
    ranking = SimpleNamespace(
        run_id="r", branch_id="b", week=week,
        rows=(SimpleNamespace(player_id="main-ranked", rank=1), SimpleNamespace(player_id="q-ranked", rank=2)),
    )
    runtime = SimpleNamespace(native_qmain=object(), ranking_at=lambda _: ranking)
    policy = PublicEntryForecastPolicy(
        schema_version=PUBLIC_BOUNDS_POLICY, observation_count=2, minimum_observations=1,
        admission_weight=0.25, sporting_gain_weight=0.5, minimum_admission_rate=0.8,
    )
    preference = EntryPreference(player_id="self-NR", edition_id=name, interested=True, score=1.0, evidence="a" * 64)

    def publication(slot, *, include_ranked_q, hidden):
        # If ranked Q takes one of two places, either NR can fill the other.
        public = [("main-ranked","main"), ("other-NR","qualification")]
        if include_ranked_q:
            public.append(("q-ranked","qualification"))
        return {
            "week": slot, "ordinal": 1, "forecast": {"policy": PUBLIC_BOUNDS_POLICY, "opening_ids": [name]},
            "portfolio_result": {
                "schema_version": "entry_portfolio_result.v1", "frozen_fingerprint": hidden,
                "preferences_fingerprint": hidden, "changed": [], "attention": [],
                "applications": [
                    {"player_id": player, "edition_id": name, "origin": window, "status": "provisional",
                     "application_id": f"{hidden}-{index}", "origin_position": [1, 1],
                     "priority": index + (90 if hidden == "changed-private-order" else 1)}
                    for index, (player, window) in enumerate(public)
                ],
            },
        }

    def run(hidden, *, ambiguous=True):
        prior = {
            (3, 1): publication(2, include_ranked_q=False, hidden=hidden),
            (2, 1): publication(1, include_ranked_q=ambiguous, hidden=hidden),
        }
        monkeypatch.setattr(native_entry_portfolio, "_previous", lambda _rt, _pilot, pos: prior.get(pos))
        return forecast_public_choices(runtime, life, ((spec,"qualification"),), 1, (preference,), policy)

    baseline = run("private-order")
    assert baseline == run("changed-private-order")
    decisions, proof = baseline
    assert decisions[0].interested is True and decisions[0].score == preference.score
    assert proof["source"][name]["unknown_candidate_count"] == 1
    assert len(proof["source"][name]["prior_lists"]) == 2

    certain, _ = run("changed-private-order", ambiguous=False)
    assert certain[0].score > preference.score
    ranking.branch_id = "foreign"
    with pytest.raises(G2IntegrityError, match="missing Official ranking"):
        run("changed-private-order")
