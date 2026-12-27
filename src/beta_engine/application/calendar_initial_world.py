"""Separate v2 InitialWorld and bootstrap; v1 snapshots keep their exact schema."""

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.application.season_player_bootstrap_service import SeasonActivePlayer
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.season_weeks import (
    completed_weeks_at_calendar_position,
)
from beta_engine.domain.players.calendar_initial_pool import (
    CalendarInitialPoolPlayer,
    InitialPoolCalendarBasis,
)
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarPlayerLifecycleState,
)
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.core.sport_arithmetic import Numerics
from beta_engine.domain.players.sport_rng_v3 import selected_stream, world_stream
from beta_engine.domain.players.turn_pro_model import (
    InitialTurnProEvidence,
    InitialTurnProPlayer,
    TurnProModelPolicy,
    default_turn_pro_model_policy,
    initial_professional_ids,
)
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.players.calendar_sporting_week import LogicalWeeklyRng
from beta_engine.domain.tournaments.entry_portfolio import EntryResultFormat
from beta_engine.domain.run_packages import canonical_hash


class CalendarSeasonActivePlayer(SeasonActivePlayer):
    schema_version: Literal["season_active_player.v2"] = "season_active_player.v2"
    birth_year: int
    birth_year_week: int = Field(ge=1)
    season: str = Field(min_length=1)
    time_basis: InitialPoolCalendarBasis

    @model_validator(mode="after")
    def validate_calendar_age(self):
        basis = self.time_basis
        weeks = completed_weeks_at_calendar_position(
            birth_year=self.birth_year,
            birth_year_week=self.birth_year_week,
            calendar_year=basis.start_year,
            year_week=basis.season_start_year_week,
            weeks_per_calendar_year=basis.weeks_per_year,
        )
        if weeks <= 15 * basis.weeks_per_year:
            raise ValueError("Initial player must be fifteen before opening Week 1")
        if (
            weeks != self.age_weeks_at_season_start
            or weeks // basis.weeks_per_year != self.age_years_at_season_start
        ):
            raise ValueError("Initial player age disagrees with its calendar")
        if self.season != basis.season_label:
            raise ValueError("Initial player season differs from its calendar")
        return self


