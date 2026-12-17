from beta_engine.domain.tournaments.entry_portfolio import EntryPreference
from beta_engine.domain.tournaments.public_entry_forecast import (
    EntryScenarioEstimate,
    PublicEntryForecastPolicy,
    compare_entry_options,
)

HASH = "f" * 64


def test_choice_uses_same_frozen_menu_and_applies_only_explicit_reviewed_policy():
    policy = PublicEntryForecastPolicy(
        schema_version="public_entry_forecast_policy.v1", observation_count=3, minimum_observations=2,
        admission_weight=0.3, sporting_gain_weight=0.7, minimum_admission_rate=0.5,
    )
    options = [
        EntryPreference(player_id="p", edition_id="a", interested=True, score=0.7, evidence=HASH),
        EntryPreference(player_id="p", edition_id="b", interested=True, score=0.2, evidence=HASH),
        EntryPreference(player_id="p", edition_id="c", interested=True, score=0.1, evidence=HASH),
    ]
    estimates = {
        ("p", "a"): EntryScenarioEstimate(attempted=3, main=1, qualification=0, main_points_floor=1,
                                          qualification_points_floor=0),
        ("p", "b"): EntryScenarioEstimate(attempted=3, main=3, qualification=0, main_points_floor=30,
                                          qualification_points_floor=1),
        ("p", "c"): EntryScenarioEstimate(attempted=0, main=0, qualification=0, main_points_floor=2,
                                          qualification_points_floor=0),
    }
    out = compare_entry_options(policy, options, estimates)
    assert out == compare_entry_options(policy, reversed(options), dict(reversed(list(estimates.items()))))
    assert out[0].interested is False  # below explicit policy, no exclusivity rule added
    assert out[1].interested and out[1].score > out[0].score
    assert out[2].interested and out[2].score == options[2].score  # unknown is not a zero admission estimate
    assert estimates[("p", "c")].admission_rate is None
