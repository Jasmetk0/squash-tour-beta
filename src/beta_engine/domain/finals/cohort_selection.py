"""Optional year-of-birth filter for one frozen Finals Race.

Only year-based eligibility is represented. An exact birthday or a different
reference date requires another policy. The original Race is never filtered.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.finals.participant_selection import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    select_world_tour_finals_participants,
)
from beta_engine.domain.finals.race import WorldTourFinalsRaceSnapshot
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class FinalsCohortTemplate(FrozenInput):
    schema_version: Literal["max-age-in-cutoff-calendar-year.v1"]
    template_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    maximum_age: int = Field(ge=1)

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


class FinalsCohortBinding(FrozenInput):
    configuration_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    template_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    cutoff: RunWeekPosition


class FinalsCohortEvidence(FrozenInput):
    binding: FinalsCohortBinding
    birth_years: tuple[tuple[str, int], ...]
    unavailable: tuple[str, ...]
    winners: tuple[tuple[str, str], ...]


class FinalsCohortReview(FrozenInput):
    evidence_fingerprint: str
    earliest_birth_year: int
    outside_cohort: tuple[str, ...]
    selection: WorldTourFinalsParticipantSelectionSnapshot

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _check_binding(binding, template, configuration, race):
    if (binding.configuration_fingerprint != configuration.fingerprint
            or binding.template_fingerprint != template.fingerprint):
        raise ValueError("FINALS_COHORT_BINDING")
    position = binding.cutoff
    cutoff = race.cutoff_week
    if (position.season_index, position.week) != (cutoff.season_index, cutoff.week):
        raise ValueError("FINALS_COHORT_CUTOFF")
    return position.calendar.season_to_calendar(position.season_index, position.week).calendar_year


def _outside_cohort(evidence, race, year, earliest):
    expected = sorted(row.player_id for row in race.rows)
    if [pid for pid, _ in evidence.birth_years] != expected:
        raise ValueError("FINALS_COHORT_EXACT_RACE_REQUIRED")
    unavailable = set(evidence.unavailable)
    if tuple(sorted(unavailable)) != evidence.unavailable or unavailable.difference(expected):
        raise ValueError("FINALS_COHORT_UNAVAILABILITY")
    if any(not 0 < born <= year for _, born in evidence.birth_years):
        raise ValueError("FINALS_COHORT_BIRTH_YEAR")
    return tuple(pid for pid, born in evidence.birth_years if born < earliest)


def review_finals_cohort(
    *, template: FinalsCohortTemplate, configuration: WorldTourFinalsParticipantSelectionConfiguration,
    race: WorldTourFinalsRaceSnapshot, evidence: FinalsCohortEvidence,
    expected_binding: FinalsCohortBinding,
) -> FinalsCohortReview:
    """Rebuild evidence at the trust boundary and preserve direct-entry rules."""
    template = FinalsCohortTemplate.model_validate_json(template.model_dump_json())
    evidence = FinalsCohortEvidence.model_validate_json(evidence.model_dump_json())
    configuration = WorldTourFinalsParticipantSelectionConfiguration.model_validate_json(
        configuration.model_dump_json()
    )
    race = WorldTourFinalsRaceSnapshot.model_validate_json(race.model_dump_json())
    if evidence.binding != expected_binding:
        raise ValueError("FINALS_COHORT_BINDING")
    year = _check_binding(evidence.binding, template, configuration, race)
    earliest = year - template.maximum_age
    outside = _outside_cohort(evidence, race, year, earliest)
    selection = select_world_tour_finals_participants(
        configuration=configuration, race_snapshot=race,
        direct_entry_winners=evidence.winners,
        unavailable_player_ids=frozenset(outside).union(evidence.unavailable),
    )
    return FinalsCohortReview(
        evidence_fingerprint=canonical_hash(evidence.model_dump(mode="json")),
        earliest_birth_year=earliest, outside_cohort=outside, selection=selection,
    )