class CalendarInitialWorldState(FrozenInput):
    schema_version: Literal["initial_world_state.v2"] = "initial_world_state.v2"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    run_calendar: RunCalendar
    season: str = Field(min_length=1)
    players: tuple[CalendarSeasonActivePlayer, ...] = Field(min_length=1)
    source_kind: Literal["run_calendar_generated_pool.v2"] = (
        "run_calendar_generated_pool.v2"
    )
    source_season: str = Field(min_length=1)
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    world_package_id: str = Field(min_length=1)
    world_country_content_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    world_generation_content_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    run_world_pool_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    bootstrap_seed: int
    bootstrap_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    adopted_by_command_id: str = Field(min_length=1, max_length=128)
    audit_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)
    adoption_request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    lifecycle_policy: PlayerLifecyclePolicy
    numerics: Numerics | None = Field(default=None, exclude_if=lambda v: v is None)
    weekly_rng: LogicalWeeklyRng | None = Field(default=None, exclude_if=lambda v: v is None)
    entry_result_format: EntryResultFormat | None = Field(default=None, exclude_if=lambda v: v is None)
    # Master v87 only; omitted otherwise so every earlier world keeps its bytes.
    initial_turn_pro: InitialTurnProEvidence | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def validate_world(self):
        if self.run_calendar.schema_version != "run_calendar.v1":
            raise ValueError(
                "Calendar InitialWorld requires an explicit saved v1 Run clock"
            )
        ids = [p.player_id for p in self.players]
        if ids != sorted(set(ids)):
            raise ValueError(
                "Calendar InitialWorld requires canonical distinct players"
            )
        basis = InitialPoolCalendarBasis.from_run_calendar(self.run_calendar)
        if self.season != basis.season_label or self.source_season != self.season:
            raise ValueError(
                "Calendar InitialWorld season differs from the stored clock"
            )
        if self.source_fingerprint != self.run_world_pool_preview_fingerprint:
            raise ValueError("Calendar InitialWorld source preview differs")
        for player in self.players:
            if (
                player.time_basis != basis
                or player.season != self.season
                or player.active_status != "active"
            ):
                raise ValueError(
                    "Calendar InitialWorld player differs from its stored clock"
                )
            if (
                player.age_years_at_season_start
                >= self.lifecycle_policy.automatic_retirement_age
            ):
                raise ValueError(
                    "Initial player already reached the stored retirement age"
                )
        if self.lifecycle_policy.requires_turn_pro != (self.initial_turn_pro is not None):
            raise ValueError(
                "Opening Turn Pro evidence is required exactly under the v87 policy"
            )
        stream = world_stream(self)
        if stream and (self.initial_turn_pro is None
                       or self.initial_turn_pro.seed != stream.seed
                       or not self.initial_turn_pro.model.uses_self_perception):
            raise ValueError("Native v3 requires matching opening model, seed and history")
        if self.initial_turn_pro is not None:
            evidence = self.initial_turn_pro
            if evidence.history_branch_id is not None and (
                self.run_calendar != RunCalendar.fax_default()
                or self.lifecycle_policy.policy_id != "fax-opening-native.v1"
                or self.world_package_id != "official_fax_world"
                or self.bootstrap_seed != evidence.seed
            ):
                raise ValueError("Weekly opening v3 is restricted to the FAX test copy")
            expected = initial_turn_pro_evidence(
                run_id=self.run_id,
                run_calendar=self.run_calendar,
                players=self.players,
                model=evidence.model,
                seed=evidence.seed,
                sporting_bootstrap_policy=evidence.sporting_bootstrap_policy,
                history_branch_id=evidence.history_branch_id, sport_rng=stream,
            )
            if expected != evidence:
                raise ValueError("Opening Turn Pro evidence differs from its recomputation")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def initial_turn_pro_evidence(
    *, run_id, run_calendar: RunCalendar, players, model: TurnProModelPolicy, seed,
    sporting_bootstrap_policy=None, history_branch_id=None, sport_rng=None,
) -> InitialTurnProEvidence:
    """Master v87: who had already turned pro before opening Week 1 (pure)."""
    from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
    from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
    from beta_engine.domain.players.turn_pro_perception import perceive_self

    bootstrap = None
    if model.uses_self_perception:
        bootstrap = (PlayerSportingBootstrapPolicy.model_validate(sporting_bootstrap_policy)
                     if sporting_bootstrap_policy is not None else PlayerSportingBootstrapPolicy())

    if history_branch_id is not None:
        from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions

        if bootstrap is None or model.decision_evidence is None:
            raise ValueError("Weekly Turn Pro requires the recorded self-perception policy")
        decisions = preseason_decisions(
            PreseasonSource(run_id, history_branch_id, run_calendar, seed, sport_rng),
            players=players, model=model, bootstrap=bootstrap,
        )
        return InitialTurnProEvidence(
            schema_version="initial_turn_pro.v3", model=model, seed=seed,
            sporting_bootstrap_policy=bootstrap.model_dump(mode="json"),
            history_branch_id=history_branch_id,
            professional_player_ids=tuple(d.player_id for d in decisions),
        )

    def observation(player):
        if bootstrap is None:
            return None
        traits = player.hidden_career_traits
        return perceive_self(
            policy=model.perception, run_id=run_id, player_id=player.player_id,
            attributes=derive_bootstrap_record(player, bootstrap).attributes,
            seed=seed, week_ordinal=0,
            stream=sport_rng.player(player.player_id) if sport_rng else None,
            ambition=traits.ambition, professionalism=traits.professionalism,
        )

    return InitialTurnProEvidence(
        schema_version="initial_turn_pro.v2" if model.uses_self_perception else "initial_turn_pro.v1",
        model=model,
        seed=seed,
        sporting_bootstrap_policy=None if bootstrap is None else bootstrap.model_dump(mode="json"),
        professional_player_ids=initial_professional_ids(
            run_id=run_id, sport_rng=sport_rng,
            players=tuple(
                InitialTurnProPlayer(
                    player_id=p.player_id,
                    age_weeks=p.age_weeks_at_season_start,
                    strength=float(p.current_ability),
                    observation=observation(p),
                )
                for p in players
            ),
            policy=model,
            seed=seed,
            weeks_per_year=run_calendar.weeks_per_year,
        ),
    )


