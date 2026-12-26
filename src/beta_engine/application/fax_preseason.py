"""Opt-in simulated v87 career entry for the disposable FAX opening.

As in the initial cohort model, readiness is held constant, with no home
opportunities or invented past match results. Use one own observation at 15
and actually sample every eligible week until the first success. Never infer
a decision week from the opening membership list.
"""

from dataclasses import dataclass
from functools import lru_cache

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.prestart_turn_pro import HistoricalDecision
from beta_engine.domain.players.sport_rng_v3 import SportStream
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.players.turn_pro import TurnProDecisionEvidence
from beta_engine.domain.players.turn_pro_model import (
    TurnProCandidate,
    TurnProModelPolicy,
    _decision_provenance,
    _decision_draw,
    weekly_turn_pro_chance,
)
from beta_engine.domain.players.turn_pro_perception import perceive_self
from beta_engine.domain.run_packages import canonical_hash


@dataclass(frozen=True)
class PreseasonSource:
    """The simulation clock and random stream belong to the original Branch."""

    run_id: str
    branch_id: str
    calendar: RunCalendar
    seed: int
    sport_rng: SportStream | None = None


def preseason_decisions(source: PreseasonSource, *, players, model, bootstrap):
    """Cache only the pure per-player simulation with all inputs in the key."""
    if source.sport_rng is None:
        return _simulate(source, players, model, bootstrap)
    from beta_engine.core.sport_arithmetic import selected

    if source.sport_rng.seed != source.seed:
        raise ValueError("Preseason stream differs from the generation seed")
    with selected(source.sport_rng):
        return _simulate(source, players, model, bootstrap)


def _simulate(source, players, model, bootstrap):
    policy = model.model_dump_json()
    sport = PlayerSportingBootstrapPolicy.model_validate(bootstrap).model_dump_json()
    decisions = []
    for p in players:
        result = _first_success(source, policy, sport, p.model_dump_json())
        if result is not None:
            decisions.append(HistoricalDecision.model_validate_json(result))
    return tuple(decisions)


@lru_cache(maxsize=2048)
def _first_success(source, policy, sport, profile):
    from beta_engine.application.calendar_initial_world import (
        CalendarSeasonActivePlayer,
    )

    run_id, branch_id = source.run_id, source.branch_id
    clock, seed = source.calendar, source.seed
    player = CalendarSeasonActivePlayer.model_validate_json(profile)
    model = TurnProModelPolicy.model_validate_json(policy)
    bootstrap = PlayerSportingBootstrapPolicy.model_validate_json(sport)
    pid = player.player_id
    width = clock.weeks_per_year
    start = 15 * width - player.age_weeks_at_season_start
    traits = player.hidden_career_traits
    obs = perceive_self(
        policy=model.perception,
        run_id=run_id,
        player_id=pid,
        attributes=derive_bootstrap_record(player, bootstrap).attributes,
        seed=seed,
        week_ordinal=start,
        stream=source.sport_rng.player(pid) if source.sport_rng else None,
        ambition=traits.ambition,
        professionalism=traits.professionalism,
    )
    for ordinal in range(start, 0):
        if (ordinal - start) % width == 0:
            age = 15 + (ordinal - start) // width
            chance = weekly_turn_pro_chance(
                model,
                TurnProCandidate(
                    player_id=pid, age=age, readiness=obs.readiness, observation=obs
                ),
                weeks_per_year=width,
            )
        at = entry_position(clock, ordinal)
        draw = _decision_draw(
            source.sport_rng, seed=seed, run_id=run_id, branch_id=branch_id, player_id=pid, target=at
        )
        if draw < chance:
            return HistoricalDecision(
                run_id=run_id,
                branch_id=branch_id,
                player_id=pid,
                effective_week=at,
                decision_source="player_ai", sport_rng=source.sport_rng,
                source_state_fingerprint=canonical_hash(
                    {
                        "algorithm": "fax_weekly_v87.v1",
                        "first_week": start,
                        "identity": player.source_generation_fingerprint,
                        "observation": obs.model_dump(mode="json"),
                        "seed": seed,
                        "policy": model.fingerprint,
                        "bootstrap": bootstrap.model_dump(mode="json"),
                    }
                ),
                provenance=_decision_provenance(model, chance, draw),
                evidence=TurnProDecisionEvidence(
                    age=age, home_opportunity=False, observation=obs
                ),
            ).model_dump_json()
    return None
