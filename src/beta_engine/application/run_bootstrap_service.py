"""Application service for deterministic multi-season run bootstrapping."""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.application.run_bootstrap_models import BootstrapNextSeasonResponse
from beta_engine.infrastructure.db import SimulationPersistenceRepository, SimulationRunInfo


@dataclass(slots=True)
class NextSeasonRunBootstrapService:
    repository: SimulationPersistenceRepository

    def bootstrap_from_rollover(
        self,
        *,
        parent_run: SimulationRunInfo,
        child_run_id: str,
        child_seed: int,
        world_generation_fingerprint: str,
    ) -> BootstrapNextSeasonResponse:
        rollover = self.repository.get_season_rollover(run_id=parent_run.run_id, to_season=parent_run.season + 1)
        if rollover is None:
            raise ValueError(
                f"No persisted rollover exists for run_id {parent_run.run_id} and season {parent_run.season + 1}"
            )

        next_players = self.repository.list_next_season_players(run_id=parent_run.run_id, to_season=rollover.to_season)
        if not next_players:
            raise ValueError(
                f"Persisted rollover for run_id {parent_run.run_id} season {rollover.to_season} has no next-season players"
            )

        existing_child = self.repository.get_simulation_run(run_id=child_run_id)
        expected_run = SimulationRunInfo(
            run_id=child_run_id,
            season=rollover.to_season,
            seed=child_seed,
            config_version=parent_run.config_version,
            config_fingerprint=parent_run.config_fingerprint,
            world_id=parent_run.world_id,
            world_generation_fingerprint=world_generation_fingerprint,
            parent_run_id=parent_run.run_id,
            source_type="rollover_bootstrap",
            source_rollover_run_id=parent_run.run_id,
            source_rollover_from_season=rollover.from_season,
            source_rollover_to_season=rollover.to_season,
        )

        if existing_child is not None:
            if not self._same_bootstrap_metadata(existing=existing_child, expected=expected_run):
                raise ValueError(
                    f"run_id {child_run_id} already exists with conflicting bootstrap metadata"
                )
            state = self.repository.load_season_state(run_id=child_run_id)
            if state is None:
                # The child Run row is committed first and its season state last,
                # in separate transactions. A crash, full disk or I/O error in
                # between left an interrupted bootstrap. Every remaining step is a
                # deterministic replace/upsert keyed by this child Run, so the
                # same command completes it exactly, provided the world inputs
                # recorded on the child are still the current ones.
                if existing_child.world_generation_fingerprint != expected_run.world_generation_fingerprint:
                    raise ValueError(
                        f"run_id {child_run_id} is an interrupted bootstrap recorded under different "
                        "world inputs; it cannot be completed with the current ones"
                    )
                return self._response(parent_run, child_run_id, child_seed, rollover, already=False)
            return BootstrapNextSeasonResponse(
                parent_run_id=parent_run.run_id,
                child_run_id=child_run_id,
                from_season=rollover.from_season,
                to_season=rollover.to_season,
                child_seed=child_seed,
                transitioned_players=rollover.transitioned_players,
                source_rollover_run_id=rollover.run_id,
                source_rollover_to_season=rollover.to_season,
                already_bootstrapped=True,
            )

        self.repository.upsert_simulation_run(expected_run)
        return BootstrapNextSeasonResponse(
            parent_run_id=parent_run.run_id,
            child_run_id=child_run_id,
            from_season=rollover.from_season,
            to_season=rollover.to_season,
            child_seed=child_seed,
            transitioned_players=rollover.transitioned_players,
            source_rollover_run_id=rollover.run_id,
            source_rollover_to_season=rollover.to_season,
            already_bootstrapped=False,
        )

    @staticmethod
    def _response(parent_run, child_run_id, child_seed, rollover, *, already):
        return BootstrapNextSeasonResponse(
            parent_run_id=parent_run.run_id,
            child_run_id=child_run_id,
            from_season=rollover.from_season,
            to_season=rollover.to_season,
            child_seed=child_seed,
            transitioned_players=rollover.transitioned_players,
            source_rollover_run_id=rollover.run_id,
            source_rollover_to_season=rollover.to_season,
            already_bootstrapped=already,
        )

    @staticmethod
    def _same_bootstrap_metadata(*, existing: SimulationRunInfo, expected: SimulationRunInfo) -> bool:
        return (
            existing.run_id == expected.run_id
            and existing.season == expected.season
            and existing.seed == expected.seed
            and existing.config_version == expected.config_version
            and existing.config_fingerprint == expected.config_fingerprint
            and existing.world_id == expected.world_id
            and existing.parent_run_id == expected.parent_run_id
            and existing.source_type == expected.source_type
            and existing.source_rollover_run_id == expected.source_rollover_run_id
            and existing.source_rollover_from_season == expected.source_rollover_from_season
            and existing.source_rollover_to_season == expected.source_rollover_to_season
        )
