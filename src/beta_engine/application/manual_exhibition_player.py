"""Shared deterministic conversion for authored exhibition inputs.

This computes a sporting DTO only. Neither Gen I SQL nor an L5 Saved store
belongs to this function. Preserve the v1 source fingerprint and clock.
"""

import hashlib
import json

from beta_engine.application.season_player_bootstrap_service import SeasonActivePlayer
from beta_engine.domain.calendar.season_weeks import (
    age_at_calendar_position,
    completed_weeks_at_calendar_position,
    season_week_to_calendar_position,
)
from beta_engine.domain.players.initial_pool import CustomInitialPoolPlayerCreate
from beta_engine.domain.players.models import (
    MAX_RUNTIME_PLAYER_AGE,
    MIN_RUNTIME_PLAYER_AGE,
)


def authored_exhibition_player(
    player: CustomInitialPoolPlayerCreate,
    *,
    workspace_fingerprint: str,
    seed: int,
) -> SeasonActivePlayer:
    if player.player_id is None:
        raise ValueError("Standalone manual player requires an explicit player_id")
    position = season_week_to_calendar_position(2000, 1)
    age = age_at_calendar_position(
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        calendar_year=position.calendar_year,
        year_week=position.year_week,
    )
    if not MIN_RUNTIME_PLAYER_AGE <= age <= MAX_RUNTIME_PLAYER_AGE:
        raise ValueError(
            f"Standalone match participant age must be {MIN_RUNTIME_PLAYER_AGE}-{MAX_RUNTIME_PLAYER_AGE} at 2000/01 Week 1"
        )
    age_weeks = completed_weeks_at_calendar_position(
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        calendar_year=position.calendar_year,
        year_week=position.year_week,
    )
    source_payload = {
        "scope": "standalone-manual-player.v1",
        "workspace": workspace_fingerprint,
        "player": player.model_dump(mode="json"),
    }
    source_fp = hashlib.sha256(
        json.dumps(source_payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    bootstrap_fp = hashlib.sha256(
        f"standalone-bootstrap|{workspace_fingerprint}|{player.player_id}|{seed}|{source_fp}".encode()
    ).hexdigest()
    return SeasonActivePlayer(
        player_id=player.player_id,
        name=player.name,
        country_code=player.country_code,
        nationality=player.nationality or player.country_code,
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        age_years_at_season_start=age,
        age_weeks_at_season_start=age_weeks,
        current_ability=player.current_ability,
        potential_ability=player.potential_ability,
        potential_tier=player.potential_tier,
        career_stage=player.career_stage,
        play_style=player.play_style,
        archetype=player.archetype,
        attributes=player.attributes,
        hidden_career_traits=player.hidden_career_traits,
        health_status="fresh",
        active_status="active",
        ranking_points=0,
        race_points=0,
        protected_ranking_points=0,
        season="2000/2001",
        source_pool_player_id=player.player_id,
        source_generation_fingerprint=source_fp,
        source_generation="manual",
        manual_override=True,
        locked_from_initial_pool=True,
        bootstrap_fingerprint=bootstrap_fp,
        bootstrap_seed=seed,
        bootstrap_id=f"STANDALONE-{workspace_fingerprint[:16]}",
    )