def bootstrap_calendar_player(
    player: CalendarInitialPoolPlayer, *, seed: int, bootstrap_fingerprint: str
) -> CalendarSeasonActivePlayer:
    basis = player.time_basis
    weeks = completed_weeks_at_calendar_position(
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        calendar_year=basis.start_year,
        year_week=basis.season_start_year_week,
        weeks_per_calendar_year=basis.weeks_per_year,
    )
    return CalendarSeasonActivePlayer(
        **{
            name: getattr(player, name)
            for name in (
                "player_id",
                "name",
                "country_code",
                "nationality",
                "birth_year",
                "birth_year_week",
                "current_ability",
                "potential_ability",
                "potential_tier",
                "career_stage",
                "play_style",
                "archetype",
                "attributes",
                "hidden_career_traits",
                "manual_override",
            )
        },
        time_basis=basis,
        age_years_at_season_start=player.current_age_years,
        age_weeks_at_season_start=weeks,
        season=basis.season_label,
        source_pool_player_id=player.player_id,
        source_generation_fingerprint=player.generation_fingerprint,
        source_generation="initial_pool",
        locked_from_initial_pool=False,
        bootstrap_seed=seed,
        bootstrap_fingerprint=bootstrap_fingerprint,
        bootstrap_id="calendar-initial-world.v2:" + bootstrap_fingerprint,
    )


def derive_calendar_bootstrap_lifecycle(
    world: CalendarInitialWorldState,
) -> CalendarPlayerLifecycleState:
    from beta_engine.domain.players.calendar_lifecycle import bootstrap_calendar_lifecycle

    return bootstrap_calendar_lifecycle(world)


def build_calendar_initial_population(run_id, branch_id, request, pool, *, history_branch_id=None):
    """Apply the same bootstrap and recorded Turn Pro policy to a reviewed pool."""
    calendar = RunCalendar.from_metadata(pool.run_calendar)
    bootstrap_fp = canonical_hash(
        {
            "algorithm": "calendar_initial_world_bootstrap.v2",
            "pool_preview_fingerprint": pool.preview_fingerprint,
            "lifecycle_policy": request.lifecycle_policy.model_dump(mode="json"),
        }
    )
    players = tuple(
        sorted(
            (
                bootstrap_calendar_player(
                    p,
                    seed=request.generation.seed,
                    bootstrap_fingerprint=bootstrap_fp,
                )
                for p in pool.result.players
            ),
            key=lambda p: p.player_id,
        )
    )
    world = CalendarInitialWorldState(
        run_id=run_id,
        branch_id=branch_id,
        run_calendar=calendar,
        season=calendar.label(0),
        players=players,
        source_season=calendar.label(0),
        source_fingerprint=pool.preview_fingerprint,
        world_package_id=request.generation.world_package_id,
        world_country_content_fingerprint=pool.world_country_content_fingerprint,
        world_generation_content_fingerprint=pool.world_generation_content_fingerprint,
        run_world_pool_preview_fingerprint=pool.preview_fingerprint,
        bootstrap_seed=request.generation.seed,
        bootstrap_fingerprint=bootstrap_fp,
        adopted_by_command_id=request.command_id,
        audit_label=request.audit_label,
        audit_reason=request.audit_reason,
        adoption_request_fingerprint=request.fingerprint(run_id, branch_id),
        lifecycle_policy=request.lifecycle_policy,
        weekly_rng=getattr(request, "weekly_rng", None),
        numerics=getattr(request, "numerics", None),
        entry_result_format=getattr(request, "entry_result_format", None),
        initial_turn_pro=(
            initial_turn_pro_evidence(
                run_id=run_id,
                run_calendar=calendar,
                players=players,
                model=default_turn_pro_model_policy(),
                history_branch_id=history_branch_id,
                sport_rng=selected_stream(getattr(request, "weekly_rng", None), request.generation.seed,
                                          getattr(request, "numerics", None)),
                seed=request.generation.seed,
            )
            if request.lifecycle_policy.requires_turn_pro
            else None
        ),
    )
    return world
