"""Project native calendar intake to identities, without building future sporting profiles."""

from dataclasses import dataclass
from functools import lru_cache

from beta_engine.application import native_calendar_cohort_service as native
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.countries.population_resolver import (
    resolve_population_for_calendar_year,
)
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.domain.players.weekly_intake import WeeklyIntakePlanner
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.infrastructure.db.repositories import deterministic_prospect_id


@dataclass(frozen=True)
class Arrival:
    player_id: str
    country: str
    estimated_population: bool


def countries(opening):
    world = opening.world
    packages = load_saved_run_package_state(
        opening.payload, run_id=world.run_id, branch_id=world.branch_id,
    )
    return WorldPackageRunAdapter.project_countries(packages, package_id=world.world_package_id)


class Schedule:
    """Mirror only the coordinates used by build_native_calendar_cohort.

    Exact ID, country and date parity is tested against full materialization.
    Cache only within a single World, target and arithmetic context.
    """

    def __init__(self, opening, projection, target):
        self.target = target
        self.clock = opening.clock
        self.world_id = opening.world.world_package_id
        stream = world_stream(opening.world)
        self.policy, self.identity = native._identity(opening.world.run_id, self.clock, stream)
        self.limit_at = None
        if target is None:
            return
        if stream is None:
            raise ValueError("Scheduled intake requires sport-rng.v3")
        ordered = native._validated_countries(projection.countries, target)

        @lru_cache(maxsize=256)
        def allocations(year, volume):
            rows = WeeklyIntakePlanner()._allocate_countries(
                countries=ordered, population_year=year, target_intake_count=volume,
                population_resolver=resolve_population_for_calendar_year,
                country_rating_resolver=native._calendar_rated_country,
            )
            if sum(row.allocated_count for row in rows) != volume:
                raise ValueError("Allocation differs from weekly plan")
            return tuple(row for row in rows if row.allocated_count)

        self.allocations = allocations

    def volumes(self, season):
        w = self.clock.weeks_per_year
        if self.target is None:
            return (0,) * w
        key = (f"{self.policy}|{self.identity}|{self.world_id}|W{w}"
               f"|O{self.clock.season_start_year_week}|start{self.clock.start_year}|{season}")
        try:
            annual, weekly = native._volume(key, self.clock, season, self.target)
        except ValueError as exc:
            if str(exc) != "Derived native annual intake exceeds the reviewed limit":
                raise
            self.limit_at = season
            return None
        if sum(weekly) != annual or len(weekly) != w:
            raise ValueError("Non-conserving native cohort plan")
        return weekly

    def arrivals(self, season, week, volume):
        if not volume:
            return
        pos = self.clock.season_to_calendar(season, week)
        for row in self.allocations(pos.calendar_year - 15, volume):
            for sequence in range(1, row.allocated_count + 1):
                pid = deterministic_prospect_id(
                    run_id=self.identity, world_id=self.world_id,
                    season_start_year=self.clock.start_year + season, season_week=week,
                    country_code=row.country_code, local_sequence=sequence,
                    profile_version=native.PROFILE_VERSION, cohort_policy_version=self.policy,
                )
                yield Arrival(pid, row.country_code, row.is_population_estimated)
