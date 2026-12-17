"""Experimental choice evidence, never authority over a field or points.

Observed pre-slot public lists are equally weighted *scenarios*. A scenario
hit rate is not a calibrated real-world probability or a promised acceptance.
Missing observations stay unknown. Only approved frozen package parameters
can use that signal to adjust the existing willingness or choice priorities.
"""

from collections import defaultdict
from typing import Literal

from pydantic import Field, FiniteFloat, StrictInt, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.entry_portfolio import EntryPreference
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)


class PublicEntryForecastPolicy(FrozenInput):
    schema_version: Literal["public_entry_forecast_policy.v1"]
    observation_count: StrictInt = Field(ge=1, le=8)
    minimum_observations: StrictInt = Field(ge=1, le=8)
    admission_weight: FiniteFloat = Field(ge=0)
    sporting_gain_weight: FiniteFloat = Field(ge=0)
    minimum_admission_rate: FiniteFloat = Field(ge=0, le=1)

    @model_validator(mode="after")
    def check_policy(self):
        if self.minimum_observations > self.observation_count:
            raise ValueError("Measured observation requirement exceeds its configured history")
        return self


class EntryScenarioEstimate(FrozenInput):
    attempted: StrictInt = Field(ge=0)
    main: StrictInt = Field(ge=0)
    qualification: StrictInt = Field(ge=0)
    main_points_floor: StrictInt = Field(ge=0)
    qualification_points_floor: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def check_sample(self):
        if self.main + self.qualification > self.attempted:
            raise ValueError("Projected field scenarios cannot produce more than one place per sample")
        return self

    @property
    def admission_rate(self):
        return (self.main + self.qualification) / self.attempted if self.attempted else None

    @property
    def expected_points_floor(self):
        return ((self.main * self.main_points_floor + self.qualification * self.qualification_points_floor)
                / self.attempted if self.attempted else None)


def estimate_entry(
    *, ranking: TournamentRankingSnapshotAuthority, scenarios, applicant: TournamentEntryApplication,
    capacity: TournamentEntryFieldCapacity, main_points_floor: int, qualification_points_floor: int,
):
    """Use the actual shared Main/Q cutoff instead of its own sport algorithm."""
    main = qualification = 0
    for original in scenarios:
        # Keep the actual then-published submission and its priority if present.
        rows = original if any(p.player_id == applicant.player_id for p in original) else (*original, applicant)
        field = TournamentEntryFieldResolver.build_initial(authority=ranking, applications=rows, capacity=capacity)
        main += applicant.player_id in field.direct_main_player_ids
        qualification += applicant.player_id in field.qualification_player_ids
    return EntryScenarioEstimate(
        attempted=len(scenarios), main=main, qualification=qualification,
        main_points_floor=main_points_floor, qualification_points_floor=qualification_points_floor,
    )


def compare_entry_options(policy: PublicEntryForecastPolicy, preferences, estimates):
    """Normalize stated sporting benefit over the complete frozen menu per player."""
    choices = tuple(sorted(preferences, key=lambda row: row.key))
    if len(set(p.key for p in choices)) != len(choices) or set(estimates) != {p.key for p in choices}:
        raise ValueError("Forecast evidence must cover the exact complete portfolio of choices")
    menus = defaultdict(list)
    for preference in choices:
        menus[preference.player_id].append(preference)
    decisions = []
    for _, options in sorted(menus.items()):
        menu = [(p, estimates[p.key]) for p in options]
        scale = max((max(estimate.main_points_floor, estimate.qualification_points_floor)
                     for _, estimate in menu), default=0)
        menu_fp = canonical_hash([(p.edition_id, p.evidence, estimate.model_dump(mode="json"))
                                  for p, estimate in menu])
        for option, estimate in menu:
            rate = estimate.admission_rate
            base_score = option.score
            interested = option.interested
            if rate is not None and estimate.attempted >= policy.minimum_observations:
                interested = interested and rate >= policy.minimum_admission_rate
                relative_gain = estimate.expected_points_floor / scale if scale else 0
                base_score += policy.admission_weight * rate + policy.sporting_gain_weight * relative_gain
            decisions.append(EntryPreference(
                player_id=option.player_id, edition_id=option.edition_id, interested=interested, score=base_score,
                evidence=canonical_hash([option.evidence, menu_fp, policy.model_dump(mode="json")]),
            ))
    return tuple(sorted(decisions, key=lambda row: row.key))
