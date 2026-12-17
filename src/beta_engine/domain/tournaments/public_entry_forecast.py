"""Experimental choice evidence, never authority over a field or points.

Observed pre-slot public lists are equally weighted *scenarios*. A scenario
hit rate is not a calibrated real-world probability or a promised acceptance.
Missing observations stay unknown. Only approved frozen package parameters
can use that signal to adjust the existing willingness or choice priorities.
"""

from collections import defaultdict
from dataclasses import dataclass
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


PUBLIC_BOUNDS_POLICY = "public_entry_forecast_policy.v2"


class PublicEntryForecastPolicy(FrozenInput):
    schema_version: Literal["public_entry_forecast_policy.v1", "public_entry_forecast_policy.v2"]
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


@dataclass(frozen=True)
class _PublishedCut:
    roster: frozenset[str]
    application_ids: frozenset[str]
    unranked_tokens: frozenset[str]
    main: frozenset[str]
    qualification: frozenset[str]
    main_last: tuple | None
    qualification_last: tuple | None


def estimate_entries(
    *, ranking: TournamentRankingSnapshotAuthority, scenarios, applicants, capacity: TournamentEntryFieldCapacity,
    main_points_floor: int, qualification_points_floor: int,
):
    """Reuse an exact pre-slot field cut across independent hypothetical insertions.

    A new application can enter Main only within the existing Main window.
    If it misses that cut, existing Main admissions have not changed, so the
    same Qualification boundary applies. The app already on the list keeps
    its exact published classification and original application/window.
    """
    applicants = tuple(applicants)
    scenarios = tuple(tuple(rows) for rows in scenarios)

    def reference():
        return tuple(estimate_entry(
            ranking=ranking, scenarios=scenarios, applicant=app, capacity=capacity,
            main_points_floor=main_points_floor, qualification_points_floor=qualification_points_floor,
        ) for app in applicants)

    if not applicants or capacity.geometry_kind != "classic_bracket":
        return reference()
    scope = ranking.run_id, ranking.branch_id, ranking.event_id
    ranks = {row.player_id: row.rank for row in ranking.ranking_snapshot.rows}
    try:
        # Keep the canonical validation in the optimized path; do not rely on
        # model_copy or trusted caller assembly alone.
        checked = tuple(TournamentEntryApplication.model_validate_json(app.model_dump_json()) for app in applicants)
    except ValueError:
        return reference()
    if any((app.run_id, app.branch_id, app.event_id) != scope or not app.eligible for app in checked):
        return reference()
    try:
        cuts = tuple(_published_cut(ranking, rows, capacity, ranks) for rows in scenarios)
    except ValueError:
        # Preserve the exact reference's treatment and exception of malformed
        # contexts, rather than silently accepting a new interpretation.
        return reference()
    results = []
    for app in checked:
        key = TournamentEntryFieldResolver.entry_priority_key(ranks, app)
        main = qualification = 0
        for cut in cuts:
            if app.player_id in cut.roster:
                main += app.player_id in cut.main
                qualification += app.player_id in cut.qualification
                continue
            if (app.application_id in cut.application_ids
                    or (app.player_id not in ranks and app.nr_tie_break_token in cut.unranked_tokens)):
                return reference()
            if (app.entry_window == "main" and capacity.direct_main_slots
                    and (cut.main_last is None or key < cut.main_last)):
                main += 1
            elif (capacity.qualification_draw_size
                  and (cut.qualification_last is None or key < cut.qualification_last)):
                qualification += 1
        results.append(EntryScenarioEstimate(
            attempted=len(cuts), main=main, qualification=qualification,
            main_points_floor=main_points_floor, qualification_points_floor=qualification_points_floor,
        ))
    return tuple(results)


def _published_cut(ranking, rows, capacity, ranks):
    field = TournamentEntryFieldResolver.build_initial(authority=ranking, applications=rows, capacity=capacity)
    by_player = {row.player_id: row for row in rows}
    main, qualification = field.direct_main_player_ids, field.qualification_player_ids

    def boundary(players, size):
        if not size or len(players) < size:
            return None
        return TournamentEntryFieldResolver.entry_priority_key(ranks, by_player[players[-1]])

    return _PublishedCut(
        roster=frozenset(by_player), application_ids=frozenset(row.application_id for row in rows),
        unranked_tokens=frozenset(row.nr_tie_break_token for row in rows
                                  if row.eligible and row.player_id not in ranks),
        main=frozenset(main), qualification=frozenset(qualification),
        main_last=boundary(main, capacity.direct_main_slots),
        qualification_last=boundary(qualification, capacity.qualification_draw_size),
    )


def compare_entry_options(policy: PublicEntryForecastPolicy, preferences, estimates):
    """Normalize stated sporting benefit over the complete frozen menu per player."""
    choices = tuple(sorted(preferences, key=lambda row: row.key))
    keys = {p.key for p in choices}
    if len(keys) != len(choices) or set(estimates) != keys:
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
